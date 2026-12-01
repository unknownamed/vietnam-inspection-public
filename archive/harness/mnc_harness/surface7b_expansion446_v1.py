"""Prepare the audited full TRAIN pool and a separate expansion dispatch entry.

No network, model, image decoding, training or mutation of existing runs. Reuses
the qualified 446-member exclusion/ranking audit rather than inventing a new
dataset or silently admitting REF/CAL/DEV. Dispatch is independent of the old
64-photo downstream comparison; actual shared-resource protection still gates
execution. The owning main runner consumes the generated entry, not a second
side-chat launcher.
"""
from pathlib import Path
import hashlib
import json
import os

from .reviewed_phase_handoff_v1 import pin


SELECTION = "qa-output/surface7b-unlabeled-TRAIN64-preparation-v1/selection-evidence-v1.json"
SOURCE_PINS = "qa-output/surface7b-unlabeled-TRAIN64-preparation-v1/source-pins-v1.json"
OLD_INPUTS = "qa-output/surface7b-unlabeled-TRAIN64-preparation-v1/label-free-inputs-v1.json"
QUALIFIED64 = "qa-output/surface7b-two-closed-workers-qualification-v1/lastnorm64-postclose-supplement-v1.json"
TRAIN_MANIFEST = "runtime/dfine-development/train-seed42-v1/train/train-manifest.json"
OUTPUT = "qa-output/surface7b-expanded-TRAIN446-preparation-v1"


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf8")


def checked(root, reference):
    path = Path(reference["path"])
    path = path if path.is_absolute() else root / path
    observed = pin(path)
    if any(observed[k] != reference[k] for k in ("sha256", "bytes")):
        raise ValueError("preserved_metadata_source_changed")
    return json.loads(path.read_bytes())


def select_full_pool(selection, manifest, old_inputs):
    """Pure content/role binding; no labels enter the model's input document."""
    rows = selection["ranked_pool"]
    if (selection.get("eligible_fullframe_pool") != 446 or len(rows) != 446
            or selection.get("label_model_output_or_CAL_score_used_for_rank_or_selection") is not False
            or selection.get("eligibility_before_historical_GTcrop_membership_read") is not True
            or selection.get("seed") != 20261018 or manifest.get("role") != "TRAIN"):
        raise ValueError("qualified_full446_TRAIN_audit_required")
    by_id = {r["sample_id"]: r for r in manifest["samples"]}
    if len(by_id) != len(manifest["samples"]):
        raise ValueError("duplicate_original_TRAIN_sample_id")
    excluded = {r["source_sha256"] for r in selection["excluded_TRAIN_members"]}
    excluded_RGB = {r["recorded_RGB_sha256"] for r in selection["excluded_TRAIN_members"]}
    selected = []
    seen_SHA, seen_RGB = set(), set()
    for index, record in enumerate(rows):
        source = by_id[record["image_id"]]
        rank = hashlib.sha256(b"20261018\0" + record["source_sha256"].encode("ascii")).hexdigest()
        if (record["ordinal"] != index or record["rank_sha256"] != rank
                or source["image_sha256"] != record["source_sha256"]
                or source["decoded_pixel_sha256"] != record["recorded_RGB_sha256"]
                or source["effective_role"] != "TRAIN" or source["original_split"] != "train"
                or (source["width"], source["height"]) != (2448, 2048)
                or source["image_sha256"] in excluded | seen_SHA
                or source["decoded_pixel_sha256"] in excluded_RGB | seen_RGB):
            raise ValueError("expanded_original_membership_role_or_exact_duplicate_invalid")
        seen_SHA.add(source["image_sha256"])
        seen_RGB.add(source["decoded_pixel_sha256"])
        selected.append({"role": "TRAIN", "image_id": source["sample_id"],
            "image_path": source["image_path"], "image_sha256": source["image_sha256"],
            "decoded_pixel_sha256": source["decoded_pixel_sha256"], "width": 2448, "height": 2048,
            "source": {"dataset_id": "solidair-surface-provisional-development-v1",
                       "original_record_id": record["original_record_id"]}})
    if [r["image_id"] for r in selected[:64]] != [r["image_id"] for r in old_inputs["samples"]]:
        raise ValueError("preserved64_prefix_changed")
    if [(r["rank_sha256"], r["source_sha256"], r["original_record_id"]) for r in rows] != sorted(
            (r["rank_sha256"], r["source_sha256"], r["original_record_id"]) for r in rows):
        raise ValueError("preserved_output_blind_rank_changed")
    return selected


def dispatch_decision(entry, *, prepared, code_qualified, current_project_owner_free,
                      current_resource_protected, old_downstream_complete=False,
                      UI_complete=False, publication_complete=False):
    """Minimal dispatch hook; irrelevant completion flags cannot block it.

    This returns a decision for the existing owning runner, not an ML start
    receipt. A code/owner/resource failure stays distinct and is never scored0.
    """
    missing = []
    for value, reason in ((prepared, "expanded_inputs_not_bound"),
                          (code_qualified, "expanded_runner_source_not_qualified"),
                          (current_project_owner_free, "project_owner_not_free_or_unverified"),
                          (current_resource_protected, "current_shared_resource_protection_not_verified")):
        if value is not True:
            missing.append(reason)
    return {"entry_id": entry["id"], "ready": not missing, "blockers": missing,
            "old_downstream_required": False, "UI_required": False, "publication_required": False,
            "execute_existing_owned_runner_now": not missing, "actual_ML_started": False}


def prepare(root: Path, output: Path | None = None):
    root = Path(root).resolve()
    output = Path(output) if output else root / OUTPUT
    if output.exists():
        raise FileExistsError("prepared_expansion_preserved_no_regeneration")
    audit_pin = pin(root / SELECTION)
    selection = checked(root, audit_pin)
    pins_pin = pin(root / SOURCE_PINS)
    sources = checked(root, pins_pin)["source_pins"]
    for source in sources:
        checked(root, source) if Path(source["path"]).suffix == ".json" else _check_bytes(root, source)
    manifest_pin, old_pin, qualified_pin = (pin(root / p) for p in (TRAIN_MANIFEST, OLD_INPUTS, QUALIFIED64))
    selected = select_full_pool(selection, checked(root, manifest_pin), checked(root, old_pin))
    qualified = checked(root, qualified_pin)
    if qualified.get("qualification", {}).get("passed") is not True or qualified.get("cleanup_verified") is not True:
        raise ValueError("old64_teacher_cleanup_and_qualification_required")
    stats = []
    for row in selected:
        path = Path(row["image_path"])
        st = path.lstat()
        if (not path.is_file() or path.is_symlink() or getattr(st, "st_file_attributes", 0) & 0x400
                or not 0 < st.st_size <= 16 * 1024**2 or st.st_nlink != 1):
            raise ValueError("expanded_local_original_file_not_plain")
        row["image_bytes"] = st.st_size
        stats.append({"image_id": row["image_id"], "path": str(path),
            "recorded_image_sha256": row["image_sha256"], "recorded_bytes": st.st_size,
            "recorded_RGB_sha256": row["decoded_pixel_sha256"], "plain_file": True,
            "recorded_size_matches": True, "payload_read_or_rehashed": False,
            "stat_key": [st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
                         st.st_mtime_ns, getattr(st, "st_file_attributes", 0)]})
    by_id = {r["image_id"]: r for r in selected}
    old_binding = checked(root, qualified["closed_teacher_binding"])
    teacher_rows = []
    for old in qualified["closed_teachers"]:
        source = by_id[old["sample_id"]]
        if any(old[k] != source[v] for k, v in (
                ("source_image_sha256", "image_sha256"), ("decoded_pixel_sha256", "decoded_pixel_sha256"),
                ("width", "width"), ("height", "height"))):
            raise ValueError("old_teacher_not_same_original_whole_view")
        target = old["mean_feature"]
        _check_bytes(root, target)
        teacher_rows.append(old)
    if len(teacher_rows) != 64:
        raise ValueError("qualified64_teacher_prefix_required")
    output.mkdir(parents=True)

    def save(name, value):
        path = output / name
        with path.open("xb") as handle:
            handle.write(canonical(value))
            handle.flush()
            os.fsync(handle.fileno())
        return pin(path)

    inputs = save("label-free-inputs-v1.json", {"schema_version": 1, "role": "TRAIN", "samples": selected})
    cohort = save("cohort-v1.json", {"schema_version": 1, "count": 446, "role": "TRAIN",
        "selection": "entire_preserved446_eligible_pool_same_rank_prefix64",
        "previous64": old_pin, "preserved_selection_audit": audit_pin,
        "inputs": inputs, "excluded_REF_CAL_DEV_TEST_exact_SHA_and_RGB": True,
        "labels_or_GT_in_model_inputs": False, "near_duplicate_independence": "unknown_preserved"})
    stat_pin = save("local-input-stat-v1.json", {"schema_version": 1, "count": 446,
        "state": "stat_only_not_pixel_or_resource_qualification", "rows": stats,
        "ML_SSH": 0, "payload_reads": 0, "all_stat_plain_and_size_match": True})
    teachers = save("teacher-reuse-v1.json", {"schema_version": 1, "count": 64,
        "qualified_original64": qualified_pin, "source_binding": qualified["closed_teacher_binding"],
        "original_model_bundle_sha256": old_binding["source_model_bundle_sha256"],
        "original_selected_SHA256": old_binding["original_selected_SHA256"],
        "view_policy": old_binding["view_policy"], "samples": teacher_rows})
    entry = {"schema_version": 1, "id": "D_Surface_original_TRAIN446_lastnorm4",
        "state": "inputs_prepared_runner_materialization_required", "execution_owner": "main",
        "source_actor": "side_preparation_only_no_ML_or_agents", "depends_on": [],
        "does_not_wait_for": ["previous64_downstream", "UI", "publication"],
        "inputs": inputs, "cohort": cohort, "local_stat": stat_pin, "teacher_reuse": teachers,
        "one_change": "whole_TRAIN_pool64_to446_one_epoch_same_original_model_lastnorm4_objective",
        "fresh_run_not_checkpoint_resume": True, "preserve_original64_and_best": True,
        "finite_budget": {"unique_TRAIN_photos": 446, "epochs": 1, "optimizer_updates": 446,
                          "teacher_targets": 446, "reused_teacher_targets": 64,
                          "new_teacher_forwards": 382, "new_student_forwards": 446,
                          "maximum_new_model_forwards": 828},
        "compute_confound": "photos_and_total_updates_increase_together_at_fixed_one_epoch;not_compute_matched",
        "after_closed_adaptation": ["qualify_exact_delta_optimizer_RNG_exposure_and_two_owned_cleanup",
                                    "prepare_fresh_adapted1207_then_same_head200_CAL64_DEV32_original20GT"],
        "adoption": {"TP_min": 3, "FP_max": 0, "original20GT_matches_min": 3,
                     "box_precision_min": [2, 3], "fail": "retain_best_no_extension_or_cut_sweep"},
        "before_launch": ["qualified_new_count_bound_runner_and_freeze", "existing_common_owner_claim",
                          "fresh_two_sample_aggregate_resources_and_IO_protection"],
        "actual_ML_started": False, "actual_new_optimizer_updates": 0}
    entry_pin = save("execution-entry-v1.json", entry)
    evidence = save("completion-v1.json", {"state": "prepared446_inputs_and_independent_execution_entry",
        "entry": entry_pin, "input_count": 446, "old64_prefix_reused": True,
        "new_original_photos_in_cohort_vs64": 382, "local_original_encoded_bytes": sum(r["image_bytes"] for r in selected),
        "source_pins": [audit_pin, pins_pin, manifest_pin, old_pin, qualified_pin],
        "teacher64_payload_bytes_verified": 64 * 16384, "photo_payload_bytes_read": 0,
        "new_backbone_forwards": 0, "new_optimizer_updates": 0, "new_agents": 0, "SSH": 0})
    return {"entry": entry_pin, "completion": evidence}


def _check_bytes(root, reference):
    path = Path(reference["path"])
    path = path if path.is_absolute() else root / path
    observed = pin(path)
    if any(observed[k] != reference[k] for k in ("sha256", "bytes")):
        raise ValueError("preserved_source_or_teacher_bytes_changed")
