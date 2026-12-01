"""Owned blocking fixture providers only; no AI, model, GPU or SSH invocation."""

import hashlib
import sqlite3
from threading import Event, enumerate as enumerate_threads
import time

from fastapi.testclient import TestClient
import pytest

from mnc_harness.api import create_app
from mnc_harness.model_port import ExecutionPolicy
from mnc_harness.research import CandidatePlan, ExperimentResult, ResearchController
from mnc_harness.research_runtime import ResearchLoop
from mnc_harness.research_service import (
    CancellationBoundary, CancellationReceipt, ResearchService, ResearchServiceUnavailable,
)


class BlockingFixture:
    def __init__(self):
        self.entered, self.release = Event(), Event()
        self.active = False
        self.calls = 0
        self.cancelled = False

    def readiness(self):
        return {"ready": True}

    def __call__(self, plan):
        self.calls += 1
        self.active = True
        self.entered.set()
        try:
            assert self.release.wait(3), "test must release its owned fixture"
            return ExperimentResult(status="failed" if self.cancelled else "completed", consumed_tokens=3,
                cleanup_verified=True, failure_fingerprint="fixture_cancelled" if self.cancelled else None,
                metrics=None if self.cancelled else {"tp": 1, "fn": 0, "fp": 0, "tn": 1})
        finally:
            self.active = False


class FixtureCancellation:
    boundary = CancellationBoundary(mechanism="explicit_fixture", evidence_ref="tests:blocking-owned-event-provider")
    fingerprint = hashlib.sha256(b"explicit fixture cancellation v1").hexdigest()

    def __init__(self, controller, runner):
        self.controller, self.runner = controller, runner
        self.run_id = None
        self.calls = []
        self.prove_cleanup = True
        self.cancel_releases = True

    def readiness(self):
        return {"ready": True}

    def begin_run(self, run_id):
        self.run_id = run_id
        self.runner.cancelled = False
        self.runner.release.clear()
        self.runner.entered.clear()

    def request_cancel(self, run_id, reason):
        assert run_id == self.run_id
        self.calls.append((run_id, reason))
        self.runner.cancelled = True
        if self.cancel_releases:
            self.runner.release.set()

    def cleanup_receipt(self, run_id):
        assert run_id == self.run_id
        return CancellationReceipt(run_id=run_id,
            cleanup_verified=True if self.prove_cleanup and not self.runner.active else None,
            remaining_owned_resources=0 if not self.runner.active else 1,
            evidence_ref="tests:fixture-owned-event-cleanup")


def assembled(tmp_path, *, enabled=True, max_cycles=1, timeout=.5):
    runner = BlockingFixture()
    calls = []
    def planner(context):
        calls.append(context)
        return CandidatePlan(name="합성 회차", hypothesis="서비스 검사", evidence=("fixture:evidence",),
            new_inputs=("fixture:input",), method_fingerprint=f"fixture-{len(calls)}",
            implementation_fingerprint="fixture-code", data_fingerprint="fixture-data",
            evaluation_contract_fingerprint="fixture-contract", consumed_tokens=2)
    controller = ResearchController(tmp_path, execution_enabled=enabled, planner=planner, runner=runner)
    loop = ResearchLoop(controller, execution_enabled=enabled)
    cancellation = FixtureCancellation(controller, runner)
    service = ResearchService(controller, loop, cancellation=cancellation, max_cycles=max_cycles,
                              join_timeout_seconds=timeout)
    return service, runner, cancellation, calls


def wait_finished(service):
    deadline = time.monotonic() + 2
    while service.status()["service"]["worker_alive"] and time.monotonic() < deadline:
        time.sleep(.01)
    assert not service.status()["service"]["worker_alive"]


def test_default_service_is_inert_and_missing_cancellation_never_calls_planner(tmp_path):
    service, runner, cancellation, calls = assembled(tmp_path, enabled=False)
    assert service.readiness()["reason"] == "execution_paused"
    assert runner.calls == 0 and calls == [] and service._thread is None
    with pytest.raises(ResearchServiceUnavailable):
        service.start()
    enabled = ResearchController(tmp_path / "other", execution_enabled=True,
                                  planner=lambda _: pytest.fail("AI called"), runner=runner)
    no_cancel = ResearchService(enabled, ResearchLoop(enabled, execution_enabled=True))
    assert no_cancel.readiness()["reason"] == "research_cancellation_not_connected"
    with pytest.raises(ResearchServiceUnavailable):
        no_cancel.start()
    assert no_cancel._thread is None


def test_api_start_dispatches_one_owned_worker_pause_cancels_and_resume_preserves_cost(tmp_path):
    service, runner, callback, calls = assembled(tmp_path / "research")
    app = create_app(tmp_path / "product", execution_policy=ExecutionPolicy(research_enabled=True),
                     research_service=service)
    with TestClient(app) as client:
        initial = client.get("/api/research/status").json()
        assert initial["service"]["controls"]["start"] is True
        started = client.post("/api/research/control", json={"action": "start"})
        assert started.status_code == 200 and runner.entered.wait(1)
        run_id = started.json()["service"]["run_id"]
        for _ in range(3):
            duplicate = client.post("/api/research/control", json={"action": "start"})
            assert duplicate.status_code == 200 and duplicate.json()["service"]["run_id"] == run_id
        assert runner.calls == len(calls) == 1
        assert sum(thread.name.startswith("mnc-research-") for thread in enumerate_threads()) == 1
        assert service._thread.daemon is False
        paused = client.post("/api/research/control", json={"action": "pause"})
        assert paused.status_code == 200
        status = paused.json()
        assert status["service"]["state"] == "paused" and status["service"]["cleanup_verified"] is True
        assert not status["service"]["worker_alive"] and not runner.active
        assert status["completed_count"] == 0 and status["tokens_used"] == 5
        assert callback.calls == [(run_id, "pause")]
        resumed = client.post("/api/research/control", json={"action": "resume"})
        assert resumed.status_code == 200 and resumed.json()["service"]["run_id"] != run_id
        assert runner.entered.wait(1)
        runner.release.set()
        wait_finished(service)
        finished = client.get("/api/research/status").json()
        assert finished["completed_count"] == 1 and finished["tokens_used"] == 10
        assert finished["experiment_count"] == 2
    assert not service.status()["service"]["worker_alive"]
    assert app.state.research_shutdown["service"]["closed"] is True


def test_app_shutdown_cancels_blocked_owned_provider_and_joins(tmp_path):
    service, runner, callback, _ = assembled(tmp_path / "research")
    app = create_app(tmp_path / "product", execution_policy=ExecutionPolicy(research_enabled=True),
                     research_service=service)
    with TestClient(app) as client:
        assert client.post("/api/research/control", json={"action": "start"}).status_code == 200
        assert runner.entered.wait(1) and runner.active
    assert not runner.active and not service._thread.is_alive()
    assert callback.calls[-1][1] == "shutdown"
    assert service.status()["service"]["cleanup_verified"] is True


def test_duplicate_service_instances_cannot_take_durable_owner(tmp_path):
    first, runner, _, calls = assembled(tmp_path)
    second = ResearchService(first.controller, ResearchLoop(first.controller, execution_enabled=True),
        cancellation=FixtureCancellation(first.controller, runner))
    try:
        first.start()
        assert runner.entered.wait(1)
        with pytest.raises(ResearchServiceUnavailable, match="research_reconciliation_required"):
            second.start()
        assert second.status()["service"]["reconciliation_required"] is True
        assert len(calls) == 1
    finally:
        first.stop()


def test_stale_persisted_service_and_controller_leases_are_not_stolen(tmp_path):
    service, runner, _, calls = assembled(tmp_path)
    with service.controller._db() as db:
        db.execute("UPDATE research_service SET owner='previous-owner',owner_pid=999,run_id=?,state='running' WHERE id=1", ("a" * 32,))
        db.execute("UPDATE controller SET lease_owner='previous-cycle' WHERE id=1")
    with pytest.raises(ResearchServiceUnavailable, match="research_reconciliation_required"):
        service.start()
    assert calls == [] and runner.calls == 0
    with sqlite3.connect(service.controller.path) as db:
        assert db.execute("SELECT lease_owner FROM controller").fetchone()[0] == "previous-cycle"


def test_unknown_cleanup_persists_hold_and_never_becomes_completed_or_restartable(tmp_path):
    service, runner, callback, _ = assembled(tmp_path)
    callback.prove_cleanup = False
    service.start()
    assert runner.entered.wait(1)
    with pytest.raises(ResearchServiceUnavailable, match="research_service_cleanup_unverified"):
        service.stop("cancel")
    assert not runner.active and not service._thread.is_alive()
    status = service.status()
    assert status["completed_count"] == 0 and status["service"]["state"] == "blocked"
    assert status["service"]["cleanup_verified"] is None
    with pytest.raises(ResearchServiceUnavailable):
        service.start()
    restarted = ResearchController(tmp_path, execution_enabled=True, planner=service.controller.planner, runner=runner)
    assert restarted.control("start")["reason"] == "research_service_cleanup_unverified"


def test_noncooperative_provider_is_tracked_after_bounded_join_and_never_claimed_clean(tmp_path):
    service, runner, callback, _ = assembled(tmp_path, timeout=.03)
    callback.cancel_releases = False
    try:
        service.start()
        assert runner.entered.wait(1)
        started = time.monotonic()
        with pytest.raises(ResearchServiceUnavailable, match="research_cancellation_timeout"):
            service.stop()
        assert time.monotonic() - started < .5
        assert service._thread.is_alive() and service._thread.daemon is False
        assert service.status()["service"]["cleanup_verified"] is None
        with pytest.raises(ResearchServiceUnavailable):
            # Duplicate active requests are idempotent; explicit readiness for
            # a stale persisted hold is exercised after the fixture is released.
            service.shutdown()
    finally:
        runner.release.set()
        wait_finished(service)
    assert service.status()["service"]["state"] == "blocked"


def test_enabled_api_without_owned_service_does_not_pretend_to_start(tmp_path):
    with TestClient(create_app(tmp_path, execution_policy=ExecutionPolicy(research_enabled=True))) as client:
        response = client.post("/api/research/control", json={"action": "start"})
        assert response.status_code == 423 and response.json()["detail"]["code"] == "research_service_not_connected"
        assert client.post("/api/research/control", json={"action": "start", "execution_enabled": True}).status_code == 422


def test_service_requires_same_controller_and_cancellation_identity(tmp_path):
    service, runner, callback, _ = assembled(tmp_path)
    other = ResearchController(tmp_path / "other")
    with pytest.raises(ValueError, match="research_service_controller_mismatch"):
        ResearchService(other, service.loop)
    with pytest.raises(ValueError, match="Research service and application controllers differ"):
        create_app(tmp_path / "product", research_service=service, research_controller=other)
    callback.controller = other
    assert not service.readiness()["ready"]


def test_paused_provider_and_failed_pure_preflight_block_before_any_planning(tmp_path):
    service, runner, _, calls = assembled(tmp_path)
    runner.execution_enabled = False
    with pytest.raises(ResearchServiceUnavailable, match="research_provider_not_ready"):
        service.start()
    assert calls == [] and runner.calls == 0
    service2, runner2, callback2, calls2 = assembled(tmp_path / "other")
    gated = ResearchService(service2.controller, service2.loop, cancellation=callback2,
                            readiness=lambda: {"ready": False})
    with pytest.raises(ResearchServiceUnavailable, match="research_provider_not_ready"):
        gated.start()
    assert calls2 == [] and runner2.calls == 0


def test_pause_during_real_blocking_planner_preserves_prepared_plan_and_usage(tmp_path):
    class BlockingPlanner(BlockingFixture):
        def __call__(self, context):
            self.calls += 1
            self.active = True
            self.entered.set()
            try:
                assert self.release.wait(3)
                return CandidatePlan(name="보존된 합성 계획", hypothesis="준비 회차 보존", evidence=("fixture:evidence",),
                    new_inputs=("fixture:input",), method_fingerprint="retained-method",
                    implementation_fingerprint="fixture-code", data_fingerprint="fixture-data",
                    evaluation_contract_fingerprint="fixture-contract", consumed_tokens=2)
            finally:
                self.active = False
    planner = BlockingPlanner()
    runner_calls = []
    def runner(plan):
        runner_calls.append(plan)
        return ExperimentResult(status="completed", consumed_tokens=3, cleanup_verified=True,
                                metrics={"tp": 1, "fn": 0, "fp": 0, "tn": 1})
    controller = ResearchController(tmp_path, execution_enabled=True, planner=planner, runner=runner)
    callback = FixtureCancellation(controller, planner)
    service = ResearchService(controller, ResearchLoop(controller, execution_enabled=True),
                               cancellation=callback, max_cycles=1)
    service.start()
    assert planner.entered.wait(1)
    paused = service.stop()
    assert planner.calls == 1 and runner_calls == [] and paused["tokens_used"] == 2
    assert paused["pending_plan"]["name"] == "보존된 합성 계획"
    service.start()
    wait_finished(service)
    assert planner.calls == len(runner_calls) == 1
    assert service.status()["tokens_used"] == 5 and service.status()["completed_count"] == 1


def test_clean_reassembly_preserves_cost_results_and_service_history(tmp_path):
    first, runner, _, _ = assembled(tmp_path)
    first.start()
    assert runner.entered.wait(1)
    runner.release.set()
    wait_finished(first)
    first.shutdown()
    controller = ResearchController(tmp_path, execution_enabled=True,
                                    planner=first.controller.planner, runner=runner)
    second = ResearchService(controller, ResearchLoop(controller, execution_enabled=True),
        cancellation=FixtureCancellation(controller, runner), max_cycles=1)
    restored = second.status()
    assert restored["tokens_used"] == 5 and restored["completed_count"] == 1
    assert restored["service"]["controls"]["start"] is True
    assert restored["service"]["events"]
    second.start()
    assert runner.entered.wait(1)
    cancelled = second.stop("cancel")
    assert cancelled["tokens_used"] == 10 and cancelled["completed_count"] == 1
    assert cancelled["experiment_count"] == 2
