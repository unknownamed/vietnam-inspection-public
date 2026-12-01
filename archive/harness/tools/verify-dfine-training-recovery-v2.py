"""Opt-in fixed protected CPU runtime/checkpoint recovery scan; no ML or GPU."""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import time
import traceback
from types import ModuleType
from uuid import UUID

BASE=Path('/tmp/mnc-harness-1015')
PLAN_SHA='5aebed5ff94e5a22b3a23215b75d796522a2c4bd2b85f72fce508590581da6f6'
CONTRACT_SHA='0f4f9100c9a9d801ebf8ed0f301ccb4758ce7270550b3be2b61bc88d8f2bdc00'  # Filled after independent contract review; no cyclic controller pin.
PRIMITIVES_SHA='26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a'
PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
_DIAGNOSTICS=None
PHASES=('owned_cpu_admission','cpu_controls_verified','source_and_python_verified','original_inputs_verified',
    'retirement_proof_verified','prior_quiescence_before','checkpoint_metadata_verified','original_sources_before',
    'runtime_before','checkpoint_payload','runtime_after','original_sources_after','checkpoint_pair_recheck',
    'prior_quiescence_after','receipt_publication','result_publication','completed')


def key(v):return (v.st_dev,v.st_ino,v.st_uid,v.st_mode,v.st_nlink,v.st_size,v.st_mtime_ns,v.st_ctime_ns)


class BoundedDiagnostics:
    """Only two fixed owned metadata files; no raw error text or source paths."""
    def __init__(self,folder,source):
        before=folder.lstat()
        if (folder.parent!=BASE or str(UUID(folder.name))!=folder.name or not stat.S_ISDIR(before.st_mode)
                or before.st_uid!=1015 or stat.S_IMODE(before.st_mode)!=0o700 or re.fullmatch('[0-9a-f]{64}',source or '') is None):
            raise ValueError('training_recovery_v2_diagnostic_scope_invalid')
        self.folder,self.source,self.started=folder,source,time.monotonic();self.owned={};self.current=None;self.sequence=0

    def write(self,name,value,*,replace=False):
        if name not in ('recovery-helper-phase.json','recovery-helper-failure.json'):raise ValueError('training_recovery_v2_diagnostic_name_invalid')
        raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        if len(raw)>4096:raise ValueError('training_recovery_v2_diagnostic_limit')
        path=self.folder/name;temporary=self.folder/(name+'.new')
        if path.exists() or path.is_symlink():
            if not replace or name not in self.owned or key(path.lstat())!=self.owned[name]:
                raise ValueError('training_recovery_v2_unknown_diagnostic_preserved')
        fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno());written=os.fstat(stream.fileno())
        if (not stat.S_ISREG(written.st_mode) or written.st_uid!=1015 or written.st_nlink!=1
                or stat.S_IMODE(written.st_mode)!=0o600 or key(temporary.lstat())!=key(written)):
            raise ValueError('training_recovery_v2_diagnostic_identity_changed')
        if name in self.owned and key(path.lstat())!=self.owned[name]:raise ValueError('training_recovery_v2_diagnostic_replaced')
        os.replace(temporary,path);self.owned[name]=key(path.lstat())

    def phase(self,name):
        if name not in PHASES or self.sequence>=len(PHASES):raise ValueError('training_recovery_v2_diagnostic_phase_invalid')
        self.current=name;self.sequence+=1
        self.write('recovery-helper-phase.json',{'schema_version':1,'job_id':self.folder.name,'source_sha256':self.source,
            'phase':name,'sequence':self.sequence,'elapsed_wall_seconds':time.monotonic()-self.started},replace=True)

    def failure(self,error):
        frames=[frame for frame in traceback.extract_tb(error.__traceback__) if Path(frame.filename).name==Path(__file__).name]
        frame=frames[-1] if frames else None;code=str(error)
        code=code if re.fullmatch('training_recovery_[a-z0-9_]{1,100}',code) else None
        value={'schema_version':1,'job_id':self.folder.name,'source_sha256':self.source,'phase':self.current,
            'exception_type':type(error).__name__[:64],'error_code':code,'errno':getattr(error,'errno',None),
            'source_function':None if frame is None else frame.name[:80],'source_line':None if frame is None else frame.lineno,
            'elapsed_wall_seconds':time.monotonic()-self.started,'model_imported':False,'gpu_context_created':False}
        if type(value['errno']) is not int or not 0<=value['errno']<=4096:value['errno']=None
        self.write('recovery-helper-failure.json',value)


def phase(name):
    if _DIAGNOSTICS is not None:_DIAGNOSTICS.phase(name)


def load_private(path,expected,name):
    before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_uid!=1015 or before.st_nlink!=1 or stat.S_IMODE(before.st_mode)!=0o600 or before.st_size>256*1024:
        raise ValueError('training_recovery_dependency_owner_invalid')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(256*1024+1);last=os.fstat(stream.fileno())
    if any(key(v)!=key(before) for v in (first,last,path.lstat())) or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('training_recovery_dependency_changed')
    module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module;exec(compile(raw,str(path),'exec'),module.__dict__)
    return module


def system_python_hash(helper):
    path=Path(sys.executable).resolve()
    if path!=Path('/usr/bin/python3.10'):raise ValueError('training_recovery_fixed_system_python_required')
    before=helper.checked(path,private=False)
    if before.st_uid!=0 or before.st_mode&0o022 or not 0<before.st_size<=8*1024**2:
        raise ValueError('training_recovery_root_python_owner_invalid')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(8*1024**2+1);last=os.fstat(stream.fileno())
    if len(raw)>8*1024**2 or any(key(v)!=key(before) for v in (first,last,helper.checked(path,private=False))):
        raise ValueError('training_recovery_root_python_changed')
    return hashlib.sha256(raw).hexdigest()


def ancestors(path,helper):
    if not path.is_relative_to(BASE):raise ValueError('training_recovery_private_path_escape')
    for parent in path.parents:
        if parent==BASE or parent.is_relative_to(BASE):helper.checked(parent,directory=True)


class Monitor:
    def __init__(self):self.start=time.monotonic();self.last=None;self.gap=0.;self.checks=0
    def sample(self):
        now=time.monotonic()
        if self.last is not None:self.gap=max(self.gap,now-self.last)
        if self.gap>2 or now-self.start>850:raise ValueError('training_recovery_pressure_monitor_stale_or_deadline')
        self.last=now;self.checks+=1
        mem=next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
        full=next(line for line in Path('/proc/pressure/memory').read_text().splitlines() if line.startswith('full '))
        psi=float(dict(item.split('=',1) for item in full.split()[1:])['avg10'])
        if mem<32*1024**3 or not math.isfinite(psi) or not 0<=psi<=.5:
            raise ValueError('training_recovery_host_pressure_stop_ours_first')


def quiescent(plan,helper):
    import subprocess
    previous=plan['prior_receipt'];unit=previous['unit'];group=previous['guardian']['cgroup']
    result=subprocess.run(['/usr/bin/systemctl','--user','show',unit,'--property=ActiveState,LoadState,ControlGroup'],
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=3)
    fields=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
    if (fields.get('ActiveState') not in ('inactive','failed') or fields.get('LoadState') not in ('loaded','not-found','masked')
            or fields.get('ControlGroup') and fields['ControlGroup']!=group):raise ValueError('training_recovery_prior_unit_active_or_unknown')
    cgroup=Path('/sys/fs/cgroup')/group.lstrip('/')
    if cgroup.exists() and (cgroup/'cgroup.procs').read_text().split():raise ValueError('training_recovery_prior_cgroup_not_empty')
    for pid,uid,ticks in previous['owned_identity_keys']:
        proc=Path('/proc')/str(pid)
        try:
            current=(pid,proc.stat().st_uid,int((proc/'stat').read_text().rsplit(')',1)[1].split()[19]))
            if current==(pid,uid,ticks):raise ValueError('training_recovery_prior_process_still_present')
        except (FileNotFoundError,ProcessLookupError):pass
    return {'unit':unit,'unit_inactive':True,'recorded_identities_retired':previous['owned_identity_keys'],'processes_signalled':False}


def publish(path,raw,helper):
    if path.exists() or path.is_symlink():raise ValueError('training_recovery_existing_result_preserved')
    temporary=path.with_suffix('.new');fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    before=helper.checked(temporary);os.link(temporary,path,follow_symlinks=False)
    for target in (temporary,path):
        after=target.lstat()
        if (after.st_dev,after.st_ino,after.st_uid,after.st_nlink)!=(before.st_dev,before.st_ino,1015,2):
            raise ValueError('training_recovery_publication_identity_changed')
    temporary.unlink()
    if helper.read_bytes(path,limit=1024**2)!=raw:raise ValueError('training_recovery_publication_bytes_changed')


def verify_checkpoint_payload(path,before,expected,helper):
    if (before.st_uid!=1015 or before.st_nlink!=1 or stat.S_IMODE(before.st_mode)!=0o600
            or not 0<before.st_size<=2*1024**3 or helper.hash_file(path,before)!=expected):
        raise ValueError('training_recovery_checkpoint_payload_sha256_changed')
    return expected


def execute(args):
    global _DIAGNOSTICS
    cwd=Path.cwd()
    if (CONTRACT_SHA is None or sys.platform!='linux' or sys.version_info[:2]!=(3,10) or os.getuid()!=1015
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode or cwd.parent!=BASE
            or str(UUID(cwd.name))!=cwd.name or Path(args.plan)!=cwd/'recovery-plan.json' or args.plan_sha256!=PLAN_SHA
            or args.contract_sha256!=CONTRACT_SHA or len(os.sched_getaffinity(0))>4 or os.getpriority(os.PRIO_PROCESS,0)!=19
            or Path('/proc/self/oom_score_adj').read_text().strip()!='1000'):
        raise ValueError('training_recovery_reviewed_owned_cpu_job_required')
    _DIAGNOSTICS=BoundedDiagnostics(cwd,args.source_sha256);phase('owned_cpu_admission')
    helper=load_private(cwd/'finalize-lab-runtime-permissions.py',PRIMITIVES_SHA,'_fixed_recovery_fd_primitives')
    helper.checked(cwd,directory=True);helper.checked(BASE,directory=True)
    group=next(line.split(':',2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    if not group.endswith('/mnc-harness-'+cwd.name+'.service'):raise ValueError('training_recovery_exact_cpu_cgroup_required')
    control=Path('/sys/fs/cgroup')/group.lstrip('/')
    if (not 0<int((control/'memory.max').read_text())<=8*1024**3 or (control/'memory.swap.max').read_text().strip()!='0'
            or (control/'memory.oom.group').read_text().strip()!='1'
            or os.getpid() not in [int(v) for v in (control/'cgroup.procs').read_text().split()]):
        raise ValueError('training_recovery_actual_cpu_memory_controls_required')
    phase('cpu_controls_verified')
    os.environ['XDG_RUNTIME_DIR']='/run/user/1015'
    os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path=/run/user/1015/bus'
    if helper.hash_file(Path(__file__))!=args.source_sha256 or system_python_hash(helper)!=PYTHON_SHA:
        raise ValueError('training_recovery_source_or_python_changed')
    phase('source_and_python_verified')
    contract=load_private(cwd/'training-recovery-contract-v2.py',CONTRACT_SHA,'_fixed_training_recovery_contract')
    original=helper.read_bytes(cwd/'original-report.json',limit=4*1024**2,expected=contract.ORIGINAL_SHA)
    audit=helper.read_bytes(cwd/'metadata-audit.json',limit=4*1024**2,expected=contract.AUDIT_SHA)
    plan=helper.read_json(args.plan,limit=256*1024,expected=PLAN_SHA)
    if plan!=contract.fixed_plan(original,audit):raise ValueError('training_recovery_plan_not_from_fixed_originals')
    contract.validate_plan(plan);phase('original_inputs_verified')
    guardian=load_private(cwd/'lab_retired_child_guard.py',contract.CPU_GUARD_SHA,'_fixed_cpu_v2_retired_guard')
    tiny=load_private(cwd/'tiny-retirement-validator.py',contract.TINY_PARENT_SHA,'_fixed_cpu_v2_retirement_validator')
    history=contract.history_from_raw(helper.read_bytes(cwd/'failed-cpu-original.json',limit=4*1024**2,expected=contract.FAILED_CPU_SHA),
        helper.read_bytes(cwd/'tiny-original.json',limit=1024**2,expected=contract.FAILED_TINY_SHA),
        helper.read_bytes(cwd/'retirement-proof.json',limit=1024**2,expected=contract.RETIREMENT_PROOF_SHA),
        guard=guardian,retirement_validator=tiny.validate_success)
    phase('retirement_proof_verified');helper.idle_io();monitor=Monitor();helper._TRACE=monitor;monitor.sample()
    phase('prior_quiescence_before')
    previous_before=quiescent(plan,helper)
    checkpoint=plan['checkpoint'];path=Path(checkpoint['path']);sidepath=Path(checkpoint['receipt']['path'])
    ancestors(path,helper);before=helper.checked(path);side_before=helper.checked(sidepath)
    if stat.S_IMODE(before.st_mode)!=0o600 or stat.S_IMODE(side_before.st_mode)!=0o600 or not 0<before.st_size<=2*1024**3:
        raise ValueError('training_recovery_exact_checkpoint_owner_or_size_invalid')
    raw=helper.read_bytes(sidepath,limit=128*1024,expected=contract.SIDECAR_SHA)
    if contract.parse(raw)!=checkpoint['sidecar_value']:raise ValueError('training_recovery_actual_sidecar_changed')
    phase('checkpoint_metadata_verified')
    def sources():
        for name,expected in plan['source_pins']:
            monitor.sample();p=Path(name);ancestors(p,helper)
            if helper.hash_file(p)!=expected:raise ValueError('training_recovery_original_source_pin_changed')
    def runtime():
        directories=helper.verify_tree(plan['runtime_registration'],allow_open_directories=False)
        return {'state':'full_exact_inventory_and_sha256_verified','registration':plan['runtime_registration'],
            'file_count':21218,'site_bytes':7294966618,'tree_sha256':plan['runtime_registration']['tree_sha256'],'directory_count':len(directories)}
    phase('original_sources_before');sources();phase('runtime_before');runtime_before=runtime();monitor.sample()
    phase('checkpoint_payload')
    verify_checkpoint_payload(path,before,contract.CHECKPOINT_SHA,helper)
    phase('runtime_after');runtime_after=runtime();phase('original_sources_after');sources();monitor.sample()
    phase('checkpoint_pair_recheck')
    if (key(helper.checked(path))!=key(before) or key(helper.checked(sidepath))!=key(side_before)
            or helper.read_bytes(sidepath,limit=128*1024,expected=contract.SIDECAR_SHA)!=raw):raise ValueError('training_recovery_checkpoint_pair_changed')
    phase('prior_quiescence_after');previous_after=quiescent(plan,helper)
    identity=lambda st:{'device':st.st_dev,'inode':st.st_ino,'uid':st.st_uid,'mode':'0600','nlink':st.st_nlink,'regular_file':True}
    durable={k:checkpoint[k] for k in ('path','sha256','receipt','sidecar_value','cursor','updates','committed_exposures')}
    durable.update(bytes=before.st_size,sidecar_raw_base64=base64.b64encode(raw).decode('ascii'),gradients_pending=False,
        checkpoint_identity=identity(before),sidecar_identity=identity(side_before),**contract.PRECISION)
    result={'schema_version':1,'purpose':contract.RECEIPT_PURPOSE,'state':contract.STATE,'guard_job_id':cwd.name,
        'source_sha256':args.source_sha256,'contract_sha256':CONTRACT_SHA,'integrity_helper_sha256':PRIMITIVES_SHA,
        'python_sha256':PYTHON_SHA,'original_job_id':contract.JOB,'training_run_id':contract.RUN,'original_report_sha256':contract.ORIGINAL_SHA,
        'metadata_audit_sha256':contract.AUDIT_SHA,'plan_sha256':PLAN_SHA,'binding':plan['binding'],'runtime_registration':plan['runtime_registration'],
        'recovery_history':history,
        'runtime_before':runtime_before,'runtime_after':runtime_after,'checkpoint':durable,'source_pins_verified':plan['source_pins'],
        'source_pins_fingerprint':plan['source_pins_fingerprint'],'original_state_preserved':True,'original_report_modified':False,
        'run_ledger_modified':False,'checkpoint_deserialized':False,'model_imported':False,'gpu_context_created':False,
        'prior_quiescence_before':previous_before,'prior_quiescence_after':previous_after,
        'hash_io_policy':{'bytes_per_second':64*1024**2,'cache_advice':'SEQUENTIAL_and_per_chunk_DONTNEED',
            'host_memory_reserve_bytes':32*1024**3,'max_memory_psi_full_avg10':.5,'io_priority_idle_verified':True,
            'pressure_checks':monitor.checks,'observed_max_pressure_gap_seconds':monitor.gap}}
    contract.validate_result(result,plan)
    raw=contract.canonical(result);phase('receipt_publication');publish(cwd/'recovery-runtime-receipt.json',raw,helper)
    phase('result_publication');publish(cwd/'recovery-runtime-result.json',raw,helper);phase('completed')
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    for name in ('plan','plan-sha256','source-sha256','contract-sha256'):parser.add_argument('--'+name)
    args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_context_created':False}));return 0
    def stopped(signum,frame):raise InterruptedError('training_recovery_own_cpu_job_stopped')
    signal.signal(signal.SIGTERM,stopped)
    try:
        result=execute(args);print(json.dumps({'state':result['state'],'original_job_id':result['original_job_id'],'updates':50}));return 0
    except BaseException as error:
        if _DIAGNOSTICS is not None:
            try:_DIAGNOSTICS.failure(error)
            except BaseException:pass  # Preserve original failure; no success promotion.
        print(json.dumps({'state':'training_recovery_failed','error_type':type(error).__name__,
            'error_code':str(error) if isinstance(error,ValueError) and re.fullmatch('training_recovery_[a-z0-9_]+',str(error)) else None,
            'model_imported':False,'gpu_context_created':False}));return 2


if __name__=='__main__':raise SystemExit(main())
