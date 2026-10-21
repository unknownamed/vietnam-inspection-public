"""Single resident private GPU Job, sequential fixed manifests; no retries or scheduler."""
from pathlib import Path
from threading import Event,Lock,RLock,Thread,current_thread
from uuid import uuid4
from types import ModuleType
import json,os,subprocess,time
from .team_amf_anmf_contract_v4 import ROOT,path,read,pin,save,require,fd,validate_component_seal
from .team_amf_anmf_runner_v2 import available,bind4
from .process_runner import _WindowsJob
from .team_amf_anmf_held_source_v1 import HeldSourceProof
WORKER='tools/team-amf-anmf-warm-worker-v8.py'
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

def publish_lease(p,value,*,deadline,check):
    """Only fixed authenticated mutable lease; old/candidate actual expiry bounds every IO attempt."""
    require(type(deadline)in(int,float),'actual_lease_publication_deadline')
    check();require(time.monotonic()<=deadline,'lease_publication_actual_deadline')
    p=path(p);p.parent.mkdir(parents=True,exist_ok=True);temp=p.with_name('.'+p.name+'.'+uuid4().hex+'.tmp')
    with temp.open('x',encoding='utf-8')as f:
        json.dump(value,f,sort_keys=True,allow_nan=False);f.flush();os.fsync(f.fileno())
    retry_deadline=min(time.monotonic()+.100,deadline)
    while True:
        check();require(time.monotonic()<=retry_deadline,'lease_publication_actual_deadline')
        try:os.replace(temp,p);break
        except PermissionError:
            remaining=retry_deadline-time.monotonic()
            if remaining<=0:raise
            time.sleep(min(.005,remaining))
    check();require(time.monotonic()<=deadline,'lease_publication_actual_deadline')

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
        self.preload_claim=None;self.last_quiescent=None;self.last_resource_verified_monotonic=None;self.last_source_verified_monotonic=None;self.asset_identities={}
        self.held_sources=None;self.source_qualification_ref=None;self.last_source_proof=None
        self._worker_resumed=False;self._monitor_stage='not_started';self._monitor_stage_started=None;self._wake_overshoot_seconds=None;self._collection_started=None;self._protection_durations={};self._candidate_observation=None;self._failure_predicate_code=None
        self.gpu_sampler=None;self.gpu_sampler_initialization_attempted=False;self.last_GPU_observation=None
    def _initialize_gpu_sampler(self):
        require(not self.gpu_sampler_initialization_attempted and self.gpu_sampler is None,'NVML_one_own_reference_no_retry')
        self.gpu_sampler_initialization_attempted=True
        config=self.registration.data['resident_GPU_sampler'];source=config['source']
        require(config['kind']=='fixed_Windows_NVML_read_only_v1'
            and path(source['path'])==ROOT/'mnc_harness/windows_nvml_snapshot_v1.py'
            and source['sha256']=='1427df383ef2a424a91dff4e00ab2a78708b6b2d07fed18c181011b4a7ba47e4'
            and source['bytes']==12681 and any(row==source for row in self.registration.data['source_pins']),
            'exact_reviewed_sampler_in_held_source_union')
        raw=read(source);module=ModuleType('_Team14_own_NVML_sampler');module.__file__=str(path(source['path']))
        exec(compile(raw,module.__file__,'exec'),module.__dict__)
        require(config['DLL']==module.DLL_PIN and config['timeout_seconds']==.5
            and config['memory_MiB_rounding']=='integer_floor_bytes_div_1048576'
            and config['changes_resource_thresholds_or_lease']is False,'fixed_NVML_DLL_and_unchanged_resource_contract')
        # Explicit initialization precedes the first resource-frame collection.
        # Its timestamps never replace GPU/old-source/lease observation times.
        self.gpu_sampler=module.WindowsNVMLSnapshot(self.registration.data['local_gpu_uuid'],dll_pin=config['DLL'])
    def _gpu_snapshot(self,uuid,timeout=.5):
        require(self.gpu_sampler is not None,'own_NVML_sampler_initialized_no_CLI_fallback')
        try:return self.gpu_sampler.gpu_snapshot(uuid,timeout=timeout)
        finally:self.last_GPU_observation=self.gpu_sampler.last_observation
    def _close_own_gpu_sampler(self):
        attempted=self.gpu_sampler_initialization_attempted
        if self.gpu_sampler is None:
            # A constructor can acquire an NVML reference and then fail both
            # initialization validation and its own cleanup before assignment.
            return {'closure_verified':not attempted,'initialization_attempted':attempted,
                'reference_not_created':not attempted,'constructor_cleanup_unknown':attempted}
        try:
            self.gpu_sampler.close()
            return {'closure_verified':True,'initialization_attempted':attempted,
                'own_reference_closed_and_DLL_post_SHA_verified':True}
        except BaseException as error:
            return {'closure_verified':False,'initialization_attempted':attempted,
                'error_type':type(error).__name__}
    def _release_preload_claim(self,state):
        if self.preload_claim is None:return
        value=json.loads(read(self.preload_claim))
        require(value['owner_session_id']==self.owner and value['warm_worker_id']==self.worker_id and value['kind']=='exact_owned_Team_model_preload','only_our_preload_claim')
        save(GLOBAL_CLAIMS/'retired'/(value['fingerprint']+'.json'),{'state':state,'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'query_forward_count':0,'normal_result_reusable':False})
        os.rename(path(self.preload_claim['path']),self.directory/'preload-active-claim-archived.json');self.preload_claim=None
    def status(self):
        with self.lock:
            ready=json.loads(read(self.ready_ref)) if self.ready_ref else None
            stamp=self._frame_stamp()
            age=None if stamp is None else time.monotonic()-stamp
            live=False
            if self.phase=='ready' and ready is not None and age is not None and 0<=age<=2.0 and not self.stop_monitor.is_set():
                try:live=self.job.poll() is None
                except BaseException:live=False
            return {'phase':self.phase,'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'model_ready':bool(live),'same_host_resource_frame_age_seconds':age,
                'ready':self.ready_ref,'loaded':None if ready is None else {k:ready[k] for k in ('backbone_load_count','head_load_count','model_bundle_load_count','GPU_allocated_bytes','GPU_reserved_bytes')},
                'last_completed_request':self.last_quiescent,'retirement':self.retirement_ref,'automatic_restart':False}
    def require_ready(self):
        require(self.status()['model_ready'] is True,'resident_model_not_ready_explicit_new_session_required')
    def _frame_stamp(self):
        stamps=(self.last_resource_verified_monotonic,self.last_source_verified_monotonic)
        return None if any(x is None for x in stamps)else min(stamps)
    def _stage(self,name):
        self._monitor_stage=name;self._monitor_stage_started=time.monotonic()
    def _monitor_observation(self):
        # Bounded private-handle/metadata booleans only; no token, raw frame, path or error text.
        now=time.monotonic();stamp=self._frame_stamp()
        observation={'oldest_frame_age_seconds':None if stamp is None else now-stamp,
            'stage_elapsed_seconds':None if self._monitor_stage_started is None else now-self._monitor_stage_started,
            'wake_overshoot_seconds':self._wake_overshoot_seconds,
            'collection_elapsed_seconds':None if self._collection_started is None else now-self._collection_started,
            'stage_durations_seconds':dict(self._protection_durations),
            'handover_candidate_ages_seconds':None if self._candidate_observation is None else {k:now-self._candidate_observation[k]for k in('resource_monotonic','source_monotonic')},
            'remaining_original_deadline_seconds':None if stamp is None else stamp+2.0-now,
            'failure_predicate_code':self._failure_predicate_code}
        observation['actual_GPU_collection']=self.last_GPU_observation
        try:
            observation['parent_private_Job_alive']=self.job is not None and self.job.poll()is None
            evidence={} if self.job is None else self.job.evidence
            recorded=getattr(self,'private_job',{})
            observation.update(owner_matches=bool(recorded and evidence.get('owner_sid')==recorded.get('owner_sid')),
                process_start_matches=bool(recorded and evidence.get('process_created_filetime')==recorded.get('process_created_filetime')),
                exact_owner_directory_matches=self.directory==ROOT/'runtime/team-AMF-ANMF-warm-workers-v3'/self.owner,
                STOP_event_set=self.stop_monitor.is_set(),STOP_file_exists=(self.directory/'STOP').exists())
        except BaseException as error:observation['observation_error_type']=type(error).__name__
        return observation
    def _record_protection_failure(self,error):
        code=error.args[0]if len(error.args)==1 and type(error.args[0])is str else None
        allowed={'exact_owned_STOP_or_retirement','exact_live_private_Job','exact_protected_owner_directory',
            'same_recorded_private_Job_identity','initial_suspended_Job_only_no_frame_invented',
            'actual_source_resource_frame_fresh','remaining_original_protection_deadline',
            'GPU_deadline_before_subprocess','resident_local_RAM_pressure_ours_first','resident_GPU_headroom_pressure_ours_first',
            'resident_registered_asset_identity_changed','complete_candidate_exact_fields','same_original_published_authority',
            'completed_candidate_actual_freshness','old_published_actual_freshness','lease_publication_actual_deadline'}
        self._failure_predicate_code=code if code in allowed else None
        self.monitor_failure={'stage':self._monitor_stage,'exception_type':type(error).__name__,'winerror':getattr(error,'winerror',None),'errno':getattr(error,'errno',None),'protection_observation':self._monitor_observation()}
    def _checkpoint(self,*,deadline=None,reserve=0.0,initial=False):
        # All timestamps are real sampled observation starts; never heartbeat a stale frame.
        now=time.monotonic()
        require(not self.stop_monitor.is_set() and not (self.directory/'STOP').exists(),'exact_owned_STOP_or_retirement')
        require(self.phase in ('preloading','ready') and self.job is not None and self.job.poll()is None,'exact_live_private_Job')
        require(self.directory==ROOT/'runtime/team-AMF-ANMF-warm-workers-v3'/self.owner,'exact_protected_owner_directory')
        keys=('pid','owner_sid','process_created_filetime','process_group','job_assigned_before_resume','breakaway_allowed')
        require(all(self.job.evidence[k]==self.private_job[k]for k in keys)
            and self.private_job['job_assigned_before_resume']is True and self.private_job['breakaway_allowed']is False,'same_recorded_private_Job_identity')
        if initial:
            require(not self._worker_resumed and self.phase=='preloading' and self._frame_stamp()is None
                and self.last_resource_verified_monotonic is None and self.last_source_verified_monotonic is None,'initial_suspended_Job_only_no_frame_invented')
        else:
            require(self._frame_stamp()is not None and all(0<=now-stamp<=2.0-reserve for stamp in
                (self.last_resource_verified_monotonic,self.last_source_verified_monotonic)),'actual_source_resource_frame_fresh')
        if deadline is not None:require(now+reserve<=deadline,'remaining_original_protection_deadline')
        return now
    def _sample_protection(self,*,initial=False):
        started=time.monotonic();self._collection_started=started;self._protection_durations={}
        self._candidate_observation=None;self._failure_predicate_code=None
        old_stamp=self._frame_stamp();deadline=started+2.0 if initial else old_stamp+2.0
        def gate(stage):
            self._stage(stage);return self._checkpoint(deadline=deadline,initial=initial)
        ram_stamp=gate('resource_RAM_before')
        try:require(available()>=2*1024**3,'resident_local_RAM_pressure_ours_first')
        finally:self._protection_durations['RAM']=time.monotonic()-ram_stamp
        gate('resource_RAM_after');gpu_stamp=gate('resource_GPU_before')
        timeout=min(.5,deadline-gpu_stamp);require(timeout>0,'GPU_deadline_before_subprocess')
        try:gpu=self._gpu_snapshot(self.registration.data['local_gpu_uuid'],timeout=timeout)
        finally:self._protection_durations['GPU']=time.monotonic()-gpu_stamp
        gate('resource_GPU_after');require(gpu['free_MiB']>3072,'resident_GPU_headroom_pressure_ours_first')
        asset_stamp=gate('asset_identity_before')
        try:
            for p,sig in self.asset_identities.items():
                gate('asset_identity_read_before');require(fd(path(p).stat())==sig,'resident_registered_asset_identity_changed');gate('asset_identity_read_after')
        finally:self._protection_durations['asset_FD']=time.monotonic()-asset_stamp
        source_stamp=gate('source_verification_before')
        try:
            require(self.held_sources is not None,'complete_held_source_proof_before_worker_resume')
            self.last_source_proof=self.held_sources.check(checkpoint=lambda:self._checkpoint(deadline=deadline,initial=initial))
            self.last_source_proof['effective_source_stage_started_monotonic']=source_stamp
        finally:self._protection_durations['source_verification']=time.monotonic()-source_stamp
        gate('source_verification_after')
        # Locals are complete observations, never active authority before successful publication.
        candidate={'resource_monotonic':min(ram_stamp,gpu_stamp,asset_stamp),
            'source_monotonic':source_stamp,'old_published_monotonic':old_stamp}
        self._candidate_observation=candidate
        self._handover_checkpoint(candidate,initial=initial)
        return candidate
    def _handover_checkpoint(self,candidate,*,initial=False):
        now=self._checkpoint(initial=initial)
        require(type(candidate)is dict and set(candidate)=={'resource_monotonic','source_monotonic','old_published_monotonic'},'complete_candidate_exact_fields')
        require(candidate['old_published_monotonic']==self._frame_stamp(),'same_original_published_authority')
        require(all(type(candidate[k])in(int,float)and 0<=now-candidate[k]<=2.0
            for k in('resource_monotonic','source_monotonic')),'completed_candidate_actual_freshness')
        if not initial:require(candidate['old_published_monotonic']is not None and 0<=now-candidate['old_published_monotonic']<=2.0,'old_published_actual_freshness')
        return now
    def _lease(self,candidate,*,initial=False):
        with self.lock:
            self._stage('lease_publish_before');self._handover_checkpoint(candidate,initial=initial)
            stamp=min(candidate['resource_monotonic'],candidate['source_monotonic'])
            old=candidate['old_published_monotonic'];deadline=stamp+2.0 if initial else min(old+2.0,stamp+2.0)
            publish_started=time.monotonic()
            try:
                publish_lease(self.directory/'lease.json',{'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'lease_token':self.lease_token,'monotonic':stamp},
                    deadline=deadline,check=lambda:self._handover_checkpoint(candidate,initial=initial))
                self._stage('lease_publish_after');self._handover_checkpoint(candidate,initial=initial)
                # Commit only after worker-visible publication and final original/candidate qualification.
                self.last_resource_verified_monotonic=candidate['resource_monotonic']
                self.last_source_verified_monotonic=candidate['source_monotonic']
            finally:self._protection_durations['publication']=time.monotonic()-publish_started
    def preload(self):
        with self.lock:
            require(not self.preload_attempted and self.phase=='not_preloaded','single_preload_attempt_no_automatic_restart');self.preload_attempted=True
            self.directory.mkdir(parents=True,exist_ok=False)
            fingerprint='Team-warm-preload-'+self.worker_id
            self.preload_claim=save(GLOBAL_CLAIMS/'active-query.json',{'kind':'exact_owned_Team_model_preload','owner_session_id':self.owner,'warm_worker_id':self.worker_id,'server_PID':os.getpid(),'token':self.worker_id,'fingerprint':fingerprint})
            try:
                self.registration.verify(assets=True)
                self.held_sources=HeldSourceProof.qualify(self.registration)
                self.source_qualification_ref=save(self.directory/'held-source-qualification.json',self.held_sources.qualification())
                require(os.name=='nt' and available()>=10*1024**3,'Windows_8GiB_plus_2GiB_reserve')
                refs=[self.registration.data['backbone']]+[self.registration.data['parts'][p][k] for p in ('AMF','ANMF') for k in ('head','calibration')]
                self.asset_identities={r['path']:fd(path(r['path']).stat()) for r in refs}
                self._initialize_gpu_sampler()
                save(self.directory/'NVML-initialization.json',{'owner_session_id':self.owner,'warm_worker_id':self.worker_id,
                    'sampler':self.registration.data['resident_GPU_sampler'],'initialization':self.gpu_sampler.initialization,
                    'initialization_is_not_resource_frame':True})
                gpu=self._gpu_snapshot(self.registration.data['local_gpu_uuid']);require(gpu['free_MiB']>3072,'GPU_preload_3GiB_headroom')
                startup=save(self.directory/'startup.json',{'project_root':str(ROOT),'owner_session_id':self.owner,'warm_worker_id':self.worker_id,'lease_token':self.lease_token,'registration':self.registration.ref,'API_owner_PID':os.getpid(),'GPU_before':gpu,'model_load_budget':1})
                self.job=_WindowsJob();self.phase='preloading'
                runtime=validate_typed_runtime(self.registration.data,ROOT);executable=runtime['base_python']
                env=dict(os.environ,CUDA_VISIBLE_DEVICES=self.registration.data['local_gpu_uuid'],PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',HF_HUB_OFFLINE='1',XFORMERS_DISABLED='1')
                self.job.start([str(executable),*runtime['flags'],str(ROOT/WORKER),'--startup',startup['path'],'--startup-sha256',startup['sha256']],env,self.directory,8192)
                bind4(self.job);self.private_job=dict(self.job.evidence);save(self.directory/'owned-start.json',{'startup':startup,'private_job':self.private_job,'registration':self.registration.ref,'warm_worker_id':self.worker_id,'owner_session_id':self.owner})
                require(available()>=2*1024**3,'pre_resume_RAM_reserve')
                candidate=self._sample_protection(initial=True);self._lease(candidate,initial=True);self.job.resume();self._worker_resumed=True
                self.monitor=Thread(target=self._monitor,name='TeamWarmExactOwnedLease',daemon=True);self.monitor.start()
            except BaseException as error:
                self._record_protection_failure(error);self.retire('preload_failed_no_retry');raise
        return self.status()
    def _monitor(self):
        try:
            while not self.stop_monitor.is_set():
                self._stage('monitor_owner_before');self._checkpoint()
                completed=self._sample_protection();self._lease(completed)
                with self.lock:
                    candidate=self.directory/'ready.json'
                    if self.ready_ref is None and candidate.exists():
                        self._stage('ready_receipt_read_before');self._checkpoint()
                        ref=pin(candidate);r=json.loads(read(ref));require(r['state']=='warm_model_and_head_loaded_quiescent' and r['registration']==self.registration.ref and r['owner_session_id']==self.owner and r['warm_worker_id']==self.worker_id and r['worker_PID']==self.private_job['pid'] and r['source_post_verified'] is True and r['model_loaded'] is True and r['backbone_load_count']==r['head_load_count']==r['model_bundle_load_count']==1 and r['forward_attempts']==r['forward_completed']==0 and r['GPU_allocated_bytes']>0,'actual_model_ready_not_process_count')
                        require(type(r.get('type_head_load_count'))is int and r['type_head_load_count']==1
                            and all(type(r.get(key))is int and r[key]==0 for key in('type_component_attempts','type_component_completed','type_requests_completed')),'actual_separate_numeric_type_head_load_once')
                        self._stage('ready_receipt_read_after');self._checkpoint();self.ready_ref=ref
                with self.lock:
                    if self.phase=='preloading' and self.ready_ref is not None:
                        self._stage('preload_claim_archive_before');self._checkpoint()
                        self._release_preload_claim('model_loaded_quiescent_resident_not_GPU_retired')
                        self._stage('preload_claim_archive_after');self._checkpoint();self.phase='ready'
                self._stage('monitor_wait_before');self._checkpoint(reserve=.2)
                wait_started=time.monotonic();self.stop_monitor.wait(.2)
                self._wake_overshoot_seconds=max(0.0,time.monotonic()-wait_started-.2)
                if self.stop_monitor.is_set():return
                self._stage('monitor_wait_after');self._checkpoint()
        except BaseException as error:
            self._record_protection_failure(error)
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
        result.update(held_source_qualification=self.source_qualification_ref,last_live_source_proof=self.last_source_proof)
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
            result['worker_resource_closure_verified']=bool(closed)
        except BaseException as error:result['error_type']=type(error).__name__
        finally:
            # Retiring/STOP checkpoints block publication; wait for a different
            # monitor caller before releasing only our source handles.
            if self.monitor is not None and current_thread() is not self.monitor and self.monitor.ident is not None:
                self.monitor.join()
            # Overall closure remains false until monitor join and own NVML
            # closure are known; worker Job0 alone does not release any claim.
            result['own_NVML_closure']=self._close_own_gpu_sampler()
            closed=(result.get('worker_resource_closure_verified')is True
                and result.get('source_post_verified')is True
                and result['own_NVML_closure']['closure_verified']is True)
            if self.held_sources is not None:
                if closed:
                    try:result['held_source_handle_release']=self.held_sources.release_after_worker_closed(True)
                    except BaseException as error:
                        result['held_source_release_error_type']=type(error).__name__
                        closed=False
                else:result['held_source_handles_retained_worker_closure_unknown']=True
            if closed:
                try:self._release_preload_claim('preload_failed_or_cancelled_resources_closed_no_reuse')
                except BaseException as error:
                    result['preload_claim_release_error_type']=type(error).__name__;closed=False
            result['resource_closure_verified']=bool(closed)
            if closed:result['state']='complete_owned_warm_worker_retired_resources_closed'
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
                    component=validate_component_seal(worker.get('component_type_assessment'),registration=self.registration,
                        manifest_ref=manifest_ref,manifest=m,worker=worker,sequence=seq,sealed=sealed)
                    self.registration.verify();read(manifest_ref);read(m['image'],64*1024**2);require(not stop_event.is_set(),'cancel_before_publish')
                    with self.lock:
                        self.require_ready();self.last_quiescent=qref
                        result.update(state='complete_owned_team_warm_query_quiescent_worker_retained',query_completion_verified=True,source_post_verified=True,warm_worker_retained=True,actual_backbone_forwards=1,closed_worker_result=sealed['result'],semantic_map=pin(directory/'semantic-map.png'),quiescent=qref,model_load_delta=0,component_type_assessment_sha256=worker['component_type_assessment_sha256'],type_model_calls=component['actual_type_model_calls'],type_head_load_count=1)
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
