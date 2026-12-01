"""Reviewed CPU batch inference only. No labels, training, network or GPU use."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
from pathlib import Path
import sys
import time

from .rtdetr import box_iou, file_sha256, fixed_tiles, xyxy
from .rtdetr_worker import (decode_tile, global_nms, install_readonly_guard, make_model,
                            require_cpu_environment, stage_upstream, validate_checkpoint_payload, validate_request)
from ..comparison import canonical_sha, verify_candidate


def validate_batch(request):
    if type(request) is not dict or set(request) != {"schema_version", "device", "samples"} or type(request["schema_version"]) is not int or request["schema_version"] != 1 or request["device"] != "cpu":
        raise ValueError("Exact CPU batch request required")
    if type(request["samples"]) is not list or not 1 <= len(request["samples"]) <= 175:
        raise ValueError("Bounded nonempty DEV input batch required")
    seen = set()
    for row in request["samples"]:
        if type(row) is not dict or set(row) != {"sample_id", "image_path", "image_sha256", "image_width", "image_height"}:
            raise ValueError("Only label-free image descriptors are accepted")
        identity = row["sample_id"]
        if type(identity) is not str or len(identity) != 64 or any(c not in "0123456789abcdef" for c in identity) or identity in seen:
            raise ValueError("Unique opaque image identity required")
        seen.add(identity)
        path = Path(row["image_path"])
        if path.name != identity + ".png":
            raise ValueError("Source filename cues are forbidden")
        validate_request({"schema_version": 1, "device": "cpu", **{key: value for key, value in row.items() if key != "sample_id"}})


def require_ram():
    import ctypes
    from ctypes import wintypes
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise RuntimeError("Cannot verify free system RAM; our worker must stop")
    if status.ullAvailPhys < 8 * 1024 ** 3:
        raise RuntimeError("Our CPU comparison stopped for system RAM pressure")


def faster_tiles(width, height):
    def starts(span):
        if span <= 1024:
            return [0]
        return sorted(set(range(0, span - 1024 + 1, 820)) | {span - 1024})
    return [(x, y, min(width, x + 1024), min(height, y + 1024)) for y in starts(height) for x in starts(width)]


def make_faster_model(torch, checkpoint):
    from torchvision.models.detection import fasterrcnn_resnet50_fpn_v2
    from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
    model = fasterrcnn_resnet50_fpn_v2(weights=None, weights_backbone=None, min_size=800, max_size=1024,
                                    box_score_thresh=.005, box_nms_thresh=.5, box_detections_per_img=100)
    model.roi_heads.box_predictor = FastRCNNPredictor(model.roi_heads.box_predictor.cls_score.in_features, 2)
    model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True), strict=True)
    return model.to("cpu").eval()


def infer_photo(torch, model, photo, kind):
    from torchvision.transforms.functional import pil_to_tensor
    width, height = photo.size
    tiles = fixed_tiles(width, height) if kind == "rtdetr_r18" else faster_tiles(width, height)
    raw = []
    with torch.inference_mode():
        for index, tile in enumerate(tiles):
            require_ram()
            with photo.crop(tile) as crop:
                tensor = pil_to_tensor(crop).float().div_(255).to("cpu")
            if kind == "rtdetr_r18":
                detected = decode_tile(torch, model(tensor.unsqueeze(0)))
            else:
                predicted = model([tensor])[0]
                if not len(predicted["boxes"]) == len(predicted["scores"]) == len(predicted["labels"]):
                    raise ValueError("Incomplete Faster R-CNN prediction")
                detected = []
                for box, score, label in zip(predicted["boxes"].cpu().tolist(), predicted["scores"].cpu().tolist(), predicted["labels"].cpu().tolist()):
                    if type(label) is not int or label != 1 or type(score) not in (int, float) or not math.isfinite(score) or not .005 <= score <= 1:
                        raise ValueError("Invalid Faster R-CNN native foreground output")
                    if len(box) != 4 or not all(math.isfinite(value) for value in box) or not (0 <= box[0] < box[2] <= tile[2] - tile[0] + .001 and 0 <= box[1] < box[3] <= tile[3] - tile[1] + .001):
                        raise ValueError("Invalid native tile coordinates")
                    detected.append({"pixels": box, "score": score, "model_class": label})
            for item in detected:
                x1, y1, x2, y2 = item["pixels"]
                box = xyxy([max(0, min(1, (x1 + tile[0]) / width)), max(0, min(1, (y1 + tile[1]) / height)),
                            max(0, min(1, (x2 + tile[0]) / width)), max(0, min(1, (y2 + tile[1]) / height))])
                raw.append({"bbox": box, "score": item["score"], "model_class": item["model_class"], "tile_index": index})
    return global_nms(raw), len(tiles)


def run(request, candidate, runtime_folder):
    require_cpu_environment()
    checked = verify_candidate(candidate)
    validate_batch(request)
    runtime_folder = Path(runtime_folder).resolve(strict=True)
    source = Path(candidate["source_project_root"]).resolve(strict=True)
    if runtime_folder.is_relative_to(source):
        raise ValueError("Independent comparison runtime folder required")
    install_readonly_guard(source)
    versions = {}
    for package, expected in candidate["runtime"]["package_versions"].items():
        versions[package] = importlib.metadata.version(package)
        if versions[package].split("+")[0] != expected:
            raise ValueError("Frozen comparison runtime version differs")
    import torch
    from PIL import Image
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    require_ram()
    started = time.monotonic()
    if candidate["kind"] == "rtdetr_r18":
        upstream = stage_upstream(checked["baseline"], checked["verified"], runtime_folder / "upstream-source")
        loaded = torch.load(checked["verified"]["artifacts"]["checkpoint"], map_location="cpu", weights_only=True)
        state = validate_checkpoint_payload(loaded, checked["verified"]["metadata"])
        model = make_model(torch, upstream, state)
        del loaded, state
    else:
        model = make_faster_model(torch, checked["paths"]["checkpoint"])
    rows = []
    for index, row in enumerate(request["samples"]):
        begin = time.monotonic()
        image_path = Path(row["image_path"])
        if file_sha256(image_path) != row["image_sha256"]:
            raise ValueError("Neutral input image changed before inference")
        with Image.open(image_path) as photo:
            if photo.mode != "RGB" or photo.size != (row["image_width"], row["image_height"]) or photo.getexif().get(274, 1) != 1 or getattr(photo, "n_frames", 1) != 1:
                raise ValueError("Static oriented RGB original image required")
            photo.load()
            detections, count = infer_photo(torch, model, photo, candidate["kind"])
        if file_sha256(image_path) != row["image_sha256"]:
            raise ValueError("Neutral input changed during inference")
        rows.append({key: value for key, value in row.items() if key != "image_path"} | {
            "detections": detections, "fixed_tile_count": count, "error": None,
            "elapsed_seconds": time.monotonic() - begin})
        progress = {"candidate_id": candidate["candidate_id"], "completed": index + 1, "expected": len(request["samples"]),
                    "last_sample_id": row["sample_id"], "elapsed_seconds": time.monotonic() - started}
        temporary = runtime_folder / "progress.tmp"
        temporary.write_text(json.dumps(progress, allow_nan=False), encoding="utf-8")
        temporary.replace(runtime_folder / "progress.json")
    del model
    verify_candidate(candidate)
    if torch.cuda.is_initialized():
        raise ValueError("CPU comparison unexpectedly initialized CUDA")
    return {"schema_version": 1, "candidate_id": candidate["candidate_id"], "candidate_sha256": canonical_sha(candidate),
            "device": "cpu", "source_labels_supplied_to_model": False, "runtime_versions": versions,
            "worker_code_sha256": file_sha256(Path(__file__)), "samples": rows,
            "elapsed_seconds": time.monotonic() - started}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "manifest", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError("Immutable fresh comparison output required")
        result = run(json.loads(args.request.read_text(encoding="utf-8")), json.loads(args.manifest.read_text(encoding="utf-8")), args.output.parent)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, allow_nan=False)
    except Exception:
        print("Reviewed CPU comparison failed; no completed result published.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
