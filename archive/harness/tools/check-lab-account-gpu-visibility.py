"""Read-only account/NVML visibility diagnosis; no CUDA context or process control."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from types import ModuleType
from uuid import uuid4

ROOT=Path(__file__).resolve().parent.parent
CUDA=ROOT/'tools/run-lab-cuda-smoke.py'
CUDA_SHA='b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
REMOTE=r'''
import ctypes,json,os,pathlib,signal,stat,time
signal.alarm(10)
root=pathlib.Path('/tmp/mnc-harness-1015');info=root.lstat()
if os.getuid()!=1015 or not stat.S_ISDIR(info.st_mode) or info.st_uid!=1015 or stat.S_IMODE(info.st_mode)!=0o700:
    raise ValueError('account_visibility_private_root_required')
os.chdir(root);os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:1]);os.nice(max(0,19-os.getpriority(os.PRIO_PROCESS,0)))
lib=ctypes.CDLL('libnvidia-ml.so.1')
def call(name,*args):
    fn=getattr(lib,name);fn.restype=ctypes.c_int
    return fn(*args)
def status(code):
    names={0:'success',3:'not_supported',4:'no_permission',6:'not_found',7:'insufficient_size',13:'function_not_found'}
    return {'return_code':code,'status':names.get(code,'other_error')}
class Memory(ctypes.Structure):
    _fields_=[('total',ctypes.c_ulonglong),('free',ctypes.c_ulonglong),('used',ctypes.c_ulonglong)]
class Util(ctypes.Structure):
    _fields_=[('gpu',ctypes.c_uint),('memory',ctypes.c_uint)]
class Process(ctypes.Structure):
    _fields_=[('pid',ctypes.c_uint),('usedGpuMemory',ctypes.c_ulonglong),('gpuInstanceId',ctypes.c_uint),('computeInstanceId',ctypes.c_uint)]
class Sample(ctypes.Structure):
    _fields_=[('pid',ctypes.c_uint),('timeStamp',ctypes.c_ulonglong),('smUtil',ctypes.c_uint),('memUtil',ctypes.c_uint),('encUtil',ctypes.c_uint),('decUtil',ctypes.c_uint)]
result={'uid':os.getuid(),'account_connection_verified':True,'gpu_context_created':False,'signals_sent':False,'settings_changed':False,'gpus':[]}
code=call('nvmlInit_v2');result['nvml_initialization']=status(code)
try:
    if code:raise ValueError('account_visibility_nvml_initialization_failed')
    count=ctypes.c_uint();code=call('nvmlDeviceGetCount_v2',ctypes.byref(count))
    if code or not 0<count.value<=8:raise ValueError('account_visibility_gpu_inventory_unknown')
    for index in range(count.value):
        handle=ctypes.c_void_p();code=call('nvmlDeviceGetHandleByIndex_v2',ctypes.c_uint(index),ctypes.byref(handle))
        if code:raise ValueError('account_visibility_gpu_handle_unknown')
        name=ctypes.create_string_buffer(96);memory=Memory();util=Util()
        uuid_rc=call('nvmlDeviceGetUUID',handle,name,ctypes.c_uint(len(name)))
        memory_rc=call('nvmlDeviceGetMemoryInfo',handle,ctypes.byref(memory));util_rc=call('nvmlDeviceGetUtilizationRates',handle,ctypes.byref(util))
        row={'index':index,'uuid':name.value.decode('ascii') if not uuid_rc else None,
             'free_mib':memory.free//1048576 if not memory_rc else None,'gpu_utilization_percent':util.gpu if not util_rc else None}
        number=ctypes.c_uint(256);processes=(Process*256)();rc=call('nvmlDeviceGetComputeRunningProcesses_v2',handle,ctypes.byref(number),processes)
        row['process_inventory']=status(rc);row['processes']=[]
        if rc==0 and number.value<=256:
            for process in processes[:number.value]:
                value={'pid':process.pid,'used_mib':process.usedGpuMemory//1048576 if process.usedGpuMemory!=2**64-1 else None}
                try:
                    p=pathlib.Path('/proc')/str(process.pid);a=(p/'stat').read_text();uid=p.stat().st_uid;b=(p/'stat').read_text()
                    ta=int(a[a.rfind(')')+2:].split()[19]);tb=int(b[b.rfind(')')+2:].split()[19])
                    if ta!=tb:raise ValueError('identity_changed')
                    value.update(uid=uid,start_ticks=ta,identity_readable=True)
                except(OSError,ValueError):value['identity_readable']=False
                row['processes'].append(value)
        row['per_process_utilization_queries']=[]
        for label,since in [('last_two_seconds',max(0,time.time_ns()//1000-2000000)),('all_available_samples',0)]:
            if not hasattr(lib,'nvmlDeviceGetProcessUtilization'):
                row['per_process_utilization_queries'].append({'query':label,'status':'function_not_found'});continue
            number=ctypes.c_uint(4096);samples=(Sample*4096)()
            rc=call('nvmlDeviceGetProcessUtilization',handle,samples,ctypes.byref(number),ctypes.c_ulonglong(since))
            value={'query':label,**status(rc),'reported_sample_count':number.value}
            if rc==0 and number.value<=4096:
                timestamps=[s.timeStamp for s in samples[:number.value]]
                latest=max(timestamps) if timestamps else None
                value.update(unique_sample_pids=len({s.pid for s in samples[:number.value]}),
                    latest_sample_age_seconds=(time.time_ns()//1000-latest)/1000000 if latest is not None else None)
            row['per_process_utilization_queries'].append(value)
        result['gpus'].append(row)
finally:
    result['nvml_shutdown']=status(call('nvmlShutdown'))
print(json.dumps(result,allow_nan=False))
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--observe',action='store_true')
    if not parser.parse_args().observe:
        print('{"state":"not_executed","ssh_connected":false}');return 0
    raw=CUDA.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CUDA_SHA:raise ValueError('reviewed_connection_utility_changed')
    module=ModuleType('_account_visibility_connection');module.__file__=str(CUDA);sys.modules[module.__name__]=module
    exec(compile(raw,str(CUDA),'exec'),module.__dict__)
    client=None;started=time.monotonic();record={'schema_version':1,'purpose':'read_only_account_gpu_visibility',
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'remote_source_sha256':hashlib.sha256(REMOTE.encode()).hexdigest()}
    try:
        client=module.connect();record['observation']=module.remote_json(client,REMOTE,{},timeout=15,limit=65536)
    except Exception as error:record['error_type']=type(error).__name__
    finally:
        if client is not None:client.close()
        record['ssh_closed']=True;record['elapsed_wall_seconds']=time.monotonic()-started
    folder=ROOT/'qa-output/lab-account-visibility';folder.mkdir(parents=True,exist_ok=True);path=folder/(str(uuid4())+'.json')
    with path.open('x',encoding='utf-8') as stream:json.dump(record,stream,sort_keys=True)
    print(json.dumps({'report':str(path),**record},ensure_ascii=False))
    return 0 if 'observation' in record else 2


if __name__=='__main__':raise SystemExit(main())
