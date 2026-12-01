"""Host fingerprint/sidecar correction only; original inference is not rerun."""
import base64
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def retained():
    path = ROOT / 'tools/run-lab-dinov3-7b-screen32-v3.py'
    spec = importlib.util.spec_from_file_location('_screen_v3_test_' + uuid4().hex, path)
    p = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = p
    spec.loader.exec_module(p)
    raw = (p.QA / (p.JOB + '.json')).read_bytes()
    assert p.sha(raw) == p.RAW_SHA
    report = json.loads(raw)
    artifact = report['artifacts']['artifacts']['prediction-index.json']
    index_raw = base64.b64decode(artifact['raw_base64'], validate=True)
    assert len(index_raw) == artifact['bytes'] and p.sha(index_raw) == artifact['sha256']
    index = json.loads(index_raw)
    original = (p.HOME / 'ledger.json').read_bytes()
    assert p.sha(original) == p.ORIGINAL_LEDGER_SHA
    registration = json.loads((p.HOME / 'registration.json').read_bytes())
    return SimpleNamespace(p=p, report=report, index=index, original=original, registration=registration)


def test_actual_e50_structured_fingerprints_normalize_to_their_SHA_without_mutation(retained):
    p, index = retained.p, retained.index
    head = index['partial_head_fingerprint']
    state = index['partial_state_qualification']['all_saved_state_fingerprint']
    before = deepcopy((head, state))
    assert head['tensor_count'] == 62 and head['tensor_bytes'] == 46229528
    assert p.fingerprint_sha(head, 'head') == head['sha256']
    assert p.fingerprint_sha(state, 'state') == state['sha256']
    assert {p.fingerprint_sha(deepcopy(head), 'head'), p.fingerprint_sha(head, 'head')} == {head['sha256']}
    assert (head, state) == before


@pytest.mark.parametrize('kind,field,value', [
    ('head', 'algorithm', 'other'), ('state', 'sha256', 'not-a-SHA'),
    ('head', 'tensor_count', 0), ('state', 'tensor_count', True),
    ('state', 'container_count', -1),
])
def test_changed_fingerprint_algorithm_SHA_or_count_is_rejected(retained, kind, field, value):
    original = retained.index['partial_head_fingerprint'] if kind == 'head' else retained.index['partial_state_qualification']['all_saved_state_fingerprint']
    changed = deepcopy(original)
    changed[field] = value
    with pytest.raises(ValueError, match='original_structured_fingerprint_schema_required'):
        retained.p.fingerprint_sha(changed, kind)


@pytest.fixture
def sidecar(retained, tmp_path, monkeypatch):
    p = retained.p
    home, qa = tmp_path / 'retained', tmp_path / 'qualification'
    home.mkdir()
    qa.mkdir()
    (home / 'ledger.json').write_bytes(retained.original)
    monkeypatch.setattr(p, 'HOME', home)
    monkeypatch.setattr(p, 'QA', qa)
    monkeypatch.setattr(p, 'SIDECAR', qa / 'first-batch-sidecar.json')
    monkeypatch.setattr(p, 'LEDGER', home / 'ledger-v3.json')
    old = p.original_ledger()
    completed = deepcopy(retained.index['outputs'])
    ids = old['attempts'][0]['requested_ids']
    assert sorted(completed) == ids and len(ids) == 16
    assert retained.report['exit_code'] == 0 and retained.report['cleanup_verified'] is True
    side = {'purpose': 'completed_e50_inference_qualified_after_local_schema_fix_v3', 'job_id': p.JOB,
        'registration_sha256': p.sha(p.canonical(retained.registration)),
        'original_report_sha256': p.RAW_SHA, 'original_failed_ledger_sha256': p.ORIGINAL_LEDGER_SHA,
        'original_failed_host_row': deepcopy(old['attempts'][0]), 'original_host_outcome': 'failed',
        'original_host_cost_seconds': old['total_wall_seconds'], 'original_worker_exit_code': 0,
        'two_typed_cleanup_verified': True, 'SSH_closed': True, 'original_TRAIN_attempt_reclassified': False,
        'head_fingerprint': deepcopy(retained.index['partial_head_fingerprint']),
        'all_saved_state_fingerprint': deepcopy(retained.index['partial_state_qualification']['all_saved_state_fingerprint']),
        'completed_ids': ids[:], 'completed_images': completed, 'metadata_readback_cost_seconds': .25}
    ledger = deepcopy(old)
    ledger['completed']['final'] = deepcopy(completed)
    ledger['total_wall_seconds'] += .25
    def save():
        raw = p.canonical(side)
        p.SIDECAR.write_bytes(raw)
        ledger['completed_first_batch_qualification'] = {'path': str(p.SIDECAR), 'sha256': p.sha(raw)}
        p.LEDGER.write_bytes(p.canonical(ledger))
    save()
    return SimpleNamespace(p=p, side=side, ledger=ledger, old=old, save=save,
                           original_bytes=retained.original, registration=retained.registration)


def test_exact_sidecar_qualifies_only_a_temporary_inference_view_and_preserves_original_failed_row(sidecar):
    f = sidecar
    before = deepcopy(f.ledger)
    assert f.p.qualify_sidecar(f.ledger) == f.side
    row = f.ledger['attempts'][0]
    view = f.p.inference_row({'registration_sha256': f.side['registration_sha256']}, row, 0)
    assert view['state'] == 'complete' and view['original_local_host_outcome'] == 'failed'
    assert view['report_sha256'] == f.p.RAW_SHA and view['completed_ids'] == f.side['completed_ids']
    assert row['state'] == 'failed' and row['elapsed_wall_seconds'] == pytest.approx(1930.656)
    assert f.ledger == before
    other = {'job_id': 'a-new-failed-job', 'state': 'failed'}
    assert f.p.inference_row({}, other, 1) is other
    assert (f.p.HOME / 'ledger.json').read_bytes() == f.original_bytes


@pytest.mark.parametrize('damage', ['raw_SHA', 'cleanup', 'different_row', 'cache_SHA', 'negative_cost', 'nonfinite_cost', 'bool_cost'])
def test_sidecar_cannot_hide_different_receipt_row_cache_or_refund_cost(sidecar, damage):
    f = sidecar
    if damage == 'raw_SHA':
        f.side['original_report_sha256'] = '0' * 64
    elif damage == 'cleanup':
        f.side['two_typed_cleanup_verified'] = False
    elif damage == 'different_row':
        f.ledger['attempts'][0]['job_id'] = str(uuid4())
    elif damage == 'cache_SHA':
        first = next(iter(f.ledger['completed']['final']))
        f.ledger['completed']['final'][first]['sha256'] = '0' * 64
    elif damage == 'negative_cost':
        f.side['metadata_readback_cost_seconds'] = -1.
    elif damage == 'nonfinite_cost':
        f.side['metadata_readback_cost_seconds'] = float('inf')
    else:
        f.side['metadata_readback_cost_seconds'] = True
    # JSON permits an Infinity fixture for the explicit finite-number gate.
    raw = json.dumps(f.side, sort_keys=True, separators=(',', ':')).encode()
    f.p.SIDECAR.write_bytes(raw)
    f.ledger['completed_first_batch_qualification']['sha256'] = f.p.sha(raw)
    with pytest.raises(ValueError):
        f.p.qualify_sidecar(f.ledger)
    assert (f.p.HOME / 'ledger.json').read_bytes() == f.original_bytes


def test_second_fixed16_is_selected_without_repeating_first_or_rewriting_ledger(sidecar):
    f = sidecar
    m = f.p.namespace()
    before = deepcopy(f.ledger)
    phase, samples = m.next_batch(f.registration, f.ledger)
    assert phase == 'final'
    assert [s['sample_id'] for s in samples] == f.registration['fixed_batches'][1]
    assert not set(f.side['completed_ids']) & {s['sample_id'] for s in samples}
    assert f.ledger == before and f.ledger['attempts'][0]['state'] == 'failed'
    assert f.ledger['total_wall_seconds'] == pytest.approx(1930.906)
    assert (f.p.HOME / 'ledger.json').read_bytes() == f.original_bytes


@pytest.mark.parametrize('damage', ['generic_failure', 'wrong_registration', 'exhausted_budget'])
def test_sidecar_does_not_create_generic_failed_retry_or_reset_original5400_budget(sidecar, damage):
    f = sidecar
    m = f.p.namespace()
    registration = deepcopy(f.registration)
    if damage == 'generic_failure':
        f.ledger['attempts'][0]['job_id'] = str(uuid4())
    elif damage == 'wrong_registration':
        registration['evaluation_run_id'] = str(uuid4())
    else:
        f.ledger['total_wall_seconds'] = 2700.001
    with pytest.raises(ValueError):
        m.next_batch(registration, f.ledger)
    assert (f.p.HOME / 'ledger.json').read_bytes() == f.original_bytes


def test_new_empty_run_is_rejected_and_execute_uses_separate_ledger(sidecar):
    f = sidecar
    m = f.p.namespace()
    with pytest.raises(ValueError, match='qualified_first_batch_ledger_required'):
        m.empty_ledger(f.registration)
    assert 'ledger-v3.json' in m.execute.__code__.co_consts
    assert 'ledger.json' not in m.execute.__code__.co_consts
    assert (f.p.HOME / 'ledger.json').read_bytes() == f.original_bytes
