"""Owns only loopback Team named-ROI API; borrowed 8904 model is never retired by API shutdown."""
from pathlib import Path
from types import ModuleType
from urllib.request import Request,build_opener,ProxyHandler,HTTPRedirectHandler
from uuid import UUID
import argparse,datetime,hashlib,json,os,signal,sys,time
ROOT=Path(__file__).resolve().parents[2]
SELF='profiles/reviewed-Team-named-ROI-local-session-v35/run-owned-Team-named-ROI-local-session-v35.py'
CLI='tools/run-Team-named-ROI-operator-v35.py'
CLI_SHA='a70fcc4d8b998e059134cbd4fac9c6ad644516e50ad312eb9b0482d095c9b107'
HELPER='profiles/reviewed-product-session-v7/ownership_v1.py'
HELPER_SHA='e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7'
RUNNER='mnc_harness/process_runner.py'
RUNNER_SHA='320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'
PORT=8908

def require(v,c):
    if v is not True:raise ValueError('Team_named_ROI_owner_'+c)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def raw(filename):
    p=Path(filename);p=p if p.is_absolute()else ROOT/p
    require('..'not in p.parts and p.resolve().is_relative_to(ROOT),'project_path')
    for q in(p,*p.parents):
        if q==ROOT.parent:break
        require(not q.is_symlink()and not q.is_junction(),'plain_ancestors')
    before=p.lstat();require(p.is_file()and before.st_nlink==1 and 0<before.st_size<=16*1024**2,'bounded_plain_file')
    with p.open('rb')as f:
        first=os.fstat(f.fileno());b=f.read(16*1024**2+1);last=os.fstat(f.fileno())
    after=p.lstat()
    def stable(s):return(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,getattr(s,'st_file_attributes',0))
    def join(s):return(s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns,getattr(s,'st_file_attributes',0))
    require(stable(before)==stable(after)and stable(first)==stable(last)and join(before)==join(first)
        and len(b)==before.st_size,'unchanged_FD_path_SHA_input')
    return b

def pin(filename):
    p=Path(filename);p=p if p.is_absolute()else ROOT/p;b=raw(p)
    return{'path':str(p.resolve()),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
def check(row):
    require(type(row)is dict and set(row)=={'path','sha256','bytes'},'exact_3pin')
    require(pin(row['path'])==dict(row,path=str((Path(row['path'])if Path(row['path']).is_absolute()else ROOT/row['path']).resolve())),'exact_source_pin')
    return raw(row['path'])
def save(p,v):
    with p.open('x',encoding='utf-8')as f:json.dump(v,f,ensure_ascii=False,indent=2,allow_nan=False)
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**k):raise ValueError('Team_owned_drain_no_redirect')
def load_fixed(name,filename,sha):
    b=raw(filename);require(hashlib.sha256(b).hexdigest()==sha,'fixed_helper_SHA')
    m=ModuleType(name);m.__file__=str(ROOT/filename);exec(compile(b,m.__file__,'exec'),m.__dict__);return m

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--registration',required=True);p.add_argument('--sha256',required=True)
    mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--check',action='store_true');mode.add_argument('--launch',action='store_true')
    a=p.parse_args();ref=pin(a.registration);require(ref['sha256']==a.sha256,'Root_registration_SHA');expected=raw(ref['path']);r=json.loads(expected)
    require(r.get('review_state')=='Root_reviewed_Team_named_ROI_local_typed_delegate_v11'
        and r.get('scope')=='team-amf-anmf'and r.get('host')=='127.0.0.1'and r.get('port')==PORT,'fixed_typed_Root_authority')
    require(type(r.get('CPU_processors'))is int and r['CPU_processors']==2
        and type(r.get('private_Job_MiB'))is int and r['private_Job_MiB']==8192,'API_CPU2_private8GiB_only')
    require(r.get('API_close_may_retire_borrowed_warm_model')is False
        and r.get('API_drain_waits_for_original_delegate_closure')is True,'borrowed_model_not_owned')
    owner=r['owner_session_id'];require(str(UUID(owner))==owner and owner!=r['warm_owner_session_id'],'new_API_owner_UUID')
    out=Path(r['out_dir']).resolve();require(out==(ROOT/'runtime/Team15-named-ROI-local-owner-v1'/owner).resolve()
        and not out.exists(),'fresh_owner_output_UUID')
    rows=r['source_pins'];require(len({str(Path(x['path']).resolve())for x in rows})==len(rows),'source_unique')
    lookup={str((Path(x['path'])if Path(x['path']).is_absolute()else ROOT/x['path']).resolve()):x for x in rows}
    for name,sha in((CLI,CLI_SHA),(HELPER,HELPER_SHA),(RUNNER,RUNNER_SHA)):
        require(str(ROOT/name)in lookup and lookup[str(ROOT/name)]['sha256']==sha,'fixed_owned_source_join')
    require(str(ROOT/SELF)in lookup,'owned_entry_registered')
    for row in rows:check(row)
    sys.path.insert(0,str(ROOT))
    entry=load_fixed('_Team_named_ROI_CLI',CLI,CLI_SHA);require(entry.bootstrap(ref['path'],ref['sha256'])==ref,'exact_original_bootstrap')
    from mnc_harness.Team_named_ROI_local_delegate_v11 import Authority
    authority=Authority(ref)
    from mnc_harness.Team_named_ROI_operator_factory_v34 import summary_authority
    _,summary_sources=summary_authority(ref,r['owner_session_id'])
    def sources():
        require(raw(ref['path'])==expected,'registration_unchanged');authority.verify();summary_sources()
        for row in rows:check(row)
        require(not(ROOT/'runtime/team-AMF-ANMF-warm-workers-v3'/owner).exists()
            and not(ROOT/'runtime/team-AMF-ANMF-warm-queries-v3'/owner).exists(),'no_new_model_owner_namespace')
    sources()
    if a.check:
        print(json.dumps({'state':'metadata_only_no_API_HTTP_model','port':PORT,'owner_session_id':owner,
            'startup_preload_or_queries':0,'borrowed_model_controlled':False}));return
    require(os.name=='nt','private_Windows_Job_required')
    owned=load_fixed('_Team_named_ROI_native_owner',HELPER,HELPER_SHA);owned.PORT=PORT
    from mnc_harness.process_runner import _WindowsJob
    require(owned.closed()and not owned.listener_pids(),'never_replace_listener')
    out.mkdir(parents=True,exist_ok=False);interrupted=[False]
    prior=signal.signal(signal.SIGINT,lambda *_:interrupted.__setitem__(0,True))
    cmd=[str(ROOT/'.venv/Scripts/python.exe'),'-B','-X','utf8',str(ROOT/CLI),'--registration',ref['path'],
        '--sha256',ref['sha256'],'--owner',owner,'--port',str(PORT),'--launch']
    result={'state':'failed_preserved','owner_session_id':owner,'registration':ref,'created_UTC':now(),'port':PORT,
        'source_pins':rows,'borrowed_warm_owner':r['warm_owner_session_id'],'borrowed_model_signals_sent':0,
        'startup_model_loads_or_queries':0,'normal_wall_limit':None,'command':cmd}
    job=_WindowsJob();resumed=False;drained=False;ready=False;reason=None;unexpected=False;attention=False
    opener=build_opener(ProxyHandler({}),NoRedirect)
    def observe_listener():
        ids=owned.listener_pids();require(len(ids)==1,'one_exact_API_listener')
        v=owned.owned_listener_identity(job,next(iter(ids)))
        if 'listener'in result:require(v['pid']==result['listener']['pid']and v['process_created_filetime']==result['listener']['process_created_filetime'],'same_listener_start')
        return v
    def attention_once(error):
        nonlocal attention
        if not attention:
            try:
                save(out/'attention.json',{'at_UTC':now(),'error_type':type(error).__name__,'exact_API_cleanup_deferred':True,
                    'borrowed_model_controlled':False,'unknown_upstream_is_not_closure':True})
            except BaseException:pass # Receipt write failure cannot bypass live idle wait.
            attention=True
    try:
        sources();job.start(cmd,dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',
            PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2'),ROOT,8192)
        owned.bind_owned_CPU_two_processors(job);require(job.evidence['CPU_logical_processors']==2,'CPU2_actual')
        result['private_Job']=dict(job.evidence)
        result['launcher']=owned.owned_listener_identity(job,job.evidence['pid'])
        save(out/'start.json',result);sources();job.resume();resumed=True
        # No timeout, model restart, borrowed STOP, claim deletion, or idle retirement.
        while True:
            try:
                try:sources()
                except BaseException as e:reason='source_or_protection_unqualified';attention_once(e)
                if interrupted[0]or(out/'STOP').exists():reason=reason or'own_STOP'
                if(out/'END_UI_SESSION').exists():reason=reason or'END_UI_SESSION'
                if job.poll()is not None:
                    unexpected=True;reason='unexpected_API_exit_upstream_closure_unknown';break
                if not owned.closed():
                    identity=observe_listener()
                    if not ready:
                        result['listener']=identity;ready=True
                        save(out/'ready.json',{'state':'owned_local_Team_named_ROI_API_ready_no_query_claim',
                            'owner_session_id':owner,'port':PORT,'listener':identity,'registration':ref,
                            'borrowed_warm_owner':r['warm_owner_session_id'],'model_loaded_by_this_API':False})
                if ready and reason:
                    observe_listener() # Do not contact a replacement/foreign port.
                    url=f'http://127.0.0.1:{PORT}/_SubmissionSession/{owner}/drain'
                    with opener.open(Request(url,data=b'{}',headers={'Content-Type':'application/json'},method='POST'),timeout=3)as response:
                        require(response.status==200 and response.geturl()==url,'fixed_own_drain')
                        b=response.read(16385);require(len(b)<=16384,'bounded_drain');v=json.loads(b)
                    require(v.get('session_id')==owner and v.get('admission_closed')is True
                        and type(v.get('active_requests'))is int and v['active_requests']>=0
                        and v.get('upstream_warm_session_controlled')is False,'exact_API_delegate_drain')
                    result['drain']=v
                    if v['active_requests']==0 and v.get('query_controller_idle')is True:
                        drained=True;break
            except KeyboardInterrupt:reason=reason or'own_interrupt'
            except BaseException as e:reason=reason or'observation_unqualified';attention_once(e)
            time.sleep(.2)
    finally:
        # An already dead API is not proof that an upstream query has finished.
        # Cleanup is restricted to our private local Job; delegate/original claims remain.
        require(not resumed or drained or unexpected,'live_API_cleanup_requires_actual_drain')
        result['dispatch_resumed']=resumed;result['reason']=reason
        result['upstream_delegate_idle_verified']=drained
        result['upstream_resource_closure_claimed']=False
        try:result['cleanup']=job.cleanup()
        except BaseException as e:result['cleanup_error_type']=type(e).__name__
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            if owned.closed()and not owned.listener_pids()and(not job.evidence or owned.original_pid_absent(job.evidence)):break
            time.sleep(.1)
        result['port_closed']=owned.closed()and not owned.listener_pids()
        result['launcher_absent']=owned.original_pid_absent(job.evidence)if job.evidence else True
        result['listener_absent']=owned.original_pid_absent(result['listener'])if 'listener'in result else True
        try:sources();result['source_post_verified']=True
        except BaseException as e:result['source_post_verified']=False;result['source_post_error_type']=type(e).__name__
        local=(result.get('cleanup')=={'cleanup_verified':True,'remaining_processes':0}and result['port_closed']
            and result['launcher_absent']and result['listener_absent'])
        result['state']=('complete_owned_API_closed_borrowed_model_untouched'if resumed and ready and drained and local
            and result['source_post_verified']else'failed_preserved_local_API_closure_only')
        result['ended_UTC']=now();save(out/'completion.json',result);signal.signal(signal.SIGINT,prior)

if __name__=='__main__':main()
