"""Trusted-executor seam for one PatchCore bank and the unchanged DEV contract.

No default executor or actual runtime registration. The caller must inject an
independent verifier of the concrete private Job/OS receipts. Raw distances are
never passed through detection-probability DTOs or min/max normalization.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID

from .dfine_training import digest
from .evaluation import FilePin
from .patchcore import (CLEAN_SHA256, DATASET_SHA256, PatchcoreRecipe, PinnedDevLabels, RawThresholdPolicy,
    WEIGHT_SHA256, membership, load_cohort, read_pin, predictions_from_result, score_complete_dev)


@dataclass(frozen=True)
class PatchcoreRegistration:
    dataset: FilePin
    clean: FilePin
    bank_manifest: FilePin
    worker: FilePin
    runtime: FilePin
    resource_policy: FilePin
    recipe: FilePin
    backbone: FilePin

    @property
    def fingerprint(self):
        return digest({key: value.model_dump(mode="json") for key, value in vars(self).items()})


@dataclass(frozen=True)
class PatchcoreBatchEvidence:
    request: FilePin
    result: FilePin
    receipt: FilePin
    post_exit_audit: FilePin


@dataclass(frozen=True)
class PatchcoreExecutionExpectation:
    registration_sha256: str
    request_sha256: str
    result_sha256: str
    bank_manifest_sha256: str

    @property
    def fingerprint(self): return digest(asdict(self))


@dataclass(frozen=True)
class VerifiedPatchcoreExecution:
    expectation_sha256: str
    verifier_id: str
    job_id: str
    own_pid: int
    own_start_ticks: int
    owned_root: str
    worker_exit_code: int
    remaining_processes: int
    remaining_gpu_processes: int
    private_process_group_verified: bool
    source_pins_unchanged: bool
    inputs_unchanged: bool
    runtime_verified: bool
    payload_cleanup_verified: bool


class PatchcoreExecutionVerifier(Protocol):
    def verify_execution(self, evidence: PatchcoreBatchEvidence, *, expected: PatchcoreExecutionExpectation) -> VerifiedPatchcoreExecution:
        """Authenticate actual executor receipts, immutable payload and cleanup.

        Must independently bind reviewed worker/runtime/resource policy, bank,
        bytes/request/result, own PID/start/private process group and real GPU
        ownership/absence. Worker JSON booleans cannot establish this proof.
        """


def _execution(proof, expected):
    if (type(proof) is not VerifiedPatchcoreExecution or proof.expectation_sha256 != expected.fingerprint
            or not proof.verifier_id or str(UUID(proof.job_id)) != proof.job_id
            or any(type(getattr(proof, key)) is not int or getattr(proof, key) <= 0 for key in ("own_pid", "own_start_ticks"))
            or not Path(proof.owned_root).is_absolute()
            or any(type(getattr(proof, key)) is not int or getattr(proof, key) != 0
                   for key in ("worker_exit_code", "remaining_processes", "remaining_gpu_processes"))
            or any(getattr(proof, key) is not True for key in ("private_process_group_verified", "source_pins_unchanged",
                "inputs_unchanged", "runtime_verified", "payload_cleanup_verified"))):
        raise ValueError("patchcore_actual_owned_execution_cleanup_required")


def evaluate_verified_batches(registration, batches, policy: RawThresholdPolicy, *, verifier: PatchcoreExecutionVerifier):
    """Only complete175+actual executor proofs yield the two exposed DEV views."""
    if type(registration) is not PatchcoreRegistration or verifier is None:
        raise ValueError("patchcore_explicit_registration_and_verifier_required")
    if registration.dataset.sha256 != DATASET_SHA256 or registration.clean.sha256 != CLEAN_SHA256 or registration.backbone.sha256 != WEIGHT_SHA256:
        raise ValueError("patchcore_fixed_input_or_backbone_changed")
    dataset = PinnedDevLabels(registration.dataset)
    manifest, records = load_cohort(registration.dataset); members = membership(manifest, records)
    recipe = PatchcoreRecipe()
    if digest(read_pin(registration.recipe)) != recipe.fingerprint: raise ValueError("patchcore_recipe_pin_changed")
    # Runtime/policy are authenticated by the independent concrete verifier;
    # hash these bounded metadata bytes here before calling that verifier.
    read_pin(registration.runtime); read_pin(registration.resource_policy)
    bank = read_pin(registration.bank_manifest)
    if (bank.get("recipe_sha256") != recipe.fingerprint or bank.get("weight_sha256") != WEIGHT_SHA256
            or bank.get("normal_membership_sha256") != members["normal_membership_sha256"] or bank.get("members") != members["fit"]
            or bank.get("feature_rows") != 798400 or bank.get("bank_rows") != 7984 or bank.get("dimension") != 1024
            or bank.get("score_normalization") != "none" or bank.get("confidence", "missing") is not None
            or any(type(bank.get(key)) is not int for key in ("feature_rows", "bank_rows", "dimension"))):
        raise ValueError("patchcore_all499_new_bank_provenance_required")
    expected_rows = {row["sample_id"]: row for row in members["dev"]}
    native, common, jobs = {}, {}, []
    for evidence in batches:
        if type(evidence) is not PatchcoreBatchEvidence: raise ValueError("patchcore_typed_batch_evidence_required")
        request, result = read_pin(evidence.request), read_pin(evidence.result, limit=32*1024**2)
        read_pin(evidence.receipt); read_pin(evidence.post_exit_audit)
        expected = PatchcoreExecutionExpectation(registration.fingerprint, evidence.request.sha256, evidence.result.sha256,
                                                  registration.bank_manifest.sha256)
        proof = verifier.verify_execution(evidence, expected=expected); _execution(proof, expected)
        if proof.job_id in jobs: raise ValueError("patchcore_duplicate_actual_job")
        jobs.append(proof.job_id)
        for row in request["samples"]:
            original = expected_rows.get(row["sample_id"])
            if original is None or {key: row[key] for key in original} != original or row["sample_id"] in native:
                raise ValueError("patchcore_dev_membership_or_once_only_changed")
        native.update(predictions_from_result(result, request, policy, bank_sha256=bank["bank_sha256"]))
        common.update(predictions_from_result(result, request, policy, bank_sha256=bank["bank_sha256"], common_top5=True))
    # The existing scorer enforces complete/no-engine-error full denominators.
    result = {"native100": score_complete_dev(dataset, native, registration.clean),
              "common_top5": score_complete_dev(dataset, common, registration.clean),
              "registration_sha256": registration.fingerprint, "verified_job_ids": jobs,
              "execution_receipts_verified": True, "confidence": None,
              "development_targets": {"recall": .95, "false_positive_rate": .02},
              "factory_qualified": False, "threshold_source": policy.source}
    return result
