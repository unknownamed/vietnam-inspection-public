"""Actual local patch bytes/publication plus synthetic Linux facts; no SSH/ML.

Windows fixtures translate Linux UID/mode/ctime and owned CPU startup flags.
File bytes, SHA, inode/link metadata, exclusive writes and preserved old assets
remain real. The fixed production source and its parent pins are never edited.
"""

from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest


PROJECT = Path(__file__).resolve().parent.parent
PLAN = PROJECT / "runtime/dfine-development/pixel-contract-v3/patch-plan.json"
PLAN_SHA = "5825fabf78e31dd3882d7d46b9f46b652751f34ad425fa06e4c7a719c4d2a3d3"
HELPER_SHA = "8828f6de1b995de43a2378eac19710be59eff17289b11d4ff7053362ab6d2210"
PYTHON_SHA = "a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae"


def pin(raw):return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name + uuid4().hex, PROJECT / "tools" / filename)
    module = importlib.util.module_from_spec(spec);sys.modules[spec.name] = module;spec.loader.exec_module(module)
    return module


def copied_stat(info):
    fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns", "st_file_attributes")
    values = {key: getattr(info, key, 0) for key in fields}
    values.update(st_uid=1015, st_mode=stat.S_IFMT(info.st_mode) | (0o700 if stat.S_ISDIR(info.st_mode) else 0o600))
    if os.name == "nt":values["st_ctime_ns"] = values["st_mtime_ns"]
    return SimpleNamespace(**values)


@pytest.fixture
def stage():return load("_dfine_patch_stage_", "stage-dfine-worker-patch.py")


@pytest.fixture
def client():return load("_dfine_patch_parent_", "check-lab-guardian.py")


@pytest.fixture
def tree(tmp_path, monkeypatch, stage):
    base = tmp_path / "lab";assets = base / "assets";assets.mkdir(parents=True)
    cwd = base / str(uuid4());cwd.mkdir();root = assets / "dfine-pixel-contract-v3"
    old = assets / "dfine-train-seed42-v2";(old / ".transfer").mkdir(parents=True)
    (old / "untouched-weights.bin").write_bytes(b"existing original weights must stay unchanged")
    (old / "untouched-train.image").write_bytes(b"existing original image must stay unchanged")
    actual = json.loads((PROJECT / "qa-output/dfine-lab-upload/asset-verification-success.json").read_bytes())
    old_receipt = canonical(actual["post_exit_audit"]["asset_verification_receipt"])
    assert pin(old_receipt) == stage.ORIGINAL_RECEIPT_SHA
    (old / ".transfer/verification-receipt.json").write_bytes(old_receipt)
    plan = json.loads(PLAN.read_bytes());plan["root"] = str(root)
    for row in plan["files"]:
        raw = Path(row["local_path"]).read_bytes()
        assert len(raw) == row["bytes"] and pin(raw) == row["sha256"]
        (cwd / row["input_name"]).write_bytes(raw)
    (cwd / "patch-plan.json").write_bytes(canonical(plan))
    dependency = PROJECT / "tools/finalize-lab-runtime-permissions.py"
    (cwd / dependency.name).write_bytes(dependency.read_bytes())
    system_python = cwd / "fixed-system-python"
    system_python.write_bytes(b"synthetic root-owned fixed interpreter bytes\n")
    python_inode = (system_python.stat().st_dev, system_python.stat().st_ino)
    helper = load("_dfine_patch_integrity_", dependency.name)
    old_lstat, old_fstat, old_read_text = Path.lstat, os.fstat, Path.read_text
    overrides = {}
    def linux_lstat(path):
        value = copied_stat(old_lstat(path));changes = overrides.get(str(path), {})
        for key, replacement in changes.items():setattr(value, key, replacement)
        return value
    monkeypatch.setattr(Path, "lstat", linux_lstat)
    def linux_fstat(fd):
        info = old_fstat(fd);value = copied_stat(info)
        if (info.st_dev, info.st_ino) == python_inode:
            value.st_uid = 0;value.st_mode = stat.S_IFREG | 0o755
            for key, replacement in overrides.get(str(system_python), {}).items():setattr(value, key, replacement)
        return value
    monkeypatch.setattr(os, "fstat", linux_fstat)
    monkeypatch.setattr(os, "O_NOFOLLOW", getattr(os, "O_NOFOLLOW", 0), raising=False)
    monkeypatch.setattr(os, "O_NONBLOCK", getattr(os, "O_NONBLOCK", 0), raising=False)
    monkeypatch.setattr(os, "posix_fadvise", lambda *args: None, raising=False)
    monkeypatch.setattr(os, "POSIX_FADV_SEQUENTIAL", 2, raising=False)
    monkeypatch.setattr(os, "POSIX_FADV_DONTNEED", 4, raising=False)
    monkeypatch.setattr(helper.time, "sleep", lambda value: None)
    overrides[str(system_python)] = {"st_uid": 0, "st_mode": stat.S_IFREG | 0o755}
    actual_executable = sys.executable
    class Paths:
        def __call__(self, value):
            # Translate only the production allowlisted interpreter name to
            # this real fixture file; do not replace the hash/read functions.
            return system_python if str(value) in (actual_executable, "/usr/bin/python3.10") else Path(value)
        @staticmethod
        def cwd():return Path.cwd()
    monkeypatch.setattr(stage, "Path", Paths())
    monkeypatch.setattr(stage, "PYTHON_SHA", pin(system_python.read_bytes()))
    monkeypatch.setattr(helper, "idle_io", lambda: {"fixture_idle_io_verified": True})
    monkeypatch.setattr(stage, "load_primitives", lambda path: helper)
    monkeypatch.setattr(stage, "BASE", base);monkeypatch.setattr(stage, "ROOT", root)
    monkeypatch.setattr(stage, "PLAN_SHA", pin(canonical(plan)))
    monkeypatch.setattr(sys, "platform", "linux");monkeypatch.setattr(sys, "version_info", (3, 10, 0))
    flags = SimpleNamespace(**{name: getattr(sys.flags, name) for name in dir(sys.flags) if not name.startswith("_")})
    flags.isolated = flags.no_site = True
    monkeypatch.setattr(sys, "flags", flags)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(os, "getuid", lambda: 1015, raising=False)
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: {0, 1, 2, 3}, raising=False)
    monkeypatch.setattr(os, "PRIO_PROCESS", 0, raising=False)
    monkeypatch.setattr(os, "getpriority", lambda *args: 19, raising=False)
    monkeypatch.setattr(Path, "read_text", lambda path, *args, **kwargs: "1000" if path.as_posix() == "/proc/self/oom_score_adj" else old_read_text(path, *args, **kwargs))
    monkeypatch.chdir(cwd)
    original = {str(path): (path.read_bytes(), path.stat().st_mtime_ns) for path in old.rglob("*") if path.is_file()}
    args = SimpleNamespace(plan=str(cwd / "patch-plan.json"), plan_sha256=stage.PLAN_SHA, source_sha256=HELPER_SHA)
    return SimpleNamespace(stage=stage, helper=helper, args=args, base=base, root=root, old=old, cwd=cwd,
        original=original, plan=plan, overrides=overrides, system_python=system_python)


def old_preserved(tree):
    assert tree.original == {str(path): (path.read_bytes(), path.stat().st_mtime_ns) for path in tree.old.rglob("*") if path.is_file()}


def test_fixed_real_five_file_plan_and_sources_have_exact_pins(stage):
    assert pin(PLAN.read_bytes()) == PLAN_SHA
    assert pin(Path(stage.__file__).read_bytes()) == HELPER_SHA
    plan = json.loads(PLAN.read_bytes())
    assert tuple(row["relative_path"] for row in plan["files"]) == stage.MEMBERS
    assert sum(row["bytes"] for row in plan["files"]) == 60265
    for index, row in enumerate(plan["files"]):
        raw = Path(row["local_path"]).read_bytes()
        assert row["input_name"] == f"patch-{index}.bin" and row["mode"] == 0o600
        assert len(raw) == row["bytes"] and pin(raw) == row["sha256"]


def test_default_is_inert_before_dependency_or_tree_read(stage, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [stage.__file__])
    monkeypatch.setattr(stage, "execute", lambda args: pytest.fail("must not execute"))
    assert stage.main() == 0
    assert json.loads(capsys.readouterr().out)["state"] == "not_executed"


def test_actual_publish_all_five_bytes_sha_receipt_and_preserve_old_assets(tree):
    result = tree.stage.execute(tree.args)
    assert result["state"] == "dfine_worker_correction_sha256_verified"
    assert result["file_count"] == 5 and result["total_bytes"] == 60265
    assert result["model_imported"] is result["gpu_used"] is False
    assert result["original_images_copied"] == 0 and result["original_labels_or_splits_modified"] is False
    receipt_path = tree.root / ".correction-receipt.json"
    assert pin(receipt_path.read_bytes()) == result["published_receipt_sha256"]
    assert json.loads(receipt_path.read_bytes()) == {key: value for key, value in result.items() if key != "published_receipt_sha256"}
    for row in tree.plan["files"]:
        destination = tree.root / row["relative_path"]
        assert destination.read_bytes() == (tree.cwd / row["input_name"]).read_bytes()
        assert destination.stat().st_nlink == 1 and not destination.with_name(destination.name + ".new").exists()
    old_preserved(tree)


@pytest.mark.parametrize("change", ["input_same_size_tamper", "input_hardlink", "original_receipt", "plan_pin", "source_pin", "input_mode", "input_uid"])
def test_changed_owned_inputs_or_original_receipt_fail_before_new_payloads(tree, change):
    target = tree.cwd / "patch-2.bin"
    if change == "input_same_size_tamper":target.write_bytes(b"x" * target.stat().st_size)
    if change == "input_hardlink":os.link(target, tree.cwd / "external-alias")
    if change == "original_receipt":
        (tree.old / ".transfer/verification-receipt.json").write_bytes(b"{}")
        tree.original = {str(path): (path.read_bytes(), path.stat().st_mtime_ns) for path in tree.old.rglob("*") if path.is_file()}
    if change == "plan_pin":tree.args.plan_sha256 = "0" * 64
    if change == "source_pin":tree.args.source_sha256 = "0" * 64
    if change == "input_mode":tree.overrides[str(target)] = {"st_mode": stat.S_IFREG | 0o664}
    if change == "input_uid":tree.overrides[str(target)] = {"st_uid": 999}
    with pytest.raises(ValueError):tree.stage.execute(tree.args)
    assert not tree.root.exists();old_preserved(tree)


@pytest.mark.parametrize("change", ["unknown_owner", "unknown_member", "unknown_extra", "known_partial"])
def test_unknown_owned_root_files_are_preserved_without_overwrite(tree, change):
    tree.root.mkdir()
    if change == "unknown_owner":path = tree.root / ".correction-owner.json"
    elif change == "unknown_member":path = tree.root / tree.stage.MEMBERS[0]
    elif change == "known_partial":path = tree.root / ".correction-owner.json.new"
    else:path = tree.root / "unknown.bin"
    path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(b"unknown preserve me")
    before = path.read_bytes()
    with pytest.raises((ValueError, FileExistsError)):tree.stage.execute(tree.args)
    assert path.read_bytes() == before and not (tree.root / ".correction-receipt.json").exists()
    old_preserved(tree)


def test_dependency_exact_bytes_are_loaded_without_any_package_import(tree, monkeypatch):
    actual = load("_dfine_patch_dependency_loader_", "stage-dfine-worker-patch.py")
    helper = actual.load_primitives(tree.cwd)
    assert helper.READ_BYTES_PER_SECOND == 64 * 1024 ** 2
    dependency = tree.cwd / "finalize-lab-runtime-permissions.py"
    raw = dependency.read_bytes();dependency.write_bytes(raw + b"\n")
    with pytest.raises(ValueError, match="dependency_changed"):actual.load_primitives(tree.cwd)


def test_system_interpreter_uses_actual_root_owned_0755_fd_hash(tree):
    # Root owner-write0755 is valid; this must not reuse private UID1015 rules.
    with pytest.raises(ValueError, match="owner_or_mode_invalid"):
        tree.helper.checked(tree.system_python)
    assert tree.stage.system_python_hash(tree.helper) == pin(tree.system_python.read_bytes())


@pytest.mark.parametrize("change", ["foreign_uid", "group_write", "world_write", "empty", "oversize", "hardlink", "arbitrary_executable"])
def test_system_interpreter_policy_is_fixed_root_nonpublic_writable_bounded_and_unaliased(tree, monkeypatch, change):
    target = tree.system_python
    if change == "foreign_uid":tree.overrides[str(target)]["st_uid"] = 1015
    if change == "group_write":tree.overrides[str(target)]["st_mode"] = stat.S_IFREG | 0o775
    if change == "world_write":tree.overrides[str(target)]["st_mode"] = stat.S_IFREG | 0o757
    if change == "empty":target.write_bytes(b"")
    if change == "oversize":target.write_bytes(b"x" * (8 * 1024 ** 2 + 1))
    if change == "hardlink":os.link(target, tree.cwd / "interpreter-alias")
    if change == "arbitrary_executable":monkeypatch.setattr(sys, "executable", "/tmp/arbitrary-python")
    with pytest.raises(ValueError):tree.stage.system_python_hash(tree.helper)


def test_system_interpreter_fd_identity_change_is_rejected(tree, monkeypatch):
    original_fstat = os.fstat
    def changed(fd):
        value = original_fstat(fd)
        if value.st_ino == tree.system_python.stat().st_ino:value.st_mtime_ns += 1
        return value
    monkeypatch.setattr(os, "fstat", changed)
    with pytest.raises(ValueError, match="system_python_changed"):tree.stage.system_python_hash(tree.helper)


@pytest.fixture
def completion(client, monkeypatch):
    plan = json.loads(PLAN.read_bytes());job = str(uuid4())
    result = dict(schema_version=1, purpose=plan["purpose"], owner_uid=1015, root=plan["root"], plan_sha256=PLAN_SHA,
        source_sha256=HELPER_SHA, original_asset_receipt_sha256="c5685ea2756167fbeb47cf10952f7841d28620f7467bb3df906ce8fdfcf307c6",
        state="dfine_worker_correction_sha256_verified", guard_job_id=job,
        files={row["relative_path"]: dict(sha256=row["sha256"], bytes=row["bytes"]) for row in plan["files"]},
        file_count=5, total_bytes=60265, worker_sha256=plan["worker_sha256"], python_sha256=PYTHON_SHA,
        model_imported=False, gpu_used=False, original_images_copied=0, original_labels_or_splits_modified=False,
        io_priority={"fixture_idle_io_verified": True})
    published = deepcopy(result);receipt_sha = pin(canonical(published));result["published_receipt_sha256"] = receipt_sha
    report = dict(scenario="stage_dfine_worker_patch", job_id=job, exit_code=0, cleanup_verified=True, ssh_connection_closed=True,
        post_exit_audit=dict(receipt={"state": "worker_succeeded"}, worker_correction_result=result,
            worker_correction_receipt=published, worker_correction_receipt_sha256=receipt_sha))
    monkeypatch.setattr(client, "reviewed_cuda_client", lambda: SimpleNamespace(fingerprint=lambda value: pin(canonical(value))))
    return SimpleNamespace(client=client, report=report, result=result, published=published, plan=plan)


def test_parent_exact_five_file_and_published_body_completion(completion):
    assert completion.client.validate_patch_completion(completion.report) is True


@pytest.mark.parametrize("field,bad", [("schema_version", True), ("purpose", "other"), ("owner_uid", 1015.0),
    ("root", "/tmp/other"), ("source_sha256", "0" * 64), ("plan_sha256", "0" * 64), ("worker_sha256", "0" * 64),
    ("python_sha256", "0" * 64), ("original_asset_receipt_sha256", "0" * 64), ("file_count", 5.0),
    ("total_bytes", 60265.0), ("model_imported", 0), ("gpu_used", 0), ("original_images_copied", False),
    ("original_labels_or_splits_modified", 0)])
def test_parent_rejects_relabelled_result_even_with_recomputed_receipt_sha(completion, field, bad):
    tree = completion
    tree.result[field] = tree.published[field] = bad
    receipt_sha = pin(canonical(tree.published));tree.result["published_receipt_sha256"] = receipt_sha
    tree.report["post_exit_audit"]["worker_correction_receipt_sha256"] = receipt_sha
    with pytest.raises(ValueError):tree.client.validate_patch_completion(tree.report)


@pytest.mark.parametrize("change", ["worker_only", "cleanup", "ssh", "exit", "body", "body_sha", "job", "file_bytes", "file_sha", "local_plan_sha"])
def test_parent_requires_complete_fresh_cleanup_and_exact_file_inventory(completion, tmp_path, monkeypatch, change):
    tree = completion;audit = tree.report["post_exit_audit"]
    if change == "worker_only":audit["worker_correction_result"] = None
    if change == "cleanup":tree.report["cleanup_verified"] = None
    if change == "ssh":tree.report["ssh_connection_closed"] = False
    if change == "exit":tree.report["exit_code"] = 1
    if change == "body":tree.published["io_priority"] = {"changed": True}
    if change == "body_sha":audit["worker_correction_receipt_sha256"] = "0" * 64
    if change == "job":tree.result["guard_job_id"] = str(uuid4())
    if change in ("file_bytes", "file_sha"):
        key = next(iter(tree.result["files"]));field = "bytes" if change == "file_bytes" else "sha256"
        tree.result["files"][key][field] = tree.published["files"][key][field] = 0 if field == "bytes" else "0" * 64
        receipt_sha = pin(canonical(tree.published));tree.result["published_receipt_sha256"] = receipt_sha;audit["worker_correction_receipt_sha256"] = receipt_sha
    if change == "local_plan_sha":
        path = tmp_path / "runtime/dfine-development/pixel-contract-v3/patch-plan.json";path.parent.mkdir(parents=True)
        path.write_bytes(PLAN.read_bytes() + b" ");monkeypatch.setattr(tree.client, "PROJECT", tmp_path)
    with pytest.raises(ValueError):tree.client.validate_patch_completion(tree.report)
