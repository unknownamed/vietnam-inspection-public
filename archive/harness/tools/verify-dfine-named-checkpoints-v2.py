"""Version 2 owned CPU named epochs across reviewed same-run recovery.

No model/package code, checkpoint deserialization, CUDA or network calls.
Only a completed pinned training lineage can authorize the three paths.
"""
from __future__ import annotations
import argparse
import ctypes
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
from uuid import UUID

BASE=Path('/tmp/mnc-harness-1015')
UID=1015
PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
TRAIN_GUARD_SHA='d130a62de16c913a8aae093f6c0d374f42a49315e10d0630632e94e7a2ee1f9c'
RECOVERY_CONTRACT_SHA='8f3e58e4f7bef6155cc6e7d6d39303aecbefe0f61f9ca530859a8a6701a7e1b8'
SHA=re.compile(r'[0-9a-f]{64}\Z')
RATE=64*1024**2
RESERVE=32*1024**3
DEADLINE_SECONDS=180


def key(info):return (info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns)


def checked(path,*,directory=False,private=True):
    path=Path(path);info=path.lstat()
    if (not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode))
        or getattr(info,'st_file_attributes',0)&0x400 or not directory and info.st_nlink!=1
        or private and (info.st_uid!=UID or stat.S_IMODE(info.st_mode)!=(0o700 if directory else 0o600))):
        raise ValueError('named_verifier_private_path_invalid')
    return info


def private_ancestors(path):
    path=Path(path)
    if not path.is_relative_to(BASE):raise ValueError('named_verifier_path_outside_owned_root')
    # Check every actual parent without following symlinks.
    for parent in path.parents:
        if parent==BASE or parent.is_relative_to(BASE):checked(parent,directory=True)
    return checked(path,directory=True)


class Reader:
    def __init__(self,*,clock=time.monotonic,sleeper=time.sleep,pressure=None):
        self.clock=clock;self.sleep=sleeper;self.started=clock();self.total=0;self.checks=0;self.pressure=pressure or self.host_pressure
    def host_pressure(self):
        available=next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
        full=next(line for line in Path('/proc/pressure/memory').read_text().splitlines() if line.startswith('full '))
        avg=float(dict(item.split('=',1) for item in full.split()[1:])['avg10'])
        if available<RESERVE or not 0<=avg<=.5:raise ValueError('named_verifier_host_pressure_stop_ours_first')
    def monitor(self):
        if self.clock()-self.started>DEADLINE_SECONDS:raise ValueError('named_verifier_deadline')
        self.pressure();self.checks+=1
    def read(self,path,*,limit,expected=None,collect=True,private=True):
        path=Path(path);before=checked(path,private=private)
        if before.st_size>limit:raise ValueError('named_verifier_file_size_limit')
        value=hashlib.sha256();done=0;blocks=[]
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as stream:
            if key(os.fstat(stream.fileno()))!=key(before):raise ValueError('named_verifier_fd_identity_changed')
            if not all(hasattr(os,name) for name in ('posix_fadvise','POSIX_FADV_SEQUENTIAL','POSIX_FADV_DONTNEED')):
                raise ValueError('named_verifier_cache_advice_unavailable')
            os.posix_fadvise(stream.fileno(),0,0,os.POSIX_FADV_SEQUENTIAL)
            while True:
                self.monitor();block=stream.read(1024*1024)
                if not block:break
                value.update(block);offset=done;done+=len(block);self.total+=len(block)
                if done>limit:raise ValueError('named_verifier_file_grew')
                if collect:blocks.append(block)
                os.posix_fadvise(stream.fileno(),offset,len(block),os.POSIX_FADV_DONTNEED)
                delay=self.total/RATE-(self.clock()-self.started)
                if delay>0:self.sleep(delay)
            os.posix_fadvise(stream.fileno(),0,0,os.POSIX_FADV_DONTNEED)
            if key(os.fstat(stream.fileno()))!=key(before) or key(checked(path,private=private))!=key(before):
                raise ValueError('named_verifier_file_changed_after_hash')
        sha=value.hexdigest()
        if expected is not None and sha!=expected:raise ValueError('named_verifier_file_sha256_changed')
        return {'raw':b''.join(blocks) if collect else None,'sha256':sha,'bytes':done,'stat':before}


def load_source(path,expected,name,reader):
    row=reader.read(path,limit=256*1024,expected=expected)
    module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(row['raw'],str(path),'exec'),module.__dict__)
    return module


def original_quiescence(chunk,reader):
    spec=chunk['spec'];reader.monitor()
    result=subprocess.run(['/usr/bin/systemctl','--user','show',spec.unit,'--property=ActiveState,LoadState,ControlGroup'],
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=3)
    if len(result.stdout)>16384:raise ValueError('named_verifier_unit_readback_limit')
    fields=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
    if fields.get('ActiveState') not in ('inactive','failed') or fields.get('LoadState') not in ('loaded','not-found','masked'):
        raise ValueError('named_verifier_source_training_unit_active_or_unknown')
    receipt=chunk['report']['post_exit_audit']['receipt'];group=receipt['guardian']['cgroup']
    cgroup=Path('/sys/fs/cgroup')/group.lstrip('/')
    if cgroup.exists() and (cgroup/'cgroup.procs').read_text().split():raise ValueError('named_verifier_source_cgroup_not_empty')
    if fields.get('ControlGroup') and fields['ControlGroup']!=group:raise ValueError('named_verifier_source_cgroup_changed')
    retired=[]
    for pid,uid,start in receipt['owned_identity_keys']:
        root=Path('/proc')/str(pid)
        try:
            actual_uid=root.stat().st_uid
            actual_start=int((root/'stat').read_text().rsplit(')',1)[1].split()[19])
            if (pid,actual_uid,actual_start)==(pid,uid,start):raise ValueError('named_verifier_source_process_still_present')
        except (FileNotFoundError,ProcessLookupError):pass
        retired.append([pid,uid,start])
    return {'job_id':spec.job_id,'unit_inactive':True,'cgroup_empty':True,'recorded_identities_retired':retired,
        'processes_signalled':False,'observed_monotonic':reader.clock()}


def verify_epoch(expected,plan,contract,reader):
    path=Path(expected['checkpoint_path']);receipt=Path(expected['receipt_path']);private_ancestors(path.parent)
    # Saving latest followed by the named pair is not one transaction. Record
    # either absent member honestly; never borrow the latest file or replay.
    exists=[p.exists() or p.is_symlink() for p in (path,receipt)]
    if not all(exists):
        for p,present in zip((path,receipt),exists):
            if present:checked(p)
        return {**expected,'status':'missing','reason':'named_snapshot_absent_after_clean_chunk','checkpoint':None,'sidecar':None,
            'checkpoint_present':exists[0],'sidecar_present':exists[1]},None
    meta=reader.read(receipt,limit=128*1024);side=contract.parse(meta['raw'])
    if (not contract.precision_matches(side) or side.get('schema_version')!=1 or side.get('path')!=path.name
        or side.get('purpose')!='training' or side.get('binding')!=plan['binding']
        or side.get('settings_sha256')!=plan['binding']['settings_sha256'] or side.get('gradients_pending') is not False
        or not SHA.fullmatch(side.get('sha256','')) or any(side.get(k)!=expected[k] for k in ('cursor','updates','committed_exposures'))):
        raise ValueError('named_verifier_named_sidecar_contract_invalid')
    data=reader.read(path,limit=contract.MAX_CHECKPOINT_BYTES,expected=side['sha256'],collect=False)
    if not data['bytes']:raise ValueError('named_verifier_empty_checkpoint')
    if reader.read(receipt,limit=128*1024,expected=meta['sha256'])['raw']!=meta['raw']:
        raise ValueError('named_verifier_sidecar_changed_after_checkpoint')
    identity=lambda st:{'device':st.st_dev,'inode':st.st_ino,'uid':st.st_uid,'mode':'0600','nlink':st.st_nlink,'regular_file':True}
    row={**expected,'status':'verified','reason':None,'checkpoint':{'sha256':data['sha256'],'bytes':data['bytes'],
        'full_byte_sha256_verified':True,'identity':identity(data['stat'])},
        'sidecar':{'sha256':meta['sha256'],'bytes':meta['bytes'],'value':side,'identity':identity(meta['stat'])}}
    return row,{path:data['stat'],receipt:meta['stat']}


def verify(bundle,contract,guard,reader,cwd,source_sha256,contract_sha256,recovery_contract):
    plan,chunks=contract.validate_lineage(bundle,guard,recovery_contract);directories={};proofs=[]
    recovery_report=contract.parse(contract.decode_pin(bundle['recovery']['cpu_report'],contract.MAX_REPORT_BYTES))
    recovery_chunk={'spec':contract.typed_spec(recovery_report['spec'],guard),'report':recovery_report}
    recovery_pin=plan['recovery_cpu']['receipt'];recovery_path=Path(recovery_pin['path']);private_ancestors(recovery_path.parent)
    recovery_before=original_quiescence(recovery_chunk,reader)
    published=reader.read(recovery_path,limit=1024*1024,expected=recovery_pin['sha256'])
    if (published['bytes']!=recovery_pin['bytes'] or contract.parse(published['raw'])!=recovery_report['post_exit_audit']['recovery_runtime_receipt']):
        raise ValueError('named_verifier_actual_recovery_receipt_changed')
    selected={row['source_job_id'] for row in plan['epochs']}
    sources=[chunk for chunk in chunks if chunk['job_id'] in selected]
    for chunk in sources:
        folder=BASE/chunk['job_id']/'training';private_ancestors(folder)
        directories[folder]=checked(folder,directory=True);proofs.append(original_quiescence(chunk,reader))
    rows=[];files={}
    for expected in plan['epochs']:
        row,infos=verify_epoch(expected,plan,contract,reader);rows.append(row)
        if infos:files.update(infos)
    if any(key(checked(p))!=key(st) for p,st in files.items()):raise ValueError('named_verifier_artifact_changed_before_publication')
    if any(key(checked(p,directory=True))!=key(st) for p,st in directories.items()):raise ValueError('named_verifier_source_directory_changed')
    # Repeat kernel/PID retirement checks after all checkpoint hashing.
    after=[original_quiescence(chunk,reader) for chunk in sources]
    if reader.read(recovery_path,limit=1024*1024,expected=recovery_pin['sha256'])['raw']!=published['raw']:
        raise ValueError('named_verifier_recovery_receipt_changed_after_hash')
    recovery_after=original_quiescence(recovery_chunk,reader)
    verified=[row['epoch'] for row in rows if row['status']=='verified'];missing=[row['epoch'] for row in rows if row['status']=='missing']
    result={'schema_version':1,'state':'dfine_named_checkpoint_inventory_verified','purpose':contract.PURPOSE,
        'guard_job_id':cwd.name,'owner_uid':UID,'source_sha256':source_sha256,'contract_source_sha256':contract_sha256,
        'training_guard_sha256':TRAIN_GUARD_SHA,'python_sha256':PYTHON_SHA,'plan':plan,'epochs':rows,
        'verified_epochs':verified,'missing_epochs':missing,'all_named_epochs_verified':not missing,
        'source_quiescence_before':proofs,'source_quiescence_after':after,
        'recovery_receipt_readback':{**recovery_pin,'verified_before_and_after':True},'original_failure':plan['original_failure'],
        'recovery_cpu_quiescence_before':recovery_before,'recovery_cpu_quiescence_after':recovery_after,
        'checkpoint_deserialized':False,'model_imported':False,'gpu_context_created':False,
        'performance_targets_achieved':False,'factory_qualified':False,
        'hash_io_policy':{'bytes_per_second':RATE,'cache_advice':'SEQUENTIAL_and_per_chunk_DONTNEED',
            'io_priority_idle_verified':True,'sha256_bytes_actually_read':sum(row['checkpoint']['bytes'] for row in rows if row['status']=='verified'),
            'host_pressure_checks':reader.checks,'host_memory_reserve_bytes':RESERVE,'max_memory_psi_full_avg10':.5,
            'deadline_seconds':DEADLINE_SECONDS,'peak_checkpoint_buffer_bytes':1024*1024}}
    contract.validate_inventory(result,plan)
    return result


def idle_io():
    if sys.platform!='linux' or os.uname().machine!='x86_64':raise ValueError('named_verifier_idle_io_platform_unsupported')
    lib=ctypes.CDLL(None,use_errno=True)
    if lib.syscall(251,1,os.getpid(),3<<13)!=0 or lib.syscall(252,1,os.getpid())!=3<<13:
        raise ValueError('named_verifier_idle_io_unverified')


def atomic(path,value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    if path.exists() or path.is_symlink():raise ValueError('named_verifier_prior_result_preserved')
    temporary=path.with_suffix('.tmp')
    fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if path.exists() or path.is_symlink():raise ValueError('named_verifier_result_publication_race')
    os.link(temporary,path,follow_symlinks=False);temporary.unlink()
    before=checked(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        if key(os.fstat(stream.fileno()))!=key(before) or stream.read(len(raw)+1)!=raw:
            raise ValueError('named_verifier_published_result_changed')
        if key(os.fstat(stream.fileno()))!=key(before) or key(checked(path))!=key(before):
            raise ValueError('named_verifier_published_result_identity_changed')


def execute(args):
    if (sys.platform!='linux' or sys.version_info[:2]!=(3,10) or os.getuid()!=UID
        or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
        raise ValueError('named_verifier_isolated_no_site_linux_cp310_required')
    cwd=Path.cwd()
    if (cwd.parent!=BASE or str(UUID(cwd.name))!=cwd.name or Path(args.bundle)!=cwd/'named-checkpoint-lineage-v2.json'
        or not SHA.fullmatch(args.source_sha256 or '') or not SHA.fullmatch(args.contract_sha256 or '')
        or not SHA.fullmatch(args.bundle_sha256 or '')
        or args.python_sha256!=PYTHON_SHA or len(os.sched_getaffinity(0))>4
        or os.getpriority(os.PRIO_PROCESS,0)!=19 or Path('/proc/self/oom_score_adj').read_text().strip()!='1000'):
        raise ValueError('named_verifier_owned_cpu_guard_required')
    private_ancestors(cwd)
    group=next(line.split(':',2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    if not group.endswith('/mnc-harness-'+cwd.name+'.service'):raise ValueError('named_verifier_private_cpu_cgroup_required')
    cgroup=Path('/sys/fs/cgroup')/group.lstrip('/')
    if (not 0<int((cgroup/'memory.max').read_text())<=8*1024**3
        or (cgroup/'memory.swap.max').read_text().strip()!='0'
        or (cgroup/'memory.oom.group').read_text().strip()!='1'
        or os.getpid() not in [int(v) for v in (cgroup/'cgroup.procs').read_text().split()]):
        raise ValueError('named_verifier_private_cpu_memory_controls_required')
    idle_io();reader=Reader()
    reader.read(Path(__file__),limit=256*1024,expected=args.source_sha256)
    python=Path('/usr/bin/python3.10');info=checked(python,private=False)
    if info.st_uid!=0 or stat.S_IMODE(info.st_mode)&0o022 or python.resolve()!=python:
        raise ValueError('named_verifier_root_owned_python_required')
    reader.read(python,limit=32*1024**2,expected=PYTHON_SHA,private=False,collect=False)
    contract=load_source(cwd/'named-checkpoint-contract-v2.py',args.contract_sha256,'_named_checkpoint_contract',reader)
    guard=load_source(cwd/'lab_training_guard_v4.py',TRAIN_GUARD_SHA,'_named_checkpoint_training_guard',reader)
    recovery_contract=load_source(cwd/'training-recovery-contract.py',RECOVERY_CONTRACT_SHA,'_named_checkpoint_recovery_contract',reader)
    raw=reader.read(Path(args.bundle),limit=contract.MAX_BUNDLE_BYTES,expected=args.bundle_sha256)['raw'];bundle=contract.parse(raw)
    if contract.digest(raw)!=contract.fingerprint(bundle):raise ValueError('named_verifier_canonical_lineage_bytes_required')
    result=verify(bundle,contract,guard,reader,cwd,args.source_sha256,args.contract_sha256,recovery_contract)
    # Sources and input bytes remain fixed across the full scan.
    reader.read(Path(__file__),limit=256*1024,expected=args.source_sha256)
    reader.read(cwd/'named-checkpoint-contract-v2.py',limit=256*1024,expected=args.contract_sha256)
    reader.read(cwd/'lab_training_guard_v4.py',limit=256*1024,expected=TRAIN_GUARD_SHA)
    reader.read(cwd/'training-recovery-contract.py',limit=256*1024,expected=RECOVERY_CONTRACT_SHA)
    reader.read(Path(args.bundle),limit=contract.MAX_BUNDLE_BYTES,expected=args.bundle_sha256,collect=False)
    atomic(cwd/'named-checkpoint-inventory.json',result)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    for name in ('bundle','bundle-sha256','contract-sha256','source-sha256','python-sha256'):parser.add_argument('--'+name)
    args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_context_created':False}));return 0
    if hasattr(signal,'alarm'):signal.alarm(DEADLINE_SECONDS+5)
    try:
        result=execute(args);print(json.dumps({'state':result['state'],'verified_epochs':result['verified_epochs'],'missing_epochs':result['missing_epochs']}));return 0
    except Exception as error:
        failure={'schema_version':1,'state':'named_checkpoint_verification_failed','error_type':type(error).__name__,
            'error_code':str(error) if isinstance(error,ValueError) and re.fullmatch('named_[a-z0-9_]+',str(error)) else None,
            'model_imported':False,'gpu_context_created':False,'inventory_published':None}
        try:
            cwd=Path.cwd()
            if cwd.parent==BASE and str(UUID(cwd.name))==cwd.name:checked(cwd,directory=True);atomic(cwd/'named-checkpoint-failure.json',failure)
        except Exception:pass
        print(json.dumps(failure));return 2
    finally:
        if hasattr(signal,'alarm'):signal.alarm(0)


if __name__=='__main__':raise SystemExit(main())
