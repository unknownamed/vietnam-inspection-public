"""Version 4: same-run protected recovery and retained partial audit evidence.

Forked from frozen64944abc05337424102f0ecd095600f9d9f6a066e29ad208a89b3e98892e5abf.
The original pressure-stopped chunk and cost ledger remain unchanged.

Forked from archived train-v2 SHA-256
559ddfe1acb987dae7b569a8c4d858e14e5162700b598a5ab07b377d1798dcb3.
Failed AMP profiles and original parent source freezes remain unchanged.

Forked from run-lab-dfine-train.py draft SHA-256
e5d511cd94582d24de1ba2b73e25cc15133abdd78ad039763c54a67961f92859.
The original file and previous fit/guard source freezes remain unchanged.

Default invocation is inert. A real completed fit and whole-asset proof must
exist before credentials/network use. Completion here never means performance
targets or factory qualification have been achieved.
"""

import argparse
from dataclasses import asdict
import hashlib
import importlib.util
import json
import logging
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import sys
import time
from uuid import UUID, uuid4

PROJECT=Path(__file__).resolve().parent.parent
FIT_CLIENT=PROJECT/'tools/run-lab-dfine-fit-v4.py'
FIT_CLIENT_SHA='269270aaaba89e49342e8faac2d8d1d68c764c399f847bc3af8871b6eb6334c3'
CUDA_CLIENT=PROJECT/'tools/run-lab-cuda-smoke.py'
CUDA_CLIENT_SHA='b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
if hashlib.sha256(CUDA_CLIENT.read_bytes()).hexdigest()!=CUDA_CLIENT_SHA:raise ValueError('dfine_train_frozen_cuda_client_changed')
_loader=importlib.util.spec_from_file_location('mnc_fixed_training_v4_cuda_utility',CUDA_CLIENT)
cuda=importlib.util.module_from_spec(_loader);_loader.loader.exec_module(cuda)
fit=None
ROOT,PYTHON,PYTHON_SHA=cuda.ROOT,cuda.PYTHON,cuda.PYTHON_SHA
ASSET_ROOT=ROOT+'/assets/dfine-train-seed42-v2'
TRAINING_SCOPE='dfine_x_original_train_shared_chunk_v1'
GUARD_SOURCE=PROJECT/'mnc_harness/lab_training_guard_v4.py'
GUARD_SHA='d130a62de16c913a8aae093f6c0d374f42a49315e10d0630632e94e7a2ee1f9c'
RECOVERY_CONTRACT_SOURCE=PROJECT/'mnc_harness/dfine_training_recovery.py'
RECOVERY_CONTRACT_SHA='8f3e58e4f7bef6155cc6e7d6d39303aecbefe0f61f9ca530859a8a6701a7e1b8'
RECOVERY_PARENT_SOURCE=PROJECT/'tools/run-lab-dfine-training-recovery.py'
RECOVERY_PARENT_SHA='b920db3f6fb961c6af9d0bae2d879c8b1406f56d2d034c7e7c8b9cc5d9118b0b'
RECOVERY_HELPER_SOURCE=PROJECT/'tools/verify-dfine-training-recovery.py'
RECOVERY_HELPER_SHA='d1c7704f3f1a1a78000287cddc11f56c4da1f69f9356af7ae63d00fa3cc88765'
RECOVERY_SUCCESS=PROJECT/'qa-output/dfine-training-recovery/success.json'
RECOVERY_ORIGINAL_JOB='00000000-0000-4000-8000-5b95028fe82a'
RECOVERY_RUN_ID='00000000-0000-4000-8000-9b15371571e9'
RECOVERY_REPORT_SHA='577cd779e12555557a7d8a598a5a3fd2ab4b1bb7d7aed7423dfe57608224cdf3'
FIT_SUCCESS=PROJECT/'qa-output/dfine-lab-fit-v4/success.json'
QA=PROJECT/'qa-output/dfine-lab-training-v3'
MAX_CHECKPOINT_BYTES=2*1024**3
_SHA=re.compile(r'[0-9a-f]{64}\Z')
PRECISION_EVIDENCE={'precision_policy':'full_fp32_model_loss_backward_v1',
    'runtime_precision_override':True,'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,
    'scaler_enabled':False,'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.}


def precision_matches(value):
    return type(value) is dict and all(
        (type(value.get(key)) in (int,float) and math.isfinite(value[key]) and value[key]==expected
            if type(expected) is float else type(value.get(key)) is type(expected) and value[key]==expected)
        for key,expected in PRECISION_EVIDENCE.items())


def load_fit_parent():
    """Load only the frozen parent before admission; default CLI never calls it."""
    global fit,POST_AUDIT
    if not isinstance(FIT_CLIENT_SHA,str) or not _SHA.fullmatch(FIT_CLIENT_SHA) or cuda.hash_file(FIT_CLIENT)!=FIT_CLIENT_SHA:
        raise ValueError('dfine_train_frozen_fit_client_changed')
    if fit is None:
        loader=importlib.util.spec_from_file_location('mnc_fixed_training_v4_fit_parent',FIT_CLIENT)
        module=importlib.util.module_from_spec(loader);loader.loader.exec_module(module)
        if (module.CURRENT_GUARD_SHA!='caed62f6e0093355e5b46783af28054707007f54480d7f6b452a62fa4d234572'
                or module.FP32_ROOT!=ROOT+'/assets/dfine-fp32-v5' or module.PRECISION_EVIDENCE!=PRECISION_EVIDENCE):
            raise ValueError('dfine_train_fp32_parent_profile_changed')
        fit=module;POST_AUDIT=_build_post_audit()
    return fit


def guard_module():
    if GUARD_SHA is None or cuda.hash_file(GUARD_SOURCE)!=GUARD_SHA:raise ValueError('dfine_train_guard_not_frozen_or_changed')
    loader=importlib.util.spec_from_file_location('mnc_fixed_training_v4_guard_parent',GUARD_SOURCE)
    module=importlib.util.module_from_spec(loader);sys.modules[loader.name]=module;loader.loader.exec_module(module)
    return module


def recovery_contract():
    if any(type(pin) is not str or not _SHA.fullmatch(pin) for pin in
           (RECOVERY_CONTRACT_SHA,RECOVERY_PARENT_SHA,RECOVERY_HELPER_SHA)):
        raise ValueError('dfine_train_recovery_source_registration_unavailable')
    if (cuda.hash_file(RECOVERY_CONTRACT_SOURCE)!=RECOVERY_CONTRACT_SHA
            or cuda.hash_file(RECOVERY_PARENT_SOURCE)!=RECOVERY_PARENT_SHA
            or cuda.hash_file(RECOVERY_HELPER_SOURCE)!=RECOVERY_HELPER_SHA):
        raise ValueError('dfine_train_recovery_source_changed')
    loader=importlib.util.spec_from_file_location('mnc_fixed_training_recovery_contract',RECOVERY_CONTRACT_SOURCE)
    module=importlib.util.module_from_spec(loader);sys.modules[loader.name]=module;loader.loader.exec_module(module)
    return module


def recovery_evidence(context,guard):
    """Read actual protected CPU proof; a success pointer alone cannot authorize."""
    contract=recovery_contract();pointer=cuda.read_json(RECOVERY_SUCCESS);job=pointer.get('job_id')
    if type(job) is not str or str(UUID(job))!=job:raise ValueError('dfine_train_recovery_parent_job_invalid')
    original=RECOVERY_SUCCESS.parent/(job+'.json');raw=original.read_bytes();report=json.loads(raw)
    if (original.is_symlink() or len(raw)>4*1024**2 or pointer.get('original_report_sha256')!=hashlib.sha256(raw).hexdigest()
            or any(pointer.get(k)!=v for k,v in report.items())):
        raise ValueError('dfine_train_actual_recovery_original_report_required')
    value=contract.validate_cpu_report(report,guard=guard,expected_helper_sha256=RECOVERY_HELPER_SHA,
        expected_contract_sha256=RECOVERY_CONTRACT_SHA,expected_parent_sha256=RECOVERY_PARENT_SHA)
    cp=value.get('checkpoint') or {};side=cp.get('sidecar_value') or {}
    if(value.get('original_job_id')!=RECOVERY_ORIGINAL_JOB or value.get('training_run_id')!=RECOVERY_RUN_ID
            or value.get('original_report_sha256')!=RECOVERY_REPORT_SHA
            or value.get('runtime_registration')!=context['fit_evidence']['registration']
            or side.get('binding')!=context['fit_evidence']['binding'] or not precision_matches(side)
            or side.get('cursor')!={'epoch':0,'index':800} or side.get('updates')!=50 or side.get('committed_exposures')!=800
            or cp.get('sha256')!=guard.RECOVERY_CHECKPOINT_SHA256 or cp.get('receipt',{}).get('sha256')!=guard.RECOVERY_SIDECAR_SHA256):
        raise ValueError('dfine_train_recovery_exact_original_durable_50_required')
    durable={'path':cp['path'],'sha256':cp['sha256'],'bytes':cp['bytes'],'receipt':cp['receipt'],
        **{k:side[k] for k in ('binding','settings_sha256','cursor','updates','committed_exposures','purpose','gradients_pending')},
        **PRECISION_EVIDENCE}
    previous_path=QA/(RECOVERY_ORIGINAL_JOB+'.json');previous_raw=previous_path.read_bytes();previous=json.loads(previous_raw)
    if previous_path.is_symlink() or hashlib.sha256(previous_raw).hexdigest()!=RECOVERY_REPORT_SHA:
        raise ValueError('dfine_train_original_pressure_failure_changed')
    # The raw audit is an immutable input referenced by the protected CPU receipt.
    metadata_candidates=list((PROJECT/'qa-output/dfine-training-metadata-audit'/RECOVERY_ORIGINAL_JOB).glob('*/audit.json'))
    metadata_path=next((p for p in metadata_candidates if not p.is_symlink() and cuda.hash_file(p)==guard.RECOVERY_METADATA_AUDIT_SHA256),None)
    if metadata_path is None:raise ValueError('dfine_train_original_recovery_metadata_missing')
    return {'report':report,'report_raw':raw,'report_path':original,'receipt':value,'durable_checkpoint':durable,
        'original_report':previous,'original_raw':previous_raw,'metadata_raw':metadata_path.read_bytes(),
        'cpu_original_sha256':hashlib.sha256(raw).hexdigest(),'metadata_path':metadata_path}


def recovery_predecessor(recovery,job,evidence,guard):
    cwd=ROOT+'/'+job
    documents={'original-pressure-stopped-report.json':recovery['original_raw'],
        'original-training-metadata-audit.json':recovery['metadata_raw'],
        'protected-cpu-recovery-report.json':recovery['report_raw'],
        'training-recovery-contract.py':RECOVERY_CONTRACT_SOURCE.read_bytes()}
    pin=lambda name:{'path':cwd+'/'+name,'sha256':hashlib.sha256(documents[name]).hexdigest()}
    cpu=recovery['report'];receipt_sha=cpu['post_exit_audit']['recovery_runtime_receipt_sha256']
    receipt_pin={'path':ROOT+'/'+cpu['job_id']+'/recovery-runtime-receipt.json','sha256':receipt_sha}
    value={'schema_version':1,'purpose':guard.RECOVERY_PREDECESSOR_PURPOSE,'original_job_id':RECOVERY_ORIGINAL_JOB,
        'training_run_id':RECOVERY_RUN_ID,'chunk_index':0,'expected_binding':evidence['binding'],
        'runtime_registration':evidence['registration'],'durable_checkpoint':recovery['durable_checkpoint'],
        'original_report':pin('original-pressure-stopped-report.json'),'metadata_audit':pin('original-training-metadata-audit.json'),
        'cpu_parent_report':pin('protected-cpu-recovery-report.json'),'cpu_recovery_receipt':receipt_pin,
        'source_contract':pin('training-recovery-contract.py')}
    return value,documents


def canonical_bytes(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def retain_source_snapshot(files,folder):
    """Retain every reviewed source even when two plans share a basename."""
    pins={str(local):cuda.hash_file(local) for local in files};retained={}
    for index,local in enumerate(files):
        retained[str(local)]=str(folder/('%02d-%s' % (index,local.name)))
        shutil.copyfile(local,retained[str(local)])
        if cuda.hash_file(retained[str(local)])!=pins[str(local)]:
            raise ValueError('dfine_train_retained_source_changed')
    return pins,retained


def retain_pre_audit_report(path):
    """Never overwrite the only raw version of an interrupted attempt report."""
    if path.is_symlink() or path.stat().st_size>4*1024**2:
        raise ValueError('dfine_train_prior_report_identity_or_size_invalid')
    raw=path.read_bytes();sha=hashlib.sha256(raw).hexdigest()
    folder=QA/'audit-history'/path.stem;folder.mkdir(parents=True,exist_ok=True)
    archive=folder/(sha+'.json')
    if archive.exists():
        if cuda.hash_file(archive)!=sha:raise ValueError('dfine_train_prior_report_archive_changed')
    else:
        with archive.open('xb') as stream:stream.write(raw)
    return {'path':str(archive),'sha256':sha,'bytes':len(raw)}


def fit_evidence(report):
    load_fit_parent()
    if (report.get('state')!='fit_probe_and_cleanup_verified' or report.get('exit_code')!=0
            or report.get('cleanup_verified') is not True or report.get('model_loaded') is not True
            or report.get('gpu_used') is not True or report.get('fit_probe_verified') is not True):
        raise ValueError('dfine_train_actual_fit_success_required')
    spec=fit.reconstruct_spec(report['spec']);audit=report.get('post_exit_audit') or {};binding=report.get('expected_binding')
    if (spec.job_id!=report.get('job_id') or type(binding) is not dict
            or cuda.evaluate_cleanup(audit,spec)['cleanup_verified'] is not True
            or not fit.fit_result_verified(audit,spec,binding)
            or not fit.numeric_result_verified(audit,binding)
            or (audit.get('receipt') or {}).get('state')!='worker_succeeded'
            or report.get('source_pins',{}).get(str(FIT_CLIENT))!=FIT_CLIENT_SHA):
        raise ValueError('dfine_train_fit_binding_or_cleanup_unverified')
    raw=audit.get('fit_receipt') or {};readback=audit.get('checkpoint_readback') or {};sidecar=audit.get('checkpoint_receipt') or {}
    numeric=audit.get('numeric_diagnostics') or {}
    if (not _SHA.fullmatch(raw.get('sha256','')) or cuda.fingerprint(raw.get('value'))!=raw['sha256']
            or type(readback.get('bytes')) is not int or not 0<readback['bytes']<=1024**3
            or not _SHA.fullmatch(sidecar.get('sha256','')) or cuda.fingerprint(sidecar.get('value'))!=sidecar['sha256']):
        raise ValueError('dfine_train_fit_raw_receipt_or_checkpoint_size_unverified')
    pins=dict(spec.command.readonly_file_pins);inputs={}
    for name,flag in (('assets','--assets'),('train_manifest','--train-manifest'),('settings','--settings')):
        path=spec.command.arguments[spec.command.arguments.index(flag)+1]
        if not _SHA.fullmatch(pins.get(path,'')):raise ValueError('dfine_train_fit_input_pin_missing')
        inputs[name]={'path':path,'sha256':pins[path]}
    return {'binding':binding,'registration':asdict(spec.command.runtime_registration),'inputs':inputs,
        'worker_path':spec.command.entrypoint,'worker_sha256':spec.command.entrypoint_sha256,
        'readonly_file_pins':[list(row) for row in spec.command.readonly_file_pins]+[
            [readback['path'],readback['sha256']],[spec.cwd+'/fit-probe/probe-roundtrip.receipt.json',sidecar['sha256']],
            [spec.cwd+'/fit-probe/numeric-diagnostics.json',numeric['sha256']]],
        'fit_job_id':spec.job_id,'fit_receipt':{'path':spec.cwd+'/fit-probe/fit-probe-receipt.json','sha256':raw['sha256']},
        'fit_checkpoint_bytes':readback['bytes'],'gpu_uuid':spec.gpu_uuid,
        'numeric_diagnostics':{'path':spec.cwd+'/fit-probe/numeric-diagnostics.json','sha256':numeric['sha256']},
        'runtime_environment_fingerprint':raw['value']['runtime_environment_fingerprint']}


def training_arguments(cwd,fit_pin,resume=None):
    args=list(fit.fit_arguments(cwd));args[0]='train';args[args.index('--output')+1]=cwd+'/training'
    args=tuple(args)+('--fit-receipt',fit_pin['path'],'--fit-receipt-sha256',fit_pin['sha256'])
    return args if resume is None else args+('--resume',resume['path'],'--resume-sha256',resume['sha256'])


def checkpoint_cursor(pin):
    cursor=pin.get('cursor')
    if (type(cursor) is not dict or set(cursor)!={'epoch','index'} or any(type(cursor[key]) is not int for key in cursor)
            or not 0<=cursor['epoch']<=40 or not 0<=cursor['index']<998 or cursor['index']%16
            or cursor['epoch']==40 and cursor['index']!=0):
        raise ValueError('dfine_train_checkpoint_cursor_invalid')
    expected_updates=cursor['epoch']*63+cursor['index']//16
    expected_exposures=cursor['epoch']*998+cursor['index']
    if (type(pin.get('updates')) is not int or pin['updates']!=expected_updates
            or type(pin.get('committed_exposures')) is not int or pin['committed_exposures']!=expected_exposures):
        raise ValueError('dfine_train_checkpoint_counts_inconsistent')
    return cursor,expected_updates,expected_exposures


def durable_checkpoint(audit,spec,binding):
    metadata=audit.get('checkpoint_receipt') or {};pin=metadata.get('value') or {};readback=audit.get('checkpoint_readback') or {}
    expected=spec.cwd+'/training/latest.pth'
    if (not precision_matches(pin) or pin.get('schema_version')!=1 or pin.get('path')!='latest.pth' or pin.get('purpose')!='training'
            or pin.get('binding')!=binding or pin.get('settings_sha256')!=binding['settings_sha256']
            or pin.get('gradients_pending') is not False or not _SHA.fullmatch(pin.get('sha256',''))
            or readback.get('path')!=expected or readback.get('sha256')!=pin['sha256']
            or readback.get('deserialized') is not False or readback.get('io_priority_idle_verified') is not True
            or type(readback.get('bytes')) is not int or not 0<readback['bytes']<=MAX_CHECKPOINT_BYTES
            or not _SHA.fullmatch(metadata.get('sha256','')) or cuda.fingerprint(pin)!=metadata['sha256']):
        raise ValueError('dfine_train_durable_checkpoint_pair_unverified')
    cursor,updates,exposures=checkpoint_cursor(pin)
    return {'path':expected,'sha256':pin['sha256'],'bytes':readback['bytes'],
        'receipt':{'path':spec.cwd+'/training/latest.receipt.json','sha256':metadata['sha256']},
        'binding':binding,'settings_sha256':binding['settings_sha256'],'cursor':cursor,'updates':updates,
        'committed_exposures':exposures,'purpose':'training','gradients_pending':False,**PRECISION_EVIDENCE}


def classify_chunk(report,spec,evidence):
    audit=report.get('post_exit_audit') or {};guard=audit.get('receipt') or {};runtime=audit.get('guardian_runtime_postexit') or {}
    if report.get('cleanup_verified') is not True:return 'not_verified',None,'owned_cleanup_unverified'
    runtime_pin=guard.get('training_runtime_postexit') or {}
    gap=runtime.get('observed_max_monitor_gap_seconds')
    if (runtime.get('state')!='training_runtime_postexit_verified' or runtime.get('registration')!=evidence['registration']
            or runtime.get('job_id')!=spec.job_id or runtime.get('gpu_work_continued') is not False
            or runtime.get('guardian_sha256')!=GUARD_SHA or guard.get('training_scope')!=TRAINING_SCOPE
            or guard.get('training_runtime_postexit_verified') is not True
            or runtime_pin.get('path')!=spec.cwd+'/guardian-runtime-postexit.json'
            or not _SHA.fullmatch(runtime_pin.get('sha256',''))
            or audit.get('guardian_runtime_postexit_sha256')!=runtime_pin['sha256']
            or cuda.fingerprint(runtime)!=runtime_pin['sha256']
            or type(runtime.get('monitor_checks')) is not int or runtime['monitor_checks']<=0
            or type(gap) not in (int,float) or not math.isfinite(gap) or not 0<=gap<=.5):
        return 'training_chunk_stopped_and_cleanup_verified',None,'runtime_postexit_unverified'
    try:durable=durable_checkpoint(audit,spec,evidence['binding'])
    except ValueError:return 'training_chunk_stopped_and_cleanup_verified',None,'durable_checkpoint_unverified'
    numeric=(audit.get('numeric_diagnostics') or {}).get('value') or {}
    if (audit.get('failure_details') is not None
            or audit.get('training_failure_receipts') not in (None,[])
            or audit.get('fit_failure_receipts') not in (None,[])
            or numeric.get('phase')=='training_gradient_failure_recorded'):
        # A numerical failure can race the scheduled deadline while Python is
        # still unwinding. That timing never turns the failure into a pause.
        return 'training_chunk_stopped_and_cleanup_verified',durable,'training_failure_artifact_requires_repair'
    result=(audit.get('training_receipt') or {}).get('value') or {}
    start=(report.get('initial_resume') or {}).get('updates',0)
    if durable['updates']<=start:return 'training_chunk_stopped_and_cleanup_verified',durable,'no_new_durable_optimizer_update'
    if (precision_matches(result) and result.get('training_completed') is True and result.get('binding')==evidence['binding']
            and result.get('cursor')=={'epoch':40,'index':0} and result.get('updates')==2520
            and result.get('committed_exposures')==39920 and durable['cursor']=={'epoch':40,'index':0}
            and result.get('checkpoint_sha256')==durable['sha256'] and report.get('exit_code')==0
            and guard.get('state')=='worker_succeeded'):
        return 'training_chunk_complete_and_cleanup_verified',durable,'forty_epoch_training_complete_performance_unverified'
    if guard.get('state')=='worker_timeout':
        return 'training_chunk_paused_and_cleanup_verified',durable,'reviewed_chunk_deadline_durable_resume_only'
    return 'training_chunk_stopped_and_cleanup_verified',durable,guard.get('state','training_engine_or_control_failure')


def published_checkpoint_report(pointer):
    """Read the immutable original variant retained by this fixed publisher."""
    sha=pointer.get('original_report_sha256');job=pointer.get('job_id')
    if type(job) is not str or str(UUID(job))!=job or not _SHA.fullmatch(sha or ''):
        raise ValueError('dfine_train_qualified_pointer_identity_invalid')
    expected=QA/'qualified-checkpoints'/(job+'-'+sha+'.json')
    if pointer.get('original_report_path')!=str(expected) or expected.is_symlink() or cuda.hash_file(expected)!=sha:
        raise ValueError('dfine_train_qualified_original_report_changed')
    original=cuda.read_json(expected)
    body={key:value for key,value in pointer.items() if key not in ('original_report_path','original_report_sha256')}
    if body!=original:raise ValueError('dfine_train_qualified_pointer_body_changed')
    return original


def publish_qualified_checkpoint(report,path,spec,evidence):
    """Publish only durable/cleanup qualification, never performance or factory."""
    state,durable,_=classify_chunk(report,spec,evidence)
    eligible={'training_chunk_paused_and_cleanup_verified','training_chunk_complete_and_cleanup_verified'}
    if state not in eligible:return None
    if (report.get('state')!=state or report.get('job_id')!=spec.job_id or report.get('expected_binding')!=evidence['binding']
            or cuda.evaluate_cleanup(report['post_exit_audit'],spec).get('cleanup_verified') is not True
            or path!=QA/(spec.job_id+'.json') or path.is_symlink()):
        raise ValueError('dfine_train_actual_qualified_report_required')
    raw=path.read_bytes();sha=hashlib.sha256(raw).hexdigest()
    if json.loads(raw)!=json.loads(canonical_bytes(report)):
        raise ValueError('dfine_train_original_qualified_report_changed')
    folder=QA/'qualified-checkpoints';folder.mkdir(parents=True,exist_ok=True)
    original=folder/(spec.job_id+'-'+sha+'.json')
    if original.exists():
        if original.is_symlink() or cuda.hash_file(original)!=sha:raise ValueError('dfine_train_qualified_snapshot_changed')
    else:
        with original.open('xb') as stream:stream.write(raw)
    destination=QA/'qualified-checkpoint.json'
    pointer={**json.loads(raw),'original_report_path':str(original),'original_report_sha256':sha}
    if destination.exists():
        previous=cuda.read_json(destination);prior=published_checkpoint_report(previous)
        if (prior.get('expected_binding')!=evidence['binding'] or prior.get('runtime_registration')!=evidence['registration']
                or type((prior.get('durable_checkpoint') or {}).get('updates')) is not int):
            raise ValueError('dfine_train_qualified_pointer_binding_changed')
        if prior['durable_checkpoint']['updates']>=durable['updates']:
            return destination  # Retain the prior exact variant; never downgrade.
    cuda.save_report(destination,pointer)
    return destination


def training_identity(evidence):
    return cuda.fingerprint({'binding':evidence['binding'],'runtime_registration':evidence['registration']})


class RunLedger:
    """One immutable-recipe run journal; an OS lock prevents concurrent owners."""
    def __init__(self,identity):
        if not _SHA.fullmatch(identity):raise ValueError('dfine_train_identity_invalid')
        self.root=QA/'runs'/identity;self.path=self.root/'run.json';self.stream=None;self.value=None
    def __enter__(self):
        self.root.mkdir(parents=True,exist_ok=True)
        path=self.root/'controller.lock'
        if path.is_symlink():raise ValueError('dfine_train_local_lock_alias')
        self.stream=path.open('a+b');self.stream.seek(0,2)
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
            self.stream.close();self.stream=None;raise ValueError('dfine_train_controller_already_active') from None
        try:
            self.value=cuda.read_json(self.path) if self.path.exists() else {'schema_version':1,'training_run_id':str(uuid4()),
                'identity_sha256':self.root.name,'state':'new','active_job_id':None,'attempts':[]}
            if (self.value.get('identity_sha256')!=self.root.name or type(self.value.get('attempts')) is not list
                    or str(UUID(self.value['training_run_id']))!=self.value['training_run_id']):
                raise ValueError('dfine_train_run_identity_changed')
        except BaseException:
            self.__exit__();raise
        return self
    def save(self):cuda.save_report(self.path,self.value)
    def __exit__(self,*exc):
        if self.stream is not None:
            self.stream.seek(0)
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(self.stream.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(self.stream.fileno(),fcntl.LOCK_UN)
            self.stream.close();self.stream=None
    def next_chunk(self):
        if getattr(self,'pending_recovery',None) is not None:
            return 1,{'purpose':'verified_recovery_pending','expected_binding':self.pending_recovery['durable_checkpoint']['binding'],
                'durable_checkpoint':self.pending_recovery['durable_checkpoint']}
        if self.value.get('active_job_id') is not None:raise ValueError('dfine_train_existing_attempt_requires_adoption_audit')
        if self.value['state']=='complete':return None,None
        rows=self.value['attempts']
        if not rows:return 0,None
        last=rows[-1];path=QA/(last['job_id']+'.json')
        if cuda.hash_file(path)!=last['report_sha256']:raise ValueError('dfine_train_prior_attempt_report_changed')
        report=cuda.read_json(path)
        if report.get('state')!='training_chunk_paused_and_cleanup_verified':raise ValueError('dfine_train_prior_failure_requires_concrete_recovery')
        return report['chunk_index']+1,report
    def reserve(self,job,index):
        recovery=getattr(self,'pending_recovery',None)
        if recovery is not None:
            if (str(UUID(job))!=job or index!=1 or self.value.get('active_job_id') not in (None,RECOVERY_ORIGINAL_JOB)
                    or self.value.get('state')!='blocked' or len(self.value['attempts'])!=1):
                raise ValueError('dfine_train_recovery_reservation_changed')
            link={'kind':'protected_cpu_verified_pressure_recovery','original_job_id':RECOVERY_ORIGINAL_JOB,
                'original_report_sha256':RECOVERY_REPORT_SHA,'original_attempt_index':0,'successor_job_id':job,
                'successor_chunk_index':1,'recovery_cpu_job_id':recovery['report']['job_id'],
                'recovery_cpu_original_report_sha256':recovery['cpu_original_sha256'],
                'resume_checkpoint_sha256':recovery['durable_checkpoint']['sha256'],'resume_updates':50,'resume_committed_exposures':800,
                'old_active_pointer_replaced_only_after_verified_quiescence':self.value.get('active_job_id')==RECOVERY_ORIGINAL_JOB}
            self.value.setdefault('recoveries',[]).append(link)
            self.value.update(active_job_id=job,state='active',reserved_chunk_index=1);self.save()
            self.pending_recovery=None
            return
        if str(UUID(job))!=job or type(index) is not int or index<0 or self.value.get('active_job_id') is not None:
            raise ValueError('dfine_train_reservation_invalid')
        self.value.update(active_job_id=job,state='active',reserved_chunk_index=index);self.save()
    def finish(self,report,path):
        if any(row['job_id']==report['job_id'] for row in self.value['attempts']):
            raise ValueError('dfine_train_attempt_already_recorded')
        state=report['state'];self.value['attempts'].append({'job_id':report['job_id'],'chunk_index':report['chunk_index'],
            'report_sha256':cuda.hash_file(path),'state':state,'started_at':report['started_at'],'ended_at':report.get('ended_at'),
            'elapsed_wall_seconds':report.get('elapsed_wall_seconds'),'stop_reason':report.get('stop_reason'),
            'durable_updates':(report.get('durable_checkpoint') or {}).get('updates'),'cleanup_verified':report.get('cleanup_verified')})
        self.value['state']='complete' if state=='training_chunk_complete_and_cleanup_verified' else 'paused' if state=='training_chunk_paused_and_cleanup_verified' else 'blocked'
        if report.get('cleanup_verified') is True:self.value['active_job_id']=None
        self.save()

    def attach_recovery(self,recovery):
        """Validate the ended stale pointer under the same existing OS lock."""
        if self.value.get('training_run_id')!=RECOVERY_RUN_ID:
            raise ValueError('dfine_train_recovery_must_preserve_original_run')
        attempts=self.value.get('attempts') or []
        if(not attempts or attempts[0].get('job_id')!=RECOVERY_ORIGINAL_JOB
                or attempts[0].get('report_sha256')!=RECOVERY_REPORT_SHA
                or attempts[0].get('state')!='not_verified' or attempts[0].get('cleanup_verified') is not None
                or attempts[0].get('ended_at') is None):
            raise ValueError('dfine_train_recovery_original_failure_history_changed')
        original=recovery['original_report']
        if any(attempts[0].get(key)!=original.get(key) for key in
               ('job_id','chunk_index','state','cleanup_verified','started_at','ended_at','elapsed_wall_seconds','stop_reason')):
            raise ValueError('dfine_train_recovery_original_failure_cost_or_timing_changed')
        self.pending_recovery=None
        if self.value.get('recoveries'):
            link=self.value['recoveries'][0]
            if(len(self.value['recoveries'])!=1 or link.get('original_report_sha256')!=RECOVERY_REPORT_SHA
                    or link.get('recovery_cpu_original_report_sha256')!=recovery['cpu_original_sha256']
                    or len(attempts)>1 and (attempts[1].get('job_id')!=link.get('successor_job_id') or attempts[1].get('chunk_index')!=1)
                    or len(attempts)==1 and self.value.get('active_job_id')!=link.get('successor_job_id')):
                raise ValueError('dfine_train_recovery_existing_bridge_changed')
            return
        if(len(attempts)!=1 or self.value.get('state')!='blocked'
                or self.value.get('active_job_id') not in (None,RECOVERY_ORIGINAL_JOB)):
            raise ValueError('dfine_train_recovery_cannot_replace_live_or_other_attempt')
        self.pending_recovery=recovery


def approval(job,run_id,index,selected,policy,evidence,plan,fit_report_sha,prior=None,prior_sha=None):
    cwd=ROOT+'/'+job
    return {'schema_version':1,'purpose':TRAINING_SCOPE,'approved_by':'trusted_parent_after_actual_fit_and_cleanup_v1',
        'training_run_id':run_id,'chunk_index':index,'job_id':job,'gpu_uuid':selected,'binding':evidence['binding'],
        'runtime_registration':evidence['registration'],'policy_sha256':policy.fingerprint,
        'assets':evidence['inputs']['assets'],'train_manifest':evidence['inputs']['train_manifest'],'settings':evidence['inputs']['settings'],
        'fit_parent_report':{'path':cwd+'/fit-parent-report.json','sha256':fit_report_sha},'fit_receipt':evidence['fit_receipt'],
        'training_mode':'fresh_coco' if prior is None else
            'resume_recovered_training_checkpoint' if prior.get('purpose')=='pressure_stopped_training_protected_cpu_recovery_predecessor_v1'
            else 'resume_training_checkpoint',
        'resume_checkpoint':None if prior is None else {'path':prior['durable_checkpoint']['path'],'sha256':prior['durable_checkpoint']['sha256'],
            'receipt':prior['durable_checkpoint']['receipt']},
        'prior_chunk_report':None if prior is None else {'path':cwd+'/prior-chunk-report.json','sha256':prior_sha}}


# These exact transformations apply only to frozen reviewed fit metadata code.
# No candidate-authored script or checkpoint is executed by this reader.
def _build_post_audit():
    POST_AUDIT = fit.POST_AUDIT.replace('fit-probe', 'training').replace('probe-roundtrip', 'latest').replace("audit['fit_receipt']", "audit['training_receipt']")
    POST_AUDIT = POST_AUDIT.replace("audit['fit_failure_receipts']", "audit['training_failure_receipts']")
    POST_AUDIT = POST_AUDIT.replace('<=1024**3', '<=2*1024**3').replace("'max_checkpoint_bytes':1024**3", "'max_checkpoint_bytes':2*1024**3")
    POST_AUDIT = POST_AUDIT.replace("audit['training_receipt']=own_artifact('training-receipt.json'", "audit['training_receipt']=own_artifact('training-result.json'")
    _PROGRESS_READER = "\naudit['progress_journal']=None\njournal=folder/'training/progress.jsonl'\nif journal.exists():\n    directory(journal.parent);st=journal.lstat()\n    if (not stat.S_ISREG(st.st_mode) or st.st_uid!=1015 or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600\n     or st.st_size>32*1024**2):raise ValueError('dfine_train_progress_journal_invalid')\n    counts={'attempt_started':0,'crop_exposed':0,'optimizer_committed':0};first=None;last_commit=None;last_exposure=None\n    tail=b'';sha=hashlib.sha256();done=0;started=time.monotonic();fd=os.open(journal,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)\n    identity=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)\n    with os.fdopen(fd,'rb') as stream:\n        if identity(st)!=identity(os.fstat(stream.fileno())):raise ValueError('dfine_train_progress_fd_changed')\n        os.posix_fadvise(stream.fileno(),0,0,os.POSIX_FADV_SEQUENTIAL)\n        while True:\n            host_pressure();block=stream.read(1024*1024)\n            if not block:break\n            sha.update(block);offset=done;done+=len(block)\n            if done>32*1024**2:raise ValueError('dfine_train_progress_journal_limit')\n            os.posix_fadvise(stream.fileno(),offset,len(block),os.POSIX_FADV_DONTNEED)\n            lines=(tail+block).split(b'\\n');tail=lines.pop()\n            if len(tail)>65536:raise ValueError('dfine_train_progress_row_limit')\n            for line in lines:\n                if not line or len(line)>65536:raise ValueError('dfine_train_progress_row_invalid')\n                row=json.loads(line,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('dfine_train_progress_nonfinite')))\n                event=row.get('event') if type(row) is dict else None\n                if event not in counts:raise ValueError('dfine_train_progress_event_invalid')\n                if first is None:\n                    if event!='attempt_started' or type(row.get('attempt_id')) is not str or not __import__('re').fullmatch('[0-9a-f]{32}',row['attempt_id']):\n                        raise ValueError('dfine_train_progress_attempt_missing')\n                    first=row\n                elif event=='attempt_started' or row.get('attempt_id')!=first['attempt_id']:\n                    raise ValueError('dfine_train_progress_attempt_changed')\n                counts[event]+=1\n                if event=='optimizer_committed':last_commit=row\n                if event=='crop_exposed':last_exposure={k:row.get(k) for k in ('epoch','index','sample_id')}\n            delay=done/(64*1024**2)-(time.monotonic()-started)\n            if delay>0:time.sleep(delay)\n        os.posix_fadvise(stream.fileno(),0,0,os.POSIX_FADV_DONTNEED)\n        if identity(st)!=identity(os.fstat(stream.fileno())) or identity(st)!=identity(journal.lstat()):\n            raise ValueError('dfine_train_progress_changed_during_readback')\n    audit['progress_journal']={'path':str(journal),'sha256':sha.hexdigest(),'bytes':done,'event_counts':counts,\n      'first_attempt':first,'last_optimizer_commit':last_commit,'last_recorded_exposure':last_exposure,\n      'partial_tail_bytes':len(tail),'observed_exposure_count_is_lower_bound':True,'model_or_checkpoint_deserialized':False}\n"
    POST_AUDIT = POST_AUDIT.replace('host_pressure()\n# Recheck the exact owned unit/processes AFTER', _PROGRESS_READER + '\nhost_pressure()\n# Recheck the exact owned unit/processes AFTER')
    POST_AUDIT = POST_AUDIT.replace('signal.alarm(0)\n', '')
    _post_prefix, _post_suffix = POST_AUDIT.rsplit('print(json.dumps(audit))', 1)
    POST_AUDIT = _post_prefix + "\nruntime_pin=(receipt or {}).get('training_runtime_postexit') or {}\naudit['guardian_runtime_postexit']=None;audit['guardian_runtime_postexit_sha256']=None\nif (folder/'guardian-runtime-postexit.json').exists():\n    if runtime_pin.get('path')!=str(folder/'guardian-runtime-postexit.json'):\n        raise ValueError('dfine_train_guardian_runtime_path_changed')\n    raw=content(folder/'guardian-runtime-postexit.json',512*1024,runtime_pin.get('sha256'))\n    audit['guardian_runtime_postexit']=json.loads(raw);audit['guardian_runtime_postexit_sha256']=hashlib.sha256(raw).hexdigest()\nsignal.alarm(0)\nprint(json.dumps(audit))\n" + _post_suffix
    return POST_AUDIT

POST_AUDIT=None


def post_constants(spec,plan,prior=None):
    value=fit.post_constants(spec,plan)
    bulk={path for path,_ in spec.command.readonly_file_pins
        if re.fullmatch(re.escape(ROOT)+r'/[0-9a-f-]{36}/fit-probe/probe-roundtrip\.pth',path)}
    if prior is not None:
        bulk.add(prior['durable_checkpoint']['path'])
    removed=[row for row in value['pins'] if row[0] in bulk]
    value['pins']=[row for row in value['pins'] if row[0] not in bulk]
    value['bulk_asset_pins_verified_by_guardian_final_command_check']+=removed
    return value


def reconstruct_spec(value,guard):
    data=dict(value);command=dict(data.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(row) for row in command['readonly_file_pins'])
    command['runtime_registration']=guard.LinuxRuntimeRegistration(**command['runtime_registration'])
    command['training_approval_pin']=tuple(command['training_approval_pin'])
    data['policy']=guard.GuardPolicy(**data['policy'])
    spec=guard.JobSpec(**data,command=guard.ReviewedCommand(**command))
    if (spec.own_uid!=1015 or spec.approved_root!=ROOT or spec.cwd!=ROOT+'/'+spec.job_id
            or spec.guardian_path!=spec.cwd+'/lab_training_guard_v4.py' or spec.guardian_sha256!=GUARD_SHA
            or spec.command.python_executable!=PYTHON or spec.command.python_sha256!=PYTHON_SHA
            or spec.command.entrypoint!=fit.FP32_ROOT+'/code/mnc_harness/adapters/dfine_worker.py'
            or spec.command.entrypoint_sha256!=fit.WORKER_SHA or spec.policy.mode!='shared_training'
            or spec.policy!=guard.shared_training_policy(shared_authorized_ref=spec.policy.shared_authorized_ref,
                max_runtime_seconds=spec.policy.max_runtime_seconds)
            or spec.policy.max_runtime_seconds not in (1800,3600)):
        raise ValueError('dfine_train_existing_spec_outside_fixed_scope')
    return spec


def _fit_parent_evidence():
    load_fit_parent()
    # All gates are local JSON/hash checks, before credentials or SSH.
    report=fit.completed_parent_report(FIT_SUCCESS,fit.QA)
    evidence=fit_evidence(report)
    original=fit.QA/(evidence['fit_job_id']+'.json')
    if report.get('original_report_sha256')!=cuda.hash_file(original):
        raise ValueError('dfine_train_original_fit_report_sha_changed')
    plan=fit.fixed_plan()
    assets=fit.asset_evidence(fit.completed_parent_report(fit.ASSET_SUCCESS,PROJECT/'qa-output/lab-guard'),plan)
    correction=fit.correction_evidence(fit.completed_correction_report(),fit.correction_plan(),assets)
    numerics_plan=fit.numerics_plan()
    numerics=fit.numerics_evidence(fit.completed_numerics_report(),numerics_plan,assets)
    fp32_plan=fit.fp32_plan()
    fp32=fit.fp32_evidence(fit.completed_fp32_report(),fp32_plan,assets)
    prior_diagnostic=fit.prior_diagnostic_evidence()
    prior_numeric=fit.prior_numeric_failure_evidence()
    arithmetic=fit.cuda_success_evidence(fit.completed_parent_report(fit.CUDA_SUCCESS,PROJECT/'qa-output/lab-cuda-smoke'))
    preparation=cuda.installer_evidence(cuda.load_preparation_success(),cuda.read_json(PROJECT/'requirements/model-runtime-lab.lock.json'))
    finalizer_report=cuda.read_json(PROJECT/'qa-output/lab-guard/runtime-permissions-finalization.json')
    finalizer=cuda.finalizer_evidence(finalizer_report)
    if asdict(arithmetic)!=evidence['registration'] or finalizer['registration']!=evidence['registration']:
        raise ValueError('dfine_train_actual_fit_runtime_changed')
    return {'fit_report':report,'fit_evidence':evidence,'plan':plan,'assets':assets,'correction':correction,
        'numerics_plan':numerics_plan,'numerics':numerics,'fp32_plan':fp32_plan,'fp32':fp32,'prior_diagnostic':prior_diagnostic,'prior_numeric_failure':prior_numeric,
        'preparation':preparation,'finalizer':finalizer,'finalizer_report':finalizer_report,
        'fit_original_report_sha256':cuda.hash_file(original)}


def parent_evidence():
    context=_fit_parent_evidence();guard=guard_module()
    context['recovery']=recovery_evidence(context,guard)
    identity=training_identity(context['fit_evidence'])
    ledger_path=QA/'runs'/identity/'run.json'
    if not ledger_path.is_file() or ledger_path.is_symlink():
        raise ValueError('dfine_train_recovery_existing_same_run_ledger_required')
    return context


def select_training_gpu(preflight,policy,evidence):
    # This guard version admits only the exact GPU whose real fit was proven.
    wanted=evidence['gpu_uuid'];narrowed=dict(preflight)
    for key in ('baseline','current'):
        value=dict(preflight[key]);value['gpus']=[gpu for gpu in value['gpus'] if gpu.get('uuid')==wanted]
        if len(value['gpus'])!=1:raise ValueError('dfine_train_fitted_gpu_fresh_headroom_unavailable')
        narrowed[key]=value
    try:selected=cuda.select_gpu(narrowed,policy)
    except ValueError:raise ValueError('dfine_train_fitted_gpu_fresh_headroom_unavailable') from None
    if selected!=wanted:raise ValueError('dfine_train_fitted_gpu_fresh_headroom_unavailable')
    return selected


def cost_summary(report):
    audit=report.get('post_exit_audit') or {};journal=audit.get('progress_journal') or {}
    counts=journal.get('event_counts') or {};first=journal.get('first_attempt') or {};last=journal.get('last_optimizer_commit') or {}
    durable=report.get('durable_checkpoint') or {};initial=report.get('initial_resume') or {}
    observed=counts.get('crop_exposed');commits=counts.get('optimizer_committed')
    return {'observed_crop_exposures':observed,'observed_optimizer_commits':commits,
        'observed_exposure_count_is_lower_bound':True,'journal_sha256':journal.get('sha256'),
        'partial_journal_tail_bytes':journal.get('partial_tail_bytes'),
        'initial_durable_updates':initial.get('updates',0),'last_observed_updates':last.get('updates',first.get('updates')),
        'last_durable_updates':durable.get('updates'),
        'observed_updates_after_last_durable_checkpoint':None if type(last.get('updates')) is not int or type(durable.get('updates')) is not int
            else max(0,last['updates']-durable['updates']),
        'observed_exposures_after_last_durable_checkpoint':None if type(observed) is not int or type(durable.get('committed_exposures')) is not int
            else max(0,observed-(durable['committed_exposures']-initial.get('committed_exposures',0))),
        'partial_accumulation_carried_into_resume':False,'fit_probe_weights_used_to_initialize_training':False,
        'elapsed_wall_seconds':report.get('elapsed_wall_seconds')}


def run_chunk(context,guard,ledger,*,seconds,audit_job=None):
    evidence=context['fit_evidence'];plan=context['plan'];spec=None;client=channel=sftp=None;constants=None
    job=str(uuid4()) if audit_job is None else audit_job;path=QA/(job+'.json');prior=None;prior_raw=None;recovery_uploads={}
    if audit_job is None:
        index,prior=ledger.next_chunk()
        if index is None:return None
        if prior is not None and prior.get('purpose')=='verified_recovery_pending':
            prior,recovery_uploads=recovery_predecessor(context['recovery'],job,evidence,guard)
        if prior is not None:
            prior_raw=canonical_bytes(prior)
            if prior['expected_binding']!=evidence['binding']:raise ValueError('dfine_train_prior_model_binding_changed')
        ledger.reserve(job,index)
        report={'schema_version':1,'job_id':job,'training_run_id':ledger.value['training_run_id'],'chunk_index':index,
            'started_at':time.time(),'state':'created_not_connected','execution_attempted':False,'cleanup_verified':None,
            'model_loaded':None,'gpu_used':None,'training_completed':False,'performance_targets_achieved':False,
            'factory_qualified':False,'expected_binding':evidence['binding'],'runtime_registration':evidence['registration'],
            'initial_resume':None if prior is None else prior['durable_checkpoint'],
            'fit_original_job_id':evidence['fit_job_id'],'fit_original_report_sha256':context['fit_original_report_sha256'],
            'fit_success_sha256':cuda.hash_file(FIT_SUCCESS),'other_processes_modified':False}
        if recovery_uploads:
            report['protected_recovery_provenance']={'original_job_id':RECOVERY_ORIGINAL_JOB,
                'original_report_sha256':RECOVERY_REPORT_SHA,'recovery_cpu_job_id':context['recovery']['report']['job_id'],
                'recovery_cpu_original_report_sha256':context['recovery']['cpu_original_sha256'],
                'resume_updates':50,'resume_committed_exposures':800,'original_failure_and_cost_preserved':True}
    else:
        if str(UUID(job))!=job:raise ValueError('dfine_train_audit_uuid_invalid')
        previous_report=retain_pre_audit_report(path)
        report=cuda.read_json(path)
        if report.get('job_id')!=job or report.get('expected_binding')!=evidence['binding']:
            raise ValueError('dfine_train_audit_original_binding_changed')
        if report.get('spec') is not None:spec=reconstruct_spec(report['spec'],guard)
        elif report.get('execution_attempted') is not False:raise ValueError('dfine_train_audit_missing_owned_spec')
        report.setdefault('audit_history',[]).append({'prior_report':previous_report,'state':report.get('state'),'cleanup_verified':report.get('cleanup_verified'),
            'post_exit_audit':report.pop('post_exit_audit',None)})
        if report.get('initial_resume') is not None:prior={'durable_checkpoint':report['initial_resume']}
    cuda.save_report(path,report)
    def stage(name):report['stage']=name;cuda.save_report(path,report)
    try:
        constants=cuda.no_launch_constants(job,context['finalizer_report'])
        if audit_job is None:
            stage('local_source_snapshot');snapshot=QA/(job+'-source');snapshot.mkdir(exist_ok=False)
            files=[Path(__file__),GUARD_SOURCE,RECOVERY_CONTRACT_SOURCE,RECOVERY_PARENT_SOURCE,RECOVERY_HELPER_SOURCE,
                context['recovery']['report_path'],context['recovery']['metadata_path'],QA/(RECOVERY_ORIGINAL_JOB+'.json'),
                FIT_CLIENT,fit.CUDA_CLIENT,fit.PLAN,fit.CORRECTION_PLAN,
                fit.NUMERICS_PLAN,fit.FP32_PLAN,fit.QUIESCENCE_PROOF,fit.DIAGNOSTIC_CLIENT,fit.QUIESCENCE_AUDITOR,
                fit.PRIOR_CLIENT,PROJECT/'qa-output/dfine-lab-fit-v3'/(fit.PRIOR_NUMERIC_JOB+'.json')]
            pins,retained=retain_source_snapshot(files,snapshot)
            report.update(source_pins=pins,local_source_snapshot=str(snapshot),local_source_snapshot_files=retained);cuda.save_report(path,report)
        stage('connect');client=cuda.connect();report['connected']=True;cuda.save_report(path,report)
        if audit_job is None:
            stage('setup')
            if cuda.remote_json(client,cuda.SETUP)!={'own_uid':1015,'root':ROOT,'python_sha256':PYTHON_SHA,
                    'python_version':[3,10,12],'isolated':True,'no_site':True}:raise ValueError('dfine_train_remote_platform_changed')
            cwd=ROOT+'/'+job;guard_path=cwd+'/lab_training_guard_v4.py';sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
            def upload(name,raw):
                with sftp.file(cwd+'/'+name,'wx') as out:out.write(raw)
                sftp.chmod(cwd+'/'+name,0o600)
            stage('stage_guard');upload('lab_training_guard_v4.py',GUARD_SOURCE.read_bytes())
            preflight_constants={'guard_path':guard_path,'guard_sha256':GUARD_SHA,'runtime':fit.RUNTIME,
                'evidence':context['preparation'],'finalizer':context['finalizer'],'lock_sha256':cuda.LOCK_SHA,
                'input_sha256':cuda.INPUT_SHA,'installer_sha256':cuda.INSTALLER_SHA,'python_sha256':PYTHON_SHA,
                'pins':[[guard_path,GUARD_SHA],[PYTHON,PYTHON_SHA],*context['preparation']['preparation_pins']]}
            stage('metadata_preflight');preflight=cuda.remote_json(client,cuda.PREFLIGHT,preflight_constants)
            actual_registration=cuda.registration_from_preflight(preflight,context['preparation'],context['finalizer'])
            if asdict(actual_registration)!=evidence['registration']:raise ValueError('dfine_train_fresh_runtime_changed')
            policy=guard.shared_training_policy(shared_authorized_ref='user:2026-10-16-sharing-performance-development',max_runtime_seconds=seconds)
            selected=select_training_gpu(preflight,policy,evidence)
            parent_raw=canonical_bytes(context['fit_report']);parent_sha=hashlib.sha256(parent_raw).hexdigest()
            approval_value=approval(job,report['training_run_id'],report['chunk_index'],selected,policy,evidence,plan,parent_sha,
                prior=prior,prior_sha=None if prior_raw is None else hashlib.sha256(prior_raw).hexdigest())
            approval_raw=canonical_bytes(approval_value);approval_sha=hashlib.sha256(approval_raw).hexdigest()
            readonly=[tuple(row) for row in evidence['readonly_file_pins']]
            readonly += [(evidence['fit_receipt']['path'],evidence['fit_receipt']['sha256']),
                (cwd+'/fit-parent-report.json',parent_sha),(cwd+'/training-approval.json',approval_sha)]
            if prior is not None:
                durable=prior['durable_checkpoint']
                readonly += [(cwd+'/prior-chunk-report.json',hashlib.sha256(prior_raw).hexdigest()),
                    (durable['path'],durable['sha256']),(durable['receipt']['path'],durable['receipt']['sha256'])]
                if recovery_uploads:
                    readonly += [(cwd+'/'+name,hashlib.sha256(raw).hexdigest()) for name,raw in recovery_uploads.items()]
                    readonly += [(prior['cpu_recovery_receipt']['path'],prior['cpu_recovery_receipt']['sha256'])]
                else:
                    post_pin=prior['post_exit_audit']['receipt']['training_runtime_postexit']
                    readonly += [(post_pin['path'],post_pin['sha256'])]
            readonly=tuple(dict(readonly).items())
            spec=guard.JobSpec(job_id=job,approved_root=ROOT,cwd=cwd,own_uid=1015,guardian_path=guard_path,guardian_sha256=GUARD_SHA,
                gpu_uuid=selected,policy=policy,command=guard.ReviewedCommand(python_executable=PYTHON,python_sha256=PYTHON_SHA,
                    entrypoint=evidence['worker_path'],entrypoint_sha256=evidence['worker_sha256'],
                    arguments=training_arguments(cwd,evidence['fit_receipt'],approval_value['resume_checkpoint']),
                    readonly_file_pins=readonly,runtime_registration=guard.LinuxRuntimeRegistration(**evidence['registration']),
                    training_scope=TRAINING_SCOPE,training_approval_pin=(cwd+'/training-approval.json',approval_sha),
                    review_ref='repository:tools/run-lab-dfine-train-v4.py:fixed-TRAIN542-durable-chunk',
                    reviewed_allocator_ref='reviewed-training-12000MiB-fraction025-context1024-reserve16384'))
            report.update(spec=asdict(spec),preflight=preflight,training_approval_sha256=approval_sha,state='preflight_verified_not_launched')
            stage('bind_spec');upload('fit-parent-report.json',parent_raw);upload('training-approval.json',approval_raw)
            if prior_raw is not None:upload('prior-chunk-report.json',prior_raw)
            for name,raw in recovery_uploads.items():upload(name,raw)
            upload('spec.json',canonical_bytes(asdict(spec)));cuda.save_report(snapshot/'spec.json',asdict(spec))
            if any(cuda.hash_file(local)!=sha for local,sha in pins.items()):raise ValueError('dfine_train_local_source_changed')
            channel=client.get_transport().open_session(timeout=10)
            launch=['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
                *guard.systemd_launch_arguments(spec,cwd+'/spec.json')]
            report.update(execution_attempted=True,state='launch_requested');stage('launch')
            channel.exec_command(shlex.join(launch));report['state']='running_owned_training_chunk';cuda.save_report(path,report)
            print(json.dumps({'state':report['state'],'job_id':job,'chunk_index':report['chunk_index']}),flush=True)
            started=last_lease=time.monotonic();channel.sendall(b'lease\n');discarded=0
            while not channel.exit_status_ready() and time.monotonic()-started<seconds+35:
                if time.monotonic()-last_lease>=.5:channel.sendall(b'lease\n');last_lease=time.monotonic()
                if channel.recv_ready():discarded+=len(channel.recv(65536))
                if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
                if discarded>2*1024**2:raise ValueError('dfine_train_guardian_output_limit')
                time.sleep(.05)
            report['exit_code']=channel.recv_exit_status() if channel.exit_status_ready() else None
            report['discarded_output_bytes']=discarded
    except BaseException as error:
        report['error_type']=type(error).__name__
        if isinstance(error,cuda.FixedHelperFailure):report['fixed_helper_failure']=error.diagnostic
        if isinstance(error,ValueError) and re.fullmatch('dfine_train_[a-z0-9_]+',str(error)):report['error_code']=str(error)
    finally:
        if channel is not None:
            try:channel.shutdown_write()
            except Exception:pass
            try:channel.close()
            except Exception:report['lease_channel_close_unverified']=True
        if sftp is not None:
            try:sftp.close()
            except Exception:report['sftp_close_unverified']=True
        try:
            if report.get('connected') is True:
                if client is None or client.get_transport() is None or not client.get_transport().is_active():
                    if client is not None:client.close()
                    client=cuda.connect()
                if report.get('execution_attempted') is False:
                    audit=cuda.remote_json(client,cuda.NO_LAUNCH_AUDIT,constants,timeout=20)
                    report['no_launch_audit']=audit;report.update(cuda.evaluate_no_launch(audit,job,execution_attempted=False))
                    if report.get('cleanup_verified') is True:report.update(model_loaded=False,gpu_used=False)
                elif spec is not None:
                    post=post_constants(spec,plan,prior);deadline=time.monotonic()+25;initial=None
                    while time.monotonic()<deadline:
                        initial=cuda.remote_json(client,cuda.POST_AUDIT,post,timeout=min(10,max(.1,deadline-time.monotonic())))
                        report['basic_post_exit_audit']=initial
                        report['post_exit_audit']=initial
                        report.update(cuda.evaluate_cleanup(initial,spec));cuda.save_report(path,report)
                        if initial.get('unit_inactive') is True:break
                        time.sleep(.5)
                    if initial is None or initial.get('unit_inactive') is not True:raise TimeoutError('dfine_train_owned_unit_still_active')
                    audit=cuda.remote_json(client,POST_AUDIT,post,timeout=45,limit=2*1024**2)
                    report['post_exit_audit']=audit;report.update(cuda.evaluate_cleanup(audit,spec))
                    report['expanded_post_exit_audit_verified']=True
                    first=(audit.get('progress_journal') or {}).get('first_attempt')
                    if first is not None:report.update(model_loaded=True,gpu_used=True)
        except BaseException as error:
            report['audit_error_type']=type(error).__name__
            report['expanded_post_exit_audit_verified']=False
            if report.get('basic_post_exit_audit') is None:report['cleanup_verified']=None
            if isinstance(error,cuda.FixedHelperFailure):report['audit_fixed_helper_failure']=error.diagnostic
        if client is not None:
            try:client.close();report['ssh_connection_closed']=True
            except Exception:report['ssh_connection_closed']=False
        report.update(ended_at=time.time());report['elapsed_wall_seconds']=max(0,report['ended_at']-report['started_at'])
    if spec is None or report.get('execution_attempted') is not True:
        report.update(state='training_chunk_not_launched',stop_reason=report.get('error_code','training_prelaunch_not_verified'),durable_checkpoint=None)
    else:
        state,durable,reason=classify_chunk(report,spec,evidence)
        report.update(state=state,durable_checkpoint=durable,stop_reason=reason,
            training_completed=state=='training_chunk_complete_and_cleanup_verified')
    report['cost_summary']=cost_summary(report);cuda.save_report(path,report)
    if not any(row['job_id']==job for row in ledger.value['attempts']):ledger.finish(report,path)
    elif audit_job is not None:
        row=next(row for row in ledger.value['attempts'] if row['job_id']==job)
        row.setdefault('audit_revisions',[]).append({'report_sha256':cuda.hash_file(path),'state':report['state'],'cleanup_verified':report.get('cleanup_verified')})
        # An audit may clear the same unknown active attempt; never adopts another UUID.
        if ledger.value.get('active_job_id')==job and report.get('cleanup_verified') is True:ledger.value['active_job_id']=None
        row['report_sha256']=cuda.hash_file(path);row['state']=report['state']
        ledger.value['state']='complete' if report['training_completed'] else 'paused' if report['state']=='training_chunk_paused_and_cleanup_verified' else 'blocked';ledger.save()
    if spec is not None:
        publish_qualified_checkpoint(report,path,spec,evidence)
    print(json.dumps({key:report.get(key) for key in ('state','job_id','chunk_index','cleanup_verified','stop_reason')},ensure_ascii=False),flush=True)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true');parser.add_argument('--audit-only')
    parser.add_argument('--chunk-seconds',type=int,choices=(1800,3600),default=1800)
    parser.add_argument('--continue-until-complete',action='store_true',help='Continue only verified advancing normal deadline chunks')
    args=parser.parse_args(argv)
    if not args.execute:
        print(json.dumps({'state':'not_executed','model_loaded':False,'gpu_used':False,'performance_targets_achieved':False}));return 0
    if args.audit_only and args.continue_until_complete:parser.error('Audit cannot launch continuation')
    logging.disable(logging.CRITICAL)
    # Fail before credentials, ledger allocation or any remote activity.
    try:context=parent_evidence();guard=guard_module()
    except Exception as error:
        print(json.dumps({'state':'training_admission_not_ready','error_type':type(error).__name__,
            'error_code':str(error) if isinstance(error,ValueError) and re.fullmatch('dfine_train_[a-z0-9_]+',str(error)) else None,
            'execution_attempted':False,'model_loaded':False,'gpu_used':False,'performance_targets_achieved':False}));return 2
    def interrupted(signum,frame):raise InterruptedError('dfine_train_client_interrupted')
    handlers={number:signal.signal(number,interrupted) for number in (signal.SIGINT,signal.SIGTERM)}
    try:
        with RunLedger(training_identity(context['fit_evidence'])) as ledger:
            ledger.attach_recovery(context['recovery'])
            if args.audit_only and ledger.value.get('active_job_id') not in (None,args.audit_only):
                raise ValueError('dfine_train_another_owned_attempt_active')
            audit_job=args.audit_only
            if audit_job==RECOVERY_ORIGINAL_JOB:
                raise ValueError('dfine_train_original_pressure_report_audit_is_separate_immutable_evidence')
            if audit_job is None and args.continue_until_complete:
                # Adopt only this persistent ledger's exact UUID through the
                # existing audit-only path. No lease or GPU work starts here.
                audit_job=None if ledger.pending_recovery is not None else ledger.value.get('active_job_id')
            while True:
                report=run_chunk(context,guard,ledger,seconds=args.chunk_seconds,audit_job=audit_job)
                audit_job=None
                if report is None:return 0
                if report['state']=='training_chunk_complete_and_cleanup_verified':return 0
                if not args.continue_until_complete or report['state']!='training_chunk_paused_and_cleanup_verified':return 2
                # Each successor performs new preflight and exact immutable binding.
                # Pressure/engine/lease/unknown cases never enter this continuation.
    finally:
        for number,handler in handlers.items():signal.signal(number,handler)


if __name__=='__main__':raise SystemExit(main())
