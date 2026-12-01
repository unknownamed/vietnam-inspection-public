# Latest/named audit-profile2 fork of frozen named inference guard7fd6df57.
# Existing controls, retirement, limits and worker/scorer math are unchanged.
"""Transaction-checkpoint inference profile fork of frozen17a500.

Retired-child capture and exact owned-Popen repair match reviewed 3aa7ee2b.
Existing inference lifecycle, resource limits and monitored CPU posthash remain.

Version 2 full-FP32 DEV inference extension of the frozen shared-lab guardian.

Forked byte-for-byte before reviewed additions from lab_guard.py SHA-256
3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659.
Existing modes retain their limits. Only shared_dfine_dev_inference adds bounded
label-free DEV prediction gated by actual trained checkpoint and cleanup evidence.
Monitored CPU hashing/postexit lifecycle derived from lab_training_guard.py
b78575d24bee450a16f755a4a096c6bc5fc13d6bd0be93b1795f20fca1d27d57.

Import is inert. This module has no SSH client, hostnames, accounts or secrets.
Only reviewed, pinned Python entry points can be launched. GPU sampling is a
conservative interruption guard, not a hard GPU allocator or an OOM guarantee.
"""

from __future__ import annotations

import argparse
import base64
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


PRECISION_METADATA = {
    "precision_policy": "full_fp32_model_loss_backward_v1", "runtime_precision_override": True,
    "settings_amp_declaration": "fp16", "settings_amp_controls_runtime": False,
    "scaler_enabled": False, "autocast_enabled": False, "tf32_allowed": False,
    "effective_grad_scaler_scale": 1.0}


def verify_fp32_metadata(value):
    if (type(value) is not dict or any(type(value.get(key)) is not type(expected) or value[key] != expected
            for key, expected in PRECISION_METADATA.items())):
        raise ValueError("lab_dfine_inference_full_fp32_metadata_required")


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
BASE_GUARD_SHA256 = "3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659"
INFERENCE_SCOPE = "dfine_x_native1024_dev_inputs_only_predict"
INFERENCE_WORKER_SHA256 = "a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e"
INFERENCE_INPUT_ROOT = "/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2"
INFERENCE_CORRECTION_ROOT = "/tmp/mnc-harness-1015/assets/dfine-transaction-v6"
INFERENCE_ENTRYPOINT = INFERENCE_CORRECTION_ROOT + "/code/mnc_harness/adapters/dfine_worker.py"
INFERENCE_ASSETS_PATH = INFERENCE_CORRECTION_ROOT + "/assets.v6.json"
INFERENCE_TRAIN_CLIENT_SHA256 = "1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5"
INFERENCE_DEV_VERIFIER_SHA256 = "05fd5c1e3f68674628dff5f152cbec0dd59f6e8195d47646f431c5a1c490aab3"
INFERENCE_DEV_UPLOADER_SHA256 = "d0fc9b0173bdf653aee725fb51ba0bece2a265d54e2a24245b9dadc73192bee2"
INFERENCE_DEV_OWNER_SHA256 = "f7132abb65b642fed09eeb17d36323b0dc0a62898d5f4cc24346f59161c9ec38"
INFERENCE_INTEGRITY_HELPER_SHA256 = "26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a"
INFERENCE_PYTHON_SHA256 = "a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae"
INFERENCE_APPROVER = "trusted_parent_after_actual_training_and_dev_inventory_cleanup_v1"
INFERENCE_POSTEXIT_RESERVE_SECONDS = 180
INFERENCE_MAX_AUDIT_GAP_SECONDS = .5
TRAINING_GUARD_SHA256 = "4b26f7fc21e610f4bf254ff7f8fdd6ae01fedaea04eaba50436bfa8610afac14"
TRAINING_RUNTIME_PROFILE_SHA256 = "7c1b08c38453200510997c5cbb452320b6b68f14892207120e86744ef573df3e"
TRAINING_WRAPPER_SHA256 = "951e6bde6c6e5c74de7459f8a4812e30a0e850a3727c1c7bed597916c3740146"
TRAINING_CONTINUATION_SHA256 = "d091d1fa85eefe11e9f502d8f91b214309e24cc69264cdcf9f400c3bb2dc8454"
TRAINING_SCOPE = "dfine_x_original_train_shared_chunk_v1"
CHECKPOINT_PROTOCOL = "immutable_generation_commit_pointer_v1"
_GENERATION = re.compile(r"checkpoint-u[0-9]{8}-[0-9a-f]{32}\Z")
DEV_ROOT = "/tmp/mnc-harness-1015/assets/dfine-dev175-v1"
DEV_PLAN_SHA256 = "9b789edeed8ba0aec72c1c3231edff67a1396f971cf9a20e48d6bee93620c3af"
DEV_REGISTRY_SHA256 = "1a1e8974d2aeca647fab9a32fb8d5c641cfc865bc0690fdd65e26ad932010c2c"
DEV_FILES_MAP_SHA256 = "ee50a04efdab1c8d5d6fc54e12a7bb0dcde0b70f4305f6888bf59e0c4d278c6b"
DEV_POLICY_SHA256 = "0c7146f6d1a57df498e6d0037deb179f884efcceccb29cac847879f997251f66"
INFERENCE_ASSETS_SHA256 = "3af4aa8729d8d915492fca9bbf30cd3a75f2dd653ca96b1d88c7b62145883d11"
INFERENCE_PURE_WORKER_SHA256 = "410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2"
DEV_BATCH_SHA256 = (
    "970e0317046d892901d82408c3b6a0f2c4c363ba8103b766e9702b3f6759cbc7",
    "4eab466eed75af7139ac914f3b3807cc5399a2f005d5aa1fc168575b0b27223d",
    "5fb6dedf9f1e60098bf0c0cffb6ceb4e53a63047b203dfe2b195873dc6f26654",
    "5d49558cf5f0edad395c1776edfebf726d1c6a32c4b7b2cc7dfffbb619d2ed6d",
    "64e55ffc6e0f6a4da1de1ff9244e7a3c120444c897c8ceed4fc68789d5612f9c",
    "567236f2c884b1531088142c0e43ba44d315e25cf31d68d226ce378fbb13390d",
    "da105c334f717864de88b46124722fbdcbe005ca3f102241a27ff0b90dee3844")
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
    mode: Literal["cpu", "shared_smoke", "shared_inference", "shared_fit_probe", "shared_runtime_probe", "shared_dfine_dev_inference"] = "cpu"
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
        if not self.shared_authorized_ref or self.mode not in {"cpu", "shared_smoke", "shared_inference", "shared_fit_probe", "shared_runtime_probe", "shared_dfine_dev_inference"}:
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
        dev_inference = self.mode == "shared_dfine_dev_inference"
        if dev_inference and any(type(value) is not int for value in (self.cpu_cores, self.memory_max_bytes,
                self.host_memory_reserve_bytes, self.gpu_budget_mib, self.gpu_context_reserve_mib, self.gpu_free_reserve_mib)):
            raise ValueError("lab_dfine_inference_integer_resource_limits_required")
        if (self.cpu_cores > 4 or self.memory_max_bytes > 8 * GIB
                or self.host_memory_reserve_bytes < 16 * GIB or self.gpu_fraction > (.25 if fit_probe or dev_inference else .1)
                or self.poll_seconds > .25 or self.lease_ttl_seconds > 15
                or self.gpu_free_reserve_mib < 8 * 1024
                or self.max_runtime_seconds > {"cpu": 3600, "shared_smoke": 30, "shared_inference": 120,
                                              "shared_fit_probe": 300, "shared_runtime_probe": 300,
                                              "shared_dfine_dev_inference": 600}[self.mode]
                or runtime_probe and (self.gpu_budget_mib > 1024 or self.gpu_fraction > .025
                                      or self.gpu_context_reserve_mib < 512
                                      or self.gpu_free_reserve_mib < 16 * 1024)
                or fit_probe and (self.gpu_budget_mib > 12 * 1024
                                  or self.gpu_context_reserve_mib < 512
                                  or self.gpu_free_reserve_mib < 16 * 1024)
                or dev_inference and (self.gpu_budget_mib > 12000
                                 or self.gpu_context_reserve_mib < 1024
                                 or self.gpu_free_reserve_mib < 16 * 1024
                                 or self.max_runtime_seconds <= INFERENCE_POSTEXIT_RESERVE_SECONDS
                                 or self.foreign_memory_growth_mib > 64 or self.foreign_utilization_growth_percent > 5
                                 or self.max_initial_gpu_utilization_percent > 10 or self.max_memory_psi_full_avg10 > .5
                                 or self.max_load_per_cpu > .5 or self.max_snapshot_age_seconds > 2)):
            raise ValueError("lab_policy_exceeds_reviewed_scope")

    @property
    def fingerprint(self):
        return fingerprint(asdict(self))


def shared_dfine_dev_inference_policy(*, shared_authorized_ref, max_runtime_seconds=600):
    """Fixed DEV batch budget; constructing it never starts a resource."""
    return GuardPolicy(shared_authorized_ref=shared_authorized_ref, mode="shared_dfine_dev_inference",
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


def _runtime_phase(monitor, phase):
    """A phase label never resets a clock or relaxes a monitor bound."""
    if monitor is not None:
        setter = getattr(monitor, "set_phase", None)
        if setter is not None:
            setter(phase)
        monitor()

def _runtime_fingerprint(value, *, monitor=None):
    """Same canonical JSON SHA, with cooperative checkpoints during encoding."""
    digest = hashlib.sha256()
    encoder = json.JSONEncoder(ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    for index, chunk in enumerate(encoder.iterencode(value)):
        if index % 64 == 0:
            _runtime_phase(monitor, "manifest_files_fingerprint")
        digest.update(chunk.encode())
    _runtime_phase(monitor, "manifest_files_fingerprint_complete")
    return digest.hexdigest()

def _runtime_manifest_metadata(registration, *, own_uid, python_sha256, monitor=None):
    """Private metadata prefix only; does NOT verify any installed payload byte.

    The full verifier below reuses these exact checks before every byte scan.
    This bounded prefix also supports the nonqualifying CPU timing diagnostic.
    """
    if (not isinstance(registration, LinuxRuntimeRegistration) or registration.owner_uid != own_uid
            or registration.python_sha256 != python_sha256):
        raise ValueError("lab_runtime_parent_registration_mismatch")
    _runtime_phase(monitor, "manifest_start")
    root, uid = Path(registration.root), registration.owner_uid
    base = root.parent.parent
    for path in (root, *root.parents):
        info = _runtime_stat(path, uid, directory=True, private=path == base or path.is_relative_to(base))
        if path != base and not path.is_relative_to(base) and stat.S_IMODE(info.st_mode) & 0o022:
            if not (info.st_uid == 0 and info.st_mode & stat.S_ISVTX):
                raise ValueError("lab_runtime_ancestor_writable")
    _runtime_phase(monitor, "manifest_read_decode")
    manifest_path = root / "tree-manifest.json"
    manifest = _runtime_json(_runtime_bytes(manifest_path, uid, limit=_RUNTIME_MANIFEST_LIMIT,
                                        expected_sha256=registration.manifest_sha256))
    _runtime_phase(monitor, "manifest_contract")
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
    _runtime_phase(monitor, "owner_read_decode")
    owner_value = _runtime_json(_runtime_bytes(root / "owner.json", uid, limit=65536,
        expected_sha256=hashlib.sha256(canonical(owner).encode()).hexdigest()))
    if owner_value != owner:
        raise ValueError("lab_runtime_owner_record_changed")
    _runtime_phase(monitor, "manifest_files_fingerprint")
    files = manifest.get("files")
    if (type(files) is not dict or len(files) != registration.file_count
            or _runtime_fingerprint(files, monitor=monitor) != registration.tree_sha256):
        raise ValueError("lab_runtime_tree_manifest_changed")
    expected_directories = {""}
    total = 0
    for relative, entry in files.items():
        _runtime_phase(monitor, "manifest_entries")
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
    _runtime_phase(monitor, "manifest_complete")
    return root, uid, manifest, files, expected_directories, total

def verify_linux_runtime(registration, *, own_uid, python_sha256, monitor=None):
    """Exact original inventory/SHA contract, cooperatively monitored throughout."""
    root, uid, manifest, files, expected_directories, total = _runtime_manifest_metadata(
        registration, own_uid=own_uid, python_sha256=python_sha256, monitor=monitor)
    _runtime_phase(monitor, "site_inventory_start")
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
    for path, expected in directory_pins.items():
        _runtime_phase(monitor, "directory_final_readback")
        if _runtime_file_key(_runtime_stat(path, uid, directory=True)) != expected:
            raise ValueError("lab_runtime_directory_changed")
    if manifest.get("inert_pth_files") != [path for path in files if path.endswith(".pth")]:
        raise ValueError("lab_runtime_pth_inventory_changed")
    _runtime_phase(monitor, "requirements_audit_read_decode")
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
        _runtime_phase(monitor, "requirements_packages")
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
        _runtime_phase(monitor, "distribution_metadata")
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
    _runtime_phase(monitor, "runtime_verification_complete")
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
    inference_scope: Literal["dfine_x_native1024_dev_inputs_only_predict"] | None = None
    inference_approval_pin: tuple[str, str] | None = None

    def __post_init__(self):
        if (not self.review_ref or self.fit_probe_scope not in (None, FIT_PROBE_SCOPE)
                or self.runtime_probe_scope not in (None, RUNTIME_PROBE_SCOPE)
                or self.inference_scope not in (None, INFERENCE_SCOPE)
                or (self.inference_approval_pin is None) != (self.inference_scope is None)
                or self.inference_approval_pin is not None and (
                    len(self.inference_approval_pin) != 2 or not PurePosixPath(self.inference_approval_pin[0]).is_absolute()
                    or not _SHA.fullmatch(self.inference_approval_pin[1]))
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
        if self.policy.mode == "shared_dfine_dev_inference":
            if (self.own_uid != 1015 or self.approved_root != "/tmp/mnc-harness-1015"
                    or self.guardian_path != self.cwd + "/lab_dfine_inference_guard_v6.py"
                    or self.gpu_uuid is None or not _GPU.fullmatch(self.gpu_uuid)
                    or self.command.inference_scope != INFERENCE_SCOPE
                    or self.command.entrypoint != INFERENCE_ENTRYPOINT
                    or self.command.entrypoint_sha256 != INFERENCE_WORKER_SHA256
                    or self.command.python_executable != "/usr/bin/python3.10"
                    or self.command.python_sha256 != INFERENCE_PYTHON_SHA256
                    or self.command.runtime_registration is None or not self.command.reviewed_allocator_ref
                    or self.command.inference_approval_pin[0] != self.cwd + "/inference-approval.json"
                    or dict(self.command.readonly_file_pins).get(self.command.inference_approval_pin[0]) != self.command.inference_approval_pin[1]):
                raise ValueError("lab_dfine_inference_scope_unverified")
        elif self.command.inference_scope is not None or self.command.inference_approval_pin is not None:
            raise ValueError("lab_dfine_inference_requires_explicit_mode")
        registration = self.command.runtime_registration
        if registration is not None:
            runtime = PurePosixPath(registration.root)
            if (registration.owner_uid != self.own_uid or registration.python_sha256 != self.command.python_sha256
                    or PurePosixPath(self.cwd).is_relative_to(runtime)
                    or runtime.is_relative_to(PurePosixPath(self.cwd))
                    or PurePosixPath(self.command.entrypoint).is_relative_to(runtime)):
                raise ValueError("lab_runtime_parent_registration_mismatch")

    def verify(self, *, monitor=None):
        if self.policy.mode == "shared_dfine_dev_inference":
            approval = validate_inference_approval(self)
            self.command.verify(monitor=monitor)
            return approval
        self.command.verify(monitor=monitor)
        return None

    @property
    def unit(self):
        return "mnc-harness-" + self.job_id + ".service"


def _inference_pin(spec, pin):
    if (type(pin) is not dict or set(pin) != {"path", "sha256"}
            or type(pin["path"]) is not str or type(pin["sha256"]) is not str
            or not _SHA.fullmatch(pin["sha256"])):
        raise ValueError("lab_dfine_inference_artifact_pin_invalid")
    path = PurePosixPath(pin["path"])
    if (not path.is_absolute() or path.as_posix() != pin["path"] or ".." in path.parts
            or not path.is_relative_to(PurePosixPath(spec.approved_root))
            or dict(spec.command.readonly_file_pins).get(pin["path"]) != pin["sha256"]):
        raise ValueError("lab_dfine_inference_artifact_not_readonly_pinned")
    return pin


def _inference_json(spec, pin):
    """Read only a parent-pinned, private, bounded metadata artifact."""
    pin = _inference_pin(spec, pin)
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
        raise ValueError("lab_dfine_inference_checkpoint_cursor_invalid")
    epoch, index = cursor["epoch"], cursor["index"]
    if (not 0 <= epoch <= 40 or not 0 <= index < 998 or index % 16 or epoch == 40 and index != 0
            or updates != epoch * 63 + index // 16 or exposures != epoch * 998 + index):
        raise ValueError("lab_dfine_inference_checkpoint_cursor_invalid")


def _prior_cleanup(report, *, job, gpu_uuid, guardian_sha256):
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
            or snapshot.get("gpu_telemetry_complete") is not True
            or type(snapshot.get("gpu_processes")) is not list):
        raise ValueError("lab_dfine_inference_prior_cleanup_unverified")
    identities = [ProcessIdentity(**receipt[name]) for name in ("guardian", "worker")]
    keys = receipt.get("owned_identity_keys")
    if (type(keys) is not list or any(type(row) is not list or len(row) != 3 for row in keys)
            or any(any(type(value) is not int or value <= 0 for value in (identity.pid, identity.start_ticks, identity.pgid))
                or identity.uid != 1015 or identity.cwd != "/tmp/mnc-harness-1015/" + job
                or not identity.cgroup.endswith("/mnc-harness-" + job + ".service")
                or "/user-1015.slice/" not in identity.cgroup or list(identity.key) not in keys for identity in identities)
            or identities[1].pid != identities[1].pgid):
        raise ValueError("lab_dfine_inference_prior_identity_unverified")
    processes = tuple(GpuProcess(**value) for value in snapshot["gpu_processes"])
    states = tuple(GpuState(**value) for value in snapshot.get("gpus", []))
    observation = ResourceSnapshot(**{**snapshot, "gpus": states, "gpu_processes": processes})
    now = audit.get("observed_monotonic")
    if (type(now) not in (int, float) or not math.isfinite(now)
            or not -.1 <= now - observation.observed_monotonic <= 2
            or gpu_uuid is not None and not any(state.uuid == gpu_uuid for state in states)
            or not finalize_cleanup(receipt, unit_inactive=True, cgroup_members=[], gpu_processes=processes,
                guardian_identity_absent=True, gpu_telemetry_complete=True)["cleanup_verified"]):
        raise ValueError("lab_dfine_inference_prior_cleanup_unverified")
    return receipt, audit


def _source_reviewed(report, filename, expected):
    pins = report.get("source_pins") or {}
    return (type(expected) is str and _SHA.fullmatch(expected) is not None
        and type(pins) is dict and sum(str(path).replace("\\", "/").endswith("/tools/" + filename)
        and sha == expected for path, sha in pins.items()) == 1)


def _inference_binding(binding, assets):
    if (type(binding) is not dict or set(binding) != _TRAIN_BINDING_KEYS
            or binding.get("source_commit") != _TRAIN_SOURCE
            or any(type(value) is not str or not _SHA.fullmatch(value)
                   for key, value in binding.items() if key != "source_commit")
            or binding.get("coco_initial_sha256") != _TRAIN_COCO
            or binding.get("train_member_fingerprint") != _TRAIN_MEMBERS
            or binding.get("source_manifest_sha256") != _TRAIN_SOURCE_MANIFEST
            or binding.get("contract_sha256") != _TRAIN_CONTRACT
            or assets.get("schema_version") != 1
            or assets.get("source_root") != INFERENCE_INPUT_ROOT + "/source"
            or assets.get("source_tree_fingerprint") != binding["source_tree_fingerprint"]
            or assets.get("weights_path") != INFERENCE_INPUT_ROOT + "/weights/dfine_x_coco.pth"
            or assets.get("weights_sha256") != _TRAIN_COCO
            or assets.get("runtime_pins") != [
                {"path": INFERENCE_ENTRYPOINT, "sha256": INFERENCE_WORKER_SHA256},
                {"path": INFERENCE_CORRECTION_ROOT + "/code/mnc_harness/dfine_training.py", "sha256": INFERENCE_PURE_WORKER_SHA256}]
            or binding.get("runtime_pins_fingerprint") != fingerprint(assets["runtime_pins"])):
        raise ValueError("lab_dfine_inference_model_binding_unverified")


def _publication_record(spec, audit, name, pin, value):
    """Bind an actual private metadata file, not a projected boolean proof."""
    record = audit.get(name) or {}
    try:
        raw = base64.b64decode(record.get("raw_base64", ""), validate=True)
    except (TypeError, ValueError):
        raise ValueError("lab_dfine_inference_publication_raw_bytes_required") from None
    identity = record.get("identity") or {}
    if (record.get("path") != pin["path"] or record.get("sha256") != pin["sha256"]
            or record.get("value") != value or type(record.get("bytes")) is not int
            or not 0 < record["bytes"] <= 16384 or len(raw) != record["bytes"]
            or hashlib.sha256(raw).hexdigest() != pin["sha256"] or _runtime_json(raw) != value
            or type(identity.get("device")) is not int or identity["device"] < 0
            or type(identity.get("inode")) is not int or identity["inode"] <= 0
            or type(identity.get("uid")) is not int or identity["uid"] != spec.own_uid
            or identity.get("mode") != "0600" or type(identity.get("nlink")) is not int
            or identity["nlink"] != 1 or identity.get("regular_file") is not True):
        raise ValueError("lab_dfine_inference_actual_publication_readback_required")
    return record


def _inference_publication(spec, checkpoint, sidecar, audit, binding, read_json, job):
    folder = PurePosixPath(spec.approved_root) / job / "training"
    path = PurePosixPath(checkpoint["path"])
    generation = path.stem
    if (path.parent != folder / "checkpoints" or path.suffix != ".pth"
            or _GENERATION.fullmatch(generation) is None
            or checkpoint["receipt"]["path"] != str(path.with_suffix(".receipt.json"))
            or checkpoint["commit"]["path"] != str(path.with_suffix(".commit.json"))):
        raise ValueError("lab_dfine_inference_generation_path_required")
    pointer_pin = _inference_pin(spec, checkpoint["pointer"])
    commit_pin = _inference_pin(spec, checkpoint["commit"])
    pointer = read_json(spec, pointer_pin)
    commit = read_json(spec, commit_pin)
    selected = PurePosixPath(pointer_pin["path"])
    selection = "latest" if selected.name == "latest.checkpoint.json" else None
    named = re.fullmatch(r"epoch-(10|20|40)\.checkpoint\.json", selected.name)
    if named:
        selection = "epoch-" + named.group(1)
    if (selected.parent != folder or selection is None or type(pointer) is not dict
            or set(pointer) != {"schema_version", "purpose", "checkpoint_protocol", "selection", "generation_id", "commit"}
            or type(pointer.get("schema_version")) is not int or pointer["schema_version"] != 1
            or pointer.get("purpose") != "dfine_training_checkpoint_pointer_v1"
            or pointer.get("checkpoint_protocol") != CHECKPOINT_PROTOCOL or pointer.get("selection") != selection
            or pointer.get("generation_id") != generation):
        raise ValueError("lab_dfine_inference_published_pointer_required")
    records = {
        "receipt": _publication_record(spec, audit, "checkpoint_receipt", checkpoint["receipt"], sidecar),
        "commit": _publication_record(spec, audit, "checkpoint_commit", commit_pin, commit),
        "pointer": _publication_record(spec, audit, "checkpoint_pointer", pointer_pin, pointer)}
    relative = lambda suffix, sha, size: {"path": "checkpoints/" + generation + suffix, "sha256": sha, "bytes": size}
    required = {"schema_version", "purpose", "checkpoint_protocol", "generation_id", "payload", "receipt", "previous_commit",
        "binding_sha256", "settings_sha256", "cursor", "updates", "committed_exposures", "gradients_pending", "publication_source_sha256",
        "migration_attestation_sha256", *PRECISION_METADATA}
    receipt_fields = {"schema_version", "path", "sha256", "bytes", "binding", "settings_sha256", "purpose", "cursor", "updates",
        "committed_exposures", "gradients_pending", "checkpoint_protocol", "generation_id", "publication_source_sha256",
        "migration_attestation_sha256", *PRECISION_METADATA}
    if (type(commit) is not dict or set(commit) != required or set(sidecar) != receipt_fields
            or type(commit.get("schema_version")) is not int or commit["schema_version"] != 1
            or commit.get("purpose") != "dfine_training_checkpoint_commit_v1"
            or commit.get("checkpoint_protocol") != CHECKPOINT_PROTOCOL or sidecar.get("checkpoint_protocol") != CHECKPOINT_PROTOCOL
            or commit.get("generation_id") != generation or sidecar.get("generation_id") != generation
            or commit.get("binding_sha256") != fingerprint(binding) or commit.get("gradients_pending") is not False
            or commit.get("publication_source_sha256") != INFERENCE_WORKER_SHA256
            or sidecar.get("publication_source_sha256") != INFERENCE_WORKER_SHA256
            or type(sidecar.get("bytes")) is not int or not 0 < sidecar["bytes"] <= 2 * GIB
            or int(generation.split("-")[1][1:]) != sidecar.get("updates")
            or pointer["commit"] != relative(".commit.json", commit_pin["sha256"], records["commit"]["bytes"])
            or commit["payload"] != relative(".pth", checkpoint["sha256"], sidecar["bytes"])
            or commit["receipt"] != relative(".receipt.json", checkpoint["receipt"]["sha256"], records["receipt"]["bytes"])
            or any(commit[key] != sidecar[key] for key in ("settings_sha256", "cursor", "updates", "committed_exposures",
                "gradients_pending", "publication_source_sha256", "migration_attestation_sha256"))):
        raise ValueError("lab_dfine_inference_commit_receipt_binding_changed")
    verify_fp32_metadata(commit)
    _training_counts(commit["cursor"], commit["updates"], commit["committed_exposures"])
    migration = commit["migration_attestation_sha256"]
    if migration is not None and (type(migration) is not str or not _SHA.fullmatch(migration)):
        raise ValueError("lab_dfine_inference_migration_pin_invalid")
    if selection != "latest" and sidecar["cursor"] != {"epoch": int(selection[-2:]), "index": 0}:
        raise ValueError("lab_dfine_inference_named_epoch_changed")
    previous = commit["previous_commit"]
    if previous is not None:
        if type(previous) is not dict or set(previous) != {"path", "sha256", "bytes"}:
            raise ValueError("lab_dfine_inference_previous_commit_invalid")
        previous_path = PurePosixPath(previous["path"])
        previous_generation = previous_path.name.removesuffix(".commit.json")
        if (_GENERATION.fullmatch(previous_generation) is None or previous_generation == generation
                or previous["path"] != "checkpoints/" + previous_generation + ".commit.json"
                or type(previous["bytes"]) is not int or not 0 < previous["bytes"] <= 16384):
            raise ValueError("lab_dfine_inference_previous_commit_invalid")
        previous_pin = _inference_pin(spec, {"path": str(folder / previous["path"]), "sha256": previous["sha256"]})
        prior = read_json(spec, previous_pin)
        if (type(prior) is not dict or set(prior) != required or len(canonical(prior).encode()) != previous["bytes"]
                or fingerprint(prior) != previous["sha256"] or prior.get("generation_id") != previous_generation
                or prior.get("checkpoint_protocol") != CHECKPOINT_PROTOCOL or prior.get("purpose") != "dfine_training_checkpoint_commit_v1"
                or prior.get("binding_sha256") != commit["binding_sha256"] or prior.get("settings_sha256") != commit["settings_sha256"]
                or prior.get("publication_source_sha256") != INFERENCE_WORKER_SHA256
                or type(prior.get("updates")) is not int or prior["updates"] >= commit["updates"]):
            raise ValueError("lab_dfine_inference_previous_commit_invalid")
        verify_fp32_metadata(prior)
        _training_counts(prior["cursor"], prior["updates"], prior["committed_exposures"])
    return records


def _inference_pointer_names(folder):
    names = ("latest.checkpoint.json", "epoch-10.checkpoint.json", "epoch-20.checkpoint.json", "epoch-40.checkpoint.json")
    return {name for name in names if Path(str(folder / name)).exists() or Path(str(folder / name)).is_symlink()}


def _inference_publication_closure(spec, checkpoint, audit, binding, read_json, job):
    """Pin exactly the metadata read by the worker's published-pointer resolver."""
    folder = PurePosixPath(spec.approved_root) / job / "training"
    names = ("latest.checkpoint.json", "epoch-10.checkpoint.json", "epoch-20.checkpoint.json", "epoch-40.checkpoint.json")
    related = audit.get("checkpoint_related_metadata", [])
    if type(related) is not list or len(related) > 20:
        raise ValueError("lab_dfine_inference_publication_closure_limit")
    rows = {}
    for row in [audit.get(name) for name in ("checkpoint_pointer", "checkpoint_commit", "checkpoint_receipt")] + related:
        if type(row) is not dict or type(row.get("path")) is not str:
            raise ValueError("lab_dfine_inference_publication_closure_record_required")
        path = PurePosixPath(row["path"])
        metadata = re.fullmatch(r"checkpoint-u[0-9]{8}-[0-9a-f]{32}\.(?:commit|receipt)\.json", path.name)
        if not (path.parent == folder and path.name in names or path.parent == folder / "checkpoints" and metadata):
            raise ValueError("lab_dfine_inference_publication_closure_scope_changed")
        if row["path"] in rows and rows[row["path"]] != row:
            raise ValueError("lab_dfine_inference_publication_closure_conflict")
        rows[row["path"]] = row
    pointers = {name for name in names if str(folder / name) in rows}
    if "latest.checkpoint.json" not in pointers or PurePosixPath(checkpoint["pointer"]["path"]).name not in pointers:
        raise ValueError("lab_dfine_inference_latest_publication_required")
    if read_json is _inference_json:
        if pointers != _inference_pointer_names(folder):
            raise ValueError("lab_dfine_inference_actual_pointer_inventory_changed")
    expected = set()
    payloads = {}
    selections = {}
    def document(path, expected_sha=None, expected_bytes=None):
        row = rows.get(path)
        if row is None:
            raise ValueError("lab_dfine_inference_publication_closure_missing")
        pin = _inference_pin(spec, {"path": path, "sha256": row.get("sha256")})
        value = read_json(spec, pin)
        _publication_record(spec, {"record": row}, "record", pin, value)
        if expected_sha is not None and pin["sha256"] != expected_sha or expected_bytes is not None and row["bytes"] != expected_bytes:
            raise ValueError("lab_dfine_inference_publication_closure_link_changed")
        expected.add(path)
        return pin, value, row
    for name in sorted(pointers):
        pointer_pin, pointer, pointer_row = document(str(folder / name))
        generation = pointer.get("generation_id") if type(pointer) is dict else None
        if type(generation) is not str or _GENERATION.fullmatch(generation) is None:
            raise ValueError("lab_dfine_inference_publication_closure_generation_invalid")
        commit_ref = pointer.get("commit") or {}
        if type(commit_ref) is not dict or set(commit_ref) != {"path", "sha256", "bytes"} or commit_ref["path"] != "checkpoints/" + generation + ".commit.json":
            raise ValueError("lab_dfine_inference_publication_closure_link_changed")
        commit_pin, commit, commit_row = document(str(folder / commit_ref["path"]), commit_ref["sha256"], commit_ref["bytes"])
        receipt_ref = commit.get("receipt") if type(commit) is dict else None
        if type(receipt_ref) is not dict or set(receipt_ref) != {"path", "sha256", "bytes"} or receipt_ref["path"] != "checkpoints/" + generation + ".receipt.json":
            raise ValueError("lab_dfine_inference_publication_closure_link_changed")
        receipt_pin, sidecar, receipt_row = document(str(folder / receipt_ref["path"]), receipt_ref["sha256"], receipt_ref["bytes"])
        selected = {"path": str(folder / "checkpoints" / (generation + ".pth")), "sha256": sidecar.get("sha256"),
            "receipt": receipt_pin, "commit": commit_pin, "pointer": pointer_pin}
        _inference_publication(spec, selected, sidecar, {"checkpoint_pointer": pointer_row,
            "checkpoint_commit": commit_row, "checkpoint_receipt": receipt_row}, binding, read_json, job)
        selections[name] = (sidecar["updates"], generation)
        payloads[selected["path"]] = sidecar["bytes"]
        previous = commit["previous_commit"]
        if previous is not None:
            document(str(folder / previous["path"]), previous["sha256"], previous["bytes"])
    if expected != set(rows):
        raise ValueError("lab_dfine_inference_publication_closure_extra_metadata")
    latest = selections["latest.checkpoint.json"]
    if any(updates > latest[0] or updates == latest[0] and generation != latest[1]
           for updates, generation in selections.values()):
        raise ValueError("lab_dfine_inference_retained_generation_ahead_of_latest")
    facts = audit.get("checkpoint_related_payloads")
    if type(facts) is not list or len(facts) > 4 or len({row.get("path") for row in facts if type(row) is dict}) != len(facts):
        raise ValueError("lab_dfine_inference_publication_payload_facts_required")
    actual = {}
    for fact in facts:
        if type(fact) is not dict:
            raise ValueError("lab_dfine_inference_actual_payload_identity_required")
        identity = fact.get("identity") or {}
        if (set(fact) != {"path", "bytes", "identity"} or type(fact.get("bytes")) is not int
                or not 0 < fact["bytes"] <= 2 * GIB or type(identity.get("device")) is not int or identity["device"] < 0
                or type(identity.get("inode")) is not int or identity["inode"] <= 0
                or type(identity.get("uid")) is not int or identity["uid"] != spec.own_uid
                or identity.get("mode") != "0600" or type(identity.get("nlink")) is not int
                or identity["nlink"] != 1 or identity.get("regular_file") is not True):
            raise ValueError("lab_dfine_inference_actual_payload_identity_required")
        actual[fact["path"]] = fact["bytes"]
        if read_json is _inference_json:
            info = _runtime_stat(_plain(fact["path"]), spec.own_uid)
            if (info.st_size != fact["bytes"] or stat.S_IMODE(info.st_mode) != 0o600
                    or info.st_dev != identity["device"] or info.st_ino != identity["inode"]):
                raise ValueError("lab_dfine_inference_actual_payload_identity_changed")
    if actual != payloads:
        raise ValueError("lab_dfine_inference_publication_payload_inventory_changed")
    return tuple(sorted(expected))


def validate_training_runtime_profile(spec, value, report, read_json):
    """Exact trusted source registration; metadata cannot replace cleanup/progress."""
    pin = value.get("training_runtime_profile")
    if pin != {"path": spec.cwd + "/training-runtime-profile.json", "sha256": TRAINING_RUNTIME_PROFILE_SHA256}:
        raise ValueError("lab_dfine_inference_training_runtime_profile_required")
    profile = read_json(spec, _inference_pin(spec, pin))
    observed = report.get("audit_reader_profile") or {}
    original_pin = observed.get("profile") or {}
    pins = report.get("source_pins") or {}
    expected = {"profile":original_pin,"profile_version":2,
        "core_sha256":INFERENCE_TRAIN_CLIENT_SHA256,"auditor_sha256":profile["auditor"]["sha256"],
        "continuation_sha256":TRAINING_CONTINUATION_SHA256,"wrapper_sha256":TRAINING_WRAPPER_SHA256,
        "guardian_sha256":TRAINING_GUARD_SHA256,"guardian_physical_source":profile["guardian"]["path"],
        "guardian_logical_remote_name":"lab_training_guard_v5.py",
        "base_runtime_guard_sha256":profile["base_runtime_guard"]["sha256"],
        "metadata_proof_sha256":profile["metadata_proof"]["sha256"],
        "normal_predecessor_report_sha256":profile["original_report"]["sha256"],
        "deadline_cpu_report_sha256":profile["deadline_cpu_report"]["sha256"],
        "changes":profile["changes"],"normal_deadline_is_resource_pressure":False,
        "normal_reader_failure_recovery_connected":False}
    if (type(original_pin.get("path")) is not str or original_pin.get("sha256") != TRAINING_RUNTIME_PROFILE_SHA256
            or pins.get(original_pin["path"]) != TRAINING_RUNTIME_PROFILE_SHA256
            or canonical(observed) != canonical(expected)
            or not _source_reviewed(report,"run-lab-dfine-train-audited-v2.py",TRAINING_WRAPPER_SHA256)
            or sum(path.replace("\\","/").endswith("/"+profile["continuation"]["path"]) and sha==TRAINING_CONTINUATION_SHA256
                   for path,sha in pins.items()) != 1
            or not any(path.replace("\\","/").endswith("/"+profile["guardian"]["path"]) and sha==TRAINING_GUARD_SHA256
                       for path,sha in pins.items())
            or report.get("training_run_id") != "00000000-0000-4000-8000-9b15371571e9"):
        raise ValueError("lab_dfine_inference_audited_training_sources_changed")


def _inference_latest_checkpoint(spec, value, read_json):
    checkpoint = value["checkpoint"]
    if type(checkpoint) is not dict or set(checkpoint) != {"path", "sha256", "receipt", "commit", "pointer"}:
        raise ValueError("lab_dfine_inference_training_checkpoint_pin_required")
    _inference_pin(spec, {key: checkpoint[key] for key in ("path", "sha256")})
    sidecar = read_json(spec, _inference_pin(spec, checkpoint["receipt"]))
    report = read_json(spec, _inference_pin(spec, value["training_parent_report"]))
    validate_training_runtime_profile(spec, value, report, read_json)
    job = report.get("job_id")
    if type(job) is not str or str(UUID(job)) != job or job == spec.job_id:
        raise ValueError("lab_dfine_inference_training_job_invalid")
    receipt, audit = _prior_cleanup(report, job=job, gpu_uuid=spec.gpu_uuid, guardian_sha256=TRAINING_GUARD_SHA256)
    prior_spec = report.get("spec") or {}; command = prior_spec.get("command") or {}
    post_pin = receipt.get("training_runtime_postexit")
    post = read_json(spec, _inference_pin(spec, post_pin))
    durable = report.get("durable_checkpoint") or {}
    path = PurePosixPath(checkpoint["path"])
    if (not _source_reviewed(report, "run-lab-dfine-train-v5.py", INFERENCE_TRAIN_CLIENT_SHA256)
            or report.get("state") not in {"training_chunk_complete_and_cleanup_verified", "training_chunk_paused_and_cleanup_verified"}
            or report.get("expected_binding") != value["binding"]
            or prior_spec.get("job_id") != job or prior_spec.get("own_uid") != spec.own_uid
            or prior_spec.get("gpu_uuid") != spec.gpu_uuid
            or prior_spec.get("approved_root") != spec.approved_root or prior_spec.get("cwd") != spec.approved_root + "/" + job
            or prior_spec.get("guardian_path") != prior_spec["cwd"] + "/lab_training_guard_v5.py"
            or prior_spec.get("guardian_sha256") != TRAINING_GUARD_SHA256
            or prior_spec.get("policy", {}).get("mode") != "shared_training"
            or command.get("training_scope") != TRAINING_SCOPE
            or command.get("entrypoint") != INFERENCE_ENTRYPOINT or command.get("entrypoint_sha256") != INFERENCE_WORKER_SHA256
            or command.get("runtime_registration") != value["runtime_registration"]
            or command.get("python_executable") != spec.command.python_executable or command.get("python_sha256") != spec.command.python_sha256
            or receipt.get("training_scope") != TRAINING_SCOPE or receipt.get("training_runtime_postexit_verified") is not True
            or receipt.get("state") != ("worker_succeeded" if report.get("state") == "training_chunk_complete_and_cleanup_verified" else "worker_timeout")
            or receipt.get("runtime_registration") != value["runtime_registration"]
            or post_pin["path"] != prior_spec["cwd"] + "/guardian-runtime-postexit.json"
            or audit.get("guardian_runtime_postexit_sha256") != post_pin["sha256"]
            or audit.get("guardian_runtime_postexit") != post
            or post.get("state") != "training_runtime_postexit_verified" or post.get("job_id") != job
            or post.get("guardian_sha256") != TRAINING_GUARD_SHA256 or post.get("gpu_work_continued") is not False
            or post.get("registration") != value["runtime_registration"] or type(post.get("monitor_checks")) is not int
            or post["monitor_checks"] <= 0 or type(post.get("observed_max_monitor_gap_seconds")) not in (int, float)
            or not math.isfinite(post["observed_max_monitor_gap_seconds"])
            or not 0 <= post["observed_max_monitor_gap_seconds"] <= INFERENCE_MAX_AUDIT_GAP_SECONDS
            or type(sidecar.get("schema_version")) is not int or sidecar["schema_version"] != 1 or sidecar.get("path") != path.name
            or sidecar.get("purpose") != "training" or sidecar.get("gradients_pending") is not False
            or sidecar.get("binding") != value["binding"] or sidecar.get("settings_sha256") != value["binding"]["settings_sha256"]
            or sidecar.get("sha256") != checkpoint["sha256"]
            or any(durable.get(key) != checkpoint[key] for key in ("path", "sha256", "receipt", "commit", "pointer"))
            or durable.get("checkpoint_protocol") != CHECKPOINT_PROTOCOL
            or any(durable.get(key) != sidecar.get(key) for key in ("binding", "settings_sha256", "cursor", "updates", "committed_exposures", "purpose", "gradients_pending"))):
        raise ValueError("lab_dfine_inference_actual_trained_checkpoint_unverified")
    _inference_publication(spec, checkpoint, sidecar, audit, value["binding"], read_json, job)
    _inference_publication_closure(spec, checkpoint, audit, value["binding"], read_json, job)
    verify_fp32_metadata(sidecar)
    verify_fp32_metadata(durable)
    _training_counts(sidecar.get("cursor"), sidecar.get("updates"), sidecar.get("committed_exposures"))
    if sidecar["updates"] <= 0 or (report.get("state") == "training_chunk_complete_and_cleanup_verified") != (sidecar["cursor"] == {"epoch":40,"index":0}):
        raise ValueError("lab_dfine_inference_training_progress_invalid")
    numeric = (audit.get("numeric_diagnostics") or {}).get("value") or {}
    start = (report.get("initial_resume") or {}).get("updates", 0)
    if (type(start) is not int or sidecar["updates"] <= start or audit.get("failure_details") is not None
            or audit.get("training_failure_receipts") not in (None, []) or audit.get("fit_failure_receipts") not in (None, [])
            or numeric.get("phase") == "training_gradient_failure_recorded"):
        raise ValueError("lab_dfine_inference_training_classifier_rejected")
    if report["state"] == "training_chunk_complete_and_cleanup_verified":
        result = (audit.get("training_receipt") or {}).get("value") or {}
        verify_fp32_metadata(result)
        if (result.get("training_completed") is not True or result.get("binding") != value["binding"]
                or result.get("cursor") != {"epoch": 40, "index": 0} or type(result.get("updates")) is not int
                or result["updates"] != 2520 or type(result.get("committed_exposures")) is not int
                or result["committed_exposures"] != 39920 or result.get("checkpoint_sha256") != checkpoint["sha256"]
                or type(report.get("exit_code")) is not int or report["exit_code"] != 0):
            raise ValueError("lab_dfine_inference_training_classifier_rejected")
    readback = audit.get("checkpoint_readback") or {}; published = audit.get("checkpoint_receipt") or {}
    bounded = audit.get("bounded_owned_checkpoint_readback") or {}
    if (readback.get("path") != checkpoint["path"] or readback.get("sha256") != checkpoint["sha256"]
            or type(readback.get("bytes")) is not int or not 0 < readback["bytes"] <= 2 * GIB
            or durable.get("bytes") != readback["bytes"]
            or readback.get("deserialized") is not False or readback.get("io_priority_idle_verified") is not True
            or published.get("value") != sidecar or published.get("sha256") != checkpoint["receipt"]["sha256"]
            or bounded.get("own_unit_inactive_required") is not True or bounded.get("execution_inside_cpu_guarded_unit") is not False
            or bounded.get("source_pins_unchanged") is not True
            or type(bounded.get("observed_host_pressure_max_gap_seconds")) not in (int, float)
            or not math.isfinite(bounded["observed_host_pressure_max_gap_seconds"])
            or not 0 <= bounded["observed_host_pressure_max_gap_seconds"] <= 2):
        raise ValueError("lab_dfine_inference_actual_checkpoint_readback_required")
    if read_json is _inference_json:
        checked = _runtime_stat(_plain(checkpoint["path"]), spec.own_uid)
        if checked.st_size != readback["bytes"] or stat.S_IMODE(checked.st_mode) != 0o600:
            raise ValueError("lab_dfine_inference_checkpoint_size_or_mode_changed")


def named_epoch_checkpoint(report, epoch):
    """Validate retained raw publication facts; never relabel the latest proof.

    Payload bytes are stat-only in TRAIN's closure. DEV separately downloads
    and hashes the selected bytes and its guardian verifies readonly pins before
    importing the model. This function alone does not prove the payload SHA.
    """
    from types import SimpleNamespace
    if type(epoch) is not int or epoch not in (10, 20, 40):
        raise ValueError("lab_dfine_inference_registered_named_epoch_required")
    job = report.get("job_id")
    if type(job) is not str or str(UUID(job)) != job:
        raise ValueError("lab_dfine_inference_training_job_invalid")
    audit = report.get("post_exit_audit") or {}
    rows = {}
    for row in [audit.get("checkpoint_" + key) for key in ("pointer", "commit", "receipt")] + list(audit.get("checkpoint_related_metadata") or []):
        if type(row) is not dict or type(row.get("path")) is not str:
            raise ValueError("lab_dfine_inference_named_metadata_required")
        if row["path"] in rows and rows[row["path"]] != row:
            raise ValueError("lab_dfine_inference_named_metadata_conflict")
        rows[row["path"]] = row
    folder = PurePosixPath("/tmp/mnc-harness-1015") / job / "training"
    pointer_path = str(folder / ("epoch-%02d.checkpoint.json" % epoch))
    pointer = rows.get(pointer_path)
    if pointer is None:
        raise ValueError("lab_dfine_inference_named_epoch_not_retained")
    generation = pointer.get("value", {}).get("generation_id")
    if type(generation) is not str or _GENERATION.fullmatch(generation) is None:
        raise ValueError("lab_dfine_inference_named_generation_invalid")
    path = str(folder / "checkpoints" / (generation + ".pth"))
    selected = {"path": path}
    selected["pointer"] = {key: pointer[key] for key in ("path", "sha256")}
    for key in ("commit", "receipt"):
        row = rows.get(str(folder / "checkpoints" / (generation + "." + key + ".json")))
        if row is None:
            raise ValueError("lab_dfine_inference_named_metadata_required")
        selected[key] = {field: row[field] for field in ("path", "sha256")}
    side = rows[selected["receipt"]["path"]]["value"]
    selected["sha256"] = side.get("sha256")
    pins = {name: row.get("sha256") for name, row in rows.items()}
    pins[path] = selected["sha256"]
    spec = SimpleNamespace(approved_root="/tmp/mnc-harness-1015", own_uid=1015,
                           command=SimpleNamespace(readonly_file_pins=tuple(pins.items())))
    def retained_json(_, pin):
        row = rows.get(pin["path"])
        if row is None or row.get("sha256") != pin["sha256"]:
            raise ValueError("lab_dfine_inference_named_metadata_pin_changed")
        return row["value"]
    selected_audit = {"checkpoint_" + key: rows[selected[key]["path"]] for key in ("pointer", "commit", "receipt")}
    binding = report.get("expected_binding")
    _inference_publication(spec, selected, side, selected_audit, binding, retained_json, job)
    _inference_publication_closure(spec, selected, audit, binding, retained_json, job)
    verify_fp32_metadata(side)
    latest = report.get("durable_checkpoint") or {}
    start = (report.get("initial_resume") or {}).get("updates", 0)
    if (side.get("cursor") != {"epoch": epoch, "index": 0} or type(start) is not int
            or side.get("updates") != epoch * 63 or side.get("committed_exposures") != epoch * 998
            or not start < side["updates"] <= latest.get("updates", -1)):
        raise ValueError("lab_dfine_inference_named_epoch_progress_changed")
    return {**selected, **{key: side[key] for key in ("bytes", "binding", "settings_sha256", "cursor", "updates",
            "committed_exposures", "purpose", "gradients_pending", "checkpoint_protocol")}, **PRECISION_METADATA}


def _inference_checkpoint(spec, value, read_json):
    # Verify the unchanged original latest qualification FIRST. This is a
    # separate prerequisite; neither report nor selected named checkpoint is
    # rewritten or represented as the original latest generation.
    report = read_json(spec, _inference_pin(spec, value["training_parent_report"]))
    latest = report.get("durable_checkpoint") or {}
    original_latest = {key: latest.get(key) for key in ("path", "sha256", "receipt", "commit", "pointer")}
    if (type(latest.get("pointer")) is not dict or latest["pointer"].get("path") !=
            spec.approved_root + "/" + str(report.get("job_id")) + "/training/latest.checkpoint.json"):
        raise ValueError("lab_dfine_inference_original_latest_pointer_required")
    _inference_latest_checkpoint(spec, {**value, "checkpoint": original_latest}, read_json)
    selection = value.get("checkpoint_selection")
    keys = {"kind", "epoch", "training_run_id", "source_training_job_id", "source_chunk_index",
            "source_report_sha256", "training_identity_sha256", "training_ledger", "original_training_report"}
    if (type(selection) is not dict or set(selection) != keys
            or selection.get("kind") not in ("registered_named_epoch", "registered_latest")
            or (selection["kind"]=="registered_named_epoch" and (type(selection.get("epoch")) is not int or selection["epoch"] not in (10,20,40)))
            or (selection["kind"]=="registered_latest" and selection.get("epoch") is not None)
            or selection.get("training_run_id") != "00000000-0000-4000-8000-9b15371571e9"
            or selection["training_run_id"] != report.get("training_run_id")
            or selection.get("source_training_job_id") != report.get("job_id")
            or type(selection.get("source_chunk_index")) is not int or selection["source_chunk_index"] != report.get("chunk_index")
            or type(selection.get("training_identity_sha256")) is not str or not _SHA.fullmatch(selection["training_identity_sha256"])):
        raise ValueError("lab_dfine_inference_named_selection_invalid")
    ledger_pin = _inference_pin(spec, selection["training_ledger"])
    original_pin = _inference_pin(spec, selection["original_training_report"])
    if (ledger_pin["path"] != spec.cwd + "/training-run-ledger.json"
            or original_pin["path"] != spec.cwd + "/training-original-report.json"
            or original_pin["sha256"] != selection["source_report_sha256"]):
        raise ValueError("lab_dfine_inference_named_original_pins_changed")
    ledger = read_json(spec, ledger_pin)
    if read_json(spec, original_pin) != report:
        raise ValueError("lab_dfine_inference_original_training_report_changed")
    attempts = ledger.get("attempts")
    if (type(ledger.get("schema_version")) is not int or ledger["schema_version"] != 1 or ledger.get("training_run_id") != selection["training_run_id"]
            or ledger.get("identity_sha256") != selection["training_identity_sha256"]
            or ledger.get("active_job_id") is not None or ledger.get("active_protected_job_id") is not None
            or ledger.get("state") not in ("paused", "complete") or type(attempts) is not list or not 1 <= len(attempts) <= 512):
        raise ValueError("lab_dfine_inference_named_training_run_not_quiescent")
    matches = [row for row in attempts if type(row) is dict and row.get("job_id") == report["job_id"]]
    if (len(matches) != 1 or matches[0].get("report_sha256") != original_pin["sha256"]
            or type(matches[0].get("chunk_index")) is not int or matches[0]["chunk_index"] != selection["source_chunk_index"]
            or matches[0].get("state") != report.get("state") or matches[0].get("cleanup_verified") is not True):
        raise ValueError("lab_dfine_inference_named_original_run_membership_changed")
    if selection["kind"]=="registered_latest":
        if value["checkpoint"] != original_latest or attempts[-1]!=matches[0]:
            raise ValueError("lab_dfine_inference_latest_selected_generation_changed")
        return
    selected = named_epoch_checkpoint(report, selection["epoch"])
    if value["checkpoint"] != {key: selected[key] for key in ("path", "sha256", "receipt", "commit", "pointer")}:
        raise ValueError("lab_dfine_inference_named_selected_generation_changed")
    sidecar = read_json(spec, _inference_pin(spec, selected["receipt"]))
    audit = report["post_exit_audit"]
    rows = {row["path"]: row for row in [audit["checkpoint_" + key] for key in ("pointer", "commit", "receipt")]
            + audit.get("checkpoint_related_metadata", [])}
    selected_audit = {"checkpoint_" + key: rows[selected[key]["path"]] for key in ("pointer", "commit", "receipt")}
    _inference_pin(spec, {key: selected[key] for key in ("path", "sha256")})
    _inference_publication(spec, selected, sidecar, selected_audit, value["binding"], read_json, report["job_id"])
    _inference_publication_closure(spec, selected, audit, value["binding"], read_json, report["job_id"])


def _inference_dev_inputs(spec, value, read_json):
    plan = read_json(spec, _inference_pin(spec, value["dev_transfer_plan"]))
    registry = read_json(spec, _inference_pin(spec, value["dev_registry"]))
    batch = read_json(spec, _inference_pin(spec, value["dev_batch"]))
    request = read_json(spec, _inference_pin(spec, value["request"]))
    policy = read_json(spec, _inference_pin(spec, value["inference_policy"]))
    if (value["dev_transfer_plan"] != {"path":spec.cwd + "/dev-transfer-plan.json","sha256":DEV_PLAN_SHA256}
            or value["dev_registry"] != {"path":DEV_ROOT + "/dev-inputs.json","sha256":DEV_REGISTRY_SHA256}
            or value["inference_policy"] != {"path":DEV_ROOT + "/inference-policy.json","sha256":DEV_POLICY_SHA256}
            or value["dev_batch"] != {"path":DEV_ROOT + "/batches/batch-%02d.json" % value["batch_index"],"sha256":DEV_BATCH_SHA256[value["batch_index"]]}
            or value["request"]["path"] != spec.cwd + "/request.json"
            or plan.get("remote_root") != DEV_ROOT or plan.get("owner_uid") != spec.own_uid
            or plan.get("purpose") != "reviewed_dfine_label_free_exposed_dev175_v1"
            or plan.get("samples") != 175 or plan.get("batches") != 7 or plan.get("batch_size") != 25
            or plan.get("file_count") != 184 or plan.get("total_bytes") != 520881672
            or any(plan.get(key) is not False for key in ("ground_truth_transferred","qualified_for_final","physical_identity_verified","model_imported","gpu_used"))
            or policy != {"common_top_k":5,"comparison":"score_greater_than_or_equal","global_nms_iou":.5,
                "global_top_k":100,"image_threshold":.3,"policy_version":"dfine_native1024_stride512_global100_v1",
                "region_threshold":.1,"schema_version":1,"score_floor":.005,"scores_are_calibrated_probabilities":False,
                "source_class":0,"stride":512,"tile_size":1024}):
        raise ValueError("lab_dfine_inference_fixed_dev_protocol_changed")
    files = {row["relative_path"]:{"bytes":row["bytes"],"sha256":row["sha256"],"mode":row["mode"]} for row in plan.get("files",[])}
    if len(files) != 184 or fingerprint(files) != DEV_FILES_MAP_SHA256:
        raise ValueError("lab_dfine_inference_fixed_dev_inventory_changed")
    for doc, count in ((registry,175),(batch,25),(request,value["sample_count"])):
        if (type(doc) is not dict or set(doc) != {"schema_version","role","samples"} or type(doc["schema_version"]) is not int
                or doc["schema_version"] != 1 or doc["role"] != "DEV_INPUTS_ONLY" or type(doc["samples"]) is not list
                or len(doc["samples"]) != count):
            raise ValueError("lab_dfine_inference_label_free_request_required")
        ids = set()
        for row in doc["samples"]:
            if (type(row) is not dict or set(row) != {"sample_id","image_path","image_sha256","decoded_pixel_sha256","width","height"}
                    or any(type(row[key]) is not str or not _SHA.fullmatch(row[key]) for key in ("sample_id","image_sha256","decoded_pixel_sha256"))
                    or row["sample_id"] in ids or row["image_path"] != DEV_ROOT + "/inputs/" + row["sample_id"] + ".image"
                    or type(row["width"]) is not int or type(row["height"]) is not int or (row["width"],row["height"]) != (2448,2048)
                    or files.get("inputs/"+row["sample_id"]+".image",{}).get("sha256") != row["image_sha256"]):
                raise ValueError("lab_dfine_inference_input_descriptor_changed")
            ids.add(row["sample_id"])
    start = value["batch_index"] * 25
    if (batch["samples"] != registry["samples"][start:start+25]
            or request["samples"] != batch["samples"][value["sample_offset"]:value["sample_offset"]+value["sample_count"]]):
        raise ValueError("lab_dfine_inference_fixed_batch_membership_changed")
    for row in request["samples"]:
        _inference_pin(spec, {"path":row["image_path"],"sha256":row["image_sha256"]})
    return files


def _inference_dev_verification(spec, value, files, read_json):
    report = read_json(spec, _inference_pin(spec, value["dev_parent_report"]))
    published = read_json(spec, _inference_pin(spec, value["dev_verification_receipt"]))
    job = report.get("job_id"); prior = report.get("spec") or {}; command = prior.get("command") or {}
    if type(job) is not str or str(UUID(job)) != job or job == spec.job_id:
        raise ValueError("lab_dfine_inference_dev_verifier_job_invalid")
    receipt, audit = _prior_cleanup(report, job=job, gpu_uuid=None, guardian_sha256=BASE_GUARD_SHA256)
    result = audit.get("dev_input_verification_result") or {}
    expected_inventory = {"schema_version":1,"purpose":"fixed_dfine_uploaded_dev_inputs_inventory_v1","root":DEV_ROOT,
        "owner_uid":1015,"transfer_plan_sha256":DEV_PLAN_SHA256,"files":files,"file_count":184,"total_bytes":520881672}
    expected_args = ["--execute","--plan",spec.approved_root + "/" + job + "/transfer-plan.json","--plan-sha256",DEV_PLAN_SHA256,
        "--source-sha256",INFERENCE_DEV_VERIFIER_SHA256,"--python-sha256",spec.command.python_sha256]
    prior_pins = dict(command.get("readonly_file_pins", []))
    if (INFERENCE_DEV_VERIFIER_SHA256 is None or INFERENCE_DEV_UPLOADER_SHA256 is None
            or report.get("scenario") != "verify_dfine_dev_inputs" or type(report.get("exit_code")) is not int or report["exit_code"] != 0
            or report.get("dev_input_verification_verified") is not True
            or prior.get("job_id") != job or prior.get("own_uid") != 1015 or prior.get("approved_root") != spec.approved_root
            or prior.get("cwd") != spec.approved_root + "/" + job or prior.get("gpu_uuid") is not None
            or prior.get("guardian_sha256") != BASE_GUARD_SHA256 or prior.get("guardian_path") != prior["cwd"] + "/lab_guard.py"
            or prior.get("policy",{}).get("mode") != "cpu" or receipt.get("state") != "worker_succeeded"
            or command.get("entrypoint") != prior["cwd"] + "/verify-dfine-dev-inputs.py"
            or command.get("entrypoint_sha256") != INFERENCE_DEV_VERIFIER_SHA256
            or command.get("python_executable") != spec.command.python_executable or command.get("python_sha256") != spec.command.python_sha256
            or command.get("arguments") != expected_args
            or prior_pins.get(prior["cwd"] + "/transfer-plan.json") != DEV_PLAN_SHA256
            or prior_pins.get(prior["cwd"] + "/finalize-lab-runtime-permissions.py") != INFERENCE_INTEGRITY_HELPER_SHA256
            or value["dev_verification_receipt"]["path"] != DEV_ROOT + "/.transfer/verification-receipt.json"
            or audit.get("dev_input_verification_receipt_sha256") != value["dev_verification_receipt"]["sha256"]
            or audit.get("dev_input_verification_receipt") != published
            or result.get("verification_receipt_sha256") != value["dev_verification_receipt"]["sha256"]
            or set(published) != set(result) - {"verification_receipt_sha256"}
            or any(published[key] != result[key] for key in published if key not in {"guard_job_id","memory_trace","io_priority"})
            or published.get("state") != "dfine_dev_inputs_full_sha256_verified" or published.get("root") != DEV_ROOT
            or published.get("owner_uid") != 1015 or result.get("guard_job_id") != job
            or type(published.get("guard_job_id")) is not str or str(UUID(published["guard_job_id"])) != published["guard_job_id"]
            or published.get("transfer_plan_sha256") != DEV_PLAN_SHA256 or published.get("file_count") != 184
            or published.get("total_bytes") != 520881672 or published.get("sha256_bytes_actually_read") != 520881672
            or published.get("expected_files_fingerprint") != DEV_FILES_MAP_SHA256 or published.get("actual_files_fingerprint") != DEV_FILES_MAP_SHA256
            or published.get("inventory_sha256") != fingerprint(expected_inventory)
            or published.get("full_inventory_and_sha256_verified") is not True
            or published.get("source_sha256") != INFERENCE_DEV_VERIFIER_SHA256 or published.get("uploader_source_sha256") != INFERENCE_DEV_UPLOADER_SHA256
            or published.get("python_sha256") != spec.command.python_sha256
            or published.get("upload_owner_sha256") != INFERENCE_DEV_OWNER_SHA256
            or published.get("integrity_helper_sha256") != INFERENCE_INTEGRITY_HELPER_SHA256
            or published.get("exposed_development_inputs") is not True
            or published.get("source_manifest_sha256") != _TRAIN_SOURCE_MANIFEST
            or published.get("samples") != 175 or published.get("batches") != 7 or published.get("batch_size") != 25
            or any(published.get(key) is not False for key in ("model_loaded","package_code_imported","gpu_used","ground_truth_transferred","qualified_for_final","physical_identity_verified"))):
        raise ValueError("lab_dfine_inference_actual_full_dev_verification_required")


def validate_inference_approval(spec, *, read_json=None):
    """Verify a concrete parent-owned admission artifact; never import ML.

    Production uses private pinned bytes. read_json is a pure-test seam only.
    Missing concrete parent/verifier source registration fails closed.
    """
    read_json = read_json or _inference_json
    if spec.policy.mode != "shared_dfine_dev_inference" or spec.command.inference_scope != INFERENCE_SCOPE:
        raise ValueError("lab_dfine_inference_explicit_mode_required")
    pin = {"path":spec.command.inference_approval_pin[0],"sha256":spec.command.inference_approval_pin[1]}
    value = read_json(spec, _inference_pin(spec, pin))
    keys = {"schema_version","purpose","approved_by","evaluation_run_id","job_id","gpu_uuid","binding",
        "runtime_registration","policy_sha256","assets","checkpoint","training_parent_report","dev_parent_report",
        "dev_verification_receipt","dev_transfer_plan","dev_registry","dev_batch","request","inference_policy",
        "batch_index","sample_offset","sample_count","checkpoint_selection","training_runtime_profile"}
    if (type(value) is not dict or set(value) != keys or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or value["purpose"] != INFERENCE_SCOPE or value["approved_by"] != INFERENCE_APPROVER
            or str(UUID(value["evaluation_run_id"])) != value["evaluation_run_id"]
            or value["job_id"] != spec.job_id or value["gpu_uuid"] != spec.gpu_uuid
            or value["runtime_registration"] != asdict(spec.command.runtime_registration) or value["policy_sha256"] != spec.policy.fingerprint
            or any(type(value[key]) is not int for key in ("batch_index","sample_offset","sample_count"))
            or not 0 <= value["batch_index"] < 7 or not 0 <= value["sample_offset"] < 25
            or not 1 <= value["sample_count"] <= 25 or value["sample_offset"] + value["sample_count"] > 25
            or value["assets"] != {"path":INFERENCE_ASSETS_PATH,"sha256":INFERENCE_ASSETS_SHA256}):
        raise ValueError("lab_dfine_inference_parent_approval_invalid")
    assets = read_json(spec, _inference_pin(spec, value["assets"]))
    _inference_binding(value["binding"], assets)
    for runtime in assets["runtime_pins"]:
        _inference_pin(spec, runtime)
    _inference_checkpoint(spec, value, read_json)
    files = _inference_dev_inputs(spec, value, read_json)
    _inference_dev_verification(spec, value, files, read_json)
    expected = ("predict","--assets",INFERENCE_ASSETS_PATH,"--request",spec.cwd+"/request.json",
        "--checkpoint",value["checkpoint"]["path"],"--checkpoint-sha256",value["checkpoint"]["sha256"],
        "--device","cuda","--output",spec.cwd+"/predictions.json")
    if spec.command.arguments != expected:
        raise ValueError("lab_dfine_inference_exact_predict_arguments_required")
    return value
















def _lease_message():
    return os.read(sys.stdin.fileno(), 256) if select.select([sys.stdin.buffer], [], [], 0)[0] else None


class InferenceAuditMonitor:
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
        self.last_control = None
        self.phase = "monitor_created"
        self.last_check_phase = None
        self.max_control_read_seconds = 0.
        self.max_resource_read_seconds = 0.
        self.max_monitor_call_seconds = 0.

    def set_phase(self, phase):
        if type(phase) is not str or not re.fullmatch(r"[a-z_]{1,80}", phase):
            raise ValueError("lab_dfine_inference_audit_phase_invalid")
        self.phase = phase

    def _reader_bound(self, started, kind):
        elapsed = self.clock() - started
        if kind == "control":
            self.max_control_read_seconds = max(self.max_control_read_seconds, elapsed)
        else:
            self.max_resource_read_seconds = max(self.max_resource_read_seconds, elapsed)
        if elapsed > INFERENCE_MAX_AUDIT_GAP_SECONDS:
            raise ValueError("lab_dfine_inference_audit_" + kind + "_reader_stale")
        if self.clock() > self.deadline:
            raise ValueError("lab_dfine_inference_audit_deadline")

    def __call__(self):
        now = self.clock()
        if now > self.deadline:
            raise ValueError("lab_dfine_inference_audit_deadline")
        if self.last_check is not None and now - self.last_check < self.spec.policy.poll_seconds:
            return
        if self.last_check is not None:
            self.max_gap = max(self.max_gap, now - self.last_check)
            if self.max_gap > INFERENCE_MAX_AUDIT_GAP_SECONDS:
                raise ValueError("lab_dfine_inference_audit_monitor_stale")
        self.last_check = now
        self.last_check_phase = self.phase
        self.check_count += 1
        message = self.lease_reader()
        if message is not None:
            if not message:
                raise ValueError("lab_dfine_inference_audit_lease_eof")
            self.lease_buffer += message
            tokens = self.lease_buffer.split(b"\n"); self.lease_buffer = tokens.pop()
            if len(self.lease_buffer) > 64 or any(token != b"lease" for token in tokens):
                raise ValueError("lab_dfine_inference_audit_lease_invalid")
            if tokens:
                self.last_lease = now
        if now - self.last_lease > self.spec.policy.lease_ttl_seconds:
            raise ValueError("lab_dfine_inference_audit_lease_expired")
        reader_started = self.clock()
        control = self.controls(self.spec)
        self.last_control = asdict(control)
        self._reader_bound(reader_started, "control")
        problems = _control_reasons(control, self.spec.policy, now=self.clock(), expected_unit=self.spec.unit,
            expected_main_pid=self.guardian_pid)
        if control.members != (self.guardian_pid,):
            problems.append("dfine_inference_audit_worker_still_present")
        reader_started = self.clock()
        resources = self.resources()
        self._reader_bound(reader_started, "resource")
        problems.extend(pressure_reasons(self.baseline, resources, self.spec.policy,
            gpu_uuid=self.spec.gpu_uuid, owned_identities=self.owned, now=self.clock()))
        self.max_monitor_call_seconds = max(self.max_monitor_call_seconds, self.clock() - now)
        if self.max_monitor_call_seconds > INFERENCE_MAX_AUDIT_GAP_SECONDS:
            raise ValueError("lab_dfine_inference_audit_monitor_call_stale")
        if problems:
            raise ValueError("lab_dfine_inference_audit_resource_or_kernel_pressure")

    def evidence(self):
        return {"monitor_checks": self.check_count, "observed_max_monitor_gap_seconds": self.max_gap,
                "deadline_monotonic": self.deadline, "runtime_audit_phase": self.phase,
                "last_monitor_check_phase": self.last_check_phase,
                "max_control_read_seconds": self.max_control_read_seconds,
                "max_resource_read_seconds": self.max_resource_read_seconds,
                "max_monitor_call_seconds": self.max_monitor_call_seconds, "kernel_control_last": self.last_control}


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
    if command.get("inference_approval_pin") is not None:
        command["inference_approval_pin"] = tuple(command["inference_approval_pin"])
    if command.get("runtime_registration") is not None:
        command["runtime_registration"] = LinuxRuntimeRegistration(**command["runtime_registration"])
    return JobSpec(**{**value, "policy": GuardPolicy(**value["policy"])}, command=ReviewedCommand(**command))


def _worker_gate(spec_path):
    spec = _load_spec(spec_path)
    if (os.getuid() != spec.own_uid or hash_file(__file__) != spec.guardian_sha256
            or Path(__file__).absolute() != Path(spec.guardian_path)):
        raise ValueError("lab_worker_identity_invalid")
    if spec.policy.mode == "shared_dfine_dev_inference":
        # The guardian already streamed every pin before spawning us. Avoid a
        # second multi-GiB hash before its worker-ready monitoring handshake;
        # the reviewed worker rechecks assets/checkpoint after worker-go, while
        # the guardian actively samples all resources. Final pins are streamed
        # again in the guardian after worker exit.
        validate_inference_approval(spec)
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
                **({"inference_scope": spec.command.inference_scope} if spec.policy.mode == "shared_dfine_dev_inference" else {})})
        sys.argv = [spec.command.entrypoint, *spec.command.arguments]
        try:
            runpy.run_path(spec.command.entrypoint, run_name="__main__")
        except SystemExit as error:
            if error.code not in (None, 0):
                raise
        if registration:
            if spec.gpu_uuid:
                runtime_receipt = _registered_torch_evidence(torch, registration, runtime_receipt)
            if spec.policy.mode == "shared_dfine_dev_inference":
                # End the worker/CUDA context before the authoritative full
                # post-scan. The guardian keeps kernel/lease/pressure checks
                # running during that CPU-only scan in the reserved window.
                runtime_receipt.update(state="dfine_inference_worker_complete_pending_guardian_postexit",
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
    guard_started = time.monotonic()
    if spec.policy.mode != "shared_dfine_dev_inference":
        spec.command.verify()
    # Apply only to this guardian and inherited reviewed workers. Other users'
    # affinity and priority are never touched. Readback checks the whole unit.
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:spec.policy.cpu_cores])
    os.nice(max(0, 19 - os.getpriority(os.PRIO_PROCESS, 0)))
    nvml = NvmlReader() if spec.gpu_uuid and snapshot_reader is None else None
    reader = snapshot_reader or (lambda: read_resources(nvml))
    inference_approval = None
    if spec.policy.mode == "shared_dfine_dev_inference":
        initial_control = control_reader(spec)
        if _control_reasons(initial_control, spec.policy, now=time.monotonic(), expected_unit=spec.unit,
                            expected_main_pid=os.getpid()) or initial_control.members != (os.getpid(),):
            raise ValueError("lab_dfine_inference_kernel_limits_before_hash_unverified")
        pin_monitor = InferenceAuditMonitor(spec, baseline=reader(), control_reader=control_reader,
            snapshot_reader=reader, deadline=guard_started + spec.policy.max_runtime_seconds - INFERENCE_POSTEXIT_RESERVE_SECONDS)
        pin_monitor()
        inference_approval = spec.verify(monitor=pin_monitor)
    receipt = {"schema_version": 1, "job_id": spec.job_id, "unit": spec.unit,
               "gpu_uuid": spec.gpu_uuid,
               "guardian": asdict(read_identity(os.getpid())), "policy_sha256": spec.policy.fingerprint,
               "guardian_sha256": spec.guardian_sha256, "command_review_ref": spec.command.review_ref,
               "fit_probe_scope": spec.command.fit_probe_scope,
               "runtime_probe_scope": spec.command.runtime_probe_scope,
               "runtime_registration": asdict(spec.command.runtime_registration) if spec.command.runtime_registration else None,
               "owned_identity_keys": [], "worker_cleanup_verified": None,
               "guardian_exit_pending": True, "cleanup_verified": None}
    if inference_approval is not None:
        receipt.update(checkpoint_selection=inference_approval["checkpoint_selection"], inference_scope=INFERENCE_SCOPE, evaluation_run_id=inference_approval["evaluation_run_id"],
            batch_index=inference_approval["batch_index"], inference_approval_sha256=spec.command.inference_approval_pin[1],
            dfine_inference_postexit_reserve_seconds=INFERENCE_POSTEXIT_RESERVE_SECONDS,
            dfine_inference_compute_deadline_seconds=spec.policy.max_runtime_seconds - INFERENCE_POSTEXIT_RESERVE_SECONDS,
            dfine_inference_runtime_postexit_verified=None)
    worker = identity = control = None
    reason = "guardian_failed_before_start"
    initial_handlers = {}
    interrupted = None
    owned = {}
    last_lease = started = time.monotonic()
    lease_buffer = b""
    try:
        control = control_reader(spec)
        remember_retirements(receipt, control.retired_members)
        baseline = reader()
        current = reader()
        decision = admit_shared_job(baseline, current, spec.policy, control=control,
                                     own_unit=spec.unit, guardian_pid=os.getpid(), gpu_uuid=spec.gpu_uuid,
                                     reviewed_allocator_ref=spec.command.reviewed_allocator_ref)
        receipt["admission"] = asdict(decision)
        if inference_approval is not None:
            receipt["kernel_control_initial"] = asdict(control)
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
        _OWNED_MAIN_POPEN = {"worker": worker, "identity": identity, "spec": spec,
                             "guardian": ProcessIdentity(**receipt["guardian"]), "events": []}
        receipt["owned_identity_keys"] = recorded_owned_keys(owned, receipt, read_identity(os.getpid()))
        (root / "worker-go").write_text("run", encoding="ascii")
        last_lease = time.monotonic()
        started = guard_started if inference_approval is not None else last_lease
        lease_buffer = b""
        reason = "worker_succeeded"
        kernel_checks = 0; kernel_last = time.monotonic(); kernel_max_gap = 0.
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
            worker_limit = (spec.policy.max_runtime_seconds - INFERENCE_POSTEXIT_RESERVE_SECONDS
                            if inference_approval is not None else spec.policy.max_runtime_seconds)
            if now - started > worker_limit:
                reason = "worker_timeout"
                break
            if inference_approval is not None:
                kernel_max_gap = max(kernel_max_gap, now-kernel_last); kernel_last = now
                receipt["live_kernel_monitor"] = {"checks": kernel_checks, "observed_max_gap_seconds": kernel_max_gap}
                if kernel_max_gap > INFERENCE_MAX_AUDIT_GAP_SECONDS:
                    reason = "inference_live_kernel_monitor_stale"
                    break
            # Poll only the registered main Popen; exact-Z repair still proves two absences.
            worker.poll()
            # Read back kernel controls on every pass; weakened controls stop us.
            live_control = control_reader(spec)
            reject_retired_reappearance(live_control.members, receipt.get("retired_pids", []))
            live_control, live_members, retired = read_live_members(spec, control_reader, live_control, owned)
            remember_retirements(receipt, retired)
            kernel_checks += 1
            if inference_approval is not None:
                receipt["live_kernel_monitor"]["checks"] = kernel_checks
            problems = _control_reasons(live_control, spec.policy, now=time.monotonic(), expected_unit=spec.unit,
                                        expected_main_pid=os.getpid())
            for member in live_members:
                previous = owned.get(member.pid)
                if previous is not None and previous != member:
                    raise ValueError("lab_worker_descendant_identity_changed")
                owned[member.pid] = member
            receipt["owned_identity_keys"] = recorded_owned_keys(owned, receipt, read_identity(os.getpid()))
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
            if control:
                final_control = control_reader(spec)
                reject_retired_reappearance(final_control.members, receipt.get("retired_pids", []))
                remember_retirements(receipt, final_control.retired_members)
                receipt["kernel_control_cleanup"] = asdict(final_control)
                members = final_control.members
            else:
                members = (os.getpid(),)
            remaining = tuple(pid for pid in members if pid != os.getpid())
            if inference_approval is not None:
                final_observation = reader()
                if (not final_observation.gpu_telemetry_complete
                        or not any(gpu.uuid == spec.gpu_uuid for gpu in final_observation.gpus)):
                    raise ValueError("lab_dfine_inference_cleanup_gpu_telemetry_unverified")
                occupancy = final_observation.gpu_processes
            else:
                occupancy = reader().gpu_processes if spec.gpu_uuid else ()
            own_gpu = [process for process in occupancy if identity and
                       (process.pid, process.uid, process.start_ticks) in {value.key for value in owned.values()}]
            receipt["remaining_worker_processes"] = len(remaining)
            receipt["remaining_owned_gpu_processes"] = len(own_gpu)
            receipt["worker_cleanup_verified"] = not remaining and not own_gpu
            if inference_approval is not None and identity is not None and receipt["worker_cleanup_verified"]:
                post_path = root / "guardian-runtime-postexit.json"
                post = {"schema_version": 1, "job_id": spec.job_id, "inference_scope": INFERENCE_SCOPE,
                    "registration": asdict(spec.command.runtime_registration), "state": "verification_pending",
                    "gpu_work_continued": False, "worker": asdict(identity) if identity else None}
                deadline = min(started + spec.policy.max_runtime_seconds,
                               time.monotonic() + INFERENCE_POSTEXIT_RESERVE_SECONDS)
                monitor = InferenceAuditMonitor(spec, baseline=baseline, control_reader=control_reader,
                    snapshot_reader=reader, deadline=deadline, owned_identities=tuple(owned.values()),
                    last_lease=last_lease, lease_buffer=lease_buffer)
                try:
                    monitor()
                    verified = verify_linux_runtime(spec.command.runtime_registration, own_uid=spec.own_uid,
                        python_sha256=spec.command.python_sha256, monitor=monitor)
                    monitor()
                    spec.verify(monitor=monitor)
                    post.update(state="dfine_inference_runtime_postexit_verified", file_count=verified["file_count"],
                        site_bytes=verified["site_bytes"], guardian_sha256=spec.guardian_sha256, **monitor.evidence())
                    receipt["dfine_inference_runtime_postexit_verified"] = True
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    post.update(state="dfine_inference_runtime_postexit_unverified", failure_code=type(error).__name__, **monitor.evidence())
                    receipt["dfine_inference_runtime_postexit_verified"] = False
                _save(post_path, post)
                receipt["dfine_inference_runtime_postexit"] = {"path": str(post_path), "sha256": hash_file(post_path)}
            if inference_approval is None:
                spec.command.verify()
        except (OSError, ValueError, subprocess.SubprocessError):
            receipt["worker_cleanup_verified"] = False
        if nvml:
            nvml.close()
        for signum, handler in initial_handlers.items():
            signal.signal(signum, handler)
        receipt["state"] = reason
        receipt["main_popen_reap_events"] = list(_OWNED_MAIN_POPEN["events"]) if _OWNED_MAIN_POPEN is not None else []
        _OWNED_MAIN_POPEN = None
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
        and (receipt.get("inference_scope") is None or receipt.get("dfine_inference_runtime_postexit_verified") is True)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
