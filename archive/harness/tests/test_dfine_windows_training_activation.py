"""Activation fixtures reuse real core code; no native processes or model calls."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_dfine_windows_training import module,capability_report,main_context
from mnc_harness import dfine_windows_training_contract as c

ROOT=Path(__file__).resolve().parents[1]


def activation():return module('tools/run-dfine-windows-training-activated.py','_explicit_fake_windows_train_activation')


def test_frozen_core_sources_are_unchanged_and_default_activation_creates_nothing(tmp_path,monkeypatch,capsys):
    a=activation();assert c.digest(a.CORE_PARENT.read_bytes())==a.CORE_PARENT_SHA
    assert c.digest(a.CONTRACT.read_bytes())==a.CONTRACT_SHA
    monkeypatch.setattr(a,'PROJECT',tmp_path)
    assert a.REGISTRATION_SHA is None and a.main([])==0 and a.main(['--execute'])==2
    assert list(tmp_path.iterdir())==[] and 'registration_pending' in capsys.readouterr().out


@pytest.mark.parametrize('change',[None,'core_path','core_sha','registration_path','unknown_key','schema_bool'])
def test_only_exact_fixed_activation_config_can_supply_registration_sha(monkeypatch,change):
    a=activation();a.REGISTRATION_SHA='a'*64
    value={'schema_version':1,'purpose':'reviewed_fixed_windows_same_run_training_activation_v1',
        'review_ref':'repository:explicit-test','core_parent':{'path':'tools/run-dfine-windows-training.py','sha256':a.CORE_PARENT_SHA},
        'core_registration':{'path':'configs/dfine-windows-training-v1.json','sha256':'b'*64}}
    if change=='core_path':value['core_parent']['path']='tools/other.py'
    elif change=='core_sha':value['core_parent']['sha256']='f'*64
    elif change=='registration_path':value['core_registration']['path']='configs/other.json'
    elif change=='unknown_key':value['command']='not-an-authority'
    elif change=='schema_bool':value['schema_version']=True
    reads=[]
    def raw(path,pin,limit):reads.append((path,pin,limit));return c.canonical(value)
    metadata=SimpleNamespace(bounded_raw=raw,parse=json.loads)
    contract=SimpleNamespace(MIGRATION=c.MIGRATION,load=lambda *args:metadata,sha=c.sha)
    parent=SimpleNamespace(c=SimpleNamespace(__file__=str(a.CONTRACT)),REGISTRATION=a.CORE_REGISTRATION,REGISTRATION_SHA=None)
    def load(path,pin,name):
        if path==a.CONTRACT:assert pin==a.CONTRACT_SHA;return contract
        assert path==a.CORE_PARENT and pin==a.CORE_PARENT_SHA;return parent
    monkeypatch.setattr(a,'source_module',load)
    if change is not None:
        with pytest.raises(ValueError,match='fixed_registration'):a.core_parent()
        assert parent.REGISTRATION_SHA is None
    else:
        assert a.core_parent() is parent and parent.REGISTRATION_SHA=='b'*64
        assert reads==[(a.REGISTRATION,'a'*64,65536),(a.CORE_REGISTRATION,'b'*64,65536),(a.CONTRACT,a.CONTRACT_SHA,512*1024)]


def completed(main_context,monkeypatch):
    p=main_context;a=activation();parent=p.parent
    expected={'purpose':'explicit-fake-fixed-activation','entrypoint_sha256':'7'*64}
    monkeypatch.setattr(a,'core_parent',lambda:parent);monkeypatch.setattr(a,'activation_provenance',lambda _:deepcopy(expected))
    gpu_id=None;events=[]
    def stage(context,manifest,*,gpu,job_id):
        nonlocal gpu_id
        state=json.loads((parent.ROOT/'run.json').read_bytes())
        assert state['active_stage_job_id']==job_id
        value=deepcopy(p.p.report['gpu_stage' if gpu else 'audit_stage'])
        value.update(job_id=job_id,cwd=str(parent.ROOT/job_id),elapsed_wall_seconds=.000001)
        body=value['result.json']['value']
        if gpu:gpu_id=job_id
        else:assert events==['gpu_cleaned'];body['gpu_stage_job_id']=gpu_id
        value['result.json'].update(path=str(parent.ROOT/job_id/'result.json'),sha256=c.fingerprint(body))
        path=parent.QA/(job_id+'.json');parent.write(path,value);events.append('gpu_cleaned' if gpu else 'cpu_cleaned')
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage)
    result=a.execute();assert result['state']=='capability_verified' and events==['gpu_cleaned','cpu_cleaned']
    report=json.loads(Path(result['report']['path']).read_bytes());context=a.prepare()
    return SimpleNamespace(a=a,parent=parent,report=report,context=context,expected=expected)


def test_activation_real_core_main_retains_attempt_and_both_stage_provenance(main_context,monkeypatch):
    p=completed(main_context,monkeypatch);proof=p.a.validate_success(p.report,context=p.context)
    assert proof['state']=='windows_resume_capability_and_cleanup_verified' and proof['durable_checkpoint']['updates']==451
    assert proof['activation_provenance']==p.expected and proof['training_completed'] is False
    assert p.report['original_lab_history']==p.context['original_history']


@pytest.mark.parametrize('change',['attempt_provenance','context_provenance','stage_provenance','stage_bytes','cost'])
def test_changed_activation_or_stage_or_cost_cannot_qualify(main_context,monkeypatch,change):
    p=completed(main_context,monkeypatch);a=p.a;report=p.report
    if change=='attempt_provenance':report['training_activation_provenance']={}
    elif change=='context_provenance':p.context['training_activation_provenance']={}
    elif change in ('stage_provenance','stage_bytes'):
        pin=report['gpu_report'];path=Path(pin['path']);body=json.loads(path.read_bytes())
        if change=='stage_provenance':body['training_activation_provenance']={}
        else:body['elapsed_wall_seconds']+=1
        path.write_bytes(c.canonical(body));pin['sha256']=c.digest(path.read_bytes())
    else:report['elapsed_wall_seconds']=None
    # Explicitly rehash the forged records so the test exercises semantic replay,
    # not merely a stale SHA in the outer report/ledger.
    path=p.parent.QA/(report['attempt_id']+'-attempt.json');path.write_bytes(c.canonical(report))
    ledger=json.loads((p.parent.ROOT/'run.json').read_bytes());ledger['attempts'][0]['report']['sha256']=c.digest(path.read_bytes())
    if change=='cost':ledger['attempts'][0]['elapsed_wall_seconds']=None
    (p.parent.ROOT/'run.json').write_bytes(c.canonical(ledger))
    with pytest.raises(ValueError):a.validate_success(report,context=p.context)
