"""Synthetic outputs and owned receipt fixtures; no model, CUDA or SSH."""

from copy import deepcopy
import hashlib
import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

import mnc_harness.dfine_evaluation as bridge
from mnc_harness.development_data import SourceBox
from mnc_harness.dfine_training import TRAIN_CONTRACT_SHA256, digest, global_nms
from mnc_harness.evaluation import FilePin


def pin(path, value):
    raw = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False, allow_nan=False).encode()
    path.write_bytes(raw)
    return FilePin(path=path.resolve(), sha256=hashlib.sha256(raw).hexdigest())


def policy():
    return {"schema_version": 1, "policy_version": "dfine_native1024_stride512_global100_v1",
        "tile_size": 1024, "stride": 512, "score_floor": .005, "global_nms_iou": .5,
        "global_top_k": 100, "common_top_k": 5, "source_class": 0,
        "comparison": "score_greater_than_or_equal", "scores_are_calibrated_probabilities": False,
        "image_threshold": .5, "region_threshold": .1}


def request_row(number):
    identity = digest(["opaque", number])
    return {"sample_id": identity, "image_path": "/owned/" + identity + ".image",
        "image_sha256": digest(["bytes", number]), "decoded_pixel_sha256": digest(["pixels", number]),
        "width": 2448, "height": 2048}


def result(request, *, checkpoint_sha256="a" * 64):
    samples = {}
    for sample in request["samples"]:
        raw = [{"bbox": [.2, .2, .3, .3], "score": .8, "source_class": 0, "tile_index": 0, "query_index": 0}]
        samples[sample["sample_id"]] = {"raw_detections": raw, "detections": global_nms(raw),
            "tile_count": 12, "image_sha256": sample["image_sha256"]}
    return {"schema_version": 1, "checkpoint_sha256": checkpoint_sha256,
        "contract_sha256": TRAIN_CONTRACT_SHA256, "score_floor": .005, "global_nms_iou": .5,
        "global_top_k": 100, "coordinate_system": "normalized_original_xyxy", "samples": samples,
        "scores_are_calibrated_probabilities": False}


def request():
    return {"schema_version": 1, "role": "DEV_INPUTS_ONLY", "samples": [request_row(0)]}


def test_native_original_coordinates_use_explicit_image_gate_and_no_confidence():
    values = bridge.predictions_from_dfine_result(result(request()), request(), policy())
    prediction = next(iter(values.values()))
    assert prediction.image_defective is True
    assert prediction.boxes[0].x == .2 and prediction.boxes[0].width == pytest.approx(.1)
    changed_policy = policy() | {"image_threshold": .9}
    normal = next(iter(bridge.predictions_from_dfine_result(result(request()), request(), changed_policy).values()))
    assert normal.image_defective is False and not normal.boxes
    assert "confidence" not in prediction.model_dump()


def test_native100_and_common5_keep_the_identical_image_decision():
    requested = request()
    value = result(requested)
    row = next(iter(value["samples"].values()))
    raw = [{"bbox": [i / 20, .1, i / 20 + .01, .11], "score": .8 - i / 100,
            "source_class": 0, "tile_index": 0, "query_index": i} for i in range(12)]
    row.update(raw_detections=raw, detections=global_nms(raw))
    native = next(iter(bridge.predictions_from_dfine_result(value, requested, policy()).values()))
    common = next(iter(bridge.predictions_from_dfine_result(value, requested, policy(), common_top5=True).values()))
    assert len(native.boxes) == 12 and len(common.boxes) == 5
    assert native.image_defective is common.image_defective is True
    assert len(row["raw_detections"]) == 12


@pytest.mark.parametrize("mutation", [
    lambda value: value.update(coordinate_system="tile_pixels"),
    lambda value: value.update(scores_are_calibrated_probabilities=True),
    lambda value: value.update(global_top_k=12),
    lambda value: next(iter(value["samples"].values())).update(tile_count=9),
    lambda value: next(iter(value["samples"].values()))["raw_detections"][0].update(source_class=True),
    lambda value: next(iter(value["samples"].values()))["raw_detections"][0].update(score=float("nan")),
    lambda value: next(iter(value["samples"].values()))["raw_detections"][0].update(bbox=[0, 0, 2448, 2048]),
    lambda value: next(iter(value["samples"].values()))["raw_detections"].append(next(iter(value["samples"].values()))["raw_detections"][0]),
    lambda value: next(iter(value["samples"].values())).update(detections=[]),
    lambda value: value["samples"].clear(),
])
def test_invalid_raw_outputs_identity_geometry_or_nms_fail_closed(mutation):
    value = result(request())
    mutation(value)
    with pytest.raises(ValueError):
        bridge.predictions_from_dfine_result(value, request(), policy())


def test_label_bearing_request_or_policy_change_cannot_enter_conversion():
    requested = request()
    requested["samples"][0]["boxes"] = []
    with pytest.raises(ValueError):
        bridge.predictions_from_dfine_result(result(request()), requested, policy())
    with pytest.raises(ValueError):
        bridge.predictions_from_dfine_result(result(request()), request(), policy() | {"confidence": .9})


@pytest.fixture
def evaluation_fixture(tmp_path, monkeypatch):
    """Replace only official asset preflight with an explicit synthetic registry.

    Pin verification of all batch artifacts, result schema/NMS, callback binding,
    actual existing comparison scorers and qualification checks remain active.
    """
    dataset_id = "explicit-synthetic-dfine-parent-test"
    labels, descriptors, records, rows = [], [], [], []
    for i in range(175):
        record_id = "synthetic-" + str(i)
        row = request_row(i)
        row["sample_id"] = hashlib.sha256((dataset_id + "\0" + record_id).encode()).hexdigest()
        row["image_path"] = "/private/" + row["sample_id"] + ".image"
        positive = i < 53
        boxes = [SourceBox(source_class=0, yolo_center_xywh=(.25, .25, .1, .1))] if positive else []
        if i < 16 or 18 <= i < 42:
            boxes.append(SourceBox(source_class=0, yolo_center_xywh=(.65, .65, .1, .1)))
        labels.append(SimpleNamespace(sample_id=row["sample_id"], is_defect=positive, boxes=tuple(boxes), group_id="candidate-1"))
        descriptors.append(SimpleNamespace(**{key: row[key] for key in ("sample_id", "image_sha256", "width", "height")}))
        records.append(SimpleNamespace(sample_id=record_id, effective_role="DEV", original_split="validation",
            image_sha256=row["image_sha256"], decoded_pixel_sha256=row["decoded_pixel_sha256"]))
        rows.append(row)
    manifest_path = Path(__file__).resolve().parents[1] / "configs/data/solidair-surface-v1.manifest.json"
    dataset = SimpleNamespace(files_checked=True, manifest_path=manifest_path,
        manifest_sha256=bridge.ORIGINAL_TRAIN_SOURCE_MANIFEST_SHA256,
        manifest=SimpleNamespace(dataset_id=dataset_id, physical_identity_verified=False,
            qualified_for_final=False, product_family="synthetic_surface_proxy"), records=records,
        trusted_labels=lambda role: tuple(labels) if role == "DEV" else (),
        model_inputs=lambda role: tuple(descriptors) if role == "DEV" else ())
    selected = sorted(row["sample_id"] for row in rows[18:])
    cohort = pin(tmp_path / "clean157.json", {"schema_version": 1, "cohort_id": "explicit-test-common157",
        "dataset_manifest_sha256": dataset.manifest_sha256, "selection_basis": "explicit synthetic historical partition",
        "sample_ids": selected, "excluded_sample_ids": sorted(row["sample_id"] for row in rows[:18]),
        "membership_sha256": digest(selected), "physical_identity_verified": False, "qualified_for_final": False})
    placeholder = pin(tmp_path / "never-deserialized-model.bin", b"explicit-test-placeholder-never-deserialized")
    kwargs = {name: placeholder for name in bridge.DfineEvaluationRegistration.model_fields if name not in {"schema_version", "model_id", "model_version"}}
    kwargs.update(dataset_manifest=FilePin(path=manifest_path, sha256=dataset.manifest_sha256), common_clean_cohort=cohort)
    kwargs.update(runtime_registration=pin(tmp_path / "runtime.json", {"explicit_fixture_only": True}),
                  inference_policy=pin(tmp_path / "policy.json", policy()))
    registration = bridge.DfineEvaluationRegistration(schema_version=1, model_id="synthetic-dfine", model_version="fixture-v1", **kwargs)
    registration_pin = pin(tmp_path / "registration.json", registration.model_dump(mode="json"))
    train = {"samples": [{"image_sha256": digest(["synthetic-train-bytes", i]),
                          "decoded_pixel_sha256": digest(["synthetic-train-pixels", i])} for i in range(542)]}
    calls = []
    def preflight(checked_pin):
        bridge._verify_pin(checked_pin)
        calls.append(checked_pin.sha256)
        return registration, policy(), train, {"explicit-synthetic-checkpoint-binding": True}
    monkeypatch.setattr(bridge, "verify_evaluation_registration", preflight)

    class ExplicitFixtureVerifier:
        def __init__(self): self.fault = None
        def verify_execution(self, evidence, *, expected):
            if self.fault == "barebool": return True
            values = dict(expectation_sha256=expected.fingerprint, verifier_id="explicit-test-only-not-real-OS-proof",
                job_id=evidence.owned_root.name, own_uid=1001, worker_pid=300, worker_start_ticks=123456,
                worker_pgid=300, remote_cwd="/private/" + evidence.owned_root.name, worker_exit_code=0,
                remaining_worker_processes=0, remaining_cgroup_processes=0, remaining_owned_gpu_processes=0,
                unit_inactive=True, guardian_identity_absent=True, source_pins_unchanged=True,
                input_pins_unchanged=True, runtime_tree_reverified=True)
            if self.fault: values[self.fault[0]] = self.fault[1]
            return bridge.VerifiedDfineExecution(**values)
    verifier = ExplicitFixtureVerifier()

    def batch(indices):
        root = tmp_path / str(uuid4())
        root.mkdir()
        requested = {"schema_version": 1, "role": "DEV_INPUTS_ONLY", "samples": [rows[i] for i in indices]}
        output = result(requested, checkpoint_sha256=placeholder.sha256)
        for i in indices:
            if i >= 53:
                output["samples"][rows[i]["sample_id"]].update(raw_detections=[], detections=[])
        return bridge.DfineBatchEvidence(root, pin(root / "request.json", requested), pin(root / "output.json", output),
            pin(root / "guard-receipt.json", {"explicit_fixture_only": True}),
            pin(root / "post-exit-audit.json", {"explicit_fixture_only": True}),
            pin(root / "runtime-receipt.json", {"explicit_fixture_only": True}))
    return SimpleNamespace(dataset=dataset, registration=registration, registration_pin=registration_pin,
        verifier=verifier, batch=batch, rows=rows, calls=calls, train=train)


def evaluate(fixture, batches):
    return bridge.evaluate_dfine_batches(fixture.dataset, fixture.registration_pin, tuple(batches), verifier=fixture.verifier)


def test_full175_and_fixed_clean157_use_existing_scorers_and_target_contracts(evaluation_fixture):
    f = evaluation_fixture
    report = evaluate(f, [f.batch(range(100)), f.batch(range(100, 175))])
    assert report["native_policy"]["counts"]["expected_samples"] == 175
    assert report["native_policy"]["counts"]["ground_truth_instances"] == 93
    clean = report["common_clean_dev"]["native_policy"]
    assert clean["counts"]["expected_samples"] == 157 and clean["counts"]["ground_truth_instances"] == 59
    assert clean["counts"]["positive_images"] == 35 and clean["counts"]["negative_images"] == 122
    assert report["native_policy"]["metrics"]["image_recall"] == 1
    assert report["native_policy"]["metrics"]["normal_image_fpr"] == 0
    assert report["native_policy"]["metrics"]["location_recall"] == pytest.approx(53 / 93)
    assert report["development_targets"]["native_policy"]["development_targets_met"] is True
    assert report["confidence"] is None and report["release_qualified"] is False
    assert report["physical_identity_verified"] is False and clean["independent_final_test"] is False
    assert len(f.calls) == 2  # Reverified after scoring.


def test_missing_excluded18_also_suppresses_otherwise_complete_clean157(evaluation_fixture):
    f = evaluation_fixture
    report = evaluate(f, [f.batch(range(18, 175))])
    assert report["native_policy"]["counts"]["expected_samples"] == 175
    assert report["native_policy"]["counts"]["completed_samples"] == 157
    assert report["native_policy"]["metrics"] is None and report["common_clean_dev"] is None
    assert report["development_targets"]["native_policy"]["development_targets_met"] is None


def test_binding_reuses_existing_release_model_canonical_json_contract(evaluation_fixture):
    from mnc_harness.qualification import JsonPart, ModelBinding, ReleaseModel
    f = evaluation_fixture
    report = evaluate(f, [f.batch(range(175))])
    registration = f.registration
    release_model = ReleaseModel(binding=ModelBinding(**report["binding"]), checkpoint=registration.checkpoint,
        runtime=JsonPart(file=registration.runtime_registration),
        inference_policy=JsonPart(file=registration.inference_policy),
        provenance=JsonPart(file=f.registration_pin))
    release_model.verify()  # Does not deserialize/load the synthetic checkpoint.


@pytest.mark.parametrize("fault", ["barebool", ("expectation_sha256", "0" * 64),
    ("remaining_worker_processes", 1), ("remaining_cgroup_processes", 1), ("remaining_owned_gpu_processes", 1),
    ("guardian_identity_absent", False), ("runtime_tree_reverified", False), ("worker_exit_code", 1),
    ("source_pins_unchanged", False), ("input_pins_unchanged", False), ("worker_pgid", 301)])
def test_unverified_cleanup_and_unbound_receipts_cannot_publish_metrics(evaluation_fixture, fault):
    f = evaluation_fixture
    f.verifier.fault = fault
    with pytest.raises(ValueError, match="execution_cleanup_unverified"):
        evaluate(f, [f.batch(range(175))])


def test_default_verifier_is_unavailable_even_with_other_artifacts_present(evaluation_fixture):
    f = evaluation_fixture
    with pytest.raises(ValueError, match="concrete_execution_verifier_unavailable"):
        bridge.evaluate_dfine_batches(f.dataset, f.registration_pin, (f.batch(range(175)),))


def test_repeated_input_or_changed_output_receipt_is_rejected(evaluation_fixture):
    f = evaluation_fixture
    one = f.batch(range(100))
    with pytest.raises(ValueError, match="repeated_dev_member"):
        evaluate(f, [one, one])
    one.result.path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="artifact_pin_changed"):
        evaluate(f, [one])


def test_train_dev_byte_or_decoded_pixel_overlap_is_rejected(evaluation_fixture):
    f = evaluation_fixture
    f.train["samples"][0]["decoded_pixel_sha256"] = f.rows[0]["decoded_pixel_sha256"]
    with pytest.raises(ValueError, match="train_dev_overlap"):
        evaluate(f, [])


def test_pin_parser_rejects_duplicate_json_and_nonfinite_values(tmp_path):
    for raw in (b'{"a":1,"a":2}', b'{"a":NaN}'):
        with pytest.raises(ValueError):
            bridge._read_json(pin(tmp_path / "bad.json", raw))


def test_import_keeps_ml_runtime_unloaded(monkeypatch):
    import builtins
    real = builtins.__import__
    def forbid(name, *args, **kwargs):
        if name.split(".")[0] in {"torch", "torchvision", "src"}:
            raise AssertionError("ML runtime imported")
        return real(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", forbid)
    importlib.reload(bridge)
