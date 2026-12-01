"""New atomic worker controls and exact second stop only; no ML, SSH or prepare."""
import ast
import builtins
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from types import ModuleType, SimpleNamespace
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(relative):
    path = ROOT / relative
    module = ModuleType('_stage100_v8_test_' + uuid4().hex)
    module.__file__ = str(path)
    sys.modules[module.__name__] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


@pytest.fixture(scope='module')
def data():
    w = load('tools/lab-dinov3-7b-stage100-v8.py')
    p = load('tools/run-lab-dinov3-7b-stage100-v8.py')
    c = load('mnc_harness/dinov3_7b_train_contract_v1.py')
    def local(path, pin, limit):
        raw = Path(path).read_bytes()
        assert len(raw) <= limit and hashlib.sha256(raw).hexdigest() == pin
        return raw
    first = json.loads(local(ROOT / p.FIRST_OUTER[0], p.FIRST_OUTER[1], 256 * 1024))
    registration = first['approval']['registration']
    baseline = c.finish_attempt(first['approval']['ledger'], registration, attempt_id=w.FIRST,
        elapsed_wall_seconds=first['elapsed_wall_seconds'], outcome='paused', cleanup_verified=True,
        report_sha256=p.FIRST_OUTER[1], progress=first['qualified']['progress'],
        checkpoint_sha256=first['qualified']['checkpoint_sha256'])
    raw, outer, post = [json.loads(local(ROOT / pin[0], pin[1], 4 * 1024 ** 2))
                        for pin in (p.ATOMIC_RAW, p.ATOMIC_OUTER, p.ATOMIC_POST)]
    prefix = p.replay_prefix({'p': SimpleNamespace(local=local), 'worker': w, 'contract': c})
    return SimpleNamespace(w=w, p=p, c=c, registration=registration, baseline=baseline,
                           prefix=prefix, raw=raw, outer=outer, post=post)


def test_actual_bcb0_stop_has_zero_new_forwards_and_both_failed_costs_remain(data):
    m = data
    before = deepcopy((m.raw, m.outer, m.post, m.prefix))
    replay = m.w.validate_atomic_stop_evidence(m.raw, m.outer, m.post)
    assert replay['observed_forward_completed'] == 46
    added = replay['additional_failed_attempt']
    assert added['job_id'] == m.w.ATOMIC_STOP_JOB
    assert added['observed_forward_started'] == added['observed_forward_completed'] == 0
    assert added['completed_unsaved_optimizer_updates'] == 0
    assert added['elapsed_wall_seconds'] == pytest.approx(221.469)
    assert len(m.prefix['attempts']) == 5
    assert [r['outcome'] for r in m.prefix['attempts'][-2:]] == ['failed', 'failed']
    assert all(r['progress'] is None and r['cleanup_verified'] is True for r in m.prefix['attempts'][-2:])
    result = m.w.stage_limits(m.prefix, m.registration, m.baseline, prefix=m.prefix)
    assert result['optimizer_steps'] == 1 and result['remaining_updates'] == 99
    assert result['elapsed_stage_seconds'] == pytest.approx(517.579)
    assert result['can_reserve'] is True
    assert m.w.sha(m.w.canonical(m.prefix)) == m.w.REPLAY_PREFIX_SHA
    assert (m.raw, m.outer, m.post, m.prefix) == before


@pytest.mark.parametrize('damage', ['cleanup', 'claim', 'pointer', 'forward_count', 'live_owner', 'cost'])
def test_second_stop_authority_rejects_changed_cleanup_pointer_exposure_or_cost(data, damage):
    raw, outer, post = deepcopy((data.raw, data.outer, data.post))
    if damage == 'cleanup':
        raw['audits'][1]['receipt']['worker_cleanup_verified'] = False
    elif damage == 'claim':
        raw['audits'][0]['receipt']['training_claim']['job_id'] = str(uuid4())
    elif damage == 'pointer':
        post['observation']['pointer']['updates'] = 6
    elif damage == 'forward_count':
        post['observation']['journal']['event_counts']['forward_completed'] = 1
    elif damage == 'live_owner':
        post['local_active_owner']['active'] = True
    else:
        outer['elapsed_wall_seconds'] = 0
    with pytest.raises(ValueError):
        data.w.validate_atomic_stop_evidence(raw, outer, post)


def test_exact_two_stop_exception_does_not_automatically_retry_a_later_failure(data):
    m = data
    reserved = m.c.reserve_attempt(m.prefix, m.registration, attempt_id=str(uuid4()), phase='final',
        owner={'v8_pure_test': True}, requested_wall_seconds=1800,
        predecessor_sha256=m.prefix['tips']['final']['checkpoint_sha256'], max_updates=99)
    assert m.w.stage_limits(reserved, m.registration, m.baseline, prefix=m.prefix, reserved=True)['remaining_updates'] == 99
    failed = m.c.finish_attempt(reserved, m.registration, attempt_id=reserved['attempts'][-1]['attempt_id'],
        elapsed_wall_seconds=3., outcome='failed', cleanup_verified=True, report_sha256='a' * 64)
    with pytest.raises(ValueError, match='only_clean_paused_stage_chunks_required'):
        m.w.stage_limits(failed, m.registration, m.baseline, prefix=m.prefix)


def captured_run(monkeypatch, relative):
    module = load(relative)
    original = builtins.compile
    captured = []
    def compile(source, *args, **kwargs):
        if isinstance(source, ast.Module):
            for node in source.body:
                if isinstance(node, ast.FunctionDef) and node.name == 'run_entrypoint':
                    captured.append(deepcopy(node))
        return original(source, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(builtins, 'compile', compile)
        module.namespace()
    assert len(captured) == 1
    return module, captured[0]


@pytest.fixture
def worker_writer(monkeypatch):
    worker, run = captured_run(monkeypatch, 'tools/lab-dinov3-7b-stage100-v8.py')
    writer = next(n for n in run.body if isinstance(n, ast.FunctionDef) and n.name == 'write_once')
    return worker, writer


def test_new_worker_run_changes_only_control_publication_call_and_keeps_correct_source_globals(monkeypatch, worker_writer):
    worker, writer = worker_writer
    old, old_run = captured_run(monkeypatch, 'tools/lab-dinov3-7b-stage100-v7.py')
    _, new_run = captured_run(monkeypatch, 'tools/lab-dinov3-7b-stage100-v8.py')
    calls = [n for n in ast.walk(new_run) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Name) and n.func.value.id == 'guard'
             and n.func.attr == '_quiescence_write_once']
    assert len(calls) == 1
    call = calls[0]
    assert [ast.unparse(a) for a in call.args] == ['spec', 'name', 'value']
    assert [(k.arg, k.value.value) for k in call.keywords] == [('producer', 'worker')]
    call.func = ast.Name(id='immutable', ctx=ast.Load())
    call.args = [ast.parse('cwd/name', mode='eval').body, ast.Name(id='value', ctx=ast.Load())]
    call.keywords = []
    assert ast.dump(new_run) == ast.dump(old_run)
    assert Path(worker.namespace().execution_binding.__globals__['__file__']).resolve() == Path(worker.__file__).resolve()
    assert worker.ATOMIC['exact_prior_failed_stat_cause_proven'] is False


@pytest.fixture(scope='module')
def guardian(tmp_path_factory, data):
    folder = tmp_path_factory.mktemp('v8-atomic-guard-source')
    wrapper = folder / 'lab_guard.py'
    wrapper.write_bytes((ROOT / data.p.GUARD[0]).read_bytes())
    (folder / 'stage100-guard-basis.py').write_bytes((ROOT / 'mnc_harness/dinov3_7b_train_guard_v4.py').read_bytes())
    (folder / 'frozen-training-guard.py').write_bytes((ROOT / 'profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py').read_bytes())
    tree = ast.parse((ROOT / 'tools/run-lab-cuda-smoke.py').read_bytes())
    common = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                  and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'COMMON')
    helper = next(n for n in ast.parse(common).body if isinstance(n, ast.FunctionDef) and n.name == 'load_guard')
    def content(path, limit, expected):
        raw = Path(path).read_bytes()
        assert len(raw) <= limit and hashlib.sha256(raw).hexdigest() == expected
        return raw
    namespace = {'c': {'guard_path': str(wrapper), 'guard_sha256': data.p.GUARD[1]},
                 'content': content, 'importlib': __import__('importlib'), 'sys': sys}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[helper], type_ignores=[])), 'actual_COMMON_stage100v8', 'exec'), namespace)
    module = namespace['load_guard']()
    assert module._quiescence_write_once is not None
    actual = module._IMPORTED_NAMESPACE
    assert actual.TRAINING_WORKER_SHA256 == data.p.WORKER[1]
    return actual


def test_guard_atomic_helper_changes_only_existing_worker_pattern_constant(guardian):
    # Full-module compilation preserves the frozen compiler's global-call
    # optimization; compiling one extracted function changes its stack flags.
    basis = load('profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py')
    original = basis._quiescence_write_once.__code__
    changed = guardian._quiescence_write_once.__code__
    assert changed.co_code == original.co_code
    differences = [(a, b) for a, b in zip(original.co_consts, changed.co_consts) if a != b]
    assert len(original.co_consts) == len(changed.co_consts)
    assert differences == [(r'quiescence-(?:worker-result|ack-[0-9]{6})\.json',
                            r'quiescence-(?:worker-result|compute-finished|ack-[0-9]{6})\.json')]


@pytest.fixture
def publication(tmp_path, monkeypatch, guardian, worker_writer):
    worker, writer = worker_writer
    events = []
    spec = SimpleNamespace(cwd=str(tmp_path), own_uid=1015)
    target = SimpleNamespace(path=None)
    original_open, original_fdopen, original_fsync, original_replace = os.open, os.fdopen, os.fsync, Path.replace
    nofollow = getattr(os, 'O_NOFOLLOW', 0x20000)
    # Explicit local filesystem boundary: record requested Linux flags/mode;
    # these tests do not claim Linux UID/mode qualification on Windows.
    def runtime_stat(path, uid, *, directory=False):
        assert uid == 1015
        p = Path(path)
        assert not p.is_symlink() and (p.is_dir() if directory else p.is_file())
        return p.lstat()
    def open(path, flags, mode):
        assert target.path is not None and not target.path.exists()
        assert flags == os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow
        assert mode == 0o600 and Path(path).name.endswith('.pending')
        events.append('open_private_pending')
        native = flags if hasattr(os, 'O_NOFOLLOW') else flags & ~nofollow
        return original_open(path, native, mode)
    class Stream:
        def __init__(self, stream):
            self.stream = stream
        def __enter__(self):
            self.stream.__enter__()
            return self
        def __exit__(self, *args):
            return self.stream.__exit__(*args)
        def write(self, raw):
            assert not target.path.exists()
            events.append('write_pending_target_absent')
            return self.stream.write(raw)
        def flush(self):
            return self.stream.flush()
        def fileno(self):
            return self.stream.fileno()
    def fsync(fd):
        assert not target.path.exists()
        pending = list(tmp_path.glob('*.pending'))
        assert len(pending) == 1 and json.loads(pending[0].read_bytes()) == {'sequence': 1, 'complete': True}
        events.append('fsync_complete_pending_target_absent')
        return original_fsync(fd)
    def replace(source, destination):
        assert Path(destination) == target.path and not target.path.exists()
        assert json.loads(Path(source).read_bytes()) == {'sequence': 1, 'complete': True}
        events.append('rename_complete_pending_target_absent')
        result = original_replace(source, destination)
        assert json.loads(target.path.read_bytes()) == {'sequence': 1, 'complete': True}
        events.append('published_complete_JSON')
        return result
    fake_os = SimpleNamespace(O_WRONLY=os.O_WRONLY, O_CREAT=os.O_CREAT, O_EXCL=os.O_EXCL,
        O_NOFOLLOW=nofollow, getpid=os.getpid, open=open, fstat=os.fstat,
        fdopen=lambda fd, mode: Stream(original_fdopen(fd, mode)), fsync=fsync)
    monkeypatch.setitem(guardian.__dict__, 'os', fake_os)
    monkeypatch.setitem(guardian.__dict__, '_runtime_stat', runtime_stat)
    monkeypatch.setattr(Path, 'replace', replace)
    namespace = {'guard': guardian, 'spec': spec, 're': re, 'require': worker.require}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[deepcopy(writer)], type_ignores=[])), 'actual_v8_inner_writer', 'exec'), namespace)
    return SimpleNamespace(spec=spec, target=target, events=events, write=namespace['write_once'], os=fake_os)


@pytest.mark.parametrize('name', ['quiescence-ack-000001.json', 'quiescence-compute-finished.json'])
def test_worker_final_control_path_is_absent_through_write_fsync_and_complete_rename(publication, name):
    f = publication
    f.target.path = Path(f.spec.cwd) / name
    f.write(name, {'sequence': 1, 'complete': True})
    assert f.events == ['open_private_pending', 'write_pending_target_absent',
                        'fsync_complete_pending_target_absent', 'rename_complete_pending_target_absent',
                        'published_complete_JSON']
    assert list(Path(f.spec.cwd).glob('*.pending')) == []


def test_existing_control_output_is_rejected_without_overwrite_or_pending_file(publication):
    f = publication
    name = 'quiescence-ack-000001.json'
    f.target.path = Path(f.spec.cwd) / name
    f.target.path.write_bytes(b'{"retained":true}')
    with pytest.raises(ValueError, match='immutable_output_exists'):
        f.write(name, {'sequence': 1, 'complete': True})
    assert f.target.path.read_bytes() == b'{"retained":true}' and f.events == []
    assert list(Path(f.spec.cwd).glob('*.pending')) == []


@pytest.mark.parametrize('producer,name', [
    ('worker', 'quiescence-binding.json'), ('worker', 'quiescence-release-000001.json'),
    ('guardian', 'quiescence-ack-000001.json'), ('guardian', 'quiescence-compute-finished.json'),
    ('other', 'quiescence-ack-000001.json'), ('worker', '../quiescence-ack-000001.json'),
    ('worker', 'quiescence-ack-1.json'),
])
def test_atomic_helper_keeps_producer_and_name_scopes_closed(publication, guardian, producer, name):
    f = publication
    with pytest.raises(ValueError, match='producer_output_name_changed'):
        guardian._quiescence_write_once(f.spec, name, {'sequence': 1}, producer=producer)
    assert f.events == [] and list(Path(f.spec.cwd).iterdir()) == []


def test_atomic_publication_failure_leaves_no_final_placeholder_or_owned_pending(publication):
    f = publication
    name = 'quiescence-compute-finished.json'
    f.target.path = Path(f.spec.cwd) / name
    failure = OSError('explicit local fsync fixture failure')
    def fail(fd):
        assert not f.target.path.exists()
        raise failure
    f.os.fsync = fail
    with pytest.raises(OSError) as caught:
        f.write(name, {'sequence': 1, 'complete': True})
    assert caught.value is failure and not f.target.path.exists()
    assert list(Path(f.spec.cwd).glob('*.pending')) == []
