"""Fixed local native1024 tiled320 TRAIN499 bank and exposed DEV175/clean157 evaluation.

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
WORKER=PROJECT/'tools/patchcore-local-tiled-worker.py'
WORKER_SHA='27553ee0348883dcc4e5c749b7052734a209c63334333dee7578aa50372be7a9'
EXTENSION=PROJECT/'mnc_harness/patchcore_tiled.py'
EXTENSION_SHA='3e476f877bb26fc67e47e4929d0f0a102f5630de5eabcff6b7f3c628ac2914c3'
ADAPTER=PROJECT/'mnc_harness/adapters/patchcore_tiled_worker.py'
ADAPTER_SHA='0962ede6618fdc25f4429cd76f1e8509c80a740a4a6a5ab555ec2c30d61f166f'
SELECTED_TILE_SIZE=512  # Root selected ONE profile after the actual12/63tile probe.
QUANTILE_SHA='4dcc30cf5db55689308e017d7b94cd49570e89d70a1f65ae067e51c2b3879ba7'
WHOLE_METRICS=PROJECT/'qa-output/patchcore-serialization-recovery-v1/00000000-0000-4000-8000-8f006fdccfc8/development-metrics.json'
WHOLE_METRICS_SHA='14a34f471a14cec6829da21e855204dd695612546f0dbe0da143c5a9903a6f56'
WHOLE_PROOF=WHOLE_METRICS.parent/'serialization-recovery-proof.json'
WHOLE_PROOF_SHA='f2e422fecee3e006ce6efdc474dd8d52c42c91d0fcf04853dce2999849784a47'
WHOLE_REPORT=PROJECT/'qa-output/patchcore-local-development-whole320-v2/00000000-0000-4000-8000-8f006fdccfc8.json'
WHOLE_REPORT_SHA='721e1650f50ef205449906c37034cd9c31d62ea892f1729286f6dd1874a17f0b'
WHOLE_PARENT=PROJECT/'tools/run-patchcore-local-development-v2.py'
WHOLE_PARENT_SHA='149913a4e0e615fbcec1e3f179532d4ee65d65c42f66f2dda16a081018171a36'
TILED_PROBE_PARENT=PROJECT/'tools/run-patchcore-local-tiled-probe.py'
TILED_PROBE_PARENT_SHA='05fb00b26cd92fa73bdb57ffd75e786d639f720500fa194a36c492c0cd494daf'
TILED_PROBE_REPORT=PROJECT/'qa-output/patchcore-tiled-probe-v1/00000000-0000-4000-8000-e709d28044f1.json'
TILED_PROBE_REPORT_SHA='cdd58d96643487a64c1027f20f7e7bf70a614aa063525f7a318ffe2adb104c4b'
ROOT=PROJECT/'runtime/patchcore-local-tiled-v1'
QA=PROJECT/'qa-output/patchcore-local-tiled-v1'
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
    if not isinstance(WORKER_SHA,str) or not isinstance(EXTENSION_SHA,str) or not isinstance(ADAPTER_SHA,str) or SELECTED_TILE_SIZE not in (512,1024):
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
    m.raw(WORKER,expected=WORKER_SHA);m.raw(EXTENSION,expected=EXTENSION_SHA);m.raw(ADAPTER,expected=ADAPTER_SHA)
    m.raw(PROJECT/'mnc_harness/patchcore_local_development_v2.py',expected=QUANTILE_SHA)
    completed=m.parse(m.raw(WHOLE_METRICS,expected=WHOLE_METRICS_SHA));proof=m.parse(m.raw(WHOLE_PROOF,expected=WHOLE_PROOF_SHA))
    m.raw(WHOLE_REPORT,expected=WHOLE_REPORT_SHA);m.raw(WHOLE_PARENT,expected=WHOLE_PARENT_SHA)
    if (completed.get('scoring_proof_sha256')!=WHOLE_PROOF_SHA or completed.get('factory_qualified') is not False
            or proof.get('original_failed_report',{}).get('sha256')!='721e1650f50ef205449906c37034cd9c31d62ea892f1729286f6dd1874a17f0b'
            or completed.get('native_policy',{}).get('complete') is not True):
        raise ValueError('patchcore_pipeline_original_whole320_comparison_evidence_changed')
    from types import ModuleType
    probe_raw=m.raw(TILED_PROBE_PARENT,expected=TILED_PROBE_PARENT_SHA)
    probe=ModuleType('reviewed_tiled_probe_support');probe.__file__=str(TILED_PROBE_PARENT)
    exec(compile(probe_raw,str(TILED_PROBE_PARENT),'exec'),probe.__dict__)
    actual=m.parse(m.raw(TILED_PROBE_REPORT,expected=TILED_PROBE_REPORT_SHA))
    probe_cwd=PROJECT/'runtime/patchcore-tiled-probe-v1/00000000-0000-4000-8000-e709d28044f1'
    if (actual.get('job_id')!=probe_cwd.name or Path(actual.get('cwd',''))!=probe_cwd
            or actual.get('parent_source_sha256')!=TILED_PROBE_PARENT_SHA
            or any(actual.get(k) is not True for k in ('overall_verified','cleanup_verified','gpu_cleanup_verified','source_pins_unchanged','inputs_and_python_unchanged'))
            or type(actual.get('remaining_processes')) is not int or actual['remaining_processes']!=0
            or type(actual.get('exit_code')) is not int or actual['exit_code']!=0
            or actual.get('post_gpu',{}).get('all_observed_owned_pids_absent') is not True
            or actual.get('probe_scope')!='both12_and63_native_tiles_feature_full8k_gemm_original_fusion_timing_only'
            or not actual.get('observed_owned_members') or actual.get('candidate_bank_fitted') is not False
            or actual.get('source_pins')!=probe.SOURCES):
        raise ValueError('patchcore_pipeline_actual_tiled_probe_and_whole_job_cleanup_required')
    request=m.parse(m.raw(probe_cwd/'request.json',expected=actual['request_sha256']))
    pin=actual.get('result',{})
    if Path(pin.get('path',''))!=probe_cwd/'result.json' or pin.get('value')!=m.parse(m.raw(probe_cwd/'result.json',65536,pin.get('sha256'))):
        raise ValueError('patchcore_pipeline_actual_tiled_probe_raw_result_changed')
    probe.validate_result(pin['value'],request)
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


def selected_recipe():
    from mnc_harness.patchcore_tiled import TiledRecipe
    if type(SELECTED_TILE_SIZE) is not int or SELECTED_TILE_SIZE not in (512,1024):
        raise ValueError('patchcore_pipeline_selected_tile_profile_unregistered')
    return TiledRecipe(tile_size=SELECTED_TILE_SIZE)


def profile():
    from mnc_harness.patchcore_tiled import ThresholdRule,TiledRecipe,memory_plan,RUNTIME_SECONDS,QUERY_ROWS,SUPPORT_ROWS,MEMORY_PROFILE
    m=smoke()
    return {'schema_version':1,'source_pins':m.SOURCES|{'mnc_harness/patchcore_tiled.py':EXTENSION_SHA,
            'mnc_harness/adapters/patchcore_tiled_worker.py':ADAPTER_SHA,
            'mnc_harness/patchcore_local_development_v2.py':QUANTILE_SHA},
        'parent_scoring_sources':SCORING_SOURCES,
        'worker_sha256':WORKER_SHA,'parent_sha256':m.sha(Path(__file__)),'runtime_sha256':m.RUNTIME_SHA,
        'python_sha256':m.PYTHON_SHA,'feature_proof_sha256':SMOKE_REPORT_SHA,'threshold_rule':asdict(ThresholdRule(tile_size=SELECTED_TILE_SIZE)),
        'memory_profile':MEMORY_PROFILE,'distance_block_shape':[QUERY_ROWS,SUPPORT_ROWS],
        'prior_failed_attempt':{'path':str(V1_REPORT),'sha256':V1_REPORT_SHA,'elapsed_wall_seconds':121.63999999999942,
            'old_parent_sha256':V1_PARENT_SHA,'old_bank_adopted':False,
            'fresh_bank_reason':'prior_oom_thresholds_failed_no_completed_runtime_postverification'},
        'limits':{'job_private_memory_mib':4096,'allocator_fraction':.30,'cpu_affinity_count':4,
                  'timeout_seconds':RUNTIME_SECONDS,'disk_free_admission_bytes':24*1024**3,'disk_free_reserve_bytes':16*1024**3,
                  'host_available_ram_admission_bytes':8*1024**3,'host_available_ram_reserve_bytes':4*1024**3},
        'high_resolution_recipe':json.loads(canonical(asdict(selected_recipe()))),'memory_plan':memory_plan(),
        'prior_completed_whole320':{'metrics_sha256':WHOLE_METRICS_SHA,'proof_sha256':WHOLE_PROOF_SHA,
            'original_failed_report_sha256':WHOLE_REPORT_SHA,'elapsed_wall_seconds':806.7660000000033,
            'whole320_bank_adopted':False,'reason':'new_tile_preprocessing_sampling_and_distance_precision_require_new_bank'},
        'selected_tiled_probe':{'parent_sha256':TILED_PROBE_PARENT_SHA,'report_sha256':TILED_PROBE_REPORT_SHA,
            'selected_tile_size':SELECTED_TILE_SIZE,'scope':'compatibility_timing_not_candidate_bank_or_performance'},
        'json_codec':'ensure_ascii_false_sorted_compact_utf8_v1',
        'cohort':'SoliDAIR_TRAIN499_normals_DEV175_and_common_clean157','confidence':None,'factory_qualified':False}


def select_requests(cwd):
    from mnc_harness.patchcore import load_cohort,membership,opaque,make_requests,DATASET_SHA256
    from mnc_harness.patchcore_tiled import ThresholdRule,validate_request_set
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
        'dev_membership_sha256':members['dev_membership_sha256'],'threshold_rule':asdict(ThresholdRule(tile_size=SELECTED_TILE_SIZE))}
    # make_requests only constructs paths; paths must name our actual copies.
    for batch in request['dev']:
        for row in batch['samples']:row['image_path']=str(paths[row['sample_id']])
    validate_request_set(request);return request


def validate_result(value,request,cwd):
    from mnc_harness.patchcore_tiled import PatchcoreRecipe
    m=smoke()
    fields={'schema_version','state','request_sha256','recipe_sha256','gpu_uuid','fit_count','dev_count','bank_manifest',
        'threshold_evidence','batches','precision','allocator_fraction','peak_allocated_bytes','peak_reserved_bytes',
        'elapsed_compute_seconds','source_labels_supplied_to_model','calibration_qualified','factory_qualified','confidence','runtime_prepost',
        'memory_profile','distance_block_shape','phase_memory','sampling_plan','distance_diagnostics','memory_plan'}
    if (type(value) is not dict or set(value)!=fields or value.get('state')!='native_tiled_raw_development_completed'
            or type(value.get('schema_version')) is not int or value['schema_version']!=1
            or value.get('request_sha256')!=digest(request) or value.get('recipe_sha256')!=selected_recipe().fingerprint
            or value.get('gpu_uuid')!=m.GPU or type(value.get('fit_count')) is not int or value['fit_count']!=499
            or type(value.get('dev_count')) is not int or value['dev_count']!=175
            or value.get('precision')!='FP32_no_autocast_no_TF32' or value.get('allocator_fraction')!=.30
            or value.get('source_labels_supplied_to_model') is not False or value.get('confidence','missing') is not None
            or value.get('calibration_qualified') is not False or value.get('factory_qualified') is not False):
        raise ValueError('patchcore_pipeline_complete_raw_result_required')
    from mnc_harness.patchcore_tiled import QUERY_ROWS,SUPPORT_ROWS,MEMORY_PROFILE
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
    from mnc_harness.patchcore_tiled import memory_plan
    if value.get('memory_plan')!=memory_plan():raise ValueError('patchcore_pipeline_memory_plan_changed')
    diagnostic=value.get('distance_diagnostics')
    if (type(diagnostic) is not dict or set(diagnostic)!={'negative_before_clamp_count','minimum_before_clamp','matrix_calls','maximum_matrix_elements'}
            or any(type(diagnostic.get(k)) is not int or diagnostic[k]<0 for k in ('negative_before_clamp_count','matrix_calls','maximum_matrix_elements'))
            or not 0<diagnostic['maximum_matrix_elements']<=QUERY_ROWS*SUPPORT_ROWS or diagnostic['matrix_calls']<=0
            or type(diagnostic['minimum_before_clamp']) not in (int,float) or not math.isfinite(diagnostic['minimum_before_clamp'])
            or diagnostic['minimum_before_clamp']>0):raise ValueError('patchcore_pipeline_matrix_precision_evidence_invalid')
    expected_paths={'bank_manifest':cwd/'bank/bank-manifest.json','threshold_evidence':cwd/'bank/threshold-evidence.json',
                    'sampling_plan':cwd/'sampling-plan.jsonl'}
    for key,path in expected_paths.items():
        pin=value.get(key,{})
        if type(pin) is not dict or set(pin)!={'path','sha256'} or Path(pin['path'])!=path:
            raise ValueError('patchcore_pipeline_owned_metadata_path_changed')
        m.raw(path,(8 if key=='sampling_plan' else 1)*1024**2,pin['sha256'])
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
        score_complete_dev,WEIGHT_SHA256)
    from mnc_harness.patchcore_tiled import predictions_from_result,PatchcoreRecipe,verify_sampling_plan
    from mnc_harness.patchcore_tiled import TrainThresholdPolicy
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
            or bank.get('recipe_sha256')!=selected_recipe().fingerprint or bank.get('weight_sha256')!=WEIGHT_SHA256
            or bank.get('feature_rows')!=798400 or bank.get('bank_rows')!=7984 or bank.get('dimension')!=1024
            or (cwd/'bank/bank.f32').stat().st_size!=7984*1024*4
            or type(bank.get('selected_indices')) is not list or len(bank['selected_indices'])!=7984
            or any(type(index) is not int or not 0<=index<798400 for index in bank['selected_indices'])
            or bank.get('selected_indices_sha256')!=digest(bank['selected_indices'])
            or bank.get('sampling_plan_sha256')!=result['sampling_plan']['sha256']
            or Path(bank.get('sampling_plan_path',''))!=cwd/'sampling-plan.jsonl'
            or bank.get('precoreset_sampling')!='fixed1600_per_original_normal_photo_all_native_tiles_v1'
            or m.sha(cwd/'bank/bank.f32')!=bank.get('bank_sha256')):
        raise ValueError('patchcore_pipeline_exact499_new_bank_required')
    verify_sampling_plan(cwd/'sampling-plan.jsonl',request['fit']['samples'],result['sampling_plan']['sha256'],selected_recipe())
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
        'bank_manifest_sha256':result['bank_manifest']['sha256'],'recipe_sha256':selected_recipe().fingerprint,'sampling_plan_sha256':result['sampling_plan']['sha256']}
    inference_policy={'recipe_sha256':selected_recipe().fingerprint,'threshold_evidence_sha256':threshold_pin.sha256,
        'native_region_cap':100,'comparison_region_cap':5,'score_normalization':'none','confidence':None,
        'distance_precision_profile':'FP32_norm_gemm_squared_l2_clamp_zero_no_autocast_no_TF32_v1',
        'direct_subtract_bit_identity_claimed':False}
    cleanup_path=cwd/'cleanup-evidence.json';proof_path=cwd/'scoring-proof.json'
    if cleanup_path.exists() or proof_path.exists():raise ValueError('patchcore_pipeline_scoring_evidence_already_exists')
    m.write(cleanup_path,receipt)
    proof={'schema_version':1,'kind':'trusted_local_patchcore_tiled_complete_raw_rescore_v1',
        'parent_source_sha256':receipt['parent_source_sha256'],'scoring_sources':SCORING_SOURCES,
        'cleanup_evidence':{'path':str(cleanup_path),'sha256':m.sha(cleanup_path)},
        'request_sha256':digest(request),'raw_result_sha256':receipt['result']['sha256'],'raw_batches':result['batches'],
        'model_bundle':model_bundle,'inference_policy':inference_policy,'confidence':None,'factory_qualified':False}
    m.write(proof_path,proof)
    return {'schema_version':1,'candidate_id':'patchcore-wr50-tiled-v1-'+digest(model_bundle)[:12],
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
    from mnc_harness.patchcore_tiled import RUNTIME_SECONDS,DISK_RESERVE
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
