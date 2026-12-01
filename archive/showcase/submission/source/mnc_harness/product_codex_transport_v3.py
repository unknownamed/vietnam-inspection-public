"""Explicit product-only Codex report transport. Import and the default mode never spawn work.

The native CLI is a child of the existing CPU worker's private Windows Job.
This is a planning adapter, not a model runner or a command execution endpoint.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Callable
from uuid import uuid4

from .process_runner import CpuWorkerExecutor, WorkerExecutionError, _WindowsJob, _json_bytes
from datetime import datetime, timezone
import os, sys, time
from threading import Event
from types import ModuleType


NATIVE_VERSION = "0.162.1"
MAX_STREAM_BYTES = 2 * 1024 * 1024
MAX_LINE_BYTES = 128 * 1024
DISABLED_FEATURES = (
    "shell_tool", "unified_exec", "apps", "plugins", "hooks", "multi_agent",
    "skill_search", "shell_snapshot",
)
USAGE_KEYS = frozenset(("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens"))


def _digest(path: Path) -> str | None:
    try:
        if path.is_symlink() or not path.is_file():
            return None
        value = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                value.update(chunk)
        return value.hexdigest()
    except OSError:
        return None


def _strict_json(raw: str | bytes):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_json")))


def valid_usage(value) -> bool:
    """Only observed totals are required; optional breakdowns remain missing."""
    if type(value) is not dict or set(value) != USAGE_KEYS:
        return False
    for key, number in value.items():
        if number is None and key in {"cached_input_tokens", "reasoning_output_tokens"}:
            continue
        if type(number) is not int or number < 0:
            return False
    return (value["cached_input_tokens"] is None or value["cached_input_tokens"] <= value["input_tokens"]) and (
        value["reasoning_output_tokens"] is None or value["reasoning_output_tokens"] <= value["output_tokens"])


class ProductCodexTransport:
    """Constructor-only command settings; requests contain only prompt/schema.

    ``executor`` is a trusted developer injection for explicit fake-worker tests.
    Neither that injection nor command/auth configuration belongs in HTTP input.
    ``model=None`` means the CLI default, with no claim about the actual model.
    """

    def __init__(self, root: Path, codex_executable: Path, *, auth_home: Path | None = None,
                 model: str | None = "gpt-6.1-sol", reasoning_effort: str = "medium",
                 execution_enabled: bool = False, executor: Callable | None = None,
                 timeout_seconds: float | None = None, memory_limit_mb: int = 8192):
        if type(execution_enabled) is not bool:
            raise ValueError("execution_enabled must be a boolean")
        if timeout_seconds is not None and (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (float, int))
                or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 3600):
            raise ValueError("timeout_seconds must be None or within (0, 3600]")
        if type(memory_limit_mb) is not int or not 64 <= memory_limit_mb <= 16384:
            raise ValueError("memory_limit_mb must be within [64, 16384]")
        if reasoning_effort not in {"minimal", "low", "medium", "high", "xhigh"}:
            raise ValueError("unsupported reasoning effort")
        if model is not None and (not isinstance(model, str) or not model.strip() or len(model) > 128
                                  or any(ord(c) < 32 for c in model)):
            raise ValueError("invalid model")
        if model != "gpt-6.1-sol" or reasoning_effort != "medium" or memory_limit_mb != 8192:
            raise ValueError("product_fixed_model_effort_memory")
        self.root = Path(root).resolve()
        self.codex_executable = Path(codex_executable).absolute()
        self.auth_home = Path(auth_home).absolute() if auth_home is not None else None
        self.model, self.reasoning_effort = model, reasoning_effort
        self.execution_enabled = execution_enabled
        self.timeout_seconds = None if timeout_seconds is None else float(timeout_seconds)
        self.memory_limit_mb = memory_limit_mb
        self._executor = executor
        self._snapshot = self._configuration()
        self._fingerprint = hashlib.sha256(json.dumps(self._snapshot, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    @property
    def fingerprint(self) -> str:
        return self._fingerprint

    def _configuration(self) -> dict:
        executable = self.codex_executable
        package_path = executable.parents[3] / "package.json" if len(executable.parents) >= 4 else executable.parent / "package.json"
        package_version = None
        try:
            if package_path.stat().st_size <= 16 * 1024 and not package_path.is_symlink():
                package = _strict_json(package_path.read_bytes())
                if type(package) is dict and package.get("name") == "@openai/codex":
                    package_version = package.get("version")
        except (OSError, ValueError, UnicodeError, RecursionError):
            pass
        here = Path(__file__).resolve().parent
        return {
            "schema_version": 1, "runtime_root": str(self.root), "execution_enabled": self.execution_enabled,
            "python_executable": str(Path(sys.executable).resolve()), "python_sha256": _digest(Path(sys.executable).resolve()),
            "python_venv_cfg_sha256": _digest(Path(sys.executable).resolve().parent.parent/"pyvenv.cfg"),
            "executable": str(executable), "executable_sha256": _digest(executable),
            "package_path": str(package_path), "package_sha256": _digest(package_path),
            "package_version": package_version, "expected_native_version": NATIVE_VERSION,
            "auth_home": str(self.auth_home) if self.auth_home is not None else None,
            "requested_model": self.model, "actual_model": None, "reasoning_effort": self.reasoning_effort,
            "timeout_seconds": self.timeout_seconds, "memory_limit_mb": self.memory_limit_mb,
            "max_stream_bytes": MAX_STREAM_BYTES, "max_line_bytes": MAX_LINE_BYTES,
            "disabled_features": list(DISABLED_FEATURES), "sandbox": "read-only",
            "approval_policy": "never", "web_search": "disabled", "ephemeral": False, "product_report_scope": "product-Codex-report-v1", "max_cpu_threads": 2,
            "ignore_user_config": True, "project_doc_max_bytes": 0,
            "implementation_root": str(here),
            "ownership_sha256": "e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7",
            "implementation_sha256": {name: _digest(here / name) for name in
                                      ("product_codex_transport_v3.py", "product_codex_worker_v3.py", "process_runner.py")},
        }

    @staticmethod
    def _result(*, ok=False, proposal=None, usage=None, cleanup_verified=False, error_code=None, receipt_path=None, observed_runtime=None):
        return {"schema_version": 1, "ok": ok, "proposal": proposal, "usage": usage,
                "cleanup_verified": cleanup_verified, "error_code": error_code,
                "observed_runtime": observed_runtime,
                "receipt_path": str(receipt_path) if receipt_path is not None else None}

    def _receipt(self, path, previous, request_sha256, manifest_sha256):
        if path is None:
            return None, None
        try:
            candidate = Path(path)
            if (previous is not None and candidate.resolve() == Path(previous).resolve()):
                return None, None
            if (candidate.name != "receipt.json" or candidate.is_symlink()
                    or candidate.parent.resolve().parent != self.root or candidate.stat().st_size > 32 * 1024):
                return None, None
            value = _strict_json(candidate.read_bytes())
            if (type(value) is not dict or value.get("cwd") != str(candidate.parent.resolve())
                    or value.get("request_sha256") != request_sha256 or value.get("manifest_sha256") != manifest_sha256
                    or value.get("worker_module") != "mnc_harness.product_codex_worker_v3"):
                return None, None
            return candidate, value
        except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
            return None, None

    def __call__(self, request: dict, *, stop: Event | None = None) -> dict:
        if not self.execution_enabled:
            return self._result(cleanup_verified=True, error_code="execution_disabled")
        if stop is not None and not isinstance(stop, Event):
            return self._result(cleanup_verified=True, error_code="codex_invalid_stop_event")
        if self.timeout_seconds is None and stop is None:
            return self._result(cleanup_verified=True, error_code="codex_operating_stop_event_required")
        if stop is not None and stop.is_set():
            return self._result(cleanup_verified=True, error_code="codex_cancelled")
        if (type(request) is not dict or set(request) != {"prompt", "schema"}
                or not isinstance(request["prompt"], str) or not request["prompt"].strip()
                or type(request["schema"]) is not dict):
            return self._result(cleanup_verified=True, error_code="invalid_codex_request")
        try:
            raw = json.dumps(request, ensure_ascii=False, allow_nan=False).encode("utf-8")
            if len(raw) > MAX_STREAM_BYTES:
                return self._result(cleanup_verified=True, error_code="codex_request_too_large")
        except (ValueError, TypeError, RecursionError, UnicodeError):
            return self._result(cleanup_verified=True, error_code="invalid_codex_request")
        if self.codex_executable.suffix.lower() != ".exe" or self.codex_executable.is_symlink():
            return self._result(cleanup_verified=True, error_code="codex_native_executable_required")
        if not self.codex_executable.is_file():
            return self._result(cleanup_verified=True, error_code="codex_executable_missing")
        current = self._configuration()
        if current != self._snapshot:
            return self._result(cleanup_verified=True, error_code="codex_fingerprint_changed")
        if current["package_version"] != NATIVE_VERSION + "-win32-x64":
            return self._result(cleanup_verified=True, error_code="codex_version_mismatch")
        if self.auth_home is None or self.auth_home.is_symlink() or not self.auth_home.is_dir():
            return self._result(cleanup_verified=True, error_code="codex_auth_home_required")
        try:
            with self.codex_executable.open("rb") as stream:
                if stream.read(2) != b"MZ":
                    return self._result(cleanup_verified=True, error_code="codex_native_executable_required")
        except OSError:
            return self._result(cleanup_verified=True, error_code="codex_executable_missing")
        executor = self._executor
        if executor is None:
            executor = ProductCpuExecutor(
                self.root, python_executable=Path(current["python_executable"]), execution_enabled=True, timeout_seconds=self.timeout_seconds,
                memory_limit_mb=self.memory_limit_mb, max_output_bytes=MAX_STREAM_BYTES,
                max_cpu_threads=2, worker_module="mnc_harness.product_codex_worker_v3", module_search_paths=(Path(__file__).resolve().parent.parent,),
            )
            self._executor = executor
        payload, failure = None, None
        # A per-call nonce also rejects older matching receipts across transport
        # instances or identical repeated prompts, without persisting request text.
        manifest = dict(current, transport_fingerprint=self.fingerprint, transport_request_id=str(uuid4()))
        def canonical_digest(value):
            return hashlib.sha256(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")).hexdigest()
        request_sha256, manifest_sha256 = canonical_digest(request), canonical_digest(manifest)
        previous = getattr(executor, "last_receipt_path", None)
        try:
            payload = executor(request, manifest, stop=stop)
        except WorkerExecutionError as error:
            failure = error.code
            receipt_path = error.receipt_path
        except Exception:
            failure, receipt_path = "codex_executor_failed", getattr(executor, "last_receipt_path", None)
        else:
            receipt_path = getattr(executor, "last_receipt_path", None)
        path, receipt = self._receipt(receipt_path, previous, request_sha256, manifest_sha256)
        # Exact owned cleanup is independent of readiness. A suspended child
        # whose CPU binding failed can be truly closed without being runnable.
        cleaned = bool(receipt is not None and receipt.get("cleanup_verified") is True
                       and receipt.get("payload_cleanup_verified") is True
                       and type(receipt.get("remaining_processes")) is int and receipt["remaining_processes"] == 0)
        protected = bool(cleaned and receipt.get("process_group") == "private_windows_job"
                       and receipt.get("job_assigned_before_resume") is True and receipt.get("breakaway_allowed") is False
                       and receipt.get("CPU_logical_processors") == 2
                       and receipt.get("memory_limit_mb") == 8192
                       and receipt.get("product_CPU_binding") is True
                       and receipt.get("actual_Job_membership_readback_verified") is True
                       and receipt.get("actual_Job_memory_limits_readback_verified") is True
                       and receipt.get("worker_resumed") is True)
        if not protected:
            failure = failure or "product_execution_protection_unverified"
        usage = receipt.get("observed_usage") if receipt is not None else None
        usage = usage if valid_usage(usage) else None
        expected_keys = {"schema_version", "ok", "proposal", "usage", "error_code", "observed_runtime"}
        if receipt is not None and type(payload) is dict and set(payload) == expected_keys and type(payload.get("schema_version")) is int and payload["schema_version"] == 1:
            if valid_usage(payload.get("usage")):
                if usage is not None and payload["usage"] != usage:
                    failure = failure or "codex_usage_mismatch"
                else:
                    usage = payload["usage"]
            elif payload.get("usage") is not None:
                failure = failure or "codex_invalid_worker_output"
            if type(payload.get("ok")) is not bool:
                failure = failure or "codex_invalid_worker_output"
            elif payload["ok"] is not True:
                code = payload.get("error_code")
                failure = failure or (code if isinstance(code, str) and code.startswith("codex_") and len(code) < 96
                                      and code.replace("_", "").isalnum() else "codex_worker_failed")
            elif type(payload.get("proposal")) is not dict or payload.get("error_code") is not None:
                failure = failure or "codex_invalid_worker_output"
        elif failure is None:
            failure = "codex_invalid_worker_output"
        if self._configuration() != self._snapshot:
            failure = "codex_source_or_runtime_changed"
        if not cleaned:
            failure = "codex_cleanup_unverified"
        if usage is None:
            failure = failure or "codex_usage_unknown"
        if failure is not None:
            return self._result(usage=usage, cleanup_verified=cleaned, error_code=failure, receipt_path=path)
        observed = payload.get("observed_runtime")
        if type(observed) is not dict or observed.get("model") != self.model or observed.get("reasoning_effort") != self.reasoning_effort:
            return self._result(usage=usage, cleanup_verified=True, error_code="codex_actual_context_unobserved", receipt_path=path)
        return self._result(ok=True, proposal=payload["proposal"], usage=usage, cleanup_verified=True, receipt_path=path, observed_runtime=observed)


RAW_BOOTSTRAP = "import hashlib,json,os,sys,types\nfrom pathlib import Path\nargs=dict(zip(sys.argv[1::2],sys.argv[2::2]));manifest=Path(args['--manifest'])\nwith manifest.open('rb') as f: raw=f.read(2097153)\nassert len(raw)<=2097152\nm=json.loads(raw);base=Path(m['implementation_root']);assert base.is_absolute() and base.name=='mnc_harness'\npkg=types.ModuleType('mnc_harness');pkg.__path__=[];sys.modules['mnc_harness']=pkg\nfor name in ('process_runner.py','product_codex_transport_v3.py','product_codex_worker_v3.py'):\n p=base/name;assert p.resolve()==p.absolute() and not any(q.is_symlink() or q.is_junction() for q in (p,*p.parents))\n with p.open('rb') as f:\n  a=os.fstat(f.fileno());b=f.read(262145);z=os.fstat(f.fileno())\n assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns) and len(b)<=262144 and hashlib.sha256(b).hexdigest()==m['implementation_sha256'][name]\n mod=types.ModuleType('mnc_harness.'+p.stem);mod.__file__=str(p);mod.__package__='mnc_harness';sys.modules[mod.__name__]=mod\n exec(compile(b,str(p),'exec',dont_inherit=True),mod.__dict__)\nraise SystemExit(sys.modules['mnc_harness.product_codex_worker_v3'].main())\n"


def _ownership_binding():
    source=Path(__file__).resolve().parents[1]/'profiles/reviewed-product-session-v7/ownership_v1.py'
    with source.open('rb') as f:
        a=os.fstat(f.fileno());raw=f.read(16385);b=os.fstat(f.fileno())
    if len(raw)>16384 or (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)!=(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns) or hashlib.sha256(raw).hexdigest()!='e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7':
        raise WorkerExecutionError('product_CPU_binding_source_changed')
    mod=ModuleType('_product_Codex_checked_ownership');mod.__file__=str(source)
    exec(compile(raw,str(source),'exec',dont_inherit=True),mod.__dict__)
    return mod.bind_owned_CPU_two_processors


class ProductCpuExecutor(CpuWorkerExecutor):
    """Trusted original Job lifecycle; only checked-raw startup and real CPU2 added."""
    def __init__(self, *args, timeout_seconds=None, **kwargs):
        # Base validation remains frozen. Its finite constructor value is never
        # used to run work: this subclass installs the actual nullable budget.
        if timeout_seconds is not None and (type(timeout_seconds) not in (int, float)
                or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 3600):
            raise ValueError("explicit_test_execution_budget")
        super().__init__(*args, timeout_seconds=1 if timeout_seconds is None else timeout_seconds, **kwargs)
        self.timeout_seconds = None if timeout_seconds is None else float(timeout_seconds)
        self._request_stop = None

    def __call__(self, request, manifest, *, stop=None):
        # Event is local to the exact locked request; it never enters JSON or
        # addresses another process, profile, borrowed model, or resident Job.
        if stop is not None and not isinstance(stop, Event):
            raise WorkerExecutionError("codex_invalid_stop_event")
        if self.timeout_seconds is None and stop is None:
            raise WorkerExecutionError("codex_operating_stop_event_required")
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
            self._request_stop = stop
            return self._run(request_bytes, manifest_bytes)
        finally:
            self._request_stop = None
            self._lock.release()

    def _environment(self,run_dir):
        env=super()._environment(run_dir)
        env['PATH']=''
        return env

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
            "timeout_seconds": self.timeout_seconds, "cleanup_verified": False, "worker_resumed": False,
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
            if self._request_stop is not None and self._request_stop.is_set():
                raise WorkerExecutionError("codex_cancelled")
            request_path.write_bytes(request_bytes)
            manifest_path.write_bytes(manifest_bytes)
            save()
            args = [str(self.python_executable), "-I", "-B", "-S", "-c", RAW_BOOTSTRAP,
                    "--request", str(request_path), "--manifest", str(manifest_path), "--output", str(output_path)]
            child = _WindowsJob()
            child.start(args, self._environment(run_dir), run_dir, self.memory_limit_mb)
            bind = _ownership_binding()
            try:
                bind(child)  # Frozen helper intentionally returns None.
            finally:
                # Preserve real private ownership evidence even if binding fails.
                receipt.update(child.evidence)
            import ctypes
            mask, system = ctypes.c_size_t(), ctypes.c_size_t()
            kernel=child.api.kernel
            kernel.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
            kernel.GetProcessAffinityMask.restype=ctypes.c_int
            if (not kernel.GetProcessAffinityMask(child.process,ctypes.byref(mask),ctypes.byref(system))
                or mask.value.bit_count()!=2 or mask.value!=child.evidence.get("CPU_affinity_mask")
                or child.evidence.get("CPU_logical_processors")!=2):
                raise WorkerExecutionError("product_exact_CPU2_required")
            kernel.IsProcessInJob.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_int)]
            kernel.IsProcessInJob.restype=ctypes.c_int
            member=ctypes.c_int()
            if not kernel.IsProcessInJob(child.process,child.job,ctypes.byref(member)) or not member.value:
                raise WorkerExecutionError("product_exact_private_Job_required")
            child.evidence["CUDA_VISIBLE_DEVICES"] = "-1"
            receipt.update(child.evidence)
            receipt["product_CPU_binding"] = True
            receipt["actual_CPU_affinity_readback"] = mask.value
            receipt["actual_Job_membership_readback_verified"] = True
            limits=child.api.ExtendedLimits()
            child.api.checked(child.api.kernel.QueryInformationJobObject(child.job,9,
                __import__('ctypes').byref(limits),__import__('ctypes').sizeof(limits),None))
            if limits.ProcessMemoryLimit!=8192*1024**2 or limits.JobMemoryLimit!=8192*1024**2:
                raise WorkerExecutionError('product_private_memory_readback_failed')
            receipt['actual_Job_memory_limits_readback_verified']=True
            receipt["state"] = "running"
            save()
            if self._request_stop is not None and self._request_stop.is_set():
                raise WorkerExecutionError("codex_cancelled")
            child.resume()
            receipt["worker_resumed"]=True
            save()
            # None is an operational calculation, with no elapsed-time kill.
            # Numeric budgets are only explicit finite qualification budgets.
            deadline = None if self.timeout_seconds is None else time.monotonic() + self.timeout_seconds
            while True:
                if self._request_stop is not None and self._request_stop.is_set():
                    receipt["cancel_requested"] = True
                    raise WorkerExecutionError("codex_cancelled")
                if output_path.exists() and output_path.stat().st_size > self.max_output_bytes:
                    raise WorkerExecutionError("worker_output_too_large")
                exit_code = child.poll()
                if exit_code is not None:
                    receipt["exit_code"] = exit_code
                    if exit_code != 0:
                        raise WorkerExecutionError("worker_failed")
                    break
                if deadline is not None and time.monotonic() >= deadline:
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
                    receipt.update(child.evidence)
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
