"""Narrow Windows ownership readers copied byte-for-byte as function source.
No QA module imports. Origin hashes and function hashes are in source-origin.json.
"""
from pathlib import Path
from ctypes import wintypes
import ctypes,datetime,socket,sys
ROOT=Path(__file__).resolve().parents[2]
PORT=None

def require(v,c):
 if v is not True:raise ValueError('owned_product_'+c)

def closed():
    with socket.socket() as sock:
        sock.settimeout(.2)
        return sock.connect_ex(('127.0.0.1', PORT)) != 0

def listener_pids():
    """Read IPv4 listener ownership without changing any process or port."""
    library = ctypes.WinDLL('iphlpapi', use_last_error=True)
    call = library.GetExtendedTcpTable
    call.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL,
                     wintypes.ULONG, ctypes.c_int, wintypes.ULONG]
    call.restype = wintypes.DWORD
    size = wintypes.DWORD()
    require(call(None, ctypes.byref(size), False, 2, 3, 0) == 122, 'listener_table_size')
    buffer = ctypes.create_string_buffer(size.value)
    require(call(buffer, ctypes.byref(size), False, 2, 3, 0) == 0, 'listener_table_read')
    count = wintypes.DWORD.from_buffer(buffer).value
    class Row(ctypes.Structure):
        _fields_ = [(name, wintypes.DWORD) for name in ('state', 'local_address', 'local_port',
                                                       'remote_address', 'remote_port', 'pid')]
    require(4 + count * ctypes.sizeof(Row) <= len(buffer), 'bounded_listener_table')
    return {Row.from_buffer(buffer, 4 + index * ctypes.sizeof(Row)).pid for index in range(count)
            if socket.ntohs(Row.from_buffer(buffer, 4 + index * ctypes.sizeof(Row)).local_port & 0xffff) == PORT}

def original_pid_absent(identity):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel.GetProcessTimes.restype = wintypes.BOOL
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000 | 0x100000, False, identity['pid'])
    if not handle:
        require(ctypes.get_last_error() == 87, 'original_PID_observation_complete')
        return True
    try:
        created, exited, system, user = (wintypes.FILETIME() for _ in range(4))
        require(bool(kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                                           ctypes.byref(system), ctypes.byref(user))), 'PID_start_read')
        start = (created.dwHighDateTime << 32) | created.dwLowDateTime
        return start != identity['process_created_filetime'] or kernel.WaitForSingleObject(handle, 0) == 0
    finally:
        kernel.CloseHandle(handle)

def owned_listener_identity(job, pid):
    kernel = job.api.kernel
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                 wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
    handle = kernel.OpenProcess(0x1000 | 0x100000, False, pid)
    require(bool(handle), 'listener_process_observable')
    try:
        member = wintypes.BOOL()
        require(bool(kernel.IsProcessInJob(handle, job.job, ctypes.byref(member))) and bool(member.value),
                'listener_in_our_private_Job')
        sid = job.api.owner_sid(handle)
        require(sid == job.evidence['owner_sid'], 'listener_SID_matches_owned_launcher')
        created, exited, system, user = (wintypes.FILETIME() for _ in range(4))
        require(bool(kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                                           ctypes.byref(system), ctypes.byref(user))), 'listener_start_read')
        start = (created.dwHighDateTime << 32) | created.dwLowDateTime
        require(start >= job.evidence['process_created_filetime'], 'listener_created_after_owned_launcher')
        buffer = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buffer))
        require(bool(kernel.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size))),
                'listener_executable_observed')
        executable = Path(buffer.value).resolve()
        allowed = {(ROOT / '.venv/Scripts/python.exe').resolve(), (Path(sys.base_prefix) / 'python.exe').resolve()}
        require(executable in allowed, 'listener_exact_python_executable')
        mask, system_mask = ctypes.c_size_t(), ctypes.c_size_t()
        require(bool(kernel.GetProcessAffinityMask(handle, ctypes.byref(mask), ctypes.byref(system_mask)))
                and mask.value == job.evidence['CPU_affinity_mask'], 'listener_inherits_exact_CPU2')
        require(kernel.WaitForSingleObject(handle, 0) == 0x102, 'listener_process_running')
        return {'pid': pid, 'owner_sid': sid, 'process_created_filetime': start,
                'executable': str(executable), 'is_in_our_private_Job': True,
                'CPU_affinity_mask': mask.value, 'launcher_pid': job.evidence['pid'],
                'launcher_created_filetime': job.evidence['process_created_filetime'],
                'observed_UTC': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    finally:
        kernel.CloseHandle(handle)

def bind_owned_CPU_two_processors(cpu):
    # 정지 상태의 우리 CPU child handle에만 적용한다. 다른 앱은 변경하지 않는다.
    k=cpu.api.kernel
    k.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
    k.GetProcessAffinityMask.restype=ctypes.c_int
    k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t];k.SetProcessAffinityMask.restype=ctypes.c_int
    current=ctypes.c_size_t();system=ctypes.c_size_t()
    require(bool(k.GetProcessAffinityMask(cpu.process,ctypes.byref(current),ctypes.byref(system))),'own_CPU_affinity_read')
    available=[1<<i for i in range(ctypes.sizeof(ctypes.c_size_t)*8) if current.value&(1<<i)]
    require(len(available)>=1,'own_CPU_allowed_processor_required');mask=sum(available[:2])
    require(bool(k.SetProcessAffinityMask(cpu.process,mask)),'own_CPU_affinity_set')
    require(bool(k.GetProcessAffinityMask(cpu.process,ctypes.byref(current),ctypes.byref(system))) and current.value==mask,'own_CPU_affinity_readback')
    cpu.evidence.update(CPU_affinity_mask=mask,CPU_logical_processors=len(available[:2]),CPU_threads_maximum=2,private_job_memory_MiB=8192,CUDA_VISIBLE_DEVICES='')
