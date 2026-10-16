"""Opt-in local CPU workers, contained in a private Windows Job object.

Importing this module never creates a process or loads a model. This is a
resource/lifecycle boundary for trusted workers, not an untrusted-code sandbox.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
from uuid import uuid4


class WorkerExecutionError(RuntimeError):
    """A fixed, non-sensitive error code; worker logs are never included."""

    def __init__(self, code: str, receipt_path: Path | None = None):
        self.code = code
        self.receipt_path = receipt_path
        super().__init__(code)


_SECRET_KEYS = {
    "password", "passwd", "pwd", "secret", "client_secret", "api_key", "apikey",
    "access_token", "refresh_token", "authorization", "credentials", "credential",
}


def _json_bytes(value: dict) -> bytes:
    if type(value) is not dict:
        raise WorkerExecutionError("invalid_worker_input")

    def check(item):
        if isinstance(item, dict):
            for key, child in item.items():
                if not isinstance(key, str) or key.lower().replace("-", "_") in _SECRET_KEYS:
                    raise WorkerExecutionError("invalid_worker_input")
                check(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                check(child)

    try:
        check(value)
        raw = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    except (ValueError, TypeError, RecursionError):
        raise WorkerExecutionError("invalid_worker_input") from None
    if len(raw) > 2 * 1024 * 1024:
        raise WorkerExecutionError("worker_input_too_large")
    return raw


class CpuWorkerExecutor:
    """A constructor-configured worker; HTTP/model payloads cannot choose commands.

    ``module_search_paths`` and ``worker_module`` are developer injection points
    for explicit test workers. They must never be populated from an HTTP request.
    Windows 10+ is required. Other platforms fail closed without spawning.
    """

    def __init__(
        self, runtime_root: Path, python_executable: Path | None = None, *,
        execution_enabled: bool = False, timeout_seconds: float = 180,
        memory_limit_mb: int = 8192, max_output_bytes: int = 2 * 1024 * 1024,
        worker_module: str = "mnc_harness.adapters.rtdetr_worker",
        module_search_paths: tuple[Path, ...] = (), max_cpu_threads: int = 4,
    ):
        if type(execution_enabled) is not bool:
            raise ValueError("execution_enabled must be a boolean")
        if not isinstance(timeout_seconds, (int, float)) or isinstance(timeout_seconds, bool) or not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive and finite")
        for value, minimum, name in ((memory_limit_mb, 64, "memory_limit_mb"), (max_output_bytes, 2, "max_output_bytes"), (max_cpu_threads, 1, "max_cpu_threads")):
            if type(value) is not int or value < minimum:
                raise ValueError(f"Invalid {name}")
        if not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", worker_module):
            raise ValueError("Invalid worker module")
        self.runtime_root = Path(runtime_root).resolve()
        self.python_executable = Path(python_executable or sys.executable).resolve()
        self.execution_enabled = execution_enabled
        self.timeout_seconds = float(timeout_seconds)
        self.memory_limit_mb = memory_limit_mb
        self.max_output_bytes = max_output_bytes
        self.worker_module = worker_module
        self.module_search_paths = tuple(Path(path).resolve() for path in module_search_paths)
        self.max_cpu_threads = max_cpu_threads
        self.last_receipt_path: Path | None = None
        self._lock = threading.Lock()

    def _environment(self, run_dir: Path) -> dict[str, str]:
        # Do not inherit service credentials, user PYTHONPATH or proxy settings.
        keep = {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "COMSPEC"}
        env = {key: value for key, value in os.environ.items() if key.upper() in keep}
        for directory in ("temp", "cache"):
            (run_dir / directory).mkdir()
        env.update({
            "TEMP": str(run_dir / "temp"), "TMP": str(run_dir / "temp"),
            "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1",
            "CUDA_VISIBLE_DEVICES": "-1", "HIP_VISIBLE_DEVICES": "", "ROCR_VISIBLE_DEVICES": "",
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
            "HF_HOME": str(run_dir / "cache"), "TORCH_HOME": str(run_dir / "cache"),
            "XDG_CACHE_HOME": str(run_dir / "cache"), "MPLCONFIGDIR": str(run_dir / "cache"),
        })
        for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            env[key] = str(self.max_cpu_threads)
        if self.module_search_paths:
            env["PYTHONPATH"] = os.pathsep.join(map(str, self.module_search_paths))
        return env

    def __call__(self, request: dict, manifest: dict) -> dict:
        if not self.execution_enabled:
            raise WorkerExecutionError("execution_disabled")
        if os.name != "nt":
            raise WorkerExecutionError("unsupported_worker_platform")
        request_bytes, manifest_bytes = _json_bytes(request), _json_bytes(manifest)
        if request.get("device", "cpu") != "cpu":
            raise WorkerExecutionError("cpu_worker_required")
        if not self.python_executable.is_file():
            raise WorkerExecutionError("worker_python_missing")
        if not self._lock.acquire(blocking=False):
            raise WorkerExecutionError("worker_busy")
        try:
            return self._run(request_bytes, manifest_bytes)
        finally:
            self._lock.release()

    def _cleanup_payload(self, run_dir: Path, run_id: str):
        # Verify the resolved absolute UUID target before any recursive removal.
        if run_dir.is_symlink() or run_dir.name != run_id or run_dir.resolve().parent != self.runtime_root:
            raise OSError("Runtime ownership path changed")
        for entry in run_dir.iterdir():
            if entry.name == "receipt.json":
                continue
            if entry.is_symlink():
                entry.unlink()
            elif entry.is_dir() and entry.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                entry.rmdir()  # Remove the junction itself, never its target.
            else:
                if not entry.resolve().is_relative_to(run_dir):
                    raise OSError("Runtime payload escaped its owned directory")
                if entry.is_dir():
                    shutil.rmtree(entry)
                else:
                    entry.unlink()

    @staticmethod
    def _capture_usage(run_dir: Path, receipt: dict):
        """Retain only bounded numeric provider usage before payload disposal."""
        checkpoint = run_dir / "usage-checkpoint.json"
        if not checkpoint.exists():
            return
        receipt["usage_checkpoint_status"] = "invalid"
        try:
            if checkpoint.is_symlink() or not checkpoint.is_file() or checkpoint.stat().st_size > 4096:
                return
            raw = checkpoint.read_bytes()
            usage = json.loads(raw)
            fields = {"input_tokens", "output_tokens", "cached_input_tokens", "reasoning_output_tokens"}
            if type(usage) is not dict or set(usage) != fields:
                return
            for key in ("input_tokens", "output_tokens"):
                if type(usage[key]) is not int or not 0 <= usage[key] <= 10**15:
                    return
            for key, total in (("cached_input_tokens", "input_tokens"), ("reasoning_output_tokens", "output_tokens")):
                if usage[key] is not None and (type(usage[key]) is not int or not 0 <= usage[key] <= usage[total]):
                    return
            receipt.update({"usage_checkpoint_status": "verified", "observed_usage": usage,
                            "usage_checkpoint_sha256": hashlib.sha256(raw).hexdigest()})
        except (OSError, ValueError, TypeError, RecursionError):
            return

    def _run(self, request_bytes: bytes, manifest_bytes: bytes) -> dict:
        self.last_receipt_path = None
        run_id = str(uuid4())
        run_dir = self.runtime_root / run_id
        run_dir.mkdir(parents=True, exist_ok=False)
        request_path, manifest_path, output_path = (run_dir / name for name in ("request.json", "manifest.json", "output.json"))
        receipt_path = run_dir / "receipt.json"
        self.last_receipt_path = receipt_path
        receipt = {
            "schema_version": 1, "run_id": run_id, "state": "starting", "device": "cpu",
            "started_at": datetime.now(timezone.utc).isoformat(), "cwd": str(run_dir),
            "python_executable": str(self.python_executable), "worker_module": self.worker_module,
            "request_sha256": hashlib.sha256(request_bytes).hexdigest(),
            "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "memory_limit_mb": self.memory_limit_mb, "max_cpu_threads": self.max_cpu_threads,
            "timeout_seconds": self.timeout_seconds, "cleanup_verified": False,
        }

        def save():
            temp_path = run_dir / "receipt.tmp"
            temp_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
            temp_path.replace(receipt_path)

        child = None
        failure = None
        interruption = None
        result = None
        try:
            request_path.write_bytes(request_bytes)
            manifest_path.write_bytes(manifest_bytes)
            save()
            args = [str(self.python_executable), "-B", "-m", self.worker_module,
                    "--request", str(request_path), "--manifest", str(manifest_path), "--output", str(output_path)]
            child = _WindowsJob()
            child.start(args, self._environment(run_dir), run_dir, self.memory_limit_mb)
            receipt.update(child.evidence)
            receipt["state"] = "running"
            save()
            child.resume()
            deadline = time.monotonic() + self.timeout_seconds
            while True:
                if output_path.exists() and output_path.stat().st_size > self.max_output_bytes:
                    raise WorkerExecutionError("worker_output_too_large")
                exit_code = child.poll()
                if exit_code is not None:
                    receipt["exit_code"] = exit_code
                    if exit_code != 0:
                        raise WorkerExecutionError("worker_failed")
                    break
                if time.monotonic() >= deadline:
                    raise WorkerExecutionError("worker_timeout")
                time.sleep(0.025)
            if not output_path.is_file() or output_path.is_symlink():
                raise WorkerExecutionError("worker_output_missing")
            with output_path.open("rb") as stream:
                output_bytes = stream.read(self.max_output_bytes + 1)
            if len(output_bytes) > self.max_output_bytes:
                raise WorkerExecutionError("worker_output_too_large")
            try:
                result = json.loads(output_bytes, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
            except (ValueError, UnicodeError, RecursionError):
                raise WorkerExecutionError("invalid_worker_output") from None
            if type(result) is not dict:
                raise WorkerExecutionError("invalid_worker_output")
            receipt["output_sha256"] = hashlib.sha256(output_bytes).hexdigest()
            receipt["state"] = "succeeded"
        except WorkerExecutionError as error:
            failure = error.code
        except Exception:
            failure = "worker_start_or_io_failed"
        except BaseException as error:
            failure = "worker_interrupted"
            interruption = error
        finally:
            try:
                if child is not None:
                    receipt.update(child.cleanup())
                else:
                    receipt.update({"cleanup_verified": True, "remaining_processes": 0})
            except (OSError, WorkerExecutionError):
                receipt["cleanup_verified"] = False
                failure = "worker_cleanup_unverified"
            self._capture_usage(run_dir, receipt)
            # Inputs/output and the worker's copied source/cache are disposable.
            if receipt["cleanup_verified"]:
                try:
                    self._cleanup_payload(run_dir, run_id)
                    receipt["payload_cleanup_verified"] = True
                except OSError:
                    receipt["payload_cleanup_verified"] = False
                    failure = failure or "worker_io_cleanup_failed"
            if not receipt["cleanup_verified"]:
                failure = "worker_cleanup_unverified"
            if failure is not None:
                receipt.update({"state": "failed", "error_code": failure})
            receipt["finished_at"] = datetime.now(timezone.utc).isoformat()
            save()
        if interruption is not None:
            raise interruption
        if failure is not None:
            raise WorkerExecutionError(failure, receipt_path) from None
        return result


class _WindowsJob:
    """Only its private Job handle is ever used to terminate descendants."""

    def __init__(self):
        if os.name != "nt":
            raise OSError("Windows required")
        self.api = _WindowsApi()
        self.job = self.process = self.thread = None
        self.evidence = {}
    def start(self, args: list[str], env: dict[str, str], cwd: Path, memory_limit_mb: int):
        api, k = self.api, self.api.kernel
        self.job = api.checked(k.CreateJobObjectW(None, None))
        limits = api.ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = 0x2000 | 0x100 | 0x200
        limits.ProcessMemoryLimit = limits.JobMemoryLimit = memory_limit_mb * 1024 * 1024
        api.checked(k.SetInformationJobObject(self.job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
        # Job list assigns at creation, closing the create->assign orphan window.
        size = ctypes.c_size_t()
        k.InitializeProcThreadAttributeList(None, 2, 0, ctypes.byref(size))
        attrs = ctypes.create_string_buffer(size.value)
        api.checked(k.InitializeProcThreadAttributeList(attrs, 2, 0, ctypes.byref(size)))
        null_handle = None
        try:
            security = api.SecurityAttributes(ctypes.sizeof(api.SecurityAttributes), None, True)
            null_handle = api.checked(k.CreateFileW("NUL", 0x80000000 | 0x40000000, 3, ctypes.byref(security), 3, 0, None))
            inherited = (wintypes.HANDLE * 1)(null_handle)
            jobs = (wintypes.HANDLE * 1)(self.job)
            api.checked(k.UpdateProcThreadAttribute(attrs, 0, 0x00020002, inherited, ctypes.sizeof(inherited), None, None))
            api.checked(k.UpdateProcThreadAttribute(attrs, 0, 0x0002000D, jobs, ctypes.sizeof(jobs), None, None))
            startup = api.StartupInfoEx()
            startup.StartupInfo.cb = ctypes.sizeof(startup)
            startup.StartupInfo.dwFlags = 0x100
            startup.StartupInfo.hStdInput = startup.StartupInfo.hStdOutput = startup.StartupInfo.hStdError = null_handle
            startup.lpAttributeList = ctypes.cast(attrs, ctypes.c_void_p)
            info = api.ProcessInformation()
            command = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
            environment = ctypes.create_unicode_buffer("\0".join(f"{key}={value}" for key, value in sorted(env.items(), key=lambda pair: pair[0].upper())) + "\0\0")
            flags = 0x4 | 0x400 | 0x80000 | 0x08000000  # suspended, Unicode, extended info, no console
            api.checked(k.CreateProcessW(args[0], command, None, None, True, flags, environment, str(cwd), ctypes.byref(startup), ctypes.byref(info)))
            self.process, self.thread = info.hProcess, info.hThread
            in_job = wintypes.BOOL()
            api.checked(k.IsProcessInJob(self.process, self.job, ctypes.byref(in_job)))
            if not in_job.value:
                raise WorkerExecutionError("worker_ownership_unverified")
            owner_sid = api.owner_sid(self.process)
            if owner_sid != api.owner_sid(k.GetCurrentProcess()):
                raise WorkerExecutionError("worker_ownership_unverified")
            created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
            api.checked(k.GetProcessTimes(self.process, ctypes.byref(created), ctypes.byref(exited), ctypes.byref(kernel), ctypes.byref(user)))
            self.evidence = {
                "pid": info.dwProcessId, "owner_sid": owner_sid,
                "process_created_filetime": (created.dwHighDateTime << 32) | created.dwLowDateTime,
                "process_group": "private_windows_job", "job_assigned_before_resume": True,
                "stdout_stderr": "discarded", "breakaway_allowed": False,
            }
        finally:
            k.DeleteProcThreadAttributeList(attrs)
            if null_handle:
                k.CloseHandle(null_handle)

    def resume(self):
        if self.api.kernel.ResumeThread(self.thread) == 0xFFFFFFFF:
            raise OSError("ResumeThread failed")
        self.api.kernel.CloseHandle(self.thread)
        self.thread = None

    def poll(self):
        code = self.api.kernel.WaitForSingleObject(self.process, 0)
        if code == 0x102:
            return None
        if code != 0:
            raise OSError("Process wait failed")
        exit_code = wintypes.DWORD()
        self.api.checked(self.api.kernel.GetExitCodeProcess(self.process, ctypes.byref(exit_code)))
        return exit_code.value

    def cleanup(self):
        k, api = self.api.kernel, self.api
        verified, remaining = self.job is None, 0
        try:
            if self.job:
                # The handle is private, unnamed and was never inherited.
                api.checked(k.TerminateJobObject(self.job, 1))
                deadline = time.monotonic() + 5
                while True:
                    account = api.Accounting()
                    api.checked(k.QueryInformationJobObject(self.job, 1, ctypes.byref(account), ctypes.sizeof(account), None))
                    remaining = account.ActiveProcesses
                    if remaining == 0:
                        verified = True
                        break
                    if time.monotonic() >= deadline:
                        break
                    time.sleep(0.025)
        finally:
            for name in ("thread", "process", "job"):
                handle = getattr(self, name)
                if handle:
                    k.CloseHandle(handle)
                    setattr(self, name, None)
        if not verified:
            raise WorkerExecutionError("worker_cleanup_unverified")
        return {"cleanup_verified": verified, "remaining_processes": remaining}


class _WindowsApi:
    """Win32 declarations are initialized only after explicit execution opt-in."""

    def __init__(self):
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        size_t = ctypes.c_size_t

        class SecurityAttributes(ctypes.Structure):
            _fields_ = [("nLength", wintypes.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wintypes.BOOL)]

        class StartupInfo(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR), ("lpTitle", wintypes.LPWSTR),
                        ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD), ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD),
                        ("dwXCountChars", wintypes.DWORD), ("dwYCountChars", wintypes.DWORD), ("dwFillAttribute", wintypes.DWORD),
                        ("dwFlags", wintypes.DWORD), ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD),
                        ("lpReserved2", ctypes.c_void_p), ("hStdInput", wintypes.HANDLE), ("hStdOutput", wintypes.HANDLE), ("hStdError", wintypes.HANDLE)]

        class StartupInfoEx(ctypes.Structure):
            _fields_ = [("StartupInfo", StartupInfo), ("lpAttributeList", ctypes.c_void_p)]

        class ProcessInformation(ctypes.Structure):
            _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE), ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]

        class BasicLimits(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                        ("MinimumWorkingSetSize", size_t), ("MaximumWorkingSetSize", size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

        class IoCounters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BasicLimits), ("IoInfo", IoCounters), ("ProcessMemoryLimit", size_t), ("JobMemoryLimit", size_t), ("PeakProcessMemoryUsed", size_t), ("PeakJobMemoryUsed", size_t)]

        class Accounting(ctypes.Structure):
            _fields_ = [(name, ctypes.c_int64) for name in ("TotalUserTime", "TotalKernelTime", "ThisPeriodTotalUserTime", "ThisPeriodTotalKernelTime")] + [(name, wintypes.DWORD) for name in ("TotalPageFaultCount", "TotalProcesses", "ActiveProcesses", "TotalTerminatedProcesses")]

        self.SecurityAttributes, self.StartupInfoEx, self.ProcessInformation = SecurityAttributes, StartupInfoEx, ProcessInformation
        self.ExtendedLimits, self.Accounting = ExtendedLimits, Accounting
        handle, ptr, dword, boolean = wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL
        signatures = {
            "CreateJobObjectW": ([ptr, wintypes.LPCWSTR], handle), "SetInformationJobObject": ([handle, ctypes.c_int, ptr, dword], boolean),
            "InitializeProcThreadAttributeList": ([ptr, dword, dword, ctypes.POINTER(size_t)], boolean),
            "UpdateProcThreadAttribute": ([ptr, dword, size_t, ptr, size_t, ptr, ptr], boolean), "DeleteProcThreadAttributeList": ([ptr], None),
            "CreateFileW": ([wintypes.LPCWSTR, dword, dword, ptr, dword, dword, handle], handle),
            "CreateProcessW": ([wintypes.LPCWSTR, wintypes.LPWSTR, ptr, ptr, boolean, dword, ptr, wintypes.LPCWSTR, ptr, ptr], boolean),
            "IsProcessInJob": ([handle, handle, ctypes.POINTER(boolean)], boolean), "GetCurrentProcess": ([], handle),
            "GetProcessTimes": ([handle, ptr, ptr, ptr, ptr], boolean), "ResumeThread": ([handle], dword),
            "CloseHandle": ([handle], boolean), "WaitForSingleObject": ([handle, dword], dword),
            "GetExitCodeProcess": ([handle, ctypes.POINTER(dword)], boolean), "TerminateJobObject": ([handle, wintypes.UINT], boolean),
            "QueryInformationJobObject": ([handle, ctypes.c_int, ptr, dword, ptr], boolean), "LocalFree": ([ptr], ptr),
        }
        for name, (args, result) in signatures.items():
            fn = getattr(self.kernel, name)
            fn.argtypes, fn.restype = args, result
        for name, args in {
            "OpenProcessToken": [handle, dword, ctypes.POINTER(handle)],
            "GetTokenInformation": [handle, ctypes.c_int, ptr, dword, ctypes.POINTER(dword)],
            "ConvertSidToStringSidW": [ptr, ctypes.POINTER(wintypes.LPWSTR)],
        }.items():
            fn = getattr(self.advapi, name)
            fn.argtypes, fn.restype = args, boolean

    @staticmethod
    def checked(value):
        if not value or value == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        return value

    def owner_sid(self, process):
        token = wintypes.HANDLE()
        self.checked(self.advapi.OpenProcessToken(process, 0x8, ctypes.byref(token)))
        try:
            needed = wintypes.DWORD()
            self.advapi.GetTokenInformation(token, 1, None, 0, ctypes.byref(needed))
            data = ctypes.create_string_buffer(needed.value)
            self.checked(self.advapi.GetTokenInformation(token, 1, data, needed, ctypes.byref(needed)))
            sid = ctypes.cast(data, ctypes.POINTER(ctypes.c_void_p))[0]
            text = wintypes.LPWSTR()
            self.checked(self.advapi.ConvertSidToStringSidW(sid, ctypes.byref(text)))
            try:
                return text.value
            finally:
                self.kernel.LocalFree(text)
        finally:
            self.kernel.CloseHandle(token)
