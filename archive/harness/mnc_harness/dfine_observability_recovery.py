"""Explicit utilization-observability safety yield; no ML imports or execution.

This contract never turns an orphan payload into a checkpoint. A parent must
register exact training sources before a plan can be derived. CPU verification
hashes the already-published generation and private runtime without loading it.
Unobserved foreign utilization is never called observed foreign pressure.
"""
from __future__ import annotations

import base64
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import PurePosixPath
import re
from types import SimpleNamespace
from uuid import UUID

ROOT='/tmp/mnc-harness-1015'
PROTOCOL='immutable_generation_commit_pointer_v1'
WORKER_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
CPU_GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
PRIMITIVES_SHA='26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a'
INSPECTOR_SHA='ce24df21eb16904ef9655533837093c88d2d1c9e922fa18d3cc0eac2906f62d7'
ASSETS_SHA='3af4aa8729d8d915492fca9bbf30cd3a75f2dd653ca96b1d88c7b62145883d11'
TRANSACTION_FILE_PINS=(
    (ROOT+'/assets/dfine-transaction-v6/assets.v6.json',ASSETS_SHA),
    (ROOT+'/assets/dfine-transaction-v6/code/mnc_harness/__init__.py','77372cdb1edaaf7e62ef46d5878ae7679b3c2362545fb6309cb6abc71c9ce520'),
    (ROOT+'/assets/dfine-transaction-v6/code/mnc_harness/adapters/__init__.py','376e35761aea5a0b755d92ea959abb06afa609341ecafccf0d2e7325a122306c'),
    (ROOT+'/assets/dfine-transaction-v6/code/mnc_harness/dfine_training.py','410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'),
    (ROOT+'/assets/dfine-transaction-v6/code/mnc_harness/adapters/dfine_worker.py',WORKER_SHA))
SHA=re.compile(r'[0-9a-f]{64}\Z')
GENERATION=re.compile(r'checkpoint-u[0-9]{8}-[0-9a-f]{32}\Z')
REASONS=frozenset({'host_memory_headroom_low','host_memory_pressure','host_cpu_pressure','gpu_free_reserve_low',
    'new_other_gpu_process','other_gpu_memory_growth','other_gpu_compute_pressure'})
OBSERVABILITY_REASON='other_gpu_utilization_unverified_under_load'
CAUSE_KIND='utilization_observation_unavailable'
TRAINING_IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
PRECISION={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
    'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
    'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.}


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(value):return digest(canonical(value))
def parse(raw):return json.loads(raw,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('dfine_yield_nonfinite_json')))
def finite(value):return type(value) in (int,float) and math.isfinite(value)


def source_registration(value):
    """Trusted application data, supplied after all source freezes; never code."""
    expected={'schema_version':1,'purpose':'reviewed_fixed_dfine_generation_yield_sources_v1',
        'training_parent_path':'tools/run-lab-dfine-train-v5.py','training_guard_path':'mnc_harness/lab_training_guard_v5.py',
        'worker_sha256':WORKER_SHA,'assets_sha256':ASSETS_SHA,'asset_root':ROOT+'/assets/dfine-transaction-v6',
        'checkpoint_protocol':PROTOCOL,'precision_policy':PRECISION['precision_policy'],'cpu_guard_sha256':CPU_GUARD_SHA}
    if (type(value) is not dict or set(value)!={*expected,'training_parent_sha256','training_guard_sha256','review_ref'}
            or any(type(value.get(k)) is not type(v) or value[k]!=v for k,v in expected.items())
            or any(type(value.get(k)) is not str or not SHA.fullmatch(value[k]) for k in ('training_parent_sha256','training_guard_sha256'))
            or type(value.get('review_ref')) is not str or not 1<=len(value['review_ref'])<=300):
        raise ValueError('dfine_yield_fixed_trusted_source_registration_required')
    return value


def precision(value):
    if type(value) is not dict or any(type(value.get(k)) is not type(v) or value[k]!=v for k,v in PRECISION.items()):
        raise ValueError('dfine_yield_fp32_declaration_changed')


def counts(value):
    cursor=value.get('cursor');updates=value.get('updates');exposures=value.get('committed_exposures')
    if (type(cursor) is not dict or set(cursor)!={'epoch','index'} or any(type(v) is not int for v in cursor.values())
            or type(updates) is not int or type(exposures) is not int or not 0<updates<=2520
            or not 0<=cursor['epoch']<=40 or not 0<=cursor['index']<998 or cursor['index']%16
            or cursor['epoch']==40 and cursor['index']!=0 or updates!=63*cursor['epoch']+cursor['index']//16
            or exposures!=998*cursor['epoch']+cursor['index']):raise ValueError('dfine_yield_cursor_invalid')


def metadata(value):
    if type(value) is not dict or not {'path','sha256','bytes','value','raw_base64','identity'}<=set(value):
        raise ValueError('dfine_yield_actual_raw_metadata_required')
    raw=base64.b64decode(value['raw_base64'],validate=True);identity=value['identity']
    if (not 0<len(raw)<=16384 or type(value['bytes']) is not int or value['bytes']!=len(raw)
            or digest(raw)!=value['sha256'] or parse(raw)!=value['value']
            or type(identity) is not dict or type(identity.get('device')) is not int or type(identity.get('inode')) is not int
            or identity['inode']<=0 or identity.get('uid')!=1015 or identity.get('mode')!='0600'
            or type(identity.get('nlink')) is not int or identity['nlink']!=1 or identity.get('regular_file') is not True):
        raise ValueError('dfine_yield_metadata_bytes_or_identity_changed')
    return value['value']


def closure(audit,binding):
    """Recompute one selected pointer→commit→sidecar; never scan orphans."""
    pointer_record=audit.get('checkpoint_pointer');commit_record=audit.get('checkpoint_commit');side_record=audit.get('checkpoint_receipt')
    pointer=metadata(pointer_record);commit=metadata(commit_record);side=metadata(side_record)
    path=PurePosixPath(pointer_record['path']);folder=path.parent
    if (str(folder.parent.parent)!=ROOT or str(UUID(folder.parent.name))!=folder.parent.name
            or folder.name not in ('training','migrated-training') or path.name!='latest.checkpoint.json'
            or set(pointer)!={'schema_version','purpose','checkpoint_protocol','selection','generation_id','commit'}
            or type(pointer['schema_version']) is not int or pointer['schema_version']!=1
            or pointer['purpose']!='dfine_training_checkpoint_pointer_v1' or pointer['checkpoint_protocol']!=PROTOCOL
            or pointer['selection']!='latest' or type(pointer['generation_id']) is not str or not GENERATION.fullmatch(pointer['generation_id'])):
        raise ValueError('dfine_yield_published_latest_pointer_required')
    generation=pointer['generation_id']
    def pin(value,suffix):
        if (type(value) is not dict or set(value)!={'path','sha256','bytes'}
                or value['path']!='checkpoints/'+generation+suffix or type(value['sha256']) is not str or not SHA.fullmatch(value['sha256'])
                or type(value['bytes']) is not int or not 0<value['bytes']<=(2*1024**3 if suffix=='.pth' else 16384)):
            raise ValueError('dfine_yield_generation_relative_pin_changed')
    pin(pointer['commit'],'.commit.json');pin(commit.get('payload'),'.pth');pin(commit.get('receipt'),'.receipt.json')
    commit_fields={'schema_version','purpose','checkpoint_protocol','generation_id','payload','receipt','previous_commit',
        'binding_sha256','settings_sha256','cursor','updates','committed_exposures','gradients_pending','publication_source_sha256',
        'migration_attestation_sha256',*PRECISION}
    side_fields={'schema_version','path','sha256','bytes','binding','settings_sha256','purpose','cursor','updates',
        'committed_exposures','gradients_pending','checkpoint_protocol','generation_id','publication_source_sha256',
        'migration_attestation_sha256',*PRECISION}
    if (commit_record['path']!=str(folder/pointer['commit']['path']) or commit_record['sha256']!=pointer['commit']['sha256']
            or commit_record['bytes']!=pointer['commit']['bytes'] or side_record['path']!=str(folder/commit['receipt']['path'])
            or side_record['sha256']!=commit['receipt']['sha256'] or side_record['bytes']!=commit['receipt']['bytes']
            or set(commit)!=commit_fields or set(side)!=side_fields
            or commit.get('purpose')!='dfine_training_checkpoint_commit_v1' or side.get('purpose')!='training'
            or type(commit.get('schema_version')) is not int or commit['schema_version']!=1
            or type(side.get('schema_version')) is not int or side['schema_version']!=1
            or any(row.get('checkpoint_protocol')!=PROTOCOL or row.get('generation_id')!=generation
                or row.get('publication_source_sha256')!=WORKER_SHA or row.get('gradients_pending') is not False for row in (commit,side))
            or side.get('path')!=generation+'.pth' or side.get('binding')!=binding or fingerprint(binding)!=commit.get('binding_sha256')
            or side.get('sha256')!=commit['payload']['sha256'] or type(side.get('bytes')) is not int or side['bytes']!=commit['payload']['bytes']
            or any(side.get(k)!=commit.get(k) for k in ('settings_sha256','cursor','updates','committed_exposures','migration_attestation_sha256'))
            or side.get('settings_sha256')!=binding.get('settings_sha256') or int(generation.split('-')[1][1:])!=side.get('updates')):
        raise ValueError('dfine_yield_generation_closure_changed')
    counts(side);precision(side);precision(commit)
    prior=commit['previous_commit']
    if prior is not None:
        related=audit.get('checkpoint_related_metadata')
        if type(related) is not list or len(related)>20:raise ValueError('dfine_yield_worker_read_closure_required')
        if (type(prior) is not dict or set(prior)!={'path','sha256','bytes'} or type(prior['path']) is not str
                or not prior['path'].startswith('checkpoints/') or not prior['path'].endswith('.commit.json')):
            raise ValueError('dfine_yield_previous_commit_invalid')
        name=prior['path'].removeprefix('checkpoints/').removesuffix('.commit.json')
        if not GENERATION.fullmatch(name) or name==generation:raise ValueError('dfine_yield_previous_commit_invalid')
        rows=[row for row in related if row.get('path')==str(folder/prior['path'])]
        if len(rows)!=1:raise ValueError('dfine_yield_previous_commit_missing')
        before=metadata(rows[0])
        if (rows[0]['sha256']!=prior['sha256'] or rows[0]['bytes']!=prior['bytes'] or set(before)!=commit_fields
                or before['generation_id']!=name or before['checkpoint_protocol']!=PROTOCOL
                or any(before[k]!=commit[k] for k in ('binding_sha256','settings_sha256','publication_source_sha256'))
                or type(before['updates']) is not int or before['updates']>=commit['updates']):
            raise ValueError('dfine_yield_previous_commit_changed')
        counts(before)
    readback=audit.get('checkpoint_readback') or {}
    if (readback.get('path')!=str(folder/commit['payload']['path']) or readback.get('sha256')!=side['sha256']
            or type(readback.get('bytes')) is not int or readback['bytes']!=side['bytes'] or readback.get('deserialized') is not False):
        raise ValueError('dfine_yield_actual_payload_readback_required')
    return {'path':readback['path'],'sha256':side['sha256'],'bytes':side['bytes'],
        'receipt':{'path':side_record['path'],'sha256':side_record['sha256']},
        'pointer':{'path':str(path),'sha256':pointer_record['sha256']},
        'commit':{'path':commit_record['path'],'sha256':commit_record['sha256']},
        'binding':binding,'settings_sha256':side['settings_sha256'],'checkpoint_protocol':PROTOCOL,
        **{k:side[k] for k in ('cursor','updates','committed_exposures','gradients_pending')},'purpose':'training',**PRECISION}


def snapshot(value,guard):
    if type(value) is not dict or value.get('gpu_telemetry_complete') is not True or not finite(value.get('memory_psi_full_avg10')):
        raise ValueError('dfine_yield_complete_actual_telemetry_required')
    return guard.ResourceSnapshot(**{**value,'gpus':tuple(guard.GpuState(**v) for v in value['gpus']),
        'gpu_processes':tuple(guard.GpuProcess(**v) for v in value['gpu_processes'])})


def cpu_snapshot(value,guard):
    """The CPU guardian intentionally collects no GPU telemetry internally."""
    if (type(value) is not dict or value.get('gpu_telemetry_complete') is not False
            or value.get('gpus')!=[] or value.get('gpu_processes')!=[] or not finite(value.get('memory_psi_full_avg10'))):
        raise ValueError('dfine_yield_actual_cpu_only_snapshot_required')
    return guard.ResourceSnapshot(**{**value,'gpus':(),'gpu_processes':()})


def pressure_audit(report,*,guard,spec):
    """Expanded artifact failure may leave a fresh independently retained base."""
    candidates=[report.get('basic_post_exit_audit'),report.get('post_exit_audit')]
    if type(report.get('post_exit_audit')) is dict:candidates.append(report['post_exit_audit'].get('basic_post_exit_audit'))
    for audit in candidates:
        if type(audit) is not dict:continue
        try:cleanup({**report,'post_exit_audit':audit},guard=guard,spec=spec)
        except (ValueError,KeyError,TypeError):continue
        receipt=audit.get('receipt') or {}
        if receipt.get('state')=='resource_pressure_stop_ours_first':return audit
    raise ValueError('dfine_yield_fresh_typed_basic_cleanup_required')


def prior_report(report,*,guard,registration,require_generation=False):
    """Exact observed safety stop and cleanup, without inferring foreign load."""
    registration=source_registration(registration);parent_sha256=registration['training_parent_sha256'];guardian_sha256=registration['training_guard_sha256']
    job=report.get('job_id');run=report.get('training_run_id')
    if any(type(v) is not str or str(UUID(v))!=v for v in (job,run)):raise ValueError('dfine_yield_run_identity_invalid')
    spec=report.get('spec') or {};policy_value=spec['policy'];policy=SimpleNamespace(**policy_value);audit=report.get('post_exit_audit') or {}
    gpu=spec.get('gpu_uuid');binding=report.get('expected_binding')
    typed_spec=SimpleNamespace(job_id=job,cwd=ROOT+'/'+job,unit='mnc-harness-'+job+'.service',guardian_sha256=guardian_sha256,
        policy=SimpleNamespace(fingerprint=fingerprint(policy_value)))
    cause_audit=pressure_audit(report,guard=guard,spec=typed_spec);receipt=cause_audit['receipt']
    failure_audits=[audit,report.get('basic_post_exit_audit') or {},
        (report.get('bounded_training_failure_audit') or {}).get('values') or {}]
    if any(row.get('failure_details') is not None or row.get('training_failure_receipts') not in (None,[])
            or row.get('fit_failure_receipts') not in (None,[])
            or (row.get('numeric_diagnostics') or {}).get('value',{}).get('phase')=='training_gradient_failure_recorded'
            for row in failure_audits):raise ValueError('dfine_yield_observed_engine_or_numeric_failure')
    expected_policy=asdict(guard.GuardPolicy(shared_authorized_ref=policy.shared_authorized_ref,mode='cpu',max_runtime_seconds=900,
        lease_ttl_seconds=15,host_memory_reserve_bytes=32*1024**3))
    expected_policy.update(mode='shared_training',max_runtime_seconds=policy.max_runtime_seconds,gpu_budget_mib=12000,
        gpu_fraction=.25,gpu_context_reserve_mib=1024)
    if (policy_value!=expected_policy or any(type(policy_value[k]) is not type(v) for k,v in expected_policy.items())
            or not finite(policy.max_runtime_seconds) or not 180<policy.max_runtime_seconds<=3600
            or spec.get('job_id')!=job or spec.get('guardian_sha256')!=guardian_sha256 or spec.get('cwd')!=ROOT+'/'+job
            or spec.get('command',{}).get('entrypoint_sha256')!=WORKER_SHA or policy.mode!='shared_training'
            or policy.host_memory_reserve_bytes!=32*1024**3 or policy.memory_max_bytes!=8*1024**3
            or policy.max_memory_psi_full_avg10!=.5 or policy.cpu_cores!=4 or policy.gpu_budget_mib!=12000
            or policy.gpu_fraction!=.25 or policy.gpu_context_reserve_mib!=1024 or policy.gpu_free_reserve_mib!=16384
            or receipt.get('policy_sha256')!=fingerprint(policy_value) or receipt.get('stop_reasons') is None
            or receipt.get('stop_reason') not in (None,'resource_pressure_stop_ours_first')
            or receipt.get('state')!='resource_pressure_stop_ours_first'
            or report.get('error_type') is not None
            or report.get('execution_attempted') is not True or report.get('ssh_connection_closed') is not True
            or any(not finite(report.get(k)) for k in ('ended_at','elapsed_wall_seconds'))
            or report['elapsed_wall_seconds']<0 or type(binding) is not dict
            or sum(sha==parent_sha256 and str(path).replace('\\','/').endswith('/'+registration['training_parent_path'])
                for path,sha in report.get('source_pins',{}).items())!=1):
        raise ValueError('dfine_yield_known_resource_report_required')
    baseline=snapshot(receipt.get('baseline'),guard);last=snapshot(receipt.get('last_snapshot'),guard)
    owned=tuple(guard.ProcessIdentity(**receipt[k]) for k in ('guardian','worker'))
    reasons=guard.pressure_reasons(baseline,last,policy,gpu_uuid=gpu,owned_identities=owned,now=last.observed_monotonic)
    if list(reasons)!=[OBSERVABILITY_REASON] or receipt['stop_reasons']!=list(reasons):
        raise ValueError('dfine_yield_exact_observability_safety_stop_required')
    durable=closure(audit,binding) if require_generation else None
    return {'run_id':run,'job_id':job,'binding_sha256':fingerprint(binding),'policy_sha256':fingerprint(policy_value),
        'runtime_sha256':fingerprint(spec['command']['runtime_registration']),
        'source_profile_sha256':fingerprint(registration),
        'budget_sha256':fingerprint(policy_value),'checkpoint_sha256':None if durable is None else durable['sha256'],
        'sidecar_sha256':None if durable is None else durable['receipt']['sha256'],
        'pointer_sha256':None if durable is None else durable['pointer']['sha256'],
        'commit_sha256':None if durable is None else durable['commit']['sha256'],
        **{k:None if durable is None else durable[k] for k in ('updates','committed_exposures','cursor')},
        'kind':'known_safety_observation_yield','cause_kind':CAUSE_KIND,'observability_stop_reason':OBSERVABILITY_REASON,
        'stop_reasons':list(reasons),'cleanup_verified':True,'owned_resources_remaining':0,
        'positive_resource_cause_observed':False,'positive_safety_observation_stop_observed':True,
        'underlying_foreign_utilization_established':False,'model_failure_present':False,'numerical_failure_present':False,
        'failure_artifact_verification_pending':True,
        'stopped_at_unix':report['ended_at'],'elapsed_wall_seconds':report['elapsed_wall_seconds'],
        'resource_signature':fingerprint(asdict(last)),'boot_id':last.boot_id,'durable_checkpoint':durable}


def make_plan(raw,*,guard,registration,clearance_sha256):
    if type(clearance_sha256) is not str or not SHA.fullmatch(clearance_sha256):raise ValueError('dfine_yield_clearance_pin_required')
    report=parse(raw);registration=source_registration(registration);proof=prior_report(report,guard=guard,registration=registration)
    spec=report['spec'];sources=spec['command']['readonly_file_pins']
    if (type(sources) is not list or not 1<=len(sources)<=4096 or any(type(row) is not list or len(row)!=2
            or type(row[0]) is not str or not row[0].startswith(ROOT+'/') or '..' in PurePosixPath(row[0]).parts
            or type(row[1]) is not str or not SHA.fullmatch(row[1]) for row in sources)
            or len(dict(sources))!=len(sources)):
        raise ValueError('dfine_yield_exact_owned_source_inventory_required')
    runtime=spec['command']['runtime_registration']
    guard.LinuxRuntimeRegistration(**runtime)
    if (runtime.get('root')!=ROOT+'/environments/cuda-cp310-v1' or runtime.get('owner_uid')!=1015
            or runtime.get('file_count')!=21218 or runtime.get('site_bytes')!=7294966618):
        raise ValueError('dfine_yield_private_runtime_changed')
    initial=report.get('initial_resume');fallback=None
    if initial is not None:
        counts(initial);precision(initial)
        pointer=initial.get('pointer')
        if (initial.get('binding')!=report['expected_binding'] or initial.get('settings_sha256')!=report['expected_binding']['settings_sha256']
                or initial.get('checkpoint_protocol')!=PROTOCOL or initial.get('gradients_pending') is not False
                or type(pointer) is not dict or set(pointer)!={'path','sha256'} or type(pointer['path']) is not str
                or not pointer['path'].startswith(ROOT+'/') or not pointer['path'].endswith('/latest.checkpoint.json')
                or not SHA.fullmatch(pointer['sha256'])):raise ValueError('dfine_yield_declared_initial_durable_invalid')
        fallback=pointer
    observed_pointer=None
    row=(report.get('post_exit_audit') or {}).get('checkpoint_pointer')
    if row is not None:
        pointer=metadata(row)
        if (row['path']!=ROOT+'/'+proof['job_id']+'/training/latest.checkpoint.json'
                or pointer.get('selection')!='latest' or pointer.get('checkpoint_protocol')!=PROTOCOL):
            raise ValueError('dfine_yield_observed_current_pointer_changed')
        observed_pointer={k:row[k] for k in ('path','sha256')}
    return {'schema_version':1,'purpose':'protected_same_run_observability_generation_reverification_v1',
        'cause_kind':CAUSE_KIND,'positive_resource_cause_observed':False,
        'positive_safety_observation_stop_observed':True,'underlying_foreign_utilization_established':False,
        'source_registration':registration,'source_registration_sha256':fingerprint(registration),
        'original_report_sha256':digest(raw),'clearance_sha256':clearance_sha256,
        'training_run_id':proof['run_id'],'original_job_id':proof['job_id'],
        'binding':report['expected_binding'],'precision':dict(PRECISION),'runtime_registration':runtime,'source_pins':sources,
        'source_pins_fingerprint':fingerprint(sources),'prior_receipt':pressure_audit(report,guard=guard,spec=SimpleNamespace(
            job_id=proof['job_id'],cwd=ROOT+'/'+proof['job_id'],unit='mnc-harness-'+proof['job_id']+'.service',
            guardian_sha256=registration['training_guard_sha256'],policy=SimpleNamespace(fingerprint=proof['policy_sha256'])))['receipt'],
        'checkpoint_lookup':{'current_pointer':ROOT+'/'+proof['job_id']+'/training/latest.checkpoint.json',
            'initial_pointer':fallback,'observed_current_pointer':observed_pointer},
        'initial_resume':initial,
        'yield_identity':{k:v for k,v in proof.items() if k!='durable_checkpoint'},
        'original_report_modified':False,'run_ledger_modified':False,'checkpoint_deserialized':False,'gpu_used':False}


def recovered_progress(durable,plan):
    counts(durable);precision(durable);initial=plan['initial_resume']
    if initial is not None:
        if durable['updates']<initial['updates']:raise ValueError('dfine_yield_committed_progress_regressed')
        if durable['updates']==initial['updates'] and any(durable.get(k)!=initial.get(k)
                for k in ('binding','settings_sha256','cursor','committed_exposures','checkpoint_protocol')):
            raise ValueError('dfine_yield_same_progress_must_be_same_durable')
    current=plan['checkpoint_lookup']['current_pointer']
    observed=plan['checkpoint_lookup']['observed_current_pointer']
    if observed is not None and durable['pointer']!=observed:
        raise ValueError('dfine_yield_observed_current_generation_not_recovered')
    if durable['pointer']['path']!=current and durable['pointer']!=plan['checkpoint_lookup']['initial_pointer']:
        raise ValueError('dfine_yield_unregistered_checkpoint_pointer')
    return durable


def failure_observations(value):
    if type(value) is not dict or set(value)!={'training','fit-probe'}:raise ValueError('dfine_yield_independent_failure_checks_required')
    for row in value.values():
        if (type(row) is not dict or set(row)!={'directory_present','failure_files','numeric'}
                or type(row['directory_present']) is not bool or row['failure_files']!=[]):
            raise ValueError('dfine_yield_observed_model_failure')
        numeric=row['numeric']
        if numeric is not None and (not row['directory_present'] or type(numeric) is not dict or set(numeric)!={'sha256','bytes','phase'}
                or type(numeric['sha256']) is not str or not SHA.fullmatch(numeric['sha256'])
                or type(numeric['bytes']) is not int or not 0<numeric['bytes']<=256*1024
                or type(numeric['phase']) is not str or len(numeric['phase'])>100 or numeric['phase']=='training_gradient_failure_recorded'):
            raise ValueError('dfine_yield_observed_numeric_failure')
    return value


def related_closure(records,payloads,selected,binding):
    if type(records) is not list or not 1<=len(records)<=20 or type(payloads) is not list or not 1<=len(payloads)<=4:
        raise ValueError('dfine_yield_full_worker_read_closure_required')
    by_path={row['path']:row for row in records};by_payload={row['path']:row for row in payloads}
    if len(by_path)!=len(records) or len(by_payload)!=len(payloads):raise ValueError('dfine_yield_duplicate_worker_read_closure')
    folder=PurePosixPath(selected['checkpoint_pointer']['path']).parent
    names={'latest.checkpoint.json','epoch-10.checkpoint.json','epoch-20.checkpoint.json','epoch-40.checkpoint.json'}
    pointers=[row for row in records if PurePosixPath(row['path']).parent==folder and PurePosixPath(row['path']).name in names]
    expected=set();expected_payloads=set()
    for pointer_row in pointers:
        pointer=metadata(pointer_row);selection='latest' if PurePosixPath(pointer_row['path']).name=='latest.checkpoint.json' else PurePosixPath(pointer_row['path']).name.removesuffix('.checkpoint.json')
        if (type(pointer) is not dict or set(pointer)!={'schema_version','purpose','checkpoint_protocol','selection','generation_id','commit'}
                or type(pointer['schema_version']) is not int or pointer['schema_version']!=1
                or pointer['purpose']!='dfine_training_checkpoint_pointer_v1' or pointer['checkpoint_protocol']!=PROTOCOL
                or pointer['selection']!=selection or type(pointer['generation_id']) is not str or not GENERATION.fullmatch(pointer['generation_id'])):
            raise ValueError('dfine_yield_related_pointer_changed')
        generation=pointer['generation_id'];ref=pointer['commit']
        if (type(ref) is not dict or set(ref)!={'path','sha256','bytes'} or ref['path']!='checkpoints/'+generation+'.commit.json'):
            raise ValueError('dfine_yield_related_commit_path_changed')
        cp=str(folder/ref['path']);commit_row=by_path.get(cp);commit=metadata(commit_row)
        if commit_row['sha256']!=ref['sha256'] or commit_row['bytes']!=ref['bytes']:raise ValueError('dfine_yield_related_commit_bytes_changed')
        sp=str(folder/commit['receipt']['path']);side_row=by_path.get(sp)
        # Reuse the exact latest semantic validator on a validation-only pointer
        # projection. Raw named pointer bytes remain separately pinned above.
        projected=dict(pointer);projected['selection']='latest';raw=canonical(projected)
        projected_row={**pointer_row,'path':str(folder/'latest.checkpoint.json'),'value':projected,
            'bytes':len(raw),'sha256':digest(raw),'raw_base64':base64.b64encode(raw).decode()}
        pp=str(folder/commit['payload']['path']);stat=by_payload.get(pp)
        if (type(stat) is not dict or set(stat)!={'path','bytes','identity'} or type(stat['bytes']) is not int
                or stat['bytes']!=commit['payload']['bytes']):raise ValueError('dfine_yield_related_payload_stat_required')
        identity=stat['identity']
        if (type(identity) is not dict or identity.get('uid')!=1015 or identity.get('mode')!='0600' or identity.get('nlink')!=1
                or identity.get('regular_file') is not True or type(identity.get('inode')) is not int or identity['inode']<=0):
            raise ValueError('dfine_yield_related_payload_identity_required')
        durable=closure({'checkpoint_pointer':projected_row,'checkpoint_commit':commit_row,'checkpoint_receipt':side_row,
            'checkpoint_related_metadata':records,'checkpoint_readback':{'path':pp,'sha256':commit['payload']['sha256'],
                'bytes':stat['bytes'],'deserialized':False}},binding)
        if selection!='latest' and durable['cursor']!={'epoch':int(selection.removeprefix('epoch-')),'index':0}:
            raise ValueError('dfine_yield_retained_epoch_cursor_changed')
        expected.update((pointer_row['path'],cp,sp));expected_payloads.add(pp)
        if commit['previous_commit'] is not None:expected.add(str(folder/commit['previous_commit']['path']))
    if (not pointers or set(by_path)!=expected or set(by_payload)!=expected_payloads
            or any(by_path.get(row['path'])!=row for row in selected.values())):
        raise ValueError('dfine_yield_exact_worker_read_closure_required')
    return True


def cleanup(report,*,guard,spec):
    audit=report.get('post_exit_audit') or {};receipt=audit.get('receipt') or {}
    current=snapshot(audit.get('snapshot'),guard);now=audit.get('observed_monotonic')
    identities=[guard.ProcessIdentity(**receipt[k]) for k in ('guardian','worker')]
    if (report.get('cleanup_verified') is not True or report.get('ssh_connection_closed') is not True
            or receipt.get('job_id')!=spec.job_id or receipt.get('guardian_sha256')!=spec.guardian_sha256
            or receipt.get('policy_sha256')!=spec.policy.fingerprint or receipt.get('unit')!=spec.unit
            or audit.get('unit_inactive') is not True or audit.get('guardian_identity_absent') is not True
            or audit.get('cgroup_members')!=[] or audit.get('owned_cwd_processes')!=[]
            or audit.get('proc_scan_complete') is not True or audit.get('source_pins_unchanged') is not True
            or not finite(now) or not -.1<=now-current.observed_monotonic<=2
            or any(i.uid!=1015 or i.cwd!=spec.cwd or list(i.key) not in receipt.get('owned_identity_keys',[])
                or not i.cgroup.endswith('/'+spec.unit) or '/user-1015.slice/' not in i.cgroup
                or any(type(v) is not int or v<=0 for v in (i.pid,i.start_ticks,i.pgid)) for i in identities)
            or identities[1].pgid!=identities[1].pid
            or guard.finalize_cleanup(receipt,unit_inactive=True,cgroup_members=[],gpu_processes=current.gpu_processes,
                guardian_identity_absent=True,gpu_telemetry_complete=True)['cleanup_verified'] is not True):
        raise ValueError('dfine_yield_actual_typed_cleanup_required')
    return receipt


def _resource_context(report,*,guard,registration,expected_parent_sha256,scope):
    """Current typed cleanup and full inventory; no inference that unknown is idle."""
    registration=source_registration(registration)
    original=base64.b64decode(report.get('original_training_report_raw_base64',''),validate=True)
    if not 0<len(original)<=4*1024**2:raise ValueError('dfine_yield_resource_original_raw_required')
    prior=parse(original);identity=prior_report(prior,guard=guard,registration=registration)
    spec=prior['spec'];current=snapshot(report['preflight']['current'],guard)
    baseline=snapshot(report['preflight']['baseline'],guard);started=report.get('observation_started_at');ended=report.get('observed_at_unix')
    recovery_sha=report.get('recovery_sha256')
    if (type(expected_parent_sha256) is not str or not SHA.fullmatch(expected_parent_sha256)
            or type(report.get('schema_version')) is not int or report['schema_version']!=1
            or report.get('purpose')!='fixed_dfine_observability_resource_observation_v1'
            or report.get('admission_scope')!=scope
            or scope=='cpu_only' and recovery_sha is not None
            or scope=='gpu_successor' and (type(recovery_sha) is not str or not SHA.fullmatch(recovery_sha))
            or report.get('source_sha256')!=expected_parent_sha256 or report.get('source_registration')!=registration
            or report.get('original_report_sha256')!=digest(original) or report.get('runtime_registration')!=spec['command']['runtime_registration']
            or report.get('error_type') is not None
            or not finite(started) or not finite(ended) or not 0<=ended-started<=2
            or report.get('ssh_connection_closed') is not True or report.get('model_imported') is not False or report.get('gpu_used') is not False
            or current.boot_id!=identity['boot_id'] or baseline.boot_id!=identity['boot_id']
            or not 0<=current.observed_monotonic-baseline.observed_monotonic<=2):
        raise ValueError('dfine_yield_fresh_fixed_resource_observation_required')
    typed=SimpleNamespace(job_id=prior['job_id'],cwd=spec['cwd'],unit='mnc-harness-'+prior['job_id']+'.service',
        guardian_sha256=registration['training_guard_sha256'],policy=SimpleNamespace(fingerprint=fingerprint(spec['policy'])))
    cleanup({**prior,'post_exit_audit':report['post_exit_audit'],'cleanup_verified':True,'ssh_connection_closed':True},guard=guard,spec=typed)
    return prior,identity,baseline,current


def resource_report(report,*,guard,registration,expected_parent_sha256):
    """CPU-only clearance, even while GPU utilization remains unavailable."""
    prior,identity,baseline,current=_resource_context(report,guard=guard,registration=registration,
        expected_parent_sha256=expected_parent_sha256,scope='cpu_only')
    policy=guard.GuardPolicy(mode='cpu',shared_authorized_ref=prior['spec']['policy']['shared_authorized_ref'],
        max_runtime_seconds=900,lease_ttl_seconds=15,host_memory_reserve_bytes=32*1024**3)
    reasons=list(guard.pressure_reasons(baseline,current,policy,gpu_uuid=None,now=current.observed_monotonic))
    if not set(reasons)<=REASONS:raise ValueError('dfine_yield_cpu_resource_integrity_hold')
    return {**identity,'kind':'known_cpu_resources_unavailable' if reasons else 'cpu_resource_clearance_verified',
        'admission_scope':'cpu_only','host_telemetry_complete':True,'full_nvml_inventory_complete':True,
        'gpu_resume_admitted':False,'gpu_utilization_clearance_granted':False,'observed_at_unix':report['observed_at_unix'],
        'resource_signature':fingerprint({'baseline':asdict(baseline),'current':asdict(current),'scope':'cpu_only'}),
        'resource_stop_reasons':reasons,'resource_limits_unchanged':True,'cleanup_verified':True,
        'elapsed_wall_seconds':report['observed_at_unix']-report['observation_started_at']}


def gpu_resource_report(report,*,guard,registration,expected_parent_sha256):
    """GPU successor remains closed pending a separately reviewed raw NVML proof.

    The frozen reader may emit numeric zero from whole-GPU idle observations.
    Numeric process fields therefore cannot prove an actual utilization sample.
    This CPU recipe deliberately grants no GPU restart authority.
    """
    prior,identity,baseline,current=_resource_context(report,guard=guard,registration=registration,
        expected_parent_sha256=expected_parent_sha256,scope='gpu_successor')
    spec=prior['spec'];policy=SimpleNamespace(**spec['policy']);gpu_uuid=spec['gpu_uuid']
    reasons=list(guard.pressure_reasons(baseline,current,policy,gpu_uuid=gpu_uuid,now=current.observed_monotonic))
    gpu=next((row for row in current.gpus if row.uuid==gpu_uuid),None)
    if gpu is None:raise ValueError('dfine_yield_original_gpu_telemetry_missing')
    utilization_usable=False
    reasons.append('raw_per_process_utilization_evidence_not_registered')
    if gpu.free_mib<policy.gpu_budget_mib+policy.gpu_context_reserve_mib+policy.gpu_free_reserve_mib:
        reasons.append('gpu_admission_headroom_insufficient')
    if policy.gpu_budget_mib>gpu.total_mib*policy.gpu_fraction:raise ValueError('dfine_yield_original_gpu_policy_unavailable')
    if gpu.utilization_percent>policy.max_initial_gpu_utilization_percent:reasons.append('gpu_initial_compute_pressure')
    if not set(reasons)<=REASONS|{OBSERVABILITY_REASON,'gpu_admission_headroom_insufficient','gpu_initial_compute_pressure',
            'raw_per_process_utilization_evidence_not_registered'}:
        raise ValueError('dfine_yield_resource_integrity_or_telemetry_hold')
    return {**identity,'kind':'known_resources_unavailable' if reasons else 'fresh_same_run_admission_verified',
        'admission_scope':'gpu_successor','telemetry_complete':True,'full_nvml_inventory_complete':True,
        'utilization_observation_usable':utilization_usable,'per_process_utilization_usable':utilization_usable,
        'raw_utilization_evidence_registered':False,'gpu_successor_execution_registered':False,
        'prior_observation_stop_resolved':not reasons,'gpu_resume_admitted':not reasons,
        'utilization_observation_window_seconds':current.observed_monotonic-baseline.observed_monotonic,
        'gpu_utilization_clearance_granted':not reasons,'observed_at_unix':report['observed_at_unix'],
        'resource_signature':fingerprint({'baseline':asdict(baseline),'current':asdict(current),'scope':'gpu_successor'}),
        'cleared_stop_reasons':[] if reasons else identity['stop_reasons'],'resource_stop_reasons':list(dict.fromkeys(reasons)),
        'resource_limits_unchanged':True,'elapsed_wall_seconds':report['observed_at_unix']-report['observation_started_at'],'cleanup_verified':True}


def require_clearance(original_raw,clearance_raw,*,guard,registration,expected_parent_sha256,started_at):
    clearance=parse(clearance_raw);proof=resource_report(clearance,guard=guard,registration=registration,
        expected_parent_sha256=expected_parent_sha256)
    prior=parse(original_raw)
    if (clearance.get('original_report_sha256')!=digest(original_raw) or proof['kind']!='cpu_resource_clearance_verified'
            or not finite(started_at) or not 0<=started_at-proof['observed_at_unix']<=30
            or proof['observed_at_unix']<prior['ended_at']+60):
        raise ValueError('dfine_yield_new_fresh_cpu_clearance_required')
    return proof


def ledger_quiescence(raw,original_raw,protected_job_id):
    """Preserve the same existing run; a pre-reserved owned CPU UUID is allowed."""
    if type(raw) is not bytes or not 0<len(raw)<=2*1024**2:
        raise ValueError('dfine_yield_bounded_existing_ledger_required')
    value=parse(raw);original=parse(original_raw);rows=value.get('attempts') or []
    if (value.get('identity_sha256')!=TRAINING_IDENTITY or value.get('training_run_id')!=original.get('training_run_id')
            or value.get('state')!='blocked' or value.get('active_job_id') is not None
            or value.get('active_protected_job_id') not in (None,protected_job_id)
            or not rows or rows[-1].get('job_id')!=original.get('job_id')
            or rows[-1].get('report_sha256')!=digest(original_raw)
            or any(canonical(rows[-1].get(k))!=canonical(original.get(k)) for k in
                ('job_id','chunk_index','state','cleanup_verified','started_at','ended_at','elapsed_wall_seconds','stop_reason'))):
        raise ValueError('dfine_yield_existing_quiescent_same_run_ledger_required')
    return {'sha256':digest(raw),'bytes':len(raw),'raw_base64':base64.b64encode(raw).decode(),
        'training_run_id':value['training_run_id'],'identity_sha256':value['identity_sha256'],
        'attempt_count':len(rows),'active_protected_job_id':value.get('active_protected_job_id')}


def cpu_context(report,*,guard,source_registration,expected_helper_sha256,expected_contract_sha256,expected_parent_sha256):
    """Common exact reviewed CPU identity/spec/plan/actual-cleanup proof."""
    job=report.get('job_id')
    if type(job) is not str or str(UUID(job))!=job:raise ValueError('dfine_yield_cpu_uuid_required')
    for pin in (expected_helper_sha256,expected_contract_sha256,expected_parent_sha256):
        if type(pin) is not str or not SHA.fullmatch(pin):raise ValueError('dfine_yield_cpu_profile_not_registered')
    original=base64.b64decode(report.get('original_training_report_raw_base64',''),validate=True)
    if not 0<len(original)<=4*1024**2:raise ValueError('dfine_yield_original_training_raw_required')
    clearance=base64.b64decode(report.get('resource_clearance_raw_base64',''),validate=True)
    if not 0<len(clearance)<=1024**2:raise ValueError('dfine_yield_clearance_raw_required')
    plan=make_plan(original,guard=guard,registration=source_registration,clearance_sha256=digest(clearance))
    if report.get('observability_generation_plan')!=plan:raise ValueError('dfine_yield_cpu_plan_not_from_original')
    if (report.get('cause_kind')!=CAUSE_KIND or report.get('positive_resource_cause_observed') is not False
            or report.get('positive_safety_observation_stop_observed') is not True):
        raise ValueError('dfine_yield_cpu_origin_cause_changed')
    require_clearance(original,clearance,guard=guard,registration=source_registration,
        expected_parent_sha256=expected_parent_sha256,started_at=report.get('started_at'))
    ledger=report.get('training_ledger_before') or {}
    ledger_raw=base64.b64decode(ledger.get('raw_base64',''),validate=True)
    if (report.get('training_ledger_readback_error_type') is not None
            or ledger_quiescence(ledger_raw,original,job)!=ledger or report.get('training_ledger_after')!=ledger):
        raise ValueError('dfine_yield_training_ledger_changed_during_cpu_verification')
    cwd=ROOT+'/'+job;spec_value=dict(report['spec']);command=dict(spec_value.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(v) for v in command['readonly_file_pins'])
    spec=guard.JobSpec(**{**spec_value,'policy':guard.GuardPolicy(**spec_value['policy'])},command=guard.ReviewedCommand(**command))
    policy=guard.GuardPolicy(shared_authorized_ref=spec.policy.shared_authorized_ref,mode='cpu',max_runtime_seconds=900,
        lease_ttl_seconds=15,host_memory_reserve_bytes=32*1024**3)
    expected={cwd+'/observability-generation-contract.py':expected_contract_sha256,
        cwd+'/finalize-lab-runtime-permissions.py':PRIMITIVES_SHA,cwd+'/inspection-controls.py':INSPECTOR_SHA,
        cwd+'/training-guard-source.bin':source_registration['training_guard_sha256'],
        cwd+'/training-parent-source.bin':source_registration['training_parent_sha256'],cwd+'/original-training-report.json':digest(original),
        cwd+'/observability-generation-plan.json':fingerprint(plan)}
    audit=report.get('post_exit_audit') or {}
    if (spec.job_id!=job or spec.cwd!=cwd or spec.own_uid!=1015 or spec.approved_root!=ROOT or spec.gpu_uuid is not None
            or spec.guardian_path!=cwd+'/lab_owned_worker_reap_guard.py' or spec.guardian_sha256!=CPU_GUARD_SHA
            or spec.policy!=policy or spec.command.python_executable!='/usr/bin/python3.10' or spec.command.python_sha256!=PYTHON_SHA
            or spec.command.runtime_registration is not None or spec.command.entrypoint!=cwd+'/verify-dfine-observability-generation.py'
            or any(getattr(spec.command,k) is not None for k in ('fit_probe_scope','runtime_probe_scope','reviewed_allocator_ref'))
            or spec.command.entrypoint_sha256!=expected_helper_sha256 or dict(spec.command.readonly_file_pins)!=expected
            or len(spec.command.readonly_file_pins)!=len(expected)
            or spec.command.arguments!=('--execute','--plan',cwd+'/observability-generation-plan.json','--plan-sha256',fingerprint(plan),
                '--source-sha256',expected_helper_sha256,'--contract-sha256',expected_contract_sha256)
            or report.get('execution_attempted') is not True
            or sum(sha==expected_parent_sha256 and str(path).replace('\\','/').endswith('/tools/run-lab-dfine-observability-generation.py')
                for path,sha in report.get('source_pins',{}).items())!=1):
        raise ValueError('dfine_yield_actual_protected_cpu_report_required')
    receipt=cleanup(report,guard=guard,spec=spec)
    if (receipt.get('admission') or {}).get('admitted') is not True:raise ValueError('dfine_yield_actual_cpu_admission_required')
    for name in ('kernel_control_initial','kernel_control_last'):
        control=receipt.get(name) or {};control=guard.CgroupEvidence(**{**control,'members':tuple(control.get('members',())),
            'cpu_affinities':tuple((pid,tuple(cores)) for pid,cores in control.get('cpu_affinities',())),
            'nice_values':tuple(tuple(row) for row in control.get('nice_values',())),
            'member_identities':tuple(guard.ProcessIdentity(**row) for row in control.get('member_identities',())),
            'retired_members':tuple(control.get('retired_members',()))})
        if guard._control_reasons(control,policy,now=control.observed_monotonic,expected_unit=spec.unit,
                expected_main_pid=receipt['guardian']['pid']):raise ValueError('dfine_yield_actual_cpu_kernel_controls_required')
    return plan,spec,audit,receipt,original,clearance


def validate_cpu_report(report,*,guard,source_registration,expected_helper_sha256,expected_contract_sha256,expected_parent_sha256):
    """Verify raw CPU receipt, exact source/runtime/selected generation and cleanup."""
    plan,spec,audit,receipt,original,clearance=cpu_context(report,guard=guard,source_registration=source_registration,
        expected_helper_sha256=expected_helper_sha256,expected_contract_sha256=expected_contract_sha256,expected_parent_sha256=expected_parent_sha256)
    job=spec.job_id;value=audit.get('observability_generation_receipt');raw=base64.b64decode(audit.get('observability_generation_receipt_raw_base64',''),validate=True)
    if (report.get('state')!='observability_generation_cpu_and_cleanup_verified' or type(report.get('exit_code')) is not int or report['exit_code']!=0
            or audit.get('post_metadata_fresh_audit_verified') is not True or audit.get('generation_metadata_errors')!={}
            or audit.get('generation_helper_failure') is not None or not 0<len(raw)<=1024**2
            or digest(raw)!=audit.get('observability_generation_receipt_sha256') or parse(raw)!=value or value!=audit.get('observability_generation_result')):
        raise ValueError('dfine_yield_completed_raw_cpu_receipt_required')
    if receipt.get('state')!='worker_succeeded' or type(receipt.get('worker_exit_code')) is not int or receipt['worker_exit_code']!=0:
        raise ValueError('dfine_yield_cpu_worker_not_completed')
    if (type(value) is not dict or value.get('schema_version')!=1 or value.get('purpose')!='protected_same_run_observability_generation_reverification_v1'
            or value.get('cause_kind')!=CAUSE_KIND or value.get('positive_resource_cause_observed') is not False
            or value.get('positive_safety_observation_stop_observed') is not True
            or value.get('underlying_foreign_utilization_established') is not False
            or value.get('tensor_contents_finite_reverified') is not False
            or value.get('state')!='protected_runtime_checkpoint_verified' or value.get('guard_job_id')!=job
            or value.get('source_sha256')!=expected_helper_sha256 or value.get('contract_sha256')!=expected_contract_sha256
            or value.get('plan_sha256')!=fingerprint(plan) or value.get('original_report_sha256')!=digest(original)
            or value.get('clearance_sha256')!=digest(clearance)
            or value.get('source_registration')!=source_registration or value.get('source_registration_sha256')!=fingerprint(source_registration)
            or value.get('training_run_id')!=plan['training_run_id'] or value.get('original_job_id')!=plan['original_job_id']
            or value.get('source_pins_verified')!=plan['source_pins'] or value.get('checkpoint_deserialized') is not False
            or value.get('model_imported') is not False or value.get('gpu_used') is not False
            or value.get('original_report_modified') is not False or value.get('run_ledger_modified') is not False
            or value.get('metadata_before')!=value.get('metadata_after')
            or value.get('related_metadata_before')!=value.get('related_metadata_after')
            or value.get('related_payloads_before')!=value.get('related_payloads_after') or value.get('related_payloads_hashed') is not False
            or value.get('failure_artifacts_before')!=value.get('failure_artifacts_after')):
        raise ValueError('dfine_yield_full_runtime_generation_proof_required')
    durable=closure({**value['metadata_before'],'checkpoint_related_metadata':value['related_metadata_before'],
        'checkpoint_readback':{'path':value['durable_checkpoint']['path'],'sha256':value['payload_sha256_before'],
            'bytes':value['durable_checkpoint']['bytes'],'deserialized':False}},plan['binding'])
    if durable!=value.get('durable_checkpoint') or value.get('payload_sha256_after')!=durable['sha256']:
        raise ValueError('dfine_yield_discovered_payload_sha256_changed')
    recovered_progress(durable,plan);failure_observations(value['failure_artifacts_before'])
    related_closure(value['related_metadata_before'],value['related_payloads_before'],value['metadata_before'],plan['binding'])
    quiescence={'unit':plan['prior_receipt']['unit'],'unit_inactive':True,
        'recorded_identities_retired':plan['prior_receipt']['owned_identity_keys'],'processes_signalled':False}
    if (value.get('prior_quiescence_before')!=quiescence or value.get('prior_quiescence_after')!=quiescence
            or type(value['prior_quiescence_before'].get('unit_inactive')) is not bool
            or type(value['prior_quiescence_before'].get('processes_signalled')) is not bool):
        raise ValueError('dfine_yield_previous_job_quiescence_required')
    for name in ('runtime_before','runtime_after'):
        runtime=value.get(name) or {};registration=plan['runtime_registration']
        if (runtime.get('state')!='full_exact_inventory_and_sha256_verified' or runtime.get('registration')!=registration
                or runtime.get('file_count')!=21218 or runtime.get('site_bytes')!=7294966618
                or runtime.get('tree_sha256')!=registration['tree_sha256']):
            raise ValueError('dfine_yield_full_private_runtime_required')
    io=value.get('hash_io_policy') or {};phase_record=audit.get('generation_helper_phase') or {};phase=phase_record.get('value') or {}
    if (io.get('bytes_per_second')!=64*1024**2 or io.get('host_memory_reserve_bytes')!=32*1024**3
            or io.get('max_memory_psi_full_avg10')!=.5 or io.get('io_priority_idle_verified') is not True
            or type(io.get('pressure_checks')) is not int or io['pressure_checks']<=0
            or not finite(io.get('observed_max_pressure_gap_seconds')) or not 0<=io['observed_max_pressure_gap_seconds']<=2
            or phase.get('phase')!='completed' or phase.get('source_sha256')!=expected_helper_sha256 or phase.get('job_id')!=job
            or type(phase.get('sequence')) is not int or phase['sequence']!=14
            or phase_record.get('sha256')!=fingerprint(phase) or type(phase_record.get('bytes')) is not int
            or phase_record['bytes']!=len(canonical(phase)) or not finite(phase.get('elapsed_wall_seconds')) or phase['elapsed_wall_seconds']<0):
        raise ValueError('dfine_yield_cpu_controls_or_completion_required')
    return value


def cpu_resource_yield(report,*,guard,source_registration,expected_helper_sha256,expected_contract_sha256,expected_parent_sha256):
    """A stopped verification is a wait, never a fabricated full verification."""
    plan,spec,audit,receipt,original,clearance=cpu_context(report,guard=guard,source_registration=source_registration,
        expected_helper_sha256=expected_helper_sha256,expected_contract_sha256=expected_contract_sha256,expected_parent_sha256=expected_parent_sha256)
    failure=audit.get('generation_helper_failure');errors=audit.get('generation_metadata_errors')
    allowed_missing={'observability_generation_result','observability_generation_receipt','generation_helper_phase'}
    if (report.get('error_type') is not None or receipt.get('state')!='resource_pressure_stop_ours_first'
            or audit.get('post_metadata_fresh_audit_verified') is not True or type(errors) is not dict
            or any(k not in allowed_missing or v!='FileNotFoundError' for k,v in errors.items())
            or failure is not None and (type(failure) is not dict or failure.get('job_id')!=spec.job_id
                or failure.get('source_sha256')!=expected_helper_sha256
                or failure.get('error_code')!='training_recovery_host_pressure_stop_ours_first'
                or failure.get('checkpoint_deserialized') is not False or failure.get('gpu_used') is not False)
            or any(not finite(report.get(k)) for k in ('ended_at','elapsed_wall_seconds')) or report['elapsed_wall_seconds']<0):
        raise ValueError('dfine_yield_cpu_failure_not_known_resource_only')
    before=cpu_snapshot(receipt.get('baseline'),guard);last=cpu_snapshot(receipt.get('last_snapshot'),guard)
    reasons=guard.pressure_reasons(before,last,spec.policy,gpu_uuid=None,now=last.observed_monotonic)
    if not reasons or set(reasons)!=set(receipt.get('stop_reasons',[])) or not set(reasons)<=REASONS:
        raise ValueError('dfine_yield_cpu_positive_resource_cause_required')
    return {**plan['yield_identity'],'kind':'known_resource_verification_yield','protected_job_id':spec.job_id,
        'cleanup_verified':True,'positive_resource_cause_observed':True,'owned_resources_remaining':0,
        'model_imported':False,'gpu_used':False,'stop_reasons':list(reasons),'resource_signature':fingerprint(asdict(last)),
        'observed_at_unix':report['ended_at'],'elapsed_wall_seconds':report['elapsed_wall_seconds'],
        'full_runtime_before_and_after_verified':False,'checkpoint_payload_sha256_verified':False}
