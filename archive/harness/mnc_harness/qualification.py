"""Trusted development targets and release-readiness diagnostics.

These functions are server-side utilities, not request/model-output entry
points. Pins and data registrations must come from the trusted controller.
No model, process, network or application registration is started here.
"""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from typing import Literal

from pydantic import Field, StrictBool, model_validator

from .evaluation import FilePin, FrozenContract, Sha256
from .model_port import CalibrationProof, CalibrationRegistry


class ModelBinding(FrozenContract):
    model_id: str = Field(min_length=1, max_length=120)
    model_version: str = Field(min_length=1, max_length=120)
    model_sha256: Sha256
    runtime_sha256: Sha256
    inference_policy_sha256: Sha256
    provenance_sha256: Sha256

    @model_validator(mode="after")
    def nonblank_identity(self):
        if not self.model_id.strip() or not self.model_version.strip():
            raise ValueError("Nonblank single-model identity required")
        return self


class ExpectedCohort(FrozenContract):
    samples: int = Field(gt=0, strict=True)
    positive: int = Field(ge=0, strict=True)
    negative: int = Field(ge=0, strict=True)
    ground_truth_instances: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def totals(self):
        if self.positive + self.negative != self.samples:
            raise ValueError("Pinned cohort denominators disagree")
        return self


def _sha(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _verify_pin(pin: FilePin):
    pin = FilePin.model_validate(pin)
    path = pin.path
    if not path.is_absolute() or not path.is_file() or path.is_symlink():
        raise ValueError("A trusted absolute regular artifact pin is required")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != pin.sha256:
            raise ValueError("Qualification artifact changed")
    return path


def _read_json(pin: FilePin):
    path = _verify_pin(pin)
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Qualification metadata exceeds its bounded size")
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def _integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError("Strict nonnegative integer count required")
    return value


def _rate(value, *, nullable=False):
    if value is None and nullable:
        return None
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Finite numeric rate in [0,1] required")
    return value


def _ratio(n, d):
    return n / d if d else None


def check_development_targets(evaluation: dict, expected: ExpectedCohort):
    """Validate counts/rates and assess only the user's 95% recall / 2% FPR.

    The caller must already have established trusted report provenance. This
    pure arithmetic helper cannot make arbitrary input into trusted evidence.
    """
    expected = ExpectedCohort.model_validate(expected)
    if type(evaluation) is not dict or type(evaluation.get("complete")) is not bool:
        raise ValueError("Strict complete flag required")
    counts = evaluation.get("counts")
    if type(counts) is not dict:
        raise ValueError("Complete cohort counts required")
    allowed_counts = {"expected_samples", "completed_samples", "positive_images", "negative_images", "ground_truth_instances",
                      "tp", "fn", "fp", "tn", "matched_instances", "predicted_boxes", "candidate_groups", "physical_groups"}
    if set(counts) - allowed_counts:
        raise ValueError("Unknown evaluation count field")
    for value in counts.values():
        _integer(value)
    actual_expected = {"expected_samples": expected.samples, "positive_images": expected.positive,
                       "negative_images": expected.negative, "ground_truth_instances": expected.ground_truth_instances}
    for key, value in actual_expected.items():
        if _integer(counts.get(key)) != value:
            raise ValueError("Reported denominator differs from the pinned cohort")
    completed = _integer(counts.get("completed_samples"))
    missing, errors = evaluation.get("missing_sample_ids"), evaluation.get("engine_errors")
    if type(missing) is not list or not all(type(v) is str and v for v in missing) or len(set(missing)) != len(missing) or type(errors) is not dict or not all(type(k) is str and k and type(v) is str and v for k, v in errors.items()):
        raise ValueError("Exact missing/error membership required")
    if set(missing) & set(errors) or completed + len(missing) + len(errors) != expected.samples:
        raise ValueError("Successful, missing and failed counts must cover the entire cohort")
    complete = not missing and not errors and completed == expected.samples
    if evaluation["complete"] != complete:
        raise ValueError("Completion flag contradicts failures or denominators")
    if not complete:
        if evaluation.get("metrics") is not None:
            raise ValueError("Incomplete evaluation must not publish performance metrics")
        return {"complete": False, "development_targets_met": None, "targets": {"minimum_image_recall": .95, "maximum_normal_image_fpr": .02},
                "image_recall": None, "normal_image_fpr": None, "release_qualified": False,
                "confidence": None, "pending_reasons": ["evaluation_incomplete"]}
    for key in ("tp", "fn", "fp", "tn", "matched_instances", "predicted_boxes"):
        _integer(counts.get(key))
    if counts["tp"] + counts["fn"] != expected.positive or counts["fp"] + counts["tn"] != expected.negative:
        raise ValueError("Confusion counts disagree with the full cohort")
    if counts["matched_instances"] > min(expected.ground_truth_instances, counts["predicted_boxes"]):
        raise ValueError("One-to-one location matches exceed GT or predictions")
    recall, fpr = _ratio(counts["tp"], expected.positive), _ratio(counts["fp"], expected.negative)
    derived = {"image_recall": recall, "normal_image_fpr": fpr,
               "image_precision": _ratio(counts["tp"], counts["tp"] + counts["fp"]),
               "image_f1": _ratio(2 * counts["tp"], 2 * counts["tp"] + counts["fp"] + counts["fn"]),
               "balanced_accuracy": (recall + 1 - fpr) / 2 if recall is not None and fpr is not None else None,
               "location_recall": _ratio(counts["matched_instances"], expected.ground_truth_instances),
               "box_precision": _ratio(counts["matched_instances"], counts["predicted_boxes"])}
    metrics = evaluation.get("metrics")
    if type(metrics) is not dict or set(metrics) != set(derived) | {"image_location_hit_recall", "per_source_class_location_recall"}:
        raise ValueError("Completed metrics required")
    for key, value in derived.items():
        reported = _rate(metrics.get(key), nullable=True)
        if (reported is None) != (value is None) or value is not None and not math.isclose(reported, value, rel_tol=0, abs_tol=1e-12):
            raise ValueError("Reported metric contradicts its counts")
    # These location metrics are descriptive; no new location acceptance gate.
    hit = _rate(metrics.get("image_location_hit_recall"), nullable=True)
    if hit is not None:
        hits = hit * expected.positive
        if not math.isclose(hits, round(hits), rel_tol=0, abs_tol=1e-9) or round(hits) > min(expected.positive, counts["matched_instances"]):
            raise ValueError("Image location hits contradict their denominators")
    classes = metrics.get("per_source_class_location_recall")
    if type(classes) is not list or not all(type(row) is dict for row in classes) or len({row.get("source_class") for row in classes}) != len(classes):
        raise ValueError("Unique source-class location counts required")
    for row in classes:
        if type(row) is not dict:
            raise ValueError("Source-class location record required")
        _integer(row.get("source_class")); _integer(row.get("matched")); _integer(row.get("total"))
        value = _rate(row.get("recall"), nullable=True)
        if row["matched"] > row["total"] or value != _ratio(row["matched"], row["total"]):
            raise ValueError("Source-class metric contradicts its counts")
    if sum(row["total"] for row in classes) != expected.ground_truth_instances or sum(row["matched"] for row in classes) != counts["matched_instances"]:
        raise ValueError("Source-class counts must preserve all native GT and matches")
    met = counts["tp"] * 100 >= 95 * expected.positive and counts["fp"] * 100 <= 2 * expected.negative if expected.positive and expected.negative else None
    return {"complete": True, "development_targets_met": met, "targets": {"minimum_image_recall": .95, "maximum_normal_image_fpr": .02},
            "image_recall": recall, "normal_image_fpr": fpr, "release_qualified": False, "confidence": None,
            "pending_reasons": ["exposed_development_is_not_release_evidence"] + ([] if met else ["development_targets_not_met" if met is False else "both_image_classes_required"])}


def assess_comparison_development(result_pin: FilePin, candidate_pin: FilePin, dataset, *, view="native_policy"):
    """Re-score retained owned batches and compare with a pinned controller report.

    This bridge handles the existing comparison schema without modifying its
    frozen implementation. Ground truth remains in this trusted parent.
    """
    from .comparison import (evaluate_common_clean_subset, evaluate_development_predictions,
                             predictions_from_result, verify_candidate)
    candidate = _read_json(candidate_pin)
    verified = verify_candidate(candidate)
    _verify_pin(FilePin(path=dataset.manifest_path, sha256=dataset.manifest_sha256))
    document = _read_json(result_pin)
    if type(document) is not dict or document.get("candidate_id") != candidate["candidate_id"] or document.get("candidate_sha256") != _sha(candidate):
        raise ValueError("Comparison report/model/policy binding differs")
    views = {"native_policy": ("native_policy",), "common_top5": ("common_top5",),
             "clean_native_policy": ("common_clean_dev", "native_policy"), "clean_common_top5": ("common_clean_dev", "common_top5")}
    if view not in views:
        raise ValueError("Only explicitly registered development views are allowed")
    descriptors = {row.sample_id: row for row in dataset.model_inputs("DEV")}
    predictions = {}
    receipts = document.get("receipts")
    if type(receipts) is not list or not receipts:
        raise ValueError("Owned immutable batch receipts are required")
    for entry in receipts:
        if type(entry) is not dict or set(entry) != {"artifact", "sha256", "receipt"}:
            raise ValueError("Exact batch artifact reference required")
        owned_root = result_pin.path.resolve(strict=True).parent
        artifact_path, receipt_path = Path(entry["artifact"]), Path(entry["receipt"])
        if (not artifact_path.is_absolute() or not receipt_path.is_absolute() or receipt_path.name != "receipt.json"
                or not artifact_path.resolve().is_relative_to(owned_root) or not receipt_path.resolve().is_relative_to(owned_root)
                or receipt_path.is_symlink() or not receipt_path.is_file() or receipt_path.stat().st_size > 64 * 1024):
            raise ValueError("Batch evidence must remain inside its registered owned run")
        artifact = _read_json(FilePin(path=artifact_path, sha256=entry["sha256"]))
        if type(artifact) is not dict:
            raise ValueError("Retained batch document required")
        receipt = artifact.get("receipt")
        current_receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if _sha(receipt) != _sha(current_receipt) or _sha(artifact.get("candidate")) != _sha(candidate) or type(receipt) is not dict:
            raise ValueError("Retained receipt or candidate differs from its source")
        receipt_path = Path(entry["receipt"]).resolve(strict=True)
        if (receipt.get("state") != "succeeded" or receipt.get("cleanup_verified") is not True
                or receipt.get("payload_cleanup_verified") is not True or type(receipt.get("remaining_processes")) is not int or receipt["remaining_processes"] != 0
                or receipt.get("worker_module") != "mnc_harness.adapters.comparison_worker" or receipt.get("process_group") != "private_windows_job"
                or type(receipt.get("max_cpu_threads")) is not int or receipt["max_cpu_threads"] != 4
                or receipt.get("manifest_sha256") != _sha(candidate) or receipt.get("request_sha256") != artifact.get("request_sha256")
                or receipt_path.name != "receipt.json" or receipt.get("run_id") != receipt_path.parent.name
                or Path(receipt.get("cwd", "")).resolve() != receipt_path.parent):
            raise ValueError("Owned successful batch cleanup/provenance is incomplete")
        result = artifact.get("result")
        if type(result) is not dict or receipt.get("output_sha256") != hashlib.sha256(json.dumps(result, ensure_ascii=False, allow_nan=False).encode()).hexdigest():
            raise ValueError("Retained model output differs from its owned execution receipt")
        requested = []
        for row in result.get("samples", []):
            identity = row.get("sample_id")
            if identity not in descriptors or identity in predictions:
                raise ValueError("Unknown or repeated registered DEV sample")
            descriptor = descriptors[identity]
            requested.append({"sample_id": identity, "image_sha256": descriptor.image_sha256,
                              "image_width": descriptor.width, "image_height": descriptor.height})
        batch_predictions = predictions_from_result(result, candidate, {"samples": requested}, common_cap=5 if "top5" in view else None)
        predictions.update(batch_predictions)
    if set(predictions) != set(descriptors):
        raise ValueError("Full registered DEV membership must complete before any target decision")
    recomputed = evaluate_development_predictions(dataset, predictions)
    if view.startswith("clean_"):
        recomputed = evaluate_common_clean_subset(dataset, predictions, candidate["provenance"]["common_clean_cohort"])
    declared = document
    for key in views[view]:
        declared = declared[key]
    if _sha(declared) != _sha(recomputed):
        raise ValueError("Pinned summary differs from trusted full-GT re-scoring")
    counts = recomputed["counts"]
    expected = ExpectedCohort(samples=counts["expected_samples"], positive=counts["positive_images"], negative=counts["negative_images"], ground_truth_instances=counts["ground_truth_instances"])
    baseline = verified.get("baseline")
    checkpoint = baseline["artifacts"]["checkpoint"] if baseline else candidate["artifacts"]["checkpoint"]
    binding = ModelBinding(model_id=baseline["model_id"] if baseline else candidate["candidate_id"],
                           model_version=baseline["model_version"] if baseline else checkpoint["sha256"][:12],
                           model_sha256=checkpoint["sha256"], runtime_sha256=_sha(candidate["runtime"]),
                           inference_policy_sha256=_sha(candidate["policy"]), provenance_sha256=_sha(candidate["provenance"]))
    result = check_development_targets(recomputed, expected)
    result.update(binding=binding.model_dump(), dataset_manifest_sha256=dataset.manifest_sha256,
                  candidate_sha256=_sha(candidate), source_report_sha256=result_pin.sha256, view=view,
                  counts=counts, location_metrics={key: value for key, value in (recomputed["metrics"] or {}).items() if "location" in key or key == "box_precision"},
                  coverage=[dataset.manifest.product_family], physical_identity_verified=dataset.manifest.physical_identity_verified,
                  role="exposed_development", factory_qualified=False,
                  training_overlap=candidate["provenance"]["training_overlap"])
    return result


class JsonPart(FrozenContract):
    file: FilePin
    selector: tuple[str, ...] = ()

    def value(self):
        value = _read_json(self.file)
        for key in self.selector:
            if type(value) is not dict or key not in value:
                raise ValueError("Pinned JSON component selector differs")
            value = value[key]
        return value


class ReleaseModel(FrozenContract):
    binding: ModelBinding
    checkpoint: FilePin
    runtime: JsonPart
    inference_policy: JsonPart
    provenance: JsonPart

    def verify(self):
        _verify_pin(self.checkpoint)
        if self.checkpoint.sha256 != self.binding.model_sha256:
            raise ValueError("Single release checkpoint differs from the bound model")
        for name, digest in (("runtime", self.binding.runtime_sha256), ("inference_policy", self.binding.inference_policy_sha256), ("provenance", self.binding.provenance_sha256)):
            value = getattr(self, name).value()
            if type(value) is not dict or not value:
                raise ValueError("Nonempty runtime/policy/provenance metadata required")
            if _sha(value) != digest:
                raise ValueError("Release runtime/policy/provenance differs from its bound model")


class DataMember(FrozenContract):
    image_sha256: Sha256
    decoded_pixel_sha256: Sha256


class RoleEvidence(FrozenContract):
    schema_version: int = Field(default=1, ge=1, le=1, strict=True)
    role: Literal["calibration_validation", "final_test"]
    original_role: Literal["TRAIN", "DEV", "calibration_validation", "final_test"]
    binding: ModelBinding
    product_families: tuple[str, ...] = Field(min_length=1)
    members: tuple[DataMember, ...] = Field(min_length=1)
    expected: ExpectedCohort
    complete: StrictBool
    used_for_tuning: StrictBool
    physical_identity_verified: StrictBool
    report: FilePin

    @model_validator(mode="after")
    def unique_members(self):
        if len(self.members) != self.expected.samples or len({row.image_sha256 for row in self.members}) != len(self.members) or len({row.decoded_pixel_sha256 for row in self.members}) != len(self.members) or len(set(self.product_families)) != len(self.product_families):
            raise ValueError("Exact once-only data membership and scope required")
        return self

    def fingerprint(self):
        return _sha(sorted((row.image_sha256, row.decoded_pixel_sha256) for row in self.members))


class ExposureRecord(DataMember):
    prior_uses: tuple[Literal["training", "model_selection", "threshold_selection", "calibration_fit", "calibration_validation", "test_evaluated", "test_used_for_tuning"], ...] = ()


class ExposureAudit(FrozenContract):
    schema_version: int = Field(default=1, ge=1, le=1, strict=True)
    verified: StrictBool
    records: tuple[ExposureRecord, ...] = Field(min_length=1)


def release_diagnostics(model: ReleaseModel | None, coverage: tuple[str, ...], *, calibration_evidence: FilePin | None = None,
                        final_evaluation_evidence: FilePin | None = None, exposure_audit: FilePin | None = None,
                        calibration_proof: CalibrationProof | None = None):
    """Return internal pending reasons; this never creates production registration.

    Existing CalibrationRegistry is retained. A proof's format/integrity alone
    cannot establish disjoint data roles, so the stronger lineage audit is kept
    alongside it. Missing confidence always remains None.
    """
    pending = []
    if model is None:
        pending.append("single_pinned_model_missing")
    elif not isinstance(model, ReleaseModel):
        raise ValueError("Exactly one pinned release model is required")
    else:
        model.verify()
    if type(coverage) is not tuple or not coverage or len(set(coverage)) != len(coverage) or any(type(v) is not str or not v.strip() or len(v) > 120 or v.casefold() in {"*", "all", "any", "all_products", "unspecified"} for v in coverage):
        raise ValueError("Explicit finite product-family coverage required")
    audit = ExposureAudit.model_validate(_read_json(exposure_audit)) if exposure_audit else None
    if audit is None or not audit.verified:
        pending.append("byte_and_pixel_exposure_audit_missing_or_unverified")
    roles = {}
    for expected_role, evidence_pin in (("calibration_validation", calibration_evidence), ("final_test", final_evaluation_evidence)):
        if evidence_pin is None:
            pending.append(expected_role + "_evidence_missing")
            continue
        evidence = RoleEvidence.model_validate(_read_json(evidence_pin))
        roles[expected_role] = evidence
        if evidence.role != expected_role or evidence.original_role != expected_role:
            pending.append(expected_role + "_original_role_repurposed")
        if model is None or evidence.binding != model.binding:
            pending.append(expected_role + "_model_runtime_policy_binding_mismatch")
        if not set(coverage) <= set(evidence.product_families):
            pending.append(expected_role + "_coverage_incomplete")
        if not evidence.complete:
            pending.append(expected_role + "_incomplete")
        if evidence.used_for_tuning:
            pending.append(expected_role + "_used_for_tuning")
        if not evidence.physical_identity_verified:
            pending.append(expected_role + "_physical_identity_unverified")
        report = _read_json(evidence.report)
        if report.get("split_role") != expected_role or report.get("split_fingerprint") != evidence.fingerprint() or type(report.get("sample_count")) is not int or report["sample_count"] != evidence.expected.samples:
            pending.append(expected_role + "_report_membership_mismatch")
        if report.get("model_binding") != evidence.binding.model_dump():
            pending.append(expected_role + "_report_binding_mismatch")
        if expected_role == "final_test":
            target = check_development_targets(report.get("evaluation"), evidence.expected)
            if target["development_targets_met"] is not True:
                pending.append("final_test_targets_not_met_or_incomplete")
        if audit is not None:
            for member in evidence.members:
                records = [row for row in audit.records if row.image_sha256 == member.image_sha256 or row.decoded_pixel_sha256 == member.decoded_pixel_sha256]
                if not records:
                    pending.append(expected_role + "_member_exposure_unknown")
                elif any(row.prior_uses for row in records):
                    pending.append(expected_role + "_previous_byte_or_pixel_exposure")
    if len(roles) == 2:
        cal, final = roles["calibration_validation"], roles["final_test"]
        if {row.image_sha256 for row in cal.members} & {row.image_sha256 for row in final.members} or {row.decoded_pixel_sha256 for row in cal.members} & {row.decoded_pixel_sha256 for row in final.members}:
            pending.append("calibration_and_final_share_bytes_or_pixels")
    cal = roles.get("calibration_validation")
    if calibration_proof is None:
        pending.append("registered_calibration_proof_missing")
    else:
        CalibrationRegistry((calibration_proof,))
        if (model is None or calibration_proof.model_id != model.binding.model_id or calibration_proof.model_version != model.binding.model_version
                or cal is None or calibration_proof.report_sha256 != cal.report.sha256
                or calibration_proof.report_path.resolve() != cal.report.path.resolve()
                or set(calibration_proof.product_families) != set(cal.product_families)):
            pending.append("registered_calibration_proof_binding_mismatch")
    ready = not pending
    # ModelRegistration currently accepts only role='candidate'. This module
    # deliberately cannot bypass that application boundary or claim factory QA.
    pending.append("production_model_registration_unavailable")
    return {"release_contract_ready": ready, "release_qualified": False, "factory_qualified": False,
            "confidence": None, "coverage": list(coverage), "model_binding": model.binding.model_dump() if model else None,
            "pending_reasons": sorted(set(pending)), "audience": "internal_development_only"}
