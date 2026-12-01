"""Actual owned Windows stdlib fixture processes only; no AI/model/lab."""

import json
import os
from threading import Thread
import time
from types import SimpleNamespace

import pytest

from mnc_harness.cancellable_process_runner import CancellableCpuWorkerExecutor
from mnc_harness.process_runner import WorkerExecutionError
from mnc_harness.research_cancellation import OwnedCancellationScope
from test_process_runner import fake_worker, assert_stopped


def assembled(tmp_path, fake_worker, **configuration):
    scope = OwnedCancellationScope(tmp_path / 'scope', explicit_fixture=True)
    run = CancellableCpuWorkerExecutor(tmp_path / 'workers', cancellation_scope=scope,
        cancellation_role='planner', execution_enabled=configuration.pop('execution_enabled', True),
        worker_module='fake_cpu_worker', module_search_paths=(fake_worker,), timeout_seconds=10,
        memory_limit_mb=256, **configuration)
    for role in ('codegen', 'runtime'):
        scope.register_adapter(role, SimpleNamespace(cancellation_scope=scope, cancellation_role=role,
            cancellation_mechanism='explicit_fixture'))
    scope.bind_controller(SimpleNamespace(planner=object(), runner=object()))
    scope.begin_run('1' * 32)
    return scope, run


def evidence(run):
    return json.loads(run.last_receipt_path.read_bytes())


def wait_for_marker(marker, worker):
    deadline = time.monotonic() + 3
    while not marker.exists() and worker.is_alive() and time.monotonic() < deadline:time.sleep(.01)
    assert marker.is_file(), 'owned fixture did not reach its descendant marker'


def test_disabled_executor_never_reserves_or_starts_os_resource(tmp_path, fake_worker, monkeypatch):
    scope, run = assembled(tmp_path, fake_worker, execution_enabled=False)
    monkeypatch.setattr('mnc_harness.cancellable_process_runner._WindowsJob', lambda: pytest.fail('process started'))
    with pytest.raises(WorkerExecutionError, match='execution_disabled'):run({}, {})
    assert scope._resources == [] and not run.runtime_root.exists()


@pytest.mark.skipif(os.name != 'nt', reason='private Windows Job required')
def test_live_cancel_terminates_only_owned_job_and_descendant_with_verified_receipt(tmp_path, fake_worker):
    scope, run = assembled(tmp_path, fake_worker)
    marker = tmp_path / 'owned_descendant.txt';errors = []
    def execute():
        try:run({'action': 'timeout_descendant', 'owned_pid_marker': str(marker)}, {})
        except BaseException as error:errors.append(error)
    worker = Thread(target=execute, daemon=False);worker.start();wait_for_marker(marker, worker)
    started = time.monotonic();scope.request_cancel('1' * 32, 'cancel');elapsed = time.monotonic() - started
    worker.join(3)
    assert elapsed < .25 and not worker.is_alive()
    assert len(errors) == 1 and isinstance(errors[0], WorkerExecutionError)
    value = evidence(run)
    assert value['cancellation_requested'] is True and value['process_group'] == 'private_windows_job'
    assert value['job_assigned_before_resume'] is True and value['breakaway_allowed'] is False
    assert value['cleanup_verified'] is True and value['payload_cleanup_verified'] is True
    assert type(value['remaining_processes']) is int and value['remaining_processes'] == 0
    assert_stopped(value['pid']);assert_stopped(int(marker.read_text()))
    assert [p.name for p in run.last_receipt_path.parent.iterdir()] == ['receipt.json']
    receipt = scope.cleanup_receipt('1' * 32)
    assert receipt.cleanup_verified is True and receipt.remaining_owned_resources == 0
    assert scope._resources[0].receipt_sha256 is not None
    with pytest.raises(WorkerExecutionError, match='before_resource_start'):run({}, {})


@pytest.mark.skipif(os.name != 'nt', reason='private Windows Job required')
def test_cancel_raced_with_suspended_start_never_resumes_worker(tmp_path, fake_worker, monkeypatch):
    from mnc_harness.cancellable_process_runner import _WindowsJob
    scope, run = assembled(tmp_path, fake_worker)
    marker = tmp_path / 'must_not_execute.txt'
    original = _WindowsJob.start
    def cancelled_start(child, *args, **kwargs):
        original(child, *args, **kwargs)
        scope.request_cancel('1' * 32, 'pause')
    monkeypatch.setattr(_WindowsJob, 'start', cancelled_start)
    with pytest.raises(WorkerExecutionError, match='before_resource_start'):
        run({'action': 'timeout_descendant', 'owned_pid_marker': str(marker)}, {})
    assert not marker.exists()
    value = evidence(run)
    assert value['job_assigned_before_resume'] is True and value['cleanup_verified'] is True
    assert value['remaining_processes'] == 0 and value['payload_cleanup_verified'] is True
    assert scope.cleanup_receipt('1' * 32).cleanup_verified is True
    assert_stopped(value['pid'])


@pytest.mark.skipif(os.name != 'nt', reason='private Windows Job required')
def test_success_preserves_base_environment_usage_and_cleanup_contract(tmp_path, fake_worker):
    scope, run = assembled(tmp_path, fake_worker)
    result = run({}, {'value': 42})
    assert result['value'] == 42 and result['cuda_visible_devices'] == '-1'
    assert result['threads'] == '4' and result['bytecode_disabled'] is True
    assert scope.cleanup_receipt('1' * 32).cleanup_verified is True
    assert evidence(run)['request_sha256'] == scope._resources[0].request_sha256
    with pytest.raises(WorkerExecutionError, match='worker_failed'):run({'action': 'usagefail'}, {})
    assert evidence(run)['observed_usage']['input_tokens'] == 100
    assert scope.cleanup_receipt('1' * 32).cleanup_verified is True


@pytest.mark.skipif(os.name != 'nt', reason='private Windows Job required')
def test_changed_actual_final_receipt_cannot_return_success_or_start_next_phase(tmp_path, fake_worker, monkeypatch):
    scope, run = assembled(tmp_path, fake_worker)
    original = run._run_owned
    def change_receipt(*args):
        result = original(*args)
        value = evidence(run);value['remaining_processes'] = 1
        run.last_receipt_path.write_text(json.dumps(value), encoding='utf-8')
        return result
    monkeypatch.setattr(run, '_run_owned', change_receipt)
    with pytest.raises(WorkerExecutionError, match='cleanup_unverified'):run({}, {})
    assert scope.cleanup_receipt('1' * 32).cleanup_verified is None
    with pytest.raises(WorkerExecutionError, match='prior_cleanup_unverified'):run({}, {})


@pytest.mark.skipif(os.name != 'nt', reason='private Windows Job required')
def test_research_service_cancel_reaches_actual_owned_planner_process(tmp_path, fake_worker):
    from mnc_harness.research import ResearchController
    from mnc_harness.research_runtime import ResearchLoop
    from mnc_harness.research_service import ResearchService
    scope = OwnedCancellationScope(tmp_path / 'scope', explicit_fixture=True)
    run = CancellableCpuWorkerExecutor(tmp_path / 'workers', cancellation_scope=scope,
        cancellation_role='planner', execution_enabled=True, worker_module='fake_cpu_worker',
        module_search_paths=(fake_worker,), timeout_seconds=10, memory_limit_mb=256)
    for role in ('codegen', 'runtime'):
        scope.register_adapter(role, SimpleNamespace(cancellation_scope=scope, cancellation_role=role,
            cancellation_mechanism='explicit_fixture'))
    marker = tmp_path / 'service-owned-child.txt'
    def planner(context):
        run({'action': 'timeout_descendant', 'owned_pid_marker': str(marker)}, {})
        pytest.fail('cancelled planner continued')
    controller = ResearchController(tmp_path / 'controller', execution_enabled=True, planner=planner,
        runner=lambda plan: pytest.fail('runner called after cancellation'))
    scope.bind_controller(controller)
    service = ResearchService(controller, ResearchLoop(controller, execution_enabled=True),
        cancellation=scope, max_cycles=1, join_timeout_seconds=3)
    try:
        service.start()
        wait_for_marker(marker, service._thread)
        service.stop('cancel')
        assert service.status()['service']['worker_alive'] is False
        assert scope.cleanup_receipt(service._run_id).cleanup_verified is True
        assert_stopped(evidence(run)['pid']);assert_stopped(int(marker.read_text()))
    finally:
        service.shutdown()
