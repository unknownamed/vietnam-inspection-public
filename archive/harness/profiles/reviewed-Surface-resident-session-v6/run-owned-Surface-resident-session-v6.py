"""Owned loopback8901 Surface resident API lifecycle. Never preloads or queries.

Normal queries retain the protected remote worker. Only session END/STOP/loss of
protection requests retirement; local Job cleanup waits for exact terminal proof.
Unknown ownership/closure keeps the local owner alive, not the remote compute
lease: the registered exclusive resident namespace STOP ends compute authority.
"""
from pathlib import Path
from types import ModuleType
from uuid import UUID
from urllib.request import Request,urlopen
import argparse,ctypes,datetime,hashlib,json,math,os,signal,stat,sys,time

ROOT=Path(__file__).resolve().parents[2]
SELF='profiles/reviewed-Surface-resident-session-v6/run-owned-Surface-resident-session-v6.py'
LAUNCHER='tools/run-Surface-resident-product-v1.py'
ALLOWED_LAUNCHERS={LAUNCHER:('ce06a58b72088003e86b00be0ea5a8baf8715f026f7b5be012be5097706fff0b',3568),'tools/run-Surface-resident-multi-roi-v2.py':('3380add1f59e1a513fde6438c0a56c54c9d8affe105e5664aa009107d78d3113',2469),'tools/run-Surface-resident-multi-roi-v3.py':('7396cc86f71f4524c3534f72f069d439f98eecfe90a1115089ee8cbfa3ba7b98', 2470),'tools/run-Surface-resident-multi-roi-v4.py':('21ef03cffcd884269aed343c0e4a205dd5ba1c38e5d5242e8bd21ee7bd3c93bf', 2470)}
BASE_PROPOSAL={'path':'qa-output/Surface-original7B-resident-product-v1/Root-resident-product-registration-proposal-v1.json','sha256':'63dc1b628da7625ecfb4938fdc8877f13c3d237696afbddcd12f17f776dc6d4a','bytes':46334}
HELPER='profiles/reviewed-product-session-v7/ownership_v1.py'
HELPER_SHA='e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7'
RUNNER='mnc_harness/process_runner.py'
RUNNER_SHA='320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'
ALLOWED_LAUNCHERS['tools/run-Surface-resident-multi-roi-v5.py']=('5d11eb24f3d6f54703c13ece08cc68bc06ed917ff5e33c420ec6191eebe88139', 2470)
ALLOWED_LAUNCHERS['tools/run-Surface-resident-multi-roi-v6.py']=('f9296c3c5a916c6b7e76d5fbf8023ef804b851bd317b4572a48604834f89585d', 2470)
PORT=8901
NAMESPACE='Surface-original7B-resident-product-v1'
GPU='GPU-00000000-0000-4000-8000-10eaa1d94080'
LOCAL=ROOT/'runtime'/NAMESPACE
QA=ROOT/'qa-output'/NAMESPACE
# All permanent owner observations below refer to fixed host/GPU residency, not query slot.
ACTIVE=ROOT/'runtime/product-query-cancel-v1/residency/registered-Surface-lab-host-1015'/GPU/'resident.json'
GLOBAL_ACTIVE=ROOT/'runtime/product-query-cancel-v1/active-query.json'
OUT=ROOT/'runtime/Surface-resident-owned-session-v1'


def require(v,code):
    if v is not True:raise ValueError('Surface_resident_owner_'+code)

def uuid(v):require(type(v)is str and str(UUID(v))==v,'canonical_UUID');return v

def path(v):
    p=Path(v);p=p if p.is_absolute()else ROOT/p
    require(p.resolve().is_relative_to(ROOT),'workspace_only')
    for q in (p,*p.parents):
        if q==ROOT.parent:break
        require(not q.is_symlink()and not(q.exists()and getattr(q.lstat(),'st_file_attributes',0)&0x400),'no_aliased_path')
    return p.resolve()

def identity(s):return(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,getattr(s,'st_file_attributes',0))

def raw(p):
    p=path(p);before=p.lstat();require(stat.S_ISREG(before.st_mode)and before.st_nlink==1 and 0<before.st_size<=16*1024**2,'bounded_regular')
    with p.open('rb')as f:
        first=os.fstat(f.fileno());join=lambda s:(s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns)
        require(join(first)==join(before),'opened_FD_path_join');data=f.read(16*1024**2+1)
        require(identity(first)==identity(os.fstat(f.fileno())),'FD_unchanged')
    require(identity(before)==identity(p.lstat())and len(data)==before.st_size,'path_unchanged');return data

def pin(p):
    p=path(p);data=raw(p);return {'path':str(p),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}

def checked(ref):
    require(type(ref)is dict and set(ref)=={'path','sha256','bytes'},'exact_3pin')
    data=raw(ref['path']);require(hashlib.sha256(data).hexdigest()==ref['sha256']and len(data)==ref['bytes'],'exact_pinned_data');return json.loads(data)

def save(p,v):
    p=path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf-8')as f:json.dump(v,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
    return pin(p)

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()

def same(a,b):return path(a['path'])==path(b['path'])and a['sha256']==b['sha256']and a['bytes']==b['bytes']

def available():
    class Memory(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong)for n in ('total','available','page_total','page_available','virtual_total','virtual_available','extended')]
    v=Memory();v.length=ctypes.sizeof(v);require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(v))),'local_available_RAM_observed');return v.available


def registration(filename,digest):
    own=pin(filename);require(own['sha256']==digest,'Root_owner_registration_SHA');r=checked(own)
    require(r.get('review_state')=='Root_reviewed_Surface_resident_API_owner_v1'and r.get('scope')=='surface-native9'and r.get('port')==PORT,'fixed_Root_Surface_owner_scope')
    owner=uuid(r['owner_session_id']);require(r.get('CPU_processors')==2 and r.get('private_Job_MiB')==8192,'same_CPU2_8GiB')
    require(r.get('automatic_preload')is False and r.get('automatic_query')is False and r.get('automatic_retry')is False and r.get('automatic_restart')is False and r.get('normal_wall_limit_seconds')is None and r.get('idle_reclamation')is False,'no_automatic_model_operations')
    require(r.get('exclusive_resident_namespace_stop_authorized')is True and r.get('exclusive_resident_namespace')==NAMESPACE and r.get('namespace_STOP_auto_remove')is False,'Root_exclusive_namespace_STOP_authority')
    authority=r['source_authority'];a=checked(authority)
    require(a.get('review_state')=='Root_reviewed_frozen'and a.get('Surface_original7B_resident_product_reviewed')is True and a.get('explicit_confirmed_Surface_requests_only')is True and a.get('execution_gpu_uuid')==GPU and a.get('maximum_encoder_forwards_per_request')==9,'reviewed_actual_resident_source_authority')
    store=path(r['data_dir']);require(store==path(a['data_dir'])and store.parent==ROOT/'runtime/dino7b-surface-location-api-v1'and str(UUID(store.name))==store.name,'same_registered_Surface_store')
    require(path(r['out_dir'])==OUT/owner and not(OUT/owner).exists(),'new_exact_owner_output')
    rows=r['source_pins'];pins={str(path(x['path'])):x for x in rows};apins={str(path(x['path'])):x for x in a['source_pins']}
    require(len(pins)==len(rows)and len(apins)==len(a['source_pins']),'unique_source_graph')
    for x in rows:require(same(pin(x['path']),x),'owner_source_pin')
    entry=r['launcher'];selected=str(path(entry['path']).relative_to(ROOT)).replace('\\','/')
    require(selected=='tools/run-Surface-resident-multi-roi-v6.py','exact_residency_split_entry_only')
    require(selected in ALLOWED_LAUNCHERS and (entry['sha256'],entry['bytes'])==ALLOWED_LAUNCHERS[selected]and same(pin(selected),entry),'one_of_two_exact_Surface_resident_CLI_pins')
    if selected!=LAUNCHER:
        require(a.get('resident_named_ROI_adapter_reviewed')is True and a.get('resident_ROI_scope')=='whole_image_analysis_mapped'and a.get('independent_region_inference')is False,'reviewed_named_ROI_wrapper_only')
    original=checked(BASE_PROPOSAL)
    for source in original['source_pins']:
        k=str(path(source['path']));require(k in apins and same(apins[k],source),'all_original_165_resident_source_pins_preserved')
    for name in (SELF,HELPER,RUNNER,LAUNCHER,selected):
        actual=pin(name);require(str(path(name))in pins and same(pins[str(path(name))],actual)and str(path(name))in apins and same(apins[str(path(name))],actual),'owner_sources_bound_into_manager_protection_monitor')
    require(set(pins)==set(apins)and all(same(pins[k],apins[k])for k in pins),'owner_and_manager_same_closed_source_graph')
    handoff=r['source_store_handoff'];h=checked(handoff)
    require(str(path(handoff['path']))in pins and same(pins[str(path(handoff['path']))],handoff),'store_handoff_source_bound_to_manager')
    require(h.get('review_state')=='Root_verified_same_store_writer_handoff_v1'and path(h['data_dir'])==store
        and h.get('previous_same_store_owner_list_complete')is True and h.get('new_owner_exclusive_writer')is True
        and h.get('unrelated_services_stop_authorized')is False,'Root_explicit_protected_same_store_handoff')
    require(type(h.get('previous_writer_owners'))is list and len(h['previous_writer_owners'])>=1,'actual_prior_same_store_owner_closures')
    for previous in h['previous_writer_owners']:
        old=checked(previous['registration']);completion=checked(previous['owned_completion'])
        require(path(old['data_dir'])==store and path(previous['owned_completion']['path'])==path(old['out_dir'])/'completion.json','only_exact_previous_same_store_owner')
        require(completion.get('owner_session_id',completion.get('session_id'))==uuid(previous['owner_session_id'])
            and completion.get('cleanup')=={'cleanup_verified':True,'remaining_processes':0}
            and completion.get('port_closed')is True and completion.get('source_post_verified')is True,'previous_owned_API_Job0_port0_sourcepost_before_new_writer')
    require(pin(HELPER)['sha256']==HELPER_SHA and pin(RUNNER)['sha256']==RUNNER_SHA,'exact_owned_helpers')
    require(not(QA/'STOP').exists()and not(LOCAL/'STOP').exists(),'namespace_STOP_preserved_requires_Root_resolution')
    for leftover in (LOCAL/owner,QA/owner):require(not leftover.exists(),'fresh_manager_owner_namespace')
    require(not ACTIVE.exists() and not GLOBAL_ACTIVE.exists(),'residency_or_query_claim_unresolved')
    return r,own,authority,pins,selected


def http(route,*,value=None):
    url='http://127.0.0.1:'+str(PORT)+route
    request=Request(url,data=None if value is None else json.dumps(value).encode(),headers={'Content-Type':'application/json'},method='GET'if value is None else 'POST')
    with urlopen(request,timeout=3)as response:
        require(response.geturl()==url and response.status==200,'exact_loopback_response');data=response.read(1024*1024+1)
    require(len(data)<=1024*1024,'bounded_control_response');return json.loads(data)


def manager_binding(owner,authority):
    prepared=LOCAL/owner/'prepared.json'
    if not prepared.exists():return None
    try:ref=pin(prepared);p=checked(ref)
    except json.JSONDecodeError:return None  # Initial xb producer publication is pending, never qualified.
    require(p['session_id']==owner and same(p['freeze'],authority),'actual_prepared_owner_authority')
    if p.get('state')!='prepared_no_compute':return {'prepared':ref,'execution_spec_available':False}
    s=p['spec'];jid=uuid(s['job_id'])
    require(p['job_id']==jid and s['own_uid']==1015 and s['cwd']=='/tmp/mnc-harness-1015/'+jid and s['gpu_uuid']==GPU,'same_exact_registered_remote_spec')
    a=checked(authority);source=next(x for x in a['source_pins']if path(x['path'])==ROOT/'mnc_harness/Surface_resident_guard_v4.py')
    require(s['guardian_sha256']==source['sha256']and s['guardian_path']==s['cwd']+'/lab_guard.py','actual_source_bound_guard')
    return {'prepared':ref,'execution_spec_available':True,'job_id':jid,'spec':s}


def terminal_closure(owner,authority,expected_prepared=None):
    file=QA/owner/'terminal.json'
    if not file.exists():return None
    try:ref=pin(file);t=checked(ref)
    except json.JSONDecodeError:return None  # A partially written terminal is not closure evidence.
    require(t['owner_session_id']==owner and same(t['authority'],authority),'terminal_same_registered_owner')
    require(t.get('cleanup_verified')is True and t.get('source_post_verified')is True and t.get('ssh_connection_closed')is True,'actual_terminal_source_resource_SSH')
    if t.get('execution_attempted')is False:
        require(t.get('no_remote_worker_launched')is True and t.get('audits')==[],'no_compute_does_not_invent_audits')
        return {'terminal':ref,'scope':'no_remote_execution_not_a_runtime_or_result_qualification','two_remote_resource_audits':False,'original_runtime_flags':[]}
    require(t.get('execution_attempted')is True,'execution_attempt_preserved')
    bound=manager_binding(owner,authority);require(bound is not None and bound['execution_spec_available']is True,'actual_prepared_required')
    if expected_prepared is not None:require(bound['prepared']==expected_prepared,'prepared_immutable_since_owner_observation')
    require(t['prepared']==bound['prepared']and t['job_id']==bound['job_id']and t['spec']==bound['spec'],'terminal_actual_prepared_spec')
    spec=bound['spec'];jid=bound['job_id'];unit='mnc-harness-'+jid+'.service';audits=t['audits'];require(len(audits)==2,'two_actual_resource_audits');previous=None
    for audit in audits:
        receipt=audit['receipt'];require(audit['unit_inactive']is True and audit['guardian_identity_absent']is True and audit['source_pins_unchanged']is True and audit['proc_scan_complete']is True and audit['cgroup_members']==[]and audit['owned_cwd_processes']==[],'empty_owned_unit_cgroup_cwd')
        require(receipt['job_id']==jid and receipt['unit']==unit and receipt['gpu_uuid']==GPU and receipt['guardian_sha256']==spec['guardian_sha256']and receipt['worker_cleanup_verified']is True and receipt['remaining_owned_gpu_processes']==0 and receipt.get('remaining_worker_processes')==0,'actual_cleanup_exact_job')
        keys={tuple(k)for k in receipt['owned_identity_keys']}
        for kind in ('worker','guardian'):
            i=receipt[kind];require(i['uid']==1015 and i['cwd']==spec['cwd']and i['pgid']==i['pid']and all(type(i[k])is int and i[k]>0 for k in ('pid','pgid','start_ticks'))and i['cgroup'].endswith('/'+unit)and(i['pid'],i['uid'],i['start_ticks'])in keys,'exact_UID_start_cwd_PGID_cgroup')
        require(receipt['worker']['pid']!=receipt['guardian']['pid']and receipt['worker']['cgroup']==receipt['guardian']['cgroup'],'distinct_same_unit_owners')
        snapshot=audit['snapshot'];require(snapshot['gpu_telemetry_complete']is True and any(g['uuid']==GPU for g in snapshot['gpus'])and not any((i['pid'],i['uid'],i['start_ticks'])in keys for i in snapshot['gpu_processes']),'two_exact_owned_GPU_absence')
        observed=audit['observed_monotonic'];require(type(observed)in(int,float)and math.isfinite(observed)and(previous is None or observed>previous),'two_ordered_observations');previous=observed
    return {'terminal':ref,'scope':'session_owned_resources_only_not_result_or_runtime_qualification','two_remote_resource_audits':True,'original_runtime_flags':[x['receipt'].get('training_runtime_postexit_verified')for x in audits]}


def publish_namespace_STOP(owner,authority,registration,*,listener,binding,common_claim,reason):
    # This path belongs only to the registered exclusive resident namespace.
    # It is deliberately not a global product STOP and is never auto-deleted.
    require(uuid(owner)==owner and listener is not None and listener['is_in_our_private_Job']is True,'exact_local_listener_observed_before_protective_STOP')
    if binding is not None:require(checked(binding['prepared'])['session_id']==owner,'prepared_owner_before_STOP')
    if common_claim is not None:
        value=checked(common_claim);require(value['owner_session_id']==owner and value['source_authority']==authority and value['kind']=='Surface_original7B_resident_session' and value['server_PID']==listener['pid'],'initial_exact_common_owner_evidence')
    value={'purpose':'Root_exclusive_Surface_resident_namespace_protection_STOP','owner_session_id':owner,'source_authority':authority,'owner_registration':registration,'original_listener_identity':listener,'prepared':None if binding is None else binding['prepared'],'initial_common_claim':common_claim,'reason_code':reason}
    QA.mkdir(parents=True,exist_ok=True);temp=QA/('STOP-'+owner+'-'+str(time.time_ns())+'.tmp');save(temp,value)
    try:
        os.rename(temp,QA/'STOP')  # Windows atomic no-replace; the published first file is retained.
        proof=pin(QA/'STOP')
    except FileExistsError:
        proof=pin(temp)  # Preserve our attempted cause without overwriting the existing STOP.
    require((QA/'STOP').exists(),'namespace_STOP_publication_observable')
    return proof


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('registration','registration-sha256'):p.add_argument('--'+name,required=True)
    mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--check',action='store_true');mode.add_argument('--launch',action='store_true');args=p.parse_args()
    r,reg,authority,pins,selected=registration(args.registration,args.registration_sha256);owner=r['owner_session_id'];out=path(r['out_dir'])
    if args.check:
        print(json.dumps({'state':'Surface_resident_owner_metadata_only_no_import_server_preload_query','port':PORT,'owner_session_id':owner,'source_authority':authority,'new_model_forwards':0,'SSH':0}));return
    require(os.name=='nt','Windows_private_Job_only');require(available()>=10*1024**3,'API8GiB_plus_local2GiB_reserve')
    helper=ModuleType('_Surface_resident_fixed_ownership');helper.__file__=str(ROOT/HELPER);exec(compile(raw(HELPER),helper.__file__,'exec'),helper.__dict__);helper.PORT=PORT
    sys.path.insert(0,str(ROOT));from mnc_harness.process_runner import _WindowsJob
    require(helper.closed()and not helper.listener_pids(),'do_not_replace_existing_8901_listener');out.mkdir(parents=True,exist_ok=False)
    fingerprints={k:identity(path(k).lstat())for k in pins};authority_identity=identity(path(authority['path']).lstat());reg_identity=identity(path(reg['path']).lstat())
    def sources(full=False):
        require(identity(path(reg['path']).lstat())==reg_identity and identity(path(authority['path']).lstat())==authority_identity,'source_authority_identity_changed')
        for k,expected in fingerprints.items():require(identity(path(k).lstat())==expected,'static_source_identity_changed')
        if full:
            require(pin(reg['path'])==reg and pin(authority['path'])==authority,'source_authority_SHA_changed')
            for k,v in pins.items():require(same(pin(k),v),'source_SHA_changed')
    job=_WindowsJob();resumed=False;closed=False;ready=False;reason=None;listener=None;binding=None;claim=None;claim_live_pin=None;stop_proof=None;closure=None;interrupted=[False];attention=False
    prior=signal.signal(signal.SIGINT,lambda *_:interrupted.__setitem__(0,True))
    cmd=[str(ROOT/'.venv/Scripts/python.exe'),'-B','-X','utf8',str(ROOT/selected),'--authority',authority['path'],'--authority-sha256',authority['sha256'],'--owner',owner,'--port',str(PORT)]
    result={'state':'failed_preserved','created_UTC':now(),'owner_registration':reg,'source_authority':authority,'owner_session_id':owner,'store':r['data_dir'],'host':'127.0.0.1','port':PORT,'command':cmd,'automatic_preload':False,'query_initiated_by_parent':False,'normal_wall_limit_seconds':None,'idle_reclamation':False}
    try:
        sources(full=True);job.start(cmd,dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2'),ROOT,8192)
        helper.bind_owned_CPU_two_processors(job);require(job.evidence['CPU_logical_processors']==2,'exact_CPU2');result['private_Job']=dict(job.evidence);save(out/'start.json',result);job.resume();resumed=True
        while not closed:
            try:
                sources()
                if interrupted[0]or(out/'STOP').exists():reason='STOP'
                elif(out/'END_UI_SESSION').exists()and reason is None:reason='END_UI_SESSION'
                listeners=helper.listener_pids()
                if listeners:
                    require(len(listeners)==1,'single_listener');current=helper.owned_listener_identity(job,next(iter(listeners)))
                    if listener is not None:require(all(current[k]==listener[k]for k in ('pid','owner_sid','process_created_filetime','executable','CPU_affinity_mask','launcher_pid','launcher_created_filetime')),'same_actual_listener_identity')
                    else:listener=current
                    if not ready:
                        warm=http('/_SurfaceResidentSession/'+owner+'/status');require(warm['owner_session_id']==owner,'registered_manager_owner');ready=True
                        save(out/'ready.json',{'state':'owned_Surface_resident_API_ready_model_not_preloaded_by_parent','owner_session_id':owner,'source_authority':authority,'listener_identity':listener,'store':r['data_dir'],'port':PORT,'initial_manager_phase':warm['phase'],'automatic_preload':False,'query_initiated_by_parent':False})
                current_binding=manager_binding(owner,authority)
                if binding is not None:require(current_binding==binding,'same_prepared_job_since_first_observation')
                if current_binding is not None:binding=current_binding
                retired_claim=QA/owner/'common-session-claim-retired.json'
                retired=False
                if claim_live_pin is not None and retired_claim.exists():
                    retired_ref=pin(retired_claim);retired=retired_ref['sha256']==claim_live_pin['sha256']and retired_ref['bytes']==claim_live_pin['bytes']
                    require(retired,'exact_archived_common_claim_before_terminal_publication')
                if ACTIVE.exists():
                    try:value=json.loads(raw(ACTIVE))
                    except json.JSONDecodeError:
                        require(claim is None,'previous_common_claim_became_partial');value={}
                    if value.get('owner_session_id')==owner:
                        require(value.get('source_authority')==authority and value.get('kind')=='Surface_original7B_resident_session'and value.get('host_role')=='registered-Surface-lab-host-1015'and value.get('gpu_uuid')==GPU and(listener is not None and value.get('server_PID')==listener['pid']),'exact_manager_common_claim_listener')
                        current_claim=pin(ACTIVE)
                        if claim is not None:require(claim_live_pin==current_claim,'same_permanent_session_claim')
                        else:
                            claim_live_pin=current_claim
                            # Retain the original observation independently of its later archive/removal.
                            # The session owner token is not an HTTP query token; omit it nonetheless.
                            claim=save(out/'initial-common-owner-observation.json',{k:value[k]for k in ('owner_session_id','server_PID','kind','source_authority')}|{'observed_live_pin':current_claim})
                    elif claim is not None and not retired:raise ValueError('Surface_resident_owner_common_claim_replaced')
                if claim is not None and not ACTIVE.exists()and not retired and not(QA/owner/'terminal.json').exists():raise ValueError('Surface_resident_owner_common_claim_lost_before_terminal')
                if job.poll()is not None and not listeners:reason='unexpected_server_exit'
                if reason is not None:
                    # STOP/protection failure must not leave compute authority alive while we wait.
                    if reason!='END_UI_SESSION'and stop_proof is None and listener is not None:
                        stop_proof=publish_namespace_STOP(owner,authority,reg,listener=listener,binding=binding,common_claim=claim,reason=reason);result['namespace_STOP_proof']=stop_proof
                    if listeners:
                        ack=http('/_SubmissionSession/'+owner+'/drain',value={});require(ack.get('session_id')==owner and ack.get('admission_closed')is True and type(ack.get('active_requests'))is int,'same_outer_drain_ACK')
                        result['drain']=ack
                        if reason!='END_UI_SESSION'and ack.get('cancel_controller_state')is not None:
                            row=ack['cancel_controller_state'];require(row['session_id']==owner,'same_current_owner')
                            active_request=LOCAL/owner/'active-request.json'
                            if active_request.exists():
                                tokenrow=json.loads(raw(active_request));require(tokenrow['owner']==owner and tokenrow['source_authority']==authority and uuid(tokenrow['token'])==tokenrow['token'],'exact_memory_only_request_token')
                                # Never persist the request token or the raw endpoint response.
                                http('/api/product-query/cancel',value={'token':tokenrow['token'],'inspection_id':row['inspection_id'],'revision':row['revision'],'session_id':owner})
                        closure=terminal_closure(owner,authority,None if binding is None else binding['prepared'])
                        if ack['active_requests']==0 and ack.get('query_controller_idle')is True and closure is not None and not(LOCAL/owner/'active-request.json').exists():
                            require(not GLOBAL_ACTIVE.exists() or checked(pin(GLOBAL_ACTIVE)).get('owner_session_id')!=owner,'own_global_query_claim_not_closed')
                            closed=True
                    elif listener is None and job.poll()is not None and not(LOCAL/owner/'preload-once.json').exists():
                        # Qualified source writes this permanent marker before any SSH/remote preparation.
                        require(not ACTIVE.exists(),'preload_not_started_and_no_unresolved_claim');closure={'scope':'API_exited_before_permanent_preload_marker','remote_audits_invented':False};closed=True
                    if closed:result['resident_session_closure']=closure
                time.sleep(.2)
            except BaseException as error:
                reason='protection_or_observation_failure'
                if not attention:
                    try:save(out/'attention.json',{'error_type':type(error).__name__,'own_namespace_STOP_required':True,'local_Job_cleanup_deferred_until_verified_session_closure':True})
                    except BaseException:pass
                    attention=True
                if stop_proof is None and listener is not None:
                    try:stop_proof=publish_namespace_STOP(owner,authority,reg,listener=listener,binding=binding,common_claim=claim,reason=reason);result['namespace_STOP_proof']=stop_proof
                    except BaseException:pass
                # Keep the private local owner alive; the existing exact remote guardian retires ours.
                time.sleep(.2)
    finally:
        if not resumed:closed=True;result['closure_scope']='suspended_child_never_dispatched'
        require(closed,'never_kill_unverified_active_remote_session')
        result['cleanup']=job.cleanup();limit=time.monotonic()+5
        while time.monotonic()<limit:
            if helper.closed()and not helper.listener_pids()and(not job.evidence or helper.original_pid_absent(job.evidence)):break
            time.sleep(.1)
        result['port_closed']=helper.closed()and not helper.listener_pids();result['original_PID_absent']=not job.evidence or helper.original_pid_absent(job.evidence)
        try:sources(full=True);result['source_post_verified']=True
        except BaseException:result['source_post_verified']=False
        result.update(ended_UTC=now(),stop_reason=reason)
        good=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0}and result['port_closed']and result['original_PID_absent']and result['source_post_verified']
        result['state']='complete_owned_Surface_resident_API_session_closed'if good and ready and reason=='END_UI_SESSION'else'failed_or_stopped_owned_Surface_resident_API_session_preserved'
        save(out/'completion.json',result);signal.signal(signal.SIGINT,prior)
    require(result['state']=='complete_owned_Surface_resident_API_session_closed','normal_completed_owned_API_session_required')

if __name__=='__main__':main()
