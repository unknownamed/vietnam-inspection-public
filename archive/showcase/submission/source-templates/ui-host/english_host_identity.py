# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""Read only the exact existing v58 listener identity; never signal a process."""
from pathlib import Path
from types import ModuleType
from ctypes import wintypes
import ctypes, hashlib, json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
READY=ROOT/'<HOST_PRIVATE_METADATA>'
READY_SHA='4e053958b666cfb616f8864a815af2ec2cf24e5ccad8cf54932c14ecd644d117'
FIXED={
 'mnc_harness/process_runner.py':'320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6',
 'profiles/reviewed-product-session-v7/ownership_v1.py':'e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7',
}

def checked(path,pin):
    path=Path(path)
    for p in (path,*path.parents):
        info=p.lstat()
        if p.is_symlink() or getattr(info,'st_file_attributes',0)&0x400:raise ValueError('English_host_plain_source')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('English_host_source_changed')
    return raw

def verifier(extra_pins):
    modules=[]
    for name,pin in FIXED.items():
        m=ModuleType('_English_identity_'+Path(name).stem);m.__file__=str(ROOT/name)
        exec(compile(checked(ROOT/name,pin),m.__file__,'exec'),m.__dict__);modules.append(m)
    runner,owner=modules;owner.PORT=8908;api=runner._WindowsApi();k=api.kernel
    expected=json.loads(checked(READY,READY_SHA))
    identity=expected['listener']
    k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
    k.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    k.QueryFullProcessImageNameW.restype=wintypes.BOOL
    k.IsProcessInJob.argtypes=[wintypes.HANDLE,wintypes.HANDLE,ctypes.POINTER(wintypes.BOOL)]
    k.IsProcessInJob.restype=wintypes.BOOL
    k.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
    k.GetProcessAffinityMask.restype=wintypes.BOOL
    k.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
    k.GetProcessTimes.restype=wintypes.BOOL
    k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    k.WaitForSingleObject.restype=wintypes.DWORD

    def verify():
        if (ROOT/'qa-output/local-operator-redesign-v1/STOP').exists():raise ValueError('English_export_STOP')
        checked(READY,READY_SHA)
        for filename,pin in extra_pins.items():checked(filename,pin)
        registration=expected['registration'];checked(Path(registration['path']),registration['sha256'])
        if owner.listener_pids()!={identity['pid']} or owner.original_pid_absent(identity):
            raise ValueError('English_host_exact_listener')
        handle=k.OpenProcess(0x1000|0x100000,False,identity['pid'])
        if not handle:raise ValueError('English_host_open_readonly')
        try:
            created,exited,system_time,user_time=(wintypes.FILETIME() for _ in range(4))
            api.checked(k.GetProcessTimes(handle,ctypes.byref(created),ctypes.byref(exited),ctypes.byref(system_time),ctypes.byref(user_time)))
            actual_start=(created.dwHighDateTime<<32)|created.dwLowDateTime
            if actual_start!=identity['process_created_filetime'] or k.WaitForSingleObject(handle,0)!=0x102:
                raise ValueError('English_host_same_handle_start_alive')
            if api.owner_sid(handle)!=identity['owner_sid']:raise ValueError('English_host_SID')
            member=wintypes.BOOL()
            api.checked(k.IsProcessInJob(handle,None,ctypes.byref(member)))
            if not member.value:raise ValueError('English_host_private_Job_membership')
            buf=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(len(buf))
            api.checked(k.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(size)))
            if Path(buf.value).resolve()!=Path(identity['executable']).resolve():raise ValueError('English_host_executable')
            mask=ctypes.c_size_t();system=ctypes.c_size_t()
            api.checked(k.GetProcessAffinityMask(handle,ctypes.byref(mask),ctypes.byref(system)))
            if mask.value!=identity['CPU_affinity_mask']:raise ValueError('English_host_CPU_binding')
        finally:k.CloseHandle(handle)
        return True
    verify()
    return verify
