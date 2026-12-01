"""Owned CPU-only frozen downloader bootstrap diagnostic; all network blocked.

No transfer, remote admission, GPU, model, registry CAS or source repair occurs.
The original failure and its separate cleanup remain immutable.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,sys,time,traceback
from pathlib import Path
from types import ModuleType
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
PARENT=('tools/run-dfine-lab800-checkpoint-transfer.py','9b89ca503b021b78f9cc10cd58d8ec3a2871d02fc68b29d143e6b6ba3e6ca7b6')
WORKER=('tools/download-dfine-lab800-checkpoint.py','3a3d4406d3b7b5d1d940aeb65781163ad8fbb7f726a0681dd625e09e146e9cdb')
FAILED=('qa-output/dfine-lab800-checkpoint-transfer-v1/00000000-0000-4000-8000-982dc9483940.json','d63745f0fc69a6a76185028688121ae22b0c151e4b77802dc0094f21431881ef')
QA=PROJECT/'qa-output/dfine-lab800-bootstrap-diagnostic-v1'
SECONDS=90

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('lab800_bootstrap_'+code)

def load(pair,name):
    path=PROJECT/pair[0];raw=path.read_bytes();require(digest(raw)==pair[1],'fixed_source_changed')
    m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m

def diagnostic_error(error,allowed):
    code=str(error) if type(error) is ValueError else None
    if code is not None and not re.fullmatch('(?:lab800_bootstrap|lab800_transfer|checkpoint_transfer|dfine)_[A-Za-z0-9_]{1,140}',code):code=None
    frames=[]
    for row in traceback.extract_tb(error.__traceback__):
        path=str(Path(row.filename).resolve())
        if path in allowed:frames.append({'source':Path(path).name,'function':row.name,'line':row.lineno})
    return {'error_type':type(error).__name__,'error_code':code,'frames':frames[-12:]}

def bootstrap(request,*,loader=load):
    """Run unchanged bootstrap, capture only source phases; no connect is legal."""
    import builtins,socket
    import_flags={k:int(getattr(sys.flags,k)) for k in ('isolated','no_site','dont_write_bytecode')}
    result={'schema_version':1,'state':'bootstrap_not_verified','sys_flags':import_flags,'phase_events':[],
        'network_attempts_blocked':0,'connect_sentinel_reached':False,'model_import_attempts_blocked':0,
        'SSH_or_network_connected':False,'model_or_GPU_called':False,'checkpoint_payload_read':False}
    allowed={str(Path(path).resolve()) for path in request['source_pins']};allowed.add(str(Path(__file__).resolve()))
    selected={'local_download','prepare','load_contract','native_owner','load','parent_evidence','_fit_parent_evidence','module','source_metadata'}
    old_profile=sys.getprofile();old_exec=builtins.exec;old_import=builtins.__import__
    old_connect=socket.socket.connect;old_connect_ex=socket.socket.connect_ex;old_create=socket.create_connection;old_dns=socket.getaddrinfo
    def blocked_network(*a,**kw):
        result['network_attempts_blocked']+=1;raise ValueError('lab800_bootstrap_network_blocked')
    def sentinel(*a,**kw):
        result['connect_sentinel_reached']=True;raise ValueError('lab800_bootstrap_connect_sentinel')
    def guarded_exec(code,globals=None,locals=None):
        old_exec(code,globals,locals)
        if globals is not None and globals.get('__file__')==str(PROJECT/'tools/run-lab-cuda-smoke.py'):
            # Every fixed dynamic CUDA transport namespace is blocked before use.
            globals['connect']=sentinel
    def guarded_import(name,*a,**kw):
        if name.split('.')[0] in ('torch','torchvision','transformers'):
            result['model_import_attempts_blocked']+=1;raise ValueError('lab800_bootstrap_model_import_blocked')
        return old_import(name,*a,**kw)
    def profile(frame,event,arg):
        if event not in ('call','return') or frame.f_code.co_name not in selected:return
        path=str(Path(frame.f_code.co_filename).resolve())
        if path in allowed:
            value={'source':Path(path).name,'function':frame.f_code.co_name,'event':event,'line':frame.f_lineno}
            result['last_phase']=value;result['phase_events'].append(value);result['phase_events']=result['phase_events'][-48:]
    try:
        socket.socket.connect=blocked_network;socket.socket.connect_ex=blocked_network;socket.create_connection=blocked_network;socket.getaddrinfo=blocked_network
        builtins.exec=guarded_exec;builtins.__import__=guarded_import;sys.setprofile(profile)
        worker=loader(WORKER,'_LAB800_frozen_bootstrap_subject')
        code=worker.local_download(request['frozen_request_sha256']);result['frozen_worker_return_code']=code
        leaf=Path.cwd()/'transfer-failure.json'
        if leaf.exists():
            raw=leaf.read_bytes();require(len(raw)<=4*1024**2,'bounded_failure_leaf_required');failure=json.loads(raw)
            result['frozen_failure_leaf']={'sha256':digest(raw),'error_type':failure.get('error_type'),'error_code':failure.get('error_code'),
                'ssh_connection_closed':failure.get('ssh_connection_closed'),'remote_cleanup_verified':failure.get('remote_cleanup_verified')}
        if result['connect_sentinel_reached'] and result['network_attempts_blocked']==0 and result['model_import_attempts_blocked']==0:
            result['state']='frozen_bootstrap_reached_blocked_connect_boundary'
    except BaseException as error:result['failure']=diagnostic_error(error,allowed)
    finally:
        sys.setprofile(old_profile);builtins.exec=old_exec;builtins.__import__=old_import
        socket.socket.connect=old_connect;socket.socket.connect_ex=old_connect_ex;socket.create_connection=old_create;socket.getaddrinfo=old_dns
    return result

def child(request_sha):
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and os.environ.get('CUDA_VISIBLE_DEVICES')=='','owned_nosite_CPU_required')
    cwd=Path.cwd();raw=(cwd/'diagnostic-request.json').read_bytes();require(0<len(raw)<=256*1024 and digest(raw)==request_sha,'request_changed')
    request=json.loads(raw);require(request['job_id']==cwd.name and request['diagnostic_source_sha256']==digest(Path(__file__).read_bytes()),'owned_source_changed')
    sys.path.insert(0,str(PROJECT));sys.path.insert(1,str(PROJECT/'.venv/Lib/site-packages'))
    result=bootstrap(request)
    result.update(job_id=cwd.name,diagnostic_source_sha256=request['diagnostic_source_sha256'],source_failure={'path':FAILED[0],'sha256':FAILED[1]})
    with (cwd/'bootstrap-diagnostic.json').open('xb') as stream:stream.write(canonical(result));stream.flush();os.fsync(stream.fileno())
    return 0

def execute():
    parent=load(PARENT,'_LAB800_diagnostic_frozen_parent');context=parent.prepare();c=parent.c
    failed_raw=c.read(PROJECT/FAILED[0],4*1024**2,FAILED[1]);failed=json.loads(failed_raw)
    require(failed['cleanup_verified'] is True and failed['remaining_processes']==0 and failed['exit_code']==1,'original_failure_required')
    returned=context['base_context']['return_context'];windows=returned['windows_context'];old=context['old']
    controls=c.load(('tools/run-patchcore-local-feature-smoke-v3.py',old.SOURCES['tools/run-patchcore-local-feature-smoke-v3.py']),'_LAB800_diagnostic_native_controls')
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness import local_gpu_job as members
    with windows['migration'].same_lab_run_lock(),windows['support'].execution_lock():
        QA.mkdir(parents=True,exist_ok=True);job=str(uuid4());cwd=parent.ROOT/job;cwd.mkdir()
        request=parent.request(context,job);c.write_new(cwd/'request.json',request)
        own_sha=digest(Path(__file__).read_bytes());diagnostic={'job_id':job,'diagnostic_source_sha256':own_sha,
            'frozen_request_sha256':digest(canonical(request)),'source_pins':context['source_pins']}
        c.write_new(cwd/'diagnostic-request.json',diagnostic)
        profile_sha=digest(canonical({'source':own_sha,'failed_report':FAILED[1]}));claims=QA/'claims';claims.mkdir(exist_ok=True)
        c.write_new(claims/(profile_sha+'.json'),{'job_id':job,'reserved_never_reset':True})
        report={'schema_version':1,'purpose':'CPU_only_frozen_LAB800_preconnect_bootstrap_diagnostic','job_id':job,
            'source_sha256':own_sha,'source_failure_sha256':FAILED[1],'cwd':str(cwd),'cleanup_verified':None,
            'source_model_GPU_network_or_registry_mutation':False,'state':'diagnostic_started','observed_owned_members':[]}
        runner=None;history={};started=time.monotonic();interruption=None
        def observe():
            values=members.observe_job_members(runner);members.remember_members(history,values)
            report['observed_owned_members']=[v.value() for _,v in sorted(history.items())];return values
        try:
            c.check_host(c.host_resources(cwd),admission=True);runner=_WindowsJob();env=controls.environment(cwd);env['CUDA_VISIBLE_DEVICES']=''
            runner.start([str(old.PYTHON),'-I','-S','-B',str(Path(__file__).resolve()),'--owned-child','--request-sha256',digest(canonical(diagnostic))],env,cwd,c.JOB_MEMORY//1024**2)
            report.update(runner.evidence);report['controls']=controls.own_controls(runner)
            require(runner.evidence['pid'] in {v.pid for v in observe()},'suspended_leader_missing')
            owner={k:runner.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
            owner.update(job_id=job,job_memory_max_bytes=c.JOB_MEMORY,cpu_affinity_mask=report['controls']['cpu_affinity_mask'],priority_class_value=report['controls']['priority_class_value'])
            c.write_new(cwd/'owner-context.json',owner);runner.resume();deadline=time.monotonic()+SECONDS
            while True:
                code=runner.poll()
                if code is not None:report['exit_code']=code;break
                require(time.monotonic()<=deadline,'diagnostic_timeout');observe();c.check_host(c.host_resources(cwd));time.sleep(.1)
        except BaseException as error:
            report['parent_failure']=diagnostic_error(error,{str(Path(__file__).resolve()),*context['source_pins']})
            if isinstance(error,(KeyboardInterrupt,SystemExit)):interruption=error
        finally:
            try:
                if runner is not None and runner.job:observe()
            except BaseException as error:report['final_member_observation_error_type']=type(error).__name__
            try:report.update(runner.cleanup() if runner is not None else {'cleanup_verified':True,'remaining_processes':0})
            except BaseException as error:report.update(cleanup_verified=False,cleanup_error_type=type(error).__name__)
            leaf=cwd/'bootstrap-diagnostic.json'
            if leaf.exists():
                raw=c.read(leaf,65536);report['diagnostic']={'path':str(leaf),'sha256':digest(raw),'value':json.loads(raw)}
            report['elapsed_wall_seconds']=time.monotonic()-started
            report['state']='diagnostic_completed_and_owned_cleanup_verified' if report.get('cleanup_verified') is True and report.get('remaining_processes')==0 and report.get('exit_code')==0 and report.get('diagnostic') else 'diagnostic_incomplete'
            c.write_new(QA/(job+'.json'),report)
        if interruption is not None:raise interruption
        path=QA/(job+'.json');return {'path':str(path),'sha256':digest(path.read_bytes()),'job_id':job,'state':report['state'],'cleanup_verified':report.get('cleanup_verified')}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--owned-child',action='store_true');p.add_argument('--request-sha256');a=p.parse_args(argv)
    if a.owned_child:return child(a.request_sha256)
    if not a.execute:print(json.dumps({'state':'not_executed','network_connected':False,'model_or_GPU_called':False}));return 0
    try:result=execute()
    except BaseException as error:print(json.dumps({'state':'diagnostic_not_ready','error_type':type(error).__name__}));return 2
    print(json.dumps(result));return 0 if result['state']=='diagnostic_completed_and_owned_cleanup_verified' else 1

if __name__=='__main__':raise SystemExit(main())
