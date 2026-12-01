"""Frozen writer fault injection with stdlib fake tensors; no ML execution."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness.adapters import dfine_worker_v4 as worker
from mnc_harness.dfine_training import TrainSettings


def fake_torch():
    def save(state,stream):stream.write(json.dumps(state,sort_keys=True).encode())
    return SimpleNamespace(is_tensor=lambda _:False,save=save,get_rng_state=lambda:[],
        cuda=SimpleNamespace(get_rng_state_all=lambda:[]),
        load=lambda *a,**k:pytest.fail('hash mismatch must reject before deserialization'))


def write(path,updates):
    settings=TrainSettings();model=SimpleNamespace(state_dict=lambda:{'synthetic_parameter':updates})
    optimizer=SimpleNamespace(state_dict=lambda:{'synthetic_optimizer':updates})
    scaler=SimpleNamespace(state_dict=lambda:{})
    return worker._save_checkpoint(fake_torch(),path,model,optimizer,scaler,binding={'explicit_fixture':True},
        settings=settings,cursor={'epoch':0 if updates==50 else 1,'index':800 if updates==50 else 0},
        updates=updates,exposures=800 if updates==50 else 998)


def test_frozen_publication_gap_is_real_but_not_a_diagnosis_of_actual_bytes(tmp_path,monkeypatch):
    assert hashlib.sha256(Path(worker.__file__).read_bytes()).hexdigest()=='1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e'
    checkpoint=tmp_path/'latest.pth';write(checkpoint,50)
    receipt=checkpoint.with_suffix('.receipt.json');original=receipt.read_bytes();old=json.loads(original)
    def interrupted(*args):raise InterruptedError('explicit fake kill after payload replace')
    monkeypatch.setattr(worker,'_atomic_json',interrupted)
    with pytest.raises(InterruptedError):write(checkpoint,63)
    assert receipt.read_bytes()==original
    assert worker.file_hash(checkpoint)!=old['sha256']
    # This is only the synthetic fixture's actual internal content. It makes no
    # claim about dd7713's unknown on-disk payload or which update it contains.
    assert json.loads(checkpoint.read_bytes())['updates']==63 and old['updates']==50
    with pytest.raises(ValueError,match='resume_checkpoint_binding_changed'):
        worker._restore_checkpoint(fake_torch(),checkpoint,None,None,None,binding={'explicit_fixture':True},settings=TrainSettings())


def test_interrupt_before_payload_replace_preserves_previous_pair(tmp_path,monkeypatch):
    checkpoint=tmp_path/'latest.pth';write(checkpoint,50)
    old_payload=checkpoint.read_bytes();old_receipt=checkpoint.with_suffix('.receipt.json').read_bytes()
    replace=Path.replace
    def interrupted(path,target):
        if target==checkpoint:raise InterruptedError('explicit fake kill before payload replace')
        return replace(path,target)
    monkeypatch.setattr(Path,'replace',interrupted)
    with pytest.raises(InterruptedError):write(checkpoint,63)
    assert checkpoint.read_bytes()==old_payload and checkpoint.with_suffix('.receipt.json').read_bytes()==old_receipt
    assert worker.file_hash(checkpoint)==json.loads(old_receipt)['sha256']
