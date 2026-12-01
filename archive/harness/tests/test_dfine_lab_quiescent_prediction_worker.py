"""Explicit fake worker/Pacer/CUDA only; no inference, native calls or threads."""
import ast
from copy import deepcopy
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness.adapters import dfine_lab_quiescent_prediction_worker as f

ROOT = Path(__file__).resolve().parents[1]
MATH = ('predict', '_make_model', '_configure_fp32_runtime', '_require_fp32_model',
        '_require_fp32_runtime', 'restore_box', 'global_nms', '_photo',
        '_published_training_payload', '_checkpoint_counts', '_precision_matches',
        '_precision_evidence', 'validate_inference_request', '_runtime_environment',
        '_offline_guard', 'file_hash', 'plain', '_atomic_json')


@pytest.fixture
def installed():
    events = []
    torch = object()
    result = (torch, object(), object())
    tiles = [(0, 0, 1024, 1024), (512, 0, 1536, 1024)]
    assets_result = object()
    def unchanged(*args, **kwargs):
        return args, kwargs
    worker = SimpleNamespace(**{name: unchanged for name in MATH})
    originals = {name: getattr(worker, name) for name in MATH}
    def imports(*args, **kwargs):
        events.append(('import', args, kwargs))
        return result
    def geometry(*args, **kwargs):
        events.append(('tiles', args, kwargs))
        return tiles
    def assets(*args, **kwargs):
        events.append(('assets', args, kwargs))
        return assets_result
    worker._import_runtime = imports
    worker.fixed_tiles = geometry
    worker._verify_assets = assets
    pacer = SimpleNamespace(training_started=False)
    def boundary(stage, **kwargs):
        events.append(('boundary', stage, kwargs))
        if stage == 'training':
            pacer.training_started = True
        return True
    pacer.boundary = boundary
    state = f.install(worker, pacer, expected_torch=torch)
    return SimpleNamespace(worker=worker, pacer=pacer, state=state, events=events,
                           torch=torch, result=result, tiles=tiles, originals=originals,
                           assets_result=assets_result)


def test_install_changes_only_three_announcements_and_preserves_predict_code(installed):
    v = installed
    assert all(getattr(v.worker, name) is value for name, value in v.originals.items())
    assert v.state['original_predict_code'] is v.originals['predict'].__code__
    assert v.state['unchanged']() and v.state['math_functions_replaced'] is False
    assert v.state['rng_calls_added'] is False and v.events == []


def test_runtime_import_returns_original_tuple_after_initial_quiet(installed):
    v = installed
    args, kwargs = (object(),), {'source': object()}
    assert v.worker._import_runtime(*args, **kwargs) is v.result
    assert v.events == [('import', args, kwargs), ('boundary', 'initializing', {'force': True})]
    v.events.clear()
    v.worker._import_runtime = lambda: (object(), None, None)
    f.install(v.worker, v.pacer, expected_torch=v.torch)
    with pytest.raises(ValueError, match='torch_namespace_changed'):
        v.worker._import_runtime()
    assert v.events == []


def test_original_tile_objects_order_len_and_arguments_with_gate_before_each_yield(installed):
    v = installed
    view = v.worker.fixed_tiles(2448, 2048, size=1024, stride=512)
    assert len(view) == len(v.tiles)
    assert v.events == [('tiles', (2448, 2048), {'size': 1024, 'stride': 512})]
    iterator = iter(view)
    assert next(iterator) is v.tiles[0]
    assert v.events[-1] == ('boundary', 'training', {'force': True})
    v.events.append('first_original_crop_and_tensor_would_start_here')
    assert next(iterator) is v.tiles[1]
    assert v.events[-1] == ('boundary', 'training', {'force': False})
    with pytest.raises(StopIteration):
        next(iterator)
    # A second image receives its original tiles without forcing another first
    # tile; WorkerPacer still enforces elapsed burst and CPU->training transitions.
    other = v.worker.fixed_tiles(2448, 2048)
    assert next(iter(other)) is v.tiles[0]
    assert v.events[-1] == ('boundary', 'training', {'force': False})
    assert v.state['counts']['tile_boundaries'] == 3


@pytest.mark.parametrize('error', [ValueError('fixture'), KeyboardInterrupt(), SystemExit(9)])
def test_boundary_failure_prevents_any_tile_delivery_and_keeps_original_exception(installed, error):
    v = installed
    view = v.worker.fixed_tiles(2448, 2048)
    def stop(*args, **kwargs):
        raise error
    v.pacer.boundary = stop
    with pytest.raises(type(error)) as got:
        next(iter(view))
    assert got.value is error
    assert v.state['counts'] == {'tile_boundaries': 0, 'first_tile_gate_completed': False,
                                 'post_prediction_cpu_audits': 0}


def test_initial_assets_audit_untouched_and_final_audit_enters_cpu_after_empty_cache(installed):
    v = installed
    args, kwargs = (object(),), {'pin': object()}
    assert v.worker._verify_assets(*args, **kwargs) is v.assets_result
    assert v.events == [('assets', args, kwargs)]
    next(iter(v.worker.fixed_tiles(2448, 2048)))
    v.events.clear()
    v.events.append('original_empty_cache_completed')
    assert v.worker._verify_assets(*args, **kwargs) is v.assets_result
    assert v.events == ['original_empty_cache_completed',
                        ('boundary', 'cpu_maintenance', {'force': True}), ('assets', args, kwargs)]
    assert v.state['counts']['post_prediction_cpu_audits'] == 1


def completed(code=0):
    events, rows = [], []
    binding = {'explicit_fake_binding': True}
    completion = {'marker_published': False, 'successful_entrypoint_returncode': None}
    def predict():
        pass
    def main():
        events.append('original_main')
        return code
    worker = SimpleNamespace(predict=predict, main=main)
    state = {'unchanged': lambda: worker.predict is predict, 'original_predict_code': predict.__code__}
    class Pacer:
        def __init__(self):
            self.count = 3
            self.last = {'sequence': 3, 'stage': 'cpu_maintenance'}
            self.corrupt = None
        def evidence(self):
            return {'binding': binding, 'training_gate_opened': True,
                    'completed_quiet_windows': self.count, 'last_release': self.last}
        def boundary(self, stage, *, force):
            assert stage == 'training' and force is True and not completion['marker_published']
            events.extend(['own_cuda_synchronize', 'fresh_final_release'])
            self.count += 1
            self.last = {'sequence': 4, 'stage': 'training'}
            if self.corrupt == 'sequence': self.last['sequence'] = 3
            if self.corrupt == 'stage': self.last['stage'] = 'cpu_maintenance'
            if self.corrupt == 'count': self.count -= 1
            return self.corrupt != 'release'
    def publish(name, value):
        events.append(('publish', name))
        rows.append((name, deepcopy(value)))
    return SimpleNamespace(worker=worker, pacer=Pacer(), state=state, binding=binding,
                           write=publish, completion=completion, events=events, rows=rows)


def run(v):
    return f.run_prediction_and_complete(v.worker, v.pacer, state=v.state, binding=v.binding,
                                         write_once=v.write, completion=v.completion)


def test_only_success_then_fresh_final_release_publishes_exact_five_key_marker():
    v = completed()
    assert run(v) == 0
    assert v.events == ['original_main', 'own_cuda_synchronize', 'fresh_final_release',
                        ('publish', 'quiescence-compute-finished.json')]
    assert v.rows[0][1] == {'schema_version': 1, 'purpose': 'quiescent_gpu_compute_finished_v1',
                            'binding': v.binding, 'last_release': {'sequence': 4, 'stage': 'training'},
                            'no_more_gpu_launches': True}
    assert v.completion['no_cuda_calls_after_marker_in_frontend'] is True


@pytest.mark.parametrize('code', [None, False, True, 1, 75])
def test_other_return_codes_have_no_prediction_completion_marker(code):
    v = completed(code)
    assert run(v) is code
    assert v.events == ['original_main'] and not v.rows


@pytest.mark.parametrize('error', [RuntimeError('unpublished detail'), MemoryError(), KeyboardInterrupt()])
def test_original_failure_has_no_final_cuda_or_marker(error):
    v = completed()
    def fail(): raise error
    v.worker.main = fail
    with pytest.raises(type(error)) as got: run(v)
    assert got.value is error and not v.events and not v.rows


@pytest.mark.parametrize('corruption', ['sequence', 'stage', 'count', 'release'])
def test_unmatched_final_release_never_publishes_marker(corruption):
    v = completed()
    v.pacer.corrupt = corruption
    with pytest.raises(ValueError, match='final_prediction_quiet_release_required'): run(v)
    assert not v.rows and v.completion['marker_published'] is False


def test_changed_prediction_object_or_missing_training_gate_blocks_success_marker():
    v = completed()
    v.worker.predict = lambda: None
    with pytest.raises(ValueError, match='original_math_changed'): run(v)
    v = completed()
    old = v.pacer.evidence
    v.pacer.evidence = lambda: {**old(), 'training_gate_opened': False}
    with pytest.raises(ValueError, match='completed_prediction_gates_required'): run(v)
    assert not v.rows


def test_real_a5_code_still_crops_only_after_tile_yield_and_audits_after_empty_cache():
    raw = (ROOT / 'mnc_harness/adapters/dfine_worker_v5.py').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == f.A5_SHA
    tree = ast.parse(raw)
    predict = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'predict')
    loop = next(n for n in ast.walk(predict) if isinstance(n, ast.For)
                and isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name)
                and n.iter.func.id == 'enumerate')
    assert ast.unparse(loop.iter) == 'enumerate(tiles)'
    assert ast.unparse(loop.body[0]).startswith('crop = image.crop(tile)')
    final = next(n for n in ast.walk(predict) if isinstance(n, ast.Try)).finalbody
    assert [ast.unparse(n) for n in final] == ['del model', 'torch.cuda.empty_cache()', '_verify_assets(args.assets)']
    ast.parse(Path(f.__file__).read_bytes(), feature_version=(3, 10))


@pytest.mark.parametrize('mode', ['success', 'main_error', 'main_and_metadata_error', 'metadata_error'])
def test_entrypoint_compiles_verified_bytes_and_preserves_primary_failure(monkeypatch, mode):
    cwd = '/tmp/mnc-harness-1015/00000000-0000-4000-8000-11e594f48195'
    identity = SimpleNamespace(uid=1015, cwd=cwd, pid=501, pgid=501, start_ticks=701)
    binding = {'worker': {'pid': 501, 'uid': 1015, 'start_ticks': 701, 'pgid': 501}}
    primary, secondary = RuntimeError('not serialized'), MemoryError()
    events, writes = [], []
    raw = b'def predict(): pass\ndef main():\n calls.append(1)\n if error is not None: raise error\n return 0\n'
    def install(worker, pacer, **kwargs):
        worker.calls = events
        worker.error = primary if mode.startswith('main') else None
        return {'unchanged': lambda: True, 'original_predict_code': worker.predict.__code__, 'counts': {}}
    monkeypatch.setattr(f, 'install', install)
    monkeypatch.setattr(f.os, 'getpid', lambda: 501)
    class Pacer:
        def __init__(self, value, **kwargs):
            self.count, self.last = 2, {'sequence': 2, 'stage': 'cpu_maintenance'}
            self.sync = kwargs['synchronize']
        def evidence(self):
            if mode == 'main_and_metadata_error': raise secondary
            return {'binding': binding, 'training_gate_opened': True,
                    'completed_quiet_windows': self.count, 'last_release': self.last}
        def boundary(self, stage, *, force):
            self.sync()
            self.count += 1
            self.last = {'sequence': 3, 'stage': 'training'}
            return True
    def publish(spec, name, value, *, producer):
        assert producer == 'worker'
        writes.append((name, deepcopy(value)))
        if name == 'quiescence-worker-result.json' and mode != 'success': raise secondary
    def sync():
        assert not any(name == 'quiescence-compute-finished.json' for name, _ in writes)
        events.append('sync')
    def verified(path, uid, **kwargs):
        assert uid == 1015 and kwargs['expected_sha256'] == f.A5_SHA
        return raw
    guard = SimpleNamespace(INFERENCE_SCOPE=f.INFERENCE_SCOPE, read_identity=lambda pid: identity,
        _quiescence_read_json=lambda *a: binding, _runtime_bytes=verified, _quiescence_write_once=publish)
    spec = SimpleNamespace(cwd=cwd, own_uid=1015, policy=SimpleNamespace(mode='shared_dfine_dev_inference'),
        command=SimpleNamespace(inference_scope=f.INFERENCE_SCOPE, entrypoint_sha256=f.A5_SHA,
            entrypoint=cwd + '/worker.py', arguments=('predict', '--assets')))
    protocol = SimpleNamespace(binding=lambda v: v, WorkerPacer=Pacer, PURPOSE='explicit_fake_protocol')
    call = lambda: f.run_entrypoint(spec, guard=guard,
        torch=SimpleNamespace(cuda=SimpleNamespace(synchronize=sync)), protocol=protocol)
    if mode.startswith('main'):
        with pytest.raises(RuntimeError) as got: call()
        assert got.value is primary and not any(name == 'quiescence-compute-finished.json' for name, _ in writes)
    elif mode == 'metadata_error':
        with pytest.raises(MemoryError) as got: call()
        assert got.value is secondary
    else:
        assert call() == 0
        assert [name for name, _ in writes] == ['quiescence-compute-finished.json', 'quiescence-worker-result.json']
        assert writes[-1][1]['original_predict_code_unchanged'] is True
        assert writes[-1][1]['mathematical_function_objects_unchanged'] is True
    assert events.count(1) == 1


def test_wrong_scope_or_argv_rejected_before_owned_identity_or_runtime():
    def forbidden(*args, **kwargs): raise AssertionError('must not reach native/runtime boundary')
    spec = SimpleNamespace(policy=SimpleNamespace(mode='shared_training'), command=SimpleNamespace())
    with pytest.raises(ValueError, match='fixed_prediction_entrypoint_required'):
        f.run_entrypoint(spec, guard=SimpleNamespace(read_identity=forbidden), torch=None, protocol=None)
    spec.policy.mode = 'shared_dfine_dev_inference'
    spec.command = SimpleNamespace(inference_scope=f.INFERENCE_SCOPE, entrypoint_sha256=f.A5_SHA,
                                   arguments=('train', '--assets'))
    with pytest.raises(ValueError, match='fixed_prediction_entrypoint_required'):
        f.run_entrypoint(spec, guard=SimpleNamespace(INFERENCE_SCOPE=f.INFERENCE_SCOPE,
            read_identity=forbidden), torch=None, protocol=None)
