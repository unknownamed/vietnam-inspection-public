"""Synthetic private-tree fixtures only; no SSH, ML imports, CUDA or model runs.

Windows cannot expose Linux UID/modes/ctime semantics. Those fields are translated
in the tree fixtures; actual bytes, inventory, hashes, inode/link metadata and
reparse points remain real. Separate stat-policy tests exercise the validator.
"""

from dataclasses import asdict, replace
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import sys
from types import SimpleNamespace

import pytest

from mnc_harness import lab_guard as guard


def encoded(value):
    return guard.canonical(value).encode()


def pin(value):
    return hashlib.sha256(value).hexdigest()


def copied_stat(info, *, uid=None, mode=None):
    keys = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size",
            "st_mtime_ns", "st_ctime_ns", "st_file_attributes")
    value = {key: getattr(info, key, 0) for key in keys}
    if os.name == "nt":
        # Windows lstat ctime means creation, while fstat may return change time.
        value["st_ctime_ns"] = value["st_mtime_ns"]
    if uid is not None:
        value["st_uid"] = uid
    if mode is not None:
        value["st_mode"] = stat.S_IFMT(info.st_mode) | mode
    return SimpleNamespace(**value)


@pytest.fixture
def runtime_tree(tmp_path, monkeypatch):
    root = tmp_path / "owned" / "environments" / "cuda-cp310-v1"
    site = root / "site"
    site.mkdir(parents=True)
    monkeypatch.setattr(guard, "_LINUX_RUNTIME_ROOT", str(root))
    uid = 1015
    overrides = {}
    original_stat, original_fstat = guard._runtime_stat, os.fstat

    def linux_stat(path, expected_uid, *, directory=False, private=True):
        info = original_stat(path, expected_uid, directory=directory, private=False)
        mode = 0o700 if private and directory else 0o755 if directory else 0o600
        values = overrides.get(str(Path(path)), {})
        info = copied_stat(info, uid=values.get("uid", uid if private else 0), mode=values.get("mode", mode))
        return guard._runtime_validate_stat(info, expected_uid, directory=directory, private=private)

    monkeypatch.setattr(guard, "_runtime_stat", linux_stat)
    monkeypatch.setattr(guard.os, "fstat", lambda fd: copied_stat(original_fstat(fd), uid=uid, mode=0o600))
    cache_advice, read_delays = [], []
    monkeypatch.setattr(guard.os, "posix_fadvise", lambda *args: cache_advice.append(args), raising=False)
    monkeypatch.setattr(guard.os, "POSIX_FADV_SEQUENTIAL", 2, raising=False)
    monkeypatch.setattr(guard.os, "POSIX_FADV_DONTNEED", 4, raising=False)
    monkeypatch.setattr(guard.time, "sleep", lambda duration: read_delays.append(duration))
    members = {
        "torch/__init__.py": b"raise AssertionError('package must not execute during verification')\n",
        "torch-2.9.1+cu128.dist-info/METADATA": b"Metadata-Version: 2.1\nName: torch\nVersion: 2.9.1+cu128\n",
        "distutils-precedence.pth": ("import pathlib; pathlib.Path(" + repr(str(tmp_path / "pth-ran")) + ").write_text('bad')\n").encode(),
    }
    for relative, value in members.items():
        path = site / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
    files = {key: {"bytes": len(value), "sha256": pin(value), "mode": 0o600} for key, value in sorted(members.items())}
    owner = dict(schema_version=1, uid=uid, target=str(root), lock_sha256="a" * 64,
                 source_sha256="b" * 64, python_sha256="c" * 64, input_sha256="d" * 64)
    audit = dict(required_packages=1, target_environment=dict(python_version="3.10", sys_platform="linux"),
                 packages=[dict(name="torch", version="2.9.1+cu128", required_for_target=True)])
    audit_bytes = encoded(audit)
    manifest = dict(schema_version=1, kind="private_linux_cp310_cuda_wheel_tree_metadata_only", owner=owner,
        files=files, tree_sha256=pin(encoded(files)), requirements_audit_sha256=pin(audit_bytes), packages=["torch"],
        pth_processing="not_processed; future_entry_must_use_isolated_no_site_and_explicit_sys_path",
        inert_pth_files=["distutils-precedence.pth"], wheel_entry_scripts_executed=False,
        package_code_imported=False, model_loaded=False, gpu_used=False, gpu_ready=None)
    (root / "owner.json").write_bytes(encoded(owner))
    (root / "requirements-audit.json").write_bytes(audit_bytes)
    (root / "tree-manifest.json").write_bytes(encoded(manifest))
    registration = guard.LinuxRuntimeRegistration(root=str(root), owner_uid=uid,
        manifest_sha256=pin(encoded(manifest)), tree_sha256=manifest["tree_sha256"],
        requirements_audit_sha256=pin(audit_bytes), lock_sha256=owner["lock_sha256"],
        installer_source_sha256=owner["source_sha256"], input_sha256=owner["input_sha256"],
        python_sha256=owner["python_sha256"], file_count=len(files), site_bytes=sum(row["bytes"] for row in files.values()),
        review_ref="fixture:parent-frozen-runtime")
    return SimpleNamespace(root=root, site=site, registration=registration, manifest=manifest,
        audit=audit, overrides=overrides, marker=tmp_path / "pth-ran", cache_advice=cache_advice, read_delays=read_delays)


def verify(tree, **changes):
    registration = replace(tree.registration, **changes) if changes else tree.registration
    return guard.verify_linux_runtime(registration, own_uid=1015, python_sha256="c" * 64)


def repin_manifest(tree):
    data = encoded(tree.manifest)
    (tree.root / "tree-manifest.json").write_bytes(data)
    tree.registration = replace(tree.registration, manifest_sha256=pin(data))


def test_registered_tree_is_fully_verified_read_only_with_inert_pth(runtime_tree):
    tree = runtime_tree
    before = {str(path): (path.read_bytes(), path.stat().st_mtime_ns) for path in tree.root.rglob("*") if path.is_file()}
    receipt = verify(tree)
    assert receipt["file_count"] == 3 and receipt["package_metadata"]["torch"]["version"] == "2.9.1+cu128"
    assert receipt["model_ready"] is None and receipt["gpu_ready"] is None
    assert receipt["package_code_imported"] is False and receipt["os_readonly_enforced"] is False
    assert receipt["inert_pth_files"] == ["distutils-precedence.pth"] and not tree.marker.exists()
    assert before == {str(path): (path.read_bytes(), path.stat().st_mtime_ns) for path in tree.root.rglob("*") if path.is_file()}


@pytest.mark.parametrize("change", ["tamper", "missing", "extra_file", "extra_directory", "hardlink", "nonowned", "mode"])
def test_runtime_tree_mutation_never_becomes_trusted(runtime_tree, change):
    tree = runtime_tree
    target = tree.site / "torch/__init__.py"
    if change == "tamper": target.write_bytes(b"x" * target.stat().st_size)
    if change == "missing": target.unlink()
    if change == "extra_file": (tree.site / "unknown.py").write_bytes(b"x")
    if change == "extra_directory": (tree.site / "unknown").mkdir()
    if change == "hardlink": os.link(target, tree.root / "external-hardlink")
    if change == "nonowned": tree.overrides[str(target)] = {"uid": 999}
    if change == "mode": tree.overrides[str(target)] = {"mode": 0o666}
    with pytest.raises(ValueError, match="lab_runtime_"):
        verify(tree)
    assert not tree.marker.exists()


def test_real_source_symlink_or_windows_junction_is_rejected(runtime_tree, tmp_path):
    tree = runtime_tree
    target = tmp_path / "outside"
    target.mkdir()
    (target / "payload.py").write_bytes(b"x")
    link = tree.site / "linked-directory"
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as error:
        if os.name != "nt" or getattr(error, "winerror", None) != 1314:
            raise
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
        assert link.lstat().st_file_attributes & 0x400
    try:
        with pytest.raises(ValueError, match="lab_runtime_link_or_special_forbidden"):
            verify(tree)
    finally:
        if link.is_symlink(): link.unlink()
        else:
            assert link.parent == tree.site and link.name == "linked-directory"
            os.rmdir(link)
    assert (target / "payload.py").read_bytes() == b"x"


@pytest.mark.parametrize("control", ["tree-manifest.json", "owner.json", "requirements-audit.json"])
def test_external_control_pins_cannot_be_replaced_by_self_consistent_tree(runtime_tree, control):
    path = runtime_tree.root / control
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="lab_runtime_(pin|file)_changed"):
        verify(runtime_tree)


@pytest.mark.parametrize("flag,value", [("model_loaded", True), ("gpu_used", 0), ("package_code_imported", None), ("gpu_ready", True)])
def test_even_parent_pinned_manifest_must_preserve_metadata_only_claims(runtime_tree, flag, value):
    runtime_tree.manifest[flag] = value
    repin_manifest(runtime_tree)
    with pytest.raises(ValueError, match="lab_runtime_manifest_contract_invalid"):
        verify(runtime_tree)


@pytest.mark.parametrize("field,value", [("root", "/tmp/candidate/site"), ("file_count", True),
    ("site_bytes", 11 * guard.GIB), ("torch_version", "other"), ("manifest_sha256", "bad")])
def test_registration_rejects_candidate_roots_and_unbounded_or_wrong_pins(runtime_tree, field, value):
    with pytest.raises(ValueError, match="lab_runtime_registration_invalid"):
        replace(runtime_tree.registration, **{field: value})


def test_owner_interpreter_and_file_count_are_bound(runtime_tree):
    for values in (dict(own_uid=999, python_sha256="c" * 64), dict(own_uid=1015, python_sha256="e" * 64)):
        with pytest.raises(ValueError, match="lab_runtime_parent_registration_mismatch"):
            guard.verify_linux_runtime(runtime_tree.registration, **values)
    with pytest.raises(ValueError, match="lab_runtime_tree_manifest_changed"):
        verify(runtime_tree, file_count=4)
    with pytest.raises(ValueError, match="lab_runtime_tree_size_changed"):
        verify(runtime_tree, site_bytes=runtime_tree.registration.site_bytes + 1)


@pytest.mark.parametrize("relative", ["../escape.py", "/absolute.py", "torch/../escape.py", "torch\\escape.py"])
def test_parent_pinned_manifest_still_cannot_escape_site(runtime_tree, relative):
    tree = runtime_tree
    entry = tree.manifest["files"].pop("torch/__init__.py")
    tree.manifest["files"][relative] = entry
    tree.manifest["tree_sha256"] = pin(encoded(tree.manifest["files"]))
    tree.registration = replace(tree.registration, tree_sha256=tree.manifest["tree_sha256"])
    repin_manifest(tree)
    with pytest.raises(ValueError, match="lab_runtime_file_manifest_invalid"):
        verify(tree)


def test_even_fully_rehashed_metadata_must_match_parent_package_versions(runtime_tree):
    tree = runtime_tree
    relative = "torch-2.9.1+cu128.dist-info/METADATA"
    value = b"Metadata-Version: 2.1\nName: torch\nVersion: 2.9.2\n"
    (tree.site / relative).write_bytes(value)
    tree.manifest["files"][relative] = dict(bytes=len(value), sha256=pin(value), mode=0o600)
    tree.manifest["tree_sha256"] = pin(encoded(tree.manifest["files"]))
    tree.registration = replace(tree.registration, tree_sha256=tree.manifest["tree_sha256"],
        site_bytes=sum(row["bytes"] for row in tree.manifest["files"].values()))
    repin_manifest(tree)
    with pytest.raises(ValueError, match="lab_runtime_distribution_metadata_changed"):
        verify(tree)


def test_control_reads_are_bounded_before_parsing(runtime_tree, monkeypatch):
    monkeypatch.setattr(guard, "_RUNTIME_MANIFEST_LIMIT", 10)
    with pytest.raises(ValueError, match="lab_runtime_control_file_too_large"):
        verify(runtime_tree)
    with pytest.raises(ValueError, match="lab_runtime_duplicate_json_key"):
        guard._runtime_json(b'{"a":1,"a":2}')


def test_stat_policy_rejects_nonowner_permissions_links_and_special_files(tmp_path):
    path = tmp_path / "data"
    path.write_bytes(b"x")
    info = copied_stat(path.lstat(), uid=1015, mode=0o600)
    assert guard._runtime_validate_stat(info, 1015) is info
    for changes in (dict(st_uid=999), dict(st_mode=stat.S_IFREG | 0o666), dict(st_nlink=2),
                    dict(st_mode=stat.S_IFLNK | 0o600), dict(st_mode=stat.S_IFIFO | 0o600)):
        with pytest.raises(ValueError, match="lab_runtime_"):
            guard._runtime_validate_stat(SimpleNamespace(**{**vars(info), **changes}), 1015)


def test_activation_requires_initial_no_site_and_adds_only_verified_site(runtime_tree, monkeypatch):
    tree = runtime_tree
    fake_sys = SimpleNamespace(platform="linux", version_info=(3, 10, 12), dont_write_bytecode=True,
        flags=SimpleNamespace(isolated=1, no_site=1), modules={}, path=["/usr/lib/python3.10"])
    monkeypatch.setattr(guard, "sys", fake_sys)
    receipt = guard._activate_linux_runtime(tree.registration, own_uid=1015, python_sha256="c" * 64)
    assert fake_sys.path == [str(tree.site), "/usr/lib/python3.10"]
    assert receipt["pth_executed"] is False and not tree.marker.exists()
    fake_sys.flags.no_site = 0
    with pytest.raises(ValueError, match="lab_runtime_isolated_no_site_startup_required"):
        guard._activate_linux_runtime(tree.registration, own_uid=1015, python_sha256="c" * 64)
    fake_sys.flags.no_site = 1
    fake_sys.modules["torch"] = object()
    with pytest.raises(ValueError, match="lab_runtime_package_import_preceded_verification"):
        guard._activate_linux_runtime(tree.registration, own_uid=1015, python_sha256="c" * 64)


def test_failed_tree_never_enters_import_path(runtime_tree, monkeypatch):
    fake_sys = SimpleNamespace(platform="linux", version_info=(3, 10, 12), dont_write_bytecode=True,
        flags=SimpleNamespace(isolated=1, no_site=1), modules={}, path=["stdlib"])
    monkeypatch.setattr(guard, "sys", fake_sys)
    (runtime_tree.site / "torch/__init__.py").write_bytes(b"changed")
    with pytest.raises(ValueError, match="lab_runtime_"):
        guard._activate_linux_runtime(runtime_tree.registration, own_uid=1015, python_sha256="c" * 64)
    assert fake_sys.path == ["stdlib"]


def test_torch_origin_and_cuda_build_are_checked_without_importing_ml(runtime_tree, monkeypatch):
    tree = runtime_tree
    synthetic_torch = SimpleNamespace(__file__=str(tree.site / "torch/__init__.py"),
        __version__="2.9.1+cu128", version=SimpleNamespace(cuda="12.8"))
    monkeypatch.setattr(guard, "sys", SimpleNamespace(modules={"torch": synthetic_torch}))
    receipt = guard._registered_torch_evidence(synthetic_torch, tree.registration, {})
    assert receipt["torch_backend"] == "cuda" and receipt["torch_version"] == "2.9.1+cu128"
    assert receipt["cuda_allocator_bootstrap_verified"] is False
    assert receipt["model_ready"] is None and receipt["gpu_ready"] is None
    synthetic_torch.version.cuda = "12.6"
    with pytest.raises(ValueError, match="lab_runtime_torch_backend_changed"):
        guard._registered_torch_evidence(synthetic_torch, tree.registration, {})
    synthetic_torch.__file__ = str(tree.root / "owner.json")
    with pytest.raises(ValueError, match="lab_runtime_import_origin_invalid"):
        guard._registered_torch_evidence(synthetic_torch, tree.registration, {})


def test_registered_gpu_argv_disables_site_and_json_roundtrip_binds_registration(runtime_tree, tmp_path):
    registration = runtime_tree.registration
    command = guard.ReviewedCommand(python_executable="/usr/bin/python3.10", python_sha256="c" * 64,
        entrypoint="/tmp/reviewed/smoke.py", entrypoint_sha256="f" * 64, review_ref="fixture:fixed",
        reviewed_allocator_ref="fixture:allocator", runtime_registration=registration)
    spec = guard.JobSpec(job_id="00000000-0000-4000-8000-2304105c0ac8", approved_root="/tmp/owned",
        cwd="/tmp/owned/00000000-0000-4000-8000-2304105c0ac8", own_uid=1015,
        guardian_path="/tmp/reviewed/lab_guard.py", guardian_sha256="e" * 64, command=command,
        policy=guard.GuardPolicy(shared_authorized_ref="fixture:shared", mode="shared_smoke"),
        gpu_uuid="GPU-00000000-0000-4000-8000-eab29fb0478d")
    path = tmp_path / "spec.json"
    path.write_bytes(encoded(asdict(spec)))
    loaded = guard._load_spec(path)
    assert loaded == spec and loaded.command.runtime_registration == registration
    assert guard._owned_worker_arguments(loaded, path)[1:4] == ["-I", "-S", "-B"]
    assert guard.systemd_launch_arguments(loaded, path)[-6:-3] == ["-I", "-S", "-B"]
    with pytest.raises(ValueError, match="lab_runtime_parent_registration_mismatch"):
        replace(spec, own_uid=999)


@pytest.mark.parametrize("script_exit", [False, True])
def test_reviewed_payload_orders_verification_allocator_entry_and_reverification(runtime_tree, tmp_path, monkeypatch, script_exit):
    events = []
    tree = runtime_tree
    receipt = dict(registration=asdict(tree.registration), model_ready=None, gpu_ready=None)
    monkeypatch.setattr(guard, "_runtime_idle_ioprio", lambda: events.append("idle_io") or {"state": "idle_verified"})
    monkeypatch.setattr(guard, "_activate_linux_runtime", lambda *args, **kwargs: events.append("verify_before") or receipt)
    monkeypatch.setattr(guard, "_registered_torch_evidence", lambda *args: events.append("backend_check") or receipt)
    monkeypatch.setattr(guard, "verify_linux_runtime", lambda *args, **kwargs:
        events.append("verify_after") or dict(registration=asdict(tree.registration), file_count=3, site_bytes=tree.registration.site_bytes))
    synthetic_torch = SimpleNamespace(set_num_threads=lambda count: events.append("threads"),
        cuda=SimpleNamespace(get_device_properties=lambda device: events.append("device") or SimpleNamespace(total_memory=49140 * guard.MIB),
                             set_per_process_memory_fraction=lambda fraction, device: events.append("fraction")))
    monkeypatch.setitem(sys.modules, "torch", synthetic_torch)
    def entry(*args, **kwargs):
        events.append("entry")
        if script_exit:
            raise SystemExit(0)
    monkeypatch.setattr(guard.runpy, "run_path", entry)
    monkeypatch.setattr(guard, "sys", SimpleNamespace(argv=[]))
    spec = SimpleNamespace(command=SimpleNamespace(runtime_registration=tree.registration, python_sha256="c" * 64,
        entrypoint="fixture.py", arguments=(), fit_probe_scope=None, runtime_probe_scope=None), own_uid=1015, cwd=str(tmp_path),
        gpu_uuid="GPU-fixture123", policy=guard.GuardPolicy(shared_authorized_ref="fixture", mode="shared_smoke"))
    assert guard._run_reviewed_payload(spec) == 0
    assert events == ["idle_io", "verify_before", "backend_check", "threads", "device", "fraction", "entry", "backend_check", "verify_after"]
    saved = json.loads((tmp_path / "runtime-receipt.json").read_text())
    assert saved["tree_reverified_after_entrypoint"] is True
    assert saved["model_ready"] is None and saved["gpu_ready"] is None


@pytest.fixture
def permission_tool(runtime_tree, monkeypatch):
    source = Path(__file__).parents[1] / "tools/finalize-lab-runtime-permissions.py"
    spec = importlib.util.spec_from_file_location("permission_finalizer_fixture", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tree = runtime_tree
    monkeypatch.setattr(module, "TARGET", tree.root)
    monkeypatch.setattr(module, "BASE", tree.root.parent.parent)
    def info(path):
        path = Path(path)
        original = path.lstat()
        private = path == module.BASE or path.is_relative_to(module.BASE)
        mode = 0o700 if stat.S_ISDIR(original.st_mode) and private else 0o755 if stat.S_ISDIR(original.st_mode) else 0o600
        override = tree.overrides.get(str(path), {})
        return copied_stat(original, uid=override.get("uid", 1015 if private else 0), mode=override.get("mode", mode))
    monkeypatch.setattr(module, "_stat", info)
    monkeypatch.setattr(module.os, "O_NOFOLLOW", getattr(module.os, "O_NOFOLLOW", 0), raising=False)
    # Actual Linux fchmod is not available on Windows; synthetic mode changes
    # exercise the surrounding full-byte validation and exact directory scope.
    changes = []
    def tighten(path, before):
        assert path.is_relative_to(tree.site)
        assert module.key(module.checked(path, directory=True, open_directories=True)) == module.key(before)
        changes.append(path)
        tree.overrides[str(path)] = {"mode": 0o700}
    monkeypatch.setattr(module, "tighten_directory", tighten)
    return SimpleNamespace(module=module, tree=tree, changes=changes)


def test_permission_finalizer_verifies_whole_tree_before_tightening_only_site_dirs(permission_tool):
    tool, tree = permission_tool.module, permission_tool.tree
    directory = tree.site / "torch"
    tree.overrides[str(directory)] = {"mode": 0o755}
    before = {str(path): path.read_bytes() for path in tree.root.rglob("*") if path.is_file()}
    result = tool.finalize_permissions(asdict(tree.registration))
    assert result["state"] == "directory_permissions_finalized"
    assert result["changed_directory_count"] == 1
    assert result["changed_directories"] == [dict(path="site/torch", before_mode="0755", after_mode="0700")]
    assert result["after_directory_mode_counts"] == {"0700": result["directory_count"]}
    assert result["full_tree_verified_before_and_after"] is True
    assert result["payload_files_modified"] == 0 and result["gpu_used"] is False
    assert result["gpu_ready"] is None and not tree.marker.exists()
    assert before == {str(path): path.read_bytes() for path in tree.root.rglob("*") if path.is_file()}
    assert tool.finalize_permissions(asdict(tree.registration))["changed_directory_count"] == 0


@pytest.mark.parametrize("defect", ["tamper", "extra", "hardlink", "nonowner", "group_writable", "root_mode"])
def test_permission_finalizer_changes_no_directory_until_all_payload_and_owner_checks_pass(permission_tool, defect):
    tool, tree = permission_tool.module, permission_tool.tree
    target = tree.site / "torch/__init__.py"
    tree.overrides[str(tree.site / "torch")] = {"mode": 0o755}
    if defect == "tamper": target.write_bytes(b"tampered")
    if defect == "extra": (tree.site / "extra.py").write_bytes(b"x")
    if defect == "hardlink": os.link(target, tree.root / "outside-hardlink")
    if defect == "nonowner": tree.overrides[str(target)] = {"uid": 999}
    if defect == "group_writable": tree.overrides[str(tree.site / "torch")] = {"mode": 0o777}
    if defect == "root_mode": tree.overrides[str(tree.root)] = {"mode": 0o755}
    with pytest.raises(tool.FinalizeError):
        tool.finalize_permissions(asdict(tree.registration))
    assert permission_tool.changes == []
    assert tree.overrides[str(tree.site / "torch")]["mode"] != 0o700


def test_permission_finalizer_rejects_actual_reparse_point_before_changes(permission_tool, tmp_path):
    tool, tree = permission_tool.module, permission_tool.tree
    target = tmp_path / "permission-outside"
    target.mkdir()
    link = tree.site / "linked"
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as error:
        if os.name != "nt" or getattr(error, "winerror", None) != 1314:
            raise
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    try:
        with pytest.raises(tool.FinalizeError, match="runtime_link_or_special_forbidden"):
            tool.finalize_permissions(asdict(tree.registration))
        assert permission_tool.changes == []
    finally:
        if link.is_symlink(): link.unlink()
        else:
            assert link.parent == tree.site and link.name == "linked"
            os.rmdir(link)
    assert target.is_dir()


def test_permission_finalizer_rejects_arbitrary_registration_and_records_partial_failure(permission_tool, monkeypatch):
    tool, tree = permission_tool.module, permission_tool.tree
    registration = asdict(tree.registration)
    with pytest.raises(tool.FinalizeError, match="fixed_parent_registration_required"):
        tool.finalize_permissions({**registration, "root": "/tmp/another-tree"})
    tree.overrides[str(tree.site / "torch")] = {"mode": 0o755}
    tree.overrides[str(tree.site / "torch-2.9.1+cu128.dist-info")] = {"mode": 0o755}
    actual = tool.tighten_directory
    def stop_after_one(path, before):
        if permission_tool.changes:
            raise tool.FinalizeError("fixture_stop")
        actual(path, before)
    monkeypatch.setattr(tool, "tighten_directory", stop_after_one)
    with pytest.raises(tool.FinalizeError, match="fixture_stop") as error:
        tool.finalize_permissions(registration)
    assert len(error.value.changed_directories) == 1
    assert len(permission_tool.changes) == 1


def test_permission_finalizer_direct_chmod_refuses_path_outside_site(permission_tool):
    tool, tree = permission_tool.module, permission_tool.tree
    source = Path(__file__).parents[1] / "tools/finalize-lab-runtime-permissions.py"
    spec = importlib.util.spec_from_file_location("permission_scope_fixture", source)
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    original.TARGET = tree.root
    with pytest.raises(original.FinalizeError, match="directory_outside_fixed_site"):
        original.tighten_directory(tree.root.parent, tree.root.parent.lstat())


def test_permission_receipt_publishes_atomically_and_preserves_prior_evidence(permission_tool):
    tool, tree = permission_tool.module, permission_tool.tree
    result = tool.finalize_permissions(asdict(tree.registration))
    result.update(source_sha256="e" * 64, python_sha256="c" * 64, registration_sha256="f" * 64)
    tool.publish_result(result)
    path = tree.root / "permissions-finalization-receipt.json"
    before = path.read_bytes(), path.stat().st_mtime_ns
    assert path.stat().st_nlink == 1
    assert result["root_receipt_sha256"] == pin(before[0])
    repeated = tool.finalize_permissions(asdict(tree.registration))
    repeated.update(source_sha256="e" * 64, python_sha256="c" * 64, registration_sha256="f" * 64)
    tool.publish_result(repeated)
    assert repeated["prior_root_receipt_preserved"] is True
    assert before == (path.read_bytes(), path.stat().st_mtime_ns)
    with pytest.raises(tool.FinalizeError, match="prior_finalization_receipt_changed"):
        tool.publish_result({**repeated, "source_sha256": "a" * 64})
    assert before == (path.read_bytes(), path.stat().st_mtime_ns)


def test_permission_finalizer_default_cli_does_no_work(permission_tool, monkeypatch, capsys):
    monkeypatch.setattr(permission_tool.module, "execute", lambda args: pytest.fail("default executed"))
    assert permission_tool.module.main([]) == 0
    assert json.loads(capsys.readouterr().out) == dict(state="not_executed", gpu_ready=None)


def test_runtime_and_cpu_hashers_limit_actual_bytes_and_advise_only_owned_fd(permission_tool):
    tool, tree = permission_tool.module, permission_tool.tree
    target = tree.root / "hash-fixture"
    value = b"x" * (1024 * 1024 + 17)
    target.write_bytes(value)
    before = guard._runtime_stat(target, 1015)
    assert guard._runtime_hash(target, 1015, before) == pin(value)
    assert tree.read_delays == pytest.approx([1024 * 1024 / (256 * 1024 ** 2), 17 / (256 * 1024 ** 2)])
    assert [(offset, size, advice) for fd, offset, size, advice in tree.cache_advice] == [
        (0, 0, os.POSIX_FADV_SEQUENTIAL), (0, 1024 * 1024, os.POSIX_FADV_DONTNEED),
        (1024 * 1024, 17, os.POSIX_FADV_DONTNEED), (0, 0, os.POSIX_FADV_DONTNEED)]
    assert len({fd for fd, *_ in tree.cache_advice}) == 1
    tree.read_delays.clear()
    tree.cache_advice.clear()
    assert tool.hash_file(target) == pin(value)
    assert sum(tree.read_delays) == pytest.approx(len(value) / (64 * 1024 ** 2))


def test_missing_native_cache_advice_fails_before_hashing(permission_tool, monkeypatch):
    tool, tree = permission_tool.module, permission_tool.tree
    target = tree.site / "torch/__init__.py"
    monkeypatch.delattr(guard.os, "posix_fadvise")
    with pytest.raises(ValueError, match="lab_runtime_cache_advice_unavailable"):
        guard._runtime_hash(target, 1015, guard._runtime_stat(target, 1015))
    with pytest.raises(tool.FinalizeError, match="cache_advice_unavailable"):
        tool.hash_file(target)
    assert tree.read_delays == [] and tree.cache_advice == []


def test_own_memory_trace_persists_observations_and_keeps_unavailable_peak_missing(permission_tool, tmp_path):
    tool = permission_tool.module
    for name, value in {"memory.current": "12345\n", "memory.stat": "anon 10\nfile 20\n", "memory.events": "oom 0\n", "memory.pressure": "full avg10=0.00\n"}.items():
        (tmp_path / name).write_bytes(value.encode())
    trace = tool.MemoryTrace.__new__(tool.MemoryTrace)
    trace.root, trace.path, trace.stream, trace.last, trace.samples = tmp_path, tmp_path / "trace.jsonl", io.BytesIO(), None, 0
    trace.sample(force=True)
    trace.sample(force=True)
    rows = [json.loads(line) for line in trace.stream.getvalue().splitlines()]
    assert len(rows) == trace.samples == 2
    assert rows[0]["values"]["memory.current"] == dict(available=True, raw="12345\n")
    assert rows[0]["values"]["memory.peak"] == dict(available=False, raw=None)
    assert rows[0]["values"]["memory.stat"]["raw"] == "anon 10\nfile 20\n"


def test_permission_gate_accepts_only_completed_origin_or_matching_explicit_recovery(permission_tool):
    tool, tree = permission_tool.module, permission_tool.tree
    registration = asdict(tree.registration)
    progress = tree.root / "progress.json"
    progress.write_bytes(encoded(dict(state="site_assembled_metadata_verified", source_sha256="b" * 64, lock_sha256="a" * 64)))
    assert tool.completed_origin(registration, finalizer_source_sha256="3" * 64) == dict(kind="original_installer_completed")
    progress.write_bytes(encoded(dict(state="failed_or_interrupted", source_sha256="b" * 64, lock_sha256="a" * 64)))
    provenance = dict(completion_source_sha256="1" * 64, permission_helper_sha256="3" * 64,
        parent_plan_sha256="2" * 64, original_installer_source_sha256="b" * 64)
    tree.manifest["completion_provenance"] = provenance
    repin_manifest(tree)
    registration = asdict(tree.registration)
    completion = dict(state="metadata_tree_recovered_from_completed_receipts", completion_provenance=provenance,
        manifest_sha256=registration["manifest_sha256"], requirements_audit_sha256=registration["requirements_audit_sha256"],
        tree_sha256=registration["tree_sha256"], file_count=registration["file_count"], site_bytes=registration["site_bytes"],
        target=registration["root"], owner_uid=1015, package_code_imported=False, model_loaded=False, gpu_used=False, gpu_ready=None)
    (tree.root / "completion-result.json").write_bytes(encoded(completion))
    assert tool.completed_origin(registration, finalizer_source_sha256="3" * 64)["kind"] == "reviewed_completed56_recovery"
    with pytest.raises(tool.FinalizeError, match="completed_installer_or_pinned_recovery_required"):
        tool.completed_origin(registration, finalizer_source_sha256="4" * 64)
    (tree.root / "completion-result.json").write_bytes(encoded({**completion, "gpu_used": True}))
    with pytest.raises(tool.FinalizeError, match="completed_installer_or_pinned_recovery_required"):
        tool.completed_origin(registration, finalizer_source_sha256="3" * 64)


@pytest.fixture
def completion_tool(permission_tool, monkeypatch):
    source = Path(__file__).parents[1] / "tools/complete-lab-runtime-recovery.py"
    spec = importlib.util.spec_from_file_location("completion_fixture", source)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    helper, tree = permission_tool.module, permission_tool.tree
    monkeypatch.setattr(tool, "BASE", helper.BASE)
    monkeypatch.setattr(tool, "TARGET", tree.root)
    monkeypatch.setattr(tool, "INSTALLER_SHA256", "b" * 64)
    monkeypatch.setattr(tool, "REQUIRED_PACKAGES", 1)
    metadata = dict(name="torch", version="2.9.1+cu128", requires_python=">=3.10", requires_dist=[],
        required_for_target=True, marker_evaluation="parent_target_marker_audit_not_recomputed_ambient")
    row = dict(name="torch", version="2.9.1+cu128", filename="torch-fixture.whl", sha256="9" * 64,
        requires_python=">=3.10", requires_dist=[])
    wheel = dict(schema_version=1, wheel_sha256=row["sha256"], entries=[dict(path=relative, member=relative,
        bytes=value["bytes"], mode=value["mode"], record_sha256=value["sha256"]) for relative, value in tree.manifest["files"].items()],
        metadata=metadata, ignored=[])
    parent = dict(name=row["name"], version=row["version"], filename=row["filename"], wheel_sha256=row["sha256"],
        plan_sha256=pin(encoded(wheel)), plan=wheel)
    lock = dict(input_sha256="d" * 64, target_readback_sha256="e" * 64,
                target_environment=dict(python_version="3.10", sys_platform="linux"))
    plan = dict(schema_version=1, purpose=tool.PURPOSE, target=str(tree.root), owner_uid=1015,
        installer_source_sha256="b" * 64, lock_sha256="a" * 64, input_sha256="d" * 64, python_sha256="c" * 64,
        target_readback_sha256="e" * 64, plans=[parent], files=tree.manifest["files"], file_count=3,
        site_bytes=tree.registration.site_bytes, tree_sha256=tree.registration.tree_sha256,
        prior_attempts=[dict(job_id="00000000-0000-4000-8000-216fd883ec40", report_sha256="1" * 64),
                        dict(job_id="00000000-0000-4000-8000-0b04bc99090f", report_sha256="2" * 64)],
        identical_empty_namespace_collisions=[], model_loaded=False, package_code_imported=False, gpu_used=False)
    def validate_lock(value, *, required_count):
        assert value == lock and required_count == 1
        return [row]
    installer = SimpleNamespace(validate_lock=validate_lock, system_readback=lambda: dict(
        **lock["target_environment"], isolated=True, no_site=True, glibc=["glibc", "2.35"]))
    receipts = tree.root / ".receipts"
    receipts.mkdir()
    receipt = dict(schema_version=1, wheel_sha256=row["sha256"], filename=row["filename"], plan_sha256=parent["plan_sha256"],
        files=plan["files"], metadata=metadata, ignored_wheel_members=[])
    receipt_path = receipts / (row["sha256"] + ".json")
    receipt_path.write_bytes(encoded(receipt))
    for name in ("tree-manifest.json", "requirements-audit.json"):
        path = tree.root / name
        assert path.parent == tree.root
        path.unlink()
    progress = tree.root / "progress.json"
    progress.write_bytes(encoded(dict(state="failed_or_interrupted", original_failure="fixture_pressure_stop")))
    cwd = helper.BASE / "00000000-0000-4000-8000-2304105c0ac8"
    cwd.mkdir()
    return SimpleNamespace(module=tool, helper=helper, tree=tree, plan=plan, lock=lock, installer=installer,
        receipt_path=receipt_path, receipt=receipt, cwd=cwd)


def recover_fixture(fixture):
    return fixture.module.recover(fixture.plan, fixture.lock, helper=fixture.helper, installer=fixture.installer,
        source_sha256="4" * 64, plan_sha256="5" * 64, cwd=fixture.cwd)


def test_completed_receipt_recovery_preserves_origin_history_and_never_rehashes_archives(completion_tool, monkeypatch):
    fixture = completion_tool
    tool, helper, tree = fixture.module, fixture.helper, fixture.tree
    wheels = tree.root / ".wheels"
    wheels.mkdir()
    (wheels / "not-read.whl").write_bytes(b"not an archive")
    before = {str(path): path.read_bytes() for path in tree.site.rglob("*") if path.is_file()}
    owner_before = (tree.root / "owner.json").read_bytes()
    history_before = (tree.root / "progress.json").read_bytes()
    receipt_before = fixture.receipt_path.read_bytes()
    hashed = []
    original = helper.hash_file
    monkeypatch.setattr(helper, "hash_file", lambda path, before=None: hashed.append(Path(path)) or original(path, before))
    result = recover_fixture(fixture)
    assert result["state"] == "metadata_tree_prepared_or_reverified"
    assert result["source_sha256"] == result["original_installer_source_sha256"] == "b" * 64
    assert result["completion_source_sha256"] == "4" * 64 and result["plan_sha256"] == "5" * 64
    assert result["completion_provenance"]["prior_attempts"] == fixture.plan["prior_attempts"]
    assert result["wheel_archives_rehashed"] is False and all(path.is_relative_to(tree.site) for path in hashed)
    assert (tree.root / "owner.json").read_bytes() == owner_before
    assert (tree.root / "progress.json").read_bytes() == history_before
    assert fixture.receipt_path.read_bytes() == receipt_before
    assert before == {str(path): path.read_bytes() for path in tree.site.rglob("*") if path.is_file()}
    assert result["manifest_sha256"] == pin((tree.root / "tree-manifest.json").read_bytes())
    assert result["requirements_audit_sha256"] == pin((tree.root / "requirements-audit.json").read_bytes())
    assert result["model_loaded"] is False and result["gpu_used"] is False and result["gpu_ready"] is None
    assert not tree.marker.exists()
    assert helper.completed_origin({**asdict(tree.registration), "manifest_sha256": result["manifest_sha256"],
        "requirements_audit_sha256": result["requirements_audit_sha256"]},
        finalizer_source_sha256=tool.PERMISSION_HELPER_SHA256)["kind"] == "reviewed_completed56_recovery"


@pytest.mark.parametrize("defect", ["missing_receipt", "extra_receipt", "receipt_plan", "receipt_metadata", "site_tamper", "site_extra"])
def test_recovery_requires_all_exact_commits_and_whole_site_before_publishing(completion_tool, defect):
    fixture = completion_tool
    if defect == "missing_receipt": fixture.receipt_path.unlink()
    if defect == "extra_receipt": (fixture.receipt_path.parent / "unknown.json").write_bytes(b"{}")
    if defect == "receipt_plan": fixture.receipt_path.write_bytes(encoded({**fixture.receipt, "plan_sha256": "6" * 64}))
    if defect == "receipt_metadata": fixture.receipt_path.write_bytes(encoded({**fixture.receipt, "metadata": {}}))
    if defect == "site_tamper": (fixture.tree.site / "torch/__init__.py").write_bytes(b"bad")
    if defect == "site_extra": (fixture.tree.site / "extra.py").write_bytes(b"bad")
    with pytest.raises((fixture.module.RecoveryError, fixture.helper.FinalizeError)):
        recover_fixture(fixture)
    assert not (fixture.tree.root / "tree-manifest.json").exists()
    assert not (fixture.tree.root / "requirements-audit.json").exists()
    assert not (fixture.tree.root / "completion-result.json").exists()


@pytest.mark.parametrize("defect", ["target", "execution_claim", "history", "wheel_pin", "inventory"])
def test_recovery_rejects_mutated_parent_contract(completion_tool, defect):
    fixture = completion_tool
    if defect == "target": fixture.plan["target"] = "/tmp/candidate"
    if defect == "execution_claim": fixture.plan["gpu_used"] = 0
    if defect == "history": fixture.plan["prior_attempts"] = []
    if defect == "wheel_pin": fixture.plan["plans"][0]["wheel_sha256"] = "6" * 64
    if defect == "inventory": fixture.plan["site_bytes"] += 1
    with pytest.raises(fixture.module.RecoveryError):
        recover_fixture(fixture)
    assert not (fixture.tree.root / "tree-manifest.json").exists()


def test_recovery_never_overwrites_conflicting_partial_metadata(completion_tool):
    fixture = completion_tool
    path = fixture.tree.root / "requirements-audit.json"
    path.write_bytes(b'{"prior":"preserve"}')
    before = path.read_bytes()
    with pytest.raises(fixture.module.RecoveryError, match="existing_metadata_preserved_no_overwrite"):
        recover_fixture(fixture)
    assert path.read_bytes() == before
    assert not (fixture.tree.root / "tree-manifest.json").exists()


def test_actual_parent56_plan_is_consistent_with_frozen_installer_metadata_only():
    project = Path(__file__).parents[1]
    def load(path, name):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    tool = load(project / "tools/complete-lab-runtime-recovery.py", "actual_parent_plan_fixture")
    helper = load(project / "tools/finalize-lab-runtime-permissions.py", "actual_parent_helper_fixture")
    installer_path = project / "tools/lab-runtime-prepare.py"
    assert pin(installer_path.read_bytes()) == tool.INSTALLER_SHA256
    assert pin((project / "tools/finalize-lab-runtime-permissions.py").read_bytes()) == tool.PERMISSION_HELPER_SHA256
    installer = load(installer_path, "actual_parent_installer_fixture")
    plan = json.loads((project / "qa-output/lab-runtime-recovery-plan-v1.json").read_bytes())
    lock = json.loads((project / "requirements/model-runtime-lab.lock.json").read_bytes())
    # The callable is Linux-only; preserve its fixed POSIX spelling on Windows.
    from pathlib import PurePosixPath
    tool.TARGET = PurePosixPath("/tmp/mnc-harness-1015/environments/cuda-cp310-v1")
    rows = tool.validate_plan(plan, lock, installer, helper)
    assert len(rows) == 56 and plan["file_count"] == 21218 and plan["site_bytes"] == 7294966618


def test_umask0002_directories_are_only_narrowed_after_full_verification(permission_tool):
    tool, tree = permission_tool.module, permission_tool.tree
    tree.overrides[str(tree.site / "torch")] = {"mode": 0o775}
    result = tool.finalize_permissions(asdict(tree.registration))
    assert result["before_directory_mode_counts"]["0775"] == 1
    assert result["changed_directories"] == [dict(path="site/torch", before_mode="0775", after_mode="0700")]
    assert result["after_directory_mode_counts"] == {"0700": result["directory_count"]}
    tree.overrides[str(tree.site / "torch")] = {"mode": 0o775}
    with pytest.raises(ValueError, match="lab_runtime_owner_or_mode_invalid"):
        verify(tree)  # The production runtime verifier remains strict.


@pytest.mark.parametrize("defect", ["nonempty", "nonowner", "hardlink", "world_write", "ancestor"])
def test_prepare_lock_normalization_rejects_unknown_or_unprotected_control_files(permission_tool, defect):
    tool, tree = permission_tool.module, permission_tool.tree
    path = tree.root / ".prepare.lock"
    path.write_bytes(b"")
    tree.overrides[str(path)] = {"mode": 0o664}
    if defect == "nonempty": path.write_bytes(b"x")
    if defect == "nonowner": tree.overrides[str(path)]["uid"] = 999
    if defect == "hardlink": os.link(path, tree.root / "other-lock-link")
    if defect == "world_write": tree.overrides[str(path)]["mode"] = 0o666
    if defect == "ancestor": tree.overrides[str(tree.root)] = {"mode": 0o755}
    with pytest.raises(tool.FinalizeError):
        with tool.prepare_lock(tree.manifest["owner"]):
            pytest.fail("unsafe control lock admitted")
    assert tree.overrides[str(path)]["mode"] != 0o600


@pytest.mark.parametrize("busy", [False, True])
def test_prepare_lock_requires_exclusive_flock_before_fd_chmod_and_records_change(permission_tool, monkeypatch, busy):
    tool, tree = permission_tool.module, permission_tool.tree
    path = tree.root / ".prepare.lock"
    path.write_bytes(b"")
    tree.overrides[str(path)] = {"mode": 0o664}
    owner = tree.manifest["owner"]
    events = []
    def owner_read(*args, **kwargs):
        events.append("owner")
        assert Path(args[0]) == tree.root / "owner.json"
        assert kwargs["expected"] == pin(encoded(owner))
        return owner
    def flock(fd, flags):
        events.append("flock")
        assert fd == 10001 and flags == 6
        if busy:
            raise BlockingIOError("fixture_busy")
    def chmod(fd, mode):
        events.append("chmod")
        assert fd == 10001 and mode == 0o600
        tree.overrides[str(path)] = {"mode": 0o600}
    with monkeypatch.context() as patch:
        patch.setattr(tool, "read_json", owner_read)
        patch.setitem(sys.modules, "fcntl", SimpleNamespace(LOCK_EX=2, LOCK_NB=4, flock=flock))
        patch.setattr(tool.os, "open", lambda *args: events.append("open") or 10001)
        patch.setattr(tool.os, "fstat", lambda fd: tool._stat(path))
        patch.setattr(tool.os, "fchmod", chmod, raising=False)
        patch.setattr(tool.os, "close", lambda fd: events.append("close"))
        if busy:
            with pytest.raises(BlockingIOError) as error:
                with tool.prepare_lock(owner):
                    pytest.fail("busy lock admitted")
            assert error.value.control_mode_change["exclusive_flock_acquired"] is False
            assert "chmod" not in events
        else:
            with tool.prepare_lock(owner) as record:
                events.append("yield")
                assert record["before_mode"] == "0664" and record["after_mode"] == "0600"
                assert record["exclusive_flock_acquired"] is True and record["changed"] is True
                assert record["bytes"] == 0 and record["payload_files_modified"] == 0
    assert events[0:3] == ["owner", "open", "flock"]
    assert events[-1] == "close"
    if not busy:
        assert events.index("owner", 1) < events.index("chmod") < events.index("yield")
