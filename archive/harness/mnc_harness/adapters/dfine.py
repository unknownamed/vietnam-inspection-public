"""Verified D-FINE record lookup, never fresh inference or operational release.

No model/process/network starts on import or lookup. An explicitly injected
independent verifier replays retained execution evidence. Raw scores remain
ranking scores; only suspected regions enter the model-neutral product port.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import hashlib
import io
import os
from pathlib import Path
import re
from typing import Protocol
from uuid import uuid4

from PIL import Image

from .. import dfine_evaluation as evaluation
from ..contracts import Box, Finding, Inspection
from ..dfine_training import canonical, digest, file_hash, plain, validate_inference_request
from ..evaluation import FilePin
from ..model_port import AnalysisOutput, ModelRegistration


SOURCE_FAMILY = "public_aluminum_hpdc_surface_proxy"
WORKER_SHA256 = "a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e"
CHECKPOINT_PROTOCOL = "immutable_generation_commit_pointer_v1"
RECORD_MODE = "verified_retained_record_lookup"
PRECISION = {
    "precision_policy": "full_fp32_model_loss_backward_v1",
    "runtime_precision_override": True,
    "settings_amp_declaration": "fp16",
    "settings_amp_controls_runtime": False,
    "scaler_enabled": False,
    "autocast_enabled": False,
    "tf32_allowed": False,
    "effective_grad_scaler_scale": 1.0,
}
SCOPE_NOTES = {
    "ko": "검증된 기록 조회 · 공개 알루미늄 다이캐스팅 표면 범위 · 새 추론 및 공장 검증 아님",
    "vi": "Tra cứu hồ sơ đã kiểm chứng · Bề mặt nhôm đúc áp lực công khai · Không phải suy luận mới hay kiểm chứng tại nhà máy",
}
NO_REGIONS = {"ko": "의심 영역 미검출 · 검토 대기", "vi": "Chưa phát hiện vùng nghi vấn · Chờ xem xét"}
FAMILY_LABELS = {"ko": "알루미늄 다이캐스팅 표면 · 공개 기록", "vi": "Bề mặt nhôm đúc áp lực · Hồ sơ công khai"}
_GENERATION = re.compile(r"checkpoint-u([0-9]{8})-[0-9a-f]{32}")
_COMMON_COMMIT = {"schema_version", "purpose", "checkpoint_protocol", "generation_id", "payload", "receipt",
    "previous_commit", "binding_sha256", "settings_sha256", "cursor", "updates", "committed_exposures",
    "gradients_pending", "publication_source_sha256", "migration_attestation_sha256", *PRECISION}
_RECEIPT = {"schema_version", "path", "sha256", "bytes", "binding", "settings_sha256", "purpose", "cursor",
    "updates", "committed_exposures", "gradients_pending", "checkpoint_protocol", "generation_id",
    "publication_source_sha256", "migration_attestation_sha256", *PRECISION}


def _error(reason):
    raise ValueError("dfine_record_" + reason)


def _precision(value):
    if type(value) is not dict:
        _error("precision_changed")
    for name, expected in PRECISION.items():
        actual = value.get(name)
        if name == "effective_grad_scaler_scale":
            valid = type(actual) in (float, int) and actual == 1.0
        else:
            valid = type(actual) is type(expected) and actual == expected
        if not valid:
            _error("precision_changed")


def _json(pin, *, limit=8 * 1024 * 1024):
    value = evaluation._read_json(pin, limit=limit)
    evaluation._verify_pin(pin)  # Also bind the bytes after parsing.
    return value


def _spec(pin):
    return {"path": str(pin.path), "sha256": pin.sha256}


def _counts(value):
    cursor, updates, exposures = value.get("cursor"), value.get("updates"), value.get("committed_exposures")
    if (type(cursor) is not dict or set(cursor) != {"epoch", "index"}
            or any(type(cursor[k]) is not int for k in cursor)
            or not 0 <= cursor["epoch"] <= 40 or not 0 <= cursor["index"] < 998
            or cursor["index"] % 16 or cursor["epoch"] == 40 and cursor["index"] != 0
            or type(updates) is not int or updates != cursor["epoch"] * 63 + cursor["index"] // 16
            or type(exposures) is not int or exposures != cursor["epoch"] * 998 + cursor["index"]):
        _error("checkpoint_counts_changed")


def _relative(reference, generation, suffix, actual_pin=None):
    if (type(reference) is not dict or set(reference) != {"path", "sha256", "bytes"}
            or reference["path"] != "checkpoints/" + generation + suffix
            or type(reference["sha256"]) is not str or re.fullmatch(r"[0-9a-f]{64}", reference["sha256"]) is None
            or type(reference["bytes"]) is not int or not 0 < reference["bytes"] <= 2 * 1024**3):
        _error("publication_pin_changed")
    if actual_pin is not None:
        path = evaluation._verify_pin(actual_pin)
        if (path.name != generation + suffix or actual_pin.sha256 != reference["sha256"]
                or path.stat().st_size != reference["bytes"]):
            _error("publication_pin_changed")


def _commit(value, generation, binding, settings_sha256):
    if (type(value) is not dict or set(value) != _COMMON_COMMIT
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or value["purpose"] != "dfine_training_checkpoint_commit_v1"
            or value["checkpoint_protocol"] != CHECKPOINT_PROTOCOL or value["generation_id"] != generation
            or value["binding_sha256"] != digest(binding) or value["settings_sha256"] != settings_sha256
            or value["publication_source_sha256"] != WORKER_SHA256 or value["gradients_pending"] is not False
            or value["migration_attestation_sha256"] is not None and (
                type(value["migration_attestation_sha256"]) is not str
                or re.fullmatch(r"[0-9a-f]{64}", value["migration_attestation_sha256"]) is None)):
        _error("checkpoint_commit_changed")
    _precision(value)
    _counts(value)
    match = _GENERATION.fullmatch(generation)
    if match is None or int(match[1]) != value["updates"]:
        _error("generation_counts_changed")
    _relative(value["payload"], generation, ".pth")
    _relative(value["receipt"], generation, ".receipt.json")


@dataclass(frozen=True)
class DfineInspectionBinding:
    """Trusted application configuration; registering a candidate is no release."""
    model: ModelRegistration
    evaluation_registration: FilePin
    checkpoint_pointer: FilePin
    checkpoint_commit: FilePin
    previous_commit: FilePin | None = None
    product_family: str = SOURCE_FAMILY


def verify_binding(binding: DfineInspectionBinding):
    if (type(binding) is not DfineInspectionBinding or type(binding.model) is not ModelRegistration
            or binding.model.role != "candidate" or binding.product_family != SOURCE_FAMILY):
        _error("unregistered_candidate")
    registration, policy, _, source_binding = evaluation.verify_evaluation_registration(binding.evaluation_registration)
    if ((registration.model_id, registration.model_version) != (binding.model.model_id, binding.model.model_version)
            or registration.worker.sha256 != WORKER_SHA256):
        _error("model_identity_changed")
    pointer, commit = _json(binding.checkpoint_pointer, limit=16384), _json(binding.checkpoint_commit, limit=16384)
    if (type(pointer) is not dict or set(pointer) != {"schema_version", "purpose", "checkpoint_protocol", "selection", "generation_id", "commit"}
            or type(pointer["schema_version"]) is not int or pointer["schema_version"] != 1
            or pointer["purpose"] != "dfine_training_checkpoint_pointer_v1" or pointer["checkpoint_protocol"] != CHECKPOINT_PROTOCOL
            or pointer["selection"] not in ("latest", "epoch-10", "epoch-20", "epoch-40")
            or binding.checkpoint_pointer.path.name != pointer["selection"] + ".checkpoint.json"
            or type(pointer["generation_id"]) is not str or _GENERATION.fullmatch(pointer["generation_id"]) is None):
        _error("checkpoint_pointer_changed")
    generation = pointer["generation_id"]
    _relative(pointer["commit"], generation, ".commit.json", binding.checkpoint_commit)
    _commit(commit, generation, source_binding, source_binding["settings_sha256"])
    if pointer["selection"] != "latest" and commit["cursor"] != {"epoch": int(pointer["selection"][-2:]), "index": 0}:
        _error("named_epoch_changed")
    _relative(commit["payload"], generation, ".pth", registration.checkpoint)
    _relative(commit["receipt"], generation, ".receipt.json", registration.checkpoint_receipt)
    receipt = _json(registration.checkpoint_receipt, limit=16384)
    if (type(receipt) is not dict or set(receipt) != _RECEIPT
            or type(receipt["schema_version"]) is not int or receipt["schema_version"] != 1
            or receipt["purpose"] != "training" or receipt["path"] != generation + ".pth"
            or receipt["sha256"] != registration.checkpoint.sha256 or receipt["bytes"] != commit["payload"]["bytes"]
            or receipt["binding"] != source_binding or receipt["checkpoint_protocol"] != CHECKPOINT_PROTOCOL
            or receipt["generation_id"] != generation or receipt["gradients_pending"] is not False
            or any(receipt[k] != commit[k] for k in ("settings_sha256", "cursor", "updates", "committed_exposures",
                "publication_source_sha256", "migration_attestation_sha256"))):
        _error("checkpoint_receipt_changed")
    _precision(receipt)
    _counts(receipt)
    previous = commit["previous_commit"]
    if previous is None:
        if binding.previous_commit is not None:
            _error("unexpected_previous_commit")
    else:
        if binding.previous_commit is None or type(previous) is not dict:
            _error("previous_commit_missing")
        old = _json(binding.previous_commit, limit=16384)
        prior_generation = old.get("generation_id") if type(old) is dict else None
        if type(prior_generation) is not str or _GENERATION.fullmatch(prior_generation) is None:
            _error("previous_commit_changed")
        _relative(previous, prior_generation, ".commit.json", binding.previous_commit)
        _commit(old, prior_generation, source_binding, source_binding["settings_sha256"])
        if old["updates"] >= commit["updates"]:
            _error("previous_commit_counts_changed")
    return registration, policy, receipt


def project_dfine_record(result, request, policy, *, checkpoint_sha256, sample_id, model: ModelRegistration):
    """Validate a copy, preserving raw FP32 metadata and raw native100 bytes."""
    if type(model) is not ModelRegistration or model.role != "candidate":
        _error("unregistered_candidate")
    _precision(result)
    if result.get("checkpoint_sha256") != checkpoint_sha256:
        _error("result_checkpoint_changed")
    projection = {key: value for key, value in result.items() if key not in PRECISION}
    predictions = evaluation.predictions_from_dfine_result(projection, request, policy, common_top5=False)
    if sample_id not in predictions:
        _error("sample_missing")
    selected = predictions[sample_id]
    findings = [Finding(id="dfine-region-%03d" % (number + 1), box=Box(**box.model_dump()),
        defect_type="other", origin="model", confidence=None) for number, box in enumerate(selected.boxes)]
    return AnalysisOutput(model_id=model.model_id, model_version=model.model_version, findings=findings)


class RetainedRawDfineVerifier:
    """Bridge the fixed DEV verifier's scoring copy to its preserved raw output.

    The existing concrete DEV verifier admits its exact scoring-projection file.
    This bridge independently checks that it differs ONLY by the eight declared
    FP32 fields. It then retains the same verified OS identities/cleanup facts
    while binding that proof to the original raw result. No file is rewritten.
    """
    def __init__(self, registration: FilePin, projections: tuple[FilePin, ...], *,
                 verifier: evaluation.DfineExecutionVerifier):
        if (type(projections) is not tuple or not projections or len(projections) > 175
                or any(type(pin) is not FilePin for pin in projections)
                or len({str(pin.path.parent) for pin in projections}) != len(projections)
                or verifier is None or not callable(getattr(verifier, "verify_execution", None))):
            _error("raw_verifier_configuration_required")
        self.registration = FilePin.model_validate(registration)
        self.projections = {str(pin.path.parent): pin for pin in projections}
        self.verifier = verifier

    def projection_for(self, evidence):
        pin = self.projections.get(str(evidence.owned_root))
        if (pin is None or pin.path.name != "predictions-scoring-projection.json"
                or evidence.result.path.name != "predictions.json"):
            _error("registered_scoring_projection_missing")
        return pin

    def verify_execution(self, evidence, *, expected):
        registration = evaluation.DfineEvaluationRegistration.model_validate(_json(self.registration))
        pins = {name: _spec(getattr(evidence, name)) for name in
            ("request", "result", "guard_receipt", "post_exit_audit", "runtime_receipt")}
        actual_expected = evaluation.DfineExecutionExpectation(self.registration.sha256, digest(pins),
            evidence.request.sha256, evidence.result.sha256, registration.checkpoint.sha256, registration.worker.sha256,
            registration.runtime_registration.sha256, registration.resource_policy.sha256)
        if type(expected) is not evaluation.DfineExecutionExpectation or expected != actual_expected:
            _error("raw_verifier_expectation_changed")
        raw = _json(evidence.result, limit=256 * 1024**2)
        _precision(raw)
        projection_pin = self.projection_for(evidence)
        projection = _json(projection_pin, limit=256 * 1024**2)
        if digest(projection) != digest({key: value for key, value in raw.items() if key not in PRECISION}):
            _error("scoring_projection_changed_raw_output")
        projected_evidence = replace(evidence, result=projection_pin)
        proof = evaluation._verify_execution(projected_evidence, self.verifier, self.registration, registration)
        evaluation._verify_pin(evidence.result)
        evaluation._verify_pin(projection_pin)
        return replace(proof, expectation_sha256=expected.fingerprint,
            verifier_id="retained_raw_strip8_bridge_v1:" + proof.verifier_id)


def _image(inspection, path):
    path = plain(path)
    if (not Path(path).is_absolute() or not path.is_file() or not 0 < path.stat().st_size <= 64 * 1024**2
            or inspection.image_width > 8192 or inspection.image_height > 8192
            or inspection.image_width * inspection.image_height > 20_000_000):
        _error("image_invalid")
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    with Image.open(io.BytesIO(raw)) as image:
        if (getattr(image, "n_frames", 1) != 1 or image.mode != "RGB"
                or image.getexif().get(274) not in (None, 1)
                or image.size != (inspection.image_width, inspection.image_height)):
            _error("original_image_contract_changed")
        image.load()
        pixels = hashlib.sha256(("RGB:%dx%d:" % image.size).encode("ascii") + image.tobytes()).hexdigest()
    if file_hash(path) != sha:
        _error("image_changed")
    return {"image_sha256": sha, "decoded_pixel_sha256": pixels,
        "width": inspection.image_width, "height": inspection.image_height}


@dataclass(frozen=True)
class VerifiedDfineRecord:
    evidence: evaluation.DfineBatchEvidence
    execution: evaluation.VerifiedDfineExecution
    request: dict
    raw_result: dict
    sample_id: str
    scoring_projection: FilePin | None = None


class TrustedLiveDfineExecutor(Protocol):
    """Future injection seam, intentionally NOT admitted by the lookup adapter.

    Implementations must have an operator-input guardian/registration instead of
    reusing the fixed DEV_INPUTS_ONLY guard. They must return immutable evidence
    bound to the exact image, model, native policy and independent typed cleanup.
    A callback returning detections, a local process exit or worker self-report
    cannot satisfy this contract. No live implementation is registered here.
    """
    def execute_inspection(self, inspection: Inspection, image: FilePin,
                           binding: DfineInspectionBinding) -> evaluation.DfineBatchEvidence: ...


class RetainedDfineExecutor:
    """Look up exact encoded images in independently verified retained records."""
    def __init__(self, batches: tuple[evaluation.DfineBatchEvidence, ...], *, verifier: evaluation.DfineExecutionVerifier):
        if (type(batches) is not tuple or not batches or len(batches) > 175
                or any(type(batch) is not evaluation.DfineBatchEvidence for batch in batches)
                or verifier is None or not callable(getattr(verifier, "verify_execution", None))):
            _error("trusted_executor_required")
        self.batches, self.verifier = batches, verifier

    def lookup(self, image, *, binding, registration):
        matches = []
        for evidence in self.batches:
            requested = _json(evidence.request)
            validate_inference_request(requested)  # No labels are permitted.
            for sample in requested["samples"]:
                if {key: sample[key] for key in image} == image:
                    matches.append((evidence, requested, sample["sample_id"]))
        if len(matches) != 1:
            _error("retained_image_missing_or_ambiguous")
        evidence, request, identity = matches[0]
        proof = evaluation._verify_execution(evidence, self.verifier, binding.evaluation_registration, registration)
        raw = _json(evidence.result, limit=256 * 1024**2)
        projection = self.verifier.projection_for(evidence) if type(self.verifier) is RetainedRawDfineVerifier else None
        return VerifiedDfineRecord(evidence, proof, request, raw, identity, projection)


class DfineProjectionJournal:
    """Exclusive local evidence files. This is NOT an operator Store commit."""
    def __init__(self, root: Path):
        self.root = plain(root)
        if not Path(root).is_absolute():
            _error("journal_absolute_root_required")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.root.is_dir():
            _error("journal_root_invalid")

    def publish(self, value):
        raw = canonical(value).encode("utf-8")
        path = plain(self.root / (str(uuid4()) + ".json"))
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        sha = hashlib.sha256(raw).hexdigest()
        if file_hash(path) != sha:
            _error("journal_write_changed")
        return FilePin(path=path, sha256=sha)


@dataclass(frozen=True)
class DfineRecordProjection:
    output: AnalysisOutput
    projection_receipt: FilePin


def render_verified_record_report(inspection: Inspection, image_bytes: bytes, projection_receipt: FilePin,
                                  language: str):
    """Render one exact saved revision with mandatory record-lookup wording.

    This checks that the existing Store result matches a projection; it does not
    upgrade that projection journal into an independently certified Store commit.
    Later operator edits need their own explicit provenance/review workflow.
    """
    from ..reports import render_report
    if language not in SCOPE_NOTES:
        _error("report_language_unsupported")
    value = _json(projection_receipt, limit=256 * 1024)
    if (type(value) is not dict or value.get("schema_version") != 1
            or value.get("state") != "projected_not_committed" or value.get("mode") != RECORD_MODE
            or value.get("fresh_inference") is not False or value.get("operational_release_qualified") is not False
            or value.get("factory_qualified") is not False or value.get("source_product_family") != SOURCE_FAMILY
            or value.get("confidence") is not None or value.get("calibration") is not None
            or value.get("inspection_id") != inspection.id or type(value.get("expected_revision")) is not int
            or inspection.revision != value["expected_revision"] + 1 or inspection.status != "analyzed"
            or inspection.review_decision != "pending" or inspection.product_family != SOURCE_FAMILY
            or type(image_bytes) is not bytes or not image_bytes
            or value.get("image", {}).get("image_sha256") != hashlib.sha256(image_bytes).hexdigest()
            or (value["image"].get("width"), value["image"].get("height")) != (inspection.image_width, inspection.image_height)):
        _error("report_projection_or_revision_changed")
    output = AnalysisOutput(model_id=inspection.model_id, model_version=inspection.model_version, findings=inspection.findings)
    if (digest(output.model_dump(mode="json")) != value.get("analysis_sha256")
            or (value.get("model", {}).get("model_id"), value.get("model", {}).get("model_version"))
                != (output.model_id, output.model_version)
            or any(finding.confidence is not None or finding.origin != "model" for finding in inspection.findings)):
        _error("report_analysis_changed")
    note = SCOPE_NOTES[language] + (" · " + NO_REGIONS[language] if not output.findings else "")
    return render_report(inspection, image_bytes, language,
        family_labels={SOURCE_FAMILY: FAMILY_LABELS[language]}, validation_note=note)


class DfineRecordLookupAdapter:
    """Explicit record lookup integration for AnalysisOutput, Store and reports.

    This type cannot be passed as the existing RT-DETR OperationalRelease.
    A successful projection alone never grants fresh/operator/release readiness.
    """
    def __init__(self, binding: DfineInspectionBinding, *, executor: RetainedDfineExecutor,
                 journal: DfineProjectionJournal):
        if (type(binding) is not DfineInspectionBinding or type(executor) is not RetainedDfineExecutor
                or type(journal) is not DfineProjectionJournal):
            _error("explicit_record_configuration_required")
        self.binding, self.executor, self.journal = binding, executor, journal

    def readiness(self):
        return {"mode": RECORD_MODE, "fresh_inference_enabled": False,
            "operator_inference_ready": False, "operational_release_ready": False,
            "reason": "operator_scope_guardian_and_typed_release_not_registered"}

    def analyze_record(self, inspection: Inspection, image_path: Path) -> DfineRecordProjection:
        if type(inspection) is not Inspection or inspection.product_family != self.binding.product_family:
            _error("product_scope_unregistered")
        registration, policy, receipt = verify_binding(self.binding)
        image = _image(inspection, image_path)
        record = self.executor.lookup(image, binding=self.binding, registration=registration)
        output = project_dfine_record(record.raw_result, record.request, policy,
            checkpoint_sha256=registration.checkpoint.sha256, sample_id=record.sample_id, model=self.binding.model)
        # Bind all relevant bytes again before retaining a successful projection.
        if _image(inspection, image_path) != image:
            _error("image_changed")
        verify_binding(self.binding)
        for name in ("request", "result", "guard_receipt", "post_exit_audit", "runtime_receipt"):
            evaluation._verify_pin(getattr(record.evidence, name))
        if record.scoring_projection is not None:
            evaluation._verify_pin(record.scoring_projection)
        evidence = {name: _spec(getattr(record.evidence, name)) for name in
            ("request", "result", "guard_receipt", "post_exit_audit", "runtime_receipt")}
        value = {"schema_version": 1, "state": "projected_not_committed", "mode": RECORD_MODE,
            "inspection_id": inspection.id, "expected_revision": inspection.revision, "image": image,
            "model": asdict(self.binding.model), "evaluation_registration": _spec(self.binding.evaluation_registration),
            "checkpoint": _spec(registration.checkpoint), "checkpoint_receipt": _spec(registration.checkpoint_receipt),
            "checkpoint_pointer": _spec(self.binding.checkpoint_pointer), "checkpoint_commit": _spec(self.binding.checkpoint_commit),
            "previous_commit": _spec(self.binding.previous_commit) if self.binding.previous_commit else None,
            "runtime_registration": _spec(registration.runtime_registration), "resource_policy": _spec(registration.resource_policy),
            "inference_policy": _spec(registration.inference_policy), "generation_id": receipt["generation_id"],
            "source_product_family": SOURCE_FAMILY, "source_class": 0, "source_label": "surface_defect",
            "region_role": "suspected_review_region_not_confirmed_defect", "selection_view": "native_global100",
            "fresh_inference": False, "operational_release_qualified": False, "factory_qualified": False,
            "confidence": None, "calibration": None, "evidence": evidence,
            "verification_scoring_projection": _spec(record.scoring_projection) if record.scoring_projection else None,
            "execution_verification": asdict(record.execution), "selected_sample_id": record.sample_id,
            "analysis_sha256": digest(output.model_dump(mode="json")),
            "empty_result_interpretation": "suspected_regions_not_detected_review_pending" if not output.findings else None}
        pin = self.journal.publish(value)
        return DfineRecordProjection(output, pin)

    def analyze(self, inspection: Inspection, image_path: Path) -> AnalysisOutput:
        return self.analyze_record(inspection, image_path).output
