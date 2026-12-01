"""Opt-in, append-only connection from a candidate to the full diagnostic cohort.

There is no model selection, background loop, training or execution on import.
The model receives only a photo path and dimensions, never labels or group IDs.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
from time import perf_counter
from typing import Protocol

from .adapters.rtdetr import validate_manifest
from .evaluation import EvaluationPrediction, NormalizedBox, evaluate_predictions, load_dataset
from .process_runner import WorkerExecutionError
from .research import ExecutionPaused


class DiagnosticPredictor(Protocol):
    model_id: str
    model_version: str

    def predict(self, image_path: Path, *, expected_size: tuple[int, int]) -> dict: ...


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _write(path: Path, value):
    temporary = path.with_suffix(".pending")
    temporary.write_text(_json(value) + "\n", encoding="utf-8")
    temporary.replace(path)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def prepare_diagnostic(dataset_manifest: Path, model_manifest: Path) -> dict:
    """Read-only plan: record configuration and code without decoding or scoring."""
    bundle = load_dataset(dataset_manifest, verify_images=False)
    model_path = Path(model_manifest).resolve(strict=True)
    model = validate_manifest(json.loads(model_path.read_text(encoding="utf-8")))
    package = Path(__file__).resolve().parent
    code_paths = [package / name for name in (
        "diagnostics.py", "evaluation.py", "contracts.py", "model_port.py", "process_runner.py",
        "adapters/rtdetr.py", "adapters/rtdetr_worker.py",
    )]
    plan = {
        "schema_version": 1,
        "dataset": {"id": bundle.manifest.dataset_id, "path": str(bundle.manifest_path),
                    "sha256": bundle.manifest_sha256, "role": bundle.manifest.role,
                    "exposure": bundle.manifest.exposure,
                    "counts": bundle.manifest.expected_counts.model_dump()},
        "model": {"id": model["model_id"], "version": model["model_version"],
                  "path": str(model_path), "sha256": _sha(model_path), "role": "candidate"},
        "samples": [{"id": sample.id, "image_sha256": sample.image_sha256,
                     "source_label_sha256": sample.source_label_sha256} for sample in bundle.samples],
        "scoring": {"iou_threshold": 0.5, "boxes": "visible_review_regions",
                    "matching": "maximum_cardinality_one_to_one_class_agnostic_v1"},
        "implementation": [{"path": str(path), "sha256": _sha(path)} for path in code_paths],
    }
    return {**plan, "job_fingerprint": hashlib.sha256(_json(plan).encode("utf-8")).hexdigest()}


def review_prediction(raw: dict, model_id: str, model_version: str) -> EvaluationPrediction:
    """Adapt source-native selected regions, without inventing typed detections."""
    if type(raw) is not dict or raw.get("model_id") != model_id or raw.get("model_version") != model_version:
        raise ValueError("Prediction model identity differs from the frozen plan")
    decision = raw.get("image_defective")
    if type(decision) is not bool or type(raw.get("findings")) is not list:
        raise ValueError("An explicit image decision and visible regions are required")
    score = raw.get("image_score")
    if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1:
        raise ValueError("A finite raw image score is required")
    if not decision and raw["findings"]:
        raise ValueError("Visible review regions contradict the image gate")
    boxes = []
    for region in raw["findings"]:
        coordinates = region["bbox"]
        if type(coordinates) is not list or len(coordinates) != 4 or any(
            type(value) not in (int, float) or not math.isfinite(value) for value in coordinates
        ):
            raise ValueError("Four finite original-image normalized coordinates are required")
        x1, y1, x2, y2 = coordinates
        boxes.append(NormalizedBox(x=x1, y=y1, width=x2 - x1, height=y2 - y1))
    return EvaluationPrediction(image_defective=decision, boxes=tuple(boxes))


class DiagnosticRunner:
    """One full-cohort job per frozen identity; never silently repeat a failed job.

    Each candidate invocation must itself use the owned-process executor. A job
    directory is an exclusive durable reservation, including after interruption.
    Recovery of interrupted jobs deliberately requires later reconciliation.
    """

    def __init__(self, root: Path, *, execution_enabled: bool = False):
        self.root = Path(root)
        self.execution_enabled = execution_enabled

    def run(self, dataset_manifest: Path, model_manifest: Path, adapter: DiagnosticPredictor) -> dict:
        if not self.execution_enabled:
            raise ExecutionPaused("Diagnostic execution is paused")
        plan = prepare_diagnostic(dataset_manifest, model_manifest)
        if adapter.model_id != plan["model"]["id"] or adapter.model_version != plan["model"]["version"]:
            raise ValueError("Candidate and diagnostic plan differ")
        bundle = load_dataset(dataset_manifest, verify_images=True)
        if bundle.manifest_sha256 != plan["dataset"]["sha256"]:
            raise ValueError("Dataset manifest changed during job preparation")
        job = self.root / plan["job_fingerprint"]
        job.mkdir(parents=True, exist_ok=False)
        _write(job / "plan.json", plan)
        started_at = _now()
        started = perf_counter()
        predictions = {}
        _write(job / "status.json", {"state": "running", "started_at": started_at, "pid": os.getpid()})
        interrupted = None
        try:
            for index, sample in enumerate(bundle.samples):
                before = perf_counter()
                try:
                    if _sha(sample.image_path) != sample.image_sha256:
                        raise ValueError("Diagnostic input changed")
                    raw = adapter.predict(sample.image_path, expected_size=(sample.image_width, sample.image_height))
                    if _sha(sample.image_path) != sample.image_sha256:
                        raise ValueError("Diagnostic input changed during prediction")
                    if adapter.model_id != plan["model"]["id"] or adapter.model_version != plan["model"]["version"]:
                        raise ValueError("Candidate identity changed during prediction")
                    prediction = review_prediction(raw, plan["model"]["id"], plan["model"]["version"])
                    record = {"raw_image_score": raw["image_score"], "raw_score_is_probability": False}
                except BaseException as error:
                    prediction = EvaluationPrediction(error=error.code if isinstance(error, WorkerExecutionError) else type(error).__name__)
                    record = {}
                    if isinstance(error, WorkerExecutionError) and error.receipt_path is not None:
                        receipt_path = Path(error.receipt_path)
                        if receipt_path.is_file():
                            record["worker_receipt"] = {"path": str(receipt_path), "sha256": _sha(receipt_path)}
                    if not isinstance(error, Exception):
                        interrupted = error
                _write(job / f"sample-{index:05d}.json", {
                    "sample_id": sample.id, "image_sha256": sample.image_sha256,
                    "prediction": prediction.model_dump(mode="json"),
                    "elapsed_seconds": perf_counter() - before, **record,
                })
                predictions[sample.id] = prediction
                if prediction.error:
                    break  # A broken engine cannot improve by consuming the remaining cohort.
        finally:
            report = evaluate_predictions(bundle, predictions)
            try:
                unchanged = prepare_diagnostic(dataset_manifest, model_manifest) == plan
            except (ValueError, OSError, KeyError, TypeError):
                unchanged = False
            if not unchanged:
                report.update({"complete": False, "metrics": None, "job_error": "job_inputs_changed"})
                for key in ("tp", "fn", "fp", "tn", "matched_instances", "predicted_boxes"):
                    report["counts"].pop(key, None)
            report.update({"job_fingerprint": plan["job_fingerprint"], "model": plan["model"],
                           "started_at": started_at, "finished_at": _now(),
                           "elapsed_seconds": perf_counter() - started,
                           "raw_score_is_probability": False, "production_qualified": False})
            _write(job / "evaluation.json", report)
            _write(job / "status.json", {"state": "completed" if report["complete"] else "incomplete",
                                        "started_at": started_at, "finished_at": report["finished_at"],
                                        "job_fingerprint": plan["job_fingerprint"]})
        if interrupted is not None:
            raise interrupted
        return report
