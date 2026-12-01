"""Controlled owned Linux CPU exit seams; never historical or GPU qualification."""
from __future__ import annotations
import argparse
import ctypes
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time
from types import ModuleType

CPU_SOURCE_SHA='31bf893b035a1b3ba27b1cd6196a56495d6f1253d7fe80aaba0addbe6ef16e66'
GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
TERMINAL_GUARD_SHA='b190026bb06ad4d66d6bec86813cc6d50fe7fbcfc142169d13c5c447cbcbdae0'
DIAGNOSTIC_SHA='05f16006fe0afc12f23841864a0c44e28bb0d86934c629b9975f154025653f8b'
FALSE_FLAGS=('historical_g2_cause_confirmed','cuda_synchronize_called','cuda_drained_verified',
             'GPU_context_created','model_imported','training_qualified','gpu_resume_authorized')


def require(ok,code):
    if ok is not True:raise ValueError('lab_terminal_cpu_'+code)


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def load(path,pin,name):
    info=path.lstat();require(stat.S_ISREG(info.st_mode) and info.st_uid==1015 and info.st_nlink==1
        and stat.S_IMODE(info.st_mode)==0o600 and 0<info.st_size<=512*1024 and not path.is_symlink(),'private_source_required')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        opened=os.fstat(stream.fileno());raw=stream.read(512*1024+1);after=os.fstat(stream.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    require(key(info)==key(opened)==key(after)==key(path.lstat()) and hashlib.sha256(raw).hexdigest()==pin,'source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value;exec(compile(raw,str(path),'exec'),value.__dict__);return value


def write_once(cwd,name,value):
    names={'terminal-main-ready.json','terminal-transient-ready.json','terminal-lifecycle-result.json'}
    names.update('terminal-'+role+'-'+phase+'.json' for role in ('main','transient')
        for phase in ('before-eof','terminal','before-frozen-call'))
    require(name in names,'output_name_changed')
    target=cwd/name;temporary=cwd/('.'+name+'.%d.tmp'%os.getpid());created=None
    require(not target.exists() and not target.is_symlink(),'immutable_output_exists')
    try:
        fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);created=os.fstat(fd)
        with os.fdopen(fd,'wb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
        require(not target.exists() and not target.is_symlink(),'immutable_output_exists');temporary.replace(target)
    finally:
        if created is not None and temporary.exists():
            now=temporary.lstat();require((now.st_dev,now.st_ino,now.st_uid)==(created.st_dev,created.st_ino,created.st_uid)
                and stat.S_ISREG(now.st_mode) and now.st_nlink==1 and not temporary.is_symlink(),'temporary_identity_changed');temporary.unlink()


def diagnostic(error):
    code=str(error);frames=[];tb=error.__traceback__
    while tb:
        source=Path(tb.tb_frame.f_code.co_filename).name
        if source in ('lab_training_guard_v5.py','lab_terminal_diagnostics.py','lab-terminal-lifecycle-cpu-probe.py'):
            frames.append({'source':source,'function':tb.tb_frame.f_code.co_name[:80],'line':tb.tb_lineno})
        tb=tb.tb_next
    return {'exception_type':type(error).__name__,'code':code if type(error) is ValueError
        and code.startswith('lab_') and len(code)<=160 and all(c.isalnum() or c=='_' for c in code) else None,
        'errno':error.errno if type(getattr(error,'errno',None)) is int else None,'frames':frames[-8:],'raw_message_saved':False}


def main_record(worker,identity,parent):
    return {'pid':identity.pid,'uid':identity.uid,'start_ticks':identity.start_ticks,'pgid':identity.pgid,
        'parent_pid':parent.pid,'returncode':worker.returncode}


def observe(diag,pid,spec,cgroup,identity,worker,main_identity,parent):
    return diag.terminal_snapshot(pid,own_uid=spec.own_uid,cgroup=cgroup,expected_key=identity.key,
        recorded_main=main_record(worker,main_identity,parent))


def retain_case(cwd,role,phase,identity,main_identity,snapshot):
    """Persist before the next exit seam, even if the final result never exists."""
    require(role in ('main','transient') and phase in ('before-eof','terminal','before-frozen-call'),
        'case_diagnostic_scope_changed')
    value={'schema_version':1,'purpose':'controlled_terminal_case_diagnostic_v1','job_id':cwd.name,
        'role':role,'phase':phase,'identity':asdict(identity),'recorded_main_identity':asdict(main_identity),
        'candidate_is_registered_main':identity==main_identity,'snapshot':snapshot,
        'terminal_guard_sha256':TERMINAL_GUARD_SHA,'diagnostic_sha256':DIAGNOSTIC_SHA,
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'recorded_monotonic':time.monotonic(),'controlled_seam':True,'qualification_authority':False,
        'snapshot_requeried_for_pre_call':False,**{key:False for key in FALSE_FLAGS}}
    write_once(cwd,'terminal-'+role+'-'+phase+'.json',value)


def child(cwd,guard,own,role,parent_pid):
    parent=guard.read_identity(parent_pid)
    require(role in ('main','transient') and parent.uid==own.uid==1015 and parent.cwd==own.cwd==str(cwd)
        and parent.cgroup==own.cgroup and os.getppid()==parent.pid and own.pid==own.pgid,'child_owner_changed')
    libc=ctypes.CDLL(None,use_errno=True)
    require(libc.prctl(1,signal.SIGTERM,0,0,0)==0 and os.getppid()==parent.pid,'parent_death_guard_failed')
    write_once(cwd,'terminal-'+role+'-ready.json',{'identity':asdict(own),'parent_key':list(parent.key),
        'parent_pid':os.getppid(),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip()})
    # Only the authenticated parent owns this pipe. EOF requests natural exit.
    require(sys.stdin.buffer.read(1)==b'','expected_owned_pipe_eof');return 23


def two_absences(diag,identity,spec,parent,main_worker,main_identity):
    rows=[]
    for _ in range(2):
        row=observe(diag,identity.pid,spec,parent.cgroup,identity,main_worker,main_identity,parent)
        require(row['proc_present_before'] is False and row['proc_present_after'] is False
            and row['fresh_cgroup_contains_pid'] is False and not row['read_errors'],'two_actual_absences_required')
        rows.append(row);time.sleep(.01)
    return rows


def terminal_case(role,worker,identity,main_worker,main_identity,parent,spec,guard,diag):
    before=observe(diag,identity.pid,spec,parent.cgroup,identity,main_worker,main_identity,parent)
    require(before['same_expected_key'] is True and before['own_uid_observed'] is True
        and before['same_owned_cgroup'] is True and before['parent_pid']==parent.pid,'live_child_identity_changed')
    retain_case(Path(parent.cwd),role,'before-eof',identity,main_identity,before)
    worker.stdin.close();deadline=time.monotonic()+2.;observations=[]
    while True:
        row=observe(diag,identity.pid,spec,parent.cgroup,identity,main_worker,main_identity,parent)
        observations.append(row)
        if row['proc_state'] in ('Z','X','x'):break
        require(len(observations)<256 and time.monotonic()<=deadline,'terminal_state_not_observed')
        time.sleep(.01)
    retain_case(Path(parent.cwd),role,'terminal',identity,main_identity,row)
    # The exact original function and registered handle are exercised. No
    # diagnostic observer polls or reaps before this frozen call.
    result=None;failure=None;started=time.monotonic()
    retain_case(Path(parent.cwd),role,'before-frozen-call',identity,main_identity,row)
    try:result=guard.reconcile_retired_member(identity.pid,spec,parent.cgroup,expected_key=identity.key)
    except (OSError,ValueError,subprocess.SubprocessError) as error:failure=diagnostic(error)
    after=observe(diag,identity.pid,spec,parent.cgroup,identity,main_worker,main_identity,parent)
    elapsed=time.monotonic()-started
    # Keep an expected frozen rejection separate from cleanup. Only our
    # authenticated Popen handle is waited; no PID adoption or arbitrary wait.
    code=worker.wait(timeout=2.)
    require(type(code) is int and code==23 and worker.returncode==23,'actual_owned_wait_required')
    guard._stop_owned(worker,identity,spec,parent.cgroup)
    absent=two_absences(diag,identity,spec,parent,main_worker,main_identity)
    return {'role':role,'identity':asdict(identity),'recorded_main_identity':asdict(main_identity),
        'candidate_is_registered_main':identity==main_identity,'before_eof':before,'terminal_observations':observations[-8:],
        'frozen_call':{'function':'reconcile_retired_member','result':result,'failure':failure,'elapsed_seconds':elapsed},
        'immediate_after_call':after,'actual_wait_returncode':code,'stop_owned_after_wait_returned':True,
        'after_owned_wait_absences':absent,'observer_wait_or_signal_authority':False,'controlled_seam':True}


def supervisor(cwd,cpu,guard,diag,spec,parent):
    children=[];main_worker=main_identity=None;cases=[];cleanup=[];error=None
    value={'schema_version':1,'purpose':'controlled_owned_linux_terminal_lifecycle_v1','job_id':cwd.name,
        'supervisor_identity':asdict(parent),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        'terminal_guard_sha256':TERMINAL_GUARD_SHA,'diagnostic_sha256':DIAGNOSTIC_SHA,
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'controlled_seam':True,
        'historical_g2_target_pid_known':False,'cases':cases,'child_cleanup':cleanup,**{k:False for k in FALSE_FLAGS}}
    try:
        for role in ('main','transient'):
            worker=subprocess.Popen([sys.executable,'-I','-S','-B',str(Path(__file__).resolve()),'--child',role,
                '--parent-pid',str(parent.pid)],cwd=cwd,env={'PATH':'/usr/bin:/bin','PYTHONNOUSERSITE':'1',
                'PYTHONDONTWRITEBYTECODE':'1'},start_new_session=True,stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            children.append((role,worker,None));deadline=time.monotonic()+2.
            ready=None
            while ready is None:
                ready=cpu.read_optional(cwd,'terminal-'+role+'-ready.json',guard)
                require(worker.poll() is None and time.monotonic()<=deadline,'child_ready_timeout')
                if ready is None:time.sleep(.01)
            identity=guard.ProcessIdentity(**ready['identity']);children[-1]=(role,worker,identity)
            require(ready['parent_key']==list(parent.key) and ready['parent_pid']==parent.pid
                and ready['boot_id']==value['boot_id'],'child_parent_proof_changed')
            cpu.same_member(guard,identity,cwd,parent.cgroup)
            if role=='main':
                main_worker,main_identity=worker,identity
                guard._OWNED_MAIN_POPEN={'worker':worker,'identity':identity,'spec':spec,'guardian':parent,'events':[]}
        for index in (1,0):
            role,worker,identity=children[index]
            cases.append(terminal_case(role,worker,identity,main_worker,main_identity,parent,spec,guard,diag))
        value['main_popen_reap_events']=list(guard._OWNED_MAIN_POPEN['events'])
        value['state']='controlled_terminal_lifecycle_observed'
    except BaseException as failure:
        error=failure;value.update(state='controlled_terminal_lifecycle_incomplete',failure=diagnostic(failure))
    finally:
        for role,worker,identity in reversed(children):
            item={'role':role,'pid':worker.pid,'identity':asdict(identity) if identity is not None else None,'cleanup_verified':False}
            try:
                if identity is None:
                    if worker.poll() is None:raise ValueError('lab_terminal_cpu_unregistered_child_owner_unknown')
                    worker.wait(timeout=1.)
                else:
                    cpu.stop_child(worker,identity,guard,cwd,parent.cgroup)
                    item['absence_observations']=two_absences(diag,identity,spec,parent,main_worker,main_identity)
                item.update(cleanup_verified=True,returncode=worker.returncode)
            except BaseException as failure:item['failure']=diagnostic(failure)
            cleanup.append(item)
        guard._OWNED_MAIN_POPEN=None
        value['all_owned_children_cleaned']=len(cleanup)==2 and all(row['cleanup_verified'] for row in cleanup)
        write_once(cwd,'terminal-lifecycle-result.json',value)
    return 0 if error is None and value['all_owned_children_cleaned'] else 1


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--execute',action='store_true');mode.add_argument('--child',choices=('main','transient'))
    parser.add_argument('--parent-pid',type=int);args=parser.parse_args(argv)
    if not args.execute and args.child is None:return 0
    cwd=Path.cwd().absolute();require(sys.platform=='linux' and os.getuid()==1015 and sys.flags.isolated
        and sys.flags.no_site and sys.flags.dont_write_bytecode and cwd.parent==Path('/tmp/mnc-harness-1015'),'owned_linux_required')
    cpu=load(cwd/'quiescence-cpu-source.py',CPU_SOURCE_SHA,'_terminal_cpu_fixed_io')
    guard=cpu.load(cwd/'lab_training_guard_v5.py',TERMINAL_GUARD_SHA,'_terminal_cpu_original_b190')
    diag=cpu.load(cwd/'lab_terminal_diagnostics.py',DIAGNOSTIC_SHA,'_terminal_cpu_readonly_diagnostics')
    spec=guard._load_spec(cwd/'spec.json');own=guard.read_identity(os.getpid())
    require(spec.job_id==cwd.name and spec.gpu_uuid is None and spec.policy.mode=='cpu' and spec.policy.max_runtime_seconds==45
        and spec.policy.lease_ttl_seconds==5 and own.pid==own.pgid and own.cwd==str(cwd)
        and own.cgroup.endswith('/'+spec.unit),'fixed_cpu_owner_required')
    return child(cwd,guard,own,args.child,args.parent_pid) if args.child else supervisor(cwd,cpu,guard,diag,spec,own)


if __name__=='__main__':raise SystemExit(main())
