from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from mnc_harness.surface7b_expansion446_v1 import dispatch_decision, select_full_pool

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    # Pure metadata fixture: no photos, model, remote connection or side agents.
    source = []
    for i in range(446):
        source.append({"sample_id": hashlib.sha256(("id" + str(i)).encode()).hexdigest(),
                       "image_sha256": hashlib.sha256(("source" + str(i)).encode()).hexdigest(),
                       "decoded_pixel_sha256": hashlib.sha256(("RGB" + str(i)).encode()).hexdigest(),
                       "effective_role": "TRAIN", "original_split": "train", "width": 2448,
                       "height": 2048, "image_path": str(ROOT / "fake.image")})
    records = [{"image_id": r["sample_id"], "source_sha256": r["image_sha256"],
                "recorded_RGB_sha256": r["decoded_pixel_sha256"], "original_record_id": r["sample_id"],
                "rank_sha256": hashlib.sha256(b"20261018\0" + r["image_sha256"].encode()).hexdigest()}
               for r in source]
    records.sort(key=lambda r: (r["rank_sha256"], r["source_sha256"], r["original_record_id"]))
    for i, r in enumerate(records):
        r["ordinal"] = i
    selection = {"eligible_fullframe_pool": 446, "ranked_pool": records,
                 "eligibility_before_historical_GTcrop_membership_read": True,
                 "label_model_output_or_CAL_score_used_for_rank_or_selection": False,
                 "seed": 20261018, "excluded_TRAIN_members": []}
    return selection, {"role": "TRAIN", "samples": source}, {
        "samples": [{"image_id": r["image_id"]} for r in records[:64]]}


def test_real_preserved_audit_expands_same_prefix_and_does_not_leak_labels():
    read = lambda p: json.loads((ROOT / p).read_bytes())
    rows = select_full_pool(read("qa-output/surface7b-unlabeled-TRAIN64-preparation-v1/selection-evidence-v1.json"),
        read("runtime/dfine-development/train-seed42-v1/train/train-manifest.json"),
        read("qa-output/surface7b-unlabeled-TRAIN64-preparation-v1/label-free-inputs-v1.json"))
    assert len(rows) == 446 and len({r["image_sha256"] for r in rows}) == 446
    assert not any({"boxes", "is_defect", "label", "type"} & r.keys() for r in rows)


@pytest.mark.parametrize("mutation", ["DEV", "TEST", "duplicate_RGB", "changed_prefix", "output_selection"])
def test_expansion_refuses_role_duplicates_or_changed_selection(mutation):
    selection, manifest, old = fixture()
    if mutation in {"DEV", "TEST"}:
        manifest["samples"][0]["effective_role"] = mutation
    elif mutation == "duplicate_RGB":
        manifest["samples"][1]["decoded_pixel_sha256"] = manifest["samples"][0]["decoded_pixel_sha256"]
    elif mutation == "changed_prefix":
        old["samples"].reverse()
    else:
        selection["label_model_output_or_CAL_score_used_for_rank_or_selection"] = True
    with pytest.raises(ValueError):
        select_full_pool(selection, manifest, old)


def test_resource_recovered_work_does_not_wait_old_eval_UI_or_publication():
    result = dispatch_decision({"id": "new446"}, prepared=True, code_qualified=True,
        current_project_owner_free=True, current_resource_protected=True,
        old_downstream_complete=False, UI_complete=False, publication_complete=False)
    assert result["ready"] and result["execute_existing_owned_runner_now"]
    assert result["actual_ML_started"] is False


@pytest.mark.parametrize("field,reason", [
    ("prepared", "expanded_inputs_not_bound"),
    ("code_qualified", "expanded_runner_source_not_qualified"),
    ("current_project_owner_free", "project_owner_not_free_or_unverified"),
    ("current_resource_protected", "current_shared_resource_protection_not_verified"),
])
def test_missing_gate_has_exact_reason(field, reason):
    args = dict(prepared=True, code_qualified=True, current_project_owner_free=True,
                current_resource_protected=True)
    args[field] = False
    result = dispatch_decision({"id": "new446"}, **args)
    assert not result["ready"] and result["blockers"] == [reason]
