"""Get-only native facades and real owned-stage control flow; no processes/ML."""
import ast
from copy import deepcopy
import ctypes
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from mnc_harness import dfine_windows_parent_guard as guard

PROJECT=Path(__file__).resolve().parents[1]
SID='S-1-5-21-1015'


def load(relative):
    path=PROJECT/relative;spec=importlib.util.spec_from_file_location('_v5_owner_'+path.stem.replace('-','_'),path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


class Fn:
    def __init__(self,fn):self.fn=fn
    def __call__(self,*a):return self.fn(*a)


class Basic(ctypes.Structure):_fields_=[('LimitFlags',ctypes.c_ulong)]
class Limits(ctypes.Structure):_fields_=[('BasicLimitInformation',Basic),('ProcessMemoryLimit',ctypes.c_size_t),('JobMemoryLimit',ctypes.c_size_t)]


def fake_native(*,change=None):
    calls=[]
    def limits(job,kind,pointer,*args):
        calls.append(('query_job',job,kind));v=pointer._obj
        v.BasicLimitInformation.LimitFlags=0x2300 if change!='breakaway' else 0x2b00
        v.ProcessMemoryLimit=guard.MEMORY;v.JobMemoryLimit=guard.MEMORY if change!='memory' else guard.MEMORY*2
        return 1
    def opened(access,inherit,pid):calls.append(('open',access,inherit,pid));return pid
    def times(handle,start,*unused):start._obj.dwLowDateTime=201 if handle==101 else 202;start._obj.dwHighDateTime=0;return 1
    def affinity(handle,current,system):current._obj.value=15 if change!='affinity' else 31;system._obj.value=255;return 1
    kernel=SimpleNamespace(QueryInformationJobObject=Fn(limits),OpenProcess=Fn(opened),GetCurrentProcess=Fn(lambda:101),
        GetProcessId=Fn(lambda h:h),GetProcessTimes=Fn(times),IsProcessInJob=Fn(lambda h,j,p:setattr(p._obj,'value',1) or 1),
        GetProcessAffinityMask=Fn(affinity),GetPriorityClass=Fn(lambda h:0x4000 if change!='priority' else 0x20),
        WaitForSingleObject=Fn(lambda h,t:0x102 if change!='retired' else 0),CloseHandle=Fn(lambda h:calls.append(('close',h)) or 1))
    api=SimpleNamespace(kernel=kernel,checked=lambda v:v if v else (_ for _ in ()).throw(ValueError('explicit_native_query_failed')),
        owner_sid=lambda h:SID if change!='sid' else 'S-1-5-21-999',ExtendedLimits=Limits)
    return api,calls


def profile(tmp_path):
    cwd=tmp_path/str(uuid4());cwd.mkdir()
    owner={'pid':102,'owner_sid':SID,'process_created_filetime':202}
    header=guard.make_header(job_id=cwd.name,cwd=cwd,owner=owner,
        parent_identity={'pid':101,'owner_sid':SID,'process_created_filetime':201},parent_source_sha256='a'*64,
        registration_sha256='b'*64,controls={'cpu_affinity_mask':15})
    return cwd,owner,header


def test_native_sampler_queries_only_owned_job_and_handles_without_mutators(tmp_path):
    cwd,owner,header=profile(tmp_path);api,calls=fake_native();member=SimpleNamespace(**owner,value=lambda:owner.copy())
    child=SimpleNamespace(job=900,process=102,api=api)
    value=guard.native_controls(child,(member,),header,SimpleNamespace(MAX_CURRENT_MEMBERS=256,job_pids=lambda _:(102,)))
    assert value['job_memory_max_bytes']==guard.MEMORY and value['members'][0]['cpu_affinity_mask']==15
    assert calls==[('query_job',900,9),('open',0x101400,False,102),('close',102)]
    assert guard.current_identity(api)==header['parent']
    calls_ast=[ast.unparse(n.func) for n in ast.walk(ast.parse((PROJECT/'mnc_harness/dfine_windows_parent_guard.py').read_bytes())) if isinstance(n,ast.Call)]
    assert not any(name.rsplit('.',1)[-1].startswith(('Set','Terminate','CreateProcess')) for name in calls_ast)


@pytest.mark.parametrize('change',['breakaway','memory','affinity','priority','retired','sid'])
def test_actual_native_unknown_or_changed_controls_fail_closed_and_close_query_handle(tmp_path,change):
    _,owner,header=profile(tmp_path);api,calls=fake_native(change=change)
    member=SimpleNamespace(**owner,value=lambda:owner.copy());child=SimpleNamespace(job=900,process=102,api=api)
    with pytest.raises(ValueError):guard.native_controls(child,(member,),header,SimpleNamespace(MAX_CURRENT_MEMBERS=256,job_pids=lambda _:(102,)))
    if any(row[0]=='open' for row in calls):assert calls[-1]==('close',102)


def test_read_io_duration_is_measured_separately_and_safe_context_has_no_absolute_path(tmp_path):
    worker=load('tools/migrate-dfine-windows-checkpoint-v5.py');clock=SimpleNamespace(now=0.)
    c=SimpleNamespace(RATE=64*1024**2,LIMIT=2*1024**3);monitor=SimpleNamespace(sample=lambda:None)
    files=worker.Files(c,monitor,SID,[],clock=lambda:clock.now,sleep=lambda s:None)
    p=tmp_path/'opaque-checkpoint.pth';p.write_bytes(b'fixture')
    class Stream:
        def tell(self):return 0
        def read(self,size):clock.now+=6.;return b'fixture'
    assert files.read_block(p,p.stat(),Stream(),7)==b'fixture'
    value=files.io_evidence();assert value['maximum_read_call_seconds']==6. and value['cause_determined'] is False
    assert value['last_operation']['relative']=='opaque-checkpoint.pth'
    assert str(tmp_path) not in json.dumps(value) and value['last_operation']['returned_bytes']==7


@pytest.mark.parametrize('mode',['normal_poll','late_final_poll','native_unknown','cancel'])
def test_real_owned_parent_retains_cleanup_and_requires_final_sampler_freshness(tmp_path,monkeypatch,mode):
    parent=load('tools/run-dfine-windows-checkpoint-migration-v5.py')
    from mnc_harness import process_runner,local_gpu_job
    # Actual immutable retained prerequisites, with zero checkpoint-byte reads.
    original=load('tools/run-dfine-windows-checkpoint-migration-activated-v3.py').prepare()
    clock=SimpleNamespace(now=10.);api,native_calls=fake_native();jobs=[]
    class Job:
        def __init__(self):
            self.api=api;self.job=900;self.process=102;self.resumed=False;self.evidence={'pid':102,'owner_sid':SID,'process_created_filetime':202,
                'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False};jobs.append(self)
        def start(self,args,env,cwd,memory):
            assert memory==8192 and env['CUDA_VISIBLE_DEVICES']=='' and args[1:4]==['-I','-S','-B']
        def resume(self):self.resumed=True
        def poll(self):
            if mode=='late_final_poll':clock.now+=5.01
            if mode=='cancel':raise KeyboardInterrupt()
            return 0
        def cleanup(self):self.job=None;return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',Job)
    member=local_gpu_job.OwnedJobMember(102,202,SID)
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda _:(member,));monkeypatch.setattr(local_gpu_job,'job_pids',lambda _:(102,))
    sampler_class=guard.ParentSampler
    def sampler(*args,**kwargs):
        value=sampler_class(*args,**kwargs,clock=lambda:clock.now)
        if mode=='native_unknown':
            def unknown():raise ValueError('dfine_windows_migration_parent_guard_explicit_native_unknown')
            value.sample=unknown
        return value
    monkeypatch.setattr(guard,'ParentSampler',sampler)
    monkeypatch.setattr(parent,'time',SimpleNamespace(monotonic=lambda:clock.now,sleep=lambda s:None))
    cwd=tmp_path/str(uuid4());cwd.mkdir();qa=tmp_path/'qa';qa.mkdir();ledger=tmp_path/'run.json'
    ledger.write_bytes(original['history_raw']);before=ledger.read_bytes()
    monkeypatch.setattr(parent,'QA',qa);monkeypatch.setattr(parent,'LEDGER',ledger);monkeypatch.setattr(parent,'source_pins_unchanged',lambda _:None)
    parent.REGISTRATION_SHA='b'*64
    context={**original,'registration':deepcopy(original['registration']),'modules':dict(original['modules'])}
    context['registration']['sources']['parent']={'path':'tools/run-dfine-windows-checkpoint-migration-v5.py','sha256':'a'*64}
    context['modules']['parent_guard']=guard
    from mnc_harness import dfine_windows_control_publish
    context['modules']['control_publish']=dfine_windows_control_publish
    context['modules']['runtime']=SimpleNamespace(host_resources=lambda _:{'available_ram_bytes':8*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':clock.now},check_host=lambda *a,**k:None)
    context['modules']['support']=SimpleNamespace(environment=lambda _: {},own_controls=lambda _:{'cpu_affinity_mask':15,'priority_class_value':0x4000})
    if mode=='cancel':
        with pytest.raises(KeyboardInterrupt):parent.execute_owned(cwd.name,cwd,context)
    else:parent.execute_owned(cwd.name,cwd,context)
    report=json.loads((qa/(cwd.name+'.json')).read_bytes())
    assert report['cleanup_verified'] is True and report['remaining_processes']==0 and report['overall_verified'] is False
    assert jobs[0].job is None and ledger.read_bytes()==before
    if mode=='normal_poll':
        assert report['parent_guard']['final_freshness_checked'] is True
        assert json.loads((cwd/'manifest.json').read_bytes())['parent_guard']==report['parent_guard']['header']
        assert json.loads((cwd/'owner-context.json').read_bytes()).keys()=={'pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed','job_id','gpu_uuid','job_memory_max_bytes','cpu_affinity_mask','priority_class_value'}
        proof=report['parent_guard']
        leaf={'parent_guard':{'header':proof['header'],'observed_sequence':proof['checks'],'last_heartbeat':deepcopy(proof['last']),
            'direct_native_checks':1,'maximum_direct_check_duration_seconds':.01,'inter_io_elapsed_is_resource_gap':False}}
        parent.validate_parent_guard(report,leaf,context)
        outside=deepcopy(leaf);outside['parent_guard']['last_heartbeat']['sampled_monotonic']+=.01
        with pytest.raises(ValueError,match='time_order_required'):parent.validate_parent_guard(report,outside,context)
        reverse=deepcopy(report);reverse['parent_guard']['first']['sampled_monotonic']+=.01
        with pytest.raises(ValueError):parent.validate_parent_guard(reverse,leaf,context)
    elif mode=='late_final_poll':
        assert report['parent_guard']['final_freshness_checked'] is False and 'stale_or_gap' in report['error_code']


def test_v5_closed_parent_is_inert_before_any_native_start_or_output(tmp_path,monkeypatch,capsys):
    parent=load('tools/run-dfine-windows-checkpoint-migration-v5.py');assert parent.REGISTRATION_SHA is None
    monkeypatch.setattr(parent,'ROOT',tmp_path/'absent');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    assert parent.main([])==0 and parent.main(['--execute'])==2
    assert not list(tmp_path.iterdir()) and 'registration_not_published' in capsys.readouterr().out


def test_registered_v5_prepare_only_reads_metadata_and_preserves_both_failures_and_history(monkeypatch):
    wrapper=load('tools/run-dfine-windows-checkpoint-migration-activated-v5.py');opener=Path.open
    def no_checkpoint(path,*args,**kwargs):
        if path.suffix=='.pth':pytest.fail('metadata prepare cannot read payload contents')
        return opener(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',no_checkpoint)
    context=wrapper.prepare();parent=wrapper.core_parent();plan=context['plan'];provenance=context['activation_provenance']
    assert parent.REGISTRATION_SHA==wrapper.REGISTRATION_SHA
    assert plan['migration_worker_sha256']==context['registration']['sources']['worker']['sha256']
    assert plan['updates']==450 and plan['committed_exposures']==7130 and plan['cursor']=={'epoch':7,'index':144}
    assert context['history']['sha256']=='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
    assert provenance['prior_failed_attempt']['elapsed_wall_seconds']==0.6870000000053551
    assert provenance['prior_monitor_failure']['elapsed_wall_seconds']==87.
    assert provenance['prior_monitor_failure']['underlying_io_cause_proven'] is False
    assert provenance['prior_monitor_failure']['original_overall_verified'] is False


def test_math_fingerprint_publication_and_runtime_empty_scoping_stay_original_ast():
    new=ast.parse((PROJECT/'tools/migrate-dfine-windows-checkpoint-v5.py').read_bytes())
    old=ast.parse((PROJECT/'tools/migrate-dfine-windows-checkpoint-v3.py').read_bytes())
    functions=lambda tree:{n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    for name in ('publish_generation','owner_sid','replace_write_through','sequential_stream','key'):
        assert ast.dump(functions(new)[name],include_attributes=False)==ast.dump(functions(old)[name],include_attributes=False)
    classes=lambda tree:{n.name:n for n in tree.body if isinstance(n,ast.ClassDef)}
    methods=lambda cls:{n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
    for name in ('reader','hash','runtime_hash','raw','write','atomic'):
        assert ast.dump(methods(classes(new)['Files'])[name],include_attributes=False)==ast.dump(methods(classes(old)['Files'])[name],include_attributes=False)
    assert ast.dump(classes(new)['Writer'],include_attributes=False)==ast.dump(classes(old)['Writer'],include_attributes=False)
    old_pins=load('tools/run-dfine-windows-checkpoint-migration-activated-v5.py').MONITOR_FAILURE_SOURCES
    assert all(hashlib.sha256((PROJECT/relative).read_bytes()).hexdigest()==pin for relative,pin in old_pins.items())


def test_complete_fake_tensor_publication_replays_full_activation_success_schema(tmp_path,monkeypatch):
    """Explicit tiny serializer/native fixture; never a real migration receipt."""
    from test_dfine_windows_checkpoint_migration_v2 import state as state_fixture
    from test_dfine_checkpoint_migration import TORCH,Monitor
    from mnc_harness import dfine_checkpoint_migration as reference
    wrapper=load('tools/run-dfine-windows-checkpoint-migration-activated-v5.py');context=wrapper.prepare();parent=wrapper.core_parent();c=parent.c
    worker=load('tools/migrate-dfine-windows-checkpoint-v5.py');job=str(uuid4())
    # Match production's bounded path length; pytest's per-test name is longer
    # than the real project root on Windows. The UUID still owns every file.
    base=tmp_path.parent;cwd=base/'runtime/dfine-windows-checkpoint-migration-v5'/job;cwd.mkdir(parents=True)
    monkeypatch.setattr(c,'PROJECT',base)  # Only destination metadata root; no original file is changed.
    state=state_fixture.__wrapped__(SimpleNamespace(value=context['plan']));clock=SimpleNamespace(now=10.)
    def sleep(seconds):clock.now+=seconds
    files=worker.Files(c,Monitor(),SID,[cwd],clock=lambda:clock.now,sleep=sleep,sid_reader=lambda _:SID,
        replace=lambda a,b:a.replace(b),opener=lambda p:p.open('rb'))
    saved=[]
    def save(value,stream):saved.append(deepcopy(value));stream.write(b'explicit fake serializer; no Torch import')
    def restore(stream,**kwargs):
        assert kwargs=={'map_location':'cpu','weights_only':True};assert stream.read()==b'explicit fake serializer; no Torch import'
        return deepcopy(saved[-1])
    torch=SimpleNamespace(**vars(TORCH),save=save,load=restore,cuda=SimpleNamespace(is_initialized=lambda:False),serialization=SimpleNamespace(get_safe_globals=lambda:[]))
    durable,records,equality=worker.publish_generation(state,context['plan'],torch,files,reference,cwd/'training',project=PROJECT)
    owner={'pid':102,'owner_sid':SID,'process_created_filetime':202};api,_=fake_native();member=SimpleNamespace(**owner,value=lambda:owner.copy())
    header=guard.make_header(job_id=job,cwd=cwd,owner=owner,parent_identity={'pid':101,'owner_sid':SID,'process_created_filetime':201},
        parent_source_sha256=wrapper.CORE_PARENT_SHA,registration_sha256=wrapper.REGISTRATION_SHA,controls={'cpu_affinity_mask':15})
    runtime=SimpleNamespace(host_resources=lambda _:{'available_ram_bytes':8*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':clock.now},check_host=lambda _:None)
    members=SimpleNamespace(MAX_CURRENT_MEMBERS=256,observe_job_members=lambda _:(member,),job_pids=lambda _:(102,))
    sampler=guard.ParentSampler(SimpleNamespace(api=api,job=900,process=102),runtime,members,header,cwd,lambda *a:None,clock=lambda:clock.now)
    sampler.sample();sampler.assert_fresh(final=True);proof=sampler.evidence()
    native={**owner,'gpu_uuid':None,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL','job_memory_max_bytes':guard.MEMORY}
    verified_runtime={'manifest_sha256':c.RUNTIME_SHA,'actual_all_file_sha256_verified':True}
    leaf={'schema_version':1,'purpose':c.PURPOSE,'state':'windows_checkpoint_migrated_and_cpu_reloaded','training_run_id':c.RUN,
        'plan_sha256':c.fingerprint(context['plan']),'old_binding':context['plan']['old_binding'],'new_binding':context['plan']['new_binding'],
        **deepcopy(c.PROGRESS),**c.PRECISION,'checkpoint_protocol':c.PROTOCOL,'state_equality':equality,'durable_checkpoint':durable,**records,
        'runtime_prepost':{'before':verified_runtime,'after':deepcopy(verified_runtime)},'native_controls_before':native,'native_controls_after':deepcopy(native),
        'source_sha256_before':c.SOURCE_SHA,'source_sha256_after':c.SOURCE_SHA,'source_run_ledger_sha256_before':c.LAB_LEDGER_SHA,'source_run_ledger_sha256_after':c.LAB_LEDGER_SHA,
        'torch_cpu_imported':True,'parent_guard':{'header':header,'observed_sequence':proof['checks'],'last_heartbeat':deepcopy(proof['last']),
            'direct_native_checks':1,'maximum_direct_check_duration_seconds':.01,'inter_io_elapsed_is_resource_gap':False},
        **{key:False for key in ('gpu_used','gpu_queried','model_constructed','optimizer_constructed','rng_restored','training_started','original_files_modified',
            'run_ledger_modified','training_resume_authorized','backend_training_bitwise_identity_claimed','power_loss_directory_durability_claimed')}}
    report={'job_id':job,'cwd':str(cwd),'parent_source_sha256':wrapper.CORE_PARENT_SHA,'registration_sha256':wrapper.REGISTRATION_SHA,
        'plan':context['plan'],'state':'windows_checkpoint_migrated_and_cpu_cleanup_verified','overall_verified':True,'execution_attempted':True,'exit_code':0,
        'cleanup_verified':True,'remaining_processes':0,'source_pins_unchanged':True,'history_before':context['history'],'history_after':context['history'],
        'migration-failure.json':None,'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False,
        'job_memory_max_bytes':guard.MEMORY,**owner,'controls':{'cpu_affinity_mask':15},'observed_owned_members':[owner],
        'migration-result.json':{'sha256':c.fingerprint(leaf),'value':leaf},'parent_guard':proof,'elapsed_wall_seconds':1.,
        'activation_provenance':context['activation_provenance'],**{key:False for key in ('gpu_used','gpu_queried','training_started','training_resume_authorized','run_ledger_modified')}}
    success={'kind':'heartbeat','budget_seconds':.5,'attempts':2,'retries':1,'retry_winerrors':[5],'elapsed_seconds':.109,
        'atomic_publish_succeeded':True,'same_prepared_temporary':True,'sample_values_regenerated':False,'immutable_payload_or_source_modified':False}
    stats={'publisher_sha256':c.FROZEN_SOURCES['mnc_harness/dfine_windows_control_publish.py'],'budget_seconds':.5,'completed_calls':2,
        'failed_calls':0,'total_retries':2,'maximum_publication_seconds':.109,'retry_winerrors':{'5':2},
        'last_by_kind':{'heartbeat':success,'report':dict(success,kind='report')},'sample_values_regenerated':False,'immutable_payload_or_source_modified':False}
    report['control_publication']=stats;report['publication_snapshot_excludes_current_report_call']=True
    receipt={'schema_version':1,'purpose':'completed_windows_control_report_publication_v1','job_id':job,'report_sha256':c.fingerprint(report),
        'parent_source_sha256':wrapper.CORE_PARENT_SHA,'registration_sha256':wrapper.REGISTRATION_SHA,'cleanup_verified':True,'remaining_processes':0,
        'control_publication':dict(stats,completed_calls=3,total_retries=3,retry_winerrors={'5':3})}
    monkeypatch.setattr(parent,'ROOT',base/'runtime/dfine-windows-checkpoint-migration-v5')
    monkeypatch.setattr(wrapper,'core_parent',lambda:parent)
    (cwd/'control-publication-receipt.json').write_bytes(c.canonical(receipt))
    assert wrapper.validate_success(report,context=context)['rng_bytes_preserved'] is True
    missing=deepcopy(report);missing.pop('job_memory_max_bytes')
    with pytest.raises(ValueError):wrapper.validate_success(missing,context=context)
