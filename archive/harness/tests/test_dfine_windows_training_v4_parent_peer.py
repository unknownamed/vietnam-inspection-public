"""Independent metadata/fake Job tests only; no native calls or model/processes."""
from contextlib import nullcontext
from copy import deepcopy
import ast
import ctypes
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from mnc_harness import dfine_windows_training_contract_v4 as c
from mnc_harness import dfine_windows_checkpoint_migration_v5 as mc
from mnc_harness import dfine_windows_control_publish as publisher
from test_dfine_windows_training import module, capability_report
from test_dfine_windows_checkpoint_migration_v5 import fake_native

PROJECT=Path(__file__).resolve().parents[1]
SID='S-1-5-21-1015'


def parent_module():return module('tools/run-dfine-windows-training-v4.py','_independent_train_v4_parent')


def test_only_registered_job_limit_constant_changes_in_native_profiles():
    for old,new,name in (
        ('mnc_harness/dfine_windows_runtime.py','profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_runtime.py','JOB_MEMORY_BYTES'),
        ('mnc_harness/dfine_windows_parent_guard.py','profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_parent_guard.py','MEMORY')):
        before=ast.parse((PROJECT/old).read_bytes());after=ast.parse((PROJECT/new).read_bytes())
        targets=[node for node in before.body if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets)]
        assert len(targets)==1
        targets[0].value=ast.parse('12*1024**3',mode='eval').body
        assert ast.dump(before,include_attributes=False)==ast.dump(after,include_attributes=False)


class Basic(ctypes.Structure):_fields_=[('LimitFlags',ctypes.c_ulong)]
class Limits(ctypes.Structure):
    _fields_=[('BasicLimitInformation',Basic),('ProcessMemoryLimit',ctypes.c_size_t),('JobMemoryLimit',ctypes.c_size_t),
              ('PeakProcessMemoryUsed',ctypes.c_size_t),('PeakJobMemoryUsed',ctypes.c_size_t)]


def api_fixture(events,*,query_state=None):
    api,_=fake_native();api.ExtendedLimits=Limits
    def query(job,kind,pointer,length,unused):
        events.append(('query_owned_job',job,kind));assert job==900 and kind==9 and length==ctypes.sizeof(Limits)
        if query_state is not None and query_state.get('failure'):raise RuntimeError('explicit_query_failure')
        value=pointer._obj;value.BasicLimitInformation.LimitFlags=0x2300
        value.ProcessMemoryLimit=value.JobMemoryLimit=c.LIMITS['job_memory_max_bytes']
        value.PeakProcessMemoryUsed=9*1024**3;value.PeakJobMemoryUsed=10*1024**3
        if query_state is not None and query_state.get('wrong_limit'):value.JobMemoryLimit=8*1024**3
        if query_state is not None and query_state.get('breakaway'):value.BasicLimitInformation.LimitFlags|=0x800
        return 1
    api.kernel.QueryInformationJobObject=query
    return api


@pytest.mark.parametrize('failure',[None,'query','wrong_limit','breakaway','host','stale'])
def test_parent_peak_queries_only_held_job_and_fresh_host(monkeypatch,tmp_path,failure):
    parent=parent_module();events=[];clock=SimpleNamespace(now=10.);state={}
    state.update(failure=failure=='query',wrong_limit=failure=='wrong_limit',breakaway=failure=='breakaway')
    child=SimpleNamespace(job=900,api=api_fixture(events,query_state=state))
    def host(path):
        assert path==tmp_path;events.append(('host',));clock.now+=5.01 if failure=='stale' else .01
        return {'available_ram_bytes':3*1024**3 if failure=='host' else 20*1024**3}
    def check(value):
        events.append(('check_host',))
        if value['available_ram_bytes']<4*1024**3:raise ValueError('explicit_host_reserve_low')
    monkeypatch.setattr(parent,'time',SimpleNamespace(monotonic=lambda:clock.now))
    call=lambda:parent.parent_kernel_job_memory(child,SimpleNamespace(host_resources=host,check_host=check),tmp_path,'own-job')
    if failure=='query':
        with pytest.raises(RuntimeError):call()
        return
    value=call();assert value['peak_process_commit_bytes']==9*1024**3 and value['peak_job_commit_bytes']==10*1024**3
    assert value['queried_parent_owned_job_handle'] is True and value['child_reported_estimate'] is False
    assert value['protection_verified']==(failure is None)
    assert value['native_limits_verified']==(failure not in ('wrong_limit','breakaway'))
    assert events==[('query_owned_job',900,9),('host',),('check_host',)]
    if failure=='host':assert value['host_check_status']=='failed' and value['host_error_type']=='ValueError'
    else:assert value['host_check_status']=='verified'


@pytest.mark.parametrize('mode',['gpu','cpu','query_failure','host_failure','host_after_success','host_keyboard','host_exit'])
def test_real_stage_records_parent_peak_before_cleanup_even_after_primary_error(tmp_path,monkeypatch,mode):
    from mnc_harness import process_runner,local_gpu_job
    parent=parent_module();root=tmp_path/'jobs';qa=tmp_path/'qa';root.mkdir();qa.mkdir()
    monkeypatch.setattr(parent,'ROOT',root);monkeypatch.setattr(parent,'QA',qa);monkeypatch.setattr(parent,'unchanged',lambda _:None)
    guard=module(c.SOURCES['parent_guard'],'_independent_train_v4_guard');events=[];query_state={};api=api_fixture(events,query_state=query_state)
    identity=local_gpu_job.OwnedJobMember(102,202,SID)
    class FakeJob:
        def __init__(self):
            self.job=900;self.process=102;self.api=api;self.evidence={'pid':102,'owner_sid':SID,'process_created_filetime':202,
                'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,args,env,cwd,ram):assert ram==12288;self.cwd=cwd;events.append(('start',ram))
        def resume(self):events.append(('resume',))
        def poll(self):return 1 if mode in ('query_failure','host_failure') else 0
        def cleanup(self):
            assert self.job==900;events.append(('cleanup',));self.job=0
            (self.cwd/'failure.json').write_bytes(c.canonical({'error_type':'MemoryError','primary_exception_retained':True}))
            return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',FakeJob)
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda child:(identity,))
    monkeypatch.setattr(local_gpu_job,'job_pids',lambda child:(102,))
    runtime=SimpleNamespace(verify_base_python=lambda:{'path':str(Path(parent.sys._base_executable).resolve())},
        host_resources=lambda path:{'available_ram_bytes':20*1024**3,'disk_free_bytes':32*1024**3,
            'observed_monotonic':parent.time.monotonic()},check_host=lambda *a,**k:None)
    support=SimpleNamespace(snapshot=lambda:{'free_mib':11000,'process_ids':[]},checked_snapshot=lambda v:v,
        admit_baseline=lambda *a:{},monitor_resources=lambda *a:None,environment=lambda p:{'CUDA_VISIBLE_DEVICES':c.GPU},
        own_controls=lambda child:{'cpu_count':4,'cpu_affinity_mask':15,'priority_class_value':0x4000,'priority_class':'BELOW_NORMAL'})
    context={'registration':{'sources':{k:{'path':rel,'sha256':'a'*64} for k,rel in c.SOURCES.items()}},'runtime':runtime,
        'support':support,'mc':mc,'binding':{},'assets_code_pins':{},'train_raw':b'fixture','settings_raw':b'{}',
        'fit_receipt_raw':b'{}','parent_guard':guard,'control_publisher':publisher}
    actual=parent.parent_kernel_job_memory
    def kernel(*args):
        assert args[0].job==900;events.append(('kernel_peak_before_cleanup',))
        query_state['failure']=mode=='query_failure'
        if mode in ('host_failure','host_after_success','host_keyboard','host_exit'):
            error=KeyboardInterrupt() if mode=='host_keyboard' else SystemExit(2) if mode=='host_exit' else ValueError('explicit_host_unknown')
            runtime.check_host=lambda *a,**k:(_ for _ in ()).throw(error)
        try:return actual(*args)
        finally:
            query_state['failure']=False;runtime.check_host=lambda *a,**k:None
    monkeypatch.setattr(parent,'parent_kernel_job_memory',kernel)
    gpu=mode!='cpu';job=str(uuid4())
    invoke=lambda:parent.own_stage(context,{'role':'train_gpu' if gpu else 'post_exit_cpu_audit'},gpu=gpu,job_id=job)
    if mode in ('host_keyboard','host_exit'):
        with pytest.raises(KeyboardInterrupt if mode=='host_keyboard' else SystemExit):invoke()
        value=json.loads((qa/(job+'.json')).read_bytes());pin={'path':str(qa/(job+'.json'))}
    else:value,pin=invoke()
    assert events.index(('kernel_peak_before_cleanup',))<events.index(('cleanup',))
    assert value['cleanup_verified'] is True and value['remaining_processes']==0 and value['elapsed_wall_seconds']>0
    assert value['failure.json']['value']=={'error_type':'MemoryError','primary_exception_retained':True}
    assert value['job_memory_max_bytes']==12*1024**3
    if mode in ('query_failure','host_failure'):
        assert value['error_type']=='ValueError' and value['error_code']=='dfine_windows_train_owned_stage_failed'
        if mode=='query_failure':
            assert value['parent_kernel_job_memory_error_type']=='RuntimeError' and 'parent_kernel_job_memory' not in value
        else:
            usage=value['parent_kernel_job_memory'];assert usage['peak_job_commit_bytes']==10*1024**3
            assert usage['protection_verified'] is False and usage['host_error_type']=='ValueError'
    else:
        assert value['parent_kernel_job_memory']['peak_job_commit_bytes']==10*1024**3
        if mode=='host_after_success':assert value['error_code']=='dfine_windows_train_parent_kernel_memory_host_protection_failed'
        if mode in ('host_keyboard','host_exit'):
            assert value['parent_kernel_job_memory']['protection_verified'] is False
            assert value['parent_kernel_job_memory_error_type']==('KeyboardInterrupt' if mode=='host_keyboard' else 'SystemExit')
    marker=json.loads((root/job/'control-publication-receipt.json').read_bytes())
    assert marker['report_sha256']==c.digest(Path(pin['path']).read_bytes()) and marker['cleanup_verified'] is True


@pytest.mark.parametrize('unknown_cleanup',[False,True])
def test_actual_failed_two_row_prefix_is_kept_and_next_failure_cannot_retry(tmp_path,monkeypatch,unknown_cleanup):
    parent=parent_module();a3=module('tools/run-dfine-windows-training-activated-v3.py','_v4_historical_metadata_only')
    actual_local=PROJECT/'runtime/dfine-windows-training-v2/run.json'
    actual_lab=PROJECT/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json'
    before=(actual_local.read_bytes(),actual_lab.read_bytes());context=a3.prepare()
    context['bootstrap_recovery']=parent.recovery_evidence(context)
    context['memory_profile_recovery']=parent.memory_recovery_evidence(context)
    # Exact real historical bytes in a temporary ledger; all execution adapters are explicit fakes.
    snapshot=PROJECT/c.MEMORY_PROFILE_RECOVERY['original_ledger']['path'];raw=snapshot.read_bytes();original=json.loads(raw)
    root=tmp_path/'run';qa=tmp_path/'qa';root.mkdir();qa.mkdir();(root/'run.json').write_bytes(raw)
    monkeypatch.setattr(parent,'ROOT',root);monkeypatch.setattr(parent,'QA',qa)
    context['registration']=deepcopy(context['registration']);context['registration'].update(
        purpose='explicit_fake_new_profile',memory_profile_recovery=deepcopy(c.MEMORY_PROFILE_RECOVERY))
    context['migration']=SimpleNamespace(same_lab_run_lock=lambda:nullcontext())
    context['support']=SimpleNamespace(execution_lock=lambda:nullcontext())
    monkeypatch.setattr(parent,'prepare',lambda:context);monkeypatch.setattr(parent,'unchanged',lambda _:None)
    calls=[]
    def stage(context,manifest,*,gpu,job_id):
        assert gpu and manifest['resume']['updates']==450 and manifest['resume']['committed_exposures']==7130
        calls.append(job_id);value=deepcopy(capability_report.__wrapped__().report['gpu_stage'])
        value.update(job_id=job_id,job_memory_max_bytes=12*1024**3,exit_code=1,error_type='ExplicitNewFailure',
            cleanup_verified=None if unknown_cleanup else True)
        path=qa/(job_id+'.json');parent.write(path,value)
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage);result=parent.execute();retained=(root/'run.json').read_bytes();value=json.loads(retained)
    assert result['state']=='blocked' and value['anchor']==original['anchor'] and value['attempts'][:2]==original['attempts']
    assert len(value['attempts'])==3 and value['attempts'][-1]['elapsed_wall_seconds']>0 and len(value['source_recoveries'])==2
    assert value['attempts'][1]['elapsed_wall_seconds']==195.9539999999979
    assert (value['active_stage_job_id'] is None)==(not unknown_cleanup)
    with pytest.raises(ValueError):parent.execute()
    assert len(calls)==1 and (root/'run.json').read_bytes()==retained
    assert (actual_local.read_bytes(),actual_lab.read_bytes())==before
