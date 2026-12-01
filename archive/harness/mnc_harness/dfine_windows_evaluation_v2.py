"""Native Windows proof admission to the unchanged exposed D-FINE DEV math.

No model imports. Linux UID/cgroup facts are never synthesized. Registration
is supplied only by the fixed, reviewed parent, whose default is closed.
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
GPU='GPU-00000000-0000-4000-8000-755f55d0b2f8'
RUNTIME_SHA='4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2'
A5_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
IO_SHA='25e40196950a87a2328da7f6b7c35a5ce0a31e6984ee2791a53d9e834fc368de'
RUNTIME_SOURCE_SHA='a2326f8767dbbdd55622e9e83f3acd646317c1cb872c1265e64fe5caf8f94c64'
SCORER_SHA='c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'
DATASET_SHA='79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
CLEAN_SHA='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
POLICY_SHA='0c7146f6d1a57df498e6d0037deb179f884efcceccb29cac847879f997251f66'
POLICY_PATH='runtime/dfine-development/dev175-v1/inference-policy.json'
DATASET_PATH='configs/data/solidair-surface-v1.manifest.json'
CLEAN_PATH='configs/comparison/common-clean-dev.json'
SOURCES={'contract':'mnc_harness/dfine_windows_evaluation_v2.py',
    'worker':'mnc_harness/adapters/dfine_windows_prediction_worker_v2.py','parent':'tools/run-dfine-windows-dev-v2.py'}
DEPENDENCIES={'train_activation':'tools/run-dfine-windows-training-activated-v4.py',
    'train_parent':'tools/run-dfine-windows-training-v4.py','train_contract':'mnc_harness/dfine_windows_training_contract_v4.py',
    'train_worker':'mnc_harness/adapters/dfine_windows_training_worker_v4.py',
    'train_io':'mnc_harness/dfine_windows_training_io.py',
    'parent_guard':'profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_parent_guard.py',
    'runtime_profile':'profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_runtime.py',
    'control_publisher':'mnc_harness/dfine_windows_control_publish.py',
    'migration_contract':'mnc_harness/dfine_windows_checkpoint_migration_v5.py',
    'migration_worker':'tools/migrate-dfine-windows-checkpoint-v5.py'}
FIXED_DEPENDENCIES={'train_io':IO_SHA,
    'train_activation':'cbd45ac60f290b01da04ad8ecf52f3e46c888857ae6a91324ea2867605529ec8',
    'train_parent':'429775e5d5063fe3488a8f091ba7221a77f59cc8bb99b12b8beb66d622d5df6c',
    'train_contract':'737d570d327698651732fb36b45b191a959ce5c73b2bf35eaca0898bf29aec3a',
    'train_worker':'c9aee60241db4bf41f5c516fa5f5614108d37cf85d4eb64d666cd50cb711365d',
    'parent_guard':'2343918a3a919e22e99fed3c9054f48bc541e47619e21a15154872590f3575cc',
    'runtime_profile':RUNTIME_SOURCE_SHA,
    'control_publisher':'df21c0e424fdbc98373668faab6765b356ba0b99aa93bea530e404b142135aae',
    'migration_contract':'66cd12f27bd75b8962a938d47beaad3494f4521eccab6f5f2d8a5512f3a6afc1',
    'migration_worker':'be2b8555b42f7b684dc7598281a18b2c0bc515b6d9d06571c3363453e60fc3c6'}
FIXED_CONTROL_SOURCES={key:FIXED_DEPENDENCIES[key] for key in ('parent_guard','control_publisher')}
SCORING_SOURCES={'mnc_harness/dfine_evaluation.py':SCORER_SHA,
    'mnc_harness/comparison.py':'5fb7bae153c52ac46eca4993603ebbd2ceb9e5bc91d00846d782a1c5ad5d74d1',
    'mnc_harness/evaluation.py':'8064057238fa238f9f7de7e8e48cb1da786192c055448d997536dcb89b9da6bf',
    'mnc_harness/qualification.py':'670f6160a4f0c2189866b17bbec8b5e2f23a87ba4617ce6fb9fcbba6b38baf4d',
    'mnc_harness/development_data.py':'24fcf286fe59d92dfce812dc9dd8edefdb938eaf0706228e7661e2ee38eefc5f'}
PRECISION={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
    'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
    'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.0}
LIMITS={'gpu_uuid':GPU,'allocator_max_bytes':6*1024**3,'gpu_reserve_min_bytes':4*1024**3,
    'job_memory_max_bytes':12*1024**3,'host_reserve_min_bytes':4*1024**3,'disk_reserve_min_bytes':16*1024**3,
    'cpu_count':4,'priority_class':'BELOW_NORMAL','max_gpu_chunk_seconds':1800,
    'cpu_audit_timeout_seconds':900,'monitor_max_gap_seconds':5,'io_bytes_per_second':64*1024**2}


def canonical(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(v):return digest(canonical(v))
def sha(v):return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def require(ok,code):
    if ok is not True:raise ValueError('dfine_windows_dev_'+code)


def read(path,pin=None,limit=8*1024**2):
    path=Path(path).absolute()
    for p in (path,*path.parents):
        s=p.lstat();require(not stat.S_ISLNK(s.st_mode) and not getattr(s,'st_file_attributes',0)&0x400,'path_alias')
    before=path.stat();require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=limit,'bounded_regular_input_required')
    with path.open('rb') as stream:
        raw=stream.read(limit+1)
        import os
        require(key(before)==key(os.fstat(stream.fileno())),'metadata_fd_changed')
    require(len(raw)<=limit and key(before)==key(path.stat()) and (pin is None or digest(raw)==pin),'metadata_pin_changed')
    return raw


def key(s):return s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns
def parse(raw):
    def pairs(rows):
        out={}
        for k,v in rows:require(k not in out,'duplicate_json_key');out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('dfine_windows_dev_nonfinite_json')))


def load(path,pin,name):
    raw=read(path,pin,512*1024);module=ModuleType(name);module.__file__=str(Path(path).absolute());sys.modules[name]=module
    exec(compile(raw,module.__file__,'exec'),module.__dict__);return module


def registration(v):
    require(type(v) is dict and set(v)=={'schema_version','purpose','review_ref','sources','dependencies','training_report','limits'}
        and type(v['schema_version']) is int and v['schema_version']==1 and v['purpose']=='reviewed_windows_dfine_dev175_v2'
        and type(v['review_ref']) is str and v['review_ref'].startswith('repository:') and v['limits']==LIMITS
        and all(type(v['limits'][k]) is type(x) for k,x in LIMITS.items()),'trusted_registration_required')
    for name,expected in (('sources',SOURCES),('dependencies',DEPENDENCIES)):
        require(type(v[name]) is dict and set(v[name])==set(expected),'source_closure_required')
        for k,path in expected.items():
            row=v[name][k];require(type(row) is dict and set(row)=={'path','sha256'} and row['path']==path and sha(row['sha256']),'fixed_source_pin_required')
    require(all(v['dependencies'][k]['sha256']==pin for k,pin in FIXED_DEPENDENCIES.items()),'reviewed_native_and_publication_dependencies_required')
    pin=v['training_report'];require(type(pin) is dict and set(pin)=={'path','sha256'} and sha(pin['sha256']),'actual_training_report_required')
    path=Path(pin['path']);require(path.parent==Path('qa-output/dfine-windows-training-v4')
        and re.fullmatch('[0-9a-f-]{36}-attempt.json',path.name) is not None,'fixed_training_report_path_required')
    require(str(UUID(path.name.removesuffix('-attempt.json')))==path.name.removesuffix('-attempt.json'),
        'canonical_completed_training_attempt_required')
    return v


def sources_unchanged(v):
    registration(v)
    for group in ('sources','dependencies'):
        for pin in v[group].values():read(PROJECT/pin['path'],pin['sha256'],512*1024)
    for path,pin in SCORING_SOURCES.items():read(PROJECT/path,pin,1024**2)
    for path,pin in ((POLICY_PATH,POLICY_SHA),(DATASET_PATH,DATASET_SHA),(CLEAN_PATH,CLEAN_SHA)):
        read(PROJECT/path,pin)


def completed_training(proof):
    d=proof.get('durable_checkpoint') or {}
    require(proof.get('state')=='windows_same_run_training_completed' and proof.get('training_completed') is True
        and d.get('cursor')=={'epoch':40,'index':0} and type(d.get('updates')) is int and d['updates']==2520
        and type(d.get('committed_exposures')) is int and d['committed_exposures']==39920
        and d.get('purpose')=='training' and d.get('gradients_pending') is False and sha(d.get('sha256'))
        and all(type(d.get(k)) is type(x) and d[k]==x for k,x in PRECISION.items()),'actual_completed_training_required')
    return d


def native_cleanup(stage,*,gpu):
    # The same actual native ownership contract, without Linux placeholders.
    require(type(stage.get('pid')) is int and stage['pid']>0 and type(stage.get('process_created_filetime')) is int
        and stage['process_created_filetime']>0 and type(stage.get('owner_sid')) is str and stage['owner_sid'].startswith('S-1-')
        and stage.get('process_group')=='private_windows_job' and stage.get('job_assigned_before_resume') is True
        and stage.get('breakaway_allowed') is False and stage.get('job_memory_max_bytes')==LIMITS['job_memory_max_bytes']
        and stage.get('controls',{}).get('cpu_count')==4 and stage['controls'].get('priority_class')=='BELOW_NORMAL'
        and stage.get('cleanup_verified') is True and type(stage.get('remaining_processes')) is int and stage['remaining_processes']==0,
        'actual_native_job_cleanup_required')
    rows=stage.get('observed_owned_members');require(type(rows) is list and 1<=len(rows)<=4096,'all_owned_members_required')
    keys=set()
    for row in rows:
        require(type(row) is dict and set(row)=={'pid','process_created_filetime','owner_sid'} and type(row['pid']) is int and row['pid']>0
            and type(row['process_created_filetime']) is int and row['process_created_filetime']>0 and row['owner_sid']==stage['owner_sid'],
            'actual_member_identity_required')
        k=row['pid'],row['process_created_filetime'];require(k not in keys,'duplicate_member_identity');keys.add(k)
    require((stage['pid'],stage['process_created_filetime']) in keys,'native_leader_missing')
    if gpu:
        post=stage.get('post_gpu_snapshot') or {}
        require(post.get('gpu_uuid')==GPU and post.get('process_inventory_complete') is True
            and post.get('device_memory_complete') is True and type(post.get('process_ids')) is list
            and stage.get('gpu_cleanup_verified') is True and stage.get('post_gpu_all_owned_members_absent') is True
            and all(pid not in post['process_ids'] for pid,_ in keys),'actual_gpu_headroom_and_absence_required')


def native_stage(stage,*,gpu):
    native_cleanup(stage,gpu=gpu)
    require(type(stage.get('exit_code')) is int and stage['exit_code']==0 and not any(k.endswith('_error_type') for k in stage)
        and stage.get('error_type') is None and stage.get('failure.json') is None,'stage_or_metadata_failure')
    monitor=stage.get('resource_monitor') or {}
    require(type(monitor.get('checks')) is int and monitor['checks']>0 and finite(monitor.get('max_gap_seconds'))
        and 0<=monitor['max_gap_seconds']<=5,'actual_monitor_required')
    if gpu:
        first=(stage.get('baseline_snapshots') or {}).get('first',{});second=(stage.get('baseline_snapshots') or {}).get('second',{})
        for snap in (first,second):
            require(snap.get('gpu_uuid')==GPU and snap.get('process_inventory_complete') is True
                and snap.get('device_memory_complete') is True and type(snap.get('process_ids')) is list,'complete_gpu_telemetry_required')
        require(first['process_ids']==second['process_ids'] and type(first.get('free_mib')) is int and type(second.get('free_mib')) is int
            and min(first['free_mib'],second['free_mib'])*1024**2>=10*1024**3,'stable_six_plus_four_headroom_required')


def validate_stage_parent_guard(report,leaf,registration):
    history=report['observed_owned_members']
    guard=load(PROJECT/DEPENDENCIES['parent_guard'],FIXED_CONTROL_SOURCES['parent_guard'],'_train_parent_guard_replay')
    proof=report.get('parent_guard') or {};worker=leaf.get('parent_guard') or {}
    header=proof.get('header');guard.validate_header(header)
    require(header['job_id']==report['job_id'] and header['cwd']==report['cwd']
        and header['parent_source_sha256']==registration['sources']['parent']['sha256'] and header['registration_sha256']==fingerprint(registration)
        and header['child']=={k:report[k] for k in ('pid','owner_sid','process_created_filetime')}
        and proof.get('readonly_native_sampling') is True and proof.get('child_io_duration_is_resource_gap') is False
        and type(proof.get('checks')) is int and proof['checks']>=1
        and guard.finite(proof.get('observed_max_gap_seconds')) and 0<=proof['observed_max_gap_seconds']<=guard.GAP
        and proof.get('final_freshness_checked') is True and guard.finite(proof.get('final_check_monotonic')),
        'actual_parent_native_guard_required')
    guard.validate_heartbeat(proof['first'],header,now=proof['first']['sampled_monotonic'])
    guard.validate_heartbeat(proof['last'],header,now=proof['final_check_monotonic'],previous_sequence=proof['checks'])
    require(proof['first']['sequence']==1 and proof['last']['sequence']==proof['checks']
        and type(proof.get('observed_owned_members')) is list and all(row in history for row in proof['observed_owned_members'])
        and worker.get('header')==header and type(worker.get('observed_sequence')) is int
        and 1<=worker['observed_sequence']<=proof['checks'] and worker.get('inter_io_elapsed_is_resource_gap') is False
        and worker.get('last_heartbeat',{}).get('sequence')==worker['observed_sequence']
        and type(worker.get('direct_native_checks')) is int and worker['direct_native_checks']>=1
        and guard.finite(worker.get('maximum_direct_check_duration_seconds')) and 0<=worker['maximum_direct_check_duration_seconds']<=guard.GAP,
        'child_parent_guard_freshness_required')
    guard.validate_heartbeat(worker['last_heartbeat'],header,now=worker['last_heartbeat']['sampled_monotonic'],previous_sequence=worker['observed_sequence'])
    require(proof['first']['sampled_monotonic']<=worker['last_heartbeat']['sampled_monotonic']<=proof['last']['sampled_monotonic']
        <=proof['final_check_monotonic'] and (proof['checks']!=1 or proof['first']==proof['last']),
        'actual_parent_guard_time_order_required')

def validate_publication(value):
    require(type(value) is dict and value.get('publisher_sha256')==FIXED_CONTROL_SOURCES['control_publisher']
        and type(value.get('budget_seconds')) is float and value['budget_seconds']==.5
        and type(value.get('completed_calls')) is int and value['completed_calls']>=1
        and type(value.get('failed_calls')) is int and value['failed_calls']==0
        and type(value.get('total_retries')) is int and value['total_retries']>=0
        and type(value.get('maximum_publication_seconds')) in (int,float) and 0<=value['maximum_publication_seconds']<=.5
        and type(value.get('retry_winerrors')) is dict and set(value['retry_winerrors'])<={'5'}
        and all(type(n) is int and n>=0 for n in value['retry_winerrors'].values())
        and sum(value['retry_winerrors'].values())==value['total_retries']
        and value.get('sample_values_regenerated') is False and value.get('immutable_payload_or_source_modified') is False,
        'bounded_control_publication_required')
    rows=value.get('last_by_kind');require(type(rows) is dict and set(rows)=={'heartbeat','report'},'control_publication_kinds_required')
    for kind,row in rows.items():
        require(type(row) is dict and row.get('kind')==kind and row.get('budget_seconds')==.5
            and type(row.get('elapsed_seconds')) in (int,float) and 0<=row['elapsed_seconds']<=value['maximum_publication_seconds']
            and type(row.get('retries')) is int and 0<=row['retries']<=64 and type(row.get('attempts')) is int
            and row['attempts']==row['retries']+1 and row.get('retry_winerrors')==[5]*row['retries']
            and row.get('atomic_publish_succeeded') is True and row.get('same_prepared_temporary') is True
            and row.get('sample_values_regenerated') is False and row.get('immutable_payload_or_source_modified') is False,
            'completed_control_publish_call_required')

def validate_stage_publication(report,registration):
    validate_publication(report.get('control_publication'))
    require(report.get('publication_snapshot_excludes_current_report_call') is True,'publication_snapshot_scope_required')
    metadata=load(PROJECT/DEPENDENCIES['migration_contract'],FIXED_DEPENDENCIES['migration_contract'],'_train_publication_metadata_reader')
    path=PROJECT/'runtime/dfine-windows-dev-v2'/report['job_id']/'control-publication-receipt.json'
    value=metadata.parse(metadata.bounded_raw(path,limit=65536))
    require(type(value.get('schema_version')) is int and value['schema_version']==1
        and value.get('purpose')=='completed_windows_control_report_publication_v1'
        and value.get('job_id')==report['job_id'] and value.get('report_sha256')==fingerprint(report)
        and value.get('parent_source_sha256')==registration['sources']['parent']['sha256']
        and value.get('registration_sha256')==fingerprint(registration)
        and value.get('cleanup_verified') is True and type(value.get('remaining_processes')) is int
        and value['remaining_processes']==0,'final_control_publication_receipt_required')
    validate_publication(value.get('control_publication'))
    final=value['control_publication'];before=report['control_publication']
    require(final['completed_calls']==before['completed_calls']+1
        and final['last_by_kind']['heartbeat']==before['last_by_kind']['heartbeat']
        and final['total_retries']>=before['total_retries'],'final_control_publication_counter_required')
    return fingerprint(value)


def validate_stage_kernel_memory(stage):
    value=stage.get('parent_kernel_job_memory') or {};sampler=stage.get('parent_guard') or {}
    require(value.get('purpose')=='parent_kernel_owned_job_peak_memory_v1' and value.get('job_id')==stage['job_id']
        and value.get('protection_verified') is True and value.get('native_limits_verified') is True
        and value.get('host_check_status')=='verified' and value.get('host_error_type') is None and value.get('host_error_code') is None
        and value.get('job_memory_limit_bytes')==LIMITS['job_memory_max_bytes']
        and all(type(value.get(k)) is int and 0<=value[k]<=LIMITS['job_memory_max_bytes']
            for k in ('peak_process_commit_bytes','peak_job_commit_bytes'))
        and value['peak_process_commit_bytes']<=value['peak_job_commit_bytes']
        and type(value.get('host_available_ram_bytes')) is int and value['host_available_ram_bytes']>=LIMITS['host_reserve_min_bytes']
        and value.get('queried_parent_owned_job_handle') is True and value.get('child_reported_estimate') is False
        and finite(value.get('sample_duration_seconds')) and 0<=value['sample_duration_seconds']<=5
        and finite(value.get('observed_monotonic'))
        and 0<=value['observed_monotonic']-sampler['last']['sampled_monotonic']<=5,'actual_parent_kernel_memory_required')


def verify_batch(report,*,request,checkpoint,registration_value):
    registration(registration_value);gpu=report['gpu_stage'];cpu=report['audit_stage']
    require(report.get('source_registration_sha256')==fingerprint(registration_value)
        and report.get('parent_source_sha256')==registration_value['sources']['parent']['sha256']
        and report.get('source_pins_unchanged') is True,'actual_parent_profile_required')
    native_stage(gpu,gpu=True);native_stage(cpu,gpu=False)
    bodies=[]
    for stage,role in ((gpu,'predict_gpu'),(cpu,'post_exit_cpu_audit')):
        require(stage.get('role')==role and stage.get('source_registration_sha256')==fingerprint(registration_value),'actual_stage_profile_required')
        artifact=stage.get('result.json') or {};body=artifact.get('value')
        require(type(body) is dict and fingerprint(body)==artifact.get('sha256'),'actual_stage_result_pin_required')
        before=body.get('native_before');after=body.get('native_after')
        require(type(before) is dict and before==after and all(before.get(k)==stage[k] for k in ('pid','owner_sid','process_created_filetime'))
            and before.get('job_memory_max_bytes')==LIMITS['job_memory_max_bytes'] and before.get('cpu_count')==4
            and before.get('cpu_affinity_mask')==stage['controls'].get('cpu_affinity_mask') and before.get('priority_class')=='BELOW_NORMAL'
            and before.get('gpu_uuid','missing')==(GPU if role=='predict_gpu' else None),'actual_worker_native_controls_required')
        bodies.append(body)
        validate_stage_parent_guard(stage,body,registration_value)
        require(stage['resource_monitor']['checks']==stage['parent_guard']['checks']
            and stage['resource_monitor']['max_gap_seconds']==stage['parent_guard']['observed_max_gap_seconds'],
            'same_actual_native_sampler_counts_required')
        validate_stage_kernel_memory(stage)
        validate_stage_publication(stage,registration_value)
    before,after=bodies
    require(before.get('state')=='windows_a5_fixed_dev_predictions_completed' and before.get('predict_code_unchanged') is True
        and before.get('original_a5_sha256')==A5_SHA and before.get('request_sha256')==fingerprint(request)
        and before.get('checkpoint_sha256')==checkpoint['sha256'] and before.get('FD_weights_only_cpu_load') is True
        and before.get('safe_globals_cleared_and_empty') is True and before.get('model_optimizer_rng_math_changed') is False,
        'actual_unchanged_a5_prediction_required')
    allocator=before.get('allocator_policy') or {}
    require(allocator.get('allocator_max_bytes')==LIMITS['allocator_max_bytes'] and allocator.get('physical_reserve_bytes')==LIMITS['gpu_reserve_min_bytes']
        and allocator.get('gpu_uuid')==GPU and finite(allocator.get('fraction')) and 0<allocator['fraction']<=1
        and allocator.get('cap_excludes_non_allocator_cuda_context_memory') is True
        and type(before.get('peak_allocated_bytes')) is int and type(before.get('peak_reserved_bytes')) is int
        and 0<=before['peak_allocated_bytes']<=before['peak_reserved_bytes']<=LIMITS['allocator_max_bytes'],'actual_allocator_and_peak_required')
    require(after.get('state')=='post_gpu_exit_dev_runtime_inputs_payload_verified' and after.get('gpu_stage_job_id')==gpu['job_id']
        and after.get('runtime')==before.get('runtime_before') and after.get('inputs')==before.get('inputs_before')
        and after.get('request_sha256')==fingerprint(request) and after.get('checkpoint_sha256')==checkpoint['sha256']
        and after.get('selected_payload_bytes_reverified') is True and after.get('gpu_used') is False
        and after.get('gpu_queried') is False and after.get('prediction_sha256')==before.get('prediction_sha256'),
        'post_gpu_cpu_full_audit_required')
    runtime=after['runtime'];require(runtime.get('manifest_sha256')==RUNTIME_SHA and runtime.get('actual_all_file_sha256_verified') is True
        and runtime.get('pth_executed') is False,'actual_whole_runtime_proof_required')
    require(after['inputs'].get('request_sha256')==fingerprint(request) and after['inputs'].get('sample_count')==25
        and after['inputs'].get('binding')==checkpoint['binding'],'fixed_batch_input_proof_required')
    return {'request_sha256':fingerprint(request),'raw_prediction_sha256':after['prediction_sha256'],
        'checkpoint_sha256':checkpoint['sha256'],'native_execution_and_cleanup_verified':True}


def scoring_projection(raw,checkpoint_sha):
    value=parse(raw);require(type(value) is dict and value.get('checkpoint_sha256')==checkpoint_sha
        and all(type(value.get(k)) is type(v) and value[k]==v for k,v in PRECISION.items()),'raw_fp32_prediction_required')
    return {k:v for k,v in value.items() if k not in PRECISION}


def score_complete(dataset,batches,*,checkpoint,policy):
    """Exact frozen prediction/NMS/metric arithmetic, after native admission."""
    for path,pin in SCORING_SOURCES.items():read(PROJECT/path,pin,1024**2)
    from . import dfine_evaluation as shared
    from .comparison import evaluate_common_clean_subset,evaluate_development_predictions
    from .qualification import ModelBinding,check_development_targets
    require(policy==shared._policy(parse(read(PROJECT/POLICY_PATH,POLICY_SHA))),'fixed_policy_required')
    members=shared._development_members(dataset);native={};common={};proofs=[]
    require(type(batches) is list and len(batches)==7,'all_seven_batches_required')
    profile=fingerprint(batches[0]['registration'])
    for index,batch in enumerate(batches):
        require(fingerprint(batch['registration'])==profile,'single_registered_model_profile_required')
        request=batch['request'];shared._validate_requested_members(request,members)
        require(batch['index']==index and len(request['samples'])==25 and not set(native)&{s['sample_id'] for s in request['samples']},'batch_sequence_or_duplicate')
        proof=verify_batch(batch['report'],request=request,checkpoint=checkpoint,registration_value=batch['registration'])
        raw=batch.get('raw')
        if raw is None:raw=read(batch['raw_pin']['path'],batch['raw_pin']['sha256'],64*1024**2)
        require(digest(raw)==proof['raw_prediction_sha256'],'raw_prediction_bytes_changed')
        projection=scoring_projection(raw,checkpoint['sha256'])
        native.update(shared.predictions_from_dfine_result(projection,request,policy))
        common.update(shared.predictions_from_dfine_result(projection,request,policy,common_top5=True));proofs.append(proof)
    require(set(native)==set(members),'full175_required_before_clean157')
    full=evaluate_development_predictions(dataset,native);top5=evaluate_development_predictions(dataset,common)
    clean_pin={'path':str(PROJECT/CLEAN_PATH),'sha256':CLEAN_SHA,'bytes':(PROJECT/CLEAN_PATH).stat().st_size}
    clean={'native_policy':evaluate_common_clean_subset(dataset,native,clean_pin),
        'common_top5':evaluate_common_clean_subset(dataset,common,clean_pin)}
    binding=ModelBinding(model_id='dfine-x-windows-fp32-epoch40',model_version=checkpoint['sha256'],
        model_sha256=checkpoint['sha256'],runtime_sha256=RUNTIME_SHA,inference_policy_sha256=POLICY_SHA,
        provenance_sha256=fingerprint({'source_registration_sha256':profile,'native_receipts':proofs}))
    return {'schema_version':1,'role':'exposed_development','candidate_id':'dfine-x-windows-fp32-epoch40',
        'candidate_sha256':profile,'binding':binding.model_dump(mode='json'),
        'model_sha256':checkpoint['sha256'],'inference_policy_sha256':POLICY_SHA,'native_policy':full,'common_top5':top5,
        'common_clean_dev':clean,'native_region_cap':100,'common_region_cap':5,'confidence':None,
        'development_targets':{'native_policy':check_development_targets(full,shared.FULL_COUNTS),
            'common_top5':check_development_targets(top5,shared.FULL_COUNTS),
            'common_clean_dev':{k:check_development_targets(v,shared.CLEAN_COUNTS) for k,v in clean.items()}},
        'frozen_scoring_math_sha256':SCORER_SHA,'native_evaluation_bridge_sha256':digest(read(__file__,limit=512*1024)),
        'execution_proof_kind':'native_windows_private_job_sid_start_v1',
        'Linux_execution_evidence_fabricated':False,'factory_qualified':False,'release_qualified':False,
        'coverage':[dataset.manifest.product_family],'physical_identity_verified':False,
        'source_labels_supplied_to_model':False,'clean_metrics_require_full175':True,
        'clean_metrics_currently_withheld':False,'receipts':proofs}
