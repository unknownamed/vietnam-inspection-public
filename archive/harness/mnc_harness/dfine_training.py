"""Pure D-FINE TRAIN-only protocol and native-resolution geometry.

No ML library is imported here. Staging is explicit, never mutates source data,
and exposes only original TRAIN photos/labels to the training worker.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import random
import re
import stat
import zipfile


SOURCE_COMMIT = "956d1709314c2c6a4df6f34de232054578a7449f"
SOURCE_ZIP_SHA256 = "be84234b480b1a341fac0b55194f969976ce56941c3dc1f77763bc87800ab033"
COCO_WEIGHTS_SHA256 = "9a82252f2d0426b2c24e99905c36c33a4ea850f247c247bda76fb5f76daea123"
EXPECTED_COUNTS = {"samples": 542, "negative": 499, "positive": 43, "boxes": 56}
ORIGINAL_TRAIN_SOURCE_MANIFEST_SHA256 = "79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6"
ORIGINAL_TRAIN_MEMBER_SHA256 = "604fe06deec0fca8348b8083b480cd3e7d2973691da0eb9e6875a4314eb0ce18"
_SHA = re.compile(r"[0-9a-f]{64}\Z")
TRAIN_CONTRACT = {
    "version": "dfine_x_original_train_native1024_stock_v1", "source_commit": SOURCE_COMMIT,
    "role": "TRAIN", "original_split": "train", "class_mapping": {"0": "surface_defect"},
    "counts": EXPECTED_COUNTS, "tile_size": 1024, "inference_stride": 512,
    "train_source_manifest_sha256": ORIGINAL_TRAIN_SOURCE_MANIFEST_SHA256,
    "train_member_fingerprint": ORIGINAL_TRAIN_MEMBER_SHA256,
    "loss": "official_stock_vfl_boxes_fgl_ddf_finite_checked",
    "known_partial_boxes": "reject_crop_and_search_another_never_silent_negative",
    "positive_annotation_assumption": "registered_boxes_used_as_exhaustive_within_selected_crop_unverified",
    "balanced_epoch": "each499normal_once_plus499cyclic_positive_photos_balanced_native_boxes",
    "no_dev_or_test_in_training": True,
}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


TRAIN_CONTRACT_SHA256 = digest(TRAIN_CONTRACT)


def file_hash(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def plain(path):
    path = Path(path).absolute()
    for current in (path, *path.parents):
        if current.is_symlink() or (current.exists() and getattr(current.lstat(), "st_file_attributes", 0) & 0x400):
            raise ValueError("dfine_link_forbidden")
    return path


@dataclass(frozen=True)
class TrainSettings:
    seed: int = 42
    epochs: int = 40
    accumulation: int = 16
    microbatch: int = 1
    learning_rate: float = .000125
    backbone_learning_rate: float = .00000125
    weight_decay: float = .000125
    clip_grad_norm: float = .1
    warmup_updates: int = 200
    checkpoint_every_updates: int = 50
    save_epochs: tuple[int, ...] = (10, 20, 40)
    amp: str = "fp16"
    workers: int = 0

    def __post_init__(self):
        if (self.seed not in (42, 43) or self.epochs != 40 or self.microbatch != 1 or self.workers != 0
                or type(self.accumulation) is not int or self.accumulation != 16
                or self.learning_rate != .000125 or self.backbone_learning_rate != .00000125
                or self.weight_decay != .000125 or self.clip_grad_norm != .1 or self.warmup_updates != 200
                or type(self.checkpoint_every_updates) is not int or not 1 <= self.checkpoint_every_updates <= 100
                or tuple(self.save_epochs) != (10, 20, 40) or self.amp != "fp16"):
            raise ValueError("dfine_unregistered_training_settings")

    @property
    def fingerprint(self):
        return digest(asdict(self))


def validate_box(box, width, height):
    if (type(box) not in (list, tuple) or len(box) != 4
            or any(type(value) not in (int, float) or not math.isfinite(value) for value in box)
            or not 0 <= box[0] < box[2] <= width or not 0 <= box[1] < box[3] <= height):
        raise ValueError("dfine_box_invalid")
    return tuple(float(value) for value in box)


def _sample_fields(sample, *, training):
    keys = {"sample_id", "image_path", "image_sha256", "decoded_pixel_sha256", "width", "height"}
    if training:
        keys |= {"original_split", "effective_role", "is_defect", "boxes"}
    if type(sample) is not dict or set(sample) != keys:
        raise ValueError("dfine_sample_schema_invalid")
    if any(not isinstance(sample[key], str) or not _SHA.fullmatch(sample[key])
           for key in ("sample_id", "image_sha256", "decoded_pixel_sha256")):
        raise ValueError("dfine_sample_pin_invalid")
    if type(sample["width"]) is not int or type(sample["height"]) is not int or min(sample["width"], sample["height"]) < 1:
        raise ValueError("dfine_sample_dimensions_invalid")
    if not isinstance(sample["image_path"], str) or Path(sample["image_path"]).name != sample["sample_id"] + ".image":
        raise ValueError("dfine_image_path_not_opaque")
    if training:
        if sample["original_split"] != "train" or sample["effective_role"] != "TRAIN":
            raise ValueError("dfine_protected_split")
        if type(sample["is_defect"]) is not bool or type(sample["boxes"]) is not list or sample["is_defect"] != bool(sample["boxes"]):
            raise ValueError("dfine_train_label_invalid")
        for box in sample["boxes"]:
            if type(box) is not dict or set(box) != {"source_class", "xyxy"} or type(box["source_class"]) is not int or box["source_class"] != 0:
                raise ValueError("dfine_source_class_mapping_invalid")
            validate_box(box["xyxy"], sample["width"], sample["height"])


def member_fingerprint(samples):
    return digest([{key: value for key, value in sample.items() if key != "image_path"}
                   for sample in sorted(samples, key=lambda sample: sample["sample_id"])])


def validate_training_manifest(manifest):
    fields = {"schema_version", "role", "dataset_id", "source_manifest_sha256", "contract_sha256",
              "expected_counts", "member_fingerprint", "samples"}
    if (type(manifest) is not dict or set(manifest) != fields or manifest["schema_version"] != 1
            or manifest["role"] != "TRAIN" or manifest["dataset_id"] != "solidair_surface_original_train_v1"
            or manifest["contract_sha256"] != TRAIN_CONTRACT_SHA256
            or not _SHA.fullmatch(manifest["source_manifest_sha256"])
            or manifest["expected_counts"] != EXPECTED_COUNTS or type(manifest["samples"]) is not list):
        raise ValueError("dfine_train_manifest_invalid")
    samples = manifest["samples"]
    for sample in samples:
        _sample_fields(sample, training=True)
        if (sample["width"], sample["height"]) != (2448, 2048):
            raise ValueError("dfine_original_train_dimensions_changed")
    actual = {"samples": len(samples), "positive": sum(sample["is_defect"] for sample in samples),
              "negative": sum(not sample["is_defect"] for sample in samples),
              "boxes": sum(len(sample["boxes"]) for sample in samples)}
    if (actual != EXPECTED_COUNTS or len({sample["sample_id"] for sample in samples}) != len(samples)
            or len({sample["image_sha256"] for sample in samples}) != len(samples)
            or len({sample["decoded_pixel_sha256"] for sample in samples}) != len(samples)
            or manifest["member_fingerprint"] != member_fingerprint(samples)):
        raise ValueError("dfine_train_membership_changed")
    return manifest


def validate_inference_request(request):
    if (type(request) is not dict or set(request) != {"schema_version", "role", "samples"}
            or request["schema_version"] != 1 or request["role"] != "DEV_INPUTS_ONLY"
            or type(request["samples"]) is not list or not 1 <= len(request["samples"]) <= 175):
        raise ValueError("dfine_inference_request_invalid")
    for sample in request["samples"]:
        _sample_fields(sample, training=False)
    if len({sample["sample_id"] for sample in request["samples"]}) != len(request["samples"]):
        raise ValueError("dfine_inference_duplicate")
    return request


def validate_original_training_manifest(manifest):
    """Production admission pins actual members/labels, beyond a TRAIN role claim."""
    validate_training_manifest(manifest)
    if (manifest["source_manifest_sha256"] != ORIGINAL_TRAIN_SOURCE_MANIFEST_SHA256
            or manifest["member_fingerprint"] != ORIGINAL_TRAIN_MEMBER_SHA256):
        raise ValueError("dfine_original_train_registration_changed")
    return manifest


def fixed_tiles(width, height, *, size=1024, stride=512):
    if (type(width) is not int or type(height) is not int or not 1 <= width <= 8192 or not 1 <= height <= 8192
            or width * height > 20_000_000 or size != 1024 or stride != 512):
        raise ValueError("dfine_tile_dimensions_invalid")
    def axis(length):
        starts = list(range(0, max(1, length - size + 1), stride))
        if length > size and starts[-1] != length - size:
            starts.append(length - size)
        return starts
    return tuple((x, y, min(x + size, width), min(y + size, height)) for y in axis(height) for x in axis(width))


def clip_box(box, crop):
    left, top, right, bottom = crop
    clipped = (max(box[0], left), max(box[1], top), min(box[2], right), min(box[3], bottom))
    if clipped[0] >= clipped[2] or clipped[1] >= clipped[3]:
        return None
    return (clipped[0] - left, clipped[1] - top, clipped[2] - left, clipped[3] - top)


def crop_targets(sample, crop):
    complete, partial = [], []
    for index, descriptor in enumerate(sample["boxes"]):
        box = descriptor["xyxy"]
        clipped = clip_box(box, crop)
        if clipped is None:
            continue
        fully = crop[0] <= box[0] and crop[1] <= box[1] and box[2] <= crop[2] and box[3] <= crop[3]
        (complete if fully else partial).append({"source_index": index, "source_class": 0, "xyxy": list(clipped)})
    return complete, partial


def positive_crop(sample, anchor_index, *, nonce):
    box = sample["boxes"][anchor_index]["xyxy"]
    width, height = sample["width"], sample["height"]
    low_x, high_x = max(0, math.ceil(box[2] - 1024)), min(width - 1024, math.floor(box[0]))
    low_y, high_y = max(0, math.ceil(box[3] - 1024)), min(height - 1024, math.floor(box[1]))
    if low_x > high_x or low_y > high_y:
        raise ValueError("dfine_anchor_larger_than_native_tile")
    xs = {low_x, high_x, (low_x + high_x) // 2}
    ys = {low_y, high_y, (low_y + high_y) // 2}
    # Known-box edges partition every possible change between fully-in,
    # outside and partially-cut. Search these cells without random retries.
    for descriptor in sample["boxes"]:
        other = descriptor["xyxy"]
        for value in (other[0], other[2], other[0] - 1024, other[2] - 1024):
            xs.update(x for x in (math.floor(value), math.ceil(value), math.floor(value) + 1) if low_x <= x <= high_x)
        for value in (other[1], other[3], other[1] - 1024, other[3] - 1024):
            ys.update(y for y in (math.floor(value), math.ceil(value), math.floor(value) + 1) if low_y <= y <= high_y)
    candidates = [(x, y, x + 1024, y + 1024) for y in sorted(ys) for x in sorted(xs)]
    random.Random(nonce).shuffle(candidates)
    for crop in candidates:
        complete, partial = crop_targets(sample, crop)
        if not partial and any(target["source_index"] == anchor_index for target in complete):
            return crop
    raise ValueError("dfine_crop_requires_separate_ignore_policy")


def epoch_schedule(manifest, epoch, *, seed=42):
    if type(epoch) is not int or not 0 <= epoch < 40 or seed not in (42, 43):
        raise ValueError("dfine_epoch_invalid")
    normal = sorted((sample for sample in manifest["samples"] if not sample["is_defect"]), key=lambda value: value["sample_id"])
    positive = sorted((sample for sample in manifest["samples"] if sample["is_defect"]), key=lambda value: value["sample_id"])
    records = []
    for sample in normal:
        tiles = fixed_tiles(sample["width"], sample["height"])
        offset = int(sample["sample_id"][:8], 16)
        records.append({"sample_id": sample["sample_id"], "crop": tiles[(epoch + offset) % len(tiles)], "anchor_index": None})
    for index in range(len(normal)):
        serial = epoch * len(normal) + index
        sample = positive[serial % len(positive)]
        visit = serial // len(positive)
        anchor = visit % len(sample["boxes"])
        records.append({"sample_id": sample["sample_id"], "crop": positive_crop(sample, anchor, nonce=seed + serial), "anchor_index": anchor})
    random.Random(seed + epoch).shuffle(records)
    return tuple(records)


def transform_box(box, *, hflip=False, vflip=False, quarter_turns=0, size=1024):
    box = validate_box(box, size, size)
    x1, y1, x2, y2 = box
    if hflip:
        x1, x2 = size - x2, size - x1
    if vflip:
        y1, y2 = size - y2, size - y1
    for _ in range(quarter_turns % 4):
        x1, y1, x2, y2 = y1, size - x2, y2, size - x1
    return x1, y1, x2, y2


def restore_box(cxcywh, crop, width, height):
    if len(cxcywh) != 4 or any(not math.isfinite(float(value)) for value in cxcywh):
        raise ValueError("dfine_prediction_box_invalid")
    cx, cy, w, h = (float(value) * 1024 for value in cxcywh)
    if w <= 0 or h <= 0:
        return None
    box = (max(0., min(width, crop[0] + cx - w / 2)), max(0., min(height, crop[1] + cy - h / 2)),
           max(0., min(width, crop[0] + cx + w / 2)), max(0., min(height, crop[1] + cy + h / 2)))
    if box[0] >= box[2] or box[1] >= box[3]:
        return None
    return tuple(value / dimension for value, dimension in zip(box, (width, height, width, height)))


def global_nms(rows, *, threshold=.5, limit=100):
    ranked = sorted(rows, key=lambda row: (-row["score"], row["bbox"], row["tile_index"], row["query_index"]))
    kept = []
    for row in ranked:
        box = row["bbox"]
        discard = False
        for old in kept:
            other = old["bbox"]
            intersect = max(0., min(box[2], other[2]) - max(box[0], other[0])) * max(0., min(box[3], other[3]) - max(box[1], other[1]))
            union = (box[2] - box[0]) * (box[3] - box[1]) + (other[2] - other[0]) * (other[3] - other[1]) - intersect
            if union > 0 and intersect / union > threshold:
                discard = True
                break
        if not discard:
            kept.append(row)
            if len(kept) == limit:
                break
    return kept


def extract_reviewed_source(archive, destination):
    if file_hash(archive) != SOURCE_ZIP_SHA256:
        raise ValueError("dfine_source_archive_changed")
    destination = plain(destination)
    destination.mkdir(parents=True, exist_ok=False)
    prefix = "D-FINE-" + SOURCE_COMMIT
    pins = {}
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            path = PurePosixPath(member.filename)
            mode = member.external_attr >> 16
            if path.is_absolute() or ".." in path.parts or path.parts[0] != prefix or stat.S_ISLNK(mode):
                raise ValueError("dfine_source_archive_path_invalid")
            if member.is_dir():
                continue
            relative = PurePosixPath(*path.parts[1:])
            target = destination.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = bundle.read(member)
            target.write_bytes(raw)
            pins[relative.as_posix()] = hashlib.sha256(raw).hexdigest()
    metadata = {"schema_version": 1, "source_commit": SOURCE_COMMIT, "archive_sha256": SOURCE_ZIP_SHA256,
                "file_hashes": pins, "tree_fingerprint": digest(pins)}
    (destination / "source-files.json").write_text(canonical(metadata), encoding="utf-8")
    return metadata


def stage_original_train(dataset, destination):
    """Trusted parent operation; no DEV label or original filename crosses it."""
    destination = plain(destination)
    destination.mkdir(parents=True, exist_ok=False)
    images = destination / "inputs"
    images.mkdir()
    labels = {label.sample_id: label for label in dataset.trusted_labels("TRAIN")}
    samples = []
    for descriptor in sorted(dataset.model_inputs("TRAIN"), key=lambda value: value.sample_id):
        label = labels[descriptor.sample_id]
        if label.original_split != "train" or label.effective_role != "TRAIN":
            raise ValueError("dfine_original_train_required")
        record = next(item for item in dataset.records if item.image_sha256 == descriptor.image_sha256
                      and item.effective_role == "TRAIN")
        path = images / (descriptor.sample_id + ".image")
        path.write_bytes(dataset.read_model_image(descriptor.sample_id))
        boxes = []
        for box in label.boxes:
            normalized = box.normalized_box()
            boxes.append({"source_class": box.source_class, "xyxy": [normalized.x * descriptor.width,
                normalized.y * descriptor.height, (normalized.x + normalized.width) * descriptor.width,
                (normalized.y + normalized.height) * descriptor.height]})
        samples.append({"sample_id": descriptor.sample_id, "image_path": str(path),
            "image_sha256": descriptor.image_sha256, "decoded_pixel_sha256": record.decoded_pixel_sha256,
            "width": descriptor.width, "height": descriptor.height, "original_split": "train",
            "effective_role": "TRAIN", "is_defect": label.is_defect, "boxes": boxes})
    manifest = {"schema_version": 1, "role": "TRAIN", "dataset_id": "solidair_surface_original_train_v1",
        "source_manifest_sha256": dataset.manifest_sha256, "contract_sha256": TRAIN_CONTRACT_SHA256,
        "expected_counts": EXPECTED_COUNTS, "member_fingerprint": member_fingerprint(samples), "samples": samples}
    validate_original_training_manifest(manifest)
    (destination / "train-manifest.json").write_text(canonical(manifest), encoding="utf-8")
    return manifest
