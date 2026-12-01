"""Fixed same-run Windows TRAIN admission and completed resume capability.

No ML imports. A real fresh Windows fit, protected transfer and CPU state
migration are all mandatory. A capability is one actual resumed update followed
by a new committed checkpoint; it is neither a fresh trial nor performance.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from types import ModuleType
from uuid import UUID

PROJECT=Path(__file__).resolve().parents[1]
RUN='00000000-0000-4000-8000-9b15371571e9'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
A5_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
MIGRATION={'contract':('mnc_harness/dfine_windows_checkpoint_migration_v3.py','d85738aea144267902f0958be5bc5d895586c4b017ecd72fd24905c66d6800fd'),
    'worker':('tools/migrate-dfine-windows-checkpoint-v3.py','9ba19655adc461d640c222704ad9215e6f26d5c67bd1695d0f79a3a32e6ae249'),
    'parent':('tools/run-dfine-windows-checkpoint-migration-v3.py','fe19b8eb6abd2528ac63417be80eb8cd158846fe3659f99b94d273ee19fb0a6f')}
ACTIVATION='tools/run-dfine-windows-checkpoint-migration-activated-v3.py'
RUNTIME_SHA='4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2'
RUNTIME_SOURCE_SHA='a920207e2aac10daa17906ed7f5761d9e3ba1b34a18be82fe2ea68a39f1a0c2d'
GPU='GPU-00000000-0000-4000-8000-755f55d0b2f8'
PROTOCOL='immutable_generation_commit_pointer_v1'
SOURCES={'contract':'mnc_harness/dfine_windows_training_contract.py','io':'mnc_harness/dfine_windows_training_io.py',
    'worker':'mnc_harness/adapters/dfine_windows_training_worker.py','parent':'tools/run-dfine-windows-training.py'}
INITIAL={'cursor':{'epoch':7,'index':144},'updates':450,'committed_exposures':7130}
CAPABILITY={'cursor':{'epoch':7,'index':160},'updates':451,'committed_exposures':7146}
LIMITS={'gpu_uuid':GPU,'allocator_max_bytes':6*1024**3,'gpu_reserve_min_bytes':4*1024**3,
    'job_memory_max_bytes':8*1024**3,'host_reserve_min_bytes':4*1024**3,'disk_reserve_min_bytes':16*1024**3,
    'cpu_count':4,'priority_class':'BELOW_NORMAL','max_gpu_chunk_seconds':1800,'cpu_audit_timeout_seconds':900,
    'shutdown_reserve_seconds':180,'monitor_max_gap_seconds':5,'io_bytes_per_second':64*1024**2}


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(v):return digest(canonical(v))
def sha(v):return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def require(ok,code):
    if ok is not True:raise ValueError('dfine_windows_train_'+code)


def load(path,pin,name):
    # Reuse only the frozen bounded metadata reader; no model imports.
    p=PROJECT/MIGRATION['contract'][0];raw=p.read_bytes()
    require(digest(raw)==MIGRATION['contract'][1],'migration_contract_changed')
    reader=ModuleType('_windows_train_metadata_reader');reader.__file__=str(p);sys.modules[reader.__name__]=reader
    exec(compile(raw,str(p),'exec'),reader.__dict__)
    raw=reader.bounded_raw(path,pin,512*1024);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m


def registration(v):
    require(type(v) is dict and set(v)=={'schema_version','purpose','review_ref','sources','migration_activation','migration_registration','migration_report','limits'}
        and type(v.get('schema_version')) is int and v['schema_version']==1 and v['purpose']=='reviewed_windows_same_run_train_v1'
        and type(v.get('review_ref')) is str and v['review_ref'].startswith('repository:') and v['limits']==LIMITS
        and all(type(v['limits'][k]) is type(x) for k,x in LIMITS.items()),'trusted_registration_required')
    require(type(v['sources']) is dict and set(v['sources'])==set(SOURCES),'source_closure_required')
    for k,p in SOURCES.items():
        pin=v['sources'][k];require(type(pin) is dict and set(pin)=={'path','sha256'} and pin['path']==p and sha(pin['sha256']),'actual_sources_unregistered')
    pin=v['migration_activation']
    require(type(pin) is dict and set(pin)=={'path','sha256'} and pin['path']==ACTIVATION and sha(pin['sha256']),
        'reviewed_migration_activation_required')
    for k in ('migration_registration','migration_report'):
        pin=v[k];require(type(pin) is dict and set(pin)=={'path','sha256'} and type(pin.get('path')) is str and sha(pin.get('sha256')),'actual_migration_unregistered')
        path=Path(pin['path']);require(not path.is_absolute() and '..' not in path.parts and '\\' not in pin['path']
            and ':' not in pin['path'] and path.parts[0] in ('configs','qa-output'),'fixed_evidence_path_required')
    return v


def activated_migration(v):
    """The exact reviewed activation is an authority, not a patched old parent."""
    pin=v['migration_activation'];activation=load(PROJECT/pin['path'],pin['sha256'],'_windows_train_registered_migration_activation')
    require(v['migration_registration']['path']=='configs/dfine-windows-checkpoint-migration-v3.json'
        and activation.REGISTRATION==PROJECT/v['migration_registration']['path']
        and activation.REGISTRATION_SHA==v['migration_registration']['sha256']
        and activation.CONTRACT_SHA==MIGRATION['contract'][1] and activation.CORE_PARENT_SHA==MIGRATION['parent'][1],
        'actual_fixed_migration_activation_required')
    context=activation.prepare();migration=activation.core_parent()
    raw=migration.c.bounded_raw(PROJECT/v['migration_report']['path'],v['migration_report']['sha256'])
    report=migration.c.parse(raw);proof=activation.validate_success(report,context=context)
    return activation,migration,context,raw,report,proof


def prerequisites(v):
    """Only metadata/receipt replays, never reserves or starts migration/TRAIN."""
    registration(v)
    for pin in v['sources'].values():
        require(digest((PROJECT/pin['path']).read_bytes())==pin['sha256'],'registered_source_changed')
    activation,migration,context,raw,report,proof=activated_migration(v)
    cp=proof['durable_checkpoint'];require({k:cp[k] for k in INITIAL}==INITIAL and proof['training_run_id']==RUN
        and proof['training_resume_authorized'] is False and proof['rng_restored'] is False,'actual_migrated_450_required')
    fit_raw=context['fit_raw'];fit_report=migration.c.parse(fit_raw);fit=context['modules']['fit_contract'].validate_actual_fit_report(
        fit_report,expected_parent_sha256=context['registration']['sources']['fit_parent']['sha256'])
    require(fit['fit_probe_verified'] is True and fit['runtime_manifest_sha256']==RUNTIME_SHA and fit['binding']==cp['binding']
        and fit['probe_checkpoint_reuse_allowed'] is False,'actual_windows_fresh_fit_required')
    return {'migration':migration,'migration_activation':activation,'migration_context':context,'migration_report':report,'migration_raw':raw,'migration_proof':proof,
        'fit_report':fit_report,'fit_proof':fit,'initial_resume':cp,'binding':cp['binding'],
        'original_history':context['history'],'source_registration':v,'fit_raw':fit_raw}


def native(report,*,gpu):
    require(type(report.get('pid')) is int and report['pid']>0 and type(report.get('process_created_filetime')) is int
        and report['process_created_filetime']>0 and type(report.get('owner_sid')) is str and report['owner_sid'].startswith('S-1-')
        and report.get('process_group')=='private_windows_job' and report.get('job_assigned_before_resume') is True
        and report.get('breakaway_allowed') is False and report.get('job_memory_max_bytes')==8*1024**3
        and report.get('controls',{}).get('cpu_count')==4 and report['controls'].get('priority_class')=='BELOW_NORMAL',
        'native_owned_job_required')
    rows=report.get('observed_owned_members');require(type(rows) is list and 1<=len(rows)<=4096,'all_native_members_required')
    keys=set()
    for m in rows:
        require(type(m) is dict and set(m)=={'pid','process_created_filetime','owner_sid'} and type(m['pid']) is int and m['pid']>0
            and type(m['process_created_filetime']) is int and m['process_created_filetime']>0 and m['owner_sid']==report['owner_sid'],
            'native_member_unknown')
        k=m['pid'],m['process_created_filetime'];require(k not in keys,'duplicate_member');keys.add(k)
    require((report['pid'],report['process_created_filetime']) in keys and report.get('cleanup_verified') is True
        and type(report.get('remaining_processes')) is int and report['remaining_processes']==0,'actual_private_job_cleanup_required')
    if gpu:
        require(report.get('gpu_cleanup_verified') is True and report.get('post_gpu_all_owned_members_absent') is True,'actual_gpu_cleanup_required')
    require(finite(report.get('elapsed_wall_seconds')) and report['elapsed_wall_seconds']>0,'actual_cost_required')


def snapshot(value):
    require(type(value) is dict and value.get('gpu_uuid')==GPU and value.get('process_inventory_complete') is True
        and value.get('device_memory_complete') is True and value.get('per_process_memory_complete') is False
        and value.get('per_process_memory_bytes','missing') is None and value.get('process_type_known') is False
        and all(type(value.get(k)) is int for k in ('total_mib','free_mib')) and 0<=value['free_mib']<=value['total_mib']
        and type(value.get('process_ids')) is list and all(type(v) is int and v>0 for v in value['process_ids'])
        and value['process_ids']==sorted(set(value['process_ids'])) and finite(value.get('observed_monotonic')),
        'complete_typed_gpu_inventory_required')
    return value


def checkpoint_memory_lifecycle(value,*,gpu,initial_resume,durable):
    """Own measured cache boundaries; neither estimates nor a raised RAM cap."""
    require(type(value) is list and 3<=len(value)<=200 and value[0].get('operation')=='restore',
        'checkpoint_memory_lifecycle_required')
    saved=[]
    fields=('process_private_commit_bytes','process_peak_commit_bytes','process_working_set_bytes',
        'job_peak_process_commit_bytes','job_peak_total_commit_bytes','job_memory_limit_bytes',
        'cuda_allocated_bytes','cuda_reserved_bytes')
    for index,entry in enumerate(value):
        operation=entry.get('operation')
        require(type(entry) is dict and operation==('restore' if index==0 else 'save')
            and entry.get('original_called') is True and entry.get('original_completed') is True,
            'original_checkpoint_io_completion_required')
        rows=entry.get('snapshots')
        require(type(rows) is list and len(rows)==3 and [row.get('stage') for row in rows]==[
            'before_cache_release','after_cache_release','after_original_'+operation],
            'checkpoint_memory_stages_required')
        for row in rows:
            memory=row.get('memory') or {}
            require(all(type(memory.get(key)) is int and memory[key]>=0 for key in fields)
                and memory['job_memory_limit_bytes']==LIMITS['job_memory_max_bytes']
                and memory['process_private_commit_bytes']<=LIMITS['job_memory_max_bytes']
                and memory['job_peak_total_commit_bytes']<=LIMITS['job_memory_max_bytes']
                and memory['cuda_allocated_bytes']<=memory['cuda_reserved_bytes']<=LIMITS['allocator_max_bytes']
                and all(type(memory.get(key)) is type(gpu[key]) and memory[key]==gpu[key]
                    for key in ('pid','owner_sid','process_created_filetime')),
                'actual_owned_checkpoint_memory_required')
        if operation=='save':
            require(type(entry.get('updates')) is int and type(entry.get('cursor')) is dict,
                'checkpoint_memory_cursor_required')
            saved.append(entry)
    require(saved[0]['updates']==initial_resume['updates'] and saved[0]['cursor']==initial_resume['cursor']
        and saved[-1]['updates']==durable['updates'] and saved[-1]['cursor']==durable['cursor']
        and all(a['updates']<b['updates'] for a,b in zip(saved,saved[1:])),
        'checkpoint_memory_progress_required')


def classify(report,*,registration_value,initial_resume,io):
    registration(registration_value);native(report['gpu_stage'],gpu=True);native(report['audit_stage'],gpu=False)
    require(report.get('source_pins_unchanged') is True and report.get('original_ledger_unchanged') is True
        and report.get('source_registration_sha256')==fingerprint(registration_value)
        and report.get('training_run_id')==RUN and report.get('confidence','missing') is None,'same_run_profile_required')
    gpu=report['gpu_stage'];audit=report['audit_stage'];leaf=gpu.get('result.json',{}).get('value',{});after=audit.get('result.json',{}).get('value',{})
    for stage,role,used in ((gpu,'train_gpu',True),(audit,'post_exit_cpu_audit',False)):
        require(stage.get('source_registration_sha256')==fingerprint(registration_value) and stage.get('role')==role
            and stage.get('gpu_used') is used and stage.get('gpu_queried') is used
            and not any(k.endswith('_error_type') for k in stage) and stage.get('error_type') is None,
            'actual_stage_source_and_no_control_error_required')
        artifact=stage.get('result.json') or {};body=artifact.get('value')
        require(type(body) is dict and digest(canonical(body))==artifact.get('sha256')
            and Path(artifact.get('path',''))==PROJECT/'runtime/dfine-windows-training-v1'/stage['job_id']/'result.json',
            'actual_worker_result_raw_pin_required')
        before=body.get('native_before') or {};after_native=body.get('native_after') or {}
        require(before==after_native and before.get('pid')==stage['pid'] and before.get('owner_sid')==stage['owner_sid']
            and before.get('process_created_filetime')==stage['process_created_filetime'] and before.get('job_memory_max_bytes')==8*1024**3
            and before.get('cpu_affinity_mask')==stage['controls'].get('cpu_affinity_mask') and before.get('cpu_count')==4
            and before.get('priority_class')=='BELOW_NORMAL' and before.get('gpu_uuid','missing')==(GPU if used else None),
            'worker_native_prepost_required')
        monitor=stage.get('resource_monitor') or {}
        require(type(monitor.get('checks')) is int and monitor['checks']>0 and finite(monitor.get('max_gap_seconds'))
            and 0<=monitor['max_gap_seconds']<=5,'continuous_parent_monitor_required')
    require(leaf.get('state')=='windows_a5_training_exited' and leaf.get('original_a5_sha256')==A5_SHA
        and leaf.get('train_code_unchanged') is True and leaf.get('model_math_unchanged') is True and leaf.get('resume_from_coco') is False
        and gpu.get('failure.json') is None and leaf.get('binding')==initial_resume['binding'],'actual_resumed_a5_required')
    rng=leaf.get('restore_evidence',{})
    require(all(rng.get(k) is True for k in ('python_rng_equal','torch_rng_equal','cuda_rng_equal','original_restore_called'))
        and rng.get('rng_reset_after_restore') is False and rng.get('backend_training_bitwise_identity_claimed') is False
        and all(rng.get(k)==initial_resume[k] for k in INITIAL),'actual_restored_rng_required')
    require(after.get('state')=='post_gpu_exit_runtime_inputs_checkpoint_verified' and after.get('gpu_used') is False
        and after.get('gpu_queried') is False and after.get('runtime')==leaf.get('runtime_before')
        and after.get('inputs')==leaf.get('inputs_before') and after.get('gpu_stage_job_id')==gpu['job_id']
        and audit.get('failure.json') is None and type(audit.get('exit_code')) is int and audit['exit_code']==0,
        'post_exit_cpu_runtime_and_inputs_required')
    runtime=after.get('runtime') or {}
    require(runtime.get('manifest_sha256')==RUNTIME_SHA and runtime.get('actual_all_file_sha256_verified') is True
        and runtime.get('pth_executed') is False,'actual_full_runtime_inventory_required')
    for name in ('environment','base_python'):
        entry=runtime.get(name) or {};require(type(entry.get('file_count')) is int and entry['file_count']>0
            and type(entry.get('bytes')) is int and entry['bytes']>0 and sha(entry.get('inventory_sha256')),'actual_runtime_tree_required')
    inputs=after.get('inputs') or {};binding=initial_resume['binding']
    require(inputs.get('source_tree_fingerprint')==binding.get('source_tree_fingerprint')
        and inputs.get('weights_sha256')==binding.get('coco_initial_sha256')
        and inputs.get('train_member_fingerprint')==binding.get('train_member_fingerprint')
        and inputs.get('settings_sha256')==binding.get('settings_sha256') and type(inputs.get('image_count')) is int
        and inputs['image_count']==542,'original_full_train_input_proof_required')
    baseline=gpu.get('baseline_snapshots') or {};first=snapshot(baseline.get('first'));second=snapshot(baseline.get('second'));post=snapshot(gpu.get('post_gpu_snapshot'))
    require(first.get('gpu_uuid')==GPU and second.get('gpu_uuid')==GPU and post.get('gpu_uuid')==GPU
        and first.get('process_ids')==second.get('process_ids') and first.get('total_mib')==second.get('total_mib')
        and type(first.get('free_mib')) is int and type(second.get('free_mib')) is int
        and min(first['free_mib'],second['free_mib'])*1024**2>=10*1024**3
        and all(row['pid'] not in post.get('process_ids',[]) for row in gpu['observed_owned_members']),
        'actual_six_plus_four_gpu_headroom_and_cleanup_required')
    durable=after['durable_checkpoint'];io.counts(durable)
    require(durable['binding']==initial_resume['binding'] and durable['updates']>initial_resume['updates']
        and after.get('publication_source_sha256')==registration_value['sources']['io']['sha256']
        and after.get('selected_payload_bytes_reverified') is True and leaf.get('durable_checkpoint')==durable,'advancing_published_checkpoint_required')
    checkpoint_memory_lifecycle(leaf.get('checkpoint_lifecycle'),gpu=gpu,initial_resume=initial_resume,durable=durable)
    if report.get('mode')=='resume_capability':
        require({k:durable[k] for k in CAPABILITY}==CAPABILITY and leaf.get('stop_requested')=='one_resumed_optimizer_update_and_checkpoint'
            and leaf.get('new_committed')==CAPABILITY and type(gpu.get('exit_code')) is int and gpu['exit_code']==75,
            'exact_one_resumed_update_capability_required')
        return {'state':'windows_resume_capability_and_cleanup_verified','durable_checkpoint':durable,'training_completed':False,
            'performance_qualified':False,'confidence':None,'next_resume_requires_this_checkpoint':True}
    receipt=leaf.get('training_result') or {}
    if durable['cursor']=={'epoch':40,'index':0} and durable['updates']==2520 and durable['committed_exposures']==39920:
        require(receipt.get('training_completed') is True and gpu['exit_code']==0,'actual_full_training_completion_required')
        return {'state':'windows_same_run_training_completed','durable_checkpoint':durable,'training_completed':True,'performance_qualified':False,'confidence':None}
    require(gpu['exit_code']==75 and leaf.get('stop_requested')=='registered_chunk_deadline','normal_deadline_required')
    return {'state':'windows_training_chunk_paused','durable_checkpoint':durable,'training_completed':False,'performance_qualified':False,'confidence':None}
