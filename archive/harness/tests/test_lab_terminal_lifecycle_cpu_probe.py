"""Explicit fake process/transport/proc facts only; never Linux or GPU execution."""
import base64
from copy import deepcopy
from dataclasses import asdict,replace
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from mnc_harness import lab_owned_worker_reap_guard as guard

PROJECT=Path(__file__).resolve().parents[1]


def load(relative,name):
    spec=importlib.util.spec_from_file_location(name,PROJECT/relative);value=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value);return value


@pytest.fixture
def parent(monkeypatch):
    value=load('tools/run-lab-terminal-lifecycle-cpu-probe.py','_terminal_parent_fixture')
    actual=hashlib.sha256(value.WORKER.read_bytes()).hexdigest()
    assert value.WORKER_SHA in (None,actual)
    if value.WORKER_SHA is None:monkeypatch.setattr(value,'WORKER_SHA',actual)
    return value


def fact(identity,main,parent,now,*,absent=False,terminal=False):
    return {'schema_version':1,'purpose':'bounded_terminal_candidate_diagnostic_v1','pid':identity.pid,
        'expected_key':list(identity.key),'observed_key':None if absent else list(identity.key),
        'same_expected_key':None if absent else True,'own_uid_observed':None if absent else True,
        'same_recorded_main_key':None if absent else identity==main,'same_owned_cgroup':None if absent else True,
        'parent_pid':None if absent else parent.pid,'process_group':None if absent else identity.pgid,
        'proc_state':None if absent else ('Z' if terminal else 'S'),
        'proc_present_before':not absent,'proc_present_after':not absent,'fresh_cgroup_contains_pid':not absent and not terminal,
        'recorded_main_pid':main.pid,'recorded_main_returncode':None,'observed_monotonic':now,
        'read_errors':{},'signals_sent':False,'wait_or_poll_called':False,'accepted_as_retired':False,'qualification_authority':False}


@pytest.fixture
def completed(parent,monkeypatch):
    old=load('tests/test_lab_runtime_metadata_probe_v2.py','_terminal_retained_kernel_fixture')
    cuda=SimpleNamespace(ROOT='/tmp/mnc-harness-1015',PYTHON='/usr/bin/python3.10',
        PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae')
    job='00000000-0000-4000-8000-2304105c0ac8';spec=parent.make_spec(cuda,guard,job)
    original=old.fixture(old.parent(),job=job,spec=spec);audit=original['post_exit_audit'];receipt=audit['receipt']
    supervisor=guard.ProcessIdentity(**receipt['worker']);main=replace(supervisor,pid=503,pgid=503,start_ticks=4002)
    transient=replace(supervisor,pid=504,pgid=504,start_ticks=4003);cases=[];clean=[]
    for identity,role in ((transient,'transient'),(main,'main')):
        absent=[fact(identity,main,supervisor,n,absent=True) for n in (12.,12.01)]
        failure=None if role=='main' else {'exception_type':'ValueError','code':'lab_retired_member_still_live','raw_message_saved':False}
        result={'pid':identity.pid,'identity_key':list(identity.key),'proc_absence_checks':2,'fresh_cgroup_absence_checks':2} if role=='main' else None
        cases.append({'role':role,'identity':asdict(identity),'recorded_main_identity':asdict(main),
            'candidate_is_registered_main':role=='main','controlled_seam':True,'observer_wait_or_signal_authority':False,
            'actual_wait_returncode':23,'stop_owned_after_wait_returned':True,
            'before_eof':fact(identity,main,supervisor,10.),'terminal_observations':[fact(identity,main,supervisor,11.,terminal=True)],
            'immediate_after_call':fact(identity,main,supervisor,11.1,absent=role=='main',terminal=role!='main'),
            'frozen_call':{'function':'reconcile_retired_member','result':result,'failure':failure,'elapsed_seconds':.001},
            'after_owned_wait_absences':absent})
        clean.append({'role':role,'pid':identity.pid,'identity':asdict(identity),'cleanup_verified':True,'returncode':23,
            'absence_observations':deepcopy(absent)})
    value={'schema_version':1,'purpose':'controlled_owned_linux_terminal_lifecycle_v1','job_id':job,
        'supervisor_identity':asdict(supervisor),'controlled_seam':True,'historical_g2_target_pid_known':False,
        'terminal_guard_sha256':parent.TERMINAL_GUARD_SHA,'diagnostic_sha256':parent.DIAGNOSTIC_SHA,'source_sha256':parent.WORKER_SHA,
        'cases':cases,'child_cleanup':clean,'all_owned_children_cleaned':True,'state':'controlled_terminal_lifecycle_observed',
        **{k:False for k in parent.FALSE_FLAGS}}
    report={'purpose':'owned_linux_terminal_lifecycle_probe_v1','job_id':job,'source_profile':parent.source_profile('f'*64),
        'spec':asdict(spec),'execution_attempted':True,'exit_code':0,'cleanup_verified':True,'ssh_closed':True,
        'local_sources_unchanged':True,'post_artifact_fresh_audit_verified':True,
        'retained_same_run_ledger_sha256':parent.LEDGER_SHA,'retained_same_run_ledger_post_sha256':parent.LEDGER_SHA,
        'original_ledger_unchanged':True,'post_exit_audit':audit,'basic_post_exit_audit':deepcopy(audit),
        **{k:False for k in parent.FALSE_FLAGS}}
    report['basic_post_exit_audit']['snapshot']['observed_monotonic']-=.1
    traces=[];worker=load('tools/lab-terminal-lifecycle-cpu-probe.py','_terminal_trace_fixture')
    def retain(cwd,name,value):
        raw=parent.canonical(value);traces.append({'path':spec.cwd+'/'+name,'bytes':len(raw),
            'sha256':hashlib.sha256(raw).hexdigest(),'raw_base64':base64.b64encode(raw).decode(),'value':deepcopy(value)})
    monkeypatch.setattr(worker,'write_once',retain)
    for case in cases:
        identity=guard.ProcessIdentity(**case['identity'])
        for phase,snapshot_fact in (('before-eof',case['before_eof']),('terminal',case['terminal_observations'][-1]),
            ('before-frozen-call',case['terminal_observations'][-1])):
            worker.retain_case(Path(spec.cwd),case['role'],phase,identity,main,snapshot_fact)
    report['case_diagnostics']=traces
    def refresh():
        raw=parent.canonical(value);report['artifact']={'path':spec.cwd+'/terminal-lifecycle-result.json','bytes':len(raw),
            'sha256':hashlib.sha256(raw).hexdigest(),'raw_base64':base64.b64encode(raw).decode(),'value':deepcopy(value)}
    refresh();return SimpleNamespace(parent=parent,report=report,value=value,refresh=refresh)


def test_default_closed_and_inert_without_any_output(tmp_path,monkeypatch):
    parent=load('tools/run-lab-terminal-lifecycle-cpu-probe.py','_terminal_inert_parent')
    monkeypatch.setattr(parent,'QA',tmp_path/'absent')
    assert parent.main([])==0
    monkeypatch.setattr(parent,'WORKER_SHA',None)
    with pytest.raises(ValueError,match='worker_registration_pending'):parent.main(['--execute'])
    assert not list(tmp_path.iterdir())
    worker=load('tools/lab-terminal-lifecycle-cpu-probe.py','_terminal_inert_worker')
    assert worker.main([])==0


def test_actual_prior_cpu_and_sources_are_metadata_only(parent,monkeypatch):
    opener=Path.open
    def bounded(path,*args,**kwargs):
        if path.suffix=='.pth':pytest.fail('CPU diagnostic metadata must not read model payloads')
        return opener(path,*args,**kwargs)
    before=parent.LEDGER.read_bytes();monkeypatch.setattr(Path,'open',bounded)
    base,cuda,checked=parent.dependencies();spec=parent.make_spec(cuda,checked,'00000000-0000-4000-8000-2304105c0ac8')
    assert spec.gpu_uuid is None and spec.policy.mode=='cpu' and spec.policy.max_runtime_seconds==45 and spec.policy.lease_ttl_seconds==5
    assert len(spec.command.readonly_file_pins)==4 and spec.command.runtime_registration is None
    assert parent.LEDGER.read_bytes()==before


def test_validated_facts_have_no_historical_or_compute_authority(completed,monkeypatch):
    t=completed;monkeypatch.setattr(t.parent,'dependencies',lambda:pytest.fail('pure validation may not load dependencies'))
    result=t.parent.validate_success(t.report,guard=guard,expected_parent_sha256='f'*64)
    assert [v['candidate_is_registered_main'] for v in result['candidate_facts']]==[False,True]
    assert result['historical_g2_cause_confirmed'] is result['training_qualified'] is result['gpu_resume_authorized'] is False


@pytest.mark.parametrize('change',['first_cleanup','fresh_cleanup','same_audit','historical','wrong_main','still_present','unowned','case_wait','worker_pin','missing_case'])
def test_unknown_or_relabelled_terminal_facts_reject(completed,change):
    t=completed
    if change=='first_cleanup':t.report['basic_post_exit_audit']['receipt']['worker_cleanup_verified']=False
    elif change=='fresh_cleanup':t.report['post_exit_audit']['proc_scan_complete']=False
    elif change=='same_audit':t.report['post_exit_audit']['snapshot']['observed_monotonic']=t.report['basic_post_exit_audit']['snapshot']['observed_monotonic']
    elif change=='historical':t.value['historical_g2_cause_confirmed']=True
    elif change=='wrong_main':t.value['cases'][0]['candidate_is_registered_main']=True
    elif change=='still_present':t.value['cases'][1]['after_owned_wait_absences'][0]['proc_present_after']=True
    elif change=='unowned':t.value['cases'][0]['identity']['uid']=1000
    elif change=='case_wait':t.value['cases'][0]['actual_wait_returncode']=None
    elif change=='worker_pin':t.value['source_sha256']='b'*64
    else:t.value['cases'].pop()
    t.refresh()
    with pytest.raises((ValueError,KeyError)):t.parent.validate_success(t.report,guard=guard,expected_parent_sha256='f'*64)


@pytest.mark.parametrize('is_main',[False,True])
def test_original_retirement_call_precedes_only_registered_handle_wait(is_main,monkeypatch):
    worker=load('tools/lab-terminal-lifecycle-cpu-probe.py','_terminal_case_order')
    parent=guard.ProcessIdentity(pid=500,uid=1015,start_ticks=4000,pgid=500,cwd='/tmp/owned',cgroup='/owned/unit')
    main=replace(parent,pid=501,pgid=501,start_ticks=4001);identity=main if is_main else replace(main,pid=502,pgid=502,start_ticks=4002)
    events=[];traces=[];clock=SimpleNamespace(now=10.);calls=0;handle=SimpleNamespace(returncode=None)
    handle.stdin=SimpleNamespace(close=lambda:events.append('eof'))
    def wait(timeout):events.append('wait_exact_handle');handle.returncode=23;return 23
    handle.wait=wait
    def snapshot(*args,**kwargs):
        nonlocal calls
        calls+=1;return fact(identity,main,parent,clock.now,absent=calls>3,terminal=calls in (2,3))
    def reconcile(*args,**kwargs):
        assert handle.returncode is None;events.append('original_reconcile')
        if not is_main:raise ValueError('lab_retired_member_still_live')
        return {'pid':identity.pid,'identity_key':list(identity.key),'proc_absence_checks':2,'fresh_cgroup_absence_checks':2}
    frozen=SimpleNamespace(reconcile_retired_member=reconcile,_stop_owned=lambda *args:events.append('original_stop_after_wait'))
    monkeypatch.setattr(worker,'write_once',lambda cwd,name,value:traces.append((name,deepcopy(value))))
    monkeypatch.setattr(worker,'time',SimpleNamespace(monotonic=lambda:clock.now,sleep=lambda n:setattr(clock,'now',clock.now+n)))
    row=worker.terminal_case('main' if is_main else 'transient',handle,identity,handle,main,parent,
        SimpleNamespace(own_uid=1015),frozen,SimpleNamespace(terminal_snapshot=snapshot))
    assert events==['eof','original_reconcile','wait_exact_handle','original_stop_after_wait']
    assert row['candidate_is_registered_main'] is is_main and row['actual_wait_returncode']==23
    assert [value['phase'] for _,value in traces]==['before-eof','terminal','before-frozen-call']
    assert traces[1][1]['snapshot']==traces[2][1]['snapshot']
    assert all(value['qualification_authority'] is False for _,value in traces)


@pytest.mark.parametrize('artifact_error',[False,True])
def test_real_transport_upload_boundary_cleanup_and_exclusive_claim(parent,completed,tmp_path,monkeypatch,artifact_error):
    base,cuda,checked=parent.dependencies();uploaded={};modes={};closed=[];connections=[]
    monkeypatch.setattr(parent,'QA',tmp_path/'qa');monkeypatch.setattr(parent,'uuid4',lambda:completed.report['job_id'])
    class Output:
        def __init__(self,path):self.path=path
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def write(self,raw):uploaded[self.path]=raw
    class Sftp:
        def mkdir(self,*args,**kwargs):pass
        def file(self,path,mode):assert mode=='wx';return Output(path)
        def chmod(self,path,mode):modes[path]=mode
        def close(self):closed.append('sftp')
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):return self
        def open_session(self,**kwargs):raise ValueError('explicit_fixture_stop_before_dispatch')
        def close(self):closed.append('ssh')
    audits=[]
    def remote(client,source,*args,**kwargs):
        if source==cuda.SETUP:return {'own_uid':1015,'root':cuda.ROOT,'python_sha256':cuda.PYTHON_SHA,
            'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==cuda.POST_AUDIT:
            audits.append(source)
            return deepcopy(completed.report['basic_post_exit_audit' if len(audits)==1 else 'post_exit_audit'])
        if source==parent.case_diagnostic_source(cuda):return deepcopy(completed.report['case_diagnostics'])
        assert source==parent.artifact_source(cuda)
        if artifact_error:raise ValueError('explicit_fixture_artifact_failure')
        return deepcopy(completed.report['artifact'])
    def connect():connections.append('connect');return Client()
    monkeypatch.setattr(cuda,'connect',connect);monkeypatch.setattr(cuda,'remote_json',remote)
    before=parent.LEDGER.read_bytes();result=parent.execute(base,cuda,checked,parent.LEDGER_SHA)
    report=json.loads(Path(result['path']).read_bytes());spec=parent.reconstruct(report['spec'],checked)
    names={'lab_owned_worker_reap_guard.py','lab_training_guard_v5.py','lab_terminal_diagnostics.py',
        'quiescence-cpu-source.py','lab-terminal-lifecycle-cpu-probe.py','spec.json'}
    assert set(uploaded)=={spec.cwd+'/'+name for name in names}
    for path,pin in spec.command.readonly_file_pins:assert hashlib.sha256(uploaded[path]).hexdigest()==pin
    assert uploaded[spec.command.entrypoint]==parent.WORKER.read_bytes()
    assert json.loads(uploaded[spec.cwd+'/spec.json'])==report['spec'] and set(modes.values())=={0o600}
    assert report['cleanup_verified'] is True and report['ssh_closed'] is True and closed==['sftp','ssh']
    assert len(audits)==2 and report['post_artifact_fresh_audit_verified'] is True
    assert report['collected_case_diagnostic_count']==6
    assert report['state']=='terminal_diagnostic_incomplete' and report.get('exit_code') is None and 'verification' not in report
    if artifact_error:assert report['artifact_error_type']=='ValueError'
    with pytest.raises(FileExistsError):parent.execute(base,cuda,checked,parent.LEDGER_SHA)
    assert connections==['connect'] and parent.LEDGER.read_bytes()==before


@pytest.mark.parametrize('change',['raw','source','path','duplicate','foreign_uid','missing_complete'])
def test_pre_call_diagnostics_reject_changed_or_incomplete_evidence(completed,change):
    t=completed;rows=deepcopy(t.report['case_diagnostics']);spec=t.parent.reconstruct(t.report['spec'],guard)
    if change=='raw':rows[0]['sha256']='0'*64
    elif change=='path':rows[0]['path']=spec.cwd+'/../terminal-transient-before-eof.json'
    elif change=='duplicate':rows[-1]=deepcopy(rows[0])
    elif change=='missing_complete':rows.pop()
    else:
        value=rows[0]['value']
        if change=='source':value['source_sha256']='f'*64
        else:value['identity']['uid']=1000
        raw=t.parent.canonical(value);rows[0].update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),raw_base64=base64.b64encode(raw).decode())
    with pytest.raises(ValueError):t.parent.validate_case_diagnostics(rows,spec=spec,guard=guard,complete=True)


def test_incomplete_pre_call_facts_remain_read_only_diagnostics(completed):
    t=completed;spec=t.parent.reconstruct(t.report['spec'],guard)
    facts=t.parent.validate_case_diagnostics(t.report['case_diagnostics'][:1],spec=spec,guard=guard)
    assert len(facts)==1 and next(iter(facts.values()))['qualification_authority'] is False
    t.report['case_diagnostics']=t.report['case_diagnostics'][:1]
    with pytest.raises(ValueError,match='all_pre_call'):t.parent.validate_success(t.report,guard=guard,expected_parent_sha256='f'*64)
