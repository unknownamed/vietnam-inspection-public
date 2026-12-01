"""Continue reviewed development batches using the existing phase handoff.

Application ports supply qualified existing runners and fresh resource evidence.
This module never imports generated code, runs a shell, claims a GPU, kills a
process, or promotes a model. A preparation port may use the existing bounded
planning/coding pipeline; its output must pass the same registration as manual
preparation. There is no automatic retry or per-step human approval gate.
"""
from dataclasses import dataclass
from collections import deque
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Callable
import hashlib
import json
import math
import os
import re
import time

from .reviewed_phase_handoff_v1 import Phase, check_receipt, pin, run_phases
from .development_agent_policy_v1 import AgentSelection


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False,
                                    separators=(",", ":")).encode()).hexdigest()


def _write(path, value):
    with Path(path).open("x", encoding="utf8") as handle:
        json.dump(value, handle, ensure_ascii=False, allow_nan=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())


def _pins(refs):
    if not refs:
        raise ValueError("qualified_source_and_input_evidence_required")
    for ref in refs:
        if pin(ref["path"]) != ref:
            raise ValueError("reviewed_input_or_source_changed")


@dataclass(frozen=True)
class Resources:
    """Safe TOTAL session envelope, including our active reservations.

    The observer derives this from fresh free capacity + measured owned use,
    minus host reserve and external contention. Do not pass raw free memory:
    that would subtract our active use twice. Keys identify host/GPU/IO scope,
    e.g. local.cpu, local.ram_bytes, lab.ram_bytes, lab.gpu3.vram_bytes.
    Local and lab protection are evaluated separately by the observing port.
    """
    sampled_monotonic: float
    safe_total: dict[str, int]
    protection_verified: bool
    ownership_verified: bool
    evidence: dict


@dataclass(frozen=True)
class ReviewedWork:
    id: str
    track: str
    stage: str
    # Content identity covers recipe, exact input subset, checkpoint, frozen
    # evaluation contract and stage. IDs/path aliases cannot authorize a replay.
    identity: str
    after: tuple[str, ...]
    demand: dict[str, int]
    source_pins: tuple[dict, ...]
    input_pins: tuple[dict, ...]
    qualification: dict
    expected_receipt: dict
    readiness: Callable[[], tuple[bool, str]]
    execute: Callable[[Event], dict]
    # Exclusive resume claim for a checkpoint+resume position (not for read-only
    # inference from shared weights). Different resumes get different keys.
    checkpoint_resume_key: str | None = None
    helper_selection: AgentSelection | None = None
    helper_message: str | None = None
    execute_helper: Callable[[Event, dict], dict] | None = None


@dataclass(frozen=True)
class Prepared:
    work: tuple[ReviewedWork, ...] = ()
    # Specific missing inputs/actions, not "wait for publication/UI".
    blockers: tuple[str, ...] = ()
    finished: bool = False


class ReviewedDevelopmentLoop:
    """A small application binding over run_phases, with explicit helper ports.

    prepare(completed_receipts) is called after a batch, or when revision()
    changes. It must return registered/frozen work only. An unchanged empty
    queue does not repeatedly invoke planning or revalidate old datasets.
    observer(reserved) must check current aggregate host load, exact project
    ownership and protection. Each runner retains its existing in-flight guard
    and cooperative STOP/owned cleanup. No resource lease is released until a
    qualified receipt arrives. An uncertain crash requires reconciliation;
    permanent claims are never stolen, deleted or retried automatically.
    """
    def __init__(self, root: Path, *, prepare: Callable, observe: Callable,
                 revision: Callable[[], str], port_source_pins: tuple[dict, ...],
                 claim_root: Path | None = None, max_snapshot_age: float = 5,
                 poll_seconds: float = .25, side_conversation: bool = True,
                 supported_agent_profiles: tuple[str, ...] = ()):
        if not all(callable(f) for f in (prepare, observe, revision)):
            raise ValueError("development_ports_not_connected")
        if (not math.isfinite(max_snapshot_age) or max_snapshot_age <= 0
                or not math.isfinite(poll_seconds) or poll_seconds <= 0):
            raise ValueError("positive_observation_timing_required")
        _pins(port_source_pins)
        self.root = Path(root)
        self.claim_root = Path(claim_root) if claim_root else self.root / "claims"
        self.prepare, self.observe, self.revision = prepare, observe, revision
        self.port_source_pins = port_source_pins
        self.max_age, self.poll = max_snapshot_age, poll_seconds
        self.side_conversation, self.supported_agent_profiles = side_conversation, supported_agent_profiles
        self.lock = Lock()
        self.reserved, self.completed, self.running = {}, {}, {}
        # Full resource evidence belongs to the observer's append-only ledger;
        # keep only a bounded recent index here during a long-lived session.
        self.evidence, self.blockers = deque(maxlen=32), ()

    def _event(self, state, **fields):
        row = {"monotonic": time.monotonic(), "state": state, **fields}
        with self.lock:
            with (self.root / "events.jsonl").open("a", encoding="utf8") as handle:
                handle.write(json.dumps(row, allow_nan=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())

    def _snapshot(self):
        # Admission/reservation/observation are serialized. Runners execute
        # outside the lock; unrelated ready CPU/GPU work can actually overlap.
        sample = self.observe(dict(self.reserved))
        if (not isinstance(sample, Resources) or sample.protection_verified is not True
                or sample.ownership_verified is not True
                or not 0 <= time.monotonic() - sample.sampled_monotonic <= self.max_age
                or type(sample.safe_total) is not dict
                or any(not isinstance(k, str) or type(v) is not int or v < 0
                       for k, v in sample.safe_total.items())):
            raise ValueError("current_resource_or_ownership_evidence_unavailable")
        _pins((sample.evidence,))
        if not self.evidence or self.evidence[-1] != sample.evidence:
            self.evidence.append(sample.evidence)
        return sample.safe_total

    def _validate(self, work):
        ids = set()
        if not 1 <= len(work) <= 8:
            raise ValueError("bounded_reviewed_batch_required")
        for item in work:
            if (not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", item.id) or item.id in ids
                    or not set(item.after) <= ids
                    or item.stage not in {"diagnose", "prepare", "validate", "train", "evaluate",
                                          "score", "decide", "record", "product"}
                    or not re.fullmatch(r"[a-f0-9]{64}", item.identity)
                    or not item.demand or any(type(v) is not int or v <= 0 for v in item.demand.values())
                    or item.expected_receipt.get("cleanup_verified") is not True):
                raise ValueError("work_contract_invalid")
            _pins(item.source_pins)
            _pins(item.input_pins)
            check_receipt(item.qualification, {"work_identity": item.identity,
                "validation_passed": True, "data_roles_verified": True,
                "source_pins": list(item.source_pins), "input_pins": list(item.input_pins),
                "demand": item.demand, "expected_receipt": item.expected_receipt,
                "execution_boundary": "existing_owned_runner_or_verified_OS_isolation"})
            if item.checkpoint_resume_key is not None and not re.fullmatch(r"[a-f0-9]{64}", item.checkpoint_resume_key):
                raise ValueError("resume_identity_invalid")
            if item.helper_selection is not None:
                if (self.side_conversation is not False or item.demand.get("helpers.slots") != 1
                        or not callable(item.execute_helper) or not item.helper_message):
                    raise ValueError("helper_dispatch_forbidden_or_unbound")
            elif item.execute_helper is not None:
                raise ValueError("helper_settings_required")
            ids.add(item.id)

    def _phase(self, item):
        def ready():
            _pins(item.source_pins)
            _pins(item.input_pins)
            # Recheck the immutable qualification against mutable caller-owned
            # dictionaries immediately before reserving resources.
            self._validate((ReviewedWork(**{**item.__dict__, "after": ()}),))
            if any((self.claim_root / (key + ".json")).exists() for key in
                   (item.identity, item.checkpoint_resume_key) if key):
                raise ValueError("already_claimed_work_requires_reconciliation_no_retry")
            ok, reason = item.readiness()
            if type(ok) is not bool or not isinstance(reason, str):
                raise ValueError("owned_runner_readiness_contract_invalid")
            if not ok:
                return False, reason
            with self.lock:
                capacity = self._snapshot()
                missing = [k for k, value in item.demand.items()
                           if value + self.reserved.get(k, 0) > capacity.get(k, 0)]
                if missing:
                    return False, "aggregate_capacity:" + ",".join(sorted(missing))
                # Claims survive all failures. Never reclaim a checkpoint after
                # an exception merely because the local parent PID disappeared.
                for key in (item.identity, item.checkpoint_resume_key):
                    if key:
                        _write(self.claim_root / (key + ".json"),
                               {"session": str(self.root), "work": item.id, "pid": os.getpid()})
                for key, value in item.demand.items():
                    self.reserved[key] = self.reserved.get(key, 0) + value
                self.running[item.identity] = item.demand
            return True, "ready"

        def execute(stop):
            self._event("work_started", work=item.id, identity=item.identity, demand=item.demand)
            if item.helper_selection is None:
                ref = item.execute(stop)
            else:
                settings = item.helper_selection.request(task_name=item.id, message=item.helper_message,
                    side_conversation=self.side_conversation, available_slots=1,
                    supported_profiles=self.supported_agent_profiles)
                self._event("helper_settings_requested", work=item.id, settings={
                    k: v for k, v in settings.items() if k != "message"})
                ref = item.execute_helper(stop, settings)
            receipt = check_receipt(ref, item.expected_receipt)
            if item.helper_selection is not None:
                observed = item.helper_selection.confirm(receipt.get("agent_turn_context", {}))
                _write(self.root / (item.identity + "-helper-settings.json"), observed)
                if not observed["settings_verified"]:
                    raise ValueError("actual_helper_settings_not_verified")
            _pins(item.source_pins)
            with self.lock:
                for key, value in item.demand.items():
                    self.reserved[key] -= value
                del self.running[item.identity]
            self._event("owned_completion_verified", work=item.id, receipt=ref)
            return ref

        # Unique token delegates quantitative accounting above. Dependencies,
        # permanent per-phase claims and STOP handling remain in frozen v1.
        return Phase(item.id, item.after, frozenset({item.identity}), ready, execute, item.expected_receipt)

    def run(self, *, max_batches: int, idle_seconds: float | None = 0, stop: Event | None = None):
        if type(max_batches) is not int or not 1 <= max_batches <= 100:
            raise ValueError("finite_development_batch_budget_required")
        if idle_seconds is not None and (not math.isfinite(idle_seconds) or idle_seconds < 0):
            raise ValueError("idle_wait_invalid")
        self.root.mkdir(parents=True, exist_ok=True)
        self.claim_root.mkdir(parents=True, exist_ok=True)
        _write(self.root / "owner.json", {"pid": os.getpid(), "automatic_retry": False})
        stop = stop if stop is not None else Event()
        batches, last_key, idle_since, state = 0, None, time.monotonic(), "budget_complete"
        try:
            while batches < max_batches and not stop.is_set():
                if (self.root / "STOP").exists():
                    stop.set()
                    break
                key = _digest({"revision": self.revision(), "completed": self.completed})
                if key == last_key:
                    if idle_seconds is not None and time.monotonic() - idle_since >= idle_seconds:
                        state = "waiting_for_qualified_work"
                        break
                    stop.wait(self.poll)
                    continue
                _pins(self.port_source_pins)
                prepared = self.prepare(dict(self.completed))
                if not isinstance(prepared, Prepared):
                    raise ValueError("preparation_port_contract_invalid")
                last_key, self.blockers = key, prepared.blockers
                if not prepared.work:
                    self._event("no_ready_work", blockers=list(prepared.blockers))
                    idle_since = time.monotonic()
                    if prepared.finished:
                        state = "prepared_work_complete"
                        break
                    continue
                self._validate(prepared.work)
                monitor_done = Event()

                def monitor():
                    while not monitor_done.wait(self.poll):
                        try:
                            if (self.root / "STOP").exists():
                                stop.set()
                                return
                            with self.lock:
                                capacity = self._snapshot()
                                if any(v > capacity.get(k, 0) for k, v in self.reserved.items()):
                                    raise ValueError("aggregate_capacity_changed")
                        except Exception:
                            self._event("protection_stop_ours_first")
                            stop.set()
                            return

                watcher = Thread(target=monitor, name="reviewed-development-protection", daemon=False)
                watcher.start()
                try:
                    result = run_phases(tuple(self._phase(w) for w in prepared.work),
                                        self.root / ("batch-%03d" % batches), stop=stop,
                                        poll_seconds=self.poll)
                finally:
                    monitor_done.set()
                    watcher.join()
                batches += 1
                if result["state"] != "complete":
                    state = "failed_or_stopped_preserved"
                    break
                for item in prepared.work:
                    self.completed[item.identity] = result["completed"][item.id]
                self._event("batch_complete_next_preparation_without_chat", batch=batches)
        except BaseException as error:
            state = "failed_requires_reconciliation"
            stop.set()
            self._event(state, error_type=type(error).__name__)
            raise
        finally:
            if stop.is_set() and state == "budget_complete":
                state = "stopped"
            _write(self.root / "completion.json", {"state": state, "batches": batches,
                "completed": self.completed, "blockers": list(self.blockers),
                "unverified_reservations": self.reserved if self.running else {},
                "cleanup_verified": not self.running, "automatic_retry": False,
                "resource_observation_evidence": list({r["sha256"]: r for r in self.evidence}.values()),
                "full_independent_ML_cycle_claimed": False})
        return json.loads((self.root / "completion.json").read_bytes())
