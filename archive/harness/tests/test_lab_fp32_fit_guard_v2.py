"""Pure versioned FP32 fit scope; no SSH, process, model or CUDA execution."""

import ast
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from mnc_harness import lab_owned_worker_reap_guard as original
from mnc_harness import lab_fp32_fit_guard_v2 as guard


BASE_SHA="3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0"
FP32_SCOPE="dfine_x_fp32_micro1_one_optimizer_step_peak_only"


def test_original_frozen_source_untouched_and_full_lifecycle_ast_identical():
    assert guard.hash_file(original.__file__)==BASE_SHA
    before=Path(original.__file__).read_text(encoding="utf-8")
    after=Path(guard.__file__).read_text(encoding="utf-8")
    # Strip only the descriptive module docstring and normalize the declared
    # scope string/type literal. All executable AST must then be identical.
    old=ast.parse(before);new=ast.parse(after.replace(FP32_SCOPE,original.FIT_PROBE_SCOPE))
    assert ast.dump(ast.Module(body=old.body[1:],type_ignores=[]))==ast.dump(ast.Module(body=new.body[1:],type_ignores=[]))


@pytest.mark.parametrize("mode",["cpu","shared_smoke","shared_inference","shared_fit_probe","shared_runtime_probe"])
@pytest.mark.parametrize("change",[{}, {"max_runtime_seconds":3601},{"gpu_fraction":.251},
    {"memory_max_bytes":9*guard.GIB},{"poll_seconds":.251},{"lease_ttl_seconds":16}])
def test_every_mode_and_limit_retains_exact_base_acceptance(mode,change):
    def result(module):
        try:return asdict(module.GuardPolicy(shared_authorized_ref="explicit-fixture",mode=mode,**change))
        except ValueError as error:return str(error)
    assert result(guard)==result(original)


def make_spec(scope=FP32_SCOPE):
    job="00000000-0000-4000-8000-bd7662a5eeb4";cwd="/tmp/mnc-harness-1015/"+job
    return guard.JobSpec(job_id=job,approved_root="/tmp/mnc-harness-1015",cwd=cwd,own_uid=1015,
        guardian_path=cwd+"/lab_fp32_fit_guard_v2.py",guardian_sha256="a"*64,gpu_uuid="GPU-fixture-00000003",
        policy=guard.GuardPolicy(shared_authorized_ref="explicit-fixture",mode="shared_fit_probe",max_runtime_seconds=300,
            gpu_budget_mib=12000,gpu_fraction=.25,gpu_context_reserve_mib=1024,gpu_free_reserve_mib=16384),
        command=guard.ReviewedCommand(python_executable="/usr/bin/python3.10",python_sha256="1"*64,
            entrypoint=cwd+"/fixed-reviewed-worker.py",entrypoint_sha256="2"*64,review_ref="explicit-pure-fixture",
            reviewed_allocator_ref="explicit-fixed-fp32-profile",fit_probe_scope=scope))


def test_fp32_scope_is_explicit_and_old_amp_scope_cannot_be_silently_reused():
    spec=make_spec()
    assert spec.command.fit_probe_scope==guard.FIT_PROBE_SCOPE==FP32_SCOPE
    with pytest.raises(ValueError):make_spec(original.FIT_PROBE_SCOPE)
    with pytest.raises(ValueError):replace(spec,policy=guard.GuardPolicy(shared_authorized_ref="fixture",mode="shared_inference"))
    with pytest.raises(ValueError):replace(spec,gpu_uuid=None)
    with pytest.raises(ValueError):replace(spec,command=replace(spec.command,reviewed_allocator_ref=None))


def test_timing_cleanup_and_readonly_runtime_protection_functions_remain_exact():
    old=ast.parse(Path(original.__file__).read_text(encoding="utf-8"));new=ast.parse(Path(guard.__file__).read_text(encoding="utf-8"))
    definitions=lambda tree:{node.name:node for node in tree.body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    before,after=definitions(old),definitions(new)
    for name in ("pressure_reasons","admit_shared_job","_control_reasons","verify_linux_runtime","_runtime_hash",
        "_worker_gate","_run_reviewed_payload","run_guardian","_stop_owned","finalize_cleanup","systemd_launch_arguments"):
        assert ast.dump(before[name])==ast.dump(after[name]),name


def test_python310_syntax_and_import_are_ml_inert_and_no_training_mode_added():
    tree=ast.parse(Path(guard.__file__).read_text(encoding="utf-8"),feature_version=(3,10))
    imports={alias.name for node in tree.body if isinstance(node,ast.Import) for alias in node.names}
    assert not imports & {"torch","torchvision","numpy","paramiko"}
    with pytest.raises(ValueError):guard.GuardPolicy(shared_authorized_ref="fixture",mode="shared_training")
