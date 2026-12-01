"""Controller tests use explicit in-memory callbacks, never models or workers."""

from dataclasses import replace
import json
import sqlite3

import pytest

from mnc_harness.research import (
    CandidatePlan, ExecutionPaused, ExperimentResult, ResearchController,
)


def plan(**changes):
    base = CandidatePlan(
        name="시험용 계획", hypothesis="시험용 관찰에서 선택한 방법을 비교한다.",
        evidence=("fixture://failure-analysis/1",),
        new_inputs=("fixture://development-inputs",),
        method_fingerprint="method-content-a",
        implementation_fingerprint="implementation-content-a",
        data_fingerprint="development-data-content-a",
        evaluation_contract_fingerprint="evaluation-content-a", consumed_tokens=3,
    )
    return replace(base, **changes)


def result(**changes):
    base = ExperimentResult(
        status="completed", consumed_tokens=5, cleanup_verified=True,
        metrics={"TP": 8, "FN": 2, "FP": 1, "TN": 9},
    )
    return replace(base, **changes)


class FixturePlanner:
    def __init__(self, *plans):
        self.plans = iter(plans)
        self.contexts = []

    def __call__(self, context):
        self.contexts.append(context)
        return next(self.plans)


class FixtureRunner:
    def __init__(self, *outcomes):
        self.outcomes = iter(outcomes)
        self.calls = []

    def __call__(self, candidate):
        self.calls.append(candidate)
        return next(self.outcomes)


def controller(tmp_path, plans=None, outcomes=None):
    planner = FixturePlanner(*(plans if plans is not None else [plan()]))
    runner = FixtureRunner(*(outcomes if outcomes is not None else [result()]))
    return ResearchController(tmp_path, execution_enabled=True,
                              planner=planner, runner=runner), planner, runner


def test_default_is_paused_and_does_not_call_adapters(tmp_path):
    planner, runner = FixturePlanner(plan()), FixtureRunner(result())
    subject = ResearchController(tmp_path, planner=planner, runner=runner)
    assert subject.status()["state"] == "paused"
    for call in (subject.cycle, lambda: subject.control("start")):
        with pytest.raises(ExecutionPaused):
            call()
    assert planner.contexts == runner.calls == []
    assert subject.status()["tokens_used"] == 0


@pytest.mark.parametrize("missing,reason", [
    ("planner", "planner_not_connected"), ("runner", "runner_not_connected"),
])
def test_disconnected_provider_is_an_explicit_block(tmp_path, missing, reason):
    subject = ResearchController(
        tmp_path, execution_enabled=True,
        planner=None if missing == "planner" else FixturePlanner(plan()),
        runner=None if missing == "runner" else FixtureRunner(result()),
    )
    status = subject.cycle()
    assert status["state"] == "blocked"
    assert status["reason"] == reason
    assert status["experiment_count"] == status["tokens_used"] == 0


def test_one_cycle_has_atomic_history_and_actual_reported_usage(tmp_path):
    subject, planner, runner = controller(tmp_path)
    status = subject.step()
    assert status["state"] == "idle"
    assert status["experiment_count"] == status["completed_count"] == 1
    assert status["tokens_used"] == 8
    metrics = status["best_metrics"]["candidates"][0]["metrics"]
    assert metrics["recall"] == .8
    assert metrics["false_positive_rate"] == .1
    assert [event["code"] for event in status["events"]] == [
        "plan_accepted", "experiment_started", "completed",
    ]
    assert len(planner.contexts) == len(runner.calls) == 1
    restarted = ResearchController(tmp_path)
    assert restarted.status()["tokens_used"] == 8
    assert restarted.status()["completed_count"] == 1


@pytest.mark.parametrize("first_result", [
    result(), result(status="failed", metrics=None, failure_fingerprint="fixture-error-a"),
])
def test_completed_and_failed_candidate_cannot_rerun_under_a_new_name(tmp_path, first_result):
    subject, _, first_runner = controller(tmp_path, outcomes=[first_result])
    subject.cycle()
    renamed = plan(name="renamed experiment", new_inputs=("fixture://alias-name",),
                   hypothesis="다른 표현", evidence=("fixture://different-explanation",))
    second_planner, second_runner = FixturePlanner(renamed), FixtureRunner(result())
    restarted = ResearchController(tmp_path, execution_enabled=True,
                                   planner=second_planner, runner=second_runner)
    status = restarted.cycle()
    assert status["reason"] == "duplicate_experiment"
    assert status["experiment_count"] == 1
    assert len(first_runner.calls) == 1 and second_runner.calls == []
    assert status["tokens_used"] == 11  # The second planner did report real usage.


def test_new_evidenced_method_continues_after_two_poor_results(tmp_path):
    plans = [plan(method_fingerprint=f"method-{i}", evidence=(f"fixture://analysis/{i}",))
             for i in range(3)]
    poor = result(metrics={"tp": 0, "fn": 10, "fp": 10, "tn": 0})
    subject, planner, runner = controller(tmp_path, plans, [poor, poor, result()])
    for _ in range(3):
        assert subject.cycle()["state"] == "idle"
    assert subject.status()["completed_count"] == len(runner.calls) == 3
    assert len(planner.contexts[2]["prior_experiments"]) == 2
    assert planner.contexts[2]["evaluation_contract_fingerprint"] == "evaluation-content-a"
    assert "passed" not in subject.status()["best_metrics"]


@pytest.mark.parametrize("role", ["TEST", "qualification", "CALIBRATION", "TRAIN"])
def test_only_development_evaluation_may_enter_the_improvement_cycle(tmp_path, role):
    subject, _, runner = controller(tmp_path, [plan(split_role=role)])
    status = subject.cycle()
    assert status["reason"] == "protected_evaluation_split"
    assert runner.calls == []
    assert status["tokens_used"] == 3


def test_evaluation_contract_cannot_be_changed_by_the_planner(tmp_path):
    subject, _, runner = controller(tmp_path, [plan(), plan(
        method_fingerprint="new-method", evaluation_contract_fingerprint="easier-contract")])
    subject.cycle()
    status = subject.cycle()
    assert status["reason"] == "protected_evaluation_contract"
    assert len(runner.calls) == 1


@pytest.mark.parametrize("tokens,reason", [
    (None, "planner_usage_unknown"), (-1, "invalid_token_usage"),
    (True, "invalid_token_usage"), (1.5, "invalid_token_usage"),
])
def test_unknown_or_invalid_planner_usage_is_not_replaced_with_zero(tmp_path, tokens, reason):
    subject, _, runner = controller(tmp_path, [plan(consumed_tokens=tokens)])
    status = subject.cycle()
    assert status["state"] == "blocked" and status["reason"] == reason
    assert runner.calls == []
    with sqlite3.connect(subject.path) as db:
        row = db.execute("SELECT consumed_tokens,usage_status FROM usage_ledger").fetchone()
    assert row == (None, "unknown" if tokens is None else "invalid")


@pytest.mark.parametrize("tokens,reason", [
    (None, "runner_usage_unknown"), (-3, "invalid_token_usage"),
])
def test_unknown_or_invalid_runner_usage_persists_failure_and_stops(tmp_path, tokens, reason):
    subject, _, _ = controller(tmp_path, outcomes=[result(consumed_tokens=tokens)])
    status = subject.cycle()
    assert status["state"] == "blocked" and status["reason"] == reason
    assert status["tokens_used"] == 3
    assert status["experiment_count"] == 1 and status["completed_count"] == 0
    restarted = ResearchController(tmp_path, execution_enabled=True,
                                   planner=FixturePlanner(plan(method_fingerprint="other")),
                                   runner=FixtureRunner(result()))
    restarted.control("pause")
    assert restarted.control("start")["reason"] == reason
    assert restarted.cycle()["experiment_count"] == 1


def test_unverified_cleanup_is_a_persistent_safety_hold(tmp_path):
    subject, _, runner = controller(tmp_path, outcomes=[result(cleanup_verified=False)])
    status = subject.cycle()
    assert status["reason"] == "cleanup_unverified"
    assert status["completed_count"] == 0 and status["tokens_used"] == 8
    subject.control("pause")
    assert subject.control("start")["reason"] == "cleanup_unverified"
    subject.cycle()
    assert len(runner.calls) == 1


def test_user_pause_is_persistent_and_does_not_reset_progress(tmp_path):
    subject, _, _ = controller(tmp_path)
    subject.cycle()
    subject.control("pause")
    restarted, planner, runner = controller(tmp_path, [plan(method_fingerprint="new")])
    assert restarted.status()["state"] == "paused"
    with pytest.raises(ExecutionPaused):
        restarted.cycle()
    assert planner.contexts == runner.calls == []
    assert restarted.status()["tokens_used"] == 8
    restarted.control("start")
    assert restarted.cycle()["completed_count"] == 2


def test_pause_during_planning_keeps_plan_and_resumes_without_replanning(tmp_path):
    runner = FixtureRunner(result())
    calls = []
    def pause_planner(context):
        calls.append(context)
        subject.control("pause")
        return plan()
    subject = ResearchController(tmp_path, execution_enabled=True,
                                 planner=pause_planner, runner=runner)
    status = subject.cycle()
    assert status["state"] == "paused"
    assert "pending_plan" in status and runner.calls == []
    subject.control("start")
    status = subject.cycle()
    assert status["completed_count"] == len(calls) == len(runner.calls) == 1
    assert status["tokens_used"] == 8


def test_another_controller_cannot_start_a_concurrent_iteration(tmp_path):
    observer_planner, observer_runner = FixturePlanner(plan()), FixtureRunner(result())
    observer = ResearchController(tmp_path, execution_enabled=True,
                                  planner=observer_planner, runner=observer_runner)
    def occupied_runner(candidate):
        assert observer.control("start")["state"] == "running"
        assert observer.cycle()["state"] == "running"
        assert observer_planner.contexts == observer_runner.calls == []
        return result()
    subject = ResearchController(tmp_path, execution_enabled=True,
                                 planner=FixturePlanner(plan()), runner=occupied_runner)
    assert subject.cycle()["completed_count"] == 1
    with sqlite3.connect(subject.path) as db:
        assert db.execute("SELECT lease_owner FROM controller").fetchone()[0] is None


def test_runner_exception_preserves_failure_without_recording_exception_text(tmp_path):
    def broken_runner(candidate):
        raise RuntimeError("sensitive exception details must not enter the ledger")
    subject = ResearchController(tmp_path, execution_enabled=True,
                                 planner=FixturePlanner(plan()), runner=broken_runner)
    assert subject.cycle()["reason"] == "runner_exception"
    with sqlite3.connect(subject.path) as db:
        saved = db.execute("SELECT result FROM experiments").fetchone()[0]
    assert "RuntimeError" in saved and "sensitive" not in saved


@pytest.mark.parametrize("metrics", [
    {"tp": -1, "fn": 1, "fp": 0, "tn": 2},
    {"tp": 1, "fn": 1, "fp": 0, "tn": 2, "mean_iou": float("nan")},
    {"tp": 1, "fn": 1, "fp": 0},
])
def test_invalid_metric_results_never_become_completed(tmp_path, metrics):
    subject, _, _ = controller(tmp_path, outcomes=[result(metrics=metrics)])
    status = subject.cycle()
    assert status["reason"] == "invalid_result_metrics"
    assert status["completed_count"] == 0 and status["tokens_used"] == 8


def test_empty_denominator_stays_undefined_and_never_claims_a_pass(tmp_path):
    subject, _, _ = controller(tmp_path, outcomes=[result(
        metrics={"tp": 0, "fn": 0, "fp": 0, "tn": 0})])
    status = subject.cycle()
    metrics = status["best_metrics"]["candidates"][0]["metrics"]
    assert metrics["recall"] is metrics["false_positive_rate"] is None
    assert "passed" not in status and "qualified" not in status


def test_planner_context_is_bounded_without_truncating_the_ledger(tmp_path):
    plans = [plan(method_fingerprint=f"bounded-method-{i:02d}") for i in range(36)]
    subject, planner, runner = controller(tmp_path, plans, [result()] * len(plans))
    for _ in plans:
        subject.cycle()
    early, late = planner.contexts[18], planner.contexts[35]
    assert late["experiment_count"] == late["completed_count"] == 35
    assert late["tokens_used"] == 35 * 8
    assert len(late["prior_experiments"]) == len(late["events"]) == 12
    assert len(late["best_metrics"]["candidates"]) == 12
    assert [item["experiment_id"] for item in late["prior_experiments"]] == list(range(24, 36))
    assert late["context_window"] == {
        "limit_per_section": 12,
        "prior_experiments": {"total": 35, "included": 12, "omitted": 23},
        "events": {"total": 105, "included": 12, "omitted": 93},
        "best_candidates": {"total": 35, "included": 12, "omitted": 23},
    }
    assert late["ledger"] == {
        "storage": "sqlite", "path": str(subject.path),
        "experiment_records": 35, "usage_records": 70,
        "reported_tokens": 35 * 8, "unknown_usage_records": 0,
        "invalid_usage_records": 0,
    }
    # Count/date digit growth may add a few bytes; historical rows add no payload.
    assert abs(len(json.dumps(late)) - len(json.dumps(early))) < 512
    status = subject.status()
    assert status["completed_count"] == status["experiment_count"] == 36
    assert status["tokens_used"] == 36 * 8
    assert len(status["best_metrics"]["candidates"]) == 36
    assert len(status["events"]) == 50  # The API's existing window stays unchanged.
    with sqlite3.connect(subject.path) as db:
        assert db.execute("SELECT COUNT(*) FROM experiments").fetchone()[0] == 36
        assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 108
        assert db.execute("SELECT COUNT(*) FROM usage_ledger").fetchone()[0] == 72

    # The first experiment is outside the context window, but remains protected.
    renamed = replace(plans[0], name="renamed old experiment",
                      new_inputs=("fixture://renamed-alias",))
    fresh_planner, fresh_runner = FixturePlanner(renamed), FixtureRunner(result())
    restarted = ResearchController(tmp_path, execution_enabled=True,
                                   planner=fresh_planner, runner=fresh_runner)
    blocked = restarted.cycle()
    assert blocked["reason"] == "duplicate_experiment"
    assert fresh_runner.calls == [] and len(runner.calls) == 36
    assert blocked["completed_count"] == blocked["experiment_count"] == 36
    assert blocked["tokens_used"] == 36 * 8 + 3
    assert fresh_planner.contexts[0]["ledger"]["experiment_records"] == 36
