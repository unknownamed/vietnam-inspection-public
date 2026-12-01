"""Explicit same-run normal-deadline continuation around frozen TRAIN V5.

No execution/transport/ledger mutation in this module. The original stopped
report and cost remain stopped; a distinct protected CPU receipt authorizes
only the already-published378 checkpoint. Runtime metadata proof is not a full
runtime or checkpoint proof. HTTP/model code cannot register this profile.
"""
from __future__ import annotations

import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys
from types import ModuleType

CORE='tools/run-lab-dfine-train-v5.py'
CORE_SHA='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
AUDITOR='mnc_harness/dfine_audit_reader.py'
AUDITOR_SHA='dd1ad0fc701be932ba60a8ea27c2c5e059602928d48cbd8f757b8cd9469a524a'
BASE_GUARD='mnc_harness/lab_training_guard_v6.py'
BASE_GUARD_SHA='0664eb24995d2c85162dc8aafd797d64a4ac8c9e6df073fa162852df1153d458'
GUARD='profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py'
SELF='mnc_harness/dfine_deadline_continuation.py'
WRAPPER='tools/run-lab-dfine-train-audited-v2.py'
CONTRACT='mnc_harness/dfine_deadline_recovery.py'
CONTRACT_SHA='cf14876598087c7be8781c796b9ae13d9af2ebe6e0a7b4d7b487d3c074f4fa13'
HELPER='tools/verify-dfine-deadline-generation.py'
HELPER_SHA='77eff198e3d7056aee1ff75db07586540beee272576998511506b0cb42044db2'
CPU_PARENT='tools/run-lab-dfine-deadline-generation.py'
CPU_PARENT_SHA='9a851a5eff896acbfd573966921c20b55ee25998a5f2e74cb5492805a00ac16f'
CPU_GUARD='mnc_harness/lab_owned_worker_reap_guard.py'
CPU_GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
META_PARENT='tools/run-lab-runtime-metadata-probe-v2.py'
META_PARENT_SHA='37db3af7a04e3a8b3692df0e6a0106422731109c9de9371968c9d5a4840f8d3f'
META_REPORT='qa-output/lab-runtime-metadata-probe-v2/00000000-0000-4000-8000-286aa89a031b.json'
META_REPORT_SHA='66bc4ca9bc9656498ce56df231b7edce73974e24d6a6fc8247278ee8c59bcd5c'
ORIGINAL_JOB='00000000-0000-4000-8000-e808b732001c'
ORIGINAL='qa-output/dfine-lab-training-v3/'+ORIGINAL_JOB+'.json'
ORIGINAL_SHA='17bd6fb60af7ca1054d99431022da1cd54c27bbf78885bc6f1400b77b9049c59'
CPU_JOB='00000000-0000-4000-8000-d9def5ebfe00'
CPU_REPORT='qa-output/dfine-deadline-generation/'+CPU_JOB+'.json'
CPU_REPORT_SHA='acc015d79ff7ba1b81821b50c903be09e06a6e71b900060423b487fa2c242d29'
HISTORY='qa-output/dfine-runtime-v6-history/pre-normal-17bd-ledger.json'
HISTORY_SHA='41574a30fa3fa68d5f4d3dd9f263dc8ef373487735f28a7e0da5bc235ba1baf4'
RUN='00000000-0000-4000-8000-9b15371571e9'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
PURPOSE='verified_normal_deadline_generation_predecessor_v1'
SHA=re.compile(r'[0-9a-f]{64}\Z')


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()


def read_pin(path,expected,limit=4*1024**2):
    if type(expected) is not str or re.fullmatch('[0-9a-f]{64}',expected) is None:
        raise ValueError('dfine_deadline_continuation_source_unregistered')
    path=Path(path).absolute()
    for parent in (path,*path.parents):
        if parent.is_symlink() or parent.exists() and getattr(parent.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('dfine_deadline_continuation_path_alias')
    before=path.lstat()
    if not path.is_file() or before.st_nlink!=1 or not 0<before.st_size<=limit:
        raise ValueError('dfine_deadline_continuation_artifact_invalid')
    raw=path.read_bytes();after=path.lstat();key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if key(before)!=key(after) or digest(raw)!=expected:raise ValueError('dfine_deadline_continuation_artifact_changed')
    return raw


def module(root,relative,pin,name):
    path=Path(root)/relative;raw=read_pin(path,pin);value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def metadata_proof(root):
    cpu=module(root,CPU_GUARD,CPU_GUARD_SHA,'_deadline_continuation_metadata_cpu')
    validator=module(root,META_PARENT,META_PARENT_SHA,'_deadline_continuation_metadata_validator')
    raw=read_pin(Path(root)/META_REPORT,META_REPORT_SHA)
    proof=validator.validate_success(json.loads(raw),guard=cpu,expected_parent_sha256=META_PARENT_SHA)
    if proof['training_qualified'] is not False or proof['runtime_payload_verified'] is not False:
        raise ValueError('dfine_deadline_continuation_metadata_is_not_runtime_proof')
    return cpu,raw


def recovery(root):
    """Read-only validation, never reserves a job/clears a ledger/opens SSH."""
    root=Path(root);cpu,_=metadata_proof(root)
    contract=module(root,CONTRACT,CONTRACT_SHA,'_deadline_continuation_cpu_contract')
    raw=read_pin(root/CPU_REPORT,CPU_REPORT_SHA);report=contract.parse(raw)
    original_raw=read_pin(root/ORIGINAL,ORIGINAL_SHA);original=contract.parse(original_raw)
    registration=contract.source_registration(report['deadline_generation_plan']['source_registration'])
    receipt=contract.validate_cpu_report(report,guard=cpu,source_registration=registration,
        expected_helper_sha256=HELPER_SHA,expected_contract_sha256=CONTRACT_SHA,expected_parent_sha256=CPU_PARENT_SHA)
    embedded=__import__('base64').b64decode(report['original_training_report_raw_base64'],validate=True)
    durable=receipt['durable_checkpoint'];expected=contract.closure(original['post_exit_audit'],original['expected_binding'])
    if (embedded!=original_raw or report.get('job_id')!=CPU_JOB or receipt['original_report_sha256']!=ORIGINAL_SHA
            or receipt['original_job_id']!=ORIGINAL_JOB or receipt['training_run_id']!=RUN or durable!=expected
            or durable['updates']!=378 or durable['committed_exposures']!=5988 or durable['cursor']!={'epoch':6,'index':0}
            or registration['training_parent_sha256']!=CORE_SHA
            or registration['training_guard_sha256']!=original['spec']['guardian_sha256']):
        raise ValueError('dfine_deadline_continuation_exact_378_proof_required')
    audit=report['post_exit_audit'];receipt_sha=audit['deadline_generation_receipt_sha256']
    return {'report':report,'report_raw':raw,'report_path':root/CPU_REPORT,'receipt':receipt,
        'receipt_pin':{'path':'/tmp/mnc-harness-1015/'+CPU_JOB+'/deadline-generation-receipt.json','sha256':receipt_sha},
        'durable_checkpoint':durable,'original_report':original,'original_raw':original_raw,'original_path':root/ORIGINAL,
        'registration':registration,'registration_raw':canonical(registration),
        'cpu_report_pin':{'path':str((root/CPU_REPORT).absolute()),'sha256':CPU_REPORT_SHA}}


def admit_ledger(value,proof):
    """Validate, never mutate. Historical failed row/state/cost stay byte-exact."""
    original=proof['original_report'];rows=value.get('attempts') or []
    if (value.get('identity_sha256')!=IDENTITY or value.get('training_run_id')!=RUN
            or value.get('active_job_id') is not None or value.get('active_protected_job_id') is not None
            or value.get('state')!='blocked' or not rows or value.get('normal_deadline_recoveries')):
        raise ValueError('dfine_deadline_continuation_existing_quiescent_run_required')
    row=rows[-1]
    if (row.get('report_sha256')!=ORIGINAL_SHA or row.get('job_id')!=ORIGINAL_JOB
            or any(canonical(row.get(k))!=canonical(original.get(k)) for k in
                ('job_id','chunk_index','state','cleanup_verified','started_at','ended_at','elapsed_wall_seconds','stop_reason'))
            or original.get('training_run_id')!=RUN or original.get('cleanup_verified') is not True):
        raise ValueError('dfine_deadline_continuation_original_failure_cost_changed')
    return True


def validate_history(root,value,*,initial=False):
    historical=json.loads(read_pin(Path(root)/HISTORY,HISTORY_SHA))
    if initial:
        if canonical(value)!=canonical(historical):
            raise ValueError('dfine_deadline_continuation_initial_history_changed')
        return True
    for name,previous in historical.items():
        current=value.get(name)
        if name in ('state','active_job_id','active_protected_job_id','reserved_chunk_index'):continue
        if name in ('attempts','resource_yield_recoveries'):
            same=type(current) is list and current[:len(previous)]==previous
        elif name=='resource_yield_workflows':
            same=type(current) is dict and all(canonical(current.get(k))==canonical(v) for k,v in previous.items())
        else:same=canonical(current)==canonical(previous)
        if not same:raise ValueError('dfine_deadline_continuation_historical_cost_or_row_changed')
    return True


def recovery_link(proof,job,profile_sha256,guardian_sha256):
    elapsed=proof['report'].get('elapsed_wall_seconds')
    if (type(elapsed) not in (int,float) or not __import__('math').isfinite(elapsed) or elapsed<=0
            or not SHA.fullmatch(profile_sha256) or not SHA.fullmatch(guardian_sha256)):
        raise ValueError('dfine_deadline_continuation_cost_or_profile_unknown')
    return {'kind':'protected_cpu_verified_normal_deadline_resume','original_job_id':ORIGINAL_JOB,
        'original_report_sha256':ORIGINAL_SHA,'original_attempt_index':2,'successor_job_id':job,
        'successor_chunk_index':3,'cpu_report':proof['cpu_report_pin'],'cpu_receipt':proof['receipt_pin'],
        'resume_updates':378,'resume_committed_exposures':5988,'resume_checkpoint_sha256':proof['durable_checkpoint']['sha256'],
        'runtime_profile_sha256':profile_sha256,'guardian_sha256':guardian_sha256,
        'protected_cpu_elapsed_wall_seconds':elapsed,'cost_includes_original_failed_gpu_chunk':False,
        'original_gpu_cost_preserved_in_attempts':True,'resource_pressure_cause':False}


def existing_link(value,proof,*,profile_sha256,guardian_sha256):
    links=value.get('normal_deadline_recoveries') or []
    if len(links)!=1:raise ValueError('dfine_deadline_continuation_existing_bridge_invalid')
    link=links[0];rows=value.get('attempts') or [];original=proof['original_report']
    matches=[row for row in rows if row.get('job_id')==ORIGINAL_JOB]
    if (type(link) is not dict or type(link.get('successor_job_id')) is not str
            or re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',link['successor_job_id']) is None
            or canonical(link)!=canonical(recovery_link(proof,link['successor_job_id'],profile_sha256,guardian_sha256))
            or len(matches)!=1 or matches[0].get('report_sha256')!=ORIGINAL_SHA
            or any(canonical(matches[0].get(k))!=canonical(original.get(k)) for k in
                ('job_id','chunk_index','state','cleanup_verified','started_at','ended_at','elapsed_wall_seconds','stop_reason'))
            or link.get('original_report_sha256')!=ORIGINAL_SHA or link.get('cpu_report')!=proof['cpu_report_pin']
            or link.get('cpu_receipt')!=proof['receipt_pin'] or link.get('resume_updates')!=378
            or link.get('resume_checkpoint_sha256')!=proof['durable_checkpoint']['sha256']):
        raise ValueError('dfine_deadline_continuation_original_bridge_changed')
    successor=[row for row in rows if row.get('job_id')==link.get('successor_job_id')]
    if successor:
        if len(successor)!=1 or successor[0].get('chunk_index')!=3:
            raise ValueError('dfine_deadline_continuation_successor_changed')
    elif value.get('active_job_id')!=link.get('successor_job_id'):
        raise ValueError('dfine_deadline_continuation_missing_successor')
    return True


def predecessor(root,proof,job,evidence):
    cwd='/tmp/mnc-harness-1015/'+job;original=proof['original_report'];guard=original['post_exit_audit']['receipt']
    documents={'deadline-cpu-parent-report.json':proof['report_raw'],'deadline-original-report.json':proof['original_raw'],
        'deadline-source-registration.json':proof['registration_raw'],'deadline-generation-contract.py':read_pin(Path(root)/CONTRACT,CONTRACT_SHA),
        'deadline-cpu-guard.py':read_pin(Path(root)/CPU_GUARD,CPU_GUARD_SHA)}
    pin=lambda name:{'path':cwd+'/'+name,'sha256':digest(documents[name])}
    value={'schema_version':1,'purpose':PURPOSE,'training_run_id':RUN,'chunk_index':original['chunk_index'],
        'original_job_id':ORIGINAL_JOB,'expected_binding':evidence['binding'],'runtime_registration':evidence['registration'],
        'durable_checkpoint':proof['durable_checkpoint'],'cpu_parent_report':pin('deadline-cpu-parent-report.json'),
        'original_report':pin('deadline-original-report.json'),'source_registration':pin('deadline-source-registration.json'),
        'cpu_recovery_receipt':proof['receipt_pin'],'original_claim':{k:guard['training_claim'][k] for k in ('path','sha256')},
        'original_approval':{'path':original['spec']['cwd']+'/training-approval.json','sha256':original['training_approval_sha256']}}
    return value,documents


def runtime_documents(root):
    return {'deadline-generation-contract.py':read_pin(Path(root)/CONTRACT,CONTRACT_SHA),
        'deadline-cpu-guard.py':read_pin(Path(root)/CPU_GUARD,CPU_GUARD_SHA),
        'runtime-metadata-validator.py':read_pin(Path(root)/META_PARENT,META_PARENT_SHA),
        'runtime-metadata-proof.json':read_pin(Path(root)/META_REPORT,META_REPORT_SHA)}


def profile_value(root):
    root=Path(root)
    rows={name:{'path':path,'sha256':digest((root/path).read_bytes())} for name,path in
        (('core',CORE),('auditor',AUDITOR),('continuation',SELF),('wrapper',WRAPPER),('guardian',GUARD))}
    return {'schema_version':2,'purpose':'reviewed_dfine_normal_deadline_runtime_profile_v2',**rows,
        'base_runtime_guard':{'path':BASE_GUARD,'sha256':BASE_GUARD_SHA},
        'deadline_contract':{'path':CONTRACT,'sha256':CONTRACT_SHA},'deadline_helper':{'path':HELPER,'sha256':HELPER_SHA},
        'deadline_parent':{'path':CPU_PARENT,'sha256':CPU_PARENT_SHA},'cpu_guard':{'path':CPU_GUARD,'sha256':CPU_GUARD_SHA},
        'metadata_validator':{'path':META_PARENT,'sha256':META_PARENT_SHA},'metadata_proof':{'path':META_REPORT,'sha256':META_REPORT_SHA},
        'original_report':{'path':ORIGINAL,'sha256':ORIGINAL_SHA},'deadline_cpu_report':{'path':CPU_REPORT,'sha256':CPU_REPORT_SHA},
        'original_history':{'path':HISTORY,'sha256':HISTORY_SHA},
        'guardian_logical_remote_name':'lab_training_guard_v5.py','guardian_origin_is_new_physical_artifact':True,
        'resource_cpu_parent_guard_source':GUARD,
        'changes':['progress_file_identity_name_v1','generation_payload_identity_name_v1','yield_report_json_equivalence_v1',
            'cooperative_runtime_manifest_monitor_v1','bounded_runtime_reader_timings_v1','normal_deadline_cpu_378_resume_v1',
            'resource_cpu_guard_source_registration_v1'],
        'model_binding_settings_math_unchanged':True,'resource_caps_gap_budget_unchanged':True,
        'original_failures_claims_costs_unchanged':True,'normal_deadline_is_resource_pressure':False,
        'normal_reader_failure_recovery_connected':False}


def validate_profile(root,path,pin):
    root=Path(root);raw=read_pin(path,pin,32768);value=json.loads(raw);expected=profile_value(root)
    if raw!=canonical(value) or canonical(expected)!=raw:
        raise ValueError('dfine_deadline_continuation_profile_changed')
    if CPU_REPORT_SHA is None:raise ValueError('dfine_deadline_continuation_actual_cpu_proof_pending')
    for name,row in value.items():
        if type(row) is dict and set(row)=={'path','sha256'}:read_pin(root/row['path'],row['sha256'])
    metadata_proof(root)
    guard=module(root,GUARD,value['guardian']['sha256'],'_deadline_profile_bound_guard')
    if guard.NORMAL_DEADLINE_CPU_REPORT_SHA256!=CPU_REPORT_SHA:
        raise ValueError('dfine_deadline_continuation_guard_cpu_pin_changed')
    return value


def report_profile(value,path,pin):
    return {'profile':{'path':str(Path(path).absolute()),'sha256':pin},'profile_version':2,
        'core_sha256':CORE_SHA,'auditor_sha256':AUDITOR_SHA,'continuation_sha256':value['continuation']['sha256'],
        'wrapper_sha256':value['wrapper']['sha256'],'guardian_sha256':value['guardian']['sha256'],
        'guardian_physical_source':value['guardian']['path'],'guardian_logical_remote_name':value['guardian_logical_remote_name'],
        'base_runtime_guard_sha256':BASE_GUARD_SHA,'metadata_proof_sha256':META_REPORT_SHA,
        'normal_predecessor_report_sha256':ORIGINAL_SHA,'deadline_cpu_report_sha256':CPU_REPORT_SHA,
        'changes':value['changes'],'normal_deadline_is_resource_pressure':False,
        'normal_reader_failure_recovery_connected':False}


def patch_run_chunk(core_raw):
    """Declared source transforms only; reversal must recover the original AST."""
    if digest(core_raw)!=CORE_SHA:raise ValueError('dfine_deadline_continuation_core_changed')
    tree=ast.parse(core_raw);node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_chunk')
    original=ast.get_source_segment(core_raw.decode(),node);value=original;pairs=[
        ("    yield_recovery=getattr(ledger,'pending_yield',None)","    yield_recovery=getattr(ledger,'pending_yield',None)\n    normal_recovery=getattr(ledger,'pending_deadline',None)"),
        ("    path=QA/(job+'.json');prior=None;prior_raw=None;recovery_uploads={}","    path=QA/(job+'.json');prior=None;prior_raw=None;recovery_uploads={}\n    runtime_uploads=runtime_profile_documents(job)"),
        ("        if prior is not None:\n            prior_raw=canonical_bytes(prior)","        if prior is not None and prior.get('purpose')=='verified_normal_deadline_pending':\n            prior,recovery_uploads=normal_deadline_predecessor(normal_recovery,job,evidence)\n        runtime_uploads=unique_runtime_documents(recovery_uploads,runtime_uploads)\n        if prior is not None:\n            prior_raw=canonical_bytes(prior)"),
        ("        elif recovery_uploads:\n            report['resource_yield_provenance']", "        elif normal_recovery is not None:\n            report['normal_deadline_recovery_provenance']=normal_deadline_provenance(normal_recovery)\n        elif recovery_uploads:\n            report['resource_yield_provenance']"),
        ("readonly += [(row['path'],row['sha256']) for row in yield_recovery['receipt']['related_metadata_before']]", "readonly += [(row['path'],row['sha256']) for row in (normal_recovery if normal_recovery is not None else yield_recovery)['receipt']['related_metadata_before']]\n                        if normal_recovery is not None:readonly += [(prior[key]['path'],prior[key]['sha256']) for key in ('original_claim','original_approval')]"),
        ("            readonly=tuple(dict(readonly).items())", "            readonly += [(cwd+'/'+name,hashlib.sha256(raw).hexdigest()) for name,raw in runtime_uploads.items()]\n            readonly=tuple(dict(readonly).items())"),
        ("            upload('spec.json',canonical_bytes(asdict(spec)))", "            for name,raw in runtime_uploads.items():upload(name,raw)\n            upload('spec.json',canonical_bytes(asdict(spec)))")]
    for old,new in pairs:
        if value.count(old)!=1:raise ValueError('dfine_deadline_continuation_run_patch_shape_changed')
        value=value.replace(old,new,1)
    reversed_=value
    for old,new in reversed(pairs):reversed_=reversed_.replace(new,old,1)
    if ast.dump(ast.parse(reversed_))!=ast.dump(ast.parse(original)):
        raise ValueError('dfine_deadline_continuation_run_patch_ast_changed')
    return value
