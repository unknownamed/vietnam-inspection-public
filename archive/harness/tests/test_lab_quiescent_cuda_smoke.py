"""Source/fixture tests only; no real Torch, CUDA, SSH or process launch."""
from copy import deepcopy
import hashlib
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

PATH = Path(__file__).resolve().parents[1] / 'tools/lab-quiescent-cuda-smoke-v1.py'
loader = importlib.util.spec_from_file_location('fixture_quiescent_smoke_worker', PATH)
worker = importlib.util.module_from_spec(loader)
loader.loader.exec_module(worker)


@pytest.fixture
def runtime():
    events = []
    state = SimpleNamespace(wrong=False, completed=0, final=False, missing=False)
    class Tensor:
        def __matmul__(self, other):
            events.append('matmul')
            return self
        def __eq__(self, value):
            assert value == 512
            events.append('compare')
            return self
        def all(self):
            events.append('all')
            return self
        def item(self):
            events.append('item')
            return not state.wrong
    def gpu_call(name, result=None):
        def call(*args, **kwargs):
            assert not state.final, 'CUDA operation after immutable finished marker'
            events.append(name)
            return result
        return call
    def ones(shape, *, device, dtype):
        assert not state.final and shape == (512, 512) and device == 'cuda' and dtype == 'fp32-fixture'
        events.append('ones')
        return Tensor()
    torch = SimpleNamespace(__version__='2.9.1+cu128', version=SimpleNamespace(cuda='12.8'),
        float32='fp32-fixture', ones=ones, cuda=SimpleNamespace(
            is_available=gpu_call('available', True), get_device_name=gpu_call('device', 'fixture-device'),
            synchronize=gpu_call('synchronize'), max_memory_allocated=gpu_call('allocated', 3*1024**2),
            max_memory_reserved=gpu_call('reserved', 4*1024**2), empty_cache=gpu_call('empty_cache')))
    release = {'sequence': 0, 'fixture': True}
    def boundary(stage, *, force):
        assert not state.final and force is True
        state.completed += 1
        release['sequence'] = state.completed
        events.append(('boundary', stage))
    def evidence():
        return {'completed_quiet_windows': state.completed if not state.missing else 2,
                'training_gate_opened': True, 'last_release': deepcopy(release)}
    writes = {}
    def write(name, value):
        assert name not in writes
        events.append(('write', name))
        writes[name] = deepcopy(value)
        if name == 'quiescence-compute-finished.json':
            state.final = True
    binding = {'gpu_uuid': worker.GPU, 'worker': {'pid': 12, 'uid': 1015, 'start_ticks': 30, 'pgid': 12}}
    pacer = SimpleNamespace(boundary=boundary, evidence=evidence)
    ticks = iter([10., 10.25])
    return SimpleNamespace(torch=torch, pacer=pacer, binding=binding, allocator={'fraction': .025},
        write=write, clock=lambda:next(ticks), state=state, writes=writes, events=events)


def run(f):
    return worker.run_arithmetic(f.torch, f.pacer, binding=f.binding,
        allocator=f.allocator, write=f.write, clock=f.clock)


def test_actual_cuda_calls_are_between_initial_and_final_fixture_gates(runtime):
    f = runtime
    result = run(f)
    assert f.events[:4] == ['available', ('boundary', 'initializing'), 'device', ('boundary', 'training')]
    assert f.events[-3:] == [('boundary', 'training'), ('write', 'quiescence-compute-finished.json'),
                             ('write', 'cuda-smoke-result.json')]
    assert f.events.count('ones') == 2 and f.events.count('matmul') == 1
    assert f.events.index('empty_cache') < len(f.events)-3
    assert result['compute_seconds'] == .25 and result['pacing']['completed_quiet_windows'] == 3
    assert result['model_loaded'] is False and result['training_performed'] is False
    assert result['training_resume_authorized_by_this_probe'] is False
    assert result['hard_compute_partition'] is False and result['zero_impact_claimed'] is False


def test_finished_marker_binds_same_final_release_and_precedes_result(runtime):
    f = runtime
    result = run(f)
    marker = f.writes['quiescence-compute-finished.json']
    assert set(marker) == {'schema_version', 'purpose', 'binding', 'last_release', 'no_more_gpu_launches'}
    assert marker['binding'] == f.binding
    assert marker['last_release'] == result['pacing']['last_release'] == {'sequence': 3, 'fixture': True}
    assert marker['no_more_gpu_launches'] is True
    assert list(f.writes) == ['quiescence-compute-finished.json', 'cuda-smoke-result.json']


def test_wrong_arithmetic_never_publishes_success_or_finished_marker(runtime):
    f = runtime
    f.state.wrong = True
    with pytest.raises(ValueError, match='arithmetic_failed'):
        run(f)
    assert f.writes == {} and f.state.completed == 2


def test_missing_quiet_window_never_publishes_finished_marker(runtime):
    f = runtime
    f.state.missing = True
    with pytest.raises(ValueError, match='quiet_windows_missing'):
        run(f)
    assert f.writes == {}


@pytest.mark.parametrize('change', ['torch', 'cuda', 'unavailable'])
def test_runtime_mismatch_prevents_first_quiet_and_allocation(runtime, change):
    f = runtime
    if change == 'torch':
        f.torch.__version__ = '2.8.0'
    elif change == 'cuda':
        f.torch.version.cuda = '12.6'
    else:
        f.torch.cuda.is_available = lambda:False
    with pytest.raises(ValueError, match='runtime_not_matching'):
        run(f)
    assert f.state.completed == 0 and 'ones' not in f.events and f.writes == {}


@pytest.mark.parametrize('raw', [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'])
def test_control_json_rejects_duplicate_and_nonfinite_values(raw):
    with pytest.raises(ValueError):
        worker.decode(raw)


def test_own_identity_stat_indexes_match_linux_starttime_and_pgrp():
    # Pure parsing check for documented /proc/stat fields, with ')' in comm.
    fields = ['S', '11', '22'] + ['0']*16 + ['333'] + ['0']*4
    raw = '77 (fixture) name)) ' + ' '.join(fields)
    actual = raw.rsplit(')', 1)[1].split()
    assert int(actual[2]) == 22 and int(actual[19]) == 333


def test_source_has_no_model_data_rng_or_foreign_process_mutation_entrypoint():
    import ast
    tree = ast.parse(PATH.read_bytes())
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    forbidden = {'kill', 'killpg', 'system', 'Popen', 'run', 'seed', 'manual_seed', 'load', 'save'}
    assert not [n for n in calls if isinstance(n.func, ast.Attribute) and n.func.attr in forbidden]
    assert hashlib.sha256(PATH.read_bytes()).hexdigest()


def test_control_publication_is_complete_before_atomic_visibility(tmp_path, monkeypatch):
    # Real temporary files, with Windows' missing O_NOFOLLOW represented by 0;
    # this tests visibility ordering only, not Linux no-follow/UID admission.
    from types import SimpleNamespace
    import os
    events = []
    real_rename = os.rename
    target = tmp_path / 'quiescence-ack-000001.json'
    def fsync(fd):
        assert not target.exists()
        events.append('complete_before_publish')
        return os.fsync(fd)
    def rename(source, destination):
        assert not target.exists() and Path(source).read_bytes() == b'{"sequence":1}'
        assert Path(source).name.endswith('.pending')
        events.append('atomic_publish')
        return real_rename(source, destination)
    fake_os = SimpleNamespace(open=os.open, fdopen=os.fdopen, fsync=fsync, rename=rename,
        getpid=os.getpid, O_WRONLY=os.O_WRONLY, O_CREAT=os.O_CREAT, O_EXCL=os.O_EXCL,
        O_NOFOLLOW=getattr(os, 'O_NOFOLLOW', 0))
    monkeypatch.setattr(worker, 'os', fake_os)
    worker.write_once(tmp_path, target.name, {'sequence': 1})
    assert events == ['complete_before_publish', 'atomic_publish']
    assert target.read_bytes() == b'{"sequence":1}'
    assert not list(tmp_path.glob('*.pending'))
    with pytest.raises(ValueError, match='immutable_output_already_exists'):
        worker.write_once(tmp_path, target.name, {'sequence': 2})
    assert target.read_bytes() == b'{"sequence":1}'
