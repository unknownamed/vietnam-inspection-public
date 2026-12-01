"""Opt-in proposal → isolated source → validation → training → frozen scoring.

Providers are explicit application-owned adapters. There is no shell, model,
trainer, evaluator or network default, and construction creates no files.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
from typing import Any, Callable, Mapping

from .candidates import (CandidateSnapshot, CandidateStore, SeedSnapshot, SourceChange,
                         _digest, _plain, canonical, inspect_seed, sha256)
from .evaluation import ExpectedCounts
from .planning import PlanProposal
from .research import CandidatePlan, ExecutionPaused, ExperimentResult, ProviderFailure


@dataclass(frozen=True, kw_only=True)
class TokenUsage:
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int | None = None
    reasoning_output_tokens: int | None = None

    def __post_init__(self):
        for value in (self.input_tokens, self.output_tokens):
            if type(value) is not int or value < 0:
                raise ValueError("experiment_usage_invalid")
        for value, total in ((self.cached_input_tokens, self.input_tokens),
                             (self.reasoning_output_tokens, self.output_tokens)):
            if value is not None and (type(value) is not int or not 0 <= value <= total):
                raise ValueError("experiment_usage_invalid")

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True, kw_only=True)
class BuildOutcome:
    changes: tuple[SourceChange, ...]
    usage: TokenUsage | None
    cleanup_verified: bool | None


@dataclass(frozen=True, kw_only=True)
class PhaseOutcome:
    usage: TokenUsage | None
    cleanup_verified: bool | None
    passed: bool = True


@dataclass(frozen=True, kw_only=True)
class ArtifactFile:
    path: Path
    sha256: str

    def __post_init__(self):
        object.__setattr__(self, "path", Path(self.path).absolute())
        if not _digest(self.sha256):
            raise ValueError("training_artifact_pin_invalid")


@dataclass(frozen=True, kw_only=True)
class TrainingArtifact:
    fingerprint: str
    files: tuple[ArtifactFile, ...]

    def __post_init__(self):
        if (not isinstance(self.files, tuple) or not self.files or len(self.files) > 128
                or not all(isinstance(pin, ArtifactFile) for pin in self.files)):
            raise ValueError("training_artifact_invalid")

    def verify(self):
        if (not _digest(self.fingerprint) or not self.files
                or len({str(pin.path).casefold() for pin in self.files}) != len(self.files)):
            raise ValueError("training_artifact_invalid")
        for pin in self.files:
            _plain(pin.path)
            if not pin.path.is_file():
                raise ValueError("training_artifact_changed")
            with pin.path.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if actual != pin.sha256:
                raise ValueError("training_artifact_changed")
        if sha256(canonical(sorted(pin.sha256 for pin in self.files)).encode()) != self.fingerprint:
            raise ValueError("training_artifact_hash_mismatch")


@dataclass(frozen=True, kw_only=True)
class TrainingOutcome(PhaseOutcome):
    artifact: TrainingArtifact | None = None


@dataclass(frozen=True, kw_only=True)
class FrozenEvaluationBinding:
    data_fingerprint: str
    evaluation_contract_fingerprint: str
    expected_counts: ExpectedCounts
    sample_ids: tuple[str, ...]
    registration_ref: str
    training_data_ref: str | None = None
    training_data_fingerprint: str | None = None
    runtime_fingerprint: str | None = None

    def __post_init__(self):
        if (not _digest(self.data_fingerprint) or not _digest(self.evaluation_contract_fingerprint)
                or not isinstance(self.expected_counts, ExpectedCounts)
                or not isinstance(self.sample_ids, tuple)
                or len(self.sample_ids) != self.expected_counts.samples
                or len(set(self.sample_ids)) != len(self.sample_ids)
                or not all(isinstance(value, str) and value for value in self.sample_ids)
                or not isinstance(self.registration_ref, str) or not self.registration_ref):
            raise ValueError("experiment_evaluation_binding_invalid")
        if ((self.training_data_ref is None) != (self.training_data_fingerprint is None)
                or self.training_data_ref is not None
                and (not isinstance(self.training_data_ref, str) or not self.training_data_ref
                     or not _digest(self.training_data_fingerprint))):
            raise ValueError("experiment_training_binding_invalid")
        if self.runtime_fingerprint is not None and not _digest(self.runtime_fingerprint):
            raise ValueError("experiment_runtime_binding_invalid")

    @property
    def fingerprint(self) -> str:
        return sha256(canonical({
            "data_fingerprint": self.data_fingerprint,
            "evaluation_contract_fingerprint": self.evaluation_contract_fingerprint,
            "expected_counts": self.expected_counts.model_dump(mode="json"),
            "sample_ids": sorted(self.sample_ids), "registration_ref": self.registration_ref,
            "training_data_ref": self.training_data_ref,
            "training_data_fingerprint": self.training_data_fingerprint,
            "runtime_fingerprint": self.runtime_fingerprint,
        }).encode())


@dataclass(frozen=True, kw_only=True)
class EvaluationOutcome:
    report: Mapping[str, Any]
    usage: TokenUsage | None
    cleanup_verified: bool | None


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _equal_ratio(value, expected):
    return value is None if expected is None else (
        type(value) in (int, float) and math.isfinite(value)
        and math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-12))


def _evaluation_metrics(report: Mapping[str, Any], snapshot: CandidateSnapshot,
                        binding: FrozenEvaluationBinding, artifact: TrainingArtifact | None):
    """Validate full-cohort identity and derive controller metrics from counts."""
    if not isinstance(report, Mapping) or len(canonical(dict(report))) > 256_000:
        raise ValueError("evaluation_report_invalid")
    for key, expected in (
        ("artifact_fingerprint", snapshot.fingerprint),
        ("data_fingerprint", binding.data_fingerprint),
        ("evaluation_contract_fingerprint", binding.evaluation_contract_fingerprint),
        ("trained_artifact_fingerprint", artifact.fingerprint if artifact else None),
    ):
        if key not in report or report[key] != expected:
            raise ValueError("evaluation_binding_mismatch")
    if binding.runtime_fingerprint is not None and report.get("runtime_fingerprint") != binding.runtime_fingerprint:
        raise ValueError("evaluation_runtime_binding_mismatch")
    ids = report.get("sample_ids")
    if (not isinstance(ids, (tuple, list)) or not all(isinstance(value, str) for value in ids)
            or len(ids) != len(binding.sample_ids) or len(set(ids)) != len(ids)
            or set(ids) != set(binding.sample_ids)):
        raise ValueError("evaluation_incomplete")
    if (report.get("complete") is not True or report.get("missing_sample_ids") != []
            or report.get("engine_errors") != {}):
        raise ValueError("evaluation_incomplete")
    counts = report.get("counts")
    if not isinstance(counts, Mapping) or any(type(value) is not int or value < 0 for value in counts.values()):
        raise ValueError("evaluation_counts_invalid")
    expected = binding.expected_counts
    for key, value in (("expected_samples", expected.samples), ("completed_samples", expected.samples),
                       ("positive_images", expected.positive), ("negative_images", expected.negative),
                       ("physical_groups", expected.groups), ("ground_truth_instances", expected.target_instances)):
        if counts.get(key) != value:
            raise ValueError("evaluation_incomplete")
    if not {"tp", "fn", "fp", "tn", "matched_instances", "predicted_boxes"} <= counts.keys():
        raise ValueError("evaluation_counts_invalid")
    tp, fn, fp, tn = (counts[key] for key in ("tp", "fn", "fp", "tn"))
    matched, predicted = counts["matched_instances"], counts["predicted_boxes"]
    if (tp + fn != expected.positive or fp + tn != expected.negative
            or matched > min(expected.target_instances, predicted)):
        raise ValueError("evaluation_counts_invalid")
    recall, fpr = _ratio(tp, tp + fn), _ratio(fp, fp + tn)
    derived = {"image_recall": recall, "normal_image_fpr": fpr,
               "image_precision": _ratio(tp, tp + fp), "image_f1": _ratio(2 * tp, 2 * tp + fp + fn),
               "location_recall": _ratio(matched, expected.target_instances),
               "box_precision": _ratio(matched, predicted)}
    metrics = report.get("metrics")
    if not isinstance(metrics, Mapping) or not derived.keys() <= metrics.keys():
        raise ValueError("evaluation_metrics_invalid")
    optional = {"balanced_accuracy", "image_location_hit_recall", "per_source_class_location_recall"}
    if metrics.keys() - derived.keys() - optional:
        raise ValueError("evaluation_metrics_invalid")
    if any(not _equal_ratio(metrics[key], value) for key, value in derived.items()):
        raise ValueError("evaluation_metrics_inconsistent")
    if "balanced_accuracy" in metrics and not _equal_ratio(
        metrics["balanced_accuracy"], (recall + 1 - fpr) / 2 if recall is not None and fpr is not None else None
    ):
        raise ValueError("evaluation_metrics_inconsistent")
    if "image_location_hit_recall" in metrics:
        located = counts.get("located_positive_images")
        if (located is None or located > min(expected.positive, matched)
                or not _equal_ratio(metrics["image_location_hit_recall"], _ratio(located, expected.positive))):
            raise ValueError("evaluation_metrics_inconsistent")
    if "per_source_class_location_recall" in metrics:
        rows = metrics["per_source_class_location_recall"]
        if not isinstance(rows, list) or not rows:
            raise ValueError("evaluation_metrics_invalid")
        seen = set()
        for row in rows:
            if (not isinstance(row, dict) or type(row.get("source_class")) is not int
                    or row["source_class"] in seen
                    or type(row.get("matched")) is not int or type(row.get("total")) is not int
                    or not 0 <= row["matched"] <= row["total"]
                    or not _equal_ratio(row.get("recall"), _ratio(row["matched"], row["total"]))):
                raise ValueError("evaluation_metrics_inconsistent")
            seen.add(row["source_class"])
        if sum(row["matched"] for row in rows) != matched or sum(row["total"] for row in rows) != expected.target_instances:
            raise ValueError("evaluation_metrics_inconsistent")
    result = {key: counts[key] for key in ("tp", "fn", "fp", "tn")}
    for source, target in (("location_recall", "location_recall"), ("box_precision", "location_precision")):
        if derived[source] is not None:
            result[target] = derived[source]
    return result


ROUTINE_PROVIDER_FAILURES = frozenset({
    "candidate_fit_failed", "candidate_predict_failed", "candidate_interface_invalid",
    "candidate_import_failed", "worker_timeout",
})


def _failed_report(raw, snapshot, binding, artifact):
    """Retain bounded failed-cohort facts; never retain failed performance claims."""
    if not isinstance(raw, Mapping) or len(canonical(dict(raw))) > 256_000:
        raise ValueError("evaluation_failure_report_invalid")
    identities = {
        "artifact_fingerprint": snapshot.fingerprint,
        "data_fingerprint": binding.data_fingerprint,
        "evaluation_contract_fingerprint": binding.evaluation_contract_fingerprint,
        "trained_artifact_fingerprint": artifact.fingerprint if artifact else None,
    }
    if binding.runtime_fingerprint is not None:
        identities["runtime_fingerprint"] = binding.runtime_fingerprint
    if any(key not in raw or raw[key] != value for key, value in identities.items()):
        raise ValueError("evaluation_failure_report_invalid")
    ids, missing, errors, counts = (raw.get(key) for key in ("sample_ids", "missing_sample_ids", "engine_errors", "counts"))
    if (raw.get("complete") is not False or raw.get("metrics") is not None
            or not isinstance(ids, (list, tuple)) or not all(isinstance(value, str) for value in ids)
            or len(ids) != len(binding.sample_ids) or set(ids) != set(binding.sample_ids)
            or not isinstance(missing, list) or not all(isinstance(value, str) for value in missing)
            or len(missing) != len(set(missing)) or not set(missing) <= set(ids)
            or not isinstance(errors, dict) or not set(errors) <= set(ids)
            or set(missing) & set(errors) or not (missing or errors)
            or any(value not in ROUTINE_PROVIDER_FAILURES | {"candidate_prediction_failed"} for value in errors.values())
            or not isinstance(counts, Mapping)):
        raise ValueError("evaluation_failure_report_invalid")
    expected = binding.expected_counts
    expected_counts = {"expected_samples": expected.samples,
                       "completed_samples": expected.samples - len(missing) - len(errors),
                       "positive_images": expected.positive, "negative_images": expected.negative,
                       "physical_groups": expected.groups, "ground_truth_instances": expected.target_instances}
    if any(type(counts.get(key)) is not int or counts[key] != value for key, value in expected_counts.items()):
        raise ValueError("evaluation_failure_report_invalid")
    return identities | {"sample_ids": list(binding.sample_ids), "complete": False,
                         "missing_sample_ids": missing, "engine_errors": errors,
                         "counts": expected_counts, "metrics": None}


class ExperimentPipeline:
    """An ExperimentRunner with durable reservations, usage and cleanup gates.

    Interrupted or unverified work blocks all subsequent jobs. It is never
    automatically retried, reset, or inferred to have consumed zero tokens.
    """

    def __init__(self, root: Path, *, seed: SeedSnapshot, binding: FrozenEvaluationBinding,
                 proposal_resolver: Callable | None = None, builder: Callable | None = None,
                 validator: Callable | None = None, evaluator: Callable | None = None,
                 trainer: Callable | None = None, training_required: bool = False,
                 execution_enabled: bool = False):
        if type(execution_enabled) is not bool or type(training_required) is not bool:
            raise ValueError("experiment_execution_flag_invalid")
        if not isinstance(seed, SeedSnapshot) or not isinstance(binding, FrozenEvaluationBinding):
            raise ValueError("experiment_registration_invalid")
        self.root = Path(root).absolute()
        self.seed, self.binding = seed, binding
        self.proposal_resolver, self.builder = proposal_resolver, builder
        self.validator, self.evaluator, self.trainer = validator, evaluator, trainer
        self.training_required, self.execution_enabled = training_required, execution_enabled
        self.store = CandidateStore(self.root / "candidates")
        self.ledger_path = self.root / "experiments.sqlite3"

    @contextmanager
    def _db(self):
        _plain(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        _plain(self.ledger_path)
        db = sqlite3.connect(self.ledger_path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS jobs (identity TEXT PRIMARY KEY, proposal_ref TEXT, binding TEXT NOT NULL, status TEXT NOT NULL, phase TEXT NOT NULL, artifact TEXT, result TEXT, cleanup_verified INTEGER, consumed_tokens INTEGER)")
            db.execute("CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY, identity TEXT NOT NULL, at TEXT NOT NULL, phase TEXT NOT NULL, details TEXT NOT NULL, consumed_tokens INTEGER)")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _record(self, identity, phase, *, consumed_tokens=None, **details):
        with self._db() as db:
            db.execute("UPDATE jobs SET phase=? WHERE identity=?", (phase, identity))
            db.execute("INSERT INTO receipts(identity,at,phase,details,consumed_tokens) VALUES (?,?,?,?,?)",
                       (identity, datetime.now(timezone.utc).isoformat(), phase, canonical(details), consumed_tokens))

    def _finish(self, identity, status, total, cleanup, *, code=None, metrics=None, report=None):
        result = {"status": status, "consumed_tokens": total, "cleanup_verified": cleanup,
                  "failure_fingerprint": code, "metrics": metrics, "report": report}
        with self._db() as db:
            db.execute("UPDATE jobs SET status=?,result=?,cleanup_verified=?,consumed_tokens=? WHERE identity=?",
                       (status, canonical(result), int(cleanup) if type(cleanup) is bool else None, total, identity))

    def status(self):
        result = {"execution_enabled": self.execution_enabled, "job_count": 0,
                  "reported_tokens": 0, "unknown_usage_records": 0, "reconciliation_required": False}
        if not self.ledger_path.is_file():
            return result
        _plain(self.ledger_path)
        with sqlite3.connect(self.ledger_path.as_uri() + "?mode=ro", uri=True) as db:
            rows = db.execute("SELECT status,cleanup_verified,consumed_tokens FROM jobs").fetchall()
            receipts = db.execute("SELECT consumed_tokens FROM receipts WHERE phase IN ('build','validation','training','evaluation')").fetchall()
        result["job_count"] = len(rows)
        result["reported_tokens"] = sum(row[0] for row in receipts if row[0] is not None)
        result["unknown_usage_records"] = sum(row[0] is None for row in receipts)
        result["reconciliation_required"] = any(status == "running" or cleanup != 1 or total is None for status, cleanup, total in rows)
        return result

    def readiness(self):
        """Inspect wiring only, without filesystem access or provider calls."""
        required = {"proposal_resolver": self.proposal_resolver, "builder": self.builder,
                    "validator": self.validator, "evaluator": self.evaluator}
        if self.training_required:
            required["trainer"] = self.trainer
        missing = [name for name, value in required.items() if not callable(value)]
        for name, provider in required.items():
            if name in missing:
                continue
            owner = getattr(provider, "__self__", provider)
            probe = getattr(owner, "readiness", None)
            if probe is not None:
                try:
                    response = probe() if callable(probe) else None
                    ready = type(response) is dict and response.get("ready") is True
                except Exception:
                    ready = False
                if not ready:
                    missing.append(name)
        if self.training_required and self.binding.training_data_ref is None:
            missing.append("training_data_binding")
        return {"ready": not missing and self.execution_enabled, "missing": missing,
                "reason": "execution_paused" if not self.execution_enabled else
                          "experiment_provider_not_connected" if missing else "ready",
                "execution_enabled": self.execution_enabled,
                "training_required": self.training_required}

    def __call__(self, plan: CandidatePlan) -> ExperimentResult:
        if not self.execution_enabled:
            raise ExecutionPaused("실험 파이프라인 실행이 보류되어 있습니다.")
        if (not isinstance(plan, CandidatePlan) or plan.split_role != "DEV"
                or not _digest(plan.proposal_id)
                or plan.data_fingerprint != self.binding.data_fingerprint
                or plan.evaluation_contract_fingerprint != self.binding.evaluation_contract_fingerprint):
            raise ProviderFailure("experiment_plan_binding_mismatch", consumed_tokens=0, cleanup_verified=True)
        if not self.readiness()["ready"]:
            raise ProviderFailure("experiment_provider_not_connected", consumed_tokens=0, cleanup_verified=True)
        # Recheck before any builder/paid provider invocation.
        try:
            seed_valid = inspect_seed(self.seed.root, self.seed.allowed_files) == self.seed.expected_fingerprint
        except (ValueError, OSError):
            seed_valid = False
        if not seed_valid:
            raise ProviderFailure("candidate_seed_changed", consumed_tokens=0, cleanup_verified=True)
        identity = sha256(canonical([plan.identity, self.binding.fingerprint, self.seed.expected_fingerprint,
                                     self.training_required]).encode())
        with self._db() as db:
            if db.execute("SELECT 1 FROM jobs WHERE status='running' OR cleanup_verified IS NOT 1 OR consumed_tokens IS NULL").fetchone():
                raise ProviderFailure("experiment_reconciliation_required", consumed_tokens=0, cleanup_verified=None)
            if db.execute("SELECT 1 FROM jobs WHERE identity=?", (identity,)).fetchone():
                raise ProviderFailure("duplicate_experiment_job", consumed_tokens=0, cleanup_verified=True)
            db.execute("INSERT INTO jobs(identity,proposal_ref,binding,status,phase) VALUES (?,?,?,'running','reserved')",
                       (identity, plan.proposal_id, self.binding.fingerprint))
        total: int | None = 0
        cleanup: bool | None = True
        snapshot = None
        artifact = None
        routine = False
        partial_report = None

        def verify_integrity():
            self.store.verify(snapshot)
            if inspect_seed(self.seed.root, self.seed.allowed_files) != self.seed.expected_fingerprint:
                raise ValueError("candidate_seed_changed")

        def invoke(phase, provider, expected_type, *args):
            nonlocal total, cleanup, routine, partial_report
            self._record(identity, phase + "_started", state="running")
            try:
                outcome = provider(*args)
            except BaseException as error:
                known = isinstance(error, ProviderFailure)
                tokens = error.consumed_tokens if known else None
                cleanup = error.cleanup_verified if known else None
                total = total + tokens if total is not None and tokens is not None else None
                code = error.code if known else phase + "_exception"
                self._record(identity, phase, consumed_tokens=tokens, state="failed", error_code=code,
                             cleanup_verified=cleanup)
                if known and phase in ("training", "evaluation") and code in ROUTINE_PROVIDER_FAILURES:
                    if getattr(error, "report", None) is not None:
                        partial_report = _failed_report(error.report, snapshot, self.binding, artifact)
                    routine = True
                if not isinstance(error, Exception):
                    raise
                raise ProviderFailure(code, consumed_tokens=total, cleanup_verified=cleanup,
                                      receipt_path=self.ledger_path) from None
            usage = getattr(outcome, "usage", None)
            tokens = usage.total if isinstance(usage, TokenUsage) else None
            total = total + tokens if total is not None and tokens is not None else None
            cleanup = getattr(outcome, "cleanup_verified", None)
            cleanup = cleanup if type(cleanup) is bool else None
            self._record(identity, phase, consumed_tokens=tokens, state="returned",
                         usage=asdict(usage) if isinstance(usage, TokenUsage) else None, cleanup_verified=cleanup)
            if not isinstance(outcome, expected_type):
                raise ValueError("experiment_provider_response_invalid")
            if cleanup is not True:
                raise ValueError("experiment_cleanup_unverified")
            if tokens is None:
                raise ValueError("experiment_usage_unknown")
            return outcome

        try:
            proposal = self.proposal_resolver(plan)
            if (not isinstance(proposal, PlanProposal) or proposal.name != plan.name
                    or proposal.hypothesis != plan.hypothesis
                    or tuple(plan.evidence) != proposal.evidence_ids
                    or tuple(plan.new_inputs) != proposal.new_input_ids
                    or sha256(canonical({"change_steps": list(proposal.method.change_steps),
                                         "validation_steps": list(proposal.method.validation_steps)}).encode()) != plan.method_fingerprint):
                raise ValueError("experiment_proposal_mismatch")
            built = invoke("build", self.builder, BuildOutcome, proposal, self.seed)
            try:
                snapshot = self.store.materialize(self.seed, built.changes, proposal_ref=plan.proposal_id, proposal=proposal)
            except ValueError as error:
                routine = str(error) == "candidate_static_validation_failed"
                raise
            with self._db() as db:
                db.execute("UPDATE jobs SET artifact=? WHERE identity=?", (snapshot.fingerprint, identity))
            verify_integrity()
            validated = invoke("validation", self.validator, PhaseOutcome, snapshot, self.binding)
            verify_integrity()
            self.store.append_receipt(snapshot, "validation", passed=validated.passed, cleanup_verified=cleanup)
            if validated.passed is False:
                routine = True
                raise ValueError("candidate_validation_failed")
            if validated.passed is not True:
                raise ValueError("experiment_provider_response_invalid")
            if self.training_required:
                output_dir = self.root / "training" / identity
                _plain(output_dir)
                output_dir.mkdir(parents=True, exist_ok=False)
                trained = invoke("training", self.trainer, TrainingOutcome, snapshot, self.binding, output_dir)
                verify_integrity()
                if trained.passed is False:
                    routine = True
                    raise ValueError("candidate_training_failed")
                if trained.passed is not True or not isinstance(trained.artifact, TrainingArtifact):
                    raise ValueError("training_artifact_missing")
                artifact = trained.artifact
                for pin in artifact.files:
                    if (not pin.path.is_relative_to(output_dir) or pin.path.is_relative_to(self.seed.root)
                            or pin.path.is_relative_to(self.store.root)):
                        raise ValueError("training_artifact_location_invalid")
                artifact.verify()
                self.store.append_receipt(snapshot, "training", artifact_fingerprint=artifact.fingerprint,
                                          files=[{"path": str(pin.path), "sha256": pin.sha256} for pin in artifact.files])
            evaluated = invoke("evaluation", self.evaluator, EvaluationOutcome, snapshot, self.binding, artifact)
            verify_integrity()
            if artifact is not None:
                artifact.verify()
            metrics = _evaluation_metrics(evaluated.report, snapshot, self.binding, artifact)
            self.store.append_receipt(snapshot, "evaluation", state="completed",
                                      report_sha256=sha256(canonical(dict(evaluated.report)).encode()))
            self._finish(identity, "completed", total, cleanup, metrics=metrics, report=dict(evaluated.report))
            return ExperimentResult(status="completed", consumed_tokens=total, cleanup_verified=True, metrics=metrics)
        except BaseException as error:
            code = error.code if isinstance(error, ProviderFailure) else str(error) if isinstance(error, ValueError) else "experiment_exception"
            if not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", code):
                code = "experiment_exception"
            if not isinstance(error, (ValueError, ProviderFailure)):
                cleanup = None
            # Even a diagnosed candidate failure cannot excuse altered source,
            # binding or previously frozen model files.
            if routine:
                try:
                    if snapshot is not None:
                        verify_integrity()
                    elif inspect_seed(self.seed.root, self.seed.allowed_files) != self.seed.expected_fingerprint:
                        raise ValueError("candidate_seed_changed")
                    if artifact is not None:
                        artifact.verify()
                except (ValueError, OSError):
                    routine, code, partial_report = False, "candidate_integrity_unverified", None
            if snapshot is not None:
                self.store.append_receipt(snapshot, "experiment", state="failed", error_code=code, cleanup_verified=cleanup)
            self._finish(identity, "failed", total, cleanup, code=code, report=partial_report)
            if not isinstance(error, Exception):
                raise
            if routine and total is not None and cleanup is True:
                return ExperimentResult(status="failed", consumed_tokens=total,
                                        cleanup_verified=True, failure_fingerprint=code)
            raise ProviderFailure(code, consumed_tokens=total, cleanup_verified=cleanup,
                                  receipt_path=self.ledger_path) from None
