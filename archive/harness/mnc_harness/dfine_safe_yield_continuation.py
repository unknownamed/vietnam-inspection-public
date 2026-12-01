"""Trusted safety-observation continuation registration; no execution defaults.

The old failed validation, four actual TRAIN rows, costs and claims are retained.
Only an exact registered CPU proof plus a separate fresh usable GPU admission
can authorize a same-run successor. No model/math or resource limit changes.
"""
from __future__ import annotations

import ast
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
HISTORICAL='mnc_harness/dfine_deadline_continuation.py'
HISTORICAL_SHA='d091d1fa85eefe11e9f502d8f91b214309e24cc69264cdcf9f400c3bb2dc8454'
PREVIOUS_PROFILE='configs/dfine-training-runtime-v6.json'
PREVIOUS_PROFILE_SHA='7c1b08c38453200510997c5cbb452320b6b68f14892207120e86744ef573df3e'
PREVIOUS_GUARD='profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py'
PREVIOUS_GUARD_SHA='4b26f7fc21e610f4bf254ff7f8fdd6ae01fedaea04eaba50436bfa8610afac14'
GUARD='profiles/dfine-safe-yield-v7/mnc_harness/lab_training_guard_v5.py'
SELF='mnc_harness/dfine_safe_yield_continuation.py'
WRAPPER='tools/run-lab-dfine-train-safe-yield.py'
WORKFLOW='mnc_harness/resource_yield_recovery_v2.py'
COORDINATOR='mnc_harness/dfine_safe_yield.py'
CONTRACT='mnc_harness/dfine_observability_recovery.py'
CPU_HELPER='tools/verify-dfine-observability-generation.py'
CPU_PARENT='tools/run-lab-dfine-observability-generation.py'
CONTRACT_SHA='db20721ec1b9885a33d307a9abcbf36f686744c55d93d8e073d1250256f03e51'
CPU_HELPER_SHA='5e32f2b76cd7ce9c4c0107aad94580a53aef93c78b3376ef6e72a50e4375af81'
CPU_PARENT_SHA='6d71e6efe490c2d82a66cc345c30098fb49819fbcd81da6603b58cb819ef51b0'
CPU_GUARD='mnc_harness/lab_owned_worker_reap_guard.py'
CPU_GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
RUN='00000000-0000-4000-8000-9b15371571e9'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
HISTORY='qa-output/dfine-safe-yield-history/post-6aa-ledger.json'
HISTORY_SHA='99f18e66141aa658d541ecc997a12c1ec9ccb14cabe90f82ecacaffa14abd97a'
ORIGINAL_JOB='00000000-0000-4000-8000-45db37dc376a'
ORIGINAL='qa-output/dfine-lab-training-v3/'+ORIGINAL_JOB+'.json'
ORIGINAL_SHA='99ff0db69c61c0c59c5e00cf88fe346eafa762972a8f24b450fa3a2dd8753bd9'
OBSERVATION_REASON='other_gpu_utilization_unverified_under_load'
PURPOSE='verified_safety_observation_generation_predecessor_v2'
SHA=re.compile(r'[0-9a-f]{64}\Z')


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()


def read_pin(path,pin,limit=4*1024**2):
    if type(pin) is not str or not SHA.fullmatch(pin):raise ValueError('dfine_safe_yield_source_unregistered')
    path=Path(path).absolute()
    for item in (path,*path.parents):
        if item.is_symlink() or item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('dfine_safe_yield_source_alias')
    before=path.lstat();raw=path.read_bytes();after=path.lstat()
    key=lambda s:(s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if (not path.is_file() or before.st_nlink!=1 or not 0<len(raw)<=limit or key(before)!=key(after)
            or len(raw)!=before.st_size or digest(raw)!=pin):raise ValueError('dfine_safe_yield_source_changed')
    return raw


def module(root,relative,pin,name):
    path=Path(root)/relative;raw=read_pin(path,pin);value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def historical(root):
    old=module(root,HISTORICAL,HISTORICAL_SHA,'_safe_yield_preserved_deadline_profile')
    old.validate_profile(root,Path(root)/PREVIOUS_PROFILE,PREVIOUS_PROFILE_SHA)
    return old


def validate_history(root,value):
    """A new recipe appends to the journal; the old956 hold is never reset."""
    old=historical(root);old.validate_history(root,value)
    old.existing_link(value,old.recovery(root),profile_sha256=PREVIOUS_PROFILE_SHA,guardian_sha256=PREVIOUS_GUARD_SHA)
    baseline=json.loads(read_pin(Path(root)/HISTORY,HISTORY_SHA))
    if value.get('training_run_id')!=RUN or value.get('identity_sha256')!=IDENTITY:
        raise ValueError('dfine_safe_yield_same_original_run_required')
    for name,previous in baseline.items():
        if name in ('state','active_job_id','active_protected_job_id','reserved_chunk_index'):continue
        current=value.get(name)
        if name in ('attempts','resource_yield_recoveries'):
            same=type(current) is list and canonical(current[:len(previous)])==canonical(previous)
        elif name=='resource_yield_workflows':
            same=type(current) is dict and all(canonical(current.get(k))==canonical(v) for k,v in previous.items())
        else:same=canonical(current)==canonical(previous)
        if not same:raise ValueError('dfine_safe_yield_original_failure_or_cost_changed')
    return True


def profile_value(root):
    root=Path(root)
    paths={'core':CORE,'auditor':AUDITOR,'historical_continuation':HISTORICAL,'continuation':SELF,'wrapper':WRAPPER,
        'guardian':GUARD,'workflow':WORKFLOW,'coordinator':COORDINATOR,'cpu_contract':CONTRACT,'cpu_helper':CPU_HELPER,
        'cpu_parent':CPU_PARENT,'cpu_guard':CPU_GUARD,'previous_profile':PREVIOUS_PROFILE,'previous_guard':PREVIOUS_GUARD,
        'original_history':HISTORY,'original_safety_report':ORIGINAL}
    return {'schema_version':3,'purpose':'reviewed_dfine_safe_observation_yield_profile_v1',
        **{name:{'path':path,'sha256':digest((root/path).read_bytes())} for name,path in paths.items()},
        'guardian_logical_remote_name':'lab_training_guard_v5.py','guardian_origin_is_new_physical_artifact':True,
        'cause_kind':'utilization_observation_unavailable','positive_resource_cause_observed':False,
        'gpu_admission_requires_resolved_usable_utilization':True,'cpu_clearance_independent_of_gpu_busy':True,
        'gpu_execution_connected':False,'raw_utilization_evidence_registered':False,
        'completed_cpu_proof_retained_during_gpu_wait':True,'gpu_wait_backoff_seconds':[60,120,240,480,900],
        'unregistered_gpu_adapter_wait_exits_controller':True,'unregistered_gpu_adapter_ssh_polling':False,
        'same_training_run_id':RUN,'identity_sha256':IDENTITY,'model_math_settings_resource_caps_unchanged':True,
        'old_four_attempts_claims_costs_hold_records_unchanged':True,'normal_reader_failure_recovery_connected':False}


def validate_profile(root,path,pin):
    raw=read_pin(path,pin,32768);value=json.loads(raw)
    if raw!=canonical(value) or raw!=canonical(profile_value(root)):raise ValueError('dfine_safe_yield_profile_changed')
    for row in value.values():
        if type(row) is dict and set(row)=={'path','sha256'}:read_pin(Path(root)/row['path'],row['sha256'])
    for role,pin_ in (('cpu_contract',CONTRACT_SHA),('cpu_helper',CPU_HELPER_SHA),('cpu_parent',CPU_PARENT_SHA)):
        if type(pin_) is not str or value[role]['sha256']!=pin_:raise ValueError('dfine_safe_yield_cpu_recipe_unregistered')
    g=module(root,GUARD,value['guardian']['sha256'],'_safe_yield_registered_guard')
    if (g.SAFE_OBSERVATION_CONTRACT_SHA256,g.SAFE_OBSERVATION_HELPER_SHA256,g.SAFE_OBSERVATION_PARENT_SHA256)!=(CONTRACT_SHA,CPU_HELPER_SHA,CPU_PARENT_SHA):
        raise ValueError('dfine_safe_yield_guard_recipe_changed')
    historical(root)
    return value


def report_profile(value,path,pin):
    return {'profile_version':3,'profile':{'path':str(Path(path).absolute()),'sha256':pin},
        'core_sha256':CORE_SHA,'auditor_sha256':AUDITOR_SHA,'continuation_sha256':value['continuation']['sha256'],
        'wrapper_sha256':value['wrapper']['sha256'],'guardian_sha256':value['guardian']['sha256'],
        'guardian_physical_source':GUARD,'guardian_logical_remote_name':'lab_training_guard_v5.py',
        'historical_profile_sha256':PREVIOUS_PROFILE_SHA,'workflow_sha256':value['workflow']['sha256'],
        'coordinator_sha256':value['coordinator']['sha256'],'cpu_contract_sha256':value['cpu_contract']['sha256'],
        'cpu_helper_sha256':value['cpu_helper']['sha256'],'cpu_parent_sha256':value['cpu_parent']['sha256'],
        'cause_kind':'utilization_observation_unavailable','positive_resource_cause_observed':False,
        'gpu_execution_connected':False,'raw_utilization_evidence_registered':False,
        'unregistered_gpu_adapter_wait_exits_controller':True,'unregistered_gpu_adapter_ssh_polling':False,
        'gpu_admission_requires_resolved_usable_utilization':True,'normal_reader_failure_recovery_connected':False}


def predecessor(root,recovery,job,evidence):
    """Retain CPU+fresh GPU proof and exact last TRAIN claim independently."""
    cwd='/tmp/mnc-harness-1015/'+job;original=recovery['original_report'];guard=original['post_exit_audit']['receipt']
    pin=recovery['status'].get('admission') or {};gpu_raw=read_pin(pin['path'],pin['sha256'],1024**2)
    documents={'resource-yield-cpu-report.json':recovery['report_raw'],'resource-yield-original-report.json':recovery['original_raw'],
        'yield-source-registration.json':recovery['registration_raw'],'safe-yield-generation-contract.py':read_pin(Path(root)/CONTRACT,CONTRACT_SHA),
        'safe-yield-cpu-guard.py':read_pin(Path(root)/CPU_GUARD,CPU_GUARD_SHA),'safe-yield-gpu-admission.json':gpu_raw}
    local=lambda name:{'path':cwd+'/'+name,'sha256':digest(documents[name])}
    value={'schema_version':1,'purpose':PURPOSE,'training_run_id':original['training_run_id'],'chunk_index':original['chunk_index'],
        'original_job_id':original['job_id'],'expected_binding':evidence['binding'],'runtime_registration':evidence['registration'],
        'durable_checkpoint':recovery['durable_checkpoint'],'cpu_parent_report':local('resource-yield-cpu-report.json'),
        'original_report':local('resource-yield-original-report.json'),'source_registration':local('yield-source-registration.json'),
        'cpu_recovery_receipt':recovery['successor_intent']['cpu_receipt'],'gpu_admission_report':local('safe-yield-gpu-admission.json'),
        'original_claim':{k:guard['training_claim'][k] for k in ('path','sha256')},
        'original_approval':{'path':original['spec']['cwd']+'/training-approval.json','sha256':original['training_approval_sha256']},
        'cause_kind':'utilization_observation_unavailable','positive_resource_cause_observed':False,
        'positive_safety_observation_stop_observed':True}
    return value,documents


def patch_run_chunk(core_raw):
    """Reverse exactly to core1462; only owned runtime and new proof uploads."""
    if digest(core_raw)!=CORE_SHA:raise ValueError('dfine_safe_yield_core_changed')
    tree=ast.parse(core_raw);node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_chunk')
    original=ast.get_source_segment(core_raw.decode(),node);value=original
    pairs=[("    path=QA/(job+'.json');prior=None;prior_raw=None;recovery_uploads={}",
            "    path=QA/(job+'.json');prior=None;prior_raw=None;recovery_uploads={}\n    runtime_uploads=runtime_profile_documents(job)"),
        ("        if prior is not None:\n            prior_raw=canonical_bytes(prior)",
            "        runtime_uploads=unique_runtime_documents(recovery_uploads,runtime_uploads)\n        if prior is not None:\n            prior_raw=canonical_bytes(prior)"),
        ("readonly += [(row['path'],row['sha256']) for row in yield_recovery['receipt']['related_metadata_before']]",
            "readonly += [(row['path'],row['sha256']) for row in yield_recovery['receipt']['related_metadata_before']]\n                        if prior.get('purpose')=='"+PURPOSE+"':readonly += [(prior[k]['path'],prior[k]['sha256']) for k in ('original_claim','original_approval')]"),
        ("            readonly=tuple(dict(readonly).items())",
            "            readonly += [(cwd+'/'+name,hashlib.sha256(raw).hexdigest()) for name,raw in runtime_uploads.items()]\n            readonly=tuple(dict(readonly).items())"),
        ("            upload('spec.json',canonical_bytes(asdict(spec)))",
            "            for name,raw in runtime_uploads.items():upload(name,raw)\n            upload('spec.json',canonical_bytes(asdict(spec)))"),
        ("            selected=select_training_gpu(preflight,policy,evidence)",
            "            selected=select_training_gpu(preflight,policy,evidence)\n            verify_fresh_gpu_observation(preflight,policy,selected)")]
    for old,new in pairs:
        if value.count(old)!=1:raise ValueError('dfine_safe_yield_patch_shape_changed')
        value=value.replace(old,new,1)
    reversed_=value
    for old,new in reversed(pairs):reversed_=reversed_.replace(new,old,1)
    if ast.dump(ast.parse(reversed_))!=ast.dump(ast.parse(original)):raise ValueError('dfine_safe_yield_patch_ast_changed')
    return value
