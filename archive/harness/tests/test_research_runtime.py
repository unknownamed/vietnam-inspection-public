"""Explicit stub providers only; no AI, training, GPU, server or dataset runs."""

import json
import hashlib
import sqlite3
from threading import Event

import pytest

from mnc_harness.model_port import ExecutionPolicy
from mnc_harness.research import CandidatePlan, ExecutionPaused, ExperimentResult, ProviderFailure, ResearchController
from mnc_harness.research_runtime import ResearchLoop, create_research_runtime


def candidate(index=0):
    return CandidatePlan(name="합성 계획", hypothesis="시험 전용", evidence=("fixture://evidence",),
                         new_inputs=("fixture://input",), method_fingerprint=f"fixture-method-{index}",
                         implementation_fingerprint="fixture-code", data_fingerprint="fixture-data",
                         evaluation_contract_fingerprint="fixture-contract", consumed_tokens=2)


def completed():
    return ExperimentResult(status="completed", consumed_tokens=0, cleanup_verified=True,
                            metrics={"tp": 2, "fn": 1, "fp": 1, "tn": 3})


def test_default_loop_never_invokes_provider(tmp_path):
    def forbidden(_):
        pytest.fail("Paused runtime invoked a provider")

    controller = ResearchController(tmp_path, planner=forbidden, runner=forbidden)
    with pytest.raises(ExecutionPaused):
        ResearchLoop(controller).run(max_cycles=1)


def test_loop_continues_new_candidates_and_retains_prior_outcomes(tmp_path):
    contexts = []

    def planner(context):
        contexts.append(context)
        return candidate(len(contexts))

    controller = ResearchController(tmp_path, execution_enabled=True, planner=planner, runner=lambda _: completed())
    outcome = ResearchLoop(controller, execution_enabled=True).run(max_cycles=3)
    assert outcome["cycles"] == outcome["status"]["completed_count"] == 3
    assert len(contexts[2]["prior_experiments"]) == 2
    assert outcome["status"]["tokens_used"] == 6
    assert outcome["status"]["state"] == "idle"


@pytest.mark.parametrize("guard", [lambda: False, lambda: None, lambda: 1])
def test_resource_uncertainty_stops_our_work_before_planning(tmp_path, guard):
    def forbidden(_):
        pytest.fail("Resource guard failed to protect work")

    controller = ResearchController(tmp_path, execution_enabled=True, planner=forbidden, runner=forbidden)
    outcome = ResearchLoop(controller, execution_enabled=True, resource_guard=guard).run(max_cycles=3)
    assert outcome["cycles"] == 0 and outcome["reason"] == "resource_unavailable"
    assert outcome["status"]["state"] == "paused"


def test_stop_event_honors_pause_without_another_provider_call(tmp_path):
    stop = Event()
    calls = []

    def runner(plan):
        calls.append(plan)
        stop.set()
        return completed()

    controller = ResearchController(tmp_path, execution_enabled=True, planner=lambda _: candidate(), runner=runner)
    outcome = ResearchLoop(controller, execution_enabled=True).run(max_cycles=10, stop=stop)
    assert outcome["cycles"] == len(calls) == 1
    assert outcome["reason"] == "stop_requested" and outcome["status"]["state"] == "paused"


def test_failure_stops_loop_and_preserves_reported_cost(tmp_path):
    def planner(_):
        raise ProviderFailure("fixture_provider_failed", consumed_tokens=17, cleanup_verified=True)

    controller = ResearchController(tmp_path, execution_enabled=True, planner=planner, runner=lambda _: completed())
    outcome = ResearchLoop(controller, execution_enabled=True).run(max_cycles=10)
    assert outcome["cycles"] == 1 and outcome["status"]["state"] == "blocked"
    assert outcome["status"]["tokens_used"] == 17
    with sqlite3.connect(controller.path) as db:
        assert db.execute("SELECT consumed_tokens,usage_status FROM usage_ledger").fetchall() == [(17, "reported")]
    event = outcome["status"]["events"][-1]
    assert event["details"]["provider_code"] == "fixture_provider_failed"
    assert event["details"]["cleanup_verified"] is True


def test_runner_failure_retains_known_cost_and_cleanup_without_fake_metrics(tmp_path):
    def runner(_):
        raise ProviderFailure("fixture_runner_failed", consumed_tokens=23, cleanup_verified=True)

    controller = ResearchController(tmp_path, execution_enabled=True, planner=lambda _: candidate(), runner=runner)
    outcome = ResearchLoop(controller, execution_enabled=True).run(max_cycles=2)
    assert outcome["status"]["tokens_used"] == 25 and outcome["status"]["completed_count"] == 0
    with sqlite3.connect(controller.path) as db:
        result = json.loads(db.execute("SELECT result FROM experiments").fetchone()[0])
    assert result["consumed_tokens"] == 23 and result["cleanup_verified"] is True
    assert "metrics" not in result


def test_loop_duplicate_and_invalid_bound_do_not_call_a_provider(tmp_path):
    calls = []
    controller = ResearchController(tmp_path, execution_enabled=True, planner=lambda _: calls.append(1), runner=lambda _: completed())
    loop = ResearchLoop(controller, execution_enabled=True)
    with pytest.raises(ValueError):
        loop.run(max_cycles=True)
    loop._lock.acquire()
    try:
        assert loop.run(max_cycles=1)["reason"] == "loop_already_active"
    finally:
        loop._lock.release()
    assert calls == []


def assembled_scope():
    from mnc_harness.planning import PlanningReference, PlanningScope

    fingerprint = lambda value: hashlib.sha256(value.encode()).hexdigest()
    return PlanningScope(data_fingerprint=fingerprint("synthetic-dev-data"),
                         evaluation_contract_fingerprint=fingerprint("synthetic-evaluation"),
                         implementation_fingerprint=fingerprint("synthetic-implementation"),
                         transport_fingerprint=fingerprint("explicit-stub-transport"),
                         evidence=(PlanningReference(id="fixture-evidence", summary="Synthetic failure analysis only."),),
                         new_inputs=(PlanningReference(id="fixture-input", summary="Synthetic DEV inputs only."),))


class ExplicitPlanningTransport:
    fingerprint = hashlib.sha256(b"explicit-stub-transport").hexdigest()

    def __init__(self):
        self.calls = []

    def __call__(self, request):
        self.calls.append(request)
        index = len(self.calls)
        proposal = {"name": f"합성 계획 {index}", "hypothesis": "모의 실패의 개선을 비교한다.",
                    "evidence_ids": ["fixture-evidence"], "new_input_ids": ["fixture-input"],
                    "method": {"description": f"시험 전용 방법 {index}",
                               "change_steps": [f"합성 후보 {index}를 등록한다."],
                               "validation_steps": ["고정된 합성 평가를 확인한다."],
                               "expected_outcome": "단위검사 연결만 확인한다."}}
        return {"schema_version": 1, "ok": True, "proposal": proposal,
                "usage": {"input_tokens": 100, "cached_input_tokens": 80,
                          "output_tokens": 20, "reasoning_output_tokens": None},
                "cleanup_verified": True, "error_code": None, "receipt_path": None}


def test_assembled_paused_runtime_never_calls_ai_or_creates_planner_ledger(tmp_path):
    transport = ExplicitPlanningTransport()
    runtime = create_research_runtime(tmp_path, scope=assembled_scope(), transport=transport)
    with pytest.raises(ExecutionPaused):
        runtime.loop.run(max_cycles=1)
    assert runtime.controller.status()["state"] == "paused" and transport.calls == []
    assert runtime.controller.planner.status()["request_count"] == 0
    assert not (tmp_path / "planning").exists()


def test_missing_experiment_runner_blocks_before_paid_planning(tmp_path):
    transport = ExplicitPlanningTransport()
    runtime = create_research_runtime(tmp_path, scope=assembled_scope(), transport=transport,
                                      execution_policy=ExecutionPolicy(research_enabled=True))
    outcome = runtime.loop.run(max_cycles=1)
    assert outcome["reason"] == "runner_not_connected"
    assert transport.calls == [] and runtime.controller.planner.status()["request_count"] == 0


def test_assembled_stub_planning_runs_three_new_plans_and_resolves_method_contents(tmp_path):
    transport = ExplicitPlanningTransport()
    methods = []

    def runner(plan):
        methods.append(runtime.controller.planner.resolve(plan).method.description)
        return completed()

    runtime = create_research_runtime(tmp_path, scope=assembled_scope(), transport=transport,
                                      experiment_runner=runner,
                                      execution_policy=ExecutionPolicy(research_enabled=True))
    outcome = runtime.loop.run(max_cycles=3)
    assert outcome["status"]["completed_count"] == len(methods) == len(transport.calls) == 3
    assert len(set(methods)) == 3
    assert outcome["status"]["tokens_used"] == runtime.controller.planner.status()["reported_tokens"] == 360
    assert "fixture-evidence" in transport.calls[0]["prompt"]


def test_research_factory_rejects_lab_and_transport_drift_without_files(tmp_path):
    transport = ExplicitPlanningTransport()
    with pytest.raises(ValueError, match="lab_executor_not_connected"):
        create_research_runtime(tmp_path, scope=assembled_scope(), transport=transport,
                                 execution_policy=ExecutionPolicy(lab_enabled=True))
    assert not tmp_path.joinpath("controller").exists()
    transport.fingerprint = "different-fixture"
    with pytest.raises(ValueError, match="trusted scope"):
        create_research_runtime(tmp_path, scope=assembled_scope(), transport=transport)


def test_product_api_refuses_a_differently_enabled_research_controller(tmp_path):
    from mnc_harness.api import create_app

    controller = ResearchController(tmp_path / "controller", execution_enabled=True)
    with pytest.raises(ValueError, match="execution policies differ"):
        create_app(tmp_path / "product", research_controller=controller)
    assert not (tmp_path / "product").exists()
