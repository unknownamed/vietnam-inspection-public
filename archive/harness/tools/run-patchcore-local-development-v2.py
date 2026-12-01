"""Fixed local whole320 TRAIN499 bank and exposed DEV175/clean157 evaluation.

Default inert. No arbitrary script, model, data, policy or output path CLI.
Shared desktop monitoring/whole-private-Job cleanup reuses frozen smoke V3.
"""
from __future__ import annotations
import argparse
import ctypes
from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import time
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness.dfine_training import canonical,digest

SMOKE=PROJECT/'tools/run-patchcore-local-feature-smoke-v3.py'
SMOKE_SHA='1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b'
SMOKE_REPORT=PROJECT/'qa-output/patchcore-feature-smoke-v3/00000000-0000-4000-8000-e2ba664aa7f1.json'
SMOKE_REPORT_SHA='aba70907372d298a747b5e7a1708c0bf6a74e0c6e9775f6828d4146ad2b4fab7'
V1_PARENT=PROJECT/'tools/run-patchcore-local-development.py'
V1_PARENT_SHA='a8779fb644da9222a12282b2b6b2adc4b274cbd59f5f7a1766cc686a4ac482db'
V1_REPORT=PROJECT/'qa-output/patchcore-local-development-whole320-v1/00000000-0000-4000-8000-02f0f4676d42.json'
V1_REPORT_SHA='be3e0050363e4f7e93d64af7c985524efaf8f1289026730ab5944ea5422d8187'
WORKER=PROJECT/'tools/patchcore-local-development-worker-v2.py'
WORKER_SHA='dcebe652aa007865d5c872416e96d9b2d2d735f95a96d16c14d9e57a8b8cf9d6'
EXTENSION=PROJECT/'mnc_harness/patchcore_local_development_v2.py'
EXTENSION_SHA='4dcc30cf5db55689308e017d7b94cd49570e89d70a1f65ae067e51c2b3879ba7'
ROOT=PROJECT/'runtime/patchcore-local-development-whole320-v2'
QA=PROJECT/'qa-output/patchcore-local-development-whole320-v2'
_SMOKE=None
SCORING_SOURCES={
    'mnc_harness/comparison.py':'5fb7bae153c52ac46eca4993603ebbd2ceb9e5bc91d00846d782a1c5ad5d74d1',
    'mnc_harness/development_data.py':'24fcf286fe59d92dfce812dc9dd8edefdb938eaf0706228e7661e2ee38eefc5f',
    'mnc_harness/evaluation.py':'8064057238fa238f9f7de7e8e48cb1da786192c055448d997536dcb89b9da6bf'}


def host_resources(path):
    """Fresh device-independent available RAM and filesystem free bytes."""
    from ctypes import wintypes
    class MemoryStatus(ctypes.Structure):
        _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(name,ctypes.c_ulonglong) for name in
            ('total_phys','avail_phys','total_page','avail_page','total_virtual','avail_virtual','avail_extended')]
    value=MemoryStatus();value.length=ctypes.sizeof(value)
    function=ctypes.WinDLL('kernel32',use_last_error=True).GlobalMemoryStatusEx
    function.argtypes=[ctypes.POINTER(MemoryStatus)];function.restype=wintypes.BOOL
    if not function(ctypes.byref(value)):raise ValueError('patchcore_pipeline_host_memory_unknown')
    return {'available_ram_bytes':int(value.avail_phys),'disk_free_bytes':shutil.disk_usage(path).free,
            'observed_monotonic':time.monotonic()}


def check_host(value,*,admission=False):
    if (type(value) is not dict or any(type(value.get(k)) is not int or value[k]<0 for k in ('available_ram_bytes','disk_free_bytes'))
            or type(value.get('observed_monotonic')) not in (float,int) or not math.isfinite(value['observed_monotonic'])
            or not 0<=time.monotonic()-value['observed_monotonic']<=2):
        raise ValueError('patchcore_pipeline_fresh_host_resources_unknown')
    if value['available_ram_bytes']<(8 if admission else 4)*1024**3:
        raise ValueError('patchcore_pipeline_host_memory_reserve_low')
    if value['disk_free_bytes']<(24 if admission else 16)*1024**3:
        raise ValueError('patchcore_pipeline_disk_reserve_low')
    return value


def smoke():
    global _SMOKE
    if _SMOKE is None:
        raw=SMOKE.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=SMOKE_SHA:raise ValueError('patchcore_pipeline_reviewed_private_job_parent_required')
        from types import ModuleType
        value=ModuleType('reviewed_smoke_v3_support');value.__file__=str(SMOKE)
        exec(compile(raw,str(SMOKE),'exec'),value.__dict__);_SMOKE=value
    return _SMOKE


def metadata():
    if not isinstance(WORKER_SHA,str) or not isinstance(EXTENSION_SHA,str):
        raise ValueError('patchcore_pipeline_source_profile_unregistered')
    m=smoke();runtime=m.metadata()
    m.raw(V1_PARENT,expected=V1_PARENT_SHA);prior=m.parse(m.raw(V1_REPORT,expected=V1_REPORT_SHA))
    if (prior.get('job_id')!='00000000-0000-4000-8000-02f0f4676d42' or prior.get('parent_source_sha256')!=V1_PARENT_SHA
            or prior.get('overall_verified') is not False or prior.get('execution_attempted') is not True
            or prior.get('cleanup_verified') is not True or type(prior.get('remaining_processes')) is not int or prior['remaining_processes']!=0
            or prior.get('gpu_cleanup_verified') is not True or prior.get('post_gpu',{}).get('all_observed_owned_pids_absent') is not True
            or prior.get('failure_details',{}).get('category')!='out_of_memory'
            or prior.get('failure_details',{}).get('phase')!='train_support_exclusion_thresholds'):
        raise ValueError('patchcore_pipeline_original_oom_failure_changed')
    for relative,expected in SCORING_SOURCES.items():m.raw(PROJECT/relative,expected=expected)
    m.raw(WORKER,expected=WORKER_SHA);m.raw(EXTENSION,expected=EXTENSION_SHA)
    report=m.parse(m.raw(SMOKE_REPORT,expected=SMOKE_REPORT_SHA))
    if (report.get('job_id')!='00000000-0000-4000-8000-e2ba664aa7f1' or report.get('parent_source_sha256')!=SMOKE_SHA
            or report.get('overall_verified') is not True or report.get('cleanup_verified') is not True
            or type(report.get('remaining_processes')) is not int or report['remaining_processes']!=0
            or report.get('gpu_cleanup_verified') is not True or report.get('source_pins_unchanged') is not True
            or report.get('inputs_and_python_unchanged') is not True
            or report.get('post_gpu',{}).get('all_observed_owned_pids_absent') is not True
            or report.get('exit_code')!=0 or type(report.get('observed_owned_members')) is not list or not report['observed_owned_members']):
        raise ValueError('patchcore_pipeline_actual_feature_and_whole_job_cleanup_required')
    request=m.parse(m.raw(Path(report['cwd'])/'request.json'))
    result=report.get('result',{})
    if result.get('value')!=m.parse(m.raw(Path(result.get('path','')),65536,result.get('sha256'))):
        raise ValueError('patchcore_pipeline_actual_smoke_raw_result_changed')
    m.validate_result(result['value'],request)
    return runtime


def profile():
    from mnc_harness.patchcore_local_development_v2 import ThresholdRule,RUNTIME_SECONDS,QUERY_ROWS,SUPPORT_ROWS,MEMORY_PROFILE
    m=smoke()
    return {'schema_version':1,'source_pins':m.SOURCES|{'mnc_harness/patchcore_local_development_v2.py':EXTENSION_SHA},
        'parent_scoring_sources':SCORING_SOURCES,
        'worker_sha256':WORKER_SHA,'parent_sha256':m.sha(Path(__file__)),'runtime_sha256':m.RUNTIME_SHA,
        'python_sha256':m.PYTHON_SHA,'feature_proof_sha256':SMOKE_REPORT_SHA,'threshold_rule':asdict(ThresholdRule()),
        'memory_profile':MEMORY_PROFILE,'distance_block_shape':[QUERY_ROWS,SUPPORT_ROWS],
        'prior_failed_attempt':{'path':str(V1_REPORT),'sha256':V1_REPORT_SHA,'elapsed_wall_seconds':121.63999999999942,
            'old_parent_sha256':V1_PARENT_SHA,'old_bank_adopted':False,
            'fresh_bank_reason':'prior_oom_thresholds_failed_no_completed_runtime_postverification'},
        'limits':{'job_private_memory_mib':4096,'allocator_fraction':.30,'cpu_affinity_count':4,
                  'timeout_seconds':RUNTIME_SECONDS,'disk_free_admission_bytes':24*1024**3,'disk_free_reserve_bytes':16*1024**3,
                  'host_available_ram_admission_bytes':8*1024**3,'host_available_ram_reserve_bytes':4*1024**3},
        'cohort':'SoliDAIR_TRAIN499_normals_DEV175_and_common_clean157','confidence':None,'factory_qualified':False}


def select_requests(cwd):
    from mnc_harness.patchcore import load_cohort,membership,opaque,make_requests,DATASET_SHA256
    from mnc_harness.patchcore_local_development_v2 import ThresholdRule,validate_request_set
    from mnc_harness.evaluation import FilePin
    m=smoke();manifest,records=load_cohort(FilePin(path=PROJECT/'configs/data/solidair-surface-v1.manifest.json',sha256=DATASET_SHA256))
    members=membership(manifest,records);original={opaque(manifest,row):row for row in records}
    images=cwd/'images';images.mkdir();paths={}
    for row in members['fit']+members['dev']:
        check_host(host_resources(cwd))
        source=manifest.image_root/original[row['sample_id']].image_path;target=images/(row['sample_id']+'.image')
        shutil.copyfile(source,target)
        if m.sha(target)!=row['image_sha256']:raise ValueError('patchcore_pipeline_original_image_bytes_changed')
        paths[row['sample_id']]=target
    attach=lambda row:row|{'image_path':str(paths[row['sample_id']])}
    request={'schema_version':1,'fit':{'schema_version':1,'role':'OPAQUE_IMAGES_ONLY','samples':[attach(row) for row in members['fit']]},
        'dev':make_requests(members,images),'normal_membership_sha256':members['normal_membership_sha256'],
        'dev_membership_sha256':members['dev_membership_sha256'],'threshold_rule':asdict(ThresholdRule())}
    # make_requests only constructs paths; paths must name our actual copies.
    for batch in request['dev']:
        for row in batch['samples']:row['image_path']=str(paths[row['sample_id']])
    validate_request_set(request);return request


def validate_result(value,request,cwd):
    from mnc_harness.patchcore import PatchcoreRecipe
    m=smoke()
    fields={'schema_version','state','request_sha256','recipe_sha256','gpu_uuid','fit_count','dev_count','bank_manifest',
        'threshold_evidence','batches','precision','allocator_fraction','peak_allocated_bytes','peak_reserved_bytes',
        'elapsed_compute_seconds','source_labels_supplied_to_model','calibration_qualified','factory_qualified','confidence','runtime_prepost',
        'memory_profile','distance_block_shape','phase_memory'}
    if (type(value) is not dict or set(value)!=fields or value.get('state')!='whole320_raw_development_completed'
            or type(value.get('schema_version')) is not int or value['schema_version']!=1
            or value.get('request_sha256')!=digest(request) or value.get('recipe_sha256')!=PatchcoreRecipe().fingerprint
            or value.get('gpu_uuid')!=m.GPU or type(value.get('fit_count')) is not int or value['fit_count']!=499
            or type(value.get('dev_count')) is not int or value['dev_count']!=175
            or value.get('precision')!='FP32_no_autocast_no_TF32' or value.get('allocator_fraction')!=.30
            or value.get('source_labels_supplied_to_model') is not False or value.get('confidence','missing') is not None
            or value.get('calibration_qualified') is not False or value.get('factory_qualified') is not False):
        raise ValueError('patchcore_pipeline_complete_raw_result_required')
    from mnc_harness.patchcore_local_development_v2 import QUERY_ROWS,SUPPORT_ROWS,MEMORY_PROFILE
    if value.get('memory_profile')!=MEMORY_PROFILE or value.get('distance_block_shape')!=[QUERY_ROWS,SUPPORT_ROWS]:
        raise ValueError('patchcore_pipeline_memory_profile_changed')
    phases=value.get('phase_memory')
    if type(phases) is not dict or set(phases)!={'after_bank_before_cache_release','after_bank_cache_release'}:
        raise ValueError('patchcore_pipeline_actual_phase_memory_required')
    for row in phases.values():
        if (type(row) is not dict or set(row)!={'allocated_bytes','reserved_bytes','peak_allocated_bytes','peak_reserved_bytes'}
                or any(type(v) is not int or not 0<=v<=4*1024**3 for v in row.values())
                or not row['allocated_bytes']<=row['reserved_bytes']<=row['peak_reserved_bytes']
                or row['allocated_bytes']>row['peak_allocated_bytes']):
            raise ValueError('patchcore_pipeline_phase_memory_invalid')
    if (phases['after_bank_cache_release']['peak_allocated_bytes']!=phases['after_bank_before_cache_release']['peak_allocated_bytes']
            or phases['after_bank_cache_release']['peak_reserved_bytes']!=phases['after_bank_before_cache_release']['peak_reserved_bytes']):
        raise ValueError('patchcore_pipeline_phase_peak_reset_forbidden')
    for key in ('peak_allocated_bytes','peak_reserved_bytes'):
        if type(value.get(key)) is not int or not 0<value[key]<=4*1024**3:
            raise ValueError('patchcore_pipeline_peak_unverified')
    if value['peak_allocated_bytes']>value['peak_reserved_bytes']:raise ValueError('patchcore_pipeline_peak_inconsistent')
    runtime=value.get('runtime_prepost',{})
    expected={'manifest_sha256':m.RUNTIME_SHA,'file_count':17158,'bytes':4743630554,'actual_all_file_sha256_verified':True}
    if runtime!={'before':expected,'after':expected}:raise ValueError('patchcore_pipeline_actual_runtime_prepost_required')
    seconds=value.get('elapsed_compute_seconds')
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 0<=seconds<=14400:
        raise ValueError('patchcore_pipeline_elapsed_invalid')
    expected_paths={'bank_manifest':cwd/'bank/bank-manifest.json','threshold_evidence':cwd/'bank/threshold-evidence.json'}
    for key,path in expected_paths.items():
        pin=value.get(key,{})
        if type(pin) is not dict or set(pin)!={'path','sha256'} or Path(pin['path'])!=path:
            raise ValueError('patchcore_pipeline_owned_metadata_path_changed')
        m.raw(path,1024**2,pin['sha256'])
    if type(value.get('batches')) is not list or len(value['batches'])!=25:
        raise ValueError('patchcore_pipeline_all25_batches_required')
    for index,(pin,batch) in enumerate(zip(value['batches'],request['dev'])):
        if (type(pin) is not dict or set(pin)!={'path','sha256','request_sha256'}
                or Path(pin['path'])!=cwd/'dev'/f'batch-{index:02d}.json' or pin['request_sha256']!=digest(batch)):
            raise ValueError('patchcore_pipeline_batch_binding_changed')
        m.raw(Path(pin['path']),32*1024**2,pin['sha256'])


def score_verified(receipt,request,cwd):
    """Parent-only labels, only AFTER actual complete whole Job cleanup."""
    from mnc_harness.evaluation import FilePin
    from mnc_harness.patchcore import (DATASET_SHA256,CLEAN_SHA256,PinnedDevLabels,load_cohort,membership,
        predictions_from_result,score_complete_dev,PatchcoreRecipe,WEIGHT_SHA256)
    from mnc_harness.patchcore_local_development_v2 import TrainThresholdPolicy
    m=smoke()
    if (receipt.get('overall_verified') is not True or receipt.get('cleanup_verified') is not True
            or type(receipt.get('remaining_processes')) is not int or receipt['remaining_processes']!=0
            or receipt.get('gpu_cleanup_verified') is not True or receipt.get('source_pins_unchanged') is not True
            or receipt.get('inputs_and_python_unchanged') is not True or receipt.get('exit_code')!=0):
        raise ValueError('patchcore_pipeline_actual_cleanup_before_gt_required')
    result=receipt['result']['value'];validate_result(result,request,cwd)
    bank=m.parse(m.raw(Path(result['bank_manifest']['path']),1024**2,result['bank_manifest']['sha256']))
    dataset_pin=FilePin(path=PROJECT/'configs/data/solidair-surface-v1.manifest.json',sha256=DATASET_SHA256)
    manifest,records=load_cohort(dataset_pin);members=membership(manifest,records)
    if (bank.get('members')!=members['fit'] or bank.get('normal_membership_sha256')!=request['normal_membership_sha256']
            or bank.get('recipe_sha256')!=PatchcoreRecipe().fingerprint or bank.get('weight_sha256')!=WEIGHT_SHA256
            or bank.get('feature_rows')!=798400 or bank.get('bank_rows')!=7984 or bank.get('dimension')!=1024
            or (cwd/'bank/bank.f32').stat().st_size!=7984*1024*4
            or type(bank.get('selected_indices')) is not list or len(bank['selected_indices'])!=7984
            or any(type(index) is not int or not 0<=index<798400 for index in bank['selected_indices'])
            or bank.get('selected_indices_sha256')!=digest(bank['selected_indices'])
            or m.sha(cwd/'bank/bank.f32')!=bank.get('bank_sha256')):
        raise ValueError('patchcore_pipeline_exact499_new_bank_required')
    threshold_pin=FilePin(**result['threshold_evidence']);threshold=m.parse(m.raw(threshold_pin.path,1024**2,threshold_pin.sha256))
    policy=TrainThresholdPolicy(threshold_pin,threshold['image_threshold'],threshold['region_threshold']);policy.verify()
    if (threshold['normal_membership_sha256']!=members['normal_membership_sha256']
            or [row['sample_id'] for row in threshold['image_scores']]!=[row['sample_id'] for row in members['fit']]
            or any(row['excluded_bank_rows']!=sum(index//1600==i for index in bank['selected_indices']) for i,row in enumerate(threshold['image_scores']))
            or threshold.get('region_score_count')!=sum(math.ceil(r['width']/8)*math.ceil(r['height']/8) for r in members['fit'])
            or (cwd/'bank/normal-score-grid.f32').stat().st_size!=threshold['region_score_count']*4
            or m.sha(cwd/'bank/normal-score-grid.f32')!=threshold.get('normal_grid_spool_sha256')):
        raise ValueError('patchcore_pipeline_threshold_normal_membership_changed')
    native={};common={}
    for batch,pin in zip(request['dev'],result['batches']):
        raw=m.parse(m.raw(Path(pin['path']),32*1024**2,pin['sha256']))
        native.update(predictions_from_result(raw,batch,policy,bank_sha256=bank['bank_sha256']))
        common.update(predictions_from_result(raw,batch,policy,bank_sha256=bank['bank_sha256'],common_top5=True))
    labels=PinnedDevLabels(dataset_pin);clean=FilePin(path=PROJECT/'configs/comparison/common-clean-dev.json',sha256=CLEAN_SHA256)
    native_metrics=score_complete_dev(labels,native,clean);common_metrics=score_complete_dev(labels,common,clean)
    model_bundle={'backbone_sha256':WEIGHT_SHA256,'bank_payload_sha256':bank['bank_sha256'],
        'bank_manifest_sha256':result['bank_manifest']['sha256'],'recipe_sha256':PatchcoreRecipe().fingerprint}
    inference_policy={'recipe_sha256':PatchcoreRecipe().fingerprint,'threshold_evidence_sha256':threshold_pin.sha256,
        'native_region_cap':100,'comparison_region_cap':5,'score_normalization':'none','confidence':None}
    cleanup_path=cwd/'cleanup-evidence.json';proof_path=cwd/'scoring-proof.json'
    if cleanup_path.exists() or proof_path.exists():raise ValueError('patchcore_pipeline_scoring_evidence_already_exists')
    m.write(cleanup_path,receipt)
    proof={'schema_version':1,'kind':'trusted_local_patchcore_complete_raw_rescore_v1',
        'parent_source_sha256':receipt['parent_source_sha256'],'scoring_sources':SCORING_SOURCES,
        'cleanup_evidence':{'path':str(cleanup_path),'sha256':m.sha(cleanup_path)},
        'request_sha256':digest(request),'raw_result_sha256':receipt['result']['sha256'],'raw_batches':result['batches'],
        'model_bundle':model_bundle,'inference_policy':inference_policy,'confidence':None,'factory_qualified':False}
    m.write(proof_path,proof)
    return {'schema_version':1,'candidate_id':'patchcore-wr50-whole320-v1-'+digest(model_bundle)[:12],
        'role':'exposed_development','source_labels_supplied_to_model':False,
        'binding':{'model_sha256':digest(model_bundle),'inference_policy_sha256':digest(inference_policy)},
        'model_bundle':model_bundle,'inference_policy':inference_policy,'scoring_proof_sha256':m.sha(proof_path),
        'native_policy':native_metrics['full175'],'common_clean_dev':{'native_policy':native_metrics['clean157'],'common_top5':common_metrics['clean157']},
        'native100':native_metrics,'common_top5':common_metrics,
        'raw_result_sha256':receipt['result']['sha256'],'bank_manifest_sha256':result['bank_manifest']['sha256'],
        'threshold_evidence_sha256':threshold_pin.sha256,'threshold_source':policy.source,'confidence':None,
        'calibration_qualified':False,'factory_qualified':False,'dataset_role':'exposed_development','model_mixing':False}


def execute():
    metadata();m=smoke()
    if os.name!='nt':raise ValueError('patchcore_pipeline_windows_required')
    with m.execution_lock():
        ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        recipe=profile();signature=digest(recipe);index_path=ROOT/'attempt-index.json'
        index=m.parse(m.raw(index_path)) if index_path.exists() else {'schema_version':1,'attempts':[]}
        for old in index['attempts']:
            if old['profile_sha256']==signature:
                raise ValueError('patchcore_pipeline_unchanged_attempt_already_recorded')
        job_id=str(uuid4());cwd=ROOT/job_id;cwd.mkdir()
        index['attempts'].append({'job_id':job_id,'profile_sha256':signature,'state':'reserved','report':str(QA/(job_id+'.json'))})
        m.write(index_path,index)
        result=_execute_owned(job_id,cwd,recipe)
        index['attempts'][-1].update(state=result['state'],report_sha256=result['sha256'],overall_verified=result['overall_verified'])
        m.write(index_path,index);return result


def _execute_owned(job_id,cwd,recipe):
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness.local_gpu_job import observe_job_members,remember_members,absence_for_all_observed
    from mnc_harness.patchcore import WEIGHT_SHA256,WEIGHT_BYTES
    from mnc_harness.patchcore_local_development_v2 import RUNTIME_SECONDS,DISK_RESERVE
    m=smoke();receipt_path=QA/(job_id+'.json');started=time.monotonic();child=None;resumed=False;own_history={}
    failure=None;interruption=None;request=None;weights=None;result=None
    receipt={'schema_version':1,'job_id':job_id,'state':'preparing','cwd':str(cwd),'profile':recipe,'profile_sha256':digest(recipe),
        'parent_source_sha256':m.sha(Path(__file__)),'gpu_uuid':m.GPU,'execution_attempted':False,
        'cleanup_verified':None,'gpu_cleanup_verified':None,'confidence':None,'factory_qualified':False,
        'actual_feature_proof':{'path':str(SMOKE_REPORT),'sha256':SMOKE_REPORT_SHA}}
    def observe():
        values=observe_job_members(child);before=len(own_history);remember_members(own_history,values)
        if len(own_history)!=before:
            receipt['observed_owned_members']=[v.value() for _,v in sorted(own_history.items())];m.write(receipt_path,receipt)
        return values
    try:
        receipt['host_admission']=check_host(host_resources(cwd),admission=True)
        request=select_requests(cwd);m.write(cwd/'request.json',request)
        copied={}
        for relative,expected in recipe['source_pins'].items():
            if relative.endswith('process_runner.py'):continue
            target=cwd/'code'/relative;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(m.raw(PROJECT/relative,expected=expected));copied['code/'+relative]=expected
        for relative in ('mnc_harness/__init__.py','mnc_harness/adapters/__init__.py'):
            target=cwd/'code'/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b'')
            copied['code/'+relative]=hashlib.sha256(b'').hexdigest()
        for source,expected in ((WORKER,WORKER_SHA),(m.PROBE,m.PROBE_SHA)):
            (cwd/source.name).write_bytes(m.raw(source,expected=expected));copied[source.name]=expected
        weights=PROJECT.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'
        if weights.stat().st_size!=WEIGHT_BYTES or m.sha(weights)!=WEIGHT_SHA256:
            raise ValueError('patchcore_pipeline_weights_changed')
        manifest={'source_pins':copied,'request_sha256':digest(request),'python_sha256':m.PYTHON_SHA,
            'site':str(m.ENV/'Lib/site-packages'),'weights':str(weights),'gpu_uuid':m.GPU,
            'runtime_manifest':str(m.RUNTIME),'runtime_manifest_sha256':m.RUNTIME_SHA}
        m.write(cwd/'manifest.json',manifest);receipt.update(request_sha256=digest(request),manifest_sha256=digest(manifest))
        receipt['host_before_launch']=check_host(host_resources(cwd),admission=True)
        baseline=m.checked_snapshot(m.snapshot())
        if baseline['free_mib']<6144:raise ValueError('patchcore_pipeline_gpu_not_admissible')
        child=_WindowsJob();args=[str(m.PYTHON),'-I','-S','-B',str(cwd/WORKER.name),'--request',str(cwd/'request.json'),
            '--manifest',str(cwd/'manifest.json'),'--output',str(cwd/'result.json')]
        child.start(args,m.environment(cwd),cwd,4096);receipt.update(child.evidence);receipt['controls']=m.own_controls(child)
        initial=observe()
        if child.evidence['pid'] not in {v.pid for v in initial}:raise ValueError('patchcore_pipeline_suspended_leader_missing')
        receipt['baseline']=m.admit_baseline(baseline,m.snapshot());receipt.update(state='running',execution_attempted=True)
        m.write(receipt_path,receipt);child.resume();resumed=True;deadline=time.monotonic()+RUNTIME_SECONDS
        while True:
            code=child.poll()
            if code is not None:receipt['exit_code']=code;break
            if time.monotonic()>=deadline:raise ValueError('patchcore_pipeline_timeout')
            observe();gpu=m.snapshot();members=observe()
            code=child.poll()
            if code is not None:receipt['exit_code']=code;break
            m.monitor_resources(gpu,receipt['baseline'],members)
            current_host=check_host(host_resources(cwd))
            receipt['host_min_available_ram_bytes']=min(receipt.get('host_min_available_ram_bytes',current_host['available_ram_bytes']),current_host['available_ram_bytes'])
            receipt['host_min_disk_free_bytes']=min(receipt.get('host_min_disk_free_bytes',current_host['disk_free_bytes']),current_host['disk_free_bytes'])
            for path in (cwd/'result.json',cwd/'failure.json',cwd/'progress.json',cwd/'memory-phases.json'):
                if path.exists() and path.stat().st_size>1024**2:raise ValueError('patchcore_pipeline_control_output_limit')
            time.sleep(.1)
        if receipt['exit_code']!=0:raise ValueError('patchcore_pipeline_worker_failed')
        result=m.parse(m.raw(cwd/'result.json',1024**2));validate_result(result,request,cwd)
        receipt['result']={'path':str(cwd/'result.json'),'sha256':m.sha(cwd/'result.json'),'value':result}
    except BaseException as error:
        failure=str(error) if re.fullmatch(r'(?:patchcore_pipeline|local_smoke|local_job)_[a-z_]{1,140}',str(error)) else type(error).__name__
        receipt['error_code']=failure;receipt['parent_error_type']=type(error).__name__
        if type(getattr(error,'resource_observation',None)) is dict:receipt['resource_stop_observation']=error.resource_observation
        frames=[];trace=error.__traceback__
        while trace is not None:
            name=Path(trace.tb_frame.f_code.co_filename).name
            if name in (Path(__file__).name,'local_gpu_job.py','process_runner.py'):
                frames.append({'file':name,'function':trace.tb_frame.f_code.co_name[:80],'line':trace.tb_lineno})
            trace=trace.tb_next
        receipt['parent_failure_frames']=frames[-12:]
        if isinstance(error,(KeyboardInterrupt,SystemExit)):interruption=error
    finally:
        try:
            if child is not None and child.job:observe()
        except BaseException as error:receipt['final_member_observation_error_type']=type(error).__name__
        receipt['observed_owned_members']=[v.value() for _,v in sorted(own_history.items())]
        try:receipt.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as error:receipt.update(cleanup_verified=False,cleanup_error_type=type(error).__name__)
        try:
            end=m.checked_snapshot(m.snapshot());absent=absence_for_all_observed(end['process_ids'],own_history) if own_history else not resumed
            receipt['post_gpu']={'gpu_uuid':m.GPU,'free_mib':end['free_mib'],'process_inventory_complete':True,
                'device_memory_complete':True,'all_observed_owned_pids_absent':absent,'other_gpu_idle_claimed':False,
                'per_process_memory_bytes':None,'gpu_absence_scope':'all_native_job_member_pids_observed_with_start_identity'}
            receipt['gpu_cleanup_verified']=absent is True
        except BaseException as error:receipt['post_gpu_error_type']=type(error).__name__;receipt['gpu_cleanup_verified']=None
        try:
            for relative,expected in recipe['source_pins'].items():m.raw(PROJECT/relative,expected=expected)
            for relative,expected in SCORING_SOURCES.items():m.raw(PROJECT/relative,expected=expected)
            m.raw(WORKER,expected=WORKER_SHA);m.raw(m.PROBE,expected=m.PROBE_SHA)
            m.raw(V1_PARENT,expected=V1_PARENT_SHA);m.raw(V1_REPORT,expected=V1_REPORT_SHA)
            m.raw(m.RUNTIME,32*1024**2,m.RUNTIME_SHA)
            if m.sha(Path(__file__))!=receipt['parent_source_sha256']:raise ValueError('patchcore_pipeline_parent_changed')
            receipt['source_pins_unchanged']=True
        except BaseException:receipt['source_pins_unchanged']=False
        try:
            if m.sha(m.PYTHON)!=m.PYTHON_SHA or weights is None or m.sha(weights)!=WEIGHT_SHA256 or request is None:
                raise ValueError('patchcore_pipeline_input_unverified')
            for row in request['fit']['samples']+[r for b in request['dev'] for r in b['samples']]:
                if m.sha(row['image_path'])!=row['image_sha256']:raise ValueError('patchcore_pipeline_image_changed')
            receipt['inputs_and_python_unchanged']=True
        except BaseException:receipt['inputs_and_python_unchanged']=False
        if (cwd/'failure.json').exists():
            try:receipt['failure_details']=m.parse(m.raw(cwd/'failure.json',65536))
            except BaseException:receipt['failure_details_unreadable']=True
        if (cwd/'progress.json').exists():
            try:receipt['progress']=m.parse(m.raw(cwd/'progress.json',65536))
            except BaseException:receipt['progress_unreadable']=True
        if (cwd/'memory-phases.json').exists():
            try:receipt['memory_phases']=m.parse(m.raw(cwd/'memory-phases.json',65536))
            except BaseException:receipt['memory_phases_unreadable']=True
        receipt['elapsed_wall_seconds']=time.monotonic()-started
        receipt['overall_verified']=failure is None and 'final_member_observation_error_type' not in receipt and receipt['cleanup_verified'] is True and receipt['gpu_cleanup_verified'] is True and receipt['source_pins_unchanged'] is True and receipt['inputs_and_python_unchanged'] is True
        receipt['state']='raw_completed_and_cleanup_verified' if receipt['overall_verified'] else 'failed_or_cleanup_unverified'
        m.write(receipt_path,receipt)
    if receipt['overall_verified']:
        try:
            metrics=score_verified(receipt,request,cwd);metrics_path=cwd/'development-metrics.json';m.write(metrics_path,metrics)
            receipt['metrics']={'path':str(metrics_path),'sha256':m.sha(metrics_path),'value':metrics}
            receipt['state']='exposed_development_evaluated'
        except BaseException as error:
            receipt.update(overall_verified=False,state='raw_cleanup_verified_scoring_failed',scoring_error_type=type(error).__name__)
        m.write(receipt_path,receipt)
    if interruption is not None:raise interruption
    return {'path':str(receipt_path),'sha256':m.sha(receipt_path),'overall_verified':receipt['overall_verified'],'state':receipt['state']}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args()
    if not args.execute:parser.print_help();return
    try:result=execute()
    except BaseException as error:
        print(json.dumps({'state':'parent_failed_or_interrupted','error_type':type(error).__name__,
            'error_code':str(error) if re.fullmatch('patchcore_pipeline_[a-z_]{1,140}',str(error)) else None,'confidence':None,'factory_qualified':False}))
        raise SystemExit(130 if isinstance(error,KeyboardInterrupt) else 1)
    print(json.dumps(result))
    if result.get('overall_verified') is not True:raise SystemExit(1)


if __name__=='__main__':main()
