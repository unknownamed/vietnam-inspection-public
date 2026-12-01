"""Longer integrity scans must not widen arithmetic GPU/resource scope."""

from dataclasses import replace

import pytest

from mnc_harness.lab_guard import (
    GIB, GuardPolicy, JobSpec, LinuxRuntimeRegistration, ReviewedCommand,
    RUNTIME_PROBE_SCOPE, systemd_launch_arguments,
)

JOB = "00000000-0000-4000-8000-2304105c0ac8"
ROOT = "/tmp/mnc-harness-1015"
GPU = "GPU-00000000-0000-4000-8000-10eaa1d94080"


def command():
    registration = LinuxRuntimeRegistration(root=ROOT + "/environments/cuda-cp310-v1", owner_uid=1015,
        manifest_sha256="a" * 64, tree_sha256="a" * 64, requirements_audit_sha256="a" * 64,
        lock_sha256="a" * 64, installer_source_sha256="a" * 64, input_sha256="a" * 64,
        python_sha256="a" * 64, file_count=1, site_bytes=1, review_ref="explicit-pure-fixture")
    return ReviewedCommand(python_executable="/usr/bin/python3.10", python_sha256="a" * 64,
        entrypoint=ROOT + "/" + JOB + "/lab-cuda-smoke.py", entrypoint_sha256="b" * 64,
        review_ref="reviewed:fixed512-arithmetic-and-two-tree-scans", reviewed_allocator_ref="reviewed:1024MiB",
        runtime_registration=registration, runtime_probe_scope=RUNTIME_PROBE_SCOPE)


def spec(**changes):
    values = dict(job_id=JOB, approved_root=ROOT, cwd=ROOT + "/" + JOB, own_uid=1015,
        guardian_path=ROOT + "/" + JOB + "/lab_guard.py", guardian_sha256="c" * 64,
        command=command(), gpu_uuid=GPU,
        policy=GuardPolicy(shared_authorized_ref="user:sharing", mode="shared_runtime_probe", max_runtime_seconds=300))
    values.update(changes)
    return JobSpec(**values)


def test_runtime_integrity_duration_retains_small_gpu_budget_and_private_unit():
    value = spec()
    assert value.policy.gpu_budget_mib == 1024
    assert value.policy.gpu_fraction == .025
    assert value.policy.memory_max_bytes == 8 * GIB
    assert value.policy.gpu_free_reserve_mib == 16384
    args = systemd_launch_arguments(value, value.cwd + "/spec.json")
    assert "--property=UMask=0077" in args
    assert "--property=RuntimeMaxSec=310" in args


@pytest.mark.parametrize("change", [dict(gpu_budget_mib=1025), dict(gpu_fraction=.02501),
    dict(max_runtime_seconds=301), dict(gpu_context_reserve_mib=511), dict(gpu_free_reserve_mib=16383)])
def test_runtime_probe_cannot_increase_allocator_or_relax_reserves(change):
    with pytest.raises(ValueError, match="lab_policy_exceeds_reviewed_scope"):
        replace(spec().policy, **change)


@pytest.mark.parametrize("change", [dict(runtime_registration=None), dict(runtime_probe_scope=None),
                                     dict(reviewed_allocator_ref=None)])
def test_runtime_probe_requires_registered_runtime_and_exact_reviewed_scope(change):
    with pytest.raises(ValueError, match="lab_runtime_probe_scope_unverified"):
        spec(command=replace(command(), **change))


def test_other_modes_do_not_inherit_bootstrap_duration_or_marker():
    with pytest.raises(ValueError, match="lab_runtime_probe_requires_explicit_mode"):
        spec(policy=GuardPolicy(shared_authorized_ref="user:sharing", mode="shared_inference"))
    for mode, seconds in (("shared_smoke", 31), ("shared_inference", 121), ("shared_fit_probe", 301)):
        with pytest.raises(ValueError, match="lab_policy_exceeds_reviewed_scope"):
            GuardPolicy(shared_authorized_ref="user:sharing", mode=mode, max_runtime_seconds=seconds)
    with pytest.raises(ValueError, match="lab_runtime_probe_scope_unverified"):
        spec(gpu_uuid=None)
