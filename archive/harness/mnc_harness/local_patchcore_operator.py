"""Concrete protected local one-photo executor; no process/model starts on import.

Only a same-bundle, independently replayed public pilot can be registered. This
is a public-surface review scope, never factory qualification or calibrated risk.
"""
from __future__ import annotations
import ast
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
from threading import RLock
import time
from types import ModuleType
from uuid import uuid4

from .evaluation import FilePin
from .model_port import ModelRegistration
from .local_operator_wire import BACKEND,OPERATOR_FAMILY,canonical,digest,sha,validate_request

PROJECT=Path(__file__).resolve().parent.parent
FULL_PARENT=PROJECT/'tools/run-patchcore-local-tiled-development.py'
FULL_PARENT_SHA='f3ba456dfc409cd9f69e52436c9708626693dd9077622f54d422578209d55d5a'
ROOT=PROJECT/'runtime/local-patchcore-operator-v1'
WORKER=PROJECT/'tools/patchcore-local-operator-worker.py'
RUNTIME_SHA='895faa7e3e340b936847362658f9bd1ab46c80631108d884a3ff385397279f2a'
RUNTIME_FACTS={'manifest_sha256':RUNTIME_SHA,'file_count':17158,'bytes':4743630554,'actual_all_file_sha256_verified':True}
TIMEOUT_SECONDS=300
_FULL=None

def plain(path):
    path=Path(path).absolute()
    for p in (path,*path.parents):
        if p.is_symlink() or p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('local_operator_path_alias')
    return path

def file_sha(path):
    path=plain(path);before=path.stat();key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
    if not path.is_file() or before.st_nlink!=1:raise ValueError('local_operator_regular_file_required')
    value=hashlib.sha256()
    with path.open('rb') as stream:
        if key(before)!=key(os.fstat(stream.fileno())):raise ValueError('local_operator_FD_changed')
        for block in iter(lambda:stream.read(1024**2),b''):value.update(block)
        if key(before)!=key(os.fstat(stream.fileno())):raise ValueError('local_operator_FD_changed')
    if key(before)!=key(path.stat()):raise ValueError('local_operator_file_changed')
    return value.hexdigest()

def read_pin(pin,limit=4*1024**2):
    pin=FilePin.model_validate(pin);path=plain(pin.path)
    if not path.is_absolute() or not 0<path.stat().st_size<=limit or file_sha(path)!=pin.sha256:
        raise ValueError('local_operator_metadata_pin_changed')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin.sha256:raise ValueError('local_operator_metadata_changed')
    def unique(pairs):
        value={}
        for key,item in pairs:
            if key in value:raise ValueError('local_operator_duplicate_JSON_key')
            value[key]=item
        return value
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('local_operator_nonfinite_JSON')))

def pin(path):return {'path':str(plain(path)),'sha256':file_sha(path)}

def reference(value):return {k:value[k] for k in ('path','sha256')}

def full_parent():
    global _FULL
    raw=FULL_PARENT.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FULL_PARENT_SHA:raise ValueError('local_operator_fixed_full_parent_changed')
    if _FULL is None:
        name='_local_operator_full_'+FULL_PARENT_SHA;module=ModuleType(name);module.__file__=str(FULL_PARENT)
        sys.modules[name]=module;exec(compile(raw,str(FULL_PARENT),'exec'),module.__dict__);_FULL=module
    return _FULL

def readonly_rescorer(parent):
    """Exact frozen score_verified prefix + original returned metrics, no writes.

    The only removed statements publish immutable scoring/cleanup files. The
    existing scoring-proof SHA is supplied instead of regenerating that file.
    """
    raw=FULL_PARENT.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FULL_PARENT_SHA:raise ValueError('local_operator_scorer_source_changed')
    function=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='score_verified')
    cut=[i for i,n in enumerate(function.body) if isinstance(n,ast.Assign)
         and any(isinstance(t,ast.Name) and t.id=='cleanup_path' for t in n.targets)]
    if len(cut)!=1 or not isinstance(function.body[-1],ast.Return):raise ValueError('local_operator_scoring_AST_changed')
    returned=function.body[-1]
    found=[]
    for key,value in zip(returned.value.keys,returned.value.values):
        if isinstance(key,ast.Constant) and key.value=='scoring_proof_sha256':
            found.append(value);index=returned.value.values.index(value);returned.value.values[index]=ast.Name(id='retained_proof_sha256',ctx=ast.Load())
    if len(found)!=1 or ast.unparse(found[0])!='m.sha(proof_path)':raise ValueError('local_operator_scoring_return_changed')
    function.body=function.body[:cut[0]]+[returned]
    function.args.args.append(ast.arg(arg='retained_proof_sha256'))
    function.name='readonly_score_verified';tree=ast.fix_missing_locations(ast.Module(body=[function],type_ignores=[]))
    namespace=dict(parent.__dict__);exec(compile(tree,str(FULL_PARENT),'exec'),namespace)
    return namespace['readonly_score_verified']

def verify_complete_development(report_pin):
    """Exact actual development integrity replay; no target/operation authority."""
    report=read_pin(report_pin);parent=full_parent();m=parent.smoke();job=report.get('job_id')
    from .local_operator_wire import uuid
    cwd=plain(report.get('cwd',''))
    if (not uuid(job) or cwd!=plain(parent.ROOT)/job or report.get('parent_source_sha256')!=FULL_PARENT_SHA
            or report.get('state')!='exposed_development_evaluated'
            or report.get('overall_verified') is not True or report.get('cleanup_verified') is not True
            or report.get('gpu_cleanup_verified') is not True or type(report.get('remaining_processes')) is not int
            or report['remaining_processes']!=0 or type(report.get('exit_code')) is not int or report['exit_code']!=0
            or report.get('source_pins_unchanged') is not True or report.get('inputs_and_python_unchanged') is not True
            or report.get('profile_sha256')!=digest(report.get('profile')) or report.get('profile')!=parent.profile()
            or not report.get('observed_owned_members') or report.get('process_group')!='private_windows_job'
            or (report.get('post_gpu') or {}).get('all_observed_owned_pids_absent') is not True):
        raise ValueError('local_operator_actual_full_public_execution_required')
    for relative,expected in parent.profile()['source_pins'].items():m.raw(PROJECT/relative,expected=expected)
    for relative,expected in parent.SCORING_SOURCES.items():m.raw(PROJECT/relative,expected=expected)
    m.raw(parent.WORKER,expected=parent.WORKER_SHA)
    request=read_pin({'path':str(cwd/'request.json'),'sha256':report['request_sha256']},32*1024**2)
    raw_result=read_pin(reference(report['result']),1024**2)
    if canonical(raw_result)!=canonical(report['result']['value']):raise ValueError('local_operator_raw_result_copy_changed')
    proof_path=cwd/'scoring-proof.json';proof_pin=pin(proof_path);proof=read_pin(proof_pin)
    metrics=read_pin(reference(report['metrics']),16*1024**2)
    if (Path(report['metrics']['path'])!=cwd/'development-metrics.json'
            or canonical(metrics)!=canonical(report['metrics']['value'])
            or metrics.get('scoring_proof_sha256')!=proof_pin['sha256']
            or proof.get('kind')!='trusted_local_patchcore_tiled_complete_raw_rescore_v1'
            or proof.get('parent_source_sha256')!=FULL_PARENT_SHA
            or proof.get('raw_result_sha256')!=report['result']['sha256']
            or proof.get('request_sha256')!=report['request_sha256']
            or proof.get('raw_batches')!=raw_result['batches'] or proof.get('scoring_sources')!=parent.SCORING_SOURCES
            or proof.get('model_bundle')!=metrics.get('model_bundle') or proof.get('inference_policy')!=metrics.get('inference_policy')):
        raise ValueError('local_operator_public_scoring_proof_changed')
    cleanup=read_pin(proof['cleanup_evidence'],8*1024**2)
    if (Path(proof['cleanup_evidence']['path'])!=cwd/'cleanup-evidence.json'
            or any(cleanup.get(k)!=report.get(k) for k in ('job_id','request_sha256','result','profile_sha256',
                'observed_owned_members','cleanup_verified','gpu_cleanup_verified','source_pins_unchanged','inputs_and_python_unchanged'))):
        raise ValueError('local_operator_public_cleanup_evidence_changed')
    actual=readonly_rescorer(parent)(report,request,cwd,proof_pin['sha256'])
    if canonical(actual)!=canonical(metrics):raise ValueError('local_operator_public_rescore_changed')
    return {'report':report,'metrics':metrics,'model':ModelRegistration(metrics['candidate_id'],metrics['binding']['model_sha256'],
        '공개 표면 검사 모델 · Mô hình kiểm tra bề mặt công khai'),
        'bank_manifest':raw_result['bank_manifest'],'bank_payload':pin(cwd/'bank/bank.f32'),
        'threshold':raw_result['threshold_evidence'],'scope':OPERATOR_FAMILY,'factory_qualified':False}

def verify_public_pilot(report_pin):
    """Recompute all175/native and clean157/native goals; never trusts goal bools."""
    proof=verify_complete_development(report_pin);assess_native_targets(proof['metrics']);return proof

def assess_native_targets(metrics):
    """Arithmetic only; execution authority comes from verify_public_pilot."""
    from .qualification import check_development_targets
    full=check_development_targets(metrics['native_policy'],{'samples':175,'positive':53,'negative':122,'ground_truth_instances':93})
    clean=check_development_targets(metrics['common_clean_dev']['native_policy'],{'samples':157,'positive':35,'negative':122,'ground_truth_instances':59})
    if full['development_targets_met'] is not True or clean['development_targets_met'] is not True:
        raise ValueError('local_operator_public_95_2_targets_not_met')
    # The exact same122 normals are retained; the18 removed records are positive.
    a=metrics['native_policy']['counts'];b=metrics['common_clean_dev']['native_policy']['counts']
    if (any(a[k]!=b[k] for k in ('fp','tn')) or not 0<=a['tp']-b['tp']<=18
            or not 0<=a['matched_instances']-b['matched_instances']<=34):
        raise ValueError('local_operator_public_subset_counts_changed')
    return {'public_development_targets_met':True,'release_qualified':False,'factory_qualified':False,'confidence':None}

@dataclass(frozen=True)
class LocalPatchcoreRegistration:
    public_report:FilePin
    source_pins:tuple[FilePin,...]
    model_id:str
    model_version:str
    inference_policy_sha256:str

def verify_registration_sources(value):
    if type(value) is not LocalPatchcoreRegistration:raise ValueError('local_operator_typed_registration_required')
    files={str(p.path):p.sha256 for p in value.source_pins}
    required=[Path(__file__),WORKER,PROJECT/'mnc_harness/local_operator_wire.py',PROJECT/'mnc_harness/adapters/patchcore_operator.py',
        PROJECT/'mnc_harness/local_operator_provider.py',PROJECT/'mnc_harness/local_operator_api.py']
    if len(files)!=len(required) or set(files)!={str(p.resolve()) for p in required}:
        raise ValueError('local_operator_complete_concrete_sources_required')
    for p in required:
        if file_sha(p)!=files[str(p.resolve())]:raise ValueError('local_operator_executor_source_changed')
    return files

def verify_registration(value):
    verify_registration_sources(value)
    proof=verify_public_pilot(value.public_report)
    verify_registered_identity(value,proof)
    return proof

def verify_registered_identity(value,proof):
    model=proof['model'];metrics=proof['metrics']
    if ((model.model_id,model.model_version)!=(value.model_id,value.model_version)
            or metrics['binding']['inference_policy_sha256']!=value.inference_policy_sha256):
        raise ValueError('local_operator_registered_model_policy_changed')

def _proof_digest(proof):
    from dataclasses import asdict
    return digest({**proof,'model':asdict(proof['model'])})

def _stat_key(path):
    path=plain(path);s=path.stat()
    if not path.is_file() or s.st_nlink!=1:raise ValueError('local_operator_qualification_dependency_invalid')
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def qualification_dependencies(registration,proof):
    """Cheap retained evidence identities; no674-source-photo polling or hashing.

    The public execution's input pre/post proof remains historical evidence.
    Current operator input and all inference assets are freshly byte-verified
    by the concrete child. Retained raw batches are invalidated on stat change.
    """
    report=proof['report'];cwd=Path(report['cwd']);result=report['result']['value']
    paths={p.path for p in registration.source_pins}|{registration.public_report.path,FULL_PARENT,
        cwd/'request.json',Path(report['result']['path']),Path(report['metrics']['path']),cwd/'scoring-proof.json',
        cwd/'cleanup-evidence.json',Path(proof['bank_payload']['path']),Path(proof['bank_manifest']['path']),
        Path(proof['threshold']['path']),cwd/'sampling-plan.jsonl',cwd/'bank/normal-score-grid.f32',
        PROJECT/'configs/data/solidair-surface-v1.manifest.json',PROJECT/'configs/data/solidair-surface-v1.records.json',
        PROJECT/'configs/comparison/common-clean-dev.json'}
    paths|={Path(row['path']) for row in result['batches']}
    parent=full_parent();paths|={PROJECT/path for path in parent.profile()['source_pins']}
    paths|={PROJECT/path for path in parent.SCORING_SOURCES}
    return tuple((str(path),_stat_key(path)) for path in sorted(paths,key=str))

@dataclass(frozen=True)
class QualificationSnapshot:
    registration_sha256:str
    model_version:str
    policy_sha256:str
    public_report_sha256:str
    source_registration_sha256:str
    model_bundle_sha256:str
    proof_sha256:str
    dependencies:tuple
    bounded_pins:tuple[FilePin,...]

def qualification_snapshot(registration_pin,registration,proof):
    report=proof['report'];cwd=Path(report['cwd'])
    bounded=[registration.public_report,FilePin(**reference(report['metrics'])),FilePin(**pin(cwd/'scoring-proof.json')),
        FilePin(**proof['bank_manifest']),FilePin(**proof['threshold'])]
    return QualificationSnapshot(registration_pin.sha256,registration.model_version,registration.inference_policy_sha256,
        registration.public_report.sha256,digest([p.model_dump(mode='json') for p in registration.source_pins]),registration.model_version,
        _proof_digest(proof),qualification_dependencies(registration,proof),tuple(bounded))

def registration_dict(value):
    return {'schema_version':1,'backend':BACKEND,'public_report':value.public_report.model_dump(mode='json'),
        'source_pins':[p.model_dump(mode='json') for p in value.source_pins],'model_id':value.model_id,
        'model_version':value.model_version,'inference_policy_sha256':value.inference_policy_sha256}

def load_registration(pin_value):
    value=read_pin(pin_value)
    if (set(value)!={'schema_version','backend','public_report','source_pins','model_id','model_version','inference_policy_sha256'}
            or type(value['schema_version']) is not int or value['schema_version']!=1 or value['backend']!=BACKEND):
        raise ValueError('local_operator_registration_schema_invalid')
    registration=LocalPatchcoreRegistration(FilePin(**value['public_report']),tuple(FilePin(**p) for p in value['source_pins']),
        value['model_id'],value['model_version'],value['inference_policy_sha256'])
    return registration

def validate_result(result,request,proof):
    validate_request(request)
    c=request['operator_context'];expected={'schema_version','purpose','role','request_sha256','registration_sha256','model_version',
        'inference_policy_sha256','raw','gpu_uuid','precision','allocator_fraction','peak_allocated_bytes','peak_reserved_bytes',
        'elapsed_compute_seconds','distance_diagnostics','confidence','calibration','factory_qualified','runtime_prepost'}
    m=full_parent().smoke()
    if (type(result) is not dict or set(result)!=expected or type(result['schema_version']) is not int or result['schema_version']!=1
            or result['purpose']!='local_operator_native512_raw_v1' or result['role']!=request['role']
            or result['request_sha256']!=digest(request) or result['registration_sha256']!=c['registration_sha256']
            or result['model_version']!=c['model_version'] or result['inference_policy_sha256']!=c['inference_policy_sha256']
            or result['gpu_uuid']!=m.GPU or result['precision']!='FP32_no_autocast_no_TF32'
            or type(result['allocator_fraction']) is not float or result['allocator_fraction']!=.30
            or result['runtime_prepost']!={'before':RUNTIME_FACTS,'after':RUNTIME_FACTS}
            or result['confidence'] is not None or result['calibration'] is not None or result['factory_qualified'] is not False):
        raise ValueError('local_operator_actual_one_photo_result_required')
    if any(type(result[k]) is not int or not 0<result[k]<=4*1024**3 for k in ('peak_allocated_bytes','peak_reserved_bytes')) or result['peak_allocated_bytes']>result['peak_reserved_bytes']:
        raise ValueError('local_operator_actual_peak_invalid')
    if type(result['elapsed_compute_seconds']) not in (float,int) or not math.isfinite(result['elapsed_compute_seconds']) or not 0<=result['elapsed_compute_seconds']<=TIMEOUT_SECONDS:
        raise ValueError('local_operator_elapsed_invalid')
    from .patchcore_tiled import TrainThresholdPolicy
    threshold=read_pin(proof['threshold']);policy=TrainThresholdPolicy(FilePin(**proof['threshold']),threshold['image_threshold'],threshold['region_threshold'])
    from .adapters.patchcore_operator import project
    return project(result['raw'],request,policy,bank_sha256=proof['bank_payload']['sha256'],model=proof['model'])

class LocalPatchcorePhotoExecutor:
    """Fixed reviewed entry, actual private Job and common local GPU mutex."""
    runtime_root=ROOT
    def __init__(self,registration_pin=None):
        self.registration_pin=FilePin.model_validate(registration_pin) if registration_pin is not None else None
        self.last_receipt=None;self._qualification=None;self._qualified_proof=None;self._qualification_lock=RLock()
    def registration(self):
        if self.registration_pin is None:raise ValueError('local_operator_model_not_registered')
        with self._qualification_lock:
            value=load_registration(self.registration_pin);verify_registration_sources(value)
            snap=self._qualification;proof=self._qualified_proof
            if snap is not None:
                try:
                    if (snap.registration_sha256!=self.registration_pin.sha256 or snap.model_version!=value.model_version
                            or snap.policy_sha256!=value.inference_policy_sha256 or snap.proof_sha256!=_proof_digest(proof)
                            or snap.public_report_sha256!=value.public_report.sha256
                            or snap.source_registration_sha256!=digest([p.model_dump(mode='json') for p in value.source_pins])
                            or snap.model_bundle_sha256!=value.model_version
                            or any(_stat_key(path)!=key for path,key in snap.dependencies)):
                        raise ValueError('local_operator_qualification_cache_invalidated')
                    for item in snap.bounded_pins:read_pin(item,16*1024**2)
                    verify_registered_identity(value,proof)
                    return value,proof
                except (OSError,ValueError,KeyError,TypeError,AttributeError):
                    self._qualification=None;self._qualified_proof=None
            proof=verify_public_pilot(value.public_report);verify_registered_identity(value,proof)
            self._qualification=qualification_snapshot(self.registration_pin,value,proof);self._qualified_proof=proof
            return value,proof
    def readiness(self):
        try:self.registration();ready=True
        except (OSError,ValueError,KeyError,TypeError,AttributeError):ready=False
        return {'ready':ready,'backend':BACKEND,'factory_qualified':False,'confidence':None}
    def execute(self,request,source_image):
        registration,proof=self.registration();validate_request(request)
        if (request['operator_context']['registration_sha256']!=self.registration_pin.sha256
                or request['operator_context']['model_id']!=registration.model_id
                or request['operator_context']['model_version']!=registration.model_version
                or request['operator_context']['inference_policy_sha256']!=registration.inference_policy_sha256):
            raise ValueError('local_operator_admission_binding_changed')
        parent=full_parent();m=parent.smoke()
        if os.name!='nt':raise ValueError('local_operator_Windows_required')
        # Same lock as every local feature/bank/profile parent, held through
        # private Job shutdown and fresh all-observed native GPU absence proof.
        with m.execution_lock():return self._execute_owned(request,source_image,registration,proof)
    def _execute_owned(self,request,source_image,registration,proof):
        from .process_runner import _WindowsJob
        from .local_gpu_job import observe_job_members,remember_members,absence_for_all_observed
        parent=full_parent();m=parent.smoke();job=request['operator_context']['job_id'];cwd=ROOT/job
        ROOT.mkdir(parents=True,exist_ok=True);cwd.mkdir();validate_request(request,cwd=cwd)
        receipt={'schema_version':1,'purpose':'local_operator_execution_v1','backend':BACKEND,'role':request['role'],
            'job_id':job,'cwd':str(cwd),'request_sha256':digest(request),'registration_sha256':self.registration_pin.sha256,
            'state':'preparing','execution_attempted':False,'cleanup_verified':None,'gpu_cleanup_verified':None,
            'source_pins_unchanged':False,'inputs_unchanged':False,'confidence':None,'factory_qualified':False,
            'memory_limit_mb':4096,'max_cpu_threads':4,'timeout_seconds':TIMEOUT_SECONDS,'allocator_fraction':.30,
            'source_registration':[p.model_dump(mode='json') for p in registration.source_pins]}
        child=None;resumed=False;history={};failure=None;started=time.monotonic();manifest=None
        def retain():
            members=observe_job_members(child);remember_members(history,members)
            receipt['observed_owned_members']=[v.value() for _,v in sorted(history.items())];m.write(cwd/'receipt.json',receipt)
            return members
        try:
            parent.check_host(parent.host_resources(cwd),admission=True)
            target=Path(request['samples'][0]['image_path']);target.parent.mkdir();shutil.copyfile(plain(source_image),target)
            if file_sha(target)!=request['samples'][0]['image_sha256']:raise ValueError('local_operator_photo_bytes_changed')
            m.write(cwd/'request.json',request);copied={}
            for relative,expected in parent.profile()['source_pins'].items():
                path=cwd/'code'/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(m.raw(PROJECT/relative,expected=expected));copied['code/'+relative]=expected
            wire=PROJECT/'mnc_harness/local_operator_wire.py';wire_sha=file_sha(wire)
            (cwd/'code/mnc_harness/local_operator_wire.py').write_bytes(wire.read_bytes());copied['code/mnc_harness/local_operator_wire.py']=wire_sha
            for source in (WORKER,m.PROBE):
                expected=file_sha(source);(cwd/source.name).write_bytes(m.raw(source,expected=expected));copied[source.name]=expected
            readonly=[proof['bank_manifest'],proof['bank_payload'],proof['threshold'],self.registration_pin.model_dump(mode='json')]
            weights=PROJECT.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'
            from .patchcore import WEIGHT_SHA256
            readonly+=[{'path':str(weights),'sha256':WEIGHT_SHA256},{'path':str(target),'sha256':request['samples'][0]['image_sha256']}]
            manifest={'schema_version':1,'source_pins':copied,'readonly_inputs':readonly,'request_sha256':digest(request),
                'python_sha256':m.PYTHON_SHA,'site':str(m.ENV/'Lib/site-packages'),'gpu_uuid':m.GPU,'weights':str(weights),
                'bank_manifest':proof['bank_manifest'],'bank_payload':proof['bank_payload'],'runtime_manifest':str(m.RUNTIME),
                'runtime_manifest_sha256':m.RUNTIME_SHA}
            m.write(cwd/'manifest.json',manifest);receipt['manifest_sha256']=digest(manifest)
            receipt['host_admission']=parent.check_host(parent.host_resources(cwd),admission=True)
            baseline=m.checked_snapshot(m.snapshot())
            if baseline['free_mib']<6144:raise ValueError('local_operator_GPU_not_admissible')
            child=_WindowsJob();child.start([str(m.PYTHON),'-I','-S','-B',str(cwd/WORKER.name),'--request',str(cwd/'request.json'),
                '--manifest',str(cwd/'manifest.json'),'--output',str(cwd/'result.json')],m.environment(cwd),cwd,4096)
            receipt.update(child.evidence);receipt['controls']=m.own_controls(child)
            if receipt['pid'] not in {v.pid for v in retain()}:raise ValueError('local_operator_suspended_leader_missing')
            receipt['baseline']=m.admit_baseline(baseline,m.snapshot());receipt['execution_attempted']=True
            receipt['state']='running';m.write(cwd/'receipt.json',receipt);child.resume();resumed=True;deadline=time.monotonic()+TIMEOUT_SECONDS
            while True:
                code=child.poll()
                if code is not None:receipt['exit_code']=code;break
                if time.monotonic()>=deadline:raise ValueError('local_operator_timeout')
                retain();snapshot=m.snapshot();members=retain()
                code=child.poll()
                if code is not None:receipt['exit_code']=code;break
                m.monitor_resources(snapshot,receipt['baseline'],members);parent.check_host(parent.host_resources(cwd))
                for name,cap in (('result.json',4*1024**2),('failure.json',65536)):
                    if (cwd/name).exists() and (cwd/name).stat().st_size>cap:raise ValueError('local_operator_output_limit')
                time.sleep(.1)
            if type(receipt['exit_code']) is not int or receipt['exit_code']!=0:raise ValueError('local_operator_worker_failed')
            result=read_pin(pin(cwd/'result.json'),4*1024**2);validate_result(result,request,proof)
            receipt['result']={**pin(cwd/'result.json'),'value':result}
        except BaseException as error:
            failure=type(error).__name__;receipt['error_type']=failure
            text=str(error);receipt['error_code']=text if len(text)<150 and text.replace('_','').isalnum() else None
            if isinstance(error,(KeyboardInterrupt,SystemExit)):receipt['interrupted']=True
        finally:
            try:
                if child is not None and child.job:retain()
            except BaseException as error:receipt['final_member_observation_error_type']=type(error).__name__
            receipt['observed_owned_members']=[v.value() for _,v in sorted(history.items())]
            try:receipt.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
            except BaseException as error:receipt.update(cleanup_verified=False,cleanup_error_type=type(error).__name__)
            try:
                end=m.checked_snapshot(m.snapshot());absent=absence_for_all_observed(end['process_ids'],history) if history else not resumed
                receipt['gpu_cleanup_verified']=absent is True;receipt['post_gpu']={'gpu_uuid':m.GPU,'free_mib':end['free_mib'],
                    'process_inventory_complete':True,'device_memory_complete':True,'all_observed_owned_pids_absent':absent,
                    'other_gpu_idle_claimed':False,'per_process_memory_bytes':None}
            except BaseException as error:receipt.update(gpu_cleanup_verified=None,post_GPU_error_type=type(error).__name__)
            try:
                for p in registration.source_pins:
                    if file_sha(p.path)!=p.sha256:raise ValueError('local_operator_source_changed')
                for rel,expected in parent.profile()['source_pins'].items():m.raw(PROJECT/rel,expected=expected)
                receipt['source_pins_unchanged']=True
            except BaseException:receipt['source_pins_unchanged']=False
            try:
                if manifest is None or file_sha(m.PYTHON)!=m.PYTHON_SHA:raise ValueError('local_operator_inputs_unknown')
                for p in manifest['readonly_inputs']:
                    if file_sha(p['path'])!=p['sha256']:raise ValueError('local_operator_input_changed')
                receipt['inputs_unchanged']=True
            except BaseException:receipt['inputs_unchanged']=False
            if (cwd/'failure.json').exists():
                try:receipt['failure_details']=read_pin(pin(cwd/'failure.json'),65536)
                except BaseException:receipt['failure_details_unreadable']=True
            receipt['elapsed_wall_seconds']=time.monotonic()-started
            receipt['overall_verified']=(failure is None and 'final_member_observation_error_type' not in receipt
                and receipt['cleanup_verified'] is True and receipt['gpu_cleanup_verified'] is True
                and receipt['source_pins_unchanged'] is True and receipt['inputs_unchanged'] is True)
            receipt['state']='succeeded_and_cleanup_verified' if receipt['overall_verified'] else 'failed_or_cleanup_unknown'
            m.write(cwd/'receipt.json',receipt);self.last_receipt=pin(cwd/'receipt.json')
        if receipt['overall_verified'] is not True:raise ValueError('local_operator_execution_not_verified')
        return self.verify_execution(self.last_receipt,request)
    def verify_execution(self,receipt_pin,request):
        registration,proof=self.registration();validate_request(request);receipt=read_pin(receipt_pin,8*1024**2)
        cwd=ROOT/request['operator_context']['job_id']
        if (Path(receipt_pin['path'])!=cwd/'receipt.json' or receipt.get('cwd')!=str(cwd)
                or receipt.get('request_sha256')!=digest(request) or receipt.get('registration_sha256')!=self.registration_pin.sha256
                or receipt.get('overall_verified') is not True or receipt.get('cleanup_verified') is not True
                or receipt.get('gpu_cleanup_verified') is not True or type(receipt.get('remaining_processes')) is not int
                or receipt['remaining_processes']!=0 or type(receipt.get('exit_code')) is not int or receipt['exit_code']!=0
                or receipt.get('source_pins_unchanged') is not True or receipt.get('inputs_unchanged') is not True
                or receipt.get('process_group')!='private_windows_job' or not receipt.get('observed_owned_members')
                or (receipt.get('post_gpu') or {}).get('all_observed_owned_pids_absent') is not True):
            raise ValueError('local_operator_actual_execution_cleanup_required')
        verify_resource_receipt(receipt)
        result=read_pin(reference(receipt['result']),4*1024**2)
        if Path(receipt['result']['path'])!=cwd/'result.json' or canonical(result)!=canonical(receipt['result']['value']):
            raise ValueError('local_operator_raw_result_changed')
        output=validate_result(result,request,proof)
        return {'receipt':receipt,'receipt_pin':receipt_pin,'output':output}

def verify_resource_receipt(value):
    controls=value.get('controls') or {};rows=value.get('observed_owned_members');post=value.get('post_gpu') or {}
    if (value.get('job_assigned_before_resume') is not True or value.get('breakaway_allowed') is not False
            or type(value.get('memory_limit_mb')) is not int or value['memory_limit_mb']!=4096
            or type(value.get('max_cpu_threads')) is not int or value['max_cpu_threads']!=4
            or type(value.get('timeout_seconds')) is not int or value['timeout_seconds']!=TIMEOUT_SECONDS
            or type(value.get('allocator_fraction')) is not float or value['allocator_fraction']!=.30
            or type(controls.get('cpu_affinity_mask')) is not int or controls['cpu_affinity_mask'].bit_count()!=4
            or type(controls.get('cpu_count')) is not int or controls['cpu_count']!=4
            or controls.get('priority_class')!='BELOW_NORMAL' or controls.get('priority_class_value')!=0x4000
            or type(rows) is not list or not 1<=len(rows)<=4096 or post.get('process_inventory_complete') is not True
            or post.get('device_memory_complete') is not True or post.get('other_gpu_idle_claimed') is not False
            or post.get('per_process_memory_bytes','missing') is not None):
        raise ValueError('local_operator_complete_native_resource_proof_required')
    keys=set()
    for row in rows:
        if (type(row) is not dict or set(row)!={'pid','process_created_filetime','owner_sid'}
                or any(type(row[k]) is not int or row[k]<=0 for k in ('pid','process_created_filetime'))
                or row['owner_sid']!=value.get('owner_sid') or not row['owner_sid']):
            raise ValueError('local_operator_native_member_identity_invalid')
        key=row['pid'],row['process_created_filetime']
        if key in keys:raise ValueError('local_operator_duplicate_native_member')
        keys.add(key)
    if (value.get('pid'),value.get('process_created_filetime')) not in keys:
        raise ValueError('local_operator_native_leader_not_observed')
