"""Synthetic bytes/annotations only; no model, factory photo, TEST or GPU use."""

import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from mnc_harness.development_data import (
    DevelopmentDataPolicy, DevelopmentRecord, deterministic_train_group_roles,
    load_development_dataset,
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def repin(path):
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["records"]["sha256"] = digest(path.parent / manifest["records"]["path"])
    manifest["source_manifest"]["sha256"] = manifest["records"]["sha256"]
    write_json(path, manifest)


def change_records(path, change):
    records_path = path.parent / "records.json"
    records = json.loads(records_path.read_text(encoding="utf-8"))
    change(records)
    write_json(records_path, records)
    repin(path)


@pytest.fixture
def registry(tmp_path):
    image_root = tmp_path / "originals"
    image_root.mkdir()
    records = []
    for index in range(4):
        defective = index % 2 == 1
        native_split = "train" if index < 2 else "validation"
        image = image_root / f"{'NOK' if defective else 'OK'}_{index}.png"
        image.write_bytes(f"Synthetic non-image bytes {index}".encode())
        annotation = None
        boxes = []
        if defective:
            label = image_root / f"label_{index}.txt"
            label.write_text("0 0.5 0.5 0.2 0.4\n", encoding="utf-8")
            annotation = {"path": str(label), "sha256": digest(label)}
            boxes = [{"source_class": 0, "yolo_center_xywh": [0.5, 0.5, 0.2, 0.4]}]
        records.append(DevelopmentRecord.model_validate({
            "sample_id": f"sample-{index}", "source_sample_id": f"native-label-bearing-name-{index}",
            "original_split": native_split, "effective_role": "TRAIN" if index < 2 else "DEV",
            "exposure": "previously_fitted_train" if index < 2 else "previously_used_validation",
            "image_path": image.name, "image_sha256": digest(image),
            "decoded_pixel_sha256": hashlib.sha256(f"synthetic-pixels-{index}".encode()).hexdigest(),
            "image_bytes": image.stat().st_size, "width": 100, "height": 80,
            "group_id": f"candidate-group-{index}", "physical_part_id": None,
            "is_defect": defective, "boxes": boxes, "annotation": annotation,
        }).model_dump(mode="json"))
    records_path = tmp_path / "records.json"
    write_json(records_path, records)
    evidence = tmp_path / "evidence.txt"
    evidence.write_text("Explicit synthetic evidence for unit tests only.", encoding="utf-8")
    evidence_pin = {"path": evidence.name, "sha256": digest(evidence)}
    manifest = {
        "dataset_id": "synthetic-development-test-only", "purpose": "provisional_development",
        "product_family": "synthetic", "publisher_split": "unassigned", "qualified_for_final": False,
        "original_split_authority": "Synthetic fixture", "split_strategy": "preserved_original_train_validation",
        "grouping_basis": "conservative_filename_candidates", "physical_identity_verified": False,
        "grouping_limitation": "Synthetic candidate groups are not physical identities.",
        "exposure_notes": "Historically exposed synthetic fixture, never independent final test.",
        "image_root": str(image_root), "records": {"path": "records.json", "sha256": digest(records_path)},
        "source_manifest": {"path": "records.json", "sha256": digest(records_path)},
        "source_format": "registered_records_v1", "source_page": "synthetic://unit-tests-only",
        "source_archive_sha256": "a" * 64, "license_id": "synthetic-fixture", "license_url": "synthetic://license",
        "attribution": "Synthetic tests", "evidence": [
            {"purpose": purpose, "file": evidence_pin} for purpose in ("license", "class_schema", "split_policy", "exposure")],
        "classes": [{"source_code": 0, "source_name": "surface defect", "target_name": "surface_defect", "mapping_basis": "Synthetic class map"}],
        "expected_counts": [{"role": role, "samples": 2, "positive": 1, "negative": 1, "groups": 2, "target_instances": 1} for role in ("TRAIN", "DEV")],
    }
    path = tmp_path / "manifest.json"
    write_json(path, manifest)
    return path


def provisional(registry):
    return load_development_dataset(registry, policy=DevelopmentDataPolicy(allow_provisional_grouping=True))


def test_metadata_audit_reads_no_images_and_default_policy_blocks_model_access(registry, monkeypatch):
    original_read = Path.read_bytes

    def no_images(path):
        assert path.suffix != ".png", "Metadata loading must not read image bytes"
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", no_images)
    bundle = load_development_dataset(registry)
    assert len(bundle.records) == 4 and bundle.files_checked
    assert bundle.manifest.qualified_for_final is False
    for call in (lambda: bundle.model_inputs("DEV"), lambda: bundle.trusted_labels("TRAIN"),
                 lambda: bundle.read_model_image("missing")):
        with pytest.raises(ValueError, match="provisional"):
            call()


def test_explicit_provisional_policy_separates_label_free_descriptors_from_trusted_labels(registry):
    bundle = provisional(registry)
    inputs = bundle.model_inputs("DEV")
    labels = bundle.trusted_labels("DEV")
    assert len(inputs) == len(labels) == 2
    for descriptor, label in zip(inputs, labels):
        assert set(descriptor.model_dump()) == {"sample_id", "image_ref", "image_sha256", "width", "height"}
        assert len(descriptor.sample_id) == 64 and descriptor.sample_id == label.sample_id
        assert "native-label" not in descriptor.model_dump_json()
        assert label.original_split == "validation" and label.exposure == "previously_used_validation"
        assert label.physical_part_id is None
    assert labels[1].boxes[0].source_class == 0
    assert labels[1].boxes[0].normalized_box().model_dump() == pytest.approx({"x": .4, "y": .3, "width": .2, "height": .4})
    assert bundle.read_model_image(inputs[0].sample_id).startswith(b"Synthetic")
    with pytest.raises(ValidationError):
        labels[1].boxes[0].source_class = 3
    with pytest.raises(ValueError, match="Only registered"):
        bundle.model_inputs("TEST")
    with pytest.raises(ValueError, match="Unknown"):
        bundle.read_model_image("a" * 64)


@pytest.mark.parametrize("field", ["group_id", "image_sha256", "decoded_pixel_sha256"])
def test_train_dev_group_and_hash_leakage_rejected(registry, field):
    change_records(registry, lambda rows: rows[2].update({field: rows[0][field]}))
    with pytest.raises(ValueError, match="TRAIN/DEV leakage"):
        provisional(registry)


def test_protected_record_roles_rejected_before_any_protected_file_read(registry, monkeypatch):
    change_records(registry, lambda rows: rows[0].update(original_split="test", image_path="test/secret.png"))
    original_read = Path.read_bytes

    def no_protected(path):
        assert path.name != "secret.png"
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", no_protected)
    with pytest.raises(ValidationError):
        load_development_dataset(registry)


@pytest.mark.parametrize("relative_path", ["../outside.png", "test/secret.png", "qualification/secret.png"])
def test_path_escape_and_protected_image_paths_rejected(registry, relative_path):
    change_records(registry, lambda rows: rows[0].update(image_path=relative_path))
    with pytest.raises(ValueError, match="escaped|Protected"):
        load_development_dataset(registry)


def test_missing_stale_image_and_stale_metadata_are_rejected(registry):
    image = registry.parent / "originals/OK_0.png"
    image.unlink()
    with pytest.raises(ValueError, match="Missing or stale"):
        load_development_dataset(registry)
    image.write_bytes(b"wrong size")
    with pytest.raises(ValueError, match="Missing or stale"):
        load_development_dataset(registry)
    (registry.parent / "records.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="integrity"):
        load_development_dataset(registry)


def test_same_size_image_tampering_fails_at_use_without_reading_other_images(registry, monkeypatch):
    bundle = provisional(registry)
    descriptor = bundle.model_inputs("TRAIN")[0]
    image = registry.parent / "originals/OK_0.png"
    image.write_bytes(b"x" * image.stat().st_size)
    original_read = Path.read_bytes

    def selected_image_only(path):
        if path.suffix == ".png":
            assert path == image
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", selected_image_only)
    with pytest.raises(ValueError, match="hash/size changed"):
        bundle.read_model_image(descriptor.sample_id)


def test_source_annotations_and_counts_cannot_silently_change(registry):
    label = registry.parent / "originals/label_1.txt"
    label.write_text("0 0.5 0.5 0.3 0.4\n", encoding="utf-8")
    with pytest.raises(ValueError, match="integrity"):
        load_development_dataset(registry)
    change_records(registry, lambda rows: rows[1]["annotation"].update(sha256=digest(label)))
    with pytest.raises(ValueError, match="annotation bytes"):
        load_development_dataset(registry)


def test_wrong_count_or_exposure_or_invented_physical_identity_rejected(registry):
    manifest = json.loads(registry.read_text(encoding="utf-8"))
    manifest["expected_counts"][0]["target_instances"] = 99
    write_json(registry, manifest)
    with pytest.raises(ValueError, match="counts changed"):
        load_development_dataset(registry)
    manifest["expected_counts"][0]["target_instances"] = 1
    write_json(registry, manifest)
    change_records(registry, lambda rows: rows[0].update(physical_part_id="invented-part-1"))
    with pytest.raises(ValueError, match="cannot be invented"):
        load_development_dataset(registry)


@pytest.mark.parametrize("field,value", [("exposure", "unseen"), ("effective_role", "TRAIN")])
def test_validation_exposure_and_role_are_preserved(registry, field, value):
    change_records(registry, lambda rows: rows[2].update({field: value}))
    with pytest.raises(ValidationError):
        load_development_dataset(registry)


def test_pinned_license_evidence_is_required_and_stale_evidence_rejected(registry):
    (registry.parent / "evidence.txt").write_text("changed terms", encoding="utf-8")
    with pytest.raises(ValueError, match="integrity"):
        load_development_dataset(registry)


def test_deterministic_train_group_split_is_order_independent_and_preserves_source_exposure(registry):
    records = load_development_dataset(registry).records[:2]
    assignment = deterministic_train_group_roles(records, seed="recorded-seed-v1", dev_group_count=1)
    assert assignment == deterministic_train_group_roles(tuple(reversed(records)), seed="recorded-seed-v1", dev_group_count=1)
    assert {role for _, role in assignment} == {"TRAIN", "DEV"}
    assert all(record.exposure == "previously_fitted_train" for record in records)
    with pytest.raises(ValueError, match="original TRAIN"):
        deterministic_train_group_roles(load_development_dataset(registry).records, seed="seed", dev_group_count=1)


def test_manifest_cannot_promote_development_to_final_or_claim_physical_verification(registry):
    manifest = json.loads(registry.read_text(encoding="utf-8"))
    manifest["qualified_for_final"] = True
    write_json(registry, manifest)
    with pytest.raises(ValidationError):
        load_development_dataset(registry)
    manifest["qualified_for_final"] = False
    manifest["physical_identity_verified"] = True
    write_json(registry, manifest)
    with pytest.raises(ValueError, match="Grouping basis"):
        load_development_dataset(registry)


def test_real_source_format_preserves_native_records_and_skips_protected_metadata(registry, monkeypatch):
    manifest = json.loads(registry.read_text(encoding="utf-8"))
    records = json.loads((registry.parent / "records.json").read_text(encoding="utf-8"))
    source_rows = []
    for record in records:
        annotation = record["annotation"]
        source_rows.append({
            "sample_id": record["source_sample_id"], "split": record["original_split"],
            "image_path": str(Path(manifest["image_root"]) / record["image_path"]),
            "image_sha256": record["image_sha256"], "decoded_pixel_sha256": record["decoded_pixel_sha256"],
            "provider_image_bytes": record["image_bytes"], "width": record["width"], "height": record["height"],
            "split_group_id": record["group_id"], "is_anomaly": int(record["is_defect"]),
            "boxes": [{"provider_class_id": box["source_class"], "xywh_normalized": box["yolo_center_xywh"]} for box in record["boxes"]],
            "annotation_path": annotation["path"] if annotation else None,
            "annotation_sha256": annotation["sha256"] if annotation else None,
        })
    # Deliberately invalid protected labels: parsing/validating them would fail.
    # Their files do not exist, so touching a protected file would fail as well.
    source_rows.append({"split": "test", "sample_id": "never-open",
                        "image_path": "test/never-open.png", "annotation_path": "test/never-open.txt",
                        "boxes": "must never be inspected or converted"})
    source_path = registry.parent / "source.jsonl"
    source_path.write_text("\n".join(json.dumps(row) for row in source_rows), encoding="utf-8")
    manifest["source_format"] = "solidair_original_jsonl"
    manifest["source_manifest"] = {"path": source_path.name, "sha256": digest(source_path)}
    write_json(registry, manifest)
    original_read = Path.read_bytes

    def no_image_read(path):
        assert path.suffix != ".png" and "never-open" not in path.name
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", no_image_read)
    bundle = load_development_dataset(registry)
    assert len(bundle.records) == 4
    records[1]["boxes"][0]["yolo_center_xywh"][2] = .3
    write_json(registry.parent / "records.json", records)
    manifest["records"]["sha256"] = digest(registry.parent / "records.json")
    write_json(registry, manifest)
    with pytest.raises(ValueError, match="native annotation coordinates"):
        load_development_dataset(registry)
