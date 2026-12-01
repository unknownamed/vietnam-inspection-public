"""Prepare a fixed TRAIN-only lab transfer plan; no SSH or ML imports."""

from dataclasses import asdict
import json
from pathlib import Path, PurePosixPath
import stat
import sys

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
from mnc_harness.dfine_training import (
    COCO_WEIGHTS_SHA256, TrainSettings, canonical, digest, file_hash, plain,
    validate_original_training_manifest,
)

REMOTE = PurePosixPath("/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2")
STAGED = PROJECT / "runtime/dfine-development/train-seed42-v1"
OUTPUT = PROJECT / "runtime/dfine-development/lab-stage-v2"


def main():
    if OUTPUT.exists():
        raise ValueError("dfine_lab_transfer_plan_already_exists_preserve_history")
    original = validate_original_training_manifest(json.loads((STAGED / "train/train-manifest.json").read_bytes()))
    prior_assets = json.loads((STAGED / "assets.json").read_bytes())
    inventory = json.loads((STAGED / "source/source-files.json").read_bytes())
    if digest(inventory["file_hashes"]) != prior_assets["source_tree_fingerprint"]:
        raise ValueError("dfine_local_source_registration_changed")
    rows = []

    def add(local, relative, expected=None):
        local = plain(local)
        info = local.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("dfine_transfer_nonregular_file")
        relative = PurePosixPath(relative)
        if relative.is_absolute() or any(part in ("", ".", "..") for part in relative.parts):
            raise ValueError("dfine_transfer_path_escape")
        pin = file_hash(local)
        if expected is not None and pin != expected:
            raise ValueError("dfine_transfer_source_pin_changed")
        rows.append({"local_path": str(local), "relative_path": relative.as_posix(),
                     "remote_path": str(REMOTE / relative), "sha256": pin,
                     "bytes": info.st_size, "mode": 0o600})
        return pin

    for relative, pin in sorted(inventory["file_hashes"].items()):
        add(STAGED / "source" / relative, "source/" + relative, pin)
    add(STAGED / "source/source-files.json", "source/source-files.json")
    add(prior_assets["weights_path"], "weights/dfine_x_coco.pth", COCO_WEIGHTS_SHA256)
    pins = []
    for relative in ("mnc_harness/__init__.py", "mnc_harness/adapters/__init__.py",
                     "mnc_harness/adapters/dfine_worker.py", "mnc_harness/dfine_training.py"):
        pin = add(PROJECT / relative, "code/" + relative)
        if Path(relative).name in ("dfine_worker.py", "dfine_training.py"):
            pins.append({"path": str(REMOTE / "code" / relative), "sha256": pin})
    manifest = json.loads(canonical(original))
    for sample in manifest["samples"]:
        relative = "train/inputs/" + sample["sample_id"] + ".image"
        add(sample["image_path"], relative, sample["image_sha256"])
        sample["image_path"] = str(REMOTE / relative)
    validate_original_training_manifest(manifest)
    assets = {"schema_version": 1, "source_root": str(REMOTE / "source"),
              "source_tree_fingerprint": prior_assets["source_tree_fingerprint"],
              "weights_path": str(REMOTE / "weights/dfine_x_coco.pth"),
              "weights_sha256": COCO_WEIGHTS_SHA256, "runtime_pins": pins}
    settings = TrainSettings(**json.loads((STAGED / "settings.json").read_bytes()))
    OUTPUT.mkdir(parents=True)
    for name, value, remote in (("assets.v2.json", assets, "assets.v2.json"),
                                 ("train-manifest.json", manifest, "train/train-manifest.json"),
                                 ("settings.json", asdict(settings), "settings.json")):
        local = OUTPUT / name
        local.write_text(canonical(value), encoding="utf-8")
        add(local, remote)
    if len({row["relative_path"] for row in rows}) != len(rows):
        raise ValueError("dfine_transfer_duplicate_path")
    plan = {"schema_version": 1, "purpose": "reviewed_dfine_x_train_only_assets_v2",
            "remote_root": str(REMOTE), "owner_uid": 1015, "directory_mode": 0o700,
            "required_free_reserve_bytes": 16 * 1024 ** 3,
            "transfer_bytes_per_second": 8 * 1024 ** 2,
            "samples": 542, "boxes": 56, "train_member_fingerprint": manifest["member_fingerprint"],
            "source_assets_preserved": True, "model_imported": False,
            "checkpoint_deserialized": False, "gpu_used": False, "files": rows,
            "file_count": len(rows), "total_bytes": sum(row["bytes"] for row in rows),
            "files_fingerprint": digest(rows)}
    plan_path = OUTPUT / "transfer-plan.json"
    plan_path.write_text(canonical(plan), encoding="utf-8")
    print(json.dumps({"state": "local_transfer_plan_prepared_no_ssh", "file_count": len(rows),
                      "total_bytes": plan["total_bytes"], "plan_sha256": file_hash(plan_path),
                      "worker_sha256": next(pin["sha256"] for pin in pins if pin["path"].endswith("dfine_worker.py")),
                      "model_imported": False, "gpu_used": False}))


if __name__ == "__main__":
    main()
