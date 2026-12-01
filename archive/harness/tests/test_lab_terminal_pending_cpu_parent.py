"""Explicit fake SSH and retained-schema CPU receipts; no native/model calls."""
import base64
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import UUID
import pytest
ROOT=Path(__file__).resolve().parents[1]

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m

def parent():return load(ROOT/'tools/run-lab-terminal-pending-cpu-probe.py','_g4_cpu_fake_parent')

@pytest.fixture
def completed(monkeypatch):
    p=parent();g=load(p.GUARD,'_g4_cpu_fake_guard');monkeypatch.setattr(p,'GUARD_SHA',p.sha(p.GUARD))
    utility=load(p.UTILITY,'_g4_cpu_utility');cuda=utility.module(p.CUDA,p.CUDA_SHA,'_g4_cpu_cuda')
    old=json.loads((ROOT/'qa-output/lab-gpu-quiescence-cpu-probe/00000000-0000-4000-8000-18784699ba63.json').read_bytes())
    job=old['job_id'];spec=p.make_spec(cuda,g,job);r=deepcopy(old)
    r.update(purpose='owned_linux_terminal_pending_cpu_regression_v1',source_profile={'parent_sha256':p.sha(p.__file__),
        'worker_sha256':p.WORKER_SHA,'diagnostic_sha256':p.DIAGNOSTIC_SHA,'guard_sha256':p.GUARD_SHA,
        'transport_sha256':p.CUDA_SHA,'retained_cleanup_utility_sha256':p.UTILITY_SHA,
        'historical_g3_report_sha256':p.PREVIOUS_REPORT_SHA,'historical_separate_exit_sha256':p.PREVIOUS_EXIT_SHA},spec=asdict(spec))
    for k in ('artifact_error_type','verification_error_type'):r.pop(k,None)
    for name in ('basic_post_exit_audit','post_exit_audit'):
        receipt=r[name]['receipt'];receipt.update(guardian_sha256=p.GUARD_SHA,policy_sha256=spec.policy.fingerprint,
            quiescence_monitor_checks=100,quiescence_observed_max_gap_seconds=.1,quiescence_final_poll_freshness_verified=True)
        w=receipt['worker'];guardian=receipt['guardian'];key=[w[k] for k in ('pid','uid','start_ticks')]
        event={'purpose':'exact_registered_main_terminal_pending_v1','pid':w['pid'],'identity_key':key,
            'guardian_key':[guardian[k] for k in ('pid','uid','start_ticks')],'initial_structural_observation':{'key':key,
                'parent_pid':guardian['pid'],'process_group':w['pid'],'proc_state':'R','same_owned_cgroup':True,
                'previous_full_directory_verified':True,'current_directory_verified':False,'current_cwd_error_errno':2,'accepted_as_retired':False},
            'state':'natural_exit_and_two_absences_verified','operational_algorithm_changed':True,'current_directory_verified':False,
            'signals_sent':False,'wait_completed':True,'returncode':0,'retirement_accepted_while_present':False,
            'started_monotonic':100.,'ended_monotonic':100.4,'proc_absence_checks':2,'fresh_cgroup_absence_checks':2,
            'samples':[{'sampled_monotonic':100.1,'actual_gap_seconds':.1,'control_readback_sha256':'a'*64,
                'control_members':[guardian['pid'],w['pid']],'other_live_member_keys':[[guardian[k] for k in ('pid','uid','start_ticks')]],
                'current_main_cwd_verified':False,'host_and_kernel_protection_verified':True,'selected_gpu_protection_checked':False}]}
        receipt['terminal_pending_events']=[event]
        receipt['main_popen_reap_events']=[{'identity_key':key,'owned_popen':True,'wait_returned':True,'returncode':0,
            'signals_sent':False,'candidate_accepted_while_present':False,'current_directory_verified':False,
            'post_reap_proc_absence_checks':2,'post_reap_cgroup_absence_checks':2}]
    receipt=r['post_exit_audit']['receipt'];w=receipt['worker'];guardian=receipt['guardian']
    marker={'schema_version':1,'purpose':'owned_cpu_terminal_pending_fixture_finished_v1','job_id':job,
        'worker':{k:w[k] for k in ('pid','uid','start_ticks','pgid')},'guardian_key':[guardian[k] for k in ('pid','uid','start_ticks')],
        'worker_sha256':p.WORKER_SHA,'no_GPU_calls':True};raw=p.canonical(marker)
    r['artifact']={'purpose':'terminal_pending_cpu_actual_artifacts_v1','source_pins_unchanged':True,
        'artifacts':{'terminal-pending-cpu-finished.json':{'path':spec.cwd+'/terminal-pending-cpu-finished.json',
            'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'raw_base64':base64.b64encode(raw).decode(),'value':marker}}}
    return SimpleNamespace(p=p,g=g,base=utility,cuda=cuda,report=r,spec=spec)

def test_default_and_missing_guard_registration_are_inert(tmp_path,monkeypatch):
    p=parent();monkeypatch.setattr(p,'GUARD_SHA',None);monkeypatch.setattr(p,'QA',tmp_path/'absent')
    assert p.main([])==0
    with pytest.raises(ValueError,match='registration_pending'):p.main(['--execute'])
    assert not list(tmp_path.iterdir())

def test_completed_cpu_pending_proof_never_authorizes_gpu_or_training(completed):
    f=completed;proof=f.p.validate_success(f.report,guard=f.g,expected_parent_sha256=f.p.sha(f.p.__file__))
    assert proof['actual_pending_and_cwd_enoent_observed'] is True
    assert proof['actual_trusted_popen_reap_and_two_absences'] is True
    assert proof['cleanup_verified'] is True and proof['gpu_sharing_qualified'] is False and proof['training_qualified'] is False

@pytest.mark.parametrize('change',['no_pending','cwd_verified','no_reap','one_absence','gap','host_unknown','marker_source','worker_live','cleanup_false'])
def test_incomplete_or_unknown_pending_facts_stay_closed(completed,change):
    f=completed;r=f.report
    for name in ('basic_post_exit_audit','post_exit_audit'):
        receipt=r[name]['receipt'];event=receipt['terminal_pending_events'][0]
        if change=='no_pending':receipt['terminal_pending_events']=[]
        elif change=='cwd_verified':event['current_directory_verified']=True
        elif change=='no_reap':receipt['main_popen_reap_events']=[]
        elif change=='one_absence':event['proc_absence_checks']=1
        elif change=='gap':event['samples'][0]['actual_gap_seconds']=.501
        elif change=='host_unknown':event['samples'][0]['host_and_kernel_protection_verified']=False
        elif change=='worker_live':receipt['worker_exit_code']=None
        elif change=='cleanup_false':receipt['worker_cleanup_verified']=False
    if change=='marker_source':
        pin=r['artifact']['artifacts']['terminal-pending-cpu-finished.json'];pin['value']['worker_sha256']='a'*64
        raw=f.p.canonical(pin['value']);pin.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),raw_base64=base64.b64encode(raw).decode())
    with pytest.raises(ValueError):f.p.validate_success(r,guard=f.g,expected_parent_sha256=f.p.sha(f.p.__file__))

@pytest.mark.parametrize('dispatch',[False,True])
def test_real_execute_fake_ssh_uploads_every_current_pin_and_keeps_claim(completed,tmp_path,monkeypatch,dispatch):
    f=completed;p=f.p;qa=tmp_path/'qa';ledger=tmp_path/'run.json';ledger.write_bytes(b'explicit immutable fixture history')
    ledger_sha=p.sha(ledger);monkeypatch.setattr(p,'QA',qa);monkeypatch.setattr(p,'LEDGER',ledger);monkeypatch.setattr(p,'LEDGER_SHA',ledger_sha)
    for n in ('retained_same_run_ledger_sha256','retained_same_run_ledger_post_sha256'):f.report[n]=ledger_sha
    monkeypatch.setattr(p,'uuid4',lambda:UUID(f.report['job_id']));before=ledger.read_bytes();remote={};closed=[];calls=[]
    class Output:
        def __init__(self,path):self.path=path
        def __enter__(self):return self
        def write(self,raw):remote[self.path]=raw
        def __exit__(self,*a):pass
    class Sftp:
        def mkdir(self,*a,**kw):assert kw=={'mode':0o700}
        def file(self,path,mode):assert mode=='wx' and path not in remote;return Output(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):closed.append('sftp')
    class Channel:
        def exec_command(self,value):calls.append(value)
        def sendall(self,value):assert value==b'lease\n'
        def exit_status_ready(self):return True
        def recv_exit_status(self):return 0
        def shutdown_write(self):pass
        def close(self):closed.append('lease')
    class Transport:
        def open_session(self,timeout):
            saved=json.loads(remote[f.spec.cwd+'/spec.json']);assert p.canonical(saved)==p.canonical(asdict(f.spec))
            assert saved['guardian_sha256']==p.sha(p.GUARD)
            for path,pin in saved['command']['readonly_file_pins']:
                assert hashlib.sha256(remote[path]).hexdigest()==pin
            assert hashlib.sha256(remote[saved['command']['entrypoint']]).hexdigest()==p.WORKER_SHA
            if not dispatch:raise ValueError('explicit_fixture_no_dispatch')
            return Channel()
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):return Transport()
        def close(self):closed.append('ssh')
    monkeypatch.setattr(f.cuda,'connect',lambda:Client())
    def remote_json(client,script,constants=None,**kw):
        if script==f.cuda.SETUP:return {'own_uid':1015,'root':f.cuda.ROOT,'python_sha256':f.cuda.PYTHON_SHA,
            'python_version':[3,10,12],'isolated':True,'no_site':True}
        if script==f.cuda.POST_AUDIT:return deepcopy(f.report['post_exit_audit'] if 'artifact' in calls else f.report['basic_post_exit_audit'])
        if script==p.artifact_source(f.cuda):calls.append('artifact');return deepcopy(f.report['artifact'])
        raise AssertionError('unexpected fixed script')
    monkeypatch.setattr(f.cuda,'remote_json',remote_json)
    value=p.execute(f.base,f.cuda,f.g,ledger_sha);report=json.loads(Path(value['path']).read_bytes())
    assert report['ssh_closed'] is True and ledger.read_bytes()==before and closed[-1]=='ssh'
    assert len(list((qa/'claims').glob('*.json')))==1
    if dispatch:assert value['state']=='terminal_pending_cpu_verified' and report['verification']['actual_pending_and_cwd_enoent_observed'] is True
    else:assert value['state']=='terminal_pending_cpu_not_verified' and calls==['artifact']
    with pytest.raises(FileExistsError):p.execute(f.base,f.cuda,f.g,ledger_sha)
    assert ledger.read_bytes()==before
