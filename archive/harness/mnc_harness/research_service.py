"""Explicit owned lifecycle for one controller/loop and its trusted canceller.

Construction never dispatches a worker. HTTP cannot authorize execution or
register providers. The non-daemon worker remains owned until joined; a stop
Event alone is only cooperative and never proves in-flight resource cleanup.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
from threading import Event, RLock, Thread, current_thread
from typing import Callable, Literal, Protocol
from uuid import uuid4

from .research import ExecutionPaused, ResearchController
from .research_runtime import ResearchLoop


def _now():
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True, kw_only=True)
class CancellationBoundary:
    mechanism: Literal["trusted_owned_resources", "explicit_fixture"]
    evidence_ref: str
    covers: tuple[str, ...] = ("planner", "runner")

    def __post_init__(self):
        if (self.mechanism not in {"trusted_owned_resources", "explicit_fixture"}
                or not self.evidence_ref or set(self.covers) != {"planner", "runner"}):
            raise ValueError("research_cancellation_boundary_invalid")


@dataclass(frozen=True, kw_only=True)
class CancellationReceipt:
    run_id: str
    cleanup_verified: bool | None
    remaining_owned_resources: int | None
    evidence_ref: str

    def __post_init__(self):
        if (not re.fullmatch(r"[0-9a-f]{32}", self.run_id) or not self.evidence_ref
                or self.cleanup_verified is not None and type(self.cleanup_verified) is not bool
                or self.remaining_owned_resources is not None and (
                    type(self.remaining_owned_resources) is not int or self.remaining_owned_resources < 0)
                or self.cleanup_verified is True and self.remaining_owned_resources != 0):
            raise ValueError("research_cancellation_receipt_invalid")


class OwnedResearchCancellation(Protocol):
    """Trusted adapter for every nested planner/runner resource.

    ``request_cancel`` must be non-blocking and issue cancellation to the actual
    owned handles; it must not wait on an unbounded model/network call. Receipt
    collection is bounded and independent of worker completion. The adapter
    owns resource-specific forced termination/cleanup, never this Python thread.
    """

    controller: ResearchController
    boundary: CancellationBoundary
    fingerprint: str

    def readiness(self) -> dict: ...
    def begin_run(self, run_id: str) -> None: ...
    def request_cancel(self, run_id: str, reason: str) -> None: ...
    def cleanup_receipt(self, run_id: str) -> CancellationReceipt: ...


class ResearchServiceUnavailable(RuntimeError):
    def __init__(self, code, status=None):
        self.code, self.status = code, status
        super().__init__(code)


class ResearchService:
    """An explicitly injected lifecycle; no production cancellation is invented."""

    def __init__(self, controller: ResearchController, loop: ResearchLoop, *,
                 cancellation: OwnedResearchCancellation | None = None,
                 readiness: Callable[[], dict] | None = None,
                 max_cycles: int | None = None, join_timeout_seconds: float = 5):
        if loop.controller is not controller:
            raise ValueError("research_service_controller_mismatch")
        if (type(join_timeout_seconds) not in (int, float) or not math.isfinite(join_timeout_seconds)
                or not 0 < join_timeout_seconds <= 30):
            raise ValueError("research_service_join_timeout_invalid")
        if max_cycles is not None and (type(max_cycles) is not int or max_cycles < 1):
            raise ValueError("research_service_cycle_bound_invalid")
        self.controller, self.loop, self.cancellation = controller, loop, cancellation
        self.preflight = readiness
        self.max_cycles, self.join_timeout_seconds = max_cycles, float(join_timeout_seconds)
        self._owner = uuid4().hex
        self._lock = RLock()
        self._stop = Event()
        self._thread = None
        self._run_id = None
        self._stop_action = None
        self._closed = False
        self._configuration = self._configuration_bytes()
        with controller._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS research_service (id INTEGER PRIMARY KEY CHECK(id=1), "
                       "owner TEXT, owner_pid INTEGER, run_id TEXT, state TEXT NOT NULL, reason TEXT NOT NULL, "
                       "cleanup_verified INTEGER, cancellation_receipt TEXT, started_at TEXT, finished_at TEXT)")
            db.execute("INSERT OR IGNORE INTO research_service(id,state,reason) VALUES(1,'idle','ready')")
            db.execute("CREATE TABLE IF NOT EXISTS research_service_events (id INTEGER PRIMARY KEY, "
                       "at TEXT NOT NULL, run_id TEXT, code TEXT NOT NULL, details TEXT NOT NULL)")

    def _configuration_bytes(self):
        callback = self.cancellation
        boundary = getattr(callback, "boundary", None)
        return json.dumps({"controller_path": str(self.controller.path.absolute()),
            "controller_identity": id(self.controller), "loop_identity": id(self.loop),
            "loop_controller_identity": id(self.loop.controller), "callback_identity": id(callback),
            "callback_controller_identity": id(getattr(callback, "controller", None)),
            "callback_fingerprint": getattr(callback, "fingerprint", None),
            "boundary": boundary.__dict__ if isinstance(boundary, CancellationBoundary) else None,
            "preflight_identity": id(self.preflight), "max_cycles": self.max_cycles,
            "join_timeout_seconds": self.join_timeout_seconds}, sort_keys=True, separators=(",", ":"))

    def readiness(self):
        """Pure trusted wiring preflight; no SQLite or provider execution."""
        callback = self.cancellation
        connected = (getattr(callback, "controller", None) is self.controller
            and isinstance(getattr(callback, "boundary", None), CancellationBoundary)
            and isinstance(getattr(callback, "fingerprint", None), str)
            and re.fullmatch(r"[0-9a-f]{64}", callback.fingerprint) is not None
            and all(callable(getattr(callback, name, None)) for name in (
                "readiness", "begin_run", "request_cancel", "cleanup_receipt")))
        reason = "ready"
        if self._closed:
            reason = "research_service_closed"
        elif not self.controller.execution_enabled or not self.loop.execution_enabled:
            reason = "execution_paused"
        elif self._configuration_bytes() != self._configuration:
            reason = "research_service_configuration_changed"
        elif not connected:
            reason = "research_cancellation_not_connected"
        elif self.controller.planner is None or self.controller.runner is None:
            reason = "research_provider_not_connected"
        elif any(getattr(provider, "execution_enabled", None) is False
                 for provider in (self.controller.planner, self.controller.runner)):
            reason = "research_provider_not_ready"
        else:
            probes = [callback.readiness]
            if self.preflight is not None:
                probes.append(self.preflight)
            runner_probe = getattr(self.controller.runner, "readiness", None)
            if runner_probe is not None:
                probes.append(runner_probe)
            for probe in probes:
                try:
                    result = probe() if callable(probe) else None
                except Exception:
                    result = None
                if type(result) is not dict or result.get("ready") is not True:
                    reason = "research_provider_not_ready"
                    break
        return {"ready": reason == "ready", "reason": reason,
                "cancellation_connected": connected,
                "configuration_fingerprint": hashlib.sha256(self._configuration.encode()).hexdigest()}

    def _event(self, db, code, **details):
        db.execute("INSERT INTO research_service_events(at,run_id,code,details) VALUES(?,?,?,?)",
                   (_now(), self._run_id, code, json.dumps(details, sort_keys=True)))

    def status(self):
        result = self.controller.status()
        with self._lock:
            alive = self._thread is not None and self._thread.is_alive()
            with self.controller._db() as db:
                row = dict(db.execute("SELECT * FROM research_service WHERE id=1").fetchone())
                controller = db.execute("SELECT lease_owner,safety_hold FROM controller WHERE id=1").fetchone()
                events = db.execute("SELECT at,run_id,code,details FROM research_service_events ORDER BY id DESC LIMIT 25").fetchall()
            wiring = self.readiness()
            persistent_hold = row["owner"] is not None and row["owner"] != self._owner
            can_start = (wiring["ready"] and not alive and row["owner"] is None
                         and row["state"] != "blocked" and not controller["lease_owner"] and not controller["safety_hold"])
            result["service"] = {"connected": True, **wiring, "readiness_reason": wiring["reason"], "state": row["state"], "reason": row["reason"],
                "worker_alive": alive, "run_id": row["run_id"], "closed": self._closed,
                "cleanup_verified": bool(row["cleanup_verified"]) if row["cleanup_verified"] is not None and not alive else None,
                "reconciliation_required": persistent_hold or row["state"] == "blocked" or bool(controller["safety_hold"]),
                "events": [{"at": item["at"], "run_id": item["run_id"], "code": item["code"],
                            "details": json.loads(item["details"])} for item in reversed(events)],
                "controls": {"start": can_start, "resume": can_start,
                             "pause": alive, "cancel": alive}}
        return result

    def control(self, action):
        if action in {"start", "resume"}:
            return self.start()
        if action in {"pause", "cancel"}:
            return self.stop(action)
        raise ValueError("unknown_control_action")

    def start(self):
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return self.status()  # Duplicate start never creates another worker/cycle.
            wiring = self.readiness()
            if not wiring["ready"]:
                raise ResearchServiceUnavailable(wiring["reason"], self.status())
            run_id = uuid4().hex
            with self.controller._db() as db:
                row = db.execute("SELECT * FROM research_service WHERE id=1").fetchone()
                core = db.execute("SELECT lease_owner,safety_hold FROM controller WHERE id=1").fetchone()
                if row["owner"] is not None or row["state"] == "blocked" or core["lease_owner"] or core["safety_hold"]:
                    raise ResearchServiceUnavailable("research_reconciliation_required")
                self._run_id = run_id
                db.execute("UPDATE research_service SET owner=?,owner_pid=?,run_id=?,state='starting',reason='start_requested',"
                           "cleanup_verified=NULL,cancellation_receipt=NULL,started_at=?,finished_at=NULL WHERE id=1",
                           (self._owner, os.getpid(), run_id, _now()))
                self._event(db, "service_start_requested")
            try:
                self.cancellation.begin_run(run_id)
                current = self.controller.control("start")
                if current["state"] == "blocked":
                    raise ResearchServiceUnavailable("research_reconciliation_required")
                self._stop = Event()
                self._stop_action = None
                worker = Thread(target=self._run_owned, args=(run_id,),
                                name="mnc-research-" + run_id, daemon=False)
                self._thread = worker
                worker.start()
            except BaseException:
                self._hold("research_dispatch_failed")
                raise
            return self.status()

    def _receipt(self, run_id):
        try:
            value = self.cancellation.cleanup_receipt(run_id)
            if isinstance(value, CancellationReceipt) and value.run_id == run_id:
                return value
        except Exception:
            pass
        return CancellationReceipt(run_id=run_id, cleanup_verified=None,
                                   remaining_owned_resources=None, evidence_ref="service:cleanup_unverified")

    def _hold(self, reason):
        with self.controller._db() as db:
            db.execute("UPDATE research_service SET state='blocked',reason=?,cleanup_verified=NULL WHERE id=1 AND owner=?",
                       (reason, self._owner))
            db.execute("UPDATE controller SET user_paused=1,safety_hold=COALESCE(safety_hold,?) WHERE id=1", (reason,))
            self.controller._set(db, "blocked", "paused", reason)
            self._event(db, reason)

    def _run_owned(self, run_id):
        failure = None
        try:
            with self.controller._db() as db:
                db.execute("UPDATE research_service SET state='running',reason='loop_running' WHERE id=1 AND owner=? AND run_id=?",
                           (self._owner, run_id))
            self.loop.run(max_cycles=self.max_cycles, stop=self._stop)
        except BaseException:
            failure = "research_worker_failed"
        finally:
            receipt = self._receipt(run_id)
            with self._lock:
                if failure or receipt.cleanup_verified is not True:
                    self._hold(failure or "research_service_cleanup_unverified")
                with self.controller._db() as db:
                    row = db.execute("SELECT state,reason FROM research_service WHERE id=1").fetchone()
                    blocked = row["state"] == "blocked"
                    state = "blocked" if blocked else "cancelled" if self._stop_action == "cancel" else "paused" if self._stop.is_set() else "stopped"
                    reason = failure or ("research_service_cleanup_unverified" if receipt.cleanup_verified is not True else
                        "user_cancelled" if self._stop_action == "cancel" else "user_paused" if self._stop.is_set() else "loop_finished")
                    if blocked and not failure:
                        reason = row["reason"]
                    db.execute("UPDATE research_service SET state=?,reason=?,cleanup_verified=?,cancellation_receipt=?,finished_at=?,"
                               "owner=CASE WHEN ? THEN NULL ELSE owner END WHERE id=1 AND owner=? AND run_id=?",
                               (state, reason, int(receipt.cleanup_verified) if type(receipt.cleanup_verified) is bool else None,
                                json.dumps(receipt.__dict__, sort_keys=True), _now(), not blocked and receipt.cleanup_verified is True,
                                self._owner, run_id))
                    self._event(db, "service_worker_finished", state=state, cleanup_verified=receipt.cleanup_verified,
                                receipt_ref=receipt.evidence_ref)

    def stop(self, action="pause"):
        if action not in {"pause", "cancel", "shutdown"}:
            raise ValueError("unknown_control_action")
        with self._lock:
            self._stop_action = "pause" if action == "shutdown" else action
            self._stop.set()
            self.controller.control("pause")
            worker, run_id = self._thread, self._run_id
            alive = worker is not None and worker.is_alive()
            if alive:
                with self.controller._db() as db:
                    db.execute("UPDATE research_service SET state='stopping',reason='cancel_requested' WHERE id=1 AND owner=?",
                               (self._owner,))
                    self._event(db, "service_cancel_requested", action=action)
        if not alive:
            return self.status()
        try:
            self.cancellation.request_cancel(run_id, action)
        except Exception:
            self._hold("research_cancel_request_failed")
        if worker is current_thread():
            self._hold("research_self_join_forbidden")
        else:
            worker.join(timeout=self.join_timeout_seconds)
        if worker.is_alive():
            self._hold("research_cancellation_timeout")
            raise ResearchServiceUnavailable("research_cancellation_timeout", self.status())
        receipt = self._receipt(run_id)
        if receipt.cleanup_verified is not True:
            self._hold("research_service_cleanup_unverified")
            raise ResearchServiceUnavailable("research_service_cleanup_unverified", self.status())
        return self.status()

    def shutdown(self):
        self._closed = True
        status = self.stop("shutdown")
        if status["service"]["run_id"] is not None and status["service"]["cleanup_verified"] is not True:
            raise ResearchServiceUnavailable("research_service_cleanup_unverified", status)
        return status
