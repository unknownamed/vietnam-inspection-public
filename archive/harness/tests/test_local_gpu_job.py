"""Native membership API fixtures plus an opt-in stdlib-only real Job proof."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import time
from uuid import uuid4

import pytest
from mnc_harness import local_gpu_job as m


class Function:
    def __init__(self,call):self.call=call
    def __call__(self,*args):return self.call(*args)


def fake_child(*,pids=(101,202),sid='owned',inside=True,created=None,live=True):
    calls=[];state={'pids':pids,'closed':[]};created=created or {101:101001,202:202001}
    def query(job,kind,ptr,size,returned):
        assert job=='private-job' and kind==3;value=ptr._obj
        value.assigned=value.returned=len(state['pids'])
        for i,pid in enumerate(state['pids']):value.pids[i]=pid
        returned._obj.value=size;return 1
    def opened(access,inherit,pid):
        calls.append(('open',access,inherit,pid));return pid
    def in_job(handle,job,pointer):assert job=='private-job';pointer._obj.value=inside;return 1
    def times(handle,start,*rest):
        value=created[handle];start._obj.dwLowDateTime=value&0xffffffff;start._obj.dwHighDateTime=value>>32;return 1
    kernel=SimpleNamespace(QueryInformationJobObject=Function(query),OpenProcess=Function(opened),GetProcessId=Function(lambda handle:handle),
        IsProcessInJob=Function(in_job),GetProcessTimes=Function(times),WaitForSingleObject=Function(lambda handle,ms:0x102 if live else 0),
        CloseHandle=Function(lambda handle:state['closed'].append(handle) or 1))
    api=SimpleNamespace(kernel=kernel,checked=lambda value:value if value else (_ for _ in ()).throw(ValueError('api failure')),owner_sid=lambda handle:sid)
    return SimpleNamespace(job='private-job',api=api,evidence={'pid':101,'process_created_filetime':101001,'owner_sid':'owned'}),state,calls


def test_two_native_members_both_require_job_sid_start_live_and_handle_closes():
    child,state,calls=fake_child();members=m.observe_job_members(child)
    assert [(x.pid,x.process_created_filetime) for x in members]==[(101,101001),(202,202001)]
    assert state['closed']==[101,202]
    assert all(access==0x101000 and inherit is False for _,access,inherit,_ in calls)


@pytest.mark.parametrize('kwargs',[{'sid':'foreign'},{'inside':False},{'created':{101:999,202:202001}}])
def test_matching_pid_without_owner_job_or_leader_start_never_exempt(kwargs):
    child,state,calls=fake_child(**kwargs)
    with pytest.raises(ValueError):m.observe_job_members(child)
    assert state['closed']==[101]


def test_exited_member_is_not_accepted_as_live_owned_gpu_client():
    child,state,calls=fake_child(live=False)
    with pytest.raises(m.OwnedJobObservationRace):m.observe_job_members(child)
    assert state['closed']==[101,101,101]


def test_membership_changed_between_lists_repeats_full_native_proof():
    child,state,calls=fake_child(pids=(101,));old=child.api.kernel.QueryInformationJobObject;count=[]
    def query(*args):
        count.append(1)
        if len(count)>=2:state['pids']=(101,202)
        return old(*args)
    child.api.kernel.QueryInformationJobObject=Function(query)
    assert [x.pid for x in m.observe_job_members(child)]==[101,202]
    assert [x[-1] for x in calls]==[101,101,202]


def test_unknown_access_error_cannot_create_owned_identity(monkeypatch):
    child,state,calls=fake_child();child.api.kernel.OpenProcess=Function(lambda *args:None)
    monkeypatch.setattr(ctypes,'get_last_error',lambda:5,raising=False)
    with pytest.raises(ValueError,match='unavailable'):m.observe_job_members(child)
    assert state['closed']==[]


def test_retired_pid_at_open_can_only_produce_new_verified_members(monkeypatch):
    child,state,calls=fake_child();original=child.api.kernel.OpenProcess
    def opened(access,inherit,pid):
        if pid==101:state['pids']=(202,);return None
        return original(access,inherit,pid)
    child.api.kernel.OpenProcess=Function(opened);monkeypatch.setattr(ctypes,'get_last_error',lambda:87,raising=False)
    members=m.observe_job_members(child)
    assert [x.pid for x in members]==[202] and all(x.pid!=101 for x in members)


def test_all_observed_member_pids_must_be_absent_not_only_launcher():
    history={};members=(m.OwnedJobMember(101,101001,'owned'),m.OwnedJobMember(202,202001,'owned'))
    m.remember_members(history,members)
    assert m.absence_for_all_observed([],history) is True
    assert m.absence_for_all_observed([202],history) is False
    m.remember_members(history,(m.OwnedJobMember(202,999999,'owned'),))
    assert len(history)==3 and m.absence_for_all_observed([202],history) is False


@pytest.mark.skipif(os.environ.get('MNC_NATIVE_JOB_MEMBER_TEST')!='1',reason='explicit harmless native Windows Job fixture opt-in')
def test_actual_venv_launcher_has_separate_private_job_child_no_ml(tmp_path):
    from mnc_harness.process_runner import _WindowsJob
    import importlib.util
    root=Path(__file__).resolve().parents[1];parent=root/'tools/run-patchcore-local-feature-smoke-v3.py'
    spec=importlib.util.spec_from_file_location('native_member_controls_fixture',parent);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    assert module.sha(module.PYTHON)==module.PYTHON_SHA
    module.metadata()  # Real pinned sources/runtime metadata only, no imports of ML.
    source_paths={'parent':parent,'helper':Path(m.__file__),'process_runner':root/'mnc_harness/process_runner.py'}
    source_pins={key:hashlib.sha256(path.read_bytes()).hexdigest() for key,path in source_paths.items()}
    job=_WindowsJob();proof={'schema_version':1,'purpose':'stdlib_only_windows_venv_job_membership_fixture','model_imported':False,
        'gpu_context_created':False,'nvidia_smi_called':False,'original_v2_cause_proven':False};history={}
    code="import os,sys,json,pathlib,time;pathlib.Path('child.json').write_text(json.dumps({'pid':os.getpid(),'torch_imported':'torch' in sys.modules,'torchvision_imported':'torchvision' in sys.modules}));time.sleep(3)"
    try:
        job.start([str(module.PYTHON),'-I','-S','-B','-c',code],module.environment(tmp_path),tmp_path,4096)
        before=m.observe_job_members(job);m.remember_members(history,before)
        assert [x.pid for x in before]==[job.evidence['pid']] and job.evidence['job_assigned_before_resume'] is True
        proof['suspended_members']=[x.value() for x in before];proof['controls']=module.own_controls(job);job.resume()
        deadline=time.monotonic()+5;marker=tmp_path/'child.json'
        while not marker.exists():
            assert time.monotonic()<deadline;time.sleep(.01)
        marker_value=json.loads(marker.read_bytes());actual=marker_value['pid'];members=m.observe_job_members(job);m.remember_members(history,members)
        assert marker_value['torch_imported'] is marker_value['torchvision_imported'] is False
        assert actual!=job.evidence['pid'] and actual in {x.pid for x in members}
        assert {x.pid for x in members}>={job.evidence['pid'],actual}
        proof.update(launcher_pid=job.evidence['pid'],actual_python_pid=actual,observed_members=[x.value() for x in members],separate_child_confirmed=True)
    finally:
        proof['cleanup']=job.cleanup()
        assert proof['cleanup']['cleanup_verified'] is True and proof['cleanup']['remaining_processes']==0
        # Exact retained identities, query-only. A reused PID is not signalled
        # and is never misclassified as the original process identity.
        retired=[];checks=[]
        for member in history.values():
            deadline=time.monotonic()+1;retired_key=False;observation={}
            while True:
                k=job.api.kernel;handle=k.OpenProcess(0x101000,False,member.pid)
                if not handle:
                    code=ctypes.get_last_error();observation={'pid':member.pid,'open_error':code}
                    retired_key=code==87
                else:
                    try:
                        start,end,kern,user=(ctypes.wintypes.FILETIME() for _ in range(4))
                        job.api.checked(k.GetProcessTimes(handle,ctypes.byref(start),ctypes.byref(end),ctypes.byref(kern),ctypes.byref(user)))
                        tick=(start.dwHighDateTime<<32)|start.dwLowDateTime;wait=k.WaitForSingleObject(handle,0)
                        observation={'pid':member.pid,'observed_start':tick,'expected_start':member.process_created_filetime,'wait_result':wait}
                        retired_key=tick!=member.process_created_filetime or wait==0
                    finally:k.CloseHandle(handle)
                if retired_key or time.monotonic()>=deadline:break
                time.sleep(.01)
            retired.append(retired_key);checks.append(observation)
        proof['owned_identities_retired']=bool(retired) and all(retired)
        proof['retirement_checks']=checks
        proof['helper_source_sha256']=hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
        proof['source_pins']=source_pins;proof['sources_unchanged']=all(hashlib.sha256(path.read_bytes()).hexdigest()==source_pins[key] for key,path in source_paths.items())
        proof['python_sha256']=module.PYTHON_SHA;proof['child_runtime_marker']=marker_value
        qa=root/'qa-output/patchcore-feature-smoke-v3';qa.mkdir(parents=True,exist_ok=True)
        destination=qa/('native-job-fixture-'+uuid4().hex+'.json');destination.write_text(json.dumps(proof,sort_keys=True),encoding='utf-8')
        assert proof['owned_identities_retired'] is True
        assert proof['sources_unchanged'] is True
