"""Fixed Team-only loopback8895 session owner. Never initiates an inspection."""
from pathlib import Path
from types import ModuleType
from uuid import UUID
import argparse,hashlib,json,os,signal,sys,time
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[2]
SELF='profiles/reviewed-team-AMF-ANMF-session-v1/run-owned-team-session-v1.py'
LAUNCHER='tools/run-team-amf-anmf-product-v1.py'
HELPER='profiles/reviewed-product-session-v7/ownership_v1.py'
HELPER_SHA='e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7'
RUNNER='mnc_harness/process_runner.py'
RUNNER_SHA='320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'
PORT=8895

def require(ok,code):
    if ok is not True:raise ValueError('Team_owned_session_'+code)
def pin(p):
    p=Path(p);p=p if p.is_absolute() else ROOT/p;b=p.read_bytes();return {'path':str(p.resolve()),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
def now():
    from datetime import datetime,timezone
    return datetime.now(timezone.utc).isoformat()
def save(p,value):
    with p.open('x',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
def canonical_uuid(value):require(str(UUID(value))==value,'canonical_UUID');return value
def post(route,value=None):
    url='http://127.0.0.1:8895'+route
    request=Request(url,data=json.dumps(value or {}).encode(),headers={'Content-Type':'application/json'},method='POST')
    with urlopen(request,timeout=3) as response:
        require(response.geturl()==url and response.status==200,'exact_loopback_response');raw=response.read(65537)
    require(len(raw)<=65536,'bounded_loopback_metadata');return json.loads(raw)

def query_closures(registration,store,owner_sid=None):
    """Only this registration and store, at most three query directories; no payload reads."""
    sys.path.insert(0,str(ROOT))
    from mnc_harness.team_amf_anmf_contract_v1 import read as read_pin,pin as checked_pin,path
    base=ROOT/'runtime/team-AMF-ANMF-product-v1';values={};pending=[]
    if not base.exists():return values,pending
    entries=list(base.iterdir());require(len(entries)<=128,'bounded_Team_query_namespace')
    for directory in entries:
        if not directory.is_dir():continue
        canonical_uuid(directory.name);require(not directory.is_symlink() and not directory.is_junction(),'query_directory_no_alias')
        manifest=directory/'manifest.json'
        if not manifest.exists():continue
        mref=checked_pin(manifest);m=json.loads(read_pin(mref))
        if m.get('registration')!=registration:continue
        request=json.loads(read_pin(m['operator_request']));image=path(m['image']['path'])
        if not image.is_relative_to(store/'images'):continue
        require(image==store/'images'/(request['inspection_id']+'.png') and m['image']['sha256']==request['image']['image_sha256'],'query_exact_store_photo')
        p=directory/'owned-completion.json'
        if not p.exists():pending.append(directory.name);continue
        ref=checked_pin(p);r=json.loads(read_pin(ref))
        require(r['registration']==registration and r['manifest']==mref,'same_actual_producer')
        good=(r.get('resource_closure_verified') is True and r.get('cleanup')=={'cleanup_verified':True,'remaining_processes':0} and r.get('source_post_verified') is True)
        identity=r.get('private_job')
        if identity:
            good=good and identity.get('job_assigned_before_resume') is True and identity.get('breakaway_allowed') is False and (owner_sid is None or identity['owner_sid']==owner_sid)
            audits=r.get('GPU_cleanup_observations',[])
            good=good and len(audits)==2 and all(a['own_PID_absent'] is True and a['own_worker_PID']==identity['pid'] and a['signals_sent']==0 for a in audits)
        else:good=good and r.get('no_process_created') is True and r.get('job_resumed') is False
        if not good:pending.append(directory.name);continue
        values[directory.name]={'completion':ref,'state':r['state'],'actual_backbone_forwards':r.get('actual_backbone_forwards'),'forward_attempt_marker_present':r.get('forward_attempt_marker_present'),'source_post_verified':True,'cleanup_verified':True,'cancelled_output_reusable':False if r['state']!='complete_owned_team_query_resources_closed' else None}
    require(len(values)+len(pending)<=3,'fixed_functional_three_query_budget')
    return values,pending

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('registration','registration-sha256','source-sha256','store-id','session-id'):parser.add_argument('--'+name,required=True)
    mode=parser.add_mutually_exclusive_group(required=True);mode.add_argument('--check',action='store_true');mode.add_argument('--launch',action='store_true');a=parser.parse_args()
    require(pin(SELF)['sha256']==a.source_sha256,'reviewed_owner_source_SHA')
    require(pin(HELPER)['sha256']==HELPER_SHA and pin(RUNNER)['sha256']==RUNNER_SHA,'preserved_owned_helpers')
    store=ROOT/'runtime/team-AMF-ANMF-product-api-v1'/canonical_uuid(a.store_id);sid=canonical_uuid(a.session_id)
    owned=ModuleType('_fixed_Team_session_ownership');owned.__file__=str(ROOT/HELPER);exec(compile((ROOT/HELPER).read_bytes(),owned.__file__,'exec'),owned.__dict__);owned.PORT=PORT
    sys.path.insert(0,str(ROOT))
    from mnc_harness.team_amf_anmf_contract_v1 import Registration,read as read_pin
    from mnc_harness.team_amf_anmf_runner_v1 import available
    from mnc_harness.process_runner import _WindowsJob
    registration=pin(a.registration);require(registration['sha256']==a.registration_sha256,'Root_registration_SHA');reg=Registration(registration)
    expected_sources={SELF:pin(SELF),HELPER:pin(HELPER),RUNNER:pin(RUNNER),LAUNCHER:pin(LAUNCHER)}
    require(any(Path(r['path']).resolve()==(ROOT/LAUNCHER).resolve() and r['sha256']==expected_sources[LAUNCHER]['sha256'] for r in reg.data['source_pins']),'exact_fixed_Team_entry')
    def sources():
        require(pin(a.registration)==registration,'registration_unchanged');reg.verify()
        for n,row in expected_sources.items():require(pin(n)==row,'owned_session_source_unchanged')
    sources()
    require(not (ROOT/'runtime/product-query-cancel-v1/active-query.json').exists(),'unresolved_common_query_claim')
    if a.check:
        print(json.dumps({'state':'Team_owned_metadata_checked_no_store_server_query','registration':registration,'owned_source':expected_sources[SELF],'store':str(store),'session_id':sid,'host':'127.0.0.1','port':PORT,'model_forwards':0}));return
    require(not store.exists(),'new_independent_store_UUID_required')
    require(os.name=='nt' and owned.closed() and not owned.listener_pids(),'Windows_free_loopback8895')
    require(available()>=10*1024**3,'API_8GiB_cap_plus_2GiB_reserve')
    out=ROOT/'qa-output/team-AMF-ANMF-owned-session-v1'/sid;out.mkdir(parents=True,exist_ok=False)
    job=_WindowsJob();resumed=False;closed=False;ready=False;reason=None;interrupted=[False]
    prior=signal.signal(signal.SIGINT,lambda *_:interrupted.__setitem__(0,True))
    result={'state':'failed_preserved','created_UTC':now(),'registration':registration,'source_pins':list(expected_sources.values()),'session_id':sid,'scope':'team-amf-anmf','host':'127.0.0.1','port':PORT,'store':str(store),'normal_wall_limit':None,'query_initiated_by_parent':False}
    cmd=[str(ROOT/'.venv/Scripts/python.exe'),'-B','-X','utf8',str(ROOT/LAUNCHER),'--registration',registration['path'],'--registration-sha256',registration['sha256'],'--data-dir',str(store),'--session-id',sid,'--port','8895','--launch']
    result['command']=cmd;attention=False
    try:
        sources();job.start(cmd,dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2'),ROOT,8192)
        owned.bind_owned_CPU_two_processors(job);require(job.evidence['CPU_logical_processors']==2,'exact_API_CPU2')
        result['private_Job']=dict(job.evidence);save(out/'start.json',result);job.resume();resumed=True
        while True:
            try:
                if interrupted[0] or (out/'STOP').exists():reason='STOP'
                elif (out/'END_UI_SESSION').exists() and reason is None:reason='END_UI_SESSION'
                if job.poll() is not None:reason='server_exited'
                if not ready and not owned.closed():
                    listeners=owned.listener_pids();require(len(listeners)==1,'one_own_listener')
                    identity=owned.owned_listener_identity(job,next(iter(listeners)));result['listener_identity']=identity
                    with urlopen('http://127.0.0.1:8895/api/config',timeout=3) as response:body=response.read(1024*1024+1)
                    require(len(body)<=1024*1024 and json.loads(body)['team_product_profile']['products']==['AMF','ANMF'],'actual_Team_config_only')
                    sources();ready=True;save(out/'ready.json',{'state':'owned_Team_server_ready_no_query_started_by_parent','listener':identity,'session_id':sid,'store':str(store),'model_forwards_by_parent':0})
                if reason is not None:
                    if reason=='server_exited':
                        values,pending=query_closures(registration,store,job.evidence['owner_sid']);result.update(query_closures=values,pending_query_sessions=pending)
                        # A server that exited before any query has accepted no active HTTP.
                        if not values and not pending:
                            ledger=ROOT/'runtime/product-query-cancel-v1/active-query.json';ours=ledger.exists() and json.loads(ledger.read_bytes()).get('owner_session_id')==sid
                            if not ours:closed=True;break
                    ack=post('/_SubmissionSession/'+sid+'/drain')
                    require(ack.get('session_id')==sid and ack.get('admission_closed') is True and type(ack.get('active_requests')) is int,'exact_drain_ACK')
                    result['drain']=ack
                    if reason=='STOP' and not ack.get('query_controller_idle'):
                        row=ack['cancel_controller_state'];require(row['session_id']==sid,'only_this_session_cancel');post('/api/product-query/cancel',{k:row[k] for k in ('token','inspection_id','revision','session_id')})
                    # Fresh closed-query snapshot after admission closed, never a pre-drain empty one.
                    values,pending=query_closures(registration,store,job.evidence['owner_sid']);result.update(query_closures=values,pending_query_sessions=pending)
                    if ack['active_requests']==0 and ack.get('query_controller_idle') is True and not pending:
                        closed=True;break
                time.sleep(.2)
            except KeyboardInterrupt:reason='STOP'
            except Exception as error:
                reason='STOP'
                if not attention:save(out/'attention.json',{'error_type':type(error).__name__,'local_Job_cleanup_deferred_until_HTTP_and_query_closure':True});attention=True
                time.sleep(.2)
        result['stop_reason']=reason
    finally:
        if not resumed:closed=True
        require(closed,'no_force_kill_of_unverified_active_query')
        result['cleanup']=job.cleanup();deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            if owned.closed() and not owned.listener_pids() and (not job.evidence or owned.original_pid_absent(job.evidence)):break
            time.sleep(.1)
        result['port_closed']=owned.closed() and not owned.listener_pids();result['original_PID_absent']=not job.evidence or owned.original_pid_absent(job.evidence)
        try:sources();result['source_post_verified']=True
        except Exception as e:result.update(source_post_verified=False,source_post_error_type=type(e).__name__)
        result['ended_UTC']=now()
        good=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0} and result['port_closed'] and result['original_PID_absent'] and result['source_post_verified']
        result['state']='complete_owned_Team_session_closed' if good and ready and reason!='server_exited' else 'failed_owned_Team_session_closed_preserved'
        save(out/'completion.json',result);signal.signal(signal.SIGINT,prior)
    require(result['state']=='complete_owned_Team_session_closed','actual_session_success_required')

if __name__=='__main__':main()
