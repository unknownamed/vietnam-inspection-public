"""Final LAB-return2520 to fixed full-FP32 D-FINE DEV175 parent.

Default invocation is inert; execution remains closed until final TRAIN and
this DEV source profile are registered. Earlier or named partials cannot enter.

Only the seven registered label-free batches are sent to the owned guardian.
Raw output bytes, their separate scoring projection, actual kernel/NVML cleanup
and a real trained checkpoint are required before the fixed exposed-DEV scorer.
No thresholds, labels, partitions or failed-attempt records are rewritten.
"""
import argparse
import base64
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import importlib
import importlib.util
import importlib.metadata
import json
import logging
import math
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import signal
import stat
import sys
import time
from types import ModuleType
from uuid import UUID, uuid4

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:sys.path.insert(0, str(PROJECT))
ROOT = '/tmp/mnc-harness-1015'
DEV_ROOT = ROOT + '/assets/dfine-dev175-v1'
FP32_ROOT = ROOT + '/assets/dfine-transaction-v6'
PYTHON = '/usr/bin/python3.10'
PYTHON_SHA = 'a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
CUDA_SHA = 'b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
CPU_CLIENT_SHA = '9be6208fda1d3e05112f413b969b083e0156ec00ea4a573f908576a6f7303eb8'
DEV_POINTER_SHA = '7679314ef2e6e96699e2ababfe48b35cd2fa1666c1380820244b1b4d3a775143'
DEV_RECEIPT_SHA = '08ce4472dfd196f6c21e798c506d273ab9e0fad32e986896e98f3d65438a45bc'
GUARD_SOURCE = PROJECT/'mnc_harness/lab_dfine_inference_guard_v7.py'
GUARD_SHA = None
WORKER_SHA = 'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
TRAIN_CLIENT = PROJECT/'tools/run-lab-dfine-train-v5.py'
TRAIN_CLIENT_SHA = '1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
TRAIN_GUARD_SHA = 'a021f7e168ed040a46326c43cd41b2b4ad31f27df5644a3938da5b2d410839d7'
TRAIN_WRAPPER = PROJECT/'tools/run-lab-dfine-train-return-v2.py'
TRAIN_WRAPPER_SHA = 'd3e63c2ea1b0b24dba401e103b50f1d7b75c7a04fc1c856a88c0e2e982e88c9d'
TRAIN_RUNTIME_PROFILE = PROJECT/'configs/dfine-lab-return-dev-v1.json'
TRAIN_RUNTIME_PROFILE_SHA = None
ADMISSION_SOURCE = PROJECT/'mnc_harness/dfine_lab_return_dev_admission.py'
PREDICTION_FRONTEND = PROJECT/'mnc_harness/adapters/dfine_lab_quiescent_prediction_worker.py'
PREDICTION_FRONTEND_SHA = 'dbed709d3eb74408fdfcf2d23f4523b867bd68c834545aa6f45c22df141fda13'
WARMUP_PARENT = PROJECT/'tools/run-lab-quiescent-cuda-smoke-v4.py'
WARMUP_PARENT_SHA = 'dec2771d90208af734a41a11243cb62fc93b07c020ba3494838f998fdce82ae8'
ADMISSION_SHA = '05324b1013d9b88f5022151f3da25571b877a07258398d18d107c4efa320f882'
TRAIN_POINTER = PROJECT/'qa-output/dfine-lab-training-v3/qualified-checkpoint.json'
QA = PROJECT/'qa-output/dfine-lab-dev-v6'
MAX_RESULT_BYTES = 64*1024**2
MAX_CHECKPOINT_BYTES = 2*1024**3
BRIDGE_SHA = 'c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'
PARENT_DEPENDENCY_REPORT = PROJECT/'qa-output/dfine-parent-dependencies.json'
PARENT_DEPENDENCY_REPORT_SHA = '93d624b1c411699c12acd1de77eb98c8aefb608dffcc3d9965aeae060d4360a9'
PARENT_PACKAGE_VERSIONS = {'paramiko':'4.0.0','bcrypt':'5.0.0','cffi':'2.1.1','cryptography':'50.0.2',
    'invoke':'3.0.3','pycparser':'3.11','pynacl':'1.6.2','pydantic':'2.14.1','pillow':'12.3.0'}
_SHA = re.compile(r'[0-9a-f]{64}\Z')
PRECISION = {'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
    'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
    'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.0}
ARTIFACT_LIMITS = {'request.json':128*1024,'inference-approval.json':128*1024,
    'guard-receipt.json':1024**2,'runtime-receipt.json':1024**2,'allocator-receipt.json':128*1024,
    'guardian-runtime-postexit.json':1024**2,'predictions.json':MAX_RESULT_BYTES}


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def digest(raw):return hashlib.sha256(raw).hexdigest()


def local_bytes(path,limit=4*1024**2,expected=None):
    path=Path(path);before=path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>limit
            or getattr(before,'st_file_attributes',0)&0x400):raise ValueError('dfine_dev_local_file_identity_invalid')
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
    with os.fdopen(fd,'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(limit+1);last=os.fstat(stream.fileno())
    key=lambda value:(value.st_dev,value.st_ino,value.st_nlink,value.st_size,value.st_mtime_ns)
    if (len(raw)>limit or any(key(value)!=key(before) for value in (first,last,path.lstat()))
            or expected is not None and digest(raw)!=expected):raise ValueError('dfine_dev_local_bytes_changed')
    return raw


def file_digest(path,limit=MAX_CHECKPOINT_BYTES):
    """Bounded memory raw SHA for weights/checkpoints; never deserialize."""
    path=Path(path);before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>limit or getattr(before,'st_file_attributes',0)&0x400:
        raise ValueError('dfine_dev_local_file_identity_invalid')
    key=lambda v:(v.st_dev,v.st_ino,v.st_nlink,v.st_size,v.st_mtime_ns)
    value=hashlib.sha256();done=0
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
    with os.fdopen(fd,'rb') as stream:
        if key(os.fstat(stream.fileno()))!=key(before):raise ValueError('dfine_dev_local_bytes_changed')
        while True:
            raw=stream.read(256*1024)
            if not raw:break
            value.update(raw);done+=len(raw)
            if done>limit:raise ValueError('dfine_dev_local_bytes_changed')
        if any(key(v)!=key(before) for v in (os.fstat(stream.fileno()),path.lstat())):raise ValueError('dfine_dev_local_bytes_changed')
    return value.hexdigest()


def parse(raw):
    def pairs(rows):
        value={}
        for key,item in rows:
            if key in value:raise ValueError('dfine_dev_duplicate_json_key')
            value[key]=item
        return value
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('dfine_dev_nonfinite_json')))


def read(path,limit=4*1024**2,expected=None):return parse(local_bytes(path,limit,expected))


def frozen_module(path,expected,name):
    if expected is None:raise ValueError('dfine_dev_source_not_registered')
    raw=local_bytes(path,2*1024**2,expected)
    module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(raw,str(path),'exec'),module.__dict__)
    return module


def cuda_module():return frozen_module(PROJECT/'tools/run-lab-cuda-smoke.py',CUDA_SHA,'_dfine_dev_fixed_cuda')


def dependency_preflight():
    """Import only the proven non-ML parent dependencies before any SSH work."""
    from urllib.parse import urlsplit
    environment=(PROJECT/'.venv').resolve();site=environment/'Lib/site-packages'
    if (Path(sys.prefix).resolve()!=environment or Path(sys.executable).resolve()!=environment/'Scripts/python.exe'
            or any(name in sys.modules for name in ('torch','torchvision','transformers'))):
        raise ValueError('dfine_dev_non_ml_parent_environment_required')
    report=read(PARENT_DEPENDENCY_REPORT,256*1024,PARENT_DEPENDENCY_REPORT_SHA)
    rows=report.get('packages') or []
    expected={k:v for k,v in PARENT_PACKAGE_VERSIONS.items() if k not in ('pydantic','pillow')}
    if (type(report.get('schema_version')) is not int or report['schema_version']!=1
            or report.get('state')!='installed_official_wheels_and_metadata_verified'
            or len(rows)!=7 or {row.get('name'):row.get('version') for row in rows}!=expected
            or report.get('existing_parent_dependencies')!={'pydantic':'2.14.1','pillow':'12.3.0'}
            or report.get('torch_imported') is not False or report.get('ml_or_ssh_executed') is not False
            or Path(report.get('install_report_path',''))!=PROJECT/'qa-output/dfine-parent-ssh-install.json'
            or file_digest(PROJECT/'qa-output/dfine-parent-ssh-install.json')!=report.get('install_report_sha256')
            or file_digest(PROJECT/'requirements/dfine-parent-ssh.lock.txt')!=report.get('ssh_lock_sha256')):
        raise ValueError('dfine_dev_parent_dependency_provenance_changed')
    for row in rows:
        url=urlsplit(row['wheel_url'])
        if (url.scheme!='https' or url.hostname!='files.pythonhosted.org' or url.query or url.fragment
                or not _SHA.fullmatch(row.get('wheel_sha256',''))):raise ValueError('dfine_dev_official_parent_wheel_pin_required')
    versions={name:importlib.metadata.version(name) for name in PARENT_PACKAGE_VERSIONS}
    if versions!=PARENT_PACKAGE_VERSIONS:raise ValueError('dfine_dev_parent_dependency_version_changed')
    origins={}
    for name in ('paramiko','bcrypt','cffi','cryptography','invoke','pycparser','nacl','pydantic','PIL.Image'):
        module=importlib.import_module(name);path=Path(module.__file__).resolve()
        if not path.is_relative_to(site):raise ValueError('dfine_dev_parent_dependency_origin_changed')
        origins[name]={'path':str(path),'sha256':file_digest(path)}
    if file_digest(PROJECT/'mnc_harness/dfine_evaluation.py')!=BRIDGE_SHA:raise ValueError('dfine_dev_frozen_scorer_changed')
    for name in ('mnc_harness.dfine_evaluation','mnc_harness.development_data'):importlib.import_module(name)
    if any(name in sys.modules for name in ('torch','torchvision','transformers')):
        raise ValueError('dfine_dev_parent_dependency_imported_ml')
    return {'state':'parent_non_ml_dependencies_verified','provenance_sha256':PARENT_DEPENDENCY_REPORT_SHA,
        'versions':versions,'origins':origins,'interpreter':str(Path(sys.executable).resolve()),
        'ssh_or_ml_executed':False,'frozen_scorer_sha256':BRIDGE_SHA}


def guard_module():
    module=frozen_module(GUARD_SOURCE,GUARD_SHA,'_dfine_dev_fixed_guard')
    if (TRAIN_CLIENT_SHA is None or TRAIN_GUARD_SHA is None
            or module.INFERENCE_TRAIN_CLIENT_SHA256!=TRAIN_CLIENT_SHA or module.TRAINING_GUARD_SHA256!=TRAIN_GUARD_SHA
            or module.TRAINING_RUNTIME_PROFILE_SHA256!=TRAIN_RUNTIME_PROFILE_SHA
            or module.TRAINING_WRAPPER_SHA256!=TRAIN_WRAPPER_SHA
            or module.INFERENCE_WORKER_SHA256!=WORKER_SHA or PREDICTION_FRONTEND_SHA is None
            or module.QUIESCENCE_FRONTEND_SHA256!=PREDICTION_FRONTEND_SHA):
        raise ValueError('dfine_dev_training_profile_not_registered')
    return module


def retained_report(pointer,original_root,*,pointer_sha=None):
    value=read(pointer,4*1024**2,pointer_sha)
    original=Path(value.get('original_report_path') or (Path(original_root)/(value['job_id']+'.json')))
    if not original.is_absolute() or not original.is_relative_to(Path(original_root)):
        raise ValueError('dfine_dev_original_report_outside_fixed_root')
    raw=local_bytes(original,4*1024**2,value.get('original_report_sha256'))
    if parse(raw)!={k:v for k,v in value.items() if k not in ('original_report_path','original_report_sha256')}:
        raise ValueError('dfine_dev_original_report_changed')
    return parse(raw),{'path':str(original),'sha256':digest(raw)}


def dev_evidence():
    """Verify the actual retained 1ed CPU result, before pending training gates."""
    report,original=retained_report(PROJECT/'qa-output/dfine-dev-input-upload/verification-success.json',
        PROJECT/'qa-output/lab-guard',pointer_sha=DEV_POINTER_SHA)
    source=PROJECT/'qa-output/lab-guard/00000000-0000-4000-8000-81c18eedebdc-source/check-lab-guardian.py'
    raw=local_bytes(source,1024**2,CPU_CLIENT_SHA)
    module=ModuleType('_dfine_dev_completed_cpu_parent');module.__file__=str(PROJECT/'tools/check-lab-guardian.py')
    exec(compile(raw,str(source),'exec'),module.__dict__)
    if not module.validate_dev_input_completion(report):raise ValueError('dfine_dev_actual_dev_inventory_required')
    published=report['post_exit_audit']['dev_input_verification_receipt']
    if digest(canonical(published))!=DEV_RECEIPT_SHA:raise ValueError('dfine_dev_actual_published_receipt_changed')
    plan_path=PROJECT/'runtime/dfine-development/dev175-v1/transfer-plan.json'
    plan=read(plan_path,1024**2,module.DEV_PLAN_SHA)
    registry=read(PROJECT/'runtime/dfine-development/dev175-v1/dev-inputs.json',128*1024,
        '1a1e8974d2aeca647fab9a32fb8d5c641cfc865bc0690fdd65e26ad932010c2c')
    policy=read(PROJECT/'runtime/dfine-development/dev175-v1/inference-policy.json',32768,
        '0c7146f6d1a57df498e6d0037deb179f884efcceccb29cac847879f997251f66')
    return {'report':report,'original':original,'published':published,'plan':plan,'registry':registry,'policy':policy}


def admission_module():return frozen_module(ADMISSION_SOURCE,ADMISSION_SHA,'_dfine_final_return_admission')


def verify_fixed_inputs(admission):
    for relative,expected in (('mnc_harness/dfine_evaluation.py',admission.SCORER_SHA),
            ('configs/data/solidair-surface-v1.manifest.json',admission.DATASET_SHA),
            ('configs/comparison/common-clean-dev.json',admission.COHORT_SHA),
            ('runtime/dfine-development/dev175-v1/inference-policy.json',admission.POLICY_SHA)):
        local_bytes(PROJECT/relative,4*1024**2,expected)


def parent_evidence(epoch=None):
    """Frozen full return-chain replay; current registry is execution-only under locks."""
    if epoch is not None:raise ValueError('dfine_dev_complete_latest_only')
    if TRAIN_RUNTIME_PROFILE_SHA is None:raise ValueError('dfine_dev_actual_final_return_unregistered')
    admission=admission_module();profile=admission.registration(read(TRAIN_RUNTIME_PROFILE,65536,TRAIN_RUNTIME_PROFILE_SHA))
    verify_fixed_inputs(admission)
    wrapper=frozen_module(TRAIN_WRAPPER,TRAIN_WRAPPER_SHA,'_dfine_dev_completed_return_wrapper');p=wrapper.prepare()
    raw=local_bytes(PROJECT/profile['training_report']['path'],8*1024**2,profile['training_report']['sha256']);report=parse(raw)
    proof=wrapper.validate_success(report,context=p)
    ledger_path=PROJECT/profile['training_ledger']['path'];ledger_raw=local_bytes(ledger_path,2*1024**2,profile['training_ledger']['sha256']);ledger=parse(ledger_raw)
    cp=admission.validate_frozen_proof(profile,report,ledger,proof,report_sha256=digest(raw),ledger_sha256=digest(ledger_raw))
    train=p['core'];tg=p['guard'];spec=train.reconstruct_spec(report['spec'],tg);guard=guard_module()
    if (spec.guardian_sha256!=TRAIN_GUARD_SHA or report.get('source_pins',{}).get(str(TRAIN_CLIENT))!=TRAIN_CLIENT_SHA
            or spec.command.entrypoint!=guard.INFERENCE_ENTRYPOINT or spec.command.entrypoint_sha256!=WORKER_SHA):
        raise ValueError('dfine_dev_actual_final_source_or_worker_changed')
    guard.verify_fp32_metadata(cp)
    trained={'report':report,'spec':spec,'checkpoint':cp,'original_latest':cp,'context':p['context'],
        'binding':report['expected_binding'],'registration':asdict(spec.command.runtime_registration),'gpu_uuid':spec.gpu_uuid,
        'original':{'path':str(PROJECT/profile['training_report']['path']),'sha256':digest(raw)},'original_raw':raw,
        'training_ledger':ledger,'training_ledger_raw':ledger_raw,'training_ledger_path':ledger_path,
        'selection':{'kind':'registered_latest','epoch':None,'training_run_id':ledger['training_run_id'],
            'source_training_job_id':report['job_id'],'source_chunk_index':report['chunk_index'],
            'source_report_sha256':digest(raw),'training_identity_sha256':ledger['identity_sha256']}}
    return {'dev':dev_evidence(),'trained':trained,'train':train,'guard':guard,'cuda':cuda_module(),
        'return_wrapper':wrapper,'return_context':p,'return_profile':profile,'admission':admission}


def selected_publication_row(trained,field):
    audit=trained['report']['post_exit_audit'];pin=trained['checkpoint'][field]
    rows=[audit.get('checkpoint_'+key) for key in ('pointer','commit','receipt')]+list(audit.get('checkpoint_related_metadata') or [])
    matches=[row for row in rows if type(row) is dict and row.get('path')==pin['path']]
    if not matches or any(row!=matches[0] for row in matches) or matches[0].get('sha256')!=pin['sha256']:
        raise ValueError('dfine_dev_named_actual_metadata_required')
    return matches[0]


def write_new(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if local_bytes(path,max(len(raw),1))!=raw:raise ValueError('dfine_dev_existing_artifact_preserved')
        return
    with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())


def scoring_projection(raw,checkpoint_sha):
    value=parse(raw)
    if type(value) is not dict or any(type(value.get(k)) is not type(v) or value[k]!=v for k,v in PRECISION.items()):
        raise ValueError('dfine_dev_full_fp32_output_required')
    result={key:item for key,item in value.items() if key not in PRECISION}
    if result.get('checkpoint_sha256')!=checkpoint_sha:raise ValueError('dfine_dev_output_checkpoint_changed')
    return canonical(result)


def reconstruct_spec(value,guard):
    data=dict(value);command=dict(data.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(row) for row in command['readonly_file_pins'])
    command['runtime_registration']=guard.LinuxRuntimeRegistration(**command['runtime_registration'])
    command['inference_approval_pin']=tuple(command['inference_approval_pin'])
    if command.get('quiescence_profile_pin') is not None:command['quiescence_profile_pin']=tuple(command['quiescence_profile_pin'])
    spec=guard.JobSpec(**{**data,'policy':guard.GuardPolicy(**data['policy'])},command=guard.ReviewedCommand(**command))
    if (spec.own_uid!=1015 or spec.approved_root!=ROOT or spec.cwd!=ROOT+'/'+spec.job_id
            or spec.guardian_path!=spec.cwd+'/lab_dfine_inference_guard_v7.py' or spec.guardian_sha256!=GUARD_SHA
            or spec.command.python_executable!=PYTHON or spec.command.python_sha256!=PYTHON_SHA
            or spec.command.entrypoint!=guard.INFERENCE_ENTRYPOINT or spec.command.entrypoint_sha256!=guard.INFERENCE_WORKER_SHA256
            or spec.command.inference_scope!=guard.INFERENCE_SCOPE
            or spec.policy!=guard.shared_dfine_dev_inference_policy(shared_authorized_ref=spec.policy.shared_authorized_ref)):
        raise ValueError('dfine_dev_owned_spec_changed')
    return spec


def finite_gap(value,maximum):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=maximum


def control_from_json(guard,value):
    row=dict(value);row['members']=tuple(row['members'])
    row['cpu_affinities']=tuple((pid,tuple(cores)) for pid,cores in row['cpu_affinities'])
    row['nice_values']=tuple(tuple(pair) for pair in row['nice_values'])
    row['member_identities']=tuple(guard.ProcessIdentity(**item) for item in row.get('member_identities',()))
    row['retired_members']=tuple(row.get('retired_members',()))
    return guard.CgroupEvidence(**row)


def verify_batch(report,folder,*,guard=None,cuda=None):
    """Strict trusted receipt verifier; copied booleans alone cannot qualify."""
    guard=guard or guard_module();cuda=cuda or cuda_module();folder=Path(folder)
    if report.get('parent_dependency_preflight')!=dependency_preflight():
        raise ValueError('dfine_dev_actual_parent_dependencies_required')
    if folder.name!=report.get('job_id') or str(UUID(folder.name))!=folder.name:raise ValueError('dfine_dev_owned_batch_folder_required')
    spec=reconstruct_spec(report['spec'],guard);audit=report.get('post_exit_audit') or {};receipt=audit.get('receipt') or {}
    if (report.get('state')!='batch_output_and_cleanup_verified' or type(report.get('exit_code')) is not int or report['exit_code']!=0
            or report.get('execution_attempted') is not True or report.get('ssh_connection_closed') is not True
            or report.get('cleanup_verified') is not True or receipt.get('state')!='worker_succeeded'
            or type(receipt.get('worker_exit_code')) is not int or receipt['worker_exit_code']!=0
            or type(receipt.get('remaining_worker_processes')) is not int or receipt['remaining_worker_processes']!=0
            or type(receipt.get('remaining_owned_gpu_processes')) is not int or receipt['remaining_owned_gpu_processes']!=0
            or receipt.get('guardian_sha256')!=GUARD_SHA or receipt.get('policy_sha256')!=spec.policy.fingerprint
            or cuda.evaluate_cleanup(audit,spec).get('cleanup_verified') is not True):raise ValueError('dfine_dev_actual_successful_exit_required')
    guard._prior_cleanup(report,job=spec.job_id,gpu_uuid=spec.gpu_uuid,guardian_sha256=GUARD_SHA)
    verify_prediction_pacing(report,spec)
    artifacts=report.get('artifacts') or {};raws={}
    if set(artifacts)!=set(ARTIFACT_LIMITS):raise ValueError('dfine_dev_exact_artifact_readback_required')
    for name,limit in ARTIFACT_LIMITS.items():
        pin=artifacts[name]
        if pin.get('path')!=spec.cwd+'/'+name or type(pin.get('bytes')) is not int or not 0<pin['bytes']<=limit:
            raise ValueError('dfine_dev_actual_artifact_path_changed')
        raws[name]=local_bytes(folder/name,limit,pin.get('sha256'))
        if len(raws[name])!=pin['bytes']:raise ValueError('dfine_dev_actual_artifact_bytes_changed')
    if parse(raws['guard-receipt.json'])!=receipt or parse(raws['runtime-receipt.json'])!=audit.get('runtime_receipt'):
        raise ValueError('dfine_dev_raw_runtime_or_guard_receipt_changed')
    approval=parse(raws['inference-approval.json']);request=parse(raws['request.json'])
    documents=report.get('metadata_artifacts') or {}
    def pinned_json(ignored,pin):
        if dict(spec.command.readonly_file_pins).get(pin['path'])!=pin['sha256']:raise ValueError('dfine_dev_metadata_not_readonly_pinned')
        row=documents.get(pin['path'])
        if type(row) is not dict or row.get('sha256')!=pin['sha256']:raise ValueError('dfine_dev_metadata_receipt_missing')
        path=folder/row['local_name']
        if path.parent!=folder/'metadata':raise ValueError('dfine_dev_metadata_outside_owned_folder')
        return read(path,2*1024**2,pin['sha256'])
    def pinned_source(ignored,pin):
        if pin!={'path':spec.cwd+'/return-dev-admission.py','sha256':ADMISSION_SHA}:
            raise ValueError('dfine_dev_exact_admission_source_required')
        if dict(spec.command.readonly_file_pins).get(pin['path'])!=pin['sha256']:raise ValueError('dfine_dev_metadata_not_readonly_pinned')
        row=documents.get(pin['path'])
        if type(row) is not dict or row.get('sha256')!=pin['sha256']:raise ValueError('dfine_dev_metadata_receipt_missing')
        path=folder/row['local_name']
        if path.parent!=folder/'metadata':raise ValueError('dfine_dev_metadata_outside_owned_folder')
        return local_bytes(path,65536,pin['sha256'])
    pinned_json.readonly_source_bytes=pinned_source
    guard.validate_inference_approval(spec,read_json=pinned_json)
    if (approval.get('evaluation_run_id')!=report.get('evaluation_run_id') or approval['request']['sha256']!=digest(raws['request.json'])
            or digest(raws['inference-approval.json'])!=spec.command.inference_approval_pin[1]
            or receipt.get('inference_approval_sha256')!=spec.command.inference_approval_pin[1]
            or receipt.get('evaluation_run_id')!=approval['evaluation_run_id'] or receipt.get('batch_index')!=approval['batch_index']
            or receipt.get('checkpoint_selection')!=approval.get('checkpoint_selection')
            or approval['checkpoint']['sha256']!=report.get('checkpoint_sha256')):raise ValueError('dfine_dev_request_checkpoint_binding_changed')
    for role,path in (('guardian',spec.guardian_path),('worker',spec.command.entrypoint)):
        if dict(report.get('source_pins') or {}).get(path)!=(spec.guardian_sha256 if role=='guardian' else spec.command.entrypoint_sha256):
            raise ValueError('dfine_dev_registered_execution_source_missing')
    projection=scoring_projection(raws['predictions.json'],approval['checkpoint']['sha256'])
    if local_bytes(folder/'predictions-scoring-projection.json',MAX_RESULT_BYTES)!=projection:
        raise ValueError('dfine_dev_scoring_projection_changed')
    from mnc_harness.dfine_evaluation import predictions_from_dfine_result
    policy=pinned_json(spec,approval['inference_policy'])
    predictions_from_dfine_result(parse(projection),request,policy)
    post=parse(raws['guardian-runtime-postexit.json']);runtime=parse(raws['runtime-receipt.json'])
    if runtime.get('post_entrypoint_cuda_queries_performed') is not False:raise ValueError('dfine_dev_no_CUDA_after_finished_marker_required')
    post_pin=receipt.get('dfine_inference_runtime_postexit') or {};registration=asdict(spec.command.runtime_registration)
    if (receipt.get('dfine_inference_runtime_postexit_verified') is not True or receipt.get('inference_scope')!=guard.INFERENCE_SCOPE
            or post_pin!={'path':spec.cwd+'/guardian-runtime-postexit.json','sha256':digest(raws['guardian-runtime-postexit.json'])}
            or post.get('state')!='dfine_inference_runtime_postexit_verified' or post.get('job_id')!=spec.job_id
            or post.get('guardian_sha256')!=GUARD_SHA or post.get('registration')!=registration
            or post.get('gpu_work_continued') is not False or type(post.get('monitor_checks')) is not int or post['monitor_checks']<=0
            or not finite_gap(post.get('observed_max_monitor_gap_seconds'),.5)
            or runtime.get('state')!='dfine_inference_worker_complete_pending_guardian_postexit'
            or runtime.get('registration')!=registration or runtime.get('tree_verification')!='full_exact_inventory_and_sha256'
            or runtime.get('file_count')!=registration['file_count'] or runtime.get('site_bytes')!=registration['site_bytes']
            or any(runtime.get(key) is not value for key,value in {'isolated':True,'no_site':True,'dont_write_bytecode':True,
                'pth_executed':False,'cuda_allocator_bootstrap_verified':True,'package_code_imported':True}.items())
            or runtime.get('torch_backend')!='cuda' or runtime.get('torch_version')!=registration['torch_version']
            or runtime.get('torch_cuda_version')!=registration['torch_cuda_version']
            or runtime.get('loaded_package_origins',{}).get('torch')!=registration['root']+'/site/torch/__init__.py'
            or any(not path.startswith(registration['root']+'/site/') for path in runtime.get('loaded_package_origins',{}).values())):
        raise ValueError('dfine_dev_actual_runtime_prepost_verification_required')
    allocator=parse(raws['allocator-receipt.json'])
    total=allocator.get('total_device_bytes')
    if (allocator.get('gpu_uuid')!=spec.gpu_uuid or allocator.get('runtime_registration')!=registration
            or allocator.get('inference_scope')!=guard.INFERENCE_SCOPE or allocator.get('backend')!='pytorch_caching_allocator'
            or type(total) is not int or total<=0 or type(allocator.get('fraction')) is not float
            or allocator['fraction']!=min(spec.policy.gpu_fraction,spec.policy.gpu_budget_mib*1024**2/total)
            or allocator.get('allocator_budget_bytes')!=spec.policy.gpu_budget_mib*1024**2):raise ValueError('dfine_dev_actual_allocator_evidence_required')
    initial=control_from_json(guard,receipt['kernel_control_initial']);last=control_from_json(guard,post['kernel_control_last'])
    for control in (initial,last):
        if guard._control_reasons(control,spec.policy,now=control.observed_monotonic,expected_unit=spec.unit,
                expected_main_pid=receipt['guardian']['pid']):raise ValueError('dfine_dev_actual_kernel_limits_required')
    admission=receipt.get('admission') or {};live=receipt.get('live_kernel_monitor') or {}
    if (admission.get('admitted') is not True or admission.get('policy_sha256')!=spec.policy.fingerprint
            or admission.get('cgroup_readback_sha256')!=initial.readback_sha256 or admission.get('gpu_uuid')!=spec.gpu_uuid
            or last.members!=(receipt['guardian']['pid'],)
            or type(live.get('checks')) is not int or live['checks']<=0 or not finite_gap(live.get('observed_max_gap_seconds'),.5)
            or report.get('artifact_readback',{}).get('unit_inactive_before_read') is not True
            or report.get('artifact_readback',{}).get('source_pins_unchanged') is not True
            or report.get('artifact_readback',{}).get('io_priority_idle_verified') is not True
            or type(report.get('artifact_readback',{}).get('host_pressure_checks')) is not int
            or report['artifact_readback']['host_pressure_checks']<=0
            or not finite_gap(report.get('artifact_readback',{}).get('observed_host_pressure_max_gap_seconds'),2)):
        raise ValueError('dfine_dev_kernel_or_artifact_monitor_unverified')
    return spec,approval


def artifact_readback_source(cuda):
    """Fixed owned files only; initial/final external audit remains independent."""
    return cuda.COMMON + r'''
import base64,signal,subprocess,math
signal.alarm(55)
module=load_guard();folder=pathlib.Path(c['cwd']);directory(folder)
os.environ['XDG_RUNTIME_DIR']='/run/user/1015';os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path=/run/user/1015/bus'
shown=subprocess.run(['/usr/bin/systemctl','--user','show',c['unit'],'--property=ActiveState,LoadState'],
 stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=3)
fields=dict(line.split('=',1) for line in shown.stdout.splitlines() if '=' in line)
if fields.get('ActiveState') not in ('inactive','failed') or fields.get('LoadState') not in ('loaded','not-found','masked'):
    raise ValueError('owned_dev_unit_still_active')
if io_get!=(3<<13):raise ValueError('owned_dev_idle_io_unverified')
last=None;maximum=0.;checks=0;deadline=time.monotonic()+48
def pressure():
    global last,maximum,checks
    now=time.monotonic()
    if last is not None:maximum=max(maximum,now-last)
    if maximum>2 or now>deadline:raise ValueError('owned_dev_readback_deadline_or_gap')
    last=now;checks+=1
    memory=dict((line.split(':',1)[0],line.split(':',1)[1].strip()) for line in pathlib.Path('/proc/meminfo').read_text().splitlines())
    full=next(line for line in pathlib.Path('/proc/pressure/memory').read_text().splitlines() if line.startswith('full '))
    avg=float(dict(part.split('=',1) for part in full.split()[1:])['avg10'])
    if not math.isfinite(avg) or avg>.5 or int(memory['MemAvailable'].split()[0])*1024<32*1024**3:
        raise ValueError('owned_dev_ours_stop_first_host_pressure')
limits={'request.json':131072,'inference-approval.json':131072,'guard-receipt.json':1048576,
 'runtime-receipt.json':1048576,'allocator-receipt.json':131072,'guardian-runtime-postexit.json':1048576,
 'predictions.json':64*1024**2}
artifacts={};key=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def regular(path):
    value=path.lstat()
    if not stat.S_ISREG(value.st_mode) or value.st_uid!=1015 or value.st_nlink!=1 or stat.S_IMODE(value.st_mode)!=0o600:
        raise ValueError('owned_dev_regular_private_file_required')
    return value
for name,limit in limits.items():
    pressure();path=folder/name;before=regular(path)
    if not 0<before.st_size<=limit:raise ValueError('owned_dev_artifact_limit')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK);parts=[];done=0;started=time.monotonic()
    with os.fdopen(fd,'rb') as stream:
        if key(before)!=key(os.fstat(stream.fileno())):raise ValueError('owned_dev_artifact_identity')
        os.posix_fadvise(stream.fileno(),0,0,os.POSIX_FADV_SEQUENTIAL)
        while True:
            pressure();block=stream.read(min(1024**2,limit+1-done))
            if not block:break
            parts.append(block);offset=done;done+=len(block)
            if done>limit:raise ValueError('owned_dev_artifact_grew')
            os.posix_fadvise(stream.fileno(),offset,len(block),os.POSIX_FADV_DONTNEED)
            delay=done/(64*1024**2)-(time.monotonic()-started)
            if delay>0:time.sleep(delay)
        if any(key(value)!=key(before) for value in (os.fstat(stream.fileno()),regular(path))):raise ValueError('owned_dev_artifact_changed')
    raw=b''.join(parts)
    artifacts[name]={'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'base64':base64.b64encode(raw).decode('ascii')}
pressure()
print(json.dumps({'artifacts':artifacts,'unit_inactive_before_read':True,'io_priority_idle_verified':True,
 'bytes_per_second_limit':64*1024**2,'observed_host_pressure_max_gap_seconds':maximum,'host_pressure_checks':checks,
 'source_pins_unchanged':source_pins(),'model_imported':False,'gpu_used':False}))
signal.alarm(0)
'''


def post_constants(spec):
    cuda=cuda_module();value=cuda.audit_constants(spec)
    # The guardian verifies every image, source, weight and trained checkpoint
    # before and after execution under live kernel/lease/pressure monitoring.
    # The external metadata helper never repeats that bulk scan outside its unit.
    bulk={path for path,sha in spec.command.readonly_file_pins if
        path.endswith(('.pth','.image')) or '/source/' in path}
    value['bulk_input_pins_verified_by_guardian']=[row for row in value['pins'] if row[0] in bulk]
    value['pins']=[row for row in value['pins'] if row[0] not in bulk]
    return value


def collect_artifacts(client,spec,folder):
    cuda=cuda_module();constants=post_constants(spec)
    before=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=15,limit=2*1024**2)
    if before.get('unit_inactive') is not True:raise ValueError('dfine_dev_owned_unit_still_active')
    collected=cuda.remote_json(client,artifact_readback_source(cuda),constants,timeout=60,limit=96*1024**2)
    if (set(collected.get('artifacts',{}))!=set(ARTIFACT_LIMITS) or collected.get('source_pins_unchanged') is not True
            or collected.get('io_priority_idle_verified') is not True):raise ValueError('dfine_dev_owned_artifact_readback_unverified')
    pins={}
    for name,limit in ARTIFACT_LIMITS.items():
        row=collected['artifacts'][name];raw=base64.b64decode(row['base64'],validate=True)
        if (row.get('path')!=spec.cwd+'/'+name or len(raw)!=row.get('bytes') or not 0<len(raw)<=limit
                or digest(raw)!=row.get('sha256')):raise ValueError('dfine_dev_owned_readback_bytes_changed')
        write_new(Path(folder)/name,raw);pins[name]={k:row[k] for k in ('path','sha256','bytes')}
    # Fresh real proc/unit/NVML observations AFTER all bytes have been read.
    audit=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2)
    if parse(local_bytes(Path(folder)/'guard-receipt.json',1024**2))!=audit.get('receipt'):
        raise ValueError('dfine_dev_guard_receipt_changed_after_readback')
    collected.pop('artifacts')
    audit['bulk_input_pins_verified_by_guardian']=constants['bulk_input_pins_verified_by_guardian']
    return audit,pins,collected


HOST_READBACK = r'''
import os,stat,pathlib,json,math,re
os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:4]);os.nice(max(0,19-os.getpriority(os.PRIO_PROCESS,0)))
if os.getuid()!=1015:raise ValueError('owned_dev_uid_changed')
path=pathlib.Path(c['path']);root=pathlib.Path('/tmp/mnc-harness-1015')
if (path.parent.parent.parent.parent!=root or path.parent.name!='checkpoints' or path.parent.parent.name!='training'
 or re.fullmatch(r'checkpoint-u[0-9]{8}-[0-9a-f]{32}\.pth',path.name) is None):raise ValueError('owned_dev_checkpoint_path_invalid')
from uuid import UUID
if str(UUID(path.parent.parent.parent.name))!=path.parent.parent.parent.name:raise ValueError('owned_dev_checkpoint_uuid_invalid')
for parent in (root,path.parent.parent.parent,path.parent.parent,path.parent):
 st=parent.lstat()
 if not stat.S_ISDIR(st.st_mode) or st.st_uid!=1015 or stat.S_IMODE(st.st_mode)!=0o700:raise ValueError('owned_dev_checkpoint_parent_invalid')
st=path.lstat()
if not stat.S_ISREG(st.st_mode) or st.st_uid!=1015 or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600 or st.st_size!=c['bytes']:
 raise ValueError('owned_dev_checkpoint_identity_invalid')
memory=dict((line.split(':',1)[0],line.split(':',1)[1].strip()) for line in pathlib.Path('/proc/meminfo').read_text().splitlines())
full=next(line for line in pathlib.Path('/proc/pressure/memory').read_text().splitlines() if line.startswith('full '))
avg=float(dict(part.split('=',1) for part in full.split()[1:])['avg10'])
if not math.isfinite(avg) or avg>.5 or int(memory['MemAvailable'].split()[0])*1024<32*1024**3:raise ValueError('owned_dev_download_host_pressure')
print(json.dumps({'key':[st.st_dev,st.st_ino,st.st_uid,st.st_mode,st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns],
 'host_memory_reserve_verified':True,'path':str(path),'bytes':st.st_size,'model_imported':False,'gpu_used':False}))
'''


def download_checkpoint(client,checkpoint,destination):
    """Actual bytes once, no Torch load; preserve interrupted partial files."""
    cuda=cuda_module();destination=Path(destination)
    if destination.exists():
        if file_digest(destination)!=checkpoint['sha256']:
            raise ValueError('dfine_dev_existing_local_checkpoint_changed')
        return
    if type(checkpoint.get('bytes')) is not int or not 0<checkpoint['bytes']<=MAX_CHECKPOINT_BYTES:
        raise ValueError('dfine_dev_checkpoint_size_invalid')
    constants={'path':checkpoint['path'],'bytes':checkpoint['bytes']}
    before=cuda.remote_json(client,HOST_READBACK,constants)
    destination.parent.mkdir(parents=True,exist_ok=True);partial=destination.with_suffix('.pth.partial')
    sftp=stream=None;done=0;started=time.monotonic();last_check=started;hasher=hashlib.sha256()
    try:
        sftp=client.open_sftp();stream=sftp.file(checkpoint['path'],'rb');stream.settimeout(1.5)
        with partial.open('xb') as output:
            while done<checkpoint['bytes']:
                now=time.monotonic()
                if now-last_check>2:raise ValueError('dfine_dev_download_pressure_readback_stale')
                if now-last_check>=1:
                    if cuda.remote_json(client,HOST_READBACK,constants)['key']!=before['key']:raise ValueError('dfine_dev_download_source_changed')
                    last_check=time.monotonic()
                    if last_check-now>2:raise ValueError('dfine_dev_download_pressure_readback_stale')
                if shutil.disk_usage(destination.parent).free<16*1024**3+checkpoint['bytes']-done:
                    raise ValueError('dfine_dev_local_disk_reserve_required')
                size=min(256*1024,checkpoint['bytes']-done)
                delay=(done+size)/(8*1024**2)-(time.monotonic()-started)
                if delay>0:time.sleep(delay)
                block=stream.read(size)
                if time.monotonic()-last_check>2:raise ValueError('dfine_dev_download_pressure_readback_stale')
                if not block or len(block)>size:raise ValueError('dfine_dev_checkpoint_transfer_incomplete')
                output.write(block);hasher.update(block);done+=len(block)
            if stream.read(1):raise ValueError('dfine_dev_checkpoint_transfer_grew')
            output.flush();os.fsync(output.fileno())
        if (hasher.hexdigest()!=checkpoint['sha256'] or done!=checkpoint['bytes']
                or cuda.remote_json(client,HOST_READBACK,constants)['key']!=before['key']):
            raise ValueError('dfine_dev_checkpoint_download_sha256_changed')
        os.link(partial,destination);partial.unlink()
    finally:
        if stream is not None:stream.close()
        if sftp is not None:sftp.close()


def checkpoint_model_path(context,folder):
    """Preserve immutable generation basename for the unchanged fixed scorer."""
    trained=context['trained'];checkpoint=trained['checkpoint'];remote=PurePosixPath(checkpoint['path'])
    job=trained['report']['job_id']
    if (str(UUID(job))!=job or remote.parent!=PurePosixPath(ROOT)/job/'training'/'checkpoints'
            or re.fullmatch(r'checkpoint-u[0-9]{8}-[0-9a-f]{32}\.pth',remote.name) is None
            or type(checkpoint.get('updates')) is not int or not 0<checkpoint['updates']<=2520
            or remote.name.split('-')[1]!='u%08d'%checkpoint['updates']
            or checkpoint['receipt']['path']!=str(remote.with_suffix('.receipt.json'))
            or checkpoint.get('checkpoint_protocol')!='immutable_generation_commit_pointer_v1'):
        raise ValueError('dfine_dev_published_generation_path_required')
    return Path(folder)/'model'/remote.name


def checkpoint_publication_documents(trained):
    """Actual raw metadata must match independently classified TRAIN evidence."""
    checkpoint=trained['checkpoint'];audit=trained['report']['post_exit_audit'];documents=[]
    def checked(pin,row):
        raw=base64.b64decode(row.get('raw_base64',''),validate=True)
        if (type(pin) is not dict or set(pin)!={'path','sha256'} or row.get('path')!=pin['path']
                or type(row.get('bytes')) is not int or not 0<row['bytes']<=16384
                or len(raw)!=row['bytes'] or digest(raw)!=row.get('sha256') or row['sha256']!=pin['sha256']
                or parse(raw)!=row.get('value')):
            raise ValueError('dfine_dev_actual_publication_metadata_required')
        return raw
    for field,key in (('receipt','checkpoint_receipt'),('commit','checkpoint_commit'),('pointer','checkpoint_pointer')):
        pin=checkpoint[field];row=selected_publication_row(trained,field)
        documents.append((pin,checked(pin,row)))
    related=audit.get('checkpoint_related_metadata',[])
    if type(related) is not list or len(related)>20:raise ValueError('dfine_dev_publication_metadata_limit')
    related=[audit['checkpoint_'+key] for key in ('receipt','commit','pointer')]+related
    existing={pin['path']:(pin,raw) for pin,raw in documents}
    for row in related:
        pin={key:row[key] for key in ('path','sha256')};raw=checked(pin,row)
        path=PurePosixPath(pin['path']);folder=PurePosixPath(checkpoint['path']).parent.parent
        generation=re.fullmatch(r'checkpoint-u[0-9]{8}-[0-9a-f]{32}\.(?:commit|receipt)\.json',path.name)
        selection=path.name in ('latest.checkpoint.json','epoch-10.checkpoint.json','epoch-20.checkpoint.json','epoch-40.checkpoint.json')
        if not (generation and path.parent==folder/'checkpoints' or selection and path.parent==folder):
            raise ValueError('dfine_dev_related_metadata_scope_changed')
        if pin['path'] in existing:
            if existing[pin['path']]!=(pin,raw):raise ValueError('dfine_dev_publication_metadata_conflict')
        else:existing[pin['path']]=(pin,raw);documents.append((pin,raw))
    return documents


def quiescence_documents(context,job,policy):
    """Only pinned stdlib protocol/proofs and the reviewed prediction frontend."""
    guard=context['guard'];warmup=frozen_module(WARMUP_PARENT,WARMUP_PARENT_SHA,'_fixed_G4_DEV_protection')
    cwd=ROOT+'/'+job
    sources={'quiescence-protocol.py':(warmup.PROTOCOL_SOURCE,warmup.PROTOCOL_SHA),
        'quiescence-frontend.py':(PREDICTION_FRONTEND,PREDICTION_FRONTEND_SHA),
        'quiescence-cpu-validator.py':(warmup.CPU_PARENT_SOURCE,warmup.CPU_PARENT_SHA),
        'quiescence-cpu-guard.py':(warmup.CPU_GUARD_SOURCE,warmup.CPU_GUARD_SHA),
        'quiescence-cpu-protocol-report.json':(warmup.CPU_REPORT,warmup.CPU_REPORT_SHA),
        'quiescence-gpu-validator.py':(WARMUP_PARENT,WARMUP_PARENT_SHA),
        'quiescence-warmup-guard.py':(warmup.GUARD_SOURCE,warmup.GUARD_SHA),
        'quiescence-gpu-warmup-report.json':(PROJECT/'qa-output/lab-quiescent-cuda-smoke-v4/00000000-0000-4000-8000-c8a66970dcc5.json',
            '63f0dfa0eccd9d7568784c47610e2ef59b980f3cd51cbda2c0ef07a454ff5791'),
        'lab_terminal_diagnostics.py':(warmup.DIAGNOSTIC_SOURCE,warmup.DIAGNOSTIC_SHA)}
    documents={name:local_bytes(path,8*1024**2,pin) for name,(path,pin) in sources.items()}
    profile={'schema_version':1,'purpose':'reviewed_lab_selected_gpu_quiescence_profile_v2','execution_scope':'fixed_dev_prediction',
        'protocol_sha256':guard.QUIESCENCE_PROTOCOL_SHA256,'frontend_sha256':PREDICTION_FRONTEND_SHA,'base_a5_sha256':WORKER_SHA,
        'gpu_uuid':context['trained']['gpu_uuid'],'policy_sha256':policy.fingerprint,
        'cpu_protocol_parent_sha256':warmup.CPU_PARENT_SHA,'cpu_protocol_report':{'path':cwd+'/quiescence-cpu-protocol-report.json','sha256':warmup.CPU_REPORT_SHA},
        'gpu_warmup_parent_sha256':WARMUP_PARENT_SHA,'gpu_warmup_report':{'path':cwd+'/quiescence-gpu-warmup-report.json',
            'sha256':sources['quiescence-gpu-warmup-report.json'][1]}}
    documents['quiescence-profile.json']=canonical(profile)
    return documents


def make_batch(context,evaluation_id,job,index,folder):
    guard=context['guard'];trained=context['trained'];dev=context['dev'];cwd=ROOT+'/'+job
    metadata={};uploads={};readonly={}
    def document(remote,raw,*,upload_name=None,sha=None):
        raw=raw if isinstance(raw,bytes) else canonical(raw);actual=digest(raw)
        if sha is not None and actual!=sha:raise ValueError('dfine_dev_control_raw_sha_changed')
        # The fixed Windows QA nesting leaves249chars with this filename.
        # Full SHA remains the authority; a prefix collision is a hard error
        # in write_new, never a substituted or overwritten metadata record.
        filename='metadata/'+actual[:16]+'.json';write_new(Path(folder)/filename,raw)
        metadata[remote]={'local_name':filename,'sha256':actual};readonly[remote]=actual
        if upload_name is not None:uploads[upload_name]=raw
        return {'path':remote,'sha256':actual}
    assets=document(guard.INFERENCE_ASSETS_PATH,local_bytes(PROJECT/'runtime/dfine-development/transaction-v6/assets.v6.json'),sha=guard.INFERENCE_ASSETS_SHA256)
    train_report=document(cwd+'/training-parent-report.json',trained['report'],upload_name='training-parent-report.json')
    runtime_profile=document(cwd+'/training-runtime-profile.json',local_bytes(TRAIN_RUNTIME_PROFILE,32768,TRAIN_RUNTIME_PROFILE_SHA),
        upload_name='training-runtime-profile.json',sha=TRAIN_RUNTIME_PROFILE_SHA)
    document(cwd+'/return-dev-admission.py',local_bytes(ADMISSION_SOURCE,65536,ADMISSION_SHA),upload_name='return-dev-admission.py',sha=ADMISSION_SHA)
    dev_report=document(cwd+'/dev-parent-report.json',dev['report'],upload_name='dev-parent-report.json')
    dev_receipt=document(DEV_ROOT+'/.transfer/verification-receipt.json',dev['published'],sha=DEV_RECEIPT_SHA)
    dev_plan=document(cwd+'/dev-transfer-plan.json',local_bytes(PROJECT/'runtime/dfine-development/dev175-v1/transfer-plan.json'),
        upload_name='dev-transfer-plan.json',sha=guard.DEV_PLAN_SHA256)
    registry=document(DEV_ROOT+'/dev-inputs.json',local_bytes(PROJECT/'runtime/dfine-development/dev175-v1/dev-inputs.json'),sha=guard.DEV_REGISTRY_SHA256)
    batch_name='batches/batch-%02d.json'%index
    batch_raw=local_bytes(PROJECT/'runtime/dfine-development/dev175-v1'/batch_name)
    batch=document(DEV_ROOT+'/'+batch_name,batch_raw,sha=guard.DEV_BATCH_SHA256[index])
    request=document(cwd+'/request.json',batch_raw,upload_name='request.json')
    policy_pin=document(DEV_ROOT+'/inference-policy.json',local_bytes(PROJECT/'runtime/dfine-development/dev175-v1/inference-policy.json'),sha=guard.DEV_POLICY_SHA256)
    checkpoint=trained['checkpoint']
    for pin,raw in checkpoint_publication_documents(trained):
        document(pin['path'],raw,sha=pin['sha256'])
    post=trained['report']['post_exit_audit']['receipt']['training_runtime_postexit']
    document(post['path'],trained['report']['post_exit_audit']['guardian_runtime_postexit'],sha=post['sha256'])
    readonly[checkpoint['path']]=checkpoint['sha256']
    # All official source bytes and initial weights remain the actual TRAIN701
    # verified tree; no training image or label is sent to this prediction job.
    for row in trained['context']['plan']['files']:
        if row['relative_path'].startswith(('source/','weights/')):
            readonly[ROOT+'/assets/dfine-train-seed42-v2/'+row['relative_path']]=row['sha256']
    fp32=read(PROJECT/'runtime/dfine-development/transaction-v6/patch-plan.json',expected='d57e6b334cefc59056c040790f848fadc125aeb6b63df7fa15e6765012e15df7')
    for row in fp32['files']:readonly[FP32_ROOT+'/'+row['relative_path']]=row['sha256']
    for row in parse(batch_raw)['samples']:readonly[row['image_path']]=row['image_sha256']
    original_latest=trained['original_latest']
    readonly[original_latest['path']]=original_latest['sha256']
    selection={**trained['selection'],
        'training_ledger':document(cwd+'/training-run-ledger.json',trained['training_ledger_raw'],upload_name='training-run-ledger.json'),
        'original_training_report':document(cwd+'/training-original-report.json',trained['original_raw'],upload_name='training-original-report.json')}
    policy=guard.shared_dfine_dev_inference_policy(shared_authorized_ref='user:2026-10-16-sharing-performance-development')
    for name,raw in quiescence_documents(context,job,policy).items():
        document(cwd+'/'+name,raw,upload_name=name)
    approval={'schema_version':1,'purpose':guard.INFERENCE_SCOPE,'approved_by':guard.INFERENCE_APPROVER,
        'evaluation_run_id':evaluation_id,'job_id':job,'gpu_uuid':trained['gpu_uuid'],'binding':trained['binding'],
        'runtime_registration':trained['registration'],'policy_sha256':policy.fingerprint,'assets':assets,
        'checkpoint':{k:checkpoint[k] for k in ('path','sha256','receipt','pointer','commit')},'checkpoint_selection':selection,'training_parent_report':train_report,
        'dev_parent_report':dev_report,'dev_verification_receipt':dev_receipt,'dev_transfer_plan':dev_plan,'dev_registry':registry,
        'dev_batch':batch,'request':request,'inference_policy':policy_pin,'batch_index':index,'sample_offset':0,'sample_count':25,
        'training_runtime_profile':runtime_profile}
    approval_pin=document(cwd+'/inference-approval.json',approval,upload_name='inference-approval.json')
    args=('predict','--assets',assets['path'],'--request',request['path'],'--checkpoint',checkpoint['path'],
        '--checkpoint-sha256',checkpoint['sha256'],'--device','cuda','--output',cwd+'/predictions.json')
    spec=guard.JobSpec(job_id=job,approved_root=ROOT,cwd=cwd,own_uid=1015,gpu_uuid=trained['gpu_uuid'],
        guardian_path=cwd+'/lab_dfine_inference_guard_v7.py',guardian_sha256=GUARD_SHA,policy=policy,
        command=guard.ReviewedCommand(python_executable=PYTHON,python_sha256=PYTHON_SHA,entrypoint=guard.INFERENCE_ENTRYPOINT,
            entrypoint_sha256=guard.INFERENCE_WORKER_SHA256,arguments=args,readonly_file_pins=tuple(readonly.items()),
            runtime_registration=guard.LinuxRuntimeRegistration(**trained['registration']),inference_scope=guard.INFERENCE_SCOPE,
            inference_approval_pin=(approval_pin['path'],approval_pin['sha256']),
            quiescence_profile_pin=(cwd+'/quiescence-profile.json',readonly[cwd+'/quiescence-profile.json']),review_ref='repository:fixed-DEV175-full-FP32-parent',
            reviewed_allocator_ref='reviewed-inference-12000MiB-fraction025-context1024-reserve16384'))
    return spec,metadata,uploads


class EvaluationLedger:
    """Persistent exclusive recipe claim; no unchanged failed or partial replay."""
    def __init__(self,identity):
        if not _SHA.fullmatch(identity):raise ValueError('dfine_dev_ledger_identity_invalid')
        self.root=QA/'runs'/identity;self.path=self.root/'run.json';self.stream=None;self.value=None
    def __enter__(self):
        self.root.mkdir(parents=True,exist_ok=True);lock=self.root/'controller.lock'
        if lock.is_symlink():raise ValueError('dfine_dev_ledger_alias')
        self.stream=lock.open('a+b');self.stream.seek(0,2)
        if self.stream.tell()==0:self.stream.write(b'0');self.stream.flush()
        self.stream.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(self.stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            self.stream.close();self.stream=None;raise ValueError('dfine_dev_controller_already_active') from None
        try:
            self.value=read(self.path) if self.path.exists() else {'schema_version':1,'identity_sha256':self.root.name,
                'evaluation_run_id':str(uuid4()),'state':'new','batches':[],'metrics':None}
            if self.value['identity_sha256']!=self.root.name:raise ValueError('dfine_dev_ledger_recipe_changed')
            return self
        except BaseException:
            self.__exit__();raise
    def __exit__(self,*args):
        if self.stream is not None:
            self.stream.seek(0)
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(self.stream.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(self.stream.fileno(),fcntl.LOCK_UN)
            self.stream.close();self.stream=None
    def save(self):
        path=self.path.with_suffix('.json.new')
        with path.open('xb') as stream:stream.write(canonical(self.value));stream.flush();os.fsync(stream.fileno())
        os.replace(path,self.path)
    def event(self,value):
        with (self.root/'events.jsonl').open('ab') as stream:stream.write(canonical(value)+b'\n');stream.flush();os.fsync(stream.fileno())
    def begin(self):
        if self.value['state']=='complete':return False
        if self.value['state']!='new':raise ValueError('dfine_dev_prior_attempt_requires_changed_reviewed_implementation')
        self.value['state']='active';self.save();self.event({'event':'evaluation_reserved','time':time.time()});return True
    def reserve(self,index,job):
        if self.value['state']!='active' or len(self.value['batches'])!=index:raise ValueError('dfine_dev_batch_replay_forbidden')
        self.value['batches'].append({'batch_index':index,'job_id':job,'state':'reserved','report_sha256':None})
        self.save();self.event({'event':'batch_exposure_reserved','batch_index':index,'job_id':job,'sample_count':25})
    def finish(self,index,report,path):
        row=self.value['batches'][index]
        if row['job_id']!=report['job_id']:raise ValueError('dfine_dev_ledger_job_changed')
        row.update(state=report['state'],report_sha256=digest(local_bytes(path)),report_path=str(path),cleanup_verified=report.get('cleanup_verified'))
        self.save();self.event({'event':'batch_finished',**row})


def evaluation_identity(context):
    return digest(canonical({'checkpoint':context['trained']['checkpoint'],'selection':context['trained']['selection'],'runtime':context['trained']['registration'],
        'guard_sha256':GUARD_SHA,'training_client_sha256':TRAIN_CLIENT_SHA,'parent_sha256':digest(local_bytes(__file__,2*1024**2)),
        'dev_plan_sha256':context['guard'].DEV_PLAN_SHA256,'inference_policy_sha256':context['guard'].DEV_POLICY_SHA256,
        'batch_layout':[25]*7,'bridge_sha256':BRIDGE_SHA}))


@contextmanager
def training_idle_lease(context):
    """Both original locks and shared owner held across all DEV/cleanup; unknown holds."""
    p=context['return_context'];returned=p['return_context'];windows=returned['windows_context']
    owner=returned['backend_owner'];access={'expected_sid':returned['registry_expected_sid'],'sid_reader':returned['registry_sid_reader']}
    profile=context['return_profile'];cp=context['trained']['checkpoint'];admission=context['admission']
    with windows['migration'].same_lab_run_lock(),windows['support'].execution_lock():
        context['return_wrapper'].unchanged(p)
        raw=local_bytes(context['trained']['training_ledger_path'],2*1024**2,profile['training_ledger']['sha256'])
        if raw!=context['trained']['training_ledger_raw']:raise ValueError('dfine_dev_final_training_history_changed')
        value,pin=owner.require_latest(PROJECT,expected_source_report_sha256=profile['training_report']['sha256'],
            expected_payload_sha256=cp['sha256'],progress=admission.FINAL,requested_backend='lab_cuda',**access)
        admission.validate_current_tip(value,profile,cp,backend=owner)
        if value['latest']['source_report']!=context['trained']['original']:raise ValueError('dfine_dev_current_report_path_changed')
        reservation={**value,'revision':value['revision']+1,'previous_sha256':pin,'active':{'backend':'lab_cuda',
            'attempt_id':str(uuid4()),'parent_source_sha256':digest(local_bytes(__file__,2*1024**2)),
            'registration_sha256':TRAIN_RUNTIME_PROFILE_SHA}}
        held,held_sha=owner.compare_exchange(PROJECT,pin,reservation,locks_held=True,**access)
        context['_DEV_cleanup_verified']=True
        try:yield
        finally:
            if context.get('_DEV_cleanup_verified') is True:
                actual,actual_sha=owner.read(PROJECT,**access)
                if actual!=held or actual_sha!=held_sha:raise ValueError('dfine_dev_shared_owner_changed')
                ended={**actual,'revision':actual['revision']+1,'previous_sha256':actual_sha,'active':None}
                owner.compare_exchange(PROJECT,actual_sha,ended,locks_held=True,cleanup_verified=True,**access)


def _inherited_run_batch(context,evaluation_id,index,folder,model_path):
    cuda=context['cuda'];guard=context['guard'];job=Path(folder).name;folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=False);client=sftp=channel=spec=None
    report={'schema_version':1,'job_id':job,'evaluation_run_id':evaluation_id,'batch_index':index,'sample_count':25,
        'state':'batch_not_launched','started_at':time.time(),'execution_attempted':False,'cleanup_verified':None,
        'metrics':None,'ground_truth_transferred':False,'checkpoint_sha256':context['trained']['checkpoint']['sha256'],
        'parent_source_sha256':digest(local_bytes(__file__,2*1024**2)),'factory_qualified':False,'release_qualified':False}
    report['parent_dependency_preflight']=context['parent_dependencies']
    path=folder/'batch-report.json';cuda.save_report(path,report)
    try:
        spec,metadata,uploads=make_batch(context,evaluation_id,job,index,folder)
        report.update(spec=asdict(spec),metadata_artifacts=metadata,source_pins={spec.guardian_path:GUARD_SHA,
            spec.command.entrypoint:spec.command.entrypoint_sha256})
        cuda.save_report(path,report)
        client=cuda.connect();report['connected']=True
        if cuda.remote_json(client,cuda.SETUP)!={'own_uid':1015,'root':ROOT,'python_sha256':PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}:raise ValueError('dfine_dev_remote_platform_changed')
        download_checkpoint(client,context['trained']['checkpoint'],model_path)
        sftp=client.open_sftp();sftp.mkdir(spec.cwd,mode=0o700)
        def upload(name,raw):
            with sftp.file(spec.cwd+'/'+name,'wx') as output:
                sftp.chmod(spec.cwd+'/'+name,0o600);done=0;started=time.monotonic()
                for offset in range(0,len(raw),256*1024):
                    block=raw[offset:offset+256*1024];delay=(done+len(block))/(8*1024**2)-(time.monotonic()-started)
                    if delay>0:time.sleep(delay)
                    output.write(block);done+=len(block)
        upload('lab_dfine_inference_guard_v7.py',local_bytes(GUARD_SOURCE,256*1024,GUARD_SHA))
        runtime_context=context['trained']['context'];preparation=runtime_context['preparation'];finalizer=runtime_context['finalizer']
        preflight_constants={'guard_path':spec.guardian_path,'guard_sha256':GUARD_SHA,'runtime':cuda.RUNTIME,
            'evidence':preparation,'finalizer':finalizer,'lock_sha256':cuda.LOCK_SHA,'input_sha256':cuda.INPUT_SHA,
            'installer_sha256':cuda.INSTALLER_SHA,'python_sha256':PYTHON_SHA,
            'pins':[[spec.guardian_path,GUARD_SHA],[PYTHON,PYTHON_SHA],*preparation['preparation_pins']]}
        preflight=cuda.remote_json(client,cuda.PREFLIGHT,preflight_constants)
        registration=cuda.registration_from_preflight(preflight,preparation,finalizer)
        if asdict(registration)!=context['trained']['registration']:raise ValueError('dfine_dev_fresh_runtime_changed')
        wanted=context['trained']['gpu_uuid'];narrowed=dict(preflight)
        for key in ('baseline','current'):
            narrowed[key]={**preflight[key],'gpus':[gpu for gpu in preflight[key]['gpus'] if gpu['uuid']==wanted]}
        if cuda.select_gpu(narrowed,spec.policy)!=wanted:raise ValueError('dfine_dev_trained_gpu_headroom_unavailable')
        for name,raw in uploads.items():upload(name,raw)
        upload('spec.json',canonical(asdict(spec)))
        report.update(preflight=preflight,execution_attempted=True,state='batch_launch_requested');cuda.save_report(path,report)
        channel=client.get_transport().open_session(timeout=10)
        launch=['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
            *guard.systemd_launch_arguments(spec,spec.cwd+'/spec.json')]
        channel.exec_command(shlex.join(launch));started=last_lease=time.monotonic();channel.sendall(b'lease\n');discarded=0
        while not channel.exit_status_ready() and time.monotonic()-started<635:
            if time.monotonic()-last_lease>=.5:channel.sendall(b'lease\n');last_lease=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            if discarded>2*1024**2:raise ValueError('dfine_dev_guardian_output_limit')
            time.sleep(.05)
        report['exit_code']=channel.recv_exit_status() if channel.exit_status_ready() else None
    except BaseException as error:
        report['error_type']=type(error).__name__
        if isinstance(error,ValueError) and re.fullmatch(r'dfine_dev_[a-z0-9_]+',str(error)):report['error_code']=str(error)
        if isinstance(error,cuda.FixedHelperFailure):report['fixed_helper_failure']=error.diagnostic
    finally:
        if channel is not None:
            try:channel.shutdown_write();channel.close()
            except Exception:report['lease_channel_close_unverified']=True
        if sftp is not None:
            try:sftp.close();report['sftp_connection_closed']=True
            except Exception:report['sftp_connection_closed']=False
        if client is not None:
            try:
                if client.get_transport() is None or not client.get_transport().is_active():
                    client.close();client=cuda.connect()
                if spec is not None and report['execution_attempted']:
                    deadline=time.monotonic()+25
                    while time.monotonic()<deadline:
                        first=cuda.remote_json(client,cuda.POST_AUDIT,post_constants(spec),timeout=10,limit=2*1024**2)
                        if first.get('unit_inactive') is True:break
                        time.sleep(.5)
                    if first.get('unit_inactive') is not True:raise ValueError('dfine_dev_unit_remains_active')
                    if report.get('exit_code')==0:
                        audit,artifacts,proof=collect_artifacts(client,spec,folder)
                        report.update(post_exit_audit=audit,artifacts=artifacts,artifact_readback=proof)
                        report.update(cuda.evaluate_cleanup(audit,spec))
                        report['quiescence_artifacts']=cuda.remote_json(client,quiescence_readback_script(cuda),cuda.audit_constants(spec),timeout=20,limit=8*1024**2)
                        raw=local_bytes(folder/'predictions.json',MAX_RESULT_BYTES)
                        write_new(folder/'predictions-scoring-projection.json',scoring_projection(raw,report['checkpoint_sha256']))
                    else:
                        report['post_exit_audit']=first;report.update(cuda.evaluate_cleanup(first,spec))
                elif report['execution_attempted'] is False:
                    constants=cuda.no_launch_constants(job,context['trained']['context']['finalizer_report'])
                    audit=cuda.remote_json(client,cuda.NO_LAUNCH_AUDIT,constants)
                    report['no_launch_audit']=audit;report.update(cuda.evaluate_no_launch(audit,job,execution_attempted=False))
            except BaseException as error:
                report.update(cleanup_verified=None,audit_error_type=type(error).__name__)
                # Artifact failure is still failure. A separate fresh external
                # audit can nevertheless prove that our processes/GPU stopped.
                if spec is not None and report['execution_attempted']:
                    try:
                        audit=cuda.remote_json(client,cuda.POST_AUDIT,post_constants(spec),timeout=20,limit=2*1024**2)
                        report['post_exit_audit']=audit;report.update(cuda.evaluate_cleanup(audit,spec))
                    except BaseException as cleanup_error:report['cleanup_audit_error_type']=type(cleanup_error).__name__
            finally:
                try:client.close();report['ssh_connection_closed']=True
                except Exception:report['ssh_connection_closed']=False
        report.update(ended_at=time.time(),state='batch_output_and_cleanup_verified')
        report['elapsed_wall_seconds']=max(0,report['ended_at']-report['started_at'])
        try:verify_batch(report,folder,guard=guard,cuda=cuda)
        except (ValueError,KeyError,TypeError,OSError):report['state']='batch_failed_or_unverified'
        cuda.save_report(path,report)
    return report


class ConcreteDfineExecutionVerifier:
    """Verify fixed parent-collected bytes and real kernel/proc/NVML records."""
    def __init__(self,registration_pin,report_pins):
        self.registration_pin=registration_pin;self.report_pins=dict(report_pins)
    def verify_execution(self,evidence,*,expected):
        from mnc_harness.dfine_evaluation import VerifiedDfineExecution
        folder=Path(evidence.owned_root);pin=self.report_pins.get(str(folder))
        if pin is None:raise ValueError('dfine_dev_batch_not_collected_by_fixed_parent')
        report=read(folder/'batch-report.json',4*1024**2,pin)
        if report.get('parent_source_sha256')!=digest(local_bytes(__file__,2*1024**2)):
            raise ValueError('dfine_dev_concrete_parent_source_changed')
        spec,approval=verify_batch(report,folder)
        paths={'request':'request.json','result':'predictions-scoring-projection.json','guard_receipt':'guard-receipt.json',
            'post_exit_audit':'post-exit-audit.json','runtime_receipt':'runtime-receipt.json'}
        pins={}
        for name,filename in paths.items():
            artifact=getattr(evidence,name)
            if Path(artifact.path)!=folder/filename or digest(local_bytes(artifact.path,MAX_RESULT_BYTES))!=artifact.sha256:
                raise ValueError('dfine_dev_bridge_evidence_changed')
            pins[name]={'path':str(artifact.path),'sha256':artifact.sha256}
        registration=read(self.registration_pin.path,expected=self.registration_pin.sha256)
        if (expected.registration_sha256!=self.registration_pin.sha256 or expected.evidence_sha256!=digest(canonical(pins))
                or expected.request_sha256!=evidence.request.sha256 or expected.result_sha256!=evidence.result.sha256
                or expected.checkpoint_sha256!=approval['checkpoint']['sha256']
                or expected.worker_sha256!=spec.command.entrypoint_sha256
                or expected.runtime_registration_sha256!=registration['runtime_registration']['sha256']
                or expected.resource_policy_sha256!=registration['resource_policy']['sha256']
                or parse(local_bytes(folder/'post-exit-audit.json',4*1024**2))!=report['post_exit_audit']):
            raise ValueError('dfine_dev_bridge_expectation_changed')
        local_checkpoint=Path(registration['checkpoint']['path'])
        if file_digest(local_checkpoint)!=expected.checkpoint_sha256:
            raise ValueError('dfine_dev_actual_local_checkpoint_changed')
        audit=report['post_exit_audit'];worker=audit['receipt']['worker']
        return VerifiedDfineExecution(expectation_sha256=expected.fingerprint,verifier_id='fixed-full-fp32-parent-raw-kernel-nvml-v1',
            job_id=spec.job_id,own_uid=worker['uid'],worker_pid=worker['pid'],worker_start_ticks=worker['start_ticks'],
            worker_pgid=worker['pgid'],remote_cwd=worker['cwd'],worker_exit_code=audit['receipt']['worker_exit_code'],
            remaining_worker_processes=audit['receipt']['remaining_worker_processes'],remaining_cgroup_processes=len(audit['cgroup_members']),
            remaining_owned_gpu_processes=report['remaining_owned_gpu_processes'],unit_inactive=audit['unit_inactive'],
            guardian_identity_absent=audit['guardian_identity_absent'],source_pins_unchanged=audit['source_pins_unchanged'],
            input_pins_unchanged=True,runtime_tree_reverified=True)


def quiescence_readback_script(base):
    warmup=frozen_module(WARMUP_PARENT,WARMUP_PARENT_SHA,'_fixed_G4_DEV_artifact_reader')
    raw=warmup.quiescence_readback_script(base)
    for before,after in [('cuda-smoke-result','quiescence-worker-result'),
            ('if len(found)>16:','if len(found)>256:'),('if total>1048576:','if total>4194304:')]:
        if before not in raw:raise ValueError('dfine_dev_fixed_pacing_reader_changed')
        raw=raw.replace(before,after)
    return raw


def verify_prediction_pacing(report,spec):
    warmup=frozen_module(WARMUP_PARENT,WARMUP_PARENT_SHA,'_fixed_G4_DEV_terminal_validator')
    warmup.validate_pending_events(report['post_exit_audit']['receipt'])
    protocol=frozen_module(PROJECT/'mnc_harness/lab_gpu_quiescence_v2.py',
        'fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b','_fixed_DEV_quiet_protocol')
    evidence=report.get('quiescence_artifacts') or {};rows=evidence.get('artifacts')
    if evidence.get('source_pins_unchanged') is not True or type(rows) is not dict:
        raise ValueError('dfine_dev_actual_pacing_artifacts_required')
    def raw(name):
        row=rows.get(name)
        if type(row) is not dict:raise ValueError('dfine_dev_pacing_record_missing')
        data=base64.b64decode(row.get('raw_base64',''),validate=True)
        if not 0<len(data)<=131072 or row.get('bytes')!=len(data) or digest(data)!=row.get('sha256') or parse(data)!=row.get('value'):
            raise ValueError('dfine_dev_pacing_record_raw_changed')
        return row['value']
    profile=raw('quiescence-profile.json')
    expected_profile={'schema_version':1,'purpose':'reviewed_lab_selected_gpu_quiescence_profile_v2','execution_scope':'fixed_dev_prediction',
        'protocol_sha256':warmup.PROTOCOL_SHA,'frontend_sha256':PREDICTION_FRONTEND_SHA,'base_a5_sha256':WORKER_SHA,
        'gpu_uuid':spec.gpu_uuid,'policy_sha256':spec.policy.fingerprint,'cpu_protocol_parent_sha256':warmup.CPU_PARENT_SHA,
        'cpu_protocol_report':{'path':spec.cwd+'/quiescence-cpu-protocol-report.json','sha256':warmup.CPU_REPORT_SHA},
        'gpu_warmup_parent_sha256':WARMUP_PARENT_SHA,'gpu_warmup_report':{'path':spec.cwd+'/quiescence-gpu-warmup-report.json',
            'sha256':'63f0dfa0eccd9d7568784c47610e2ef59b980f3cd51cbda2c0ef07a454ff5791'}}
    if profile!=expected_profile:raise ValueError('dfine_dev_exact_prediction_quiescence_profile_required')
    pins=dict(spec.command.readonly_file_pins)
    for name,pin in (('quiescence-protocol.py',warmup.PROTOCOL_SHA),('quiescence-frontend.py',PREDICTION_FRONTEND_SHA),
            ('quiescence-cpu-validator.py',warmup.CPU_PARENT_SHA),('quiescence-cpu-guard.py',warmup.CPU_GUARD_SHA),
            ('quiescence-cpu-protocol-report.json',warmup.CPU_REPORT_SHA),('quiescence-gpu-validator.py',WARMUP_PARENT_SHA),
            ('quiescence-warmup-guard.py',warmup.GUARD_SHA),('quiescence-gpu-warmup-report.json',expected_profile['gpu_warmup_report']['sha256']),
            ('lab_terminal_diagnostics.py',warmup.DIAGNOSTIC_SHA)):
        if pins.get(spec.cwd+'/'+name)!=pin:raise ValueError('dfine_dev_exact_prediction_protection_sources_required')
    binding=raw('quiescence-binding.json');protocol.binding(binding)
    receipt=report['post_exit_audit']['receipt'];actual=receipt['worker'];guardian=receipt['guardian']
    if (binding['job_id']!=spec.job_id or binding['cwd']!=spec.cwd or binding['gpu_uuid']!=spec.gpu_uuid
            or binding['worker']!={k:actual[k] for k in ('pid','uid','start_ticks','pgid')}
            or binding['guardian_key']!=[guardian[k] for k in ('pid','uid','start_ticks')]
            or binding['policy_sha256']!=spec.policy.fingerprint or binding['profile_sha256']!=spec.command.quiescence_profile_pin[1]
            or digest(canonical(raw('quiescence-profile.json')))!=spec.command.quiescence_profile_pin[1]):
        raise ValueError('dfine_dev_actual_owned_pacing_binding_required')
    finished=raw('quiescence-compute-finished.json');worker=raw('quiescence-worker-result.json')
    pacing=worker.get('pacing') or {};guard=receipt.get('quiescence') or {};last=pacing.get('last_release') or {};count=last.get('sequence')
    if (type(count) is not int or not 4<=count<=256 or pacing.get('completed_quiet_windows')!=count
            or guard.get('completed_quiet_windows')!=count or guard.get('binding')!=binding or pacing.get('binding')!=binding
            or guard.get('last_release')!=last or pacing.get('training_gate_opened') is not True
            or guard.get('source_bound_no_more_gpu_launches') is not True
            or not worker.get('original_predict_code_unchanged') is True
            or worker.get('mathematical_function_objects_unchanged') is not True or worker.get('rng_calls_added') is not False
            or any((worker.get('completion') or {}).get(k) is not True for k in ('marker_published','original_main_completed',
                'fresh_final_training_quiet_release','no_cuda_calls_after_marker_in_frontend'))
            or type((worker.get('completion') or {}).get('successful_entrypoint_returncode')) is not int
            or worker['completion']['successful_entrypoint_returncode']!=0
            or type((worker.get('tile_pacing') or {}).get('tile_boundaries')) is not int or worker['tile_pacing']['tile_boundaries']<=0
            or worker['tile_pacing'].get('first_tile_gate_completed') is not True
            or type(worker['tile_pacing'].get('post_prediction_cpu_audits')) is not int or worker['tile_pacing']['post_prediction_cpu_audits']<1
            or finished!={'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':binding,'last_release':last,'no_more_gpu_launches':True}
            or type(receipt.get('quiescence_monitor_checks')) is not int or receipt['quiescence_monitor_checks']<1
            or not finite_gap(receipt.get('quiescence_observed_max_gap_seconds'),.5)
            or receipt.get('quiescence_final_poll_freshness_verified') is not True):
        raise ValueError('dfine_dev_actual_final_drained_pacing_required')
    expected={'quiescence-profile.json','quiescence-binding.json','quiescence-compute-finished.json','quiescence-worker-result.json'}
    previous=None;stages=[]
    for seq in range(1,count+1):
        ack=raw(protocol.ack_name(seq));release=raw(protocol.release_name(seq));expected.update((protocol.ack_name(seq),protocol.release_name(seq)))
        protocol.validate_ack(ack,binding,seq,now=ack['drained_monotonic'])
        protocol.validate_release(release,binding,seq,ack,now=release['released_monotonic'])
        if release['quiet_first_monotonic']<ack['drained_monotonic']+protocol.SETTLE_SECONDS:
            raise ValueError('dfine_dev_GPU_sample_settle_required')
        if previous is not None:
            allowed=protocol.INITIALIZING_SECONDS if previous['stage']=='initializing' else protocol.CPU_MAINTENANCE_SECONDS if previous['stage']=='cpu_maintenance' else protocol.BURST_SECONDS+protocol.BOUNDARY_GRACE_SECONDS
            if not 0<=ack['drained_monotonic']-previous['released_monotonic']<=allowed:raise ValueError('dfine_dev_pacing_burst_or_CPU_deadline_changed')
        previous=release;stages.append(release['stage'])
    if stages[:2]!=['initializing','training'] or stages[-2:]!=['cpu_maintenance','training']:
        raise ValueError('dfine_dev_prediction_initial_tile_postassets_final_quiet_required')
    if set(rows)!=expected or last!=previous or last.get('stage')!='training':raise ValueError('dfine_dev_pacing_sequence_changed')
    return {'native_pacing_and_terminal_cleanup_verified':True,'completed_quiet_windows':count}


def run_batch(context,evaluation_id,index,folder,model_path):
    context['_DEV_cleanup_verified']=False
    result=_inherited_run_batch(context,evaluation_id,index,folder,model_path)
    try:
        spec=reconstruct_spec(result['spec'],context['guard'])
        clean=context['cuda'].evaluate_cleanup(result.get('post_exit_audit') or {},spec).get('cleanup_verified') is True
        context['_DEV_cleanup_verified']=bool(clean and result.get('cleanup_verified') is True
            and result.get('ssh_connection_closed') is True)
    except (ValueError,TypeError,KeyError):pass
    return result


def selected_model_id(context):
    epoch=context['trained']['selection']['epoch']
    if epoch is None:return 'dfine-x-full-fp32-train542-latest'
    if type(epoch) is not int or epoch not in (10,20,40):raise ValueError('dfine_dev_named_epoch_required')
    return 'dfine-x-full-fp32-train542-epoch%d'%epoch


def evaluation_registration(context,folder,checkpoint,*,read_only=False):
    from mnc_harness.dfine_evaluation import DfineEvaluationRegistration
    from mnc_harness.evaluation import FilePin
    def pin(path):return FilePin(path=Path(path).resolve(),sha256=file_digest(path))
    def data(name,value):
        path=Path(folder)/name;raw=canonical(value)
        if read_only:
            if local_bytes(path,max(len(raw),1))!=raw:raise ValueError('dfine_dev_retained_registration_changed')
        else:write_new(path,raw)
        return pin(path)
    plan=context['trained']['context']['plan'];rows={row['relative_path']:Path(row['local_path']) for row in plan['files']}
    side=data('model/'+Path(checkpoint).with_suffix('.receipt.json').name,
        selected_publication_row(context['trained'],'receipt')['value'])
    registration=DfineEvaluationRegistration(schema_version=1,model_id=selected_model_id(context),
        model_version=context['trained']['checkpoint']['sha256'],checkpoint=pin(checkpoint),checkpoint_receipt=side,
        assets=pin(PROJECT/'runtime/dfine-development/transaction-v6/assets.v6.json'),source_archive=pin(PROJECT/'runtime/model-assets/dfine-x-coco/source.zip'),
        source_inventory=pin(rows['source/source-files.json']),coco_weights=pin(rows['weights/dfine_x_coco.pth']),
        worker=pin(PROJECT/'mnc_harness/adapters/dfine_worker_v5.py'),geometry=pin(PROJECT/'mnc_harness/dfine_training.py'),
        settings=pin(rows['settings.json']),train_manifest=pin(rows['train/train-manifest.json']),
        dataset_manifest=pin(PROJECT/'configs/data/solidair-surface-v1.manifest.json'),common_clean_cohort=pin(PROJECT/'configs/comparison/common-clean-dev.json'),
        runtime_registration=data('runtime-registration.json',context['trained']['registration']),
        resource_policy=data('resource-policy.json',asdict(context['guard'].shared_dfine_dev_inference_policy(
            shared_authorized_ref='user:2026-10-16-sharing-performance-development'))),
        inference_policy=pin(PROJECT/'runtime/dfine-development/dev175-v1/inference-policy.json'))
    path=Path(folder)/'evaluation-registration.json';raw=canonical(registration.model_dump(mode='json'))
    if read_only:
        if local_bytes(path,max(len(raw),1))!=raw:raise ValueError('dfine_dev_retained_registration_changed')
    else:write_new(path,raw)
    return pin(path)


def incomplete(reason,batches):
    return {'schema_version':1,'state':'incomplete_or_unverified','reason':reason,'metrics':None,'complete':False,
        'full_dev_counts':{'samples':175,'positive':53,'negative':122,'ground_truth_instances':93},
        'common_clean_counts':{'samples':157,'positive':35,'negative':122,'ground_truth_instances':59},
        'common_clean_dev':None,'batches_verified':batches,'confidence':None,'factory_qualified':False,'release_qualified':False,
        'role':'exposed_development','source_labels_supplied_to_model':False,'physical_identity_verified':False}


def evaluate_complete(context,ledger,*,read_only=False):
    from mnc_harness.dfine_evaluation import DfineBatchEvidence,evaluate_dfine_batches
    from mnc_harness.evaluation import FilePin
    from mnc_harness.development_data import DevelopmentDataPolicy,load_development_dataset
    if len(ledger.value['batches'])!=7:raise ValueError('dfine_dev_all_seven_batches_required')
    folder=ledger.root/ledger.value['evaluation_run_id'];reports={};batches=[];seen=set()
    for index,row in enumerate(ledger.value['batches']):
        root=folder/'batches'/row['job_id'];report=read(row['report_path'],expected=row['report_sha256'])
        spec,approval=verify_batch(report,root)
        if row['batch_index']!=index or approval['batch_index']!=index or approval['sample_count']!=25 or approval['sample_offset']!=0:
            raise ValueError('dfine_dev_registered_batch_sequence_changed')
        identities={sample['sample_id'] for sample in read(root/'request.json')['samples']}
        if len(identities)!=25 or seen&identities:raise ValueError('dfine_dev_duplicate_or_missing_images')
        seen.update(identities);audit_raw=canonical(report['post_exit_audit'])
        if read_only:
            if local_bytes(root/'post-exit-audit.json',4*1024**2)!=audit_raw:raise ValueError('dfine_dev_retained_audit_changed')
        else:write_new(root/'post-exit-audit.json',audit_raw)
        def pin(name):return FilePin(path=(root/name).resolve(),sha256=digest(local_bytes(root/name,MAX_RESULT_BYTES)))
        batches.append(DfineBatchEvidence(owned_root=root.resolve(),request=pin('request.json'),result=pin('predictions-scoring-projection.json'),
            guard_receipt=pin('guard-receipt.json'),post_exit_audit=pin('post-exit-audit.json'),runtime_receipt=pin('runtime-receipt.json')))
        reports[str(root.resolve())]=row['report_sha256']
    if len(seen)!=175:raise ValueError('dfine_dev_all175_required')
    registration=evaluation_registration(context,folder,checkpoint_model_path(context,folder),read_only=read_only)
    if digest(local_bytes(PROJECT/'mnc_harness/dfine_evaluation.py',1024**2))!=BRIDGE_SHA:raise ValueError('dfine_dev_frozen_scorer_changed')
    dataset=load_development_dataset(PROJECT/'configs/data/solidair-surface-v1.manifest.json',
        policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    result=evaluate_dfine_batches(dataset,registration,batches,verifier=ConcreteDfineExecutionVerifier(registration,reports))
    result['raw_output_receipts']=[{'job_id':row['job_id'],'batch_report':{'path':row['report_path'],'sha256':row['report_sha256']},
        'raw_output':{'path':str(folder/'batches'/row['job_id']/'predictions.json'),
            'sha256':read(row['report_path'],expected=row['report_sha256'])['artifacts']['predictions.json']['sha256']},
        'scoring_projection':{'path':str(batch.result.path),'sha256':batch.result.sha256},
        'request':{'path':str(batch.request.path),'sha256':batch.request.sha256}}
        for row,batch in zip(ledger.value['batches'],batches)]
    result['checkpoint_selection']=context['trained']['selection']
    result['original_training_report']=context['trained']['original']
    result['training_runtime_profile']={'path':str(TRAIN_RUNTIME_PROFILE),'sha256':TRAIN_RUNTIME_PROFILE_SHA,
        'training_guardian_sha256':TRAIN_GUARD_SHA,'training_wrapper_sha256':TRAIN_WRAPPER_SHA}
    return result


def prepare():return parent_evidence()


def validate_success(report,*,context):
    """Read-only full175 replay once for registration; never an inference call."""
    from types import SimpleNamespace
    identity=evaluation_identity(context);root=QA/'runs'/identity
    state=read(root/'run.json',2*1024**2)
    if (state.get('state')!='complete' or state.get('identity_sha256')!=identity
            or type(state.get('batches')) is not list or len(state['batches'])!=7):
        raise ValueError('dfine_dev_actual_complete_seven_batch_ledger_required')
    run=state.get('evaluation_run_id')
    if type(run) is not str or str(UUID(run))!=run:raise ValueError('dfine_dev_evaluation_run_required')
    path=root/run/'evaluation-result.json';raw=local_bytes(path,16*1024**2,state.get('result_sha256'))
    if parse(raw)!=report:raise ValueError('dfine_dev_original_result_changed')
    fresh=evaluate_complete(context,SimpleNamespace(root=root,value=state),read_only=True)
    if canonical(fresh)!=canonical(report):raise ValueError('dfine_dev_fixed_full_replay_changed')
    return {'state':'verified_completed_fixed_DEV175_and_clean157','checkpoint_sha256':context['trained']['checkpoint']['sha256'],
        'training_report':context['trained']['original'],'report':{'path':str(path),'sha256':digest(raw)},
        'metrics':{'native_policy':fresh['native_policy'],'common_clean_dev':fresh['common_clean_dev']},
        'complete_full175':True,'complete_clean157':True,'cleanup_verified':True,'scorer_sha256':BRIDGE_SHA,
        'dataset_manifest_sha256':context['admission'].DATASET_SHA,'gt_manifest_sha256':context['admission'].DATASET_SHA,
        'common_clean_cohort_sha256':context['admission'].COHORT_SHA,
        'inference_policy_sha256':context['admission'].POLICY_SHA,'confidence':None,
        'factory_qualified':False,'release_qualified':False,
        'execution_profile':'Linux_owned_UID_start_PGID_cgroup_NVML_not_Windows',
        'source_pins':{str(Path(__file__).resolve()):digest(local_bytes(__file__,2*1024**2)),str(GUARD_SOURCE):GUARD_SHA,
            str(ADMISSION_SOURCE):ADMISSION_SHA,str(TRAIN_WRAPPER):TRAIN_WRAPPER_SHA,
            str(TRAIN_RUNTIME_PROFILE):TRAIN_RUNTIME_PROFILE_SHA,
            str(PROJECT/'mnc_harness/dfine_evaluation.py'):BRIDGE_SHA}}


def operator_admission_evidence(report,*,context):
    """One-time model registration evidence; UI readiness must use its frozen bundle.

    This supplies execution provenance and exposed DEV measurements. It grants
    neither ROI inference nor Windows-native publication compatibility.
    """
    return validate_success(report,context=context)


def result_summary(result,ledger,path):
    """Bounded terminal report; full per-image diagnostics remain on disk."""
    metric_names={'image_recall','normal_image_fpr','image_precision','image_f1','balanced_accuracy',
        'location_recall','box_precision','image_location_hit_recall'}
    count_names={'expected_samples','completed_samples','positive_images','negative_images','candidate_groups',
        'ground_truth_instances','tp','fn','fp','tn','matched_instances','predicted_boxes'}
    def view(value):
        if type(value) is not dict:return None
        metrics=value.get('metrics')
        return {'complete':value.get('complete') is True,
            'counts':{k:v for k,v in (value.get('counts') or {}).items() if k in count_names and type(v) is int},
            'metrics':None if metrics is None else {k:v for k,v in metrics.items() if k in metric_names and
                (v is None or type(v) in (int,float) and math.isfinite(v))}}
    rows=ledger.value['batches'];clean=result.get('common_clean_dev')
    cleanup=True if rows and all(row.get('cleanup_verified') is True for row in rows) else False if any(row.get('cleanup_verified') is False for row in rows) else None
    return {'state':'fixed_DEV_complete' if result.get('native_policy',{}).get('complete') else result.get('state','incomplete_or_unverified'),
        'complete':result.get('native_policy',{}).get('complete') is True,'metrics':None if view(result.get('native_policy')) is None else view(result['native_policy'])['metrics'],
        'native_policy':view(result.get('native_policy')),'common_top5':view(result.get('common_top5')),
        'common_clean_dev':None if type(clean) is not dict else {key:view(clean.get(key)) for key in ('native_policy','common_top5')},
        'batches_recorded':len(rows),'cleanup_verified':cleanup,'evaluation_run_id':ledger.value['evaluation_run_id'],
        'result_path':str(path),'result_sha256':file_digest(path),'checkpoint_sha256':result.get('binding',{}).get('model_sha256') or ledger.value.get('checkpoint_sha256'),
        'role':'exposed_development','factory_qualified':False,'release_qualified':False,'reason':result.get('reason'),
        'checkpoint_selection':result.get('checkpoint_selection')}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--epoch',type=int,choices=(10,20,40))
    args=parser.parse_args(argv)
    if not args.execute:
        print(json.dumps({'state':'not_executed','model_loaded':False,'gpu_used':False,'metrics':None}));return 0
    logging.disable(logging.CRITICAL)
    try:
        dependencies=dependency_preflight();context=parent_evidence(args.epoch);context['parent_dependencies']=dependencies
    except (ValueError,OSError,KeyError,TypeError,ImportError) as error:
        print(json.dumps({'state':'inference_admission_not_ready','error_type':type(error).__name__,
            'execution_attempted':False,'model_loaded':False,'gpu_used':False,'metrics':None}));return 2
    def stopped(signum,frame):raise InterruptedError('dfine_dev_parent_interrupted')
    handlers={number:signal.signal(number,stopped) for number in (signal.SIGINT,signal.SIGTERM)}
    try:
        with training_idle_lease(context),EvaluationLedger(evaluation_identity(context)) as ledger:
            if not ledger.begin():
                # Revalidate all immutable byte/receipt pins before cached reuse.
                result=evaluate_complete(context,ledger);path=ledger.root/ledger.value['evaluation_run_id']/'evaluation-result.json'
                if local_bytes(path,16*1024**2,ledger.value['result_sha256'])!=canonical(result):raise ValueError('dfine_dev_cached_result_changed')
                print(json.dumps(result_summary(result,ledger,path),ensure_ascii=False));return 0
            folder=ledger.root/ledger.value['evaluation_run_id'];folder.mkdir(exist_ok=False)
            ledger.value['checkpoint_sha256']=context['trained']['checkpoint']['sha256'];ledger.save()
            result=None
            try:
                for index in range(7):
                    job=str(uuid4());ledger.reserve(index,job)
                    batch=folder/'batches'/job;report=run_batch(context,ledger.value['evaluation_run_id'],index,batch,checkpoint_model_path(context,folder))
                    ledger.finish(index,report,batch/'batch-report.json')
                    if report['state']!='batch_output_and_cleanup_verified':
                        result=incomplete('batch_failed_or_unverified',index);break
                if result is None:result=evaluate_complete(context,ledger)
            except BaseException as error:
                result=incomplete(type(error).__name__,sum(row['state']=='batch_output_and_cleanup_verified' for row in ledger.value['batches']))
            result['checkpoint_selection']=context['trained']['selection']
            result['original_training_report']=context['trained']['original']
            complete=bool(result.get('native_policy',{}).get('complete'))
            ledger.value.update(state='complete' if complete else 'blocked',metrics=None if not complete else 'verified_fixed_DEV_report')
            result_path=folder/'evaluation-result.json';write_new(result_path,canonical(result));ledger.value['result_sha256']=digest(canonical(result));ledger.save()
            print(json.dumps(result_summary(result,ledger,result_path),ensure_ascii=False));return 0 if complete else 2
    except (ValueError,OSError,KeyError,TypeError) as error:
        print(json.dumps({'state':'inference_controller_not_ready','error_type':type(error).__name__,
            'error_code':str(error) if isinstance(error,ValueError) and re.fullmatch(r'dfine_(?:dev|train)_[a-z0-9_]+',str(error)) else None,
            'execution_attempted':False,'metrics':None}));return 2
    finally:
        for number,handler in handlers.items():signal.signal(number,handler)


if __name__=='__main__':raise SystemExit(main())
