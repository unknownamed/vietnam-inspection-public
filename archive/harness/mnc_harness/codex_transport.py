"""Opt-in Codex planning transport. Import and the default mode never spawn work.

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

from .process_runner import CpuWorkerExecutor, WorkerExecutionError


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


class CodexCliTransport:
    """Constructor-only command settings; requests contain only prompt/schema.

    ``executor`` is a trusted developer injection for explicit fake-worker tests.
    Neither that injection nor command/auth configuration belongs in HTTP input.
    ``model=None`` means the CLI default, with no claim about the actual model.
    """

    def __init__(self, root: Path, codex_executable: Path, *, auth_home: Path | None = None,
                 model: str | None = None, reasoning_effort: str = "high",
                 execution_enabled: bool = False, executor: Callable | None = None,
                 timeout_seconds: float = 900, memory_limit_mb: int = 4096):
        if type(execution_enabled) is not bool:
            raise ValueError("execution_enabled must be a boolean")
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (float, int))
                or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 3600):
            raise ValueError("timeout_seconds must be within (0, 3600]")
        if type(memory_limit_mb) is not int or not 64 <= memory_limit_mb <= 16384:
            raise ValueError("memory_limit_mb must be within [64, 16384]")
        if reasoning_effort not in {"minimal", "low", "medium", "high", "xhigh"}:
            raise ValueError("unsupported reasoning effort")
        if model is not None and (not isinstance(model, str) or not model.strip() or len(model) > 128
                                  or any(ord(c) < 32 for c in model)):
            raise ValueError("invalid model")
        self.root = Path(root).resolve()
        self.codex_executable = Path(codex_executable).absolute()
        self.auth_home = Path(auth_home).absolute() if auth_home is not None else None
        self.model, self.reasoning_effort = model, reasoning_effort
        self.execution_enabled = execution_enabled
        self.timeout_seconds, self.memory_limit_mb = float(timeout_seconds), memory_limit_mb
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
            "executable": str(executable), "executable_sha256": _digest(executable),
            "package_path": str(package_path), "package_sha256": _digest(package_path),
            "package_version": package_version, "expected_native_version": NATIVE_VERSION,
            "auth_home": str(self.auth_home) if self.auth_home is not None else None,
            "requested_model": self.model, "actual_model": None, "reasoning_effort": self.reasoning_effort,
            "timeout_seconds": self.timeout_seconds, "memory_limit_mb": self.memory_limit_mb,
            "max_stream_bytes": MAX_STREAM_BYTES, "max_line_bytes": MAX_LINE_BYTES,
            "disabled_features": list(DISABLED_FEATURES), "sandbox": "read-only",
            "approval_policy": "never", "web_search": "disabled", "ephemeral": True,
            "ignore_user_config": True,
            "implementation_sha256": {name: _digest(here / name) for name in
                                      ("codex_transport.py", "codex_worker.py", "process_runner.py")},
        }

    @staticmethod
    def _result(*, ok=False, proposal=None, usage=None, cleanup_verified=False, error_code=None, receipt_path=None):
        return {"schema_version": 1, "ok": ok, "proposal": proposal, "usage": usage,
                "cleanup_verified": cleanup_verified, "error_code": error_code,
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
                    or value.get("worker_module") != "mnc_harness.codex_worker"):
                return None, None
            return candidate, value
        except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
            return None, None

    def __call__(self, request: dict) -> dict:
        if not self.execution_enabled:
            return self._result(cleanup_verified=True, error_code="execution_disabled")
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
            executor = CpuWorkerExecutor(
                self.root, execution_enabled=True, timeout_seconds=self.timeout_seconds,
                memory_limit_mb=self.memory_limit_mb, max_output_bytes=MAX_STREAM_BYTES,
                worker_module="mnc_harness.codex_worker", module_search_paths=(Path(__file__).resolve().parent.parent,),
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
            payload = executor(request, manifest)
        except WorkerExecutionError as error:
            failure = error.code
            receipt_path = error.receipt_path
        except Exception:
            failure, receipt_path = "codex_executor_failed", getattr(executor, "last_receipt_path", None)
        else:
            receipt_path = getattr(executor, "last_receipt_path", None)
        path, receipt = self._receipt(receipt_path, previous, request_sha256, manifest_sha256)
        cleaned = bool(receipt is not None and receipt.get("cleanup_verified") is True
                       and receipt.get("payload_cleanup_verified") is True
                       and type(receipt.get("remaining_processes")) is int and receipt["remaining_processes"] == 0
                       and receipt.get("process_group") == "private_windows_job"
                       and receipt.get("job_assigned_before_resume") is True and receipt.get("breakaway_allowed") is False)
        usage = receipt.get("observed_usage") if receipt is not None else None
        usage = usage if valid_usage(usage) else None
        expected_keys = {"schema_version", "ok", "proposal", "usage", "error_code"}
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
        if not cleaned:
            failure = "codex_cleanup_unverified"
        if usage is None:
            failure = failure or "codex_usage_unknown"
        if failure is not None:
            return self._result(usage=usage, cleanup_verified=cleaned, error_code=failure, receipt_path=path)
        return self._result(ok=True, proposal=payload["proposal"], usage=usage, cleanup_verified=True, receipt_path=path)
