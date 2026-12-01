"""Read-only native identity proof for members of one existing private Job.

No process is opened with termination, VM-read or write access. Only the caller's
already owned unnamed Job handle determines membership. This is a trusted-code
resource boundary, not a sandbox for adversarial code in the same account.
"""
from __future__ import annotations
from dataclasses import asdict,dataclass
import ctypes
from ctypes import wintypes
import time

MAX_CURRENT_MEMBERS=256


@dataclass(frozen=True)
class OwnedJobMember:
    pid:int
    process_created_filetime:int
    owner_sid:str

    def value(self):return asdict(self)


class OwnedJobObservationRace(ValueError):pass


def job_pids(child):
    if not child.job:raise ValueError('local_job_private_handle_required')
    class PidList(ctypes.Structure):
        _fields_=[('assigned',wintypes.DWORD),('returned',wintypes.DWORD),('pids',ctypes.c_size_t*MAX_CURRENT_MEMBERS)]
    value=PidList();size=wintypes.DWORD()
    child.api.checked(child.api.kernel.QueryInformationJobObject(child.job,3,ctypes.byref(value),ctypes.sizeof(value),ctypes.byref(size)))
    if not 0<=value.returned==value.assigned<=MAX_CURRENT_MEMBERS:
        raise ValueError('local_job_complete_member_list_required')
    pids=tuple(sorted(int(value.pids[i]) for i in range(value.returned)))
    if len(pids)!=len(set(pids)) or any(pid<=0 for pid in pids):raise ValueError('local_job_invalid_member_list')
    return pids


def _identity(child,pid):
    api=child.api;k=api.kernel
    k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
    k.GetProcessId.argtypes=[wintypes.HANDLE];k.GetProcessId.restype=wintypes.DWORD
    # Query-limited + SYNCHRONIZE, deliberately no PROCESS_TERMINATE/VM access.
    handle=k.OpenProcess(0x1000|0x100000,False,pid)
    if not handle:
        if ctypes.get_last_error()==87 and pid not in job_pids(child):raise OwnedJobObservationRace('local_job_member_retired_before_open')
        raise ValueError('local_job_member_identity_unavailable')
    try:
        if k.GetProcessId(handle)!=pid:raise ValueError('local_job_process_handle_pid_changed')
        inside=wintypes.BOOL();api.checked(k.IsProcessInJob(handle,child.job,ctypes.byref(inside)))
        if not inside.value:raise ValueError('local_job_process_not_in_own_job')
        sid=api.owner_sid(handle)
        if sid!=child.evidence.get('owner_sid'):raise ValueError('local_job_process_owner_changed')
        def created():
            start,end,kernel,user=(wintypes.FILETIME() for _ in range(4))
            api.checked(k.GetProcessTimes(handle,ctypes.byref(start),ctypes.byref(end),ctypes.byref(kernel),ctypes.byref(user)))
            return (start.dwHighDateTime<<32)|start.dwLowDateTime
        first=created()
        if first<=0:raise ValueError('local_job_process_start_unknown')
        status=k.WaitForSingleObject(handle,0)
        if status==0:raise OwnedJobObservationRace('local_job_member_exited_during_capture')
        if status!=0x102:raise ValueError('local_job_process_liveness_unknown')
        inside=wintypes.BOOL();api.checked(k.IsProcessInJob(handle,child.job,ctypes.byref(inside)))
        if not inside.value or k.GetProcessId(handle)!=pid or first!=created():raise ValueError('local_job_process_identity_changed')
        if pid==child.evidence.get('pid') and first!=child.evidence.get('process_created_filetime'):
            raise ValueError('local_job_original_leader_start_changed')
        return OwnedJobMember(pid,first,sid)
    finally:k.CloseHandle(handle)


def observe_job_members(child):
    """Two equal native lists with SID/Job/start/liveness proof for every PID.

    A disappearing member can only trigger a bounded fresh observation; it is
    never converted into an owned identity. Unknown ownership fails closed.
    """
    for attempt in range(3):
        before=job_pids(child)
        try:members=tuple(_identity(child,pid) for pid in before)
        except OwnedJobObservationRace:
            if attempt==2:raise
            time.sleep(.005);continue
        if before==job_pids(child):return members
        if attempt<2:time.sleep(.005)
    raise OwnedJobObservationRace('local_job_membership_unstable')


def remember_members(history,members):
    if type(history) is not dict or type(members) is not tuple or any(type(member) is not OwnedJobMember for member in members):
        raise ValueError('local_job_typed_native_members_required')
    for member in members:
        key=(member.pid,member.process_created_filetime)
        if key in history and history[key]!=member:raise ValueError('local_job_retained_identity_changed')
        history[key]=member
    if len(history)>4096:raise ValueError('local_job_retained_identity_limit')


def absence_for_all_observed(gpu_pids,history):
    if (type(gpu_pids) is not list or any(type(pid) is not int or pid<=0 for pid in gpu_pids)
            or type(history) is not dict or not history):raise ValueError('local_job_observed_identity_history_required')
    own={member.pid for member in history.values()}
    return not (own&set(gpu_pids))
