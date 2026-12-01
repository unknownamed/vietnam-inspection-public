"""Owned ResearchService cancellation for the existing WSL namespace provider.

Import/registration are inert. Only a trusted marker requests Linux teardown;
the original provider's full namespace receipt, not the Event, proves cleanup.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import stat
import subprocess
from threading import Lock, RLock
from uuid import UUID

from . import os_isolation
from .os_isolation import WslBubblewrapExecutor, _bytes, _plain
from .process_runner import WorkerExecutionError, _json_bytes


def _hash(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


@dataclass(frozen=True)
class WslPathMapping:
    """Parent-pinned result of an explicit, completed setup observation."""
    distribution: str
    windows_root: str
    linux_root: str
    receipt_path: Path
    receipt_sha256: str

    def __post_init__(self):
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", self.distribution)
                or not re.fullmatch(r"[A-Za-z]:\\", self.windows_root)
                or not re.fullmatch(r"[0-9a-f]{64}", self.receipt_sha256)
                or not Path(self.receipt_path).is_absolute()
                or not PurePosixPath(self.linux_root).is_absolute() or self.linux_root == "/"
                or PurePosixPath(self.linux_root).as_posix() != self.linux_root
                or ".." in PurePosixPath(self.linux_root).parts):
            raise ValueError("research_wsl_mapping_configuration_invalid")

    def metadata(self):
        return {"distribution": self.distribution, "windows_root": self.windows_root,
            "linux_root": self.linux_root, "receipt_path": str(self.receipt_path),
            "receipt_sha256": self.receipt_sha256}

    def _translate_text(self, value):
        path = PureWindowsPath(value)
        if not path.is_absolute() or ".." in path.parts:
            raise ValueError("research_wsl_mapping_path_invalid")
        try:
            relative = path.relative_to(PureWindowsPath(self.windows_root))
        except ValueError:
            raise ValueError("research_wsl_mapping_outside_registered_root") from None
        return PurePosixPath(self.linux_root).joinpath(*relative.parts).as_posix()

    def verify(self, distribution):
        path = _plain(self.receipt_path)
        if (distribution != self.distribution or not path.is_file() or path.stat().st_size > 65536
                or _hash(path) != self.receipt_sha256):
            raise ValueError("research_wsl_mapping_authority_changed")
        value = json.loads(path.read_bytes())
        expected = {"schema_version": 1, "kind": "completed_trusted_wslpath_setup_observation",
            "distribution": self.distribution, "windows_root": self.windows_root,
            "linux_root": self.linux_root, "setup_commands_completed": 2,
            "setup_implementation_sha256": _hash(__file__)}
        if (set(value) != set(expected) | {"probe_windows_path", "probe_linux_path"}
                or any(type(value[key]) is not type(item) or value[key] != item for key, item in expected.items())
                or self._translate_text(value["probe_windows_path"]) != value["probe_linux_path"]):
            raise ValueError("research_wsl_mapping_authority_changed")
        return True

    def translate(self, path):
        self.verify(self.distribution)
        return self._translate_text(str(_plain(path)))


def observe_wsl_path_mapping(*, distribution, receipt_path, probe_path):
    """Explicit read-only setup, outside a running ResearchService graph.

    The returned authority records two completed wslpath calls. Runtime path
    conversion then starts no helper process at all.
    """
    if os.name != "nt" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", distribution):
        raise ValueError("research_wsl_mapping_setup_windows_required")
    probe = _plain(probe_path)
    root = PureWindowsPath(str(probe)).anchor
    def observed(path):
        result = subprocess.run(["wsl.exe", "--distribution", distribution, "--exec", "/usr/bin/wslpath", "-u", str(path)],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15, check=True)
        if len(result.stdout) > 16384:
            raise ValueError("research_wsl_mapping_setup_output_invalid")
        return result.stdout.decode("utf-8").strip().rstrip("/")
    linux_root, linux_probe = observed(root), observed(probe)
    path = _plain(receipt_path)
    value = {"schema_version": 1, "kind": "completed_trusted_wslpath_setup_observation",
        "distribution": distribution, "windows_root": root, "linux_root": linux_root,
        "setup_commands_completed": 2, "setup_implementation_sha256": _hash(__file__),
        "probe_windows_path": str(probe), "probe_linux_path": linux_probe}
    with path.open("xb") as stream:
        stream.write(_bytes(value))
    mapping = WslPathMapping(distribution, root, linux_root, path, _hash(path))
    mapping.verify(distribution)
    return mapping


class CancellableWslBubblewrapExecutor(WslBubblewrapExecutor):
    cancellation_role = "runtime"
    cancellation_mechanism = "wsl_namespace_receipt"

    def __init__(self, *, cancellation_scope, path_mapping=None, **configuration):
        if path_mapping is not None and not isinstance(path_mapping, WslPathMapping):
            raise ValueError("research_wsl_mapping_configuration_invalid")
        self.path_mapping = path_mapping
        super().__init__(**configuration)
        self.cancellation_scope = cancellation_scope
        self._execution_lock = Lock()
        self._binding_lock = RLock()
        self._active = None
        cancellation_scope.register_adapter(self.cancellation_role, self)

    def cancellation_configuration(self):
        return {"provider_configuration": self.configuration_fingerprint,
            "wrapper_source_sha256": _hash(__file__), "supervisor_source_sha256": _hash(os_isolation.__file__),
            "mechanism": self.cancellation_mechanism,
            "path_mapping": self.path_mapping.metadata() if self.path_mapping else None,
            "runtime_path_helpers_started": False}

    def _configuration_bytes(self):
        return _bytes({"base": json.loads(super()._configuration_bytes()),
            "path_mapping": self.path_mapping.metadata() if self.path_mapping else None})

    def readiness(self):
        result = super().readiness()
        try:
            mapped = self.path_mapping is not None and self.path_mapping.verify(self.distribution) is True
        except (OSError, ValueError, TypeError, KeyError):
            mapped = False
        return {**result, "ready": result["ready"] and mapped,
            "path_mapping_verified": mapped, "runtime_path_helpers_started": False}

    def execute(self, request, manifest, *, cpu_executor):
        if not self._execution_lock.acquire(blocking=False):
            raise WorkerExecutionError("research_wsl_resource_already_active")
        context = None
        try:
            if self.readiness()["ready"] is not True:
                raise WorkerExecutionError("research_wsl_path_mapping_unavailable")
            request_sha = hashlib.sha256(_json_bytes(request)).hexdigest()
            manifest_sha = hashlib.sha256(_json_bytes(manifest)).hexdigest()
            lease = self.cancellation_scope.reserve(self.cancellation_role,
                request_sha256=request_sha, manifest_sha256=manifest_sha)
            context = {"lease": lease, "request_sha256": request_sha, "manifest_sha256": manifest_sha,
                "executor": cpu_executor, "root": None, "receipt": None, "plan_sha256": None,
                "marker_created": False, "closed": False}
            with self._binding_lock:
                self._active = context
            lease.raise_if_cancelled()
            outcome = super().execute(request, manifest, cpu_executor=cpu_executor)
            context["normal_return"] = True
            return outcome
        finally:
            try:
                if context is not None:
                    self._finish(context)
                    if context.get("normal_return") and context["lease"].cleanup_verified is not True:
                        from .research import ProviderFailure
                        raise ProviderFailure("candidate_cancel_cleanup_unverified", consumed_tokens=0,
                            cleanup_verified=context["lease"].cleanup_verified, receipt_path=context["receipt"])
            finally:
                with self._binding_lock:
                    self._active = None
                self._execution_lock.release()

    def _wsl(self, arguments, *, timeout=15):
        raise WorkerExecutionError("research_wsl_runtime_helpers_forbidden")

    def _linux_path(self, path):
        if self._active is None:
            raise WorkerExecutionError("research_wsl_unowned_helper_forbidden")
        self._active["lease"].raise_if_cancelled()
        if self.path_mapping is None:
            raise WorkerExecutionError("research_wsl_path_mapping_unavailable")
        return self.path_mapping.translate(path)

    def _check_binding(self, context):
        root, receipt_path, executor = context["root"], context["receipt"], context["executor"]
        if root is None or receipt_path is None:
            raise ValueError("research_wsl_cancel_resource_unbound")
        root, receipt_path = _plain(root), _plain(receipt_path)
        if (root.parent != _plain(executor.runtime_root) or str(UUID(root.name)) != root.name
                or receipt_path != root / "receipt.json" or executor.last_receipt_path != receipt_path
                or not receipt_path.is_file() or receipt_path.stat().st_size > 65536):
            raise ValueError("research_wsl_cancel_resource_path_changed")
        receipt = json.loads(receipt_path.read_bytes())
        expected = {"run_id": root.name, "cwd": str(root),
            "request_sha256": context["request_sha256"], "manifest_sha256": context["manifest_sha256"],
            "configuration_fingerprint": self.configuration_fingerprint}
        if any(receipt.get(key) != value for key, value in expected.items()):
            raise ValueError("research_wsl_cancel_receipt_binding_changed")
        plan = root / "plan.json"
        if plan.exists():
            _plain(plan)
            if (context["plan_sha256"] is None or not plan.is_file() or plan.stat().st_size > 1024 * 1024
                    or _hash(plan) != context["plan_sha256"]):
                raise ValueError("research_wsl_cancel_plan_changed")
        if receipt.get("state") == "running" and receipt.get("plan_sha256") != context["plan_sha256"]:
            raise ValueError("research_wsl_cancel_plan_changed")
        return receipt

    def _request_owned_cancel(self, context):
        # The callback performs bounded local metadata I/O only. It never waits
        # for WSL, kills wsl.exe, or signals a guessed Linux PID/group.
        with self._binding_lock:
            if context["closed"]:
                return
            receipt = self._check_binding(context)
            if receipt.get("state") in {"succeeded", "failed"}:
                return
            marker = _plain(context["root"] / "cancel.request")
            if marker.exists():
                if (not context["marker_created"] or not stat.S_ISREG(marker.stat().st_mode)
                        or marker.stat().st_nlink != 1 or marker.read_bytes() != b"cancel"):
                    raise ValueError("research_wsl_cancel_marker_changed")
                return
            with marker.open("xb") as stream:
                stream.write(b"cancel")
            context["marker_created"] = True

    def _prepare_plan(self, request, manifest, run_root, worker, executor):
        context = self._active
        if context is None or executor is not context["executor"]:
            raise ValueError("research_wsl_cancel_resource_unbound")
        with self._binding_lock:
            context["root"] = _plain(run_root)
            context["receipt"] = context["root"] / "receipt.json"
            self._check_binding(context)
            context["lease"].bind_receipt(context["root"].name, context["root"], context["receipt"],
                runtime_root=executor.runtime_root)
            context["lease"].set_canceller(lambda: self._request_owned_cancel(context))
        context["lease"].raise_if_cancelled()
        plan = super()._prepare_plan(request, manifest, run_root, worker, executor)
        if plan.get("run_id") != context["root"].name:
            raise ValueError("research_wsl_cancel_plan_identity_changed")
        with self._binding_lock:
            context["plan_sha256"] = hashlib.sha256(_bytes(plan)).hexdigest()
        context["lease"].raise_if_cancelled()
        return plan

    def _finish(self, context):
        verified = None
        receipt_sha = None
        reference = "wsl:resource_not_started_or_cleanup_unverified"
        with self._binding_lock:
            context["closed"] = True
            try:
                receipt = self._check_binding(context)
                # A late marker can race the base provider's payload deletion.
                # Once execution returned, remove only this wrapper's own exact
                # marker before asking the original verifier to assess cleanup.
                marker = _plain(context["root"] / "cancel.request")
                if marker.exists() and context["marker_created"] and receipt.get("cleanup_verified") is True:
                    if not stat.S_ISREG(marker.stat().st_mode) or marker.stat().st_nlink != 1 or marker.read_bytes() != b"cancel":
                        raise ValueError("research_wsl_cancel_marker_changed")
                    marker.unlink()
                verified = self.verify_cleanup_receipt(context["receipt"],
                    request_sha256=context["request_sha256"], manifest_sha256=context["manifest_sha256"],
                    cpu_executor=context["executor"])
                if verified is True and {path.name for path in context["root"].iterdir()} != {"receipt.json"}:
                    verified = None
                reference = str(context["receipt"])
                receipt_sha = _hash(context["receipt"])
            except (OSError, ValueError, TypeError, KeyError):
                verified = None
        context["lease"].finish(cleanup_verified=verified, evidence_ref=reference, receipt_sha256=receipt_sha)
