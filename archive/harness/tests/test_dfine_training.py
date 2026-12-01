"""Pure schemas, source hashes and geometry only; never import an ML runtime."""

import builtins
from collections import Counter
from copy import deepcopy
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pytest

from mnc_harness.dfine_training import (
    EXPECTED_COUNTS, SOURCE_COMMIT, TRAIN_CONTRACT_SHA256, TrainSettings,
    crop_targets, digest, epoch_schedule, extract_reviewed_source, fixed_tiles,
    global_nms, member_fingerprint, positive_crop, restore_box, transform_box,
    validate_inference_request, validate_original_training_manifest, validate_training_manifest,
)


def manifest():
    samples = []
    for index in range(542):
        sid = digest(["sample", index])
        boxes = ([{"source_class": 0, "xyxy": [100., 100., 125., 130.]}] if index < 43 else [])
        if index < 13:
            boxes.append({"source_class": 0, "xyxy": [400., 400., 430., 420.]})
        samples.append({"sample_id": sid, "image_path": f"/owned/inputs/{sid}.image",
            "image_sha256": digest(["bytes", index]), "decoded_pixel_sha256": digest(["pixels", index]),
            "width": 2448, "height": 2048, "original_split": "train", "effective_role": "TRAIN",
            "is_defect": bool(boxes), "boxes": boxes})
    return {"schema_version": 1, "role": "TRAIN", "dataset_id": "solidair_surface_original_train_v1",
        "source_manifest_sha256": "a" * 64, "contract_sha256": TRAIN_CONTRACT_SHA256,
        "expected_counts": EXPECTED_COUNTS, "member_fingerprint": member_fingerprint(samples), "samples": samples}


def test_exact_train542_contract_and_source_class_zero_are_preserved():
    value = manifest()
    assert validate_training_manifest(value) is value
    assert len(value["samples"]) == 542
    assert sum(len(sample["boxes"]) for sample in value["samples"]) == 56
    assert set(box["source_class"] for sample in value["samples"] for box in sample["boxes"]) == {0}


def test_production_admission_rejects_forged_train_role_even_when_schema_counts_and_self_hash_match():
    value = manifest()
    validate_training_manifest(value)
    with pytest.raises(ValueError, match="dfine_original_train_registration_changed"):
        validate_original_training_manifest(value)


@pytest.mark.parametrize("mutation", [
    lambda value: value.update(role="DEV"),
    lambda value: value.update(dev_labels=[]),
    lambda value: value["samples"][0].update(original_split="validation"),
    lambda value: value["samples"][0].update(effective_role="DEV"),
    lambda value: value["samples"][0].update(ground_truth_path="/protected/dev.json"),
    lambda value: value["samples"][0]["boxes"][0].update(source_class=1),
    lambda value: value["samples"].pop(),
    lambda value: value["samples"][0].update(width=640),
])
def test_train_schema_refuses_dev_metadata_changed_members_and_implicit_class_mapping(mutation):
    value = manifest()
    mutation(value)
    with pytest.raises(ValueError):
        validate_training_manifest(value)


def test_member_binding_includes_labels_but_is_portable_across_staging_paths():
    value = manifest()
    changed = deepcopy(value["samples"])
    changed[0]["image_path"] = "/another/" + changed[0]["sample_id"] + ".image"
    assert member_fingerprint(changed) == value["member_fingerprint"]
    changed[0]["boxes"][0]["xyxy"][0] += 1
    assert member_fingerprint(changed) != value["member_fingerprint"]


def test_inference_payload_is_opaque_and_has_no_labels():
    sample = {key: value for key, value in manifest()["samples"][0].items()
              if key not in {"original_split", "effective_role", "is_defect", "boxes"}}
    request = {"schema_version": 1, "role": "DEV_INPUTS_ONLY", "samples": [sample]}
    assert validate_inference_request(request) is request
    sample["is_defect"] = True
    with pytest.raises(ValueError, match="dfine_sample_schema_invalid"):
        validate_inference_request(request)


def test_native1024_grid_covers_original_edges_without_resizing():
    tiles = fixed_tiles(2448, 2048)
    assert len(tiles) == 12
    assert {tile[0] for tile in tiles} == {0, 512, 1024, 1424}
    assert {tile[1] for tile in tiles} == {0, 512, 1024}
    assert all(right - left == bottom - top == 1024 for left, top, right, bottom in tiles)
    assert tiles[-1] == (1424, 1024, 2448, 2048)


def test_known_partial_box_is_recorded_as_partial_and_safe_selector_finds_another_crop():
    sample = {"width": 2448, "height": 2048, "boxes": [
        {"source_class": 0, "xyxy": [1000., 500., 1100., 550.]},
        {"source_class": 0, "xyxy": [1950., 500., 2050., 550.]}]}
    complete, partial = crop_targets(sample, (1000, 0, 2024, 1024))
    assert len(complete) == len(partial) == 1
    assert partial[0]["xyxy"] == [950., 500., 1024, 550.]
    crop = positive_crop(sample, 0, nonce=42)
    complete, partial = crop_targets(sample, crop)
    assert not partial and any(box["source_index"] == 0 for box in complete)


def test_larger_than_native_tile_instance_is_never_silently_clipped():
    sample = {"width": 2448, "height": 2048,
              "boxes": [{"source_class": 0, "xyxy": [100., 100., 1200., 200.]}]}
    with pytest.raises(ValueError, match="dfine_anchor_larger_than_native_tile"):
        positive_crop(sample, 0, nonce=42)


def test_balanced_photo_epoch_has998_exposures_seeded_members_and_full_boxes():
    value = manifest()
    by_id = {sample["sample_id"]: sample for sample in value["samples"]}
    first = epoch_schedule(value, 0, seed=42)
    assert first == epoch_schedule(value, 0, seed=42)
    assert first != epoch_schedule(value, 0, seed=43)
    assert len(first) == 998
    assert sum(not by_id[item["sample_id"]]["is_defect"] for item in first) == 499
    positives = Counter(item["sample_id"] for item in first if by_id[item["sample_id"]]["is_defect"])
    assert max(positives.values()) - min(positives.values()) <= 1
    assert len(positives) == 43
    for item in first:
        complete, partial = crop_targets(by_id[item["sample_id"]], item["crop"])
        assert not partial
        if item["anchor_index"] is not None:
            assert any(box["source_index"] == item["anchor_index"] for box in complete)
    assert sum(len(epoch_schedule(value, epoch, seed=42)) for epoch in range(40)) == 39920


def test_each_normal_photo_rotates_through_all_native_tiles_in_twelve_epochs():
    value = manifest()
    normal = next(sample for sample in value["samples"] if not sample["is_defect"])
    selected = {next(item["crop"] for item in epoch_schedule(value, epoch) if item["sample_id"] == normal["sample_id"])
                for epoch in range(12)}
    assert selected == set(fixed_tiles(2448, 2048))


def test_quarter_turn_and_flip_geometry_are_exact_inverses():
    box = (100., 200., 140., 250.)
    assert transform_box(box, quarter_turns=1) == (200., 884., 250., 924.)
    assert transform_box(box, quarter_turns=4) == box
    assert transform_box(transform_box(box, hflip=True), hflip=True) == box
    assert transform_box(transform_box(box, vflip=True), vflip=True) == box


def test_original_coordinate_restore_uses_native1024_and_clips_image_edges():
    restored = restore_box([.5, .5, .1, .2], (1424, 1024, 2448, 2048), 2448, 2048)
    assert restored == pytest.approx(((1424 + 460.8) / 2448, (1024 + 409.6) / 2048,
                                     (1424 + 563.2) / 2448, (1024 + 614.4) / 2048))
    assert restore_box([.9, .9, .1, .1], (0, 0, 100, 100), 100, 100) is None


def test_global_nms_retains_raw_rows_and_fixes_tie_order():
    rows = [{"bbox": [.1, .1, .3, .3], "score": .8, "tile_index": 1, "query_index": 1},
            {"bbox": [.1, .1, .3, .3], "score": .8, "tile_index": 0, "query_index": 1},
            {"bbox": [.7, .7, .8, .8], "score": .6, "tile_index": 1, "query_index": 2}]
    kept = global_nms(rows)
    assert len(rows) == 3 and len(kept) == 2 and kept[0]["tile_index"] == 0


def test_settings_cannot_enable_subprocess_workers_or_silently_change_training_contract():
    assert TrainSettings().fingerprint != TrainSettings(seed=43).fingerprint
    for changed in ({"workers": 4}, {"microbatch": 2}, {"epochs": 1}, {"seed": 99}, {"amp": "fp32"}, {"clip_grad_norm": 1.}):
        with pytest.raises(ValueError):
            TrainSettings(**changed)


def test_worker_import_never_imports_ml_or_loads_a_model(monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        if name.split(".")[0] in {"torch", "torchvision", "timm", "src"}:
            raise AssertionError("ML imported by module construction")
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    path = Path(__file__).resolve().parent.parent / "mnc_harness/adapters/dfine_worker.py"
    specification = importlib.util.spec_from_file_location("explicit_inert_dfine_worker", path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)


def test_fit_probe_rejects_resume_before_assets_or_ml_are_touched():
    from mnc_harness.adapters.dfine_worker import train
    with pytest.raises(ValueError, match="dfine_fit_probe_must_start_from_coco_only"):
        train(SimpleNamespace(resume=Path("trained.pth"), resume_sha256="a" * 64), probe=True)


def test_prediction_requires_fresh_output_in_owned_cwd_before_ml(tmp_path, monkeypatch):
    from mnc_harness.adapters.dfine_worker import predict
    owned = tmp_path / "own"
    owned.mkdir()
    monkeypatch.chdir(owned)
    for output in (tmp_path / "outside.json", owned):
        with pytest.raises(ValueError, match="dfine_prediction_output_must_be_fresh_owned_path"):
            predict(SimpleNamespace(output=output))


def _empty_denoising_fixture():
    def prediction(queries):
        return {"pred_logits": SimpleNamespace(shape=(1, queries, 1)),
                "pred_boxes": SimpleNamespace(shape=(1, queries, 4))}
    ordinary = prediction(300)
    ordinary.update(aux_outputs=[prediction(300)], pre_outputs=prediction(300),
        pred_corners=object(), dn_outputs=[prediction(0) for _ in range(6)],
        dn_pre_outputs=prediction(0),
        dn_meta={"dn_positive_idx": None, "dn_num_group": 0, "dn_num_split": [0, 300]})
    return ordinary, [{"labels": SimpleNamespace(numel=lambda: 0)}]


def test_empty_normal_denoising_is_removed_before_stock_forward_but_ordinary300_losses_remain():
    from mnc_harness.adapters.dfine_worker import _criterion
    class Stock:
        def __init__(self, **kwargs): pass
        def forward(self, outputs, targets, **kwargs):
            return outputs
    class Matcher:
        def __init__(self, **kwargs): pass
    value, targets = _empty_denoising_fixture()
    criterion = _criterion(None, (None, None, None, None, Stock, Matcher))
    filtered = criterion.forward(value, targets)
    assert set(value) - set(filtered) == {"dn_outputs", "dn_pre_outputs", "dn_meta"}
    assert "dn_outputs" in value  # Source decoder output is not mutated.
    for key in filtered:
        assert filtered[key] is value[key]  # Includes negative VFL/DDF inputs.
    assert criterion.empty_denoising_batches_omitted == 1


@pytest.mark.parametrize("mutation", [
    lambda value: value["dn_meta"].update(dn_num_group=1),
    lambda value: value["dn_meta"].update(dn_num_split=[0, 299]),
    lambda value: value["dn_meta"].update(dn_positive_idx=[]),
    lambda value: value["dn_outputs"][0].update(pred_boxes=SimpleNamespace(shape=(1, 1, 4))),
    lambda value: value["dn_pre_outputs"].update(pred_logits=SimpleNamespace(shape=(1, 1, 1))),
    lambda value: value.update(pred_logits=SimpleNamespace(shape=(1, 0, 1))),
    lambda value: value["dn_outputs"].pop(),
    lambda value: value.pop("dn_meta"),
])
def test_empty_denoising_fix_refuses_any_unregistered_shape_or_metadata(mutation):
    from mnc_harness.adapters.dfine_worker import _omit_exact_empty_denoising
    value, targets = _empty_denoising_fixture()
    mutation(value)
    with pytest.raises(ValueError, match="dfine_empty_denoising_contract_changed"):
        _omit_exact_empty_denoising(value, targets)


def test_positive_denoising_and_normal_without_denoising_are_unmodified():
    from mnc_harness.adapters.dfine_worker import _omit_exact_empty_denoising
    value, targets = _empty_denoising_fixture()
    assert _omit_exact_empty_denoising(value, [{"labels": SimpleNamespace(numel=lambda: 1)}]) == (value, False)
    value = {key: row for key, row in value.items() if not key.startswith("dn_")}
    filtered, omitted = _omit_exact_empty_denoising(value, targets)
    assert filtered is value and omitted is False


def test_normal_nonfinite_classification_is_still_rejected_without_ml_runtime():
    from mnc_harness.adapters.dfine_worker import _criterion
    class Stock:
        def __init__(self, **kwargs): pass
        def get_loss(self): return {"loss_vfl": object()}
    class Matcher:
        def __init__(self, **kwargs): pass
    torch_metadata = SimpleNamespace(isfinite=lambda _: SimpleNamespace(all=lambda: False))
    criterion = _criterion(torch_metadata, (None, None, None, None, Stock, Matcher))
    criterion._empty_target = True
    with pytest.raises(ValueError, match="dfine_nonfinite_raw_stock_loss"):
        criterion.get_loss()


def test_official_source_archive_extracts_only_pinned_bytes_without_import(tmp_path):
    archive = Path(__file__).resolve().parent.parent / "runtime/model-assets/dfine-x-coco/source.zip"
    if not archive.is_file():
        pytest.skip("official source acquisition not prepared")
    inventory = extract_reviewed_source(archive, tmp_path / "source")
    assert inventory["source_commit"] == SOURCE_COMMIT
    assert "src/zoo/dfine/dfine_criterion.py" in inventory["file_hashes"]
    assert "configs/dfine/dfine_hgnetv2_x_coco.yml" in inventory["file_hashes"]
    assert not list((tmp_path / "source").rglob("__pycache__"))
