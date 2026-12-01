"""Pure boundaries only: never call pthread_exit or create a worker thread."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def worker():
    path = Path(__file__).resolve().parents[1] / 'tools/lab-terminal-pending-cpu-fixture-v1.py'
    spec = importlib.util.spec_from_file_location('_cpu_exit_fixture_pure', path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def test_default_entry_is_inert(worker, monkeypatch):
    monkeypatch.setattr(worker, 'execute', lambda: pytest.fail('actual fixture called'))
    assert worker.main([]) == 0


def test_wrong_platform_rejects_before_any_process_read(worker, monkeypatch):
    monkeypatch.setattr(worker.os, 'name', 'nt')
    monkeypatch.setattr(worker, 'identity', lambda _: pytest.fail('proc read'))
    with pytest.raises(ValueError, match='fixed_linux_uid_required'):
        worker.execute()


def proc_stat(pid=41, start=77, group=41):
    fields = ['R', '12', str(group), *(['0'] * 16), str(start)]
    return f'{pid} (name ) with spaces) ' + ' '.join(fields)


def fake_proc(worker, monkeypatch, rows, uid=1015):
    iterator = iter(rows)

    class Proc:
        def __init__(self, value):
            self.value = value

        def __truediv__(self, name):
            return Proc(self.value + '/' + name)

        def read_text(self, *, encoding):
            assert self.value == '/proc/41/stat' and encoding == 'ascii'
            return next(iterator)

        def stat(self):
            assert self.value == '/proc/41'
            return SimpleNamespace(st_uid=uid)

    monkeypatch.setattr(worker, 'Path', Proc)


def test_proc_identity_handles_parentheses_and_stable_key(worker, monkeypatch):
    fake_proc(worker, monkeypatch, [proc_stat(), proc_stat()])
    assert worker.identity(41) == {'pid': 41, 'uid': 1015, 'start_ticks': 77, 'pgid': 41}


@pytest.mark.parametrize('rows,uid', [
    ([proc_stat(), proc_stat(start=78)], 1015),
    ([proc_stat(), proc_stat(group=99)], 1015),
    ([proc_stat(), proc_stat()], 2001),
])
def test_changed_or_foreign_identity_is_not_adopted(worker, monkeypatch, rows, uid):
    fake_proc(worker, monkeypatch, rows, uid)
    with pytest.raises(ValueError, match='stable_own_proc_required'):
        worker.identity(41)


def test_marker_is_once_only_and_keeps_previous_bytes(worker, monkeypatch, tmp_path):
    monkeypatch.setattr(worker.os, 'O_NOFOLLOW', getattr(worker.os, 'O_NOFOLLOW', 0), raising=False)
    worker.publish_marker(tmp_path, {'schema_version': 1, 'no_GPU_calls': True})
    path = tmp_path / worker.MARKER
    before = path.read_bytes()
    with pytest.raises(ValueError, match='marker_exists'):
        worker.publish_marker(tmp_path, {'changed': True})
    assert path.read_bytes() == before


def test_fixture_exit_cannot_be_triggered_by_unknown_cli_flag(worker):
    with pytest.raises(SystemExit):
        worker.main(['--train'])
