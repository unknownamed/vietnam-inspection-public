"""Single resident private GPU Job, sequential fixed manifests; no retries or scheduler."""
from pathlib import Path
from threading import Event,Lock,RLock,Thread,current_thread
from uuid import uuid4
import json,os,subprocess,time
from .team_amf_anmf_contract_v3 import ROOT,path,read,pin,save,require,fd
from .team_amf_anmf_runner_v2 import available,gpu_snapshot,bind4
from .process_runner import _WindowsJob
WORKER='tools/team-amf-anmf-warm-worker-v6.py'
GLOBAL_CLAIMS=ROOT/'runtime/product-query-cancel-v1'

def own_gpu_absent(pid):
    """Same read-only PID observation, but unknown PID text never becomes absence."""
    p=subprocess.run(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True,timeout=10,creationflags=0x08000000)
    require(len(p.stdout)<65536,'bounded_GPU_process_observation');ids=[]
    for value in p.stdout.splitlines():
        value=value.strip()
        if not value or value=='No running processes found':continue
        require(value.isdigit(),'GPU_ownership_observation_known');ids.append(int(value))
    return {'observed_UTC':time.time(),'own_worker_PID':pid,'own_PID_absent':pid not in ids,'signals_sent':0,'observation_known':True}

def publish(p,value,replace=False):
    """Whole small IPC frame publication; immutable requests never replace an old slot."""
    p=path(p);p.parent.mkdir(parents=True,exist_ok=True);temp=p.with_name('.'+p.name+'.'+uuid4().hex+'.tmp')
    with temp.open('x',encoding='utf-8') as f:json.dump(value,f,sort_keys=True,allow_nan=False);f.flush();os.fsync(f.fileno())
    if replace:
        # Only the tiny mutable lease uses replacement. Retain its original timestamp.
        deadline=time.monotonic()+.100
        while True:
            try:os.replace(temp,p);break
            except PermissionError:
                remaining=deadline-time.monotonic()
                if remaining<=0:raise
                time.sleep(min(.005,remaining))
    else:os.rename(temp,p)

def validate_typed_runtime(registration,root):
    """Only this bundled base executable may be read outside the project root."""
    from pathlib import Path
    import hashlib,os,sys
    root=Path(root).resolve();environment=root/'runtime/environments/patchcore-cuda-cp312-v1'
    runtime=registration.get('typed_runtime')
    require(type(runtime) is dict and set(runtime)=={'kind','base_python','pyvenv_cfg','site_packages','flags'},'typed_runtime_exact_fields')
    require(runtime['kind']=='fixed_bundled_base_python_registered_GPUvenv_site_v1' and runtime['flags']==['-I','-B','-S'],'typed_runtime_fixed_kind_flags')
    def exact_path(value,expected):
        p=Path(value)
        require(p.is_absolute() and '..' not in p.parts and p==p.absolute() and p.resolve()==expected.resolve(),'typed_runtime_exact_path')
        for item in (p,*p.parents):require(not item.is_symlink() and not item.is_junction(),'typed_runtime_no_path_alias')
        return p
    def checked(ref,expected,limit):
        require(type(ref) is dict and set(ref)=={'path','sha256','bytes'} and type(ref['bytes']) is int,'typed_runtime_exact_3pin')
        p=exact_path(ref['path'],expected);before=p.stat()
        require(p.is_file() and before.st_nlink==1 and 0<before.st_size==ref['bytes']<=limit,'typed_runtime_bounded_regular_file')
        with p.open('rb') as handle:
            first=os.fstat(handle.fileno());raw=handle.read(limit+1);last=os.fstat(handle.fileno())
        after=p.stat()
        def signature(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink,getattr(s,'st_file_attributes',0))
        require(signature(before)==signature(after) and signature(first)==signature(last)
            and signature(before)[:4]+signature(before)[5:]==signature(first)[:4]+signature(first)[5:]
            and len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],'typed_runtime_FD_SHA_unchanged')
        return p,raw
    cfg,cfgraw=checked(runtime['pyvenv_cfg'],environment/'pyvenv.cfg',16384)
    require(any(row==runtime['pyvenv_cfg'] for row in registration['source_pins']),'typed_cfg_registered_source_pin')
    fields={}
    for line in cfgraw.decode('utf-8-sig').splitlines():
        if '=' in line:
            key,value=line.split('=',1);key=key.strip();require(key not in fields,'typed_cfg_unique_keys');fields[key]=value.strip()
    require(fields['include-system-site-packages']=='false','typed_no_system_site_packages')
    actual_base=Path(sys._base_executable).resolve();home=Path(fields['home'])
    require(home.is_absolute() and (home/'python.exe').resolve()==actual_base,'typed_cfg_home_equals_current_bundled_base')
    base,_=checked(runtime['base_python'],actual_base,1024*1024)
    checked(registration['python_executable'],environment/'Scripts/python.exe',1024*1024)
    site=exact_path(runtime['site_packages'],environment/'Lib/site-packages')
    require(site.is_dir(),'typed_fixed_GPU_site_exists')
    return {'base_python':base,'site_packages':site,'flags':['-I','-B','-S']}

class WarmWorker:
    def __init__(self,registration,owner_session_id):
        self.registration=registration;self.owner=owner_session_id;self.worker_id=str(uuid4());self.lease_token=uuid4().hex
        self.directory=ROOT/'runtime/team-AMF-ANMF-warm-workers-v3'/self.owner
        self.lock=RLock();self.query_lock=Lock();self.stop_monitor=Event();self.retirement_done=Event()
        self.job=None;self.monitor=None;self.phase='not_preloaded';self.sequence=0;self.ready_ref=None;self.retirement_ref=None;self.preload_attempted=False;self.monitor_failure=None
        self.preload_claim=None;self.last_quiescent=None;self.last_resource_verified_monotonic=None;self.asset_identities={}
    def _release_preload_claim(self,state):
        if self.preload_claim is None:return
        value=json.loads(read(self.preload_claim))
        require(value['owner_session_id']==self.owner and value['warm_worker_id']==self.worker_id and value['kind']=='exact_owned_Team_model_preload','only_our_preload_claim')
        save(GLOBAL_CLAIMS/'retired'/(value['fingerprint']+'.json'),{'state':state,'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'query_forward_count':0,'normal_result_reusable':False})
        os.rename(path(self.preload_claim['path']),self.directory/'preload-active-claim-archived.json');self.preload_claim=None
    def status(self):
        with self.lock:
            ready=json.loads(read(self.ready_ref)) if self.ready_ref else None
            age=None if self.last_resource_verified_monotonic is None else time.monotonic()-self.last_resource_verified_monotonic
            live=False
            if self.phase=='ready' and ready is not None and age is not None and 0<=age<=2.0 and not self.stop_monitor.is_set():
                try:live=self.job.poll() is None
                except BaseException:live=False
            return {'phase':self.phase,'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'model_ready':bool(live),'same_host_resource_frame_age_seconds':age,
                'ready':self.ready_ref,'loaded':None if ready is None else {k:ready[k] for k in ('backbone_load_count','head_load_count','model_bundle_load_count','GPU_allocated_bytes','GPU_reserved_bytes')},
                'last_completed_request':self.last_quiescent,'retirement':self.retirement_ref,'automatic_restart':False}
    def require_ready(self):
        require(self.status()['model_ready'] is True,'resident_model_not_ready_explicit_new_session_required')
    def _lease(self):
        publish(self.directory/'lease.json',{'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'lease_token':self.lease_token,'monotonic':time.monotonic()},True)
    def preload(self):
        with self.lock:
            require(not self.preload_attempted and self.phase=='not_preloaded','single_preload_attempt_no_automatic_restart');self.preload_attempted=True
            self.directory.mkdir(parents=True,exist_ok=False)
            fingerprint='Team-warm-preload-'+self.worker_id
            self.preload_claim=save(GLOBAL_CLAIMS/'active-query.json',{'kind':'exact_owned_Team_model_preload','owner_session_id':self.owner,'warm_worker_id':self.worker_id,'server_PID':os.getpid(),'token':self.worker_id,'fingerprint':fingerprint})
            try:
                self.registration.verify(assets=True);require(os.name=='nt' and available()>=10*1024**3,'Windows_8GiB_plus_2GiB_reserve')
                refs=[self.registration.data['backbone']]+[self.registration.data['parts'][p][k] for p in ('AMF','ANMF') for k in ('head','calibration')]
                self.asset_identities={r['path']:fd(path(r['path']).stat()) for r in refs}
                gpu=gpu_snapshot(self.registration.data['local_gpu_uuid']);require(gpu['free_MiB']>3072,'GPU_preload_3GiB_headroom')
                startup=save(self.directory/'startup.json',{'project_root':str(ROOT),'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'lease_token':self.lease_token,'registration':self.registration.ref,'API_owner_PID':os.getpid(),'GPU_before':gpu,'model_load_budget':1})
                self._lease();self.job=_WindowsJob();self.phase='preloading'
                runtime=validate_typed_runtime(self.registration.data,ROOT);executable=runtime['base_python']
                env=dict(os.environ,CUDA_VISIBLE_DEVICES=self.registration.data['local_gpu_uuid'],PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',HF_HUB_OFFLINE='1',XFORMERS_DISABLED='1')
                self.job.start([str(executable),*runtime['flags'],str(ROOT/WORKER),'--startup',startup['path'],'--startup-sha256',startup['sha256']],env,self.directory,8192)
                bind4(self.job);self.private_job=dict(self.job.evidence);save(self.directory/'owned-start.json',{'startup':startup,'private_job':self.private_job,'registration':self.registration.ref,'warm_worker_id':self.worker_id,'owner_session_id':self.owner})
                require(available()>=2*1024**3,'pre_resume_RAM_reserve');self.job.resume()
                self.monitor=Thread(target=self._monitor,name='TeamWarmExactOwnedLease',daemon=True);self.monitor.start()
            except BaseException:
                self.retire('preload_failed_no_retry');raise
        return self.status()
    def _monitor(self):
        last_resource=0;stage='monitor_enter'
        try:
            while not self.stop_monitor.is_set():
                stage='lease_publish';self._lease()
                with self.lock:
                    if self.phase not in ('preloading','ready'):return
                    stage='owner_liveness';require(self.job.poll() is None,'resident_worker_alive')
                    candidate=self.directory/'ready.json'
                    if self.ready_ref is None and candidate.exists():
                        stage='ready_receipt_read';ref=pin(candidate);r=json.loads(read(ref));require(r['state']=='warm_model_and_head_loaded_quiescent' and r['registration']==self.registration.ref and r['owner_session_id']==self.owner and r['warm_worker_id']==self.worker_id and r['worker_PID']==self.private_job['pid'] and r['source_post_verified'] is True and r['model_loaded'] is True and r['backbone_load_count']==r['head_load_count']==r['model_bundle_load_count']==1 and r['forward_attempts']==r['forward_completed']==0 and r['GPU_allocated_bytes']>0,'actual_model_ready_not_process_count')
                        self.ready_ref=ref
                if time.monotonic()-last_resource>=1:
                    stage='resource_RAM';require(available()>=2*1024**3,'resident_local_RAM_pressure_ours_first')
                    stage='resource_GPU';gpu=gpu_snapshot(self.registration.data['local_gpu_uuid']);require(gpu['free_MiB']>3072,'resident_GPU_headroom_pressure_ours_first')
                    stage='asset_identity'
                    for p,sig in self.asset_identities.items():require(fd(path(p).stat())==sig,'resident_registered_asset_identity_changed')
                    stage='source_verification';self.registration.verify();last_resource=time.monotonic()
                    with self.lock:
                        self.last_resource_verified_monotonic=last_resource
                        if self.phase=='preloading' and self.ready_ref is not None:
                            stage='preload_claim_archive';self._release_preload_claim('model_loaded_quiescent_resident_not_GPU_retired');self.phase='ready'
                stage='monitor_wait';self.stop_monitor.wait(.2)
        except BaseException as error:
            self.monitor_failure={'stage':stage,'exception_type':type(error).__name__,'winerror':getattr(error,'winerror',None),'errno':getattr(error,'errno',None)}
            self.retire('monitor_'+type(error).__name__)
    def retire(self,reason):
        with self.lock:
            if self.retirement_ref is not None:
                existing=self.retirement_ref;owner=False
            elif self.phase=='retiring':existing=None;owner=False
            else:
                self.phase='retiring';self.stop_monitor.set();owner=True;existing=None
        if not owner:
            if current_thread() is self.monitor:return existing
            self.retirement_done.wait();existing=self.retirement_ref
            if self.monitor is not None:self.monitor.join()
            return existing
        result={'state':'failed_warm_worker_retirement_preserved','registration':self.registration.ref,'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'reason':reason,'monitor_failure':self.monitor_failure,'source_post_verified':False,'resource_closure_verified':False,'normal_query_completion_is_not_retirement':True,'automatic_restart':False}
        try:
            try:
                self.directory.mkdir(parents=True,exist_ok=True)
                if not (self.directory/'STOP').exists():save(self.directory/'STOP',{'purpose':'exact_warm_worker_retirement','warm_worker_id':self.worker_id})
            except BaseException as error:result['STOP_publish_error_type']=type(error).__name__
            if self.job is not None:
                result['private_job']=dict(self.job.evidence);result['cleanup']=self.job.cleanup()
            else:result.update(no_process_created=True,cleanup={'cleanup_verified':True,'remaining_processes':0})
            if result.get('private_job'):
                pid=result['private_job']['pid'];result['GPU_cleanup_observations']=[own_gpu_absent(pid)];time.sleep(.1);result['GPU_cleanup_observations'].append(own_gpu_absent(pid))
            validate_typed_runtime(self.registration.data,ROOT);self.registration.verify(assets=True);result['source_post_verified']=True
            closed=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0} and (result.get('no_process_created') is True or len(result.get('GPU_cleanup_observations',[]))==2 and all(r['own_PID_absent'] is True for r in result['GPU_cleanup_observations']))
            result['resource_closure_verified']=bool(closed)
            if closed:
                self._release_preload_claim('preload_failed_or_cancelled_resources_closed_no_reuse')
                result['state']='complete_owned_warm_worker_retired_resources_closed'
        except BaseException as error:result['error_type']=type(error).__name__
        finally:
            try:self.retirement_ref=save(self.directory/'retirement.json',result)
            finally:
                with self.lock:self.phase='retired' if result['resource_closure_verified'] else 'blocked_retirement_unverified'
                self.retirement_done.set()
        if self.monitor is not None and current_thread() is not self.monitor:self.monitor.join()
        return self.retirement_ref
    def run(self,manifest_ref,stop_event):
        require(self.query_lock.acquire(False),'one_resident_request_at_a_time')
        m=json.loads(read(manifest_ref));directory=path(manifest_ref['path']).parent;started=time.monotonic()
        result={'state':'failed_warm_query_preserved','registration':self.registration.ref,'manifest':manifest_ref,'warm_worker_id':self.worker_id,'source_post_verified':False,'query_completion_verified':False,'resource_closure_verified':False,'actual_backbone_forwards':None,'warm_worker_retained':False,'publication_attempted':False,'new_optimizer_updates':0,'REF_CAL_forwards':0}
        if hasattr(self,'private_job'):result['private_job']=self.private_job
        try:
            self.require_ready();require(not stop_event.is_set(),'STOP_before_warm_request')
            require(directory.parent==ROOT/'runtime/team-AMF-ANMF-warm-queries-v3'/self.owner and m['registration']==self.registration.ref and m['owner_session_id']==self.owner and m['warm_worker_id']==self.worker_id,'exact_registered_manifest_owner_worker')
            self.registration.verify();read(m['image'],64*1024**2)
            with self.lock:
                self.require_ready();self.sequence+=1;seq=self.sequence
                result.update(publication_attempted=True,sequence=seq,private_job=self.private_job,warm_ready=self.ready_ref)
                publish(self.directory/'requests'/('%08d.json'%seq),{'sequence':seq,'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'manifest':manifest_ref})
            while True:
                if stop_event.is_set():raise ValueError('exact_owned_active_query_cancel')
                with self.lock:
                    require(self.phase=='ready','resident_retired_or_unobservable')
                    require(self.job.poll() is None,'resident_process_alive')
                q=directory/'warm-quiescent.json'
                if q.exists():
                    qref=pin(q);sealed=json.loads(read(qref));worker=json.loads(read(sealed['result']))
                    require(sealed['state']=='complete_request_worker_quiescent_retained' and sealed['warm_worker_id']==self.worker_id and sealed['worker_PID']==self.private_job['pid'] and sealed['sequence']==seq and sealed['manifest_sha256']==manifest_ref['sha256'] and sealed['source_post_verified'] is True and sealed['request_forward_delta']==1 and sealed['model_load_delta']==0,'same_warm_request_quiescent_seal')
                    require(worker['state']=='complete_original_team_image_semantic_query' and worker['actual_backbone_forwards']==1 and worker['warm_worker_id']==self.worker_id and worker['warm_sequence']==seq and worker['load_counts_before']==worker['load_counts_after']=={'backbone_load_count':1,'head_load_count':1,'model_bundle_load_count':1},'single_forward_zero_model_reload')
                    self.registration.verify();read(manifest_ref);read(m['image'],64*1024**2);require(not stop_event.is_set(),'cancel_before_publish')
                    with self.lock:
                        self.require_ready();self.last_quiescent=qref
                        result.update(state='complete_owned_team_warm_query_quiescent_worker_retained',query_completion_verified=True,source_post_verified=True,warm_worker_retained=True,actual_backbone_forwards=1,closed_worker_result=sealed['result'],semantic_map=pin(directory/'semantic-map.png'),quiescent=qref,model_load_delta=0)
                    break
                time.sleep(.05)
        except BaseException as error:
            result['error_type']=type(error).__name__;ref=self.retire('active_query_cancel' if stop_event.is_set() else 'query_failure_no_retry')
            closed=json.loads(read(ref)) if ref else {};result.update(warm_retirement=ref,resource_closure_verified=closed.get('resource_closure_verified') is True,source_post_verified=closed.get('source_post_verified') is True,cancelled_result_eligible_for_reuse=False,result_promoted=False)
            if result['resource_closure_verified'] and stop_event.is_set():result['state']='cancelled_owned_team_warm_resources_closed_discard_only'
            if result['publication_attempted'] is False:result['actual_backbone_forwards']=0
        finally:
            result['elapsed_seconds']=time.monotonic()-started
            try:save(directory/'owned-completion.json',result)
            finally:self.query_lock.release()
        return result,pin(directory/'owned-completion.json')
