"""Pure transaction-profile parent checks. No ML, SSH or model fixtures."""
import ast
import base64
import copy
import hashlib
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT=Path(__file__).resolve().parent.parent


def load(name='run-lab-dfine-dev-v3.py'):
    path=PROJECT/'tools'/name
    spec=importlib.util.spec_from_file_location('_transaction_dev_parent_test',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


@pytest.fixture
def parent():return load()


@pytest.fixture
def context():
    job='00000000-0000-4000-8000-0bb5de138389'
    path='/tmp/mnc-harness-1015/'+job+'/training/checkpoints/checkpoint-u00000063-'+'a'*32+'.pth'
    return {'trained':{'report':{'job_id':job},'checkpoint':{'path':path,'updates':63,
        'receipt':{'path':path.removesuffix('.pth')+'.receipt.json','sha256':'b'*64},
        'checkpoint_protocol':'immutable_generation_commit_pointer_v1'}}}


def test_default_inert_and_actual_registered_sources(parent,capsys):
    assert parent.main([])==0
    assert '"state": "not_executed"' in capsys.readouterr().out
    guard=parent.guard_module()
    assert parent.TRAIN_CLIENT_SHA == parent.digest(parent.TRAIN_CLIENT.read_bytes())
    assert parent.TRAIN_GUARD_SHA == parent.digest((PROJECT/'mnc_harness/lab_training_guard_v5.py').read_bytes())
    assert guard.INFERENCE_TRAIN_CLIENT_SHA256 == parent.TRAIN_CLIENT_SHA


@pytest.mark.parametrize('worker',[
    'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e',
    '1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e',
])
def test_registered_profile_requires_transaction_worker(parent,monkeypatch,worker):
    guard=SimpleNamespace(INFERENCE_TRAIN_CLIENT_SHA256='c'*64,
        TRAINING_GUARD_SHA256='d'*64,INFERENCE_WORKER_SHA256=worker)
    monkeypatch.setattr(parent,'frozen_module',lambda *args:guard)
    monkeypatch.setattr(parent,'TRAIN_CLIENT_SHA','c'*64)
    monkeypatch.setattr(parent,'TRAIN_GUARD_SHA','d'*64)
    if worker==parent.WORKER_SHA:assert parent.guard_module() is guard
    else:
        with pytest.raises(ValueError,match='training_profile_not_registered'):parent.guard_module()


def test_generation_basename_preserved(parent,context,tmp_path):
    path=parent.checkpoint_model_path(context,tmp_path)
    assert path==tmp_path/'model'/('checkpoint-u00000063-'+'a'*32+'.pth')


@pytest.mark.parametrize('change',[
    {'path':'/tmp/mnc-harness-1015/other/training/latest.pth'},
    {'updates':True},{'updates':0},{'updates':64},
    {'checkpoint_protocol':'legacy'},
    {'receipt':{'path':'/tmp/other.receipt.json','sha256':'b'*64}},
])
def test_generation_substitution_rejected(parent,context,tmp_path,change):
    context['trained']['checkpoint'].update(change)
    with pytest.raises(ValueError):parent.checkpoint_model_path(context,tmp_path)


def publication(parent):
    trained={'checkpoint':{},'report':{'post_exit_audit':{}}}
    for field in ('receipt','commit','pointer'):
        path='/tmp/explicit-test-only/'+field+'.json';value={'purpose':'explicit_test_'+field}
        raw=parent.canonical(value);sha=parent.digest(raw)
        trained['checkpoint'][field]={'path':path,'sha256':sha}
        trained['report']['post_exit_audit']['checkpoint_'+field]={
            'path':path,'sha256':sha,'bytes':len(raw),'value':value,
            'raw_base64':base64.b64encode(raw).decode()}
    return trained


def test_all_three_raw_publication_documents(parent):
    trained=publication(parent);rows=parent.checkpoint_publication_documents(trained)
    assert len(rows)==3
    for pin,raw in rows:assert parent.digest(raw)==pin['sha256']


def test_related_metadata_is_pinned_deduplicated_and_scoped(parent):
    trained=publication(parent)
    folder='/tmp/mnc-harness-1015/00000000-0000-4000-8000-0bb5de138389/training'
    trained['checkpoint']['path']=folder+'/checkpoints/checkpoint-u00000063-'+'a'*32+'.pth'
    for field in ('receipt','commit','pointer'):
        path=(folder+'/latest.checkpoint.json' if field=='pointer' else
            trained['checkpoint']['path'].removesuffix('.pth')+'.'+field+'.json')
        trained['checkpoint'][field]['path']=path
        trained['report']['post_exit_audit']['checkpoint_'+field]['path']=path
    audit=trained['report']['post_exit_audit'];audit['checkpoint_related_metadata']=[copy.deepcopy(audit['checkpoint_pointer'])]
    assert len(parent.checkpoint_publication_documents(trained))==3
    extra=copy.deepcopy(audit['checkpoint_commit']);extra['path']=folder+'/checkpoints/checkpoint-u00000050-'+'b'*32+'.commit.json'
    audit['checkpoint_related_metadata'].append(extra)
    assert len(parent.checkpoint_publication_documents(trained))==4
    extra['path']='/tmp/outside.commit.json'
    with pytest.raises(ValueError,match='scope_changed'):parent.checkpoint_publication_documents(trained)


@pytest.mark.parametrize('field',['receipt','commit','pointer'])
@pytest.mark.parametrize('change',[
    {'sha256':'0'*64},{'bytes':False},{'bytes':16385},
    {'value':{'changed':True}},{'path':'/tmp/other'},
    {'raw_base64':base64.b64encode(b'{}').decode()},
])
def test_publication_raw_substitution_rejected(parent,field,change):
    trained=publication(parent)
    trained['report']['post_exit_audit']['checkpoint_'+field].update(change)
    with pytest.raises(ValueError):parent.checkpoint_publication_documents(trained)


def test_typed_retired_kernel_evidence(parent):
    guard=SimpleNamespace(ProcessIdentity=lambda **v:SimpleNamespace(**v),CgroupEvidence=lambda **v:v)
    value={'members':[1],'cpu_affinities':[[1,[0,1,2,3]]],'nice_values':[[1,19]],
        'member_identities':[{'pid':1,'uid':1015}],
        'retired_members':[{'pid':2,'classification':'kernel_observed_retired_pid'}]}
    result=parent.control_from_json(guard,value)
    assert result['members']==(1,) and result['member_identities'][0].uid==1015
    assert result['retired_members'][0]['pid']==2


def test_unrelated_frozen_parent_functions_and_scorer_unchanged():
    def nodes(path):
        source=path.read_text(encoding='utf-8').replace('lab_dfine_inference_guard_v4.py','lab_dfine_inference_guard_v3.py')
        return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(source).body
                if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    old=nodes(PROJECT/'tools/run-lab-dfine-dev-v2.py');new=nodes(PROJECT/'tools/run-lab-dfine-dev-v3.py')
    changed={'guard_module','reconstruct_spec','control_from_json','make_batch','evaluation_registration','evaluate_complete','main'}
    assert set(new)-set(old)=={'checkpoint_model_path','checkpoint_publication_documents'}
    for name in set(old)-changed:assert new[name]==old[name],name
    assert hashlib.sha256((PROJECT/'mnc_harness/dfine_evaluation.py').read_bytes()).hexdigest()=='c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'
