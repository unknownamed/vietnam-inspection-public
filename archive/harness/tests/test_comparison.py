"""Synthetic contracts only; these tests never deserialize or run a model."""

from copy import deepcopy
import hashlib
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

from PIL import Image
import pytest

from mnc_harness.comparison import canonical_sha, evaluate_common_clean_subset, evaluate_development_predictions, pareto_candidates, predictions_from_result, run_candidate_batches
from mnc_harness.development_data import SourceBox
from mnc_harness.adapters.comparison_worker import faster_tiles, validate_batch


def dataset():
    labels = [SimpleNamespace(sample_id="a", is_defect=True,
                              boxes=(SourceBox(source_class=0, yolo_center_xywh=(.25, .25, .1, .1)),), group_id="group-1"),
              SimpleNamespace(sample_id="b", is_defect=False, boxes=(), group_id="group-1")]
    return SimpleNamespace(trusted_labels=lambda role: tuple(labels) if role == "DEV" else (),
                           manifest=SimpleNamespace(dataset_id="explicit-synthetic-test-only", physical_identity_verified=False),
                           manifest_sha256="0" * 64)


def predictions():
    return {"a": {"image_defective": True, "boxes": [{"x": .2, "y": .2, "width": .1, "height": .1}]},
            "b": {"image_defective": False, "boxes": []}}


def test_full_gt_native_yolo_and_maximum_matching():
    result = evaluate_development_predictions(dataset(), predictions())
    assert result["counts"] == {"expected_samples": 2, "completed_samples": 2, "positive_images": 1,
                               "negative_images": 1, "candidate_groups": 1, "ground_truth_instances": 1,
                               "tp": 1, "fn": 0, "fp": 0, "tn": 1, "matched_instances": 1, "predicted_boxes": 1}
    assert result["metrics"]["location_recall"] == 1
    assert result["metrics"]["per_source_class_location_recall"][0]["source_class"] == 0
    assert result["qualified_for_final"] is False
    changed = predictions()
    changed["a"]["boxes"] *= 2
    duplicated = evaluate_development_predictions(dataset(), changed)
    assert duplicated["counts"]["matched_instances"] == 1
    assert duplicated["metrics"]["box_precision"] == .5


def test_missing_failed_and_unknown_members_never_become_normal_or_smaller_denominators():
    for values in ({"a": predictions()["a"]}, {"a": {"error": "explicit-test-error"}, "b": predictions()["b"]}):
        result = evaluate_development_predictions(dataset(), values)
        assert result["complete"] is False
        assert result["metrics"] is None
        assert result["counts"]["ground_truth_instances"] == 1
        assert result["counts"]["expected_samples"] == 2
    with pytest.raises(ValueError, match="Unknown"):
        evaluate_development_predictions(dataset(), predictions() | {"unknown": predictions()["b"]})


def test_batch_forbids_all_labels_roles_source_names_and_ambiguous_ids(tmp_path):
    identity = "a" * 64
    image = tmp_path / (identity + ".png")
    Image.new("RGB", (1024, 600)).save(image)
    row = {"sample_id": identity, "image_path": str(image), "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
           "image_width": 1024, "image_height": 600}
    request = {"schema_version": 1, "device": "cpu", "samples": [row]}
    validate_batch(request)
    for key in ("is_defect", "boxes", "split", "original_filename", "group_id", "source_sample_id"):
        changed = deepcopy(request)
        changed["samples"][0][key] = False
        with pytest.raises(ValueError):
            validate_batch(changed)
    with pytest.raises(ValueError):
        validate_batch(request | {"samples": [row, row]})
    changed = deepcopy(request)
    changed["samples"][0]["image_path"] = str(tmp_path / "NOK_part7.png")
    with pytest.raises(ValueError, match="filename"):
        validate_batch(changed)


def test_native_faster_policy_and_common_cap_keep_same_explicit_image_gate():
    candidate = {"candidate_id": "explicit-test-only", "kind": "fasterrcnn_r50_fpn_v2",
                 "policy": {"image_threshold": .1, "region_threshold": .1, "visible_cap": 12},
                 "runtime": {"package_versions": {"synthetic-test-package": "1"}},
                 "provenance": {"comparison_implementation": {"worker": {"sha256": "1" * 64}}}}
    row = {"sample_id": "a" * 64, "image_sha256": "2" * 64, "image_width": 1024, "image_height": 600}
    result = {"schema_version": 1, "candidate_id": candidate["candidate_id"], "candidate_sha256": canonical_sha(candidate),
              "device": "cpu", "source_labels_supplied_to_model": False, "worker_code_sha256": "1" * 64,
              "runtime_versions": {"synthetic-test-package": "1"}, "elapsed_seconds": 1,
              "samples": [row | {"error": None, "detections": [{"bbox": [.1, .1, .2, .2], "score": .1,
                                                                  "model_class": 1}] * 12}]}
    request = {"schema_version": 1, "device": "cpu", "samples": [row]}
    native = predictions_from_result(result, candidate, request)[row["sample_id"]]
    capped = predictions_from_result(result, candidate, request, common_cap=5)[row["sample_id"]]
    assert native.image_defective is True and len(native.boxes) == 12
    assert capped.image_defective is True and len(capped.boxes) == 5
    changed = deepcopy(result)
    changed["worker_code_sha256"] = "3" * 64
    with pytest.raises(ValueError, match="implementation"):
        predictions_from_result(changed, candidate, request)


def test_tradeoffs_and_missing_candidates_do_not_force_a_winner():
    def report(recall, fpr, location):
        return {"complete": True, "metrics": {"image_recall": recall, "normal_image_fpr": fpr, "location_recall": location}}
    result = pareto_candidates({"a": report(.9, .1, .5), "b": report(.8, .01, .4), "c": report(.7, .2, .3)})
    assert result["nondominated_candidate_ids"] == ["a", "b"]
    assert result["selection"] is None and result["factory_qualified"] is False
    assert pareto_candidates({"a": report(.9, .1, .5), "b": {"complete": False}})["complete"] is False


def test_faster_native_tiling_is_complete_and_not_rtdetr_geometry():
    grid = faster_tiles(2448, 2048)
    assert len(grid) == 9
    assert grid[0] == (0, 0, 1024, 1024)
    assert grid[-1] == (1424, 1024, 2448, 2048)


def test_import_does_not_import_torch_or_run_models():
    completed = subprocess.run([sys.executable, "-B", "-c", "import sys; import mnc_harness.comparison; import mnc_harness.adapters.comparison_worker; assert 'torch' not in sys.modules"],
                               cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=30)
    assert completed.returncode == 0, completed.stderr


def test_frozen_clean_subset_remains_exposed_and_keeps_its_own_denominator(tmp_path):
    import json
    cohort = {"schema_version": 1, "cohort_id": "synthetic-test-clean", "dataset_manifest_sha256": "0" * 64,
              "selection_basis": "synthetic known training overlap", "sample_ids": ["b"], "excluded_sample_ids": ["a"],
              "membership_sha256": canonical_sha(["b"]), "physical_identity_verified": False, "qualified_for_final": False}
    path = tmp_path / "cohort.json"
    path.write_text(json.dumps(cohort), encoding="utf-8")
    spec = {"path": str(path), "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    result = evaluate_common_clean_subset(dataset(), predictions(), spec)
    assert result["counts"]["expected_samples"] == 1
    assert result["counts"]["negative_images"] == 1
    assert result["counts"]["ground_truth_instances"] == 0
    assert result["metrics"]["location_recall"] is None
    assert result["excluded_known_training_overlap"] == 1
    assert result["independent_final_test"] is False
    path.write_text(json.dumps(cohort | {"sample_ids": ["a"]}), encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        evaluate_common_clean_subset(dataset(), predictions(), spec)


@pytest.mark.parametrize("fault", [None, "remaining_processes", "payload_cleanup_verified", "request_sha256", "manifest_sha256", "worker_module", "process_group", "max_cpu_threads"])
def test_only_exact_owned_cleanup_receipts_can_publish_batch_metrics(tmp_path, monkeypatch, fault):
    import json
    import mnc_harness.comparison as comparison
    monkeypatch.setattr(comparison, "verify_candidate", lambda candidate: None)
    monkeypatch.setattr(comparison, "predictions_from_result", lambda *args, **kwargs: predictions())
    monkeypatch.setattr(comparison, "evaluate_common_clean_subset", lambda *args: {"complete": True})
    candidate = {"candidate_id": "synthetic-test-only", "provenance": {"common_clean_cohort": {}, "training_overlap": {}}}
    request = {"samples": [{"sample_id": "a"}, {"sample_id": "b"}], "device": "cpu", "schema_version": 1}

    class ExplicitSyntheticExecutor:
        def __init__(self):
            self.runtime_root = tmp_path / "workers"
            run = self.runtime_root / "synthetic-owned-run"
            run.mkdir(parents=True)
            self.last_receipt_path = run / "receipt.json"

        def __call__(self, wire_request, wire_manifest):
            assert list(wire_request) == sorted(wire_request)
            receipt = {"state": "succeeded", "cleanup_verified": True, "payload_cleanup_verified": True,
                       "remaining_processes": 0, "request_sha256": canonical_sha(request), "manifest_sha256": canonical_sha(candidate),
                       "worker_module": "mnc_harness.adapters.comparison_worker", "process_group": "private_windows_job",
                       "max_cpu_threads": 4, "cwd": str(self.last_receipt_path.parent), "run_id": self.last_receipt_path.parent.name}
            if fault:
                receipt[fault] = 1 if fault == "remaining_processes" else False
            self.last_receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
            return {"explicit_synthetic_result": True}

    executor = ExplicitSyntheticExecutor()
    if fault:
        with pytest.raises(ValueError, match="cleanup"):
            run_candidate_batches(dataset(), candidate, request, executor, tmp_path / "results")
        assert not list((tmp_path / "results").glob("batch-*.json"))
    else:
        result = run_candidate_batches(dataset(), candidate, request, executor, tmp_path / "results")
        assert result["native_policy"]["complete"] is True
        assert len(result["receipts"]) == 1
