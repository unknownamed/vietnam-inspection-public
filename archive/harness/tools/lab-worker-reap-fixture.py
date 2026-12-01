"""Fixed known-main-worker exit-window fixture; no ML, no child signals."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
from uuid import UUID

BASE=Path('/tmp/mnc-harness-1015')
PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
SECONDS=12


def save(name,value):
    if name not in {'protocol-phase.json','protocol-result.json','protocol-failure.json'}:raise ValueError('fixture_fixed_artifact_required')
    path=Path.cwd()/name;raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    if len(raw)>16384:raise ValueError('fixture_artifact_limit')
    if path.exists() or path.is_symlink():
        s=path.lstat()
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=1015 or s.st_nlink!=1 or stat.S_IMODE(s.st_mode)!=0o600:
            raise ValueError('fixture_artifact_identity_changed')
    temporary=path.with_suffix('.tmp')
    fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush()
    os.replace(temporary,path)


def execute(args):
    cwd=Path.cwd()
    if(sys.platform!='linux' or os.getuid()!=1015 or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or cwd.parent!=BASE or str(UUID(cwd.name))!=cwd.name or os.getpgrp()!=os.getpid()
            or len(os.sched_getaffinity(0))>4 or os.getpriority(os.PRIO_PROCESS,0)!=19
            or Path('/proc/self/oom_score_adj').read_text().strip()!='1000'):
        raise ValueError('fixture_owned_cpu_context_required')
    for directory in(BASE,cwd):
        s=directory.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid!=1015 or stat.S_IMODE(s.st_mode)!=0o700:raise ValueError('fixture_private_directory_required')
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=args.source_sha256 or hashlib.sha256(Path('/usr/bin/python3.10').read_bytes()).hexdigest()!=PYTHON_SHA:
        raise ValueError('fixture_source_or_python_changed')
    unit='mnc-harness-'+cwd.name+'.service'
    group=next(line.split(':',2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    control=Path('/sys/fs/cgroup')/group.lstrip('/')
    if(not group.endswith('/'+unit) or not 0<int((control/'memory.max').read_text())<=8*1024**3
            or(control/'memory.swap.max').read_text().strip()!='0'):
        raise ValueError('fixture_actual_kernel_memory_required')
    os.environ['XDG_RUNTIME_DIR']='/run/user/1015';os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path=/run/user/1015/bus'
    return run_protocol(unit)


def run_protocol(unit):
    """Exit after the guard authenticated a cgroup snapshot containing this PID."""
    started=time.monotonic();cwd=Path.cwd();marker=cwd/'worker-exit-window.json'
    save('protocol-phase.json',{'phase':'await_guard_snapshot','diagnostic_only':True,'training_qualification_allowed':False})
    while time.monotonic()-started<8:
        if marker.exists():
            before=marker.lstat()
            if (not stat.S_ISREG(before.st_mode) or before.st_uid!=1015 or before.st_nlink!=1
                    or stat.S_IMODE(before.st_mode)!=0o600 or before.st_size>4096):raise ValueError('fixture_marker_identity_invalid')
            with os.fdopen(os.open(marker,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
                raw=stream.read(4097);after=os.fstat(stream.fileno())
            if before.st_ino!=after.st_ino or before.st_size!=after.st_size:raise ValueError('fixture_marker_changed')
            value=json.loads(raw)
            if(value.get('job_id')!=cwd.name or value.get('worker_key')!=[os.getpid(),1015,
                    int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19])]
                    or value.get('diagnostic_only') is not True or value.get('authenticated_cgroup_contains_worker') is not True):
                raise ValueError('fixture_marker_binding_invalid')
            result={'schema_version':1,'state':'known_main_worker_exits_after_guard_snapshot',
                'fixture_protocol':'owner_popen_exit_window_v1','intended_exit_code':23,'worker_pid':os.getpid(),
                'worker_ppid':os.getppid(),'elapsed_seconds':time.monotonic()-started,'guard_snapshot_acknowledged':True,
                'diagnostic_only':True,'training_qualification_allowed':False,'model_imported':False,
                'gpu_context_created':False,'checkpoint_read':False,'signals_sent':False}
            save('protocol-result.json',result);return result
        time.sleep(.01)
    raise ValueError('fixture_guard_snapshot_not_observed')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');parser.add_argument('--source-sha256')
    args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_context_created':False}));return 0
    try:execute(args);return 23
    except BaseException as error:
        failure={'schema_version':1,'state':'tiny_child_exit_fixture_failed','exception_type':type(error).__name__[:80],
            'error_code':str(error) if isinstance(error,ValueError) and re.fullmatch('fixture_[a-z0-9_]{1,100}',str(error)) else None,
            'diagnostic_only':True,'training_qualification_allowed':False,'raw_message_stored':False}
        try:
            cwd=Path.cwd()
            if cwd.parent==BASE and str(UUID(cwd.name))==cwd.name:save('protocol-failure.json',failure)
        except Exception:pass
        return 2


if __name__=='__main__':raise SystemExit(main())
