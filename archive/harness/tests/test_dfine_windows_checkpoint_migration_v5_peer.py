"""V5 CONTROL completion only; small files/fake publisher, no native/ML."""
from copy import deepcopy
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

PROJECT=Path(__file__).resolve().parents[1]


@pytest.fixture
def parent():
    path=PROJECT/'tools/run-dfine-windows-checkpoint-migration-v5.py'
    spec=importlib.util.spec_from_file_location('_windows_migration_v5_peer',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def call(kind,seconds=.12,retries=0):
    return {'kind':kind,'budget_seconds':.5,'elapsed_seconds':seconds,'attempts':retries+1,
        'retries':retries,'retry_winerrors':[5]*retries,'atomic_publish_succeeded':True,
        'same_prepared_temporary':True,'sample_values_regenerated':False,'immutable_payload_or_source_modified':False}


def summary(parent,count=5):
    return {'publisher_sha256':parent.c.FROZEN_SOURCES['mnc_harness/dfine_windows_control_publish.py'],
        'budget_seconds':.5,'completed_calls':count,'failed_calls':0,'total_retries':1,
        'maximum_publication_seconds':.12,'retry_winerrors':{'5':1},
        'last_by_kind':{'heartbeat':call('heartbeat',retries=1),'report':call('report')},
        'sample_values_regenerated':False,'immutable_payload_or_source_modified':False}


def test_late_completed_control_publication_is_accepted_without_timestamp_reset(parent):
    value=summary(parent);value['last_by_kind']['report']['elapsed_seconds']=.49
    value['maximum_publication_seconds']=.49
    parent.validate_publication(value)
    assert value['last_by_kind']['heartbeat']['elapsed_seconds']==.12


@pytest.mark.parametrize('change',['failed','late','unknown_code','wrong_publisher','not_atomic','new_bytes'])
def test_unknown_or_incomplete_publication_never_qualifies(parent,change):
    value=summary(parent)
    if change=='failed':value['failed_calls']=1
    elif change=='late':value['maximum_publication_seconds']=.501
    elif change=='unknown_code':value['retry_winerrors']={'32':1}
    elif change=='wrong_publisher':value['publisher_sha256']='0'*64
    elif change=='not_atomic':value['last_by_kind']['report']['atomic_publish_succeeded']=False
    elif change=='new_bytes':value['last_by_kind']['heartbeat']['sample_values_regenerated']=True
    with pytest.raises(ValueError):parent.validate_publication(value)


@pytest.fixture
def completed_marker(parent,tmp_path,monkeypatch):
    job=str(uuid4());root=tmp_path/'runtime';cwd=root/job;cwd.mkdir(parents=True)
    monkeypatch.setattr(parent,'ROOT',root);monkeypatch.setattr(parent,'REGISTRATION_SHA','a'*64)
    context={'registration':{'sources':{'parent':{'sha256':'b'*64}}}}
    # Internal actual CPU validation is separately covered by the owner main
    # fixture; this sentinel isolates the *additional* late publication gate.
    monkeypatch.setattr(parent,'validate_execution',lambda report,context:{'internal_cpu_gate':'explicit_peer_sentinel'})
    report={'job_id':job,'control_publication':summary(parent)}
    receipt={'schema_version':1,'purpose':'completed_windows_control_report_publication_v1','job_id':job,
        'report_sha256':parent.c.fingerprint(report),'parent_source_sha256':'b'*64,'registration_sha256':'a'*64,
        'cleanup_verified':True,'remaining_processes':0,'control_publication':summary(parent,6)}
    path=cwd/'control-publication-receipt.json'
    return SimpleNamespace(parent=parent,context=context,report=report,receipt=receipt,path=path)


def test_external_qualification_requires_one_completed_final_publish_marker(completed_marker):
    f=completed_marker;f.path.write_bytes(f.parent.c.canonical(f.receipt))
    proof=f.parent.validate_success(f.report,context=f.context)
    assert proof['control_publication_receipt_sha256']==f.parent.c.fingerprint(f.receipt)


@pytest.mark.parametrize('change',['missing','report_sha','same_count','unknown_cleanup','changed_heartbeat'])
def test_late_marker_unknown_or_unbound_cannot_qualify(completed_marker,change):
    f=completed_marker
    if change=='report_sha':f.receipt['report_sha256']='c'*64
    elif change=='same_count':f.receipt['control_publication']['completed_calls']=5
    elif change=='unknown_cleanup':f.receipt['cleanup_verified']=None
    elif change=='changed_heartbeat':f.receipt['control_publication']['last_by_kind']['heartbeat']['elapsed_seconds']=.11
    if change!='missing':f.path.write_bytes(f.parent.c.canonical(f.receipt))
    with pytest.raises((ValueError,FileNotFoundError)):f.parent.validate_success(f.report,context=f.context)


def test_scoped_control_write_copies_snapshot_and_checks_live_freshness(parent,tmp_path,monkeypatch):
    job=str(uuid4());cwd=tmp_path/job;cwd.mkdir();qa=tmp_path/'qa';qa.mkdir()
    monkeypatch.setattr(parent,'QA',qa);calls=[];fresh=[]
    def publish(path,value,**kwargs):
        kwargs['check_fresh']();calls.append((path,deepcopy(value)))
        return call('report',seconds=.19,retries=2)
    state={'publisher':SimpleNamespace(publish_control=publish),'runtime':None,'cwd':cwd,'job_id':job,
        'sampler':SimpleNamespace(assert_fresh=lambda:fresh.append('actual_sampler')),'live':True,
        'completed':3,'failed':0,'retries':0,'maximum':.1,'codes':{},'last':{'heartbeat':call('heartbeat')}}
    monkeypatch.setattr(parent,'_CONTROL',state)
    report={'job_id':job,'cwd':str(cwd),'cleanup_verified':True,'remaining_processes':0}
    parent.write(qa/(job+'.json'),report)
    assert fresh==['actual_sampler'] and 'control_publication' not in report
    assert calls[0][1]['control_publication']['completed_calls']==3
    assert state['completed']==4 and state['retries']==2 and state['maximum']==.19
    assert state['last']['report']['elapsed_seconds']==.19
    # A payload/source writer is the unchanged single-attempt writer, never
    # routed through this special CONTROL policy.
    parent.write(cwd/'source.json',{'value':1})
    assert len(calls)==1 and state['completed']==4


@pytest.mark.parametrize('failure',[PermissionError,KeyboardInterrupt])
def test_publication_failure_or_cancel_keeps_original_cleanup_and_cost(parent,tmp_path,monkeypatch,failure):
    job=str(uuid4());cwd=tmp_path/job;cwd.mkdir();qa=tmp_path/'qa';qa.mkdir();monkeypatch.setattr(parent,'QA',qa)
    error=failure();observed=[]
    def publish(*args,**kwargs):kwargs['check_fresh']();raise error
    state={'publisher':SimpleNamespace(publish_control=publish),'runtime':SimpleNamespace(
        host_resources=lambda p:{'explicit_fixture':True},check_host=lambda v:observed.append(v)),
        'cwd':cwd,'job_id':job,'sampler':None,'live':False,'completed':3,'failed':0,'retries':0,'maximum':.1,'codes':{},'last':{}}
    monkeypatch.setattr(parent,'_CONTROL',state)
    report={'job_id':job,'cwd':str(cwd),'cleanup_verified':True,'remaining_processes':0,'elapsed_wall_seconds':7.25}
    retained=deepcopy(report)
    with pytest.raises(failure) as raised:parent.write(qa/(job+'.json'),report)
    assert raised.value is error and report==retained and state['failed']==1 and state['completed']==3
    assert observed==[{'explicit_fixture':True}]
