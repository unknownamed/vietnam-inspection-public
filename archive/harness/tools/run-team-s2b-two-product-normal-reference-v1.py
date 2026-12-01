"""Inert by default. Fixed team S2b SoliDAIR and Casting normal-reference package comparison, direct base Python, one owned local Job."""
from __future__ import annotations
import argparse,csv,ctypes,hashlib,json,os,subprocess,sys,time
from ctypes import wintypes
from pathlib import Path
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
PLAN=PROJECT/'configs/comparison/team-s2b-two-product-normal-reference-v1.plan.json'
WORKER=PROJECT/'tools/team-s2b-two-product-normal-reference-worker-v1.py'
STAGE=PROJECT/'runtime/team-s2b-two-product-normal-reference-v1'
QA=PROJECT/'qa-output/team-s2b-two-product-normal-reference-v1'
FREEZE=QA/'source-freeze.json'
GPU='GPU-00000000-0000-4000-8000-755f55d0b2f8'

def require(ok,code):
    if not ok:raise ValueError('team_S2b_two_product_parent_'+code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def read(path,pin=None,limit=2*1024**2):
    p=Path(path);s=p.stat();require(p.is_file() and not p.is_symlink() and 0<s.st_size<=limit,'bounded_plain_metadata_required')
    raw=p.read_bytes();a=p.stat();require((s.st_ino,s.st_size,s.st_mtime_ns)==(a.st_ino,a.st_size,a.st_mtime_ns) and (pin is None or sha(raw)==pin),'metadata_changed');return raw
def write(path,value):
    p=Path(path);t=p.with_name(p.name+'.'+uuid4().hex+'.tmp')
    with t.open('xb') as f:f.write(canonical(value));f.flush();os.fsync(f.fileno())
    os.replace(t,p)
def reference(path,limit=2*1024**2):
    data=read(path,limit=limit);return {'path':str(path),'sha256':sha(data),'bytes':len(data)}
def sources(pins):
    for path,pin in pins.items():read(path,pin)

def identity(path):
    s=Path(path).stat();return [s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def prepare(freeze=None):
    freeze=json.loads(read(FREEZE)) if freeze is None else freeze
    require(freeze.get('schema_version')==1,'Root_source_freeze_required')
    for label,path in (('parent',Path(__file__).resolve()),('plan',PLAN),('worker',WORKER)):
        pin=freeze[label];require(Path(pin['path']).resolve()==path,'fixed_reviewed_path_required');read(path,pin['sha256'])
    plan=json.loads(read(PLAN,freeze['plan']['sha256']))
    require(plan['plan_id']=='team-s2b-two-product-normal-reference-v1' and plan['new_optimizer_updates']==0
        and plan['S2B']['maximum_model_forwards']==256 and plan['maximum_worker_wall_seconds'] is None and freeze['prior_failed_attempt'] is None,
        'fixed_bounded_existing_candidate_required')
    inputs=json.loads(read(freeze['inputs']['path'],freeze['inputs']['sha256']))
    require(set(inputs)=={'schema_version','cohort_sha256','packages'} and inputs['schema_version']==1
        and inputs['cohort_sha256']==freeze['cohort']['sha256'] and len(inputs['packages'])==2,
        'label_free_two_package_manifest_required')
    for package,spec in zip(inputs['packages'],plan['data']['packages'],strict=True):
        require(set(package)=={'package_id','cohort_sha256','samples'} and package['package_id']==spec['package_id']
            and package['cohort_sha256']==spec['cohort']['sha256'] and len(package['samples'])==128
            and {role:sum(r['role']==role for r in package['samples']) for role in ('REF','CAL','DEV')}=={'REF':32,'CAL':64,'DEV':32}
            and len({r['sample_id'] for r in package['samples']})==128,'same_existing_independent_package_roles_required')
        for row in package['samples']:
            require(set(row)=={'role','sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'}
                and [row['width'],row['height']]==spec['native_dimensions'],'neutral_native_input_required')
        for role in ('REF','CAL','DEV'):
            require(sha(canonical([r for r in package['samples'] if r['role']==role]))==spec['role_rows_canonical_sha256'][role],
                'same_existing_role_rows_required')
    e=freeze['execution'];require(e['cpu_threads']==4 and e['memory_limit_mb']==16384 and e['wall_seconds'] is None and e['gpu_admission_free_MiB']==4096 and e['gpu_stop_free_MiB']==1024 and e['host_reserve_bytes']==4*1024**3
        and Path(e['python_executable']).is_file() and Path(e['python_site_packages']).is_dir(),'existing_local_runtime_required')
    require(Path(e['python_site_packages']).resolve()==PROJECT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages','reuse_existing_owned_CUDA_HF_site')
    for spec in freeze['assets']['files']:
        require(Path(spec['path']).is_file() and not Path(spec['path']).is_symlink()
            and identity(spec['path'])==spec['identity'] and Path(spec['path']).stat().st_size==spec['bytes'],'asset_identity_changed_after_one_SHA_profile')
    pins={str(Path(p).resolve()):v for p,v in freeze['source_pins'].items()};sources(pins)
    sources(freeze.get('postprocess_source_pins',{}))
    return freeze,plan,e,pins

def host():
    class M(ctypes.Structure):_fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(n,ctypes.c_ulonglong) for n in ('total','available','commit','available_commit','virtual','available_virtual','extended')]
    value=M();value.length=ctypes.sizeof(value);require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(value))),'host_memory_unknown')
    return {'available_ram_bytes':value.available,'available_commit_bytes':value.available_commit}
def snapshot():
    exe=Path(os.environ['SYSTEMROOT'])/'System32/nvidia-smi.exe';require(exe.is_file(),'GPU_query_missing');outputs=[]
    for query in (['--id=0','--query-gpu=uuid,memory.total,memory.free'],['--query-compute-apps=pid,gpu_uuid']):
        r=subprocess.run([str(exe),*query,'--format=csv,noheader,nounits'],capture_output=True,timeout=2,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        require(r.returncode==0 and len(r.stdout)<=65536,'GPU_telemetry_unknown');outputs.append(list(csv.reader(r.stdout.decode('utf-8').splitlines())))
    rows,processes=outputs;require(len(rows)==1 and len(rows[0])==3 and rows[0][0].strip()==GPU,'local_CUDA0_identity_changed')
    total,free=(int(x.strip()) for x in rows[0][1:]);require(0<=free<=total,'GPU_memory_unknown')
    require(all(len(r)==2 and r[0].strip().isdigit() and int(r[0])>0 for r in processes),'GPU_process_inventory_unknown')
    return {'gpu_uuid':GPU,'total_MiB':total,'free_MiB':free,'process_ids':sorted({int(r[0]) for r in processes if r[1].strip()==GPU}),
        'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,'observed_monotonic':time.monotonic()}
def controls(child):
    k=child.api.kernel;ptr=ctypes.c_size_t
    k.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(ptr),ctypes.POINTER(ptr)];k.GetProcessAffinityMask.restype=wintypes.BOOL
    k.SetProcessAffinityMask.argtypes=[wintypes.HANDLE,ptr];k.SetProcessAffinityMask.restype=wintypes.BOOL
    k.SetPriorityClass.argtypes=[wintypes.HANDLE,wintypes.DWORD];k.SetPriorityClass.restype=wintypes.BOOL
    current,system=ptr(),ptr();child.api.checked(k.GetProcessAffinityMask(child.process,ctypes.byref(current),ctypes.byref(system)))
    bits=[i for i in range(64) if current.value&(1<<i)];require(len(bits)>=4,'four_owned_CPU_cores_required');mask=sum(1<<i for i in bits[:4])
    child.api.checked(k.SetProcessAffinityMask(child.process,mask));child.api.checked(k.SetPriorityClass(child.process,0x4000))
    child.api.checked(k.GetProcessAffinityMask(child.process,ctypes.byref(current),ctypes.byref(system)));require(current.value==mask,'owned_CPU_affinity_changed')
    return {'cpu_affinity_mask':mask,'cpu_count':4,'priority_class':'BELOW_NORMAL'}

def execute():
    require(os.name=='nt','Windows_required');freeze,plan,e,pins=prepare();STAGE.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
    import msvcrt
    sys.path.insert(0,str(PROJECT))
    from mnc_harness.process_runner import _WindowsJob,CpuWorkerExecutor
    from mnc_harness.local_gpu_job import observe_job_members,remember_members,absence_for_all_observed
    with (STAGE/'run.lock').open('a+b') as lock:
        if lock.tell()==0:lock.write(b'0');lock.flush()
        lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if (STAGE/'run.json').exists():return {'state':'existing_attempt_preserved_no_duplicate','run':str(STAGE/'run.json'),'new_execution':False}
        job=str(uuid4());cwd=STAGE/job;cwd.mkdir();began=time.monotonic();child=None;history={};resumed=False
        report={'schema_version':1,'run_id':job,'state':'reserved','cwd':str(cwd),'device':'local_cuda0','plan':freeze['plan'],
            'parent':freeze['parent'],'worker':freeze['worker'],'source_freeze':reference(FREEZE),'cohort':freeze['cohort'],'inputs':freeze['inputs'],'assets':freeze['assets'],'prior_failed_attempt':freeze['prior_failed_attempt'],'execution_attempted':False,
            'resource_sample_interval_seconds':2,'resource_observation_gap_limit_seconds':15,
            'cleanup_verified':False,'gpu_cleanup_verified':False,'performance_qualified':False,'factory_qualified':False}
        save=lambda:(write(QA/(job+'.json'),report),write(STAGE/'run.json',report))
        save();exit_code=None;stop_until=None
        try:
            initial=host();require(min(initial.values())>=e['host_reserve_bytes'],'host_admission_reserve_low')
            report['host_before']=initial;report['GPU_before']=snapshot();require(report['GPU_before']['free_MiB']>=e['gpu_admission_free_MiB'],'GPU_admission_low')
            env=CpuWorkerExecutor(cwd/'unused',max_cpu_threads=4)._environment(cwd)
            env.update(CUDA_VISIBLE_DEVICES='0',CUBLAS_WORKSPACE_CONFIG=':4096:8',CUDA_CACHE_PATH=str(cwd/'cache/cuda'),
                TORCH_EXTENSIONS_DIR=str(cwd/'cache/extensions'),TORCHINDUCTOR_CACHE_DIR=str(cwd/'cache/inductor'),TRITON_CACHE_DIR=str(cwd/'cache/triton'),
                XFORMERS_DISABLED='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HOME=str(cwd/'cache/huggingface'),TOKENIZERS_PARALLELISM='false')
            child=_WindowsJob();args=[e['python_executable'],'-I','-B','-S',str(WORKER),'--request',str(cwd/'request.json')]
            child.start(args,env,cwd,e['memory_limit_mb']);report.update(child.evidence);report['controls']=controls(child)
            remember_members(history,observe_job_members(child));require(bool(history),'owned_leader_evidence_required')
            request={'schema_version':1,'run_id':job,'worker_sha256':freeze['worker']['sha256'],
                'basis':freeze['basis'],'plan':freeze['plan'],'inputs':freeze['inputs'],'cohort_sha256':freeze['cohort']['sha256'],
                'source_pins':pins,'site_packages':e['python_site_packages'],'output_dir':str(cwd),
                'owner':child.evidence,'assets':freeze['assets'],'wall_seconds':None,'prior_failed_attempt':freeze['prior_failed_attempt']}
            write(cwd/'request.json',request);report['request']=reference(cwd/'request.json');report['execution_attempted']=True;save()
            child.resume();resumed=True;report['state']='running';save();last=time.monotonic();maximum_gap=0.;stop_until=None
            while True:
                exit_code=child.poll()
                if exit_code is not None:break
                now=time.monotonic();maximum_gap=max(maximum_gap,now-last);last=now
                remember_members(history,observe_job_members(child));h=host();gpu=snapshot();report['last_host']=h;report['last_GPU']=gpu
                reason=('host_reserve_low' if min(h.values())<e['host_reserve_bytes'] else 'GPU_reserve_low' if gpu['free_MiB']<e['gpu_stop_free_MiB']
                    else 'resource_observation_gap' if maximum_gap>15 else 'external_STOP' if (cwd/'STOP').exists() else None)
                if reason and stop_until is None:
                    report['stop_reason']=reason
                    if not (cwd/'STOP').exists():write(cwd/'STOP',{'reason':reason})
                    stop_until=time.monotonic()+30;report['state']='controlled_stop_requested';save()
                if stop_until is not None and time.monotonic()>=stop_until:raise TimeoutError('controlled_stop_grace_ended')
                time.sleep(2)
            report['exit_code']=exit_code;report['maximum_resource_gap_seconds']=maximum_gap
            report['state']='worker_ended_pending_result_qualification' if exit_code in (0,2) else 'worker_failed_retained'
        except BaseException as error:
            report.update(state='failed_retained',error_type=type(error).__name__)
            if child is not None and resumed:
                try:
                    if not (cwd/'STOP').exists():write(cwd/'STOP',{'reason':'parent_failure'})
                    end=stop_until if stop_until is not None else time.monotonic()+30
                    while child.poll() is None and time.monotonic()<end:
                        remember_members(history,observe_job_members(child));time.sleep(.25)
                    report['exit_code']=child.poll()
                except BaseException as stop_error:report['stop_error_type']=type(stop_error).__name__
        finally:
            try:
                if child is not None:
                    try:remember_members(history,observe_job_members(child))
                    except BaseException as observation:report['final_member_observation_error_type']=type(observation).__name__
                    report.update(child.cleanup())
                else:report.update(cleanup_verified=True,remaining_processes=0)
            except BaseException as cleanup:report.update(cleanup_verified=False,cleanup_error_type=type(cleanup).__name__)
            report['observed_owned_members']=[m.value() for _,m in sorted(history.items())]
            try:
                final=snapshot();report['GPU_after']=final;report['gpu_cleanup_verified']=absence_for_all_observed(final['process_ids'],history) if history else not resumed
            except BaseException as gpu_error:report['GPU_cleanup_error_type']=type(gpu_error).__name__
            try:
                read(FREEZE,report['source_freeze']['sha256']);read(__file__,freeze['parent']['sha256']);read(PLAN,freeze['plan']['sha256']);read(WORKER,freeze['worker']['sha256']);sources(pins);sources(freeze.get('postprocess_source_pins',{}));require(all(identity(s['path'])==s['identity'] for s in freeze['assets']['files']),'asset_changed_during_inference');report['source_pins_after_unchanged']=True
            except BaseException as changed:report.update(source_pins_after_unchanged=False,source_error_type=type(changed).__name__)
            for name in ('result.json','progress.json','started.json','failure.json','bootstrap-failure.json'):
                if (cwd/name).exists():
                    try:report[name]=reference(cwd/name,8*1024**2)
                    except BaseException as artifact:report[name+'_error_type']=type(artifact).__name__
            report['elapsed_wall_seconds']=time.monotonic()-began;report['performance_qualified']=False;save()
        return {k:report.get(k) for k in ('state','run_id','exit_code','cleanup_verified','gpu_cleanup_verified','elapsed_wall_seconds')}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group();g.add_argument('--prepare-only',action='store_true');g.add_argument('--execute',action='store_true');a=p.parse_args(argv)
    if a.execute:value=execute()
    elif a.prepare_only:
        freeze,_,e,pins=prepare();value={'state':'reviewed_metadata_ready_no_execution','plan_sha256':freeze['plan']['sha256'],'source_files':len(pins),'Python':e['python_executable']}
    else:value={'state':'inert','new_execution':False}
    print(json.dumps(value,ensure_ascii=False));return 0 if value.get('state') in ('inert','reviewed_metadata_ready_no_execution','worker_ended_pending_result_qualification','existing_attempt_preserved_no_duplicate') else 2
if __name__=='__main__':raise SystemExit(main())
