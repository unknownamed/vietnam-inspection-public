"""Fixed Linux CPU file handshake only; no CUDA/NVML/model qualification."""
from __future__ import annotations
import argparse
import ctypes
from dataclasses import asdict,replace
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import time
from types import ModuleType

GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
PROTOCOL_SHA='fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b'
FIXTURE_GPU='GPU-CPU-FIXTURE-00000001'
PROFILE_SHA=hashlib.sha256(b'owned_linux_cpu_protocol_transport_only_v1').hexdigest()


def require(value,code):
    if value is not True:raise ValueError('lab_quiescence_cpu_'+code)


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def load(path,pin,name):
    import stat
    info=path.lstat();require(stat.S_ISREG(info.st_mode) and info.st_uid==1015 and info.st_nlink==1
        and stat.S_IMODE(info.st_mode)==0o600 and 0<info.st_size<=512*1024 and not path.is_symlink(),'private_source_required')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        opened=os.fstat(stream.fileno());raw=stream.read(512*1024+1);after=os.fstat(stream.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    require(key(info)==key(opened)==key(after)==key(path.lstat()) and hashlib.sha256(raw).hexdigest()==pin,'source_changed')
    module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(raw,str(path),'exec'),module.__dict__);return module


def write_once(cwd,name,value):
    require(re.fullmatch(r'(?:quiescence-(?:ack|release)-[0-9]{6}|cpu-(?:child-ready|child-result|protocol-result)|cpu-binding)\.json',name) is not None,'output_name_changed')
    # Exact private basename, one registered producer per sequence. No final
    # placeholder and no transient nlink2: readers see no file or full bytes.
    target=cwd/name;temporary=cwd/('.'+name+'.%d.tmp'%os.getpid());created=None
    require(not target.exists() and not target.is_symlink(),'immutable_output_exists')
    try:
        fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);created=os.fstat(fd)
        with os.fdopen(fd,'wb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
        require(not target.exists() and not target.is_symlink(),'immutable_output_exists')
        temporary.replace(target)
    finally:
        if created is not None and temporary.exists():
            current=temporary.lstat()
            require((current.st_dev,current.st_ino,current.st_uid)==(created.st_dev,created.st_ino,created.st_uid)
                and stat.S_ISREG(current.st_mode) and current.st_nlink==1 and not temporary.is_symlink(),'own_temporary_identity_changed')
            temporary.unlink()


def read_optional(cwd,name,guard):
    require('/' not in name and '\\' not in name,'input_name_changed')
    path=cwd/name
    if not path.exists():return None
    before=guard._runtime_stat(path,1015);require(0<before.st_size<=32768,'bounded_control_required')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        opened=os.fstat(stream.fileno());raw=stream.read(32769);after=os.fstat(stream.fileno())
    require(guard._runtime_file_key(before)==guard._runtime_file_key(opened)==guard._runtime_file_key(after)
        ==guard._runtime_file_key(guard._runtime_stat(path,1015)) and len(raw)==before.st_size,'control_fd_changed')
    return guard._runtime_json(raw)


def diagnostic(error):
    frames=[];tb=error.__traceback__
    while tb:
        code=tb.tb_frame.f_code;source=Path(code.co_filename).name
        if source in ('lab-gpu-quiescence-cpu-probe.py','lab_gpu_quiescence.py','lab_owned_worker_reap_guard.py'):
            if re.fullmatch('[A-Za-z_][A-Za-z_0-9]{0,79}',code.co_name):frames.append({'source':source,'function':code.co_name,'line':tb.tb_lineno})
        tb=tb.tb_next
    code=str(error)
    return {'exception_type':type(error).__name__,'code':code if type(error) is ValueError and re.fullmatch('lab_[a-z0-9_]{1,140}',code) else None,
        'frames':frames[-8:],'raw_message_saved':False}


def same_member(guard,expected,cwd,cgroup):
    observed=guard.read_identity(expected.pid)
    guard.assert_owned_identity(expected,observed,own_uid=1015,cwd=str(cwd),cgroup=cgroup)
    require(observed.pgid==observed.pid,'private_child_group_required');return observed


def stop_child(child,identity,guard,cwd,cgroup):
    if child.poll() is None:
        same_member(guard,identity,cwd,cgroup);os.killpg(identity.pgid,signal.SIGTERM)
        try:child.wait(timeout=.5)
        except subprocess.TimeoutExpired:
            same_member(guard,identity,cwd,cgroup);os.killpg(identity.pgid,signal.SIGKILL);child.wait(timeout=2.)
    child.wait(timeout=1.)
    try:guard.read_process_key(identity.pid)
    except (FileNotFoundError,ProcessLookupError):return True
    return False


def child_body(cwd,guard,protocol,own,parent_pid):
    parent=guard.read_identity(parent_pid)
    require(parent.uid==own.uid==1015 and parent.cwd==own.cwd==str(cwd) and parent.cgroup==own.cgroup
        and parent.pid==parent.pgid and own.pid==own.pgid and os.getppid()==parent.pid,'parent_child_ownership_changed')
    libc=ctypes.CDLL(None,use_errno=True)
    require(libc.prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==parent.pid,'parent_death_guard_failed')
    write_once(cwd,'cpu-child-ready.json',{'identity':asdict(own),'parent_key':list(parent.key),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        'observed_monotonic':time.monotonic()})
    deadline=time.monotonic()+3.;value=None
    while value is None:
        require(time.monotonic()<=deadline and guard.read_process_key(parent.pid)==parent.key,'binding_wait_failed')
        value=read_optional(cwd,'cpu-binding.json',guard)
        if value is None:time.sleep(.02)
    expected=protocol.binding(value)
    require(expected['worker']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')}
        and expected['guardian_key']==list(parent.key) and expected['cwd']==str(cwd)
        and expected['gpu_uuid']==FIXTURE_GPU and expected['profile_sha256']==PROFILE_SHA,'binding_identity_changed')
    calls=[]
    # Intentionally CPU-only. The protocol's ACK shape is exercised, but its
    # CUDA synchronize flag is a simulation, never evidence of CUDA drainage.
    pacer=protocol.WorkerPacer(expected,write_once=lambda n,v:write_once(cwd,n,v),
        read_optional=lambda n:read_optional(cwd,n,guard),synchronize=lambda:calls.append(time.monotonic()))
    pacer.boundary('initializing');pacer.boundary('training')
    pacer.boundary('cpu_maintenance',force=True)
    maintenance_started=time.monotonic();time.sleep(.2);maintenance_seconds=time.monotonic()-maintenance_started
    pacer.boundary('training')
    result={'state':'cpu_child_handshake_complete','identity':asdict(own),'parent_key':list(parent.key),
        'pacing':pacer.evidence(),'cpu_barrier_calls':len(calls),'actual_cpu_maintenance_seconds':maintenance_seconds,
        'full_180_second_maintenance_timeout_tested':False,'cuda_synchronize_called':False,'cuda_drained_verified':False}
    write_once(cwd,'cpu-child-result.json',result);return 0


def supervisor(cwd,guard,protocol,spec,own):
    child=None;child_identity=None;result={'schema_version':1,'purpose':'actual_owned_linux_cpu_quiescence_transport_v1',
        'job_id':spec['job_id'],'state':'not_complete','supervisor_identity':asdict(own),'child_cleanup_verified':None,
        'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'protocol_sha256':PROTOCOL_SHA,
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'actual_linux_identity_and_monotonic':True,
        'gpu_snapshot_provenance':'explicit_synthetic_CPU_fixture','cuda_synchronize_called':False,'cuda_drained_verified':False,
        'NVML_called':False,'GPU_context_created':False,'model_imported':False,'training_qualified':False,'gpu_resume_authorized':False,
        'atomic_protocol_publication':True,'final_placeholder_created':False,'temporary_hardlinks_used':False}
    started=time.monotonic();pacer=None;code=1
    try:
        args=[sys.executable,'-I','-S','-B',str(Path(__file__).absolute()),'--child','--parent-pid',str(own.pid)]
        child=subprocess.Popen(args,cwd=cwd,env={'PATH':'/usr/bin:/bin','PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1'},
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        deadline=time.monotonic()+3.;ready=None
        while ready is None:
            require(child.poll() is None and time.monotonic()<=deadline,'child_ready_timeout')
            try:
                observed=guard.read_identity(child.pid)
                if observed.pid==observed.pgid and observed.uid==1015 and observed.cwd==str(cwd) and observed.cgroup==own.cgroup:child_identity=observed
            except (FileNotFoundError,ProcessLookupError):pass
            ready=read_optional(cwd,'cpu-child-ready.json',guard)
            if ready is None:time.sleep(.02)
        require(child_identity is not None and ready['identity']==asdict(child_identity) and ready['parent_key']==list(own.key)
            and ready['boot_id']==result['boot_id'],'actual_ready_identity_changed')
        expected={'job_id':spec['job_id'],'cwd':str(cwd),'boot_id':result['boot_id'],'gpu_uuid':FIXTURE_GPU,
            'worker':{k:getattr(child_identity,k) for k in ('pid','uid','start_ticks','pgid')},'guardian_key':list(own.key),
            'policy_sha256':guard.GuardPolicy(**spec['policy']).fingerprint,'profile_sha256':PROFILE_SHA}
        protocol.binding(expected);write_once(cwd,'cpu-binding.json',expected)
        pacer=protocol.GuardianPacer(expected,write_once=lambda n,v:write_once(cwd,n,v),
            read_optional=lambda n:read_optional(cwd,n,guard),initial_selected_utilization=0)
        deadline=time.monotonic()+16.;host_checks=0
        while child.poll() is None:
            require(time.monotonic()<=deadline,'owned_child_deadline')
            same_member(guard,child_identity,cwd,own.cgroup)
            real=guard.read_resources();policy=guard.GuardPolicy(**spec['policy'])
            require(not guard.pressure_reasons(real,real,policy,gpu_uuid=None),'cpu_host_pressure')
            # Only GPU fields are explicitly simulated. boot/clock/UID/PGID,
            # resources and files above are real, under the outer CPU guardian.
            simulated=replace(real,gpu_telemetry_complete=True,gpus=(guard.GpuState(uuid=FIXTURE_GPU,total_mib=49140,free_mib=40000,utilization_percent=0),),gpu_processes=())
            pacer.observe(simulated,owned_gpu_keys={child_identity.key});host_checks+=1;time.sleep(.1)
        require(type(child.returncode) is int and child.returncode==0,'child_failed')
        row=read_optional(cwd,'cpu-child-result.json',guard)
        require(row is not None and row['identity']==asdict(child_identity) and row['cpu_barrier_calls']==4
            and row['pacing']['completed_quiet_windows']==pacer.window_count==4 and row['pacing']['training_gate_opened'] is True
            and row['cuda_synchronize_called'] is False and row['cuda_drained_verified'] is False,'cpu_protocol_incomplete')
        messages={name:read_optional(cwd,name,guard) for index in range(1,5) for name in (protocol.ack_name(index),protocol.release_name(index))}
        result.update(state='cpu_transport_handshake_verified',child_identity=asdict(child_identity),child_result=row,protocol_messages=messages,
            guardian_pacing=pacer.evidence(),binding=expected,actual_cpu_host_checks=host_checks);code=0
    except BaseException as error:result['diagnostic']=diagnostic(error)
    finally:
        if child is None:result['child_cleanup_verified']=True
        elif child_identity is not None:
            try:result['child_cleanup_verified']=stop_child(child,child_identity,guard,cwd,own.cgroup)
            except BaseException as error:result.update(child_cleanup_verified=False,cleanup_diagnostic=diagnostic(error))
        else:
            # No guessed PID/group signal. The outer exact cgroup guardian is
            # responsible for cleanup; this attempt cannot qualify locally.
            result['child_cleanup_verified']=False
        result['elapsed_wall_seconds']=time.monotonic()-started
        if result['child_cleanup_verified'] is not True:code=1;result['state']='cpu_protocol_not_verified'
        write_once(cwd,'cpu-protocol-result.json',result)
    return code


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);mode=p.add_mutually_exclusive_group()
    mode.add_argument('--execute',action='store_true');mode.add_argument('--child',action='store_true');p.add_argument('--parent-pid',type=int);args=p.parse_args(argv)
    if not args.execute and not args.child:return 0
    cwd=Path.cwd().absolute();require(sys.platform=='linux' and os.getuid()==1015 and sys.flags.isolated
        and sys.flags.no_site and sys.flags.dont_write_bytecode and cwd.parent==Path('/tmp/mnc-harness-1015'),'owned_linux_nosite_required')
    guard=load(cwd/'lab_owned_worker_reap_guard.py',GUARD_SHA,'_quiescent_cpu_guard')
    protocol=load(cwd/'lab_gpu_quiescence.py',PROTOCOL_SHA,'_quiescent_cpu_protocol')
    spec=read_optional(cwd,'spec.json',guard);own=guard.read_identity(os.getpid())
    require(spec['job_id']==cwd.name and own.cwd==str(cwd) and own.pid==own.pgid
        and own.cgroup.endswith('/mnc-harness-'+spec['job_id']+'.service')
        and spec['gpu_uuid'] is None and spec['policy']['mode']=='cpu','fixed_cpu_unit_required')
    return child_body(cwd,guard,protocol,own,args.parent_pid) if args.child else supervisor(cwd,guard,protocol,spec,own)


if __name__=='__main__':raise SystemExit(main())
