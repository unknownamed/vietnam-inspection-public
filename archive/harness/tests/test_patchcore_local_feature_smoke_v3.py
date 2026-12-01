"""Fixed local smoke parser/Win32-handle/main seams, all explicitly fake GPU."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT=Path(__file__).resolve().parents[1]


def module():
    path=PROJECT/'tools/run-patchcore-local-feature-smoke-v3.py'
    spec=importlib.util.spec_from_file_location('explicit_local_smoke_fixture',path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def result(m,request):
    from mnc_harness.patchcore import PatchcoreRecipe
    proof={'manifest_sha256':m.RUNTIME_SHA,'file_count':14,'bytes':20,'actual_all_file_sha256_verified':True}
    return {'schema_version':1,'state':'feature_smoke_verified','request_sha256':m.digest(request),
        'recipe_sha256':PatchcoreRecipe().fingerprint,'gpu_uuid':m.GPU,
        'samples':[{'sample_id':row['sample_id'],'image_sha256':row['image_sha256'],'shape':[1600,1024],
                    'dtype':'float32','finite':True,'feature_sha256':str(i+1)*64} for i,row in enumerate(request['samples'])],
        'repeat_identical':True,'repeat_sha256':'1'*64,'allocator_fraction':.30,'confidence':None,
        'precision':'FP32_no_autocast_no_TF32','peak_allocated_bytes':123456,'peak_reserved_bytes':234567,
        'elapsed_compute_seconds':.1,
        'runtime_prepost':{'before':proof,'after':deepcopy(proof)},
        'detection_evaluated':False,'performance_qualified':False,'model_loaded':True,'gpu_used':True}


def test_default_inert_before_gpu_or_process(monkeypatch):
    m=module();monkeypatch.setattr(m,'PROBE_SHA',None)
    monkeypatch.setattr(m,'snapshot',lambda:pytest.fail('GPU must not be queried'))
    with pytest.raises(ValueError,match='unregistered'):m.execute()


def test_registered_actual_runtime_metadata_preflight_never_imports_models():
    import sys
    m=module()
    if not m.RUNTIME.exists():pytest.skip('local root-prepared immutable runtime metadata not installed')
    before=set(sys.modules);runtime=m.metadata()
    assert len(runtime['files'])==17158 and sum(row['bytes'] for row in runtime['files'])==4743630554
    assert 'torch' not in set(sys.modules)-before and 'torchvision' not in set(sys.modules)-before


def test_private_os_lock_refuses_concurrent_parent(tmp_path):
    m=module();m.LOCK_ROOT=tmp_path/'owned'
    with m.execution_lock():
        with pytest.raises(ValueError,match='existing_parent'): 
            with m.execution_lock():pass
    with m.execution_lock():pass


def test_telemetry_raw_parser_requires_exact_gpu_and_complete_process_ids():
    m=module();observed=m.parse_gpu(m.GPU+', 12282, 9000','123, '+m.GPU)
    assert observed['free_mib']==9000 and observed['process_ids']==[123]
    assert observed['process_inventory_complete'] is observed['device_memory_complete'] is True
    assert observed['per_process_memory_complete'] is False and observed['per_process_memory_bytes'] is None
    for gpu,process in ((m.GPU+', 12282, N/A',''),(m.GPU+', 12282, 9000','N/A, '+m.GPU),('other, 12282, 9000','')):
        with pytest.raises(ValueError):m.parse_gpu(gpu,process)


def probe_module():
    path=PROJECT/'tools/patchcore-local-feature-probe.py'
    spec=importlib.util.spec_from_file_location('explicit_feature_probe_fixture',path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def test_actual_prepost_runtime_reader_hashes_real_bytes_and_rejects_mutation(tmp_path):
    m=probe_module();env=tmp_path/'environment';env.mkdir();path=env/'small.dll';path.write_bytes(b'actual-synthetic-runtime')
    rows=[{'path':'small.dll','bytes':path.stat().st_size,'sha256':m.sha(path),'verification_kind':'exact_pinned_wheel_member_sha256'}]
    wire=lambda value:json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
    body={'schema_version':1,'environment':str(env),'packages':m.PACKAGES,'files':rows,
        'installer_generated_record_paths':[],'wheel_proofs':{},'files_fingerprint_sha256':hashlib.sha256(wire(rows)).hexdigest()}
    manifest=env/'manifest.json';manifest.write_bytes(wire(body));expected=m.sha(manifest)
    first=m.verify_runtime(manifest,expected,env);assert first['bytes']==len(b'actual-synthetic-runtime')
    assert first==m.verify_runtime(manifest,expected,env)
    path.write_bytes(b'changed-synthetic-thing!')
    with pytest.raises(ValueError):m.verify_runtime(manifest,expected,env)


@pytest.mark.parametrize('relative',['../foreign','C:/Windows/not-owned','Lib/./file','file:stream'])
def test_runtime_payload_paths_cannot_escape_fixed_environment(tmp_path,relative):
    m=probe_module();env=tmp_path/'env';env.mkdir()
    rows=[{'path':relative,'bytes':0,'sha256':'a'*64,'verification_kind':'installed_record_sha256'}]
    body={'schema_version':1,'environment':str(env),'packages':m.PACKAGES,'files':rows,'installer_generated_record_paths':[],
        'wheel_proofs':{},'files_fingerprint_sha256':hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
    manifest=env/'manifest.json';manifest.write_text(json.dumps(body))
    with pytest.raises(ValueError):m.verify_runtime(manifest,m.sha(manifest),env)


def test_exact_result_binding_repeat_finite_and_no_detection_probability():
    m=module();request={'samples':[{'sample_id':'a'*64,'image_sha256':'c'*64},{'sample_id':'b'*64,'image_sha256':'d'*64}]}
    original=result(m,request);m.validate_result(original,request)
    for key,value in (('repeat_identical',False),('gpu_uuid','other'),('confidence',.95),('performance_qualified',True),('samples',[]),('peak_allocated_bytes',True)):
        changed=deepcopy(original);changed[key]=value
        with pytest.raises(ValueError):m.validate_result(changed,request)
    changed=deepcopy(original);changed['samples'][0]['finite']=False
    with pytest.raises(ValueError):m.validate_result(changed,request)


class Function:
    def __init__(self,call):self.call=call
    def __call__(self,*args):return self.call(*args)


def test_priority_and_affinity_only_touch_the_already_owned_suspended_handle():
    m=module();handle=object();calls=[];state={'affinity':(1<<24)-1,'priority':0x20}
    def owned(name,action):
        def call(p,*args):assert p is handle;calls.append(name);return action(*args)
        return Function(call)
    def get_affinity(current,system):current._obj.value=state['affinity'];system._obj.value=(1<<24)-1;return 1
    def set_affinity(value):state['affinity']=value;return 1
    def set_priority(value):state['priority']=value;return 1
    kernel=SimpleNamespace(GetProcessAffinityMask=owned('getaff',get_affinity),SetProcessAffinityMask=owned('setaff',set_affinity),
        SetPriorityClass=owned('setpriority',set_priority),GetPriorityClass=owned('getpriority',lambda:state['priority']))
    child=SimpleNamespace(process=handle,api=SimpleNamespace(kernel=kernel,checked=lambda value:value if value else (_ for _ in ()).throw(ValueError())))
    proof=m.own_controls(child)
    assert proof['cpu_affinity_mask']==15 and proof['cpu_count']==4 and proof['priority_class_value']==0x4000
    assert calls==['getaff','setaff','setpriority','getaff','getpriority']


@pytest.fixture
def main_fixture(tmp_path,monkeypatch):
    m=module();m.ROOT=tmp_path/'runtime';m.QA=tmp_path/'qa';m.LOCK_ROOT=tmp_path/'shared-lock'
    m.PYTHON=tmp_path/'explicit-python.exe';m.PYTHON.write_bytes(b'explicit-fixture');m.PYTHON_SHA=m.sha(m.PYTHON)
    runtime=tmp_path/'runtime.json';runtime.write_bytes(b'{}');m.RUNTIME=runtime;m.RUNTIME_SHA=m.sha(runtime)
    m.PROBE_SHA=m.sha(m.PROBE);monkeypatch.setattr(m,'metadata',lambda:{'explicit_fixture':True})
    rows=[]
    for i in range(2):
        source=tmp_path/f'source-{i}';source.write_bytes(bytes([i])*12);identity=str(i+1)*64
        row=SimpleNamespace(image_sha256=m.sha(source),decoded_pixel_sha256='a'*64,width=2448,height=2048)
        rows.append((row,identity,source))
    monkeypatch.setattr(m,'select_rows',lambda:rows)
    original_sha=m.sha
    weights=m.PROJECT.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'
    from mnc_harness.patchcore import WEIGHT_SHA256
    # Only the 275MB backbone read is replaced by explicit recorded metadata;
    # every actual staged small source/request/result byte is hashed normally.
    monkeypatch.setattr(m,'sha',lambda path:WEIGHT_SHA256 if Path(path)==weights else original_sha(path))
    snapshots=[]
    def snap():
        value={'gpu_uuid':m.GPU,'free_mib':9000,'total_mib':12282,'process_ids':[111,222],
               'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
               'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':m.time.monotonic()};snapshots.append(value);return value
    monkeypatch.setattr(m,'snapshot',snap)
    events=[]
    class Job:
        def __init__(self):self.evidence={'pid':12345,'owner_sid':'explicit-fixture','process_group':'private_windows_job',
            'process_created_filetime':555,'job_assigned_before_resume':True};self.resumed=False;self.job=object()
        def start(self,args,env,cwd,memory):
            assert memory==4096 and args[1:4]==['-I','-S','-B']
            assert env['CUDA_VISIBLE_DEVICES']==m.GPU and env['CUBLAS_WORKSPACE_CONFIG']==':4096:8'
            manifest=json.loads((cwd/'manifest.json').read_bytes())
            for relative,expected in manifest['source_pins'].items():assert original_sha(cwd/relative)==expected
            requested=json.loads((cwd/'request.json').read_bytes());assert len(requested['samples'])==2
            self.cwd=cwd;self.request=requested;events.append('start')
        def resume(self):self.resumed=True;events.append('resume');m.write(self.cwd/'result.json',result(m,self.request))
        def poll(self):return 0
        def cleanup(self):events.append('cleanup');return {'cleanup_verified':True,'remaining_processes':0}
    import mnc_harness.process_runner as runner
    monkeypatch.setattr(runner,'_WindowsJob',Job)
    import mnc_harness.local_gpu_job as owned
    def observe(child):
        leader=owned.OwnedJobMember(12345,555,'explicit-fixture')
        return (leader,owned.OwnedJobMember(23456,666,'explicit-fixture')) if child.resumed else (leader,)
    monkeypatch.setattr(owned,'observe_job_members',observe)
    def controls(child):assert not child.resumed;events.append('controls');return {'cpu_count':4,'priority_class':'BELOW_NORMAL'}
    monkeypatch.setattr(m,'own_controls',controls)
    return m,events,snapshots,Job


def test_real_main_stages_all_source_and_inputs_before_private_dispatch(main_fixture):
    m,events,snapshots,job=main_fixture;proof=m.execute();receipt=json.loads(Path(proof['path']).read_bytes())
    assert proof['overall_verified'] is True
    assert events==['start','controls','resume','cleanup'] and len(snapshots)==3
    assert receipt['remaining_processes']==0 and receipt['post_gpu']['own_pid_absent'] is True
    assert receipt['detection_evaluated'] is receipt['performance_qualified'] is False


def test_changed_free_memory_before_resume_never_starts_payload_but_cleans_job(main_fixture,monkeypatch):
    m,events,snapshots,job=main_fixture;calls=[]
    def snapshot():
        calls.append(1);return {'gpu_uuid':m.GPU,'free_mib':9000 if len(calls)!=2 else 1000,'total_mib':12282,
            'process_ids':[111,222],'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
            'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':m.time.monotonic()}
    monkeypatch.setattr(m,'snapshot',snapshot);proof=m.execute();receipt=json.loads(Path(proof['path']).read_bytes())
    assert proof['overall_verified'] is False and events==['start','controls','cleanup']
    assert receipt['execution_attempted'] is False and receipt['cleanup_verified'] is True


def test_gpu_postquery_failure_remains_unknown_after_actual_job_cleanup(main_fixture,monkeypatch):
    m,events,snapshots,job=main_fixture;original=m.snapshot;calls=[]
    def snapshot():
        calls.append(1)
        if len(calls)==3:raise ValueError('explicit_gpu_unknown')
        return original()
    monkeypatch.setattr(m,'snapshot',snapshot);proof=m.execute();receipt=json.loads(Path(proof['path']).read_bytes())
    assert receipt['cleanup_verified'] is True and receipt['gpu_cleanup_verified'] is None and proof['overall_verified'] is False


def observed(m,pids,free=9000):
    return {'gpu_uuid':m.GPU,'total_mib':12282,'free_mib':free,'process_ids':sorted(pids),
        'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
        'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':m.time.monotonic()}


def test_stable_unknown_type_wddm_baseline_is_shared_without_idle_claim():
    from mnc_harness.local_gpu_job import OwnedJobMember
    own=(OwnedJobMember(999,999001,'fixture'),)
    m=module();first=observed(m,[11,22,33]);baseline=m.admit_baseline(first,observed(m,[11,22,33],8500))
    assert baseline['process_count']==3 and baseline['other_gpu_idle_claimed'] is False
    assert baseline['per_process_memory_bytes'] is None and baseline['process_type_known'] is False
    # Existing baseline may end; own process appears. No new third-party PID.
    assert m.monitor_resources(observed(m,[11,33,999]),baseline,own) is True
    with pytest.raises(ValueError,match='new_gpu_client'):m.monitor_resources(observed(m,[11,33,999,444]),baseline,own)
    with pytest.raises(ValueError,match='resource_pressure'):m.monitor_resources(observed(m,[11,22,999],4095),baseline,own)


@pytest.mark.parametrize('mutation',[
    lambda row:row.update(process_inventory_complete=False),lambda row:row.update(device_memory_complete=False),
    lambda row:row.update(per_process_memory_bytes={11:100}),lambda row:row.update(per_process_memory_complete=True),
    lambda row:row.update(process_type_known=True),lambda row:row.update(free_mib=True),
    lambda row:row.update(observed_monotonic=-10),lambda row:row.update(process_ids=[True])])
def test_unknown_inventory_or_invented_process_memory_never_admits(mutation):
    m=module();first=observed(m,[11,22]);second=deepcopy(first);mutation(second)
    with pytest.raises(ValueError):m.admit_baseline(first,second)


def test_changed_baseline_pid_inventory_blocks_before_resume():
    m=module()
    with pytest.raises(ValueError,match='baseline_changed'):m.admit_baseline(observed(m,[11,22]),observed(m,[11,22,33]))


@pytest.mark.parametrize('reason',['new_client','pressure','unknown_inventory'])
def test_real_v2_main_monitors_shared_baseline_and_only_cleans_owned_job(main_fixture,monkeypatch,reason):
    m,events,snapshots,job=main_fixture;calls=[]
    def snapshot():
        calls.append(1);value=observed(m,[111,222])
        if len(calls)==3:
            value=observed(m,[111,222,12345])
            if reason=='new_client':value=observed(m,[111,222,12345,888])
            elif reason=='pressure':value['free_mib']=4095
            else:value['process_inventory_complete']=False
        return value
    monkeypatch.setattr(m,'snapshot',snapshot)
    monkeypatch.setattr(job,'poll',lambda self:None)
    proof=m.execute();receipt=json.loads(Path(proof['path']).read_bytes())
    assert proof['overall_verified'] is False and receipt['cleanup_verified'] is True and receipt['gpu_cleanup_verified'] is True
    assert events==['start','controls','resume','cleanup'] and receipt['other_gpu_idle_claimed'] is False
    assert receipt['baseline']['process_ids']==[111,222] and receipt['per_process_gpu_memory_bytes'] is None
    assert receipt['prior_failed_attempt']['sha256']==m.V1_REPORT_SHA


def test_cli_failure_returns_nonzero_without_claiming_gpu_idle(monkeypatch,capsys):
    m=module();monkeypatch.setattr(m.sys,'argv',['fixed-v2','--execute'])
    monkeypatch.setattr(m,'execute',lambda:{'state':'failed','overall_verified':False,'other_gpu_idle_claimed':False})
    with pytest.raises(SystemExit) as error:m.main()
    assert error.value.code==1 and json.loads(capsys.readouterr().out)['overall_verified'] is False


def test_actual_python_child_gpu_pid_is_exempt_only_after_native_job_identity(main_fixture,monkeypatch):
    m,events,snapshots,job=main_fixture;calls=[];polls=[]
    def snapshot():
        calls.append(1)
        return observed(m,[111,222,23456] if len(calls)==3 else [111,222])
    def poll(self):polls.append(1);return None if len(polls)<=2 else 0
    monkeypatch.setattr(m,'snapshot',snapshot);monkeypatch.setattr(job,'poll',poll)
    proof=m.execute();receipt=json.loads(Path(proof['path']).read_bytes())
    assert proof['overall_verified'] is True and receipt['post_gpu']['owned_pid_count']==2
    assert {row['pid'] for row in receipt['observed_owned_members']}=={12345,23456}
    assert receipt['post_gpu']['all_observed_owned_pids_absent'] is True


def test_gpu_child_remaining_never_passes_cleanup_when_leader_absent(main_fixture,monkeypatch):
    m,events,snapshots,job=main_fixture;calls=[]
    def snapshot():
        calls.append(1);return observed(m,[111,222,23456] if len(calls)==3 else [111,222])
    monkeypatch.setattr(m,'snapshot',snapshot);proof=m.execute();receipt=json.loads(Path(proof['path']).read_bytes())
    assert receipt['post_gpu']['own_pid_absent'] is True
    assert receipt['post_gpu']['all_observed_owned_pids_absent'] is False and proof['overall_verified'] is False


def test_unknown_native_member_identity_cannot_be_replaced_by_pid_integer(main_fixture,monkeypatch):
    m,events,snapshots,job=main_fixture
    import mnc_harness.local_gpu_job as owned
    def observe(child):
        if child.resumed:raise ValueError('local_job_process_owner_changed')
        return (owned.OwnedJobMember(12345,555,'explicit-fixture'),)
    monkeypatch.setattr(owned,'observe_job_members',observe)
    proof=m.execute();receipt=json.loads(Path(proof['path']).read_bytes())
    assert proof['overall_verified'] is False and receipt['cleanup_verified'] is True
    assert receipt['final_member_observation_error_type']=='ValueError'
