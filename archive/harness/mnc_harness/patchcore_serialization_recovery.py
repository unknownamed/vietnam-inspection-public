"""One reviewed PatchCore JSON-codec recovery; no ML, subprocess or network.

The original parent failed after successful worker exit/cleanup. Its immutable
failure is retained. Only the batch-request hash expression is adapted to the
actual frozen worker codec. All scoring arithmetic is extracted unchanged from
the pinned parent, before its artifact-publication statements.
"""
from __future__ import annotations

import ast
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import time
from types import ModuleType

from .dfine_training import canonical, digest, plain

PROJECT = Path(__file__).resolve().parents[1]
PARENT = PROJECT / 'tools/run-patchcore-local-development-v2.py'
PARENT_SHA = '149913a4e0e615fbcec1e3f179532d4ee65d65c42f66f2dda16a081018171a36'
JOB_ID = '00000000-0000-4000-8000-8f006fdccfc8'
ORIGINAL = PROJECT / 'qa-output/patchcore-local-development-whole320-v2' / (JOB_ID + '.json')
ORIGINAL_SHA = '721e1650f50ef205449906c37034cd9c31d62ea892f1729286f6dd1874a17f0b'
RESULT_SHA = '0a5e276bf532a51f59222e56828d7921fa3e8852045acf381d25b47cea4214e9'
CWD = PROJECT / 'runtime/patchcore-local-development-whole320-v2' / JOB_ID
OUTPUT = PROJECT / 'qa-output/patchcore-serialization-recovery-v1' / JOB_ID
CODEC = 'python_json_sort_keys_compact_ensure_ascii_true_utf8_v1'
_SHA = re.compile(r'[0-9a-f]{64}\Z')


class ReadBudget:
    """Streaming SHA IO cap and wall deadline; no model or full-pool allocation."""
    def __init__(self, *, deadline_seconds=900, bytes_per_second=64*1024**2):
        self.started=time.monotonic();self.deadline_seconds=deadline_seconds
        self.bytes_per_second=bytes_per_second;self.bytes=0

    def check(self):
        if time.monotonic()-self.started>self.deadline_seconds:
            raise ValueError('patchcore_recovery_readonly_cpu_deadline')

    def sha(self,path):
        self.check();path=plain(path);before=path.stat();value=hashlib.sha256()
        if not path.is_file() or before.st_nlink!=1:
            raise ValueError('patchcore_recovery_plain_single_link_file_required')
        key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
        with path.open('rb') as stream:
            import os
            if key(before)!=key(os.fstat(stream.fileno())):
                raise ValueError('patchcore_recovery_file_identity_changed')
            while block:=stream.read(1024**2):
                self.check();value.update(block);self.bytes+=len(block)
                delay=self.bytes/self.bytes_per_second-(time.monotonic()-self.started)
                if delay>0:time.sleep(min(delay,.05))
                # Sleep in bounded steps, including when a slow hash catches up.
                while self.bytes/self.bytes_per_second>time.monotonic()-self.started:
                    self.check();time.sleep(max(0.,min(.05,self.bytes/self.bytes_per_second-(time.monotonic()-self.started))))
            if key(before)!=key(os.fstat(stream.fileno())):
                raise ValueError('patchcore_recovery_file_identity_changed')
        if key(before)!=key(path.stat()):raise ValueError('patchcore_recovery_file_identity_changed')
        return value.hexdigest()


def configure_own_cpu():
    """Only this trusted read-only process: four allowed CPUs, below normal."""
    import ctypes
    from ctypes import wintypes
    import os
    if os.name!='nt':raise ValueError('patchcore_recovery_windows_own_cpu_controls_required')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetCurrentProcess.restype=wintypes.HANDLE
    kernel.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
    kernel.GetProcessAffinityMask.restype=wintypes.BOOL
    kernel.SetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.c_size_t];kernel.SetProcessAffinityMask.restype=wintypes.BOOL
    kernel.SetPriorityClass.argtypes=[wintypes.HANDLE,wintypes.DWORD];kernel.SetPriorityClass.restype=wintypes.BOOL
    kernel.GetPriorityClass.argtypes=[wintypes.HANDLE];kernel.GetPriorityClass.restype=wintypes.DWORD
    handle=kernel.GetCurrentProcess();current=ctypes.c_size_t();system=ctypes.c_size_t()
    if not kernel.GetProcessAffinityMask(handle,ctypes.byref(current),ctypes.byref(system)):
        raise ValueError('patchcore_recovery_own_affinity_unknown')
    bits=[1<<i for i in range(ctypes.sizeof(ctypes.c_size_t)*8) if current.value&(1<<i)]
    if len(bits)<4:raise ValueError('patchcore_recovery_four_owned_cpus_required')
    chosen=sum(bits[:4])
    if not kernel.SetProcessAffinityMask(handle,chosen) or not kernel.SetPriorityClass(handle,0x4000):
        raise ValueError('patchcore_recovery_own_cpu_controls_failed')
    if (not kernel.GetProcessAffinityMask(handle,ctypes.byref(current),ctypes.byref(system))
            or current.value!=chosen or kernel.GetPriorityClass(handle)!=0x4000):
        raise ValueError('patchcore_recovery_own_cpu_controls_readback_failed')
    return {'scope':'current_trusted_readonly_process_only','cpu_affinity_count':4,
            'cpu_affinity_mask':chosen,'priority_class':'BELOW_NORMAL','new_process_created':False,
            'os_memory_hard_limit_claimed':False}


def ascii_batch_digest(batch):
    """Exact frozen worker expression, with explicit default ensure_ascii=True."""
    return hashlib.sha256(json.dumps(batch, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def _ast(value):
    return ast.dump(value, include_attributes=False)


def reviewed_functions(parent_raw):
    """Derive two narrow functions only from the exact reviewed source bytes."""
    if type(parent_raw) is not bytes or hashlib.sha256(parent_raw).hexdigest() != PARENT_SHA:
        raise ValueError('patchcore_recovery_frozen_parent_changed')
    tree = ast.parse(parent_raw)
    definitions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    original = definitions['validate_result']; validator = deepcopy(original)
    targets = [n for n in ast.walk(validator) if isinstance(n, ast.Call)
               and isinstance(n.func, ast.Name) and n.func.id == 'digest'
               and len(n.args) == 1 and isinstance(n.args[0], ast.Name) and n.args[0].id == 'batch'
               and not n.keywords]
    if len(targets) != 1:
        raise ValueError('patchcore_recovery_single_batch_codec_site_required')
    targets[0].func.id = 'ascii_batch_digest'
    # Reverse just the one replacement and prove the entire validator identical.
    reverse = deepcopy(validator)
    changed = [n for n in ast.walk(reverse) if isinstance(n, ast.Call)
               and isinstance(n.func, ast.Name) and n.func.id == 'ascii_batch_digest']
    if len(changed) != 1:
        raise ValueError('patchcore_recovery_codec_projection_not_narrow')
    changed[0].func.id = 'digest'
    if _ast(reverse) != _ast(original):
        raise ValueError('patchcore_recovery_other_validation_change_forbidden')
    scoring = definitions['score_verified']; body = scoring.body
    # Keep original imports, smoke binding, and the complete bank-to-metrics math.
    start = next(i for i,n in enumerate(body) if isinstance(n, ast.Assign)
                 and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'bank')
    stop = next(i for i,n in enumerate(body) if isinstance(n, ast.Assign)
                and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'cleanup_path')
    if not start < stop:
        raise ValueError('patchcore_recovery_scoring_boundaries_changed')
    imports = [deepcopy(n) for n in body[:start] if isinstance(n, (ast.Import, ast.ImportFrom))]
    smoke_binding = [deepcopy(n) for n in body[:start] if isinstance(n, ast.Assign)
                     and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'm']
    if len(smoke_binding) != 1:
        raise ValueError('patchcore_recovery_scoring_binding_changed')
    arithmetic = deepcopy(body[start:stop])
    # This block includes pure score_complete_dev calls; no IO publication.
    calls = [n for node in arithmetic for n in ast.walk(node) if isinstance(n, ast.Call)]
    if any(isinstance(n.func, ast.Attribute) and n.func.attr in ('write', 'write_bytes', 'write_text', 'replace') for n in calls):
        raise ValueError('patchcore_recovery_scoring_must_be_readonly')
    names = ('native_metrics', 'common_metrics', 'model_bundle', 'inference_policy', 'policy')
    result = ast.Return(value=ast.Dict(keys=[ast.Constant(n) for n in names],
                                      values=[ast.Name(id=n, ctx=ast.Load()) for n in names]))
    scoring = ast.FunctionDef(name='score_readonly',
        args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=n) for n in ('result','request','cwd')],
                           kwonlyargs=[], kw_defaults=[], defaults=[]),
        body=imports + smoke_binding + arithmetic + [result], decorator_list=[])
    derived = ast.fix_missing_locations(ast.Module(body=[validator, scoring], type_ignores=[]))
    proof = {'original_parent_sha256':PARENT_SHA, 'codec':CODEC, 'changed_expression_count':1,
             'original_validator_ast_sha256':hashlib.sha256(_ast(original).encode()).hexdigest(),
             'recovered_validator_ast_sha256':hashlib.sha256(_ast(validator).encode()).hexdigest(),
             'unchanged_scoring_block_ast_sha256':hashlib.sha256(_ast(ast.Module(body=body[start:stop],type_ignores=[])).encode()).hexdigest(),
             'original_validator_claimed_success':False, 'original_score_verified_called':False}
    return derived, proof


def frozen_parent():
    before = plain(PARENT).read_bytes()
    derived, proof = reviewed_functions(before)
    parent = ModuleType('reviewed_patchcore_v2_serialization_recovery')
    parent.__file__ = str(PARENT)
    exec(compile(before, str(PARENT), 'exec'), parent.__dict__)
    namespace = dict(parent.__dict__); namespace['ascii_batch_digest'] = ascii_batch_digest
    exec(compile(derived, '<reviewed-patchcore-codec-recovery>', 'exec'), namespace)
    return parent, namespace['validate_result'], namespace['score_readonly'], proof


def validate_cleanup(report, *, expected_profile, cwd, gpu):
    """Authenticate the retained typed local execution, never infer from exit0."""
    if (type(report) is not dict or type(report.get('schema_version')) is not int or report['schema_version'] != 1
            or report.get('job_id') != JOB_ID or Path(report.get('cwd','')) != cwd
            or report.get('state') != 'failed_or_cleanup_unverified'
            or report.get('error_code') != 'patchcore_pipeline_batch_binding_changed'
            or report.get('parent_error_type') != 'ValueError' or report.get('overall_verified') is not False
            or report.get('parent_source_sha256') != PARENT_SHA or report.get('profile') != expected_profile
            or report.get('profile_sha256') != digest(expected_profile) or report.get('gpu_uuid') != gpu
            or report.get('execution_attempted') is not True or type(report.get('exit_code')) is not int or report['exit_code'] != 0
            or report.get('cleanup_verified') is not True or type(report.get('remaining_processes')) is not int or report['remaining_processes'] != 0
            or any(report.get(k) is not True for k in ('gpu_cleanup_verified','source_pins_unchanged','inputs_and_python_unchanged','job_assigned_before_resume'))
            or report.get('breakaway_allowed') is not False or report.get('process_group') != 'private_windows_job'
            or report.get('confidence','missing') is not None or report.get('factory_qualified') is not False
            or any(k in report for k in ('result','metrics','cleanup_error_type','final_member_observation_error_type','post_gpu_error_type',
                                        'failure_details','failure_details_unreadable','scoring_error_type','resource_stop_observation'))):
        raise ValueError('patchcore_recovery_actual_clean_execution_required')
    controls = report.get('controls',{})
    mask = controls.get('cpu_affinity_mask')
    if (type(mask) is not int or mask <= 0 or mask.bit_count() != 4 or controls.get('cpu_count') != 4
            or type(controls.get('cpu_count')) is not int or controls.get('priority_class') != 'BELOW_NORMAL'
            or type(controls.get('priority_class_value')) is not int or controls['priority_class_value'] != 16384):
        raise ValueError('patchcore_recovery_cpu_controls_changed')
    sid = report.get('owner_sid'); members = report.get('observed_owned_members')
    if type(sid) is not str or not re.fullmatch(r'S-1-[0-9-]{3,180}',sid) or type(members) is not list or not 1<=len(members)<=256:
        raise ValueError('patchcore_recovery_owned_member_history_required')
    keys = set()
    for row in members:
        if (type(row) is not dict or set(row) != {'pid','process_created_filetime','owner_sid'}
                or row['owner_sid'] != sid or any(type(row[k]) is not int or row[k] <= 0 for k in ('pid','process_created_filetime'))
                or (row['pid'],row['process_created_filetime']) in keys):
            raise ValueError('patchcore_recovery_owned_member_identity_changed')
        keys.add((row['pid'],row['process_created_filetime']))
    if (type(report.get('pid')) is not int or type(report.get('process_created_filetime')) is not int
            or (report['pid'],report['process_created_filetime']) not in keys):
        raise ValueError('patchcore_recovery_leader_history_missing')
    post = report.get('post_gpu',{})
    if (post.get('gpu_uuid') != gpu or any(post.get(k) is not True for k in
            ('all_observed_owned_pids_absent','device_memory_complete','process_inventory_complete'))
            or post.get('other_gpu_idle_claimed') is not False or post.get('per_process_memory_bytes','missing') is not None
            or post.get('gpu_absence_scope') != 'all_native_job_member_pids_observed_with_start_identity'):
        raise ValueError('patchcore_recovery_all_owned_gpu_absence_required')
    seconds = report.get('elapsed_wall_seconds')
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 0<seconds<=14500:
        raise ValueError('patchcore_recovery_original_cost_required')
    return {'cleanup_verified':True,'remaining_processes':0,'observed_member_count':len(keys),
            'all_observed_owned_gpu_pids_absent':True,'original_elapsed_wall_seconds':seconds,
            'original_overall_verified':False,'original_failed_report_modified':False,
            'new_process_started':False,'gpu_context_created':False,'model_called':False}


def verify_batch_codecs(result, request, cwd, support):
    if type(request.get('dev')) is not list or len(request['dev']) != 25 or type(result.get('batches')) is not list or len(result['batches']) != 25:
        raise ValueError('patchcore_recovery_all25_batches_required')
    facts = []
    for index,(pin,batch) in enumerate(zip(result['batches'],request['dev'])):
        path = cwd / 'dev' / f'batch-{index:02d}.json'
        if (type(pin) is not dict or set(pin) != {'path','sha256','request_sha256'} or Path(pin['path']) != path
                or type(pin['sha256']) is not str or not _SHA.fullmatch(pin['sha256'])
                or pin['request_sha256'] != ascii_batch_digest(batch)):
            raise ValueError('patchcore_recovery_exact_worker_ascii_batch_pin_required')
        ascii_wire = json.dumps(batch,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
        utf8_wire = canonical(batch).encode()
        if support.parse(ascii_wire) != batch or support.parse(utf8_wire) != batch:
            raise ValueError('patchcore_recovery_json_value_changed')
        raw = support.raw(path,32*1024**2,pin['sha256'])
        facts.append({'index':index,'path':str(path),'raw_result_sha256':hashlib.sha256(raw).hexdigest(),
                      'worker_request_sha256':pin['request_sha256'],'parent_semantic_request_sha256':digest(batch),
                      'json_values_equal':True,'serialization_bytes_different':ascii_wire != utf8_wire})
    if not all(row['serialization_bytes_different'] for row in facts):
        raise ValueError('patchcore_recovery_reviewed_unicode_mismatch_profile_changed')
    return facts


def validate_inputs(parent, support, report, request, manifest, cwd):
    """Exact source/profile, staged label-free requests, original role membership."""
    from .patchcore import load_cohort, membership, DATASET_SHA256, WEIGHT_SHA256
    from .patchcore_local_development_v2 import validate_request_set
    from .evaluation import FilePin
    validate_request_set(request)
    dataset_pin=FilePin(path=PROJECT/'configs/data/solidair-surface-v1.manifest.json',sha256=DATASET_SHA256)
    dataset,records=load_cohort(dataset_pin);members=membership(dataset,records)
    fields=lambda rows:[{k:r[k] for k in ('sample_id','image_sha256','decoded_pixel_sha256','width','height')} for r in rows]
    fit=request['fit']['samples'];dev=[r for b in request['dev'] for r in b['samples']]
    if fields(fit) != members['fit'] or fields(dev) != members['dev']:
        raise ValueError('patchcore_recovery_original499_and175_members_required')
    for row in fit+dev:
        expected = cwd/'images'/(row['sample_id']+'.image')
        if Path(row['image_path']) != expected or support.sha(expected) != row['image_sha256']:
            raise ValueError('patchcore_recovery_staged_original_image_changed')
    expected_pins={'code/'+r:sha for r,sha in report['profile']['source_pins'].items() if not r.endswith('process_runner.py')}
    expected_pins.update({'code/mnc_harness/__init__.py':hashlib.sha256(b'').hexdigest(),
                         'code/mnc_harness/adapters/__init__.py':hashlib.sha256(b'').hexdigest(),
                         parent.WORKER.name:parent.WORKER_SHA, support.PROBE.name:support.PROBE_SHA})
    expected_manifest={'source_pins':expected_pins,'request_sha256':digest(request),'python_sha256':support.PYTHON_SHA,
        'site':str(support.ENV/'Lib/site-packages'),
        'weights':str(PROJECT.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'),
        'gpu_uuid':support.GPU,'runtime_manifest':str(support.RUNTIME),'runtime_manifest_sha256':support.RUNTIME_SHA}
    if manifest != expected_manifest or digest(manifest) != report['manifest_sha256'] or digest(request) != report['request_sha256']:
        raise ValueError('patchcore_recovery_exact_manifest_request_required')
    for relative,expected in expected_pins.items():support.raw(cwd/relative,1024**2,expected)
    if support.sha(manifest['weights']) != WEIGHT_SHA256:
        raise ValueError('patchcore_recovery_backbone_changed')
    return {'fit_count':499,'dev_count':175,'normal_membership_sha256':members['normal_membership_sha256'],
            'dev_membership_sha256':members['dev_membership_sha256'],'staged_image_count':674,
            'staged_images_actual_byte_sha256_verified':True,'staged_sources_actual_sha256_verified':True,
            'source_labels_supplied_to_model':False}


def replay():
    """Read-only actual artifact authentication and pure scoring. No file writes."""
    import sys
    if any(k in sys.modules for k in ('torch','torchvision')):
        raise ValueError('patchcore_recovery_ml_runtime_must_not_be_loaded')
    own_source_raw=plain(Path(__file__)).read_bytes()
    own_cpu=configure_own_cpu()
    parent, validator, scorer, adaptation = frozen_parent();support=parent.smoke()
    budget=ReadBudget();support.sha=budget.sha
    original_reader=support.raw
    def bounded_reader(path,limit=2*1024**2,expected=None):
        budget.check();value=original_reader(path,limit,expected);budget.check();return value
    support.raw=bounded_reader
    parent.metadata()
    original_raw=support.raw(ORIGINAL,1024**2,ORIGINAL_SHA);report=support.parse(original_raw)
    cleanup=validate_cleanup(report,expected_profile=parent.profile(),cwd=CWD,gpu=support.GPU)
    request_raw=support.raw(CWD/'request.json',1024**2);request=support.parse(request_raw)
    manifest_raw=support.raw(CWD/'manifest.json',1024**2);manifest=support.parse(manifest_raw)
    inputs=validate_inputs(parent,support,report,request,manifest,CWD)
    result_raw=support.raw(CWD/'result.json',1024**2,RESULT_SHA);result=support.parse(result_raw)
    codec_facts=verify_batch_codecs(result,request,CWD,support)
    try:parent.validate_result(result,request,CWD)
    except ValueError as error:
        if str(error) != 'patchcore_pipeline_batch_binding_changed':raise
    else:raise ValueError('patchcore_recovery_original_failure_not_reproduced')
    validator(result,request,CWD)
    # The unchanged frozen scorer block verifies bank/threshold/spool SHA and
    # all25 raw results before pure full175+clean157 scoring. It writes nothing.
    scored=scorer(result,request,CWD)
    for view in (scored['native_metrics'],scored['common_metrics']):
        if view['full175'].get('complete') is not True or view['clean157'].get('complete') is not True:
            raise ValueError('patchcore_recovery_incomplete_metrics_blocked')
    # Verify all direct inputs again after scoring (no cache trust / mutation).
    for path,raw in ((ORIGINAL,original_raw),(CWD/'request.json',request_raw),(CWD/'manifest.json',manifest_raw),(CWD/'result.json',result_raw)):
        support.raw(path,1024**2,hashlib.sha256(raw).hexdigest())
    verify_batch_codecs(result,request,CWD,support)
    parent.metadata();validate_inputs(parent,support,report,request,manifest,CWD)
    validator(result,request,CWD)
    bank=support.parse(support.raw(Path(result['bank_manifest']['path']),1024**2,result['bank_manifest']['sha256']))
    threshold=support.parse(support.raw(Path(result['threshold_evidence']['path']),1024**2,result['threshold_evidence']['sha256']))
    if (support.sha(CWD/'bank/bank.f32')!=bank['bank_sha256']
            or support.sha(CWD/'bank/normal-score-grid.f32')!=threshold['normal_grid_spool_sha256']):
        raise ValueError('patchcore_recovery_bank_or_threshold_spool_changed_after_scoring')
    budget.check()
    support.raw(PARENT,1024**2,PARENT_SHA)
    support.raw(Path(__file__),1024**2,hashlib.sha256(own_source_raw).hexdigest())
    if any(k in sys.modules for k in ('torch','torchvision')):
        raise ValueError('patchcore_recovery_ml_runtime_must_not_be_loaded')
    proof={'schema_version':1,'kind':'explicit_patchcore_batch_codec_recovery_and_unchanged_rescore_v1',
        'recovery_source':{'path':str(Path(__file__)),'sha256':hashlib.sha256(own_source_raw).hexdigest()},
        'original_failed_report':{'path':str(ORIGINAL),'sha256':ORIGINAL_SHA},
        'original_failure_code':report['error_code'],'original_failure_and_cost_preserved':True,
        'original_overall_verified':False,'original_parent_source_sha256':PARENT_SHA,
        'original_profile_sha256':report['profile_sha256'],'scoring_sources':parent.SCORING_SOURCES,
        'request':{'path':str(CWD/'request.json'),'sha256':hashlib.sha256(request_raw).hexdigest(),'semantic_sha256':digest(request)},
        'manifest':{'path':str(CWD/'manifest.json'),'sha256':hashlib.sha256(manifest_raw).hexdigest(),'semantic_sha256':digest(manifest)},
        'raw_result':{'path':str(CWD/'result.json'),'sha256':hashlib.sha256(result_raw).hexdigest()},
        'serialization_adaptation':adaptation,'batch_codec_facts':codec_facts,'inputs':inputs,'cleanup':cleanup,
        'recovery_cpu_controls':own_cpu,
        'readonly_cpu_io_policy':{'hash_bytes_per_second':64*1024**2,'hash_buffer_bytes':1024**2,
            'maximum_batch_json_bytes':32*1024**2,'deadline_seconds':900,
            'full_feature_pool_read':False,'ml_packages_imported':False,'new_os_memory_isolation_claimed':False},
        'runtime_prepost':result['runtime_prepost'],'bank_manifest':result['bank_manifest'],
        'threshold_evidence':result['threshold_evidence'],'model_bundle':scored['model_bundle'],
        'inference_policy':scored['inference_policy'],'source_artifacts_modified':False,
        'new_model_execution':False,'confidence':None,'calibration_qualified':False,'factory_qualified':False}
    model=scored['model_bundle'];policy=scored['inference_policy'];native=scored['native_metrics'];common=scored['common_metrics']
    metrics={'schema_version':1,'candidate_id':'patchcore-wr50-whole320-v1-'+digest(model)[:12],
        'role':'exposed_development','source_labels_supplied_to_model':False,
        'binding':{'model_sha256':digest(model),'inference_policy_sha256':digest(policy)},
        'model_bundle':model,'inference_policy':policy,'scoring_proof_sha256':digest(proof),
        'native_policy':native['full175'],'common_clean_dev':{'native_policy':native['clean157'],'common_top5':common['clean157']},
        'native100':native,'common_top5':common,'raw_result_sha256':proof['raw_result']['sha256'],
        'bank_manifest_sha256':result['bank_manifest']['sha256'],'threshold_evidence_sha256':result['threshold_evidence']['sha256'],
        'threshold_source':scored['policy'].source,'execution_validation':'explicit_serialization_recovery_v1',
        'original_failed_report_sha256':ORIGINAL_SHA,'original_overall_verified':False,
        'confidence':None,'calibration_qualified':False,'factory_qualified':False,'dataset_role':'exposed_development','model_mixing':False}
    return metrics,proof


def summary(metrics,proof):
    return {'state':'exposed_development_revalidated_after_explicit_codec_recovery','job_id':JOB_ID,
        'original_failed_report_sha256':ORIGINAL_SHA,'original_failure_preserved':True,
        'batch_count':len(proof['batch_codec_facts']),'raw_result_unchanged':True,
        'cleanup_verified':proof['cleanup']['cleanup_verified'],'original_elapsed_wall_seconds':proof['cleanup']['original_elapsed_wall_seconds'],
        'candidate_id':metrics['candidate_id'],'binding':metrics['binding'],
        'full175_native_counts':metrics['native_policy']['counts'],
        'clean157_native_counts':metrics['common_clean_dev']['native_policy']['counts'],
        'full175_common_top5_counts':metrics['common_top5']['full175']['counts'],
        'clean157_common_top5_counts':metrics['common_clean_dev']['common_top5']['counts'],
        'confidence':None,'factory_qualified':False,'new_model_execution':False}


def publish_new(metrics,proof):
    """Only a new evidence directory; never touch original CWD/report/ledger."""
    plain(OUTPUT);OUTPUT.parent.mkdir(parents=True,exist_ok=True);OUTPUT.mkdir()
    paths={}
    for name,value in (('serialization-recovery-proof.json',proof),('development-metrics.json',metrics)):
        raw=canonical(value).encode();path=OUTPUT/name
        with path.open('xb') as stream:stream.write(raw)
        paths[name]={'path':str(path),'sha256':hashlib.sha256(raw).hexdigest()}
    if paths['serialization-recovery-proof.json']['sha256'] != metrics['scoring_proof_sha256']:
        raise ValueError('patchcore_recovery_published_proof_changed')
    return summary(metrics,proof)|{'evidence':paths}


def verify_published(metrics,proof):
    """A second read-only replay compares exact derived bytes, no republishing."""
    for name,value in (('serialization-recovery-proof.json',proof),('development-metrics.json',metrics)):
        expected=canonical(value).encode();actual=plain(OUTPUT/name).read_bytes()
        if actual != expected:raise ValueError('patchcore_recovery_published_replay_changed')
    return summary(metrics,proof)|{'published_replay_equal':True}
