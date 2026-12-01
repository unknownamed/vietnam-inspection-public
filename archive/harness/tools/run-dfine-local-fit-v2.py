"""Fixed Windows D-FINE fresh-COCO two-image FP32 fit. Default inert.

No arbitrary script/model/input/GPU CLI; no resume or evaluation capability.
The shared PatchCore desktop GPU lock is used by the same native Job owner.
The independent private-runtime preparation is pinned below.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import time
from types import ModuleType
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_training as geometry
from mnc_harness import dfine_windows_runtime as runtime

ENV=PROJECT/'runtime/environments/dfine-cuda-cp312-v1'
PYTHON=Path(sys._base_executable).resolve()
PYTHON_SHA='b847bb9f4e48c19f585c8bf7d8b355f3f8c6d2125717ece9c9d7e16fb9f09de8'
MANIFEST=ENV/'installed-runtime-manifest.json'
MANIFEST_SHA='4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2'
PREPARATION_REPORT=PROJECT/'qa-output/dfine-windows-preparation-v5/00000000-0000-4000-8000-aa50ef6c287e.json'
PREPARATION_REPORT_SHA='31d63417630b77de5e70822498f0cb4c915187f5766c51e93a3a87ebc851478d'
FIT_CONTRACT=PROJECT/'mnc_harness/dfine_windows_fit_contract_v2.py'
FIT_CONTRACT_SHA='587136a83075cb9eda00395b1bfc7ab5b844b75c02de7ff6f322c09c7d04cbea'
FAILED_FIT=PROJECT/'qa-output/dfine-local-fit-v1/00000000-0000-4000-8000-fca0b83e2bb4.json'
FAILED_FIT_SHA='fa374ffc55f4a64e9f28c6b77e9957e9824e37b8f9090dea9ed195c3f554c232'
CPU_DIAGNOSTIC=PROJECT/'qa-output/dfine-windows-checkpoint-diagnostic-v1/00000000-0000-4000-8000-c5f4f9819f05.json'
CPU_DIAGNOSTIC_SHA='62b3601a5713cca555974337010c3fb1bdd237c80c0d4be98bc39f7e1f4ac3fd'
LOCK=PROJECT/'requirements/dfine-windows-cp312.lock.json'
LOCK_SHA='ba3cb22d81c517edb58d3db7c5f31af02c44b09a9a2bc5f0ec175bd86ad75795'
ASSETS=PROJECT/'runtime/dfine-windows-assets-v1'
ROOT=PROJECT/'runtime/dfine-local-fit-v2'
QA=PROJECT/'qa-output/dfine-local-fit-v2'
SMOKE=PROJECT/'tools/run-patchcore-local-feature-smoke-v3.py'
SMOKE_SHA='1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b'
PLAN=PROJECT/'runtime/dfine-development/lab-stage-v2/transfer-plan.json'
PLAN_SHA='f36b5081b38bb1d7a57585194f9a2c06ef6302a0d67503816f7b85ea1ca7c219'
TRAIN=PROJECT/'runtime/dfine-development/lab-stage-v2/train-manifest.json'
TRAIN_SHA='5447c0f48f01ac66397cb06fb89107bfeb71ab364e56f2051e15522dac79990c'
SETTINGS=PROJECT/'runtime/dfine-development/lab-stage-v2/settings.json'
SETTINGS_SHA='3d3cb8644798ebaa25d3a0905faaa26ca22cefecd6ad03b8b93fe9182d5399dc'
OFFICIAL=PROJECT/'runtime/dfine-development/train-seed42-v1/source'
WEIGHTS=PROJECT/'runtime/model-assets/dfine-x-coco/dfine_x_coco.pth'
TIMEOUT_SECONDS=300
SOURCES={
 'mnc_harness/dfine_training.py':'410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2',
 'mnc_harness/adapters/dfine_worker_v5.py':'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e',
 'mnc_harness/process_runner.py':'320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6',
 'mnc_harness/local_gpu_job.py':'7bcd7c991368d0e36b2b7621164f46fe9b9ffafb8c6f13ca9943d28336058fde',
 'mnc_harness/dfine_windows_runtime.py':'a920207e2aac10daa17906ed7f5761d9e3ba1b34a18be82fe2ea68a39f1a0c2d',
 'mnc_harness/adapters/dfine_windows_worker_v2.py':'533b2a6b3f9cfbfd0be21cf68d7200310cf97e93cf09e70a5bbfe0ea11e72a6f'}


def canonical(v):return runtime.canonical(v)
def sha(path):return runtime.file_hash(path)
def write(path,value):
    path=runtime.plain(path);temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temporary.open('xb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)
def known_file(path,raw):
    path=runtime.plain(path);path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError('dfine_windows_existing_asset_changed')
    else:
        with path.open('xb') as stream:stream.write(raw)


def support():
    if sha(SMOKE)!=SMOKE_SHA:raise ValueError('dfine_windows_native_owner_source_changed')
    value=ModuleType('_dfine_fixed_desktop_owner');value.__file__=str(SMOKE);sys.modules[value.__name__]=value
    exec(compile(SMOKE.read_bytes(),str(SMOKE),'exec'),value.__dict__);return value


def validator():
    if FIT_CONTRACT_SHA is None or sha(FIT_CONTRACT)!=FIT_CONTRACT_SHA:raise ValueError('dfine_windows_fit_validator_unregistered_or_changed')
    value=ModuleType('_fixed_dfine_windows_fit_validator');value.__file__=str(FIT_CONTRACT)
    exec(compile(FIT_CONTRACT.read_bytes(),str(FIT_CONTRACT),'exec'),value.__dict__)
    if (value.RUNTIME_MANIFEST_SHA!=MANIFEST_SHA or value.PREPARATION_REPORT_SHA!=PREPARATION_REPORT_SHA
            or value.source_pins()!=SOURCES):raise ValueError('dfine_windows_fit_validator_registration_changed')
    return value


def preparation_evidence():
    if PREPARATION_REPORT is None or PREPARATION_REPORT_SHA is None:raise ValueError('dfine_windows_preparation_success_unregistered')
    path=runtime.plain(PREPARATION_REPORT)
    if path.stat().st_size>2*1024**2 or sha(path)!=PREPARATION_REPORT_SHA:raise ValueError('dfine_windows_preparation_success_changed')
    return {'path':str(path),'sha256':PREPARATION_REPORT_SHA,'value':json.loads(path.read_bytes())}


def prior_lifecycle_evidence():
    result={}
    for name,path,pin in (('failed_fit',FAILED_FIT,FAILED_FIT_SHA),('cpu_diagnostic',CPU_DIAGNOSTIC,CPU_DIAGNOSTIC_SHA)):
        path=runtime.plain(path)
        if path.stat().st_size>4*1024**2 or sha(path)!=pin:raise ValueError('dfine_windows_prior_lifecycle_evidence_changed')
        result[name]={'path':str(path),'sha256':pin,'value':json.loads(path.read_bytes())}
    validator().validate_prior_evidence(result);return result


def profile():
    return {'purpose':'dfine_x_windows_fresh_coco_fp32_fit_cache_lifecycle_v2','source_pins':SOURCES,'runtime_manifest_sha256':MANIFEST_SHA,
        'preparation_report_sha256':PREPARATION_REPORT_SHA,'fit_contract_sha256':FIT_CONTRACT_SHA,
        'failed_fit_report_sha256':FAILED_FIT_SHA,'cpu_diagnostic_report_sha256':CPU_DIAGNOSTIC_SHA,
        'checkpoint_lifecycle_policy':'unused_allocator_cache_release_then_original_restore_v2',
        'python_sha256':PYTHON_SHA,'lock_sha256':LOCK_SHA,'train_manifest_sha256':TRAIN_SHA,'settings_sha256':SETTINGS_SHA,
        'gpu_uuid':runtime.GPU,'allocator_max_bytes':runtime.ALLOCATOR_BYTES,'gpu_reserve_min_bytes':runtime.GPU_RESERVE_BYTES,
        'host_reserve_min_bytes':runtime.HOST_RESERVE_BYTES,'job_memory_max_bytes':runtime.JOB_MEMORY_BYTES,'cpu_count':4,
        'timeout_seconds':TIMEOUT_SECONDS,'fit_scope':'two_TRAIN_images_forward_backward_one_optimizer_step_save_reload',
        'precision':'full_fp32_model_loss_backward_v1','model_ast_source_sha256':SOURCES['mnc_harness/adapters/dfine_worker_v5.py'],
        'resume_registered':False,'evaluation_registered':False,'lab_sources_or_limits_changed':False,
        'filesystem_network_os_sandbox_claimed':False,'backend_bitwise_identity_claimed':False}


def metadata():
    if (PYTHON_SHA is None or MANIFEST_SHA is None or PREPARATION_REPORT_SHA is None or FIT_CONTRACT_SHA is None
            or any(pin is None for pin in SOURCES.values())):
        raise ValueError('dfine_windows_fit_runtime_or_source_not_registered')
    if PYTHON!=Path(sys.base_prefix)/'python.exe' or sha(PYTHON)!=PYTHON_SHA or sha(MANIFEST)!=MANIFEST_SHA or sha(LOCK)!=LOCK_SHA:
        raise ValueError('dfine_windows_runtime_or_lock_changed')
    runtime.verify_base_python()
    for path,pin in SOURCES.items():
        if sha(PROJECT/path)!=pin:raise ValueError('dfine_windows_reviewed_source_changed')
    for path,pin in ((PLAN,PLAN_SHA),(TRAIN,TRAIN_SHA),(SETTINGS,SETTINGS_SHA)):
        if sha(path)!=pin:raise ValueError('dfine_windows_original_training_artifact_changed')
    geometry.validate_original_training_manifest(json.loads(TRAIN.read_bytes()));geometry.TrainSettings(**json.loads(SETTINGS.read_bytes()))
    validator().validate_preparation_evidence(preparation_evidence())
    prior_lifecycle_evidence()
    return profile()


def prepare_assets():
    """Tiny fixed code copies only; original 701 source/data/weights stay readonly."""
    copied={}
    for relative,pin in SOURCES.items():
        if relative.endswith('local_gpu_job.py'):continue
        target='code/'+relative.replace('dfine_worker_v5.py','dfine_worker.py');raw=(PROJECT/relative).read_bytes()
        if runtime.digest(raw)!=pin:raise ValueError('dfine_windows_source_changed_during_stage')
        known_file(ASSETS/target,raw);copied[target]=pin
    for relative in ('code/mnc_harness/__init__.py','code/mnc_harness/adapters/__init__.py'):
        known_file(ASSETS/relative,b'');copied[relative]=runtime.digest(b'')
    assets={'schema_version':1,'source_root':str(OFFICIAL),'source_tree_fingerprint':'9b651457227d65c7432a55d3cb9adeff23d52746646fd0595d72a373a4af2dfd',
        'weights_path':str(WEIGHTS),'weights_sha256':geometry.COCO_WEIGHTS_SHA256,'runtime_pins':[
            {'path':str(ASSETS/'code/mnc_harness/adapters/dfine_worker.py'),'sha256':SOURCES['mnc_harness/adapters/dfine_worker_v5.py']},
            {'path':str(ASSETS/'code/mnc_harness/dfine_training.py'),'sha256':SOURCES['mnc_harness/dfine_training.py']}]}
    known_file(ASSETS/'assets.json',canonical(assets))
    if sha(WEIGHTS)!=geometry.COCO_WEIGHTS_SHA256:raise ValueError('dfine_windows_official_coco_changed')
    original=json.loads(TRAIN.read_bytes());paths={Path(row['relative_path']).name:row for row in json.loads(PLAN.read_bytes())['files']
        if row['relative_path'].startswith('train/inputs/')}
    for row in original['samples']:
        pin=paths[row['sample_id']+'.image'];path=runtime.plain(pin['local_path'])
        if pin['sha256']!=row['image_sha256'] or sha(path)!=row['image_sha256']:raise ValueError('dfine_windows_original_image_changed')
        row['image_path']=str(path)
    geometry.validate_original_training_manifest(original)
    binding={'source_commit':geometry.SOURCE_COMMIT,'source_tree_fingerprint':assets['source_tree_fingerprint'],
        'coco_initial_sha256':geometry.COCO_WEIGHTS_SHA256,'train_member_fingerprint':original['member_fingerprint'],
        'source_manifest_sha256':original['source_manifest_sha256'],'contract_sha256':geometry.TRAIN_CONTRACT_SHA256,
        'settings_sha256':geometry.TrainSettings(**json.loads(SETTINGS.read_bytes())).fingerprint,
        'runtime_pins_fingerprint':geometry.digest(assets['runtime_pins'])}
    return copied,original,binding


def host_resources(path):
    import ctypes,shutil
    from ctypes import wintypes
    class MemoryStatus(ctypes.Structure):
        _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(n,ctypes.c_ulonglong) for n in
            ('total_phys','avail_phys','total_page','avail_page','total_virtual','avail_virtual','avail_extended')]
    value=MemoryStatus();value.length=ctypes.sizeof(value);fn=ctypes.WinDLL('kernel32',use_last_error=True).GlobalMemoryStatusEx
    fn.argtypes=[ctypes.POINTER(MemoryStatus)];fn.restype=wintypes.BOOL
    if not fn(ctypes.byref(value)):raise ValueError('dfine_windows_host_resources_unknown')
    return {'available_ram_bytes':int(value.avail_phys),'disk_free_bytes':shutil.disk_usage(path).free,'observed_monotonic':time.monotonic()}


def check_host(value,*,admission=False):
    if (type(value) is not dict or any(type(value.get(k)) is not int or value[k]<0 for k in ('available_ram_bytes','disk_free_bytes'))
            or type(value.get('observed_monotonic')) not in (int,float) or not math.isfinite(value['observed_monotonic'])
            or not 0<=time.monotonic()-value['observed_monotonic']<=2):raise ValueError('dfine_windows_fresh_host_resources_required')
    if value['available_ram_bytes']<runtime.HOST_RESERVE_BYTES+(runtime.JOB_MEMORY_BYTES if admission else 0):
        raise ValueError('dfine_windows_host_reserve_low')
    if value['disk_free_bytes']<16*1024**3:raise ValueError('dfine_windows_disk_reserve_low')
    return value


def verify_original_inputs_after_cleanup(cwd):
    """Read-only full original source/COCO/TRAIN check; never stages repairs."""
    def verified(path,pin):
        check_host(host_resources(cwd))
        if sha(path)!=pin:raise ValueError('dfine_windows_original_input_changed_after')
    inventory=json.loads((OFFICIAL/'source-files.json').read_bytes())['file_hashes']
    if geometry.digest(inventory)!='9b651457227d65c7432a55d3cb9adeff23d52746646fd0595d72a373a4af2dfd':
        raise ValueError('dfine_windows_original_source_inventory_changed')
    actual={item.relative_to(OFFICIAL).as_posix() for item in OFFICIAL.rglob('*') if item.is_file() and item.name!='source-files.json'}
    if actual!=set(inventory):raise ValueError('dfine_windows_original_source_members_changed')
    for relative,pin in inventory.items():verified(OFFICIAL/relative,pin)
    verified(WEIGHTS,geometry.COCO_WEIGHTS_SHA256)
    original=geometry.validate_original_training_manifest(json.loads(TRAIN.read_bytes()))
    paths={Path(row['relative_path']).name:row for row in json.loads(PLAN.read_bytes())['files'] if row['relative_path'].startswith('train/inputs/')}
    for row in original['samples']:
        item=paths[row['sample_id']+'.image']
        if item['sha256']!=row['image_sha256']:raise ValueError('dfine_windows_original_image_contract_changed')
        verified(runtime.plain(item['local_path']),row['image_sha256'])
    return {'source_tree_fingerprint':geometry.digest(inventory),'weights_sha256':geometry.COCO_WEIGHTS_SHA256,
        'train_member_fingerprint':original['member_fingerprint'],'image_count':len(original['samples']),'all_image_byte_sha256_verified':True}


def probe_checkpoint_readback(cwd):
    path=runtime.plain(cwd/'fit-probe/probe-roundtrip.pth');before=path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<before.st_size<=2*1024**3:
        raise ValueError('dfine_windows_probe_payload_private_size_required')
    pin=sha(path);after=path.stat();key=lambda s:(s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns)
    if key(before)!=key(after):raise ValueError('dfine_windows_probe_payload_identity_changed')
    return {'path':str(path),'sha256':pin,'bytes':before.st_size,'deserialized_by_parent':False,
        'identity':{'device':before.st_dev,'inode':before.st_ino,'bytes':before.st_size,'mtime_ns':before.st_mtime_ns,
            'nlink':1,'regular_file':True}}


def execute():
    metadata();m=support()
    if os.name!='nt':raise ValueError('dfine_windows_required')
    # EXACT same private desktop GPU lock as all reviewed PatchCore local jobs.
    with m.execution_lock():
        ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        signature=runtime.digest(canonical(profile()));index=ROOT/'attempt-index.json'
        attempts=json.loads(index.read_bytes()) if index.exists() else {'schema_version':1,'attempts':[]}
        if any(row['profile_sha256']==signature for row in attempts['attempts']):raise ValueError('dfine_windows_unchanged_fit_attempt_preserved_no_replay')
        job=str(uuid4());cwd=ROOT/job;cwd.mkdir();attempts['attempts'].append({'job_id':job,'profile_sha256':signature,'state':'reserved'})
        write(index,attempts);result=_execute_owned(job,cwd,m)
        attempts['attempts'][-1].update(state=result['state'],report_sha256=result['sha256']);write(index,attempts);return result


def _execute_owned(job,cwd,m):
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness.local_gpu_job import observe_job_members,remember_members,absence_for_all_observed
    path=QA/(job+'.json');started=time.monotonic();child=None;resumed=False;history={};error=None;interruption=None
    result={'schema_version':1,'job_id':job,'state':'preparing','profile':profile(),'profile_sha256':runtime.digest(canonical(profile())),
        'parent_source_sha256':sha(Path(__file__)),'cwd':str(cwd),'execution_attempted':False,'cleanup_verified':None,'gpu_cleanup_verified':None,
        'probe_scope':'fresh_COCO_fit_only','training_qualified':False,'performance_qualified':False,'confidence':None}
    def observe():
        members=observe_job_members(child);remember_members(history,members)
        result['observed_owned_members']=[v.value() for _,v in sorted(history.items())];write(path,result);return members
    try:
        result['preparation_evidence']=preparation_evidence();result['prior_lifecycle_evidence']=prior_lifecycle_evidence()
        check_host(host_resources(cwd),admission=True);pins,train,binding=prepare_assets();result['expected_binding']=binding
        write(cwd/'train-manifest.json',train);known_file(cwd/'settings.json',SETTINGS.read_bytes())
        manifest={'source_root':str(ASSETS),'source_pins':pins,'environment':str(ENV),'python_sha256':PYTHON_SHA,
            'runtime_manifest':str(MANIFEST),'runtime_manifest_sha256':MANIFEST_SHA,'binding':binding}
        write(cwd/'manifest.json',manifest);result['manifest_sha256']=sha(cwd/'manifest.json')
        first=m.checked_snapshot(m.snapshot())
        if first['free_mib']*1024**2<runtime.ALLOCATOR_BYTES+runtime.GPU_RESERVE_BYTES:raise ValueError('dfine_windows_gpu_admission_headroom_low')
        child=_WindowsJob();args=[str(PYTHON),'-I','-S','-B',str(ASSETS/'code/mnc_harness/adapters/dfine_windows_worker_v2.py'),'--manifest',str(cwd/'manifest.json')]
        child.start(args,m.environment(cwd),cwd,8192);result.update(child.evidence);controls=m.own_controls(child);result['controls']=controls
        members=observe()
        if child.evidence['pid'] not in {v.pid for v in members}:raise ValueError('dfine_windows_suspended_leader_missing')
        second=m.checked_snapshot(m.snapshot());result['baseline']=m.admit_baseline(first,second)
        result['baseline_snapshots']={'first':first,'second':second}
        if second['free_mib']*1024**2<runtime.ALLOCATOR_BYTES+runtime.GPU_RESERVE_BYTES:raise ValueError('dfine_windows_gpu_headroom_changed')
        owner={k:child.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
        owner.update(job_id=job,gpu_uuid=runtime.GPU,job_memory_max_bytes=runtime.JOB_MEMORY_BYTES,
            cpu_affinity_mask=controls['cpu_affinity_mask'],priority_class_value=controls['priority_class_value'])
        write(cwd/'owner-context.json',owner);check_host(host_resources(cwd),admission=True)
        result['invocation']={'executable':str(PYTHON),'executable_sha256':PYTHON_SHA,'arguments':args[1:]}
        result['resource_monitor']={'checks':0,'max_gap_seconds':0.,'minimum_gpu_free_bytes':second['free_mib']*1024**2,
            'minimum_host_available_bytes':2**63-1,'minimum_disk_free_bytes':2**63-1}
        result.update(state='running',execution_attempted=True);write(path,result);child.resume();resumed=True;deadline=time.monotonic()+TIMEOUT_SECONDS
        last_check=time.monotonic()
        while True:
            status=child.poll()
            if status is not None:result['exit_code']=status;break
            if time.monotonic()>=deadline:raise ValueError('dfine_windows_fit_timeout')
            observe();gpu=m.snapshot();members=observe();m.monitor_resources(gpu,result['baseline'],members);host=check_host(host_resources(cwd))
            now=time.monotonic();gap=now-last_check
            if gap>5:raise ValueError('dfine_windows_fit_resource_monitor_gap')
            monitor=result['resource_monitor'];monitor['checks']+=1;monitor['max_gap_seconds']=max(monitor['max_gap_seconds'],gap)
            monitor['minimum_gpu_free_bytes']=min(monitor['minimum_gpu_free_bytes'],gpu['free_mib']*1024**2)
            monitor['minimum_host_available_bytes']=min(monitor['minimum_host_available_bytes'],host['available_ram_bytes'])
            monitor['minimum_disk_free_bytes']=min(monitor['minimum_disk_free_bytes'],host['disk_free_bytes']);last_check=now
            for name,limit in (('result.json',4*1024**2),('failure.json',256*1024),('fit-probe/numeric-diagnostics.json',256*1024)):
                p=cwd/name
                if p.exists() and p.stat().st_size>limit:raise ValueError('dfine_windows_owned_output_limit')
            time.sleep(.1)
        if result['exit_code']!=0:raise ValueError('dfine_windows_fit_worker_failed')
    except BaseException as failure:
        error=str(failure) if type(failure) is ValueError and __import__('re').fullmatch(r'(?:dfine_windows|local_smoke|local_job)_[a-z0-9_]+',str(failure)) else type(failure).__name__
        result.update(error_code=error,parent_error_type=type(failure).__name__)
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finally:
        try:
            if child is not None and child.job:observe()
        except BaseException as failure:result['final_member_observation_error_type']=type(failure).__name__
        try:result.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as failure:result.update(cleanup_verified=False,cleanup_error_type=type(failure).__name__)
        try:
            end=m.checked_snapshot(m.snapshot());absent=absence_for_all_observed(end['process_ids'],history) if history else not resumed
            result.update(gpu_cleanup_verified=absent,post_gpu_snapshot=end,post_gpu={'all_observed_owned_pids_absent':absent,
                'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
                'per_process_memory_bytes':None,'other_gpu_idle_claimed':False,'owned_pid_count':len(history)})
        except BaseException as failure:result['post_gpu_error_type']=type(failure).__name__
        try:
            metadata()
            if sha(Path(__file__))!=result['parent_source_sha256']:raise ValueError('dfine_windows_parent_changed_after')
            result['source_pins_unchanged']=True
            for name in ('manifest.json','failure.json','result.json','checkpoint-lifecycle.json','fit-probe/fit-probe-receipt.json','fit-probe/numeric-diagnostics.json','fit-probe/probe-roundtrip.receipt.json'):
                p=cwd/name
                if p.exists():
                    if p.stat().st_size>4*1024**2:raise ValueError('dfine_windows_artifact_limit')
                    result[name.replace('/','_')]={'path':str(p),'sha256':sha(p),'value':json.loads(p.read_bytes())}
            if error is None:
                result['probe_checkpoint_readback']=probe_checkpoint_readback(cwd)
                result['original_inputs_reverified_after_cleanup']=verify_original_inputs_after_cleanup(cwd)
        except BaseException as failure:result.update(final_artifact_error_type=type(failure).__name__,source_pins_unchanged=False)
        verified=False
        if (error is None and result.get('cleanup_verified') is True and result.get('gpu_cleanup_verified') is True
                and result.get('source_pins_unchanged') is True and 'final_member_observation_error_type' not in result):
            try:
                candidate={**result,'state':'fresh_coco_fit_and_cleanup_verified','overall_verified':True,'fit_probe_verified':True,
                    'elapsed_wall_seconds':time.monotonic()-started}
                result['fit_verification']=validator().validate_actual_fit_report(candidate,expected_parent_sha256=result['parent_source_sha256'])
                verified=True
            except BaseException as failure:
                result['qualification_error_type']=type(failure).__name__
                result['qualification_error_code']=(str(failure) if type(failure) is ValueError
                    and __import__('re').fullmatch(r'dfine_windows_[a-z0-9_]{1,160}',str(failure)) else None)
        result.update(fit_probe_verified=verified,overall_verified=verified,state='fresh_coco_fit_and_cleanup_verified' if verified else 'fresh_coco_fit_not_qualified',
            elapsed_wall_seconds=time.monotonic()-started);write(path,result)
    if interruption is not None:raise interruption
    return {'path':str(path),'sha256':sha(path),'state':result['state'],'overall_verified':result['overall_verified'],
        'qualification_error_type':result.get('qualification_error_type'),'qualification_error_code':result.get('qualification_error_code')}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:result=execute()
    except BaseException as error:
        print(json.dumps({'state':'fit_not_started_or_interrupted','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and str(error).startswith('dfine_windows_') else None}));return 2
    print(json.dumps(result));return 0 if result['overall_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
