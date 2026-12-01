"""Explicit parent staging for pinned D-FINE-X; never imports an ML runtime."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mnc_harness.development_data import DevelopmentDataPolicy, load_development_dataset
from mnc_harness.dfine_training import (
    COCO_WEIGHTS_SHA256, SOURCE_COMMIT, SOURCE_ZIP_SHA256, TRAIN_CONTRACT,
    TRAIN_CONTRACT_SHA256, TrainSettings, canonical, digest, epoch_schedule,
    extract_reviewed_source, file_hash, plain, stage_original_train,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acquisition", required=True, type=Path)
    parser.add_argument("--development-manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New independent directory, never an original project")
    parser.add_argument("--stage-train-images", action="store_true", help="Explicitly copy only TRAIN542, potentially several GB")
    parser.add_argument("--seed", choices=(42, 43), type=int, default=42)
    args = parser.parse_args()
    acquired = json.loads(plain(args.acquisition).read_text(encoding="utf-8"))
    if (acquired["source_commit"] != SOURCE_COMMIT or acquired["assets"]["source"]["sha256"] != SOURCE_ZIP_SHA256
            or acquired["assets"]["weights"]["sha256"] != COCO_WEIGHTS_SHA256
            or file_hash(acquired["assets"]["weights"]["path"]) != COCO_WEIGHTS_SHA256):
        raise ValueError("dfine_official_acquisition_changed")
    output = plain(args.output)
    project = Path(__file__).resolve().parent.parent
    protected = [Path(acquired["assets"][key]["path"]).resolve().parent for key in ("source", "weights")]
    protected.append(Path(json.loads(args.development_manifest.read_text(encoding="utf-8"))["image_root"]).resolve())
    if any(output.resolve().is_relative_to(root) or root.is_relative_to(output.resolve()) for root in protected):
        raise ValueError("dfine_output_overlaps_original_assets")
    output.mkdir(parents=True, exist_ok=False)
    source = output / "source"
    source_pin = extract_reviewed_source(acquired["assets"]["source"]["path"], source)
    settings = TrainSettings(seed=args.seed)
    (output / "settings.json").write_text(canonical(asdict(settings)), encoding="utf-8")
    assets = {"schema_version": 1, "source_root": str(source),
        "source_tree_fingerprint": source_pin["tree_fingerprint"],
        "weights_path": acquired["assets"]["weights"]["path"], "weights_sha256": COCO_WEIGHTS_SHA256,
        "runtime_pins": [{"path": str(project / relative), "sha256": file_hash(project / relative)}
                         for relative in ("mnc_harness/adapters/dfine_worker.py", "mnc_harness/dfine_training.py")]}
    (output / "assets.json").write_text(canonical(assets), encoding="utf-8")
    metadata = {"schema_version": 1, "state": "source_prepared_no_training_images",
        "model_imported": False, "checkpoint_deserialized": False, "gpu_used": False,
        "source_tree_fingerprint": source_pin["tree_fingerprint"], "contract": TRAIN_CONTRACT,
        "contract_sha256": TRAIN_CONTRACT_SHA256, "settings_sha256": settings.fingerprint,
        "fit_probe_required": True, "worker_ready": False}
    if args.stage_train_images:
        dataset = load_development_dataset(args.development_manifest,
                                           policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
        manifest = stage_original_train(dataset, output / "train")
        schedules = [epoch_schedule(manifest, epoch, seed=settings.seed) for epoch in range(settings.epochs)]
        metadata.update(state="train_staged_fit_probe_not_run", worker_ready=True,
            train_member_fingerprint=manifest["member_fingerprint"],
            total_crop_exposures=sum(len(schedule) for schedule in schedules),
            independent_original_photos=542, unique_source_boxes=56,
            per_epoch_schedule_fingerprints=[digest(schedule) for schedule in schedules],
            known_partial_box_crops=0, normal_background_grid_coverage_epochs=12)
        manifest_path = output / "train/train-manifest.json"
        common = ["--assets", str(output / "assets.json"), "--train-manifest", str(manifest_path),
                  "--settings", str(output / "settings.json"), "--device", "cuda"]
        metadata["reviewed_worker_arguments"] = {
            "fit_probe": ["fit-probe", *common, "--output", str(output / "fit-probe")],
            "train": ["train", *common, "--fit-receipt", str(output / "fit-probe/fit-probe-receipt.json"),
                      "--fit-receipt-sha256", "<parent-verified-successful-fit-receipt-sha256>",
                      "--output", str(output / "training")]}
    (output / "preparation.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(canonical({"state": metadata["state"], "worker_ready": metadata["worker_ready"],
                     "model_imported": False, "gpu_used": False, "fit_probe_required": True}))


if __name__ == "__main__":
    main()
