"""Run from package directory. Records failures honestly; never substitutes fake ML output."""
import argparse
import importlib.metadata
import json
import platform
import sys
import time
import traceback
from pathlib import Path

import numpy as np
from PIL import Image
from core import read_json, save_json, sha256, digest, deterministic_order, nearest, threshold, metrics, restore_map
from data_adapter import prepare


def feature_path(run, sample):
    return run / "features" / (digest(sample["sample_id"])[:24] + ".npz")


def environment():
    packages = {}
    for name in ["numpy", "Pillow", "torch", "torchvision", "streamlit", "jsonschema"]:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    return {"python": sys.version, "platform": platform.platform(), "packages": packages}


def preflight(cfg):
    import torch
    device = cfg["encoder"]["device"]
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable: verify driver and installed torch wheel; do not silently change the experiment")
    if device == "mps" and not torch.backends.mps.is_available():
        raise RuntimeError("MPS unavailable; create explicit CPU config and log the change")
    x = torch.ones((2, 2), device=device)
    _ = (x @ x).cpu()
    return {"environment": environment(), "device": device,
            "gpu": torch.cuda.get_device_name(0) if device == "cuda" else None}


def score_cached(run, sample, bank, cfg):
    with np.load(feature_path(run, sample), allow_pickle=False) as f:
        features, valid = f["features"], f["valid"].astype(bool)
        meta = json.loads(str(f["meta"]))
    distances, indices = nearest(features[valid], bank, cfg["bank"]["search_chunk"])
    score = float(np.quantile(distances, cfg["threshold"]["image_score_quantile"]))
    grid = np.zeros(len(valid), dtype=np.float32)
    grid[valid] = distances
    g = cfg["preprocess"]["size"] // cfg["encoder"]["patch_size"]
    return score, grid.reshape(g, g), meta, int(indices[np.argmax(distances)])


def evaluate(run, records, bank, cfg, cutoff, split, patch_cutoff):
    predictions = []
    folder = run / "maps" / split
    folder.mkdir(parents=True, exist_ok=True)
    bank_index = read_json(run / "bank_index.json")
    latencies = []
    for r in records:
        if r["split"] != split:
            continue
        start = time.perf_counter()
        score, grid, meta, ref_idx = score_cached(run, r, bank, cfg)
        original_map = restore_map(grid, meta)
        path = folder / (digest(r["sample_id"])[:24] + ".npy")
        np.save(path, original_map)
        yy, xx = np.where(original_map > patch_cutoff)
        bbox = [int(xx.min()), int(yy.min()), int(xx.max()) + 1, int(yy.max()) + 1] if len(xx) else None
        predictions.append({"sample_id": r["sample_id"], "image_path": r["image_path"], "mask_path": r["mask_path"],
                            "map_path": str(path.resolve()), "split": split, "gt_anomaly": r["is_anomaly"],
                            "score": score, "suggested_state": "suspected" if score > cutoff else "no_anomaly_detected",
                            "suggested_type": "unknown", "bbox_xyxy": bbox, "reference_sample_id": bank_index[ref_idx]["sample_id"],
                            "reference_patch_index": bank_index[ref_idx]["patch_index"],
                            "cause_status": "not_determined"})
        latencies.append(time.perf_counter() - start)
    value = metrics([r["gt_anomaly"] for r in predictions], [r["score"] for r in predictions], cutoff)
    value["cached_scoring_p95_seconds"] = float(np.quantile(latencies, .95)) if latencies else None
    value["runtime_scope"] = "Feature cache scoring and map generation only; excludes encoder, upload, UI and report"
    save_json(run / f"predictions_{split}.json", predictions)
    save_json(run / f"metrics_{split}.json", value)
    return value


def run_ml(cfg, run, records, include_test):
    from encoder import Encoder
    info = preflight(cfg)
    save_json(run / "environment.json", info)
    model = Encoder(cfg)
    (run / "features").mkdir(parents=True, exist_ok=True)
    refs = deterministic_order([r for r in records if r["split"] == "reference" and not r["is_anomaly"]], cfg["seed"])
    # Do not duplicate the exact same image in the reference bank.
    selected, seen = [], set()
    for r in refs:
        if r["image_sha256"] not in seen:
            selected.append(r); seen.add(r["image_sha256"])
        if len(selected) == cfg["bank"]["reference_images"]:
            break
    if len(selected) != cfg["bank"]["reference_images"]:
        raise ValueError("Not enough unique normal reference images")
    active = selected + [r for r in records if r["split"] in ("calibration", "validation") or (include_test and r["split"] == "test")]
    encode_times = []
    for r in active:
        path = feature_path(run, r)
        if path.exists():
            continue
        start = time.perf_counter()
        with Image.open(r["image_path"]) as image:
            feat, valid, meta = model.encode(image)
        # Completed files are renamed atomically; a crash cannot leave a valid-looking partial npz.
        tmp = path.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            np.savez_compressed(f, features=feat, valid=valid, meta=json.dumps(meta))
        tmp.replace(path)
        encode_times.append(time.perf_counter() - start)
    bank_parts, index = [], []
    for r in selected:
        if r["is_anomaly"]:
            raise ValueError("Anomaly entered normal reference bank")
        with np.load(feature_path(run, r), allow_pickle=False) as f:
            valid = f["valid"].astype(bool)
            bank_parts.append(f["features"][valid])
            index.extend({"sample_id": r["sample_id"], "patch_index": int(i)} for i in np.flatnonzero(valid))
    bank = np.concatenate(bank_parts).astype(np.float32)
    np.save(run / "bank.npy", bank)
    save_json(run / "bank_index.json", index)
    cal = [r for r in records if r["split"] == "calibration"]
    if not cal or any(r["is_anomaly"] for r in cal):
        raise ValueError("Calibration must contain held-out normal images only")
    cal_scores, patch_scores = [], []
    for r in cal:
        score, grid, _, _ = score_cached(run, r, bank, cfg)
        cal_scores.append(score)
        with np.load(feature_path(run, r), allow_pickle=False) as f:
            patch_scores.extend(grid.reshape(-1)[f["valid"].astype(bool)].tolist())
    cutoff = threshold(cal_scores, cfg["threshold"]["normal_quantile"])
    patch_cutoff = threshold(patch_scores, cfg["threshold"]["normal_quantile"])
    save_json(run / "threshold.json", {"image": cutoff, "patch": patch_cutoff, "method": "held_out_normal_quantile_higher",
                                        "sample_ids": [r["sample_id"] for r in cal], "quantile": cfg["threshold"]["normal_quantile"],
                                        "meaning": "Review trigger, not final manufacturing pass/fail; patch cutoff is separate from image cutoff"})
    val = evaluate(run, records, bank, cfg, cutoff, "validation", patch_cutoff)
    if include_test:
        evaluate(run, records, bank, cfg, cutoff, "test", patch_cutoff)
    resource = {"fresh_encoder_samples": len(encode_times), "fresh_encoder_p95_seconds": float(np.quantile(encode_times, .95)) if encode_times else None,
                "bank_bytes": int(bank.nbytes), "model_checkpoint_sha256": model.weight_hash,
                "peak_cuda_allocated_bytes": int(model.torch.cuda.max_memory_allocated()) if cfg["encoder"]["device"] == "cuda" else None,
                "note": "Allocated CUDA memory is not total process VRAM. Timing is measured only when encoding occurs."}
    save_json(run / "resource_measurements.json", resource)
    save_json(run / "bundle_manifest.json", {"config_fingerprint": digest(cfg), "checkpoint_sha256": model.weight_hash,
              "bank_sha256": sha256(run / "bank.npy"), "threshold_sha256": sha256(run / "threshold.json"),
              "schema_version": "1.0.0", "ready_for_production": False,
              "required_files": ["resolved_config.json", "bank.npy", "bank_index.json", "threshold.json", "environment.json", "model checkpoint", "local backbone repository", "locale files", "reviewed knowledge"]})
    return val


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="configs/dinov3.json")
    p.add_argument("--stage", choices=["audit", "preflight", "run", "test", "locale"], default="audit")
    p.add_argument("--release-note", default="")
    a = p.parse_args()
    cfg = read_json(a.config)
    if a.stage == "locale":
        from locale_harness import check_locales
        print(json.dumps(check_locales(Path(".")), ensure_ascii=False, indent=2)); return
    if a.stage == "preflight":
        print(json.dumps(preflight(cfg), ensure_ascii=False, indent=2)); return
    if a.stage == "test" and not a.release_note.strip():
        raise ValueError("Test release requires a recorded selection reason using --release-note")
    audit_folder = Path(cfg["run_root"]) / "data_audit"
    records, audit = prepare(cfg, audit_folder)
    if a.stage == "audit":
        print(json.dumps(audit, ensure_ascii=False, indent=2)); return
    e = cfg["encoder"]
    checkpoint = Path(e["checkpoint"])
    if not checkpoint.is_file():
        raise FileNotFoundError(f"Checkpoint missing: {checkpoint}; model access approval cannot be bypassed")
    code = {str(f): sha256(f) for f in sorted(Path(".").glob("*.py"))}
    # Fingerprints include model implementation, not just the adapter.
    repo = Path(e["repo"])
    if not repo.is_dir():
        raise FileNotFoundError(f"Backbone repository missing: {repo}")
    vendor_code = {str(f.relative_to(repo)): sha256(f) for f in sorted(repo.rglob("*.py"))}
    fp = digest({"config": cfg, "data": audit["manifest_fingerprint"], "checkpoint": sha256(checkpoint), "code": code, "vendor_code": vendor_code, "environment": environment()})
    run = Path(cfg["run_root"]) / fp[:20]
    run.mkdir(parents=True, exist_ok=True)
    if a.stage == "test":
        previous = read_json(run / "status.json") if (run / "status.json").exists() else {}
        if previous.get("state") != "SUCCEEDED" or not (run / "metrics_validation.json").exists():
            raise ValueError("Run validation successfully before releasing the test set")
        release_path = Path("records/test_release.json")
        if release_path.exists() and read_json(release_path).get("fingerprint") != fp:
            raise ValueError("A different configuration has already been released for test; record a new dataset/version evaluation protocol before changing this gate")
        save_json(release_path, {"fingerprint": fp, "selection_reason": a.release_note,
                                "validation_metrics_sha256": sha256(run / "metrics_validation.json")})
    save_json(run / "resolved_config.json", cfg)
    save_json(run / "identity.json", {"fingerprint": fp, "code": code, "vendor_code": vendor_code, "data": audit})
    save_json(run / "status.json", {"state": "RUNNING", "stage": a.stage})
    start = time.perf_counter()
    try:
        result = run_ml(cfg, run, records, a.stage == "test")
        status = {"state": "SUCCEEDED", "stage": a.stage, "wall_seconds": time.perf_counter() - start,
                  "test_release_note": a.release_note if a.stage == "test" else None,
                  "scope": "Experiment pipeline; does not mean product development complete", "validation_metrics": result}
    except Exception as ex:
        status = {"state": "FAILED", "stage": a.stage, "error": str(ex), "traceback": traceback.format_exc()}
        save_json(run / "status.json", status)
        raise
    save_json(run / "status.json", status)
    print(str(run.resolve()))


if __name__ == "__main__":
    main()
