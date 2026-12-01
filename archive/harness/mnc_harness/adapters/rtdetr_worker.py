"""Explicit CPU subprocess entry point for the frozen RT-DETR baseline.

Importing this module does not import an ML runtime or execute an inference.
The process owner must separately authorize execution and enforce its lifetime.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import sys

from .rtdetr import box_iou, file_sha256, fixed_tiles, number, verify_assets, xyxy


def require_cpu_environment():
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "-1" or not sys.dont_write_bytecode:
        raise ValueError("An explicit CPU-only, bytecode-disabled worker is required")


def install_readonly_guard(source_project: Path):
    """Deny network access and mutations beneath the source project."""
    source_project = source_project.resolve(strict=True)

    def is_source(value):
        if not isinstance(value, (str, bytes, os.PathLike)):
            return False
        return Path(os.fsdecode(value)).resolve().is_relative_to(source_project)

    def audit(event, args):
        if event in {"socket.connect", "socket.connect_ex", "socket.bind", "socket.getaddrinfo"}:
            raise PermissionError("Network access is disabled for frozen inference")
        if event == "open":
            filename, mode, flags = args
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing and is_source(filename):
                raise PermissionError("The source project is read-only")
        mutations = {"os.remove", "os.rmdir", "os.mkdir", "os.rename", "os.replace", "os.chmod", "os.utime", "os.truncate", "os.link", "os.symlink"}
        if event in mutations and any(is_source(value) for value in args[:2]):
            raise PermissionError("The source project is read-only")

    sys.addaudithook(audit)


def stage_upstream(manifest, verified, folder):
    """Use a fresh verified source-only copy, so existing source pyc is unused."""
    folder = Path(folder)
    source = Path(manifest["source_root"]).resolve(strict=True)
    project = Path(manifest["source_project_root"]).resolve(strict=True)
    if folder.resolve().is_relative_to(project):
        raise ValueError("Runtime source staging must be outside the source project")
    folder.mkdir(parents=False, exist_ok=False)
    for row in verified["upstream"]["files"]:
        relative = Path(row["path"])
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
        if target.stat().st_size != row["bytes"] or file_sha256(target) != row["sha256"]:
            raise ValueError("Staged upstream code differs from its pinned source")
    return folder / "rtdetrv2_pytorch"


def make_model(torch, source_root, state):
    # Normal upstream imports. No monkey-patched package namespace or loader.
    if "src" in sys.modules:
        raise ValueError("A fresh worker namespace is required")
    sys.path.insert(0, str(source_root))
    from src.nn.backbone.presnet import PResNet
    from src.nn.backbone.common import freeze_batch_norm2d
    from src.zoo.rtdetr.hybrid_encoder import HybridEncoder
    from src.zoo.rtdetr.rtdetrv2_decoder import RTDETRTransformerv2
    from src.zoo.rtdetr.rtdetr import RTDETR

    backbone = PResNet(depth=18, variant="d", num_stages=4, return_idx=[1, 2, 3],
                      freeze_at=-1, freeze_norm=False, pretrained=False)
    encoder = HybridEncoder(in_channels=[128, 256, 512], feat_strides=[8, 16, 32],
                            hidden_dim=256, expansion=0.5, eval_spatial_size=[512, 512])
    decoder = RTDETRTransformerv2(num_classes=3, hidden_dim=256, num_queries=300,
                                 feat_channels=[256, 256, 256], feat_strides=[8, 16, 32],
                                 num_levels=3, num_layers=3, num_points=[4, 4, 4],
                                 num_denoising=100, label_noise_ratio=0.5, box_noise_scale=1.0,
                                 eval_spatial_size=[512, 512], aux_loss=True,
                                 cross_attn_method="default", query_select_method="default")
    model = freeze_batch_norm2d(RTDETR(backbone, encoder, decoder))
    model.load_state_dict(state, strict=True)
    model.to("cpu")
    model.eval()
    for name, module in tuple(sys.modules.items()):
        if name == "src" or name.startswith("src."):
            origin = getattr(module, "__file__", None)
            if not origin or not Path(origin).resolve().is_relative_to(source_root.resolve()):
                raise ValueError("A foreign upstream module was imported")
    return model


def decode_tile(torch, outputs):
    logits, boxes = outputs["pred_logits"], outputs["pred_boxes"]
    if tuple(logits.shape) != (1, 300, 3) or tuple(boxes.shape) != (1, 300, 4):
        raise ValueError("The frozen 300-query, three-class output is required")
    if not torch.isfinite(logits).all().item() or not torch.isfinite(boxes).all().item():
        raise ValueError("Non-finite model output")
    scores = logits[0].sigmoid().flatten().detach().cpu().tolist()
    coordinates = boxes[0].detach().cpu().tolist()
    result = []
    for index in sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:100]:
        score = number(scores[index])
        if score < 0.005:
            continue
        cx, cy, width, height = [number(v) for v in coordinates[index // 3]]
        pixels = [max(0, min(512, (cx - width / 2) * 512)),
                  max(0, min(512, (cy - height / 2) * 512)),
                  max(0, min(512, (cx + width / 2) * 512)),
                  max(0, min(512, (cy + height / 2) * 512))]
        if pixels[0] < pixels[2] and pixels[1] < pixels[3]:
            result.append({"pixels": pixels, "score": score, "model_class": index % 3 + 1})
    return result


def global_nms(rows):
    ranked = sorted(rows, key=lambda r: (-r["score"], r["model_class"], r["bbox"], r["tile_index"]))
    kept = []
    for row in ranked:
        if all(row["model_class"] != other["model_class"] or box_iou(row["bbox"], other["bbox"]) <= 0.5 for other in kept):
            kept.append(row)
            if len(kept) == 100:
                break
    return [{"bbox": row["bbox"], "score": row["score"], "model_class": row["model_class"]} for row in kept]


def validate_request(request):
    fields = {"schema_version", "image_path", "image_sha256", "image_width", "image_height", "device"}
    if type(request) is not dict or set(request) != fields or type(request["schema_version"]) is not int or request["schema_version"] != 1 or request["device"] != "cpu":
        raise ValueError("An exact CPU-only inference request is required")
    width, height = request["image_width"], request["image_height"]
    if type(width) is not int or type(height) is not int:
        raise ValueError("Integer native image dimensions are required")
    fixed_tiles(width, height)
    image_path = Path(request["image_path"])
    if not image_path.is_absolute() or not image_path.is_file() or image_path.is_symlink():
        raise ValueError("An explicit local image is required")
    if file_sha256(image_path) != request["image_sha256"]:
        raise ValueError("The inspection image changed")
    return image_path


def validate_checkpoint_payload(loaded, metadata):
    # state_dict is an OrderedDict in the original training implementation.
    if type(loaded) is not dict or loaded.get("completed_steps") != metadata["completed_steps"] or loaded.get("worker_sha256") != metadata["worker_sha256"] or loaded.get("parameters") != metadata.get("parameters") or not isinstance(loaded.get("model"), dict) or not loaded["model"]:
        raise ValueError("The checkpoint content differs from its pinned metadata")
    return loaded["model"]


def run(request, manifest, runtime_folder):
    require_cpu_environment()
    verified = verify_assets(manifest)
    image_path = validate_request(request)
    runtime_folder = Path(runtime_folder).resolve(strict=True)
    project = Path(manifest["source_project_root"]).resolve(strict=True)
    if runtime_folder.is_relative_to(project):
        raise ValueError("The inference runtime must be independent of its source")
    install_readonly_guard(project)
    for package, expected in manifest["runtime"]["package_versions"].items():
        actual = importlib.metadata.version(package)
        if actual.split("+")[0] != expected:
            raise ValueError("The inference package version differs from the frozen manifest")
    source_root = stage_upstream(manifest, verified, runtime_folder / "upstream-source")
    import torch
    from PIL import Image
    from torchvision.transforms.functional import pil_to_tensor

    torch.set_num_threads(manifest["runtime"]["cpu_threads"])
    torch.set_num_interop_threads(1)
    loaded = torch.load(verified["artifacts"]["checkpoint"], map_location="cpu", weights_only=True)
    metadata = verified["metadata"]
    state = validate_checkpoint_payload(loaded, metadata)
    model = make_model(torch, source_root, state)
    del state
    del loaded
    raw = []
    width, height = request["image_width"], request["image_height"]
    tiles = fixed_tiles(width, height)
    with Image.open(image_path) as photo:
        if photo.mode != "RGB" or photo.size != (width, height) or photo.getexif().get(274, 1) != 1 or getattr(photo, "n_frames", 1) != 1:
            raise ValueError("A static oriented RGB inspection image is required")
        photo.load()
        with torch.inference_mode():
            for tile_index, tile in enumerate(tiles):
                with photo.crop(tile) as crop:
                    image = pil_to_tensor(crop).float().div_(255).unsqueeze(0).to("cpu")
                if tuple(image.shape) != (1, 3, 512, 512):
                    raise ValueError("Native512 preprocessing changed")
                for detection in decode_tile(torch, model(image)):
                    x1, y1, x2, y2 = detection["pixels"]
                    bbox = xyxy([(x1 + tile[0]) / width, (y1 + tile[1]) / height,
                                 (x2 + tile[0]) / width, (y2 + tile[1]) / height])
                    raw.append({"bbox": bbox, "score": detection["score"],
                                "model_class": detection["model_class"], "tile_index": tile_index})
    del model
    verify_assets(manifest)
    if file_sha256(image_path) != request["image_sha256"]:
        raise ValueError("The inspection image changed during inference")
    return {"schema_version": 1, "model_id": manifest["model_id"], "model_version": manifest["model_version"],
            "image_sha256": request["image_sha256"], "image_width": width, "image_height": height,
            "device": "cpu", "detections": global_nms(raw), "fixed_tile_count": len(tiles)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("request", "manifest", "output"):
        parser.add_argument("--" + argument, required=True, type=Path)
    args = parser.parse_args()
    try:
        require_cpu_environment()
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        request = json.loads(args.request.read_text(encoding="utf-8"))
        if args.output.exists() or not args.output.parent.is_dir():
            raise ValueError("A fresh result within an owned runtime directory is required")
        result = run(request, manifest, args.output.parent)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, allow_nan=False)
    except Exception:
        # Do not leak private model/image paths through a traceback or stdout.
        print("Frozen inference failed; no inspection result was published.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
