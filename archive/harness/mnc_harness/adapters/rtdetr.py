"""Frozen RT-DETRv2-R18 bridge; no ML imports, execution or downloads on import.

The broad SoliDAIR source classes are review regions, not factory defect types.
Raw decoder scores remain internal ranking scores, never calibrated confidence.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from ..contracts import Inspection
    from ..model_port import AnalysisOutput


Executor = Callable[[dict, dict], dict]
POLICY_VERSION = "rtdetr-r18-image-gated-review-regions-v1"
REGION_ROLE = "suspected_review_region_not_confirmed_defect"
FEATURE_VERSION = "mc-rtdetrv2-r18-native512-source-class-balanced-v1"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def number(value, low=0.0, high=1.0):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError("A finite number in the declared range is required")
    return value


def xyxy(value):
    if type(value) is not list or len(value) != 4:
        raise ValueError("Four normalized original-image coordinates are required")
    result = [number(v) for v in value]
    if result[0] >= result[2] or result[1] >= result[3]:
        raise ValueError("A positive inspection region is required")
    return result


def box_iou(a, b):
    a, b = xyxy(a), xyxy(b)
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - overlap
    return overlap / union


def validate_policy(policy):
    fields = {"policy_version", "image_threshold", "region_threshold", "geometric_nms_iou", "visible_cap", "region_role"}
    if type(policy) is not dict or set(policy) != fields:
        raise ValueError("The frozen image and region policy is required")
    if policy["policy_version"] != POLICY_VERSION or policy["region_role"] != REGION_ROLE:
        raise ValueError("Only suspected review-region policy is supported")
    threshold = number(policy["image_threshold"], 0.005, 1)
    number(policy["region_threshold"], 0.005, threshold)
    if policy["geometric_nms_iou"] is not None:
        number(policy["geometric_nms_iou"], math.nextafter(0.0, 1.0), 1)
    if type(policy["visible_cap"]) is not int or not 1 <= policy["visible_cap"] <= 6:
        raise ValueError("A bounded review-region cap is required")
    return policy


def artifact_path(spec: dict) -> Path:
    if type(spec) is not dict or set(spec) != {"path", "sha256", "bytes"}:
        raise ValueError("An exact local artifact reference is required")
    path = Path(spec["path"])
    if not path.is_absolute() or not path.is_file() or path.is_symlink():
        raise ValueError("A regular local artifact is required")
    if type(spec["bytes"]) is not int or spec["bytes"] <= 0:
        raise ValueError("A positive artifact size is required")
    digest = spec["sha256"]
    if type(digest) is not str or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("An exact SHA-256 binding is required")
    if path.stat().st_size != spec["bytes"] or file_sha256(path) != digest:
        raise ValueError("A pinned model artifact changed")
    return path.resolve()


def validate_manifest(manifest: dict):
    fields = {"schema_version", "model_id", "model_version", "display_name", "source_project_root", "source_root", "source_file_count", "artifacts", "runtime", "policy", "provenance"}
    if type(manifest) is not dict or set(manifest) != fields or type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise ValueError("The exact frozen model manifest is required")
    for key in ("model_id", "model_version", "display_name"):
        if type(manifest[key]) is not str or not manifest[key] or len(manifest[key]) > 120:
            raise ValueError("A bounded model identity is required")
    runtime = manifest["runtime"]
    expected = {"device": "cpu", "weights_only": True, "network_allowed": False, "cpu_threads": 4,
                "tile_size": 512, "stride": 410, "max_pixels": 20_000_000, "max_tiles": 200}
    if type(runtime) is not dict or set(runtime) != set(expected) | {"package_versions"}:
        raise ValueError("The frozen CPU-only runtime is required")
    if any(type(runtime[k]) is not type(v) or runtime[k] != v for k, v in expected.items()):
        raise ValueError("Only the frozen CPU-only runtime is permitted")
    if type(runtime["package_versions"]) is not dict or not runtime["package_versions"]:
        raise ValueError("Pinned inference package versions are required")
    if type(manifest["source_file_count"]) is not int or manifest["source_file_count"] <= 0:
        raise ValueError("A pinned upstream file count is required")
    if type(manifest["artifacts"]) is not dict or set(manifest["artifacts"]) != {"checkpoint", "checkpoint_metadata", "selected_policy", "upstream_manifest", "upstream_archive"}:
        raise ValueError("Complete pinned model and policy references are required")
    for key in ("source_project_root", "source_root"):
        if type(manifest[key]) is not str or not Path(manifest[key]).is_absolute():
            raise ValueError("Absolute local source roots are required")
    validate_policy(manifest["policy"])
    provenance = manifest["provenance"]
    if type(provenance) is not dict or type(provenance.get("source_implementation")) is not list:
        raise ValueError("Implementation source provenance is required")
    for key in ("confidence_is_factory_probability", "supports_factory_defect_subtypes", "factory_accuracy_verified"):
        if provenance.get(key) is not False:
            raise ValueError("Unsupported factory probability or subtype claims are forbidden")
    return manifest


def verify_assets(manifest: dict):
    """Hash local files only, without importing Torch or deserializing weights."""
    validate_manifest(manifest)
    artifacts = {name: artifact_path(spec) for name, spec in manifest["artifacts"].items()}
    selected = json.loads(artifacts["selected_policy"].read_text(encoding="utf-8"))
    metadata = json.loads(artifacts["checkpoint_metadata"].read_text(encoding="utf-8"))
    if selected.get("policy") != manifest["policy"] or selected.get("checkpoint", {}).get("sha256") != manifest["artifacts"]["checkpoint"]["sha256"]:
        raise ValueError("Selected review policy and checkpoint differ")
    if selected.get("confidence_is_factory_probability") is not False or selected.get("regions_require_human_review") is not True:
        raise ValueError("Review-region interpretation is required")
    if metadata.get("feature_version") != FEATURE_VERSION or metadata.get("architecture") != "official_rtdetrv2_r18vd" or metadata.get("completed_steps") != 3600:
        raise ValueError("Only the pinned RT-DETR final3600 baseline is supported")
    checkpoint = metadata.get("checkpoint", {})
    if checkpoint.get("sha256") != manifest["artifacts"]["checkpoint"]["sha256"]:
        raise ValueError("Checkpoint metadata identity differs")
    parameters = metadata.get("parameters", {})
    for key, expected in {"tile_size": 512, "stride": 410, "inference_top_queries_per_tile": 100,
                          "inference_score_floor": 0.005, "global_class_aware_NMS_iou": 0.5,
                          "global_detection_cap": 100}.items():
        if type(parameters.get(key)) is not type(expected) or parameters[key] != expected:
            raise ValueError("Checkpoint preprocessing and decoder contract differ")
    upstream = json.loads(artifacts["upstream_manifest"].read_text(encoding="utf-8"))
    entries = upstream.get("files")
    if type(entries) is not list or len(entries) != manifest["source_file_count"]:
        raise ValueError("The complete pinned upstream source is required")
    if upstream.get("commit") != manifest["provenance"].get("upstream_commit") or upstream.get("source_archive", {}).get("sha256") != manifest["artifacts"]["upstream_archive"]["sha256"]:
        raise ValueError("The upstream source commit and archive identity differ")
    root = Path(manifest["source_root"]).resolve(strict=True)
    project = Path(manifest["source_project_root"]).resolve(strict=True)
    if not root.is_relative_to(project) or any(not path.is_relative_to(project) for path in artifacts.values()):
        raise ValueError("All frozen assets must remain in the read-only source project")
    tracked = {str(path): manifest["artifacts"][name]["sha256"] for name, path in artifacts.items()}
    for spec in manifest["provenance"]["source_implementation"]:
        path = artifact_path(spec)
        if not path.is_relative_to(project):
            raise ValueError("Implementation provenance escapes the source project")
        tracked[str(path)] = spec["sha256"]
    names = set()
    for row in entries:
        if type(row) is not dict or set(row) != {"path", "bytes", "sha256"} or type(row["path"]) is not str:
            raise ValueError("Exact upstream source metadata is required")
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or relative.as_posix() in names:
            raise ValueError("Unique relative upstream source names are required")
        names.add(relative.as_posix())
        path = root / relative
        if not path.resolve().is_relative_to(root):
            raise ValueError("Upstream source escapes its root")
        verified = artifact_path({**row, "path": str(path)})
        tracked[str(verified)] = row["sha256"]
    return {"artifacts": artifacts, "upstream": upstream, "tracked": tracked, "metadata": metadata}


def project_review_regions(detections, policy):
    """Mirror the source policy: image gate, geometric NMS, then visible cap."""
    validate_policy(policy)
    if type(detections) is not list or len(detections) > 100:
        raise ValueError("The verified global raw100 detections are required")
    previous = math.inf
    for row in detections:
        if type(row) is not dict or set(row) != {"bbox", "score", "model_class"}:
            raise ValueError("Exact raw review-region fields are required")
        score = number(row["score"], 0.005, 1)
        if score > previous:
            raise ValueError("Raw score order must be preserved")
        previous = score
        xyxy(row["bbox"])
        if type(row["model_class"]) is not int or row["model_class"] not in (1, 2, 3):
            raise ValueError("Only broad source-native classes are supported")
    score = detections[0]["score"] if detections else 0.0
    positive = score >= policy["image_threshold"]
    regions = []
    if positive:
        for row in detections:
            if row["score"] >= policy["region_threshold"] and (policy["geometric_nms_iou"] is None or all(box_iou(row["bbox"], kept["bbox"]) <= policy["geometric_nms_iou"] for kept in regions)):
                regions.append(deepcopy(row))
    return score, positive, regions, regions[:policy["visible_cap"]]


class RtdetrAdapter:
    """Invocation requires an explicitly supplied owned CPU process executor."""

    def __init__(self, manifest: dict | Path, *, executor: Executor):
        self._manifest = deepcopy(manifest) if isinstance(manifest, dict) else json.loads(Path(manifest).read_text(encoding="utf-8"))
        validate_manifest(self._manifest)
        if not callable(executor):
            raise ValueError("An explicit owned inference executor is required")
        self.executor = executor
        self.model_id = self._manifest["model_id"]
        self.model_version = self._manifest["model_version"]
        self.display_name = self._manifest["display_name"]

    def predict(self, image_path: Path, *, expected_size=None):
        from PIL import Image

        verify_assets(self._manifest)
        image_path = Path(image_path).resolve(strict=True)
        image_hash = file_sha256(image_path)
        with Image.open(image_path) as image:
            width, height = image.size
            if image.mode != "RGB" or image.getexif().get(274, 1) != 1 or getattr(image, "n_frames", 1) != 1:
                raise ValueError("A static oriented RGB inspection image is required")
        if min(width, height) < 512 or width * height > self._manifest["runtime"]["max_pixels"]:
            raise ValueError("This frozen baseline requires native dimensions of at least 512 pixels")
        tiles = fixed_tiles(width, height)
        if expected_size is not None and (width, height) != tuple(expected_size):
            raise ValueError("Inspection image dimensions changed")
        request = {"schema_version": 1, "image_path": str(image_path), "image_sha256": image_hash,
                   "image_width": width, "image_height": height, "device": "cpu"}
        result = self.executor(deepcopy(request), deepcopy(self._manifest))
        fields = {"schema_version", "model_id", "model_version", "image_sha256", "image_width", "image_height", "device", "detections", "fixed_tile_count"}
        if type(result) is not dict or set(result) != fields:
            raise ValueError("An exact completed inference result is required")
        for key, expected in {"schema_version": 1, "model_id": self.model_id, "model_version": self.model_version,
                              "image_sha256": image_hash, "image_width": width, "image_height": height, "device": "cpu"}.items():
            if type(result[key]) is not type(expected) or result[key] != expected:
                raise ValueError("The inference result does not match its request")
        expected_tiles = len(tiles)
        if type(result["fixed_tile_count"]) is not int or result["fixed_tile_count"] != expected_tiles:
            raise ValueError("Native tile geometry differs from the frozen baseline")
        score, positive, raw_regions, visible = project_review_regions(result["detections"], self._manifest["policy"])
        verify_assets(self._manifest)
        if file_sha256(image_path) != image_hash:
            raise ValueError("The inspection image changed during analysis")
        return {"model_id": self.model_id, "model_version": self.model_version, "image_score": score,
                "image_defective": positive, "findings": visible, "raw_regions": raw_regions}

    def analyze(self, inspection: Inspection, image_path: Path) -> AnalysisOutput:
        from ..contracts import Box, Finding
        from ..model_port import AnalysisOutput

        prediction = self.predict(image_path, expected_size=(inspection.image_width, inspection.image_height))
        findings = []
        for index, row in enumerate(prediction["findings"], 1):
            x1, y1, x2, y2 = row["bbox"]
            findings.append(Finding(id=f"rtdetr-region-{index}", origin="model", defect_type="other",
                                    box=Box(x=x1, y=y1, width=x2 - x1, height=y2 - y1)))
        return AnalysisOutput(model_id=self.model_id, model_version=self.model_version, findings=findings)


def axis_starts(span):
    if type(span) is not int or span < 512:
        raise ValueError("A complete native512 input dimension is required")
    return sorted(set(range(0, span - 512 + 1, 410)) | {span - 512})


def fixed_tiles(width, height):
    if width * height > 20_000_000:
        raise ValueError("Image exceeds the frozen pixel limit")
    result = [(x, y, x + 512, y + 512) for y in axis_starts(height) for x in axis_starts(width)]
    if len(result) > 200:
        raise ValueError("Image exceeds the native tile budget")
    return result
