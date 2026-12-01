"""Explicit fake G3 diagnostic boundaries; no process, /proc, network or ML."""
import ast
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest


PROJECT = Path(__file__).resolve().parents[1]
OLD = PROJECT / 'profiles/dfine-shared-quiescent-v2/mnc_harness/lab_training_guard_v5.py'
NEW = PROJECT / 'profiles/dfine-shared-quiescent-v3/mnc_harness/lab_training_guard_v5.py'


@pytest.fixture
def guard():
    value = ModuleType('_peer_quiescent_terminal_v3')
    value.__file__ = str(NEW)
    sys.modules[value.__name__] = value
    exec(compile(NEW.read_bytes(), str(NEW), 'exec'), value.__dict__)
    return value


@pytest.fixture
def context(guard, tmp_path):
    spec = SimpleNamespace(cwd=str(tmp_path), job_id='00000000-0000-4000-8000-11e594f48195',
                           own_uid=1015, guardian_sha256='a' * 64)
    identity = guard.ProcessIdentity(pid=123, uid=1015, start_ticks=456, pgid=123,
                                     cwd=spec.cwd, cgroup='/own/test.service')
    return spec, identity


def test_every_original_operational_definition_remains_ast_identical(guard):
    functions = lambda path: {n.name: ast.dump(n, include_attributes=False)
                             for n in ast.parse(path.read_bytes()).body
                             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    old, new = functions(OLD), functions(NEW)
    assert all(new[name] == body for name, body in old.items())
    assert guard.reconcile_retired_member.__wrapped__ is guard._TERMINAL_ORIGINAL_RECONCILE
    assert guard._stop_owned.__wrapped__ is guard._TERMINAL_ORIGINAL_STOP


def test_reconcile_delegates_exact_arguments_and_same_result(guard, context, monkeypatch):
    spec, identity = context
    seen, traces, result = [], [], object()
    sentinel = object()
    monkeypatch.setattr(guard, '_terminal_trace', lambda *a, **k: traces.append((a, k)))

    def original(*args, **kwargs):
        seen.append((args, kwargs))
        return result

    monkeypatch.setattr(guard, '_TERMINAL_ORIGINAL_RECONCILE', original)
    assert guard.reconcile_retired_member(identity.pid, spec, identity.cgroup,
                                         expected_key=identity.key, proc_root=sentinel) is result
    assert seen == [((identity.pid, spec, identity.cgroup),
                     {'expected_key': identity.key, 'proc_root': sentinel})]
    assert traces == [(('before_reconcile', identity.pid, spec, identity.cgroup),
                       {'expected_key': identity.key})]


def test_original_reconcile_exception_is_rethrown_same_identity(guard, context, monkeypatch):
    spec, identity = context
    traces, failure = [], ValueError('lab_retired_member_still_live')
    monkeypatch.setattr(guard, '_terminal_trace', lambda *a, **k: traces.append((a, k)))

    def original(*args, **kwargs):
        raise failure

    monkeypatch.setattr(guard, '_TERMINAL_ORIGINAL_RECONCILE', original)
    with pytest.raises(ValueError) as caught:
        guard.reconcile_retired_member(identity.pid, spec, identity.cgroup, expected_key=identity.key)
    assert caught.value is failure
    assert [a[0] for a, _ in traces] == ['before_reconcile', 'reconcile_exception']
    assert traces[-1][1]['error'] is failure


@pytest.mark.parametrize('explicit', [False, True])
def test_stop_preserves_original_reader_result_objects_and_other_callbacks(guard, context, monkeypatch, explicit):
    spec, identity = context
    handle, result, reader_result, sender = object(), object(), object(), object()
    reads, received, traces = [], [], []
    monkeypatch.setattr(guard, '_terminal_trace', lambda *a, **k: traces.append((a, k)))

    def reader(pid):
        reads.append(pid)
        return reader_result

    def original(worker, owned, request, cgroup, *, identity_reader=reader, sender=None):
        received.append((worker, owned, request, cgroup, sender))
        assert identity_reader(identity.pid) is reader_result
        return result

    monkeypatch.setattr(guard, '_TERMINAL_ORIGINAL_STOP', original)
    kwargs = {'sender': sender}
    if explicit:
        kwargs['identity_reader'] = reader
    assert guard._stop_owned(handle, identity, spec, identity.cgroup, **kwargs) is result
    assert received == [(handle, identity, spec, identity.cgroup, sender)]
    assert reads == [identity.pid]
    assert [a[0] for a, _ in traces] == ['before_stop']


def test_stop_reader_failure_records_exact_target_without_replacing_error(guard, context, monkeypatch):
    spec, identity = context
    failure, traces = FileNotFoundError(2, 'private fixture text'), []
    monkeypatch.setattr(guard, '_terminal_trace', lambda *a, **k: traces.append((a, k)))

    def reader(pid):
        assert pid == identity.pid
        raise failure

    def original(worker, owned, request, cgroup, *, identity_reader=reader):
        return identity_reader(identity.pid)

    monkeypatch.setattr(guard, '_TERMINAL_ORIGINAL_STOP', original)
    with pytest.raises(FileNotFoundError) as caught:
        guard._stop_owned(object(), identity, spec, identity.cgroup)
    assert caught.value is failure
    assert [a[0] for a, _ in traces] == ['before_stop', 'stop_identity_reader_exception', 'stop_exception']
    assert all(a[1] == identity.pid and k['expected_key'] == identity.key for a, k in traces)
    assert all(k['error'] is failure for _, k in traces[1:])


@pytest.mark.parametrize('failure', [RuntimeError('private diagnostic text'), MemoryError()])
def test_diagnostic_failure_does_not_change_original_success(guard, context, monkeypatch, failure):
    spec, identity = context
    result = object()

    def unavailable(_spec):
        raise failure

    monkeypatch.setattr(guard, '_terminal_module', unavailable)
    monkeypatch.setattr(guard, '_TERMINAL_ORIGINAL_RECONCILE', lambda *a, **k: result)
    assert guard.reconcile_retired_member(identity.pid, spec, identity.cgroup) is result
    assert len(guard._TERMINAL_TRACE_ERRORS) == 1
    assert guard._TERMINAL_TRACE_ERRORS[0]['diagnostic_error']['raw_message_saved'] is False
    assert 'private diagnostic text' not in str(guard._TERMINAL_TRACE_ERRORS)


@pytest.mark.parametrize('control', [InterruptedError(), KeyboardInterrupt(), SystemExit(7)])
def test_pre_call_control_interrupt_propagates_before_operational_call(guard, context, monkeypatch, control):
    spec, identity = context

    def interrupted(_spec):
        raise control

    monkeypatch.setattr(guard, '_terminal_module', interrupted)
    monkeypatch.setattr(guard, '_TERMINAL_ORIGINAL_RECONCILE',
                        lambda *a, **k: pytest.fail('original must not run after pre-call interruption'))
    with pytest.raises(type(control)) as caught:
        guard.reconcile_retired_member(identity.pid, spec, identity.cgroup)
    assert caught.value is control


@pytest.mark.parametrize('control', [InterruptedError(), KeyboardInterrupt(), SystemExit(7)])
def test_failure_path_diagnostic_control_cannot_replace_original_error(guard, context, monkeypatch, control):
    spec, identity = context
    original_error = ValueError('lab_retired_member_still_live')
    attempts = []

    def diagnostic(_spec):
        attempts.append(1)
        if len(attempts) == 1:
            raise MemoryError()
        raise control

    def original(*args, **kwargs):
        raise original_error

    monkeypatch.setattr(guard, '_terminal_module', diagnostic)
    monkeypatch.setattr(guard, '_TERMINAL_ORIGINAL_RECONCILE', original)
    with pytest.raises(ValueError) as caught:
        guard.reconcile_retired_member(identity.pid, spec, identity.cgroup)
    assert caught.value is original_error and len(attempts) == 2


def test_snapshot_uses_only_cached_main_returncode_without_poll_wait_signal(guard, context, monkeypatch):
    spec, identity = context

    class Handle:
        returncode = None
        def poll(self): pytest.fail('diagnostic must not poll')
        def wait(self, *a, **k): pytest.fail('diagnostic must not wait')
        def send_signal(self, *a): pytest.fail('diagnostic must not signal')

    guardian = SimpleNamespace(pid=99)
    guard._OWNED_MAIN_POPEN = {'identity': identity, 'guardian': guardian, 'worker': Handle(), 'events': []}
    seen = []

    def snapshot(pid, **kwargs):
        seen.append((pid, kwargs))
        return {'pid': pid, 'qualification_authority': False}

    def no_file_write(*args, **kwargs):
        raise OSError('explicit fake no native file publication')

    monkeypatch.setattr(guard, '_terminal_module', lambda _: SimpleNamespace(terminal_snapshot=snapshot))
    monkeypatch.setattr(guard, 'os', SimpleNamespace(O_WRONLY=1, O_CREAT=2, O_EXCL=4, O_NOFOLLOW=8, open=no_file_write))
    key = identity.key
    guard._terminal_trace('before_stop', identity.pid, spec, identity.cgroup, expected_key=key)
    assert len(seen) == 1 and seen[0][0] == identity.pid
    assert seen[0][1]['recorded_main']['returncode'] is None
    assert seen[0][1]['recorded_main']['parent_pid'] == guardian.pid
    assert seen[0][1]['expected_key'] is key
    assert guard._TERMINAL_TRACE_ROWS == [] and len(guard._TERMINAL_TRACE_ERRORS) == 1


def test_bounded_diagnostic_extension_allocation_failure_returns_original(guard, monkeypatch):
    class AllocationFailure:
        def __iter__(self): raise MemoryError()

    original = {'phase': 'original', 'raw_message_stored': False}
    error = ValueError('lab_original')
    monkeypatch.setattr(guard, '_TERMINAL_ORIGINAL_BOUNDED_DIAGNOSTIC', lambda e, phase: original)
    monkeypatch.setattr(guard, '_TERMINAL_TRACE_ROWS', AllocationFailure())
    assert guard.bounded_diagnostic(error, 'original') is original
    assert original == {'phase': 'original', 'raw_message_stored': False}
