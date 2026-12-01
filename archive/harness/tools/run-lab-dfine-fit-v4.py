"""Opt-in V4 D-FINE-X full FP32 fit probe.

Default is inert. No arbitrary entry point, model, dataset, command, or resume
argument is accepted. Credentials and remote stderr never enter reports.
"""

import argparse
from dataclasses import asdict
import hashlib
import importlib.util
import json
import logging
import math
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import signal
import sys
import time
from uuid import UUID, uuid4

PROJECT = Path(__file__).resolve().parent.parent
CUDA_CLIENT_SHA = 'b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
CUDA_CLIENT = PROJECT / 'tools/run-lab-cuda-smoke.py'
if hashlib.sha256(CUDA_CLIENT.read_bytes()).hexdigest() != CUDA_CLIENT_SHA:
    raise ValueError('dfine_fit_reviewed_cuda_client_changed')
_loader = importlib.util.spec_from_file_location('mnc_fixed_cuda_parent', CUDA_CLIENT)
cuda = importlib.util.module_from_spec(_loader);_loader.loader.exec_module(cuda)
ROOT, RUNTIME, PYTHON, PYTHON_SHA, GUARD_SHA = cuda.ROOT, cuda.RUNTIME, cuda.PYTHON, cuda.PYTHON_SHA, cuda.GUARD_SHA
ASSET_ROOT = ROOT + '/assets/dfine-train-seed42-v2'
PLAN = PROJECT / 'runtime/dfine-development/lab-stage-v2/transfer-plan.json'
PLAN_SHA = 'f36b5081b38bb1d7a57585194f9a2c06ef6302a0d67503816f7b85ea1ca7c219'
HISTORICAL_WORKER_SHA = 'be1ac33a10495ff0c23024b39e40faef7811f223a136178c9eafd0cc78f60948'
PIXEL_WORKER_SHA = '83ad4bfff67231ac0e851d4d389aa733622bec7efa8eb68a06ece0ce3654d3a7'
NUMERICS_WORKER_SHA = '6f86ba1a43ef5f06f7558c8a1b4002b1297fc54eaf24ca1e1ab1caae285a1045'
WORKER_SHA = '1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e'
CORRECTION_ROOT = ROOT + '/assets/dfine-pixel-contract-v3'
CORRECTION_PLAN = PROJECT / 'runtime/dfine-development/pixel-contract-v3/patch-plan.json'
CORRECTION_PLAN_SHA = '5825fabf78e31dd3882d7d46b9f46b652751f34ad425fa06e4c7a719c4d2a3d3'
CORRECTION_HELPER_SHA = '8828f6de1b995de43a2378eac19710be59eff17289b11d4ff7053362ab6d2210'
CORRECTION_SUCCESS = PROJECT / 'qa-output/dfine-worker-patch/success.json'
ORIGINAL_FAILURE_JOB = '00000000-0000-4000-8000-a99eb5854997'
ORIGINAL_ASSET_RECEIPT_SHA = 'c5685ea2756167fbeb47cf10952f7841d28620f7467bb3df906ce8fdfcf307c6'
FIT_SCOPE = 'dfine_x_fp32_micro1_one_optimizer_step_peak_only'
QA = PROJECT / 'qa-output/dfine-lab-fit-v4'
ASSET_SUCCESS = PROJECT / 'qa-output/dfine-lab-upload/asset-verification-success.json'
CUDA_SUCCESS = PROJECT / 'qa-output/lab-cuda-smoke/success.json'
ASSET_VERIFIER_SHA = '02f40949a0ed356d11bee42c9accab4ddced4dd31d5bac6aaeda54e4ee1e98aa'
UPLOADER_SHA = '544fc40ac2c3362ccefee463541a716df3c3365e8a5a6c0f82ff813384e4ff73'
NUMERICS_ROOT=ROOT+'/assets/dfine-numerics-v4'
NUMERICS_PLAN=PROJECT/'runtime/dfine-development/numerics-v4/patch-plan.json'
NUMERICS_PLAN_SHA='4aac369904269c2f44965ca8d581f4c8ac8ac0f1f0ab203c8c669f3a51a82fdd'
NUMERICS_HELPER_SHA='c5ff59d1d3408940a12104da229cfacf06eee2a73cc73b89bd88c41201181b01'
NUMERICS_RECEIPT_SHA='38ed594da57b22c0a10e368b58a23295e794e8a3477913fffe813f6cafffc80a'
NUMERICS_SUCCESS=PROJECT/'qa-output/dfine-numerics-patch/success.json'
DIAGNOSTIC_JOB='00000000-0000-4000-8000-1feb1dc9c141'
DIAGNOSTIC_REPORT_SHA='5b78eea9bb5f552ca5e2f151c0e52e07fc6d851936f7d73faf7b6e4055c24dab'
DIAGNOSTIC_CLIENT=PROJECT/'tools/run-lab-dfine-fit-diagnostic.py'
DIAGNOSTIC_CLIENT_SHA='01fae4cba85493aa7eefed9dddbb497034b33ba5d68981b0ee67906e14c6b06d'
QUIESCENCE_PROOF=PROJECT/'qa-output/lab-cleanup'/(DIAGNOSTIC_JOB+'-external-quiescence.json')
QUIESCENCE_PROOF_SHA='f76a9a65d48bfe3bbb5ef1b2d977a180b61e092611797e03cc429e2ca824a9ab'
QUIESCENCE_AUDITOR=PROJECT/'tools/audit-lab-diagnostic-quiescence.py'
QUIESCENCE_AUDITOR_SHA='328a481c43055f8f7bb240ae1f496879169fcbc454b582ee16ffd7af5f326baa'
CURRENT_GUARD_SHA='caed62f6e0093355e5b46783af28054707007f54480d7f6b452a62fa4d234572'
CURRENT_GUARD=PROJECT/'mnc_harness/lab_fp32_fit_guard.py'
FP32_ROOT=ROOT+'/assets/dfine-fp32-v5'
FP32_PLAN=PROJECT/'runtime/dfine-development/fp32-v5/patch-plan.json'
FP32_PLAN_SHA='42bb81d3a2d6b420087b96f1413ffc053da52d222648fb6843ceeb18bdf97874'
FP32_HELPER_SHA='bc6096711164b58042da997aee9fac4d529609f42ab8d919d1ee704c851376d9'
FP32_RECEIPT_SHA='681de8732d7eab8accc4a93e256f72e491b91b21b7e4077d1f1ad88f7a8792e9'
FP32_SUCCESS=PROJECT/'qa-output/dfine-fp32-patch/success.json'
PRIOR_NUMERIC_JOB='00000000-0000-4000-8000-29301e4fc0d4'
PRIOR_NUMERIC_REPORT_SHA='df4c84844056fa3599bee0959c9287f4550229a27faddbd508150ab6c25adb57'
PRIOR_NUMERIC_SHA='7cf40baaaca1192ae6655a18b5cf0b776aa8e1aa15663a7c00b5f392148594da'
PRIOR_CLIENT=PROJECT/'tools/run-lab-dfine-fit-v3.py'
PRIOR_CLIENT_SHA='a52778ed1fd8c3a2f88e986eaf9c677e7a8d14224e7cd1390ac3c192708af8ba'
PRECISION_EVIDENCE={'precision_policy':'full_fp32_model_loss_backward_v1',
    'runtime_precision_override':True,'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,
    'scaler_enabled':False,'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.0}
_current_guard_module=None


def get_guard():
    # A single module identity owns every current dataclass. Historical proofs
    # deliberately retain the immutable CUDA client's original 3a7 classes.
    global _current_guard_module
    if cuda.hash_file(CURRENT_GUARD)!=CURRENT_GUARD_SHA:raise ValueError('dfine_fit_current_guard_changed')
    if _current_guard_module is None:
        loader=importlib.util.spec_from_file_location('mnc_fixed_fp32_fit_guard_v4',CURRENT_GUARD)
        module=importlib.util.module_from_spec(loader);sys.modules[loader.name]=module;loader.loader.exec_module(module)
        _current_guard_module=module
    return _current_guard_module


def precision_matches(value):
    return type(value) is dict and all(key in value and
        ((type(expected) is float and type(value[key]) in (int,float) and math.isfinite(value[key]) and value[key]==expected)
         or (type(expected) is not float and type(value[key]) is type(expected) and value[key]==expected))
        for key,expected in PRECISION_EVIDENCE.items())


_SHA = re.compile(r'[0-9a-f]{64}\Z')


def fixed_plan():
    if cuda.hash_file(PLAN) != PLAN_SHA:
        raise ValueError('dfine_fit_transfer_plan_changed')
    plan = cuda.read_json(PLAN)
    if (plan.get('remote_root') != ASSET_ROOT or plan.get('owner_uid') != 1015
            or plan.get('file_count') != 701 or len(plan.get('files', [])) != 701
            or plan.get('total_bytes') != 1931276571 or plan.get('samples') != 542 or plan.get('boxes') != 56):
        raise ValueError('dfine_fit_transfer_plan_denominator_changed')
    return plan


def fit_policy():
    return get_guard().GuardPolicy(shared_authorized_ref='user:2026-10-16-sharing-performance-development',
        mode='shared_fit_probe', max_runtime_seconds=300, lease_ttl_seconds=15,
        gpu_budget_mib=12000, gpu_context_reserve_mib=1024, gpu_free_reserve_mib=16384, gpu_fraction=.25)


def fit_arguments(cwd):
    return ('fit-probe', '--assets', FP32_ROOT + '/assets.v5.json', '--train-manifest',
        ASSET_ROOT + '/train/train-manifest.json', '--settings', ASSET_ROOT + '/settings.json',
        '--device', 'cuda', '--output', cwd + '/fit-probe')


def asset_evidence(report, plan):
    spec, audit = report.get('spec', {}), report.get('post_exit_audit', {})
    result, guard = audit.get('asset_verification_result') or {}, audit.get('receipt') or {}
    job, command = report.get('job_id'), spec.get('command', {})
    files = {row['relative_path']: {'bytes': row['bytes'], 'sha256': row['sha256'], 'mode': 0o600} for row in plan['files']}
    inventory = {'schema_version': 1, 'purpose': 'fixed_dfine_uploaded_assets_inventory_v1', 'root': ASSET_ROOT,
        'owner_uid': 1015, 'transfer_plan_sha256': PLAN_SHA, 'files': files, 'file_count': 701, 'total_bytes': 1931276571}
    if (ASSET_VERIFIER_SHA is None or type(job) is not str or str(UUID(job)) != job
            or report.get('scenario') != 'verify_dfine_assets' or report.get('cleanup_verified') is not True
            or report.get('exit_code') != 0 or spec.get('job_id') != job or spec.get('own_uid') != 1015
            or spec.get('approved_root') != ROOT or spec.get('cwd') != ROOT + '/' + job
            or spec.get('policy', {}).get('mode') != 'cpu' or spec.get('gpu_uuid') is not None
            or command.get('entrypoint') != ROOT + '/' + job + '/verify-dfine-lab-assets.py'
            or command.get('entrypoint_sha256') != ASSET_VERIFIER_SHA or command.get('python_sha256') != PYTHON_SHA
            or command.get('python_executable') != PYTHON
            or guard.get('state') != 'worker_succeeded' or guard.get('worker_cleanup_verified') is not True
            or guard.get('gpu_uuid') is not None or audit.get('unit_inactive') is not True
            or audit.get('guardian_identity_absent') is not True or audit.get('source_pins_unchanged') is not True
            or audit.get('cgroup_members') != [] or audit.get('owned_cwd_processes') != []
            or result.get('state') != 'dfine_assets_full_sha256_verified' or result.get('root') != ASSET_ROOT
            or result.get('transfer_plan_sha256') != PLAN_SHA or result.get('file_count') != 701
            or result.get('total_bytes') != 1931276571 or result.get('full_inventory_and_sha256_verified') is not True
            or result.get('expected_files_fingerprint') != cuda.fingerprint(files)
            or result.get('actual_files_fingerprint') != cuda.fingerprint(files)
            or result.get('inventory_sha256') != cuda.fingerprint(inventory)
            or result.get('sha256_bytes_actually_read') != 1931276571
            or result.get('source_sha256') != ASSET_VERIFIER_SHA or result.get('python_sha256') != PYTHON_SHA
            or result.get('integrity_helper_sha256') != cuda.PERMISSIONS_SHA
            or result.get('uploader_source_sha256') != UPLOADER_SHA or not _SHA.fullmatch(result.get('upload_owner_sha256',''))
            or result.get('owner_uid') != 1015 or result.get('guard_job_id') != job
            or result.get('model_ready') is not None or result.get('gpu_ready') is not None
            or any(result.get(key) is not False for key in ('model_loaded', 'package_code_imported', 'gpu_used'))
            or not _SHA.fullmatch(audit.get('asset_verification_receipt_sha256', ''))
            or not _SHA.fullmatch(result.get('inventory_sha256', ''))
            or any(type(result.get(key)) is not int for key in ('file_count', 'total_bytes','owner_uid','sha256_bytes_actually_read'))):
        raise ValueError('dfine_fit_assets_not_fully_verified_and_clean')
    args = ['--execute', '--plan', ROOT + '/' + job + '/transfer-plan.json', '--plan-sha256', PLAN_SHA,
        '--source-sha256', ASSET_VERIFIER_SHA, '--python-sha256', PYTHON_SHA]
    readonly=dict(command.get('readonly_file_pins', []))
    if (command.get('arguments') != args or readonly.get(ROOT + '/' + job + '/transfer-plan.json') != PLAN_SHA
            or readonly.get(ROOT + '/' + job + '/finalize-lab-runtime-permissions.py') != cuda.PERMISSIONS_SHA):
        raise ValueError('dfine_fit_asset_verifier_recipe_changed')
    published = audit.get('asset_verification_receipt')
    if (type(published) is not dict or cuda.fingerprint(published) != audit['asset_verification_receipt_sha256']
            or result.get('verification_receipt_sha256') != audit['asset_verification_receipt_sha256']
            or set(published) != set(result) - {'verification_receipt_sha256'}
            or any(published[key] != result[key] for key in published if key not in {'guard_job_id', 'memory_trace', 'io_priority'})):
        raise ValueError('dfine_fit_published_asset_receipt_changed')
    return {'result': result, 'receipt': published, 'receipt_sha256': audit['asset_verification_receipt_sha256']}


def cuda_success_evidence(report):
    if (report.get('state') != 'cuda_arithmetic_and_cleanup_verified' or report.get('exit_code') != 0
            or report.get('cleanup_verified') is not True or report.get('model_loaded') is not False
            or report.get('training_performed') is not False or report.get('gpu_used') is not True):
        raise ValueError('dfine_fit_actual_cuda_arithmetic_required')
    spec = cuda.reconstruct_spec(report['spec'])
    audit = report.get('post_exit_audit', {});result = audit.get('cuda_result') or {};runtime = audit.get('runtime_receipt') or {}
    if (spec.job_id != report.get('job_id') or cuda.evaluate_cleanup(audit, spec)['cleanup_verified'] is not True
            or (audit.get('receipt') or {}).get('state') != 'worker_succeeded'
            or result.get('state') != 'cuda_arithmetic_verified' or result.get('cuda_math_passed') is not True
            or result.get('model_loaded') is not False or result.get('training_performed') is not False
            or result.get('gpu_uuid') != spec.gpu_uuid or result.get('uid') != 1015
            or result.get('input_shape') != [512, 512] or result.get('dtype') != 'float32'
            or runtime.get('state') != 'completed_runtime_reverified' or runtime.get('tree_reverified_after_entrypoint') is not True):
        raise ValueError('dfine_fit_cuda_success_evidence_invalid')
    return spec.command.runtime_registration


def completed_parent_report(pointer, reports_root):
    value=cuda.read_json(pointer);job=value.get('job_id')
    if type(job) is not str or str(UUID(job))!=job:raise ValueError('dfine_fit_parent_report_uuid_invalid')
    original=cuda.read_json(reports_root/(job+'.json'))
    if any(value.get(key)!=item for key,item in original.items()):raise ValueError('dfine_fit_parent_success_pointer_changed')
    return value


def completed_correction_report():
    value=completed_parent_report(CORRECTION_SUCCESS,PROJECT/'qa-output/lab-guard')
    original=PROJECT/'qa-output/lab-guard'/(value['job_id']+'.json')
    if value.get('original_report_sha256')!=cuda.hash_file(original):
        raise ValueError('dfine_fit_correction_original_report_sha_changed')
    return value


def fixed_readonly_pins(plan, evidence, finalizer, assets):
    # Images are bound by the complete guarded inventory and TRAIN manifest.
    # They are verified again when read by the reviewed worker. Source and core
    # model/data metadata are directly pinned in the command before/after run.
    pins = [(row['remote_path'], row['sha256']) for row in plan['files']
            if not row['relative_path'].startswith('train/inputs/')]
    pins += [tuple(pin) for pin in evidence['preparation_pins']]
    registration = finalizer['registration']
    pins += [(RUNTIME + '/tree-manifest.json', registration['manifest_sha256']),
        (RUNTIME + '/requirements-audit.json', registration['requirements_audit_sha256']),
        (RUNTIME + '/permissions-finalization-receipt.json', finalizer['receipt_sha256']),
        (ASSET_ROOT + '/.transfer/verification-receipt.json', assets['receipt_sha256'])]
    return tuple(dict(pins).items())


def correction_plan():
    if cuda.hash_file(CORRECTION_PLAN) != CORRECTION_PLAN_SHA:raise ValueError('dfine_fit_correction_plan_changed')
    value=cuda.read_json(CORRECTION_PLAN)
    if (value.get('root')!=CORRECTION_ROOT or value.get('original_asset_root')!=ASSET_ROOT
            or value.get('original_transfer_plan_sha256')!=PLAN_SHA or value.get('worker_sha256')!=PIXEL_WORKER_SHA
            or value.get('historical_worker_sha256')!=HISTORICAL_WORKER_SHA or value.get('owner_uid')!=1015
            or value.get('preserves_original_labels_splits_images') is not True
            or value.get('model_imported') is not False or value.get('gpu_used') is not False
            or len(value.get('files',[]))!=5 or sum(row['bytes'] for row in value['files'])!=60265):
        raise ValueError('dfine_fit_correction_plan_contract_changed')
    return value


def correction_evidence(report,plan,original_assets):
    spec=report.get('spec') or {};command=spec.get('command') or {};audit=report.get('post_exit_audit') or {}
    result=audit.get('worker_correction_result') or {};published=audit.get('worker_correction_receipt') or {}
    receipt=audit.get('receipt') or {};job=report.get('job_id');sha=audit.get('worker_correction_receipt_sha256')
    expected_files={row['relative_path']:{'sha256':row['sha256'],'bytes':row['bytes']} for row in plan['files']}
    if (type(job) is not str or str(UUID(job))!=job or spec.get('job_id')!=job
            or report.get('cleanup_verified') is not True or type(report.get('exit_code')) is not int or report['exit_code']!=0
            or spec.get('own_uid')!=1015 or spec.get('approved_root')!=ROOT or spec.get('cwd')!=ROOT+'/'+job
            or spec.get('guardian_sha256')!=GUARD_SHA or spec.get('guardian_path')!=ROOT+'/'+job+'/lab_guard.py'
            or spec.get('policy',{}).get('mode')!='cpu' or spec.get('gpu_uuid') is not None
            or command.get('entrypoint')!=ROOT+'/'+job+'/stage-dfine-worker-patch.py'
            or command.get('entrypoint_sha256')!=CORRECTION_HELPER_SHA or command.get('python_executable')!=PYTHON
            or command.get('python_sha256')!=PYTHON_SHA or receipt.get('state')!='worker_succeeded'
            or receipt.get('worker_cleanup_verified') is not True or audit.get('unit_inactive') is not True
            or audit.get('guardian_identity_absent') is not True or audit.get('source_pins_unchanged') is not True
            or audit.get('cgroup_members')!=[] or audit.get('owned_cwd_processes')!=[]
            or result.get('state')!='dfine_worker_correction_sha256_verified' or result.get('root')!=CORRECTION_ROOT
            or type(result.get('schema_version')) is not int or result['schema_version']!=1
            or result.get('purpose')!='source_rgb_digest_correction_only_v3' or result.get('owner_uid')!=1015
            or result.get('plan_sha256')!=CORRECTION_PLAN_SHA or result.get('source_sha256')!=CORRECTION_HELPER_SHA
            or result.get('python_sha256')!=PYTHON_SHA
            or result.get('guard_job_id')!=job or result.get('worker_sha256')!=PIXEL_WORKER_SHA or result.get('files')!=expected_files
            or type(result.get('file_count')) is not int or result['file_count']!=5
            or type(result.get('total_bytes')) is not int or result['total_bytes']!=60265
            or result.get('original_asset_receipt_sha256')!=ORIGINAL_ASSET_RECEIPT_SHA
            or original_assets['receipt_sha256']!=ORIGINAL_ASSET_RECEIPT_SHA
            or type(result.get('original_images_copied')) is not int or result['original_images_copied']!=0
            or result.get('original_labels_or_splits_modified') is not False
            or result.get('model_imported') is not False or result.get('gpu_used') is not False
            or not _SHA.fullmatch(sha or '') or result.get('published_receipt_sha256')!=sha
            or cuda.fingerprint(published)!=sha):
        raise ValueError('dfine_fit_worker_correction_not_verified_and_clean')
    body=dict(result);body.pop('published_receipt_sha256',None)
    if body!=published:raise ValueError('dfine_fit_correction_published_body_changed')
    args=['--execute','--plan',ROOT+'/'+job+'/patch-plan.json','--plan-sha256',CORRECTION_PLAN_SHA,'--source-sha256',CORRECTION_HELPER_SHA]
    pins=dict(command.get('readonly_file_pins',[]))
    if (command.get('arguments')!=args or pins.get(ROOT+'/'+job+'/patch-plan.json')!=CORRECTION_PLAN_SHA
            or pins.get(ROOT+'/'+job+'/finalize-lab-runtime-permissions.py')!=cuda.PERMISSIONS_SHA):
        raise ValueError('dfine_fit_correction_recipe_changed')
    typed=dict(spec);cmd=dict(typed.pop('command'));cmd['arguments']=tuple(cmd['arguments'])
    cmd['readonly_file_pins']=tuple(tuple(row) for row in cmd['readonly_file_pins'])
    if cmd.get('runtime_registration') is not None:cmd['runtime_registration']=cuda.LinuxRuntimeRegistration(**cmd['runtime_registration'])
    typed['policy']=cuda.GuardPolicy(**typed['policy'])
    cpu_spec=cuda.JobSpec(**typed,command=cuda.ReviewedCommand(**cmd))
    if (cuda.typed_snapshot(audit['snapshot']).gpu_telemetry_complete is not True
            or cuda.evaluate_cleanup(audit,cpu_spec)['cleanup_verified'] is not True):
        raise ValueError('dfine_fit_correction_external_cleanup_unverified')
    owner={key:published[key] for key in ('schema_version','purpose','owner_uid','root','plan_sha256','source_sha256','original_asset_receipt_sha256')}
    return {'receipt':published,'receipt_sha256':sha,'files':expected_files,'owner_sha256':cuda.fingerprint(owner)}


def original_failure_evidence():
    path=PROJECT/'qa-output/dfine-lab-fit'/(ORIGINAL_FAILURE_JOB+'.json')
    value=cuda.read_json(path);spec_value=dict(value['spec']);command=dict(spec_value.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(row) for row in command['readonly_file_pins'])
    command['runtime_registration']=cuda.LinuxRuntimeRegistration(**command['runtime_registration'])
    spec_value['policy']=cuda.GuardPolicy(**spec_value['policy'])
    spec=cuda.JobSpec(**spec_value,command=cuda.ReviewedCommand(**command))
    failures=(value.get('post_exit_audit') or {}).get('fit_failure_receipts') or []
    expected_args=('fit-probe','--assets',ASSET_ROOT+'/assets.v2.json','--train-manifest',ASSET_ROOT+'/train/train-manifest.json',
        '--settings',ASSET_ROOT+'/settings.json','--device','cuda','--output',spec.cwd+'/fit-probe')
    if (value.get('job_id')!=ORIGINAL_FAILURE_JOB or value.get('exit_code')!=1
            or spec.command.entrypoint!=ASSET_ROOT+'/code/mnc_harness/adapters/dfine_worker.py'
            or spec.command.entrypoint_sha256!=HISTORICAL_WORKER_SHA
            or spec.command.arguments!=expected_args or asdict(spec.policy)!=asdict(fit_policy())
            or value.get('source_pins',{}).get(str(PROJECT/'tools/run-lab-dfine-fit.py'))!='5429d6010ce83f66cf6213425dee73efaa09e69c758e1a5b0d823e26e3749f3e'
            or value.get('cleanup_verified') is not True or cuda.evaluate_cleanup(value['post_exit_audit'],spec)['cleanup_verified'] is not True
            or not any((row.get('value') or {}).get('error_code')=='dfine_decoded_pixels_changed' for row in failures)):
        raise ValueError('dfine_fit_original_failure_provenance_changed')
    return {'job_id':ORIGINAL_FAILURE_JOB,'report_sha256':cuda.hash_file(path),'worker_sha256':HISTORICAL_WORKER_SHA,
        'error_code':'dfine_decoded_pixels_changed','cleanup_verified':True,'preserved':True}


def numerics_plan():
    if NUMERICS_HELPER_SHA is None or not _SHA.fullmatch(NUMERICS_HELPER_SHA):
        raise ValueError('dfine_fit_numerics_helper_not_frozen')
    if cuda.hash_file(NUMERICS_PLAN)!=NUMERICS_PLAN_SHA:raise ValueError('dfine_fit_numerics_plan_changed')
    value=cuda.read_json(NUMERICS_PLAN)
    if (value.get('root')!=NUMERICS_ROOT or value.get('purpose')!='official_loss_precision_and_gradient_diagnostics_v4'
            or value.get('original_asset_root')!=ASSET_ROOT or value.get('original_transfer_plan_sha256')!=PLAN_SHA
            or value.get('worker_sha256')!=NUMERICS_WORKER_SHA or value.get('historical_worker_sha256')!=PIXEL_WORKER_SHA
            or type(value.get('owner_uid')) is not int or value['owner_uid']!=1015
            or value.get('preserves_original_labels_splits_images') is not True
            or value.get('model_imported') is not False or value.get('gpu_used') is not False
            or len(value.get('files',[]))!=5 or sum(row['bytes'] for row in value['files'])!=73401):
        raise ValueError('dfine_fit_numerics_plan_contract_changed')
    return value


def completed_numerics_report():
    value=completed_parent_report(NUMERICS_SUCCESS,PROJECT/'qa-output/lab-guard')
    if value.get('original_report_sha256')!=cuda.hash_file(PROJECT/'qa-output/lab-guard'/(value['job_id']+'.json')):
        raise ValueError('dfine_fit_numerics_original_report_sha_changed')
    return value


def numerics_evidence(report,plan,original_assets):
    if NUMERICS_HELPER_SHA is None or NUMERICS_RECEIPT_SHA is None:
        raise ValueError('dfine_fit_numerics_actual_publication_not_pinned')
    data=report.get('spec') or {};command=data.get('command') or {};audit=report.get('post_exit_audit') or {}
    result=audit.get('numerics_patch_result') or {};published=audit.get('numerics_patch_receipt') or {}
    receipt=audit.get('receipt') or {};job=report.get('job_id');sha=audit.get('numerics_patch_receipt_sha256')
    files={row['relative_path']:{'sha256':row['sha256'],'bytes':row['bytes']} for row in plan['files']}
    if (type(job) is not str or str(UUID(job))!=job or data.get('job_id')!=job
            or report.get('cleanup_verified') is not True or type(report.get('exit_code')) is not int or report['exit_code']!=0
            or data.get('own_uid')!=1015 or data.get('approved_root')!=ROOT or data.get('cwd')!=ROOT+'/'+job
            or data.get('guardian_sha256')!=GUARD_SHA or data.get('guardian_path')!=ROOT+'/'+job+'/lab_guard.py'
            or data.get('policy',{}).get('mode')!='cpu' or data.get('gpu_uuid') is not None
            or command.get('entrypoint')!=ROOT+'/'+job+'/stage-dfine-numerics-patch.py'
            or command.get('entrypoint_sha256')!=NUMERICS_HELPER_SHA or command.get('python_executable')!=PYTHON
            or command.get('python_sha256')!=PYTHON_SHA or receipt.get('state')!='worker_succeeded'
            or receipt.get('worker_cleanup_verified') is not True or audit.get('unit_inactive') is not True
            or audit.get('guardian_identity_absent') is not True or audit.get('source_pins_unchanged') is not True
            or audit.get('cgroup_members')!=[] or audit.get('owned_cwd_processes')!=[]
            or result.get('state')!='dfine_numerics_patch_sha256_verified' or result.get('root')!=NUMERICS_ROOT
            or type(result.get('schema_version')) is not int or result['schema_version']!=1
            or result.get('purpose')!='official_loss_precision_and_gradient_diagnostics_v4' or result.get('owner_uid')!=1015
            or result.get('plan_sha256')!=NUMERICS_PLAN_SHA or result.get('source_sha256')!=NUMERICS_HELPER_SHA
            or result.get('python_sha256')!=PYTHON_SHA or result.get('guard_job_id')!=job
            or result.get('worker_sha256')!=NUMERICS_WORKER_SHA or result.get('files')!=files
            or type(result.get('file_count')) is not int or result['file_count']!=5
            or type(result.get('total_bytes')) is not int or result['total_bytes']!=73401
            or result.get('original_asset_receipt_sha256')!=ORIGINAL_ASSET_RECEIPT_SHA
            or original_assets['receipt_sha256']!=ORIGINAL_ASSET_RECEIPT_SHA
            or type(result.get('original_images_copied')) is not int or result['original_images_copied']!=0
            or result.get('original_labels_or_splits_modified') is not False
            or result.get('model_imported') is not False or result.get('gpu_used') is not False
            or not _SHA.fullmatch(sha or '') or sha!=NUMERICS_RECEIPT_SHA or result.get('published_receipt_sha256')!=sha
            or cuda.fingerprint(published)!=sha):raise ValueError('dfine_fit_numerics_not_verified_and_clean')
    body=dict(result);body.pop('published_receipt_sha256',None)
    if body!=published:raise ValueError('dfine_fit_numerics_published_body_changed')
    args=['--execute','--plan',ROOT+'/'+job+'/patch-plan.json','--plan-sha256',NUMERICS_PLAN_SHA,'--source-sha256',NUMERICS_HELPER_SHA]
    pins=dict(command.get('readonly_file_pins',[]))
    if (command.get('arguments')!=args or pins.get(ROOT+'/'+job+'/patch-plan.json')!=NUMERICS_PLAN_SHA
            or pins.get(ROOT+'/'+job+'/finalize-lab-runtime-permissions.py')!=cuda.PERMISSIONS_SHA):
        raise ValueError('dfine_fit_numerics_recipe_changed')
    typed=dict(data);cmd=dict(typed.pop('command'));cmd['arguments']=tuple(cmd['arguments'])
    cmd['readonly_file_pins']=tuple(tuple(row) for row in cmd['readonly_file_pins'])
    if cmd.get('runtime_registration') is not None:cmd['runtime_registration']=cuda.LinuxRuntimeRegistration(**cmd['runtime_registration'])
    typed['policy']=cuda.GuardPolicy(**typed['policy']);spec=cuda.JobSpec(**typed,command=cuda.ReviewedCommand(**cmd))
    if (cuda.typed_snapshot(audit['snapshot']).gpu_telemetry_complete is not True
            or cuda.evaluate_cleanup(audit,spec)['cleanup_verified'] is not True):raise ValueError('dfine_fit_numerics_external_cleanup_unverified')
    owner={key:published[key] for key in ('schema_version','purpose','owner_uid','root','plan_sha256','source_sha256','original_asset_receipt_sha256')}
    return {'receipt':published,'receipt_sha256':sha,'files':files,'owner_sha256':cuda.fingerprint(owner)}


def fp32_plan():
    if FP32_HELPER_SHA is None or not _SHA.fullmatch(FP32_HELPER_SHA):
        raise ValueError('dfine_fit_fp32_helper_not_frozen')
    if cuda.hash_file(FP32_PLAN)!=FP32_PLAN_SHA:raise ValueError('dfine_fit_fp32_plan_changed')
    value=cuda.read_json(FP32_PLAN)
    if (value.get('root')!=FP32_ROOT or value.get('purpose')!='full_fp32_model_loss_backward_v5'
            or value.get('original_asset_root')!=ASSET_ROOT or value.get('original_transfer_plan_sha256')!=PLAN_SHA
            or value.get('worker_sha256')!=WORKER_SHA or value.get('historical_worker_sha256')!=NUMERICS_WORKER_SHA
            or type(value.get('owner_uid')) is not int or value['owner_uid']!=1015
            or value.get('preserves_original_labels_splits_images') is not True
            or value.get('model_imported') is not False or value.get('gpu_used') is not False
            or len(value.get('files',[]))!=5 or sum(row['bytes'] for row in value['files'])!=75795):
        raise ValueError('dfine_fit_fp32_plan_contract_changed')
    return value


def completed_fp32_report():
    value=completed_parent_report(FP32_SUCCESS,PROJECT/'qa-output/lab-guard')
    if value.get('original_report_sha256')!=cuda.hash_file(PROJECT/'qa-output/lab-guard'/(value['job_id']+'.json')):
        raise ValueError('dfine_fit_fp32_original_report_sha_changed')
    return value


def fp32_evidence(report,plan,original_assets):
    if FP32_HELPER_SHA is None or FP32_RECEIPT_SHA is None:
        raise ValueError('dfine_fit_fp32_actual_publication_not_pinned')
    data=report.get('spec') or {};command=data.get('command') or {};audit=report.get('post_exit_audit') or {}
    result=audit.get('fp32_patch_result') or {};published=audit.get('fp32_patch_receipt') or {}
    receipt=audit.get('receipt') or {};job=report.get('job_id');sha=audit.get('fp32_patch_receipt_sha256')
    files={row['relative_path']:{'sha256':row['sha256'],'bytes':row['bytes']} for row in plan['files']}
    if (type(job) is not str or str(UUID(job))!=job or data.get('job_id')!=job
            or report.get('cleanup_verified') is not True or type(report.get('exit_code')) is not int or report['exit_code']!=0
            or data.get('own_uid')!=1015 or data.get('approved_root')!=ROOT or data.get('cwd')!=ROOT+'/'+job
            or data.get('guardian_sha256')!=GUARD_SHA or data.get('guardian_path')!=ROOT+'/'+job+'/lab_guard.py'
            or data.get('policy',{}).get('mode')!='cpu' or data.get('gpu_uuid') is not None
            or command.get('entrypoint')!=ROOT+'/'+job+'/stage-dfine-fp32-patch.py'
            or command.get('entrypoint_sha256')!=FP32_HELPER_SHA or command.get('python_executable')!=PYTHON
            or command.get('python_sha256')!=PYTHON_SHA or receipt.get('state')!='worker_succeeded'
            or receipt.get('worker_cleanup_verified') is not True or audit.get('unit_inactive') is not True
            or audit.get('guardian_identity_absent') is not True or audit.get('source_pins_unchanged') is not True
            or audit.get('cgroup_members')!=[] or audit.get('owned_cwd_processes')!=[]
            or result.get('state')!='dfine_fp32_patch_sha256_verified' or result.get('root')!=FP32_ROOT
            or type(result.get('schema_version')) is not int or result['schema_version']!=1
            or result.get('purpose')!='full_fp32_model_loss_backward_v5' or result.get('owner_uid')!=1015
            or result.get('plan_sha256')!=FP32_PLAN_SHA or result.get('source_sha256')!=FP32_HELPER_SHA
            or result.get('python_sha256')!=PYTHON_SHA or result.get('guard_job_id')!=job
            or result.get('worker_sha256')!=WORKER_SHA or result.get('files')!=files
            or type(result.get('file_count')) is not int or result['file_count']!=5
            or type(result.get('total_bytes')) is not int or result['total_bytes']!=75795
            or result.get('original_asset_receipt_sha256')!=ORIGINAL_ASSET_RECEIPT_SHA
            or original_assets['receipt_sha256']!=ORIGINAL_ASSET_RECEIPT_SHA
            or type(result.get('original_images_copied')) is not int or result['original_images_copied']!=0
            or result.get('original_labels_or_splits_modified') is not False
            or result.get('model_imported') is not False or result.get('gpu_used') is not False
            or not _SHA.fullmatch(sha or '') or sha!=FP32_RECEIPT_SHA or result.get('published_receipt_sha256')!=sha
            or cuda.fingerprint(published)!=sha):raise ValueError('dfine_fit_fp32_not_verified_and_clean')
    body=dict(result);body.pop('published_receipt_sha256',None)
    if body!=published:raise ValueError('dfine_fit_fp32_published_body_changed')
    args=['--execute','--plan',ROOT+'/'+job+'/patch-plan.json','--plan-sha256',FP32_PLAN_SHA,'--source-sha256',FP32_HELPER_SHA]
    pins=dict(command.get('readonly_file_pins',[]))
    if (command.get('arguments')!=args or pins.get(ROOT+'/'+job+'/patch-plan.json')!=FP32_PLAN_SHA
            or pins.get(ROOT+'/'+job+'/finalize-lab-runtime-permissions.py')!=cuda.PERMISSIONS_SHA):
        raise ValueError('dfine_fit_fp32_recipe_changed')
    typed=dict(data);cmd=dict(typed.pop('command'));cmd['arguments']=tuple(cmd['arguments'])
    cmd['readonly_file_pins']=tuple(tuple(row) for row in cmd['readonly_file_pins'])
    if cmd.get('runtime_registration') is not None:cmd['runtime_registration']=cuda.LinuxRuntimeRegistration(**cmd['runtime_registration'])
    typed['policy']=cuda.GuardPolicy(**typed['policy']);spec=cuda.JobSpec(**typed,command=cuda.ReviewedCommand(**cmd))
    if (cuda.typed_snapshot(audit['snapshot']).gpu_telemetry_complete is not True
            or cuda.evaluate_cleanup(audit,spec)['cleanup_verified'] is not True):raise ValueError('dfine_fit_fp32_external_cleanup_unverified')
    owner={key:published[key] for key in ('schema_version','purpose','owner_uid','root','plan_sha256','source_sha256','original_asset_receipt_sha256')}
    return {'receipt':published,'receipt_sha256':sha,'files':files,'owner_sha256':cuda.fingerprint(owner)}



def _fixed_module(path,pin,name):
    if cuda.hash_file(path)!=pin:raise ValueError('dfine_fit_prior_proof_source_changed')
    loader=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(loader);loader.loader.exec_module(module)
    return module


def prior_diagnostic_evidence():
    original_path=PROJECT/'qa-output/dfine-lab-fit-diagnostic'/(DIAGNOSTIC_JOB+'.json')
    if cuda.hash_file(original_path)!=DIAGNOSTIC_REPORT_SHA or cuda.hash_file(QUIESCENCE_PROOF)!=QUIESCENCE_PROOF_SHA:
        raise ValueError('dfine_fit_prior_diagnostic_or_quiescence_changed')
    original=cuda.read_json(original_path);proof=cuda.read_json(QUIESCENCE_PROOF)
    diagnostic=_fixed_module(DIAGNOSTIC_CLIENT,DIAGNOSTIC_CLIENT_SHA,'mnc_fixed_v3_prior_diagnostic')
    auditor=_fixed_module(QUIESCENCE_AUDITOR,QUIESCENCE_AUDITOR_SHA,'mnc_fixed_v3_quiescence_auditor')
    spec=diagnostic.reconstruct_spec(original['spec']);receipt=original['post_exit_audit']['receipt']
    keys=tuple(tuple(row) for row in receipt['owned_identity_keys'])
    identities=tuple((receipt[name]['pid'],receipt[name]['uid'],receipt[name]['start_ticks']) for name in ('worker','guardian'))
    if (spec.job_id!=DIAGNOSTIC_JOB or original.get('cleanup_verified') is not False
            or receipt.get('worker_cleanup_verified') is not False or set(keys)!=set(identities)
            or any(key[1]!=1015 for key in keys) or receipt['worker']['pid']!=receipt['worker']['pgid']
            or any(receipt[name]['cwd']!=spec.cwd or not receipt[name]['cgroup'].endswith('/'+spec.unit) for name in ('worker','guardian'))
            or not diagnostic.diagnostic_verified(original['post_exit_audit'],spec)
            or proof.get('schema_version')!=1 or proof.get('job_id')!=DIAGNOSTIC_JOB
            or proof.get('original_report_sha256')!=DIAGNOSTIC_REPORT_SHA or proof.get('auditor_source_sha256')!=QUIESCENCE_AUDITOR_SHA
            or proof.get('original_worker_self_cleanup_verified') is not False or proof.get('external_quiescence_verified') is not True
            or proof.get('ssh_connection_closed') is not True
            or any(proof.get(key) is not False for key in ('processes_signalled','model_called','gpu_context_created','fit_promotion_allowed',
                'original_report_modified','bulk_asset_integrity_reverified'))
            or not auditor.evaluate(proof.get('audits') or [],spec,keys,diagnostic)):
        raise ValueError('dfine_fit_prior_external_quiescence_unverified')
    attempts=[]
    for path in (PROJECT/'qa-output/dfine-lab-fit'/(ORIGINAL_FAILURE_JOB+'.json'),
            PROJECT/'qa-output/dfine-lab-fit-v2'/'00000000-0000-4000-8000-7a9d73966109.json',original_path):
        value=cuda.read_json(path);duration=value.get('ended_at',0)-value.get('started_at',0)
        if not math.isfinite(duration) or duration<0:raise ValueError('dfine_fit_prior_cost_invalid')
        attempts.append({'job_id':value['job_id'],'report_sha256':cuda.hash_file(path),'elapsed_wall_seconds':duration,
            'state':value['state'],'original_cleanup_verified':value.get('cleanup_verified')})
    return {'diagnostic_job_id':DIAGNOSTIC_JOB,'original_report_sha256':DIAGNOSTIC_REPORT_SHA,
        'external_quiescence_proof_sha256':QUIESCENCE_PROOF_SHA,'original_worker_self_cleanup_verified':False,
        'external_quiescence_verified':True,'fit_promotion_allowed':False,'prior_attempts':attempts}


def prior_numeric_failure_evidence():
    path=PROJECT/'qa-output/dfine-lab-fit-v3'/(PRIOR_NUMERIC_JOB+'.json')
    if cuda.hash_file(path)!=PRIOR_NUMERIC_REPORT_SHA:raise ValueError('dfine_fit_prior_numeric_report_changed')
    prior=_fixed_module(PRIOR_CLIENT,PRIOR_CLIENT_SHA,'mnc_fixed_v4_prior_numeric_parent')
    value=cuda.read_json(path);audit=value.get('post_exit_audit') or {};spec=prior.reconstruct_spec(value['spec'])
    record=audit.get('numeric_diagnostics') or {};numeric=record.get('value') or {};checks=numeric.get('gradient_checks') or []
    losses=numeric.get('losses_by_label') or {};duration=value.get('ended_at',0)-value.get('started_at',0)
    finite=lambda item:type(item) in (int,float) and math.isfinite(item)
    if (value.get('job_id')!=PRIOR_NUMERIC_JOB or spec.job_id!=PRIOR_NUMERIC_JOB
            or value.get('execution_attempted') is not True or value.get('exit_code')!=1
            or value.get('state')!='not_verified' or value.get('cleanup_verified') is not True
            or value.get('ssh_connection_closed') is not True
            or value.get('source_pins',{}).get(str(PRIOR_CLIENT))!=PRIOR_CLIENT_SHA
            or cuda.evaluate_cleanup(audit,spec)['cleanup_verified'] is not True
            or cuda.typed_snapshot(audit['snapshot']).gpu_telemetry_complete is not True
            or record.get('sha256')!=PRIOR_NUMERIC_SHA or cuda.fingerprint(numeric)!=PRIOR_NUMERIC_SHA
            or numeric.get('binding')!=value.get('expected_binding')
            or numeric.get('precision_policy')!='model_amp_fp16_loss_explicit_fp32_v1'
            or numeric.get('initial_grad_scaler_scale')!=65536 or numeric.get('automatic_overflow_retries')!=0
            or numeric.get('successful_optimizer_steps')!=0 or numeric.get('fit_probe_exposures')!=2
            or numeric.get('nonfinite_loss_replacement_used') is not False or numeric.get('raw_tensors_saved') is not False
            or set(losses)!={'negative','positive'} or any(type(row) is not dict or not row
                or any(not finite(item) for item in row.values()) for row in losses.values())
            or len(checks)!=2 or checks[0].get('phase')!='negative_after_scaled_backward'
            or checks[0].get('all_elements_finite') is not True
            or checks[1].get('phase')!='positive_after_scaled_backward' or checks[1].get('all_elements_finite') is not False
            or [checks[1].get(key) for key in ('nan_elements','positive_inf_elements','negative_inf_elements')]!=[33522680,5,19]
            or any(audit.get(key) is not None for key in ('fit_receipt','checkpoint_receipt','checkpoint_readback'))
            or not finite(duration) or duration<=0):
        raise ValueError('dfine_fit_prior_numeric_failure_provenance_invalid')
    return {'job_id':PRIOR_NUMERIC_JOB,'report_sha256':PRIOR_NUMERIC_REPORT_SHA,'numeric_diagnostics_sha256':PRIOR_NUMERIC_SHA,
        'worker_sha256':NUMERICS_WORKER_SHA,'cleanup_verified':True,'fit_promotion_allowed':False,
        'elapsed_wall_seconds':duration,'successful_optimizer_steps':0,'preserved':True,
        'observed_failure':'finite_losses_nonfinite_positive_scaled_gradient',
        'new_experiment_reason':'full_fp32_model_loss_backward_no_active_scaler_or_tf32'}


def post_constants(spec, plan):
    value = cuda.audit_constants(spec)
    large = {row['remote_path']: row['sha256'] for row in plan['files'] if row['bytes'] > 8*1024**2}
    value['bulk_asset_pins_verified_by_guardian_final_command_check'] = [[path, sha] for path, sha in value['pins'] if path in large]
    value['pins'] = [[path, sha] for path, sha in value['pins'] if path not in large]
    value.update(host_memory_reserve_bytes=spec.policy.host_memory_reserve_bytes,
        max_memory_psi_full_avg10=spec.policy.max_memory_psi_full_avg10)
    return value


def reconstruct_spec(value):
    guard=get_guard()
    data = dict(value);command = dict(data.pop('command'))
    command['arguments'] = tuple(command['arguments']);command['readonly_file_pins'] = tuple(tuple(row) for row in command['readonly_file_pins'])
    command['runtime_registration'] = guard.LinuxRuntimeRegistration(**command['runtime_registration'])
    data['policy'] = guard.GuardPolicy(**data['policy'])
    spec = guard.JobSpec(**data, command=guard.ReviewedCommand(**command))
    if (spec.own_uid != 1015 or spec.approved_root != ROOT or spec.cwd != ROOT + '/' + spec.job_id
            or spec.guardian_path != spec.cwd + '/lab_fp32_fit_guard.py' or spec.guardian_sha256 != CURRENT_GUARD_SHA
            or spec.command.entrypoint != FP32_ROOT + '/code/mnc_harness/adapters/dfine_worker.py'
            or spec.command.entrypoint_sha256 != WORKER_SHA or spec.command.arguments != fit_arguments(spec.cwd)
            or spec.command.python_executable != PYTHON or spec.command.python_sha256 != PYTHON_SHA
            or spec.policy != fit_policy() or spec.command.fit_probe_scope != FIT_SCOPE):
        raise ValueError('dfine_fit_prior_spec_outside_fixed_probe')
    return spec


def attempt_signature(plan, registration):
    return cuda.fingerprint({'purpose': FIT_SCOPE, 'plan_sha256': PLAN_SHA, 'worker_sha256': WORKER_SHA,
        'correction_plan_sha256':CORRECTION_PLAN_SHA,
        'numerics_plan_sha256':NUMERICS_PLAN_SHA, 'fp32_plan_sha256':FP32_PLAN_SHA, 'guard_sha256': CURRENT_GUARD_SHA, 'runtime': asdict(registration), 'policy': asdict(fit_policy()),
        'files_fingerprint': plan['files_fingerprint']})


def reject_duplicate_attempt(signature):
    previous_rows=[]
    for path in sorted(QA.glob('*.json')):
        if not re.fullmatch(r'[0-9a-f-]{36}\.json', path.name):continue
        previous = cuda.read_json(path)
        if previous.get('attempt_signature') != signature or previous.get('execution_attempted') is not True:continue
        if previous.get('state') == 'fit_probe_and_cleanup_verified' or previous.get('fit_probe_verified') is True:
            raise ValueError('dfine_fit_same_probe_already_completed')
        previous_rows.append((previous.get('started_at',0),path,previous))
    if not previous_rows:return None
    _,path,previous=max(previous_rows,key=lambda row:row[0])
    review_path = QA / 'resource-retry-review.json'
    if not review_path.is_file():raise ValueError('dfine_fit_unchanged_failure_retry_forbidden')
    review = cuda.read_json(review_path)
    if (previous.get('cleanup_verified') is not True or (previous.get('post_exit_audit',{}).get('receipt') or {}).get('state')!='resource_pressure_stop_ours_first'
            or review.get('kind') != 'parent_reviewed_fresh_resource_change' or review.get('prior_job_id') != previous.get('job_id')
            or review.get('prior_report_sha256') != cuda.hash_file(path) or review.get('attempt_signature') != signature
            or not _SHA.fullmatch(review.get('resource_evidence_sha256', ''))
            or type(review.get('observed_at')) not in (int, float) or not math.isfinite(review['observed_at'])
            or not 0 <= time.time() - review['observed_at'] <= 300):
        raise ValueError('dfine_fit_retry_resource_evidence_invalid')
    evidence_path = QA / 'fresh-resource-evidence.json'
    if cuda.hash_file(evidence_path) != review['resource_evidence_sha256']:raise ValueError('dfine_fit_retry_resource_evidence_changed')
    resource=cuda.read_json(evidence_path)
    if (resource.get('kind')!='fixed_read_only_lab_resource_observation' or resource.get('read_only') is not True
            or resource.get('observed_at')!=review['observed_at']):raise ValueError('dfine_fit_retry_resource_evidence_invalid')
    cuda.select_gpu(resource['preflight'],fit_policy())
    return {'review_sha256':cuda.hash_file(review_path),'resource_evidence_sha256':review['resource_evidence_sha256'],
        'prior_job_id':previous['job_id'],'prior_report_sha256':review['prior_report_sha256']}


# Reuse the exact reviewed post-exit ownership/NVML probe, adding only owned
# artifact readback before a second fresh NVML snapshot. No model is imported.
_post = cuda.POST_AUDIT.replace('print(json.dumps({', 'audit={', 1).rstrip()
if not _post.endswith('}))'):raise ValueError('dfine_fit_reviewed_post_helper_shape_changed')
POST_AUDIT = 'import signal\nsignal.alarm(44)\n' + _post[:-2] + r'''
if audit['unit_inactive'] is not True:
    print(json.dumps(audit));sys.exit(0)
if io_get!=(3<<13):raise ValueError('dfine_fit_post_idle_io_unverified')
hash_deadline=time.monotonic()+40;pressure_last=None;pressure_max_gap=0;pressure_checks=0
def host_pressure():
    global pressure_last,pressure_max_gap,pressure_checks
    now=time.monotonic()
    if pressure_last is not None:
        pressure_max_gap=max(pressure_max_gap,now-pressure_last)
        if pressure_max_gap>2:raise ValueError('dfine_fit_post_pressure_readback_stale')
    pressure_last=now;pressure_checks+=1
    if time.monotonic()>hash_deadline:raise ValueError('dfine_fit_post_readback_deadline')
    memory=dict((line.split(':',1)[0],line.split(':',1)[1].strip()) for line in pathlib.Path('/proc/meminfo').read_text().splitlines())
    available=int(memory['MemAvailable'].split()[0])*1024
    full=next(line for line in pathlib.Path('/proc/pressure/memory').read_text().splitlines() if line.startswith('full '))
    avg=float(dict(part.split('=',1) for part in full.split()[1:])['avg10'])
    if not __import__('math').isfinite(avg) or avg>c['max_memory_psi_full_avg10'] or available<c['host_memory_reserve_bytes']:
        raise ValueError('dfine_fit_post_ours_stop_first_host_pressure')
host_pressure();last_host_check=time.monotonic()
def own_artifact(name,limit):
    path=folder/'fit-probe'/name
    if not path.exists():return None
    parent=path.parent;ps=parent.lstat();st=path.lstat()
    if (not stat.S_ISDIR(ps.st_mode) or ps.st_uid!=1015 or stat.S_IMODE(ps.st_mode)!=0o700
     or not stat.S_ISREG(st.st_mode) or st.st_uid!=1015 or st.st_nlink!=1 or st.st_size>limit or stat.S_IMODE(st.st_mode)!=0o600):
        raise ValueError('dfine_fit_owned_artifact_invalid')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(limit+1);last=os.fstat(stream.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if key(st)!=key(first) or key(st)!=key(last) or key(st)!=key(path.lstat()) or len(raw)>limit:raise ValueError('dfine_fit_owned_artifact_changed')
    return {'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'value':json.loads(raw),'mode':oct(stat.S_IMODE(st.st_mode))}
audit['fit_receipt']=own_artifact('fit-probe-receipt.json',512*1024)
audit['checkpoint_receipt']=own_artifact('probe-roundtrip.receipt.json',128*1024)
audit['fit_failure_receipts']=[]
out=folder/'fit-probe'
if out.exists():
    failures=sorted(out.glob('failure-*.json'))
    if len(failures)>16:raise ValueError('dfine_fit_failure_receipts_limit')
    for path in failures:audit['fit_failure_receipts'].append(own_artifact(path.name,32768))
audit['checkpoint_readback']=None
checkpoint=folder/'fit-probe/probe-roundtrip.pth'
if checkpoint.exists():
    st=checkpoint.lstat()
    directory(checkpoint.parent)
    if not stat.S_ISREG(st.st_mode) or st.st_uid!=1015 or st.st_nlink!=1 or not 0<st.st_size<=1024**3 or stat.S_IMODE(st.st_mode)!=0o600:
        raise ValueError('dfine_fit_checkpoint_type_or_limit_invalid')
    fd=os.open(checkpoint,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK);value=hashlib.sha256();done=0;started=time.monotonic()
    key=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    with os.fdopen(fd,'rb') as stream:
        if key(st)!=key(os.fstat(stream.fileno())):raise ValueError('dfine_fit_checkpoint_identity_changed')
        os.posix_fadvise(stream.fileno(),0,0,os.POSIX_FADV_SEQUENTIAL)
        while True:
            host_pressure()
            block=stream.read(1024*1024)
            if not block:break
            value.update(block);offset=done;done+=len(block)
            os.posix_fadvise(stream.fileno(),offset,len(block),os.POSIX_FADV_DONTNEED)
            delay=done/(64*1024**2)-(time.monotonic()-started)
            if delay>0:time.sleep(delay)
        os.posix_fadvise(stream.fileno(),0,0,os.POSIX_FADV_DONTNEED)
        if key(st)!=key(os.fstat(stream.fileno())) or key(st)!=key(checkpoint.lstat()):raise ValueError('dfine_fit_checkpoint_changed_during_readback')
    audit['checkpoint_readback']={'path':str(checkpoint),'sha256':value.hexdigest(),'bytes':done,'deserialized':False,
      'bytes_per_second_limit':64*1024**2,'cache_advice':'SEQUENTIAL+DONTNEED-owned-FD','io_priority_idle_verified':io_get==(3<<13)}
host_pressure()
# Recheck the exact owned unit/processes AFTER the bounded artifact readback.
shown=subprocess.run(['/usr/bin/systemctl','--user','show',c['unit'],'--property=ActiveState,LoadState,ControlGroup'],
 stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=3)
fields=dict(line.split('=',1) for line in shown.stdout.splitlines() if '=' in line)
audit['unit_inactive']=fields.get('ActiveState') in ('inactive','failed') and fields.get('LoadState') in ('loaded','not-found','masked')
if receipt is not None:
    group=pathlib.Path('/sys/fs/cgroup')/identity.cgroup.lstrip('/')
    audit['cgroup_members']=[int(v) for v in (group/'cgroup.procs').read_text().split()] if group.exists() else []
    try:audit['guardian_identity_absent']=module.read_identity(identity.pid).key!=identity.key
    except (FileNotFoundError,ProcessLookupError):audit['guardian_identity_absent']=True
owned,proc_complete,unrelated=scan_owned_processes(module,(receipt or {}).get('owned_identity_keys',[]))
audit['owned_cwd_processes']=owned;audit['proc_scan_complete']=proc_complete
audit['inaccessible_unrelated_same_uid_processes']=unrelated
reader=module.NvmlReader()
try:audit['snapshot']=dataclasses.asdict(module.read_resources(reader))
finally:reader.close()
audit['observed_monotonic']=time.monotonic()
audit['bounded_owned_checkpoint_readback']={'own_unit_inactive_required':True,'execution_inside_cpu_guarded_unit':False,
 'host_pressure_check_max_interval_seconds':2,'observed_host_pressure_max_gap_seconds':pressure_max_gap,'host_pressure_checks':pressure_checks,
 'deadline_seconds':40,'max_checkpoint_bytes':1024**3,'source_pins_unchanged':source_pins()}
audit['bulk_asset_pins_verified_by_guardian_final_command_check']=c['bulk_asset_pins_verified_by_guardian_final_command_check']
signal.alarm(0)
print(json.dumps(audit))
'''

_numeric_prefix,_numeric_suffix=POST_AUDIT.rsplit('signal.alarm(0)\nprint(json.dumps(audit))',1)
POST_AUDIT=_numeric_prefix+r'''
audit['numeric_diagnostics']=own_artifact('numeric-diagnostics.json',256*1024)
audit['failure_details']=own_artifact('failure-details.json',32768)
signal.alarm(0)
print(json.dumps(audit))
'''+_numeric_suffix


def fit_result_verified(audit, spec, expected_binding):
    result = (audit.get('fit_receipt') or {}).get('value') or {}
    pin = (audit.get('checkpoint_receipt') or {}).get('value') or {};readback = audit.get('checkpoint_readback') or {}
    runtime, allocator = audit.get('runtime_receipt') or {}, audit.get('allocator_receipt') or {}
    bounded=audit.get('bounded_owned_checkpoint_readback') or {}
    losses = result.get('probe_losses')
    finite_losses = (type(losses) is dict and set(losses) == {'negative', 'positive'}
        and all(type(row) is dict and row and all(type(v) in (int, float) and math.isfinite(v) for v in row.values()) for row in losses.values()))
    from mnc_harness.dfine_training import digest
    return (precision_matches(result) and precision_matches(pin) and result.get('fit_passed') is True and result.get('training_completed') is False
        and result.get('optimizer_step') is True and result.get('checkpoint_roundtrip') is True
        and result.get('probe_weights_must_not_initialize_full_training') is True and result.get('fit_probe_scope') == FIT_SCOPE
        and result.get('binding') == expected_binding and finite_losses
        and type(result.get('peak_allocated_bytes')) is int and type(result.get('peak_reserved_bytes')) is int
        and 0<result['peak_allocated_bytes']<=result['peak_reserved_bytes']<=12000*1024**2
        and digest(result.get('settings')) == expected_binding['settings_sha256']
        and digest(result.get('contract')) == expected_binding['contract_sha256']
        and _SHA.fullmatch(result.get('runtime_environment_fingerprint', '')) is not None
        and pin.get('binding') == expected_binding and pin.get('purpose') == 'fit_probe_discarded'
        and pin.get('updates') == 1 and type(pin.get('updates')) is int
        and pin.get('committed_exposures') == 2 and type(pin.get('committed_exposures')) is int
        and pin.get('gradients_pending') is False and pin.get('cursor') == {'epoch': 0, 'index': 0}
        and pin.get('settings_sha256') == expected_binding['settings_sha256']
        and readback.get('path') == spec.cwd + '/fit-probe/probe-roundtrip.pth'
        and readback.get('sha256') == pin.get('sha256') == result.get('checkpoint_sha256')
        and _SHA.fullmatch(readback.get('sha256', '')) is not None and readback.get('deserialized') is False
        and type(readback.get('bytes')) is int and 0<readback['bytes']<=1024**3
        and readback.get('io_priority_idle_verified') is True
        and bounded.get('own_unit_inactive_required') is True and bounded.get('execution_inside_cpu_guarded_unit') is False
        and bounded.get('source_pins_unchanged') is True
        and type(bounded.get('observed_host_pressure_max_gap_seconds')) in (int,float)
        and math.isfinite(bounded['observed_host_pressure_max_gap_seconds']) and 0<=bounded['observed_host_pressure_max_gap_seconds']<=2
        and runtime.get('state') == 'completed_runtime_reverified' and runtime.get('tree_reverified_after_entrypoint') is True
        and runtime.get('registration') == asdict(spec.command.runtime_registration)
        and allocator.get('gpu_uuid') == spec.gpu_uuid and allocator.get('fit_probe_scope') == FIT_SCOPE
        and allocator.get('allocator_budget_bytes') == 12000 * 1024**2 and allocator.get('hard_gpu_isolation') is False
        and type(allocator.get('fraction')) in (int, float) and math.isfinite(allocator['fraction']) and 0<allocator['fraction']<=.25
        and allocator.get('runtime_registration') == asdict(spec.command.runtime_registration))


def numeric_result_verified(audit,binding):
    record=audit.get('numeric_diagnostics') or {};value=record.get('value') or {};fit=(audit.get('fit_receipt') or {}).get('value') or {}
    finite=lambda item:type(item) in (int,float) and math.isfinite(item)
    if (type(record.get('bytes')) is not int or not 0<record['bytes']<=256*1024
            or not _SHA.fullmatch(record.get('sha256','')) or cuda.fingerprint(value)!=record['sha256']
            or fit.get('numeric_diagnostics_sha256')!=record['sha256'] or value.get('binding')!=binding
            or type(value.get('schema_version')) is not int or value['schema_version']!=1
            or not precision_matches(value) or not precision_matches(fit)
            or fit.get('precision_policy')!=value['precision_policy'] or value.get('phase')!='probe_completed'
            or not finite(value.get('initial_grad_scaler_scale')) or value['initial_grad_scaler_scale']!=1
            or value.get('nonfinite_loss_replacement_used') is not False or value.get('raw_tensors_saved') is not False
            or any(type(value.get(key)) is not int for key in ('automatic_overflow_retries','successful_optimizer_steps','fit_probe_exposures'))
            or value['automatic_overflow_retries']!=0 or value['successful_optimizer_steps']!=1 or value['fit_probe_exposures']!=2
            or audit.get('failure_details') is not None):return False
    losses=value.get('losses_by_label');totals=value.get('loss_totals_by_label');checks=value.get('gradient_checks')
    if (type(losses) is not dict or set(losses)!={'negative','positive'} or losses!=fit.get('probe_losses')
            or any(type(row) is not dict or not row or any(not finite(item) for item in row.values()) for row in losses.values())
            or type(totals) is not dict or set(totals)!=set(losses)
            or type(checks) is not list or len(checks)!=3):return False
    for label,row in totals.items():
        if (type(row) is not dict or set(row)!={'finite','value'} or row['finite'] is not True
                or not finite(row['value']) or not math.isclose(row['value'],sum(losses[label].values()),rel_tol=1e-5,abs_tol=1e-6)):return False
    phases=('negative_after_fp32_backward','positive_after_fp32_backward','after_disabled_scaler_unscale_before_clip')
    for row,phase,scale in zip(checks,phases,(1,1,1)):
        if (type(row) is not dict or row.get('phase')!=phase or not finite(row.get('scale')) or row['scale']!=scale
                or any(type(row.get(key)) is not int or row[key]<=0 for key in ('parameter_count_with_gradient','gradient_elements'))
                or any(type(row.get(key)) is not int or row[key]!=0 for key in ('nan_elements','positive_inf_elements','negative_inf_elements'))
                or row.get('all_elements_finite') is not True or row.get('fp64_norm_reductions_finite') is not True
                or not finite(row.get('finite_absolute_max')) or row['finite_absolute_max']<0
                or not finite(row.get('l2_norm_fp64')) or row['l2_norm_fp64']<0
                or row.get('nonfinite_parameter_examples')!=[] or type(row.get('nonfinite_parameter_examples_limit')) is not int
                or row['nonfinite_parameter_examples_limit']!=16
                or row.get('gradient_values_saved') is not False or row.get('gradients_modified_by_diagnostic') is not False):return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--audit-only', help='Canonical existing own fit UUID; never launches work')
    args = parser.parse_args(argv)
    if not args.execute:
        print(json.dumps({'state': 'not_executed', 'model_loaded': False, 'gpu_used': False}));return 0
    logging.disable(logging.CRITICAL)
    job = str(UUID(args.audit_only)) if args.audit_only else str(uuid4())
    if args.audit_only and args.audit_only != job:parser.error('Canonical own UUID required')
    QA.mkdir(parents=True, exist_ok=True);path = QA / (job + '.json');spec = None
    if args.audit_only:
        report = cuda.read_json(path);spec = reconstruct_spec(report['spec']) if report.get('spec') is not None else None
        if (spec is not None and spec.job_id != job or report.get('job_id') != job
                or spec is None and report.get('execution_attempted') is not False):raise ValueError('dfine_fit_audit_uuid_mismatch')
        plan = fixed_plan()
        report.setdefault('audit_history', []).append({'state': report.get('state'), 'cleanup_verified': report.get('cleanup_verified'),
            'post_exit_audit': report.pop('post_exit_audit', None), 'audit_error_type': report.pop('audit_error_type', None)})
    else:
        if path.exists():raise ValueError('dfine_fit_fresh_uuid_exists')
        report = {'schema_version': 1, 'job_id': job, 'state': 'created_not_connected', 'started_at': time.time(),
            'execution_attempted': False, 'model_loaded': None, 'gpu_used': None, 'training_completed': False,
            'cleanup_verified': None, 'purpose': FIT_SCOPE, 'other_processes_modified': False}
    cuda.save_report(path, report);client = channel = sftp = None;staging_constants = None
    def stage(name):report['stage']=name;cuda.save_report(path,report)
    def interrupted(signum, frame):raise InterruptedError('dfine_fit_client_interrupted')
    old_signals = {n: signal.signal(n, interrupted) for n in (signal.SIGINT, signal.SIGTERM)}
    try:
        if not args.audit_only:
            stage('parent_evidence')
            plan = fixed_plan();assets = asset_evidence(completed_parent_report(ASSET_SUCCESS,PROJECT/'qa-output/lab-guard'), plan)
            patch_plan=correction_plan()
            correction=correction_evidence(completed_correction_report(),patch_plan,assets)
            failure=original_failure_evidence();numerics_plan_value=numerics_plan()
            numerics=numerics_evidence(completed_numerics_report(),numerics_plan_value,assets)
            prior_diagnostic=prior_diagnostic_evidence()
            prior_numeric=prior_numeric_failure_evidence()
            fp32_plan_value=fp32_plan();fp32=fp32_evidence(completed_fp32_report(),fp32_plan_value,assets)
            arithmetic = cuda_success_evidence(completed_parent_report(CUDA_SUCCESS,PROJECT/'qa-output/lab-cuda-smoke'))
            evidence = cuda.installer_evidence(cuda.load_preparation_success(), cuda.read_json(PROJECT / 'requirements/model-runtime-lab.lock.json'))
            finalizer_report = cuda.read_json(PROJECT / 'qa-output/lab-guard/runtime-permissions-finalization.json')
            finalizer = cuda.finalizer_evidence(finalizer_report)
            staging_constants = cuda.no_launch_constants(job, finalizer_report)
            if asdict(arithmetic) != finalizer['registration']:raise ValueError('dfine_fit_cuda_runtime_registration_changed')
            signature = attempt_signature(plan, arithmetic);retry=reject_duplicate_attempt(signature)
            guard = CURRENT_GUARD;current=get_guard()
            if cuda.hash_file(guard) != CURRENT_GUARD_SHA:raise ValueError('dfine_fit_guard_source_changed')
            files = [Path(__file__), CUDA_CLIENT, guard,CORRECTION_PLAN,NUMERICS_PLAN,FP32_PLAN,QUIESCENCE_PROOF,DIAGNOSTIC_CLIENT,QUIESCENCE_AUDITOR,PRIOR_CLIENT,PROJECT/'qa-output/dfine-lab-fit-v3'/(PRIOR_NUMERIC_JOB+'.json')]
            pins = {str(p): cuda.hash_file(p) for p in files};snapshot = QA / (job + '-source');snapshot.mkdir(exist_ok=False)
            for index,local in enumerate(files):shutil.copyfile(local, snapshot / ('%02d-%s'%(index,local.name)))
            training_source = PROJECT / 'mnc_harness/dfine_training.py'
            expected_training = next(row['sha256'] for row in plan['files'] if row['relative_path']=='code/mnc_harness/dfine_training.py')
            if cuda.hash_file(training_source) != expected_training:raise ValueError('dfine_fit_local_training_contract_source_changed')
            for name in ('settings.json', 'train/train-manifest.json'):
                row = next(row for row in plan['files'] if row['relative_path']==name)
                if cuda.hash_file(row['local_path']) != row['sha256']:raise ValueError('dfine_fit_local_bound_metadata_changed')
            from mnc_harness.dfine_training import TRAIN_CONTRACT_SHA256, SOURCE_COMMIT, digest
            for row in patch_plan['files']+numerics_plan_value['files']+fp32_plan_value['files']:
                if cuda.hash_file(row['local_path'])!=row['sha256']:raise ValueError('dfine_fit_local_correction_source_changed')
            staged_assets = cuda.read_json(PROJECT / 'runtime/dfine-development/fp32-v5/assets.v5.json')
            settings = cuda.read_json(PROJECT / 'runtime/dfine-development/lab-stage-v2/settings.json')
            manifest = cuda.read_json(PROJECT / 'runtime/dfine-development/lab-stage-v2/train-manifest.json')
            binding = {'source_commit': SOURCE_COMMIT, 'source_tree_fingerprint': staged_assets['source_tree_fingerprint'],
                'coco_initial_sha256': staged_assets['weights_sha256'], 'train_member_fingerprint': manifest['member_fingerprint'],
                'source_manifest_sha256': manifest['source_manifest_sha256'], 'contract_sha256': TRAIN_CONTRACT_SHA256,
                'settings_sha256': digest(settings), 'runtime_pins_fingerprint': digest(staged_assets['runtime_pins'])}
            report.update(attempt_signature=signature, expected_binding=binding, source_pins=pins,resource_retry_evidence=retry,
                local_source_snapshot=str(snapshot), transfer_plan_sha256=PLAN_SHA,
                correction_plan_sha256=CORRECTION_PLAN_SHA,correction_success_sha256=cuda.hash_file(CORRECTION_SUCCESS),
                original_failure=failure,prior_diagnostic=prior_diagnostic,prior_numeric_failure=prior_numeric,numerics_plan_sha256=NUMERICS_PLAN_SHA,
                fp32_plan_sha256=FP32_PLAN_SHA,fp32_success_sha256=cuda.hash_file(FP32_SUCCESS),precision_evidence=PRECISION_EVIDENCE,
                numerics_success_sha256=cuda.hash_file(NUMERICS_SUCCESS),
                cuda_success_sha256=cuda.hash_file(CUDA_SUCCESS), asset_success_sha256=cuda.hash_file(ASSET_SUCCESS))
            cuda.save_report(path, report)
        if args.audit_only and report.get('execution_attempted') is False:
            staging_constants = cuda.no_launch_constants(job, cuda.read_json(PROJECT / 'qa-output/lab-guard/runtime-permissions-finalization.json'))
        stage('connect');client = cuda.connect();report['connected'] = True;cuda.save_report(path, report)
        if not args.audit_only:
            stage('setup')
            if cuda.remote_json(client, cuda.SETUP) != {'own_uid': 1015, 'root': ROOT, 'python_sha256': PYTHON_SHA,
                'python_version': [3, 10, 12], 'isolated': True, 'no_site': True}:raise ValueError('dfine_fit_remote_platform_changed')
            cwd = ROOT + '/' + job;guard_path = cwd + '/lab_fp32_fit_guard.py'
            stage('stage_guard')
            sftp = client.open_sftp();sftp.mkdir(cwd, mode=0o700)
            with sftp.file(guard_path, 'wx') as out:out.write(guard.read_bytes())
            sftp.chmod(guard_path, 0o600)
            readonly = fixed_readonly_pins(plan, evidence, finalizer, assets)
            readonly += tuple((CORRECTION_ROOT+'/'+row['relative_path'],row['sha256']) for row in patch_plan['files'])
            readonly += ((CORRECTION_ROOT+'/.correction-receipt.json',correction['receipt_sha256']),)
            readonly += ((CORRECTION_ROOT+'/.correction-owner.json',correction['owner_sha256']),)
            readonly += tuple((NUMERICS_ROOT+'/'+row['relative_path'],row['sha256']) for row in numerics_plan_value['files'])
            readonly += ((NUMERICS_ROOT+'/.numerics-receipt.json',numerics['receipt_sha256']),
                (NUMERICS_ROOT+'/.numerics-owner.json',numerics['owner_sha256']))
            readonly += tuple((FP32_ROOT+'/'+row['relative_path'],row['sha256']) for row in fp32_plan_value['files'])
            readonly += ((FP32_ROOT+'/.fp32-receipt.json',fp32['receipt_sha256']),(FP32_ROOT+'/.fp32-owner.json',fp32['owner_sha256']))
            constants = {'guard_path': guard_path, 'guard_sha256': CURRENT_GUARD_SHA, 'runtime': RUNTIME, 'evidence': evidence,
                'finalizer': finalizer, 'lock_sha256': cuda.LOCK_SHA, 'input_sha256': cuda.INPUT_SHA,
                'installer_sha256': cuda.INSTALLER_SHA, 'python_sha256': PYTHON_SHA,
                'pins': [[guard_path, CURRENT_GUARD_SHA], [PYTHON, PYTHON_SHA], *evidence['preparation_pins']]}
            stage('metadata_preflight');preflight = cuda.remote_json(client, cuda.PREFLIGHT, constants)
            registration = cuda.registration_from_preflight(preflight, evidence, finalizer)
            if registration != arithmetic:raise ValueError('dfine_fit_fresh_runtime_differs_from_cuda_probe')
            selected = cuda.select_gpu(preflight, fit_policy())
            registration=current.LinuxRuntimeRegistration(**asdict(registration))
            spec = current.JobSpec(job_id=job, approved_root=ROOT, cwd=cwd, own_uid=1015, guardian_path=guard_path,
                guardian_sha256=CURRENT_GUARD_SHA, gpu_uuid=selected, policy=fit_policy(), command=current.ReviewedCommand(
                    python_executable=PYTHON, python_sha256=PYTHON_SHA,
                    entrypoint=FP32_ROOT + '/code/mnc_harness/adapters/dfine_worker.py', entrypoint_sha256=WORKER_SHA,
                    arguments=fit_arguments(cwd), readonly_file_pins=readonly, runtime_registration=registration,
                    fit_probe_scope=FIT_SCOPE, review_ref='repository:tools/run-lab-dfine-fit-v4.py:full-fp32-strict-numeric-TRAIN-only-probe',
                    reviewed_allocator_ref='reviewed-guard-before-model-entry-12000MiB-context1024-reserve16384'))
            report.update(spec=asdict(spec), preflight=preflight, state='preflight_verified_not_launched')
            stage('bind_spec')
            cuda.save_report(path, report);cuda.save_report(snapshot / 'spec.json', asdict(spec))
            with sftp.file(cwd + '/spec.json', 'wx') as out:out.write(json.dumps(asdict(spec), sort_keys=True))
            sftp.chmod(cwd + '/spec.json', 0o600)
            if any(cuda.hash_file(p) != pin for p, pin in pins.items()):raise ValueError('dfine_fit_local_source_changed')
            channel = client.get_transport().open_session(timeout=10)
            launch = ['env', 'XDG_RUNTIME_DIR=/run/user/1015', 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
                *current.systemd_launch_arguments(spec, cwd + '/spec.json')]
            report.update(execution_attempted=True, state='launch_requested');cuda.save_report(path, report)
            stage('launch')
            channel.exec_command(shlex.join(launch));report['state'] = 'running_owned_fit_probe';cuda.save_report(path, report)
            print(json.dumps({'state': report['state'], 'job_id': job}), flush=True)
            started = last_lease = time.monotonic();channel.sendall(b'lease\n');discarded = 0
            while not channel.exit_status_ready() and time.monotonic() - started < 335:
                if time.monotonic() - last_lease >= .5:channel.sendall(b'lease\n');last_lease = time.monotonic()
                if channel.recv_ready():discarded += len(channel.recv(65536))
                if channel.recv_stderr_ready():discarded += len(channel.recv_stderr(65536))
                if discarded > 2*1024**2:raise ValueError('dfine_fit_guardian_output_limit')
                time.sleep(.05)
            report['exit_code'] = channel.recv_exit_status() if channel.exit_status_ready() else None
            report['discarded_output_bytes'] = discarded
    except BaseException as error:
        report['error_type'] = type(error).__name__
        if isinstance(error, cuda.FixedHelperFailure):report['fixed_helper_failure'] = error.diagnostic
        if isinstance(error, ValueError) and re.fullmatch(r'dfine_fit_[a-z0-9_]+', str(error)):report['error_code'] = str(error)
    finally:
        if channel is not None:
            try:channel.shutdown_write()
            except Exception:pass
            try:channel.close()
            except Exception:report['lease_channel_close_unverified'] = True
        if sftp is not None:
            try:sftp.close()
            except Exception:report['sftp_close_unverified'] = True
        if report.get('connected') is True and report.get('execution_attempted') is False and staging_constants is not None:
            try:
                if client is None or client.get_transport() is None or not client.get_transport().is_active():
                    if client is not None:client.close()
                    client = cuda.connect()
                audit = cuda.remote_json(client, cuda.NO_LAUNCH_AUDIT, staging_constants, timeout=20)
                report['no_launch_audit'] = audit;report.update(cuda.evaluate_no_launch(audit, job, execution_attempted=False))
                if report.get('cleanup_verified') is True:report.update(model_loaded=False,gpu_used=False)
            except BaseException as error:
                report.update(cleanup_verified=None,audit_error_type=type(error).__name__)
                if isinstance(error, cuda.FixedHelperFailure):report['audit_fixed_helper_failure'] = error.diagnostic
        elif spec is not None:
            try:
                if client is None or client.get_transport() is None or not client.get_transport().is_active():
                    if client is not None:client.close()
                    client = cuda.connect()
                constants = post_constants(spec, plan)
                audit = None;inactive_deadline = time.monotonic()+25
                while time.monotonic()<inactive_deadline:
                    audit = cuda.remote_json(client, cuda.POST_AUDIT, constants, timeout=min(10, max(.1,inactive_deadline-time.monotonic())))
                    if audit.get('unit_inactive') is True:break
                    time.sleep(.5)
                if audit is None or audit.get('unit_inactive') is not True:raise TimeoutError('dfine_fit_post_unit_not_inactive')
                audit = cuda.remote_json(client, POST_AUDIT, constants, timeout=45, limit=2*1024**2)
                report['post_exit_audit'] = audit;report.update(cuda.evaluate_cleanup(audit, spec))
                actual = (audit.get('fit_receipt') or {}).get('value') or {}
                if actual.get('fit_passed') is True:report.update(model_loaded=True, gpu_used=True)
            except BaseException as error:
                report.update(cleanup_verified=None, audit_error_type=type(error).__name__)
                if isinstance(error, cuda.FixedHelperFailure):report['audit_fixed_helper_failure'] = error.diagnostic
        closed = True
        if client is not None:
            try:client.close()
            except Exception:closed = False
        report.update(ssh_connection_closed=closed, ended_at=time.time());cuda.save_report(path, report)
        for number, handler in old_signals.items():signal.signal(number, handler)
    audit = report.get('post_exit_audit') or {}
    passed = (report.get('cleanup_verified') is True and (audit.get('unit_inactive') is True or args.audit_only and (report.get('no_launch_audit') or {}).get('unit_inactive') is True)
        and (args.audit_only is not None or report.get('exit_code') == 0
            and (audit.get('receipt') or {}).get('state') == 'worker_succeeded'
            and fit_result_verified(audit, spec, report['expected_binding'])
            and numeric_result_verified(audit,report['expected_binding'])))
    report['state'] = 'cleanup_audited' if passed and args.audit_only else 'fit_probe_and_cleanup_verified' if passed else 'not_verified'
    if passed and not args.audit_only:report.update(fit_probe_verified=True,committed_optimizer_updates=1,committed_train_exposures=2)
    cuda.save_report(path, report)
    print(json.dumps({key: report.get(key) for key in ('state', 'job_id', 'cleanup_verified', 'model_loaded', 'gpu_used', 'error_code', 'audit_error_type')}))
    return 0 if passed else 2


if __name__ == '__main__':raise SystemExit(main())
