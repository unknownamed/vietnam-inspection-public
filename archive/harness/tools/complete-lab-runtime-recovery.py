"""Complete metadata from 56 committed receipts and an independent parent plan.

No wheel archive rereads, payload writes, package/.pth execution, ML or CUDA.
Only the fixed private target and an owned CPU-guard job are supported.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
from types import ModuleType
from uuid import UUID


BASE = Path("/tmp/mnc-harness-1015")
TARGET = BASE / "environments/cuda-cp310-v1"
UID = 1015
REQUIRED_PACKAGES = 56
INSTALLER_SHA256 = "dfeb0eb638df85326dd4e6b2cb37ea93ac81f5b63c59418d8554076068931316"
PERMISSION_HELPER_SHA256 = "26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a"
PURPOSE = "independent_parent_completed56_wheel_inventory_recovery_v1"


class RecoveryError(ValueError):
    pass


def load_reviewed(path, expected, basename, cwd):
    path = Path(path)
    if path != cwd / basename or path.is_symlink():
        raise RecoveryError("fixed_reviewed_dependency_required")
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != UID or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) not in (0o600, 0o700) or info.st_size > 256 * 1024):
        raise RecoveryError("reviewed_dependency_owner_or_size_invalid")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(256 * 1024 + 1)
        after = os.fstat(stream.fileno())
    def identity(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid,
                value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    if (identity(opened) != identity(info) or identity(opened) != identity(after)
            or identity(path.lstat()) != identity(info) or hashlib.sha256(raw).hexdigest() != expected):
        raise RecoveryError("reviewed_dependency_pin_changed")
    name = "_reviewed_runtime_" + basename.replace("-", "_").replace(".", "_")
    module = ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    # Execute the exact reviewed bytes just hashed, never a second path read.
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def validate_plan(plan, lock, installer, helper):
    rows = installer.validate_lock(lock, required_count=REQUIRED_PACKAGES)
    if (type(plan) is not dict or type(plan.get("schema_version")) is not int or plan["schema_version"] != 1
            or plan.get("purpose") != PURPOSE or plan.get("target") != str(TARGET)
            or type(plan.get("owner_uid")) is not int or plan["owner_uid"] != UID
            or plan.get("installer_source_sha256") != INSTALLER_SHA256
            or plan.get("input_sha256") != lock.get("input_sha256")
            or plan.get("target_readback_sha256") != lock.get("target_readback_sha256")
            or any(plan.get(flag) is not False for flag in ("model_loaded", "package_code_imported", "gpu_used"))
            or type(plan.get("plans")) is not list or len(plan["plans"]) != REQUIRED_PACKAGES
            or type(plan.get("prior_attempts")) is not list or not 2 <= len(plan["prior_attempts"]) <= 32):
        raise RecoveryError("parent_recovery_plan_contract_invalid")
    for attempt in plan["prior_attempts"]:
        if (type(attempt) is not dict or set(attempt) != {"job_id", "report_sha256"}
                or str(UUID(attempt["job_id"])) != attempt["job_id"] or not helper.SHA.fullmatch(attempt["report_sha256"])):
            raise RecoveryError("parent_failure_history_invalid")
    expected, collisions = {}, []
    for row, parent in zip(rows, plan["plans"]):
        wheel = parent.get("plan")
        if (parent.get("name") != row["name"] or parent.get("version") != row["version"]
                or parent.get("filename") != row["filename"] or parent.get("wheel_sha256") != row["sha256"]
                or type(wheel) is not dict or wheel.get("schema_version") != 1 or wheel.get("wheel_sha256") != row["sha256"]
                or parent.get("plan_sha256") != hashlib.sha256(helper.canonical(wheel)).hexdigest()
                or wheel.get("metadata") != dict(name=row["name"], version=row["version"], requires_python=row["requires_python"],
                    requires_dist=row["requires_dist"], required_for_target=True, marker_evaluation="parent_target_marker_audit_not_recomputed_ambient")
                or type(wheel.get("entries")) is not list or not wheel["entries"] or type(wheel.get("ignored")) is not list):
            raise RecoveryError("parent_wheel_plan_changed")
        for entry in wheel["entries"]:
            relative = entry["path"]
            value = dict(bytes=entry["bytes"], sha256=entry["record_sha256"], mode=entry["mode"])
            if relative in expected:
                if relative != "nvidia/__init__.py" or value != expected[relative] or value["bytes"] != 0:
                    raise RecoveryError("parent_wheel_collision_invalid")
                collisions.append(relative)
            else:
                expected[relative] = value
    if (expected != plan.get("files") or plan.get("file_count") != len(expected)
            or plan.get("site_bytes") != sum(entry["bytes"] for entry in expected.values())
            or plan.get("tree_sha256") != hashlib.sha256(helper.canonical(expected)).hexdigest()
            or plan.get("identical_empty_namespace_collisions") != collisions):
        raise RecoveryError("parent_inventory_changed")
    return rows


def verify_receipts(plan, helper):
    directory = TARGET / ".receipts"
    helper.checked(directory, directory=True)
    expected_names = {row["wheel_sha256"] + ".json" for row in plan["plans"]}
    with os.scandir(directory) as entries:
        names = set()
        for entry in entries:
            helper.checked(Path(entry.path))
            names.add(entry.name)
    if names != expected_names:
        raise RecoveryError("all_committed_receipts_required")
    for parent in plan["plans"]:
        wheel = parent["plan"]
        receipt = helper.read_json(directory / (parent["wheel_sha256"] + ".json"), limit=16 * 1024 ** 2)
        files = {row["path"]: dict(bytes=row["bytes"], sha256=row["record_sha256"], mode=row["mode"]) for row in wheel["entries"]}
        expected = dict(schema_version=1, wheel_sha256=parent["wheel_sha256"], filename=parent["filename"],
            plan_sha256=parent["plan_sha256"], files=files, metadata=wheel["metadata"], ignored_wheel_members=wheel["ignored"])
        if receipt != expected or type(receipt.get("schema_version")) is not int:
            raise RecoveryError("committed_receipt_differs_from_parent_plan")


def publish_json(name, value, helper, cwd):
    if name not in {"requirements-audit.json", "tree-manifest.json", "completion-result.json"}:
        raise RecoveryError("fixed_metadata_filename_required")
    path = TARGET / name
    raw = helper.canonical(value)
    if path.exists() or path.is_symlink():
        if helper.read_bytes(path, limit=32 * 1024 ** 2) != raw:
            raise RecoveryError("existing_metadata_preserved_no_overwrite")
        return
    temporary = TARGET / ("." + name + "." + cwd.name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    info = helper.checked(temporary)
    os.link(temporary, path, follow_symlinks=False)
    if any((_info.st_dev, _info.st_ino, _info.st_nlink, _info.st_uid) != (info.st_dev, info.st_ino, 2, UID)
           for _info in (helper._stat(temporary), helper._stat(path))):
        raise RecoveryError("metadata_publication_identity_changed")
    temporary.unlink()
    if helper.read_bytes(path, limit=32 * 1024 ** 2) != raw:
        raise RecoveryError("metadata_publication_changed")


def recover(plan, lock, *, helper, installer, source_sha256, plan_sha256, cwd, control_mode_change=None):
    rows = validate_plan(plan, lock, installer, helper)
    helper.check_ancestors()
    owner = dict(schema_version=1, uid=UID, target=str(TARGET), lock_sha256=plan["lock_sha256"],
        source_sha256=INSTALLER_SHA256, python_sha256=plan["python_sha256"], input_sha256=plan["input_sha256"])
    if helper.read_json(TARGET / "owner.json", limit=65536, expected=hashlib.sha256(helper.canonical(owner)).hexdigest()) != owner:
        raise RecoveryError("original_installer_owner_changed")
    verify_receipts(plan, helper)
    before = installer.system_readback()
    if (any(before.get(name) != value for name, value in lock["target_environment"].items())
            or before.get("isolated") is not True or before.get("no_site") is not True
            or before.get("glibc", [None])[0] != "glibc"
            or tuple(map(int, before["glibc"][1].split(".")[:2])) < (2, 28)):
        raise RecoveryError("actual_marker_or_stdlib_environment_changed")
    helper.verify_expected_site(plan["files"], file_count=plan["file_count"], site_bytes=plan["site_bytes"],
        tree_sha256=plan["tree_sha256"], allow_open_directories=True)
    after = installer.system_readback()
    if before != after:
        raise RecoveryError("stdlib_environment_changed_during_completion")
    provenance = dict(completion_source_sha256=source_sha256, permission_helper_sha256=PERMISSION_HELPER_SHA256,
        parent_plan_sha256=plan_sha256, original_installer_source_sha256=INSTALLER_SHA256,
        job_id=cwd.name, prior_attempts=plan["prior_attempts"], wheel_archives_rehashed=False,
        original_failure_history_preserved=True)
    audit = dict(schema_version=1, required_packages=len(rows), packages=[parent["plan"]["metadata"] for parent in plan["plans"]],
        target_environment=lock["target_environment"], target_readback_sha256=plan["target_readback_sha256"],
        actual_readback_before=before, actual_readback_after=after,
        completion_provenance=provenance, marker_source="parent_pinned_linux_marker_audit_and_actual_stdlib_readback",
        hash_io_policy=dict(bytes_per_second=helper.READ_BYTES_PER_SECOND, cache_advice="SEQUENTIAL_and_per_chunk_DONTNEED", advisory_only=True),
        package_code_imported=False, model_loaded=False, gpu_used=False, gpu_ready=None)
    audit["control_mode_change"] = control_mode_change
    audit_sha = hashlib.sha256(helper.canonical(audit)).hexdigest()
    manifest = dict(schema_version=1, kind="private_linux_cp310_cuda_wheel_tree_metadata_only", owner=owner,
        files=plan["files"], tree_sha256=plan["tree_sha256"], packages=[row["name"] for row in rows],
        requirements_audit_sha256=audit_sha, completion_provenance=provenance,
        pth_processing="not_processed; future_entry_must_use_isolated_no_site_and_explicit_sys_path",
        inert_pth_files=[path for path in plan["files"] if path.endswith(".pth")], wheel_entry_scripts_executed=False,
        package_code_imported=False, model_loaded=False, gpu_used=False, gpu_ready=None)
    manifest_sha = hashlib.sha256(helper.canonical(manifest)).hexdigest()
    result = dict(schema_version=1, state="metadata_tree_recovered_from_completed_receipts", target=str(TARGET), owner_uid=UID,
        site_path=str(TARGET / "site"), source_sha256=INSTALLER_SHA256, original_installer_source_sha256=INSTALLER_SHA256,
        completion_source_sha256=source_sha256, permission_helper_sha256=PERMISSION_HELPER_SHA256, plan_sha256=plan_sha256,
        lock_sha256=plan["lock_sha256"], input_sha256=plan["input_sha256"], python_sha256=plan["python_sha256"],
        manifest_sha256=manifest_sha, requirements_audit_sha256=audit_sha, tree_sha256=plan["tree_sha256"],
        file_count=plan["file_count"], site_bytes=plan["site_bytes"], packages=len(rows), completion_provenance=provenance,
        wheel_archives_rehashed=False, payload_files_modified=0, package_code_imported=False, model_loaded=False, gpu_used=False, gpu_ready=None)
    result["control_mode_change"] = control_mode_change
    for name, value in (("requirements-audit.json", audit), ("tree-manifest.json", manifest), ("completion-result.json", result)):
        publish_json(name, value, helper, cwd)
    return {**result, "state": "metadata_tree_prepared_or_reverified"}


def execute(args):
    if (sys.platform != "linux" or sys.version_info[:2] != (3, 10) or os.getuid() != UID
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
        raise RecoveryError("isolated_no_site_linux_cp310_own_uid_required")
    cwd = Path.cwd()
    if cwd.parent != BASE or str(UUID(cwd.name)) != cwd.name or Path(args.plan) != cwd / "recovery-plan.json" or Path(args.lock) != cwd / "runtime.lock.json":
        raise RecoveryError("fixed_independent_owned_job_required")
    if (cwd.is_symlink() or cwd.lstat().st_uid != UID or stat.S_IMODE(cwd.lstat().st_mode) != 0o700
            or len(os.sched_getaffinity(0)) > 4 or os.getpriority(os.PRIO_PROCESS, 0) != 19
            or Path("/proc/self/oom_score_adj").read_text().strip() != "1000"):
        raise RecoveryError("owned_guard_cpu_controls_required")
    helper = load_reviewed(cwd / "finalize-lab-runtime-permissions.py", PERMISSION_HELPER_SHA256,
                           "finalize-lab-runtime-permissions.py", cwd)
    installer = load_reviewed(args.installer_source or cwd / "lab-runtime-prepare.py", INSTALLER_SHA256,
                              "lab-runtime-prepare.py", cwd)
    if helper.hash_file(Path(__file__)) != args.source_sha256:
        raise RecoveryError("reviewed_completion_source_changed")
    digest = hashlib.sha256()
    with Path(sys.executable).resolve().open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != args.python_sha256:
        raise RecoveryError("reviewed_interpreter_changed")
    plan = helper.read_json(args.plan, limit=32 * 1024 ** 2, expected=args.plan_sha256)
    lock = helper.read_json(args.lock, limit=4 * 1024 ** 2, expected=args.lock_sha256)
    if plan.get("lock_sha256") != args.lock_sha256 or plan.get("python_sha256") != args.python_sha256:
        raise RecoveryError("parent_lock_or_interpreter_pin_changed")
    validate_plan(plan, lock, installer, helper)
    helper.check_ancestors()
    priority = helper.idle_io()
    owner = dict(schema_version=1, uid=UID, target=str(TARGET), lock_sha256=plan["lock_sha256"],
        source_sha256=INSTALLER_SHA256, python_sha256=plan["python_sha256"], input_sha256=plan["input_sha256"])
    trace = helper.MemoryTrace(cwd)
    helper._TRACE = trace
    try:
        trace.sample(force=True)
        with helper.prepare_lock(owner) as control_mode_change:
            result = recover(plan, lock, helper=helper, installer=installer,
                source_sha256=args.source_sha256, plan_sha256=args.plan_sha256, cwd=cwd,
                control_mode_change=control_mode_change)
            result.update(io_priority=priority, memory_trace=dict(path=str(trace.path), samples_before_exit=trace.samples,
                own_cgroup=str(trace.root)), hash_io_policy=dict(bytes_per_second=helper.READ_BYTES_PER_SECOND,
                cache_advice="SEQUENTIAL_and_per_chunk_DONTNEED", advisory_only=True))
    finally:
        try:
            trace.sample(force=True)
        finally:
            trace.close()
            helper._TRACE = None
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    for name in ("plan", "plan-sha256", "lock", "lock-sha256", "source-sha256", "python-sha256", "installer-source"):
        parser.add_argument("--" + name)
    args = parser.parse_args(argv)
    if not args.execute:
        print(json.dumps(dict(state="not_executed", gpu_ready=None)))
        return 0
    if any(not getattr(args, field) for field in ("plan", "plan_sha256", "lock", "lock_sha256", "source_sha256", "python_sha256")):
        parser.error("Explicit parent plan, lock, source and interpreter pins are required")
    def stopped(signum, frame):
        raise RecoveryError("owned_completion_stopped")
    signal.signal(signal.SIGTERM, stopped)
    try:
        result, code = execute(args), 0
    except BaseException as error:
        result, code = dict(schema_version=1, state="preparation_failed", source_sha256=INSTALLER_SHA256,
            original_installer_source_sha256=INSTALLER_SHA256, completion_source_sha256=args.source_sha256,
            permission_helper_sha256=PERMISSION_HELPER_SHA256, plan_sha256=args.plan_sha256,
            failure_code=str(error) if isinstance(error, RecoveryError) or type(error).__name__ == "FinalizeError" else type(error).__name__,
            package_code_imported=False, model_loaded=False, gpu_used=False, gpu_ready=None), 1
        result["control_mode_change"] = getattr(error, "control_mode_change", None)
    cwd = Path.cwd()
    try:
        valid = cwd.parent == BASE and str(UUID(cwd.name)) == cwd.name and cwd.lstat().st_uid == UID and stat.S_IMODE(cwd.lstat().st_mode) == 0o700
    except (OSError, ValueError):
        valid = False
    if valid:
        descriptor = os.open(cwd / "runtime-result.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode())
    print(json.dumps(result))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
