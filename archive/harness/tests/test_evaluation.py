"""Synthetic metadata and boxes only. No original models or inference are run."""

import hashlib
import json

import pytest
from PIL import Image
from pydantic import ValidationError

from mnc_harness.evaluation import (
    DatasetBundle, DatasetManifest, EvaluationPrediction, GroundTruthBox,
    NormalizedBox, box_iou, evaluate_predictions, load_dataset, match_boxes,
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def repin(path):
    """Refresh synthetic pins to test semantic validation independently of hashing."""
    manifest = json.loads(path.read_text(encoding="utf-8"))
    protocol_path = path.parent / manifest["protocol"]["path"]
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    for key, protocol_key in (("inputs", "inputs"), ("labels", "labels"), ("inventory", "data_inventory")):
        manifest[key]["sha256"] = digest(path.parent / manifest[key]["path"])
        protocol[f"{protocol_key}_sha256"] = manifest[key]["sha256"]
    write_json(protocol_path, protocol)
    manifest["protocol"]["sha256"] = digest(protocol_path)
    write_json(path, manifest)


@pytest.fixture
def source_manifest(tmp_path):
    image_root = tmp_path / "inputs"
    image_root.mkdir()
    inputs, labels, inventory = [], [], []
    for index, cohort in enumerate(("public", "public", "company_reference")):
        identity = f"sample-{index:03d}"
        image = image_root / f"{identity}.png"
        Image.new("RGB", (100, 80), (index, 20, 30)).save(image)
        inputs.append({"id": identity, "image_path": str(image), "image_sha256": digest(image), "width": 100, "height": 80})
        source = f"test/images/plate_{index}/view.png"
        source_hash = hashlib.sha256(source.encode()).hexdigest()
        boxes = [{"class": 4, "instance": 1, "bbox": [10, 20, 30, 40], "native_pixels": 400}] if index == 1 else []
        labels.append({
            "id": identity, "cohort": cohort, "subset": "synthetic_only", "source": source,
            "group": f"test/plate_{index}", "source_sha256": source_hash, "bytes": 123,
            "original_size": [200, 160], "input_size": [100, 80],
            "transform": {"scale_x": 0.5, "scale_y": 0.5, "left": 0, "top": 0},
            "positive": bool(boxes), "boxes": boxes,
            "nuisance_boxes": [{"class": 3, "instance": 2, "bbox": [50, 50, 60, 60]}] if index == 0 else [],
            "segmentation_sha256": "a" * 64, "instance_sha256": "b" * 64,
        })
        if cohort == "public":
            inventory.append({"source": source, "group": f"test/plate_{index}", "sha256": source_hash, "bytes": 123})
    write_json(tmp_path / "inputs.json", {"source_labels_supplied_to_model": False, "inputs": inputs})
    write_json(tmp_path / "labels.json", labels)
    write_json(tmp_path / "inventory.json", {"all_public_inventory": inventory})
    write_json(tmp_path / "protocol.json", {})
    path = tmp_path / "manifest.json"
    write_json(path, {
        "dataset_id": "synthetic-unit-test-only", "role": "exposed_diagnostic", "exposure": "previously_evaluated",
        "protocol": {"path": "protocol.json", "sha256": "0" * 64},
        "inputs": {"path": "inputs.json", "sha256": "0" * 64},
        "labels": {"path": "labels.json", "sha256": "0" * 64},
        "inventory": {"path": "inventory.json", "sha256": "0" * 64}, "image_root": "inputs",
        "classes": [{"code": 4, "name": "scratch", "role": "target"}, {"code": 3, "name": "fingerprint", "role": "nuisance"}],
        "expected_counts": {"samples": 2, "positive": 1, "negative": 1, "groups": 2, "target_instances": 1},
    })
    repin(path)
    return path


def update_source(path, name, mutate):
    target = path.parent / name
    value = json.loads(target.read_text(encoding="utf-8"))
    mutate(value)
    write_json(target, value)
    repin(path)


def box(x=0.1, y=0.25, width=0.2, height=0.25):
    return NormalizedBox(x=x, y=y, width=width, height=height)


def ground_truth(region, instance=1):
    return GroundTruthBox(box=region, source_class=4, instance_id=instance, source_bbox_xyxy=(0, 0, 1, 1))


def complete_predictions():
    return {
        "sample-000": {"image_defective": False},
        "sample-001": {"image_defective": True, "boxes": [box().model_dump()]},
    }


def test_loader_preserves_source_coordinates_classes_group_and_mask_hashes(source_manifest):
    bundle = load_dataset(source_manifest)
    assert bundle.images_verified is True
    assert [sample.id for sample in bundle.samples] == ["sample-000", "sample-001"]
    sample = bundle.samples[1]
    gt = sample.gt_boxes[0]
    assert gt.box.model_dump() == pytest.approx(box().model_dump())
    assert gt.source_bbox_xyxy == (10, 20, 30, 40)
    assert gt.source_class == 4 and sample.group_id == "test/plate_1"
    original = json.loads(sample.source_label_json)
    assert original["transform"]["scale_x"] == 0.5
    assert original["segmentation_sha256"] == "a" * 64
    assert hashlib.sha256(sample.source_label_json.encode()).hexdigest() == sample.source_label_sha256
    assert not bundle.samples[0].is_defect and len(bundle.samples[0].nuisance_boxes) == 1
    with pytest.raises(ValidationError):
        gt.box.x = 0.8


@pytest.mark.parametrize("field,value", [("role", "final_test"), ("role", "calibration_validation"), ("exposure", "unseen")])
def test_previously_evaluated_role_cannot_be_promoted(source_manifest, field, value):
    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    manifest[field] = value
    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(manifest)


@pytest.mark.parametrize("name", ["protocol.json", "inputs.json", "labels.json", "inventory.json"])
def test_changed_source_is_rejected_before_loading(source_manifest, name):
    target = source_manifest.parent / name
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(ValueError, match="integrity"):
        load_dataset(source_manifest)


def test_manifest_pin_must_agree_with_the_pinned_source_protocol(source_manifest):
    target = source_manifest.parent / "inputs.json"
    target.write_bytes(target.read_bytes() + b" ")
    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    manifest["inputs"]["sha256"] = digest(target)
    write_json(source_manifest, manifest)
    with pytest.raises(ValueError, match="pins disagree"):
        load_dataset(source_manifest)


def test_input_image_change_is_rejected(source_manifest):
    Image.new("RGB", (100, 80), "red").save(source_manifest.parent / "inputs" / "sample-001.png")
    with pytest.raises(ValueError, match="image integrity"):
        load_dataset(source_manifest)


def test_image_size_is_checked_independently_of_the_image_hash(source_manifest):
    image = source_manifest.parent / "inputs" / "sample-001.png"
    Image.new("RGB", (200, 80)).save(image)
    update_source(source_manifest, "inputs.json", lambda data: data["inputs"][1].update(image_sha256=digest(image)))
    with pytest.raises(ValueError, match="Decoded image dimensions"):
        load_dataset(source_manifest)


def test_source_hash_provenance_is_checked_against_inventory(source_manifest):
    update_source(source_manifest, "labels.json", lambda data: data[1].update(source_sha256="f" * 64))
    with pytest.raises(ValueError, match="provenance"):
        load_dataset(source_manifest)


def test_model_inputs_may_not_declare_ground_truth_leakage(source_manifest):
    update_source(source_manifest, "inputs.json", lambda data: data.update(source_labels_supplied_to_model=True))
    with pytest.raises(ValueError, match="leakage"):
        load_dataset(source_manifest)


def test_input_root_prevents_path_escape(source_manifest):
    update_source(source_manifest, "inputs.json", lambda data: data["inputs"][1].update(image_path="../outside.png"))
    with pytest.raises(ValueError, match="escaped"):
        load_dataset(source_manifest)


def test_unknown_class_is_not_silently_mapped(source_manifest):
    update_source(source_manifest, "labels.json", lambda data: data[1]["boxes"][0].update({"class": 88}))
    with pytest.raises(ValueError, match="Unregistered source class"):
        load_dataset(source_manifest)


def test_original_label_positivity_cannot_be_inferred_from_directory_name(source_manifest):
    update_source(source_manifest, "labels.json", lambda data: data[0].update(positive=True))
    with pytest.raises(ValueError, match="positivity"):
        load_dataset(source_manifest)


def test_duplicate_input_ids_fail_instead_of_collapsing_records(source_manifest):
    update_source(source_manifest, "inputs.json", lambda data: data["inputs"].append(data["inputs"][0]))
    with pytest.raises(ValueError, match="duplicate"):
        load_dataset(source_manifest)


def test_subpixel_ground_truth_is_retained(source_manifest):
    update_source(source_manifest, "labels.json", lambda data: data[1]["boxes"][0].update(bbox=[10, 20, 10.01, 20.02]))
    gt = load_dataset(source_manifest).samples[1].gt_boxes[0]
    assert gt.box.width == pytest.approx(0.0001)
    assert gt.box.height == pytest.approx(0.00025)


def test_metadata_only_bundle_cannot_produce_performance_metrics(source_manifest):
    bundle = load_dataset(source_manifest, verify_images=False)
    with pytest.raises(ValueError, match="integrity must be checked"):
        evaluate_predictions(bundle, complete_predictions())


def test_bundle_cannot_drop_samples_while_retaining_the_manifest(source_manifest):
    bundle = load_dataset(source_manifest)
    with pytest.raises(ValueError, match="full cohort"):
        DatasetBundle(**{**bundle.model_dump(), "samples": [bundle.samples[1]]})


def test_complete_predictions_have_auditable_counts_and_class_agnostic_locations(source_manifest):
    report = evaluate_predictions(load_dataset(source_manifest), complete_predictions())
    assert report["complete"] and report["role"] == "exposed_diagnostic"
    assert report["counts"]["tp"] == report["counts"]["tn"] == 1
    assert report["counts"]["matched_instances"] == 1
    assert report["metrics"]["image_recall"] == 1
    assert report["metrics"]["normal_image_fpr"] == 0
    assert report["metrics"]["location_recall"] == 1
    assert report["metrics"]["per_source_class_location_recall"][0]["source_class"] == 4
    assert "auroc" not in report["metrics"] and "type_accuracy" not in report["metrics"]


def test_missing_and_failed_predictions_keep_full_denominators(source_manifest):
    bundle = load_dataset(source_manifest)
    report = evaluate_predictions(bundle, {"sample-000": {"image_defective": False}})
    assert report["complete"] is False and report["metrics"] is None
    assert report["counts"]["expected_samples"] == 2 and report["counts"]["positive_images"] == 1
    assert report["missing_sample_ids"] == ["sample-001"]
    report = evaluate_predictions(bundle, {"sample-000": {"image_defective": False}, "sample-001": {"error": "synthetic engine failure"}})
    assert report["metrics"] is None and report["engine_errors"] == {"sample-001": "synthetic engine failure"}
    assert report["counts"]["completed_samples"] == 1 and report["counts"]["expected_samples"] == 2


def test_unknown_prediction_ids_rejected(source_manifest):
    with pytest.raises(ValueError, match="unknown sample"):
        evaluate_predictions(load_dataset(source_manifest), {"unknown": {"image_defective": False}})


def test_normal_false_alarm_and_missed_defect_count_together(source_manifest):
    report = evaluate_predictions(load_dataset(source_manifest), {
        "sample-000": {"image_defective": True, "boxes": [box().model_dump()]},
        "sample-001": {"image_defective": False},
    })
    assert report["counts"]["fp"] == report["counts"]["fn"] == 1
    assert report["metrics"]["image_recall"] == 0 and report["metrics"]["normal_image_fpr"] == 1
    assert report["metrics"]["box_precision"] == 0


def test_duplicate_boxes_cannot_both_match_one_ground_truth(source_manifest):
    predictions = complete_predictions()
    predictions["sample-001"]["boxes"] *= 2
    report = evaluate_predictions(load_dataset(source_manifest), predictions)
    assert report["counts"]["matched_instances"] == 1
    assert report["metrics"]["box_precision"] == 0.5


def test_maximum_matching_recovers_alternative_to_greedy_first_match():
    targets = (ground_truth(box(0, 0, 0.5, 1)), ground_truth(box(0.2, 0, 0.5, 1), 2))
    predictions = (box(0.1, 0, 0.5, 1), box(0, 0, 0.4, 1))
    assert len(match_boxes(predictions, targets)) == 2
    assert box_iou(predictions[1], targets[1].box) < 0.5
    assert match_boxes((predictions[1],), targets) == ((0, 0),)


@pytest.mark.parametrize("threshold", [0, -1, 1.1, float("nan"), float("inf")])
def test_invalid_iou_thresholds_fail(threshold):
    with pytest.raises(ValueError, match="IoU"):
        match_boxes((), (), threshold)


@pytest.mark.parametrize("payload", [
    {}, {"image_defective": "false"}, {"image_defective": False, "error": "failed"},
    {"error": "failed", "boxes": [box().model_dump()]},
    {"image_defective": True, "boxes": [{"x": float("nan"), "y": 0, "width": 0.5, "height": 0.5}]},
    {"image_defective": True, "boxes": [{"x": 0.8, "y": 0, "width": 0.5, "height": 0.5}]},
])
def test_invalid_prediction_never_becomes_a_normal_decision(payload):
    with pytest.raises(ValidationError):
        EvaluationPrediction.model_validate(payload)


def test_empty_prediction_box_precision_is_undefined(source_manifest):
    report = evaluate_predictions(load_dataset(source_manifest), {
        "sample-000": {"image_defective": False}, "sample-001": {"image_defective": False},
    })
    assert report["metrics"]["box_precision"] is None
    assert report["metrics"]["image_precision"] is None


def test_no_normal_images_has_undefined_fpr(source_manifest):
    # Re-register a complete synthetic cohort with one source image, not a subset
    # of the existing registered cohort.
    update_source(source_manifest, "labels.json", lambda data: data.pop(0))
    update_source(source_manifest, "inputs.json", lambda data: data["inputs"].pop(0))
    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    manifest["expected_counts"] = {"samples": 1, "positive": 1, "negative": 0, "groups": 1, "target_instances": 1}
    write_json(source_manifest, manifest)
    report = evaluate_predictions(load_dataset(source_manifest), {"sample-001": complete_predictions()["sample-001"]})
    assert report["metrics"]["normal_image_fpr"] is None
    assert report["metrics"]["balanced_accuracy"] is None
