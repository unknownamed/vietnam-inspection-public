"""Trusted named-epoch lineage and inventory contract; no model execution.

Only the frozen FP32 TRAIN controller/guardian profile is accepted. Named
snapshots are located through durable chunk intervals, never by guessing that
all epochs belong to the final UUID. Missing snapshots remain explicit.
"""
from __future__ import annotations

import base64
from dataclasses import asdict
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
from uuid import UUID

ROOT='/tmp/mnc-harness-1015'
TRAIN_PARENT_SHA='64944abc05337424102f0ecd095600f9d9f6a066e29ad208a89b3e98892e5abf'
TRAIN_GUARD_SHA='6554d372abf20c87a1365a904fa1c7cf9600a6d01e5b6dea6124a330c0b42f78'
CPU_GUARD_SHA='3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659'
WORKER_SHA='1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e'
PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
FP32_ROOT=ROOT+'/assets/dfine-fp32-v5'
INPUT_ROOT=ROOT+'/assets/dfine-train-seed42-v2'
SCOPE='dfine_x_original_train_shared_chunk_v1'
PURPOSE='dfine_fp32_named_epoch_inventory_v1'
PRECISION={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
    'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
    'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.0}
EPOCHS=(10,20,40)
SHA=re.compile(r'[0-9a-f]{64}\Z')
MAX_CHECKPOINT_BYTES=2*1024**3
MAX_REPORT_BYTES=4*1024**2
MAX_BUNDLE_BYTES=64*1024**2
MAX_CHUNKS=512


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(value):return digest(canonical(value))
def finite(value):return type(value) in (int,float) and math.isfinite(value)


def parse(raw):
    def pairs(rows):
        value={}
        for key,item in rows:
            if key in value:raise ValueError('named_checkpoint_duplicate_json_key')
            value[key]=item
        return value
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('named_checkpoint_nonfinite_json')))


def uuid(value):
    if type(value) is not str or str(UUID(value))!=value:raise ValueError('named_checkpoint_uuid_invalid')
    return value


def precision_matches(value):
    return type(value) is dict and all((finite(value.get(k)) and value[k]==v if type(v) is float
        else type(value.get(k)) is type(v) and value[k]==v) for k,v in PRECISION.items())


def local_bytes(path,limit):
    path=Path(path);before=path.lstat()
    key=lambda v:(v.st_dev,v.st_ino,v.st_mode,v.st_uid,v.st_nlink,v.st_size,v.st_mtime_ns,v.st_ctime_ns)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>limit or getattr(before,'st_file_attributes',0)&0x400:
        raise ValueError('named_checkpoint_local_file_invalid')
    with os.fdopen(os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)),'rb') as stream:
        if key(os.fstat(stream.fileno()))!=key(before):raise ValueError('named_checkpoint_local_fd_changed')
        raw=stream.read(limit+1)
        if len(raw)>limit or key(os.fstat(stream.fileno()))!=key(before) or key(path.lstat())!=key(before):
            raise ValueError('named_checkpoint_local_file_changed')
    return raw


def load_training_guard(project):
    path=Path(project)/'mnc_harness/lab_training_guard_v3.py';raw=local_bytes(path,256*1024)
    if digest(raw)!=TRAIN_GUARD_SHA:raise ValueError('named_checkpoint_training_guard_changed')
    loader=importlib.util.spec_from_file_location('_named_checkpoint_fixed_training_guard',path)
    module=importlib.util.module_from_spec(loader);sys.modules[loader.name]=module;exec(compile(raw,str(path),'exec'),module.__dict__)
    return module


def typed_spec(value,guard):
    data=dict(value);command=dict(data.pop('command'));command['arguments']=tuple(command['arguments'])
    command['readonly_file_pins']=tuple(tuple(row) for row in command['readonly_file_pins'])
    if command.get('runtime_registration') is not None:command['runtime_registration']=guard.LinuxRuntimeRegistration(**command['runtime_registration'])
    if command.get('training_approval_pin') is not None:command['training_approval_pin']=tuple(command['training_approval_pin'])
    policy=guard.GuardPolicy(**data.pop('policy'))
    return guard.JobSpec(**data,policy=policy,command=guard.ReviewedCommand(**command))


def cursor_counts(cursor,updates,exposures):
    if (type(cursor) is not dict or set(cursor)!={'epoch','index'} or any(type(v) is not int for v in cursor.values())
        or not 0<=cursor['epoch']<=40 or not 0<=cursor['index']<998 or cursor['index']%16
        or cursor['epoch']==40 and cursor['index']!=0
        or type(updates) is not int or updates!=cursor['epoch']*63+cursor['index']//16
        or type(exposures) is not int or exposures!=cursor['epoch']*998+cursor['index']):
        raise ValueError('named_checkpoint_cursor_counts_invalid')


def validate_chunk_report(report,guard):
    job=uuid(report.get('job_id'));spec=typed_spec(report['spec'],guard);cwd=ROOT+'/'+job
    g,audit=guard._training_cleanup(report,job=job,gpu_uuid=spec.gpu_uuid,guardian_sha256=TRAIN_GUARD_SHA)
    durable=report.get('durable_checkpoint') or {};metadata=audit.get('checkpoint_receipt') or {};side=metadata.get('value') or {}
    readback=audit.get('checkpoint_readback') or {};runtime=audit.get('guardian_runtime_postexit') or {};postpin=g.get('training_runtime_postexit') or {}
    binding=report.get('expected_binding');registration=asdict(spec.command.runtime_registration);args=spec.command.arguments
    prefix=('train','--assets',FP32_ROOT+'/assets.v5.json','--train-manifest',INPUT_ROOT+'/train/train-manifest.json',
        '--settings',INPUT_ROOT+'/settings.json','--device','cuda','--output',cwd+'/training')
    source_matches=[sha for path,sha in (report.get('source_pins') or {}).items() if PurePosixPath(path.replace('\\','/')).name=='run-lab-dfine-train-v3.py']
    gap=runtime.get('observed_max_monitor_gap_seconds')
    if (type(binding) is not dict or set(binding)!=guard._TRAIN_BINDING_KEYS
        or binding.get('source_commit')!=guard._TRAIN_SOURCE
        or any(type(v) is not str or not SHA.fullmatch(v) for k,v in binding.items() if k!='source_commit')
        or binding.get('coco_initial_sha256')!=guard._TRAIN_COCO or binding.get('train_member_fingerprint')!=guard._TRAIN_MEMBERS
        or binding.get('source_manifest_sha256')!=guard._TRAIN_SOURCE_MANIFEST or binding.get('contract_sha256')!=guard._TRAIN_CONTRACT):
        raise ValueError('named_checkpoint_original_train_binding_required')
    if (spec.job_id!=job or spec.own_uid!=1015 or spec.cwd!=cwd or spec.approved_root!=ROOT
        or spec.guardian_path!=cwd+'/lab_training_guard_v3.py' or spec.guardian_sha256!=TRAIN_GUARD_SHA
        or spec.policy.mode!='shared_training' or spec.policy.max_runtime_seconds not in (1800,3600)
        or spec.policy!=guard.shared_training_policy(shared_authorized_ref=spec.policy.shared_authorized_ref,max_runtime_seconds=spec.policy.max_runtime_seconds)
        or g.get('policy_sha256')!=spec.policy.fingerprint
        or spec.command.entrypoint!=FP32_ROOT+'/code/mnc_harness/adapters/dfine_worker.py' or spec.command.entrypoint_sha256!=WORKER_SHA
        or spec.command.python_executable!='/usr/bin/python3.10' or spec.command.python_sha256!=PYTHON_SHA
        or spec.command.training_scope!=SCOPE or args[:11]!=prefix or len(args) not in (15,19)
        or args[11]!='--fit-receipt' or args[13]!='--fit-receipt-sha256' or not SHA.fullmatch(args[14])
        or not re.fullmatch(re.escape(ROOT)+r'/[0-9a-f-]{36}/fit-probe/fit-probe-receipt.json',args[12])
        or source_matches!=[TRAIN_PARENT_SHA] or report.get('execution_attempted') is not True
        or report.get('ssh_connection_closed') is not True or report.get('runtime_registration')!=registration
        or type(binding) is not dict or side.get('binding')!=binding or not precision_matches(side)
        or type(side.get('schema_version')) is not int or side['schema_version']!=1 or side.get('path')!='latest.pth' or side.get('purpose')!='training' or side.get('gradients_pending') is not False
        or side.get('settings_sha256')!=binding.get('settings_sha256') or fingerprint(side)!=metadata.get('sha256')
        or readback.get('path')!=cwd+'/training/latest.pth' or readback.get('sha256')!=side.get('sha256')
        or readback.get('deserialized') is not False or readback.get('io_priority_idle_verified') is not True
        or type(readback.get('bytes')) is not int or not 0<readback['bytes']<=MAX_CHECKPOINT_BYTES
        or durable.get('path')!=readback['path'] or durable.get('sha256')!=readback['sha256'] or durable.get('bytes')!=readback['bytes']
        or durable.get('receipt')!={'path':cwd+'/training/latest.receipt.json','sha256':metadata['sha256']}
        or any(durable.get(k)!=side.get(k) for k in ('binding','settings_sha256','cursor','updates','committed_exposures','purpose','gradients_pending'))
        or g.get('training_scope')!=SCOPE or g.get('training_runtime_postexit_verified') is not True
        or runtime.get('state')!='training_runtime_postexit_verified' or runtime.get('job_id')!=job
        or runtime.get('registration')!=registration or runtime.get('guardian_sha256')!=TRAIN_GUARD_SHA
        or runtime.get('gpu_work_continued') is not False or postpin.get('path')!=cwd+'/guardian-runtime-postexit.json'
        or not SHA.fullmatch(postpin.get('sha256','')) or fingerprint(runtime)!=postpin['sha256']
        or audit.get('guardian_runtime_postexit_sha256')!=postpin['sha256']
        or type(runtime.get('monitor_checks')) is not int or runtime['monitor_checks']<=0 or not finite(gap) or not 0<=gap<=.5
        or audit.get('failure_details') is not None or audit.get('training_failure_receipts') not in (None,[])
        or audit.get('fit_failure_receipts') not in (None,[])):
        raise ValueError('named_checkpoint_training_report_unverified')
    initial=report.get('initial_resume')
    expected_suffix=() if initial is None else ('--resume',initial.get('path'),'--resume-sha256',initial.get('sha256'))
    if args[15:]!=expected_suffix:raise ValueError('named_checkpoint_exact_resume_arguments_required')
    cursor_counts(side.get('cursor'),side.get('updates'),side.get('committed_exposures'))
    state=report.get('state');result=(audit.get('training_receipt') or {}).get('value') or {}
    if state=='training_chunk_complete_and_cleanup_verified':
        if (report.get('training_completed') is not True or report.get('exit_code')!=0 or g.get('state')!='worker_succeeded'
            or side['cursor']!={'epoch':40,'index':0} or not precision_matches(result)
            or result.get('binding')!=binding or result.get('training_completed') is not True
            or result.get('checkpoint_sha256')!=side['sha256']
            or any(result.get(k)!=side.get(k) for k in ('cursor','updates','committed_exposures'))):
            raise ValueError('named_checkpoint_final_training_unverified')
    elif state!='training_chunk_paused_and_cleanup_verified' or g.get('state')!='worker_timeout':
        raise ValueError('named_checkpoint_failed_or_unknown_chunk_forbidden')
    return {'job_id':job,'binding':binding,'runtime_registration':registration,'durable':durable,'spec':spec,'report':report}


def validate_lineage(bundle,guard):
    if type(bundle) is not dict or set(bundle)!={'schema_version','purpose','ledger','reports'} or type(bundle['schema_version']) is not int or bundle['schema_version']!=1 or bundle['purpose']!=PURPOSE:
        raise ValueError('named_checkpoint_lineage_bundle_invalid')
    def decoded(row,limit):
        if type(row) is not dict or set(row)!={'sha256','base64'} or not SHA.fullmatch(row.get('sha256','')):raise ValueError('named_checkpoint_raw_pin_invalid')
        raw=base64.b64decode(row['base64'],validate=True)
        if len(raw)>limit or digest(raw)!=row['sha256']:raise ValueError('named_checkpoint_raw_bytes_changed')
        return parse(raw)
    ledger=decoded(bundle['ledger'],4*1024**2);attempts=ledger.get('attempts');rows=bundle['reports']
    run=uuid(ledger.get('training_run_id'))
    if (ledger.get('state')!='complete' or ledger.get('active_job_id') is not None or type(attempts) is not list
        or not 1<=len(attempts)<=MAX_CHUNKS or type(rows) is not list or len(rows)!=len(attempts)):
        raise ValueError('named_checkpoint_completed_ledger_required')
    chunks=[];previous=None;seen=set()
    for index,(attempt,row) in enumerate(zip(attempts,rows)):
        report=decoded(row,MAX_REPORT_BYTES);chunk=validate_chunk_report(report,guard)
        if (chunk['job_id'] in seen or attempt.get('job_id')!=chunk['job_id'] or attempt.get('report_sha256')!=row['sha256']
            or type(report.get('chunk_index')) is not int or report['chunk_index']!=index or type(attempt.get('chunk_index')) is not int or attempt['chunk_index']!=index
            or report.get('training_run_id')!=run or attempt.get('state')!=report.get('state') or attempt.get('cleanup_verified') is not True
            or report.get('initial_resume')!=(None if previous is None else previous['durable'])
            or chunk['durable']['updates']<=(0 if previous is None else previous['durable']['updates'])
            or previous is not None and any(chunk[k]!=previous[k] for k in ('binding','runtime_registration'))
            or index<len(rows)-1 and report.get('state')!='training_chunk_paused_and_cleanup_verified'):
            raise ValueError('named_checkpoint_chunk_lineage_changed')
        chunk['report_sha256']=row['sha256'];chunks.append(chunk);seen.add(chunk['job_id']);previous=chunk
    if previous['report'].get('state')!='training_chunk_complete_and_cleanup_verified':raise ValueError('named_checkpoint_final_completion_required')
    identity=fingerprint({'binding':previous['binding'],'runtime_registration':previous['runtime_registration']})
    if ledger.get('identity_sha256')!=identity:raise ValueError('named_checkpoint_ledger_identity_changed')
    expected=[]
    for epoch in EPOCHS:
        matches=[chunk for chunk in chunks if (chunk['report'].get('initial_resume') or {}).get('updates',0)<epoch*63<=chunk['durable']['updates']]
        if len(matches)!=1:raise ValueError('named_checkpoint_epoch_interval_ambiguous')
        source=matches[0];folder=ROOT+'/'+source['job_id']+'/training'
        expected.append({'epoch':epoch,'source_job_id':source['job_id'],'source_report_sha256':source['report_sha256'],
            'checkpoint_path':folder+'/epoch-%02d.pth'%epoch,'receipt_path':folder+'/epoch-%02d.receipt.json'%epoch,
            'cursor':{'epoch':epoch,'index':0},'updates':epoch*63,'committed_exposures':epoch*998})
    selected={row['source_job_id'] for row in expected}
    sources=[{'job_id':chunk['job_id'],'report_sha256':chunk['report_sha256'],
        'owned_identity_keys':chunk['report']['post_exit_audit']['receipt']['owned_identity_keys']}
        for chunk in chunks if chunk['job_id'] in selected]
    return {'schema_version':1,'purpose':PURPOSE,'training_run_id':run,'ledger_sha256':bundle['ledger']['sha256'],
        'lineage_bundle_sha256':fingerprint(bundle),'chunk_count':len(chunks),'binding':previous['binding'],
        'runtime_registration':previous['runtime_registration'],'training_parent_sha256':TRAIN_PARENT_SHA,
        'training_guard_sha256':TRAIN_GUARD_SHA,'source_chunks':sources,'epochs':expected},chunks


def build_lineage_bundle(ledger_path,project):
    """Read only a completed fixed local run ledger and retain original bytes."""
    project=Path(project);path=Path(ledger_path);qa=project/'qa-output/dfine-lab-training-v3'
    if path.parent.parent!=qa/'runs' or path.name!='run.json' or not SHA.fullmatch(path.parent.name):
        raise ValueError('named_checkpoint_fixed_ledger_path_required')
    raw=local_bytes(path,4*1024**2);ledger=parse(raw);reports=[]
    attempts=ledger.get('attempts')
    if ledger.get('state')!='complete' or ledger.get('active_job_id') is not None or type(attempts) is not list or not 1<=len(attempts)<=MAX_CHUNKS:
        raise ValueError('named_checkpoint_completed_ledger_required')
    planned_bytes=len(raw)*4//3+256
    for row in attempts:
        job=uuid(row.get('job_id'));data=local_bytes(qa/(job+'.json'),MAX_REPORT_BYTES)
        if digest(data)!=row.get('report_sha256'):raise ValueError('named_checkpoint_ledger_report_changed')
        planned_bytes+=len(data)*4//3+256
        if planned_bytes>MAX_BUNDLE_BYTES:raise ValueError('named_checkpoint_lineage_bundle_too_large')
        reports.append({'sha256':digest(data),'base64':base64.b64encode(data).decode('ascii')})
    bundle={'schema_version':1,'purpose':PURPOSE,'ledger':{'sha256':digest(raw),'base64':base64.b64encode(raw).decode('ascii')},'reports':reports}
    if len(canonical(bundle))>MAX_BUNDLE_BYTES or local_bytes(path,4*1024**2)!=raw:raise ValueError('named_checkpoint_ledger_changed_or_too_large')
    plan,_=validate_lineage(bundle,load_training_guard(project))
    return bundle,plan


def validate_inventory(value,plan):
    if (type(value) is not dict or type(value.get('schema_version')) is not int or value['schema_version']!=1
        or value.get('state')!='dfine_named_checkpoint_inventory_verified' or value.get('plan')!=plan
        or type(value.get('epochs')) is not list or len(value['epochs'])!=3
        or any(value.get(k) is not False for k in ('checkpoint_deserialized','model_imported','gpu_context_created','performance_targets_achieved','factory_qualified'))):
        raise ValueError('named_checkpoint_inventory_contract_invalid')
    verified=[];missing=[];identities=set();actual_bytes=0
    for row,expected in zip(value['epochs'],plan['epochs']):
        if any(row.get(k)!=v for k,v in expected.items()):raise ValueError('named_checkpoint_inventory_epoch_changed')
        if any(type(row.get(k)) is not int for k in ('epoch','updates','committed_exposures')):
            raise ValueError('named_checkpoint_inventory_epoch_count_types_invalid')
        if row.get('status')=='missing':
            if row.get('reason')!='named_snapshot_absent_after_clean_chunk' or row.get('checkpoint') is not None or row.get('sidecar') is not None:
                raise ValueError('named_checkpoint_missing_state_invalid')
            missing.append(row['epoch']);continue
        pin=row.get('checkpoint') or {};meta=row.get('sidecar') or {};side=meta.get('value') or {}
        if (row.get('status')!='verified' or not SHA.fullmatch(pin.get('sha256','')) or type(pin.get('bytes')) is not int
            or not 0<pin['bytes']<=MAX_CHECKPOINT_BYTES or pin.get('full_byte_sha256_verified') is not True
            or meta.get('sha256')!=fingerprint(side) or type(meta.get('bytes')) is not int or meta['bytes']!=len(canonical(side)) or not 0<meta['bytes']<=128*1024
            or not precision_matches(side) or type(side.get('schema_version')) is not int or side['schema_version']!=1 or side.get('path')!=PurePosixPath(expected['checkpoint_path']).name
            or side.get('purpose')!='training' or side.get('binding')!=plan['binding'] or side.get('settings_sha256')!=plan['binding']['settings_sha256']
            or side.get('sha256')!=pin['sha256'] or side.get('gradients_pending') is not False
            or any(side.get(k)!=expected[k] for k in ('cursor','updates','committed_exposures'))):
            raise ValueError('named_checkpoint_inventory_artifact_invalid')
        cursor_counts(side.get('cursor'),side.get('updates'),side.get('committed_exposures'))
        for item in (pin,meta):
            identity=item.get('identity') or {}
            if (set(identity)!={'device','inode','uid','mode','nlink','regular_file'}
                or type(identity.get('device')) is not int or identity['device']<0
                or type(identity.get('inode')) is not int or identity['inode']<=0
                or type(identity.get('uid')) is not int or identity['uid']!=1015
                or identity.get('mode')!='0600' or type(identity.get('nlink')) is not int or identity['nlink']!=1
                or identity.get('regular_file') is not True or (identity['device'],identity['inode']) in identities):
                raise ValueError('named_checkpoint_inventory_file_identity_invalid')
            identities.add((identity['device'],identity['inode']))
        actual_bytes+=pin['bytes']
        verified.append(row['epoch'])
    if (value.get('verified_epochs')!=verified or value.get('missing_epochs')!=missing
        or any(type(epoch) is not int for epoch in value['verified_epochs']+value['missing_epochs'])
        or value.get('all_named_epochs_verified') is not (not missing)):
        raise ValueError('named_checkpoint_inventory_availability_changed')
    policy=value.get('hash_io_policy') or {}
    if (any(type(policy.get(k)) is not int for k in ('bytes_per_second','sha256_bytes_actually_read','host_memory_reserve_bytes','deadline_seconds','peak_checkpoint_buffer_bytes'))
        or policy.get('bytes_per_second')!=64*1024**2 or policy.get('io_priority_idle_verified') is not True
        or policy.get('sha256_bytes_actually_read')!=actual_bytes or type(policy.get('host_pressure_checks')) is not int
        or policy['host_pressure_checks']<=0 or policy.get('host_memory_reserve_bytes')!=16*1024**3
        or policy.get('max_memory_psi_full_avg10')!=.5 or policy.get('deadline_seconds')!=180
        or policy.get('peak_checkpoint_buffer_bytes')!=1024*1024):raise ValueError('named_checkpoint_hash_policy_invalid')
    before=value.get('source_quiescence_before');after=value.get('source_quiescence_after')
    if type(before) is not list or type(after) is not list or len(before)!=len(plan['source_chunks']) or len(after)!=len(before):
        raise ValueError('named_checkpoint_source_quiescence_missing')
    for first,last,source in zip(before,after,plan['source_chunks']):
        for row in (first,last):
            if (type(row) is not dict or row.get('job_id')!=source['job_id'] or row.get('unit_inactive') is not True
                or row.get('cgroup_empty') is not True or row.get('processes_signalled') is not False
                or row.get('recorded_identities_retired')!=source['owned_identity_keys']
                or not finite(row.get('observed_monotonic'))):raise ValueError('named_checkpoint_source_quiescence_unverified')
        if last['observed_monotonic']<first['observed_monotonic']:raise ValueError('named_checkpoint_source_quiescence_time_reversed')
    return value


def validate_inventory_evidence(report,plan,*,expected_helper_sha256,expected_contract_sha256,guard):
    """Parent gate for an actual CPU helper report, not a worker success flag.

    The concrete parent supplies frozen helper/contract pins. Its post-exit
    reader retains exact inventory bytes and a fresh complete typed NVML/proc
    observation after the owned unit is inactive, for success and failure.
    """
    if not SHA.fullmatch(expected_helper_sha256 or '') or not SHA.fullmatch(expected_contract_sha256 or ''):
        raise ValueError('named_checkpoint_parent_source_registration_missing')
    job=uuid(report.get('job_id'));cwd=ROOT+'/'+job;spec=typed_spec(report['spec'],guard)
    audit=report.get('post_exit_audit') or {};receipt=audit.get('receipt') or {};snapshot=audit.get('snapshot') or {}
    record=audit.get('named_checkpoint_inventory') or {};value=record.get('value') or {};pins=dict(spec.command.readonly_file_pins)
    expected_args=('--execute','--bundle',cwd+'/named-checkpoint-lineage.json','--bundle-sha256',plan['lineage_bundle_sha256'],
        '--contract-sha256',expected_contract_sha256,'--source-sha256',expected_helper_sha256,'--python-sha256',PYTHON_SHA)
    if (report.get('scenario')!='verify_dfine_named_checkpoints' or report.get('cleanup_verified') is not True
        or report.get('exit_code')!=0 or report.get('ssh_connection_closed') is not True
        or spec.job_id!=job or spec.own_uid!=1015 or spec.approved_root!=ROOT or spec.cwd!=cwd
        or spec.guardian_path!=cwd+'/lab_guard.py' or spec.guardian_sha256!=CPU_GUARD_SHA
        or spec.gpu_uuid is not None or spec.policy.mode!='cpu' or spec.command.runtime_registration is not None
        or spec.command.python_executable!='/usr/bin/python3.10' or spec.command.python_sha256!=PYTHON_SHA
        or spec.command.entrypoint!=cwd+'/verify-dfine-named-checkpoints.py' or spec.command.entrypoint_sha256!=expected_helper_sha256
        or spec.command.arguments!=expected_args or pins.get(cwd+'/named-checkpoint-contract.py')!=expected_contract_sha256
        or pins.get(cwd+'/lab_training_guard_v3.py')!=TRAIN_GUARD_SHA
        or pins.get(cwd+'/named-checkpoint-lineage.json')!=plan['lineage_bundle_sha256']
        or receipt.get('job_id')!=job or receipt.get('guardian_sha256')!=CPU_GUARD_SHA or receipt.get('gpu_uuid') is not None
        or receipt.get('state')!='worker_succeeded' or receipt.get('worker_cleanup_verified') is not True
        or audit.get('unit_inactive') is not True or audit.get('guardian_identity_absent') is not True
        or audit.get('source_pins_unchanged') is not True or audit.get('proc_scan_complete') is not True
        or audit.get('owned_cwd_processes')!=[] or audit.get('cgroup_members')!=[]
        or snapshot.get('gpu_telemetry_complete') is not True or type(snapshot.get('gpu_processes')) is not list
        or type(record.get('bytes')) is not int or record['bytes']!=len(canonical(value)) or not 0<record['bytes']<=1024**2 or record.get('sha256')!=fingerprint(value)
        or value.get('guard_job_id')!=job or type(value.get('owner_uid')) is not int or value['owner_uid']!=1015
        or value.get('source_sha256')!=expected_helper_sha256 or value.get('contract_source_sha256')!=expected_contract_sha256
        or value.get('training_guard_sha256')!=TRAIN_GUARD_SHA or value.get('python_sha256')!=PYTHON_SHA):
        raise ValueError('named_checkpoint_actual_cpu_evidence_required')
    identities=[guard.ProcessIdentity(**receipt[name]) for name in ('guardian','worker')]
    keys=receipt.get('owned_identity_keys')
    if (type(keys) is not list or any(identity.uid!=1015 or identity.cwd!=cwd
        or not identity.cgroup.endswith('/'+spec.unit) or '/user-1015.slice/' not in identity.cgroup
        or list(identity.key) not in keys for identity in identities) or identities[1].pid!=identities[1].pgid):
        raise ValueError('named_checkpoint_cpu_identity_unverified')
    processes=tuple(guard.GpuProcess(**row) for row in snapshot['gpu_processes'])
    states=tuple(guard.GpuState(**row) for row in snapshot.get('gpus',[]))
    observed=guard.ResourceSnapshot(**{**snapshot,'gpus':states,'gpu_processes':processes});now=audit.get('observed_monotonic')
    if (not finite(now) or not -.1<=now-observed.observed_monotonic<=2
        or guard.finalize_cleanup(receipt,unit_inactive=True,cgroup_members=[],gpu_processes=processes,
            guardian_identity_absent=True,gpu_telemetry_complete=True)['cleanup_verified'] is not True):
        raise ValueError('named_checkpoint_actual_cpu_cleanup_unverified')
    validate_inventory(value,plan)
    return value
