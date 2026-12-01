"""Metadata-only protections for one local NF4 probe; no backend imports."""
from pathlib import Path
import ctypes
import datetime
import hashlib
import json
import os
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT/'qa-output/local-7b-int4-preparation-v1'
OUT = ROOT/'runtime/local-7b-bnb-NF4-query1-v1'
FREEZE = QA/'Root-probe-source-freeze-v1.json'
PLAN = ROOT/'configs/product/local-7b-bnb-NF4-query1-v1.plan.json'
REGISTRATION = ROOT/'qa-output/local-7b-int8-preparation-v1/private-runtime-registration-v1.json'
INPUT_IDENTITIES = ROOT/'qa-output/local-7b-int8-preparation-v1/critical-input-identities-v1.json'
GPU = 'GPU-00000000-0000-4000-8000-755f55d0b2f8'


def require(value, code):
    if value is not True:
        raise ValueError('owned_local_NF4_' + code)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def pin(path):
    path = Path(path).resolve()
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
            and 0 < path.stat().st_size <= 16*1024**2, 'bounded_plain_pin')
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def read(ref):
    require(pin(ref['path']) == ref, 'exact_pin')
    return json.loads(Path(ref['path']).read_text(encoding='utf-8'))


def save(path, value, *, replace=False):
    path = Path(path)
    temp = path.with_suffix(path.suffix+'.part') if replace else path
    with temp.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n'); handle.flush(); os.fsync(handle.fileno())
    if replace:
        os.replace(temp, path)


def identity(path):
    path = Path(path)
    s = path.lstat()
    require(path.is_file() and not path.is_symlink() and s.st_nlink == 1, 'regular_identity')
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_nlink]


def load_contract(freeze_sha):
    ref = pin(FREEZE)
    require(ref['sha256'] == freeze_sha, 'Root_freeze_SHA')
    freeze = read(ref)
    require(freeze['review_state'] == 'Root_reviewed_frozen', 'Root_review')
    refs = {str(Path(x['path']).resolve()): x for x in freeze['source_pins']}
    required = [__file__, ROOT/'tools/run-owned-local-7b-bnb-NF4-query1-v1.py',
        ROOT/'mnc_harness/local_7b_bnb_nf4_probe_v1.py', PLAN, REGISTRATION, INPUT_IDENTITIES,
        ROOT/'mnc_harness/process_runner.py', ROOT/'mnc_harness/__init__.py',
        ROOT/'mnc_harness/surface7b_continued400_transition_v1.py']
    require(all(str(Path(p).resolve()) in refs for p in required), 'minimum_source_closure')
    plan = read(refs[str(PLAN.resolve())])
    registration = read(refs[str(REGISTRATION.resolve())])
    asset = read(plan['asset_qualified_receipt'])
    target = read(registration['target_identity_manifest'])
    inputs = read(refs[str(INPUT_IDENTITIES.resolve())])
    require(plan['purpose'] == 'local_official_DINOv3_7B_bnb_NF4_A512_QUERY1_compatibility_probe_v1'
        and plan['finite_budget']['new_7B_forwards'] == 4
        and plan['finite_budget']['optimizer_updates'] == 0, 'fixed_finite_contract')
    def check():
        require(not (QA/'STOP').exists(), 'STOP')
        for source in refs.values():
            require(pin(source['path']) == source, 'immutable_source')
        require(identity(registration['python_executable']['path']) == registration['python_executable']['identity'], 'Python_identity')
        for row in registration['critical_library_identities']:
            require(identity(row['path']) == row['identity'], 'critical_existing_library_identity')
        for row in target['files']:
            require(identity(Path(target['target'])/row['relative']) == row['identity'], 'installed_target_identity')
        require(sorted(str(p.relative_to(target['target'])).replace('\\', '/')
                       for p in Path(target['target']).rglob('*') if p.is_file()) ==
                sorted(x['relative'] for x in target['files']), 'no_added_target_library')
        for row in asset['completed_7B_files']:
            require(identity(row['path']) == row['identity'], 'original_asset_identity_no_weight_rehash')
        for row in inputs['inputs']:
            require(identity(row['pin']['path']) == row['identity'], 'closed_head_baseline_input_identity')
        require(Path(plan['original_assets']).resolve() == Path(asset['completed_7B_files'][0]['path']).parent.resolve(), 'same_official_asset_root')
        for inp in (plan['cohort']['baseline_assessment'], plan['head']['qualification']):
            read(inp)
    failed = read(plan["trigger_closed_INT8_failure"])
    require(failed["exit_code"] == 3221225477 and failed["cleanup_verified"] is True
        and failed["owned_GPU_cleanup_verified"] is True and failed["source_post_verified"] is True, "preserved_closed_INT8_trigger")
    check()
    return ref, plan, registration, check


def available_RAM():
    class Memory(ctypes.Structure):
        _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ('total','available','totalpage','availpage','virtual','availvirtual','extended')]
    value = Memory(); value.length = ctypes.sizeof(value)
    require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(value))), 'RAM_metadata')
    return value.available


def GPU_snapshot():
    # nvidia-smi is the installed NVML metadata interface; never a reset/kill.
    result = subprocess.run(['nvidia-smi', '--id='+GPU,
        '--query-gpu=index,uuid,name,memory.total,memory.free,utilization.gpu',
        '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=5, check=True)
    rows = [[x.strip() for x in r.split(',')] for r in result.stdout.strip().splitlines()]
    require(len(rows) == 1 and len(rows[0]) == 6, 'one_GPU_metadata')
    row = rows[0]
    require(row[0] == '0' and row[1] == GPU and '4070 Ti' in row[2], 'fixed_physical_GPU0_UUID')
    return {'index': 0, 'GPU_UUID': row[1], 'name': row[2], 'total_MiB': int(row[3]),
            'free_MiB': int(row[4]), 'utilization_percent': int(row[5])}


def own_GPU_absent(pid):
    result = subprocess.run(['nvidia-smi', '--query-compute-apps=pid,gpu_uuid',
        '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=5, check=True)
    return not any(len(row) == 2 and row[0].strip() == str(pid) and row[1].strip() == GPU
        for row in (line.split(',') for line in result.stdout.splitlines()))


def affinity_four(job):
    k = job.api.kernel
    k.GetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
    k.GetProcessAffinityMask.restype = ctypes.c_int
    k.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    k.SetProcessAffinityMask.restype = ctypes.c_int
    current, system = ctypes.c_size_t(), ctypes.c_size_t()
    require(bool(k.GetProcessAffinityMask(job.process, ctypes.byref(current), ctypes.byref(system))), 'own_affinity_read')
    bits = [1 << i for i in range(ctypes.sizeof(current)*8) if current.value & (1 << i)]
    require(len(bits) >= 4, 'four_CPUs')
    mask = sum(bits[:4])
    require(bool(k.SetProcessAffinityMask(job.process, mask)) and
        bool(k.GetProcessAffinityMask(job.process, ctypes.byref(current), ctypes.byref(system))) and
        current.value == mask, 'own_affinity_set_readback')
    job.evidence.update(CPU_affinity_mask=mask, CPU_logical_processors=4,
        CPU_threads_maximum=4, private_job_memory_MiB=24576, CUDA_VISIBLE_DEVICES=GPU)


def own_process_memory(job):
    class Counters(ctypes.Structure):
        _fields_ = [('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong)] + [(n,ctypes.c_size_t)
            for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage',
                      'QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage','PrivateUsage')]
    psapi = ctypes.WinDLL('psapi', use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
    psapi.GetProcessMemoryInfo.restype = ctypes.c_int
    value = Counters(); value.cb = ctypes.sizeof(value)
    require(bool(psapi.GetProcessMemoryInfo(job.process, ctypes.byref(value), value.cb)), 'own_process_memory')
    return {'private_usage_bytes':value.PrivateUsage,'peak_commit_bytes':value.PeakPagefileUsage,
        'working_set_bytes':value.WorkingSetSize,'peak_working_set_bytes':value.PeakWorkingSetSize}


def configure_memory_notification(job):
    """Best-effort 20GiB soft diagnostic, never a relaxed hard protection."""
    class Notification(ctypes.Structure):
        _fields_ = [(n,ctypes.c_uint64) for n in ('IoReadBytesLimit','IoWriteBytesLimit',
            'PerJobUserTimeLimit','JobMemoryLimit')] + [(n,ctypes.c_ulong) for n in (
            'RateControlTolerance','RateControlToleranceInterval','LimitFlags')]
    value = Notification(); value.JobMemoryLimit = 20*1024**3; value.LimitFlags = 0x200
    ok = bool(job.api.kernel.SetInformationJobObject(job.job,12,ctypes.byref(value),ctypes.sizeof(value)))
    return {'configured':ok,'soft_notification_bytes':20*1024**3,
        'Win32_error_if_unavailable':None if ok else ctypes.get_last_error(),
        'notification_is_not_hard_stop':True}


def job_memory_info(job):
    limits = job.api.ExtendedLimits()
    job.api.checked(job.api.kernel.QueryInformationJobObject(job.job,9,ctypes.byref(limits),ctypes.sizeof(limits),None))
    class Violation(ctypes.Structure):
        _fields_ = [('LimitFlags',ctypes.c_ulong),('ViolationLimitFlags',ctypes.c_ulong)] + [
            (n,ctypes.c_uint64) for n in ('IoReadBytes','IoReadBytesLimit','IoWriteBytes','IoWriteBytesLimit',
                'PerJobUserTime','PerJobUserTimeLimit','JobMemory','JobMemoryLimit')] + [
            ('RateControlTolerance',ctypes.c_ulong),('RateControlToleranceLimit',ctypes.c_ulong)]
    value = Violation()
    ok = bool(job.api.kernel.QueryInformationJobObject(job.job,13,ctypes.byref(value),ctypes.sizeof(value),None))
    return {'hard_LimitFlags':limits.BasicLimitInformation.LimitFlags,
        'process_commit_cap_bytes':limits.ProcessMemoryLimit,'Job_commit_cap_bytes':limits.JobMemoryLimit,
        'peak_process_commit_bytes':limits.PeakProcessMemoryUsed,'peak_Job_commit_bytes':limits.PeakJobMemoryUsed,
        'notification_query_available':ok,'notification_Win32_error':None if ok else ctypes.get_last_error(),
        'notification_limit_flags':value.LimitFlags if ok else None,
        'notification_violation_flags':value.ViolationLimitFlags if ok else None,
        'notification_JobMemory_bytes':value.JobMemory if ok else None,
        'notification_JobMemoryLimit_bytes':value.JobMemoryLimit if ok else None}


class BoundedStderrCapture:
    """Parent drains an anonymous pipe; no unsanitized stderr is written to disk.

    Child duplicates only this exact write handle from its verified parent.
    No change to frozen _WindowsJob or its restricted inherited handle list.
    """
    def __init__(self,path):
        import msvcrt
        import threading
        self.reader,self.writer = os.pipe()
        self.write_handle = msvcrt.get_osfhandle(self.writer)
        self.path = Path(path); self.stats = {'received_bytes':0,'saved_bytes':0,
            'redactions':0,'overlong_lines_omitted':0,'capacity_bytes':65536}
        self.thread = threading.Thread(target=self._drain,daemon=True)
        self.thread.start()

    def _drain(self):
        import re
        pending = b''; skipping = False
        secret = re.compile(r'(?i)(?:hf_[a-z0-9]{8,}|sk-[a-z0-9_-]{8,}|(?:password|token|authorization|secret)\s*[:=]\s*[^\s]+)')
        def emit(handle,line):
            text,count = secret.subn('[REDACTED]',line.decode('utf-8',errors='replace'))
            self.stats['redactions'] += count
            raw = text.encode('utf-8')[:max(0,65536-self.stats['saved_bytes'])]
            handle.write(raw);handle.flush();self.stats['saved_bytes'] += len(raw)
        try:
            with self.path.open('xb') as handle:
                emit(handle,b'Bounded redacted native stderr and fatal Python stacks; no credential environment inherited.\n')
                while True:
                    block = os.read(self.reader,4096)
                    if not block: break
                    self.stats['received_bytes'] += len(block)
                    pending += block
                    while b'\n' in pending:
                        line,pending = pending.split(b'\n',1)
                        if skipping: skipping = False
                        elif len(line)>8192:
                            self.stats['overlong_lines_omitted'] += 1;emit(handle,b'[overlong stderr line omitted]\n')
                        else: emit(handle,line+b'\n')
                    if len(pending)>8192:
                        if not skipping:
                            self.stats['overlong_lines_omitted'] += 1;emit(handle,b'[overlong stderr line omitted]\n')
                        pending=b'';skipping=True
                if pending and not skipping: emit(handle,pending)
        except BaseException as error:
            self.stats['reader_error_type'] = type(error).__name__
        finally:
            os.close(self.reader)

    def finish(self):
        os.close(self.writer)
        self.thread.join(3)
        return dict(self.stats,reader_closed=not self.thread.is_alive())


def attach_parent_stderr(parent_pid,write_handle):
    import msvcrt
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.DuplicateHandle.argtypes = [wintypes.HANDLE,wintypes.HANDLE,wintypes.HANDLE,
        ctypes.POINTER(wintypes.HANDLE),wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.DuplicateHandle.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    parent = kernel.OpenProcess(0x40,False,parent_pid)
    require(bool(parent),'open_exact_parent_duplicate_only')
    duplicate = wintypes.HANDLE()
    try:
        require(bool(kernel.DuplicateHandle(parent,wintypes.HANDLE(write_handle),kernel.GetCurrentProcess(),
            ctypes.byref(duplicate),0,False,2)),'duplicate_exact_stderr_pipe')
    finally:
        kernel.CloseHandle(parent)
    descriptor = msvcrt.open_osfhandle(duplicate.value,os.O_WRONLY|os.O_BINARY)
    os.dup2(descriptor,2);os.close(descriptor)
    kernel.SetStdHandle.argtypes = [wintypes.DWORD,wintypes.HANDLE]
    kernel.SetStdHandle.restype = wintypes.BOOL
    require(bool(kernel.SetStdHandle(0xfffffff4,wintypes.HANDLE(msvcrt.get_osfhandle(2)))),
        'child_only_STD_ERROR_HANDLE_redirect')
