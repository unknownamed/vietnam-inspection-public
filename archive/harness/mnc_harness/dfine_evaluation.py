"""Trusted parent bridge from pinned D-FINE output to the fixed exposed DEV.

No execution, model import, threshold search, calibration or release promotion.
Actual execution/cleanup trust requires an explicitly injected receipt verifier.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
from typing import Literal, Protocol
from uuid import UUID
import zipfile

from pydantic import Field

from .comparison import evaluate_common_clean_subset, evaluate_development_predictions
from .dfine_training import (
    COCO_WEIGHTS_SHA256, ORIGINAL_TRAIN_SOURCE_MANIFEST_SHA256, SOURCE_COMMIT,
    SOURCE_ZIP_SHA256, TRAIN_CONTRACT_SHA256, TrainSettings, digest, file_hash,
    fixed_tiles, global_nms, plain, validate_inference_request,
    validate_original_training_manifest,
)
from .evaluation import EvaluationPrediction, FilePin, FrozenContract, NormalizedBox
from .qualification import ExpectedCohort, ModelBinding, check_development_targets


COMMON_CLEAN_SHA256 = "401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29"
FULL_COUNTS = ExpectedCohort(samples=175, positive=53, negative=122, ground_truth_instances=93)
CLEAN_COUNTS = ExpectedCohort(samples=157, positive=35, negative=122, ground_truth_instances=59)


class DfineEvaluationRegistration(FrozenContract):
    schema_version: Literal[1]
    model_id: str = Field(min_length=1, max_length=120)
    model_version: str = Field(min_length=1, max_length=120)
    checkpoint: FilePin
    checkpoint_receipt: FilePin
    assets: FilePin
    source_archive: FilePin
    source_inventory: FilePin
    coco_weights: FilePin
    worker: FilePin
    geometry: FilePin
    settings: FilePin
    train_manifest: FilePin
    dataset_manifest: FilePin
    common_clean_cohort: FilePin
    runtime_registration: FilePin
    resource_policy: FilePin
    inference_policy: FilePin


@dataclass(frozen=True)
class DfineBatchEvidence:
    owned_root: Path
    request: FilePin
    result: FilePin
    guard_receipt: FilePin
    post_exit_audit: FilePin
    runtime_receipt: FilePin


@dataclass(frozen=True)
class DfineExecutionExpectation:
    registration_sha256: str
    evidence_sha256: str
    request_sha256: str
    result_sha256: str
    checkpoint_sha256: str
    worker_sha256: str
    runtime_registration_sha256: str
    resource_policy_sha256: str

    @property
    def fingerprint(self):
        return digest(asdict(self))


@dataclass(frozen=True)
class VerifiedDfineExecution:
    """Observations returned by trusted code; constructing this is not proof."""
    expectation_sha256: str
    verifier_id: str
    job_id: str
    own_uid: int
    worker_pid: int
    worker_start_ticks: int
    worker_pgid: int
    remote_cwd: str
    worker_exit_code: int
    remaining_worker_processes: int
    remaining_cgroup_processes: int
    remaining_owned_gpu_processes: int
    unit_inactive: bool
    guardian_identity_absent: bool
    source_pins_unchanged: bool
    input_pins_unchanged: bool
    runtime_tree_reverified: bool


class DfineExecutionVerifier(Protocol):
    def verify_execution(self, evidence: DfineBatchEvidence, *,
                         expected: DfineExecutionExpectation) -> VerifiedDfineExecution:
        """Independently verify pinned guardian/post-exit/runtime evidence.

        Must bind the reviewed command and request/output files, real owned UID,
        PID/start/cwd/PGID/cgroup, successful worker exit, unchanged inputs/code,
        pinned runtime/policy, inactive unit and absent guardian/GPU/processes.
        A worker's self-report or a cached cleanup boolean is insufficient.
        """


def _verify_pin(pin: FilePin):
    pin = FilePin.model_validate(pin)
    path = plain(pin.path)
    if not pin.path.is_absolute() or not path.is_file() or file_hash(path) != pin.sha256:
        raise ValueError("dfine_evaluation_artifact_pin_changed")
    return path


def _read_json(pin: FilePin, *, limit=8 * 1024 * 1024):
    path = _verify_pin(pin)
    if path.stat().st_size > limit:
        raise ValueError("dfine_evaluation_json_too_large")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("dfine_evaluation_duplicate_json_key")
            result[key] = value
        return result
    def bad_constant(_):
        raise ValueError("dfine_evaluation_nonfinite_json")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs,
                      parse_constant=bad_constant)


def _policy(value):
    fixed = {"schema_version": 1, "policy_version": "dfine_native1024_stride512_global100_v1",
        "tile_size": 1024, "stride": 512, "score_floor": .005, "global_nms_iou": .5,
        "global_top_k": 100, "common_top_k": 5, "source_class": 0,
        "comparison": "score_greater_than_or_equal", "scores_are_calibrated_probabilities": False}
    if (type(value) is not dict or set(value) != set(fixed) | {"image_threshold", "region_threshold"}
            or any(type(value[key]) is not type(expected) or value[key] != expected for key, expected in fixed.items())):
        raise ValueError("dfine_evaluation_policy_changed")
    for key in ("image_threshold", "region_threshold"):
        if type(value[key]) not in (int, float) or not math.isfinite(value[key]) or not .005 <= value[key] <= 1:
            raise ValueError("dfine_evaluation_threshold_invalid")
    return value


def _pin_spec(pin):
    return {"path": str(pin.path), "sha256": pin.sha256, "bytes": pin.path.stat().st_size}


def verify_evaluation_registration(registration_pin: FilePin):
    """Hash/parse reviewed artifacts only. Never deserialize a checkpoint."""
    registration = DfineEvaluationRegistration.model_validate(_read_json(registration_pin))
    for name in DfineEvaluationRegistration.model_fields:
        value = getattr(registration, name)
        if isinstance(value, FilePin):
            _verify_pin(value)
    if (registration.source_archive.sha256 != SOURCE_ZIP_SHA256
            or registration.coco_weights.sha256 != COCO_WEIGHTS_SHA256
            or registration.dataset_manifest.sha256 != ORIGINAL_TRAIN_SOURCE_MANIFEST_SHA256
            or registration.common_clean_cohort.sha256 != COMMON_CLEAN_SHA256):
        raise ValueError("dfine_evaluation_original_registration_changed")
    inventory = _read_json(registration.source_inventory)
    archive_hashes = {}
    with zipfile.ZipFile(registration.source_archive.path) as archive:
        for entry in archive.infolist():
            if not entry.is_dir():
                parts = PurePosixPath(entry.filename).parts
                if not parts or parts[0] != "D-FINE-" + SOURCE_COMMIT:
                    raise ValueError("dfine_evaluation_source_archive_changed")
                archive_hashes[PurePosixPath(*parts[1:]).as_posix()] = hashlib.sha256(archive.read(entry)).hexdigest()
    if (inventory.get("source_commit") != SOURCE_COMMIT or inventory.get("archive_sha256") != SOURCE_ZIP_SHA256
            or inventory.get("file_hashes") != archive_hashes or inventory.get("tree_fingerprint") != digest(archive_hashes)):
        raise ValueError("dfine_evaluation_source_inventory_changed")
    assets = _read_json(registration.assets)
    if (set(assets) != {"schema_version", "source_root", "source_tree_fingerprint", "weights_path", "weights_sha256", "runtime_pins"}
            or assets["schema_version"] != 1 or assets["source_tree_fingerprint"] != inventory["tree_fingerprint"]
            or assets["weights_sha256"] != COCO_WEIGHTS_SHA256):
        raise ValueError("dfine_evaluation_assets_changed")
    pins = assets["runtime_pins"]
    if (type(pins) is not list or len(pins) != 2
            or any(type(pin) is not dict or set(pin) != {"path", "sha256"} for pin in pins)
            or {PurePosixPath(pin["path"].replace("\\", "/")).name: pin["sha256"] for pin in pins}
            != {"dfine_worker.py": registration.worker.sha256, "dfine_training.py": registration.geometry.sha256}):
        raise ValueError("dfine_evaluation_runtime_code_changed")
    settings = TrainSettings(**_read_json(registration.settings))
    train = validate_original_training_manifest(_read_json(registration.train_manifest))
    expected_binding = {"source_commit": SOURCE_COMMIT, "source_tree_fingerprint": inventory["tree_fingerprint"],
        "coco_initial_sha256": COCO_WEIGHTS_SHA256, "train_member_fingerprint": train["member_fingerprint"],
        "source_manifest_sha256": train["source_manifest_sha256"], "contract_sha256": TRAIN_CONTRACT_SHA256,
        "settings_sha256": settings.fingerprint, "runtime_pins_fingerprint": digest(pins)}
    receipt = _read_json(registration.checkpoint_receipt)
    if (receipt.get("schema_version") != 1 or receipt.get("sha256") != registration.checkpoint.sha256
            or receipt.get("path") != registration.checkpoint.path.name or receipt.get("binding") != expected_binding
            or receipt.get("settings_sha256") != settings.fingerprint or receipt.get("purpose") != "training"
            or receipt.get("gradients_pending") is not False):
        raise ValueError("dfine_evaluation_checkpoint_binding_changed")
    policy = _policy(_read_json(registration.inference_policy))
    # Runtime tree and actual resource-policy enforcement are checked by the
    # concrete external verifier; their exact registration files are pinned here.
    _read_json(registration.runtime_registration)
    _read_json(registration.resource_policy)
    return registration, policy, train, expected_binding


def _development_members(dataset):
    labels = dataset.trusted_labels("DEV")
    descriptors = dataset.model_inputs("DEV")
    if (dataset.files_checked is not True or dataset.manifest_sha256 != ORIGINAL_TRAIN_SOURCE_MANIFEST_SHA256
            or dataset.manifest.physical_identity_verified is not False or dataset.manifest.qualified_for_final is not False
            or len(descriptors) != 175 or len({label.sample_id for label in labels}) != 175
            or (len(labels), sum(label.is_defect for label in labels), sum(not label.is_defect for label in labels),
                sum(len(label.boxes) for label in labels)) != (175, 53, 122, 93)
            or {label.sample_id for label in labels} != {item.sample_id for item in descriptors}):
        raise ValueError("dfine_evaluation_fixed_dev175_required")
    records = {record.image_sha256: record for record in dataset.records if record.effective_role == "DEV"}
    members = {}
    for descriptor in descriptors:
        record = records.get(descriptor.image_sha256)
        if (record is None or record.original_split != "validation"
                or descriptor.sample_id != hashlib.sha256((dataset.manifest.dataset_id + "\0" + record.sample_id).encode()).hexdigest()):
            raise ValueError("dfine_evaluation_dev_member_changed")
        members[descriptor.sample_id] = {"sample_id": descriptor.sample_id, "image_sha256": descriptor.image_sha256,
            "decoded_pixel_sha256": record.decoded_pixel_sha256, "width": descriptor.width, "height": descriptor.height}
    if len(members) != 175:
        raise ValueError("dfine_evaluation_dev_member_changed")
    return members


def stage_dfine_development_inputs(dataset, destination: Path):
    """Explicit trusted-parent copy; worker sees no label or source filename."""
    members = _development_members(dataset)
    destination = plain(destination)
    for protected in (dataset.manifest.image_root.resolve(), dataset.manifest_path.parent.resolve()):
        if destination.is_relative_to(protected) or protected.is_relative_to(destination):
            raise ValueError("dfine_evaluation_staging_overlaps_source")
    destination.mkdir(parents=True, exist_ok=False)
    rows = []
    for identity, member in sorted(members.items()):
        raw = dataset.read_model_image(identity)
        if hashlib.sha256(raw).hexdigest() != member["image_sha256"]:
            raise ValueError("dfine_evaluation_input_bytes_changed")
        path = destination / (identity + ".image")
        with path.open("xb") as stream:
            stream.write(raw)
        rows.append({**member, "image_path": str(path)})
    return validate_inference_request({"schema_version": 1, "role": "DEV_INPUTS_ONLY", "samples": rows})


def _validate_requested_members(request, members):
    validate_inference_request(request)
    for sample in request["samples"]:
        if sample["sample_id"] not in members or {key: value for key, value in sample.items() if key != "image_path"} != members[sample["sample_id"]]:
            raise ValueError("dfine_evaluation_request_member_changed")


def predictions_from_dfine_result(result, request, policy, *, common_top5=False):
    """Validate raw native coordinates and replay the exact global NMS policy."""
    validate_inference_request(request)
    _policy(policy)
    if type(common_top5) is not bool:
        raise ValueError("dfine_evaluation_explicit_view_required")
    fields = {"schema_version", "checkpoint_sha256", "contract_sha256", "score_floor", "global_nms_iou",
              "global_top_k", "coordinate_system", "samples", "scores_are_calibrated_probabilities"}
    fixed = {"schema_version": 1, "contract_sha256": TRAIN_CONTRACT_SHA256, "score_floor": .005,
             "global_nms_iou": .5, "global_top_k": 100, "coordinate_system": "normalized_original_xyxy",
             "scores_are_calibrated_probabilities": False}
    expected = {row["sample_id"]: row for row in request["samples"]}
    if (type(result) is not dict or set(result) != fields
            or any(type(result[key]) is not type(value) or result[key] != value for key, value in fixed.items())
            or type(result["samples"]) is not dict or set(result["samples"]) != set(expected)):
        raise ValueError("dfine_evaluation_worker_result_changed")
    predictions = {}
    for identity, source in expected.items():
        row = result["samples"][identity]
        tile_count = len(fixed_tiles(source["width"], source["height"]))
        if (type(row) is not dict or set(row) != {"raw_detections", "detections", "tile_count", "image_sha256"}
                or type(row["tile_count"]) is not int or row["tile_count"] != tile_count
                or row["image_sha256"] != source["image_sha256"] or type(row["raw_detections"]) is not list
                or len(row["raw_detections"]) > tile_count * 300 or type(row["detections"]) is not list):
            raise ValueError("dfine_evaluation_worker_sample_changed")
        previous = (-1, -1)
        for detection in row["raw_detections"]:
            if (type(detection) is not dict or set(detection) != {"bbox", "score", "source_class", "tile_index", "query_index"}
                    or type(detection["source_class"]) is not int or detection["source_class"] != 0
                    or type(detection["tile_index"]) is not int or not 0 <= detection["tile_index"] < tile_count
                    or type(detection["query_index"]) is not int or not 0 <= detection["query_index"] < 300
                    or type(detection["score"]) not in (int, float) or not math.isfinite(detection["score"])
                    or not .005 <= detection["score"] <= 1):
                raise ValueError("dfine_evaluation_raw_detection_changed")
            box = detection["bbox"]
            if (type(box) is not list or len(box) != 4
                    or any(type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1 for value in box)
                    or not box[0] < box[2] or not box[1] < box[3]):
                raise ValueError("dfine_evaluation_original_coordinates_invalid")
            pair = detection["tile_index"], detection["query_index"]
            if pair <= previous:
                raise ValueError("dfine_evaluation_duplicate_or_reordered_query")
            previous = pair
        native = global_nms(row["raw_detections"])
        if digest(row["detections"]) != digest(native):
            raise ValueError("dfine_evaluation_global_nms_changed")
        positive = bool(native and native[0]["score"] >= policy["image_threshold"])
        selected = [item for item in native if item["score"] >= policy["region_threshold"]] if positive else []
        if common_top5:
            selected = selected[:5]
        boxes = tuple(NormalizedBox(x=item["bbox"][0], y=item["bbox"][1],
            width=item["bbox"][2] - item["bbox"][0], height=item["bbox"][3] - item["bbox"][1]) for item in selected)
        predictions[identity] = EvaluationPrediction(image_defective=positive, boxes=boxes)
    return predictions


def _verify_execution(evidence, verifier, registration_pin, registration):
    root = plain(evidence.owned_root)
    if not Path(evidence.owned_root).is_absolute() or not root.is_dir() or str(UUID(root.name)) != root.name:
        raise ValueError("dfine_evaluation_owned_evidence_root_required")
    pins = {}
    for name in ("request", "result", "guard_receipt", "post_exit_audit", "runtime_receipt"):
        pin = getattr(evidence, name)
        path = _verify_pin(pin)
        if not path.is_relative_to(root):
            raise ValueError("dfine_evaluation_receipt_outside_owned_root")
        pins[name] = {"path": str(path), "sha256": pin.sha256}
    expected = DfineExecutionExpectation(registration_pin.sha256, digest(pins), evidence.request.sha256,
        evidence.result.sha256, registration.checkpoint.sha256, registration.worker.sha256,
        registration.runtime_registration.sha256, registration.resource_policy.sha256)
    proof = verifier.verify_execution(evidence, expected=expected)
    if (type(proof) is not VerifiedDfineExecution or proof.expectation_sha256 != expected.fingerprint
            or type(proof.verifier_id) is not str or not proof.verifier_id.strip()
            or proof.job_id != root.name or PurePosixPath(proof.remote_cwd).name != root.name
            or not PurePosixPath(proof.remote_cwd).is_absolute()
            or any(type(value) is not int or value <= 0 for value in (proof.own_uid, proof.worker_pid, proof.worker_start_ticks))
            or type(proof.worker_pgid) is not int or proof.worker_pgid != proof.worker_pid
            or any(type(value) is not int or value != 0 for value in (proof.worker_exit_code,
                proof.remaining_worker_processes, proof.remaining_cgroup_processes, proof.remaining_owned_gpu_processes))
            or any(value is not True for value in (proof.unit_inactive, proof.guardian_identity_absent,
                proof.source_pins_unchanged, proof.input_pins_unchanged, proof.runtime_tree_reverified))):
        raise ValueError("dfine_evaluation_execution_cleanup_unverified")
    for name in pins:
        _verify_pin(getattr(evidence, name))
    return proof


def evaluate_dfine_batches(dataset, registration_pin: FilePin, batches: tuple[DfineBatchEvidence, ...], *,
                          verifier: DfineExecutionVerifier | None = None):
    """Re-score only externally verified immutable batches; require full175.

    Missing batches retain full denominators with no metrics. Even an otherwise
    complete clean157 view is withheld until all175 requested images finish.
    """
    if verifier is None or not callable(getattr(verifier, "verify_execution", None)):
        raise ValueError("dfine_evaluation_concrete_execution_verifier_unavailable")
    registration_pin = FilePin.model_validate(registration_pin)
    registration, policy, train, checkpoint_binding = verify_evaluation_registration(registration_pin)
    if dataset.manifest_sha256 != registration.dataset_manifest.sha256 or dataset.manifest_path.resolve() != registration.dataset_manifest.path.resolve():
        raise ValueError("dfine_evaluation_dataset_pin_changed")
    members = _development_members(dataset)
    if (set(row["image_sha256"] for row in train["samples"]) & {row["image_sha256"] for row in members.values()}
            or set(row["decoded_pixel_sha256"] for row in train["samples"]) & {row["decoded_pixel_sha256"] for row in members.values()}):
        raise ValueError("dfine_evaluation_train_dev_overlap")
    native, common, evidence_rows = {}, {}, []
    for evidence in batches:
        request = _read_json(evidence.request)
        _validate_requested_members(request, members)
        if set(native) & {sample["sample_id"] for sample in request["samples"]}:
            raise ValueError("dfine_evaluation_repeated_dev_member")
        result = _read_json(evidence.result, limit=256 * 1024 * 1024)
        if type(result) is not dict or result.get("checkpoint_sha256") != registration.checkpoint.sha256:
            raise ValueError("dfine_evaluation_result_checkpoint_changed")
        proof = _verify_execution(evidence, verifier, registration_pin, registration)
        native.update(predictions_from_dfine_result(result, request, policy))
        common.update(predictions_from_dfine_result(result, request, policy, common_top5=True))
        evidence_rows.append({"owned_root": str(evidence.owned_root), "request_sha256": evidence.request.sha256,
            "result_sha256": evidence.result.sha256, "post_exit_audit_sha256": evidence.post_exit_audit.sha256,
            "execution_verification": asdict(proof)})
    full = evaluate_development_predictions(dataset, native)
    top5 = evaluate_development_predictions(dataset, common)
    clean = targets_clean = None
    if full["complete"]:
        spec = _pin_spec(registration.common_clean_cohort)
        clean = {"native_policy": evaluate_common_clean_subset(dataset, native, spec),
                 "common_top5": evaluate_common_clean_subset(dataset, common, spec)}
        targets_clean = {name: check_development_targets(report, CLEAN_COUNTS) for name, report in clean.items()}
    binding = ModelBinding(model_id=registration.model_id, model_version=registration.model_version,
        model_sha256=registration.checkpoint.sha256, runtime_sha256=digest(_read_json(registration.runtime_registration)),
        inference_policy_sha256=digest(policy), provenance_sha256=digest(registration.model_dump(mode="json")))
    # Recheck all source/model/policy artifacts after receipt parsing and scoring.
    verify_evaluation_registration(registration_pin)
    return {"schema_version": 1, "candidate_id": registration.model_id, "candidate_sha256": registration_pin.sha256,
        "binding": binding.model_dump(mode="json"), "checkpoint_binding": checkpoint_binding,
        "native_policy": full, "common_top5": top5, "common_clean_dev": clean,
        "development_targets": {"native_policy": check_development_targets(full, FULL_COUNTS),
            "common_top5": check_development_targets(top5, FULL_COUNTS), "common_clean_dev": targets_clean},
        "native_region_cap": 100, "common_region_cap": 5, "confidence": None,
        "role": "exposed_development", "factory_qualified": False, "release_qualified": False,
        "coverage": [dataset.manifest.product_family], "physical_identity_verified": False,
        "source_labels_supplied_to_model": False,
        "clean_view_withheld_until_full175_complete": not full["complete"],
        "training_overlap": {"train_photos": 542, "exact_dev_image_sha_overlap": 0,
            "exact_dev_decoded_pixel_overlap": 0, "physical_independence_verified": False,
            "common157_preserves_existing_cross_model_partition": True}, "receipts": evidence_rows}
