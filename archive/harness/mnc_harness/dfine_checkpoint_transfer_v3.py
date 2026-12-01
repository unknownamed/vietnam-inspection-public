"""Fixed 450-update checkpoint byte transfer; no tensors, models or remote writes.

The pinned CPU receipt supplies the actual remote modes/identities. A single
SFTP stream is hashed locally; the remote helper reads small metadata only.
Windows Job ownership is supplied by the separate reviewed parent.
"""
from __future__ import annotations
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import time
from uuid import UUID, uuid4

ROOT='/tmp/mnc-harness-1015'
JOB='00000000-0000-4000-8000-45db37dc376a'
PLAN_SHA='1a7dedb183a5b7e5fdf6907d9b595405b0b81d2cd1b300b1478ac970a6d28a71'
CPU_REPORT_SHA='6b104154778985296e25a136e03be98203ba494893d2a2cb7d0745a67753304c'
GENERATION='checkpoint-u00000450-bf7662ffb8244b5cac01812e0e893eed'
PAYLOAD_SHA='f5ca5b0cc4fd2d4dd94bea8b24ba3ff8039704cedd551c8fd02e7735b06219d9'
PAYLOAD_BYTES=751602840
RATE=16*1024**2
CHUNK=256*1024
TIMEOUT=300
MAX_OBSERVATION_GAP=2.
DISK_RESERVE=16*1024**3
HOST_RESERVE=4*1024**3
JOB_MEMORY=4*1024**3
PURPOSE='fixed_450_checkpoint_readonly_byte_transfer_v1'
SHA=re.compile(r'[0-9a-f]{64}\Z')


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def parse(raw):
    def pairs(rows):
        value={}
        for k,v in rows:
            if k in value:raise ValueError('checkpoint_transfer_duplicate_json_key')
            value[k]=v
        return value
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('checkpoint_transfer_nonfinite_json')))


def plain(path):
    path=Path(path).absolute()
    for item in (path,*path.parents):
        if item.is_symlink() or item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('checkpoint_transfer_local_alias_forbidden')
    return path


def key(info):
    # On Windows stat(filename.exe) synthesizes execute bits that fstat lacks.
    # Type/reparse/link checks remain separate; native volume+file ID is retained.
    return (info.st_dev,info.st_ino,info.st_nlink,info.st_size,info.st_mtime_ns)
def read(path,limit=4*1024**2,pin=None):
    path=plain(path);before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=limit:
        raise ValueError('checkpoint_transfer_local_metadata_type_or_limit')
    with path.open('rb') as f:
        first=os.fstat(f.fileno());raw=f.read(limit+1);last=os.fstat(f.fileno())
    if len(raw)>limit or any(key(s)!=key(before) for s in (first,last,path.lstat())) or pin is not None and digest(raw)!=pin:
        raise ValueError('checkpoint_transfer_local_metadata_changed')
    return raw


def write_new(path,value):
    path=plain(path)
    with path.open('xb') as f:f.write(canonical(value));f.flush();os.fsync(f.fileno())


def expected_context(plan_raw,cpu_raw,project):
    """Exact original report bytes are authority, rather than new bool claims."""
    if digest(plan_raw)!=PLAN_SHA or digest(cpu_raw)!=CPU_REPORT_SHA:
        raise ValueError('checkpoint_transfer_original_plan_or_cpu_report_changed')
    plan=parse(plan_raw);cpu=parse(cpu_raw);audit=cpu['post_exit_audit'];receipt=audit['observability_generation_receipt']
    payload=plan['payload'];folder=plain(Path(project)/'runtime/dfine-development/local-windows-source-450-v1')
    if (plan.get('purpose')!='verified_checkpoint_source_transfer_plan_only' or plan.get('source_GPU_job_id')!=JOB
            or plan.get('updates')!=450 or plan.get('committed_exposures')!=7130 or plan.get('cursor')!={'epoch':7,'index':144}
            or payload!={'remote_path':ROOT+'/'+JOB+'/training/checkpoints/'+GENERATION+'.pth','sha256':PAYLOAD_SHA,
                'bytes':PAYLOAD_BYTES,'local_destination':str(folder/'payload/source-checkpoint.pth')}
            or cpu.get('state')!='observability_generation_cpu_and_cleanup_verified' or cpu.get('cleanup_verified') is not True
            or cpu.get('ssh_connection_closed') is not True or cpu.get('exit_code')!=0
            or type(cpu.get('remaining_cgroup_processes')) is not int or cpu['remaining_cgroup_processes']!=0
            or type(cpu.get('remaining_owned_gpu_processes')) is not int or cpu['remaining_owned_gpu_processes']!=0
            or audit.get('source_pins_unchanged') is not True or audit.get('post_metadata_fresh_audit_verified') is not True
            or any(cpu.get(k) is not False for k in ('checkpoint_deserialized','model_imported','gpu_used','run_ledger_modified','original_report_modified'))):
        raise ValueError('checkpoint_transfer_qualified_origin_required')
    durable=receipt['durable_checkpoint']
    if any(durable.get(k)!=v for k,v in {'path':payload['remote_path'],'sha256':PAYLOAD_SHA,'bytes':PAYLOAD_BYTES,
            'binding':plan['source_binding'],'updates':450,'committed_exposures':7130,'cursor':plan['cursor']}.items()):
        raise ValueError('checkpoint_transfer_original_durable_binding_changed')
    facts={r['path']:r for r in [*receipt['metadata_after'].values(),*receipt['related_metadata_after']]}
    metadata=[]
    for row in plan['publication_metadata']:
        actual=facts[row['source_path']]
        if actual['sha256']!=row['sha256'] or actual['bytes']!=row['bytes']:
            raise ValueError('checkpoint_transfer_publication_pin_changed')
        if not plain(row['local_path']).is_relative_to(folder/'publication') or digest(read(row['local_path'],16384))!=row['sha256']:
            raise ValueError('checkpoint_transfer_local_snapshot_changed')
        metadata.append({'path':row['source_path'],'bytes':row['bytes'],'sha256':row['sha256'],'identity':actual['identity']})
    payload_fact=next(r for r in receipt['related_payloads_after'] if r['path']==payload['remote_path'])
    if payload_fact['bytes']!=PAYLOAD_BYTES or len(metadata)!=4 or len({r['path'] for r in metadata})!=4:
        raise ValueError('checkpoint_transfer_original_inventory_changed')
    original=parse(__import__('base64').b64decode(cpu['original_training_report_raw_base64'],validate=True))
    identities=original['post_exit_audit']['receipt'].get('owned_identity_keys')
    # A positive CPU quiescence result already retained these exact original keys.
    retired=receipt['prior_quiescence_after']['recorded_identities_retired']
    if identities is None:identities=retired
    if sorted(identities)!=sorted(retired):raise ValueError('checkpoint_transfer_original_identity_keys_changed')
    guardian=original['post_exit_audit']['receipt']['guardian']
    return {'plan':plan,'metadata':metadata,'payload_identity':payload_fact['identity'],
        'source_unit':'mnc-harness-'+JOB+'.service','source_cgroup':guardian['cgroup'],'owned_identity_keys':identities,
        'audit_guard_path':cpu['spec']['guardian_path'],'audit_guard_sha256':cpu['spec']['guardian_sha256'],
        'source_cpu_report_sha256':CPU_REPORT_SHA,'transfer_plan_sha256':PLAN_SHA}


def validate_observation(value,context):
    if (type(value) is not dict or value.get('source_unit')!=context['source_unit']
            or value.get('unit_inactive') is not True or value.get('cgroup_members')!=[]
            or value.get('owned_cwd_processes')!=[] or value.get('proc_scan_complete') is not True
            or value.get('recorded_identities_retired')!=context['owned_identity_keys']
            or value.get('metadata')!=context['metadata'] or value.get('payload_identity')!=context['payload_identity']
            or type(value.get('payload_stat_key')) is not list or len(value['payload_stat_key'])!=8
            or any(type(v) is not int for v in value['payload_stat_key'])
            or value.get('source_pins_unchanged') is not True or value.get('io_priority_idle_verified') is not True
            or value.get('remote_cpu_count')!=4 or value.get('remote_nice')!=19
            or type(value.get('load_per_cpu')) not in (int,float) or not math.isfinite(value['load_per_cpu']) or not 0<=value['load_per_cpu']<=.5
            or type(value.get('available_ram_bytes')) is not int or value['available_ram_bytes']<32*1024**3
            or type(value.get('memory_psi_full_avg10')) not in (int,float) or not math.isfinite(value['memory_psi_full_avg10'])
            or not 0<=value['memory_psi_full_avg10']<=.5
            or type(value.get('python_stat_key')) is not list or len(value['python_stat_key'])!=8
            or any(type(v) is not int for v in value['python_stat_key']) or type(value.get('python_byte_sha_verified')) is not bool
            or any(value.get(k) is not False for k in ('model_imported','gpu_used','remote_files_modified','processes_signalled'))):
        raise ValueError('checkpoint_transfer_fresh_source_safety_unverified')
    return value


# Fixed stdlib helper. No SFTP write, .pth loading, payload hashing or GPU API.
# Each invocation is alarm bounded; systemctl is a reaped, timed read-only child.
REMOTE_OBSERVATION=r'''
import os,sys,json,pathlib,stat,time,hashlib,signal,subprocess,ctypes,platform,types
c=json.loads(c);signal.alarm(4)
if os.getuid()!=1015 or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:
    raise ValueError('owned_transfer_nosite_uid_required')
root=pathlib.Path('/tmp/mnc-harness-1015');cwd=root/'00000000-0000-4000-8000-45db37dc376a'
def directory(p):
    s=p.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=1015 or stat.S_IMODE(s.st_mode)!=0o700:
        raise ValueError('owned_transfer_private_directory_required')
def parents(p):
    if not p.is_relative_to(root):raise ValueError('owned_transfer_path_escape')
    for v in p.parents:
        directory(v)
        if v==root:break
directory(root);directory(cwd)
available=sorted(os.sched_getaffinity(0))
if len(available)<4:raise ValueError('owned_transfer_four_cpu_unavailable')
os.sched_setaffinity(0,available[:4]);os.nice(max(0,19-os.getpriority(os.PRIO_PROCESS,0)))
if platform.machine()!='x86_64':raise ValueError('owned_transfer_idle_io_unsupported')
libc=ctypes.CDLL(None,use_errno=True)
if libc.syscall(251,1,0,3<<13)!=0 or libc.syscall(252,1,0)!=(3<<13):raise ValueError('owned_transfer_idle_io_unverified')
memory=dict(line.split(':',1) for line in pathlib.Path('/proc/meminfo').read_text().splitlines())
available_ram=int(memory['MemAvailable'].split()[0])*1024
full=next(v for v in pathlib.Path('/proc/pressure/memory').read_text().splitlines() if v.startswith('full '))
psi=float(dict(p.split('=',1) for p in full.split()[1:])['avg10']);load=os.getloadavg()[0]/(os.cpu_count() or 1)
if (not __import__('math').isfinite(psi) or not 0<=psi<=.5 or available_ram<32*1024**3
    or not __import__('math').isfinite(load) or not 0<=load<=.5):
    raise ValueError('owned_transfer_ours_stop_first_host_pressure')
def identity(s):return {'device':s.st_dev,'inode':s.st_ino,'uid':s.st_uid,'mode':format(stat.S_IMODE(s.st_mode),'04o'),
    'nlink':s.st_nlink,'regular_file':stat.S_ISREG(s.st_mode)}
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def small(path,limit,sha,expected=None,root_python=False):
    p=pathlib.Path(path)
    if not root_python:parents(p)
    before=p.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>limit
        or root_python and (p!=pathlib.Path('/usr/bin/python3.10') or before.st_uid!=0 or before.st_mode&0o022)
        or not root_python and (before.st_uid!=1015 or before.st_mode&0o022)
        or expected is not None and identity(before)!=expected):raise ValueError('owned_transfer_file_identity_changed')
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        if key(os.fstat(f.fileno()))!=key(before):raise ValueError('owned_transfer_fd_changed')
        raw=f.read(limit+1)
        if key(os.fstat(f.fileno()))!=key(before):raise ValueError('owned_transfer_fd_changed')
    if key(p.lstat())!=key(before) or len(raw)>limit or hashlib.sha256(raw).hexdigest()!=sha:
        raise ValueError('owned_transfer_metadata_sha_changed')
    return raw
guard_raw=small(c['audit_guard_path'],256*1024,c['audit_guard_sha256'])
python_path=pathlib.Path('/usr/bin/python3.10');python_info=python_path.lstat()
if not stat.S_ISREG(python_info.st_mode) or python_info.st_uid!=0 or python_info.st_nlink!=1 or python_info.st_mode&0o022:
    raise ValueError('owned_transfer_root_python_unverified')
if c['verify_python_hash']:
    small(str(python_path),8*1024**2,'a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae',root_python=True)
module=types.ModuleType('_fixed_transfer_guard');module.__file__=c['audit_guard_path'];sys.modules[module.__name__]=module
exec(compile(guard_raw,c['audit_guard_path'],'exec'),module.__dict__)
bus=pathlib.Path('/run/user/1015');b=bus.lstat();socket=(bus/'bus').lstat()
if not stat.S_ISDIR(b.st_mode) or b.st_uid!=1015 or stat.S_IMODE(b.st_mode)!=0o700 or not stat.S_ISSOCK(socket.st_mode) or socket.st_uid!=1015:
    raise ValueError('owned_transfer_user_bus_unverified')
env={'XDG_RUNTIME_DIR':str(bus),'DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1015/bus','PATH':'/usr/bin:/bin'}
shown=subprocess.run(['/usr/bin/systemctl','--user','show',c['source_unit'],'--property=ActiveState,LoadState,ControlGroup'],
    env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=1)
fields=dict(v.split('=',1) for v in shown.stdout.splitlines() if '=' in v)
if (shown.returncode not in (0,1) or fields.get('ActiveState') not in ('inactive','failed')
    or fields.get('LoadState') not in ('loaded','not-found','masked') or fields.get('ControlGroup','') not in ('',c['source_cgroup'])):
    raise ValueError('owned_transfer_source_unit_not_quiescent')
group=pathlib.Path('/sys/fs/cgroup')/c['source_cgroup'].lstrip('/')
if not c['source_cgroup'].endswith('/'+c['source_unit']) or '/user-1015.slice/' not in c['source_cgroup']:
    raise ValueError('owned_transfer_source_cgroup_changed')
members=[int(v) for v in (group/'cgroup.procs').read_text().split()] if group.exists() else []
if members:raise ValueError('owned_transfer_source_cgroup_not_empty')
keys={tuple(v) for v in c['owned_identity_keys']}
for pid,uid,start in keys:
    try:
        if module.read_process_key(pid)==(pid,uid,start):raise ValueError('owned_transfer_recorded_process_still_live')
    except (FileNotFoundError,ProcessLookupError):pass
unrelated=0
for proc in pathlib.Path('/proc').iterdir():
    if not proc.name.isdigit():continue
    try:
        if proc.stat().st_uid!=1015:continue
        first=module.read_process_key(int(proc.name));groups=(proc/'cgroup').read_text()
        own_group=any(v.split(':',2)[-1].endswith('/'+c['source_unit']) for v in groups.splitlines())
        try:where=os.readlink(proc/'cwd')
        except PermissionError:
            if first in keys or own_group:raise ValueError('owned_transfer_process_ownership_unknown')
            where=None;unrelated+=1
        if (first in keys or own_group or where==str(cwd) or where is not None and where.startswith(str(cwd)+'/')):
            raise ValueError('owned_transfer_source_process_still_live')
        if first!=module.read_process_key(int(proc.name)) or groups!=(proc/'cgroup').read_text():
            raise ValueError('owned_transfer_proc_observation_changed')
    except (FileNotFoundError,ProcessLookupError):pass
metadata=[]
for row in c['metadata']:
    small(row['path'],16384,row['sha256'],row['identity']);metadata.append(row)
p=pathlib.Path(c['plan']['payload']['remote_path']);parents(p);s=p.lstat()
if identity(s)!=c['payload_identity'] or s.st_size!=c['plan']['payload']['bytes'] or s.st_mode&0o022:
    raise ValueError('owned_transfer_payload_identity_changed')
print(json.dumps({'source_unit':c['source_unit'],'unit_inactive':True,'cgroup_members':[],
    'owned_cwd_processes':[],'proc_scan_complete':True,'recorded_identities_retired':c['owned_identity_keys'],
    'metadata':metadata,'payload_identity':identity(s),'payload_stat_key':key(s),'source_pins_unchanged':True,
    'io_priority_idle_verified':True,'remote_cpu_count':len(os.sched_getaffinity(0)),
    'remote_nice':os.getpriority(os.PRIO_PROCESS,0),'available_ram_bytes':available_ram,'memory_psi_full_avg10':psi,'load_per_cpu':load,
    'python_stat_key':key(python_info),'python_byte_sha_verified':c['verify_python_hash'],
    'unrelated_inaccessible_cwd_count':unrelated,'model_imported':False,'gpu_used':False,'remote_files_modified':False,'processes_signalled':False}))
signal.alarm(0)
'''


def transfer(client,context,part,*,observe,host_check,clock=time.monotonic,sleep=time.sleep):
    """Single read, bounded chunks; fake-SFTP tests exercise this exact path."""
    payload=context['plan']['payload'];part=plain(part)
    before=validate_observation(observe('before'),context);last=clock();started=last;checks=1;maximum=0.;done=0;h=hashlib.sha256()
    if before['python_byte_sha_verified'] is not True:raise ValueError('checkpoint_transfer_root_python_byte_sha_required')
    sftp=stream=None
    try:
        sftp=client.open_sftp();stream=sftp.file(payload['remote_path'],'rb');stream.settimeout(1.)
        with part.open('xb') as out:
            while done<payload['bytes']:
                now=clock();maximum=max(maximum,now-last)
                if now-started>TIMEOUT or maximum>MAX_OBSERVATION_GAP:raise ValueError('checkpoint_transfer_deadline_or_observation_gap')
                if now-last>=.5:
                    current=validate_observation(observe('during'),context);checks+=1
                    maximum=max(maximum,clock()-last)
                    if maximum>MAX_OBSERVATION_GAP:raise ValueError('checkpoint_transfer_deadline_or_observation_gap')
                    if current['payload_stat_key']!=before['payload_stat_key'] or current['python_stat_key']!=before['python_stat_key']:
                        raise ValueError('checkpoint_transfer_remote_payload_changed')
                    last=clock()
                host_check(payload['bytes']-done)
                block=stream.read(min(CHUNK,payload['bytes']-done))
                if type(block) is not bytes or not block or len(block)>min(CHUNK,payload['bytes']-done):raise ValueError('checkpoint_transfer_short_stream')
                out.write(block);h.update(block);done+=len(block)
                delay=done/RATE-(clock()-started)
                if delay>0:sleep(delay)
            if stream.read(1):raise ValueError('checkpoint_transfer_extra_stream_bytes')
            out.flush();os.fsync(out.fileno());identity=key(os.fstat(out.fileno()))
        after=validate_observation(observe('after'),context);checks+=1
        if (clock()-last>MAX_OBSERVATION_GAP or before['payload_stat_key']!=after['payload_stat_key']
                or before['python_stat_key']!=after['python_stat_key'] or after['python_byte_sha_verified'] is not True):
            raise ValueError('checkpoint_transfer_remote_payload_changed')
        if done!=payload['bytes'] or h.hexdigest()!=payload['sha256'] or key(part.lstat())!=identity:
            raise ValueError('checkpoint_transfer_whole_payload_sha256_changed')
        return {'bytes':done,'sha256':h.hexdigest(),'part_identity':list(identity),'before':before,'after':after,
            'host_pressure_checks':checks,'observed_max_source_check_gap_seconds':maximum,'rate_limit_bytes_per_second':RATE,
            'elapsed_seconds':clock()-started,'sftp_single_stream':True}
    finally:
        # A close exception prevents success. No credential/Paramiko message is emitted.
        try:
            if stream is not None:stream.close()
        finally:
            if sftp is not None:sftp.close()


class PublicationHold(ValueError):
    """A post-link interruption preserves both paths for a separate owned audit."""
    def __init__(self,part,destination,proof):
        super().__init__('checkpoint_transfer_publication_link_pending_reconciliation')
        self.publication_hold={'state':'linked_part_unlink_not_confirmed','part_path':str(part),'destination_path':str(destination),
            'expected_sha256':proof['sha256'],'expected_bytes':proof['bytes'],'automatic_deletion_attempted':False}


def publish(part,destination,proof):
    part=plain(part);destination=plain(destination)
    if key(part.lstat())!=tuple(proof['part_identity']):raise ValueError('checkpoint_transfer_part_changed_before_publish')
    destination.parent.mkdir(parents=True,exist_ok=True);plain(destination.parent)
    # link() is atomic and exclusive. An existing payload is never overwritten.
    os.link(part,destination)
    try:part.unlink()
    except BaseException:raise PublicationHold(part,destination,proof) from None
    current=destination.lstat()
    if not stat.S_ISREG(current.st_mode) or current.st_nlink!=1 or current.st_size!=proof['bytes']:
        raise ValueError('checkpoint_transfer_published_identity_invalid')
    return {'path':str(destination),'sha256':proof['sha256'],'bytes':proof['bytes'],'identity':list(key(current))}


def validate_receipt(report,context,*,parent_sha,worker_sha,fit_report_pin):
    leaf=report.get('transfer-result.json',{}).get('value',{})
    if (report.get('state')!='checkpoint_bytes_transferred_and_cpu_cleanup_verified' or report.get('overall_verified') is not True
            or report.get('cleanup_verified') is not True or type(report.get('remaining_processes')) is not int or report['remaining_processes']!=0
            or report.get('source_pins_unchanged') is not True or report.get('parent_source_sha256')!=parent_sha
            or report.get('worker_sha256')!=worker_sha or report.get('fresh_fit_report')!=fit_report_pin
            or report.get('controls',{}).get('cpu_count')!=4 or report.get('controls',{}).get('priority_class')!='BELOW_NORMAL'
            or report.get('job_memory_max_bytes')!=JOB_MEMORY or report.get('job_assigned_before_resume') is not True
            or report.get('breakaway_allowed') is not False or not report.get('observed_owned_members')
            or report.get('exit_code')!=0 or type(report.get('exit_code')) is not int
            or leaf.get('state')!='readonly_checkpoint_bytes_verified' or leaf.get('ssh_connection_closed') is not True
            or leaf.get('transfer_plan_sha256')!=PLAN_SHA or leaf.get('source_cpu_report_sha256')!=CPU_REPORT_SHA
            or leaf.get('source_pins_unchanged') is not True or leaf.get('fresh_fit_report')!=fit_report_pin
            or any(leaf.get(k) is not False for k in ('checkpoint_deserialized','model_imported','gpu_used','remote_files_modified',
                'remote_ledger_modified','local_binding_migrated','processes_signalled'))):
        raise ValueError('checkpoint_transfer_complete_owned_receipt_required')
    proof=leaf['stream'];validate_observation(proof['before'],context);validate_observation(proof['after'],context)
    if (proof.get('bytes')!=PAYLOAD_BYTES or proof.get('sha256')!=PAYLOAD_SHA or proof.get('rate_limit_bytes_per_second')!=RATE
            or proof.get('sftp_single_stream') is not True or proof['before']['payload_stat_key']!=proof['after']['payload_stat_key']
            or proof['before']['python_stat_key']!=proof['after']['python_stat_key']
            or proof['before']['python_byte_sha_verified'] is not True or proof['after']['python_byte_sha_verified'] is not True
            or type(proof.get('host_pressure_checks')) is not int or proof['host_pressure_checks']<2
            or type(proof.get('observed_max_source_check_gap_seconds')) not in (int,float)
            or not math.isfinite(proof['observed_max_source_check_gap_seconds'])
            or not 0<=proof['observed_max_source_check_gap_seconds']<=MAX_OBSERVATION_GAP
            or type(proof.get('elapsed_seconds')) not in (int,float) or not math.isfinite(proof['elapsed_seconds'])
            or not PAYLOAD_BYTES/RATE<=proof['elapsed_seconds']<=TIMEOUT
            or leaf.get('published',{}).get('path')!=context['plan']['payload']['local_destination']
            or leaf['published'].get('sha256')!=PAYLOAD_SHA or leaf['published'].get('bytes')!=PAYLOAD_BYTES):
        raise ValueError('checkpoint_transfer_stream_or_publication_proof_changed')
    before=leaf.get('native_controls_before');after=leaf.get('native_controls_after')
    if (before!=after or type(before) is not dict or before.get('pid')!=report.get('pid')
            or before.get('owner_sid')!=report.get('owner_sid') or before.get('process_created_filetime')!=report.get('process_created_filetime')
            or before.get('cpu_affinity_mask')!=report['controls'].get('cpu_affinity_mask') or before.get('cpu_count')!=4
            or before.get('priority_class')!='BELOW_NORMAL' or before.get('job_memory_max_bytes')!=JOB_MEMORY
            or type(report.get('pid')) is not int or report['pid']<=0 or type(report.get('process_created_filetime')) is not int
            or report['process_created_filetime']<=0 or type(report.get('owner_sid')) is not str):
        raise ValueError('checkpoint_transfer_actual_native_owner_evidence_required')
    identities=report['observed_owned_members']
    if (type(identities) is not list or not 1<=len(identities)<=4096
            or any(type(row) is not dict or set(row)!={'pid','owner_sid','process_created_filetime'}
                or type(row['pid']) is not int or row['pid']<=0 or row['owner_sid']!=report['owner_sid']
                or type(row['process_created_filetime']) is not int or row['process_created_filetime']<=0 for row in identities)
            or not any(row['pid']==report['pid'] and row['process_created_filetime']==report['process_created_filetime'] for row in identities)):
        raise ValueError('checkpoint_transfer_actual_native_member_history_required')
    return leaf['published']


def host_resources(path):
    import ctypes
    from ctypes import wintypes
    class Status(ctypes.Structure):
        _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(n,ctypes.c_ulonglong) for n in
            ('total_phys','avail_phys','total_page','avail_page','total_virtual','avail_virtual','avail_extended')]
    value=Status();value.length=ctypes.sizeof(value);fn=ctypes.WinDLL('kernel32',use_last_error=True).GlobalMemoryStatusEx
    fn.argtypes=[ctypes.POINTER(Status)];fn.restype=wintypes.BOOL
    if not fn(ctypes.byref(value)):raise ValueError('checkpoint_transfer_host_resources_unknown')
    return {'available_ram_bytes':int(value.avail_phys),'disk_free_bytes':shutil.disk_usage(path).free,'observed_monotonic':time.monotonic()}


def check_host(value,*,remaining=0,admission=False,now=None):
    now=time.monotonic() if now is None else now
    if (type(value) is not dict or any(type(value.get(k)) is not int or value[k]<0 for k in ('available_ram_bytes','disk_free_bytes'))
            or type(value.get('observed_monotonic')) not in (int,float) or not math.isfinite(value['observed_monotonic'])
            or not 0<=now-value['observed_monotonic']<=2 or type(remaining) is not int or remaining<0):
        raise ValueError('checkpoint_transfer_fresh_local_resources_required')
    if value['available_ram_bytes']<HOST_RESERVE+(JOB_MEMORY if admission else 0):raise ValueError('checkpoint_transfer_local_ram_reserve_low')
    if value['disk_free_bytes']<DISK_RESERVE+remaining:raise ValueError('checkpoint_transfer_local_disk_reserve_low')
    return value


def native_owner(owner,api=None):
    """Actual child SID/start, current Job RAM and CPU limits, not request bools."""
    import ctypes,sys
    from ctypes import wintypes
    required={'job_id','pid','owner_sid','process_created_filetime','job_memory_max_bytes','cpu_affinity_mask',
        'priority_class_value','job_assigned_before_resume','breakaway_allowed'}
    if (os.name!='nt' or not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode
            or type(owner) is not dict or set(owner)!=required or owner.get('pid')!=os.getpid()
            or Path.cwd().name!=owner.get('job_id') or str(UUID(owner['job_id']))!=owner['job_id']
            or owner.get('job_memory_max_bytes')!=JOB_MEMORY or owner.get('job_assigned_before_resume') is not True
            or owner.get('breakaway_allowed') is not False or os.environ.get('CUDA_VISIBLE_DEVICES')!=''):
        raise ValueError('checkpoint_transfer_native_owned_nosite_context_required')
    if api is None:
        from mnc_harness.process_runner import _WindowsApi
        api=_WindowsApi()
    k=api.kernel;current=k.GetCurrentProcess();inside=wintypes.BOOL();api.checked(k.IsProcessInJob(current,None,ctypes.byref(inside)))
    if not inside.value or api.owner_sid(current)!=owner['owner_sid']:raise ValueError('checkpoint_transfer_current_job_or_sid_changed')
    start,end,kernel,user=(wintypes.FILETIME() for _ in range(4))
    api.checked(k.GetProcessTimes(current,ctypes.byref(start),ctypes.byref(end),ctypes.byref(kernel),ctypes.byref(user)))
    created=(start.dwHighDateTime<<32)|start.dwLowDateTime
    limits=api.ExtendedLimits();api.checked(k.QueryInformationJobObject(None,9,ctypes.byref(limits),ctypes.sizeof(limits),None))
    flags=limits.BasicLimitInformation.LimitFlags
    if (created!=owner['process_created_filetime'] or created<=0 or flags&(0x2000|0x100|0x200)!=(0x2000|0x100|0x200)
            or flags&(0x800|0x1000) or limits.ProcessMemoryLimit!=JOB_MEMORY or limits.JobMemoryLimit!=JOB_MEMORY):
        raise ValueError('checkpoint_transfer_actual_job_limits_changed')
    k.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
    k.GetProcessAffinityMask.restype=wintypes.BOOL;k.GetPriorityClass.argtypes=[wintypes.HANDLE];k.GetPriorityClass.restype=wintypes.DWORD
    affinity,system=ctypes.c_size_t(),ctypes.c_size_t();api.checked(k.GetProcessAffinityMask(current,ctypes.byref(affinity),ctypes.byref(system)))
    if affinity.value!=owner['cpu_affinity_mask'] or affinity.value.bit_count()!=4 or k.GetPriorityClass(current)!=0x4000 or owner.get('priority_class_value')!=0x4000:
        raise ValueError('checkpoint_transfer_actual_cpu_controls_changed')
    return {'pid':os.getpid(),'process_created_filetime':created,'owner_sid':owner['owner_sid'],
        'cpu_affinity_mask':affinity.value,'cpu_count':4,'priority_class':'BELOW_NORMAL','job_memory_max_bytes':JOB_MEMORY}
