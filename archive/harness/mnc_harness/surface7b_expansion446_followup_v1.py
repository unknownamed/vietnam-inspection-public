"""Qualify the exact closed446 delta and prepare its matched downstream inputs.

This is a finite metadata preparation phase, not a model invocation or a claim
that the downstream extraction/training/evaluation has already run.
"""
from pathlib import Path
import json

from .reviewed_phase_handoff_v1 import pin
from .surface7b_expansion446_v1 import canonical

OLD = "qa-output/surface7b-lastnorm64-adapted-feature1207-v1"
OUT = "qa-output/surface7b-lastnorm446-adapted-downstream-preparation-v1"
PARAMETERS = {"layer.39.norm1.weight","layer.39.norm1.bias","layer.39.norm2.weight","layer.39.norm2.bias"}


def qualify(parent, worker):
    if (parent.get("state") != "complete_trained_final446_unscored" or parent.get("exit_code") != 0
            or any(parent.get(key) is not True for key in ("cleanup_verified","source_post_verified","ssh_connection_closed"))
            or len(parent.get("audits",[])) != 2):
        raise ValueError("closed446_parent_and_two_cleanup_audits_required")
    for audit in parent["audits"]:
        receipt = audit.get("receipt") or {}
        if (any(audit.get(key) is not True for key in ("unit_inactive","source_pins_unchanged","proc_scan_complete"))
                or audit.get("cgroup_members") not in ([],None) or audit.get("owned_cwd_processes") != []
                or receipt.get("worker_cleanup_verified") is not True or receipt.get("remaining_owned_gpu_processes") != 0):
            raise ValueError("two_complete446_empty_owned_audits_required")
    if (worker.get("job_id") != parent.get("job_id") or worker.get("state") != "complete_trained_final446_unscored"
            or worker.get("teacher_forwards") != 382 or worker.get("reused_teacher_count") != 64
            or worker.get("actual_backbone_optimizer_updates") != 446
            or worker.get("actual_backbone_forwards_completed") != 446
            or worker.get("total_model_forwards_completed") != 828 or worker.get("distinct_adaptation_photos") != 446
            or worker.get("parameter_count") != 16384 or set(worker.get("parameter_names",[])) != PARAMETERS
            or worker.get("labels_loaded") is not False or worker.get("head_optimizer_updates") != 0
            or any(worker.get(key) is not True for key in ("source_pre_post_verified","no_more_GPU_launches","all_other_backbone_parameter_versions_unchanged"))):
        raise ValueError("actual446_updates_exact_lastnorm4_and_label_free_proof_required")
    checkpoints=[cp for cp in parent.get("closed_checkpoints",[]) if cp.get("actual_optimizer_updates")==446]
    if len(checkpoints)!=1 or Path(checkpoints[0]["path"]).name!="backbone-state-446.pt":
        raise ValueError("one_exact_immutable_final446_checkpoint_required")
    return {key:checkpoints[0][key] for key in ("path","sha256","bytes")}


def prepare(root, parent_ref):
    root=Path(root).resolve()
    def document(ref):
        if pin(ref["path"])!=ref:raise ValueError("closed_document_changed")
        return json.loads(Path(ref["path"]).read_bytes())
    parent=document(parent_ref)
    worker=document(parent["closed_worker_result"])
    checkpoint=qualify(parent,worker)
    if checkpoint["bytes"]>4*1024**2 or pin(checkpoint["path"])!=checkpoint:
        raise ValueError("closed_checkpoint_size_or_SHA_changed")
    upstream_freeze=pin(parent["freeze"]["path"])
    if upstream_freeze["sha256"]!=parent["freeze"]["sha256"]:
        raise ValueError("actual_upstream_source_binding_changed")
    folder=root/OUT
    folder.mkdir(exist_ok=False)
    def save(name,value):
        path=folder/name
        with path.open("xb")as handle:handle.write(canonical(value))
        return pin(path)
    old_plan=json.loads((root/OLD/"plan-v1.json").read_bytes())
    inputs_ref=pin(root/OLD/"inputs-v1.json")
    if inputs_ref["sha256"]!=old_plan["inputs"]["sha256"]:
        raise ValueError("preserved_same1207_geometry_inputs_changed")
    original_inputs=json.loads(Path(inputs_ref["path"]).read_bytes())
    if original_inputs.get("new_model_forwards")!=1207 or len(original_inputs.get("samples",[]))!=951:
        raise ValueError("same_original1207_input_contract_required")
    binding={"schema_version":1,"purpose":"Surface_exact_closed_final446_delta_for_matched_downstream_v1",
        "job_id":parent["job_id"],"closed_parent":parent_ref,
        "closed_worker_result":parent["closed_worker_result"],"upstream_source_freeze":upstream_freeze,
        "checkpoint":checkpoint,"before_selected_SHA256":worker["before_selected_SHA256"],
        "after_selected_SHA256":worker["after_selected_SHA256"],
        "head_fit_or_threshold_or_DEV_selection":False,"new_checkpoint_deserialization":False}
    binding_ref=save("closed-final446-binding-v1.json",binding)
    entry={"id":"D_Surface446_same_downstream1207","state":"closed446_delta_and_exact_matched_inputs_prepared;execution_source_binding_required",
        "depends_on":[],"closed446_binding":binding_ref,"same_original_inputs":inputs_ref,
        "same_original_mapping":old_plan["mapping"],"same_prespecified_gate":old_plan["gate"],
        "same_roles":{"TRAIN_crops":55,"REF_photos":32,"CAL_photos":64,"DEV_photos":32,"DEV_original_bbox":20},
        "finite_budgets":{"new_adapted_backbone_forwards":1207,"fresh_head_updates":200,"unique_CAL_DEV_maps":864},
        "old_feature_values_relabelled_as446_adapted":False,"UI_or_publication_required":False,
        "automatic_product_replacement":False,"new_ML_started":False,
        "next_required":"bind_existing_reviewed1207_worker_to_exact_closed446_checkpoint_in_new_source_version_then_admit",
        "resource_owner_pressure_STOP_and_partial_reuse_required":True}
    entry_ref=save("next-downstream-entry-v1.json",entry)
    return save("completion-v1.json",{"state":"actual446_close_triggered_matched_downstream_preparation_complete",
        "entry":entry_ref,"closed446_binding":binding_ref,"new_ML_forwards":0,"new_optimizer_updates":0,
        "comparison_or_full_independent_development_cycle_complete":False})
