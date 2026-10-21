"""One explicit original7B Surface resident session; request quiescence is not terminal cleanup.

Default inert. Root admission is required before preload. Sequential confirmed
native9 brokers retain the same protected model; END/STOP/risk closes only ours.
"""
from __future__ import annotations
import argparse, base64, hashlib, json, os, shlex, sys, time, threading
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from uuid import UUID, uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mnc_harness import Surface_resident_contract_v1 as contract


QA=ROOT/'qa-output/Surface-original7B-resident-product-v1'
LOCAL=ROOT/'runtime/Surface-original7B-resident-product-v1'
ACTIVE=ROOT/'runtime/product-query-cancel-v1/active-query.json'
GUARD='mnc_harness/Surface_resident_guard_v4.py'
WORKER='qa-output/Surface-original7B-resident-product-v1/Surface-resident-worker-v2.py'
PROTOCOL='mnc_harness/Surface_resident_protocol_v1.py'
CONTRACT='mnc_harness/Surface_resident_contract_v1.py'
SURFACE_PARENT=('tools/run-lab-Surface-native9-query-v2.py','e85b410ab4179d583d3c99570d5dd934cc356e18310e6aab3466f7270d157a26')
GPU=contract.GPU
# Fixed original registered remote host role + physical GPU, never per-owner.
RESIDENCY=ROOT/'runtime/product-query-cancel-v1/residency/registered-Surface-lab-host-1015'/GPU/'resident.json'

def require(v,c):contract.require(v,c)
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def path(value):
    p=Path(value);p=p if p.is_absolute() else ROOT/p
    p=p.resolve();require(p.is_relative_to(ROOT),'workspace_only');return p
def read(value,pin=None,limit=16*1024**2):
    p=path(value);s=p.lstat()
    require(p.is_file() and not p.is_symlink() and s.st_nlink==1
        and not getattr(s,'st_file_attributes',0)&0x400 and 0<s.st_size<=limit,'local_regular_bounded')
    with p.open('rb') as f:
        raw=f.read(limit+1);require((s.st_ino,s.st_size,s.st_mtime_ns)==(os.fstat(f.fileno()).st_ino,os.fstat(f.fileno()).st_size,os.fstat(f.fileno()).st_mtime_ns),'local_FD')
    require((s.st_ino,s.st_size,s.st_mtime_ns)==(p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns)
        and len(raw)<=limit and (pin is None or sha(raw)==pin),'local_changed');return raw
def pin(p):
    raw=read(p);return {'path':str(path(p)),'sha256':sha(raw),'bytes':len(raw)}
def checked(ref):
    contract.ref(ref);raw=read(ref['path'],ref['sha256']);require(len(raw)==ref['bytes'],'pin_size');return json.loads(raw)
def load(name,digest,alias):
    raw=read(name,digest);m=ModuleType(alias);m.__file__=str(path(name));sys.modules[alias]=m
    exec(compile(raw,m.__file__,'exec'),m.__dict__);return m
def save(p,value,raw=None):
    p=path(p);p.parent.mkdir(parents=True,exist_ok=True);raw=encoded(value) if raw is None else raw
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(p)
def stop_requested():return (QA/'STOP').exists() or (LOCAL/'STOP').exists()
def exact_publish(sftp,name,value):
    # SFTP exclusive create never overwrites another publisher or immutable STOP.
    try:
        with sftp.file(name,'wx') as f:sftp.chmod(name,0o600);f.write(encoded(value))
    except OSError:
        with sftp.file(name,'rb') as f:raw=f.read(65537)
        require(len(raw)<=65536 and json.loads(raw)==value,'existing_control_changed')

def local_identity(v):return [v.st_dev,v.st_ino,v.st_mode,v.st_nlink,v.st_size,v.st_mtime_ns,v.st_ctime_ns,getattr(v,'st_file_attributes',0)]
def source_identities_current(e):
    return all(local_identity(Path(p).lstat())==expected and not Path(p).is_symlink() for p,expected in e['source_identities'].items())


def environment(freeze_path,owner):
    contract.uuid(owner);f=checked(pin(freeze_path))
    require(f.get('review_state')=='Root_reviewed_frozen' and f.get('Surface_original7B_resident_product_reviewed') is True
        and f.get('explicit_confirmed_Surface_requests_only') is True and f.get('automatic_retry') is False
        and f.get('automatic_restart') is False and f.get('maximum_encoder_forwards_per_request')==9
        and f.get('execution_gpu_uuid')==GPU,'Root_Surface_resident_authority')
    rows=f['source_pins'];sources={str(path(r['path'])):r for r in rows};require(len(sources)==len(rows),'unique_sources')
    for r in rows:require(pin(r['path'])==dict(r,path=str(path(r['path']))),'source_exact')
    def source(name):
        r=sources.get(str(path(name)));require(r is not None,'source_missing');return r['sha256']
    for p in (GUARD,WORKER,PROTOCOL,CONTRACT,__file__):source(p)
    surface=load(*SURFACE_PARENT,'_Surface_resident_original_bootstrap')
    broker=f['bootstrap_closed_Surface_broker'];require(f['query_broker']==broker,'bootstrap_only_broker')
    surface.configure(broker['path']);old=surface.environment(freeze_path)
    require(surface.same_ref(old['broker_pin'],broker),'bootstrap_exact')
    # Bootstrap's known closed input is NOT dispatched or counted as a new query.
    data={'schema_version':1,'purpose':contract.SCOPE,'session_id':owner,'Root_static_authorization':pin(freeze_path)}
    contract.validate_session(data)
    wrapper=load(GUARD,source(GUARD),'_Surface_resident_guard')
    g=wrapper.load_namespace(ROOT/surface.BASE[0],ROOT/GUARD,gpu_uuid=GPU)
    require(wrapper.WORKER_SHA256==source(WORKER),'worker_guard_pin')
    identities={str(path(r['path'])):local_identity(path(r['path']).stat()) for r in rows}
    surface.GPU=GPU;surface.QA=QA/owner;surface.LOCAL=LOCAL/owner
    return dict(old,source_identities=identities,surface=surface,g=g,w=load(WORKER,source(WORKER),'_Surface_resident_worker'),
        freeze=f,freeze_pin=pin(freeze_path),pin=source,data=data,sources=sources)

def prepare(freeze_path,owner):
    e=environment(freeze_path,owner);s=e['surface'];b=e['b'];g=e['g'];local=LOCAL/owner;qa=QA/owner
    require(not stop_requested(),'STOP_before_prepare');local.mkdir(parents=True,exist_ok=True);qa.mkdir(parents=True,exist_ok=True)
    save(local/'prepare-once.json',{'freeze':e['freeze_pin'],'session_id':e['data']['session_id']})
    require(not (local/'prepared.json').exists(),'existing_prepared')
    job=str(uuid4());cwd=s.REMOTE+'/'+job;client=sftp=None;started=time.monotonic()
    report={'state':'preparation_failed','job_id':job,'session_id':e['data']['session_id'],'freeze':e['freeze_pin'],
        'compute_started':False,'transferred_image_bytes':0,'ssh_connection_closed':False}
    try:
        client=b.connect();baseline=s.protected_snapshot(b,client);time.sleep(.5);s.protected_snapshot(b,client,baseline)
        require(b.remote_json(client,b.SETUP)['own_uid']==1015,'private_platform')
        lease=b.remote_json(client,s.LEASE_SCRIPT,{'registration':e['runtime']['registration'],
            'prior_runtime_receipt':e['runtime'],'prior_completed_report':{'path':cwd+'/prior-qualified-report.json','sha256':s.OLD_REPORT[1]},
            'critical':['torch/__init__.py','torch/version.py','transformers/__init__.py',
                'transformers/models/dinov3_vit/configuration_dinov3_vit.py','transformers/models/dinov3_vit/modeling_dinov3_vit.py',
                'numpy/__init__.py','PIL/__init__.py','safetensors/__init__.py']},timeout=90,limit=16*1024**2)
        policy=g.GuardPolicy(shared_authorized_ref='Root_Surface_original7B_native9_resident_product',
            mode='shared_training',reviewed_candidate_scope=contract.SCOPE,cpu_cores=4,memory_max_bytes=40*1024**3,
            host_memory_reserve_bytes=32*1024**3,gpu_budget_mib=20480,gpu_context_reserve_mib=1024,
            gpu_free_reserve_mib=8192,gpu_fraction=.42,lease_ttl_seconds=5,max_runtime_seconds=3600,poll_seconds=.1)
        manifest=json.loads(encoded(e['data']));contract.validate_session(manifest)
        profile={'schema_version':1,'purpose':contract.SCOPE,'session_id':manifest['session_id'],'gpu_uuid':GPU,
            'policy_sha256':policy.fingerprint,'worker_sha256':e['pin'](WORKER),'protocol_sha256':e['pin'](PROTOCOL),
            'maximum_model_forwards_per_request':9,'total_wall_limit_seconds':None,'assigned_CPU_affinity':[8,9,10,11],'Torch_threads':4,
            'new_optimizer_updates':0,'REF_CAL_forwards':0,'explicit_confirmed_requests_only':True,
            'retain_until_END_or_STOP':True,'private_memory_max_bytes':40*1024**3,'private_memory_high_bytes':40*1024**3,
            'manifest_sha256':sha(encoded(manifest))}
        docs={'lab_guard.py':read(GUARD,e['pin'](GUARD)),'frozen-training-guard.py':read(*s.BASE),
            'lab-dinov3-7b-train-v1.py':read(WORKER,e['pin'](WORKER)),'fixed-offline-loader.py':read(*s.LOADER),
            'asset-identity.py':read(*s.IDENTITY),'quiescence-protocol.py':read(PROTOCOL,e['pin'](PROTOCOL)),
            'warm-contract.py':read(CONTRACT,e['pin'](CONTRACT)),'warm-manifest.json':encoded(manifest),
            'query-contract.py':read(*s.CONTRACT),'final-head200.pt':read(*s.HEAD),'residual-head.py':read(*s.ARCH),
            'original-head-math.py':read(*s.HEAD_MATH),'prior-qualified-report.json':read(*s.OLD_REPORT),
            'runtime-identity-lease.json':encoded(lease),'asset-identity.json':encoded(e['reg']['asset_identity']),
            'quiescence-profile.json':encoded(profile)}
        docs['image-feature-request.json']=encoded({'schema_version':1,'purpose':contract.SCOPE,'job_id':job,
            'profile_sha256':sha(docs['quiescence-profile.json']),'manifest_sha256':sha(docs['warm-manifest.json']),
            'asset_identity_sha256':sha(docs['asset-identity.json'])})
        docs['training-approval.json']=encoded({'schema_version':1,'purpose':contract.SCOPE,'training_run_id':job,
            'chunk_index':0,'request_sha256':sha(docs['image-feature-request.json'])})
        files=[(cwd+'/'+name,sha(raw)) for name,raw in docs.items()]
        spec=g.JobSpec(job_id=job,approved_root=s.REMOTE,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_guard.py',
            guardian_sha256=e['pin'](GUARD),gpu_uuid=GPU,policy=policy,command=g.ReviewedCommand(
                python_executable=b.PYTHON,python_sha256=b.PYTHON_SHA,entrypoint=cwd+'/lab-dinov3-7b-train-v1.py',
                entrypoint_sha256=e['pin'](WORKER),arguments=(),readonly_file_pins=tuple(files),
                runtime_registration=g.LinuxRuntimeRegistration(**e['runtime']['registration']),training_scope=contract.SCOPE,
                training_approval_pin=(cwd+'/training-approval.json',sha(docs['training-approval.json'])),
                quiescence_profile_pin=(cwd+'/quiescence-profile.json',sha(docs['quiescence-profile.json'])),
                review_ref='Root_explicit_current_Surface_native9_broker_only',
                reviewed_allocator_ref='original7B20GiB_RAM40GiB_highmax_hostreserve32_others_first'))
        # Pure expression checks before any remote directory or payload creation.
        e['w'].read=lambda p,pin=None,limit=4*1024**2:docs[Path(p).name]
        e['w'].validate_profile(spec,guard=g);e['w'].validate_approval(spec,guard=g)
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        for name,raw in docs.items():
            with sftp.file(cwd+'/'+name,'wx') as f:sftp.chmod(cwd+'/'+name,0o600);f.write(raw)
        with sftp.file(cwd+'/spec.json','wx') as f:sftp.chmod(cwd+'/spec.json',0o600);f.write(encoded(asdict(spec)))
        s.protected_snapshot(b,client,baseline)
        report.update(state='prepared_no_compute',spec=asdict(spec),profile=profile,manifest=manifest)
    except BaseException as error:report.update(error_type=type(error).__name__,failure_code='warm_prepare_failed_preserved')
    finally:
        if sftp is not None:sftp.close()
        if client is not None:client.close()
        report.update(ssh_connection_closed=True,elapsed_seconds=time.monotonic()-started)
    receipt=save(local/'prepared.json',report);save(qa/(job+'-preparation.json'),report)
    return {'state':report['state'],'receipt':receipt,'compute_started':False}


READ_RESIDENT=r"""
import os,json,pathlib,stat,hashlib,base64,re
C=json.loads(c);root=pathlib.Path(C['cwd']);name=C['name'];p=root/name
allowed=name in {'warm-worker-ready.json','warm-session-ready-proof.json','image-feature-result.json'} or re.fullmatch(r'warm-request-(result|proof)-[0-9]{6,10}\.json',name) or re.fullmatch(r'warm-Surface-[0-9]{6,10}-map-0[0-8]\.json',name)
if os.getuid()!=1015 or p.parent!=root or not allowed:raise ValueError('Surface_resident_exact_read_path')
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
if not p.exists():print(json.dumps({'exists':False}))
else:
 s=p.lstat()
 if not stat.S_ISREG(s.st_mode) or s.st_uid!=1015 or s.st_nlink!=1 or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<=4*1024**2:raise ValueError('Surface_resident_read_identity')
 with p.open('rb') as f:
  if key(os.fstat(f.fileno()))!=key(s):raise ValueError('Surface_resident_FD_open')
  raw=f.read(4*1024**2+1)
  if key(os.fstat(f.fileno()))!=key(s) or key(p.lstat())!=key(s):raise ValueError('Surface_resident_FD_after')
 print(json.dumps({'exists':True,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'FD_before':key(s),'FD_after':key(s),'payload_base64':base64.b64encode(raw).decode()}))
"""

class SurfaceResidentSession:
    """One exact remote unit and SSH lease, fixed Surface9 request queue only."""
    def __init__(self,freeze,owner):
        from queue import Queue
        contract.uuid(owner);self.freeze=pin(freeze);self.owner=owner;self.local=LOCAL/owner;self.qa=QA/owner
        self.lock=threading.RLock();self.query_lock=threading.Lock();self.queue=Queue();self.stop_event=threading.Event();self.end_event=threading.Event();self.loaded=threading.Event();self.closed=threading.Event()
        self.phase='not_preloaded';self.thread=None;self.sequence=0;self.current=None;self.ready=None;self.terminal=None;self.claim=None
    def verify(self):
        require(pin(self.freeze['path'])==self.freeze,'static_authority_unchanged')
        if hasattr(self,'e'):require(source_identities_current(self.e),'resident_source_identity_changed')
        with self.lock:
            if self.claim is not None and self.phase!='closed':require(pin(RESIDENCY)==self.claim,'exact_host_GPU_residency_owner')
            if self.current is not None:require(pin(ACTIVE)==self.current['global_claim'],'exact_active_query_slot_during_remote_request')
    def status(self):
        self.verify()
        with self.lock:return {'owner_session_id':self.owner,'phase':self.phase,'ready':self.ready,'terminal':self.terminal,'sequence':self.sequence,'automatic_restart':False,'normal_request_is_resource_closure':False}
    def preload(self):
        with self.lock:
            require(self.phase=='not_preloaded','one_explicit_preload_no_restart');self.verify();self.phase='preparing'
            self.local.mkdir(parents=True,exist_ok=True);self.qa.mkdir(parents=True,exist_ok=True)
            save(self.local/'preload-once.json',{'authority':self.freeze,'owner':self.owner})
            self.claim=save(RESIDENCY,{'owner_session_id':self.owner,'server_PID':os.getpid(),'token':self.owner,'kind':'Surface_original7B_resident_session','source_authority':self.freeze,'host_role':'registered-Surface-lab-host-1015','gpu_uuid':GPU})
            self.thread=threading.Thread(target=self._run,name='ExactSurfaceResidentOwner',daemon=False);self.thread.start()
        while not self.loaded.is_set() and not self.closed.is_set():time.sleep(.05)
        require(self.loaded.is_set() and self.phase=='resident_idle','explicit_preload_failed_no_retry');return self.status()
    def submit(self,broker,query_freeze,cancelled):
        require(self.query_lock.acquire(False),'one_Surface_request_only')
        try:
            self.verify();require(self.phase=='resident_idle' and not self.stop_event.is_set() and not self.end_event.is_set(),'resident_not_qualified')
            # Original server-owned broker constructor/validator, unchanged native fullframe.
            old=load(*SURFACE_PARENT,'_Surface_resident_validate_one_broker');old.configure(broker['path'])
            f=checked(query_freeze);require(f['static_registration']==self.freeze and f['query_broker']==broker,'dynamic_data_bound_to_static_authority')
            pins={str(path(r['path'])):r for r in f['source_pins']}
            for name in ('request','inputs','cohort'):
                ref=old.checked(broker)[name];require(pins.get(str(path(ref['path'])))==ref,'broker_metadata_frozen')
            b=old.checked(broker);inputs=old.checked(b['inputs']);row=inputs['samples'][0]
            global_claim=pin(ACTIVE);owner=checked(global_claim)
            require(owner.get('owner_session_id')==self.owner and owner.get('kind')=='Surface_original7B_resident_query'
                and owner.get('source_authority')==self.freeze and owner.get('request_sha256')==b['request_sha256'],'exact_reserved_global_query_before_dispatch')
            require(pins.get(str(path(row['image_path'])))==pin(row['image_path']),'original_server_image_frozen')
            with self.lock:
                self.sequence+=1;seq=self.sequence
                request={'schema_version':1,'purpose':contract.SCOPE,'session_id':self.owner,'sequence':seq,
                    'request_id':b['session_id'],'broker':broker,'request_sha256':b['request_sha256'],'input':row}
                contract.validate_request(request,self.e['data'])
                item={'request':request,'freeze':query_freeze,'global_claim':global_claim,'cancelled':cancelled,'done':threading.Event(),'receipt':None,'error':None,'publication_attempted':False}
                self.current=item;self.queue.put(item)
            while not item['done'].wait(.05):
                if cancelled():self.cancel()
                self.verify()
                if self.closed.is_set():break
            require(item['receipt'] is not None and item['error'] is None and not cancelled(),'request_unqualified_or_cancelled')
            return item['receipt']
        finally:self.query_lock.release()
    def cancel(self):self.stop_event.set()
    def close(self):
        if self.phase=='not_preloaded':
            self.verify();self.qa.mkdir(parents=True,exist_ok=True)
            self.terminal=save(self.qa/'terminal.json',{'state':'closed_without_preload','owner_session_id':self.owner,'authority':self.freeze,'execution_attempted':False,'no_remote_worker_launched':True,'cleanup_verified':True,'source_post_verified':True,'ssh_connection_closed':True,'audits':[]})
            self.phase='closed';self.closed.set();return self.terminal
        # Explicit caller only. Normal quiescence and HTTP disconnect never call close.
        self.end_event.set()
        while not self.closed.wait(.1):pass
        if self.thread is not None:self.thread.join()
        return self.terminal
    def cancelled_closure(self):
        self.cancel()
        while not self.closed.wait(.1):pass
        if self.thread is not None:self.thread.join()
        require(self.terminal is not None,'cancel_terminal_missing');return self.terminal
    def _run(self):
        client=channel=sftp=None;lease_thread=None;lease_end=threading.Event();lease_errors=[];failure=None;resources=False;report={'state':'failed_preserved','owner_session_id':self.owner,'authority':self.freeze,'execution_attempted':False,'audits':[],'source_post_verified':False,'ssh_connection_closed':False,'cleanup_verified':False,'requests':[]}
        item=None;e=None
        try:
            pre=prepare(self.freeze['path'],self.owner);require(pre['state']=='prepared_no_compute','prepare_failed_no_retry')
            e=environment(self.freeze['path'],self.owner);self.e=e;s=e['surface'];b=e['b'];g=e['g'];prepared=checked(pre['receipt']);report['prepared']=pre['receipt']
            save(self.local/'execute-once.json',{'authority':self.freeze});specpath=self.local/'bound-spec.json';save(specpath,prepared['spec']);spec=g._load_spec(specpath);self.spec=spec
            folder=self.qa/spec.job_id;folder.mkdir(exist_ok=False);report.update(job_id=spec.job_id,spec=prepared['spec'])
            client=b.connect();s.protected_snapshot(b,client);sftp=client.open_sftp();channel=client.get_transport().open_session(timeout=10);channel.settimeout(2)
            launch=g.systemd_launch_arguments(spec,spec.cwd+'/spec.json');require(launch[0]=='/usr/bin/systemd-run' and '--unit='+spec.unit in launch,'exact_owned_unit');launch.insert(1,'--property=CPUAffinity=8 9 10 11')
            report['execution_attempted']=True;self.phase='loading'
            channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',*launch]))
            def maintain_lease():
                try:
                    while not lease_end.is_set() and not channel.exit_status_ready():
                        if self.stop_event.is_set() or stop_requested() or not source_identities_current(e):channel.shutdown_write();return
                        channel.sendall(b'lease\n');lease_end.wait(.3)
                except BaseException as error:lease_errors.append(type(error).__name__)
            lease_thread=threading.Thread(target=maintain_lease,name='ExactSurfaceSSHLease',daemon=True);lease_thread.start()
            def fetch(name,expected=None):
                v=b.remote_json(client,READ_RESIDENT,{'cwd':spec.cwd,'name':name},timeout=20,limit=8*1024**2)
                if not v['exists']:return None
                raw=base64.b64decode(v.pop('payload_base64'),validate=True);require(len(raw)==v['bytes'] and sha(raw)==v['sha256'] and v['FD_before']==v['FD_after'],'readback_FD_SHA')
                ref={'path':spec.cwd+'/'+name,'sha256':sha(raw),'bytes':len(raw)}
                if expected is not None:require(expected==ref,'producer_exact_pin')
                target=folder/name
                if target.exists():require(pin(target)['sha256']==ref['sha256'],'retained_readback_changed');localref=pin(target)
                else:localref=save(target,None,raw=raw)
                return {'local':localref,'remote':ref,'transfer':v,'value':json.loads(raw)}
            def stop_remote():exact_publish(sftp,spec.cwd+'/STOP',{'purpose':'exact_Surface_resident_STOP','session_id':self.owner,'job_id':spec.job_id})
            discarded=0;end_sent=False
            while not channel.exit_status_ready():
                self.verify();require(not lease_errors,'SSH_lease_failed')
                if self.stop_event.is_set() or stop_requested():stop_remote();failure='explicit_cancel_or_STOP';break
                if self.ready is None:
                    ready=fetch('warm-session-ready-proof.json')
                    if ready is not None:
                        from mnc_harness.Surface_resident_verifier_v1 import verify_session_ready
                        workerready=fetch('warm-worker-ready.json',ready['value']['worker_ready'])
                        verify_session_ready(ready['value'],workerready,prepared,e['data'])
                        self.ready={'guardian':ready,'worker':workerready};self.phase='resident_idle';self.loaded.set()
                if self.ready is not None and item is None and not self.end_event.is_set():
                    try:item=self.queue.get_nowait()
                    except Exception:item=None
                    if item is not None:
                        require(not item['cancelled'](),'cancel_before_publication');self.phase='query_running';op=json.loads(encoded(item['request']));seq=op['sequence']
                        target=spec.cwd+'/request-%06d-image.png'%seq;op['input']['image_path']=target;contract.validate_request(op,e['data'],cwd=spec.cwd)
                        s.protected_readback_snapshot(b,client);source=path(item['request']['input']['image_path']);before=source.stat();h=hashlib.sha256();sent=0
                        with source.open('rb') as src,sftp.file(target,'wx') as dst:
                            opened=os.fstat(src.fileno())
                            join=lambda v:(v.st_dev,v.st_ino,v.st_nlink,v.st_size,v.st_mtime_ns)
                            require(join(opened)==join(before),'server_image_opened_FD_matches_path')
                            sftp.chmod(target,0o600)
                            for block in iter(lambda:src.read(1024**2),b''):
                                require(not item['cancelled'](),'cancel_during_image_transfer');s.protected_readback_snapshot(b,client);h.update(block);sent+=len(block);dst.write(block)
                            require(local_identity(os.fstat(src.fileno()))==local_identity(opened),'server_image_FD_unchanged')
                        require(h.hexdigest()==op['input']['image_sha256'] and sent==before.st_size and local_identity(source.stat())==local_identity(before),'query_image_FD_SHA')
                        item['remote_request']=op;item['publication_attempted']=True
                        save(folder/('request-publication-attempt-%06d.json'%seq),{'request_id':op['request_id'],'sequence':seq,'query_freeze':item['freeze'],'actual_forwards':None})
                        exact_publish(sftp,spec.cwd+'/warm-dispatch-%06d.json'%seq,op)
                if item is not None:
                    require(not item['cancelled'](),'cancel_active_request');seq=item['request']['sequence'];proof=fetch('warm-request-proof-%06d.json'%seq)
                    if proof is not None:
                        result=fetch('warm-request-result-%06d.json'%seq,proof['value']['result']);contract.validate_result(result['value'],e['data'],item['remote_request'])
                        maps=[]
                        for row in result['value']['images']:maps.append(fetch(Path(row['patch_map']['path']).name,row['patch_map']))
                        require(not item['cancelled']() and not self.stop_event.is_set(),'cancel_before_qualified_readback');s.protected_readback_snapshot(b,client)
                        value={'state':'complete_Surface_resident_query_quiescent_not_terminal','purpose':contract.SCOPE,'owner_session_id':self.owner,'job_id':spec.job_id,'authority':self.freeze,'prepared':report['prepared'],'session_descriptor':e['data'],'request':item['request'],'remote_request':item['remote_request'],'query_freeze':item['freeze'],'result':result,'live_proof':proof,'maps':maps,'source_post_verified':True,'resource_cleanup_verified':False,'runtime_postexit_verified':None,'SSH_session_retained':True,'request_forward_count':9,'backbone_load_count':1,'qualified_at_local_monotonic':time.monotonic()}
                        receipt=save(folder/('qualified-query-%06d.json'%seq),value);item['receipt']=receipt;report['requests'].append(receipt)
                        with self.lock:
                            self.phase='resident_idle';finished=item;self.current=None;item=None;finished['done'].set()
                if self.end_event.is_set() and item is None and not end_sent:
                    exact_publish(sftp,spec.cwd+'/END_SESSION.json',{'purpose':'explicit_end_Surface_original7B_resident_session','session_id':self.owner,'job_id':spec.job_id,'manifest_sha256':prepared['profile']['manifest_sha256']});end_sent=True
                if channel.recv_ready():discarded+=len(channel.recv(65536))
                if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
                require(discarded<=2*1024**2,'bounded_guardian_output');time.sleep(.05)
            if channel.exit_status_ready():report['exit_code']=channel.recv_exit_status()
        except BaseException as error:
            failure=type(error).__name__;report['error_type']=failure
            try:
                if sftp is not None and hasattr(self,'spec'):exact_publish(sftp,self.spec.cwd+'/STOP',{'purpose':'exact_Surface_resident_failure_STOP','session_id':self.owner,'job_id':self.spec.job_id})
            except BaseException:report['STOP_publish_unverified']=True
        finally:
            if failure is not None and channel is not None:
                try:channel.shutdown_write()
                except BaseException:pass
            try:
                if not report['execution_attempted']:
                    report['cleanup_verified']=True;report['no_remote_worker_launched']=True;resources=True
                else:
                    require(client is not None and client.get_transport().is_active(),'connection_required_for_exact_postaudits')
                    for _ in range(2):
                        while True:
                            audit=b.remote_json(client,b.POST_AUDIT,b.audit_constants(spec),timeout=20,limit=4*1024**2)
                            if audit.get('unit_inactive')is True:break
                            time.sleep(.2)
                        snap=audit['snapshot'];snap=dict(snap,gpus=tuple(g.GpuState(**x) for x in snap['gpus']),gpu_processes=tuple(g.GpuProcess(**x) for x in snap['gpu_processes']))
                        cleanup=g.finalize_cleanup(audit['receipt'],unit_inactive=audit['unit_inactive'],cgroup_members=audit['cgroup_members'],gpu_processes=g.ResourceSnapshot(**snap).gpu_processes,gpu_telemetry_complete=snap['gpu_telemetry_complete'],guardian_identity_absent=audit['guardian_identity_absent'])
                        require(cleanup['cleanup_verified']is True and audit['source_pins_unchanged']is True and audit['proc_scan_complete']is True and audit['owned_cwd_processes']==[],'terminal_resources_unknown')
                        report['audits'].append(audit);time.sleep(.1)
                    report['cleanup_verified']=True;resources=True;report['original_runtime_postexit_flags']=[a['receipt'].get('training_runtime_postexit_verified') for a in report['audits']]
                    # No claim of runtime PASS for cancelled output; source/resource closure only.
                    report['state']='Surface_resident_terminal_resources_closed_original_runtime_flags_preserved'
            except BaseException as error:report['closure_error_type']=type(error).__name__
            lease_end.set()
            if lease_thread is not None:lease_thread.join(timeout=3);report['lease_thread_joined']=not lease_thread.is_alive()
            if sftp is not None:sftp.close()
            if channel is not None:channel.close()
            if client is not None:client.close()
            report['ssh_connection_closed']=True
            try:
                self.verify();report['source_post_verified']=True
            except BaseException:report['source_post_verified']=False
            try:
                if resources and report['source_post_verified']:
                    with self.lock:
                        require(pin(RESIDENCY)==self.claim,'exact_session_claim_retirement')
                        os.rename(RESIDENCY,self.qa/'common-session-claim-retired.json');self.phase='closed'
                else:self.phase='blocked_unverified_closure'
                self.terminal=save(self.qa/'terminal.json',report)
            except BaseException:
                self.phase='blocked_unverified_closure'
            finally:
                with self.lock:
                    finished=item;self.current=None;item=None
                    if finished is not None:finished['error']=failure or 'session_closed_before_result';finished['done'].set()
                while not self.queue.empty():
                    pending=self.queue.get_nowait();pending['error']='session_closed_before_dispatch';pending['done'].set()
                self.closed.set()
