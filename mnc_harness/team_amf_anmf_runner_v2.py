"""One fresh local private Job; no remote process/transport or retry."""
from pathlib import Path
import ctypes,json,os,subprocess,time
from .team_amf_anmf_contract_v2 import ROOT,path,read,pin,save,require
from .process_runner import _WindowsJob

WORKER='tools/team-amf-anmf-query-worker-v2.py'

def available():
    class M(ctypes.Structure):_fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','available','totalpage','availpage','virtual','availvirtual','extended')]
    m=M();m.length=ctypes.sizeof(m);require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))),'local_RAM_read');return m.available

def gpu_snapshot(uuid):
    p=subprocess.run(['nvidia-smi','--query-gpu=uuid,memory.free,memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True,timeout=10,creationflags=0x08000000)
    require(len(p.stdout)<8192,'bounded_GPU_snapshot')
    rows=[[v.strip() for v in line.split(',')] for line in p.stdout.strip().splitlines()]
    selected=[r for r in rows if r[0]==uuid];require(len(selected)==1,'exact_local_GPU_UUID')
    row=selected[0];return {'uuid':row[0],'free_MiB':int(row[1]),'used_MiB':int(row[2]),'utilization_percent':int(row[3])}

def own_gpu_absent(pid):
    p=subprocess.run(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True,timeout=10,creationflags=0x08000000)
    require(len(p.stdout)<65536,'bounded_GPU_process_observation')
    ids=[]
    for row in p.stdout.splitlines():
        row=row.strip()
        if not row or row in ('[N/A]','No running processes found'):continue
        require(row.isdigit(),'GPU_ownership_observation_known');ids.append(int(row))
    return {'observed_UTC':time.time(),'own_worker_PID':pid,'own_PID_absent':pid not in ids,'signals_sent':0}

def bind4(job):
    k=job.api.kernel;k.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)];k.GetProcessAffinityMask.restype=ctypes.c_int;k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t];k.SetProcessAffinityMask.restype=ctypes.c_int
    a=ctypes.c_size_t();s=ctypes.c_size_t();require(bool(k.GetProcessAffinityMask(job.process,ctypes.byref(a),ctypes.byref(s))),'own_affinity_read')
    # A CPU2 API process can launch this separately bounded CPU4 child; no foreign affinity changes.
    bits=[1<<i for i in range(64) if s.value&(1<<i)];require(len(bits)>=4,'four_CPU_available');mask=sum(bits[:4])
    require(bool(k.SetProcessAffinityMask(job.process,mask)) and bool(k.GetProcessAffinityMask(job.process,ctypes.byref(a),ctypes.byref(s))) and a.value==mask,'own_CPU4_readback')
    job.evidence.update(CPU_affinity_mask=mask,CPU_logical_processors=4,private_job_memory_MiB=8192)

def run(registration,manifest_ref,stop_event):
    require(os.name=='nt','Windows_private_Job_required');registration.verify(assets=True)
    manifest=json.loads(read(manifest_ref));directory=path(manifest_ref['path']).parent
    require(directory.is_relative_to(ROOT/'runtime/team-AMF-ANMF-manual-queries-v2') and manifest['registration']==registration.ref,'own_query_directory')
    require(directory.parent==ROOT/'runtime/team-AMF-ANMF-manual-queries-v2'/manifest['owner_session_id'],'exact_service_owner_query_parent')
    result={'state':'failed_preserved_not_performance_zero','registration':registration.ref,'manifest':manifest_ref,'normal_wall_limit':None,'new_optimizer_updates':0,'REF_CAL_forwards':0,'actual_backbone_forwards':None,'source_post_verified':False,'cleanup_verified':False}
    job=_WindowsJob();started=time.monotonic();resumed=False;creation_invoked=False
    try:
        require(not stop_event.is_set() and not (directory/'STOP').exists(),'STOP_before_resource_or_model')
        result['admission_RAM_bytes']=available();require(result['admission_RAM_bytes']>=10*1024**3,'local_8GiB_job_plus_2GiB_reserve')
        result['GPU_before']=gpu_snapshot(registration.data['local_gpu_uuid']);require(result['GPU_before']['free_MiB']>3072,'local_GPU_3GiB_headroom')
        registration.verify(assets=True);require(not stop_event.is_set(),'STOP_before_job')
        executable=path(registration.data['python_executable']['path']);read(registration.data['python_executable'])
        env=dict(os.environ,CUDA_VISIBLE_DEVICES=registration.data['local_gpu_uuid'],PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',HF_HUB_OFFLINE='1',XFORMERS_DISABLED='1')
        creation_invoked=True
        job.start([str(executable),'-I','-B',str(ROOT/WORKER),'--manifest',str(path(manifest_ref['path'])),'--manifest-sha256',manifest_ref['sha256']],env,directory,8192)
        bind4(job);result['private_job']=dict(job.evidence);result['cwd']=str(directory);save(directory/'owned-start.json',result)
        require(not stop_event.is_set() and available()>=2*1024**3,'pre_resume_STOP_or_RAM');job.resume();resumed=True
        while job.poll() is None:
            if stop_event.is_set() or (directory/'STOP').exists():
                if not (directory/'STOP').exists():save(directory/'STOP',{'purpose':'exact_owned_query_cancel'})
                result['cancel_requested']=True;break
            if available()<2*1024**3:raise ValueError('team_product_our_local_RAM_pressure_stop_first')
            time.sleep(.05)
        result['exit_code']=job.poll()
    except BaseException as e:
        result.update(error_type=type(e).__name__,error_code=str(e)[:180] if isinstance(e,ValueError) else None)
    finally:
        try:result['cleanup']=job.cleanup();result['cleanup_verified']=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
        except BaseException as e:result['cleanup_error_type']=type(e).__name__
        result['job_resumed']=resumed;result['forward_attempt_marker_present']=(directory/'forward-attempt-v1.json').exists()
        if not resumed:result['actual_backbone_forwards']=0
        try:
            registration.verify(assets=True);read(manifest_ref);read(manifest['image'],64*1024**2);result['source_post_verified']=True
        except BaseException as e:result['source_post_error_type']=type(e).__name__
        if result.get('private_job') and result['cleanup_verified']:
            try:
                result['GPU_cleanup_observations']=[own_gpu_absent(result['private_job']['pid'])];time.sleep(.1);result['GPU_cleanup_observations'].append(own_gpu_absent(result['private_job']['pid']))
            except BaseException as e:result['GPU_cleanup_error_type']=type(e).__name__
        elif not result.get('private_job'):
            result['no_process_created']=not creation_invoked
        closed=result['cleanup_verified'] and result['source_post_verified'] and (result.get('no_process_created') is True or len(result.get('GPU_cleanup_observations',[]))==2 and all(x['own_PID_absent'] for x in result['GPU_cleanup_observations']))
        worker=directory/'result.json'
        if closed and result.get('exit_code')==0 and not stop_event.is_set() and worker.exists():
            try:
                w=json.loads(read(pin(worker)));require(w['state']=='complete_original_team_image_semantic_query' and w['source_post_verified'] is True and w['actual_backbone_forwards']==1,'closed_worker')
                result.update(state='complete_owned_team_query_resources_closed',actual_backbone_forwards=1,closed_worker_result=pin(worker),semantic_map=pin(directory/'semantic-map.png'))
            except BaseException as e:result['closed_worker_error_type']=type(e).__name__
        elif closed and stop_event.is_set():
            result.update(state='cancelled_owned_team_resources_closed_discard_only',cancelled_result_eligible_for_reuse=False,result_promoted=False)
        result['resource_closure_verified']=bool(closed);result['elapsed_seconds']=time.monotonic()-started
        save(directory/'owned-completion.json',result)
    return result,pin(directory/'owned-completion.json')
