"""Durable, opt-in research orchestration; no model or process implementation.

``cycle`` executes at most one explicitly connected planner/runner iteration. The
default cannot execute. Adapters must report actual token usage and verify cleanup;
an unknown value stops progression rather than being recorded as zero.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from typing import Any, Literal, Mapping, Protocol
from uuid import uuid4


class ExecutionPaused(RuntimeError):
    """Execution is disabled or the user has paused this controller."""


class ProviderFailure(RuntimeError):
    """A provider's sanitized failure with separately verified usage/cleanup."""

    def __init__(self, code: str, *, consumed_tokens: int | None = None,
                 cleanup_verified: bool | None = None, receipt_path: Path | None = None):
        if not isinstance(code, str) or not code or len(code) > 120 or any(
            character not in "abcdefghijklmnopqrstuvwxyz0123456789_" for character in code
        ):
            raise ValueError("A fixed provider error code is required")
        if consumed_tokens is not None and (type(consumed_tokens) is not int or consumed_tokens < 0):
            raise ValueError("Provider usage must be a reported nonnegative integer or unknown")
        if cleanup_verified is not None and type(cleanup_verified) is not bool:
            raise ValueError("Cleanup must be verified, failed or unknown")
        self.code = code
        self.consumed_tokens = consumed_tokens
        self.cleanup_verified = cleanup_verified
        self.receipt_path = Path(receipt_path) if receipt_path is not None else None
        super().__init__(code)


@dataclass(frozen=True, kw_only=True)
class CandidatePlan:
    name: str
    hypothesis: str
    evidence: tuple[str, ...]
    new_inputs: tuple[str, ...]
    method_fingerprint: str
    implementation_fingerprint: str
    data_fingerprint: str
    evaluation_contract_fingerprint: str
    split_role: str = "DEV"
    consumed_tokens: int | None = None
    proposal_id: str | None = None

    @property
    def identity(self) -> str:
        # Human-readable names and path aliases must not bypass deduplication.
        payload = [self.data_fingerprint, self.method_fingerprint,
                   self.implementation_fingerprint,
                   self.evaluation_contract_fingerprint, self.split_role]
        return hashlib.sha256(_json(payload).encode()).hexdigest()


@dataclass(frozen=True, kw_only=True)
class ExperimentResult:
    status: Literal["completed", "failed"]
    consumed_tokens: int | None
    cleanup_verified: bool
    metrics: Mapping[str, int | float] | None = None
    failure_fingerprint: str | None = None


class PlanningProvider(Protocol):
    def __call__(self, context: Mapping[str, Any]) -> CandidatePlan: ...


class ExperimentRunner(Protocol):
    def __call__(self, plan: CandidatePlan) -> ExperimentResult: ...


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _usage(value: Any) -> bool:
    return type(value) is int and value >= 0


def _metrics(raw: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise ValueError("metrics_missing")
    values = {key.lower(): value for key, value in raw.items()}
    if len(values) != len(raw):
        raise ValueError("duplicate_metric_key")
    counts = {"tp", "fn", "fp", "tn"}
    optional = {"location_recall", "location_precision", "type_macro_f1", "mean_iou"}
    if not counts <= values.keys() or values.keys() - counts - optional:
        raise ValueError("invalid_metric_keys")
    for key in counts:
        if type(values[key]) is not int or values[key] < 0:
            raise ValueError("invalid_metric_count")
    for key in values.keys() - counts:
        value = values[key]
        if isinstance(value, bool) or not isinstance(value, (float, int)):
            raise ValueError("invalid_metric_ratio")
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("invalid_metric_ratio")
    tp, fn, fp, tn = (values[key] for key in ("tp", "fn", "fp", "tn"))
    values.update({
        "recall": tp / (tp + fn) if tp + fn else None,
        "false_positive_rate": fp / (fp + tn) if fp + tn else None,
        "precision": tp / (tp + fp) if tp + fp else None,
        "f1": 2 * tp / (2 * tp + fn + fp) if 2 * tp + fn + fp else None,
    })
    return values


class ResearchController:
    """A persistent functional core, without threads, subprocesses, or AI defaults.

    Fingerprints supplied by adapters must identify content, not mutable filenames.
    The evaluation contract is pinned on the first valid plan. A persisted lease
    is never stolen automatically: an interrupted runner requires reconciliation
    of its usage and resource cleanup before a future worker can recover it.
    """

    def __init__(self, root: Path, execution_enabled: bool = False,
                 planner: PlanningProvider | None = None,
                 runner: ExperimentRunner | None = None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "research.sqlite3"
        self.execution_enabled = execution_enabled
        self.planner = planner
        self.runner = runner
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS controller (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    state TEXT NOT NULL, phase TEXT NOT NULL, reason TEXT NOT NULL,
                    user_paused INTEGER NOT NULL DEFAULT 0,
                    tokens_used INTEGER NOT NULL DEFAULT 0,
                    contract_fingerprint TEXT,
                    safety_hold TEXT,
                    lease_owner TEXT, lease_epoch INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS experiments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    identity TEXT NOT NULL UNIQUE, plan TEXT NOT NULL,
                    status TEXT NOT NULL, result TEXT,
                    created_at TEXT NOT NULL, finished_at TEXT
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    at TEXT NOT NULL, phase TEXT NOT NULL, code TEXT NOT NULL,
                    experiment_id INTEGER, details TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS usage_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    at TEXT NOT NULL, phase TEXT NOT NULL,
                    experiment_id INTEGER, consumed_tokens INTEGER,
                    usage_status TEXT NOT NULL
                );
            """)
            db.execute("INSERT OR IGNORE INTO controller (id,state,phase,reason) "
                       "VALUES (1,'idle','idle','ready')")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _event(self, db, phase: str, code: str, experiment_id=None, **details):
        db.execute("INSERT INTO events (at,phase,code,experiment_id,details) "
                   "VALUES (?,?,?,?,?)",
                   (_now(), phase, code, experiment_id, _json(details)))

    def _set(self, db, state: str, phase: str, reason: str):
        db.execute("UPDATE controller SET state=?,phase=?,reason=? WHERE id=1",
                   (state, phase, reason))

    def _record_usage(self, db, phase: str, value: Any, experiment_id=None):
        valid = _usage(value)
        db.execute("INSERT INTO usage_ledger "
                   "(at,phase,experiment_id,consumed_tokens,usage_status) VALUES (?,?,?,?,?)",
                   (_now(), phase, experiment_id, value if valid else None,
                    "reported" if valid else "unknown" if value is None else "invalid"))
        if valid:
            db.execute("UPDATE controller SET tokens_used=tokens_used+? WHERE id=1", (value,))

    def _blocked(self, db, reason: str, phase: str, experiment_id=None):
        if reason in {"cleanup_unverified", "runner_usage_unknown", "invalid_token_usage",
                      "runner_exception", "planner_exception", "planner_usage_unknown"}:
            db.execute("UPDATE controller SET safety_hold=? WHERE id=1", (reason,))
        self._set(db, "blocked", phase, reason)
        self._event(db, phase, reason, experiment_id)

    def status(self) -> dict[str, Any]:
        with self._db() as db:
            state = dict(db.execute("SELECT * FROM controller WHERE id=1").fetchone())
            rows = db.execute("SELECT * FROM experiments ORDER BY id").fetchall()
            events = db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 50").fetchall()
        effective_state = state["state"]
        phase, reason = state["phase"], state["reason"]
        if not self.execution_enabled:
            effective_state, phase, reason = "paused", "paused", "execution_paused"
        result = {
            "state": effective_state, "phase": phase, "reason": reason,
            "experiment_count": sum(row["status"] != "prepared" for row in rows),
            "completed_count": sum(row["status"] == "completed" for row in rows),
            "tokens_used": state["tokens_used"],
            "best_metrics": self._best(rows),
            "events": [{"id": e["id"], "at": e["at"], "phase": e["phase"],
                        "code": e["code"], "experiment_id": e["experiment_id"],
                        "details": json.loads(e["details"])} for e in reversed(events)],
        }
        pending = next((row for row in reversed(rows)
                        if row["status"] in ("prepared", "running")), None)
        if pending:
            result["pending_plan"] = {"experiment_id": pending["id"],
                                      **json.loads(pending["plan"])}
        return result

    @staticmethod
    def _best(rows) -> dict[str, Any]:
        # Preserve trade-offs. There is no invented combined score or pass threshold.
        candidates = []
        for row in rows:
            if row["status"] != "completed":
                continue
            plan, result = json.loads(row["plan"]), json.loads(row["result"])
            candidates.append({"experiment_id": row["id"], "plan_name": plan["name"],
                               "data_fingerprint": plan["data_fingerprint"],
                               "metrics": result["metrics"]})
        front = []
        for candidate in candidates:
            values = candidate["metrics"]
            dims = ["recall", "false_positive_rate", "location_recall",
                    "location_precision", "type_macro_f1", "mean_iou"]
            dims = [key for key in dims if values.get(key) is not None]
            dominated = False
            for other in candidates:
                if other is candidate or other["data_fingerprint"] != candidate["data_fingerprint"]:
                    continue
                scores = other["metrics"]
                if not dims or any(scores.get(key) is None for key in dims):
                    continue
                def score(source, key):
                    return -source[key] if key == "false_positive_rate" else source[key]
                if (all(score(scores, key) >= score(values, key) for key in dims)
                        and any(score(scores, key) > score(values, key) for key in dims)):
                    dominated = True
                    break
            if not dominated:
                front.append(candidate)
        return {"candidates": front} if front else {}

    def control(self, action: Literal["start", "pause"]) -> dict[str, Any]:
        if action not in ("start", "pause"):
            raise ValueError("unknown_control_action")
        if action == "start" and not self.execution_enabled:
            raise ExecutionPaused("작업 실행이 보류되어 있습니다.")
        with self._db() as db:
            row = db.execute("SELECT * FROM controller WHERE id=1").fetchone()
            if action == "pause":
                db.execute("UPDATE controller SET user_paused=1 WHERE id=1")
                # A synchronous adapter must finish/clean up before the lease is released.
                self._set(db, "paused", row["phase"] if row["lease_owner"] else "paused",
                          "pause_requested" if row["lease_owner"] else "user_paused")
                self._event(db, row["phase"], "user_paused")
            elif row["lease_owner"]:
                # Neither another process nor a duplicate start may steal a lease.
                self._event(db, row["phase"], "cycle_already_active")
            else:
                db.execute("UPDATE controller SET user_paused=0 WHERE id=1")
                if row["safety_hold"]:
                    self._set(db, "blocked", row["phase"], row["safety_hold"])
                    self._event(db, row["phase"], "reconciliation_required")
                elif self.planner is None:
                    self._blocked(db, "planner_not_connected", "planning")
                elif self.runner is None:
                    self._blocked(db, "runner_not_connected", "experiment")
                elif not self._runner_ready():
                    self._blocked(db, "runner_not_ready", "experiment")
                else:
                    self._set(db, "idle", "idle", "ready")
                    self._event(db, "idle", "start_requested")
        return self.status()

    def _runner_ready(self) -> bool:
        """Ask optional pure wiring preflight before any paid planning call."""
        if self.runner is None:
            return False
        probe = getattr(self.runner, "readiness", None)
        if probe is None:
            return True  # Explicit legacy/test runner, with no nested providers.
        if not callable(probe):
            return False
        try:
            result = probe()
            return type(result) is dict and result.get("ready") is True
        except Exception:
            return False

    def _validate_plan(self, plan: CandidatePlan, db):
        if plan.split_role != "DEV":
            raise ValueError("protected_evaluation_split")
        for key in ("name", "hypothesis", "method_fingerprint", "implementation_fingerprint",
                    "data_fingerprint", "evaluation_contract_fingerprint"):
            if not isinstance(getattr(plan, key), str) or not getattr(plan, key).strip():
                raise ValueError("plan_field_missing")
        if (not isinstance(plan.evidence, (tuple, list)) or not plan.evidence
                or not all(isinstance(v, str) and v.strip() for v in plan.evidence)):
            raise ValueError("plan_evidence_missing")
        if (not isinstance(plan.new_inputs, (tuple, list)) or not plan.new_inputs
                or not all(isinstance(v, str) and v.strip() for v in plan.new_inputs)):
            raise ValueError("plan_inputs_missing")
        pinned = db.execute("SELECT contract_fingerprint FROM controller WHERE id=1").fetchone()[0]
        if pinned and pinned != plan.evaluation_contract_fingerprint:
            raise ValueError("protected_evaluation_contract")
        if db.execute("SELECT 1 FROM experiments WHERE identity=?", (plan.identity,)).fetchone():
            raise ValueError("duplicate_experiment")

    def cycle(self) -> dict[str, Any]:
        """Run one opt-in iteration. No background loop is started by this method."""
        if not self.execution_enabled:
            raise ExecutionPaused("작업 실행이 보류되어 있습니다.")
        owner = uuid4().hex
        acquired = False
        with self._db() as db:
            row = db.execute("SELECT * FROM controller WHERE id=1").fetchone()
            if row["user_paused"]:
                raise ExecutionPaused("사용자가 작업을 일시 중지했습니다.")
            if row["lease_owner"] or row["state"] == "blocked" or row["safety_hold"]:
                pass
            elif self.planner is None:
                self._blocked(db, "planner_not_connected", "planning")
            elif self.runner is None:
                self._blocked(db, "runner_not_connected", "experiment")
            elif not self._runner_ready():
                self._blocked(db, "runner_not_ready", "experiment")
            else:
                db.execute("UPDATE controller SET lease_owner=?,lease_epoch=lease_epoch+1 "
                           "WHERE id=1 AND lease_owner IS NULL", (owner,))
                self._set(db, "running", "planning", "cycle_in_progress")
                acquired = True
        if not acquired:
            return self.status()
        try:
            return self._cycle_owned()
        finally:
            with self._db() as db:
                db.execute("UPDATE controller SET lease_owner=NULL WHERE id=1 AND lease_owner=?",
                           (owner,))

    step = cycle

    def _planning_context(self) -> dict[str, Any]:
        """Send bounded summaries while retaining the complete durable ledger.

        This removes repeated historical payloads, not an adapter's reasoning
        budget. Deduplication still queries every persisted experiment.
        """
        limit = 12
        context = self.status()
        with self._db() as db:
            context["evaluation_contract_fingerprint"] = db.execute(
                "SELECT contract_fingerprint FROM controller WHERE id=1").fetchone()[0]
            rows = db.execute("SELECT id,identity,status,result,plan FROM experiments "
                              "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            experiment_total = db.execute("SELECT COUNT(*) FROM experiments").fetchone()[0]
            event_total = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            usage_counts = dict(db.execute(
                "SELECT usage_status,COUNT(*) FROM usage_ledger GROUP BY usage_status").fetchall())
        context["prior_experiments"] = [
            {"experiment_id": row["id"], "identity": row["identity"],
             "status": row["status"],
             "outcome": json.loads(row["result"]) if row["result"] else None}
            for row in reversed(rows)]
        # Keep the actual prior method available, instead of asking the planner
        # to interpret an opaque hash or rediscover failed changes. This is a
        # bounded projection of registered records, never a replay of chat/logs.
        from .planning import CodexPlanningProvider
        for item, row in zip(context["prior_experiments"], reversed(rows)):
            plan = CandidatePlan(**json.loads(row["plan"]))
            item["registered_plan"] = {"name": plan.name, "hypothesis": plan.hypothesis,
                                       "method_fingerprint": plan.method_fingerprint}
            if isinstance(self.planner, CodexPlanningProvider):
                try:
                    item["registered_plan"]["method"] = self.planner.resolve(plan).method.model_dump(mode="json")
                except (ValueError, OSError, sqlite3.Error):
                    raise ProviderFailure("planning_archive_unverifiable", consumed_tokens=0,
                                          cleanup_verified=True) from None
        context["events"] = context["events"][-limit:]
        candidates = context["best_metrics"].get("candidates", [])
        candidate_total = len(candidates)
        if candidate_total > limit:
            # Sample the full frontier deterministically; preserve early and
            # recent alternatives instead of promoting a made-up single score.
            candidates = [candidates[index * (candidate_total - 1) // (limit - 1)]
                          for index in range(limit)]
        if candidates:
            context["best_metrics"] = {"candidates": candidates}
        context["context_window"] = {
            "limit_per_section": limit,
            **{section: {"total": total, "included": included, "omitted": total - included}
               for section, total, included in (
                ("prior_experiments", experiment_total, len(rows)),
                ("events", event_total, len(context["events"])),
                ("best_candidates", candidate_total, len(candidates)),
            )},
        }
        context["ledger"] = {
            "storage": "sqlite", "path": str(self.path),
            "experiment_records": experiment_total,
            "usage_records": sum(usage_counts.values()),
            "reported_tokens": context["tokens_used"],
            "unknown_usage_records": usage_counts.get("unknown", 0),
            "invalid_usage_records": usage_counts.get("invalid", 0),
        }
        return context

    def _cycle_owned(self) -> dict[str, Any]:
        with self._db() as db:
            pending = db.execute("SELECT * FROM experiments WHERE status='prepared' "
                                 "ORDER BY id LIMIT 1").fetchone()
        if pending:
            plan = CandidatePlan(**json.loads(pending["plan"]))
            experiment_id = pending["id"]
        else:
            provider_started = False
            try:
                context = self._planning_context()
                provider_started = True
                plan = self.planner(context)
            except BaseException as error:
                with self._db() as db:
                    failure = error if isinstance(error, ProviderFailure) else (
                        ProviderFailure("planning_context_invalid", consumed_tokens=0, cleanup_verified=True)
                        if not provider_started else None)
                    self._record_usage(db, "planning", failure.consumed_tokens if failure else None)
                    self._blocked(db, "planner_exception", "planning")
                    self._event(db, "planning", "adapter_exception", error_type=type(error).__name__,
                                **({"provider_code": failure.code,
                                    "cleanup_verified": failure.cleanup_verified,
                                    "receipt_path": str(failure.receipt_path) if failure.receipt_path else None}
                                   if failure else {}))
                if not isinstance(error, Exception):
                    raise
                return self.status()
            with self._db() as db:
                usage = plan.consumed_tokens if isinstance(plan, CandidatePlan) else None
                self._record_usage(db, "planning", usage)
                if not _usage(usage):
                    self._blocked(db, "planner_usage_unknown" if usage is None
                                  else "invalid_token_usage", "planning")
                else:
                    try:
                        self._validate_plan(plan, db)
                    except ValueError as error:
                        self._blocked(db, str(error), "planning")
                    else:
                        db.execute("UPDATE controller SET contract_fingerprint=? WHERE id=1",
                                   (plan.evaluation_contract_fingerprint,))
                        cursor = db.execute("INSERT INTO experiments "
                                            "(identity,plan,status,created_at) VALUES (?,?,'prepared',?)",
                                            (plan.identity, _json(asdict(plan)), _now()))
                        experiment_id = cursor.lastrowid
                        self._event(db, "planning", "plan_accepted", experiment_id,
                                    identity=plan.identity)
                blocked = db.execute("SELECT state FROM controller WHERE id=1").fetchone()[0] == "blocked"
            if blocked:
                return self.status()
        with self._db() as db:
            if db.execute("SELECT user_paused FROM controller WHERE id=1").fetchone()[0]:
                self._set(db, "paused", "paused", "user_paused")
                paused = True
            else:
                paused = False
                db.execute("UPDATE experiments SET status='running' WHERE id=?", (experiment_id,))
                self._set(db, "running", "experiment", "experiment_in_progress")
                self._event(db, "experiment", "experiment_started", experiment_id)
        if paused:
            return self.status()
        try:
            outcome = self.runner(plan)
        except BaseException as error:
            with self._db() as db:
                failure = error if isinstance(error, ProviderFailure) else None
                usage = failure.consumed_tokens if failure else None
                self._record_usage(db, "experiment", usage, experiment_id)
                db.execute("UPDATE experiments SET status='failed',result=?,finished_at=? WHERE id=?",
                           (_json({"status": "failed", "cleanup_verified": failure.cleanup_verified if failure else None,
                                   "consumed_tokens": usage,
                                   "failure_fingerprint": failure.code if failure else "adapter_exception",
                                   "receipt_path": str(failure.receipt_path) if failure and failure.receipt_path else None,
                                   "error_type": type(error).__name__}), _now(), experiment_id))
                self._blocked(db, "runner_exception", "experiment", experiment_id)
            if not isinstance(error, Exception):
                raise
            return self.status()
        with self._db() as db:
            usage = outcome.consumed_tokens if isinstance(outcome, ExperimentResult) else None
            self._record_usage(db, "experiment", usage, experiment_id)
            reason, metrics = None, None
            if not _usage(usage):
                reason = "runner_usage_unknown" if usage is None else "invalid_token_usage"
            elif outcome.cleanup_verified is not True:
                reason = "cleanup_unverified"
            elif outcome.status == "completed":
                try:
                    metrics = _metrics(outcome.metrics)
                except (ValueError, TypeError, AttributeError):
                    reason = "invalid_result_metrics"
            elif (outcome.status != "failed"
                  or not isinstance(outcome.failure_fingerprint, str)
                  or not outcome.failure_fingerprint.strip()):
                reason = "invalid_result_status"
            result = {
                "status": "failed" if reason else outcome.status,
                "consumed_tokens": usage if _usage(usage) else None,
                "cleanup_verified": (outcome.cleanup_verified
                                     if isinstance(outcome, ExperimentResult)
                                     and type(outcome.cleanup_verified) is bool else None),
                "failure_fingerprint": (reason or outcome.failure_fingerprint)
                if isinstance(outcome, ExperimentResult)
                and isinstance(outcome.failure_fingerprint, (str, type(None))) else reason,
                "metrics": metrics,
            }
            db.execute("UPDATE experiments SET status=?,result=?,finished_at=? WHERE id=?",
                       (result["status"], _json(result), _now(), experiment_id))
            if reason:
                self._blocked(db, reason, "experiment", experiment_id)
            else:
                paused = db.execute("SELECT user_paused FROM controller WHERE id=1").fetchone()[0]
                self._set(db, "paused" if paused else "idle", "paused" if paused else "idle",
                          "user_paused" if paused else "iteration_completed"
                          if outcome.status == "completed" else "experiment_failed")
                self._event(db, "experiment", result["status"], experiment_id)
        return self.status()
