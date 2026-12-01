"""Scope admission/receipt contracts only; no AI, model, GPU, or network."""

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness.process_runner import WorkerExecutionError
from mnc_harness.research_cancellation import OwnedCancellationScope


def fixture_scope(tmp_path, *, explicit=True):
    scope = OwnedCancellationScope(tmp_path / 'audit', explicit_fixture=explicit, cleanup_wait_seconds=0)
    for role in ('planner', 'codegen', 'runtime'):
        scope.register_adapter(role, SimpleNamespace(cancellation_scope=scope, cancellation_role=role,
            cancellation_mechanism='explicit_fixture', cancellation_configuration=lambda: {'fixture': True}))
    scope.bind_controller(SimpleNamespace(planner=object(), runner=object()))
    return scope


def reserve(scope, role='planner'):
    return scope.reserve(role, request_sha256='a' * 64, manifest_sha256='b' * 64)


def test_default_graph_rejects_opaque_provider_even_with_three_registered_roles(tmp_path):
    scope = fixture_scope(tmp_path, explicit=False)
    assert scope.readiness()['ready'] is False
    with pytest.raises(ValueError, match='run_not_ready'):scope.begin_run('1' * 32)
    assert not scope.audit_root.exists()


def test_incomplete_roles_and_late_registration_are_rejected(tmp_path):
    scope = OwnedCancellationScope(tmp_path / 'audit', explicit_fixture=True)
    scope.bind_controller(SimpleNamespace(planner=object(), runner=object()))
    assert scope.readiness()['ready'] is False
    with pytest.raises(ValueError, match='registration_invalid'):
        scope.register_adapter('planner', SimpleNamespace(cancellation_scope=scope, cancellation_role='planner'))


def test_event_closes_admission_but_cannot_prove_running_resource_cleanup(tmp_path):
    scope = fixture_scope(tmp_path);scope.begin_run('1' * 32)
    lease = reserve(scope);calls = []
    lease.set_canceller(lambda: calls.append('own-handle-only'))
    scope.request_cancel('1' * 32, 'pause')
    assert calls == ['own-handle-only'] and lease.cancelled
    with pytest.raises(WorkerExecutionError, match='before_resource_start'):reserve(scope)
    value = scope.cleanup_receipt('1' * 32)
    assert value.cleanup_verified is None and value.remaining_owned_resources == 1
    lease.finish(cleanup_verified=True, evidence_ref='explicit_fixture:real_owner_finished')
    value = scope.cleanup_receipt('1' * 32)
    assert value.cleanup_verified is True and value.remaining_owned_resources == 0
    data = json.loads(scope.audit_root.joinpath('1' * 32 + '.json').read_bytes())
    assert data['cancel_requested'] is True and data['resources'][0]['finished'] is True


def test_cancel_before_callback_binding_is_delivered_immediately_without_start(tmp_path):
    scope = fixture_scope(tmp_path);scope.begin_run('1' * 32)
    lease = reserve(scope);scope.request_cancel('1' * 32, 'cancel');calls = []
    lease.set_canceller(lambda: calls.append('cancelled-before-os-start'))
    assert calls == ['cancelled-before-os-start']
    with pytest.raises(WorkerExecutionError):lease.raise_if_cancelled()


@pytest.mark.parametrize('cleanup', [None, False])
def test_same_run_and_next_run_cannot_advance_after_unknown_or_false_cleanup(tmp_path, cleanup):
    scope = fixture_scope(tmp_path);scope.begin_run('1' * 32)
    lease = reserve(scope);lease.finish(cleanup_verified=cleanup, evidence_ref='explicit_fixture:unverified')
    with pytest.raises(WorkerExecutionError, match='prior_cleanup_unverified'):reserve(scope, 'codegen')
    with pytest.raises(ValueError, match='prior_cleanup_unverified'):scope.begin_run('2' * 32)
    value = scope.cleanup_receipt('1' * 32)
    assert value.cleanup_verified is cleanup and value.remaining_owned_resources is None


def test_new_run_preserves_prior_resource_audit_and_forbids_run_id_reuse(tmp_path):
    scope = fixture_scope(tmp_path);scope.begin_run('1' * 32)
    lease = reserve(scope);lease.finish(cleanup_verified=True, evidence_ref='explicit_fixture:finished')
    scope.begin_run('2' * 32)
    assert list(scope._history) == ['1' * 32]
    with pytest.raises(ValueError, match='prior_cleanup_unverified'):scope.begin_run('1' * 32)
    with pytest.raises(ValueError, match='run_mismatch'):scope.request_cancel('1' * 32, 'cancel')


def test_changed_nested_callback_or_adapter_configuration_closes_readiness(tmp_path):
    scope = fixture_scope(tmp_path);scope.begin_run('1' * 32)
    scope.controller.runner = object()
    assert scope.readiness()['ready'] is False
    with pytest.raises(WorkerExecutionError, match='wiring_changed'):reserve(scope)


@pytest.mark.parametrize('path_kind', ['wrong_root', 'wrong_receipt', 'dot_alias'])
def test_resource_binding_only_accepts_canonical_uuid_child_and_exact_receipt(tmp_path, path_kind):
    scope = fixture_scope(tmp_path);scope.begin_run('1' * 32);lease = reserve(scope)
    run_id = str(uuid4());root = tmp_path / 'owned';owned = root / run_id
    receipt = owned / 'receipt.json'
    if path_kind == 'wrong_root':owned = tmp_path / 'other' / run_id;receipt = owned / 'receipt.json'
    if path_kind == 'wrong_receipt':receipt = owned / 'result.json'
    if path_kind == 'dot_alias':owned = root / '..' / 'owned' / run_id;receipt = owned / 'receipt.json'
    with pytest.raises(ValueError):lease.bind_receipt(run_id, owned, receipt, runtime_root=root)


def test_production_true_without_bound_receipt_and_sha_is_downgraded(tmp_path):
    scope = fixture_scope(tmp_path);scope.begin_run('1' * 32);lease = reserve(scope)
    scope.explicit_fixture = False  # Exercise receipt rule, never ready a production graph.
    lease.finish(cleanup_verified=True, evidence_ref='untrusted-assertion')
    assert lease.cleanup_verified is None


def test_callback_failure_is_recorded_without_claiming_cleanup(tmp_path):
    scope = fixture_scope(tmp_path);scope.begin_run('1' * 32);lease = reserve(scope)
    def failed():raise OSError('private data is never included')
    lease.set_canceller(failed);scope.request_cancel('1' * 32, 'shutdown')
    receipt = scope.cleanup_receipt('1' * 32)
    assert receipt.cleanup_verified is None
    assert lease.cancel_callback_error == 'OSError'
    assert 'private data' not in scope.audit_root.joinpath('1' * 32 + '.json').read_text()


@pytest.mark.parametrize('change', ['planner_executor', 'builder', 'validator', 'trainer', 'mapping_readiness', 'transport_swap'])
def test_production_graph_requires_exact_every_nested_resource_before_planner(tmp_path, monkeypatch, change):
    """Object construction alone, no provider methods, subprocesses or model imports."""
    from mnc_harness.planning import CodexPlanningProvider
    from mnc_harness.codex_transport import CodexCliTransport
    from mnc_harness.coding import CodexCandidateBuilder
    from mnc_harness.experiments import ExperimentPipeline
    from mnc_harness.candidate_runtime import CandidateCpuRuntime
    from mnc_harness.cancellable_process_runner import CancellableCpuWorkerExecutor
    from mnc_harness.cancellable_wsl import CancellableWslBubblewrapExecutor
    scope = OwnedCancellationScope(tmp_path / 'audit')
    executors = {role: CancellableCpuWorkerExecutor(tmp_path / role,
        cancellation_scope=scope, cancellation_role=role) for role in ('planner', 'codegen')}
    provider = CancellableWslBubblewrapExecutor(cancellation_scope=scope, distribution='Ubuntu-24.04',
        bubblewrap_path=tmp_path / 'bwrap', bubblewrap_sha256='a' * 64, supervisor_sha256='b' * 64,
        linux_python_sha256='c' * 64, seccomp_library_sha256='d' * 64, evidence_ref='explicit-static-graph-fixture')
    # The provider's real mapping gate is tested independently with complete
    # source-bound authorities. This fixture isolates the trusted graph test.
    monkeypatch.setattr(provider, 'readiness', lambda: {'ready': True})
    planner = object.__new__(CodexPlanningProvider)
    transport = object.__new__(CodexCliTransport);transport._executor = executors['planner'];planner.transport = transport
    builder = object.__new__(CodexCandidateBuilder)
    codegen = object.__new__(CodexCliTransport);codegen._executor = executors['codegen'];builder.transport = codegen
    runtime = object.__new__(CandidateCpuRuntime);runtime.isolating_executor = provider
    runner = object.__new__(ExperimentPipeline)
    runner.proposal_resolver = planner.resolve;runner.builder = builder
    runner.validator, runner.evaluator, runner.trainer = runtime.validator, runtime.evaluator, runtime.trainer
    runner.training_required = True
    scope.bind_controller(SimpleNamespace(planner=planner, runner=runner))
    assert scope.readiness()['all_nested_resources_registered'] is True
    if change == 'planner_executor':transport._executor = lambda *args: None
    elif change == 'builder':runner.builder = lambda *args: None
    elif change == 'validator':runner.validator = lambda *args: None
    elif change == 'trainer':runner.trainer = lambda *args: None
    elif change == 'mapping_readiness':monkeypatch.setattr(provider, 'readiness', lambda: {'ready': False})
    elif change == 'transport_swap':
        other = object.__new__(CodexCliTransport);other._executor = executors['planner'];planner.transport = other
    assert scope.readiness()['ready'] is False
    with pytest.raises(ValueError, match='run_not_ready'):scope.begin_run('1' * 32)
    assert not scope.audit_root.exists()
