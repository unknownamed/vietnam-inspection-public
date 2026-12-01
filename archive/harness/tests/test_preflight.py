"""Preflight inspects fake metadata only and cannot execute an inference worker."""

import builtins
import json
from types import SimpleNamespace

import pytest

from mnc_harness import preflight
from mnc_harness.evaluation import ExpectedCounts


@pytest.fixture
def synthetic_preflight(tmp_path, monkeypatch):
    model = tmp_path / "synthetic-model.json"
    model.write_text(json.dumps({"model_id": "explicit-test-candidate", "model_version": "unit-v1",
                                "runtime": {"package_versions": {"synthetic-test-only-package": "1.2.3"}}}), encoding="utf-8")
    dataset = tmp_path / "synthetic-dataset.json"
    dataset.write_text('{"synthetic_only":true}', encoding="utf-8")
    counts = ExpectedCounts(samples=2, positive=1, negative=1, groups=2, target_instances=1)
    bundle = SimpleNamespace(
        manifest=SimpleNamespace(dataset_id="synthetic-diagnostic-only", role="exposed_diagnostic",
                                 exposure="previously_evaluated", expected_counts=counts),
        manifest_sha256="a" * 64, images_verified=True,
        samples=[SimpleNamespace(id="sample-000", image_width=512, image_height=512),
                 SimpleNamespace(id="sample-001", image_width=1024, image_height=600)],
    )
    calls = []

    def load(path, *, verify_images=True):
        assert path == dataset
        calls.append(("dataset", verify_images))
        return bundle

    monkeypatch.setattr(preflight, "load_dataset", load)
    monkeypatch.setattr(preflight, "validate_manifest", lambda value: value)
    monkeypatch.setattr(preflight, "verify_assets", lambda _: {"tracked": {"synthetic-fixture": "b" * 64}})
    monkeypatch.setattr(preflight.metadata, "version", lambda _: "1.2.3+cpu")
    return {"model": model, "dataset": dataset, "bundle": bundle, "calls": calls}


def check(fixture):
    return preflight.check_baseline(fixture["model"], fixture["dataset"])


def test_ready_preflight_imports_no_ml_calls_no_worker_and_still_disables_execution(synthetic_preflight, monkeypatch):
    from mnc_harness.adapters import rtdetr_worker
    from mnc_harness.process_runner import CpuWorkerExecutor

    monkeypatch.setattr(rtdetr_worker, "run", lambda *_: pytest.fail("preflight called a model worker"))
    monkeypatch.setattr(CpuWorkerExecutor, "__call__", lambda *_: pytest.fail("preflight executed a process"))
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name.split(".", 1)[0] in {"torch", "torchvision", "transformers"}:
            pytest.fail("preflight imported an ML runtime")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    report = check(synthetic_preflight)
    assert report["compatibility"] == "ready_for_authorized_execution"
    assert report["execution"] == {"inference": False, "training": False, "gpu": False, "lab": False}
    assert report["performance_evaluated"] is False
    assert report["model"]["production_selected"] is False and report["model"]["role"] == "candidate"
    assert report["dataset"]["role"] == "exposed_diagnostic"
    assert report["dataset"]["native_tile_counts"] == {"1": 1, "6": 1}
    assert synthetic_preflight["calls"] == [("dataset", True)]


def test_missing_inference_dependency_blocks_preflight_without_execution(synthetic_preflight, monkeypatch):
    def missing(name):
        raise preflight.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(preflight.metadata, "version", missing)
    report = check(synthetic_preflight)
    assert report["compatibility"] == "blocked" and "inference_dependencies_unready" in report["blockers"]
    assert report["packages"][0]["status"] == "missing" and report["packages"][0]["installed"] is None
    assert report["execution"]["inference"] is False and report["performance_evaluated"] is False


def test_inference_version_mismatch_blocks_preflight(synthetic_preflight, monkeypatch):
    monkeypatch.setattr(preflight.metadata, "version", lambda _: "9.9.9")
    report = check(synthetic_preflight)
    assert report["compatibility"] == "blocked"
    assert report["packages"][0]["status"] == "version_mismatch"


def test_unverified_model_assets_block_without_exposing_exception_details(synthetic_preflight, monkeypatch):
    def blocked(_):
        raise ValueError("synthetic private asset path must not appear in report")

    monkeypatch.setattr(preflight, "verify_assets", blocked)
    report = check(synthetic_preflight)
    assert report["compatibility"] == "blocked" and "model_assets_unverified" in report["blockers"]
    assert report["model"]["assets"] == {"status": "blocked", "error_type": "ValueError"}
    assert "private asset path" not in json.dumps(report)


def test_unsupported_native_geometry_blocks_instead_of_resizing(synthetic_preflight):
    synthetic_preflight["bundle"].samples[1].image_height = 128
    report = check(synthetic_preflight)
    assert report["compatibility"] == "blocked" and "native_input_geometry_unsupported" in report["blockers"]
    assert report["dataset"]["unsupported_sample_ids"] == ["sample-001"]
    assert report["dataset"]["native_tile_counts"] == {"1": 1}


def test_preflight_preserves_multiple_independent_blockers(synthetic_preflight, monkeypatch):
    monkeypatch.setattr(preflight.metadata, "version", lambda _: "9.9.9")
    monkeypatch.setattr(preflight, "verify_assets", lambda _: (_ for _ in ()).throw(OSError("fixture only")))
    synthetic_preflight["bundle"].samples[1].image_height = 128
    report = check(synthetic_preflight)
    assert set(report["blockers"]) == {
        "model_assets_unverified", "inference_dependencies_unready", "native_input_geometry_unsupported",
    }


def test_cli_records_failed_metadata_check_without_traceback_or_performance_claim(tmp_path, monkeypatch, capsys):
    def blocked(*_):
        raise ValueError("synthetic confidential implementation detail")

    monkeypatch.setattr(preflight, "check_baseline", blocked)
    output = tmp_path / "report.json"
    result = preflight.main(["--model", str(tmp_path / "fixture-model"), "--dataset", str(tmp_path / "fixture-dataset"), "--output", str(output)])
    report = json.loads(output.read_text(encoding="utf-8"))
    assert result == 2 and report["compatibility"] == "blocked" and report["performance_evaluated"] is False
    assert report["error_type"] == "ValueError" and "confidential" not in capsys.readouterr().out
