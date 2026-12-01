"""Fixed trusted D-FINE Windows resource/bootstrap checks, with no ML imports.

Windows Job containment proves resource ownership/lifetime. It is not a network
or filesystem sandbox. Package .pth files are never evaluated by this bootstrap.
"""
from __future__ import annotations
import ctypes
from ctypes import wintypes
import hashlib
import json
import math
import os
from pathlib import Path,PurePosixPath
import stat
import sys
import time

GPU='GPU-00000000-0000-4000-8000-755f55d0b2f8'
ALLOCATOR_BYTES=6*1024**3
GPU_RESERVE_BYTES=4*1024**3
HOST_RESERVE_BYTES=4*1024**3
JOB_MEMORY_BYTES=16*1024**3
HOST_ADMISSION_BYTES=24*1024**3
TORCH='2.9.1+cu128'
VISION='0.24.1+cu128'
LOCK_SHA='ba3cb22d81c517edb58d3db7c5f31af02c44b09a9a2bc5f0ec175bd86ad75795'
BASE_EXE_SHA='b847bb9f4e48c19f585c8bf7d8b355f3f8c6d2125717ece9c9d7e16fb9f09de8'
BASE_DLLS={'python3.dll':'fe6a4470d1f6bad6a2bfeb7258884b94538a21a508cf8a23e4ca3ec74962ce49',
 'python312.dll':'2b6fffde96cf24a57fca642aaefd5788816ab5ef8624ea63b722cbceb94d49b1',
 'vcruntime140.dll':'d5e4d9a3e835fa679450145d6a7d94e36573a509317111904d9b3712c30d9066',
 'vcruntime140_1.dll':'1f2d41c4aa5db0bc33ebf7b66d72943a817d7ce6cbe880502a9403823633093f'}


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def plain(path):
    path=Path(path).absolute()
    for item in (path,*path.parents):
        if item.is_symlink() or item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('dfine_windows_alias_forbidden')
    return path


def file_hash(path):
    path=plain(path);before=path.stat();h=hashlib.sha256()
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:raise ValueError('dfine_windows_private_regular_file_required')
    with path.open('rb') as stream:
        if key(before)!=key(os.fstat(stream.fileno())):raise ValueError('dfine_windows_fd_identity_changed')
        for block in iter(lambda:stream.read(1024**2),b''):h.update(block)
        if key(before)!=key(os.fstat(stream.fileno())):raise ValueError('dfine_windows_fd_changed')
    if key(before)!=key(path.stat()):raise ValueError('dfine_windows_path_changed')
    return h.hexdigest()


def verify_base_python():
    base=Path(sys.base_prefix);executable=Path(sys._base_executable).resolve()
    if (executable!=base/'python.exe' or file_hash(executable)!=BASE_EXE_SHA
            or {p.name for p in base.glob('*.dll')}!=set(BASE_DLLS)
            or any(file_hash(base/name)!=pin for name,pin in BASE_DLLS.items())):
        raise ValueError('dfine_windows_direct_base_python_or_dll_changed')
    return {'path':str(executable),'sha256':BASE_EXE_SHA,'dll_sha256':BASE_DLLS}


def _inventory(root,rows,*,base=False):
    root=plain(root);seen=set();identities=set();size=0
    if type(rows) is not list or not 0<len(rows)<=100000:raise ValueError('dfine_windows_runtime_inventory_limit')
    for row in rows:
        if type(row) is not dict or set(row)!={'path','bytes','sha256'}:raise ValueError('dfine_windows_runtime_row_changed')
        relative=PurePosixPath(row['path'])
        if (relative.is_absolute() or str(relative)!=row['path'] or not relative.parts or '..' in relative.parts
                or '\\' in row['path'] or ':' in row['path'] or row['path'].casefold() in seen
                or type(row['bytes']) is not int or row['bytes']<0):raise ValueError('dfine_windows_runtime_relative_path_required')
        seen.add(row['path'].casefold());path=plain(root/Path(relative));info=path.stat();identity=(info.st_dev,info.st_ino)
        if identity in identities:raise ValueError('dfine_windows_runtime_inode_alias')
        identities.add(identity)
        if info.st_size!=row['bytes'] or file_hash(path)!=row['sha256']:raise ValueError('dfine_windows_runtime_bytes_changed')
        size+=row['bytes']
    paths=(list(set((root/'Lib').rglob('*'))|set((root/'DLLs').rglob('*'))|set(root.glob('python*'))|set(root.glob('*.dll'))) if base else list(root.rglob('*')))
    actual=set()
    for path in paths:
        relative=path.relative_to(root).as_posix()
        if base and ('site-packages' in path.parts or '__pycache__' in path.parts):continue
        if not base and relative=='installed-runtime-manifest.json':continue
        plain(path)
        if path.is_file():actual.add(relative.casefold())
    if actual!=seen:raise ValueError('dfine_windows_runtime_exact_inventory_required')
    return {'file_count':len(rows),'bytes':size,'inventory_sha256':digest(canonical(rows))}


def verify_runtime(path,pin,environment):
    path=plain(path)
    if path.stat().st_size>32*1024**2:raise ValueError('dfine_windows_manifest_limit')
    raw=path.read_bytes()
    if digest(raw)!=pin:raise ValueError('dfine_windows_runtime_manifest_changed')
    value=json.loads(raw)
    if (value.get('purpose')!='dfine_windows_private_runtime_inventory_v1' or value.get('schema_version')!=1
            or Path(value.get('environment','')).resolve()!=Path(environment).resolve()
            or value.get('lock_sha256')!=LOCK_SHA or value.get('packages',{}).get('torch')!=TORCH
            or value.get('packages',{}).get('torchvision')!=VISION or value.get('hardlinks_allowed') is not False
            or value.get('python_pth_execution_allowed') is not False
            or value.get('files_sha256')!=digest(canonical(value.get('files')))
            or value.get('base_python_files_sha256')!=digest(canonical(value.get('base_python_files')))
            or Path(value.get('base_python_root','')).resolve()!=Path(sys.base_prefix).resolve()):
        raise ValueError('dfine_windows_registered_runtime_required')
    own=_inventory(environment,value['files']);base=_inventory(value['base_python_root'],value['base_python_files'],base=True)
    if digest(path.read_bytes())!=pin:raise ValueError('dfine_windows_runtime_manifest_changed_after')
    return {'manifest_sha256':pin,'environment':own,'base_python':base,'actual_all_file_sha256_verified':True,
        'pth_executed':False,'model_imported_by_verifier':False}


def native_environment(owner,*,api=None,cpu_only=False):
    """Read actual current process SID/start/affinity/priority/current-Job limits."""
    required={'job_id','pid','owner_sid','process_created_filetime','gpu_uuid','job_memory_max_bytes',
        'cpu_affinity_mask','priority_class_value','job_assigned_before_resume','breakaway_allowed'}
    if (os.name!='nt' or not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode
            or type(owner) is not dict or set(owner)!=required or owner['pid']!=os.getpid()
            or any(type(owner.get(k)) is not int for k in ('pid','process_created_filetime','job_memory_max_bytes','cpu_affinity_mask','priority_class_value'))
            or Path.cwd().name!=owner['job_id'] or owner['gpu_uuid']!=(None if cpu_only else GPU)
            or os.environ.get('CUDA_VISIBLE_DEVICES')!=('' if cpu_only else GPU)
            or not cpu_only and os.environ.get('CUBLAS_WORKSPACE_CONFIG')!=':4096:8' or owner['job_memory_max_bytes']!=JOB_MEMORY_BYTES
            or owner['job_assigned_before_resume'] is not True or owner['breakaway_allowed'] is not False):
        raise ValueError('dfine_windows_owned_no_site_context_required')
    if api is None:
        from mnc_harness.process_runner import _WindowsApi
        api=_WindowsApi()
    k=api.kernel;current=k.GetCurrentProcess();inside=wintypes.BOOL()
    api.checked(k.IsProcessInJob(current,None,ctypes.byref(inside)))
    if not inside.value or api.owner_sid(current)!=owner['owner_sid']:raise ValueError('dfine_windows_current_job_or_sid_changed')
    start,end,kernel,user=(wintypes.FILETIME() for _ in range(4));api.checked(k.GetProcessTimes(current,ctypes.byref(start),ctypes.byref(end),ctypes.byref(kernel),ctypes.byref(user)))
    actual_start=(start.dwHighDateTime<<32)|start.dwLowDateTime
    limits=api.ExtendedLimits();api.checked(k.QueryInformationJobObject(None,9,ctypes.byref(limits),ctypes.sizeof(limits),None))
    flags=limits.BasicLimitInformation.LimitFlags
    if (actual_start!=owner['process_created_filetime'] or actual_start<=0 or flags&(0x2000|0x100|0x200)!=(0x2000|0x100|0x200)
            or flags&(0x800|0x1000) or limits.ProcessMemoryLimit!=JOB_MEMORY_BYTES or limits.JobMemoryLimit!=JOB_MEMORY_BYTES):
        raise ValueError('dfine_windows_actual_job_limits_changed')
    k.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
    k.GetProcessAffinityMask.restype=wintypes.BOOL;k.GetPriorityClass.argtypes=[wintypes.HANDLE];k.GetPriorityClass.restype=wintypes.DWORD
    affinity,system=ctypes.c_size_t(),ctypes.c_size_t();api.checked(k.GetProcessAffinityMask(current,ctypes.byref(affinity),ctypes.byref(system)))
    if affinity.value!=owner['cpu_affinity_mask'] or affinity.value.bit_count()!=4 or k.GetPriorityClass(current)!=0x4000 or owner['priority_class_value']!=0x4000:
        raise ValueError('dfine_windows_actual_cpu_controls_changed')
    if any(os.environ.get(key)!='1' for key in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE')):
        raise ValueError('dfine_windows_offline_required')
    return {'platform':'windows','gpu_uuid':None if cpu_only else GPU,'pid':os.getpid(),'cwd':str(Path.cwd()),'owner_sid':owner['owner_sid'],
        'process_created_filetime':actual_start,'cpu_affinity_mask':affinity.value,'cpu_count':4,'job_memory_max_bytes':JOB_MEMORY_BYTES,
        'priority_class':'BELOW_NORMAL','filesystem_network_os_sandbox_claimed':False}


def configure_allocator(torch,torchvision,site):
    if (torch.__version__!=TORCH or torchvision.__version__!=VISION
            or any(not Path(m.__file__).resolve().is_relative_to(Path(site).resolve()) for m in (torch,torchvision))
            or torch.cuda.device_count()!=1):raise ValueError('dfine_windows_exact_torch_runtime_required')
    props=torch.cuda.get_device_properties(0)
    if str(props.uuid).lower().removeprefix('gpu-')!=GPU.lower().removeprefix('gpu-') or props.total_memory<ALLOCATOR_BYTES+GPU_RESERVE_BYTES:
        raise ValueError('dfine_windows_registered_gpu_or_capacity_changed')
    fraction=ALLOCATOR_BYTES/props.total_memory
    torch.cuda.set_per_process_memory_fraction(fraction,0)
    if torch.cuda.mem_get_info(0)[0]<GPU_RESERVE_BYTES:raise ValueError('dfine_windows_physical_gpu_reserve_low')
    return {'allocator_max_bytes':ALLOCATOR_BYTES,'fraction':fraction,'physical_reserve_bytes':GPU_RESERVE_BYTES,
        'cap_excludes_non_allocator_cuda_context_memory':True,'gpu_uuid':GPU}


def host_resources(path):
    import shutil
    class Status(ctypes.Structure):
        _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(n,ctypes.c_ulonglong) for n in
            ('total_phys','avail_phys','total_page','avail_page','total_virtual','avail_virtual','avail_extended')]
    value=Status();value.length=ctypes.sizeof(value);fn=ctypes.WinDLL('kernel32',use_last_error=True).GlobalMemoryStatusEx
    fn.argtypes=[ctypes.POINTER(Status)];fn.restype=wintypes.BOOL
    if not fn(ctypes.byref(value)):raise ValueError('dfine_windows_host_resources_unknown')
    return {'available_ram_bytes':int(value.avail_phys),'available_commit_bytes':int(value.avail_page),'disk_free_bytes':shutil.disk_usage(path).free,'observed_monotonic':time.monotonic()}


def check_host(value,*,admission=False):
    if (type(value) is not dict or any(type(value.get(k)) is not int or value[k]<0 for k in ('available_ram_bytes','available_commit_bytes','disk_free_bytes'))
            or type(value.get('observed_monotonic')) not in (int,float) or not math.isfinite(value['observed_monotonic'])
            or not 0<=time.monotonic()-value['observed_monotonic']<=2):raise ValueError('dfine_windows_fresh_host_resources_required')
    minimum=HOST_ADMISSION_BYTES if admission else HOST_RESERVE_BYTES
    if min(value['available_ram_bytes'],value['available_commit_bytes'])<minimum:raise ValueError('dfine_windows_host_reserve_low')
    if value['disk_free_bytes']<16*1024**3:raise ValueError('dfine_windows_disk_reserve_low')
    return value


def validate_fit_records(fit,numeric,*,binding,geometry):
    """Positive FP32 fit evidence; never qualifies training or performance."""
    flags=('fit_passed','optimizer_step','checkpoint_roundtrip','probe_weights_must_not_initialize_full_training')
    if (fit.get('binding')!=binding or any(fit.get(k) is not True for k in flags) or fit.get('training_completed') is not False
            or fit.get('fit_probe_scope')!='dfine_x_fp32_micro1_one_optimizer_step_peak_only'
            or fit.get('contract')!=geometry.TRAIN_CONTRACT or fit.get('numeric_diagnostics_sha256')!=digest(canonical(numeric))
            or numeric.get('binding')!=binding or numeric.get('phase')!='probe_completed'
            or type(numeric.get('schema_version')) is not int or numeric['schema_version']!=1
            or any(type(numeric.get(k)) is not int for k in ('successful_optimizer_steps','fit_probe_exposures','automatic_overflow_retries'))
            or numeric.get('successful_optimizer_steps')!=1 or numeric.get('fit_probe_exposures')!=2
            or numeric.get('initial_grad_scaler_scale')!=1. or numeric.get('automatic_overflow_retries')!=0
            or numeric.get('nonfinite_loss_replacement_used') is not False or numeric.get('raw_tensors_saved') is not False):raise ValueError('dfine_windows_positive_fit_evidence_required')
    precision={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,'settings_amp_declaration':'fp16',
        'settings_amp_controls_runtime':False,'scaler_enabled':False,'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.}
    for value in (fit,numeric):
        for key,expected in precision.items():
            if type(value.get(key)) is not type(expected) or value[key]!=expected:raise ValueError('dfine_windows_fp32_evidence_changed')
    checks=numeric.get('gradient_checks');losses=numeric.get('loss_totals_by_label');parts=numeric.get('losses_by_label')
    finite=lambda v:type(v) in (int,float) and math.isfinite(v)
    if (type(checks) is not list or len(checks)!=3 or type(losses) is not dict or set(losses)!={'negative','positive'}
            or type(parts) is not dict or set(parts)!=set(losses) or parts!=fit.get('probe_losses')
            or any(type(row) is not dict or not row or any(not finite(v) for v in row.values()) for row in parts.values())
            or any(row.get('finite') is not True or type(row.get('value')) not in (int,float) or not math.isfinite(row['value']) for row in losses.values())
            or any(not math.isclose(losses[k]['value'],sum(parts[k].values()),rel_tol=1e-5,abs_tol=1e-6) for k in losses)):
        raise ValueError('dfine_windows_positive_finite_checks_required')
    phases=('negative_after_fp32_backward','positive_after_fp32_backward','after_disabled_scaler_unscale_before_clip')
    for row,phase in zip(checks,phases):
        if (type(row) is not dict or row.get('phase')!=phase or not finite(row.get('scale')) or row['scale']!=1.
                or any(type(row.get(k)) is not int or row[k]<=0 for k in ('parameter_count_with_gradient','gradient_elements'))
                or any(type(row.get(k)) is not int or row[k]!=0 for k in ('nan_elements','positive_inf_elements','negative_inf_elements'))
                or row.get('all_elements_finite') is not True or row.get('fp64_norm_reductions_finite') is not True
                or any(not finite(row.get(k)) or row[k]<0 for k in ('finite_absolute_max','l2_norm_fp64'))
                or row.get('nonfinite_parameter_examples')!=[] or row.get('nonfinite_parameter_examples_limit')!=16
                or row.get('gradient_values_saved') is not False or row.get('gradients_modified_by_diagnostic') is not False):
            raise ValueError('dfine_windows_positive_finite_checks_required')
    return {'fit_probe_verified':True,'training_qualified':False,'performance_qualified':False,'probe_checkpoint_reuse_allowed':False}
