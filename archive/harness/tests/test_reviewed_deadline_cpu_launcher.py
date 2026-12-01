"""Actual local marker/history bytes + fake parent/OS lock, no network/process/ML."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest

from mnc_harness import dfine_deadline_recovery as contract

PROJECT=Path(__file__).parents[1]
SOURCE=PROJECT/'tools/run-reviewed-deadline-cpu-recovery.py'


def module():
    spec=importlib.util.spec_from_file_location('_reviewed_deadline_launcher_test',SOURCE)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


@pytest.fixture
def configured(tmp_path,monkeypatch):
    m=module();qa=tmp_path/'cpu';trainqa=tmp_path/'train';trainqa.mkdir();(qa/'registrations').mkdir(parents=True)
    # These original reports are retained raw immutable evidence, not fresh lab
    # or model execution. All writes below are private test copies only.
    rows=[]
    for job,pin in m.HISTORY:
        raw=(PROJECT/'qa-output/dfine-lab-training-v3'/(job+'.json')).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==pin
        (trainqa/(job+'.json')).write_bytes(raw);report=json.loads(raw)
        rows.append({k:report.get(k) for k in ('job_id','chunk_index','state','started_at','ended_at',
            'elapsed_wall_seconds','stop_reason','cleanup_verified')})
        rows[-1]['report_sha256']=pin
    ledger_value={'schema_version':1,'training_run_id':m.TRAINING_RUN,'identity_sha256':m.TRAINING_IDENTITY,
        'state':'blocked','active_job_id':None,'active_protected_job_id':None,'attempts':rows,
        'recoveries':[{'explicit_fixture':'preexisting migration'}]}
    path=trainqa/'runs'/m.TRAINING_IDENTITY/'run.json';path.parent.mkdir(parents=True)
    path.write_bytes(m.canonical(ledger_value));(path.parent/'controller.lock').write_bytes(b'0')
    registration=(PROJECT/'qa-output/dfine-deadline-generation/registrations'/(m.REGISTRATION_SHA+'.json')).read_bytes()
    assert hashlib.sha256(registration).hexdigest()==m.REGISTRATION_SHA
    (qa/'registrations'/(m.REGISTRATION_SHA+'.json')).write_bytes(registration)
    events=[];control={'locked':False,'mode':'success'};original=path.read_bytes()
    class Ledger:
        def __init__(self,identity):assert identity==m.TRAINING_IDENTITY;self.path=path
        def __enter__(self):
            assert not control['locked'];control['locked']=True;events.append('lock_enter')
            self.value=json.loads(path.read_bytes());self.pending_recovery=None;return self
        def attach_recovery(self,recovery):
            assert control['locked'] and recovery=={'explicit_fixture':'source-validated recovery context'}
            events.append('history_attach')
            if control['mode']=='pending_recovery':self.pending_recovery={}
        def __exit__(self,*args):assert control['locked'];control['locked']=False;events.append('lock_exit')
    train=SimpleNamespace(QA=trainqa,RunLedger=Ledger,load_fit_parent=lambda:events.append('fit_evidence'),
        parent_evidence=lambda:{'fit_evidence':{'explicit_fixture':True},'recovery':{'explicit_fixture':'source-validated recovery context'}},
        training_identity=lambda evidence:m.TRAINING_IDENTITY)
    def marker():return qa/'root-launch'/(m.REGISTRATION_SHA+'.json')
    fresh_raw=m.canonical({'explicit_fixture':'fresh resource observation'});fresh_sha=hashlib.sha256(fresh_raw).hexdigest()
    fresh_path=qa/'resources'/(fresh_sha+'.json')
    def poll(raw,*,registration):
        assert control['locked'];events.append('poll')
        assert hashlib.sha256(raw).hexdigest()==m.ORIGINAL_SHA and registration==contract.parse((qa/'registrations'/(m.REGISTRATION_SHA+'.json')).read_bytes())
        assert json.loads(marker().read_bytes())['state']=='reserved'
        if control['mode']=='poll_failure':raise OSError('PRIVATE_SENTINEL never recorded')
        if control['mode']=='interrupt':raise KeyboardInterrupt('PRIVATE_SENTINEL never recorded')
        fresh_path.parent.mkdir();fresh_path.write_bytes(fresh_raw)
        return {'path':str(fresh_path),'sha256':fresh_sha,'observed_at_unix':123.}
    def run(raw,clearance,*,registration,job_id):
        assert control['locked'];events.append('run');record=json.loads(marker().read_bytes())
        assert record['state']=='fresh_clearance_recorded' and record['job_id']==job_id
        assert str(UUID(job_id))==job_id and clearance==fresh_raw and hashlib.sha256(raw).hexdigest()==m.ORIGINAL_SHA
        if control['mode']=='run_failure':raise ValueError('PRIVATE_SENTINEL never recorded')
        if control['mode']=='ledger_mutation':path.write_bytes(m.canonical({**ledger_value,'state':'unexpected'}))
        state='deadline_generation_not_qualified' if control['mode']=='not_qualified' else 'deadline_generation_cpu_and_cleanup_verified'
        return {'path':str(qa/(job_id+'.json')),'sha256':'1'*64,'job_id':job_id,'state':state,'cleanup_verified':True}
    parent=SimpleNamespace(QA=qa,TRAIN_QA=trainqa,CONTRACT_SHA=m.CONTRACT_SHA,HELPER_SHA=m.HELPER_SHA,
        tools=lambda:(contract,),poll_resources=poll,run_protected=run)
    def load(path,pin,name):
        events.append('load_parent' if path==m.PARENT else 'load_train')
        if path==m.PARENT:assert pin==m.PARENT_SHA;return parent
        assert path==m.TRAIN and pin==m.TRAIN_SHA;return train
    monkeypatch.setattr(m,'load',load)
    return SimpleNamespace(m=m,parent=parent,train=train,control=control,events=events,path=path,
        before=original,ledger_value=ledger_value,marker=marker,qa=qa,trainqa=trainqa,fresh_path=fresh_path)


def test_default_inert_does_not_load_sources_or_touch_any_file(tmp_path,monkeypatch,capsys):
    m=module();monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(m,'load',lambda *a:pytest.fail('default invocation must be inert'))
    assert m.main([])==0 and not list(tmp_path.iterdir())
    assert json.loads(capsys.readouterr().out)=={'state':'not_executed','ssh_connected':False,'model_loaded':False}


def test_source_loader_hashes_exact_bytes_before_executing_local_python(tmp_path):
    m=module();path=tmp_path/'source.py';path.write_bytes(b'VALUE=7\n');pin=hashlib.sha256(path.read_bytes()).hexdigest()
    assert m.load(path,pin,'_explicit_launcher_source').VALUE==7
    path.write_bytes(b'raise AssertionError("must never run")\n')
    with pytest.raises(ValueError,match='parent_changed'):m.load(path,pin,'_explicit_launcher_changed')


def test_success_is_poll_then_fixed_cpu_with_one_uuid_under_same_lock_and_no_ledger_write(configured,capsys):
    t=configured;assert t.m.main(['--execute'])==0
    assert t.events==['load_parent','load_train','fit_evidence','lock_enter','history_attach','poll','run','lock_exit']
    record=json.loads(t.marker().read_bytes());assert record['state']=='deadline_generation_cpu_and_cleanup_verified'
    assert record['original_report_sha256']==t.m.ORIGINAL_SHA and record['original_ledger_sha256']==hashlib.sha256(t.before).hexdigest()
    assert record['job_id']==record['result']['job_id'] and record['fresh_clearance']['sha256']==hashlib.sha256(t.fresh_path.read_bytes()).hexdigest()
    assert record['contract_sha256']==t.m.CONTRACT_SHA and record['helper_sha256']==t.m.HELPER_SHA
    assert t.path.read_bytes()==t.before and not t.control['locked']
    assert not list(t.marker().parent.glob('*.tmp')) and 'PRIVATE_SENTINEL' not in capsys.readouterr().out


@pytest.mark.parametrize('mode,error',[('poll_failure',OSError),('run_failure',ValueError),('interrupt',KeyboardInterrupt)])
def test_failures_and_interrupt_preserve_known_marker_cost_inputs_and_release_lock(configured,mode,error):
    t=configured;t.control['mode']=mode
    with pytest.raises(error):t.m.main(['--execute'])
    record=json.loads(t.marker().read_bytes())
    assert record['state']=='interrupted_or_failed' and record['error_type']==error.__name__
    assert 'PRIVATE_SENTINEL' not in t.marker().read_text(encoding='utf8')
    assert t.path.read_bytes()==t.before and t.events[-1]=='lock_exit' and not t.control['locked']
    assert ('run' in t.events)==(mode=='run_failure')


def test_completed_but_unqualified_cpu_is_retained_and_never_called_success(configured):
    t=configured;t.control['mode']='not_qualified';assert t.m.main(['--execute'])==2
    record=json.loads(t.marker().read_bytes());assert record['state']=='deadline_generation_not_qualified'
    assert record['result']['cleanup_verified'] is True and t.path.read_bytes()==t.before


@pytest.mark.parametrize('prior',['success','failed','unknown'])
def test_existing_marker_blocks_duplicate_poll_and_cpu_without_reset(configured,prior):
    t=configured;t.marker().parent.mkdir();raw=t.m.canonical({'state':prior,'job_id':'previous-original'})
    t.marker().write_bytes(raw)
    with pytest.raises(FileExistsError):t.m.main(['--execute'])
    assert t.marker().read_bytes()==raw and 'poll' not in t.events and 'run' not in t.events
    assert t.path.read_bytes()==t.before and t.events[-1]=='lock_exit'
    assert not list(t.marker().parent.glob('*.tmp'))


@pytest.mark.parametrize('change',['two_rows','four_rows','row_order','cost','report_sha','active_train','active_cpu',
    'wrong_run','wrong_identity','wrong_state','bool_chunk','missing_lock','missing_ledger','pending_recovery'])
def test_exact_three_row_and_quiescent_ledger_admission_before_poll(configured,change):
    t=configured;value=deepcopy(t.ledger_value)
    if change=='two_rows':value['attempts'].pop(0)
    elif change=='four_rows':value['attempts'].append(deepcopy(value['attempts'][-1]))
    elif change=='row_order':value['attempts'].reverse()
    elif change=='cost':value['attempts'][0]['elapsed_wall_seconds']=0.
    elif change=='report_sha':value['attempts'][-1]['report_sha256']='0'*64
    elif change=='active_train':value['active_job_id']=t.m.ORIGINAL_JOB
    elif change=='active_cpu':value['active_protected_job_id']='reserved-unknown'
    elif change=='wrong_run':value['training_run_id']='another-run'
    elif change=='wrong_identity':value['identity_sha256']='0'*64
    elif change=='wrong_state':value['state']='paused'
    elif change=='bool_chunk':value['attempts'][1]['chunk_index']=True
    elif change=='pending_recovery':t.control['mode']='pending_recovery'
    t.path.write_bytes(t.m.canonical(value));before=t.path.read_bytes()
    if change=='missing_lock':(t.path.parent/'controller.lock').unlink()
    if change=='missing_ledger':t.path.unlink()
    with pytest.raises((ValueError,FileNotFoundError)):t.m.main(['--execute'])
    assert 'poll' not in t.events and 'run' not in t.events and not t.marker().exists() and not t.control['locked']
    if change!='missing_ledger':assert t.path.read_bytes()==before


def test_ledger_changed_by_unexpected_tool_is_detected_without_repair_or_success_marker(configured):
    t=configured;t.control['mode']='ledger_mutation'
    with pytest.raises(ValueError,match='original_ledger_changed'):t.m.main(['--execute'])
    assert t.path.read_bytes()!=t.before  # No reset/repair disguises the external mutation.
    record=json.loads(t.marker().read_bytes());assert record['state']=='interrupted_or_failed'
    assert record['result']['state']=='deadline_generation_cpu_and_cleanup_verified'
    assert t.events[-1]=='lock_exit'


def test_atomic_local_json_never_exposes_partial_or_overwrites_unknown_marker(tmp_path,monkeypatch):
    m=module();path=tmp_path/'marker.json';first=m.atomic_json(path,{'state':'reserved'})
    assert path.read_bytes()==first and path.stat().st_nlink==1
    with pytest.raises(FileExistsError):m.atomic_json(path,{'state':'replacement'})
    with pytest.raises(ValueError,match='marker_changed'):m.atomic_json(path,{'state':'replacement'},expected_raw=b'{}')
    assert path.read_bytes()==first
    real_replace=m.os.replace
    def fail(source,target):
        assert path.read_bytes()==first and json.loads(Path(source).read_bytes())=={'state':'fresh'}
        raise OSError('explicit atomic replacement failure')
    monkeypatch.setattr(m.os,'replace',fail)
    with pytest.raises(OSError):m.atomic_json(path,{'state':'fresh'},expected_raw=first)
    assert path.read_bytes()==first and not list(tmp_path.glob('*.tmp'))
    monkeypatch.setattr(m.os,'replace',real_replace)
    second=m.atomic_json(path,{'state':'finished'},expected_raw=first)
    assert path.read_bytes()==second and json.loads(second)['state']=='finished'


def test_fsync_failure_never_publishes_partial_marker_and_removes_only_own_temp(tmp_path,monkeypatch):
    m=module();path=tmp_path/'marker.json';other=tmp_path/'unrelated.txt';other.write_bytes(b'preserve')
    monkeypatch.setattr(m.os,'fsync',lambda *a:(_ for _ in ()).throw(OSError('fixture fsync failure')))
    with pytest.raises(OSError):m.atomic_json(path,{'state':'reserved'})
    assert not path.exists() and list(tmp_path.iterdir())==[other] and other.read_bytes()==b'preserve'


@pytest.mark.parametrize('change',['path','bytes'])
def test_untrusted_clearance_reference_never_reaches_protected_run(configured,monkeypatch,change):
    t=configured;original=t.parent.poll_resources
    def modified(*args,**kwargs):
        ref=original(*args,**kwargs)
        if change=='path':ref['path']=str(t.qa/'foreign.json')
        else:t.fresh_path.write_bytes(b'{"changed":true}')
        return ref
    monkeypatch.setattr(t.parent,'poll_resources',modified)
    with pytest.raises(ValueError,match='clearance_'):t.m.main(['--execute'])
    assert 'run' not in t.events and t.path.read_bytes()==t.before and t.events[-1]=='lock_exit'
    assert json.loads(t.marker().read_bytes())['state']=='interrupted_or_failed'


def test_all_frozen_execution_source_pins_remain_exact_and_launcher_has_no_ledger_mutator():
    m=module();expected={m.PARENT:m.PARENT_SHA,m.TRAIN:m.TRAIN_SHA,
        PROJECT/'mnc_harness/dfine_deadline_recovery.py':m.CONTRACT_SHA,
        PROJECT/'tools/verify-dfine-deadline-generation.py':m.HELPER_SHA}
    assert all(hashlib.sha256(path.read_bytes()).hexdigest()==pin for path,pin in expected.items())
    import ast
    tree=ast.parse(SOURCE.read_text(encoding='utf8'))
    assert not any(isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in
        {'save','reserve','finish','record_yield_status','attach_resource_yield'} for node in ast.walk(tree))
