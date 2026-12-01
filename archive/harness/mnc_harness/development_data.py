"""Pinned TRAIN/DEV metadata with explicit exposure and label-free model inputs.

Importing or auditing a registry does not open images, run a model, or authorize
an experiment. Source TEST/qualification records cannot enter this contract.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Literal

from pydantic import Field, StrictBool, model_validator

from .evaluation import FilePin, FrozenContract, NormalizedBox, Sha256


DevelopmentRole = Literal["TRAIN", "DEV"]


class DevelopmentDataPolicy(FrozenContract):
    """Trusted caller policy; independent of execution/model approval."""

    allow_provisional_grouping: StrictBool = False


class DevelopmentClass(FrozenContract):
    source_code: int = Field(ge=0, strict=True)
    source_name: str = Field(min_length=1)
    target_name: str = Field(min_length=1)
    mapping_basis: str = Field(min_length=1)


class ProvenanceEvidence(FrozenContract):
    purpose: Literal["source_inventory", "split_policy", "exposure", "readme", "class_schema", "license", "catalog"]
    file: FilePin


class DevelopmentCounts(FrozenContract):
    role: DevelopmentRole
    samples: int = Field(gt=0, strict=True)
    positive: int = Field(ge=0, strict=True)
    negative: int = Field(ge=0, strict=True)
    groups: int = Field(gt=0, strict=True)
    target_instances: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def totals(self):
        if self.samples != self.positive + self.negative:
            raise ValueError("Positive/negative counts do not cover the registered role")
        return self


class DevelopmentManifest(FrozenContract):
    schema_version: Literal[1] = 1
    dataset_id: str = Field(min_length=1)
    purpose: Literal["provisional_development", "verified_development"]
    product_family: str = Field(min_length=1)
    qualified_for_final: Literal[False] = False
    publisher_split: Literal["unassigned", "official_train_validation"]
    original_split_authority: str = Field(min_length=1)
    split_strategy: Literal["preserved_original_train_validation", "deterministic_original_train_groups"]
    split_seed: str | None = None
    grouping_basis: Literal["conservative_filename_candidates", "verified_physical_identity"]
    physical_identity_verified: StrictBool
    grouping_limitation: str = Field(min_length=1)
    exposure_notes: str = Field(min_length=1)
    image_root: Path
    records: FilePin
    source_manifest: FilePin
    source_format: Literal["solidair_original_jsonl", "registered_records_v1"]
    source_page: str = Field(min_length=1)
    source_archive_sha256: Sha256
    license_id: str = Field(min_length=1)
    license_url: str = Field(min_length=1)
    attribution: str = Field(min_length=1)
    evidence: tuple[ProvenanceEvidence, ...] = Field(min_length=1)
    classes: tuple[DevelopmentClass, ...] = Field(min_length=1)
    expected_counts: tuple[DevelopmentCounts, DevelopmentCounts]

    @model_validator(mode="after")
    def registered_contract(self):
        if {entry.role for entry in self.expected_counts} != {"TRAIN", "DEV"}:
            raise ValueError("Register complete TRAIN and DEV roles exactly once")
        if len({entry.source_code for entry in self.classes}) != len(self.classes):
            raise ValueError("Source class IDs must be unique")
        if not {"license", "class_schema", "split_policy", "exposure"} <= {entry.purpose for entry in self.evidence}:
            raise ValueError("License, class, split and exposure evidence are required")
        if self.physical_identity_verified != (self.grouping_basis == "verified_physical_identity"):
            raise ValueError("Grouping basis and physical identity claim disagree")
        if (self.purpose == "verified_development") != self.physical_identity_verified:
            raise ValueError("Unverified physical groups must remain provisional")
        if self.split_strategy == "deterministic_original_train_groups" and not self.split_seed:
            raise ValueError("Derived TRAIN-only assignments require a persisted seed")
        return self


class SourceBox(FrozenContract):
    source_class: int = Field(ge=0, strict=True)
    # Native YOLO coordinates: center x/y, width/height; never reinterpreted as xywh origin.
    yolo_center_xywh: tuple[float, float, float, float]

    @model_validator(mode="after")
    def coordinates(self):
        x, y, width, height = self.yolo_center_xywh
        if not all(math.isfinite(value) for value in self.yolo_center_xywh):
            raise ValueError("Nonfinite native coordinates")
        if not (width > 0 and height > 0 and 0 <= x - width / 2 < x + width / 2 <= 1
                and 0 <= y - height / 2 < y + height / 2 <= 1):
            raise ValueError("Native YOLO box lies outside the source image")
        return self

    def normalized_box(self) -> NormalizedBox:
        x, y, width, height = self.yolo_center_xywh
        return NormalizedBox(x=x - width / 2, y=y - height / 2, width=width, height=height)


class DevelopmentRecord(FrozenContract):
    """Trusted metadata; never serialize this record into an inference request."""

    sample_id: str = Field(min_length=1)
    source_sample_id: str = Field(min_length=1)
    original_split: Literal["train", "validation"]
    effective_role: DevelopmentRole
    exposure: Literal["previously_fitted_train", "previously_used_validation", "historical_exposure_unknown"]
    image_path: Path
    image_sha256: Sha256
    decoded_pixel_sha256: Sha256
    image_bytes: int = Field(gt=0, strict=True)
    width: int = Field(gt=0, strict=True)
    height: int = Field(gt=0, strict=True)
    group_id: str = Field(min_length=1)
    physical_part_id: str | None = Field(default=None, min_length=1)
    is_defect: StrictBool
    boxes: tuple[SourceBox, ...] = ()
    annotation: FilePin | None = None

    @model_validator(mode="after")
    def native_label_consistency(self):
        if self.original_split == "validation" and self.effective_role != "DEV":
            raise ValueError("Historical validation cannot become TRAIN")
        if self.original_split == "validation" and self.exposure == "previously_fitted_train":
            raise ValueError("Historical validation exposure was reset")
        if self.is_defect != bool(self.boxes) or self.is_defect != (self.annotation is not None):
            raise ValueError("Native image label, boxes and annotation must agree")
        return self


class ModelImageDescriptor(FrozenContract):
    """Label-free inference payload: no path, class, native ID, group or role."""

    sample_id: Sha256
    image_ref: Sha256
    image_sha256: Sha256
    width: int = Field(gt=0, strict=True)
    height: int = Field(gt=0, strict=True)


class TrustedDevelopmentLabel(FrozenContract):
    sample_id: Sha256
    is_defect: StrictBool
    boxes: tuple[SourceBox, ...]
    source_sample_id: str
    source_annotation: FilePin | None
    original_split: Literal["train", "validation"]
    effective_role: DevelopmentRole
    exposure: str
    group_id: str
    physical_part_id: str | None


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _resolve(path: Path, base: Path) -> Path:
    return (path if path.is_absolute() else base / path).resolve()


def _read_pin(pin: FilePin, base: Path) -> bytes:
    raw = _resolve(pin.path, base).read_bytes()
    if _sha256(raw) != pin.sha256:
        raise ValueError(f"Development source integrity mismatch: {pin.path.name}")
    return raw


def _opaque_id(dataset_id: str, sample_id: str) -> str:
    return _sha256((dataset_id + "\0" + sample_id).encode("utf-8"))


class DevelopmentDataset(FrozenContract):
    manifest: DevelopmentManifest
    manifest_path: Path
    manifest_sha256: Sha256
    records: tuple[DevelopmentRecord, ...]
    policy: DevelopmentDataPolicy
    files_checked: StrictBool

    def _require_development_use(self):
        if not self.files_checked:
            raise ValueError("Development metadata must be loaded and files checked")
        if not self.manifest.physical_identity_verified and not self.policy.allow_provisional_grouping:
            raise ValueError("Physical identity is unverified; trusted provisional development policy required")

    def _records_for(self, role: DevelopmentRole) -> tuple[DevelopmentRecord, ...]:
        if role not in ("TRAIN", "DEV"):
            raise ValueError("Only registered TRAIN or DEV access is allowed")
        return tuple(record for record in self.records if record.effective_role == role)

    def model_inputs(self, role: DevelopmentRole) -> tuple[ModelImageDescriptor, ...]:
        self._require_development_use()
        return tuple(ModelImageDescriptor(
            sample_id=_opaque_id(self.manifest.dataset_id, record.sample_id),
            image_ref=record.image_sha256, image_sha256=record.image_sha256,
            width=record.width, height=record.height,
        ) for record in self._records_for(role))

    def trusted_labels(self, role: DevelopmentRole) -> tuple[TrustedDevelopmentLabel, ...]:
        """For a trusted trainer/scorer only; never supply to an inference model."""
        self._require_development_use()
        return tuple(TrustedDevelopmentLabel(
            sample_id=_opaque_id(self.manifest.dataset_id, record.sample_id), is_defect=record.is_defect,
            boxes=record.boxes, source_sample_id=record.source_sample_id, source_annotation=record.annotation,
            original_split=record.original_split, effective_role=record.effective_role, exposure=record.exposure,
            group_id=record.group_id, physical_part_id=record.physical_part_id,
        ) for record in self._records_for(role))

    def read_model_image(self, sample_id: str) -> bytes:
        """Trusted worker resolves an opaque ID; only checked bytes reach a model.

        This is an explicit image read, independent of any inference authorization.
        A registry audit does not call it. A stale image always fails before use.
        """
        self._require_development_use()
        records = [record for record in self.records
                   if _opaque_id(self.manifest.dataset_id, record.sample_id) == sample_id]
        if len(records) != 1:
            raise ValueError("Unknown development image reference")
        record = records[0]
        path = _checked_image_path(record, self.manifest, self.manifest_path.parent)
        raw = path.read_bytes()
        if len(raw) != record.image_bytes or _sha256(raw) != record.image_sha256:
            raise ValueError("Development image hash/size changed")
        return raw


def _checked_image_path(record: DevelopmentRecord, manifest: DevelopmentManifest, base: Path) -> Path:
    root = _resolve(manifest.image_root, base)
    path = _resolve(record.image_path, root)
    if not path.is_relative_to(root):
        raise ValueError("Development image escaped the registered root")
    source_parts = {part.casefold() for part in path.parts}
    if source_parts & {"test", "qualification", "final_test", "locked_test", "calibration"}:
        raise ValueError("Protected source path is forbidden for development")
    if not path.is_file() or path.stat().st_size != record.image_bytes:
        raise ValueError("Missing or stale development image")
    return path


def _validate_source_rows(raw: bytes, records: tuple[DevelopmentRecord, ...], manifest: DevelopmentManifest, base: Path):
    if manifest.source_format != "solidair_original_jsonl":
        if tuple(DevelopmentRecord.model_validate(row) for row in json.loads(raw)) != records:
            raise ValueError("Registered source records and snapshot disagree")
        return
    expected = {record.source_sample_id: record for record in records}
    observed = set()
    for line in raw.decode("utf-8").splitlines():
        source = json.loads(line)
        # Shared metadata contains historical TEST rows. Never inspect their
        # image/annotation paths, boxes or labels, and never open those files.
        if source.get("split") not in ("train", "validation"):
            continue
        record = expected.get(source["sample_id"])
        if record is None or source["sample_id"] in observed:
            raise ValueError("Source TRAIN/validation membership differs from the registered full cohort")
        observed.add(source["sample_id"])
        checks = {
            "split": record.original_split, "image_sha256": record.image_sha256,
            "decoded_pixel_sha256": record.decoded_pixel_sha256, "provider_image_bytes": record.image_bytes,
            "width": record.width, "height": record.height, "split_group_id": record.group_id,
            "is_anomaly": int(record.is_defect),
        }
        if any(source[key] != value for key, value in checks.items()):
            raise ValueError("Development snapshot changed source provenance, group, split or label")
        expected_path = _resolve(record.image_path, _resolve(manifest.image_root, base))
        if Path(source["image_path"]).resolve() != expected_path:
            raise ValueError("Development snapshot changed the original image path")
        native_boxes = tuple(SourceBox(source_class=box["provider_class_id"],
                                      yolo_center_xywh=tuple(box["xywh_normalized"])) for box in source["boxes"])
        if native_boxes != record.boxes:
            raise ValueError("Development snapshot changed native annotation coordinates or classes")
        if record.annotation is not None and (source["annotation_sha256"] != record.annotation.sha256
                or Path(source["annotation_path"]).resolve() != record.annotation.path.resolve()):
            raise ValueError("Development snapshot changed native annotation provenance")
    if observed != set(expected):
        raise ValueError("Development snapshot is missing source TRAIN/validation records")


def load_development_dataset(
    manifest_path: str | Path, *, policy: DevelopmentDataPolicy | None = None,
) -> DevelopmentDataset:
    """Audit pinned metadata and source labels; stat images without decoding them.

    Loading is permitted during a model execution hold. Model inputs/labels stay
    gated by trusted policy; actual inference/training needs separate approval.
    """
    path = Path(manifest_path).resolve()
    raw = path.read_bytes()
    manifest = DevelopmentManifest.model_validate_json(raw)
    base = path.parent
    records_raw = _read_pin(manifest.records, base)
    records = tuple(DevelopmentRecord.model_validate(record) for record in json.loads(records_raw))
    if not records or len({record.sample_id for record in records}) != len(records):
        raise ValueError("Missing or duplicate development sample IDs")
    if len({record.source_sample_id for record in records}) != len(records):
        raise ValueError("Duplicate source sample IDs")
    for evidence in manifest.evidence:
        _read_pin(evidence.file, base)
    _validate_source_rows(_read_pin(manifest.source_manifest, base), records, manifest, base)
    allowed_classes = {entry.source_code for entry in manifest.classes}
    for record in records:
        _checked_image_path(record, manifest, base)
        if manifest.split_strategy == "preserved_original_train_validation":
            if record.effective_role != {"train": "TRAIN", "validation": "DEV"}[record.original_split]:
                raise ValueError("Preserved source role changed")
        elif record.original_split != "train":
            raise ValueError("Derived splits may only use original TRAIN")
        if not manifest.physical_identity_verified and record.physical_part_id is not None:
            raise ValueError("Unverified physical identities cannot be invented")
        if manifest.physical_identity_verified and record.physical_part_id is None:
            raise ValueError("Verified grouping requires physical identity per source image")
        if any(box.source_class not in allowed_classes for box in record.boxes):
            raise ValueError("Unregistered source annotation class")
        if record.annotation is not None:
            annotation_path = _resolve(record.annotation.path, base)
            if not annotation_path.is_relative_to(_resolve(manifest.image_root, base)):
                raise ValueError("Annotation escaped the registered source root")
            if {part.casefold() for part in annotation_path.parts} & {"test", "qualification", "final_test", "locked_test"}:
                raise ValueError("Protected annotation path is forbidden")
            annotation_raw = _read_pin(record.annotation, base)
            native = []
            for line in annotation_raw.decode("utf-8").splitlines():
                if not line.strip():
                    continue
                values = line.split()
                if len(values) != 5:
                    raise ValueError("Native annotation must retain YOLO class and four coordinates")
                native.append(SourceBox(source_class=int(values[0]), yolo_center_xywh=tuple(map(float, values[1:]))))
            if tuple(native) != record.boxes:
                raise ValueError("Native annotation bytes and registered labels disagree")
    for field in ("group_id", "physical_part_id", "image_sha256", "decoded_pixel_sha256"):
        owners = {}
        for record in records:
            key = getattr(record, field)
            if key is None:
                continue
            previous = owners.setdefault(key, record.effective_role)
            if previous != record.effective_role:
                raise ValueError(f"TRAIN/DEV leakage in {field}")
    if manifest.split_strategy == "deterministic_original_train_groups":
        dev_count = len({record.group_id for record in records if record.effective_role == "DEV"})
        assignment = dict(deterministic_train_group_roles(records, seed=manifest.split_seed, dev_group_count=dev_count))
        if any(assignment[record.group_id] != record.effective_role for record in records):
            raise ValueError("Persisted group roles disagree with their deterministic TRAIN-only derivation")
    for expected in manifest.expected_counts:
        selected = [record for record in records if record.effective_role == expected.role]
        actual = DevelopmentCounts(role=expected.role, samples=len(selected),
                                   positive=sum(record.is_defect for record in selected),
                                   negative=sum(not record.is_defect for record in selected),
                                   groups=len({record.group_id for record in selected}),
                                   target_instances=sum(len(record.boxes) for record in selected))
        if actual != expected:
            raise ValueError("Development source membership/counts changed")
    return DevelopmentDataset(manifest=manifest, manifest_path=path, manifest_sha256=_sha256(raw),
                              records=records, policy=policy or DevelopmentDataPolicy(), files_checked=True)


def deterministic_train_group_roles(
    records: tuple[DevelopmentRecord, ...], *, seed: str, dev_group_count: int,
) -> tuple[tuple[str, DevelopmentRole], ...]:
    """Return a persistable deterministic group assignment from original TRAIN.

    This helper does not write or modify a split, inspect protected data, or imply
    physical verification. Persist the complete assignment and new counts before
    use; never recalculate it silently when a source membership changes.
    """
    if not seed or not records or any(record.original_split != "train" for record in records):
        raise ValueError("A nonempty seeded derivation may use original TRAIN only")
    groups = sorted({record.group_id for record in records}, key=lambda group: (_sha256((seed + "\0" + group).encode()), group))
    if type(dev_group_count) is not int or not 0 < dev_group_count < len(groups):
        raise ValueError("Derived TRAIN and DEV must both contain complete groups")
    dev_groups = set(groups[:dev_group_count])
    return tuple((group, "DEV" if group in dev_groups else "TRAIN") for group in sorted(groups))
