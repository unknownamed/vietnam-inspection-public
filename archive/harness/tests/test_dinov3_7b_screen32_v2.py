"""Partial78 qualification and fixed16+16 budgeting only; no ML, SSH or prepare."""
import ast
import builtins
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(relative):
    path = ROOT / relative
    module = ModuleType('_screen78_test_' + uuid4().hex)
    module.__file__ = str(path)
    sys.modules[module.__name__] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


@pytest.fixture(scope='module')
def sources():
    return SimpleNamespace(w=load('tools/lab-dinov3-7b-screen32-v2.py'),
                           p=load('tools/run-lab-dinov3-7b-screen32-v2.py'))


@pytest.fixture(scope='module')
def retained(sources):
    p = sources.p
    values = {}
    for name, pin in (('raw', p.FAILED_RAW), ('outer', p.FAILED_OUTER), ('cleanup', p.FAILED_REPLAY),
                      ('raw58', p.RAW58), ('qualified58', p.QUALIFIED58), ('replay58', p.REPLAY58),
                      ('observation', p.OBSERVATION)):
        raw = (ROOT / pin[0]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == pin[1]
        values[name] = json.loads(raw)
    return values


def test_actual_metadata78_preserves_failed_TRAIN_and_unsaved_five_as_unqualified(sources, retained):
    before = deepcopy(retained)
    sources.p.validate_partial_metadata(retained)
    observed = retained['observation']['observation']
    pointer, journal = observed['pointer'], observed['journal']
    assert retained['outer']['state'] == 'not_qualified'
    assert retained['cleanup']['original_outcome'] == 'failed'
    assert pointer['updates'] == 78 and pointer['committed_exposures'] == 624
    assert pointer['metadata_only_not_checkpoint_qualification'] is True and pointer['payload_read'] is False
    assert 165 - (624 - 464) == 5
    assert journal['event_counts']['forward_completed'] == 165
    assert sources.w.EXPECTED_PROGRESS == {'optimizer_steps': 78, 'tile_forwards': 624,
                                           'next_cursor': {'epoch': 0, 'index': 624}, 'complete': False}
    assert retained == before


@pytest.mark.parametrize('damage', ['claim100', 'promoted_outcome', 'cleanup', 'payload_read', 'tail_exposure'])
def test_metadata_cannot_be_promoted_to100_or_hide_failed_receipt_and_tail(sources, retained, damage):
    value = deepcopy(retained)
    if damage == 'claim100':
        value['observation']['observation']['pointer']['updates'] = 100
    elif damage == 'promoted_outcome':
        value['outer']['state'] = 'actual_L_TRAIN_chunk_checkpoint_and_cleanup_verified'
    elif damage == 'cleanup':
        value['cleanup']['frozen_typed_two_cleanup_verified'] = False
    elif damage == 'payload_read':
        value['observation']['observation']['pointer']['payload_read'] = True
    else:
        value['observation']['observation']['journal']['event_counts']['forward_completed'] = 160
    with pytest.raises(ValueError):
        sources.p.validate_partial_metadata(value)


@pytest.fixture
def fullstate(sources, tmp_path, monkeypatch):
    w = sources.w
    n = w.namespace()
    events = []
    package = tmp_path / 'private-package'
    package.mkdir()
    head_path = package / 'dinov3_detection_candidate.py'
    head_path.write_bytes(b'# explicit head fixture only\n')
    saved = {'candidate_id': w.CANDIDATE, 'backbone_sha256': 'b' * 64,
             'held_out_fold': None, 'gradients_pending': False, 'head': {'weight': [1., 2.]},
             'evidence': {'optimizer_steps': 78, 'tile_forwards': 624, 'held_out_fold': None, 'fit_complete': False},
             'state_fingerprint': 'f' * 64}
    progress = deepcopy(w.EXPECTED_PROGRESS)
    selected = {'sha256': 'a' * 64, 'bytes': 138773451,
                'receipt': {'updates': 78, 'committed_exposures': 624, 'cursor': {'epoch': 0, 'index': 624}}}
    inspection = {'AdamW_step_min': 1, 'AdamW_step_max': 78,
                  'Python_and_Torch_CPU_RNG_payloads_validated': True, 'CUDA_RNG_restored_or_tested': False}
    h = {'path': '/tmp/fixture/final/checkpoints/payload.pth', 'sha256': 'a' * 64,
         'pointer_sha256': 'c' * 64, 'checkpoint_binding': {'exact78': True}, 'backbone_sha256': 'b' * 64}
    model = SimpleNamespace(_dinov3_candidate_id=w.CANDIDATE)
    def forbidden(*args, **kwargs):
        raise AssertionError('no optimizer or RNG restore in inference adapter')
    torch = SimpleNamespace(serialization=SimpleNamespace(clear_safe_globals=lambda: events.append('clear_safe_globals'),
                                                          get_safe_globals=lambda: []),
                            set_rng_state=forbidden, load=forbidden,
                            cuda=SimpleNamespace(set_rng_state_all=forbidden), optim=SimpleNamespace(AdamW=forbidden))
    def fingerprint(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
    def apply_head(model, value):
        events.append('apply_head_only')
        model.head = deepcopy(value)
    head = SimpleNamespace(__file__=str(head_path), SETTINGS={'fixed': True}, digest=fingerprint,
                           state_fingerprint=fingerprint, _load_head_state=apply_head,
                           head_state=lambda model: model.head)
    class PhaseStore:
        def __init__(self, *args, **kwargs):
            events.append('PhaseStore_bound')
        def selected(self, *, expected_pointer_sha256):
            assert expected_pointer_sha256 == h['pointer_sha256']
            events.append('select_exact_pointer')
            return selected
        def read(self, value):
            assert value is selected
            events.append('fullstate_read')
            return saved, progress
    state = ModuleType('mnc_harness.dinov3_7b_train_state_v1')
    state.__file__ = str(ROOT / 'mnc_harness/dinov3_7b_train_state_v1.py')
    state.PhaseStore = PhaseStore
    state.transport_namespace = lambda *args: events.append('fixed_transport') or object()
    contract = ModuleType('mnc_harness.dinov3_7b_train_contract_v1')
    contract.__file__ = str(ROOT / 'mnc_harness/dinov3_7b_train_contract_v1.py')
    typed = ModuleType('mnc_harness.dfine_checkpoint_migration')
    typed.__file__ = str(ROOT / 'mnc_harness/dfine_checkpoint_migration.py')
    import mnc_harness as host_package
    for module in (state, contract, typed):
        monkeypatch.setitem(sys.modules, module.__name__, module)
        monkeypatch.setattr(host_package, module.__name__.split('.')[-1], module, raising=False)
    def read(path, limit, pin):
        name = Path(path).name
        relative, expected = w.FULLSTATE[name]
        raw = (ROOT / 'mnc_harness' / relative).read_bytes()
        assert pin == expected and len(raw) <= limit and n.sha(raw) == pin
        return raw
    def inspect(torch, value):
        assert value is saved
        events.append('CPU_AdamW_and_RNG_inspection')
        return inspection
    inspector = SimpleNamespace(validate_cpu_state=inspect)
    def module(path, pin, name):
        assert Path(path).name == 'fixed-CPU-inspector.py' and pin == w.INSPECT[1]
        return inspector
    monkeypatch.setattr(n, 'private', lambda *args, **kwargs: None)
    monkeypatch.setattr(n, 'read', read)
    monkeypatch.setattr(n, 'module', module)
    pacer = SimpleNamespace(boundary=lambda stage, **kwargs: events.append('boundary:' + stage))
    return SimpleNamespace(w=w, torch=torch, model=model, h=h, head=head, registration={'phase_plan': {'phase': 'final'}},
                           pacer=pacer, events=events, saved=saved, selected=selected, progress=progress,
                           inspection=inspection, inspector=inspector)


def invoke(f):
    return f.w.load_intermediate_head(f.torch, f.model, f.h, f.head, f.registration, f.pacer)


def test_fullstate_CPU_gate_runs_before_head_apply_without_optimizer_or_RNG_restore(fullstate):
    f = fullstate
    result = invoke(f)
    assert f.events.index('select_exact_pointer') < f.events.index('fullstate_read')
    assert f.events.index('fullstate_read') < f.events.index('CPU_AdamW_and_RNG_inspection') < f.events.index('apply_head_only')
    proof = result['partial_state_qualification']
    assert proof['progress'] == f.w.EXPECTED_PROGRESS and proof['inspection']['AdamW_step_min'] == 1
    assert proof['optimizer_or_RNG_restored'] is False and proof['optimizer_steps_performed'] == 0
    assert proof['CUDA_training_resume_qualified'] is False and proof['original_failed_TRAIN_attempt_reclassified'] is False
    assert proof['uncommitted_tail_forward_count'] == 5 and result['training_evidence']['fit_complete'] is False


@pytest.mark.parametrize('damage', ['progress100', 'payload', 'receipt', 'CPU_inspection', 'RNG', 'pending_gradients', 'fit_complete'])
def test_inference_head_is_never_applied_when_fullstate_gate_fails(fullstate, damage):
    f = fullstate
    if damage == 'progress100':
        f.progress['optimizer_steps'] = 100
    elif damage == 'payload':
        f.selected['sha256'] = '0' * 64
    elif damage == 'receipt':
        f.selected['receipt']['committed_exposures'] = 800
    elif damage == 'CPU_inspection':
        def fail(*args):
            raise ValueError('explicit invalid saved AdamW state fixture')
        f.inspector.validate_cpu_state = fail
    elif damage == 'RNG':
        f.inspection['Python_and_Torch_CPU_RNG_payloads_validated'] = False
    elif damage == 'pending_gradients':
        f.saved['gradients_pending'] = True
    else:
        f.saved['evidence']['fit_complete'] = True
    with pytest.raises(ValueError):
        invoke(f)
    assert 'apply_head_only' not in f.events and not hasattr(f.model, 'head')


@pytest.fixture
def batches(sources):
    ids = ['sample-%02d' % i for i in range(32)]
    r = {'inputs': {'final': {k: {'sample_id': k} for k in reversed(ids)}},
         'fixed_batches': [ids[:16], ids[16:]], 'max_batches': 2, 'batch_size': 16,
         'protected_job_wall_seconds': 2700, 'worker_wall_seconds': 2400, 'total_protected_wall_seconds': 5400,
         'automatic_failure_retry': False, 'evaluation_run_id': 'fixed-evaluation-fixture',
         'diagnostic_policy': {'fixed_policy': True}}
    ledger = {'evaluation_run_id': r['evaluation_run_id'], 'attempts': [], 'completed': {'final': {}},
              'policy': deepcopy(r['diagnostic_policy']), 'total_wall_seconds': 0.}
    return SimpleNamespace(p=sources.p, r=r, ledger=ledger)


def complete_batch(f, number, seconds):
    ids = f.r['fixed_batches'][number]
    f.ledger['attempts'].append({'state': 'complete', 'requested_ids': ids[:], 'completed_ids': ids[:]})
    f.ledger['completed']['final'].update({k: {'sha256': 'a' * 64, 'bytes': 100} for k in ids})
    f.ledger['total_wall_seconds'] += seconds


def test_exact_two16_memberships_are_disjoint_and_no_third_batch_exists(batches):
    f = batches
    groups = f.p.fixed_batches(f.r)
    assert len(groups[0]) == len(groups[1]) == 16 and not set(groups[0]) & set(groups[1])
    assert set(groups[0]) | set(groups[1]) == set(f.r['inputs']['final'])
    phase, rows = f.p.next_screen_batch(f.r, f.ledger)
    assert phase == 'final' and [r['sample_id'] for r in rows] == groups[0]
    complete_batch(f, 0, 2700.)
    assert [r['sample_id'] for r in f.p.next_screen_batch(f.r, f.ledger)[1]] == groups[1]
    complete_batch(f, 1, 2700.)
    assert f.p.next_screen_batch(f.r, f.ledger) == (None, [])


@pytest.mark.parametrize('damage', ['failed', 'partial', 'duplicate_members', 'third_attempt', 'over_budget', 'reset_policy'])
def test_batch_failure_partial_output_or_budget_change_holds_without_retry(batches, damage):
    f = batches
    complete_batch(f, 0, 2700.)
    if damage == 'failed':
        f.ledger['attempts'][0]['state'] = 'failed'
    elif damage == 'partial':
        f.ledger['attempts'][0]['completed_ids'].pop()
    elif damage == 'duplicate_members':
        f.r['fixed_batches'][1][0] = f.r['fixed_batches'][0][0]
    elif damage == 'third_attempt':
        complete_batch(f, 1, 1.)
        f.ledger['attempts'].append(deepcopy(f.ledger['attempts'][-1]))
    elif damage == 'over_budget':
        f.ledger['total_wall_seconds'] = 2700.001
    else:
        f.ledger['policy'] = {}
    with pytest.raises(ValueError):
        f.p.next_screen_batch(f.r, f.ledger)


def test_cache_bytes_and_SHA_must_match_original_protected_image_receipt(sources):
    expected = {'one': {'sha256': 'a' * 64, 'bytes': 100}}
    sources.p.verify_cached_image_receipts(expected, {'outputs': expected}, {'one'})
    for key, value in (('sha256', 'b' * 64), ('bytes', 101)):
        changed = deepcopy(expected)
        changed['one'][key] = value
        with pytest.raises(ValueError, match='same_qualified_raw_prediction_required'):
            sources.p.verify_cached_image_receipts(changed, {'outputs': expected}, {'one'})


def test_head_qualification_precedes_prediction_and_batch_reservation_remains_inside_original_lock(sources, monkeypatch):
    worker = load('tools/lab-dinov3-7b-screen32-v2.py')
    original = builtins.compile
    captured = []
    def compile(source, *args, **kwargs):
        if isinstance(source, ast.Module):
            captured.extend(deepcopy(n) for n in source.body if isinstance(n, ast.FunctionDef) and n.name == 'run_entrypoint')
        return original(source, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(builtins, 'compile', compile)
        worker.namespace()
    assert len(captured) == 1
    text = ast.unparse(captured[0])
    assert text.index('load_intermediate_head(') < text.index('head.predict(')
    tree = ast.parse((ROOT / sources.p.BASE[0]).read_bytes())
    execute = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'execute')
    lock = next(n for n in ast.walk(execute) if isinstance(n, ast.With)
                and ast.unparse(n.items[0].context_expr) == 'p.own_candidate_and_device_lock()')
    inside = ast.unparse(lock)
    assert inside.index('next_batch(') < inside.index("ledger['attempts'].append(") < inside.index('p.stage_job(')
    assert sources.p.JOB_WALL == 2700 and sources.p.WORKER_WALL == 2400 and sources.p.TOTAL_WALL == 5400
