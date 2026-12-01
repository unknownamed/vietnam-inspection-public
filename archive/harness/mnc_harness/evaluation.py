"""Read-only diagnostic dataset contracts and model-independent scoring.

Importing this module neither loads models nor reads a dataset. The registered
metal-surface cohort has already been evaluated; it cannot become a final test.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Literal

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from .contracts import Box


Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class FrozenContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class FilePin(FrozenContract):
    path: Path
    sha256: Sha256


class SourceClass(FrozenContract):
    code: int = Field(ge=1, strict=True)
    name: str = Field(min_length=1)
    role: Literal["target", "nuisance"]


class ExpectedCounts(FrozenContract):
    samples: int = Field(gt=0, strict=True)
    positive: int = Field(ge=0, strict=True)
    negative: int = Field(ge=0, strict=True)
    groups: int = Field(gt=0, strict=True)
    target_instances: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def consistent_counts(self):
        if self.positive + self.negative != self.samples:
            raise ValueError("Positive and negative counts must cover the complete cohort")
        return self


class DatasetManifest(FrozenContract):
    schema_version: Literal[1] = 1
    dataset_id: str = Field(min_length=1)
    role: Literal["exposed_diagnostic"]
    exposure: Literal["previously_evaluated"]
    cohort: Literal["public"] = "public"
    product_family: Literal["planar_metal_surface_proxy"] = "planar_metal_surface_proxy"
    protocol: FilePin
    inputs: FilePin
    labels: FilePin
    inventory: FilePin
    image_root: Path
    source_coordinate_system: Literal["input_pixel_xyxy"] = "input_pixel_xyxy"
    prediction_coordinate_system: Literal["normalized_xywh"] = "normalized_xywh"
    classes: tuple[SourceClass, ...] = Field(min_length=1)
    expected_counts: ExpectedCounts

    @model_validator(mode="after")
    def unique_classes(self):
        codes = [entry.code for entry in self.classes]
        if len(codes) != len(set(codes)):
            raise ValueError("Source class codes must be unique")
        if not any(entry.role == "target" for entry in self.classes):
            raise ValueError("At least one target class is required")
        return self


class NormalizedBox(Box):
    model_config = ConfigDict(frozen=True)


class GroundTruthBox(FrozenContract):
    box: NormalizedBox
    source_class: int = Field(gt=0, strict=True)
    instance_id: int = Field(gt=0, strict=True)
    source_bbox_xyxy: tuple[float, float, float, float]


class DatasetSample(FrozenContract):
    id: str = Field(min_length=1)
    image_path: Path
    image_sha256: Sha256
    image_width: int = Field(gt=0, strict=True)
    image_height: int = Field(gt=0, strict=True)
    is_defect: StrictBool
    gt_boxes: tuple[GroundTruthBox, ...]
    nuisance_boxes: tuple[GroundTruthBox, ...] = ()
    group_id: str = Field(min_length=1)
    source_subset: str = Field(min_length=1)
    source: str = Field(min_length=1)
    source_sha256: Sha256
    source_label_sha256: Sha256
    # Canonical JSON preserves original class IDs, coordinates, transform and mask
    # hashes without mutable dictionaries inside the frozen dataset contract.
    source_label_json: str


class DatasetBundle(FrozenContract):
    manifest: DatasetManifest
    manifest_path: Path
    manifest_sha256: Sha256
    images_verified: bool
    samples: tuple[DatasetSample, ...]

    @model_validator(mode="after")
    def full_cohort(self):
        identifiers = [sample.id for sample in self.samples]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Duplicate dataset sample IDs")
        expected = self.manifest.expected_counts
        actual = (
            len(self.samples), sum(sample.is_defect for sample in self.samples),
            sum(not sample.is_defect for sample in self.samples),
            len({sample.group_id for sample in self.samples}), sum(len(sample.gt_boxes) for sample in self.samples),
        )
        if actual != (expected.samples, expected.positive, expected.negative, expected.groups, expected.target_instances):
            raise ValueError("Dataset bundle does not contain the registered full cohort")
        return self


class EvaluationPrediction(FrozenContract):
    """Only an adapter's explicit image gate is an image-level decision."""

    image_defective: StrictBool | None = None
    boxes: tuple[NormalizedBox, ...] = Field(default=(), max_length=200)
    error: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def completed_or_failed(self):
        if self.error is not None:
            if self.image_defective is not None or self.boxes:
                raise ValueError("An engine error cannot also be a successful prediction")
        elif self.image_defective is None:
            raise ValueError("A successful prediction requires an image-level decision")
        return self


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _resolve(path: Path, base: Path) -> Path:
    return (path if path.is_absolute() else base / path).resolve()


def _pinned_json(pin: FilePin, base: Path):
    raw = _resolve(pin.path, base).read_bytes()
    if _sha256(raw) != pin.sha256:
        raise ValueError(f"Source integrity mismatch: {pin.path.name}")
    return json.loads(raw)


def _indexed(records: list, key: str) -> dict:
    if not isinstance(records, list):
        raise ValueError("Expected a source record list")
    indexed = {}
    for record in records:
        identity = record[key]
        if not isinstance(identity, str) or not identity or identity in indexed:
            raise ValueError(f"Missing or duplicate source {key}")
        indexed[identity] = record
    return indexed


def _source_boxes(records, width: int, height: int, allowed_classes: set[int]):
    result = []
    instances = set()
    for record in records:
        source_class = record["class"]
        if type(source_class) is not int or source_class not in allowed_classes:
            raise ValueError("Unregistered source class or target/nuisance mismatch")
        coords = record["bbox"]
        if len(coords) != 4 or any(type(value) not in (int, float) or not math.isfinite(value) for value in coords):
            raise ValueError("Ground-truth coordinates must be four finite pixel values")
        left, top, right, bottom = coords
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            raise ValueError("Ground-truth box lies outside its input image")
        instance = record["instance"]
        if instance in instances:
            raise ValueError("Duplicate ground-truth instance")
        instances.add(instance)
        # Calculate the normalized extent from normalized endpoints. This keeps
        # right/bottom boundaries in [0,1] without changing source coordinates.
        x, y = left / width, top / height
        result.append(GroundTruthBox(
            box=NormalizedBox(x=x, y=y, width=right / width - x, height=bottom / height - y),
            source_class=source_class, instance_id=instance, source_bbox_xyxy=tuple(coords),
        ))
    return tuple(result)


def load_dataset(manifest_path: str | Path, *, verify_images: bool = True) -> DatasetBundle:
    """Load pinned public metadata; never alter sources, splits, labels or images.

    ``verify_images=False`` is only a metadata audit. Scoring refuses such a bundle.
    Ground truth is returned to the evaluator, not to a model inference worker.
    """

    path = Path(manifest_path).resolve()
    raw = path.read_bytes()
    manifest = DatasetManifest.model_validate_json(raw)
    base = path.parent
    protocol = _pinned_json(manifest.protocol, base)
    inputs = _pinned_json(manifest.inputs, base)
    labels = _pinned_json(manifest.labels, base)
    inventory = _pinned_json(manifest.inventory, base)
    for key, pin in (("inputs", manifest.inputs), ("labels", manifest.labels), ("data_inventory", manifest.inventory)):
        if protocol.get(f"{key}_sha256") != pin.sha256:
            raise ValueError("Source protocol and manifest pins disagree")
    if inputs.get("source_labels_supplied_to_model") is not False:
        raise ValueError("Dataset input declares ground-truth leakage to the model")
    input_index = _indexed(inputs["inputs"], "id")
    label_index = _indexed(labels, "id")
    if set(input_index) != set(label_index):
        raise ValueError("Input and label IDs disagree")
    inventory_index = _indexed(inventory["all_public_inventory"], "source")
    classes = {entry.code for entry in manifest.classes if entry.role == "target"}
    nuisance = {entry.code for entry in manifest.classes if entry.role == "nuisance"}
    root = _resolve(manifest.image_root, base)
    samples = []
    for label in labels:
        if label.get("cohort") != manifest.cohort:
            continue
        record = input_index[label["id"]]
        width, height = record["width"], record["height"]
        if type(width) is not int or type(height) is not int or width <= 0 or height <= 0:
            raise ValueError("Image dimensions must be positive integers")
        if label["input_size"] != [width, height]:
            raise ValueError("Label coordinates refer to a different input size")
        image_path = _resolve(Path(record["image_path"]), base)
        if not image_path.is_relative_to(root):
            raise ValueError("Input image escaped the registered image root")
        inventory_record = inventory_index.get(label["source"])
        if inventory_record is None or any(
            inventory_record[key] != label[source_key]
            for key, source_key in (("sha256", "source_sha256"), ("group", "group"), ("bytes", "bytes"))
        ):
            raise ValueError("Source image provenance differs from the source inventory")
        target_boxes = _source_boxes(label["boxes"], width, height, classes)
        nuisance_boxes = _source_boxes(label["nuisance_boxes"], width, height, nuisance)
        if {box.instance_id for box in target_boxes} & {box.instance_id for box in nuisance_boxes}:
            raise ValueError("An instance cannot be both a target and a nuisance")
        if type(label["positive"]) is not bool or label["positive"] != bool(target_boxes):
            raise ValueError("Image positivity must follow original mechanical-target instances")
        if verify_images:
            if _sha256(image_path.read_bytes()) != record["image_sha256"]:
                raise ValueError(f"Input image integrity mismatch: {label['id']}")
            with Image.open(image_path) as image:
                if image.size != (width, height):
                    raise ValueError("Decoded image dimensions disagree with pinned metadata")
        source_label_json = _canonical(label)
        samples.append(DatasetSample(
            id=label["id"], image_path=image_path, image_sha256=record["image_sha256"],
            image_width=width, image_height=height, is_defect=label["positive"],
            gt_boxes=target_boxes, nuisance_boxes=nuisance_boxes, group_id=label["group"],
            source_subset=label["subset"], source=label["source"], source_sha256=label["source_sha256"],
            source_label_sha256=_sha256(source_label_json.encode("utf-8")), source_label_json=source_label_json,
        ))
    actual = ExpectedCounts(
        samples=len(samples), positive=sum(sample.is_defect for sample in samples),
        negative=sum(not sample.is_defect for sample in samples), groups=len({sample.group_id for sample in samples}),
        target_instances=sum(len(sample.gt_boxes) for sample in samples),
    )
    if actual != manifest.expected_counts:
        raise ValueError("Loaded cohort differs from the registered full-cohort counts")
    return DatasetBundle(
        manifest=manifest, manifest_path=path, manifest_sha256=_sha256(raw),
        images_verified=verify_images, samples=tuple(samples),
    )


def box_iou(first: Box, second: Box) -> float:
    intersection_width = max(0.0, min(first.x + first.width, second.x + second.width) - max(first.x, second.x))
    intersection_height = max(0.0, min(first.y + first.height, second.y + second.height) - max(first.y, second.y))
    intersection = intersection_width * intersection_height
    return intersection / (first.width * first.height + second.width * second.height - intersection)


def match_boxes(predictions: tuple[NormalizedBox, ...], targets: tuple[GroundTruthBox, ...], iou_threshold: float = 0.5) -> tuple[tuple[int, int], ...]:
    """Maximum-cardinality 1:1 matching; each prediction and GT count only once."""

    if not math.isfinite(iou_threshold) or not 0 < iou_threshold <= 1:
        raise ValueError("IoU threshold must be finite and in (0,1]")
    edges = [[index for index, gt in enumerate(targets) if box_iou(pred, gt.box) >= iou_threshold] for pred in predictions]
    owner = {}

    def augment(pred_index, visited):
        for gt_index in edges[pred_index]:
            if gt_index in visited:
                continue
            visited.add(gt_index)
            if gt_index not in owner or augment(owner[gt_index], visited):
                owner[gt_index] = pred_index
                return True
        return False

    for pred_index in range(len(predictions)):
        augment(pred_index, set())
    return tuple(sorted((pred_index, gt_index) for gt_index, pred_index in owner.items()))


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def evaluate_predictions(
    bundle: DatasetBundle,
    predictions: Mapping[str, EvaluationPrediction | dict],
    *,
    iou_threshold: float = 0.5,
) -> dict:
    """Score complete explicit predictions; missing/error samples never disappear.

    This function only scores supplied values. It does not invoke an adapter or
    choose a threshold. Incomplete runs retain all expected denominators and have
    no performance metrics; engine failures remain visible as failures.
    """

    if not bundle.images_verified:
        raise ValueError("Image integrity must be checked before scoring")
    if not math.isfinite(iou_threshold) or not 0 < iou_threshold <= 1:
        raise ValueError("IoU threshold must be finite and in (0,1]")
    sample_ids = {sample.id for sample in bundle.samples}
    if len(sample_ids) != len(bundle.samples):
        raise ValueError("Duplicate dataset sample IDs")
    unknown = set(predictions) - sample_ids
    if unknown:
        raise ValueError("Predictions contain unknown sample IDs")
    parsed = {identity: EvaluationPrediction.model_validate(value) for identity, value in predictions.items()}
    missing = sorted(sample_ids - set(parsed))
    errors = {identity: value.error for identity, value in parsed.items() if value.error is not None}
    counts = {
        "expected_samples": len(bundle.samples), "completed_samples": len(parsed) - len(errors),
        "positive_images": sum(sample.is_defect for sample in bundle.samples),
        "negative_images": sum(not sample.is_defect for sample in bundle.samples),
        "physical_groups": len({sample.group_id for sample in bundle.samples}),
        "ground_truth_instances": sum(len(sample.gt_boxes) for sample in bundle.samples),
    }
    report = {
        "dataset_id": bundle.manifest.dataset_id, "role": bundle.manifest.role,
        "exposure": bundle.manifest.exposure, "manifest_sha256": bundle.manifest_sha256,
        "complete": not missing and not errors, "missing_sample_ids": missing, "engine_errors": errors,
        "coordinate_system": "normalized_xywh", "iou_threshold": iou_threshold,
        "matching": "maximum_cardinality_one_to_one_class_agnostic_v1",
        "counts": counts, "metrics": None,
    }
    if missing or errors:
        return report
    tp = fp = tn = fn = matched_count = predicted_count = located_positive_images = 0
    class_totals = Counter()
    class_hits = Counter()
    for sample in bundle.samples:
        prediction = parsed[sample.id]
        tp += int(sample.is_defect and prediction.image_defective)
        fn += int(sample.is_defect and not prediction.image_defective)
        fp += int(not sample.is_defect and prediction.image_defective)
        tn += int(not sample.is_defect and not prediction.image_defective)
        matches = match_boxes(prediction.boxes, sample.gt_boxes, iou_threshold)
        matched_count += len(matches)
        predicted_count += len(prediction.boxes)
        located_positive_images += int(sample.is_defect and bool(matches))
        class_totals.update(gt.source_class for gt in sample.gt_boxes)
        class_hits.update(sample.gt_boxes[gt_index].source_class for _, gt_index in matches)
    counts.update({"tp": tp, "fn": fn, "fp": fp, "tn": tn, "matched_instances": matched_count, "predicted_boxes": predicted_count})
    recall, fpr = _ratio(tp, tp + fn), _ratio(fp, fp + tn)
    report["metrics"] = {
        "image_recall": recall, "normal_image_fpr": fpr, "image_precision": _ratio(tp, tp + fp),
        "image_f1": _ratio(2 * tp, 2 * tp + fp + fn),
        "balanced_accuracy": (recall + 1 - fpr) / 2 if recall is not None and fpr is not None else None,
        "location_recall": _ratio(matched_count, counts["ground_truth_instances"]),
        "box_precision": _ratio(matched_count, predicted_count),
        "image_location_hit_recall": _ratio(located_positive_images, counts["positive_images"]),
        "per_source_class_location_recall": [
            {"source_class": entry.code, "name": entry.name, "matched": class_hits[entry.code],
             "total": class_totals[entry.code], "recall": _ratio(class_hits[entry.code], class_totals[entry.code])}
            for entry in bundle.manifest.classes if entry.role == "target"
        ],
    }
    return report
