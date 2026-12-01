"""Version 4: explicit protected-CPU recovery of a pressure-stopped FP32 run.

Forked from frozen v3 SHA6554d372abf20c87a1365a904fa1c7cf9600a6d01e5b6dea6124a330c0b42f78.
Original failure/postexit state is preserved; no resource limit is weakened.

Forked from archived lab_training_guard_v2.py SHA-256
6c776f7c6424af2ef1a8e836c90417dcd071514202faec1c81bee89e26ff0e24.
The failed6f86 profile remains unchanged and cannot qualify this profile.

Forked from frozen lab_training_guard.py SHA-256
b78575d24bee450a16f755a4a096c6bc5fc13d6bd0be93b1795f20fca1d27d57.
The earlier numerical source/assets/fit profile is retained. This version adds
explicit protected recovery admission and its claim mode; resource, owner,
lease, postexit and ordinary durable-resume protections remain unchanged.

Forked byte-for-byte before reviewed additions from lab_guard.py SHA-256
3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659.
Existing modes retain their limits. Only shared_training adds bounded reviewed
D-FINE TRAIN/resume chunks gated by actual parent-verified fit evidence.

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
import importlib.util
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
FIT_PROBE_SCOPE = "dfine_x_fp32_micro1_one_optimizer_step_peak_only"
RUNTIME_PROBE_SCOPE = "private_cuda_runtime_prepost_hash_and_512_matmul"
BASE_GUARD_SHA256 = "3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659"
TRAINING_SCOPE = "dfine_x_original_train_shared_chunk_v1"
TRAINING_WORKER_SHA256 = "1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e"
TRAINING_INPUT_ROOT = "/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2"
TRAINING_CORRECTION_ROOT = "/tmp/mnc-harness-1015/assets/dfine-fp32-v5"
TRAINING_ENTRYPOINT = TRAINING_CORRECTION_ROOT + "/code/mnc_harness/adapters/dfine_worker.py"
TRAINING_ASSETS_PATH = TRAINING_CORRECTION_ROOT + "/assets.v5.json"
TRAINING_MANIFEST_PATH = TRAINING_INPUT_ROOT + "/train/train-manifest.json"
TRAINING_SETTINGS_PATH = TRAINING_INPUT_ROOT + "/settings.json"
TRAINING_FIT_CLIENT_FILENAME = "run-lab-dfine-fit-v4.py"
TRAINING_FIT_CLIENT_SHA256 = "269270aaaba89e49342e8faac2d8d1d68c764c399f847bc3af8871b6eb6334c3"
FIT_GUARD_SHA256 = "caed62f6e0093355e5b46783af28054707007f54480d7f6b452a62fa4d234572"
PREVIOUS_TRAINING_PROFILE_SHA256 = "6c776f7c6424af2ef1a8e836c90417dcd071514202faec1c81bee89e26ff0e24"
TRAINING_ASSETS_SHA256 = "2c82961042a89198cd4da58b24e40530964450cc1e66bccafd6e8e24432766cf"
TRAINING_PURE_WORKER_SHA256 = "410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2"
PREVIOUS_TRAINING_GUARD_SHA256 = "b78575d24bee450a16f755a4a096c6bc5fc13d6bd0be93b1795f20fca1d27d57"
TRAINING_PRECISION_POLICY = "full_fp32_model_loss_backward_v1"
TRAINING_APPROVER = "trusted_parent_after_actual_fit_and_cleanup_v1"
TRAINING_POSTEXIT_RESERVE_SECONDS = 180
TRAINING_MAX_AUDIT_GAP_SECONDS = .5
RECOVERY_CONTRACT_SHA256 = "8f3e58e4f7bef6155cc6e7d6d39303aecbefe0f61f9ca530859a8a6701a7e1b8"
RECOVERY_HELPER_SHA256 = "d1c7704f3f1a1a78000287cddc11f56c4da1f69f9356af7ae63d00fa3cc88765"
RECOVERY_PARENT_SHA256 = "b920db3f6fb961c6af9d0bae2d879c8b1406f56d2d034c7e7c8b9cc5d9118b0b"
RECOVERY_ORIGINAL_JOB = "00000000-0000-4000-8000-5b95028fe82a"
RECOVERY_RUN_ID = "00000000-0000-4000-8000-9b15371571e9"
RECOVERY_ORIGINAL_REPORT_SHA256 = "577cd779e12555557a7d8a598a5a3fd2ab4b1bb7d7aed7423dfe57608224cdf3"
RECOVERY_METADATA_AUDIT_SHA256 = "9d75657509cd37772f10660465b831da301ae8055c06bd1cbb833c0ac8a82c44"
RECOVERY_ORIGINAL_GUARD_SHA256 = "6554d372abf20c87a1365a904fa1c7cf9600a6d01e5b6dea6124a330c0b42f78"
RECOVERY_CHECKPOINT_SHA256 = "00ccc636b1e0b32191d8b69a0a209d7ab4d99682636c323e76b2026a1c025dcb"
RECOVERY_SIDECAR_SHA256 = "d6152005b384d1513f9435c8270fe0ce1f5958bbc4f9c505d6986497c7dc51fe"
RECOVERY_PREDECESSOR_PURPOSE = "pressure_stopped_training_protected_cpu_recovery_predecessor_v1"
_TRAIN_BINDING_KEYS = {"source_commit", "source_tree_fingerprint", "coco_initial_sha256", "train_member_fingerprint",
    "source_manifest_sha256", "contract_sha256", "settings_sha256", "runtime_pins_fingerprint"}
_TRAIN_SOURCE = "956d1709314c2c6a4df6f34de232054578a7449f"
_TRAIN_COCO = "9a82252f2d0426b2c24e99905c36c33a4ea850f247c247bda76fb5f76daea123"
_TRAIN_MEMBERS = "604fe06deec0fca8348b8083b480cd3e7d2973691da0eb9e6875a4314eb0ce18"
_TRAIN_SOURCE_MANIFEST = "79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6"
_TRAIN_CONTRACT = "012b9ca284c9869e98c82b0c024ae9a30043544691e50b251a096627bcfda5c9"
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
    mode: Literal["cpu", "shared_smoke", "shared_inference", "shared_fit_probe", "shared_runtime_probe", "shared_training"] = "cpu"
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
        if not self.shared_authorized_ref or self.mode not in {"cpu", "shared_smoke", "shared_inference", "shared_fit_probe", "shared_runtime_probe", "shared_training"}:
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
        training = self.mode == "shared_training"
        if training and any(type(value) is not int for value in (self.cpu_cores, self.memory_max_bytes,
                self.host_memory_reserve_bytes, self.gpu_budget_mib, self.gpu_context_reserve_mib, self.gpu_free_reserve_mib)):
            raise ValueError("lab_training_integer_resource_limits_required")
        if (self.cpu_cores > 4 or self.memory_max_bytes > 8 * GIB
                or self.host_memory_reserve_bytes < 16 * GIB or self.gpu_fraction > (.25 if fit_probe or training else .1)
                or self.poll_seconds > .25 or self.lease_ttl_seconds > 15
                or self.gpu_free_reserve_mib < 8 * 1024
                or self.max_runtime_seconds > {"cpu": 3600, "shared_smoke": 30, "shared_inference": 120,
                                              "shared_fit_probe": 300, "shared_runtime_probe": 300,
                                              "shared_training": 3600}[self.mode]
                or runtime_probe and (self.gpu_budget_mib > 1024 or self.gpu_fraction > .025
                                      or self.gpu_context_reserve_mib < 512
                                      or self.gpu_free_reserve_mib < 16 * 1024)
                or fit_probe and (self.gpu_budget_mib > 12 * 1024
                                  or self.gpu_context_reserve_mib < 512
                                  or self.gpu_free_reserve_mib < 16 * 1024)
                or training and (self.gpu_budget_mib > 12000
                                 or self.gpu_context_reserve_mib < 1024
                                 or self.gpu_free_reserve_mib < 16 * 1024
                                 or self.max_runtime_seconds <= TRAINING_POSTEXIT_RESERVE_SECONDS
                                 or self.foreign_memory_growth_mib > 64 or self.foreign_utilization_growth_percent > 5
                                 or self.max_initial_gpu_utilization_percent > 10 or self.max_memory_psi_full_avg10 > .5
                                 or self.max_load_per_cpu > .5 or self.max_snapshot_age_seconds > 2)):
            raise ValueError("lab_policy_exceeds_reviewed_scope")

    @property
    def fingerprint(self):
        return fingerprint(asdict(self))


def shared_training_policy(*, shared_authorized_ref, max_runtime_seconds=1800):
    """The narrow default chunk; constructing it never starts any resource."""
    return GuardPolicy(shared_authorized_ref=shared_authorized_ref, mode="shared_training",
        max_runtime_seconds=max_runtime_seconds, lease_ttl_seconds=15, gpu_budget_mib=12000,
        gpu_fraction=.25, gpu_context_reserve_mib=1024, gpu_free_reserve_mib=16 * 1024)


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


def _runtime_hash(path, uid, before, *, monitor=None, private=True):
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
            if monitor is not None:
                monitor()
            digest.update(chunk)
            os.posix_fadvise(stream.fileno(), offset, len(chunk), os.POSIX_FADV_DONTNEED)
            offset += len(chunk)
            time.sleep(len(chunk) / _RUNTIME_HASH_BYTES_PER_SECOND)
            if monitor is not None:
                monitor()
        os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        after = os.fstat(stream.fileno())
    if (_runtime_file_key(after) != _runtime_file_key(opened)
            or _runtime_file_key(_runtime_stat(path, uid, private=private)) != _runtime_file_key(before)):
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


def verify_linux_runtime(registration, *, own_uid, python_sha256, monitor=None):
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
        if monitor is not None:
            monitor()
        directory = pending.pop()
        with os.scandir(directory) as entries:
            for item in entries:
                if monitor is not None:
                    monitor()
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
                if _runtime_hash(path, uid, info, monitor=monitor) != expected["sha256"]:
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
    fit_probe_scope: Literal["dfine_x_fp32_micro1_one_optimizer_step_peak_only"] | None = None
    runtime_registration: LinuxRuntimeRegistration | None = None
    runtime_probe_scope: Literal["private_cuda_runtime_prepost_hash_and_512_matmul"] | None = None
    training_scope: Literal["dfine_x_original_train_shared_chunk_v1"] | None = None
    training_approval_pin: tuple[str, str] | None = None

    def __post_init__(self):
        if (not self.review_ref or self.fit_probe_scope not in (None, FIT_PROBE_SCOPE)
                or self.runtime_probe_scope not in (None, RUNTIME_PROBE_SCOPE)
                or self.training_scope not in (None, TRAINING_SCOPE)
                or (self.training_approval_pin is None) != (self.training_scope is None)
                or self.training_approval_pin is not None and (
                    len(self.training_approval_pin) != 2 or not PurePosixPath(self.training_approval_pin[0]).is_absolute()
                    or not _SHA.fullmatch(self.training_approval_pin[1]))
                or self.runtime_registration is not None and not isinstance(self.runtime_registration, LinuxRuntimeRegistration)
                or Path(self.python_executable).name.casefold() in _FORBIDDEN
                or not Path(self.entrypoint).name.endswith(".py")
                or any(not _SHA.fullmatch(pin) for pin in (self.python_sha256, self.entrypoint_sha256))
                or any(not isinstance(arg, str) or "\x00" in arg or arg.casefold() in _FORBIDDEN
                       or arg.casefold() in {"--gpu-reset", "--reset-gpu", "--reboot"} for arg in self.arguments)):
            raise ValueError("lab_reviewed_command_invalid")

    def verify(self, *, monitor=None):
        for path, expected in ((self.python_executable, self.python_sha256),
                               (self.entrypoint, self.entrypoint_sha256), *self.readonly_file_pins):
            if monitor is None:
                actual = hash_file(_plain(Path(path).resolve())) if Path(path).is_absolute() else None
            else:
                checked = _plain(path)
                private = path != self.python_executable
                before = _runtime_stat(checked, self.runtime_registration.owner_uid, private=private)
                actual = _runtime_hash(checked, self.runtime_registration.owner_uid, before,
                                       monitor=monitor, private=private)
            if not Path(path).is_absolute() or actual != expected:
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
        if self.policy.mode == "shared_training":
            if (self.own_uid != 1015 or self.gpu_uuid is None or not _GPU.fullmatch(self.gpu_uuid)
                    or self.command.training_scope != TRAINING_SCOPE
                    or self.command.entrypoint != TRAINING_ENTRYPOINT
                    or self.command.entrypoint_sha256 != TRAINING_WORKER_SHA256
                    or self.command.runtime_registration is None or not self.command.reviewed_allocator_ref
                    or self.command.training_approval_pin[0] != self.cwd + "/training-approval.json"
                    or dict(self.command.readonly_file_pins).get(self.command.training_approval_pin[0]) != self.command.training_approval_pin[1]):
                raise ValueError("lab_training_scope_unverified")
        elif self.command.training_scope is not None or self.command.training_approval_pin is not None:
            raise ValueError("lab_training_requires_explicit_mode")
        registration = self.command.runtime_registration
        if registration is not None:
            runtime = PurePosixPath(registration.root)
            if (registration.owner_uid != self.own_uid or registration.python_sha256 != self.command.python_sha256
                    or PurePosixPath(self.cwd).is_relative_to(runtime)
                    or runtime.is_relative_to(PurePosixPath(self.cwd))
                    or PurePosixPath(self.command.entrypoint).is_relative_to(runtime)):
                raise ValueError("lab_runtime_parent_registration_mismatch")

    def verify(self, *, monitor=None):
        if self.policy.mode == "shared_training":
            approval = validate_training_approval(self)
            self.command.verify(monitor=monitor)
            return approval
        self.command.verify(monitor=monitor)
        return None

    @property
    def unit(self):
        return "mnc-harness-" + self.job_id + ".service"


def _training_pin(spec, pin):
    if (type(pin) is not dict or set(pin) != {"path", "sha256"}
            or type(pin["path"]) is not str or type(pin["sha256"]) is not str
            or not _SHA.fullmatch(pin["sha256"])):
        raise ValueError("lab_training_artifact_pin_invalid")
    path = PurePosixPath(pin["path"])
    if (not path.is_absolute() or path.as_posix() != pin["path"] or ".." in path.parts
            or not path.is_relative_to(PurePosixPath(spec.approved_root))
            or dict(spec.command.readonly_file_pins).get(pin["path"]) != pin["sha256"]):
        raise ValueError("lab_training_artifact_not_readonly_pinned")
    return pin


def _training_json(spec, pin):
    """Read only a parent-pinned, private, bounded metadata artifact."""
    pin = _training_pin(spec, pin)
    path = _plain(pin["path"])
    base = _plain(spec.approved_root)
    for parent in (path.parent, *path.parent.parents):
        _runtime_stat(parent, spec.own_uid, directory=True)
        if parent == base:
            break
    raw = _runtime_bytes(path, spec.own_uid, limit=2 * MIB, expected_sha256=pin["sha256"])
    return _runtime_json(raw)


def _training_counts(cursor, updates, exposures):
    if (type(cursor) is not dict or set(cursor) != {"epoch", "index"}
            or any(type(v) is not int for v in cursor.values())
            or type(updates) is not int or type(exposures) is not int):
        raise ValueError("lab_training_checkpoint_cursor_invalid")
    epoch, index = cursor["epoch"], cursor["index"]
    if (not 0 <= epoch <= 40 or not 0 <= index < 998 or index % 16 or epoch == 40 and index != 0
            or updates != epoch * 63 + index // 16 or exposures != epoch * 998 + index):
        raise ValueError("lab_training_checkpoint_cursor_invalid")


def _training_cleanup(report, *, job, gpu_uuid, guardian_sha256):
    """Recheck typed actual parent post-exit evidence; no fabricated empty GPU list."""
    audit = report.get("post_exit_audit") or {}
    receipt = audit.get("receipt") or {}
    snapshot = audit.get("snapshot") or {}
    if (report.get("job_id") != job or report.get("cleanup_verified") is not True
            or receipt.get("job_id") != job or receipt.get("gpu_uuid") != gpu_uuid
            or receipt.get("guardian_sha256") != guardian_sha256
            or audit.get("unit_inactive") is not True or audit.get("guardian_identity_absent") is not True
            or audit.get("source_pins_unchanged") is not True or audit.get("proc_scan_complete") is not True
            or audit.get("owned_cwd_processes") != [] or audit.get("cgroup_members") != []
            or snapshot.get("gpu_telemetry_complete") is not True or type(snapshot.get("gpu_processes")) is not list):
        raise ValueError("lab_training_prior_cleanup_unverified")
    identities = [ProcessIdentity(**receipt[name]) for name in ("guardian", "worker")]
    keys = receipt.get("owned_identity_keys")
    if (type(keys) is not list or any(type(row) is not list or len(row) != 3 for row in keys)
            or any(any(type(value) is not int or value <= 0 for value in (identity.pid, identity.start_ticks, identity.pgid))
                or identity.uid != 1015 or identity.cwd != "/tmp/mnc-harness-1015/" + job
                or not identity.cgroup.endswith("/mnc-harness-" + job + ".service")
                or "/user-1015.slice/" not in identity.cgroup or list(identity.key) not in keys for identity in identities)
            or identities[1].pid != identities[1].pgid):
        raise ValueError("lab_training_prior_identity_unverified")
    processes = tuple(GpuProcess(**value) for value in snapshot["gpu_processes"])
    states = tuple(GpuState(**value) for value in snapshot.get("gpus", []))
    observation = ResourceSnapshot(**{**snapshot, "gpus": states, "gpu_processes": processes})
    now = audit.get("observed_monotonic")
    if (type(now) not in (int, float) or not math.isfinite(now)
            or not -.1 <= now - observation.observed_monotonic <= 2
            or not any(state.uuid == gpu_uuid for state in states)
            or not finalize_cleanup(receipt, unit_inactive=True, cgroup_members=[], gpu_processes=processes,
                guardian_identity_absent=True, gpu_telemetry_complete=True)["cleanup_verified"]):
        raise ValueError("lab_training_prior_cleanup_unverified")
    return receipt, audit


def fp32_precision_evidence():
    return {"precision_policy":TRAINING_PRECISION_POLICY,"runtime_precision_override":True,
        "settings_amp_declaration":"fp16","settings_amp_controls_runtime":False,
        "scaler_enabled":False,"autocast_enabled":False,"tf32_allowed":False,"effective_grad_scaler_scale":1.}


def require_fp32_precision(value):
    """A numeric one cannot substitute for false/true precision declarations."""
    if (type(value) is not dict or any(type(value.get(key)) is not type(expected) or value[key] != expected
            for key,expected in fp32_precision_evidence().items())):
        raise ValueError("lab_training_fp32_runtime_precision_evidence_required")


def validate_fit_numeric_evidence(spec, fit_report, fit, binding, *, read_json=None):
    """Bind the FP32 fit's actual finite numeric artifact to its bytes.

    This does not bless diagnostics from failed probes, repair gradients, lower
    the optimizer count, or add an independent success flag to the contract.
    """
    read_json = read_json or _training_json
    fit_job = fit_report["job_id"]
    sha = fit.get("numeric_diagnostics_sha256")
    numeric_pin = {"path":spec.approved_root + "/" + fit_job + "/fit-probe/numeric-diagnostics.json","sha256":sha}
    _training_pin(spec, numeric_pin)
    value = read_json(spec, numeric_pin)
    observed = fit_report.get("post_exit_audit", {}).get("numeric_diagnostics") or {}
    expected = {"schema_version","binding","precision_policy","initial_grad_scaler_scale","automatic_overflow_retries",
        "nonfinite_loss_replacement_used","losses_by_label","loss_totals_by_label","gradient_checks",
        "successful_optimizer_steps","fit_probe_exposures","raw_tensors_saved","phase"} | set(fp32_precision_evidence())
    require_fp32_precision(fit)
    require_fp32_precision(value)
    scale = value.get("initial_grad_scaler_scale")
    gradients = value.get("gradient_checks")
    if (type(value) is not dict or set(value) != expected or type(value.get("schema_version")) is not int or value["schema_version"] != 1
            or value.get("binding") != binding or fit.get("precision_policy") != TRAINING_PRECISION_POLICY
            or value.get("precision_policy") != TRAINING_PRECISION_POLICY or value.get("phase") != "probe_completed"
            or type(value.get("successful_optimizer_steps")) is not int or value["successful_optimizer_steps"] != 1
            or type(value.get("fit_probe_exposures")) is not int or value["fit_probe_exposures"] != 2
            or type(value.get("automatic_overflow_retries")) is not int or value["automatic_overflow_retries"] != 0
            or value.get("nonfinite_loss_replacement_used") is not False or value.get("raw_tensors_saved") is not False
            or type(scale) not in (int,float) or not math.isfinite(scale) or scale != 1
            or observed.get("value") != value or observed.get("sha256") != sha
            or type(observed.get("bytes")) is not int or not 0 < observed["bytes"] <= 256 * 1024
            or value.get("losses_by_label") != fit.get("probe_losses")
            or fit_report.get("post_exit_audit", {}).get("failure_details") is not None
            or type(value.get("loss_totals_by_label")) is not dict or set(value["loss_totals_by_label"]) != {"negative","positive"}
            or type(gradients) is not list or len(gradients) != 3):
        raise ValueError("lab_training_actual_v3_finite_numeric_fit_required")
    for label in ("negative","positive"):
        total = value["loss_totals_by_label"][label]
        if (type(total) is not dict or set(total) != {"finite","value"} or total["finite"] is not True
                or type(total["value"]) not in (int,float) or not math.isfinite(total["value"])
                or not math.isclose(total["value"], sum(value["losses_by_label"][label].values()), rel_tol=1e-5, abs_tol=1e-6)):
            raise ValueError("lab_training_actual_v3_finite_loss_required")
    phases = ("negative_after_fp32_backward","positive_after_fp32_backward","after_disabled_scaler_unscale_before_clip")
    for index,(row,phase) in enumerate(zip(gradients,phases)):
        if (type(row) is not dict or row.get("phase") != phase
                or type(row.get("scale")) not in (int,float) or not math.isfinite(row["scale"])
                or row["scale"] != (scale if index < 2 else 1.)
                or type(row.get("parameter_count_with_gradient")) is not int or row["parameter_count_with_gradient"] <= 0
                or type(row.get("gradient_elements")) is not int or row["gradient_elements"] < row["parameter_count_with_gradient"]
                or any(type(row.get(key)) is not int or row[key] != 0 for key in ("nan_elements","positive_inf_elements","negative_inf_elements"))
                or row.get("all_elements_finite") is not True or row.get("fp64_norm_reductions_finite") is not True
                or any(type(row.get(key)) not in (int,float) or not math.isfinite(row[key]) or row[key] < 0
                       for key in ("finite_absolute_max","l2_norm_fp64"))
                or row.get("nonfinite_parameter_examples") != [] or row.get("nonfinite_parameter_examples_limit") != 16
                or row.get("gradient_values_saved") is not False or row.get("gradients_modified_by_diagnostic") is not False):
            raise ValueError("lab_training_actual_v3_finite_gradient_required")
    if read_json is _training_json:
        actual = _runtime_stat(_plain(numeric_pin["path"]), spec.own_uid)
        if actual.st_size != observed["bytes"] or stat.S_IMODE(actual.st_mode) != 0o600:
            raise ValueError("lab_training_numeric_artifact_size_or_mode_invalid")
    return value


def _load_recovery_contract(spec):
    if any(type(pin) is not str or not _SHA.fullmatch(pin) for pin in
           (RECOVERY_CONTRACT_SHA256, RECOVERY_HELPER_SHA256, RECOVERY_PARENT_SHA256)):
        raise ValueError("lab_training_recovery_source_registration_unavailable")
    path = spec.cwd + "/training-recovery-contract.py"
    _training_pin(spec, {"path": path, "sha256": RECOVERY_CONTRACT_SHA256})
    raw = _runtime_bytes(_plain(path), spec.own_uid, limit=256 * 1024,
                         expected_sha256=RECOVERY_CONTRACT_SHA256)
    loader = importlib.util.spec_from_file_location("_owned_training_recovery_contract", path)
    module = importlib.util.module_from_spec(loader)
    sys.modules[loader.name] = module
    exec(compile(raw, path, "exec"), module.__dict__)
    return module


def validate_recovered_predecessor(spec, approval, *, read_json):
    """Explicit recovery proof, never a relabelled normal paused predecessor."""
    contract = _load_recovery_contract(spec)
    pin = approval["prior_chunk_report"]
    if pin is None or approval["resume_checkpoint"] is None:
        raise ValueError("lab_training_recovery_predecessor_missing")
    _training_pin(spec, pin)
    value = read_json(spec, pin)
    fields = {"schema_version", "purpose", "original_job_id", "training_run_id", "chunk_index",
              "expected_binding", "runtime_registration", "durable_checkpoint", "original_report",
              "metadata_audit", "cpu_parent_report", "cpu_recovery_receipt", "source_contract"}
    if (type(value) is not dict or set(value) != fields or type(value.get("schema_version")) is not int
            or value["schema_version"] != 1 or value.get("purpose") != RECOVERY_PREDECESSOR_PURPOSE
            or value.get("original_job_id") != RECOVERY_ORIGINAL_JOB or value.get("training_run_id") != RECOVERY_RUN_ID
            or type(value.get("chunk_index")) is not int or value["chunk_index"] != 0
            or approval["training_run_id"] != RECOVERY_RUN_ID or approval["chunk_index"] != 1
            or value.get("expected_binding") != approval["binding"]
            or value.get("runtime_registration") != approval["runtime_registration"]
            or value.get("source_contract") != {"path": spec.cwd + "/training-recovery-contract.py", "sha256": RECOVERY_CONTRACT_SHA256}
            or value.get("original_report") != {"path": spec.cwd + "/original-pressure-stopped-report.json", "sha256": RECOVERY_ORIGINAL_REPORT_SHA256}
            or value.get("metadata_audit") != {"path": spec.cwd + "/original-training-metadata-audit.json", "sha256": RECOVERY_METADATA_AUDIT_SHA256}
            or value.get("cpu_parent_report", {}).get("path") != spec.cwd + "/protected-cpu-recovery-report.json"):
        raise ValueError("lab_training_recovery_predecessor_binding_invalid")
    docs = {}
    for name in ("original_report", "metadata_audit", "cpu_parent_report", "cpu_recovery_receipt"):
        _training_pin(spec, value[name])
        docs[name] = read_json(spec, value[name])
    original, metadata = docs["original_report"], docs["metadata_audit"]
    if (original.get("job_id") != RECOVERY_ORIGINAL_JOB or original.get("training_run_id") != RECOVERY_RUN_ID
            or original.get("state") != "not_verified" or original.get("cleanup_verified") is not None
            or original.get("chunk_index") != 0 or original.get("expected_binding") != approval["binding"]
            or original.get("runtime_registration") != approval["runtime_registration"]
            or original.get("spec", {}).get("guardian_sha256") != RECOVERY_ORIGINAL_GUARD_SHA256
            or original.get("spec", {}).get("gpu_uuid") != spec.gpu_uuid
            or metadata.get("original_report_sha256") != RECOVERY_ORIGINAL_REPORT_SHA256
            or metadata.get("original_cleanup_verified") is not None or metadata.get("original_report_modified") is not False
            or metadata.get("ledger_modified") is not False or metadata.get("external_cleanup_verified") is not True):
        raise ValueError("lab_training_original_failure_must_remain_preserved")
    recovered = contract.validate_cpu_report(docs["cpu_parent_report"], guard=sys.modules[__name__],
        expected_helper_sha256=RECOVERY_HELPER_SHA256, expected_contract_sha256=RECOVERY_CONTRACT_SHA256,
        expected_parent_sha256=RECOVERY_PARENT_SHA256)
    if (recovered != docs["cpu_recovery_receipt"] or recovered.get("original_job_id") != RECOVERY_ORIGINAL_JOB
            or recovered.get("training_run_id") != RECOVERY_RUN_ID
            or recovered.get("original_report_sha256") != RECOVERY_ORIGINAL_REPORT_SHA256
            or recovered.get("metadata_audit_sha256") != RECOVERY_METADATA_AUDIT_SHA256
            or recovered.get("runtime_registration") != approval["runtime_registration"]):
        raise ValueError("lab_training_actual_protected_cpu_recovery_required")
    checkpoint = recovered.get("checkpoint") or {}
    sidecar = checkpoint.get("sidecar_value") or {}
    resume = approval["resume_checkpoint"]
    expected_path = spec.approved_root + "/" + RECOVERY_ORIGINAL_JOB + "/training/latest.pth"
    expected_pin = {"path": expected_path, "sha256": RECOVERY_CHECKPOINT_SHA256,
                    "receipt": {"path": str(PurePosixPath(expected_path).with_suffix(".receipt.json")), "sha256": RECOVERY_SIDECAR_SHA256}}
    if (resume != expected_pin or any(checkpoint.get(k) != expected_pin[k] for k in ("path", "sha256", "receipt"))
            or sidecar.get("binding") != approval["binding"] or sidecar.get("settings_sha256") != approval["binding"]["settings_sha256"]
            or sidecar.get("sha256") != RECOVERY_CHECKPOINT_SHA256 or sidecar.get("purpose") != "training"
            or sidecar.get("cursor") != {"epoch": 0, "index": 800} or sidecar.get("updates") != 50
            or sidecar.get("committed_exposures") != 800 or sidecar.get("gradients_pending") is not False):
        raise ValueError("lab_training_recovery_exact_verified_50_updates_required")
    require_fp32_precision(sidecar)
    _training_counts(sidecar.get("cursor"), sidecar.get("updates"), sidecar.get("committed_exposures"))
    durable = {"path": expected_path, "sha256": RECOVERY_CHECKPOINT_SHA256, "bytes": checkpoint.get("bytes"),
        "receipt": expected_pin["receipt"], **{k: sidecar[k] for k in ("binding", "settings_sha256", "cursor", "updates", "committed_exposures", "purpose", "gradients_pending")},
        **fp32_precision_evidence()}
    if value["durable_checkpoint"] != durable:
        raise ValueError("lab_training_recovery_durable_metadata_changed")
    _training_pin(spec, {k: resume[k] for k in ("path", "sha256")})
    _training_pin(spec, resume["receipt"])
    if read_json(spec, resume["receipt"]) != sidecar:
        raise ValueError("lab_training_recovery_actual_sidecar_changed")
    if read_json is _training_json:
        actual = _runtime_stat(_plain(expected_path), spec.own_uid)
        if actual.st_size != checkpoint["bytes"] or not 0 < actual.st_size <= 2 * GIB or stat.S_IMODE(actual.st_mode) != 0o600:
            raise ValueError("lab_training_recovery_actual_checkpoint_changed")
    return resume


def validate_training_approval(spec, *, read_json=None):
    """Strict reviewed training command/evidence admission. Never starts a model.

    read_json is an explicit pure-test seam. Production JobSpec.verify always
    calls the private owner/mode/FD/hash-checking default reader.
    """
    if spec.policy.mode != "shared_training":
        raise ValueError("lab_training_explicit_mode_required")
    if type(TRAINING_FIT_CLIENT_SHA256) is not str or not _SHA.fullmatch(TRAINING_FIT_CLIENT_SHA256):
        raise ValueError("lab_training_fit_parent_registration_unavailable")
    read_json = read_json or _training_json
    pair = spec.command.training_approval_pin
    approval_pin = {"path": pair[0], "sha256": pair[1]}
    _training_pin(spec, approval_pin)
    value = read_json(spec, approval_pin)
    fields = {"schema_version", "purpose", "approved_by", "training_run_id", "chunk_index", "job_id", "gpu_uuid",
        "binding", "runtime_registration", "policy_sha256", "assets", "train_manifest", "settings",
        "fit_parent_report", "fit_receipt", "training_mode", "resume_checkpoint", "prior_chunk_report"}
    if (type(value) is not dict or set(value) != fields or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or value["purpose"] != TRAINING_SCOPE or value["approved_by"] != TRAINING_APPROVER
            or type(value["training_run_id"]) is not str or str(UUID(value["training_run_id"])) != value["training_run_id"]
            or type(value["chunk_index"]) is not int or value["chunk_index"] < 0 or value["job_id"] != spec.job_id
            or value["gpu_uuid"] != spec.gpu_uuid or value["policy_sha256"] != spec.policy.fingerprint
            or value["runtime_registration"] != asdict(spec.command.runtime_registration)
            or len(dict(spec.command.readonly_file_pins)) != len(spec.command.readonly_file_pins)):
        raise ValueError("lab_training_parent_approval_invalid")
    binding = value["binding"]
    if (type(binding) is not dict or set(binding) != _TRAIN_BINDING_KEYS or binding["source_commit"] != _TRAIN_SOURCE
            or any(type(v) is not str or not _SHA.fullmatch(v) for k, v in binding.items() if k != "source_commit")
            or binding["coco_initial_sha256"] != _TRAIN_COCO or binding["train_member_fingerprint"] != _TRAIN_MEMBERS
            or binding["source_manifest_sha256"] != _TRAIN_SOURCE_MANIFEST or binding["contract_sha256"] != _TRAIN_CONTRACT):
        raise ValueError("lab_training_original_binding_required")
    for name in ("assets", "train_manifest", "settings", "fit_parent_report", "fit_receipt"):
        _training_pin(spec, value[name])
    assets, manifest, settings = [read_json(spec, value[name]) for name in ("assets", "train_manifest", "settings")]
    asset_root = PurePosixPath(TRAINING_INPUT_ROOT)
    samples = manifest.get("samples")
    if (spec.command.entrypoint != TRAINING_ENTRYPOINT or value["assets"]["path"] != TRAINING_ASSETS_PATH
            or value["assets"]["sha256"] != TRAINING_ASSETS_SHA256
            or value["settings"]["path"] != TRAINING_SETTINGS_PATH
            or value["train_manifest"]["path"] != TRAINING_MANIFEST_PATH
            or assets.get("source_tree_fingerprint") != binding["source_tree_fingerprint"]
            or type(assets.get("schema_version")) is not int or assets["schema_version"] != 1
            or assets.get("weights_sha256") != _TRAIN_COCO or assets.get("source_root") != str(asset_root / "source")
            or assets.get("weights_path") != str(asset_root / "weights/dfine_x_coco.pth")
            or fingerprint(assets.get("runtime_pins")) != binding["runtime_pins_fingerprint"]
            or assets.get("runtime_pins") != [
                {"path":TRAINING_ENTRYPOINT,"sha256":TRAINING_WORKER_SHA256},
                {"path":TRAINING_CORRECTION_ROOT + "/code/mnc_harness/dfine_training.py","sha256":TRAINING_PURE_WORKER_SHA256}]
            or value["train_manifest"]["path"] != str(asset_root / "train/train-manifest.json")
            or manifest.get("role") != "TRAIN" or type(manifest.get("schema_version")) is not int or manifest["schema_version"] != 1
            or manifest.get("dataset_id") != "solidair_surface_original_train_v1"
            or manifest.get("contract_sha256") != _TRAIN_CONTRACT or manifest.get("source_manifest_sha256") != _TRAIN_SOURCE_MANIFEST
            or manifest.get("member_fingerprint") != _TRAIN_MEMBERS
            or manifest.get("expected_counts") != {"samples": 542, "positive": 43, "negative": 499, "boxes": 56}
            or type(samples) is not list or len(samples) != 542
            or fingerprint([{k: v for k, v in row.items() if k != "image_path"} for row in sorted(samples, key=lambda row: row["sample_id"])]) != _TRAIN_MEMBERS
            or any(row.get("original_split") != "train" or row.get("effective_role") != "TRAIN"
                   or row.get("image_path") != str(asset_root / ("train/inputs/" + row["sample_id"] + ".image")) for row in samples)
            or settings.get("amp") != "fp16"
            or fingerprint(settings) != binding["settings_sha256"]):
        raise ValueError("lab_training_train_only_inputs_changed")
    for runtime_pin in assets["runtime_pins"]:
        _training_pin(spec, runtime_pin)
    fit_report = read_json(spec, value["fit_parent_report"])
    fit_spec = fit_report.get("spec") or {}
    fit_job = fit_report.get("job_id")
    if type(fit_job) is not str or str(UUID(fit_job)) != fit_job:
        raise ValueError("lab_training_actual_fit_required")
    fit_guard, fit_audit = _training_cleanup(fit_report, job=fit_job, gpu_uuid=spec.gpu_uuid, guardian_sha256=FIT_GUARD_SHA256)
    fit = read_json(spec, value["fit_receipt"])
    expected_fit_path = str(PurePosixPath(spec.approved_root) / fit_job / "fit-probe/fit-probe-receipt.json")
    expected_fit_args = ("fit-probe", "--assets", value["assets"]["path"], "--train-manifest", value["train_manifest"]["path"],
        "--settings", value["settings"]["path"], "--device", "cuda", "--output", str(PurePosixPath(spec.approved_root) / fit_job / "fit-probe"))
    fit_command = fit_spec.get("command") or {}
    fit_policy = GuardPolicy(**fit_spec["policy"])
    observed_fit = fit_audit.get("fit_receipt") or {}
    losses = fit.get("probe_losses")
    if (fit_report.get("state") != "fit_probe_and_cleanup_verified" or fit_report.get("exit_code") != 0
            or fit_report.get("fit_probe_verified") is not True or fit_report.get("model_loaded") is not True or fit_report.get("gpu_used") is not True
            or fit_guard.get("state") != "worker_succeeded" or fit_spec.get("job_id") != fit_job
            or fit_spec.get("approved_root") != spec.approved_root or fit_spec.get("cwd") != spec.approved_root + "/" + fit_job
            or fit_spec.get("gpu_uuid") != spec.gpu_uuid or fit_spec.get("own_uid") != spec.own_uid
            or fit_policy.mode != "shared_fit_probe" or fit_policy.gpu_budget_mib > spec.policy.gpu_budget_mib
            or fit_policy.gpu_fraction > .25 or fit_policy.gpu_context_reserve_mib < 1024
            or fit_guard.get("policy_sha256") != fit_policy.fingerprint
            or fit_command.get("entrypoint") != spec.command.entrypoint or fit_command.get("entrypoint_sha256") != TRAINING_WORKER_SHA256
            or fit_command.get("python_executable") != spec.command.python_executable
            or fit_command.get("python_sha256") != spec.command.python_sha256
            or tuple(fit_command.get("arguments", [])) != expected_fit_args or fit_command.get("fit_probe_scope") != FIT_PROBE_SCOPE
            or fit_command.get("runtime_registration") != value["runtime_registration"]
            or value["fit_receipt"]["path"] != expected_fit_path or observed_fit.get("sha256") != value["fit_receipt"]["sha256"]
            or observed_fit.get("value") != fit or fit.get("binding") != binding or fit_report.get("expected_binding") != binding
            or fit.get("fit_passed") is not True or fit.get("training_completed") is not False
            or fit.get("optimizer_step") is not True or fit.get("checkpoint_roundtrip") is not True
            or fit.get("probe_weights_must_not_initialize_full_training") is not True or fit.get("fit_probe_scope") != FIT_PROBE_SCOPE
            or type(losses) is not dict or set(losses) != {"positive", "negative"}
            or any(type(row) is not dict or not row or any(type(v) not in (int, float) or not math.isfinite(v) for v in row.values()) for row in losses.values())
            or type(fit.get("peak_allocated_bytes")) is not int or type(fit.get("peak_reserved_bytes")) is not int
            or not 0 < fit["peak_allocated_bytes"] <= fit["peak_reserved_bytes"] <= spec.policy.gpu_budget_mib * MIB):
        raise ValueError("lab_training_actual_fit_required")
    runtime = fit_audit.get("runtime_receipt") or {}
    allocator = fit_audit.get("allocator_receipt") or {}
    checkpoint_record = fit_audit.get("checkpoint_receipt") or {}
    checkpoint = checkpoint_record.get("value") or {}
    readback = fit_audit.get("checkpoint_readback") or {}
    bounded = fit_audit.get("bounded_owned_checkpoint_readback") or {}
    checkpoint_path = str(PurePosixPath(spec.approved_root) / fit_job / "fit-probe/probe-roundtrip.pth")
    checkpoint_pin = {"path": checkpoint_path, "sha256": readback.get("sha256")}
    sidecar_pin = {"path": str(PurePosixPath(checkpoint_path).with_suffix(".receipt.json")), "sha256": checkpoint_record.get("sha256")}
    _training_pin(spec, checkpoint_pin)
    _training_pin(spec, sidecar_pin)
    retained_sidecar = read_json(spec, sidecar_pin)
    require_fp32_precision(checkpoint)
    environment = fit.get("environment") or {}
    worker_identity = fit_guard["worker"]
    if (runtime.get("state") != "completed_runtime_reverified" or runtime.get("tree_reverified_after_entrypoint") is not True
            or runtime.get("registration") != value["runtime_registration"] or allocator.get("gpu_uuid") != spec.gpu_uuid
            or allocator.get("fit_probe_scope") != FIT_PROBE_SCOPE or allocator.get("runtime_registration") != value["runtime_registration"]
            or allocator.get("backend") != "pytorch_caching_allocator" or allocator.get("hard_gpu_isolation") is not False
            or type(allocator.get("allocator_budget_bytes")) is not int
            or allocator["allocator_budget_bytes"] != fit_policy.gpu_budget_mib * MIB
            or type(allocator.get("fraction")) not in (int, float) or not math.isfinite(allocator["fraction"])
            or not 0 < allocator["fraction"] <= .25
            or fingerprint(fit.get("settings")) != binding["settings_sha256"] or fingerprint(fit.get("contract")) != binding["contract_sha256"]
            or type(fit.get("runtime_environment_fingerprint")) is not str or not _SHA.fullmatch(fit["runtime_environment_fingerprint"])
            or any(environment.get(key) != worker_identity[key] for key in ("uid", "pid", "pgid", "cwd", "cgroup"))
            or environment.get("gpu_uuid") != spec.gpu_uuid or type(environment.get("cpu_affinity")) is not list
            or not 0 < len(environment["cpu_affinity"]) <= 4 or len(set(environment["cpu_affinity"])) != len(environment["cpu_affinity"])
            or any(type(core) is not int or core < 0 for core in environment["cpu_affinity"])
            or type(environment.get("host_memory_max_bytes")) is not int or not 0 < environment["host_memory_max_bytes"] <= 8 * GIB
            or type(environment.get("host_swap_max_bytes")) is not int or environment["host_swap_max_bytes"] != 0
            or not any(PurePosixPath(path.replace("\\", "/")).name == TRAINING_FIT_CLIENT_FILENAME and sha == TRAINING_FIT_CLIENT_SHA256
                       for path, sha in fit_report.get("source_pins", {}).items())
            or checkpoint != retained_sidecar or checkpoint.get("binding") != binding
            or checkpoint.get("settings_sha256") != binding["settings_sha256"] or checkpoint.get("purpose") != "fit_probe_discarded"
            or type(checkpoint.get("updates")) is not int or checkpoint["updates"] != 1
            or type(checkpoint.get("committed_exposures")) is not int or checkpoint["committed_exposures"] != 2
            or checkpoint.get("cursor") != {"epoch": 0, "index": 0} or checkpoint.get("gradients_pending") is not False
            or readback.get("path") != checkpoint_path or readback.get("sha256") != checkpoint.get("sha256")
            or readback.get("sha256") != fit.get("checkpoint_sha256") or type(readback.get("bytes")) is not int
            or not 0 < readback["bytes"] <= GIB or readback.get("deserialized") is not False
            or readback.get("io_priority_idle_verified") is not True
            or bounded.get("own_unit_inactive_required") is not True or bounded.get("execution_inside_cpu_guarded_unit") is not False
            or bounded.get("source_pins_unchanged") is not True
            or type(bounded.get("observed_host_pressure_max_gap_seconds")) not in (int, float)
            or not math.isfinite(bounded["observed_host_pressure_max_gap_seconds"])
            or not 0 <= bounded["observed_host_pressure_max_gap_seconds"] <= 2):
        raise ValueError("lab_training_fit_runtime_unverified")
    if read_json is _training_json:
        checkpoint_stat = _runtime_stat(_plain(checkpoint_path), spec.own_uid)
        if checkpoint_stat.st_size != readback["bytes"] or stat.S_IMODE(checkpoint_stat.st_mode) != 0o600:
            raise ValueError("lab_training_fit_checkpoint_size_or_mode_invalid")
    validate_fit_numeric_evidence(spec, fit_report, fit, binding, read_json=read_json)
    args = ("train", "--assets", value["assets"]["path"], "--train-manifest", value["train_manifest"]["path"],
        "--settings", value["settings"]["path"], "--device", "cuda", "--output", spec.cwd + "/training",
        "--fit-receipt", value["fit_receipt"]["path"], "--fit-receipt-sha256", value["fit_receipt"]["sha256"])
    if value["training_mode"] == "fresh_coco":
        if value["chunk_index"] != 0 or value["resume_checkpoint"] is not None or value["prior_chunk_report"] is not None:
            raise ValueError("lab_training_fresh_lineage_invalid")
    elif value["training_mode"] == "resume_training_checkpoint":
        if value["chunk_index"] == 0 or value["resume_checkpoint"] is None or value["prior_chunk_report"] is None:
            raise ValueError("lab_training_resume_lineage_missing")
        resume = value["resume_checkpoint"]
        if type(resume) is not dict or set(resume) != {"path", "sha256", "receipt"}:
            raise ValueError("lab_training_resume_pin_invalid")
        _training_pin(spec, {k: resume[k] for k in ("path", "sha256")})
        _training_pin(spec, resume["receipt"])
        _training_pin(spec, value["prior_chunk_report"])
        sidecar = read_json(spec, resume["receipt"])
        require_fp32_precision(sidecar)
        prior = read_json(spec, value["prior_chunk_report"])
        prior_job = prior.get("job_id")
        prior_spec = prior.get("spec") or {}
        prior_guard_sha = prior_spec.get("guardian_sha256")
        if (type(prior_job) is not str or str(UUID(prior_job)) != prior_job or prior_job == spec.job_id
                or prior_guard_sha != spec.guardian_sha256 or prior_spec.get("gpu_uuid") != spec.gpu_uuid
                or prior_spec.get("own_uid") != spec.own_uid):
            raise ValueError("lab_training_prior_chunk_binding_invalid")
        prior_guard, prior_audit = _training_cleanup(prior, job=prior_job, gpu_uuid=spec.gpu_uuid, guardian_sha256=prior_guard_sha)
        durable = prior.get("durable_checkpoint") or {}
        post = prior_audit.get("guardian_runtime_postexit") or {}
        post_pin = prior_guard.get("training_runtime_postexit") or {}
        _training_pin(spec, post_pin)
        retained_post = read_json(spec, post_pin)
        expected_resume = str(PurePosixPath(spec.approved_root) / prior_job / "training/latest.pth")
        if (prior.get("state") != "training_chunk_paused_and_cleanup_verified" or prior.get("training_run_id") != value["training_run_id"]
                or type(prior.get("chunk_index")) is not int or prior["chunk_index"] + 1 != value["chunk_index"]
                or prior.get("expected_binding") != binding or prior_guard.get("training_scope") != TRAINING_SCOPE
                or prior_guard.get("training_runtime_postexit_verified") is not True
                or post.get("state") != "training_runtime_postexit_verified" or post.get("registration") != value["runtime_registration"]
                or post.get("job_id") != prior_job or post.get("gpu_work_continued") is not False
                or post_pin["path"] != str(PurePosixPath(spec.approved_root) / prior_job / "guardian-runtime-postexit.json")
                or prior_audit.get("guardian_runtime_postexit_sha256") != post_pin["sha256"] or retained_post != post
                or post.get("guardian_sha256") != spec.guardian_sha256 or type(post.get("monitor_checks")) is not int
                or post["monitor_checks"] <= 0 or type(post.get("observed_max_monitor_gap_seconds")) not in (int, float)
                or not math.isfinite(post["observed_max_monitor_gap_seconds"])
                or not 0 <= post["observed_max_monitor_gap_seconds"] <= TRAINING_MAX_AUDIT_GAP_SECONDS
                or resume["path"] != expected_resume or resume["receipt"]["path"] != str(PurePosixPath(expected_resume).with_suffix(".receipt.json"))
                or sidecar.get("purpose") != "training" or sidecar.get("binding") != binding or sidecar.get("settings_sha256") != binding["settings_sha256"]
                or sidecar.get("sha256") != resume["sha256"] or sidecar.get("gradients_pending") is not False
                or any(durable.get(k) != resume[k] for k in ("path", "sha256", "receipt"))
                or any(durable.get(k) != sidecar.get(k) for k in ("binding", "settings_sha256", "cursor", "updates", "committed_exposures"))):
            raise ValueError("lab_training_verified_durable_resume_required")
        _training_counts(sidecar.get("cursor"), sidecar.get("updates"), sidecar.get("committed_exposures"))
        if read_json is _training_json:
            checkpoint_stat = _runtime_stat(_plain(resume["path"]), spec.own_uid)
            if not 0 < checkpoint_stat.st_size <= 2 * GIB or stat.S_IMODE(checkpoint_stat.st_mode) != 0o600:
                raise ValueError("lab_training_resume_checkpoint_size_or_mode_invalid")
        initial = prior.get("initial_resume")
        start_updates = 0 if initial is None else initial.get("updates")
        if type(start_updates) is not int or sidecar["updates"] <= start_updates:
            raise ValueError("lab_training_no_durable_progress_retry_forbidden")
        if sidecar["cursor"]["epoch"] >= 40:
            raise ValueError("lab_training_already_completed")
        args += ("--resume", resume["path"], "--resume-sha256", resume["sha256"])
    elif value["training_mode"] == "resume_recovered_training_checkpoint":
        resume = validate_recovered_predecessor(spec, value, read_json=read_json)
        args += ("--resume", resume["path"], "--resume-sha256", resume["sha256"])
    else:
        raise ValueError("lab_training_mode_invalid")
    if spec.command.arguments != args:
        raise ValueError("lab_training_exact_worker_arguments_required")
    return value


def training_claim_key(approval):
    """Changing GPU or run UUID cannot bypass this experiment's active claim."""
    return fingerprint({"scope": TRAINING_SCOPE, "binding": approval["binding"],
                        "runtime_registration": approval["runtime_registration"]})


def _training_ledger_directory(spec, approval):
    root = _plain(spec.approved_root)
    for path in (root, root / ".training-claims", root / ".training-claims" / training_claim_key(approval)):
        path.mkdir(mode=0o700, exist_ok=True)
        _runtime_stat(path, spec.own_uid, directory=True)
    return root / ".training-claims" / training_claim_key(approval)


def _read_claim(path, uid):
    _runtime_stat(path, uid)
    return _runtime_json(_runtime_bytes(path, uid, limit=65536, expected_sha256=hash_file(path)))


def _training_claim_successor(previous, approval):
    if previous is None:
        if approval["chunk_index"] != 0 or approval["training_mode"] != "fresh_coco":
            raise ValueError("lab_training_claim_lineage_missing")
    else:
        resume = approval["resume_checkpoint"]
        previous_job = PurePosixPath(resume["path"]).parents[1].name if resume else None
        if (approval["training_mode"] not in ("resume_training_checkpoint", "resume_recovered_training_checkpoint")
                or previous.get("scope") != TRAINING_SCOPE or previous.get("claim_key") != training_claim_key(approval)
                or previous.get("training_run_id") != approval["training_run_id"]
                or previous.get("job_id") != previous_job or type(previous.get("chunk_index")) is not int
                or previous["chunk_index"] + 1 != approval["chunk_index"]):
            raise ValueError("lab_training_duplicate_or_unknown_prior_claim")


def claim_training_chunk(spec, approval, *, identity_reader=None):
    """Exclusive persistent claim, before a child or CUDA context can start.

    A crash leaves a hold. The guardian never erases earlier attempts, and the
    next claim requires a verified clean, advancing durable predecessor.
    """
    identity = (identity_reader or read_identity)(os.getpid())
    if (identity.uid != spec.own_uid or identity.cwd != spec.cwd
            or not identity.cgroup.endswith("/" + spec.unit)):
        raise ValueError("lab_training_claim_owner_unverified")
    folder = _training_ledger_directory(spec, approval)
    lock = folder / "reservation.lock"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(lock, flags, 0o600)
    except FileExistsError:
        raise ValueError("lab_training_reservation_or_crash_hold") from None
    locked = os.fstat(descriptor)
    try:
        os.write(descriptor, canonical({"guardian": asdict(identity), "job_id": spec.job_id}).encode())
        os.fsync(descriptor)
        active = folder / "active.json"
        previous = _read_claim(active, spec.own_uid) if active.exists() else None
        _training_claim_successor(previous, approval)
        record = {"schema_version": 1, "scope": TRAINING_SCOPE, "claim_key": training_claim_key(approval),
            "training_run_id": approval["training_run_id"], "chunk_index": approval["chunk_index"], "job_id": spec.job_id,
            "approval_sha256": spec.command.training_approval_pin[1], "guardian": asdict(identity),
            "prior_chunk_report": approval["prior_chunk_report"], "state": "reserved_pending_external_cleanup"}
        claim = folder / ("chunk-%06d-%s.json" % (approval["chunk_index"], spec.job_id))
        with claim.open("x", encoding="utf-8") as stream:
            stream.write(canonical(record)); stream.flush(); os.fsync(stream.fileno())
        _save(active, record)
        return {"path": str(claim), "sha256": hash_file(claim), "claim_key": record["claim_key"]}
    finally:
        os.close(descriptor)
        current = lock.lstat()
        if (current.st_dev, current.st_ino) != (locked.st_dev, locked.st_ino):
            raise ValueError("lab_training_reservation_identity_changed")
        lock.unlink()


def require_training_claim(spec):
    approval = validate_training_approval(spec)
    record = _read_claim(_training_ledger_directory(spec, approval) / "active.json", spec.own_uid)
    if (record.get("job_id") != spec.job_id or record.get("approval_sha256") != spec.command.training_approval_pin[1]
            or record.get("claim_key") != training_claim_key(approval)
            or record.get("training_run_id") != approval["training_run_id"] or record.get("chunk_index") != approval["chunk_index"]):
        raise ValueError("lab_training_owned_claim_missing")


def _lease_message():
    return os.read(sys.stdin.fileno(), 256) if select.select([sys.stdin.buffer], [], [], 0)[0] else None


class TrainingAuditMonitor:
    """Guard CPU hashing after GPU exit, without an orphan watcher/thread.

    Callback seams exist for deterministic pure tests. Production supplies the
    same actual cgroup/NVML readers used for live admission, plus owned stdin.
    """
    def __init__(self, spec, *, baseline, control_reader, snapshot_reader, deadline,
                 owned_identities=(), last_lease=None, lease_buffer=b"", lease_reader=None,
                 clock=time.monotonic, guardian_pid=None):
        self.spec, self.baseline = spec, baseline
        self.controls, self.resources = control_reader, snapshot_reader
        self.deadline, self.owned = deadline, owned_identities
        self.clock, self.lease_reader = clock, lease_reader or _lease_message
        self.guardian_pid = os.getpid() if guardian_pid is None else guardian_pid
        self.last_lease = clock() if last_lease is None else last_lease
        self.lease_buffer = lease_buffer
        self.last_check = None
        self.max_gap = 0.
        self.check_count = 0

    def __call__(self):
        now = self.clock()
        if now > self.deadline:
            raise ValueError("lab_training_audit_deadline")
        if self.last_check is not None and now - self.last_check < self.spec.policy.poll_seconds:
            return
        if self.last_check is not None:
            self.max_gap = max(self.max_gap, now - self.last_check)
            if self.max_gap > TRAINING_MAX_AUDIT_GAP_SECONDS:
                raise ValueError("lab_training_audit_monitor_stale")
        self.last_check = now
        self.check_count += 1
        message = self.lease_reader()
        if message is not None:
            if not message:
                raise ValueError("lab_training_audit_lease_eof")
            self.lease_buffer += message
            tokens = self.lease_buffer.split(b"\n"); self.lease_buffer = tokens.pop()
            if len(self.lease_buffer) > 64 or any(token != b"lease" for token in tokens):
                raise ValueError("lab_training_audit_lease_invalid")
            if tokens:
                self.last_lease = now
        if now - self.last_lease > self.spec.policy.lease_ttl_seconds:
            raise ValueError("lab_training_audit_lease_expired")
        control = self.controls(self.spec)
        problems = _control_reasons(control, self.spec.policy, now=now, expected_unit=self.spec.unit,
            expected_main_pid=self.guardian_pid)
        if control.members != (self.guardian_pid,):
            problems.append("training_audit_worker_still_present")
        problems.extend(pressure_reasons(self.baseline, self.resources(), self.spec.policy,
            gpu_uuid=self.spec.gpu_uuid, owned_identities=self.owned, now=self.clock()))
        if problems:
            raise ValueError("lab_training_audit_resource_or_kernel_pressure")

    def evidence(self):
        return {"monitor_checks": self.check_count, "observed_max_monitor_gap_seconds": self.max_gap,
                "deadline_monotonic": self.deadline}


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


def read_cgroup_evidence(spec, *, cgroup_root=Path("/sys/fs/cgroup"), proc_root=Path("/proc")):
    identity = read_identity(os.getpid(), proc_root=proc_root)
    path = _plain(Path(cgroup_root) / identity.cgroup.lstrip("/"))
    if not identity.cgroup.endswith("/" + spec.unit):
        raise ValueError("lab_guardian_outside_owned_unit")
    names = ("cpu.max", "memory.max", "memory.swap.max", "memory.oom.group", "cgroup.procs")
    raw = {name: (path / name).read_text().strip() if (path / name).is_file() else None for name in names}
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
    for pid in members:
        member = read_identity(pid, proc_root=proc_root)
        if member.uid != spec.own_uid or member.cgroup != identity.cgroup:
            raise ValueError("lab_cgroup_member_owner_changed")
    affinities = tuple((pid, tuple(sorted(os.sched_getaffinity(pid)))) for pid in members)
    nice_values = tuple((pid, os.getpriority(os.PRIO_PROCESS, pid)) for pid in members)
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
                           cpu_enforcement="cgroup_cpu_quota" if quota and quota != "max" else "kernel_affinity_reviewed_code",
                           observed_monotonic=time.monotonic(), readback_sha256=fingerprint(payload))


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
    if command.get("training_approval_pin") is not None:
        command["training_approval_pin"] = tuple(command["training_approval_pin"])
    if command.get("runtime_registration") is not None:
        command["runtime_registration"] = LinuxRuntimeRegistration(**command["runtime_registration"])
    return JobSpec(**{**value, "policy": GuardPolicy(**value["policy"])}, command=ReviewedCommand(**command))


def _worker_gate(spec_path):
    spec = _load_spec(spec_path)
    if (os.getuid() != spec.own_uid or hash_file(__file__) != spec.guardian_sha256
            or Path(__file__).absolute() != Path(spec.guardian_path)):
        raise ValueError("lab_worker_identity_invalid")
    if spec.policy.mode == "shared_training":
        # The guardian already streamed every pin before spawning us. Avoid a
        # second multi-GiB hash before its worker-ready monitoring handshake;
        # the reviewed worker rechecks assets/checkpoint after worker-go, while
        # the guardian actively samples all resources. Final pins are streamed
        # again in the guardian after worker exit.
        validate_training_approval(spec)
        require_training_claim(spec)
    else:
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
                "gpu_uuid": spec.gpu_uuid, "hard_gpu_isolation": False,
                **({"training_scope": spec.command.training_scope} if spec.policy.mode == "shared_training" else {})})
        sys.argv = [spec.command.entrypoint, *spec.command.arguments]
        try:
            runpy.run_path(spec.command.entrypoint, run_name="__main__")
        except SystemExit as error:
            if error.code not in (None, 0):
                raise
        if registration:
            if spec.gpu_uuid:
                runtime_receipt = _registered_torch_evidence(torch, registration, runtime_receipt)
            if spec.policy.mode == "shared_training":
                # End the worker/CUDA context before the authoritative full
                # post-scan. The guardian keeps kernel/lease/pressure checks
                # running during that CPU-only scan in the reserved window.
                runtime_receipt.update(state="training_worker_complete_pending_guardian_postexit",
                    tree_reverified_after_entrypoint=False, postexit_verification_owner="guardian")
                _save(runtime_path, runtime_receipt)
                return 0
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


def run_guardian(spec_path, *, snapshot_reader=None, control_reader=read_cgroup_evidence):
    """Linux/systemd-only explicit entry point. stdin is the SSH lease pipe.

    No background watcher survives this process. Final self/unit disappearance
    must be audited by the SSH caller with ``finalize_cleanup`` after exit.
    """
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
    guard_started = time.monotonic()
    if spec.policy.mode != "shared_training":
        spec.command.verify()
    # Apply only to this guardian and inherited reviewed workers. Other users'
    # affinity and priority are never touched. Readback checks the whole unit.
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:spec.policy.cpu_cores])
    os.nice(max(0, 19 - os.getpriority(os.PRIO_PROCESS, 0)))
    nvml = NvmlReader() if spec.gpu_uuid and snapshot_reader is None else None
    reader = snapshot_reader or (lambda: read_resources(nvml))
    training_approval = None
    if spec.policy.mode == "shared_training":
        initial_control = control_reader(spec)
        if _control_reasons(initial_control, spec.policy, now=time.monotonic(), expected_unit=spec.unit,
                            expected_main_pid=os.getpid()) or initial_control.members != (os.getpid(),):
            raise ValueError("lab_training_kernel_limits_before_hash_unverified")
        pin_monitor = TrainingAuditMonitor(spec, baseline=reader(), control_reader=control_reader,
            snapshot_reader=reader, deadline=guard_started + spec.policy.max_runtime_seconds - TRAINING_POSTEXIT_RESERVE_SECONDS)
        pin_monitor()
        training_approval = spec.verify(monitor=pin_monitor)
    receipt = {"schema_version": 1, "job_id": spec.job_id, "unit": spec.unit,
               "gpu_uuid": spec.gpu_uuid,
               "guardian": asdict(read_identity(os.getpid())), "policy_sha256": spec.policy.fingerprint,
               "guardian_sha256": spec.guardian_sha256, "command_review_ref": spec.command.review_ref,
               "fit_probe_scope": spec.command.fit_probe_scope,
               "runtime_probe_scope": spec.command.runtime_probe_scope,
               "runtime_registration": asdict(spec.command.runtime_registration) if spec.command.runtime_registration else None,
               "owned_identity_keys": [], "worker_cleanup_verified": None,
               "guardian_exit_pending": True, "cleanup_verified": None}
    if training_approval is not None:
        receipt.update(training_scope=TRAINING_SCOPE, training_run_id=training_approval["training_run_id"],
            chunk_index=training_approval["chunk_index"], training_approval_sha256=spec.command.training_approval_pin[1],
            training_postexit_reserve_seconds=TRAINING_POSTEXIT_RESERVE_SECONDS,
            training_compute_deadline_seconds=spec.policy.max_runtime_seconds - TRAINING_POSTEXIT_RESERVE_SECONDS,
            training_runtime_postexit_verified=None)
    worker = identity = control = None
    reason = "guardian_failed_before_start"
    initial_handlers = {}
    interrupted = None
    owned = {}
    last_lease = started = time.monotonic()
    lease_buffer = b""
    try:
        control = control_reader(spec)
        baseline = reader()
        current = reader()
        decision = admit_shared_job(baseline, current, spec.policy, control=control,
                                     own_unit=spec.unit, guardian_pid=os.getpid(), gpu_uuid=spec.gpu_uuid,
                                     reviewed_allocator_ref=spec.command.reviewed_allocator_ref)
        receipt["admission"] = asdict(decision)
        receipt["baseline"] = asdict(baseline)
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
        if training_approval is not None:
            receipt["training_claim"] = claim_training_chunk(spec, training_approval)
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            initial_handlers[signum] = signal.getsignal(signum)
            signal.signal(signum, lambda signum, frame: (_ for _ in ()).throw(InterruptedError()))
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": str(root), "TMPDIR": str(root / "tmp"),
               "CUDA_VISIBLE_DEVICES": spec.gpu_uuid or "-1", "CUDA_DEVICE_ORDER": "PCI_BUS_ID",
               "OMP_NUM_THREADS": str(spec.policy.cpu_cores), "MKL_NUM_THREADS": str(spec.policy.cpu_cores),
               "OPENBLAS_NUM_THREADS": str(spec.policy.cpu_cores), "HF_HUB_OFFLINE": "1",
               "TRANSFORMERS_OFFLINE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        (root / "tmp").mkdir(exist_ok=False)
        worker = subprocess.Popen(_owned_worker_arguments(spec, spec_path), cwd=root, env=env, start_new_session=True,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
        receipt["owned_identity_keys"] = [list(identity.key), list(read_identity(os.getpid()).key)]
        (root / "worker-go").write_text("run", encoding="ascii")
        last_lease = time.monotonic()
        started = guard_started if training_approval is not None else last_lease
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
            worker_limit = (spec.policy.max_runtime_seconds - TRAINING_POSTEXIT_RESERVE_SECONDS
                            if training_approval is not None else spec.policy.max_runtime_seconds)
            if now - started > worker_limit:
                reason = "worker_timeout"
                break
            # Read back kernel controls on every pass; weakened controls stop us.
            live_control = control_reader(spec)
            problems = _control_reasons(live_control, spec.policy, now=now, expected_unit=spec.unit,
                                        expected_main_pid=os.getpid())
            for pid in live_control.members:
                if pid == os.getpid():
                    continue
                member = read_identity(pid)
                if member.uid != spec.own_uid or member.cgroup != control.path or member.cwd != spec.cwd:
                    raise ValueError("lab_worker_descendant_ownership_changed")
                previous = owned.get(pid)
                if previous is not None and previous != member:
                    raise ValueError("lab_worker_descendant_identity_changed")
                owned[pid] = member
            receipt["owned_identity_keys"] = [list(value.key) for value in owned.values()] + [list(read_identity(os.getpid()).key)]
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
    except (OSError, ValueError, subprocess.SubprocessError):
        reason = "guardian_evidence_or_worker_failed"
    except BaseException as error:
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
            members = control_reader(spec).members if control else (os.getpid(),)
            remaining = tuple(pid for pid in members if pid != os.getpid())
            occupancy = reader().gpu_processes if spec.gpu_uuid else ()
            own_gpu = [process for process in occupancy if identity and
                       (process.pid, process.uid, process.start_ticks) in {value.key for value in owned.values()}]
            receipt["remaining_worker_processes"] = len(remaining)
            receipt["remaining_owned_gpu_processes"] = len(own_gpu)
            receipt["worker_cleanup_verified"] = not remaining and not own_gpu
            if training_approval is not None and identity is not None and receipt["worker_cleanup_verified"]:
                post_path = root / "guardian-runtime-postexit.json"
                post = {"schema_version": 1, "job_id": spec.job_id, "training_scope": TRAINING_SCOPE,
                    "registration": asdict(spec.command.runtime_registration), "state": "verification_pending",
                    "gpu_work_continued": False, "worker": asdict(identity) if identity else None}
                deadline = min(started + spec.policy.max_runtime_seconds,
                               time.monotonic() + TRAINING_POSTEXIT_RESERVE_SECONDS)
                monitor = TrainingAuditMonitor(spec, baseline=baseline, control_reader=control_reader,
                    snapshot_reader=reader, deadline=deadline, owned_identities=tuple(owned.values()),
                    last_lease=last_lease, lease_buffer=lease_buffer)
                try:
                    monitor()
                    verified = verify_linux_runtime(spec.command.runtime_registration, own_uid=spec.own_uid,
                        python_sha256=spec.command.python_sha256, monitor=monitor)
                    monitor()
                    spec.verify(monitor=monitor)
                    post.update(state="training_runtime_postexit_verified", file_count=verified["file_count"],
                        site_bytes=verified["site_bytes"], guardian_sha256=spec.guardian_sha256, **monitor.evidence())
                    receipt["training_runtime_postexit_verified"] = True
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    post.update(state="training_runtime_postexit_unverified", failure_code=type(error).__name__, **monitor.evidence())
                    receipt["training_runtime_postexit_verified"] = False
                _save(post_path, post)
                receipt["training_runtime_postexit"] = {"path": str(post_path), "sha256": hash_file(post_path)}
            if training_approval is None:
                spec.command.verify()
        except (OSError, ValueError, subprocess.SubprocessError):
            receipt["worker_cleanup_verified"] = False
        if nvml:
            nvml.close()
        for signum, handler in initial_handlers.items():
            signal.signal(signum, handler)
        receipt["state"] = reason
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
    return 0 if (receipt["state"] == "worker_succeeded" and receipt["worker_cleanup_verified"] is True
        and (receipt.get("training_scope") is None or receipt.get("training_runtime_postexit_verified") is True)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
