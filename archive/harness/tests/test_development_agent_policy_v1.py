import json
from pathlib import Path

import pytest

from mnc_harness.development_agent_policy_v1 import persist_observation, select_agent

PROJECT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("kind,profile,effort", [
    ("status", "explorer", "low"),
    ("implementation", "worker", "medium"),
    ("training_contract", "complex_review", "high"),
    ("resource_safety", "complex_review", "high"),
])
def test_actual_project_profiles_match_policy(kind, profile, effort):
    selected = select_agent(kind, project=PROJECT)
    assert (selected.profile, selected.reasoning_effort) == (profile, effort)
    args = selected.request(task_name="bounded_work", message="Exact scope and protected paths.",
                            side_conversation=False, available_slots=1, supported_profiles=(profile,))
    assert args["fork_turns"] == "none" and args["agent_type"] == profile
    assert "model" not in args  # The supported role pins these values itself.


def test_fallback_explicitly_sets_model_and_effort():
    args = select_agent("implementation", project=PROJECT).request(
        task_name="build", message="Bounded context.", side_conversation=False,
        available_slots=1, supported_profiles=())
    assert args["model"] == "gpt-6.1-sol" and args["reasoning_effort"] == "medium"
    assert args["fork_turns"] == "none"


def test_side_chat_and_no_slot_cannot_dispatch():
    selected = select_agent("status", project=PROJECT)
    for side, slots, error in [(True, 3, "side_conversation"), (False, 0, "no_observed")]:
        with pytest.raises(ValueError, match=error):
            selected.request(task_name="check", message="Read only.", side_conversation=side,
                             available_slots=slots, supported_profiles=())


def test_ultra_is_not_a_default_or_unexplained_upgrade():
    with pytest.raises(ValueError, match="ultra_requires"):
        select_agent("unresolved_conflicting_evidence", project=PROJECT)
    assert select_agent("unresolved_conflicting_evidence", project=PROJECT,
                        justification="Two incompatible ownership receipts remain after high review.").reasoning_effort == "ultra"
    with pytest.raises(ValueError, match="unregistered"):
        select_agent("use_ultra_for_everything", project=PROJECT)


def test_request_does_not_prove_actual_settings_and_old_evidence_is_preserved(tmp_path):
    selected = select_agent("evaluation_contract", project=PROJECT)
    assert selected.confirm({})["state"] == "pending_actual_turn_context"
    assert selected.confirm({"model": "gpt-6.1-sol", "reasoning_effort": "ultra"})["state"] == "configuration_mismatch"
    path = tmp_path / "call.json"
    confirmed = persist_observation(path, selected, {"model": "gpt-6.1-sol", "reasoning_effort": "high"})
    assert confirmed["settings_verified"] is True
    with pytest.raises(FileExistsError):
        persist_observation(path, selected, {})
    assert json.loads(path.read_bytes()) == confirmed


def test_simple_document_write_does_not_grant_write_authority_to_readonly_explorer():
    selected = select_agent("document_update", project=PROJECT)
    args = selected.request(task_name="doc_change", message="Apply the one approved factual correction.",
                            side_conversation=False, available_slots=1,
                            supported_profiles=("explorer", "worker", "complex_review", "deep_analysis"))
    assert "agent_type" not in args and args["reasoning_effort"] == "low"
