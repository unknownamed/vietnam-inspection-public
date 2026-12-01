"""Synthetic diagnostic wiring only: no original photos, weights or model calls."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from mnc_harness import diagnostics
from mnc_harness.evaluation import DatasetBundle, DatasetManifest, DatasetSample, GroundTruthBox, NormalizedBox
from mnc_harness.research import ExecutionPaused


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def synthetic_diagnostic(tmp_path, monkeypatch):
    """All file drift is confined to generated fixture bytes in tmp_path."""
    package = tmp_path / "fake-package"
    package.mkdir()
    for name in (
        "diagnostics.py", "evaluation.py", "contracts.py", "model_port.py", "process_runner.py",
        "adapters/rtdetr.py", "adapters/rtdetr_worker.py",
    ):
        target = package / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# Synthetic code fingerprint fixture; never imported.\n", encoding="utf-8")
    monkeypatch.setattr(diagnostics, "__file__", str(package / "diagnostics.py"))
    dataset_path, model_path = tmp_path / "dataset.json", tmp_path / "model.json"
    dataset_path.write_text('{"synthetic_only":true}', encoding="utf-8")
    model_path.write_text(json.dumps({"model_id": "explicit-test-candidate", "model_version": "unit-v1"}), encoding="utf-8")
    pin = {"path": dataset_path, "sha256": sha(dataset_path.read_bytes())}
    manifest = DatasetManifest(
        dataset_id="synthetic-diagnostic-only", role="exposed_diagnostic", exposure="previously_evaluated",
        protocol=pin, inputs=pin, labels=pin, inventory=pin, image_root=tmp_path,
        classes=({"code": 4, "name": "scratch", "role": "target"},),
        expected_counts={"samples": 3, "positive": 2, "negative": 1, "groups": 3, "target_instances": 2},
    )
    box = NormalizedBox(x=0.1, y=0.2, width=0.3, height=0.4)
    samples = []
    for index in range(3):
        image_path = tmp_path / f"image-{index}.fixture"
        image_path.write_bytes(f"synthetic image placeholder {index}; never decoded".encode())
        source_json = json.dumps({"fixture_only": True, "sample": index, "source_class": 4})
        samples.append(DatasetSample(
            id=f"sample-{index:03d}", image_path=image_path, image_sha256=sha(image_path.read_bytes()),
            image_width=512, image_height=512, is_defect=index > 0,
            gt_boxes=(GroundTruthBox(box=box, source_class=4, instance_id=1, source_bbox_xyxy=(51.2, 102.4, 204.8, 307.2)),) if index else (),
            group_id=f"synthetic-plate-{index}", source_subset="synthetic_only", source=f"original-{index}.fixture",
            source_sha256=sha(str(index).encode()), source_label_sha256=sha(source_json.encode()), source_label_json=source_json,
        ))
    bundle = DatasetBundle(
        manifest=manifest, manifest_path=dataset_path, manifest_sha256=sha(dataset_path.read_bytes()),
        images_verified=True, samples=tuple(samples),
    )
    load_calls = []

    def load(path, *, verify_images=True):
        assert Path(path) == dataset_path
        load_calls.append(verify_images)
        return bundle.model_copy(update={
            "images_verified": verify_images, "manifest_sha256": sha(dataset_path.read_bytes()),
        })

    monkeypatch.setattr(diagnostics, "load_dataset", load)
    monkeypatch.setattr(diagnostics, "validate_manifest", lambda value: value)
    return {"bundle": bundle, "dataset": dataset_path, "model": model_path, "package": package,
            "root": tmp_path / "diagnostic-jobs", "load_calls": load_calls}


def raw_prediction(*, positive=True, boxes=True):
    return {
        "model_id": "explicit-test-candidate", "model_version": "unit-v1",
        "image_score": 0.8 if positive else 0.1, "image_defective": positive,
        "findings": [{"bbox": [0.1, 0.2, 0.4, 0.6], "score": 0.7, "model_class": 1}] if boxes else [],
    }


class ExplicitFakeAdapter:
    model_id = "explicit-test-candidate"
    model_version = "unit-v1"

    def __init__(self, outputs=None, mutation=None):
        self.outputs = outputs if outputs is not None else [
            raw_prediction(positive=False, boxes=False), raw_prediction(), raw_prediction(boxes=False),
        ]
        self.calls = []
        self.mutation = mutation

    def predict(self, *args, **kwargs):
        # No ID, label, class, group, GT box or entire DatasetBundle is forwarded.
        assert len(args) == 1 and isinstance(args[0], Path)
        assert set(kwargs) == {"expected_size"} and kwargs["expected_size"] == (512, 512)
        index = len(self.calls)
        self.calls.append((args, kwargs))
        if self.mutation is not None:
            self.mutation(index)
        output = self.outputs[index]
        if isinstance(output, BaseException):
            raise output
        return deepcopy(output)


def run(fixture, adapter):
    return diagnostics.DiagnosticRunner(fixture["root"], execution_enabled=True).run(fixture["dataset"], fixture["model"], adapter)


def test_default_pause_creates_no_files_and_calls_no_preparation(tmp_path, monkeypatch):
    monkeypatch.setattr(diagnostics, "prepare_diagnostic", lambda *_: pytest.fail("paused execution prepared a job"))
    adapter = ExplicitFakeAdapter()
    root = tmp_path / "must-not-exist"
    with pytest.raises(ExecutionPaused):
        diagnostics.DiagnosticRunner(root).run(tmp_path / "missing-dataset", tmp_path / "missing-model", adapter)
    assert not root.exists() and not adapter.calls


def test_prepare_is_read_only_and_has_a_stable_fingerprint(synthetic_diagnostic):
    fixture = synthetic_diagnostic
    before = {path: path.read_bytes() for path in fixture["dataset"].parent.rglob("*") if path.is_file()}
    plan = diagnostics.prepare_diagnostic(fixture["dataset"], fixture["model"])
    assert plan == diagnostics.prepare_diagnostic(fixture["dataset"], fixture["model"])
    after = {path: path.read_bytes() for path in fixture["dataset"].parent.rglob("*") if path.is_file()}
    assert before == after and not fixture["root"].exists()
    assert fixture["load_calls"] == [False, False]
    assert plan["dataset"]["role"] == "exposed_diagnostic" and plan["model"]["role"] == "candidate"
    assert len(plan["samples"]) == 3 and len(plan["job_fingerprint"]) == 64
    assert "source_label_json" not in json.dumps(plan)


def test_full_cohort_uses_explicit_image_gate_and_does_not_forward_ground_truth(synthetic_diagnostic):
    fixture = synthetic_diagnostic
    adapter = ExplicitFakeAdapter()
    report = run(fixture, adapter)
    assert len(adapter.calls) == 3
    assert report["complete"] and report["metrics"]["image_recall"] == 1
    assert report["metrics"]["location_recall"] == pytest.approx(0.5)
    assert report["counts"]["tp"] == 2 and report["counts"]["ground_truth_instances"] == 2
    assert report["raw_score_is_probability"] is False and report["production_qualified"] is False
    job = fixture["root"] / report["job_fingerprint"]
    persisted = json.loads((job / "evaluation.json").read_text(encoding="utf-8"))
    assert persisted["counts"] == report["counts"] and persisted["complete"] is True
    assert json.loads((job / "status.json").read_text(encoding="utf-8"))["state"] == "completed"
    records = list(job.glob("sample-*.json"))
    assert len(records) == 3
    assert all("source_label_json" not in path.read_text(encoding="utf-8") for path in records)


def test_same_job_never_runs_again_after_success(synthetic_diagnostic):
    fixture = synthetic_diagnostic
    adapter = ExplicitFakeAdapter()
    report = run(fixture, adapter)
    before = (fixture["root"] / report["job_fingerprint"] / "evaluation.json").read_bytes()
    with pytest.raises((FileExistsError, ValueError, RuntimeError)):
        run(fixture, adapter)
    assert len(adapter.calls) == 3
    assert (fixture["root"] / report["job_fingerprint"] / "evaluation.json").read_bytes() == before


def test_first_engine_failure_stops_and_keeps_remaining_samples_missing(synthetic_diagnostic):
    fixture = synthetic_diagnostic
    adapter = ExplicitFakeAdapter([RuntimeError("synthetic engine failure: private detail")])
    report = run(fixture, adapter)
    assert len(adapter.calls) == 1 and report["complete"] is False
    assert report["metrics"] is None and report["counts"]["expected_samples"] == 3
    assert report["counts"]["positive_images"] == 2 and report["counts"]["negative_images"] == 1
    assert report["missing_sample_ids"] == ["sample-001", "sample-002"]
    assert report["engine_errors"] == {"sample-000": "RuntimeError"}
    assert "private detail" not in json.dumps(report)
    with pytest.raises((FileExistsError, ValueError, RuntimeError)):
        run(fixture, adapter)
    assert len(adapter.calls) == 1


def test_unpersisted_sample_cannot_enter_a_successful_evaluation(synthetic_diagnostic, monkeypatch):
    original_write = diagnostics._write

    def fail_sample_write(path, value):
        if path.name == "sample-00000.json":
            raise OSError("Synthetic sample journal failure")
        return original_write(path, value)

    monkeypatch.setattr(diagnostics, "_write", fail_sample_write)
    adapter = ExplicitFakeAdapter()
    with pytest.raises(OSError, match="journal failure"):
        run(synthetic_diagnostic, adapter)
    assert len(adapter.calls) == 1
    reports = list(synthetic_diagnostic["root"].rglob("evaluation.json"))
    assert len(reports) == 1
    report = json.loads(reports[0].read_text(encoding="utf-8"))
    assert report["complete"] is False and report["metrics"] is None
    assert report["counts"]["completed_samples"] == 0


def test_interruption_is_recorded_then_propagated_without_processing_more_samples(synthetic_diagnostic):
    adapter = ExplicitFakeAdapter([KeyboardInterrupt()])
    with pytest.raises(KeyboardInterrupt):
        run(synthetic_diagnostic, adapter)
    assert len(adapter.calls) == 1
    reports = list(synthetic_diagnostic["root"].rglob("evaluation.json"))
    assert len(reports) == 1
    report = json.loads(reports[0].read_text(encoding="utf-8"))
    assert report["complete"] is False and report["metrics"] is None
    assert report["engine_errors"] == {"sample-000": "KeyboardInterrupt"}
    assert report["missing_sample_ids"] == ["sample-001", "sample-002"]


def test_adapter_identity_must_match_plan_before_any_invocation(synthetic_diagnostic):
    adapter = ExplicitFakeAdapter()
    adapter.model_version = "wrong-version"
    with pytest.raises(ValueError, match="differ"):
        run(synthetic_diagnostic, adapter)
    assert not adapter.calls and not synthetic_diagnostic["root"].exists()


@pytest.mark.parametrize("mutation", [
    lambda raw: raw.update(model_id="wrong-result-model"),
    lambda raw: raw.update(image_defective="false"),
    lambda raw: raw.update(image_score=float("nan")),
    lambda raw: raw["findings"][0].update(bbox=[0.1, 0.2, 1.2, 0.6]),
    lambda raw: raw["findings"][0].update(bbox=[0.1, 0.2, 0.1, 0.6]),
    lambda raw: raw["findings"][0].update(bbox=[0.1, 0.2, float("nan"), 0.6]),
    lambda raw: raw["findings"][0].update(bbox=[0.1, 0.2, 0.4]),
])
def test_malformed_prediction_is_a_failed_run_not_a_normal_image(synthetic_diagnostic, mutation):
    output = raw_prediction()
    mutation(output)
    adapter = ExplicitFakeAdapter([output])
    report = run(synthetic_diagnostic, adapter)
    assert len(adapter.calls) == 1 and report["metrics"] is None and report["complete"] is False
    assert report["engine_errors"] and len(report["missing_sample_ids"]) == 2


def test_negative_gate_with_regions_is_rejected():
    with pytest.raises(ValueError, match="contradict"):
        diagnostics.review_prediction(raw_prediction(positive=False), "explicit-test-candidate", "unit-v1")


@pytest.mark.parametrize("target", ["image", "model_manifest", "dataset_manifest", "implementation"])
def test_input_manifest_or_code_drift_can_never_publish_successful_metrics(synthetic_diagnostic, target):
    fixture = synthetic_diagnostic
    path = {
        "image": fixture["bundle"].samples[0].image_path,
        "model_manifest": fixture["model"],
        "dataset_manifest": fixture["dataset"],
        "implementation": fixture["package"] / "evaluation.py",
    }[target]

    def mutate(index):
        if index == 0:
            path.write_bytes(path.read_bytes() + b" ")

    adapter = ExplicitFakeAdapter(mutation=mutate)
    try:
        report = run(fixture, adapter)
    except (ValueError, RuntimeError):
        pass
    else:
        assert report["complete"] is False and report["metrics"] is None
    reports = list(fixture["root"].rglob("evaluation.json")) if fixture["root"].exists() else []
    for report_path in reports:
        persisted = json.loads(report_path.read_text(encoding="utf-8"))
        assert persisted["complete"] is False and persisted["metrics"] is None


def test_changing_synthetic_configuration_or_code_changes_job_identity(synthetic_diagnostic):
    fixture = synthetic_diagnostic
    first = diagnostics.prepare_diagnostic(fixture["dataset"], fixture["model"])["job_fingerprint"]
    fixture["model"].write_text('{"model_id":"explicit-test-candidate","model_version":"unit-v2"}', encoding="utf-8")
    second = diagnostics.prepare_diagnostic(fixture["dataset"], fixture["model"])["job_fingerprint"]
    (fixture["package"] / "evaluation.py").write_text("# Synthetic implementation version 2.\n", encoding="utf-8")
    third = diagnostics.prepare_diagnostic(fixture["dataset"], fixture["model"])["job_fingerprint"]
    assert len({first, second, third}) == 3


def test_worker_halt_preserves_fixed_reason_and_receipt_without_private_logs(synthetic_diagnostic):
    fixture = synthetic_diagnostic
    receipt = fixture["dataset"].parent / "owned-worker-receipt.json"
    receipt.write_text('{"cleanup_verified":true,"remaining_processes":0}', encoding="utf-8")
    adapter = ExplicitFakeAdapter([diagnostics.WorkerExecutionError("worker_timeout", receipt)])
    report = run(fixture, adapter)
    assert report["engine_errors"] == {"sample-000": "worker_timeout"}
    sample_path = next((fixture["root"] / report["job_fingerprint"]).glob("sample-*.json"))
    saved = json.loads(sample_path.read_text(encoding="utf-8"))
    assert saved["worker_receipt"]["sha256"] == sha(receipt.read_bytes())
    assert report["metrics"] is None and len(adapter.calls) == 1


def test_mutating_adapter_identity_cannot_change_the_frozen_plan(synthetic_diagnostic):
    adapter = ExplicitFakeAdapter()

    def mutate(_):
        adapter.model_version = "different-fixture-version"

    adapter.mutation = mutate
    report = run(synthetic_diagnostic, adapter)
    assert report["metrics"] is None and not report["complete"]
    assert report["model"]["version"] == "unit-v1"
    assert len(adapter.calls) == 1
