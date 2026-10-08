"""KSDD2 adapter based on the original author's input_ksdd2.py naming contract."""
from pathlib import Path
import numpy as np
from PIL import Image
from core import sha256, digest, deterministic_order, assert_no_leakage, save_json


def prepare(config, out):
    root = Path(config["dataset"]["root"]).resolve()
    records = []
    counts = {}
    for official in ("train", "test"):
        folder = root / official
        if not folder.is_dir():
            raise FileNotFoundError(f"Missing {folder}; obtain KSDD2 through its official distribution")
        for path in sorted(folder.glob("*.png")):
            if path.stem.endswith("_GT"):
                continue
            mask = path.with_name(path.stem + "_GT.png")
            if not mask.exists():
                raise ValueError(f"Missing mask for {path.name}")
            with Image.open(path) as im, Image.open(mask) as gt:
                im.load(); gt.load()
                if im.size != gt.size:
                    raise ValueError(f"Image/mask dimensions differ: {path}")
                defective = bool(np.asarray(gt.convert("L")).max() > 0)
                w, h = im.size
            key = f"{official}_{'anomaly' if defective else 'normal'}"
            counts[key] = counts.get(key, 0) + 1
            identity = f"ksdd2:{official}:{path.stem}"
            records.append({"schema_version": "1.0.0", "sample_id": identity,
                "source_dataset": "KSDD2", "source_url": "https://www.vicos.si/resources/kolektorsdd2/",
                "license": "CC-BY-NC-SA-4.0", "image_path": str(path), "mask_path": str(mask),
                "image_sha256": sha256(path), "mask_sha256": sha256(mask),
                "original_width": w, "original_height": h, "official_split": official,
                "split": "test" if official == "test" else "pending",
                "is_anomaly": defective, "defect_type": "unknown" if defective else "normal",
                "label_provenance": "provider_mask", "group_id": identity,
                "group_provenance": "sample_identity_only_no_physical_part_id_available",
                "product_family": "ksdd2_surface", "view_id": "default", "process_id": None})
    expected = {"train_normal": 2085, "train_anomaly": 246, "test_normal": 894, "test_anomaly": 110}
    if config["dataset"]["strict_counts"] and counts != expected:
        raise ValueError(f"Official counts mismatch: {counts}, expected {expected}")
    # All exact duplicates share split assignment within the official partition.
    # Cross-official duplicates remain an error instead of silently modifying the test set.
    train = [r for r in records if r["official_split"] == "train"]
    unique_normal = {}
    for r in train:
        if not r["is_anomaly"]:
            unique_normal.setdefault(r["image_sha256"], r)
    normals = deterministic_order(list(unique_normal.values()), config["seed"])
    n_cal = max(1, round(len(normals) * config["calibration_fraction"]))
    n_val = max(1, round(len(normals) * config["validation_fraction"]))
    assigned = {}
    for i, r in enumerate(normals):
        assigned[r["image_sha256"]] = "calibration" if i < n_cal else "validation" if i < n_cal + n_val else "reference"
    for r in train:
        r["split"] = "validation" if r["is_anomaly"] else assigned[r["image_sha256"]]
    assert_no_leakage(records)
    from jsonschema import Draft202012Validator, FormatChecker
    from core import read_json
    validator = Draft202012Validator(read_json(Path(__file__).parent / "schemas/sample.schema.json"), format_checker=FormatChecker())
    for record in records:
        validator.validate(record)
    if len([r for r in records if r["split"] == "reference"]) < config["bank"]["reference_images"]:
        raise ValueError("Insufficient reviewed normal references")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifest.jsonl").write_text("".join(__import__('json').dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    audit = {"official_counts": counts, "split_counts": {s: sum(r["split"] == s for r in records) for s in ["reference", "calibration", "validation", "test"]},
             "manifest_fingerprint": digest(records), "exact_duplicate_count": len(records) - len({r["image_sha256"] for r in records}),
             "limitations": ["Physical part/group metadata unavailable; do not claim leakage impossible", "Near-duplicate review is a separate manual/FiftyOne task", "Defect types and physical causes are not provided"]}
    save_json(out / "data_audit.json", audit)
    return records, audit
