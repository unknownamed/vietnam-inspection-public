"""Fixed Windows D-FINE parent resource sampler; no model/GPU/control writes.

The parent owns the unnamed Job and publishes only completed actual samples.
Blocking child I/O duration is separate from the real sampler's hard 5s gap.
This resource/identity boundary does not claim filesystem/network isolation.
"""
from __future__ import annotations
import ctypes
from ctypes import wintypes
import math
import os
from pathlib import Path
import re
import stat
import time
from uuid import UUID

GAP=5.
MEMORY=16*1024**3
HOST=4*1024**3
DISK=16*1024**3
PURPOSE='fixed_dfine_windows_parent_native_resource_heartbeat_v1'


def require(ok,code):
    if ok is not True:raise ValueError('dfine_windows_migration_parent_guard_'+code)


def finite(value):return type(value) in (int,float) and math.isfinite(value)
def identity(value):
    require(type(value) is dict and set(value)=={'pid','owner_sid','process_created_filetime'}
        and type(value['pid']) is int and value['pid']>0 and type(value['process_created_filetime']) is int
        and value['process_created_filetime']>0 and type(value['owner_sid']) is str
        and re.fullmatch(r'S-[0-9]+(?:-[0-9]+)+',value['owner_sid']) is not None,'identity_required')
    return value


def process_created(api,handle):
    values=[wintypes.FILETIME() for _ in range(4)]
    api.checked(api.kernel.GetProcessTimes(handle,*[ctypes.byref(v) for v in values]))
    return (values[0].dwHighDateTime<<32)|values[0].dwLowDateTime


def current_identity(api):
    k=api.kernel;handle=k.GetCurrentProcess()
    k.GetProcessId.argtypes=[wintypes.HANDLE];k.GetProcessId.restype=wintypes.DWORD
    return identity({'pid':int(k.GetProcessId(handle)),'owner_sid':api.owner_sid(handle),
        'process_created_filetime':process_created(api,handle)})


def make_header(*,job_id,cwd,owner,parent_identity,parent_source_sha256,registration_sha256,controls):
    child={key:owner[key] for key in ('pid','owner_sid','process_created_filetime')}
    value={'schema_version':1,'job_id':job_id,'cwd':str(Path(cwd).absolute()),'parent':parent_identity,'child':child,
        'parent_source_sha256':parent_source_sha256,'registration_sha256':registration_sha256,
        'cpu_affinity_mask':controls['cpu_affinity_mask'],'priority_class_value':0x4000,
        'job_memory_max_bytes':MEMORY,'max_gap_seconds':GAP}
    validate_header(value);return value


def validate_header(value):
    require(type(value) is dict and set(value)=={'schema_version','job_id','cwd','parent','child','parent_source_sha256',
        'registration_sha256','cpu_affinity_mask','priority_class_value','job_memory_max_bytes','max_gap_seconds'},'header_required')
    require(type(value['schema_version']) is int and value['schema_version']==1
        and type(value['job_id']) is str and str(UUID(value['job_id']))==value['job_id']
        and type(value['cwd']) is str and Path(value['cwd']).is_absolute() and Path(value['cwd']).name==value['job_id'],
        'job_header_changed')
    identity(value['parent']);identity(value['child'])
    require(value['parent']['owner_sid']==value['child']['owner_sid']
        and value['parent']['pid']!=value['child']['pid']
        and all(type(value[k]) is str and re.fullmatch('[0-9a-f]{64}',value[k]) is not None
            for k in ('parent_source_sha256','registration_sha256'))
        and type(value['cpu_affinity_mask']) is int and value['cpu_affinity_mask']>0 and value['cpu_affinity_mask'].bit_count()==4
        and type(value['priority_class_value']) is int and value['priority_class_value']==0x4000
        and type(value['job_memory_max_bytes']) is int and value['job_memory_max_bytes']==MEMORY
        and type(value['max_gap_seconds']) is float and value['max_gap_seconds']==GAP,'fixed_profile_changed')
    return value


def native_controls(child,members,header,members_module):
    """Only query already verified members of this parent's own private Job."""
    validate_header(header);api=child.api;k=api.kernel
    require(bool(child.job) and bool(child.process),'private_job_handle_required')
    limits=api.ExtendedLimits()
    api.checked(k.QueryInformationJobObject(child.job,9,ctypes.byref(limits),ctypes.sizeof(limits),None))
    flags=int(limits.BasicLimitInformation.LimitFlags)
    require(flags&(0x2000|0x100|0x200)==(0x2000|0x100|0x200) and not flags&(0x800|0x1000)
        and int(limits.ProcessMemoryLimit)==MEMORY and int(limits.JobMemoryLimit)==MEMORY,'actual_job_limits_changed')
    pointer=ctypes.c_size_t
    k.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(pointer),ctypes.POINTER(pointer)]
    k.GetProcessAffinityMask.restype=wintypes.BOOL
    k.GetPriorityClass.argtypes=[wintypes.HANDLE];k.GetPriorityClass.restype=wintypes.DWORD
    k.GetProcessId.argtypes=[wintypes.HANDLE];k.GetProcessId.restype=wintypes.DWORD
    k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
    require(type(members) is tuple and 0<len(members)<=members_module.MAX_CURRENT_MEMBERS,'complete_live_members_required')
    rows=[]
    for member in members:
        original=identity(member.value());handle=None
        try:
            # QUERY_INFORMATION | QUERY_LIMITED_INFORMATION | SYNCHRONIZE.
            # No TERMINATE, VM-read, write, affinity or priority modification.
            handle=k.OpenProcess(0x400|0x1000|0x100000,False,member.pid)
            require(bool(handle),'owned_member_query_handle_unknown')
            inside=wintypes.BOOL();api.checked(k.IsProcessInJob(handle,child.job,ctypes.byref(inside)))
            require(bool(inside.value) and int(k.GetProcessId(handle))==member.pid
                and api.owner_sid(handle)==original['owner_sid'] and process_created(api,handle)==original['process_created_filetime']
                and k.WaitForSingleObject(handle,0)==0x102,'owned_member_changed_or_retired')
            affinity,system=pointer(),pointer();api.checked(k.GetProcessAffinityMask(handle,ctypes.byref(affinity),ctypes.byref(system)))
            priority=int(k.GetPriorityClass(handle))
            require(affinity.value==header['cpu_affinity_mask'] and priority==header['priority_class_value'],'actual_cpu_controls_changed')
            require(process_created(api,handle)==original['process_created_filetime']
                and k.WaitForSingleObject(handle,0)==0x102,'owned_member_retired_during_query')
            rows.append({**original,'cpu_affinity_mask':int(affinity.value),'priority_class_value':priority})
        finally:
            if handle:k.CloseHandle(handle)
    require(tuple(sorted(r['pid'] for r in rows))==members_module.job_pids(child),'membership_changed_during_controls')
    require(any({k:r[k] for k in header['child']}==header['child'] for r in rows),'original_child_missing')
    return {'job_limit_flags':flags,'process_memory_max_bytes':MEMORY,'job_memory_max_bytes':MEMORY,'members':rows}


def validate_heartbeat(value,header,*,now,previous_sequence=0):
    validate_header(header)
    require(type(value) is dict and set(value)=={'schema_version','purpose','header','sequence','sampled_monotonic',
        'sample_duration_seconds','observed_max_gap_seconds','native_controls','host'},'heartbeat_required')
    require(type(value['schema_version']) is int and value['schema_version']==1 and value['purpose']==PURPOSE
        and value['header']==header and type(value['sequence']) is int and value['sequence']>=1
        and type(previous_sequence) is int and 0<=previous_sequence<=value['sequence'],'heartbeat_binding_or_order_changed')
    require(finite(now) and finite(value['sampled_monotonic']) and 0<=now-value['sampled_monotonic']<=GAP
        and all(finite(value[k]) and 0<=value[k]<=GAP for k in ('sample_duration_seconds','observed_max_gap_seconds')),
        'actual_sampler_stale_or_gap')
    native=value['native_controls'];host=value['host']
    require(type(native) is dict and set(native)=={'job_limit_flags','process_memory_max_bytes','job_memory_max_bytes','members'}
        and type(native['job_limit_flags']) is int and native['job_limit_flags']&(0x2000|0x100|0x200)==(0x2000|0x100|0x200)
        and not native['job_limit_flags']&(0x800|0x1000)
        and type(native['process_memory_max_bytes']) is int and native['process_memory_max_bytes']==MEMORY
        and type(native['job_memory_max_bytes']) is int and native['job_memory_max_bytes']==MEMORY,'heartbeat_job_controls_changed')
    rows=native['members'];require(type(rows) is list and 0<len(rows)<=256,'heartbeat_members_required')
    seen=set()
    for row in rows:
        require(type(row) is dict and set(row)=={'pid','owner_sid','process_created_filetime','cpu_affinity_mask','priority_class_value'},'heartbeat_member_changed')
        ident={k:row[k] for k in ('pid','owner_sid','process_created_filetime')};identity(ident)
        require(row['pid'] not in seen and row['owner_sid']==header['child']['owner_sid']
            and type(row['cpu_affinity_mask']) is int and row['cpu_affinity_mask']==header['cpu_affinity_mask']
            and type(row['priority_class_value']) is int and row['priority_class_value']==header['priority_class_value'],'heartbeat_member_controls_changed')
        seen.add(row['pid'])
    require(any({k:r[k] for k in header['child']}==header['child'] for r in rows),'heartbeat_child_missing')
    require(type(host) is dict and set(host)=={'available_ram_bytes','available_commit_bytes','disk_free_bytes','observed_monotonic'}
        and type(host['available_ram_bytes']) is int and host['available_ram_bytes']>=HOST
        and type(host['available_commit_bytes']) is int and host['available_commit_bytes']>=HOST
        and type(host['disk_free_bytes']) is int and host['disk_free_bytes']>=DISK
        and finite(host['observed_monotonic']) and 0<=value['sampled_monotonic']-host['observed_monotonic']<=2,
        'heartbeat_host_resources_unknown')
    return value['sequence']


def _heartbeat_stream(path):
    """Snapshot handle allows atomic replacement, never in-place writes."""
    import msvcrt
    k=ctypes.WinDLL('kernel32',use_last_error=True);create=k.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE;k.CloseHandle.argtypes=[wintypes.HANDLE];k.CloseHandle.restype=wintypes.BOOL
    handle=create(str(path),0x80000000,1|4,None,3,0x00200000,None)  # share READ|DELETE; no WRITE
    require(handle not in (None,ctypes.c_void_p(-1).value),'heartbeat_snapshot_open_failed')
    try:descriptor=msvcrt.open_osfhandle(int(handle),os.O_RDONLY|os.O_BINARY)
    except BaseException:k.CloseHandle(handle);raise
    return os.fdopen(descriptor,'rb',buffering=0)


def _stream_owner_sid(stream):
    import msvcrt
    a=ctypes.WinDLL('advapi32',use_last_error=True);k=ctypes.WinDLL('kernel32',use_last_error=True)
    get=a.GetSecurityInfo;get.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.DWORD,ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)];get.restype=wintypes.DWORD
    convert=a.ConvertSidToStringSidW;convert.argtypes=[ctypes.c_void_p,ctypes.POINTER(wintypes.LPWSTR)];convert.restype=wintypes.BOOL
    k.LocalFree.argtypes=[ctypes.c_void_p];k.LocalFree.restype=ctypes.c_void_p
    sid=ctypes.c_void_p();descriptor=ctypes.c_void_p();text=wintypes.LPWSTR()
    require(get(msvcrt.get_osfhandle(stream.fileno()),1,1,ctypes.byref(sid),None,None,None,ctypes.byref(descriptor))==0,'heartbeat_fd_owner_unknown')
    try:
        require(bool(convert(sid,ctypes.byref(text))),'heartbeat_fd_sid_unknown')
        try:return text.value
        finally:k.LocalFree(ctypes.cast(text,ctypes.c_void_p))
    finally:k.LocalFree(descriptor)


def read_heartbeat_snapshot(path,header,*,opener=None,fd_sid_reader=None):
    """Read one immutable atomic version; a newer path version is legitimate.

    Only this heartbeat reader permits path replacement while holding the old
    stable FD. Source, runtime and checkpoint identity rules are unchanged.
    """
    validate_header(header);path=Path(path).absolute()
    require(path==Path(header['cwd'])/'parent-control-heartbeat.json','heartbeat_path_changed')
    for item in (path,*path.parents):
        info=item.lstat();require(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0)&0x400,'heartbeat_path_alias')
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
    with (opener or _heartbeat_stream)(path) as stream:
        before=os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink in (0,1) and 0<before.st_size<=65536
            and not getattr(before,'st_file_attributes',0)&0x400,'heartbeat_bounded_fd_required')
        require((fd_sid_reader or _stream_owner_sid)(stream)==header['child']['owner_sid'],'heartbeat_fd_owner_changed')
        raw=stream.read(65537);after=os.fstat(stream.fileno())
        require(len(raw)==before.st_size and key(before)==key(after) and after.st_nlink in (0,1),'heartbeat_fd_changed')
        if before.st_nlink==0 or after.st_nlink==0:
            # The publisher replaced this immutable generation while its FD
            # was open. Accept link retirement only with a different live
            # regular next generation at the exact bound heartbeat path.
            current=path.lstat()
            require(stat.S_ISREG(current.st_mode) and not getattr(current,'st_file_attributes',0)&0x400
                and current.st_nlink==1 and 0<current.st_size<=65536
                and (current.st_dev,current.st_ino)!=(before.st_dev,before.st_ino),'heartbeat_retirement_unproved')
    return raw


class ParentSampler:
    def __init__(self,child,runtime,members_module,header,cwd,publish,*,clock=time.monotonic):
        self.child,self.runtime,self.members_module=child,runtime,members_module
        self.header=validate_header(header);self.cwd=Path(cwd);self.publish,self.clock=publish,clock
        self.last=None;self.checks=0;self.max_gap=0.;self.first=None;self.latest=None;self.final_checked=False;self.final_checked_at=None
        self.observed_members={}
    def sample(self):
        started=self.clock()
        if self.last is not None:require(0<=started-self.last<=GAP,'actual_sampler_gap')
        for attempt in range(3):
            members=self.members_module.observe_job_members(self.child)
            for member in members:self.observed_members[(member.pid,member.process_created_filetime)]=member
            try:
                controls=native_controls(self.child,members,self.header,self.members_module)
            except ValueError as error:
                if str(error)!='dfine_windows_migration_parent_guard_membership_changed_during_controls' or attempt==2:raise
                require(0<=self.clock()-started<=GAP,'actual_sample_read_gap')
                continue
            break
        host=self.runtime.host_resources(self.cwd);self.runtime.check_host(host)
        finished=self.clock();gap=finished-(self.last if self.last is not None else started)
        require(0<=gap<=GAP,'actual_sample_read_gap')
        self.max_gap=max(self.max_gap,gap);self.checks+=1;self.last=finished
        value={'schema_version':1,'purpose':PURPOSE,'header':self.header,'sequence':self.checks,'sampled_monotonic':finished,
            'sample_duration_seconds':finished-started,'observed_max_gap_seconds':self.max_gap,'native_controls':controls,'host':host}
        validate_heartbeat(value,self.header,now=finished,previous_sequence=self.checks-1)
        if self.first is None:self.first=value
        self.latest=value;self.publish(self.cwd/'parent-control-heartbeat.json',value)
        self.assert_fresh();return value
    def assert_fresh(self,*,final=False):
        require(self.latest is not None,'actual_sample_missing')
        now=self.clock();validate_heartbeat(self.latest,self.header,now=now,previous_sequence=self.checks)
        self.max_gap=max(self.max_gap,now-self.latest['sampled_monotonic'])
        if final:self.final_checked=True;self.final_checked_at=now
    def evidence(self):
        return {'header':self.header,'checks':self.checks,'observed_max_gap_seconds':self.max_gap,
            'first':self.first,'last':self.latest,'final_freshness_checked':self.final_checked,
            'final_check_monotonic':self.final_checked_at,
            'observed_owned_members':[m.value() for _,m in sorted(self.observed_members.items())],
            'readonly_native_sampling':True,'child_io_duration_is_resource_gap':False}
