"""Trusted cancellation admission for every nested research resource.

Construction is inert. An Event closes admission; only resource-specific final
receipts can prove cleanup. No callback waits for worker/process completion.
"""

from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import re
from threading import Condition, Event, RLock
import time
from uuid import UUID, uuid4

from .process_runner import WorkerExecutionError
from .research_service import CancellationBoundary, CancellationReceipt

_SHA = re.compile(r'[0-9a-f]{64}\Z')
_RUN = re.compile(r'[0-9a-f]{32}\Z')
ROLES = frozenset({'planner', 'codegen', 'runtime'})


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def _plain(path):
    path = Path(path).absolute()
    if path != Path(os.path.abspath(path)):
        raise ValueError('research_cancel_path_not_canonical')
    for parent in (path, *path.parents):
        if parent.is_symlink() or parent.exists() and getattr(parent.lstat(), 'st_file_attributes', 0) & 0x400:
            raise ValueError('research_cancel_path_alias')
    return path


class ResourceLease:
    """One parent-side admission, never given to candidate/AI output code."""
    def __init__(self, scope, role, request_sha256, manifest_sha256):
        self.scope, self.role = scope, role
        self.service_run_id, self.resource_id = scope._run_id, uuid4().hex
        self.request_sha256, self.manifest_sha256 = request_sha256, manifest_sha256
        self.canceller = None
        self.finished = False
        self.cleanup_verified = None
        self.evidence_ref = None
        self.receipt_sha256 = None
        self.binding = None
        self.cancel_callback_error = None

    @property
    def cancelled(self):
        return self.scope._cancel.is_set() or self.scope._run_id != self.service_run_id

    def raise_if_cancelled(self):
        if self.cancelled:
            raise WorkerExecutionError('research_cancelled_before_resource_start')

    def bind_receipt(self, run_id, owned_dir, receipt_path, *, runtime_root):
        if type(run_id) is not str or str(UUID(run_id)) != run_id:
            raise ValueError('research_cancel_resource_uuid_invalid')
        root, owned, receipt = map(_plain, (runtime_root, owned_dir, receipt_path))
        if owned.parent != root or owned.name != run_id or receipt != owned / 'receipt.json':
            raise ValueError('research_cancel_resource_path_mismatch')
        with self.scope._condition:
            if self.finished or self.binding is not None:
                raise ValueError('research_cancel_resource_already_bound')
            self.binding = {'run_id': run_id, 'runtime_root': str(root), 'cwd': str(owned),
                            'receipt_path': str(receipt)}

    def set_canceller(self, callback):
        if not callable(callback):
            raise ValueError('research_cancel_callback_invalid')
        with self.scope._condition:
            if self.finished or self.canceller is not None:
                raise ValueError('research_cancel_callback_already_set')
            self.canceller = callback
            cancel_now = self.cancelled
        if cancel_now:
            self.scope._issue(self)

    def finish(self, *, cleanup_verified, evidence_ref, receipt_sha256=None):
        if (cleanup_verified is not None and type(cleanup_verified) is not bool
                or type(evidence_ref) is not str or not evidence_ref
                or receipt_sha256 is not None and not _SHA.fullmatch(receipt_sha256)):
            raise ValueError('research_cancel_resource_receipt_invalid')
        with self.scope._condition:
            if self.finished:
                raise ValueError('research_cancel_resource_already_finished')
            if cleanup_verified is True and not self.scope.explicit_fixture and (self.binding is None or receipt_sha256 is None):
                cleanup_verified = None
            self.cleanup_verified = cleanup_verified
            self.evidence_ref, self.receipt_sha256 = evidence_ref, receipt_sha256
            self.finished = True
            self.canceller = None
            self.scope._condition.notify_all()

    def metadata(self):
        return {'resource_id': self.resource_id, 'role': self.role, 'binding': self.binding,
                'request_sha256': self.request_sha256, 'manifest_sha256': self.manifest_sha256,
                'finished': self.finished, 'cleanup_verified': self.cleanup_verified,
                'evidence_ref': self.evidence_ref, 'receipt_sha256': self.receipt_sha256,
                'cancel_callback_error': self.cancel_callback_error}


class OwnedCancellationScope:
    def __init__(self, audit_root, *, explicit_fixture=False, cleanup_wait_seconds=.5):
        if (type(explicit_fixture) is not bool or type(cleanup_wait_seconds) not in (int, float)
                or not math.isfinite(cleanup_wait_seconds) or not 0 <= cleanup_wait_seconds <= 2):
            raise ValueError('research_cancel_scope_configuration_invalid')
        self.audit_root = _plain(audit_root)
        self.explicit_fixture, self.cleanup_wait_seconds = explicit_fixture, float(cleanup_wait_seconds)
        self.controller = None
        self._adapters, self._history, self._resources = {}, {}, []
        self._condition = Condition(RLock())
        self._cancel = Event()
        self._run_id = None
        self._snapshot = None
        self._reason = None
        self.boundary = CancellationBoundary(mechanism='explicit_fixture' if explicit_fixture else 'trusted_owned_resources',
            evidence_ref='owned-resource-scope:windows-job-and-wsl-namespace-receipts-v1')
        self.fingerprint = hashlib.sha256(b'unbound-owned-cancellation-scope').hexdigest()

    def register_adapter(self, role, adapter):
        with self._condition:
            if (self.controller is not None or role not in ROLES or role in self._adapters
                    or getattr(adapter, 'cancellation_scope', None) is not self
                    or getattr(adapter, 'cancellation_role', None) != role):
                raise ValueError('research_cancel_adapter_registration_invalid')
            self._adapters[role] = adapter

    def _identity(self):
        controller = self.controller
        planner, runner = getattr(controller, 'planner', None), getattr(controller, 'runner', None)
        builder = getattr(runner, 'builder', None)
        runtime = getattr(getattr(runner, 'validator', None), '__self__', None)
        callbacks = {}
        for name in ('proposal_resolver', 'validator', 'evaluator', 'trainer'):
            callback = getattr(runner, name, None)
            callbacks[name] = [id(getattr(callback, '__self__', None)), id(getattr(callback, '__func__', callback))]
        return {'controller': id(controller), 'planner': id(getattr(controller, 'planner', None)),
                'runner': id(getattr(controller, 'runner', None)),
                'nested': {'planner_transport': id(getattr(planner, 'transport', None)), 'builder': id(builder),
                    'builder_transport': id(getattr(builder, 'transport', None)), 'runtime': id(runtime),
                    'runtime_isolator': id(getattr(runtime, 'isolating_executor', None)),
                    'training_required': getattr(runner, 'training_required', None), 'callbacks': callbacks},
                'adapters': {role: {'identity': id(owner), 'class': type(owner).__module__ + '.' + type(owner).__name__,
                    'mechanism': getattr(owner, 'cancellation_mechanism', None),
                    'scope': id(getattr(owner, 'cancellation_scope', None)),
                    'configuration': owner.cancellation_configuration() if callable(getattr(owner, 'cancellation_configuration', None)) else None}
                    for role, owner in self._adapters.items()}}

    def bind_controller(self, controller):
        with self._condition:
            if self.controller is not None or controller is None:
                raise ValueError('research_cancel_controller_already_bound')
            self.controller = controller
            self._snapshot = _canonical(self._identity())
            self.fingerprint = hashlib.sha256(_canonical({'version': 1, 'identity': self._snapshot,
                'audit_root': str(self.audit_root), 'explicit_fixture': self.explicit_fixture,
                'boundary': asdict(self.boundary)}).encode()).hexdigest()

    def _known_graph(self):
        if self.explicit_fixture:
            return True
        from .planning import CodexPlanningProvider
        from .codex_transport import CodexCliTransport
        from .coding import CodexCandidateBuilder
        from .experiments import ExperimentPipeline
        from .candidate_runtime import CandidateCpuRuntime
        from .cancellable_process_runner import CancellableCpuWorkerExecutor
        from .cancellable_wsl import CancellableWslBubblewrapExecutor
        planner, runner = self.controller.planner, self.controller.runner
        if type(planner) is not CodexPlanningProvider or type(runner) is not ExperimentPipeline:
            return False
        if type(planner.transport) is not CodexCliTransport or planner.transport._executor is not self._adapters['planner']:
            return False
        if type(self._adapters['planner']) is not CancellableCpuWorkerExecutor:
            return False
        if (getattr(runner.proposal_resolver, '__self__', None) is not planner
                or getattr(runner.proposal_resolver, '__func__', None) is not CodexPlanningProvider.resolve
                or type(runner.builder) is not CodexCandidateBuilder
                or type(runner.builder.transport) is not CodexCliTransport
                or runner.builder.transport._executor is not self._adapters['codegen']
                or type(self._adapters['codegen']) is not CancellableCpuWorkerExecutor):
            return False
        runtime = getattr(runner.validator, '__self__', None)
        if (type(runtime) is not CandidateCpuRuntime
                or getattr(runner.evaluator, '__self__', None) is not runtime
                or runner.training_required and getattr(runner.trainer, '__self__', None) is not runtime
                or runtime.isolating_executor is not self._adapters['runtime']
                or type(self._adapters['runtime']) is not CancellableWslBubblewrapExecutor):
            return False
        provider_status = self._adapters['runtime'].readiness()
        if type(provider_status) is not dict or provider_status.get('ready') is not True:
            return False
        return (getattr(runner.validator, '__func__', None) is CandidateCpuRuntime.validator
                and getattr(runner.evaluator, '__func__', None) is CandidateCpuRuntime.evaluator
                and (not runner.training_required or getattr(runner.trainer, '__func__', None) is CandidateCpuRuntime.trainer))

    def readiness(self):
        try:
            ready = (self.controller is not None and set(self._adapters) == ROLES
                     and _canonical(self._identity()) == self._snapshot and self._known_graph())
        except Exception:
            ready = False
        return {'ready': ready, 'reason': 'ready' if ready else 'research_nested_cancellation_not_connected',
                'registered_roles': sorted(self._adapters), 'all_nested_resources_registered': ready}

    def begin_run(self, run_id):
        if type(run_id) is not str or not _RUN.fullmatch(run_id) or self.readiness()['ready'] is not True:
            raise ValueError('research_cancel_run_not_ready')
        with self._condition:
            if run_id == self._run_id or run_id in self._history or any(not row.finished or row.cleanup_verified is not True for row in self._resources):
                raise ValueError('research_cancel_prior_cleanup_unverified')
            if self._run_id is not None:
                self._history[self._run_id] = [row.metadata() for row in self._resources]
            self._run_id, self._resources, self._reason = run_id, [], None
            self._cancel = Event()

    def reserve(self, role, *, request_sha256, manifest_sha256):
        if not _SHA.fullmatch(request_sha256) or not _SHA.fullmatch(manifest_sha256):
            raise ValueError('research_cancel_resource_binding_invalid')
        with self._condition:
            if self._run_id is None or role not in self._adapters or self._cancel.is_set():
                raise WorkerExecutionError('research_cancelled_before_resource_start')
            if any(row.finished and row.cleanup_verified is not True for row in self._resources):
                raise WorkerExecutionError('research_cancel_prior_cleanup_unverified')
            if self.readiness()['ready'] is not True:
                raise WorkerExecutionError('research_cancellation_wiring_changed')
            lease = ResourceLease(self, role, request_sha256, manifest_sha256)
            self._resources.append(lease)
            return lease

    def _issue(self, lease):
        callback = lease.canceller
        if callback is not None:
            try:
                callback()
            except Exception as error:
                lease.cancel_callback_error = type(error).__name__

    def request_cancel(self, run_id, reason):
        if run_id != self._run_id or reason not in {'pause', 'cancel', 'shutdown'}:
            raise ValueError('research_cancel_run_mismatch')
        self._cancel.set()  # Close admission before taking any metadata lock.
        with self._condition:
            self._reason = reason
            active = [lease for lease in self._resources if not lease.finished]
        for lease in active:
            self._issue(lease)  # Only bounded owned handle/marker requests.

    def cleanup_receipt(self, run_id):
        if run_id != self._run_id:
            raise ValueError('research_cancel_run_mismatch')
        deadline = time.monotonic() + self.cleanup_wait_seconds
        with self._condition:
            while any(not row.finished for row in self._resources) and time.monotonic() < deadline:
                self._condition.wait(max(0., deadline - time.monotonic()))
            remaining = sum(not row.finished for row in self._resources)
            values = [row.cleanup_verified for row in self._resources]
            wiring_ok = self.readiness()['ready'] is True
            verified = False if False in values else True if wiring_ok and not remaining and all(value is True for value in values) else None
            evidence = {'schema_version': 1, 'run_id': run_id, 'scope_fingerprint': self.fingerprint,
                'cancel_requested': self._cancel.is_set(), 'cancel_reason': self._reason,
                'cleanup_verified': verified, 'remaining_active_resources': remaining, 'wiring_reverified': wiring_ok,
                'resources': [row.metadata() for row in self._resources], 'prior_runs': list(self._history)}
        self.audit_root.mkdir(parents=True, exist_ok=True)
        path = _plain(self.audit_root / (run_id + '.json'))
        temp = _plain(path.with_suffix('.tmp'))
        temp.write_text(_canonical(evidence), encoding='utf-8');temp.replace(path)
        return CancellationReceipt(run_id=run_id, cleanup_verified=verified,
            remaining_owned_resources=0 if verified is True else remaining if remaining else None,
            evidence_ref=str(path))
