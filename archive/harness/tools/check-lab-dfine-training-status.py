"""Bounded, advisory observer for an exact active frozen FP32 training job.

Default is inert. This observer never joins the training lease, signals a PID,
imports ML, reads checkpoint payloads, or qualifies a model/checkpoint.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys
from uuid import UUID, uuid4

PROJECT=Path(__file__).resolve().parent.parent
TRAIN_SOURCE=PROJECT/'tools/run-lab-dfine-train-v3.py'
TRAIN_SHA='64944abc05337424102f0ecd095600f9d9f6a066e29ad208a89b3e98892e5abf'
GUARD_SHA='6554d372abf20c87a1365a904fa1c7cf9600a6d01e5b6dea6124a330c0b42f78'
QA=PROJECT/'qa-output/dfine-lab-training-status'
MAX_TAIL=64*1024
MAX_RECEIPT=128*1024
_SHA=re.compile('[0-9a-f]{64}\\Z')


def digest(raw):return hashlib.sha256(raw).hexdigest()


def read_local(path,limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>limit:
        raise ValueError('training_status_local_metadata_invalid')
    before=path.stat();raw=path.read_bytes();after=path.stat()
    if (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino) or len(raw)>limit:
        raise ValueError('training_status_local_metadata_changed')
    return raw,json.loads(raw,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('training_status_nonfinite')))


def load_training():
    if digest(TRAIN_SOURCE.read_bytes())!=TRAIN_SHA:raise ValueError('training_status_parent_source_changed')
    loader=importlib.util.spec_from_file_location('mnc_fixed_readonly_training_status_parent',TRAIN_SOURCE)
    module=importlib.util.module_from_spec(loader);loader.loader.exec_module(module)
    if module.GUARD_SHA!=GUARD_SHA:raise ValueError('training_status_guard_profile_changed')
    module.load_fit_parent()
    return module,module.guard_module()


def active_job(job,train,guard):
    if type(job) is not str or str(UUID(job))!=job:raise ValueError('training_status_canonical_job_required')
    report_path=train.QA/(job+'.json');raw,report=read_local(report_path,4*1024**2)
    spec=train.reconstruct_spec(report.get('spec'),guard)
    binding=report.get('expected_binding');registration=report.get('runtime_registration')
    if (report.get('job_id')!=job or spec.job_id!=job or report.get('execution_attempted') is not True
            or report.get('source_pins',{}).get(str(TRAIN_SOURCE))!=TRAIN_SHA
            or report.get('source_pins',{}).get(str(train.GUARD_SOURCE))!=GUARD_SHA
            or registration!=asdict(spec.command.runtime_registration)
            or type(binding) is not dict or set(binding)!=guard._TRAIN_BINDING_KEYS):
        raise ValueError('training_status_active_report_binding_required')
    identity=train.training_identity({'binding':binding,'registration':registration})
    ledger_path=train.QA/'runs'/identity/'run.json';ledger_raw,ledger=read_local(ledger_path,2*1024**2)
    if (ledger.get('identity_sha256')!=identity or ledger.get('active_job_id')!=job or ledger.get('state')!='active'
            or ledger.get('training_run_id')!=report.get('training_run_id')
            or str(UUID(ledger['training_run_id']))!=ledger['training_run_id']
            or type(report.get('chunk_index')) is not int or ledger.get('reserved_chunk_index')!=report['chunk_index']):
        raise ValueError('training_status_exact_active_ledger_required')
    return {'spec':spec,'binding':binding,'report':report,'report_raw':raw,'report_path':report_path,
        'ledger_raw':ledger_raw,'ledger_path':ledger_path,'training_run_id':ledger['training_run_id']}


# Executed only by an explicitly observing parent. It reads small metadata,
# cgroup/proc evidence for the exact unit, and real NVML; no training lease FD.
REMOTE_OBSERVE=r'''
import os,sys,json,time,pathlib,stat,hashlib,importlib.util,dataclasses,subprocess,signal,re,ctypes
signal.alarm(12)
c=json.loads(c);root=pathlib.Path('/tmp/mnc-harness-1015');folder=pathlib.Path(c['spec']['cwd'])
if os.getuid()!=1015 or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:
    raise ValueError('training_status_nosite_uid_required')
if folder.parent!=root or folder.name!=c['spec']['job_id']:raise ValueError('training_status_owned_root_required')
os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:1]);os.nice(max(0,19-os.getpriority(os.PRIO_PROCESS,0)))
libc=ctypes.CDLL(None,use_errno=True)
io_set=libc.syscall(ctypes.c_long(251),ctypes.c_int(1),ctypes.c_int(0),ctypes.c_int(3<<13))
io_get=libc.syscall(ctypes.c_long(252),ctypes.c_int(1),ctypes.c_int(0)) if io_set==0 else None
if io_get!=3<<13:raise ValueError('training_status_idle_io_unverified')
def directory(p):
    s=p.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=1015 or stat.S_IMODE(s.st_mode)!=0o700:
        raise ValueError('training_status_directory_invalid')
def private(p):
    if not p.is_relative_to(root):raise ValueError('training_status_path_escape')
    for parent in p.parents:
        directory(parent)
        if parent==root:break
def key(s):return(s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def content(p,limit,expected=None,public=False):
    p=pathlib.Path(p)
    if not public:private(p)
    a=p.lstat()
    if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>limit or not public and(a.st_uid!=1015 or stat.S_IMODE(a.st_mode) not in(0o600,0o700)):
        raise ValueError('training_status_metadata_invalid')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        b=os.fstat(f.fileno());raw=f.read(limit+1);d=os.fstat(f.fileno())
    if key(a)!=key(b) or key(b)!=key(d) or key(a)!=key(p.lstat()) or len(raw)>limit:
        raise ValueError('training_status_metadata_changed')
    if expected is not None and hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('training_status_pin_changed')
    return raw
directory(root);directory(folder)
raw=content(c['spec']['guardian_path'],256*1024,c['spec']['guardian_sha256'])
loader=importlib.util.spec_from_file_location('mnc_readonly_training_status_guard',c['spec']['guardian_path'])
module=importlib.util.module_from_spec(loader);sys.modules[loader.name]=module;loader.loader.exec_module(module)
spec_raw=content(folder/'spec.json',128*1024,c['spec_sha256'])
if json.loads(spec_raw)!=c['spec']:raise ValueError('training_status_spec_changed')
for p,sha,limit,public in c['small_source_pins']:content(p,limit,sha,public)
spec=module._load_spec(folder/'spec.json')
env={**os.environ,'XDG_RUNTIME_DIR':'/run/user/1015','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1015/bus'}
def shown():
    names='ActiveState,SubState,MainPID,ControlGroup,KillMode,RuntimeMaxUSec,TimeoutStopUSec'
    proc=subprocess.run(['/usr/bin/systemctl','--user','show',spec.unit,'--property='+names],env=env,
        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=2,check=True)
    if len(proc.stdout)>8192:raise ValueError('training_status_unit_output_limit')
    return dict(line.split('=',1) for line in proc.stdout.decode().splitlines() if '=' in line)
result={'schema_version':1,'job_id':spec.job_id,'advisory_status_only':True,'checkpoint_bytes_reverified':False,
    'model_loaded_by_observer':False,'cuda_context_created_by_observer':False,'qualification_granted':False,
    'signals_sent':False,'lease_modified':False,'source_pins_verified':True,'observed_at_epoch':time.time(),
    'unit':None,'gpu':None,'host':None,'progress_tail':None,'checkpoint_metadata':None,'error_codes':[]}
unit=shown();guardian=worker=None;owned_keys=set()
unit_result={'active_state':unit.get('ActiveState'),'sub_state':unit.get('SubState'),
    'guardian':None,'worker':None,'members':None,'ownership_verified':None,'kernel_limits_verified':None,'control_reason_codes':[]}
result['unit']=unit_result
def duration(value):
    units={'us':.000001,'ms':.001,'s':1,'min':60,'h':3600};tokens=re.findall(r'(\d+(?:\.\d+)?)\s*(us|ms|min|s|h)',value)
    if not tokens or re.sub(r'\d+(?:\.\d+)?\s*(?:us|ms|min|s|h)','',value).strip():raise ValueError('training_status_duration_invalid')
    return sum(float(n)*units[u] for n,u in tokens)
try:
    main=int(unit.get('MainPID','0'));group=unit.get('ControlGroup','')
    if main<=0 or not group.endswith('/'+spec.unit) or '/user-1015.slice/' not in group:
        raise ValueError('training_status_unit_not_running_or_changed')
    guardian=module.read_identity(main)
    if guardian.uid!=1015 or guardian.cwd!=spec.cwd or guardian.cgroup!=group:raise ValueError('training_status_guardian_identity_changed')
    base=pathlib.Path('/sys/fs/cgroup')/group.lstrip('/')
    raw={n:(base/n).read_text().strip() if(base/n).is_file() else None for n in ('cpu.max','memory.max','memory.swap.max','memory.oom.group','cgroup.procs')}
    members=tuple(sorted(int(x) for x in raw['cgroup.procs'].split()))
    if not members or len(members)>64:raise ValueError('training_status_member_limit')
    identities=[module.read_identity(pid) for pid in members]
    if any(i.uid!=1015 or i.cwd!=spec.cwd or i.cgroup!=group for i in identities):raise ValueError('training_status_member_ownership_changed')
    affinities=tuple((pid,tuple(sorted(os.sched_getaffinity(pid)))) for pid in members)
    nice=tuple((pid,os.getpriority(os.PRIO_PROCESS,pid)) for pid in members)
    quota,period=raw['cpu.max'].split() if raw['cpu.max'] else(None,None)
    control=module.CgroupEvidence(path=group,own_unit=spec.unit,main_pid=main,
        cpu_quota_us=int(quota) if quota and quota!='max' else None,cpu_period_us=int(period) if period else None,
        memory_max_bytes=int(raw['memory.max']),memory_swap_max_bytes=int(raw['memory.swap.max']),
        oom_score_adjust=int((pathlib.Path('/proc')/str(main)/'oom_score_adj').read_text()),
        kill_mode=unit['KillMode'],runtime_max_seconds=duration(unit['RuntimeMaxUSec']),stop_timeout_seconds=duration(unit['TimeoutStopUSec']),
        memory_oom_group=int(raw['memory.oom.group']),members=members,observed_monotonic=time.monotonic(),
        readback_sha256=module.fingerprint({'files':raw,'unit':unit,'identities':[dataclasses.asdict(i) for i in identities]}),
        cpu_affinities=affinities,nice_values=nice,cpu_enforcement='cgroup_cpu_quota' if quota and quota!='max' else 'kernel_affinity_reviewed_code')
    problems=module._control_reasons(control,spec.policy,now=time.monotonic(),expected_unit=spec.unit,expected_main_pid=main)
    if any(int((pathlib.Path('/proc')/str(pid)/'oom_score_adj').read_text())!=1000 for pid in members):problems.append('member_oom_score_unverified')
    ready=folder/'worker-ready.json'
    if ready.exists():
        worker=module.ProcessIdentity(**json.loads(content(ready,8192)))
        module.assert_owned_identity(worker,module.read_identity(worker.pid),own_uid=1015,cwd=spec.cwd,cgroup=group)
        if worker.pid!=worker.pgid or worker.pid not in members:raise ValueError('training_status_worker_group_changed')
    if guardian!=module.read_identity(main) or shown().get('MainPID')!=str(main):raise ValueError('training_status_guardian_identity_raced')
    owned_keys={i.key for i in identities}
    unit_result.update(guardian=dataclasses.asdict(guardian),worker=dataclasses.asdict(worker) if worker else None,
        members=list(members),ownership_verified=True,kernel_limits_verified=not problems,control_reason_codes=problems)
except(OSError,ValueError,KeyError,subprocess.SubprocessError):result['error_codes'].append('owned_unit_or_kernel_observation_unknown')
reader=None
try:
    reader=module.NvmlReader();snapshot=module.read_resources(reader)
    selected=next((g for g in snapshot.gpus if g.uuid==spec.gpu_uuid),None)
    if not snapshot.gpu_telemetry_complete or selected is None:raise ValueError('training_status_nvml_incomplete')
    own=[p for p in snapshot.gpu_processes if p.gpu_uuid==spec.gpu_uuid and(p.pid,p.uid,p.start_ticks) in owned_keys]
    foreign=[p for p in snapshot.gpu_processes if p.gpu_uuid==spec.gpu_uuid and(p.pid,p.uid,p.start_ticks) not in owned_keys]
    known=unit_result['ownership_verified'] is True
    result['gpu']={'gpu_uuid':spec.gpu_uuid,'telemetry_complete':True,'total_mib':selected.total_mib,'free_mib':selected.free_mib,
        'utilization_percent':selected.utilization_percent,'owned_process_count':len(own) if known else None,
        'owned_used_mib':sum(p.used_mib for p in own) if known else None,'foreign_process_count':len(foreign) if known else None}
    result['host']={'memory_available_bytes':snapshot.memory_available_bytes,'swap_free_bytes':snapshot.swap_free_bytes,
        'load1':snapshot.load1,'memory_psi_full_avg10':snapshot.memory_psi_full_avg10}
except(OSError,ValueError):result['error_codes'].append('real_nvml_observation_unknown')
finally:
    if reader is not None:reader.close()
def tail_read():
    p=folder/'training/progress.jsonl'
    if not p.exists():return {'state':'not_present','bytes_read':None,'recorded_crop_events_in_tail':None,'last_optimizer_committed':None}
    private(p);a=p.lstat()
    if not stat.S_ISREG(a.st_mode) or a.st_uid!=1015 or a.st_nlink!=1 or stat.S_IMODE(a.st_mode)!=0o600:raise ValueError('training_status_journal_invalid')
    offset=max(0,a.st_size-65536);fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        b=os.fstat(f.fileno())
        if(a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino) or b.st_size<a.st_size:raise ValueError('training_status_journal_raced')
        f.seek(offset);raw=f.read(a.st_size-offset);after=os.fstat(f.fileno())
    if(a.st_dev,a.st_ino)!=(after.st_dev,after.st_ino) or after.st_size<a.st_size or(a.st_dev,a.st_ino)!=(p.lstat().st_dev,p.lstat().st_ino):raise ValueError('training_status_journal_replaced')
    rows=raw.split(b'\n');leading=offset>0
    if leading:rows=rows[1:]
    trailing=bool(rows[-1]);rows=rows[:-1]
    out={'state':'observed_tail_only','bytes_read':len(raw),'leading_fragment_discarded':leading,'trailing_fragment_discarded':trailing,
        'recorded_crop_events_in_tail':0,'last_optimizer_committed':None,'latest_crop_schedule_position':None,'complete_rows_in_tail':0}
    for line in rows:
        if not line:continue
        row=json.loads(line,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('training_status_nonfinite')))
        if type(row) is not dict or row.get('event') not in('attempt_started','crop_exposed','optimizer_committed'):raise ValueError('training_status_event_invalid')
        out['complete_rows_in_tail']+=1
        if row['event']=='crop_exposed':
            if type(row.get('epoch')) is not int or type(row.get('index')) is not int or not 0<=row['epoch']<40 or not 0<=row['index']<998:raise ValueError('training_status_crop_count_invalid')
            out['recorded_crop_events_in_tail']+=1;out['latest_crop_schedule_position']={k:row[k] for k in('epoch','index')}
        elif row['event']=='optimizer_committed':
            projected={k:row.get(k) for k in('updates','cursor','committed_exposures','group_size','mean_loss','peak_allocated_bytes','peak_reserved_bytes')}
            out['last_optimizer_committed']=projected
    return out
try:result['progress_tail']=tail_read()
except(OSError,ValueError,KeyError):result['error_codes'].append('progress_tail_observation_unknown')
try:
    p=folder/'training/latest.receipt.json'
    if p.exists():
        raw=content(p,128*1024);receipt=json.loads(raw)
        result['checkpoint_metadata']={'state':'metadata_only_not_payload_verified','receipt_sha256':hashlib.sha256(raw).hexdigest(),
            'receipt_bytes':len(raw),'binding_matches':receipt.get('binding')==c['binding'],
            'precision_matches':all(type(receipt.get(k)) is type(v) and receipt[k]==v for k,v in c['precision'].items()),
            **{k:receipt.get(k) for k in('schema_version','path','sha256','purpose','settings_sha256','cursor','updates','committed_exposures','gradients_pending')}}
    else:result['checkpoint_metadata']={'state':'not_present'}
except(OSError,ValueError):result['error_codes'].append('checkpoint_metadata_observation_unknown')
result['observed_monotonic']=time.monotonic();signal.alarm(0)
print(json.dumps(result,allow_nan=False))
'''


def constants(context,train):
    spec=context['spec'];assets=train.fit.FP32_ROOT+'/assets.v5.json'
    pins=dict(spec.command.readonly_file_pins)
    if assets not in pins:raise ValueError('training_status_assets_pin_missing')
    return {'spec':asdict(spec),'spec_sha256':digest(train.canonical_bytes(asdict(spec))),
        'binding':context['binding'],'precision':train.PRECISION_EVIDENCE,
        'small_source_pins':[[spec.command.python_executable,spec.command.python_sha256,8*1024**2,True],
            [spec.command.entrypoint,spec.command.entrypoint_sha256,256*1024,False],[assets,pins[assets],128*1024,False]]}


def count(value,maximum=10**12):return type(value) is int and 0<=value<=maximum


def cursor(value):
    return(type(value) is dict and set(value)=={'epoch','index'} and all(type(v) is int for v in value.values())
        and 0<=value['epoch']<=40 and 0<=value['index']<998 and(value['epoch']<40 or value['index']==0))


def validate_observation(value,spec):
    keys={'schema_version','job_id','advisory_status_only','checkpoint_bytes_reverified','model_loaded_by_observer',
        'cuda_context_created_by_observer','qualification_granted','signals_sent','lease_modified','source_pins_verified',
        'observed_at_epoch','observed_monotonic','unit','gpu','host','progress_tail','checkpoint_metadata','error_codes'}
    if(type(value) is not dict or set(value)!=keys or type(value['schema_version']) is not int or value['schema_version']!=1 or value['job_id']!=spec.job_id
            or value['advisory_status_only'] is not True or value['source_pins_verified'] is not True
            or any(value[k] is not False for k in ('checkpoint_bytes_reverified','model_loaded_by_observer','cuda_context_created_by_observer',
                'qualification_granted','signals_sent','lease_modified'))
            or any(type(value[k]) not in(int,float) or not math.isfinite(value[k]) or value[k]<=0 for k in('observed_at_epoch','observed_monotonic'))
            or type(value['error_codes']) is not list or any(code not in {'owned_unit_or_kernel_observation_unknown','real_nvml_observation_unknown',
                'progress_tail_observation_unknown','checkpoint_metadata_observation_unknown'} for code in value['error_codes'])):
        raise ValueError('training_status_projection_invalid')
    # Reject all unreviewed fields, including raw sample identifiers and foreign
    # process details, before anything can be persisted or printed.
    allowed={'unit':{'active_state','sub_state','guardian','worker','members','ownership_verified','kernel_limits_verified','control_reason_codes'},
        'gpu':{'gpu_uuid','telemetry_complete','total_mib','free_mib','utilization_percent','owned_process_count','owned_used_mib','foreign_process_count'},
        'host':{'memory_available_bytes','swap_free_bytes','load1','memory_psi_full_avg10'},
        'progress_tail':{'state','bytes_read','recorded_crop_events_in_tail','last_optimizer_committed','leading_fragment_discarded',
            'trailing_fragment_discarded','latest_crop_schedule_position','complete_rows_in_tail'},
        'checkpoint_metadata':{'state','receipt_sha256','receipt_bytes','binding_matches','precision_matches','schema_version','path',
            'sha256','purpose','settings_sha256','cursor','updates','committed_exposures','gradients_pending'}}
    for key,fields in allowed.items():
        item=value[key]
        if item is not None and(type(item) is not dict or not set(item)<=fields):raise ValueError('training_status_unreviewed_fields')
    unit=value['unit']
    if unit is not None:
        if unit.get('active_state') not in('active','activating','deactivating','inactive','failed',None) or not re.fullmatch('[a-z-]{1,40}',unit.get('sub_state') or 'unknown'):
            raise ValueError('training_status_unit_projection_invalid')
        if any(unit.get(k) is not None and type(unit[k]) is not bool for k in('ownership_verified','kernel_limits_verified')):raise ValueError('training_status_unit_projection_invalid')
        for name in('guardian','worker'):
            identity=unit.get(name)
            if identity is not None and(type(identity) is not dict or set(identity)!={'pid','uid','start_ticks','pgid','cwd','cgroup'}
                    or any(not count(identity[k]) or identity[k]<=0 for k in('pid','start_ticks','pgid')) or identity['uid']!=1015
                    or identity['cwd']!=spec.cwd or not re.fullmatch('/[A-Za-z0-9_./@:-]{1,500}',identity['cgroup'])
                    or not identity['cgroup'].endswith('/'+spec.unit)):
                raise ValueError('training_status_owned_identity_invalid')
        if unit.get('members') is not None and(type(unit['members']) is not list or len(unit['members'])>64 or any(not count(p) or p==0 for p in unit['members'])):
            raise ValueError('training_status_unit_members_invalid')
        if type(unit.get('control_reason_codes')) is not list or any(not re.fullmatch('[a-z_]{1,100}',s) for s in unit['control_reason_codes']):
            raise ValueError('training_status_unit_reasons_invalid')
    gpu=value['gpu']
    if gpu is not None and(gpu.get('gpu_uuid')!=spec.gpu_uuid or gpu.get('telemetry_complete') is not True
            or any(not count(gpu.get(k)) for k in('total_mib','free_mib','utilization_percent'))
            or gpu['free_mib']>gpu['total_mib'] or gpu['utilization_percent']>100
            or any(gpu.get(k) is not None and not count(gpu[k]) for k in('owned_process_count','owned_used_mib','foreign_process_count'))):
        raise ValueError('training_status_gpu_projection_invalid')
    host=value['host']
    if host is not None and(any(not count(host.get(k)) for k in('memory_available_bytes','swap_free_bytes'))
            or any(host.get(k) is not None and(type(host[k]) not in(int,float) or not math.isfinite(host[k]) or host[k]<0) for k in('load1','memory_psi_full_avg10'))):
        raise ValueError('training_status_host_projection_invalid')
    progress=value['progress_tail']
    if progress is not None:
        if progress.get('state') not in('not_present','observed_tail_only') or any(progress.get(k) is not None and not count(progress[k],MAX_TAIL) for k in('bytes_read','recorded_crop_events_in_tail','complete_rows_in_tail')):
            raise ValueError('training_status_progress_invalid')
        if progress['state']=='not_present' and any(progress.get(k) is not None for k in('bytes_read','recorded_crop_events_in_tail','last_optimizer_committed')):
            raise ValueError('training_status_missing_progress_is_unknown')
        if any(progress.get(k) is not None and type(progress[k]) is not bool for k in('leading_fragment_discarded','trailing_fragment_discarded')):
            raise ValueError('training_status_progress_fragment_flags_invalid')
        if progress.get('latest_crop_schedule_position') is not None and not cursor(progress['latest_crop_schedule_position']):raise ValueError('training_status_progress_cursor_invalid')
        commit=progress.get('last_optimizer_committed')
        if commit is not None:
            fields={'updates','cursor','committed_exposures','group_size','mean_loss','peak_allocated_bytes','peak_reserved_bytes'}
            if(type(commit) is not dict or set(commit)!=fields or not cursor(commit.get('cursor'))
                    or any(not count(commit.get(k)) for k in('updates','committed_exposures','group_size','peak_allocated_bytes','peak_reserved_bytes'))
                    or type(commit.get('mean_loss')) not in(int,float) or not math.isfinite(commit['mean_loss'])
                    or not 1<=commit['group_size']<=16):raise ValueError('training_status_commit_invalid')
    metadata=value['checkpoint_metadata']
    if metadata is not None and metadata.get('state')=='not_present' and set(metadata)!={'state'}:
        raise ValueError('training_status_missing_checkpoint_is_unknown')
    if metadata is not None and metadata.get('state')!='not_present':
        if(metadata.get('state')!='metadata_only_not_payload_verified' or metadata.get('path')!='latest.pth'
                or metadata.get('purpose')!='training' or type(metadata.get('schema_version')) is not int or metadata['schema_version']!=1 or metadata.get('gradients_pending') is not False
                or any(type(metadata.get(k)) is not str or not _SHA.fullmatch(metadata[k]) for k in('sha256','receipt_sha256','settings_sha256'))
                or not count(metadata.get('receipt_bytes'),MAX_RECEIPT) or not cursor(metadata.get('cursor'))
                or any(not count(metadata.get(k)) for k in('updates','committed_exposures'))
                or any(type(metadata.get(k)) is not bool for k in('binding_matches','precision_matches'))):
            raise ValueError('training_status_checkpoint_metadata_invalid')
    return value


def write_once(path,raw):
    with path.open('xb') as stream:stream.write(raw)


def observe(job,train,guard):
    context=active_job(job,train,guard);observation_id=str(uuid4())
    folder=QA/job/observation_id;folder.mkdir(parents=True,exist_ok=False)
    sources=[Path(__file__),TRAIN_SOURCE,train.GUARD_SOURCE]
    pins={str(p):digest(p.read_bytes()) for p in sources}
    for index,p in enumerate(sources):write_once(folder/('%02d-%s'%(index,p.name)),p.read_bytes())
    # Pin the exact local admission bytes without copying the training spec's
    # image inventory or any earlier progress rows into observation artifacts.
    source_context={'training_report_sha256':digest(context['report_raw']),
        'ledger_sha256':digest(context['ledger_raw']),'job_id':job,'training_run_id':context['training_run_id']}
    write_once(folder/'source-context.json',json.dumps(source_context,sort_keys=True).encode())
    result={'schema_version':1,'observation_id':observation_id,'job_id':job,'training_run_id':context['training_run_id'],
        'advisory_status_only':True,'checkpoint_bytes_reverified':False,'qualification_granted':False,
        'created_at':datetime.now(timezone.utc).isoformat(),'state':'observation_not_verified','ssh_closed':None,
        'source_pins':pins,'training_report_sha256':digest(context['report_raw']),'ledger_sha256':digest(context['ledger_raw']),
        'observation':None,'error_code':None}
    client=None
    try:
        client=train.cuda.connect()
        value=train.cuda.remote_json(client,REMOTE_OBSERVE,constants(context,train),timeout=15,limit=128*1024)
        result['observation']=validate_observation(value,context['spec'])
        result['state']='advisory_observation_recorded'
    except Exception as error:
        result['error_code']='training_status_observation_failed';result['exception_type']=type(error).__name__
    finally:
        if client is not None:
            try:client.close();result['ssh_closed']=True
            except Exception:result['ssh_closed']=False
        if any(digest(p.read_bytes())!=pins[str(p)] for p in sources):
            result['state']='observation_not_verified';result['error_code']='training_status_local_sources_changed'
        write_once(folder/'observation.json',json.dumps(result,sort_keys=True,ensure_ascii=False,allow_nan=False).encode())
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--observe',action='store_true');parser.add_argument('--job')
    args=parser.parse_args(argv)
    if not args.observe:
        print(json.dumps({'state':'not_executed','advisory_status_only':True,'ssh_connected':False}));return 0
    try:
        if type(args.job) is not str or str(UUID(args.job))!=args.job:raise ValueError('training_status_canonical_job_required')
        train,guard=load_training();result=observe(args.job,train,guard)
        print(json.dumps(result,sort_keys=True,ensure_ascii=False,allow_nan=False))
        return 0 if result['state']=='advisory_observation_recorded' and result['ssh_closed'] is True else 2
    except Exception as error:
        print(json.dumps({'state':'observation_not_verified','advisory_status_only':True,
            'error_code':'training_status_preflight_failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':raise SystemExit(main())
