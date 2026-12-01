from dataclasses import replace
import hashlib
import json
from pathlib import Path
from threading import Barrier, Event
import time

import pytest

from mnc_harness.reviewed_phase_handoff_v1 import pin
from mnc_harness.reviewed_development_loop_v1 import Prepared, Resources, ReviewedDevelopmentLoop, ReviewedWork


def save(path, obj):
    path.write_text(json.dumps(obj), encoding="utf8")
    return pin(path)


class Binding:
    def __init__(self, tmp):
        self.tmp, self.calls, self.prepares = tmp, [], 0
        self.source = pin(Path(__file__))
        self.input = save(tmp / "input.json", {"roles": "TRAIN_not_DEV"})
        self.resource = save(tmp / "resource.json", {"kind": "synthetic_test_observation"})
        self.capacity = {"cpu": 4, "ram": 100}
        self.protected = True

    def observe(self, reserved):
        return Resources(time.monotonic(), dict(self.capacity), self.protected, True, self.resource)

    def task(self, name, *, after=(), demand=None, action=None, expected=None, identity=None):
        identity = identity or hashlib.sha256(name.encode()).hexdigest()
        expected = expected or {"state": "complete", "cleanup_verified": True}
        demand = demand or {"cpu": 1, "ram": 10}
        qualified = save(self.tmp / (name + "-qualification.json"), {
            "work_identity": identity, "validation_passed": True, "data_roles_verified": True,
            "source_pins": [self.source], "input_pins": [self.input], "demand": demand,
            "expected_receipt": expected,
            "execution_boundary": "existing_owned_runner_or_verified_OS_isolation"})

        def execute(stop):
            self.calls.append(name)
            if action:
                action(stop)
            return save(self.tmp / (name + "-receipt.json"), expected)

        return ReviewedWork(name, "location", "diagnose", identity, after, demand,
                            (self.source,), (self.input,), qualified, expected,
                            lambda: (True, "ready"), execute)

    def loop(self, prepare, name="session", **kwargs):
        return ReviewedDevelopmentLoop(self.tmp / name, prepare=prepare, observe=self.observe,
            revision=lambda: "fixed_input_revision", port_source_pins=(self.source,),
            claim_root=self.tmp / "global_claims", poll_seconds=.005, **kwargs)


def test_completion_automatically_prepares_and_starts_next_batch(tmp_path):
    b = Binding(tmp_path)
    first, second = b.task("evaluate"), b.task("diagnose_next")

    def prepare(context):
        b.prepares += 1
        if not context:
            return Prepared((first,))
        if len(context) == 1:
            assert context[first.identity] == pin(tmp_path / "evaluate-receipt.json")
            return Prepared((second,))
        return Prepared(finished=True)

    result = b.loop(prepare).run(max_batches=3)
    assert b.calls == ["evaluate", "diagnose_next"] and b.prepares == 3
    assert result["batches"] == 2 and result["cleanup_verified"]


def test_actual_overlap_when_aggregate_capacity_allows(tmp_path):
    b = Binding(tmp_path)
    barrier = Barrier(2)
    tasks = tuple(b.task(name, demand={"cpu": 2, "ram": 50},
                         action=lambda _: barrier.wait(2)) for name in ("location", "type"))
    result = b.loop(lambda _: Prepared(tasks)).run(max_batches=1)
    assert len(result["completed"]) == 2


def test_ram_budget_serializes_independent_work_without_blocking_forever(tmp_path):
    b = Binding(tmp_path)
    active = []

    def action(_):
        assert active == []
        active.append(True)
        time.sleep(.025)
        active.pop()

    tasks = tuple(b.task(name, demand={"cpu": 1, "ram": 70}, action=action) for name in ("a", "b"))
    result = b.loop(lambda _: Prepared(tasks)).run(max_batches=1)
    assert len(result["completed"]) == 2
    events = (tmp_path / "session/events.jsonl").read_text()
    phase_events = (tmp_path / "session/batch-000/events.jsonl").read_text()
    assert "aggregate_capacity:ram" in phase_events and "owned_completion_verified" in events


def test_duplicate_scientific_identity_across_sessions_does_not_reexecute(tmp_path):
    b = Binding(tmp_path)
    first = b.task("one")
    assert b.loop(lambda _: Prepared((first,))).run(max_batches=1)["cleanup_verified"]
    alias = b.task("different_name", identity=first.identity)
    result = b.loop(lambda _: Prepared((alias,)), name="second_session").run(max_batches=1)
    assert result["state"] == "failed_or_stopped_preserved" and b.calls == ["one"]


def test_no_ready_recipe_reports_concrete_gap_without_repeated_planning(tmp_path):
    b = Binding(tmp_path)

    def prepare(_):
        b.prepares += 1
        return Prepared(blockers=("body_adaptation_missing_eligible_TRAIN_membership_and_frozen_recipe",))

    result = b.loop(prepare).run(max_batches=3, idle_seconds=.025)
    assert b.prepares == 1 and b.calls == []
    assert result["state"] == "waiting_for_qualified_work" and "TRAIN" in result["blockers"][0]


def test_protection_loss_propagates_stop_and_unverified_cleanup_retains_reservations(tmp_path):
    b = Binding(tmp_path)

    def action(stop):
        b.protected = False
        assert stop.wait(1)
        raise ValueError("owned_runner_failed_preserved_partial_evidence")

    result = b.loop(lambda _: Prepared((b.task("inflight", action=action),))).run(max_batches=1)
    assert not result["cleanup_verified"] and result["unverified_reservations"] == {"cpu": 1, "ram": 10}


def test_stop_file_does_not_start_prepared_work(tmp_path):
    b = Binding(tmp_path)
    (tmp_path / "session").mkdir()
    (tmp_path / "session/STOP").touch()
    result = b.loop(lambda _: Prepared((b.task("never"),))).run(max_batches=1)
    assert b.calls == [] and result["state"] == "stopped"


def test_unqualified_source_change_cannot_launch(tmp_path):
    b = Binding(tmp_path)
    task = b.task("changed")
    (tmp_path / "input.json").write_text('{"roles":"changed"}')
    with pytest.raises(ValueError, match="input_or_source_changed"):
        b.loop(lambda _: Prepared((task,))).run(max_batches=1)
    assert b.calls == []


def test_stale_observation_and_false_cleanup_cannot_start_successors(tmp_path):
    b = Binding(tmp_path)
    first, second = b.task("first"), b.task("second", after=("first",))
    loop = b.loop(lambda _: Prepared((first, second)))
    loop.observe = lambda _: Resources(time.monotonic() - 20, b.capacity, True, True, b.resource)
    result = loop.run(max_batches=1)
    assert b.calls == [] and result["state"] == "failed_or_stopped_preserved"


def test_only_qualified_clean_receipt_can_release_resources(tmp_path):
    b = Binding(tmp_path)
    task = b.task("unclean")
    task = replace(task, execute=lambda _: save(tmp_path / "unclean.json", {"cleanup_verified": False}))
    result = b.loop(lambda _: Prepared((task,))).run(max_batches=1)
    assert not result["cleanup_verified"] and result["unverified_reservations"]


def test_helper_dispatch_is_blocked_in_side_context(tmp_path):
    from mnc_harness.development_agent_policy_v1 import select_agent
    b = Binding(tmp_path)
    task = b.task("helper", demand={"helpers.slots": 1})
    task = replace(task, helper_selection=select_agent("status", project=Path(__file__).resolve().parents[1]),
                   helper_message="Read this exact evidence.", execute_helper=lambda *_: None)
    with pytest.raises(ValueError, match="helper_dispatch_forbidden"):
        b.loop(lambda _: Prepared((task,))).run(max_batches=1)
    assert b.calls == []


def test_main_helper_port_gets_explicit_settings_and_requires_actual_observation(tmp_path):
    from mnc_harness.development_agent_policy_v1 import select_agent
    b = Binding(tmp_path)
    b.capacity["helpers.slots"] = 1
    task = b.task("review", demand={"helpers.slots": 1})
    observed_requests = []

    def fake_provider(stop, settings):
        # This is a protocol fake, not an agent/tool invocation.
        observed_requests.append(settings)
        return save(tmp_path / "provider.json", {**task.expected_receipt,
                    "agent_turn_context": {"model": "gpt-6.1-sol", "reasoning_effort": "high"}})

    task = replace(task, helper_selection=select_agent("resource_safety", project=Path(__file__).resolve().parents[1]),
                   helper_message="Review exact owned-resource evidence; do not launch work.", execute_helper=fake_provider)
    result = b.loop(lambda _: Prepared((task,)), side_conversation=False).run(max_batches=1)
    assert result["cleanup_verified"]
    assert observed_requests[0]["reasoning_effort"] == "high"
    assert observed_requests[0]["model"] == "gpt-6.1-sol" and observed_requests[0]["fork_turns"] == "none"
    proof = json.loads((tmp_path / "session" / (task.identity + "-helper-settings.json")).read_bytes())
    assert proof["settings_verified"] is True


def test_available_local_task_does_not_wait_for_unavailable_lab_gpu(tmp_path):
    b = Binding(tmp_path)
    b.capacity["lab.gpu3"] = 0
    lab = b.task("lab", demand={"lab.gpu3": 1})

    def local_action(_):
        b.capacity["lab.gpu3"] = 1  # New observed capacity; no policy weakening.

    local = b.task("local", action=local_action)
    result = b.loop(lambda _: Prepared((lab, local))).run(max_batches=1)
    assert b.calls == ["local", "lab"] and result["cleanup_verified"]
