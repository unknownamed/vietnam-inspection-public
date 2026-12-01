# Deterministic tiny validation fork of lab_owned_worker_reap_guard.py.
# Production repair functions are AST-identical; only one fixed fixture marker
# hook exposes the known-main exit seam. This marker/delay is NOT in production.
# Production repair fork of frozen baae81accdf0b78eb759f2d4a3e509cf2e6fd71c872f3830702e2ddb6392e756.
# Only the already-registered main Popen may be reaped, after exact key/parent/Z
# validation. Original twice-fresh proc+cgroup absence is still mandatory.
# No diagnostic synchronization marker or additional scheduling delay exists.
"""Reviewed retired-child fork of frozen diagnostic guardian ae83e1c8.

Parent ae83e1c8577204f9d986ca3b234e0a66ea8ae9e2a9a68d8b17aeedacd12c6a4f.
New behavior reconciles only positively absent cgroup children, retaining every
known identity key. Live/reused/inaccessible/foreign identities still fail closed.

Source SHA3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659.
Bounded diagnostics and positively verified retired-child reconciliation are
added. Resource limits, ownership requirements, lease and signals stay strict.
These guardian receipts alone cannot qualify training.

Auditable admission and owned-job cleanup for an explicitly shared lab host.

Import is inert. This module has no SSH client, hostnames, accounts or secrets.
Only reviewed, pinned Python entry points can be launched. GPU sampling is a
conservative interruption guard, not a hard GPU allocator or an OOM guarantee.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import ctypes
from email.parser import BytesParser
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import runpy
import select
import signal
import stat
import subprocess
import sys
import time
from typing import Callable, Literal
from uuid import UUID


GIB = 1024 ** 3
MIB = 1024 ** 2
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_GPU = re.compile(r"GPU-[A-Za-z0-9-]{8,90}\Z")
_FORBIDDEN = frozenset({"sudo", "su", "doas", "pkill", "killall", "kill", "reboot", "shutdown",
                        "systemctl", "nvidia-smi", "bash", "sh", "dash", "zsh", "fish", "cmd",
                        "powershell", "pwsh"})
_RISK = ("sampled_guard_cannot_prevent_abrupt_foreign_gpu_allocation",
         "pytorch_allocator_fraction_does_not_bound_native_cuda_or_context_memory")
FIT_PROBE_SCOPE = "dfine_x_amp_micro1_one_optimizer_step_peak_only"
RUNTIME_PROBE_SCOPE = "private_cuda_runtime_prepost_hash_and_512_matmul"
_LINUX_RUNTIME_ROOT = "/tmp/mnc-harness-1015/environments/cuda-cp310-v1"
_RUNTIME_MANIFEST_LIMIT = 16 * 1024 ** 2
_RUNTIME_AUDIT_LIMIT = 4 * 1024 ** 2
_RUNTIME_HASH_BYTES_PER_SECOND = 256 * 1024 ** 2


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def hash_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _plain(path):
    path = Path(path).absolute()
    for current in (path, *path.parents):
        if current.is_symlink():
            raise ValueError("lab_path_link_forbidden")
    return path


def _save(path, value):
    path = Path(path)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(canonical(value), encoding="utf-8")
    temporary.replace(path)


@dataclass(frozen=True, kw_only=True)
class GuardPolicy:
    shared_authorized_ref: str
    mode: Literal["cpu", "shared_smoke", "shared_inference", "shared_fit_probe", "shared_runtime_probe"] = "cpu"
    cpu_cores: int = 4
    memory_max_bytes: int = 8 * GIB
    host_memory_reserve_bytes: int = 32 * GIB
    gpu_budget_mib: int = 1024
    gpu_context_reserve_mib: int = 512
    gpu_free_reserve_mib: int = 16 * 1024
    gpu_fraction: float = .025
    foreign_memory_growth_mib: int = 64
    foreign_utilization_growth_percent: int = 5
    max_initial_gpu_utilization_percent: int = 10
    max_memory_psi_full_avg10: float = .5
    max_load_per_cpu: float = .5
    poll_seconds: float = .1
    lease_ttl_seconds: float = 5
    max_runtime_seconds: float = 30
    max_snapshot_age_seconds: float = 2

    def __post_init__(self):
        if not self.shared_authorized_ref or self.mode not in {"cpu", "shared_smoke", "shared_inference", "shared_fit_probe", "shared_runtime_probe"}:
            raise ValueError("lab_policy_authorization_invalid")
        numeric = (self.cpu_cores, self.memory_max_bytes, self.host_memory_reserve_bytes,
                   self.gpu_budget_mib, self.gpu_context_reserve_mib, self.gpu_free_reserve_mib,
                   self.foreign_memory_growth_mib, self.foreign_utilization_growth_percent,
                   self.max_initial_gpu_utilization_percent, self.max_memory_psi_full_avg10,
                   self.max_load_per_cpu, self.poll_seconds, self.lease_ttl_seconds,
                   self.max_runtime_seconds, self.max_snapshot_age_seconds, self.gpu_fraction)
        if any(type(value) not in (int, float) or not math.isfinite(value) or value <= 0 for value in numeric):
            raise ValueError("lab_policy_limits_invalid")
        fit_probe = self.mode == "shared_fit_probe"
        runtime_probe = self.mode == "shared_runtime_probe"
        if (self.cpu_cores > 4 or self.memory_max_bytes > 8 * GIB
                or self.host_memory_reserve_bytes < 16 * GIB or self.gpu_fraction > (.25 if fit_probe else .1)
                or self.poll_seconds > .25 or self.lease_ttl_seconds > 15
                or self.gpu_free_reserve_mib < 8 * 1024
                or self.max_runtime_seconds > {"cpu": 3600, "shared_smoke": 30, "shared_inference": 120,
                                              "shared_fit_probe": 300, "shared_runtime_probe": 300}[self.mode]
                or runtime_probe and (self.gpu_budget_mib > 1024 or self.gpu_fraction > .025
                                      or self.gpu_context_reserve_mib < 512
                                      or self.gpu_free_reserve_mib < 16 * 1024)
                or fit_probe and (self.gpu_budget_mib > 12 * 1024
                                  or self.gpu_context_reserve_mib < 512
                                  or self.gpu_free_reserve_mib < 16 * 1024)):
            raise ValueError("lab_policy_exceeds_reviewed_scope")

    @property
    def fingerprint(self):
        return fingerprint(asdict(self))


@dataclass(frozen=True, kw_only=True)
class ProcessIdentity:
    pid: int
    uid: int
    start_ticks: int
    pgid: int
    cwd: str
    cgroup: str

    @property
    def key(self):
        return self.pid, self.uid, self.start_ticks


@dataclass(frozen=True, kw_only=True)
class GpuProcess:
    gpu_uuid: str
    pid: int
    uid: int
    start_ticks: int
    used_mib: int
    utilization_percent: int | None = None

    def __post_init__(self):
        if (not _GPU.fullmatch(self.gpu_uuid) or type(self.pid) is not int or self.pid <= 0
                or type(self.uid) is not int or self.uid < 0
                or type(self.start_ticks) is not int or self.start_ticks <= 0
                or type(self.used_mib) is not int or self.used_mib < 0
                or self.utilization_percent is not None and (type(self.utilization_percent) is not int
                                                            or not 0 <= self.utilization_percent <= 100)):
            raise ValueError("lab_gpu_process_invalid")

    @property
    def key(self):
        return self.gpu_uuid, self.pid, self.uid, self.start_ticks


@dataclass(frozen=True, kw_only=True)
class GpuState:
    uuid: str
    total_mib: int
    free_mib: int
    utilization_percent: int

    def __post_init__(self):
        if (not _GPU.fullmatch(self.uuid) or type(self.total_mib) is not int or self.total_mib <= 0
                or type(self.free_mib) is not int or not 0 <= self.free_mib <= self.total_mib
                or type(self.utilization_percent) is not int or not 0 <= self.utilization_percent <= 100):
            raise ValueError("lab_gpu_state_invalid")


@dataclass(frozen=True, kw_only=True)
class ResourceSnapshot:
    observed_monotonic: float
    boot_id: str
    logical_cpus: int
    load1: float
    memory_available_bytes: int
    swap_free_bytes: int
    memory_psi_full_avg10: float | None
    gpus: tuple[GpuState, ...] = ()
    gpu_processes: tuple[GpuProcess, ...] = ()
    gpu_telemetry_complete: bool = False

    def __post_init__(self):
        if (type(self.observed_monotonic) not in (int, float) or not math.isfinite(self.observed_monotonic)
                or not self.boot_id or type(self.logical_cpus) is not int or self.logical_cpus <= 0
                or type(self.load1) not in (int, float) or not math.isfinite(self.load1) or self.load1 < 0
                or type(self.memory_available_bytes) is not int or self.memory_available_bytes < 0
                or type(self.swap_free_bytes) is not int or self.swap_free_bytes < 0
                or self.memory_psi_full_avg10 is not None and (not math.isfinite(self.memory_psi_full_avg10)
                                                            or self.memory_psi_full_avg10 < 0)
                or len({gpu.uuid for gpu in self.gpus}) != len(self.gpus)
                or len({process.key for process in self.gpu_processes}) != len(self.gpu_processes)):
            raise ValueError("lab_resource_snapshot_invalid")

    @property
    def fingerprint(self):
        return fingerprint(asdict(self))


@dataclass(frozen=True, kw_only=True)
class CgroupEvidence:
    path: str
    own_unit: str
    main_pid: int
    cpu_quota_us: int | None
    cpu_period_us: int | None
    memory_max_bytes: int
    memory_swap_max_bytes: int
    oom_score_adjust: int
    kill_mode: str
    runtime_max_seconds: float
    stop_timeout_seconds: float
    memory_oom_group: int
    members: tuple[int, ...]
    observed_monotonic: float
    readback_sha256: str
    cpu_affinities: tuple[tuple[int, tuple[int, ...]], ...] = ()
    nice_values: tuple[tuple[int, int], ...] = ()
    cpu_enforcement: Literal["cgroup_cpu_quota", "kernel_affinity_reviewed_code"] = "cgroup_cpu_quota"
    member_identities: tuple[ProcessIdentity, ...] = ()
    retired_members: tuple[dict, ...] = ()


@dataclass(frozen=True, kw_only=True)
class Admission:
    admitted: bool
    reasons: tuple[str, ...]
    baseline_sha256: str
    current_sha256: str
    policy_sha256: str
    cgroup_readback_sha256: str | None
    gpu_uuid: str | None
    limitations: tuple[str, ...] = ()


def _control_reasons(control, policy, *, now, expected_unit, expected_main_pid):
    if not isinstance(control, CgroupEvidence):
        return ["cgroup_enforcement_unverified"]
    reasons = []
    if (not _SHA.fullmatch(control.readback_sha256) or control.observed_monotonic > now + .1
            or now - control.observed_monotonic > policy.max_snapshot_age_seconds):
        reasons.append("cgroup_evidence_stale_or_invalid")
    if (control.own_unit != expected_unit or control.main_pid != expected_main_pid
            or not control.path.endswith("/" + expected_unit) or expected_main_pid not in control.members):
        reasons.append("cgroup_ownership_unverified")
    quota_ok = (type(control.cpu_period_us) is int and control.cpu_period_us > 0
                and type(control.cpu_quota_us) is int and control.cpu_quota_us > 0
                and control.cpu_quota_us / control.cpu_period_us <= policy.cpu_cores)
    affinity = dict(control.cpu_affinities)
    nice = dict(control.nice_values)
    affinity_ok = (control.cpu_enforcement == "kernel_affinity_reviewed_code"
                   and set(affinity) == set(nice) == set(control.members)
                   and all(cores and len(cores) <= policy.cpu_cores for cores in affinity.values())
                   and len(set(core for cores in affinity.values() for core in cores)) <= policy.cpu_cores
                   and all(value == 19 for value in nice.values()))
    if (not (quota_ok or affinity_ok) or not 0 < control.memory_max_bytes <= policy.memory_max_bytes
            or control.memory_swap_max_bytes != 0 or control.oom_score_adjust != 1000
            or control.memory_oom_group != 1):
        reasons.append("cgroup_limits_not_enforced")
    if (control.kill_mode != "control-group" or control.runtime_max_seconds <= 0
            or control.runtime_max_seconds > policy.max_runtime_seconds + policy.lease_ttl_seconds + 10
            or not 0 < control.stop_timeout_seconds <= 5):
        reasons.append("guardian_lifetime_not_enforced")
    return reasons


def pressure_reasons(baseline, current, policy, *, gpu_uuid, owned_identities=(), now=None):
    """Pure pressure comparison. Resident other jobs alone are not a rejection."""
    now = time.monotonic() if now is None else now
    reasons = []
    if (not math.isfinite(current.observed_monotonic) or current.observed_monotonic > now + .1
            or now - current.observed_monotonic > policy.max_snapshot_age_seconds):
        reasons.append("resource_snapshot_stale")
    if current.boot_id != baseline.boot_id:
        reasons.append("host_boot_changed")
    if current.memory_available_bytes < policy.host_memory_reserve_bytes + policy.memory_max_bytes:
        reasons.append("host_memory_headroom_low")
    if current.memory_psi_full_avg10 is None or current.memory_psi_full_avg10 > policy.max_memory_psi_full_avg10:
        reasons.append("host_memory_pressure")
    if current.logical_cpus <= 0 or current.load1 / current.logical_cpus > policy.max_load_per_cpu:
        reasons.append("host_cpu_pressure")
    if gpu_uuid is None:
        return tuple(reasons)
    if not current.gpu_telemetry_complete or not baseline.gpu_telemetry_complete:
        return tuple(reasons + ["gpu_telemetry_unverified"])
    devices = {gpu.uuid: gpu for gpu in current.gpus}
    gpu = devices.get(gpu_uuid)
    if gpu is None:
        return tuple(reasons + ["gpu_uuid_changed"])
    if gpu.free_mib < policy.gpu_free_reserve_mib:
        reasons.append("gpu_free_reserve_low")
    owned_keys = {identity.key for identity in owned_identities}
    old = {process.key: process for process in baseline.gpu_processes}
    own_used = 0
    for process in current.gpu_processes:
        if (process.pid, process.uid, process.start_ticks) in owned_keys:
            if process.gpu_uuid != gpu_uuid:
                reasons.append("owned_process_used_unassigned_gpu")
            own_used += process.used_mib
            continue
        previous = old.get(process.key)
        if previous is None:
            reasons.append("new_other_gpu_process")
        elif process.used_mib - previous.used_mib >= policy.foreign_memory_growth_mib:
            reasons.append("other_gpu_memory_growth")
        elif process.gpu_uuid == gpu_uuid:
            if process.utilization_percent is None and gpu.utilization_percent > policy.max_initial_gpu_utilization_percent:
                reasons.append("other_gpu_utilization_unverified_under_load")
            elif (process.utilization_percent is not None
                  and process.utilization_percent > (previous.utilization_percent or 0) + policy.foreign_utilization_growth_percent):
                reasons.append("other_gpu_compute_pressure")
    if own_used > policy.gpu_budget_mib + policy.gpu_context_reserve_mib:
        reasons.append("owned_gpu_budget_exceeded")
    return tuple(dict.fromkeys(reasons))


def admit_shared_job(baseline, current, policy, *, control, own_unit, guardian_pid,
                     gpu_uuid=None, reviewed_allocator_ref=None, now=None):
    """Auditable short-job admission; it never reserves or starts a GPU."""
    now = time.monotonic() if now is None else now
    reasons = _control_reasons(control, policy, now=now, expected_unit=own_unit,
                               expected_main_pid=guardian_pid)
    if now - baseline.observed_monotonic > policy.max_snapshot_age_seconds:
        reasons.append("baseline_snapshot_stale")
    if isinstance(control, CgroupEvidence) and control.members != (guardian_pid,):
        reasons.append("own_cgroup_not_fresh")
    reasons.extend(pressure_reasons(baseline, current, policy, gpu_uuid=gpu_uuid, now=now))
    if gpu_uuid is not None:
        gpu = next((item for item in current.gpus if item.uuid == gpu_uuid), None)
        if policy.mode == "cpu" or not _GPU.fullmatch(gpu_uuid):
            reasons.append("gpu_mode_or_uuid_invalid")
        if not reviewed_allocator_ref:
            reasons.append("reviewed_allocator_contract_missing")
        if gpu:
            if (policy.gpu_budget_mib > gpu.total_mib * policy.gpu_fraction
                    or gpu.free_mib < policy.gpu_budget_mib + policy.gpu_context_reserve_mib + policy.gpu_free_reserve_mib):
                reasons.append("gpu_admission_headroom_insufficient")
            if gpu.utilization_percent > policy.max_initial_gpu_utilization_percent:
                reasons.append("gpu_initial_compute_pressure")
    elif policy.mode != "cpu":
        reasons.append("gpu_selection_missing")
    return Admission(admitted=not reasons, reasons=tuple(dict.fromkeys(reasons)),
                     baseline_sha256=baseline.fingerprint, current_sha256=current.fingerprint,
                     policy_sha256=policy.fingerprint,
                     cgroup_readback_sha256=control.readback_sha256 if isinstance(control, CgroupEvidence) else None,
                     gpu_uuid=gpu_uuid, limitations=_RISK if gpu_uuid else ())


@dataclass(frozen=True, kw_only=True)
class LinuxRuntimeRegistration:
    """Parent-reviewed pins, never inferred from candidate arguments or paths.

    Verification only reads this private installed tree. It is not an OS
    filesystem sandbox and does not make its owner's writable files immutable.
    """

    root: str
    owner_uid: int
    manifest_sha256: str
    tree_sha256: str
    requirements_audit_sha256: str
    lock_sha256: str
    installer_source_sha256: str
    input_sha256: str
    python_sha256: str
    file_count: int
    site_bytes: int
    review_ref: str
    torch_version: str = "2.9.1+cu128"
    torch_cuda_version: str = "12.8"

    def __post_init__(self):
        pins = (self.manifest_sha256, self.tree_sha256, self.requirements_audit_sha256,
                self.lock_sha256, self.installer_source_sha256, self.input_sha256, self.python_sha256)
        if (self.root != _LINUX_RUNTIME_ROOT or type(self.owner_uid) is not int or self.owner_uid <= 0
                or not self.review_ref or any(not isinstance(pin, str) or not _SHA.fullmatch(pin) for pin in pins)
                or type(self.file_count) is not int or not 0 < self.file_count <= 30000
                or type(self.site_bytes) is not int or not 0 < self.site_bytes <= 10 * GIB
                or self.torch_version != "2.9.1+cu128" or self.torch_cuda_version != "12.8"):
            raise ValueError("lab_runtime_registration_invalid")


def _runtime_stat(path, uid, *, directory=False, private=True):
    info = Path(path).lstat()
    return _runtime_validate_stat(info, uid, directory=directory, private=private)


def _runtime_validate_stat(info, uid, *, directory=False, private=True):
    if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400
            or not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode))):
        raise ValueError("lab_runtime_link_or_special_forbidden")
    if private and (info.st_uid != uid or stat.S_IMODE(info.st_mode) not in ((0o700,) if directory else (0o600, 0o700))):
        raise ValueError("lab_runtime_owner_or_mode_invalid")
    if not directory and info.st_nlink != 1:
        raise ValueError("lab_runtime_hardlink_forbidden")
    return info


def _runtime_file_key(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _runtime_json(value):
    def unique(pairs):
        result = {}
        for key, entry in pairs:
            if key in result:
                raise ValueError("lab_runtime_duplicate_json_key")
            result[key] = entry
        return result
    return json.loads(value, object_pairs_hook=unique)


def _runtime_hash(path, uid, before):
    if any(not hasattr(os, name) for name in ("posix_fadvise", "POSIX_FADV_SEQUENTIAL", "POSIX_FADV_DONTNEED")):
        raise ValueError("lab_runtime_cache_advice_unavailable")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    digest = hashlib.sha256()
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if _runtime_file_key(opened) != _runtime_file_key(before):
            raise ValueError("lab_runtime_file_changed")
        os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_SEQUENTIAL)
        offset = 0
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            os.posix_fadvise(stream.fileno(), offset, len(chunk), os.POSIX_FADV_DONTNEED)
            offset += len(chunk)
            time.sleep(len(chunk) / _RUNTIME_HASH_BYTES_PER_SECOND)
        os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        after = os.fstat(stream.fileno())
    if (_runtime_file_key(after) != _runtime_file_key(opened)
            or _runtime_file_key(_runtime_stat(path, uid)) != _runtime_file_key(before)):
        raise ValueError("lab_runtime_file_changed")
    return digest.hexdigest()


def _runtime_bytes(path, uid, *, limit, expected_sha256):
    before = _runtime_stat(path, uid)
    if before.st_size > limit:
        raise ValueError("lab_runtime_control_file_too_large")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError("lab_runtime_file_changed")
        value = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    if (len(value) > limit or _runtime_file_key(after) != _runtime_file_key(opened)
            or _runtime_file_key(_runtime_stat(path, uid)) != _runtime_file_key(before)
            or hashlib.sha256(value).hexdigest() != expected_sha256):
        raise ValueError("lab_runtime_pin_changed")
    return value


def verify_linux_runtime(registration, *, own_uid, python_sha256):
    """Read and hash the exact registered tree; no imports or writes in it."""
    if (not isinstance(registration, LinuxRuntimeRegistration) or registration.owner_uid != own_uid
            or registration.python_sha256 != python_sha256):
        raise ValueError("lab_runtime_parent_registration_mismatch")
    root, uid = Path(registration.root), registration.owner_uid
    base = root.parent.parent
    for path in (root, *root.parents):
        info = _runtime_stat(path, uid, directory=True, private=path == base or path.is_relative_to(base))
        if path != base and not path.is_relative_to(base) and stat.S_IMODE(info.st_mode) & 0o022:
            if not (info.st_uid == 0 and info.st_mode & stat.S_ISVTX):
                raise ValueError("lab_runtime_ancestor_writable")
    manifest_path = root / "tree-manifest.json"
    manifest = _runtime_json(_runtime_bytes(manifest_path, uid, limit=_RUNTIME_MANIFEST_LIMIT,
                                        expected_sha256=registration.manifest_sha256))
    owner = {"schema_version": 1, "uid": uid, "target": str(root), "lock_sha256": registration.lock_sha256,
             "source_sha256": registration.installer_source_sha256, "python_sha256": registration.python_sha256,
             "input_sha256": registration.input_sha256}
    if (type(manifest.get("schema_version")) is not int or manifest.get("schema_version") != 1
            or manifest.get("kind") != "private_linux_cp310_cuda_wheel_tree_metadata_only"
            or manifest.get("owner") != owner or manifest.get("tree_sha256") != registration.tree_sha256
            or manifest.get("requirements_audit_sha256") != registration.requirements_audit_sha256
            or manifest.get("pth_processing") != "not_processed; future_entry_must_use_isolated_no_site_and_explicit_sys_path"
            or any(manifest.get(flag) is not False for flag in ("wheel_entry_scripts_executed", "package_code_imported", "model_loaded", "gpu_used"))
            or manifest.get("gpu_ready") is not None):
        raise ValueError("lab_runtime_manifest_contract_invalid")
    owner_value = _runtime_json(_runtime_bytes(root / "owner.json", uid, limit=65536,
        expected_sha256=hashlib.sha256(canonical(owner).encode()).hexdigest()))
    if owner_value != owner:
        raise ValueError("lab_runtime_owner_record_changed")
    files = manifest.get("files")
    if (type(files) is not dict or len(files) != registration.file_count
            or fingerprint(files) != registration.tree_sha256):
        raise ValueError("lab_runtime_tree_manifest_changed")
    expected_directories = {""}
    total = 0
    for relative, entry in files.items():
        path = PurePosixPath(relative)
        if (not relative or "\\" in relative or any(ord(character) < 32 for character in relative) or path.is_absolute()
                or path.as_posix() != relative or any(part in (".", "..") for part in path.parts)
                or type(entry) is not dict or set(entry) != {"bytes", "sha256", "mode"}
                or type(entry["bytes"]) is not int or not 0 <= entry["bytes"] <= 4 * GIB
                or type(entry["mode"]) is not int or entry["mode"] not in (0o600, 0o700)
                or not isinstance(entry["sha256"], str) or not _SHA.fullmatch(entry["sha256"])):
            raise ValueError("lab_runtime_file_manifest_invalid")
        total += entry["bytes"]
        expected_directories.update(parent.as_posix() if parent.as_posix() != "." else "" for parent in path.parents)
    if total != registration.site_bytes:
        raise ValueError("lab_runtime_tree_size_changed")
    site = root / "site"
    directory_pins = {site: _runtime_file_key(_runtime_stat(site, uid, directory=True))}
    observed, directories, aliases = {}, {""}, set()
    pending = [site]
    while pending:
        directory = pending.pop()
        with os.scandir(directory) as entries:
            for item in entries:
                path = Path(item.path)
                relative = path.relative_to(site).as_posix()
                is_directory = item.is_dir(follow_symlinks=False)
                info = _runtime_stat(path, uid, directory=is_directory)
                identity = (info.st_dev, info.st_ino)
                if identity in aliases:
                    raise ValueError("lab_runtime_alias_forbidden")
                aliases.add(identity)
                if is_directory:
                    if relative not in expected_directories or len(directories) >= registration.file_count * 20:
                        raise ValueError("lab_runtime_extra_directory")
                    directories.add(relative)
                    directory_pins[path] = _runtime_file_key(info)
                    pending.append(path)
                    continue
                expected = files.get(relative)
                if expected is None or info.st_size != expected["bytes"] or stat.S_IMODE(info.st_mode) != expected["mode"]:
                    raise ValueError("lab_runtime_inventory_changed")
                # Stream large native libraries; no full-library memory copy.
                if _runtime_hash(path, uid, info) != expected["sha256"]:
                    raise ValueError("lab_runtime_file_changed")
                observed[relative] = expected
    if set(observed) != set(files) or directories != expected_directories:
        raise ValueError("lab_runtime_inventory_changed")
    if any(_runtime_file_key(_runtime_stat(path, uid, directory=True)) != expected
           for path, expected in directory_pins.items()):
        raise ValueError("lab_runtime_directory_changed")
    if manifest.get("inert_pth_files") != [path for path in files if path.endswith(".pth")]:
        raise ValueError("lab_runtime_pth_inventory_changed")
    audit = _runtime_json(_runtime_bytes(root / "requirements-audit.json", uid, limit=_RUNTIME_AUDIT_LIMIT,
                                     expected_sha256=registration.requirements_audit_sha256))
    packages = audit.get("packages")
    if (type(packages) is not list or not packages or len(packages) > 100
            or type(audit.get("required_packages")) is not int
            or audit.get("target_environment", {}).get("python_version") != "3.10"
            or audit.get("target_environment", {}).get("sys_platform") != "linux"):
        raise ValueError("lab_runtime_package_audit_invalid")
    versions = {}
    for package in packages:
        if (type(package) is not dict or not isinstance(package.get("name"), str)
                or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", package["name"])
                or package.get("required_for_target") is not True
                or not isinstance(package.get("version"), str) or not package["version"] or package["name"] in versions):
            raise ValueError("lab_runtime_package_audit_invalid")
        versions[package["name"]] = package["version"]
    if (manifest.get("packages") != list(versions) or audit.get("required_packages") != len(versions)
            or versions.get("torch") != registration.torch_version):
        raise ValueError("lab_runtime_package_audit_invalid")
    metadata = {}
    for relative in files:
        if re.fullmatch(r"[^/]+\.dist-info/METADATA", relative):
            entry = files[relative]
            value = BytesParser().parsebytes(_runtime_bytes(site / relative, uid, limit=_RUNTIME_AUDIT_LIMIT,
                                                           expected_sha256=entry["sha256"]))
            name = re.sub(r"[-_.]+", "-", value.get("Name", "")).lower()
            if (len(value.get_all("Name", [])) != 1 or len(value.get_all("Version", [])) != 1
                    or name in metadata or versions.get(name) != value.get("Version")):
                raise ValueError("lab_runtime_distribution_metadata_changed")
            metadata[name] = {"version": value["Version"], "metadata_path": str(site / relative)}
    if set(metadata) != set(versions):
        raise ValueError("lab_runtime_distribution_metadata_changed")
    return {"registration": asdict(registration), "file_count": len(files), "site_bytes": total,
            "package_metadata": metadata, "inert_pth_files": manifest["inert_pth_files"],
            "package_code_imported": False, "model_ready": None, "gpu_ready": None,
            "os_readonly_enforced": False, "tree_verification": "full_exact_inventory_and_sha256",
            "hash_io_policy": {"bytes_per_second": _RUNTIME_HASH_BYTES_PER_SECOND,
                "cache_advice": "SEQUENTIAL_and_per_chunk_DONTNEED", "advisory_only": True}}


def _activate_linux_runtime(registration, *, own_uid, python_sha256):
    if (sys.platform != "linux" or sys.version_info[:2] != (3, 10) or not sys.flags.isolated
            or not sys.flags.no_site or not sys.dont_write_bytecode or "site" in sys.modules):
        raise ValueError("lab_runtime_isolated_no_site_startup_required")
    site = str(Path(registration.root) / "site")
    if any(name in sys.modules for name in ("torch", "torchvision", "numpy", "PIL", "transformers", "safetensors")):
        raise ValueError("lab_runtime_package_import_preceded_verification")
    receipt = verify_linux_runtime(registration, own_uid=own_uid, python_sha256=python_sha256)
    sys.path.insert(0, site)  # Explicit path only: never site.addsitedir or .pth processing.
    receipt.update(isolated=True, no_site=True, dont_write_bytecode=True, pth_executed=False)
    return receipt


def _runtime_idle_ioprio():
    """Limit only this owned Linux x86_64 worker's library scan priority."""
    if sys.platform != "linux" or os.uname().machine != "x86_64":
        raise ValueError("lab_runtime_idle_io_priority_unverified")
    libc = ctypes.CDLL(None, use_errno=True)
    desired = 3 << 13  # IOPRIO_CLASS_IDLE; WHO_PROCESS with who=0 is self only.
    if libc.syscall(ctypes.c_long(251), ctypes.c_int(1), ctypes.c_int(0), ctypes.c_int(desired)) != 0:
        raise ValueError("lab_runtime_idle_io_priority_unverified")
    actual = libc.syscall(ctypes.c_long(252), ctypes.c_int(1), ctypes.c_int(0))
    if actual != desired:
        raise ValueError("lab_runtime_idle_io_priority_unverified")
    return {"state": "idle_verified", "value": actual, "pid": os.getpid(), "changed_other_processes": False}


def _registered_torch_evidence(torch, registration, receipt):
    site = Path(registration.root) / "site"
    origins = {}
    for name in ("torch", "numpy", "PIL", "torchvision", "transformers", "safetensors"):
        module = sys.modules.get(name)
        if module is None:
            continue
        origin = Path(getattr(module, "__file__", "")).absolute()
        if not origin.is_relative_to(site) or origin.is_symlink() or not origin.is_file():
            raise ValueError("lab_runtime_import_origin_invalid")
        origins[name] = str(origin)
    if (str(getattr(torch, "__version__", "")) != registration.torch_version
            or str(getattr(torch.version, "cuda", "")) != registration.torch_cuda_version
            or origins.get("torch") != str(site / "torch" / "__init__.py")):
        raise ValueError("lab_runtime_torch_backend_changed")
    receipt.update(package_code_imported=True, loaded_package_origins=origins,
        torch_version=str(torch.__version__), torch_cuda_version=str(torch.version.cuda),
        torch_backend="cuda", cuda_allocator_bootstrap_verified=receipt.get("cuda_allocator_bootstrap_verified") is True,
        model_ready=None, gpu_ready=None)
    return receipt


@dataclass(frozen=True, kw_only=True)
class ReviewedCommand:
    python_executable: str
    python_sha256: str
    entrypoint: str
    entrypoint_sha256: str
    review_ref: str
    arguments: tuple[str, ...] = ()
    readonly_file_pins: tuple[tuple[str, str], ...] = ()
    reviewed_allocator_ref: str | None = None
    fit_probe_scope: Literal["dfine_x_amp_micro1_one_optimizer_step_peak_only"] | None = None
    runtime_registration: LinuxRuntimeRegistration | None = None
    runtime_probe_scope: Literal["private_cuda_runtime_prepost_hash_and_512_matmul"] | None = None

    def __post_init__(self):
        if (not self.review_ref or self.fit_probe_scope not in (None, FIT_PROBE_SCOPE)
                or self.runtime_probe_scope not in (None, RUNTIME_PROBE_SCOPE)
                or self.runtime_registration is not None and not isinstance(self.runtime_registration, LinuxRuntimeRegistration)
                or Path(self.python_executable).name.casefold() in _FORBIDDEN
                or not Path(self.entrypoint).name.endswith(".py")
                or any(not _SHA.fullmatch(pin) for pin in (self.python_sha256, self.entrypoint_sha256))
                or any(not isinstance(arg, str) or "\x00" in arg or arg.casefold() in _FORBIDDEN
                       or arg.casefold() in {"--gpu-reset", "--reset-gpu", "--reboot"} for arg in self.arguments)):
            raise ValueError("lab_reviewed_command_invalid")

    def verify(self):
        for path, expected in ((self.python_executable, self.python_sha256),
                               (self.entrypoint, self.entrypoint_sha256), *self.readonly_file_pins):
            if not Path(path).is_absolute() or hash_file(_plain(Path(path).resolve())) != expected:
                raise ValueError("lab_reviewed_command_pin_changed")


@dataclass(frozen=True, kw_only=True)
class JobSpec:
    job_id: str
    approved_root: str
    cwd: str
    own_uid: int
    guardian_sha256: str
    guardian_path: str
    command: ReviewedCommand
    policy: GuardPolicy
    gpu_uuid: str | None = None

    def __post_init__(self):
        if (str(UUID(self.job_id)) != self.job_id or self.own_uid <= 0
                or PurePosixPath(self.cwd).name != self.job_id
                or PurePosixPath(self.cwd).parent != PurePosixPath(self.approved_root)
                or not PurePosixPath(self.cwd).is_absolute()
                or not PurePosixPath(self.guardian_path).is_absolute()
                or not _SHA.fullmatch(self.guardian_sha256)):
            raise ValueError("lab_owned_job_invalid")
        if self.policy.mode == "shared_fit_probe":
            if (self.gpu_uuid is None or not _GPU.fullmatch(self.gpu_uuid)
                    or self.command.fit_probe_scope != FIT_PROBE_SCOPE
                    or not self.command.reviewed_allocator_ref):
                raise ValueError("lab_fit_probe_scope_unverified")
        elif self.command.fit_probe_scope is not None:
            raise ValueError("lab_fit_probe_requires_explicit_mode")
        if self.policy.mode == "shared_runtime_probe":
            if (self.gpu_uuid is None or not _GPU.fullmatch(self.gpu_uuid)
                    or self.command.runtime_probe_scope != RUNTIME_PROBE_SCOPE
                    or self.command.runtime_registration is None or not self.command.reviewed_allocator_ref):
                raise ValueError("lab_runtime_probe_scope_unverified")
        elif self.command.runtime_probe_scope is not None:
            raise ValueError("lab_runtime_probe_requires_explicit_mode")
        registration = self.command.runtime_registration
        if registration is not None:
            runtime = PurePosixPath(registration.root)
            if (registration.owner_uid != self.own_uid or registration.python_sha256 != self.command.python_sha256
                    or PurePosixPath(self.cwd).is_relative_to(runtime)
                    or runtime.is_relative_to(PurePosixPath(self.cwd))
                    or PurePosixPath(self.command.entrypoint).is_relative_to(runtime)):
                raise ValueError("lab_runtime_parent_registration_mismatch")

    @property
    def unit(self):
        return "mnc-harness-" + self.job_id + ".service"


def systemd_launch_arguments(spec, spec_path):
    """Return a reviewable server-owned argv; never execute it implicitly."""
    policy = spec.policy
    properties = {"CPUQuota": f"{policy.cpu_cores * 100}%", "MemoryMax": str(policy.memory_max_bytes),
                  "MemoryHigh": str(policy.memory_max_bytes * 3 // 4), "MemorySwapMax": "0",
                  "OOMScoreAdjust": "1000", "CPUWeight": "1",
                  "IOWeight": "1", "KillMode": "control-group", "OOMPolicy": "kill",
                  "RuntimeMaxSec": str(policy.max_runtime_seconds + policy.lease_ttl_seconds + 5),
                  "TimeoutStopSec": "5", "Restart": "no", "NoNewPrivileges": "yes", "UMask": "0077"}
    args = ["/usr/bin/systemd-run", "--user", "--quiet", "--collect", "--pipe", "--unit=" + spec.unit,
            "--working-directory=" + spec.cwd]
    for key, value in properties.items():
        args += ["--property=" + key + "=" + value]
    return args + [spec.command.python_executable, "-I", "-S", "-B", spec.guardian_path,
                   "--guardian", str(spec_path)]


def _owned_worker_arguments(spec, spec_path):
    # The CPU path is stdlib-only from interpreter startup, including no system
    # .pth execution. Registered GPU workers explicitly insert only pinned site.
    flags = ["-I", "-S", "-B"] if spec.policy.mode == "cpu" or spec.command.runtime_registration else ["-I", "-B"]
    return [spec.command.python_executable, *flags, spec.guardian_path,
            "--owned-worker", str(spec_path)]


def read_identity(pid, *, proc_root=Path("/proc")):
    root = Path(proc_root) / str(pid)
    values = (root / "stat").read_text().rsplit(")", 1)[1].split()
    cgroup = (root / "cgroup").read_text().strip().splitlines()
    unified = next(line.split(":", 2)[2] for line in cgroup if line.startswith("0::"))
    return ProcessIdentity(pid=int(pid), uid=root.stat().st_uid, start_ticks=int(values[19]),
                           pgid=int(values[2]), cwd=os.readlink(root / "cwd"), cgroup=unified)


def read_process_key(pid, *, proc_root=Path("/proc")):
    """Other users' identity only; never inspect their cwd, argv or environment."""
    root = Path(proc_root) / str(pid)
    values = (root / "stat").read_text().rsplit(")", 1)[1].split()
    return int(pid), root.stat().st_uid, int(values[19])


def assert_owned_identity(expected, observed, *, own_uid, cwd, cgroup):
    if (expected != observed or observed.uid != own_uid or observed.pgid <= 0
            or observed.start_ticks <= 0 or Path(observed.cwd) != Path(cwd)
            or observed.cgroup != cgroup):
        raise ValueError("lab_process_ownership_changed")


def read_owned_member(pid, spec, cgroup, *, expected=None, proc_root=Path("/proc")):
    """Stable live identity; do not inspect another UID's cwd or environment."""
    first = read_process_key(pid, proc_root=proc_root)
    if first[1] != spec.own_uid:
        raise ValueError("lab_cgroup_member_owner_changed")
    if expected is not None and first != expected.key:
        raise ValueError("lab_cgroup_member_pid_reused")
    try:
        member = read_identity(pid, proc_root=proc_root)
        second = read_process_key(pid, proc_root=proc_root)
    except (FileNotFoundError, ProcessLookupError) as error:
        # Preserve a real observed key even when the later cwd/cgroup read exits.
        error.lab_observed_key = first
        raise
    if first != member.key or first != second:
        raise ValueError("lab_cgroup_member_pid_reused")
    if (member.uid != spec.own_uid or member.cgroup != cgroup or member.cwd != spec.cwd
            or member.pgid <= 0 or member.start_ticks <= 0):
        raise ValueError("lab_worker_descendant_ownership_changed")
    if expected is not None and member != expected:
        raise ValueError("lab_worker_descendant_identity_changed")
    return member


_OWNED_MAIN_POPEN = None


def reap_exact_main_popen(pid, spec, cgroup, guardian, *, expected_key=None, proc_root=Path("/proc")):
    """Reap only the trusted main child; no live/Z PID is accepted as retired.

    The Popen object is registered after the existing worker identity handshake.
    No arbitrary PID wait, signal, child adoption or missing-key inference exists.
    This returns an event only after wait(0); the caller must still prove twice
    fresh proc+cgroup absence before it can return retirement evidence.
    """
    context = _OWNED_MAIN_POPEN
    if context is None:
        return None
    worker, identity, registered = context["worker"], context["identity"], context["spec"]
    if pid != identity.pid:
        return None
    if (registered != spec or worker.pid != identity.pid or identity.uid != spec.own_uid
            or identity.cwd != spec.cwd or identity.cgroup != cgroup or context["guardian"] != guardian
            or guardian.pid != os.getpid() or guardian.uid != spec.own_uid or guardian.cwd != spec.cwd):
        raise ValueError("lab_main_popen_registration_changed")
    observed = read_process_key(pid, proc_root=proc_root)
    if observed != identity.key or expected_key is not None and tuple(expected_key) != identity.key:
        raise ValueError("lab_main_popen_identity_changed")
    raw = (Path(proc_root) / str(pid) / "stat").read_text()
    if len(raw) > 4096:
        raise ValueError("lab_main_popen_stat_limit")
    values = raw.rsplit(")", 1)[1].split()
    if int(values[19]) != identity.start_ticks:
        raise ValueError("lab_main_popen_identity_changed")
    if values[0] != "Z":
        return None
    if int(values[1]) != guardian.pid:
        raise ValueError("lab_main_popen_parent_changed")
    rows = (Path(proc_root) / str(pid) / "cgroup").read_text().splitlines()
    group = next(row.split(":", 2)[2] for row in rows if row.startswith("0::"))
    if group != cgroup or read_identity(guardian.pid, proc_root=proc_root) != guardian:
        raise ValueError("lab_main_popen_cgroup_or_guardian_changed")
    if context["events"]:
        raise ValueError("lab_main_popen_repeat_reap_rejected")
    try:
        result = worker.wait(timeout=0)
    except subprocess.TimeoutExpired:
        raise ValueError("lab_main_popen_wait_not_complete") from None
    if type(result) is not int or worker.returncode != result:
        raise ValueError("lab_main_popen_wait_result_invalid")
    if read_identity(guardian.pid, proc_root=proc_root) != guardian:
        raise ValueError("lab_main_popen_guardian_changed_after_wait")
    event = {"pid": pid, "identity_key": list(identity.key), "guardian_key": list(guardian.key),
             "parent_pid": guardian.pid, "observed_proc_state": "Z", "owned_popen": True,
             "exact_cgroup_verified": True, "wait_timeout_seconds": 0, "wait_returned": True,
             "returncode": result, "signals_sent": False, "candidate_accepted_while_present": False,
             "post_reap_proc_absence_checks": 0, "post_reap_cgroup_absence_checks": 0,
             "observed_monotonic": time.monotonic()}
    context["events"].append(event)
    return event


def reconcile_retired_member(pid, spec, cgroup, *, expected_key=None,
                             cgroup_root=Path("/sys/fs/cgroup"), proc_root=Path("/proc")):
    """Two positive absence checks. No live PID, permission error or reuse passes.

    An already-absent first read has no invented UID/start key. Its authenticated
    owned-cgroup snapshot PID is retained explicitly as a kernel observation.
    """
    guardian = read_identity(os.getpid(), proc_root=proc_root)
    if (pid == guardian.pid or guardian.uid != spec.own_uid or guardian.cwd != spec.cwd
            or guardian.cgroup != cgroup or not cgroup.endswith("/" + spec.unit)):
        raise ValueError("lab_retirement_guardian_ownership_changed")
    path = _plain(Path(cgroup_root) / cgroup.lstrip("/"))
    absence_checks = 0
    reap_event = None
    while absence_checks < 2:
        members = tuple(int(value) for value in (path / "cgroup.procs").read_text().split())
        if guardian.pid not in members or pid in members:
            raise ValueError("lab_retired_member_still_in_owned_cgroup")
        try:
            (Path(proc_root) / str(pid)).lstat()
        except (FileNotFoundError, ProcessLookupError):
            actual = None
        else:
            try:
                actual = read_process_key(pid, proc_root=proc_root)
            except (FileNotFoundError, ProcessLookupError):
                raise ValueError("lab_retired_member_proc_still_present") from None
            if expected_key is not None and tuple(actual) != tuple(expected_key):
                raise ValueError("lab_retired_member_pid_reused")
            if reap_event is None:
                reap_event = reap_exact_main_popen(pid, spec, cgroup, guardian, expected_key=expected_key, proc_root=proc_root)
                if reap_event is not None:
                    absence_checks = 0
                    continue
            raise ValueError("lab_retired_member_still_live")
        if read_identity(guardian.pid, proc_root=proc_root) != guardian:
            raise ValueError("lab_retirement_guardian_ownership_changed")
        absence_checks += 1
    if reap_event is not None:
        reap_event["post_reap_proc_absence_checks"] = 2
        reap_event["post_reap_cgroup_absence_checks"] = 2
    return {"pid": pid, "identity_key": list(expected_key) if expected_key is not None else None,
            "classification": "known_identity_retired" if expected_key is not None else "kernel_observed_retired_pid",
            "proc_absence_checks": 2, "fresh_cgroup_absence_checks": 2,
            "guardian_key": list(guardian.key), "observed_monotonic": time.monotonic()}


def reject_retired_reappearance(members, retired_pids):
    if set(members).intersection(retired_pids):
        raise ValueError("lab_retired_member_pid_reappeared")


def read_cgroup_evidence(spec, *, cgroup_root=Path("/sys/fs/cgroup"), proc_root=Path("/proc"),
                         _retired=(), _seen=None, _captured=(), _started=None, _attempt=0):
    started = time.monotonic() if _started is None else _started
    seen = {} if _seen is None else dict(_seen)
    if _attempt >= 4 or time.monotonic() - started > spec.policy.max_snapshot_age_seconds:
        raise ValueError("lab_retirement_control_recheck_exhausted")
    identity = read_identity(os.getpid(), proc_root=proc_root)
    path = _plain(Path(cgroup_root) / identity.cgroup.lstrip("/"))
    if not identity.cgroup.endswith("/" + spec.unit):
        raise ValueError("lab_guardian_outside_owned_unit")
    names = ("cpu.max", "memory.max", "memory.swap.max", "memory.oom.group", "cgroup.procs")
    raw = {name: (path / name).read_text().strip() if (path / name).is_file() else None for name in names}
    fixture_worker_exit_window(spec, raw["cgroup.procs"])
    shown = subprocess.run(["/usr/bin/systemctl", "--user", "show", spec.unit,
                            "--property=MainPID,ControlGroup,KillMode,RuntimeMaxUSec,TimeoutStopUSec"],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=2, check=True).stdout.decode()
    settings = dict(line.split("=", 1) for line in shown.splitlines() if "=" in line)
    if settings.get("ControlGroup") != identity.cgroup:
        raise ValueError("lab_systemd_cgroup_mismatch")
    quota, period = raw["cpu.max"].split() if raw["cpu.max"] else (None, None)
    # systemctl emits unit-labelled durations; accept only known finite units.
    def duration(value):
        total = 0.0
        units = {"us": .000001, "ms": .001, "s": 1, "min": 60, "h": 3600}
        tokens = re.findall(r"(\d+(?:\.\d+)?)\s*(us|ms|min|s|h)", value)
        residue = re.sub(r"\d+(?:\.\d+)?\s*(?:us|ms|min|s|h)", "", value).strip()
        if not tokens or residue:
            raise ValueError("lab_systemd_duration_invalid")
        for number, unit in tokens:
            total += float(number) * units[unit]
        return total
    members = tuple(sorted(int(value) for value in raw["cgroup.procs"].split()))
    reject_retired_reappearance(members, (fact["pid"] for fact in _retired))
    captured = set(_captured).union(members)
    omitted = set(_captured).difference(members, (fact["pid"] for fact in _retired))
    if omitted:
        retired = list(_retired)
        for pid in sorted(omitted):
            previous = seen.get(pid)
            retired.append(reconcile_retired_member(pid, spec, identity.cgroup,
                expected_key=previous.key if previous is not None else None,
                cgroup_root=cgroup_root, proc_root=proc_root))
        return read_cgroup_evidence(spec, cgroup_root=cgroup_root, proc_root=proc_root,
            _retired=tuple(retired), _seen=seen, _captured=captured, _started=started, _attempt=_attempt + 1)
    identities = []; affinities = []; nice_values = []
    for pid in members:
        member = seen.get(pid)
        try:
            member = read_owned_member(pid, spec, identity.cgroup, expected=member, proc_root=proc_root)
            seen[pid] = member
            affinity = tuple(sorted(os.sched_getaffinity(pid)))
            nice = os.getpriority(os.PRIO_PROCESS, pid)
            if read_process_key(pid, proc_root=proc_root) != member.key:
                raise ValueError("lab_cgroup_member_pid_reused")
        except (FileNotFoundError, ProcessLookupError) as error:
            fact = reconcile_retired_member(pid, spec, identity.cgroup,
                expected_key=member.key if member is not None else getattr(error, "lab_observed_key", None),
                cgroup_root=cgroup_root, proc_root=proc_root)
            # Re-read every kernel control and all remaining live identities now.
            # There is no tolerance for failed readback or an unbounded rescan.
            return read_cgroup_evidence(spec, cgroup_root=cgroup_root, proc_root=proc_root,
                _retired=(*_retired, fact), _seen=seen, _captured=captured, _started=started, _attempt=_attempt + 1)
        identities.append(member); affinities.append((pid, affinity)); nice_values.append((pid, nice))
    affinities = tuple(affinities); nice_values = tuple(nice_values)
    payload = {"files": raw, "unit": settings, "guardian": asdict(identity),
               "cpu_affinities": affinities, "nice_values": nice_values}
    return CgroupEvidence(path=identity.cgroup, own_unit=spec.unit, main_pid=int(settings["MainPID"]),
                           cpu_quota_us=int(quota) if quota and quota != "max" else None,
                           cpu_period_us=int(period) if period else None,
                           memory_max_bytes=int(raw["memory.max"]), memory_swap_max_bytes=int(raw["memory.swap.max"]),
                           memory_oom_group=int(raw["memory.oom.group"]),
                           oom_score_adjust=int((Path(proc_root) / str(os.getpid()) / "oom_score_adj").read_text()),
                           kill_mode=settings["KillMode"], runtime_max_seconds=duration(settings["RuntimeMaxUSec"]),
                           stop_timeout_seconds=duration(settings["TimeoutStopUSec"]),
                           members=members, cpu_affinities=affinities, nice_values=nice_values,
                           member_identities=tuple(identities), retired_members=tuple(_retired),
                           cpu_enforcement="cgroup_cpu_quota" if quota and quota != "max" else "kernel_affinity_reviewed_code",
                           observed_monotonic=time.monotonic(), readback_sha256=fingerprint(payload))


def read_live_members(spec, control_reader, initial, owned):
    """Reconcile the second identity-read seam with an immediate full readback."""
    current = initial; retired = list(initial.retired_members)
    observed = dict(owned); captured = set(initial.members); started = time.monotonic()
    for _ in range(4):
        if time.monotonic() - started > spec.policy.max_snapshot_age_seconds:
            break
        cached = {member.pid: member for member in current.member_identities}
        reject_retired_reappearance(current.members, (fact["pid"] for fact in retired))
        for pid, member in cached.items():
            if pid in observed and observed[pid] != member:
                raise ValueError("lab_worker_descendant_identity_changed")
            observed[pid] = member
        omitted = captured.difference(current.members, (fact["pid"] for fact in retired))
        captured.update(current.members)
        if omitted:
            for pid in sorted(omitted):
                previous = observed.get(pid)
                retired.append(reconcile_retired_member(pid, spec, current.path,
                    expected_key=previous.key if previous is not None else None))
            current = control_reader(spec)
            retired.extend(current.retired_members)
            continue
        live = []
        for pid in current.members:
            if pid == os.getpid():
                continue
            expected = observed.get(pid) or cached.get(pid)
            try:
                member = read_owned_member(pid, spec, current.path, expected=expected)
            except (FileNotFoundError, ProcessLookupError) as error:
                retired.append(reconcile_retired_member(pid, spec, current.path,
                    expected_key=expected.key if expected is not None else getattr(error, "lab_observed_key", None)))
                current = control_reader(spec)
                retired.extend(current.retired_members)
                break
            live.append(member); observed[pid] = member
        else:
            return current, tuple(live), tuple(retired)
    raise ValueError("lab_retirement_control_recheck_exhausted")


def remember_retirements(receipt, facts):
    """Bound detailed history while retaining every known retired identity key."""
    history = receipt.setdefault("retired_member_observations", [])
    keys = {tuple(key) for key in receipt.get("retired_identity_keys", [])}
    pids = set(receipt.get("retired_pids", []))
    for fact in facts:
        history.append(fact)
        pids.add(fact["pid"])
        if fact["identity_key"] is not None:
            keys.add(tuple(fact["identity_key"]))
    if len(keys) > 4096 or len(pids) > 4096:
        raise ValueError("lab_retirement_identity_limit")
    receipt["retired_member_events"] = receipt.get("retired_member_events", 0) + len(facts)
    receipt["retired_member_observations"] = history[-64:]
    receipt["retired_identity_keys"] = [list(key) for key in sorted(keys)]
    receipt["retired_pids"] = sorted(pids)


def recorded_owned_keys(owned, receipt, guardian):
    return [list(key) for key in sorted({*(value.key for value in owned.values()),
        *(tuple(key) for key in receipt.get("retired_identity_keys", [])), guardian.key})]


class NvmlReader:
    """Explicit NVML collection; no nvidia-smi subprocess, reset or kill API."""

    def __init__(self):
        self.library = ctypes.CDLL("libnvidia-ml.so.1")
        self._call("nvmlInit_v2")

    def _call(self, name, *arguments):
        function = getattr(self.library, name)
        function.restype = ctypes.c_int
        result = function(*arguments)
        if result:
            raise ValueError("lab_nvml_read_failed")

    def close(self):
        self._call("nvmlShutdown")

    def read(self):
        class Memory(ctypes.Structure):
            _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]
        class Utilization(ctypes.Structure):
            _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]
        class Process(ctypes.Structure):
            _fields_ = [("pid", ctypes.c_uint), ("usedGpuMemory", ctypes.c_ulonglong),
                        ("gpuInstanceId", ctypes.c_uint), ("computeInstanceId", ctypes.c_uint)]
        class Sample(ctypes.Structure):
            _fields_ = [("pid", ctypes.c_uint), ("timeStamp", ctypes.c_ulonglong),
                        ("smUtil", ctypes.c_uint), ("memUtil", ctypes.c_uint),
                        ("encUtil", ctypes.c_uint), ("decUtil", ctypes.c_uint)]
        count = ctypes.c_uint()
        self._call("nvmlDeviceGetCount_v2", ctypes.byref(count))
        gpus, processes = [], []
        for index in range(count.value):
            handle = ctypes.c_void_p()
            self._call("nvmlDeviceGetHandleByIndex_v2", ctypes.c_uint(index), ctypes.byref(handle))
            name = ctypes.create_string_buffer(96)
            self._call("nvmlDeviceGetUUID", handle, name, ctypes.c_uint(len(name)))
            uuid = name.value.decode("ascii")
            memory, utilization = Memory(), Utilization()
            self._call("nvmlDeviceGetMemoryInfo", handle, ctypes.byref(memory))
            self._call("nvmlDeviceGetUtilizationRates", handle, ctypes.byref(utilization))
            gpus.append(GpuState(uuid=uuid, total_mib=memory.total // MIB,
                                 free_mib=memory.free // MIB, utilization_percent=utilization.gpu))
            number = ctypes.c_uint(256)
            rows = (Process * number.value)()
            self._call("nvmlDeviceGetComputeRunningProcesses_v2", handle, ctypes.byref(number), rows)
            process_utilization = None
            if hasattr(self.library, "nvmlDeviceGetProcessUtilization"):
                samples_count = ctypes.c_uint(4096)
                samples = (Sample * samples_count.value)()
                sampled_since = ctypes.c_ulonglong(max(0, time.time_ns() // 1000 - 2_000_000))
                sampled = self.library.nvmlDeviceGetProcessUtilization(handle, samples,
                            ctypes.byref(samples_count), sampled_since)
                if sampled == 0:
                    process_utilization = {}
                    for sample in samples[:samples_count.value]:
                        process_utilization[sample.pid] = max(process_utilization.get(sample.pid, 0), sample.smUtil)
            for item in rows[:number.value]:
                pid, uid, ticks = read_process_key(item.pid)
                if item.usedGpuMemory == 2 ** 64 - 1:
                    raise ValueError("lab_gpu_process_memory_unknown")
                processes.append(GpuProcess(gpu_uuid=uuid, pid=pid, uid=uid, start_ticks=ticks,
                                            used_mib=item.usedGpuMemory // MIB,
                                            utilization_percent=(process_utilization.get(pid, 0) if process_utilization is not None
                                                                 else 0 if utilization.gpu == 0 else None)))
        return tuple(gpus), tuple(processes)


def read_resources(nvml=None):
    memory = {line.split(":", 1)[0]: int(line.split()[1]) * 1024
              for line in Path("/proc/meminfo").read_text().splitlines() if len(line.split()) >= 2}
    pressure = Path("/proc/pressure/memory").read_text()
    matched = re.search(r"^full .*?avg10=([0-9.]+)", pressure, re.M)
    gpus, processes = nvml.read() if nvml else ((), ())
    return ResourceSnapshot(observed_monotonic=time.monotonic(),
                            boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                            logical_cpus=os.cpu_count() or 0, load1=os.getloadavg()[0],
                            memory_available_bytes=memory["MemAvailable"], swap_free_bytes=memory.get("SwapFree", 0),
                            memory_psi_full_avg10=float(matched[1]) if matched else None,
                            gpus=gpus, gpu_processes=processes, gpu_telemetry_complete=nvml is not None)


def _load_spec(path):
    value = json.loads(_plain(path).read_text(encoding="utf-8"))
    command = value.pop("command")
    command["arguments"] = tuple(command.get("arguments", ()))
    command["readonly_file_pins"] = tuple(tuple(pin) for pin in command.get("readonly_file_pins", ()))
    if command.get("runtime_registration") is not None:
        command["runtime_registration"] = LinuxRuntimeRegistration(**command["runtime_registration"])
    return JobSpec(**{**value, "policy": GuardPolicy(**value["policy"])}, command=ReviewedCommand(**command))


def _worker_gate(spec_path):
    spec = _load_spec(spec_path)
    if (os.getuid() != spec.own_uid or hash_file(__file__) != spec.guardian_sha256
            or Path(__file__).absolute() != Path(spec.guardian_path)):
        raise ValueError("lab_worker_identity_invalid")
    spec.command.verify()
    os.chdir(_plain(spec.cwd))
    identity = read_identity(os.getpid())
    if identity.pid != identity.pgid or not identity.cgroup.endswith("/" + spec.unit):
        raise ValueError("lab_worker_group_invalid")
    parent = os.getppid()
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) or parent != os.getppid():
        raise ValueError("lab_parent_death_guard_failed")
    Path("/proc/self/oom_score_adj").write_text("1000")
    _save(Path(spec.cwd) / "worker-ready.json", asdict(identity))
    deadline = time.monotonic() + spec.policy.lease_ttl_seconds
    while not (Path(spec.cwd) / "worker-go").is_file():
        if time.monotonic() > deadline or os.getppid() != parent:
            return 2
        time.sleep(.02)
    return _run_reviewed_payload(spec)


def _run_reviewed_payload(spec):
    """Called only after private-PGID handshake and guardian worker-go."""
    registration = spec.command.runtime_registration
    runtime_receipt = {"registration": asdict(registration), "state": "verification_pending",
                       "model_ready": None, "gpu_ready": None} if registration else None
    runtime_path = Path(spec.cwd) / "runtime-receipt.json"
    try:
        if registration:
            io_priority = _runtime_idle_ioprio()
            runtime_receipt = _activate_linux_runtime(registration, own_uid=spec.own_uid,
                                                      python_sha256=spec.command.python_sha256)
            runtime_receipt["io_priority"] = io_priority
            runtime_receipt["state"] = "tree_verified_before_package_import"
            _save(runtime_path, runtime_receipt)
        # Apply the Torch allocator limit before the reviewed model entry point.
        # It does not pretend to bound native CUDA/context memory.
        if spec.gpu_uuid:
            import torch
            if registration:
                runtime_receipt = _registered_torch_evidence(torch, registration, runtime_receipt)
            torch.set_num_threads(spec.policy.cpu_cores)
            total_bytes = torch.cuda.get_device_properties(0).total_memory
            fraction = min(float(spec.policy.gpu_fraction), spec.policy.gpu_budget_mib * MIB / total_bytes)
            torch.cuda.set_per_process_memory_fraction(fraction, device=0)
            if registration:
                runtime_receipt["cuda_allocator_bootstrap_verified"] = True
                runtime_receipt["state"] = "cuda_allocator_bootstrap_verified_before_model_entry"
                _save(runtime_path, runtime_receipt)
            _save(Path(spec.cwd) / "allocator-receipt.json", {
                "backend": "pytorch_caching_allocator", "fraction": fraction,
                "total_device_bytes": total_bytes, "allocator_budget_bytes": spec.policy.gpu_budget_mib * MIB,
                "fit_probe_scope": spec.command.fit_probe_scope,
                "runtime_probe_scope": spec.command.runtime_probe_scope,
                "runtime_registration": asdict(registration) if registration else None,
                "gpu_uuid": spec.gpu_uuid, "hard_gpu_isolation": False})
        sys.argv = [spec.command.entrypoint, *spec.command.arguments]
        try:
            runpy.run_path(spec.command.entrypoint, run_name="__main__")
        except SystemExit as error:
            if error.code not in (None, 0):
                raise
        if registration:
            if spec.gpu_uuid:
                runtime_receipt = _registered_torch_evidence(torch, registration, runtime_receipt)
            after = verify_linux_runtime(registration, own_uid=spec.own_uid,
                                         python_sha256=spec.command.python_sha256)
            runtime_receipt.update(state="completed_runtime_reverified", tree_reverified_after_entrypoint=True,
                after_registration=after["registration"], after_file_count=after["file_count"],
                after_site_bytes=after["site_bytes"])
            _save(runtime_path, runtime_receipt)
        return 0
    except BaseException as error:
        if registration:
            runtime_receipt.update(state="failed_or_interrupted", tree_reverified_after_entrypoint=False,
                failure_code=str(error) if isinstance(error, ValueError) and str(error).startswith("lab_runtime_")
                else type(error).__name__, model_ready=None, gpu_ready=None)
            _save(runtime_path, runtime_receipt)
        raise


def _stop_owned(worker, identity, spec, cgroup, *, identity_reader=read_identity,
                sender=None, clock=time.monotonic, sleeper=time.sleep):
    """The only signal path: exact recorded private PGID after identity checks."""
    sender = sender or os.killpg
    if worker.poll() is not None:
        worker.wait(timeout=1)
        return
    observed = identity_reader(identity.pid)
    assert_owned_identity(identity, observed, own_uid=spec.own_uid, cwd=spec.cwd, cgroup=cgroup)
    if identity.pid != identity.pgid:
        raise ValueError("lab_private_group_unverified")
    sender(identity.pgid, signal.SIGTERM)
    deadline = clock() + .5
    while worker.poll() is None and clock() < deadline:
        sleeper(.02)
    if worker.poll() is None:
        assert_owned_identity(identity, identity_reader(identity.pid), own_uid=spec.own_uid,
                              cwd=spec.cwd, cgroup=cgroup)
        sender(identity.pgid, signal.SIGKILL)
    worker.wait(timeout=3)


def finalize_cleanup(receipt, *, unit_inactive, cgroup_members, gpu_processes, guardian_identity_absent,
                     gpu_telemetry_complete=False):
    """External post-exit audit. A guardian cannot observe its own disappearance."""
    keys = {tuple(value) for value in receipt.get("owned_identity_keys", [])}
    gpu_left = [process for process in gpu_processes if (process.pid, process.uid, process.start_ticks) in keys]
    verified = (receipt.get("worker_cleanup_verified") is True and unit_inactive is True
                and not cgroup_members and guardian_identity_absent is True and not gpu_left
                and (receipt.get("gpu_uuid") is None or gpu_telemetry_complete is True))
    return {"cleanup_verified": verified, "remaining_cgroup_processes": len(cgroup_members),
            "remaining_owned_gpu_processes": len(gpu_left), "guardian_identity_absent": guardian_identity_absent}


def fixture_worker_exit_window(spec, captured_members):
    context = _OWNED_MAIN_POPEN
    if context is None or spec.command.review_ref != "fixed-known-main-worker-exit-window-diagnostic-no-runtime-or-model":
        return
    worker, identity = context["worker"], context["identity"]
    marker = Path(spec.cwd) / "worker-exit-window.json"
    if marker.exists() or marker.is_symlink():
        return
    if (context["spec"] != spec or worker.pid != identity.pid
            or identity.pid not in tuple(int(value) for value in captured_members.split())):
        raise ValueError("lab_fixture_trusted_worker_snapshot_invalid")
    guardian = read_identity(os.getpid())
    if guardian != context["guardian"] or identity.cgroup != guardian.cgroup:
        raise ValueError("lab_fixture_guardian_identity_changed")
    _save(marker, {"schema_version": 1, "job_id": spec.job_id, "worker_key": list(identity.key),
                   "guardian_key": list(guardian.key), "authenticated_cgroup_contains_worker": True,
                   "diagnostic_only": True, "training_qualification_allowed": False})
    deadline = time.monotonic() + .6
    while time.monotonic() < deadline:
        raw = (Path("/proc") / str(identity.pid) / "stat").read_text()
        if len(raw) > 4096:
            raise ValueError("lab_fixture_proc_stat_limit")
        values = raw.rsplit(")", 1)[1].split()
        key = read_process_key(identity.pid)
        if key != identity.key:
            raise ValueError("lab_fixture_worker_key_changed")
        if values[0] == "Z" and int(values[1]) == guardian.pid:
            _save(Path(spec.cwd) / "worker-exit-window-observation.json", {"schema_version": 1,
                "job_id": spec.job_id, "owner_popen_not_polled_at_window": True,
                "observation": {"observed_key": list(key), "proc_state": "Z", "ppid": guardian.pid},
                "diagnostic_only": True, "training_qualification_allowed": False})
            return
        time.sleep(.01)
    raise ValueError("lab_fixture_known_worker_exit_not_observed")


def bounded_diagnostic(error, phase):
    code = str(error) if isinstance(error, ValueError) and re.fullmatch(r"lab_[a-z0-9_]{1,100}", str(error)) else None
    frames = []
    trace = error.__traceback__
    while trace is not None:
        name = Path(trace.tb_frame.f_code.co_filename).name
        if name not in {"lab_owned_worker_reap_guard.py", "lab_retired_child_guard.py", "lab_diagnostic_guard.py", "lab_guard.py", "subprocess.py", "pathlib.py"}:
            name = "other_reviewed_frame"
        function = trace.tb_frame.f_code.co_name
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,79}", function):
            function = "unknown"
        frames.append({"module": name, "function": function, "line": trace.tb_lineno})
        frames = frames[-8:]
        trace = trace.tb_next
    return {"exception_type": type(error).__name__[:80], "error_code": code,
            "phase": phase, "frames": frames, "raw_message_stored": False,
            "locals_or_environment_stored": False}


def diagnostic_phase(root, receipt, phase):
    receipt["diagnostic_phase"] = phase
    receipt["diagnostic_only"] = True
    receipt["training_qualification_allowed"] = False
    now = time.monotonic()
    previous = receipt.get("diagnostic_phase_recorded_monotonic")
    if previous is None or now - previous >= .5:
        receipt["diagnostic_phase_recorded_monotonic"] = now
        _save(root / "guardian-diagnostic-phase.json", {"schema_version": 1,
            "job_id": receipt["job_id"], "phase": phase, "observed_monotonic": now,
            "diagnostic_only": True, "training_qualification_allowed": False})


def run_guardian(spec_path, *, snapshot_reader=None, control_reader=read_cgroup_evidence):
    """Linux/systemd-only explicit entry point. stdin is the SSH lease pipe.

    No background watcher survives this process. Final self/unit disappearance
    must be audited by the SSH caller with ``finalize_cleanup`` after exit.
    """
    global _OWNED_MAIN_POPEN
    _OWNED_MAIN_POPEN = None
    if sys.platform != "linux":
        raise ValueError("lab_linux_required")
    spec = _load_spec(spec_path)
    if (os.getuid() != spec.own_uid or hash_file(__file__) != spec.guardian_sha256
            or Path(__file__).absolute() != Path(spec.guardian_path)):
        raise ValueError("lab_guardian_identity_invalid")
    root = _plain(spec.cwd)
    if root.parent != _plain(spec.approved_root) or root.name != spec.job_id:
        raise ValueError("lab_owned_directory_changed")
    os.chdir(root)
    spec.command.verify()
    # Apply only to this guardian and inherited reviewed workers. Other users'
    # affinity and priority are never touched. Readback checks the whole unit.
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:spec.policy.cpu_cores])
    os.nice(max(0, 19 - os.getpriority(os.PRIO_PROCESS, 0)))
    nvml = NvmlReader() if spec.gpu_uuid and snapshot_reader is None else None
    reader = snapshot_reader or (lambda: read_resources(nvml))
    receipt = {"schema_version": 1, "job_id": spec.job_id, "unit": spec.unit,
               "gpu_uuid": spec.gpu_uuid,
               "guardian": asdict(read_identity(os.getpid())), "policy_sha256": spec.policy.fingerprint,
               "guardian_sha256": spec.guardian_sha256, "command_review_ref": spec.command.review_ref,
               "fit_probe_scope": spec.command.fit_probe_scope,
               "runtime_probe_scope": spec.command.runtime_probe_scope,
               "runtime_registration": asdict(spec.command.runtime_registration) if spec.command.runtime_registration else None,
               "owned_identity_keys": [], "worker_cleanup_verified": None,
               "guardian_exit_pending": True, "cleanup_verified": None}
    worker = identity = control = None
    reason = "guardian_failed_before_start"
    initial_handlers = {}
    interrupted = None
    owned = {}
    try:
        diagnostic_phase(root, receipt, "admission_kernel_read")
        control = control_reader(spec)
        remember_retirements(receipt, control.retired_members)
        receipt["kernel_control_initial"] = asdict(control)
        baseline = reader()
        current = reader()
        decision = admit_shared_job(baseline, current, spec.policy, control=control,
                                     own_unit=spec.unit, guardian_pid=os.getpid(), gpu_uuid=spec.gpu_uuid,
                                     reviewed_allocator_ref=spec.command.reviewed_allocator_ref)
        receipt["admission"] = asdict(decision)
        receipt["baseline"] = asdict(baseline)
        receipt["admission_snapshot"] = asdict(current)
        if not decision.admitted:
            reason = "admission_denied"
            return receipt
        # No worker exists until the SSH caller establishes the short lease.
        if not select.select([sys.stdin.buffer], [], [], spec.policy.lease_ttl_seconds)[0]:
            reason = "ssh_lease_missing_before_start"
            return receipt
        initial_lease = os.read(sys.stdin.fileno(), 256)
        if not initial_lease or any(token != b"lease" for token in initial_lease.splitlines()):
            reason = "ssh_lease_invalid_before_start"
            return receipt
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            initial_handlers[signum] = signal.getsignal(signum)
            signal.signal(signum, lambda signum, frame: (_ for _ in ()).throw(InterruptedError()))
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": str(root), "TMPDIR": str(root / "tmp"),
               "CUDA_VISIBLE_DEVICES": spec.gpu_uuid or "-1", "CUDA_DEVICE_ORDER": "PCI_BUS_ID",
               "OMP_NUM_THREADS": str(spec.policy.cpu_cores), "MKL_NUM_THREADS": str(spec.policy.cpu_cores),
               "OPENBLAS_NUM_THREADS": str(spec.policy.cpu_cores), "HF_HUB_OFFLINE": "1",
               "TRANSFORMERS_OFFLINE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        (root / "tmp").mkdir(exist_ok=False)
        diagnostic_phase(root, receipt, "worker_spawn")
        worker = subprocess.Popen(_owned_worker_arguments(spec, spec_path), cwd=root, env=env, start_new_session=True,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        diagnostic_phase(root, receipt, "worker_handshake")
        ready = root / "worker-ready.json"
        deadline = time.monotonic() + spec.policy.lease_ttl_seconds
        while not ready.is_file() and worker.poll() is None and time.monotonic() < deadline:
            time.sleep(.02)
        if not ready.is_file():
            raise ValueError("lab_worker_start_unverified")
        identity = ProcessIdentity(**json.loads(ready.read_text()))
        assert_owned_identity(identity, read_identity(worker.pid), own_uid=spec.own_uid,
                              cwd=spec.cwd, cgroup=control.path)
        receipt["worker"] = asdict(identity)
        owned[identity.pid] = identity
        _OWNED_MAIN_POPEN = {"worker": worker, "identity": identity, "spec": spec,
                             "guardian": ProcessIdentity(**receipt["guardian"]), "events": []}
        receipt["owned_identity_keys"] = [list(identity.key), list(read_identity(os.getpid()).key)]
        (root / "worker-go").write_text("run", encoding="ascii")
        last_lease = started = time.monotonic()
        lease_buffer = b""
        reason = "worker_succeeded"
        while worker.poll() is None:
            now = time.monotonic()
            if select.select([sys.stdin.buffer], [], [], 0)[0]:
                message = os.read(sys.stdin.fileno(), 256)
                if not message:
                    reason = "ssh_lease_pipe_closed"
                    break
                lease_buffer += message
                tokens = lease_buffer.split(b"\n")
                lease_buffer = tokens.pop()
                if len(lease_buffer) > 64 or any(token != b"lease" for token in tokens):
                    reason = "ssh_lease_invalid"
                    break
                if tokens:
                    last_lease = now
            if now - last_lease > spec.policy.lease_ttl_seconds:
                reason = "ssh_lease_expired"
                break
            if now - started > spec.policy.max_runtime_seconds:
                reason = "worker_timeout"
                break
            # Poll only our registered Popen immediately before kernel capture.
            # A later exit during capture is handled by exact-Z reaping below.
            worker.poll()
            # Read back kernel controls on every pass; weakened controls stop us.
            diagnostic_phase(root, receipt, "live_kernel_read")
            live_control = control_reader(spec)
            reject_retired_reappearance(live_control.members, receipt.get("retired_pids", []))
            diagnostic_phase(root, receipt, "live_descendant_identity_read")
            live_control, live_members, retired = read_live_members(spec, control_reader, live_control, owned)
            remember_retirements(receipt, retired)
            receipt["kernel_control_last"] = asdict(live_control)
            monitor = receipt.setdefault("live_kernel_monitor", {"checks": 0, "max_gap_seconds": 0.0})
            checked = time.monotonic()
            if "last_checked_monotonic" in monitor:
                monitor["max_gap_seconds"] = max(monitor["max_gap_seconds"], checked - monitor["last_checked_monotonic"])
            monitor.update(checks=monitor["checks"] + 1, last_checked_monotonic=checked)
            problems = _control_reasons(live_control, spec.policy, now=checked, expected_unit=spec.unit,
                                        expected_main_pid=os.getpid())
            for member in live_members:
                previous = owned.get(member.pid)
                if previous is not None and previous != member:
                    raise ValueError("lab_worker_descendant_identity_changed")
                owned[member.pid] = member
            receipt["owned_identity_keys"] = recorded_owned_keys(owned, receipt, read_identity(os.getpid()))
            diagnostic_phase(root, receipt, "live_resource_read")
            current = reader()
            problems.extend(pressure_reasons(baseline, current, spec.policy, gpu_uuid=spec.gpu_uuid,
                                             owned_identities=tuple(owned.values()), now=time.monotonic()))
            if problems:
                receipt["stop_reasons"] = list(dict.fromkeys(problems))
                receipt["last_snapshot"] = asdict(current)
                reason = "resource_pressure_stop_ours_first"
                break
            time.sleep(spec.policy.poll_seconds)
        if worker.poll() is not None and worker.returncode:
            reason = "worker_failed"
        receipt["worker_exit_code"] = worker.returncode
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        receipt["diagnostic_failure"] = bounded_diagnostic(error, receipt.get("diagnostic_phase", "unknown"))
        reason = "guardian_evidence_or_worker_failed"
    except BaseException as error:
        receipt["diagnostic_failure"] = bounded_diagnostic(error, receipt.get("diagnostic_phase", "unknown"))
        interrupted = error
        reason = "guardian_interrupted"
    finally:
        try:
            if worker is not None:
                if identity is None and worker.poll() is not None:
                    worker.wait(timeout=1)
                elif identity is None:
                    observed = read_identity(worker.pid)
                    if observed.uid != spec.own_uid or observed.cwd != spec.cwd or observed.pgid != worker.pid:
                        raise ValueError("lab_startup_ownership_unverified")
                    identity = observed
                if identity is not None:
                    _stop_owned(worker, identity, spec, control.path)
            if control:
                final_control = control_reader(spec)
                reject_retired_reappearance(final_control.members, receipt.get("retired_pids", []))
                remember_retirements(receipt, final_control.retired_members)
                receipt["kernel_control_cleanup"] = asdict(final_control)
                members = final_control.members
            else:
                members = (os.getpid(),)
            remaining = tuple(pid for pid in members if pid != os.getpid())
            occupancy = reader().gpu_processes if spec.gpu_uuid else ()
            own_gpu = [process for process in occupancy if identity and
                       (process.pid, process.uid, process.start_ticks) in {value.key for value in owned.values()}]
            receipt["remaining_worker_processes"] = len(remaining)
            receipt["remaining_owned_gpu_processes"] = len(own_gpu)
            receipt["worker_cleanup_verified"] = not remaining and not own_gpu
            spec.command.verify()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            receipt["diagnostic_cleanup_failure"] = bounded_diagnostic(error, "owned_cleanup")
            receipt["worker_cleanup_verified"] = False
        if nvml:
            nvml.close()
        for signum, handler in initial_handlers.items():
            signal.signal(signum, handler)
        receipt["state"] = reason
        receipt["diagnostic_only"] = True
        receipt["training_qualification_allowed"] = False
        receipt["owned_identity_keys"] = recorded_owned_keys(owned, receipt, ProcessIdentity(**receipt["guardian"]))
        receipt["main_popen_reap_events"] = list(_OWNED_MAIN_POPEN["events"]) if _OWNED_MAIN_POPEN is not None else []
        _OWNED_MAIN_POPEN = None
        receipt["guardian_finished_monotonic"] = time.monotonic()
        if worker is not None:
            receipt["worker_returncode_after_owned_cleanup"] = worker.returncode
        _save(root / "guard-receipt.json", receipt)
    if interrupted is not None:
        raise interrupted
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--guardian", type=Path)
    group.add_argument("--owned-worker", type=Path)
    arguments = parser.parse_args()
    if arguments.owned_worker:
        return _worker_gate(arguments.owned_worker)
    receipt = run_guardian(arguments.guardian)
    return 0 if receipt["state"] == "worker_succeeded" and receipt["worker_cleanup_verified"] is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
