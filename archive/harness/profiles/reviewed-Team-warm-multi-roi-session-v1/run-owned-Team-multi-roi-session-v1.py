"""Owned CPU-only cached Team multi-ROI view; never controls the existing warm service."""
from pathlib import Path
from types import ModuleType
from uuid import UUID, uuid4
from urllib.request import Request, urlopen
import argparse, datetime, hashlib, importlib.util, json, os, signal, sys, time
ROOT=Path(__file__).resolve().parents[2]
PROFILE=Path(__file__).resolve().parent
SELF='profiles/reviewed-Team-warm-multi-roi-session-v1/run-owned-Team-multi-roi-session-v1.py'
LAUNCHER='tools/run-Team-warm-multi-roi-product-v1.py'
HELPER_SHA='e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7'
RUNNER_SHA='320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'
PORT=8900

def require(v, c):
    if v is not True: raise ValueError('owned_product_session_' + c)

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

def uuid(v):
    try: return str(UUID(v)) == v
    except (ValueError, TypeError): return False

def raw(path):
    p = Path(path); p = p if p.is_absolute() else ROOT / p
    require(p.resolve().is_relative_to(ROOT),'project_metadata_or_query_path')
    for parent in (p,*p.parents):
        if parent==ROOT.parent:break
        require(not parent.is_symlink() and not (parent.exists() and
                getattr(parent.lstat(),'st_file_attributes',0)&0x400),'no_aliased_input_or_metadata')
    st = p.lstat()
    require(p.is_file() and not p.is_symlink() and st.st_nlink == 1 and
            not getattr(st, 'st_file_attributes', 0) & 0x400 and 0 < st.st_size <= 16*1024**2, 'plain_bounded_file')
    b = p.read_bytes(); after = p.lstat()
    require((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns) ==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns), 'unchanged_file_read')
    return b

def pin(path):
    p = Path(path); p = p if p.is_absolute() else ROOT / p; b = raw(p)
    return {'path':str(p.resolve()),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}

def checked(r):
    actual = pin(r['path'])
    require(actual['sha256'] == r['sha256'] and ('bytes' not in r or actual['bytes'] == r['bytes']), 'exact_pin')
    return json.loads(raw(r['path']))

def same(a,b):
    def resolved(value):
        p=Path(value);return (p if p.is_absolute() else ROOT/p).resolve()
    return (resolved(a['path']) == resolved(b['path']) and a['sha256'] == b['sha256'])

def save(p,value):
    with Path(p).open('x',encoding='utf-8') as f: json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--operator-registration',required=True);p.add_argument('--sha256',required=True)
    mode=p.add_mutually_exclusive_group();mode.add_argument('--check',action='store_true');mode.add_argument('--launch',action='store_true')
    a=p.parse_args();own=pin(a.operator_registration)
    require(own['sha256']==a.sha256,'exact_optional_registration_SHA');r=checked(own)
    require(r.get('review_state')=='Root_reviewed_Team_warm_multi_ROI_cached_v1'
            and r.get('scope')=='team-amf-anmf' and r.get('port')==PORT,'Root_Team_cached_review')
    require(r.get('CPU_processors')==2 and r.get('private_Job_MiB')==8192,'CPU2_8GiB')
    rows=r['source_pins']+r['bridge_source_pins']
    for row in rows:
        v=pin(row['path']);require(v['sha256']==row['sha256'] and v['bytes']==row['bytes'],'source_pin')
    require({SELF,LAUNCHER,'profiles/reviewed-Team-warm-multi-roi-session-v1/ownership_v1.py'}
            <= {x['path'] for x in rows},'exact_owned_entry_source_pins')
    require(pin(PROFILE/'ownership_v1.py')['sha256']==HELPER_SHA
            and pin(ROOT/'mnc_harness/process_runner.py')['sha256']==RUNNER_SHA,'original_owned_helpers')
    spec=importlib.util.spec_from_file_location('_Team_cached_CLI',ROOT/LAUNCHER)
    entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
    registration=entry.bootstrap(a.operator_registration,a.sha256)
    sys.path.insert(0,str(ROOT))
    from mnc_harness.Team_multi_roi_submission_v1 import CachedAuthority
    authority=CachedAuthority(registration)
    out=Path(r['out_dir']).resolve()
    require(out.parent==(ROOT/'runtime/Team-warm-multi-roi-cached-v1').resolve()
            and uuid(out.name) and not out.exists(),'new_CPU_output_UUID')
    if not a.launch:
        print(json.dumps({'state':'Team_cached_metadata_only_no_app_model_server',
                          'port':PORT,'new_model_calls':0,'existing_warm_service_controlled':False}));return
    require(os.name=='nt','Windows_owned_CPU_required')
    owned=ModuleType('_Team_cached_ownership');owned.__file__=str(PROFILE/'ownership_v1.py')
    exec(compile((PROFILE/'ownership_v1.py').read_bytes(),owned.__file__,'exec'),owned.__dict__);owned.PORT=PORT
    from mnc_harness.process_runner import _WindowsJob
    require(owned.closed() and not owned.listener_pids(),'never_replace_listener')
    sid=str(uuid4());require(sid!=r['existing_warm_owner_session_id'],'new_CPU_owner_only')
    out.mkdir(parents=True,exist_ok=False)
    interrupted=[False];prior=signal.signal(signal.SIGINT,lambda *_:interrupted.__setitem__(0,True))
    expected=raw(a.operator_registration)
    def sources():
        require(raw(a.operator_registration)==expected,'optional_registration_unchanged');authority.verify()
        require(pin(ROOT/'mnc_harness/process_runner.py')['sha256']==RUNNER_SHA,'owned_runner_unchanged')
        # Constructor-only manager remains dormant: no second worker/lease/query directory.
        require(not (ROOT/'runtime/team-AMF-ANMF-warm-workers-v3'/sid).exists()
                and not (ROOT/'runtime/team-AMF-ANMF-warm-queries-v3'/sid).exists(),
                'no_new_model_worker_lease_or_query')
    cmd=[str(ROOT/'.venv/Scripts/python.exe'),'-B','-X','utf8',str(ROOT/LAUNCHER),
         '--operator-registration',str(Path(a.operator_registration).resolve()),'--sha256',a.sha256,
         '--session-id',sid,'--port',str(PORT),'--launch']
    job=_WindowsJob();resumed=False;closed=False;ready=False;reason=None
    result={'state':'failed_preserved','created_UTC':now(),'session_id':sid,'port':PORT,'registration':registration,
            'source_pins':rows,'command':cmd,'model_calls_allowed':0,'warm_worker_attached':False,
            'existing_warm_service_signals_sent':0,'normal_wall_limit':None}
    try:
        sources();job.start(cmd,dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',
            PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2'),ROOT,8192)
        owned.bind_owned_CPU_two_processors(job);require(job.evidence['CPU_logical_processors']==2,'CPU2')
        result['private_Job']=dict(job.evidence);result['launcher_identity']=owned.owned_listener_identity(job,job.evidence['pid'])
        save(out/'start.json',result);job.resume();resumed=True;attention=False
        while True:
            try:
                sources()
                if interrupted[0] or (out/'STOP').exists():reason='STOP'
                elif (out/'END_UI_SESSION').exists() and reason is None:reason='END_UI_SESSION'
                if not ready and not owned.closed():
                    listeners=owned.listener_pids();require(len(listeners)==1,'one_owned_listener')
                    result['listener_identity']=owned.owned_listener_identity(job,next(iter(listeners)))
                    save(out/'ready.json',{'state':'owned_cached_CPU_ready','session_id':sid,'port':PORT,
                        'listener':result['listener_identity'],'existing_warm_service_controlled':False});ready=True
                if job.poll() is not None:closed=True;reason='unexpected_server_exit';break
                if ready and reason:
                    url='http://127.0.0.1:'+str(PORT)+'/_SubmissionSession/'+sid+'/drain'
                    request=Request(url,data=b'{}',headers={'Content-Type':'application/json'},method='POST')
                    with urlopen(request,timeout=3) as response:
                        require(response.geturl()==url and response.status==200,'exact_local_drain_response')
                        drain=json.loads(response.read(4097))
                    require(drain.get('session_id')==sid and drain.get('admission_closed') is True
                            and type(drain.get('active_requests')) is int,'exact_CPU_drain')
                    result['drain']=drain;sources()
                    if drain['active_requests']==0 and drain.get('query_controller_idle') is True:closed=True;break
                time.sleep(.2)
            except KeyboardInterrupt:reason='STOP'
            except Exception as error:
                reason='STOP'
                if not attention:
                    save(out/'attention.json',{'error_type':type(error).__name__,'local_cleanup_deferred':True,
                        'existing_warm_service_controlled':False});attention=True
                time.sleep(.2)
        result['reason']=reason
    finally:
        if not resumed:closed=True
        require(closed,'CPU_cleanup_waits_for_drain_no_force_fallback')
        result['cleanup']=job.cleanup();limit=time.monotonic()+5
        while time.monotonic()<limit:
            if owned.closed() and not owned.listener_pids() and (not job.evidence or owned.original_pid_absent(job.evidence)):break
            time.sleep(.1)
        result['port_closed']=owned.closed() and not owned.listener_pids()
        result['original_PID_absent']=owned.original_pid_absent(job.evidence) if job.evidence else True
        result['listener_PID_absent']=owned.original_pid_absent(result['listener_identity']) if 'listener_identity' in result else True
        sources();result['source_post_verified']=True;result['ended_UTC']=now()
        require(result['cleanup']=={'cleanup_verified':True,'remaining_processes':0} and result['port_closed']
                and result['original_PID_absent'] and result['listener_PID_absent'],'exact_own_CPU_cleanup')
        result['state']='complete_owned_cached_Team_ROI_CPU_closed' if ready and reason!='unexpected_server_exit' else 'failed_cached_Team_CPU_closed'
        save(out/'completion.json',result);signal.signal(signal.SIGINT,prior)

if __name__=='__main__':main()
