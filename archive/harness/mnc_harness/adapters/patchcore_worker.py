"""Offline WR50 PatchCore computation, imported only by a reviewed executor.

No CLI launches compute yet: the application runtime registration is None.
The pipeline below is usable through explicit trusted injection once a parent
has pinned this source, its dependencies, ownership and cleanup policy. Nothing
here supplies OS isolation or trusts a worker's cleanup claim. No downloads.
"""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import struct
import shutil

from ..dfine_training import canonical, digest, file_hash
from ..patchcore import (FloatFeatureFile, PatchcoreRecipe, SCORE_KIND, WEIGHT_BYTES,
    WEIGHT_SHA256, number, validate_request)


RUNTIME_REGISTRATION = None


def readiness():
    return {"ready": False, "reason": "reviewed_local_cuda_executor_runtime_not_registered",
            "model_loaded": False, "confidence": None}


def _write(path, value):
    raw = canonical(value).encode()
    with Path(path).open("xb") as out: out.write(raw)
    return hashlib.sha256(raw).hexdigest()


def _safe_output(path):
    path = Path(path)
    if not path.is_absolute() or path.exists(): raise ValueError("patchcore_new_owned_output_required")
    path.mkdir(parents=True)
    return path


def _image(row, recipe, torch, device):
    # Imports occur after the trusted parent's runtime admission only.
    from PIL import Image
    import numpy as np
    path = Path(row["image_path"])
    if file_hash(path) != row["image_sha256"]: raise ValueError("patchcore_image_bytes_changed")
    with Image.open(path) as source:
        image = source.convert("RGB")
        if image.size != (row["width"], row["height"]): raise ValueError("patchcore_image_shape_changed")
        pixels = hashlib.sha256((f"RGB:{image.width}x{image.height}:").encode() + image.tobytes()).hexdigest()
        if pixels != row["decoded_pixel_sha256"]: raise ValueError("patchcore_image_pixels_changed")
        image = image.resize((recipe.image_size, recipe.image_size), Image.Resampling.BILINEAR)
        data = np.asarray(image, dtype=np.float32).copy() / 255.0
    tensor = torch.from_numpy(data).permute(2, 0, 1).unsqueeze(0).to(device)
    mean = tensor.new_tensor([.485, .456, .406]).view(1, 3, 1, 1)
    std = tensor.new_tensor([.229, .224, .225]).view(1, 3, 1, 1)
    return (tensor - mean) / std


class OfficialMathFeatures:
    """The pinned official patch/alignment/pooling operations with V2 weights.

    We do not call legacy pretrained=True, Torch Hub or the old bank. V2 is an
    explicitly different backbone initialization from historical V1 examples.
    The parent supplies already imported, approved torch/torchvision modules.
    """
    def __init__(self, torch, torchvision, weights, device, *, recipe=PatchcoreRecipe()):
        self.torch, self.device, self.recipe = torch, device, recipe
        weights = Path(weights)
        if weights.stat().st_size != WEIGHT_BYTES or file_hash(weights) != WEIGHT_SHA256:
            raise ValueError("patchcore_reviewed_imagenet_v2_weights_required")
        torch.set_num_threads(4)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.manual_seed(recipe.seed)
        self.model = torchvision.models.wide_resnet50_2(weights=None)
        # Empty custom safe globals; no pickle fallback or global additions.
        torch.serialization.clear_safe_globals()
        state = torch.load(weights, weights_only=True, map_location="cpu")
        if torch.serialization.get_safe_globals(): raise ValueError("patchcore_safe_globals_changed")
        self.model.load_state_dict(state, strict=True)
        self.model.eval().requires_grad_(False).float().to(device)
        self.maps = {}
        self.handles = [getattr(self.model, layer).register_forward_hook(self._capture(layer)) for layer in recipe.layers]

    def _capture(self, name):
        def hook(_module, _inputs, output): self.maps[name] = output
        return hook

    def close(self):
        for handle in self.handles: handle.remove()
        self.handles.clear(); self.maps.clear()

    def __call__(self, row):
        t, r = self.torch, self.recipe
        with t.inference_mode():
            self.maps.clear(); self.model(_image(row, r, t, self.device))
            patches = []
            for name in r.layers:
                value = self.maps[name]; batch, channels, h, w = value.shape
                block = t.nn.functional.unfold(value, r.patch_size, padding=r.patch_size // 2)
                # [B,C,3,3,H,W]; align spatial patch positions before pooling.
                block = block.reshape(batch, channels, r.patch_size, r.patch_size, h, w)
                patches.append(block)
            target = patches[0].shape[-2:]
            aligned = []
            for block in patches:
                batch, channels, kh, kw, h, w = block.shape
                if (h, w) != tuple(target):
                    block = t.nn.functional.interpolate(block.reshape(-1, 1, h, w), size=target,
                                                       mode="bilinear", align_corners=False)
                    block = block.reshape(batch, channels, kh, kw, *target)
                block = block.permute(0, 4, 5, 1, 2, 3).reshape(-1, 1, channels * kh * kw)
                aligned.append(t.nn.functional.adaptive_avg_pool1d(block, r.pretrain_dimension).squeeze(1))
            value = t.stack(aligned, dim=1).reshape(-1, 1, len(aligned) * r.pretrain_dimension)
            value = t.nn.functional.adaptive_avg_pool1d(value, r.target_dimension).squeeze(1)
            if tuple(value.shape) != (1600, 1024) or not t.isfinite(value).all():
                raise ValueError("patchcore_feature_shape_or_finite_changed")
            return value


def fit_bank(features, request, output, *, recipe=PatchcoreRecipe(), expected_membership_sha256,
             torch, device, monitor):
    """All499 full-frame features -> exact official approximate-greedy recipe.

    monitor is a trusted non-ML admission/pressure/cancellation hook. The full
    feature pool is sequential disk storage; only projected128 (~409MB) is held
    on device. No reservoir, sampling shortcut or full pair-distance matrix.
    """
    _validate_fit_request(request)
    members = [{k: row[k] for k in ("sample_id", "image_sha256", "decoded_pixel_sha256", "width", "height")}
               for row in request["samples"]]
    if digest(members) != expected_membership_sha256: raise ValueError("patchcore_fit_membership_changed")
    output = _safe_output(output); pool = output / "full-features.f32"
    required = 499 * 1600 * (1024 + 128) * 4 + 7984 * 1024 * 4 + 16 * 1024**3
    if shutil.disk_usage(output).free < required: raise ValueError("patchcore_disk_reserve_unavailable")
    import numpy as np
    torch.manual_seed(recipe.seed)
    projection = torch.nn.Linear(recipe.target_dimension, recipe.projection_dimension, bias=False).to(device)
    projected = torch.empty((499 * 1600, recipe.projection_dimension), dtype=torch.float32, device=device)
    cursor = 0
    with pool.open("xb") as stream, torch.inference_mode():
        for row in request["samples"]:
            monitor(); value = features(row)
            cpu = value.detach().cpu().numpy().astype("<f4", copy=False)
            stream.write(cpu.tobytes(order="C"))
            projected[cursor:cursor+len(value)] = projection(value)
            cursor += len(value)
        stream.flush()
    if not torch.isfinite(projected).all(): raise ValueError("patchcore_projection_nonfinite")
    matrix = projection.weight.detach().cpu().numpy().astype("<f4", copy=False).tobytes()
    (output / "projection.f32").write_bytes(matrix)
    starts = np.random.RandomState(recipe.seed).choice(cursor, recipe.starting_points, replace=False).tolist()
    # Same Euclidean initialization and farthest-first updates as official
    # ApproximateGreedyCoresetSampler; inference distances remain squared L2.
    def distances(anchor):
        return torch.linalg.vector_norm(projected - projected[anchor], dim=1)
    distance = torch.zeros(cursor, dtype=torch.float32, device=device)
    for start in starts: monitor(); distance.add_(distances(start) / len(starts))
    selected = []
    for _ in range(cursor // 100):
        monitor(); index = int(torch.argmax(distance).item()); selected.append(index)
        distance = torch.minimum(distance, distances(index))
    # The selected original1024 rows, never the projected representation.
    with pool.open("rb") as source, (output / "bank.f32").open("xb") as dest:
        for index in selected:
            monitor(); source.seek(index * 4096); raw = source.read(4096)
            if len(raw) != 4096: raise ValueError("patchcore_feature_pool_truncated")
            dest.write(raw)
    meta = {"schema_version": 1, "recipe": asdict(recipe), "recipe_sha256": recipe.fingerprint,
        "weight_sha256": WEIGHT_SHA256, "pretrained_variant": recipe.pretrained_variant,
        "normal_membership_sha256": expected_membership_sha256, "members": members,
        "feature_rows": cursor, "bank_rows": len(selected), "dimension": 1024,
        "feature_pool_sha256": file_hash(pool), "bank_sha256": file_hash(output / "bank.f32"),
        "projection_sha256": hashlib.sha256(matrix).hexdigest(), "starting_indices": starts,
        "selected_indices": selected, "selected_indices_sha256": digest(selected), "seed": recipe.seed,
        "score_kind": SCORE_KIND, "score_normalization": "none", "confidence": None,
        "calibration_qualified": False, "factory_qualified": False}
    _write(output / "bank-manifest.json", meta)
    return meta


def _validate_fit_request(request):
    if type(request) is not dict or type(request.get("samples")) is not list or len(request["samples"]) != 499:
        raise ValueError("patchcore_exact499_required")
    # The generic inference validator caps175; validate every bounded chunk.
    for offset in range(0, 499, 7): validate_request(request | {"samples": request["samples"][offset:offset+7]})
    if len({r["sample_id"] for r in request["samples"]}) != 499: raise ValueError("patchcore_duplicate_normal")


def predict_raw(features, request, bank, *, expected_bank_manifest_sha256, torch, device, monitor, recipe=PatchcoreRecipe()):
    """Exact blocked squared-L2, max image score, official sigma4 spatial map."""
    validate_request(request); bank = Path(bank)
    meta_raw = (bank / "bank-manifest.json").read_bytes(); meta = json.loads(meta_raw)
    if (hashlib.sha256(meta_raw).hexdigest() != expected_bank_manifest_sha256
            or meta["recipe_sha256"] != recipe.fingerprint or meta["weight_sha256"] != WEIGHT_SHA256
            or meta["bank_rows"] != 7984 or meta["dimension"] != 1024
            or file_hash(bank / "bank.f32") != meta["bank_sha256"]):
        raise ValueError("patchcore_exact_new_bank_required")
    reader = FloatFeatureFile(bank / "bank.f32", 1024)
    from scipy.ndimage import gaussian_filter
    from PIL import Image
    import numpy as np
    samples = {}
    with torch.inference_mode():
        for row in request["samples"]:
            monitor(); query = features(row); nearest = torch.full((len(query),), float("inf"), device=device)
            for block in reader.blocks(rows=1024):
                monitor(); support = torch.tensor(block, dtype=torch.float32, device=device)
                # q32 x support1024 x dim1024 is bounded (~128MiB).
                for offset in range(0, len(query), 32):
                    q = query[offset:offset+32]
                    distances = ((q[:, None, :] - support[None, :, :]) ** 2).sum(dim=-1)
                    nearest[offset:offset+len(q)] = torch.minimum(nearest[offset:offset+len(q)], distances.min(dim=1).values)
            if not torch.isfinite(nearest).all(): raise ValueError("patchcore_distance_nonfinite")
            image_score = number(float(nearest.max().item()), nonnegative=True)
            score = nearest.reshape(1, 1, 40, 40)
            score = torch.nn.functional.interpolate(score, size=(320, 320), mode="bilinear", align_corners=False)
            score = gaussian_filter(score[0, 0].cpu().numpy(), sigma=4)
            # Float-mode PIL bilinear restoration preserves raw values >1.
            restored = np.asarray(Image.fromarray(score.astype(np.float32), mode="F").resize(
                (row["width"], row["height"]), Image.Resampling.BILINEAR))
            grid = [[float(restored[y:min(y+8,row["height"]), x:min(x+8,row["width"])].mean())
                     for x in range(0, row["width"], 8)] for y in range(0, row["height"], 8)]
            samples[row["sample_id"]] = {"image_sha256": row["image_sha256"], "image_score": image_score,
                "tile_scores": [image_score], "score_grid": grid}
    return {"schema_version": 1, "recipe_sha256": recipe.fingerprint, "bank_sha256": meta["bank_sha256"],
        "source_labels_supplied_to_model": False, "score_kind": SCORE_KIND, "normalization": "none", "samples": samples}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.execute: raise SystemExit("patchcore_runtime_executor_registration_required")
    parser.print_help()


if __name__ == "__main__": main()
