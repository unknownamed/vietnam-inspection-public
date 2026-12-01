"""Root-opt-in CPU1/private4GiB exactly one builder request; generated code is not executed."""
from pathlib import Path
import argparse
import json
import os
import sys
import time
import ctypes
from types import ModuleType
ROOT=Path(__file__).resolve().parents[1]


def available_RAM():
    class M(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','available','totalpage','availpage','virtual','availvirtual','extended')]
    value=M();value.length=ctypes.sizeof(value)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(value)):raise ValueError('owned_diagnostic_RAM_metadata')
    return value.available


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--child',action='store_true')
    p.add_argument('--binding');p.add_argument('--binding-sha256');a=p.parse_args()
    if not a.execute:return 0
    if os.name!='nt' or not all((a.binding,a.binding_sha256)):raise ValueError('explicit_owned_Windows_planning_binding')
    sys.path.insert(0,str(ROOT))
    from mnc_harness.surface7b_train_response_diagnostic_v1 import HERE,checked,pin,save,require,now,source_check,run
    bp=pin(a.binding);require(bp['sha256']==a.binding_sha256,'binding_SHA');binding=checked(bp);source_check(binding)
    if a.child:return run(bp['path'],bp['sha256'])
    require(not (HERE/'owned-diagnostic-start-v1.json').exists() and not (HERE/'STOP').exists(),'one_owned_planning_path')
    ram=available_RAM();require(ram>=6*1024**3,'local4GiB_cap_plus2GiB_reserve')
    from mnc_harness.process_runner import _WindowsJob
    job=_WindowsJob();started=time.monotonic();result={'state':'failed_owned_diagnostic_preserved','binding':bp,'started_UTC':now(),
        'CPU_threads_max':1,'private_memory_MiB':4096,'Linux_diagnostic_timeout_seconds':300,'outer_timeout_seconds':600,'RAM_available_before_bytes':ram}
    try:
        env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
        argv=[sys.executable,'-B',str(Path(__file__).resolve()),'--execute','--child','--binding',bp['path'],'--binding-sha256',bp['sha256']]
        job.start(argv,env,ROOT,4096)
        k=job.api.kernel
        k.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)];k.GetProcessAffinityMask.restype=ctypes.c_int
        k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t];k.SetProcessAffinityMask.restype=ctypes.c_int
        current=ctypes.c_size_t();system=ctypes.c_size_t()
        require(bool(k.GetProcessAffinityMask(job.process,ctypes.byref(current),ctypes.byref(system))),'owned_affinity_read')
        mask=current.value & -current.value
        require(mask>0 and bool(k.SetProcessAffinityMask(job.process,mask)),'owned_CPU1_affinity_set')
        require(bool(k.GetProcessAffinityMask(job.process,ctypes.byref(current),ctypes.byref(system))) and current.value==mask,'owned_affinity_readback')
        job.evidence.update(CPU_affinity_mask=mask,CPU_logical_processors=1,CPU_threads_maximum=1,private_job_memory_MiB=4096,WindowsJob_is_OS_isolation=False)
        result['private_job']=dict(job.evidence);save(HERE/'owned-diagnostic-start-v1.json',result);job.resume();stop_started=None
        while job.poll() is None:
            require(time.monotonic()-started<600,'finite_diagnostic_outer600_seconds')
            if (HERE/'STOP').exists():
                if stop_started is None:stop_started=time.monotonic()
                require(time.monotonic()-stop_started<30,'STOP_grace_expired_terminate_only_owned_Job')
            time.sleep(.1)
        result['exit_code']=job.poll()
    except BaseException as error:result.update(error_type=type(error).__name__,error_code=str(error)[:160])
    finally:
        result['cleanup']=job.cleanup();result['cleanup_verified']=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
        try:source_check(binding);result['source_post_verified']=True
        except Exception:result['source_post_verified']=False
        path=HERE/'diagnostic-result-v1.json'
        if path.exists():result['closed_diagnostic_result']=pin(path);result['state']=checked(result['closed_diagnostic_result'])['state']
        result.update(ended_UTC=now(),elapsed_seconds=time.monotonic()-started);save(HERE/'owned-diagnostic-completion-v1.json',result)
    print(json.dumps({'state':result['state'],'cleanup_verified':result['cleanup_verified'],'completion':pin(HERE/'owned-diagnostic-completion-v1.json')}))
    return 0 if result.get('exit_code')==0 and result['cleanup_verified'] and result['source_post_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
