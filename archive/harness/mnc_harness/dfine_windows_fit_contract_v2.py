"""Read-only qualification of one reviewed fresh-COCO Windows fit.

No model imports, deserialization, process/GPU queries or execution. The caller
must independently pin the original raw report bytes and this validator source.
This qualifies a discarded fit probe, never training, inference or performance.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import re
import stat
import sys
from types import ModuleType
from uuid import UUID

PROJECT=Path(__file__).resolve().parents[1]
RUNTIME_MANIFEST_SHA='4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2'
PREPARATION_REPORT_SHA='31d63417630b77de5e70822498f0cb4c915187f5766c51e93a3a87ebc851478d'
PREPARATION_JOB_ID='00000000-0000-4000-8000-aa50ef6c287e'
WORKER_SHA='533b2a6b3f9cfbfd0be21cf68d7200310cf97e93cf09e70a5bbfe0ea11e72a6f'
FAILED_FIT_SHA='fa374ffc55f4a64e9f28c6b77e9957e9824e37b8f9090dea9ed195c3f554c232'
CPU_DIAGNOSTIC_SHA='62b3601a5713cca555974337010c3fb1bdd237c80c0d4be98bc39f7e1f4ac3fd'
CPU_DIAGNOSTIC_PARENT_SHA='d1338b7f55a93304f14efaae7e6671f229607c504101e86a93b3de9fe7ebb2a4'
CPU_DIAGNOSTIC_WORKER_SHA='c5fc70e531018c553b59bde0e24a800e46f717b3e8203d3d4d4cf8415bd44376'
RUNTIME_SHA='a920207e2aac10daa17906ed7f5761d9e3ba1b34a18be82fe2ea68a39f1a0c2d'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
A5_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
JOB_SHA='320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'
MEMBERS_SHA='7bcd7c991368d0e36b2b7621164f46fe9b9ffafb8c6f13ca9943d28336058fde'
PYTHON_SHA='b847bb9f4e48c19f585c8bf7d8b355f3f8c6d2125717ece9c9d7e16fb9f09de8'
LOCK_SHA='ba3cb22d81c517edb58d3db7c5f31af02c44b09a9a2bc5f0ec175bd86ad75795'
PREPARATION_PARENT_SHA='704f76bf4fd25811b1b0182053ef9d19752a46858e9c9e9b2ac0144556fec255'
PREPARATION_INSTALLER_SHA='7dcaa56605c3f6a6c9c1c5c28ca01da78463ab749ee301597e9852f3c1455a58'
SUPPORT_SHA='1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b'
TRAIN_SHA='5447c0f48f01ac66397cb06fb89107bfeb71ab364e56f2051e15522dac79990c'
SETTINGS_SHA='3d3cb8644798ebaa25d3a0905faaa26ca22cefecd6ad03b8b93fe9182d5399dc'
GPU='GPU-00000000-0000-4000-8000-755f55d0b2f8'
ALLOCATOR_BYTES=6*1024**3
GPU_RESERVE_BYTES=HOST_RESERVE_BYTES=4*1024**3
JOB_MEMORY_BYTES=8*1024**3
CHECKPOINT_LIMIT=2*1024**3


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def sha(value):return type(value) is str and re.fullmatch(r'[0-9a-f]{64}',value) is not None
def finite(value):return type(value) in (int,float) and math.isfinite(value)
def require(ok,code):
    if not ok:raise ValueError('dfine_windows_fit_'+code)
def uuid(value):
    try:return type(value) is str and str(UUID(value))==value
    except (ValueError,TypeError,AttributeError):return False


def _source_bytes(path,limit=1024**2):
    path=Path(path).absolute()
    for item in (path,*path.parents):require(not item.is_symlink() and not(item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400),'source_alias')
    before=path.stat();key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=limit,'source_regular_file')
    import os
    with path.open('rb') as stream:
        require(key(os.fstat(stream.fileno()))==key(before),'source_identity')
        raw=stream.read(limit+1);require(key(os.fstat(stream.fileno()))==key(before),'source_identity')
    require(key(path.stat())==key(before),'source_identity');return raw


def _dependencies():
    values=[]
    for filename,pin in (('dfine_training.py',GEOMETRY_SHA),('dfine_windows_runtime.py',RUNTIME_SHA)):
        path=Path(__file__).with_name(filename);raw=_source_bytes(path);require(digest(raw)==pin,'validator_dependency_source')
        module=ModuleType('_fixed_fit_contract_'+filename.removesuffix('.py'));module.__file__=str(path);sys.modules[module.__name__]=module
        exec(compile(raw,str(path),'exec'),module.__dict__);values.append(module)
    return tuple(values)


def source_pins():
    return {'mnc_harness/dfine_training.py':GEOMETRY_SHA,'mnc_harness/adapters/dfine_worker_v5.py':A5_SHA,
        'mnc_harness/process_runner.py':JOB_SHA,'mnc_harness/local_gpu_job.py':MEMBERS_SHA,
        'mnc_harness/dfine_windows_runtime.py':RUNTIME_SHA,'mnc_harness/adapters/dfine_windows_worker_v2.py':WORKER_SHA}


def runtime_inventory():
    """Pinned metadata only; actual installed payload hashing belongs to worker."""
    raw=_source_bytes(Path(__file__).resolve().parents[1]/'runtime/environments/dfine-cuda-cp312-v1/installed-runtime-manifest.json',32*1024**2)
    require(digest(raw)==RUNTIME_MANIFEST_SHA,'registered_runtime_metadata_changed')
    value=json.loads(raw);result={}
    for source,target,count in (('files','environment',20413),('base_python_files','base_python',780)):
        rows=value.get(source)
        require(type(rows) is list and len(rows)==count and digest(canonical(rows))==value.get(source+'_sha256'),'registered_runtime_metadata_inventory')
        result[target]={'file_count':len(rows),'bytes':sum(row['bytes'] for row in rows),'inventory_sha256':digest(canonical(rows))}
    return result


def _artifact(report,key,relative=None):
    value=report.get(key);require(type(value) is dict and set(value)=={'path','sha256','value'},'artifact_shape')
    if relative is not None:require(Path(value['path'])==Path(report['cwd'])/relative,'artifact_path')
    raw=canonical(value['value']);require(len(raw)<=4*1024**2 and sha(value['sha256']) and digest(raw)==value['sha256'],'artifact_actual_bytes')
    return value['value']


def _snapshot(value):
    require(type(value) is dict and value.get('gpu_uuid')==GPU and value.get('process_inventory_complete') is True
        and value.get('device_memory_complete') is True and value.get('per_process_memory_complete') is False
        and value.get('per_process_memory_bytes','missing') is None and value.get('process_type_known') is False
        and all(type(value.get(k)) is int for k in ('total_mib','free_mib')) and 0<=value['free_mib']<=value['total_mib']
        and type(value.get('process_ids')) is list and all(type(p) is int and p>0 for p in value['process_ids'])
        and value['process_ids']==sorted(set(value['process_ids'])) and finite(value.get('observed_monotonic')),'actual_gpu_snapshot')
    return value


def _native(value,report,gpu):
    controls=report.get('controls',{})
    require(type(value) is dict and value.get('platform')=='windows' and value.get('gpu_uuid','missing')==gpu
        and value.get('pid')==report.get('pid') and value.get('owner_sid')==report.get('owner_sid')
        and value.get('process_created_filetime')==report.get('process_created_filetime')
        and Path(value.get('cwd',''))==Path(report.get('cwd','')) and type(value.get('cpu_count')) is int and value['cpu_count']==4
        and type(value.get('cpu_affinity_mask')) is int and value['cpu_affinity_mask'].bit_count()==4
        and value['cpu_affinity_mask']==controls.get('cpu_affinity_mask') and type(value.get('job_memory_max_bytes')) is int and value['job_memory_max_bytes']==JOB_MEMORY_BYTES
        and value.get('priority_class')=='BELOW_NORMAL' and value.get('filesystem_network_os_sandbox_claimed') is False,'native_control_readback')


def validate_preparation_evidence(evidence):
    require(sha(RUNTIME_MANIFEST_SHA) and sha(PREPARATION_REPORT_SHA) and uuid(PREPARATION_JOB_ID),'runtime_not_registered')
    require(type(evidence) is dict and set(evidence)=={'path','sha256','value'} and evidence['sha256']==PREPARATION_REPORT_SHA
        and digest(canonical(evidence['value']))==PREPARATION_REPORT_SHA,'preparation_raw_pin')
    report=evidence['value'];leaf=report.get('preparation-result.json',{}).get('value',{})
    audit=report.get('wheel-audit.json',{});body=audit.get('value',{})
    require(report.get('job_id')==PREPARATION_JOB_ID and report.get('parent_source_sha256')==PREPARATION_PARENT_SHA
        and report.get('state')=='private_runtime_prepared_and_cpu_cleanup_verified' and report.get('overall_verified') is True
        and report.get('source_pins_unchanged') is True and report.get('cleanup_verified') is True
        and type(report.get('remaining_processes')) is int and report['remaining_processes']==0 and report.get('exit_code')==0
        and report.get('model_imported') is False and report.get('gpu_used') is False and report.get('gpu_queried') is False
        and report.get('source_environment_modified') is False and report.get('preparation-failure.json') is None,'actual_preparation_success')
    require(report.get('source_pins',{}).get('installer')==PREPARATION_INSTALLER_SHA and report['source_pins'].get('runtime_controls')==RUNTIME_SHA
        and report['source_pins'].get('native_job')==JOB_SHA and report['source_pins'].get('native_members')==MEMBERS_SHA
        and report['source_pins'].get('python')==PYTHON_SHA and report['source_pins'].get('dependency_lock')==LOCK_SHA,'preparation_source_profile')
    _native(leaf.get('native_controls_before'),report,None)
    require(leaf.get('native_controls_before')==leaf.get('native_controls_after') and leaf.get('state')=='private_runtime_prepared_not_model_probed'
        and leaf.get('manifest_sha256')==RUNTIME_MANIFEST_SHA and leaf.get('python_sha256')==PYTHON_SHA
        and leaf.get('package_count')==41 and type(leaf.get('file_count')) is int and leaf['file_count']>0,'preparation_runtime_readback')
    require(sha(audit.get('sha256')) and digest(canonical(body))==audit['sha256'] and body.get('state')=='all_wheels_verified'
        and body.get('conflicts')==[] and all(type(body.get(k)) is int and body[k]==41 for k in ('wheel_count','attempted_count','passed_count'))
        and type(body.get('conflict_count')) is int and body['conflict_count']==0
        and leaf.get('pre_environment_wheel_audit')=={'path':audit.get('path'),'sha256':audit['sha256'],'conflict_count':0},'preparation_all_41_raw_audit')
    base=leaf.get('base_python',{})
    require(base.get('sha256')==PYTHON_SHA and type(base.get('path')) is str and Path(base['path']).is_absolute(),'preparation_base_interpreter')
    return {'job_id':PREPARATION_JOB_ID,'raw_report_sha256':PREPARATION_REPORT_SHA,'runtime_manifest_sha256':RUNTIME_MANIFEST_SHA,
        'base_python_path':base['path']}


def validate_prior_evidence(evidence):
    require(type(evidence) is dict and set(evidence)=={'failed_fit','cpu_diagnostic'},'v2_prior_evidence')
    for name,pin in (('failed_fit',FAILED_FIT_SHA),('cpu_diagnostic',CPU_DIAGNOSTIC_SHA)):
        record=evidence[name]
        require(type(record) is dict and set(record)=={'path','sha256','value'} and record['sha256']==pin
            and digest(canonical(record['value']))==pin,'v2_actual_prior_raw_bytes')
    failed=evidence['failed_fit']['value'];cpu=evidence['cpu_diagnostic']['value']
    require(failed.get('job_id')=='00000000-0000-4000-8000-fca0b83e2bb4' and failed.get('overall_verified') is False
        and failed.get('parent_source_sha256')=='78aa248083f1ad228b29c61fedb741dfb747c3fcb477afd9823e53e321ca181e'
        and failed.get('cleanup_verified') is True and failed.get('gpu_cleanup_verified') is True and failed.get('remaining_processes')==0
        and failed.get('failure.json',{}).get('value',{}).get('phase')=='probe_checkpoint_roundtrip','v2_preserved_failed_fit')
    leaf=cpu.get('diagnostic-result.json',{});value=leaf.get('value',{});tree=value.get('runtime_prepost',{})
    require(cpu.get('job_id')=='00000000-0000-4000-8000-c5f4f9819f05' and cpu.get('parent_source_sha256')==CPU_DIAGNOSTIC_PARENT_SHA
        and cpu.get('state')=='cpu_diagnostic_and_cleanup_verified_not_fit_qualified' and cpu.get('overall_verified') is True
        and cpu.get('cleanup_verified') is True and cpu.get('remaining_processes')==0 and cpu.get('exit_code')==0
        and cpu.get('source_pins_unchanged') is True and cpu.get('profile',{}).get('worker_sha256')==CPU_DIAGNOSTIC_WORKER_SHA
        and digest(canonical(value))==leaf.get('sha256') and value.get('original_fit_report_sha256')==FAILED_FIT_SHA
        and value.get('payload_before')==value.get('payload_after') and value.get('payload_before',{}).get('sha256')=='e86ed895fa935a65d95ba68ae918923d9995148cc652f3fce47439d589228b1d'
        and tree.get('before')==tree.get('after') and tree.get('before',{}).get('manifest_sha256')==RUNTIME_MANIFEST_SHA
        and tree.get('before',{}).get('actual_all_file_sha256_verified') is True
        and value.get('native_controls_before')==value.get('native_controls_after')
        and value.get('native_controls_before',{}).get('job_memory_max_bytes')==JOB_MEMORY_BYTES
        and value.get('cuda_initialized_before') is False and value.get('cuda_initialized_after') is False
        and all(value.get(key) is False for key in ('gpu_used','gpu_queried','model_constructed','optimizer_constructed','rng_restored','fit_qualified','training_qualified','performance_qualified','original_payload_or_sidecar_modified')),'v2_actual_cpu_diagnostic')
    attempts=value.get('load_attempts');require(type(attempts) is list and len(attempts)==2
        and [row.get('method') for row in attempts]==['path','owned_file_handle']
        and all(row.get('outcome')=='loaded' and row.get('stage')=='completed' and row.get('weights_only') is True
            and row.get('map_location')=='cpu' and row.get('pickle_allowlist_extended') is False for row in attempts),'v2_both_cpu_routes_loaded')
    require(all(finite(row.get('elapsed_wall_seconds')) and row['elapsed_wall_seconds']>0 for row in (failed,cpu)),'v2_preserved_actual_cost')
    return {'failed_fit_sha256':FAILED_FIT_SHA,'failed_fit_elapsed_seconds':failed['elapsed_wall_seconds'],
        'cpu_diagnostic_sha256':CPU_DIAGNOSTIC_SHA,'cpu_diagnostic_elapsed_seconds':cpu['elapsed_wall_seconds'],
        'original_fit_qualified':False,'cause_proven':False}


def validate_lifecycle(value,report):
    require(type(value) is dict and value.get('purpose')=='windows_probe_checkpoint_cache_lifecycle_v2'
        and value.get('original_restore_source_sha256')==A5_SHA and value.get('cache_cause_proven') is False
        and value.get('empty_cache_called') is True and value.get('original_restore_called') is True
        and value.get('original_restore_completed') is True and value.get('limits_changed') is False
        and value.get('checkpoint_load_policy_changed') is False and value.get('model_optimizer_rng_math_changed') is False
        and 'restore_error' not in value,'v2_original_restore_lifecycle')
    snapshots=value.get('snapshots');require(type(snapshots) is list and len(snapshots)==3
        and [row.get('stage') for row in snapshots]==['before_cache_release','after_cache_release','after_original_restore'],'v2_lifecycle_stages')
    fields=('process_private_commit_bytes','process_peak_commit_bytes','process_working_set_bytes','job_peak_process_commit_bytes',
        'job_peak_total_commit_bytes','job_memory_limit_bytes','cuda_allocated_bytes','cuda_reserved_bytes')
    for row in snapshots:
        memory=row.get('memory',{});require(all(type(memory.get(key)) is int and memory[key]>=0 for key in fields)
            and memory.get('pid')==report.get('pid') and memory.get('owner_sid')==report.get('owner_sid')
            and memory.get('process_created_filetime')==report.get('process_created_filetime')
            and memory['job_memory_limit_bytes']==JOB_MEMORY_BYTES and memory['process_private_commit_bytes']<=JOB_MEMORY_BYTES
            and memory['job_peak_process_commit_bytes']<=memory['job_peak_total_commit_bytes']<=JOB_MEMORY_BYTES
            and memory['cuda_allocated_bytes']<=memory['cuda_reserved_bytes']<=ALLOCATOR_BYTES,'v2_actual_owned_memory_readback')


def validate_actual_fit_report(report, *, expected_parent_sha256):
    require(sha(expected_parent_sha256) and sha(WORKER_SHA),'source_profile_not_registered')
    require(type(report) is dict and uuid(report.get('job_id')) and report.get('parent_source_sha256')==expected_parent_sha256,'actual_parent_source')
    require(report.get('state')=='fresh_coco_fit_and_cleanup_verified' and report.get('overall_verified') is True
        and report.get('fit_probe_verified') is True and report.get('training_qualified') is False and report.get('performance_qualified') is False
        and report.get('confidence','missing') is None and report.get('execution_attempted') is True and type(report.get('exit_code')) is int and report['exit_code']==0
        and report.get('source_pins_unchanged') is True and report.get('cleanup_verified') is True and report.get('gpu_cleanup_verified') is True
        and type(report.get('remaining_processes')) is int and report['remaining_processes']==0
        and not any(key.endswith('_error_type') for key in report) and report.get('error_code') is None
        and report.get('failure.json') is None,'actual_fit_completion_and_cleanup')
    require(Path(report.get('cwd',''))==PROJECT/'runtime/dfine-local-fit-v2'/report['job_id'],'fixed_job_directory')
    preparation=validate_preparation_evidence(report.get('preparation_evidence'));prior=validate_prior_evidence(report.get('prior_lifecycle_evidence'));geometry,runtime=_dependencies()
    profile=report.get('profile',{})
    require(type(profile) is dict and report.get('profile_sha256')==digest(canonical(profile))
        and profile.get('purpose')=='dfine_x_windows_fresh_coco_fp32_fit_cache_lifecycle_v2' and profile.get('source_pins')==source_pins()
        and profile.get('runtime_manifest_sha256')==RUNTIME_MANIFEST_SHA and profile.get('preparation_report_sha256')==PREPARATION_REPORT_SHA
        and profile.get('fit_contract_sha256')==digest(_source_bytes(__file__)) and profile.get('python_sha256')==PYTHON_SHA
        and profile.get('failed_fit_report_sha256')==FAILED_FIT_SHA and profile.get('cpu_diagnostic_report_sha256')==CPU_DIAGNOSTIC_SHA
        and profile.get('checkpoint_lifecycle_policy')=='unused_allocator_cache_release_then_original_restore_v2'
        and profile.get('lock_sha256')==LOCK_SHA and profile.get('train_manifest_sha256')==TRAIN_SHA and profile.get('settings_sha256')==SETTINGS_SHA
        and profile.get('gpu_uuid')==GPU and profile.get('allocator_max_bytes')==ALLOCATOR_BYTES
        and profile.get('gpu_reserve_min_bytes')==GPU_RESERVE_BYTES and profile.get('host_reserve_min_bytes')==HOST_RESERVE_BYTES
        and profile.get('job_memory_max_bytes')==JOB_MEMORY_BYTES and profile.get('cpu_count')==4 and profile.get('timeout_seconds')==300
        and profile.get('precision')=='full_fp32_model_loss_backward_v1' and profile.get('model_ast_source_sha256')==A5_SHA
        and profile.get('fit_scope')=='two_TRAIN_images_forward_backward_one_optimizer_step_save_reload'
        and profile.get('lab_sources_or_limits_changed') is False
        and all(type(profile.get(k)) is int for k in ('cpu_count','timeout_seconds','allocator_max_bytes','gpu_reserve_min_bytes','host_reserve_min_bytes','job_memory_max_bytes'))
        and profile.get('resume_registered') is False and profile.get('evaluation_registered') is False
        and profile.get('filesystem_network_os_sandbox_claimed') is False and profile.get('backend_bitwise_identity_claimed') is False,'exact_fit_profile')
    require(type(report.get('pid')) is int and report['pid']>0 and type(report.get('process_created_filetime')) is int and report['process_created_filetime']>0
        and type(report.get('owner_sid')) is str and report['owner_sid'].startswith('S-1-') and report.get('process_group')=='private_windows_job'
        and report.get('job_assigned_before_resume') is True and report.get('breakaway_allowed') is False,'private_job_identity')
    members=report.get('observed_owned_members');require(type(members) is list and 0<len(members)<=4096,'all_native_members')
    keys=set()
    for member in members:
        require(type(member) is dict and set(member)=={'pid','process_created_filetime','owner_sid'}
            and type(member['pid']) is int and member['pid']>0 and type(member['process_created_filetime']) is int and member['process_created_filetime']>0
            and member['owner_sid']==report['owner_sid'],'native_member_identity')
        key=(member['pid'],member['process_created_filetime']);require(key not in keys,'duplicate_native_member');keys.add(key)
    require((report['pid'],report['process_created_filetime']) in keys,'original_leader_identity')
    baseline=report.get('baseline_snapshots',{});first=_snapshot(baseline.get('first'));second=_snapshot(baseline.get('second'));last=_snapshot(report.get('post_gpu_snapshot'))
    require(first['process_ids']==second['process_ids'] and first['total_mib']==second['total_mib']
        and min(first['free_mib'],second['free_mib'])*1024**2>=ALLOCATOR_BYTES+GPU_RESERVE_BYTES
        and first['observed_monotonic']<=second['observed_monotonic']<=last['observed_monotonic']
        and not({pid for pid,_ in keys}&set(last['process_ids'])),'actual_gpu_admission_or_all_member_absence')
    monitor=report.get('resource_monitor',{})
    require(type(monitor.get('checks')) is int and monitor['checks']>0 and finite(monitor.get('max_gap_seconds')) and 0<=monitor['max_gap_seconds']<=5
        and type(monitor.get('minimum_gpu_free_bytes')) is int and monitor['minimum_gpu_free_bytes']>=GPU_RESERVE_BYTES
        and type(monitor.get('minimum_host_available_bytes')) is int and monitor['minimum_host_available_bytes']>=HOST_RESERVE_BYTES
        and type(monitor.get('minimum_disk_free_bytes')) is int and monitor['minimum_disk_free_bytes']>=16*1024**3,'live_resource_monitor')
    leaf=_artifact(report,'result.json','result.json');fit=_artifact(report,'fit-probe_fit-probe-receipt.json','fit-probe/fit-probe-receipt.json')
    numeric=_artifact(report,'fit-probe_numeric-diagnostics.json','fit-probe/numeric-diagnostics.json')
    side=_artifact(report,'fit-probe_probe-roundtrip.receipt.json','fit-probe/probe-roundtrip.receipt.json')
    manifest=_artifact(report,'manifest.json','manifest.json');binding=report.get('expected_binding')
    lifecycle=_artifact(report,'checkpoint-lifecycle.json','checkpoint-lifecycle.json');validate_lifecycle(lifecycle,report)
    runtime.validate_fit_records(fit,numeric,binding=binding,geometry=geometry)
    assets=PROJECT/'runtime/dfine-windows-assets-v1'
    require(report.get('invocation')=={'executable':preparation['base_python_path'],'executable_sha256':PYTHON_SHA,
        'arguments':['-I','-S','-B',str(assets/'code/mnc_harness/adapters/dfine_windows_worker_v2.py'),'--manifest',str(Path(report['cwd'])/'manifest.json')]},'direct_base_no_site_invocation')
    expected_binding={'source_commit':geometry.SOURCE_COMMIT,'source_tree_fingerprint':'9b651457227d65c7432a55d3cb9adeff23d52746646fd0595d72a373a4af2dfd',
        'coco_initial_sha256':geometry.COCO_WEIGHTS_SHA256,'train_member_fingerprint':geometry.ORIGINAL_TRAIN_MEMBER_SHA256,
        'source_manifest_sha256':geometry.ORIGINAL_TRAIN_SOURCE_MANIFEST_SHA256,'contract_sha256':geometry.TRAIN_CONTRACT_SHA256,
        'settings_sha256':SETTINGS_SHA,'runtime_pins_fingerprint':geometry.digest([
            {'path':str(assets/'code/mnc_harness/adapters/dfine_worker.py'),'sha256':A5_SHA},
            {'path':str(assets/'code/mnc_harness/dfine_training.py'),'sha256':GEOMETRY_SHA}])}
    require(binding==expected_binding and manifest.get('binding')==binding and leaf.get('binding')==binding,'actual_fresh_coco_binding')
    expected_sources={'code/'+path.replace('dfine_worker_v5.py','dfine_worker.py'):pin for path,pin in source_pins().items() if not path.endswith('local_gpu_job.py')}
    expected_sources.update({path:digest(b'') for path in ('code/mnc_harness/__init__.py','code/mnc_harness/adapters/__init__.py')})
    require(Path(manifest.get('source_root',''))==assets and Path(manifest.get('environment',''))==PROJECT/'runtime/environments/dfine-cuda-cp312-v1'
        and Path(manifest.get('runtime_manifest',''))==PROJECT/'runtime/environments/dfine-cuda-cp312-v1/installed-runtime-manifest.json'
        and manifest.get('source_pins')==expected_sources
        and manifest.get('runtime_manifest_sha256')==RUNTIME_MANIFEST_SHA and report.get('manifest_sha256')==report['manifest.json']['sha256']
        and manifest.get('python_sha256')==PYTHON_SHA and leaf.get('source_pins')==manifest.get('source_pins'),'actual_worker_inputs')
    _native(leaf.get('native_controls_before'),report,GPU)
    require(leaf.get('native_controls_before')==leaf.get('native_controls_after') and fit.get('environment')==leaf['native_controls_before'],'worker_native_prepost')
    runtime_pair=leaf.get('runtime_prepost',{});tree=runtime_pair.get('before',{})
    require(tree==runtime_pair.get('after') and tree.get('manifest_sha256')==RUNTIME_MANIFEST_SHA
        and tree.get('actual_all_file_sha256_verified') is True and tree.get('pth_executed') is False,'whole_runtime_prepost')
    for name,expected in runtime_inventory().items():
        require(tree.get(name)==expected,'runtime_full_inventory')
    allocator=leaf.get('allocator',{})
    require(allocator.get('allocator_max_bytes')==ALLOCATOR_BYTES and allocator.get('physical_reserve_bytes')==GPU_RESERVE_BYTES
        and allocator.get('gpu_uuid')==GPU and allocator.get('cap_excludes_non_allocator_cuda_context_memory') is True
        and finite(allocator.get('fraction')) and 0<allocator['fraction']<=1,'allocator_and_context_boundary')
    require(all(type(fit.get(k)) is int for k in ('peak_allocated_bytes','peak_reserved_bytes'))
        and 0<fit['peak_allocated_bytes']<=fit['peak_reserved_bytes']<=ALLOCATOR_BYTES,'actual_allocator_peaks')
    checkpoint=report.get('probe_checkpoint_readback',{});identity=checkpoint.get('identity',{})
    require(Path(checkpoint.get('path',''))==Path(report['cwd'])/'fit-probe/probe-roundtrip.pth' and sha(checkpoint.get('sha256'))
        and type(checkpoint.get('bytes')) is int and 0<checkpoint['bytes']<=CHECKPOINT_LIMIT and checkpoint.get('deserialized_by_parent') is False
        and identity.get('regular_file') is True and identity.get('nlink')==1 and identity.get('bytes')==checkpoint['bytes']
        and all(type(identity.get(k)) is int for k in ('device','inode','mtime_ns')),'actual_probe_payload_readback')
    require(leaf.get('state')=='fresh_coco_fit_completed_runtime_reverified' and leaf.get('resume_attempted') is False
        and leaf.get('model_imported') is True and leaf.get('gpu_used') is True
        and leaf.get('fit_sha256')==report['fit-probe_fit-probe-receipt.json']['sha256']
        and leaf.get('numeric_sha256')==report['fit-probe_numeric-diagnostics.json']['sha256']
        and leaf.get('checkpoint_sha256')==fit.get('checkpoint_sha256')==side.get('sha256')==checkpoint['sha256']
        and leaf.get('checkpoint_bytes')==checkpoint['bytes']
        and leaf.get('checkpoint_lifecycle_sha256')==report['checkpoint-lifecycle.json']['sha256']
        and leaf.get('checkpoint_receipt_sha256')==report['fit-probe_probe-roundtrip.receipt.json']['sha256'],'actual_probe_artifact_chain')
    require(side.get('purpose')=='fit_probe_discarded' and side.get('path')=='probe-roundtrip.pth' and side.get('binding')==binding
        and side.get('settings_sha256')==SETTINGS_SHA and side.get('cursor')=={'epoch':0,'index':0}
        and type(side.get('updates')) is int and side['updates']==1 and type(side.get('committed_exposures')) is int and side['committed_exposures']==2
        and side.get('gradients_pending') is False,'discarded_probe_saved_reloaded')
    for key in ('precision_policy','runtime_precision_override','settings_amp_declaration','settings_amp_controls_runtime',
            'scaler_enabled','autocast_enabled','tf32_allowed','effective_grad_scaler_scale'):
        require(type(side.get(key)) is type(fit.get(key)) and side[key]==fit[key],'probe_sidecar_precision')
    proof=report.get('original_inputs_reverified_after_cleanup',{})
    require(proof.get('source_tree_fingerprint')==binding['source_tree_fingerprint'] and proof.get('weights_sha256')==binding['coco_initial_sha256']
        and proof.get('train_member_fingerprint')==binding['train_member_fingerprint'] and type(proof.get('image_count')) is int and proof['image_count']==542
        and proof.get('all_image_byte_sha256_verified') is True,'original_inputs_readonly_recheck')
    require(finite(report.get('elapsed_wall_seconds')) and report['elapsed_wall_seconds']>0,'actual_elapsed')
    return {'state':'fresh_coco_fit_and_cleanup_verified','job_id':report['job_id'],'parent_source_sha256':expected_parent_sha256,
        'runtime_manifest_sha256':RUNTIME_MANIFEST_SHA,'preparation':preparation,'binding':binding,
        'prior_lifecycle_evidence':prior,'checkpoint_lifecycle_sha256':report['checkpoint-lifecycle.json']['sha256'],
        'probe_checkpoint_sha256':checkpoint['sha256'],'fit_probe_verified':True,'successful_optimizer_steps':1,'fit_probe_exposures':2,
        'training_qualified':False,'performance_qualified':False,'probe_checkpoint_reuse_allowed':False,
        'cleanup_verified':True,'gpu_cleanup_verified':True,'confidence':None}
