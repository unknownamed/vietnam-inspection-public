"""Synthetic qualification evidence only; no models, lab or original assets."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness.evaluation import FilePin
from mnc_harness.model_port import CalibrationProof, ModelRegistration
from mnc_harness.qualification import (ExpectedCohort, JsonPart, ModelBinding, ReleaseModel, RoleEvidence,
                                       assess_comparison_development, check_development_targets, release_diagnostics)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def pin(path, value):
    raw = value if isinstance(value, bytes) else json.dumps(value).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return FilePin(path=path.resolve(), sha256=hashlib.sha256(raw).hexdigest())


def evaluation(tp=95, fp=2, positive=100, negative=100, gt=20, matched=10, predicted=30):
    ratio = lambda a, b: a / b if b else None
    recall, fpr = ratio(tp, positive), ratio(fp, negative)
    return {"complete": True, "missing_sample_ids": [], "engine_errors": {},
            "counts": {"expected_samples": positive + negative, "completed_samples": positive + negative,
                       "positive_images": positive, "negative_images": negative, "ground_truth_instances": gt,
                       "tp": tp, "fn": positive - tp, "fp": fp, "tn": negative - fp,
                       "matched_instances": matched, "predicted_boxes": predicted},
            "metrics": {"image_recall": recall, "normal_image_fpr": fpr, "image_precision": ratio(tp, tp + fp),
                        "image_f1": ratio(2 * tp, 2 * tp + fp + positive - tp),
                        "balanced_accuracy": (recall + 1 - fpr) / 2 if recall is not None and fpr is not None else None,
                        "location_recall": ratio(matched, gt), "box_precision": ratio(matched, predicted),
                        "image_location_hit_recall": ratio(min(matched, positive), positive),
                        "per_source_class_location_recall": [{"source_class": 0, "matched": matched, "total": gt, "recall": ratio(matched, gt)}]}}


def expected():
    return ExpectedCohort(samples=200, positive=100, negative=100, ground_truth_instances=20)


def test_development_boundary_rates_are_exact_and_never_release_or_zero_confidence():
    result = check_development_targets(evaluation(), expected())
    assert result["development_targets_met"] is True
    assert result["release_qualified"] is False and result["confidence"] is None
    assert check_development_targets(evaluation(tp=94), expected())["development_targets_met"] is False
    assert check_development_targets(evaluation(fp=3), expected())["development_targets_met"] is False
    # Location is descriptive; an invented 50% acceptance cutoff is absent.
    assert check_development_targets(evaluation(matched=0), expected())["development_targets_met"] is True


@pytest.mark.parametrize("bad", [True, False, float("nan"), float("inf"), -.1, 1.1, "0.95"])
def test_forged_or_non_numeric_rates_fail_closed(bad):
    value = evaluation()
    value["metrics"]["image_recall"] = bad
    with pytest.raises(ValueError):
        check_development_targets(value, expected())


def test_strict_counts_complete_flag_and_unchanged_denominators():
    for key, bad in (("tp", True), ("positive_images", 99), ("completed_samples", 199), ("matched_instances", 31)):
        value = evaluation()
        value["counts"][key] = bad
        with pytest.raises(ValueError):
            check_development_targets(value, expected())
    value = evaluation(); value["complete"] = 1
    with pytest.raises(ValueError):
        check_development_targets(value, expected())
    value = evaluation(); value["metrics"]["normal_image_fpr"] = 0
    with pytest.raises(ValueError, match="contradicts"):
        check_development_targets(value, expected())


def test_engine_failure_is_neither_normal_nor_excluded_from_denominators():
    value = evaluation()
    value.update(complete=False, engine_errors={"synthetic-image": "explicit-test-error"}, metrics=None)
    value["counts"]["completed_samples"] = 199
    result = check_development_targets(value, expected())
    assert result["development_targets_met"] is None
    assert result["image_recall"] is None and result["normal_image_fpr"] is None
    value["metrics"] = evaluation()["metrics"]
    with pytest.raises(ValueError, match="Incomplete"):
        check_development_targets(value, expected())


def test_missing_image_class_stays_undefined_not_zero_fpr():
    value = evaluation(tp=100, fp=0, positive=100, negative=0)
    result = check_development_targets(value, ExpectedCohort(samples=100, positive=100, negative=0, ground_truth_instances=20))
    assert result["normal_image_fpr"] is None
    assert result["development_targets_met"] is None


@pytest.fixture
def release_fixture(tmp_path):
    model_pin = pin(tmp_path / "synthetic-model.bin", b"explicit-test-placeholder-never-deserialized")
    runtime = {"device": "explicit-synthetic-test-only"}
    policy = {"threshold": .5, "meaning": "synthetic-test-only"}
    provenance = {"source": "explicit-synthetic-test-only"}
    registration = pin(tmp_path / "registration.json", {"runtime": runtime, "policy": policy, "provenance": provenance})
    binding = ModelBinding(model_id="synthetic-model", model_version="v1", model_sha256=model_pin.sha256,
                           runtime_sha256=digest(runtime), inference_policy_sha256=digest(policy), provenance_sha256=digest(provenance))
    model = ReleaseModel(binding=binding, checkpoint=model_pin, runtime=JsonPart(file=registration, selector=("runtime",)),
                         inference_policy=JsonPart(file=registration, selector=("policy",)), provenance=JsonPart(file=registration, selector=("provenance",)))
    cohort = ExpectedCohort(samples=2, positive=1, negative=1, ground_truth_instances=1)
    roles, documents, reports = {}, {}, {}
    for number, role in enumerate(("calibration_validation", "final_test")):
        members = [{"image_sha256": str(number * 2 + i + 1) * 64,
                    "decoded_pixel_sha256": str(number * 2 + i + 5) * 64} for i in range(2)]
        fingerprint = digest(sorted((row["image_sha256"], row["decoded_pixel_sha256"]) for row in members))
        report = {"split_role": role, "split_fingerprint": fingerprint, "sample_count": 2,
                  "model_id": binding.model_id, "model_version": binding.model_version,
                  "model_binding": binding.model_dump(), "product_families": ["surface"], "method": "explicit-test-only",
                  "evaluation": evaluation(tp=1, fp=0, positive=1, negative=1, gt=1, matched=1, predicted=1)}
        if role == "calibration_validation":
            report["calibration_id"] = "explicit-test-calibration"
        reports[role] = report
        report_pin = pin(tmp_path / (role + "-report.json"), report)
        document = {"schema_version": 1, "role": role, "original_role": role, "binding": binding.model_dump(),
                    "product_families": ["surface"], "members": members, "expected": cohort.model_dump(),
                    "complete": True, "used_for_tuning": False, "physical_identity_verified": True,
                    "report": {"path": str(report_pin.path), "sha256": report_pin.sha256}}
        documents[role] = document
        roles[role] = pin(tmp_path / (role + "-evidence.json"), document)
    cal_report = FilePin.model_validate(documents["calibration_validation"]["report"])
    proof = CalibrationProof("explicit-test-calibration", binding.model_id, binding.model_version, ("surface",), cal_report.path, cal_report.sha256)
    audit = {"schema_version": 1, "verified": True, "records": [row | {"prior_uses": []} for doc in documents.values() for row in doc["members"]]}
    return {"root": tmp_path, "model": model, "roles": roles, "documents": documents, "reports": reports,
            "proof": proof, "audit": audit, "audit_pin": pin(tmp_path / "exposure-audit.json", audit)}


def diagnose(fixture):
    return release_diagnostics(fixture["model"], ("surface",), calibration_evidence=fixture["roles"]["calibration_validation"],
                               final_evaluation_evidence=fixture["roles"]["final_test"], exposure_audit=fixture["audit_pin"],
                               calibration_proof=fixture["proof"])


def test_complete_role_contract_does_not_bypass_existing_production_registration(release_fixture):
    result = diagnose(release_fixture)
    assert result["release_contract_ready"] is True
    assert result["release_qualified"] is False and result["factory_qualified"] is False
    assert result["confidence"] is None
    assert result["pending_reasons"] == ["production_model_registration_unavailable"]
    with pytest.raises(ValueError, match="Production"):
        ModelRegistration("synthetic-model", "v1", "Synthetic", role="production")


def test_missing_calibration_preserves_none_and_internal_pending_reasons(release_fixture):
    result = release_diagnostics(release_fixture["model"], ("surface",))
    assert result["confidence"] is None and result["release_qualified"] is False
    assert "calibration_validation_evidence_missing" in result["pending_reasons"]
    assert result["audience"] == "internal_development_only"


@pytest.mark.parametrize("use", ["training", "model_selection", "threshold_selection", "test_used_for_tuning", "test_evaluated"])
def test_role_rename_does_not_erase_byte_or_pixel_exposure(release_fixture, use):
    fixture = release_fixture
    # A different byte hash with identical decoded pixels still carries history.
    fixture["audit"]["records"][-1]["image_sha256"] = "a" * 64
    fixture["audit"]["records"][-1]["prior_uses"] = [use]
    fixture["audit_pin"] = pin(fixture["root"] / "exposure-audit.json", fixture["audit"])
    result = diagnose(fixture)
    assert result["release_contract_ready"] is False
    assert "final_test_previous_byte_or_pixel_exposure" in result["pending_reasons"]


def test_test_used_for_tuning_and_repurposed_original_role_are_blocked(release_fixture):
    fixture = release_fixture
    document = fixture["documents"]["final_test"]
    document.update(original_role="DEV", used_for_tuning=True)
    fixture["roles"]["final_test"] = pin(fixture["root"] / "final_test-evidence.json", document)
    result = diagnose(fixture)
    assert "final_test_original_role_repurposed" in result["pending_reasons"]
    assert "final_test_used_for_tuning" in result["pending_reasons"]


def test_single_model_runtime_policy_calibration_binding_cannot_be_swapped(release_fixture):
    fixture = release_fixture
    with pytest.raises(ValueError, match="Exactly one"):
        release_diagnostics([fixture["model"], fixture["model"]], ("surface",))
    changed = fixture["model"].model_copy(update={"binding": fixture["model"].binding.model_copy(update={"inference_policy_sha256": "f" * 64})})
    with pytest.raises(ValueError, match="policy"):
        release_diagnostics(changed, ("surface",))
    document = fixture["documents"]["final_test"]
    document["binding"]["model_sha256"] = "f" * 64
    fixture["roles"]["final_test"] = pin(fixture["root"] / "final_test-evidence.json", document)
    result = diagnose(fixture)
    assert "final_test_model_runtime_policy_binding_mismatch" in result["pending_reasons"]


def test_changed_pins_and_wildcard_coverage_are_rejected(release_fixture):
    fixture = release_fixture
    fixture["model"].checkpoint.path.write_bytes(b"modified-synthetic-placeholder")
    with pytest.raises(ValueError, match="changed"):
        diagnose(fixture)
    with pytest.raises(ValueError, match="coverage"):
        release_diagnostics(None, ("all_products",))


def test_role_flags_and_counts_do_not_coerce_bool_or_text(release_fixture):
    document = deepcopy(release_fixture["documents"]["final_test"])
    for field, bad in (("complete", 1), ("used_for_tuning", "false"), ("schema_version", True)):
        with pytest.raises(ValueError):
            RoleEvidence.model_validate(document | {field: bad})


def test_calibration_final_decoded_pixels_must_be_disjoint_even_with_new_bytes(release_fixture):
    fixture = release_fixture
    document = fixture["documents"]["final_test"]
    document["members"][-1]["decoded_pixel_sha256"] = fixture["documents"]["calibration_validation"]["members"][0]["decoded_pixel_sha256"]
    fixture["audit"]["records"][-1]["decoded_pixel_sha256"] = document["members"][-1]["decoded_pixel_sha256"]
    report = fixture["reports"]["final_test"]
    report["split_fingerprint"] = digest(sorted((row["image_sha256"], row["decoded_pixel_sha256"]) for row in document["members"]))
    report_pin = pin(fixture["root"] / "final_test-report.json", report)
    document["report"] = {"path": str(report_pin.path), "sha256": report_pin.sha256}
    fixture["roles"]["final_test"] = pin(fixture["root"] / "final_test-evidence.json", document)
    fixture["audit_pin"] = pin(fixture["root"] / "exposure-audit.json", fixture["audit"])
    result = diagnose(fixture)
    assert "calibration_and_final_share_bytes_or_pixels" in result["pending_reasons"]
    assert result["release_contract_ready"] is False


@pytest.fixture
def comparison_fixture(tmp_path, monkeypatch):
    import mnc_harness.comparison as comparison
    from mnc_harness.development_data import SourceBox
    from mnc_harness.comparison import evaluate_development_predictions, predictions_from_result
    monkeypatch.setattr(comparison, "verify_candidate", lambda value: {"paths": {}})
    dataset_pin = pin(tmp_path / "dataset.json", {"purpose": "explicit-synthetic-test-only"})
    identities = ("a" * 64, "b" * 64)
    descriptors = tuple(SimpleNamespace(sample_id=identity, image_sha256=str(n + 3) * 64, width=1024, height=600)
                        for n, identity in enumerate(identities))
    labels = (SimpleNamespace(sample_id=identities[0], is_defect=True, group_id="synthetic-group",
                              boxes=(SourceBox(source_class=0, yolo_center_xywh=(.25, .25, .1, .1)),)),
              SimpleNamespace(sample_id=identities[1], is_defect=False, group_id="synthetic-group", boxes=()))
    dataset = SimpleNamespace(model_inputs=lambda role: descriptors, trusted_labels=lambda role: labels,
                              manifest_path=dataset_pin.path, manifest_sha256=dataset_pin.sha256,
                              manifest=SimpleNamespace(dataset_id="synthetic-data", product_family="synthetic_surface", physical_identity_verified=False))
    candidate = {"candidate_id": "explicit-synthetic-comparison", "kind": "fasterrcnn_r50_fpn_v2",
                 "policy": {"image_threshold": .1, "region_threshold": .1, "visible_cap": 12},
                 "runtime": {"package_versions": {"synthetic-test-package": "1"}},
                 "artifacts": {"checkpoint": {"sha256": "2" * 64}},
                 "provenance": {"comparison_implementation": {"worker": {"sha256": "1" * 64}}, "training_overlap": {"known": 0}}}
    candidate_pin = pin(tmp_path / "candidate.json", candidate)
    result = {"schema_version": 1, "candidate_id": candidate["candidate_id"], "candidate_sha256": digest(candidate),
              "device": "cpu", "source_labels_supplied_to_model": False, "runtime_versions": {"synthetic-test-package": "1"},
              "worker_code_sha256": "1" * 64, "elapsed_seconds": 1, "samples": []}
    for n, descriptor in enumerate(descriptors):
        result["samples"].append({"sample_id": descriptor.sample_id, "image_sha256": descriptor.image_sha256,
                                  "image_width": descriptor.width, "image_height": descriptor.height,
                                  "error": None, "detections": [{"bbox": [.2, .2, .3, .3], "score": .9, "model_class": 1}] if n == 0 else []})
    run = tmp_path / "owned-run"
    receipt_path = run / "workers/synthetic-owned-worker/receipt.json"
    receipt = {"state": "succeeded", "cleanup_verified": True, "payload_cleanup_verified": True, "remaining_processes": 0,
               "worker_module": "mnc_harness.adapters.comparison_worker", "process_group": "private_windows_job", "max_cpu_threads": 4,
               "manifest_sha256": digest(candidate), "request_sha256": "c" * 64,
               "output_sha256": hashlib.sha256(json.dumps(result, ensure_ascii=False, allow_nan=False).encode()).hexdigest(),
               "run_id": receipt_path.parent.name, "cwd": str(receipt_path.parent)}
    pin(receipt_path, receipt)
    artifact = {"candidate": candidate, "request_sha256": receipt["request_sha256"], "result": result,
                "receipt_path": str(receipt_path), "receipt": receipt}
    artifact_pin = pin(run / "results/batch-0000.json", artifact)
    request = {"samples": [{"sample_id": row.sample_id, "image_sha256": row.image_sha256,
                            "image_width": row.width, "image_height": row.height} for row in descriptors]}
    scored = evaluate_development_predictions(dataset, predictions_from_result(result, candidate, request))
    document = {"candidate_id": candidate["candidate_id"], "candidate_sha256": digest(candidate), "native_policy": scored,
                "receipts": [{"artifact": str(artifact_pin.path), "sha256": artifact_pin.sha256, "receipt": str(receipt_path)}]}
    report_pin = pin(run / "result.json", document)
    return {"dataset": dataset, "candidate_pin": candidate_pin, "document": document, "report_pin": report_pin,
            "artifact": artifact, "artifact_pin": artifact_pin, "receipt_path": receipt_path}


def test_trusted_bridge_recomputes_full_gt_and_preserves_exact_model_policy_binding(comparison_fixture):
    fixture = comparison_fixture
    result = assess_comparison_development(fixture["report_pin"], fixture["candidate_pin"], fixture["dataset"])
    assert result["development_targets_met"] is True
    assert result["binding"]["model_sha256"] == "2" * 64
    assert result["counts"]["expected_samples"] == 2
    assert result["release_qualified"] is False and result["confidence"] is None


@pytest.mark.parametrize("fault", ["summary_metric", "candidate_binding", "raw_output", "cleanup", "duplicate_membership"])
def test_trusted_bridge_rejects_forged_metrics_outputs_receipts_and_membership(comparison_fixture, fault):
    fixture = comparison_fixture
    if fault == "summary_metric":
        fixture["document"]["native_policy"]["metrics"]["image_recall"] = .5
    elif fault == "candidate_binding":
        fixture["document"]["candidate_sha256"] = "f" * 64
    elif fault == "raw_output":
        fixture["artifact"]["result"]["samples"][0]["detections"][0]["score"] = .8
    elif fault == "cleanup":
        fixture["artifact"]["receipt"]["payload_cleanup_verified"] = False
        pin(fixture["receipt_path"], fixture["artifact"]["receipt"])
    elif fault == "duplicate_membership":
        fixture["document"]["receipts"] *= 2
    artifact_pin = pin(fixture["artifact_pin"].path, fixture["artifact"])
    for entry in fixture["document"]["receipts"]:
        entry["sha256"] = artifact_pin.sha256
    report_pin = pin(fixture["report_pin"].path, fixture["document"])
    with pytest.raises(ValueError):
        assess_comparison_development(report_pin, fixture["candidate_pin"], fixture["dataset"])


def test_receipt_path_escape_is_rejected_before_opening_unrelated_file(comparison_fixture, tmp_path, monkeypatch):
    fixture = comparison_fixture
    outside = tmp_path / "unrelated/receipt.json"
    pin(outside, {"purpose": "must-not-open"})
    fixture["document"]["receipts"][0]["receipt"] = str(outside)
    report_pin = pin(fixture["report_pin"].path, fixture["document"])
    original_read = Path.read_text
    def guarded_read(path, *args, **kwargs):
        assert path.resolve() != outside.resolve(), "Unrelated receipt must not be opened"
        return original_read(path, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", guarded_read)
    with pytest.raises(ValueError, match="owned run"):
        assess_comparison_development(report_pin, fixture["candidate_pin"], fixture["dataset"])
