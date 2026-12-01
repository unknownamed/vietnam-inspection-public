"""One explicit pre-worker re-entry, reusing the fully staged446 inputs.

Requires two source-qualified empty ownership audits and no worker claim/ready,
teacher output or optimizer ledger. This never resumes an actual ML checkpoint.
The old failure is immutable. There is one new attempt and no automatic retry.
"""
from pathlib import Path
import json

from .reviewed_phase_handoff_v1 import pin
from .surface7b_expansion446_v1 import canonical
from .surface7b_expansion446_sources_v1 import OUT, once


def qualify_no_worker(report, proof, supplement):
    if (report.get("state") != "failed" or report.get("source_post_verified") is not True
            or report.get("ssh_connection_closed") is not True
            or supplement.get("SSH_closed") is not True or len(supplement.get("audits", [])) != 2):
        raise ValueError("original_closed_source_qualified_failure_required")
    for audit in supplement["audits"]:
        if (audit.get("unit_inactive") is not True or audit.get("source_pins_unchanged") is not True
                or audit.get("proc_scan_complete") is not True or audit.get("owned_cwd_processes") != []
                or audit.get("cgroup_members") not in ([], None)
                or audit.get("worker_ready_exists") is not False
                or not (audit.get("guardian_identity_absent") is True
                        or audit.get("guardian_identity_absent") is None and audit.get("receipt") is None)):
            raise ValueError("two_exact_empty_preworker_audits_required")
    if (proof.get("claim_exists") is not False or proof.get("worker_ready_exists") is not False
            or proof.get("worker_result_exists") is not False or proof.get("generated_teachers") != 0
            or proof.get("update_files") != 0):
        raise ValueError("actual_or_uncertain_ML_must_use_partial_recovery_instead")
    return {"original_actual_backbone_forwards": 0, "original_optimizer_updates": 0,
            "original_parent_cleanup_false_preserved": report.get("cleanup_verified") is False,
            "separate_two_empty_owned_observations": True}


def materialize(root):
    root = Path(root).resolve()
    out = root / OUT
    original = out / "00000000-0000-4000-8000-d9682de87f63.json"
    proof = out / "Root-preworker-zero-compute-proof-v1.json"
    supplement = out / "Root-preworker-two-empty-owned-supplement-v1.json"
    qualification = qualify_no_worker(json.loads(original.read_bytes()), json.loads(proof.read_bytes()),
                                     json.loads(supplement.read_bytes()))
    old_freeze = out / "Root-source-freeze-v4.json"
    freeze = json.loads(old_freeze.read_bytes())
    source_path = out / "run-owned-lastnorm446-v3.py"
    source = source_path.read_text(encoding="utf8")
    ref = next(x for x in freeze["source_pins"] if Path(x["path"]).name == source_path.name)
    if pin(source_path)["sha256"] != ref["sha256"]:
        raise ValueError("old_preworker_parent_changed")
    source = once(source, "prepared['freeze']==e['freeze_pin']", "prepared['freeze']==e['freeze']['staged_preparation_freeze']")
    source = once(source, "require(not (QA/(job+'.json')).exists(),'one_attempt_no_blind_retry')",
        "require(not (QA/(job+'-preworker-reentry-v1.json')).exists(),'one_new_attempt_no_blind_retry')")
    source = once(source, "receipt=save(QA/(job+'.json'),record)", "receipt=save(QA/(job+'-preworker-reentry-v1.json'),record)")
    source = once(source, "record['execution_attempted']=True;last=0.;discarded=0",
        "record['execution_attempted']=True;last=0.;discarded=0;stderr_codes=[]")
    source = once(source, "if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))", """if channel.recv_stderr_ready():
                error_bytes=channel.recv_stderr(65536);discarded+=len(error_bytes)
                stderr_codes.extend(__import__('re').findall(r'\\b(?:lab|scope|host|gpu)_[A-Za-z0-9_]{1,150}\\b',error_bytes.decode('utf8','replace'))[:16])""")
    source = once(source, "record['exit_code']=channel.recv_exit_status();record['discarded_output_bytes']=discarded",
        "record['exit_code']=channel.recv_exit_status();record['discarded_output_bytes']=discarded;record['sanitized_guard_error_codes']=list(dict.fromkeys(stderr_codes))[:16]")
    source = once(source, "cleanup=g.finalize_cleanup(audit['receipt'],unit_inactive=audit['unit_inactive'],cgroup_members=audit['cgroup_members'],", """empty_preworker=(audit['receipt'] is None and audit['unit_inactive'] is True and audit['worker_ready_exists'] is False
                    and audit['guardian_identity_absent'] in (True,None) and audit['proc_scan_complete'] is True
                    and audit['owned_cwd_processes']==[] and audit['cgroup_members'] in (None,[]))
                cleanup=({'cleanup_verified':True,'scope':'two_empty_preworker_observations_only'} if empty_preworker else g.finalize_cleanup(audit['receipt'],unit_inactive=audit['unit_inactive'],cgroup_members=audit['cgroup_members'],""")
    source = once(source, "guardian_identity_absent=audit['guardian_identity_absent'])",
        "guardian_identity_absent=audit['guardian_identity_absent']))")
    source = once(source, "except FileNotFoundError:record['bounded_memory_progress']=None", "except FileNotFoundError:record['bounded_memory_progress']=None")
    # Missing worker output remains a separate exception with no invented score.
    # The caller qualifies zero ML using independent empty claim/ready evidence.
    compile(source, "run-owned-lastnorm446-v4.py", "exec")
    target = out / "run-owned-lastnorm446-v4.py"
    with target.open("xb") as handle:
        handle.write(source.encode("utf8"))
    freeze["source_pins"].append({**pin(target), "path": str(target.relative_to(root)).replace("\\", "/")})
    freeze.update(qualified_owned_parent=target.name,
        staged_preparation_freeze=json.loads((root / "runtime/surface7b-expanded-lastnorm446-v1/prepared.json").read_bytes())["freeze"],
        preworker_original_failure=pin(original), preworker_zero_compute_proof=pin(proof),
        preworker_two_empty_supplement=pin(supplement),
        preworker_qualification=qualification, source_only_not_resource_recovery_proof=True)
    target_freeze = out / "Root-source-freeze-v5.json"
    with target_freeze.open("xb") as handle:
        handle.write(canonical(freeze))
    return pin(target_freeze)
