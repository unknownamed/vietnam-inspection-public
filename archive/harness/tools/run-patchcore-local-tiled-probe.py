"""V3 feature smoke verifies native identities of ALL current private Job PIDs.

V1 source/failed attempt are immutable. Existing PID inventory is accepted as
unknown-type shared desktop use, never as idle GPU or known per-PID memory.
"""
from __future__ import annotations
import argparse
import csv
import ctypes
from ctypes import wintypes
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
import math
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness.dfine_training import canonical,digest,plain

GPU='GPU-00000000-0000-4000-8000-755f55d0b2f8'
ENV=PROJECT/'runtime/environments/patchcore-cuda-cp312-v1'
PYTHON=ENV/'Scripts/python.exe'
PYTHON_SHA='82264b3fe4248d1ff3564a0296cbb4a266ef968799bd85902ab5eaaf3e17eb62'
LOCK=PROJECT/'requirements/patchcore-local-cuda.lock.txt'
LOCK_SHA='4087ecd72dc4c270353cd551e30a7789d38cd1c3f6838f0616110feb6c8975cd'
RUNTIME=ENV/'installed-runtime-manifest.json'
RUNTIME_SHA='895faa7e3e340b936847362658f9bd1ab46c80631108d884a3ff385397279f2a'
PROBE=PROJECT/'tools/patchcore-local-tiled-probe.py'
PROBE_SHA='d6e6a2288865c262caf78b53ad791ceaef530e3879ec95adb9620a77f67a86c7'
ROOT=PROJECT/'runtime/patchcore-tiled-probe-v1'
LOCK_ROOT=PROJECT/'runtime/patchcore-feature-smoke'
QA=PROJECT/'qa-output/patchcore-tiled-probe-v1'
SHARING_POLICY='local_wddm_stable_baseline_pid_inventory_share_v1'
V1_PARENT=PROJECT/'tools/run-patchcore-local-feature-smoke.py'
V1_PARENT_SHA='895891a5533487e88766eb2d701ae0ab7755e795f61a4ba9012cccb411609b58'
V1_REPORT=PROJECT/'qa-output/patchcore-feature-smoke/00000000-0000-4000-8000-4969747d45c6.json'
V1_REPORT_SHA='d5b88d4dfc0c7160694528a3dff0eaf21678f40012b663046af7c2fc6884a8d9'
V2_PARENT=PROJECT/'tools/run-patchcore-local-feature-smoke-v2.py'
V2_PARENT_SHA='a0e2afb4c5db81b49965ba150d33341792d334f4b9c34f0da3541a4e3c6b6154'
V2_REPORT=PROJECT/'qa-output/patchcore-feature-smoke-v2/00000000-0000-4000-8000-9ad4a3385740.json'
V2_REPORT_SHA='3a808d497bb32e438ee934cfffdc0fcbfa48fab26c81f3565451fbf0c0f3f74b'
SOURCES={
 'mnc_harness/patchcore.py':'c55d4086f936103e869cfdc2559a62664b1f6e4f94839c4c8f006c754789bc2e',
 'mnc_harness/adapters/patchcore_worker.py':'31ee5bfc494f6885cbb3e787377fd5d48bddead9313ec40fde95a35d047e88fa',
 'mnc_harness/dfine_training.py':'410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2',
 'mnc_harness/process_runner.py':'320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'}
SOURCES['mnc_harness/local_gpu_job.py']='7bcd7c991368d0e36b2b7621164f46fe9b9ffafb8c6f13ca9943d28336058fde'


SOURCES['mnc_harness/patchcore_local_development_v2.py']='4dcc30cf5db55689308e017d7b94cd49570e89d70a1f65ae067e51c2b3879ba7'
SOURCES['mnc_harness/patchcore_tiled.py']='3e476f877bb26fc67e47e4929d0f0a102f5630de5eabcff6b7f3c628ac2914c3'
SOURCES['mnc_harness/adapters/patchcore_tiled_worker.py']='0962ede6618fdc25f4429cd76f1e8509c80a740a4a6a5ab555ec2c30d61f166f'
TIMING_BANK=PROJECT/'runtime/patchcore-local-development-whole320-v2/00000000-0000-4000-8000-8f006fdccfc8/bank/bank.f32'
TIMING_BANK_SHA='3d7a455cb5e7bb3ad34636672fc02e133ee16baf7096e3105db850bc8bc062bd'
TIMING_METADATA=TIMING_BANK.parent/'bank-manifest.json'
TIMING_METADATA_SHA='769e671c825576cd31a412151a021bad630ba0a0a199734927083796fdc45a8c'
WHOLE_PROOF=PROJECT/'qa-output/patchcore-serialization-recovery-v1/00000000-0000-4000-8000-8f006fdccfc8/serialization-recovery-proof.json'
WHOLE_PROOF_SHA='f2e422fecee3e006ce6efdc474dd8d52c42c91d0fcf04853dce2999849784a47'


def raw(path,limit=2*1024**2,expected=None):
    path=plain(path);before=path.stat()
    if not path.is_file() or before.st_nlink!=1 or before.st_size>limit:raise ValueError('local_smoke_owned_file_invalid')
    with path.open('rb') as stream:data=stream.read(limit+1)
    after=path.stat()
    if ((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
            or len(data)>limit or expected is not None and hashlib.sha256(data).hexdigest()!=expected):
        raise ValueError('local_smoke_pinned_bytes_changed')
    return data


def sha(path):
    path=plain(path);before=path.stat();value=hashlib.sha256()
    if not path.is_file() or before.st_nlink!=1:raise ValueError('local_smoke_owned_file_invalid')
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024**2),b''):value.update(block)
    after=path.stat()
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError('local_smoke_file_changed_during_hash')
    return value.hexdigest()


def write(path,value):
    temporary=path.with_suffix('.tmp');temporary.write_text(canonical(value),encoding='utf-8');temporary.replace(path)


def parse(data):
    def pairs(rows):
        value={}
        for key,item in rows:
            if key in value:raise ValueError('local_smoke_duplicate_json_key')
            value[key]=item
        return value
    return json.loads(data,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('local_smoke_nonfinite_json')))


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

def metadata():
    if type(PROBE_SHA) is not str or type(RUNTIME_SHA) is not str or any(type(v) is not str for v in SOURCES.values()):raise ValueError('local_smoke_profile_unregistered')
    raw(PROBE,expected=PROBE_SHA);raw(LOCK,expected=LOCK_SHA);runtime=parse(raw(RUNTIME,32*1024**2,RUNTIME_SHA))
    versions={line.split('==')[0]:line.split('==')[1].split()[0] for line in raw(LOCK,expected=LOCK_SHA).decode().splitlines() if line and not line.startswith('#')}
    if (runtime.get('schema_version')!=1 or Path(runtime.get('environment','')).resolve()!=ENV.resolve()
            or runtime.get('packages')!=versions or not isinstance(runtime.get('files'),list)
            or runtime.get('files_fingerprint_sha256')!=digest(runtime['files'])):
        raise ValueError('local_smoke_exact_runtime_metadata_required')
    if sha(PYTHON)!=PYTHON_SHA:raise ValueError('local_smoke_python_changed')
    for relative,expected in SOURCES.items():raw(PROJECT/relative,expected=expected)
    raw(V1_PARENT,expected=V1_PARENT_SHA)
    prior=parse(raw(V1_REPORT,expected=V1_REPORT_SHA))
    if (prior.get('job_id')!='00000000-0000-4000-8000-4969747d45c6' or prior.get('execution_attempted') is not False
            or prior.get('overall_verified') is not False or prior.get('cleanup_verified') is not True
            or prior.get('remaining_processes')!=0 or prior.get('gpu_cleanup_verified') is not True
            or prior.get('error_code')!='local_smoke_gpu_not_admissible'):
        raise ValueError('local_smoke_original_prelaunch_failure_changed')
    raw(V2_PARENT,expected=V2_PARENT_SHA);second=parse(raw(V2_REPORT,expected=V2_REPORT_SHA))
    if (second.get('job_id')!='00000000-0000-4000-8000-9ad4a3385740' or second.get('execution_attempted') is not True
            or second.get('overall_verified') is not False or second.get('cleanup_verified') is not True
            or second.get('remaining_processes')!=0 or second.get('error_code')!='local_smoke_ours_yielded_for_new_gpu_client'):
        raise ValueError('local_smoke_original_v2_failure_changed')
    raw(WHOLE_PROOF,expected=WHOLE_PROOF_SHA);raw(TIMING_METADATA,expected=TIMING_METADATA_SHA)
    if TIMING_BANK.stat().st_size!=7984*1024*4 or sha(TIMING_BANK)!=TIMING_BANK_SHA:
        raise ValueError('local_smoke_timing_support_bank_changed')
    return runtime


def select_rows():
    from mnc_harness.evaluation import FilePin
    from mnc_harness.patchcore import DATASET_SHA256,load_cohort,opaque
    manifest,records=load_cohort(FilePin(path=PROJECT/'configs/data/solidair-surface-v1.manifest.json',sha256=DATASET_SHA256))
    # Fixed before outcomes: smallest opaque ID of each TRAIN class. Labels do
    # not enter request, and no DEV/TEST image is selected for this smoke.
    rows=[]
    for positive in (False,True):
        selected=min((row for row in records if row.effective_role=='TRAIN' and row.is_defect is positive),key=lambda row:opaque(manifest,row))
        rows.append((selected,opaque(manifest,selected),manifest.image_root/selected.image_path))
    return rows


def parse_gpu(gpu_text,process_text):
    gpu_rows=list(csv.reader(gpu_text.splitlines()));matches=[]
    for row in gpu_rows:
        if len(row)!=3:raise ValueError('local_smoke_gpu_telemetry_incomplete')
        if row[0].strip()==GPU:
            try:total,free=int(row[1]),int(row[2])
            except ValueError:raise ValueError('local_smoke_gpu_memory_unknown') from None
            if not 0<=free<=total:raise ValueError('local_smoke_gpu_memory_unknown')
            matches.append((total,free))
    if len(matches)!=1:raise ValueError('local_smoke_fixed_gpu_missing')
    pids=[]
    for row in csv.reader(process_text.splitlines()):
        if len(row)!=2:raise ValueError('local_smoke_gpu_process_telemetry_incomplete')
        if row[1].strip()==GPU:
            try:pid=int(row[0])
            except ValueError:raise ValueError('local_smoke_gpu_process_identity_unknown') from None
            if pid<=0:raise ValueError('local_smoke_gpu_process_identity_unknown')
            pids.append(pid)
    return {'gpu_uuid':GPU,'total_mib':matches[0][0],'free_mib':matches[0][1],
            'process_ids':sorted(set(pids)),'process_inventory_complete':True,'device_memory_complete':True,
            'per_process_memory_complete':False,'per_process_memory_bytes':None,
            'process_type_known':False,'observed_monotonic':time.monotonic()}


def checked_snapshot(value):
    if (type(value) is not dict or value.get('gpu_uuid')!=GPU or value.get('process_inventory_complete') is not True
            or value.get('device_memory_complete') is not True or value.get('per_process_memory_complete') is not False
            or value.get('per_process_memory_bytes','missing') is not None or value.get('process_type_known') is not False
            or any(type(value.get(k)) is not int for k in ('total_mib','free_mib'))
            or not 0<=value['free_mib']<=value['total_mib'] or type(value.get('process_ids')) is not list
            or any(type(pid) is not int or pid<=0 for pid in value['process_ids'])
            or value['process_ids']!=sorted(set(value['process_ids']))
            or type(value.get('observed_monotonic')) not in (float,int)
            or not math.isfinite(value['observed_monotonic']) or not 0<=time.monotonic()-value['observed_monotonic']<=5):
        raise ValueError('local_smoke_gpu_inventory_or_device_memory_unknown')
    return value


def admit_baseline(first,second):
    first=checked_snapshot(first);second=checked_snapshot(second)
    if (first['free_mib']<6144 or second['free_mib']<6144 or first['process_ids']!=second['process_ids']
            or first['total_mib']!=second['total_mib']):
        raise ValueError('local_smoke_wddm_baseline_changed_before_resume')
    return {'policy':SHARING_POLICY,'gpu_uuid':GPU,'process_ids':first['process_ids'],
        'inventory_sha256':digest(first['process_ids']),'process_count':len(first['process_ids']),
        'initial_free_mib':first['free_mib'],'admitted_free_mib':second['free_mib'],'total_mib':second['total_mib'],
        'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
        'per_process_memory_bytes':None,'process_type_known':False,'other_gpu_idle_claimed':False,
        'baseline_identity_scope':'PID_inventory_only_not_process_start_identity'}


def monitor_resources(current,baseline,own_members):
    from mnc_harness.local_gpu_job import OwnedJobMember
    current=checked_snapshot(current)
    if type(own_members) is not tuple or any(type(member) is not OwnedJobMember for member in own_members):
        raise ValueError('local_smoke_verified_native_job_members_required')
    own={member.pid for member in own_members}
    if current['free_mib']<4096:raise ValueError('local_smoke_ours_yielded_for_resource_pressure')
    new=set(current['process_ids'])-set(baseline['process_ids'])-own
    if new:
        error=ValueError('local_smoke_ours_yielded_for_new_gpu_client')
        error.resource_observation={'new_gpu_pids':sorted(new),'current_verified_owned_pids':sorted(own),
                                    'baseline_inventory_sha256':baseline['inventory_sha256']}
        raise error
    return True


def snapshot():
    exe=Path(os.environ['SYSTEMROOT'])/'System32/nvidia-smi.exe'
    if not exe.is_file():raise ValueError('local_smoke_nvidia_smi_missing')
    outputs=[]
    for query in ('--query-gpu=uuid,memory.total,memory.free','--query-compute-apps=pid,gpu_uuid'):
        result=subprocess.run([str(exe),query,'--format=csv,noheader,nounits'],capture_output=True,timeout=2,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode or len(result.stdout)>65536:raise ValueError('local_smoke_gpu_telemetry_unavailable')
        outputs.append(result.stdout.decode('utf-8','strict'))
    return parse_gpu(*outputs)


def own_controls(child):
    """Only the already suspended, SID-verified private Job process handle."""
    k=child.api.kernel;handle=child.process;checked=child.api.checked
    pointer=ctypes.c_size_t
    k.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(pointer),ctypes.POINTER(pointer)]
    k.GetProcessAffinityMask.restype=wintypes.BOOL
    k.SetProcessAffinityMask.argtypes=[wintypes.HANDLE,pointer];k.SetProcessAffinityMask.restype=wintypes.BOOL
    k.SetPriorityClass.argtypes=[wintypes.HANDLE,wintypes.DWORD];k.SetPriorityClass.restype=wintypes.BOOL
    k.GetPriorityClass.argtypes=[wintypes.HANDLE];k.GetPriorityClass.restype=wintypes.DWORD
    current,system=pointer(),pointer();checked(k.GetProcessAffinityMask(handle,ctypes.byref(current),ctypes.byref(system)))
    bits=[index for index in range(64) if current.value&(1<<index)]
    if len(bits)<4:raise ValueError('local_smoke_four_owned_cpu_affinity_unavailable')
    mask=sum(1<<index for index in bits[:4]);checked(k.SetProcessAffinityMask(handle,mask));checked(k.SetPriorityClass(handle,0x4000))
    read,system=pointer(),pointer();checked(k.GetProcessAffinityMask(handle,ctypes.byref(read),ctypes.byref(system)))
    priority=k.GetPriorityClass(handle)
    if read.value!=mask or priority!=0x4000:raise ValueError('local_smoke_owned_controls_unverified')
    return {'cpu_affinity_mask':mask,'cpu_count':4,'priority_class':'BELOW_NORMAL','priority_class_value':priority}


def environment(cwd):
    env={key:value for key,value in os.environ.items() if key.upper() in {'SYSTEMROOT','WINDIR','PATH','PATHEXT','COMSPEC'}}
    for name in ('temp','cache'):(cwd/name).mkdir()
    env.update({'TEMP':str(cwd/'temp'),'TMP':str(cwd/'temp'),'HF_HOME':str(cwd/'cache'),'TORCH_HOME':str(cwd/'cache'),
        'XDG_CACHE_HOME':str(cwd/'cache'),'MPLCONFIGDIR':str(cwd/'cache'),'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1',
        'CUDA_CACHE_PATH':str(cwd/'cache'/'cuda'),'TORCH_EXTENSIONS_DIR':str(cwd/'cache'/'extensions'),
        'TORCHINDUCTOR_CACHE_DIR':str(cwd/'cache'/'inductor'),'TRITON_CACHE_DIR':str(cwd/'cache'/'triton'),
        'PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1','CUDA_VISIBLE_DEVICES':GPU,'CUBLAS_WORKSPACE_CONFIG':':4096:8',
        'OMP_NUM_THREADS':'4','MKL_NUM_THREADS':'4','OPENBLAS_NUM_THREADS':'4','NUMEXPR_NUM_THREADS':'4'})
    return env


def validate_result(value,request):
    from mnc_harness.patchcore_tiled import TiledRecipe,memory_plan
    fields={'schema_version','state','request_sha256','gpu_uuid','profiles','precision','distance_precision_profile',
        'allocator_fraction','peak_allocated_bytes','peak_reserved_bytes','elapsed_compute_seconds',
        'timing_support_bank_sha256','timing_support_scope','candidate_bank_fitted','threshold_applied',
        'raw_scores_emitted','model_loaded','gpu_used','detection_evaluated','performance_qualified','memory_plan','confidence','runtime_prepost'}
    if (type(value) is not dict or set(value)!=fields or type(value.get('schema_version')) is not int or value['schema_version']!=1
            or value.get('state')!='tiled_feature_matrix_fusion_timing_verified' or value.get('request_sha256')!=digest(request)
            or value.get('gpu_uuid')!=GPU or value.get('precision')!='FP32_no_autocast_no_TF32' or value.get('allocator_fraction')!=.30
            or value.get('distance_precision_profile')!='FP32_norm_gemm_squared_l2_clamp_zero_no_autocast_no_TF32_v1'
            or value.get('timing_support_bank_sha256')!=TIMING_BANK_SHA
            or value.get('timing_support_scope')!='qualified_whole320_bank_for_kernel_timing_only_not_highres_candidate_bank'
            or value.get('memory_plan')!=memory_plan() or value.get('confidence','missing') is not None
            or any(value.get(k) is not False for k in ('candidate_bank_fitted','threshold_applied','raw_scores_emitted','detection_evaluated','performance_qualified'))
            or any(value.get(k) is not True for k in ('model_loaded','gpu_used'))):
        raise ValueError('local_smoke_tiled_probe_scope_changed')
    if type(value.get('profiles')) is not list or [p.get('tile_size') for p in value['profiles']]!=[1024,512]:
        raise ValueError('local_smoke_both_reviewed_tile_profiles_required')
    for profile in value['profiles']:
        recipe=TiledRecipe(tile_size=profile['tile_size']);k=recipe.tiles_per_photo
        if (set(profile)!={'tile_size','recipe_sha256','tile_count','samples','first_sample_first_tile_repeat_identical','distance_diagnostics','global_peak_allocated_bytes','global_peak_reserved_bytes'}
                or profile['recipe_sha256']!=recipe.fingerprint or type(profile['tile_count']) is not int or profile['tile_count']!=k
                or profile['first_sample_first_tile_repeat_identical'] is not True
                or type(profile['samples']) is not list or len(profile['samples'])!=2):
            raise ValueError('local_smoke_tiled_profile_binding_changed')
        for row,expected in zip(profile['samples'],request['samples']):
            if (set(row)!={'sample_id','image_sha256','feature_shape','dtype','all_tile_features_finite','first_tile_feature_sha256',
                    'tile_count','feature_timing','matrix_timing','whole_image_pipeline_seconds','fusion_and_cpu_overhead_seconds',
                    'original_grid_shape','original_grid_finite','original_grid_sha256'}
                    or row['sample_id']!=expected['sample_id'] or row['image_sha256']!=expected['image_sha256']
                    or row['feature_shape']!=[1600,1024] or row['dtype']!='float32' or row['tile_count']!=k
                    or row['original_grid_shape']!=[256,306] or row['all_tile_features_finite'] is not True or row['original_grid_finite'] is not True
                    or any(type(row[key]) is not str or not re.fullmatch('[0-9a-f]{64}',row[key]) for key in ('first_tile_feature_sha256','original_grid_sha256'))):
                raise ValueError('local_smoke_all_native_feature_fusion_required')
            for key in ('feature_timing','matrix_timing'):
                timing=row[key]
                if (type(timing) is not dict or set(timing)!={'count','total_seconds','minimum_seconds','median_seconds','p90_seconds','maximum_seconds'}
                        or type(timing['count']) is not int or timing['count']!=k
                        or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=180 for name,v in timing.items() if name!='count')
                        or not timing['minimum_seconds']<=timing['median_seconds']<=timing['p90_seconds']<=timing['maximum_seconds']
                        or not timing['maximum_seconds']<=timing['total_seconds']):
                    raise ValueError('local_smoke_actual_tile_timing_required')
            for key in ('whole_image_pipeline_seconds','fusion_and_cpu_overhead_seconds'):
                if type(row[key]) not in (int,float) or not math.isfinite(row[key]) or not 0<=row[key]<=180:
                    raise ValueError('local_smoke_fusion_timing_invalid')
        diagnostic=profile['distance_diagnostics']
        if (type(diagnostic) is not dict or set(diagnostic)!={'negative_before_clamp_count','minimum_before_clamp','matrix_calls','maximum_matrix_elements'}
                or any(type(diagnostic.get(key)) is not int or diagnostic[key]<0 for key in ('negative_before_clamp_count','matrix_calls','maximum_matrix_elements'))
                or diagnostic['matrix_calls']<=0 or not 0<diagnostic['maximum_matrix_elements']<=256*1024
                or type(diagnostic['minimum_before_clamp']) not in (int,float) or not math.isfinite(diagnostic['minimum_before_clamp']) or diagnostic['minimum_before_clamp']>0):
            raise ValueError('local_smoke_matrix_clamp_evidence_invalid')
        for key in ('global_peak_allocated_bytes','global_peak_reserved_bytes'):
            if type(profile[key]) is not int or not 0<profile[key]<=4*1024**3:raise ValueError('local_smoke_tiled_peak_invalid')
        if profile['global_peak_allocated_bytes']>profile['global_peak_reserved_bytes']:
            raise ValueError('local_smoke_tiled_peak_inconsistent')
    for key in ('peak_allocated_bytes','peak_reserved_bytes'):
        if type(value.get(key)) is not int or not 0<value[key]<=4*1024**3:raise ValueError('local_smoke_peak_unverified')
    if (value['peak_allocated_bytes']>value['peak_reserved_bytes'] or value['profiles'][0]['global_peak_allocated_bytes']>value['profiles'][1]['global_peak_allocated_bytes']
            or value['profiles'][1]['global_peak_allocated_bytes']>value['peak_allocated_bytes']
            or value['profiles'][0]['global_peak_reserved_bytes']>value['profiles'][1]['global_peak_reserved_bytes']
            or value['profiles'][1]['global_peak_reserved_bytes']>value['peak_reserved_bytes']):
        raise ValueError('local_smoke_global_peak_reset_forbidden')
    expected={'manifest_sha256':RUNTIME_SHA,'file_count':17158,'bytes':4743630554,'actual_all_file_sha256_verified':True}
    if value['runtime_prepost']!={'before':expected,'after':expected}:raise ValueError('local_smoke_runtime_actual_prepost_required')
    if type(value['elapsed_compute_seconds']) not in (int,float) or not math.isfinite(value['elapsed_compute_seconds']) or not 0<=value['elapsed_compute_seconds']<=180:
        raise ValueError('local_smoke_elapsed_unverified')


@contextmanager
def execution_lock():
    import msvcrt
    LOCK_ROOT.mkdir(parents=True,exist_ok=True)
    with (LOCK_ROOT/'.execute.lock').open('a+b') as stream:
        try:
            stream.seek(0)
            if not stream.read(1):stream.write(b'0');stream.flush()
            stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise ValueError('local_smoke_existing_parent_active') from None
        try:yield
        finally:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)


def execute():
    metadata()
    if os.name!='nt':raise ValueError('local_smoke_windows_required')
    with execution_lock():
        ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        signature=digest({'probe_sha256':PROBE_SHA,'sources':SOURCES,'timing_bank_sha256':TIMING_BANK_SHA,'runtime':RUNTIME_SHA})
        path=ROOT/'attempt-index.json';index=parse(raw(path)) if path.exists() else {'schema_version':1,'attempts':[]}
        if any(row['profile_sha256']==signature for row in index['attempts']):raise ValueError('local_smoke_unchanged_probe_already_recorded')
        job_id=str(uuid4());index['attempts'].append({'job_id':job_id,'profile_sha256':signature,'state':'reserved'})
        write(path,index);result=_execute_owned(job_id)
        index['attempts'][-1].update(state=result['state'],report_sha256=result['sha256'],overall_verified=result['overall_verified'])
        write(path,index);return result


def _execute_owned(job_id):
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness.local_gpu_job import observe_job_members,remember_members,absence_for_all_observed
    from mnc_harness.patchcore import WEIGHT_SHA256,WEIGHT_BYTES
    cwd=ROOT/job_id;cwd.mkdir(parents=True);QA.mkdir(parents=True,exist_ok=True)
    receipt_path=QA/(job_id+'.json');receipt={'schema_version':1,'job_id':job_id,'state':'preparing','cwd':str(cwd),
        'gpu_uuid':GPU,'execution_attempted':False,'cleanup_verified':None,'gpu_cleanup_verified':None,
        'runtime_manifest_sha256':RUNTIME_SHA,'source_pins':SOURCES,'python_sha256':PYTHON_SHA,
        'memory_limit_mb':4096,'timeout_seconds':180,'max_cpu_threads':4,'allocator_fraction':.30,
        'detection_evaluated':False,'performance_qualified':False,'confidence':None,
        'sharing_policy':SHARING_POLICY,'other_gpu_idle_claimed':False,'per_process_gpu_memory_bytes':None,
        'parent_source_sha256':sha(Path(__file__)),
        'prior_failed_attempt':{'path':str(V1_REPORT),'sha256':V1_REPORT_SHA,'elapsed_wall_seconds':.7649999999994179},
        'prior_v2_attempt':{'path':str(V2_REPORT),'sha256':V2_REPORT_SHA,'elapsed_wall_seconds':27.671999999991385,
                            'cleanup_scope':'retained_V2_leader_only_not_upgraded'},
        'probe_scope':'both12_and63_native_tiles_feature_full8k_gemm_original_fusion_timing_only',
        'candidate_bank_fitted':False,'timing_support_bank_sha256':TIMING_BANK_SHA}
    child=None;resumed=False;result=None;failure=None;interruption=None;started=time.monotonic();own_history={}
    def observe_and_retain():
        members=observe_job_members(child);before=len(own_history);remember_members(own_history,members)
        if len(own_history)!=before:
            receipt['observed_owned_members']=[member.value() for _,member in sorted(own_history.items())];write(receipt_path,receipt)
        return members
    try:
        receipt['host_admission']=check_host(host_resources(cwd),admission=True)
        rows=[]
        for row,identity,source in select_rows():
            target=cwd/(identity+'.image');shutil.copyfile(plain(source),target)
            if sha(target)!=row.image_sha256:raise ValueError('local_smoke_image_changed')
            rows.append({'sample_id':identity,'image_path':str(target),'image_sha256':row.image_sha256,
                         'decoded_pixel_sha256':row.decoded_pixel_sha256,'width':row.width,'height':row.height})
        request={'schema_version':1,'role':'OPAQUE_IMAGES_ONLY','samples':rows};write(cwd/'request.json',request)
        code=cwd/'code';copied={}
        for relative,expected in SOURCES.items():
            if relative.endswith('process_runner.py'):continue
            target=code/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw(PROJECT/relative,expected=expected))
            copied['code/'+relative]=expected
        for relative in ('mnc_harness/__init__.py','mnc_harness/adapters/__init__.py'):
            target=code/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b'')
            copied['code/'+relative]=hashlib.sha256(b'').hexdigest()
        (cwd/PROBE.name).write_bytes(raw(PROBE,expected=PROBE_SHA));copied[PROBE.name]=PROBE_SHA
        weights=PROJECT.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'
        if weights.stat().st_size!=WEIGHT_BYTES or sha(weights)!=WEIGHT_SHA256:raise ValueError('local_smoke_backbone_changed')
        manifest={'source_pins':copied,'request_sha256':digest(request),'python_sha256':PYTHON_SHA,'site':str(ENV/'Lib/site-packages'),
            'weights':str(weights),'gpu_uuid':GPU,'runtime_manifest':str(RUNTIME),'runtime_manifest_sha256':RUNTIME_SHA,
            'timing_bank_path':str(TIMING_BANK),'timing_bank_sha256':TIMING_BANK_SHA,
            'timing_bank_manifest':str(TIMING_METADATA),'timing_bank_manifest_sha256':TIMING_METADATA_SHA}
        write(cwd/'manifest.json',manifest);receipt['request_sha256']=digest(request);receipt['manifest_sha256']=digest(manifest)
        baseline=checked_snapshot(snapshot())
        if baseline['free_mib']<6144:raise ValueError('local_smoke_gpu_not_admissible')
        child=_WindowsJob();args=[str(PYTHON),'-I','-S','-B',str(cwd/PROBE.name),'--request',str(cwd/'request.json'),
            '--manifest',str(cwd/'manifest.json'),'--output',str(cwd/'result.json')]
        child.start(args,environment(cwd),cwd,4096);receipt.update(child.evidence);receipt['controls']=own_controls(child)
        initial_members=observe_and_retain()
        if child.evidence['pid'] not in {member.pid for member in initial_members}:
            raise ValueError('local_smoke_suspended_leader_membership_missing')
        receipt['baseline']=admit_baseline(baseline,snapshot())
        receipt.update(state='running',execution_attempted=True);write(receipt_path,receipt)
        child.resume();resumed=True;deadline=time.monotonic()+180
        while True:
            code=child.poll()
            if code is not None:receipt['exit_code']=code;break
            if time.monotonic()>=deadline:raise ValueError('local_smoke_timeout')
            observe_and_retain()
            gpu=snapshot();current_members=observe_and_retain()
            ended=child.poll()
            if ended is not None:receipt['exit_code']=ended;break
            monitor_resources(gpu,receipt['baseline'],current_members)
            check_host(host_resources(cwd))
            if any(p.exists() and p.stat().st_size>65536 for p in (cwd/'result.json',cwd/'failure.json')):
                raise ValueError('local_smoke_output_limit')
            time.sleep(.1)
        if receipt['exit_code']!=0:raise ValueError('local_smoke_worker_failed')
        result=parse(raw(cwd/'result.json',65536));validate_result(result,request)
        receipt['result']={'path':str(cwd/'result.json'),'sha256':sha(cwd/'result.json'),'value':result}
    except BaseException as error:
        failure=str(error) if isinstance(error,ValueError) and re.fullmatch(r'(?:local_smoke|local_job)_[a-z_]{1,120}',str(error)) else type(error).__name__
        receipt['parent_error_type']=type(error).__name__
        if type(getattr(error,'winerror',None)) is int:receipt['parent_winerror']=error.winerror
        if type(getattr(error,'resource_observation',None)) is dict:receipt['resource_stop_observation']=error.resource_observation
        frames=[];trace=error.__traceback__
        while trace is not None:
            filename=Path(trace.tb_frame.f_code.co_filename).name
            if filename in ('run-patchcore-local-tiled-probe.py','local_gpu_job.py','process_runner.py'):
                frames.append({'file':filename,'function':trace.tb_frame.f_code.co_name,'line':trace.tb_lineno})
            trace=trace.tb_next
        receipt['parent_failure_frames']=frames[-12:]
        if isinstance(error,(KeyboardInterrupt,SystemExit)):interruption=error
    finally:
        receipt['state']='failed' if failure else 'feature_smoke_verified'
        if failure:receipt['error_code']=failure
        try:
            if child is not None and child.job:
                observe_and_retain()
        except BaseException as error:receipt['final_member_observation_error_type']=type(error).__name__
        receipt['observed_owned_members']=[member.value() for _,member in sorted(own_history.items())]
        try:
            if child is not None:receipt.update(child.cleanup())
            else:receipt.update(cleanup_verified=True,remaining_processes=0)
        except BaseException as error:receipt.update(cleanup_verified=False,cleanup_error_type=type(error).__name__)
        try:
            end=checked_snapshot(snapshot());pid=receipt.get('pid')
            receipt['post_gpu']={'gpu_uuid':GPU,'free_mib':end['free_mib'],
                'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
                'per_process_memory_bytes':None,'other_gpu_idle_claimed':False,
                'own_pid_absent':pid not in end['process_ids'] if type(pid) is int else not resumed,
                'all_observed_owned_pids_absent':absence_for_all_observed(end['process_ids'],own_history) if own_history else not resumed,
                'owned_pid_count':len({member.pid for member in own_history.values()}),
                'gpu_absence_scope':'all_native_job_member_pids_observed_with_start_identity'}
            receipt['gpu_cleanup_verified']=receipt['post_gpu']['all_observed_owned_pids_absent'] is True
        except BaseException as error:receipt['post_gpu_error_type']=type(error).__name__;receipt['gpu_cleanup_verified']=None
        try:
            for relative,expected in SOURCES.items():raw(PROJECT/relative,expected=expected)
            raw(PROBE,expected=PROBE_SHA);raw(LOCK,expected=LOCK_SHA);raw(RUNTIME,32*1024**2,RUNTIME_SHA)
            if sha(Path(__file__))!=receipt['parent_source_sha256']:raise ValueError('local_smoke_parent_changed_after')
            receipt['source_pins_unchanged']=True
        except BaseException:receipt['source_pins_unchanged']=False
        try:
            if sha(PYTHON)!=PYTHON_SHA:raise ValueError('local_smoke_python_changed_after')
            if sha(weights)!=WEIGHT_SHA256:raise ValueError('local_smoke_weights_changed_after')
            if sha(TIMING_BANK)!=TIMING_BANK_SHA:raise ValueError('local_smoke_timing_bank_changed_after')
            raw(TIMING_METADATA,expected=TIMING_METADATA_SHA);raw(WHOLE_PROOF,expected=WHOLE_PROOF_SHA)
            for row in rows:
                if sha(row['image_path'])!=row['image_sha256']:raise ValueError('local_smoke_image_changed_after')
            receipt['inputs_and_python_unchanged']=True
        except BaseException:receipt['inputs_and_python_unchanged']=False
        if (cwd/'failure.json').exists():
            try:receipt['failure_details']=parse(raw(cwd/'failure.json',65536))
            except BaseException:receipt['failure_details_unreadable']=True
        receipt['elapsed_wall_seconds']=time.monotonic()-started
        receipt['overall_verified']=not failure and 'final_member_observation_error_type' not in receipt and receipt['cleanup_verified'] is True and receipt['gpu_cleanup_verified'] is True and receipt['source_pins_unchanged'] is True and receipt['inputs_and_python_unchanged'] is True
        write(receipt_path,receipt)
    if interruption is not None:raise interruption
    return {'path':str(receipt_path),'sha256':sha(receipt_path),'overall_verified':receipt['overall_verified'],'state':receipt['state']}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args()
    if not args.execute:parser.print_help();return
    try:result=execute()
    except BaseException as error:
        known=str(error) if re.fullmatch(r'local_smoke_[a-z_]{1,120}',str(error)) else None
        print(json.dumps({'state':'parent_failed_or_interrupted','error_type':type(error).__name__,'error_code':known,
            'result_receipt_directory':str(QA),'detection_evaluated':False,'performance_qualified':False}))
        raise SystemExit(130 if isinstance(error,KeyboardInterrupt) else 1)
    print(json.dumps(result))
    if result.get('overall_verified') is not True:raise SystemExit(1)


if __name__=='__main__':main()
