"""Separate attestation for a reviewed TRAIN metadata-reader infrastructure fault.

No SSH, filesystem writes, process control, model imports or resume authority.
The caller supplies pinned reviewed namespaces and a trusted reader profile.
Original reports/failed ledger rows remain failed and immutable. A consumer must
explicitly support this derivative proof; it is not an original paused report.
"""
from __future__ import annotations

import base64
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import PurePosixPath
import re
from uuid import UUID

CORE_PARENT_SHA = "1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5"
TRAINING_GUARD_SHA = "ca1b7c9a2cbb077a5948c2f0f9348ca0b9f41ee3bf519e3564e3a79c71b6885a"
WORKER_SHA = "a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e"
ROOT = "/tmp/mnc-harness-1015"
SHA = re.compile(r"[0-9a-f]{64}\Z")
PURPOSE = "reviewed_training_metadata_reader_reaudit_v1"
KNOWN_FAULT = {"exception_type": "AttributeError", "source_line": 272, "error_code": None}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("dfine_reader_recovery_duplicate_json_key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda _: (_ for _ in ()).throw(
        ValueError("dfine_reader_recovery_nonfinite_json")))


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def raw_record(record, expected_sha, *, limit):
    if (type(record) is not dict or set(record) != {"path", "sha256", "bytes", "raw_base64", "value"}
            or type(record.get("path")) is not str or not record["path"]
            or type(expected_sha) is not str or SHA.fullmatch(expected_sha) is None
            or record.get("sha256") != expected_sha or type(record.get("bytes")) is not int
            or not 0 < record["bytes"] <= limit or type(record.get("raw_base64")) is not str
            or len(record["raw_base64"]) > (limit + 2) // 3 * 4):
        raise ValueError("dfine_reader_recovery_raw_record_invalid")
    raw = base64.b64decode(record["raw_base64"], validate=True)
    if len(raw) != record["bytes"] or digest(raw) != expected_sha or canonical(parse(raw)) != canonical(record["value"]):
        raise ValueError("dfine_reader_recovery_raw_bytes_changed")
    return record["value"]


def source_pinned(mapping, basename, expected):
    return type(mapping) is dict and [sha for path, sha in mapping.items()
        if type(path) is str and PurePosixPath(path.replace("\\", "/")).name == basename] == [expected]


def failure_present(audit):
    numeric = (audit.get("numeric_diagnostics") or {}).get("value") or {}
    return (audit.get("failure_details") is not None
            or audit.get("training_failure_receipts") not in (None, [])
            or audit.get("fit_failure_receipts") not in (None, [])
            or numeric.get("phase") == "training_gradient_failure_recorded")


def reviewed_profile(profile):
    keys = {"schema_version", "core_parent_sha256", "training_guard_sha256", "worker_sha256",
            "reader_source_sha256", "audited_parent_sha256", "original_post_audit_sha256",
            "patched_post_audit_sha256", "known_fault"}
    if (type(profile) is not dict or set(profile) != keys or type(profile.get("schema_version")) is not int
            or profile["schema_version"] != 1 or profile.get("core_parent_sha256") != CORE_PARENT_SHA
            or profile.get("training_guard_sha256") != TRAINING_GUARD_SHA or profile.get("worker_sha256") != WORKER_SHA
            or any(type(profile.get(key)) is not str or SHA.fullmatch(profile[key]) is None
                   for key in keys - {"schema_version", "known_fault"})
            or profile.get("original_post_audit_sha256") == profile.get("patched_post_audit_sha256")
            or profile.get("known_fault") != KNOWN_FAULT):
        raise ValueError("dfine_reader_recovery_reviewed_profile_required")
    return deepcopy(profile)


def validate_reader_recovery(original_report, *, original_raw_sha256, fresh_audit, fresh_audit_raw_sha256,
                             spec, evidence, guard, core, reader_profile):
    """Return derivative qualification only; never mutate or authorize resume.

    ``fresh_audit`` is a raw_record of the fresh auditor envelope. The envelope
    retains another raw_record for the exact original report. Caller-owned
    source registration, not HTTP/candidate JSON, selects the reviewed profile.
    """
    profile = reviewed_profile(reader_profile)
    observed = raw_record(fresh_audit, fresh_audit_raw_sha256, limit=16 * 1024**2)
    keys = {"schema_version", "purpose", "audit_id", "target_job_id", "original_report", "reader_profile",
            "post_exit_audit", "source_pins", "started_at", "ended_at", "elapsed_wall_seconds",
            "ssh_connection_closed", "model_imported", "gpu_used", "training_started", "guard_launched"}
    if (type(observed) is not dict or set(observed) != keys or type(observed.get("schema_version")) is not int
            or observed["schema_version"] != 1 or observed.get("purpose") != PURPOSE or observed.get("reader_profile") != profile
            or observed.get("ssh_connection_closed") is not True
            or any(observed.get(key) is not False for key in ("model_imported", "gpu_used", "training_started", "guard_launched"))):
        raise ValueError("dfine_reader_recovery_fresh_auditor_required")
    original = raw_record(observed["original_report"], original_raw_sha256, limit=4 * 1024**2)
    if canonical(original) != canonical(original_report):
        raise ValueError("dfine_reader_recovery_original_report_changed")
    job = original.get("job_id")
    if (type(job) is not str or str(UUID(job)) != job or observed.get("target_job_id") != job
            or type(original.get("schema_version")) is not int or original["schema_version"] != 1
            or type(observed.get("audit_id")) is not str or str(UUID(observed["audit_id"])) != observed["audit_id"]
            or observed["audit_id"] == job or type(original.get("training_run_id")) is not str
            or str(UUID(original["training_run_id"])) != original["training_run_id"]
            or type(original.get("chunk_index")) is not int or original["chunk_index"] < 0):
        raise ValueError("dfine_reader_recovery_job_identity_invalid")
    basename = lambda path: PurePosixPath(path.replace("\\", "/")).name
    if (basename(observed["original_report"]["path"]) != job + ".json"
            or basename(fresh_audit["path"]) != observed["audit_id"] + ".json"
            or observed["original_report"]["path"] == fresh_audit["path"]):
        raise ValueError("dfine_reader_recovery_separate_immutable_auditor_record_required")
    reviewed_spec = core.reconstruct_spec(original.get("spec"), guard)
    if (type(spec) is not guard.JobSpec or spec.job_id != job or spec.cwd != ROOT + "/" + job
            or spec.approved_root != ROOT or spec.own_uid != 1015 or spec.guardian_sha256 != TRAINING_GUARD_SHA
            or spec.guardian_path != spec.cwd + "/lab_training_guard_v5.py" or spec.policy.mode != "shared_training"
            or spec.policy != guard.shared_training_policy(shared_authorized_ref=spec.policy.shared_authorized_ref,
                                                           max_runtime_seconds=spec.policy.max_runtime_seconds)
            or spec.command.entrypoint_sha256 != WORKER_SHA or spec.command.training_scope != core.TRAINING_SCOPE
            or canonical(original.get("spec")) != canonical(asdict(spec))
            or canonical(asdict(reviewed_spec)) != canonical(asdict(spec))
            or original.get("expected_binding") != evidence.get("binding")
            or original.get("runtime_registration") != evidence.get("registration")
            or asdict(spec.command.runtime_registration) != evidence.get("registration")
            or getattr(core, "GUARD_SHA", None) != TRAINING_GUARD_SHA
            or not source_pinned(original.get("source_pins"), "run-lab-dfine-train-v5.py", CORE_PARENT_SHA)):
        raise ValueError("dfine_reader_recovery_original_reviewed_training_required")
    basic = original.get("basic_post_exit_audit") or {}
    old_receipt = basic.get("receipt") or {}
    if (original.get("execution_attempted") is not True or original.get("ssh_connection_closed") is not True
            or original.get("cleanup_verified") is not True or original.get("expanded_post_exit_audit_verified") is not False
            or original.get("state") != "training_chunk_stopped_and_cleanup_verified"
            or original.get("audit_error_type") != "FixedHelperFailure"
            or original.get("audit_fixed_helper_failure") != profile["known_fault"]
            or failure_present(original.get("post_exit_audit") or {})
            or failure_present((original.get("bounded_training_failure_audit") or {}).get("values") or {})
            or any(original.get(key) is not None for key in ("error_type", "error_code", "fixed_helper_failure",
                   "bounded_training_failure_audit_error_type", "metadata_readback_error_type"))
            or any(original.get(key) is True for key in ("lease_channel_close_unverified", "sftp_close_unverified"))
            or old_receipt.get("state") not in ("worker_timeout", "worker_succeeded")
            or old_receipt.get("guardian_sha256") != TRAINING_GUARD_SHA
            or old_receipt.get("policy_sha256") != digest(canonical(asdict(spec.policy)))
            or old_receipt.get("unit") != spec.unit
            or old_receipt.get("runtime_registration") != evidence["registration"]
            or old_receipt.get("training_run_id") != original["training_run_id"]
            or type(old_receipt.get("chunk_index")) is not int or old_receipt["chunk_index"] != original["chunk_index"]
            or original.get("training_approval_sha256") != spec.command.training_approval_pin[1]
            or old_receipt.get("training_approval_sha256") != spec.command.training_approval_pin[1]
            or old_receipt.get("training_runtime_postexit_verified") is not True
            or core.cuda.evaluate_cleanup(basic, spec).get("cleanup_verified") is not True):
        raise ValueError("dfine_reader_recovery_only_known_normal_reader_fault_eligible")
    audit = observed["post_exit_audit"]
    if (type(audit) is not dict or not {"failure_details", "numeric_diagnostics", "training_failure_receipts",
            "fit_failure_receipts", "checkpoint_readback", "checkpoint_pointer", "checkpoint_commit",
            "checkpoint_receipt", "checkpoint_related_metadata", "checkpoint_related_payloads"}.issubset(audit)
            or canonical(audit.get("receipt")) != canonical(old_receipt)
            or core.cuda.evaluate_cleanup(audit, spec).get("cleanup_verified") is not True
            or (audit.get("snapshot") or {}).get("gpu_telemetry_complete") is not True
            or (audit.get("snapshot") or {}).get("boot_id") != (basic.get("snapshot") or {}).get("boot_id")
            or not finite(audit.get("observed_monotonic")) or not finite(basic.get("observed_monotonic"))
            or audit["observed_monotonic"] <= basic["observed_monotonic"]
            or any(audit.get(key) for key in ("training_metadata_errors", "metadata_readback_error_type", "audit_error_type"))
            or not source_pinned(observed["source_pins"], "dfine_audit_reader.py", profile["reader_source_sha256"])
            or not source_pinned(observed["source_pins"], "run-lab-dfine-train-audited.py", profile["audited_parent_sha256"])
            or not source_pinned(observed["source_pins"], "run-lab-dfine-train-v5.py", CORE_PARENT_SHA)):
        raise ValueError("dfine_reader_recovery_fresh_typed_complete_audit_required")
    if (not finite(original.get("started_at")) or not finite(original.get("ended_at"))
            or not finite(original.get("elapsed_wall_seconds")) or original["elapsed_wall_seconds"] < 0
            or abs(original["elapsed_wall_seconds"] - (original["ended_at"] - original["started_at"])) > .01
            or not finite(observed.get("started_at"))
            or observed["started_at"] < original["ended_at"] or not finite(observed.get("ended_at"))
            or observed["ended_at"] < observed["started_at"] or not finite(observed.get("elapsed_wall_seconds"))
            or observed["elapsed_wall_seconds"] < 0
            or abs(observed["elapsed_wall_seconds"] - (observed["ended_at"] - observed["started_at"])) > .01):
        raise ValueError("dfine_reader_recovery_additional_auditor_cost_required")
    view = deepcopy(original)
    view["post_exit_audit"] = deepcopy(audit)
    view["expanded_post_exit_audit_verified"] = True
    state, durable, reason = core.classify_chunk(view, spec, evidence)
    if state not in ("training_chunk_complete_and_cleanup_verified", "training_chunk_paused_and_cleanup_verified") or durable is None:
        raise ValueError("dfine_reader_recovery_frozen_training_classifier_rejected")
    return {"schema_version": 1, "purpose": "derived_training_reader_audit_recovery_v1", "state": "reader_reaudit_verified",
            "original_job_id": job, "training_run_id": original.get("training_run_id"),
            "original_report": {key: observed["original_report"][key] for key in ("path", "sha256")},
            "fresh_auditor_report": {key: fresh_audit[key] for key in ("path", "sha256")}, "reader_profile": profile,
            "qualified_training_state": state, "durable_checkpoint": durable, "classification_reason": reason,
            "classification_view_sha256": digest(canonical(view)), "original_state": original["state"],
            "original_training_cost": {key: original.get(key) for key in ("started_at", "ended_at", "elapsed_wall_seconds", "cost_summary")},
            "additional_auditor_cost": {key: observed[key] for key in ("audit_id", "started_at", "ended_at", "elapsed_wall_seconds")},
            "original_report_modified": False, "original_failed_ledger_row_reclassified": False,
            "pressure_recovery_claimed": False, "resume_authorized": False, "metrics": None}
