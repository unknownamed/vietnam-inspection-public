"""Small reproducible contracts; no ML framework import required."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def deterministic_order(records, seed):
    return sorted(records, key=lambda r: digest([seed, r["sample_id"]]))


def assert_no_leakage(records):
    groups, hashes = {}, {}
    for r in records:
        for key, store in [("group_id", groups), ("image_sha256", hashes)]:
            v = r[key]
            old = store.setdefault(v, r["split"])
            if old != r["split"]:
                raise ValueError(f"Cross-split leakage: {key}={v}: {old}/{r['split']}")


def letterbox(image, size, patch):
    if size % patch:
        raise ValueError("Input size must be a multiple of patch size")
    image = image.convert("RGB")
    w, h = image.size
    scale = min(size / w, size / h)
    rw, rh = max(1, round(w * scale)), max(1, round(h * scale))
    left, top = (size - rw) // 2, (size - rh) // 2
    canvas = Image.new("RGB", (size, size), (124, 116, 104))
    canvas.paste(image.resize((rw, rh), Image.Resampling.BILINEAR), (left, top))
    grid = size // patch
    xx, yy = np.meshgrid(np.arange(grid) * patch, np.arange(grid) * patch)
    # Only complete patches within the real image enter the bank or image score.
    valid = (xx >= left) & (yy >= top) & (xx + patch <= left + rw) & (yy + patch <= top + rh)
    if not valid.any():
        raise ValueError("Image has no full valid patch; use ROI/tiling after validation")
    meta = {"original_width": w, "original_height": h, "resized_width": rw,
            "resized_height": rh, "left": left, "top": top, "input_size": size,
            "scale_x": rw / w, "scale_y": rh / h, "patch_size": patch}
    return canvas, valid.reshape(-1), meta


def restore_map(grid, meta):
    size = meta["input_size"]
    expanded = Image.fromarray(np.asarray(grid, dtype=np.float32)).resize((size, size), Image.Resampling.BILINEAR)
    l, t = meta["left"], meta["top"]
    cropped = expanded.crop((l, t, l + meta["resized_width"], t + meta["resized_height"]))
    return np.asarray(cropped.resize((meta["original_width"], meta["original_height"]), Image.Resampling.BILINEAR))


def normalize(features):
    features = np.asarray(features, dtype=np.float32)
    if not np.isfinite(features).all():
        raise ValueError("Nonfinite encoder features")
    return features / np.maximum(np.linalg.norm(features, axis=1, keepdims=True), 1e-12)


def nearest(query, bank, chunk=4096):
    """Exact 1NN cosine distance. Bank is already unit normalized."""
    query = normalize(query)
    if not len(bank):
        raise ValueError("Empty normal bank")
    best = np.full(len(query), np.inf, dtype=np.float32)
    index = np.zeros(len(query), dtype=np.int64)
    for start in range(0, len(bank), chunk):
        dist = np.maximum(0, 1 - query @ np.asarray(bank[start:start + chunk], dtype=np.float32).T)
        candidate = np.argmin(dist, axis=1)
        vals = dist[np.arange(len(query)), candidate]
        take = vals < best
        index[take] = start + candidate[take]
        best[take] = vals[take]
    return best, index


def threshold(scores, quantile):
    if not scores or not 0 < quantile < 1 or not np.isfinite(scores).all():
        raise ValueError("Calibration requires finite held-out normal scores")
    return float(np.quantile(scores, quantile, method="higher"))


def auroc(labels, scores):
    # Pairwise definition with average ranks; ties count as half.
    labels = np.asarray(labels, dtype=bool)
    scores = np.asarray(scores)
    pos, neg = labels.sum(), (~labels).sum()
    if not pos or not neg:
        return None
    order = np.argsort(scores, kind="stable")
    ranks = np.empty(len(scores), dtype=float)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and scores[order[j]] == scores[order[i]]:
            j += 1
        ranks[order[i:j]] = (i + 1 + j) / 2
        i = j
    return float((ranks[labels].sum() - pos * (pos + 1) / 2) / (pos * neg))


def metrics(labels, scores, cutoff):
    y = np.asarray(labels, dtype=bool)
    p = np.asarray(scores) > cutoff
    tp, fp, tn, fn = map(int, [(p & y).sum(), (p & ~y).sum(), (~p & ~y).sum(), (~p & y).sum()])
    return {"n": len(y), "image_auroc": auroc(y, scores), "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "recall": tp / (tp + fn) if tp + fn else None,
            "precision": tp / (tp + fp) if tp + fp else None,
            "false_positive_rate": fp / (fp + tn) if fp + tn else None,
            "note": "Scores are distances, not defect probabilities. Pixel metrics are a subsequent specification task."}
