"""Local synthetic bytes and transport fixtures only; no SSH, ML or CUDA.

Windows tree tests translate Linux UID/mode/ctime fields, while actual bytes,
stream hashes, inode/link counts and NTFS reparse points remain real.
"""

from copy import deepcopy
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import shutil
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest


PROJECT = Path(__file__).resolve().parent.parent


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, PROJECT / "tools" / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def uploader():
    return load("_test_dfine_upload_" + uuid4().hex, "upload-dfine-lab-assets.py")


@pytest.fixture
def verifier():
    return load("_test_dfine_verify_" + uuid4().hex, "verify-dfine-lab-assets.py")


def pin(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def plan_fixture(tmp_path, monkeypatch, uploader):
    root = tmp_path / "project"
    stage = root / "runtime/dfine-development/train-seed42-v1"
    stage.mkdir(parents=True)
    members = {"source/model.py": b"raise AssertionError('must never import')\n", "weights/model.pth": b"not a real checkpoint", "train/one.png": b"synthetic image bytes"}
    rows = []
    for name, raw in members.items():
        path = stage / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        rows.append(dict(bytes=len(raw), local_path=str(path), mode=0o600, relative_path=name,
                         remote_path=uploader.TARGET + "/" + name, sha256=pin(raw)))
    monkeypatch.setattr(uploader, "PROJECT", root)
    monkeypatch.setattr(uploader, "FILE_COUNT", len(rows))
    monkeypatch.setattr(uploader, "TOTAL_BYTES", sum(row["bytes"] for row in rows))
    monkeypatch.setattr(uploader, "QA", root / "qa-output/dfine-lab-upload")
    plan = dict(schema_version=1, purpose="reviewed_dfine_x_train_only_assets_v2", remote_root=uploader.TARGET,
        owner_uid=1015, directory_mode=0o700, file_count=len(rows), total_bytes=uploader.TOTAL_BYTES,
        transfer_bytes_per_second=uploader.RATE, required_free_reserve_bytes=uploader.RESERVE, samples=542, boxes=56,
        source_assets_preserved=True, checkpoint_deserialized=False, model_imported=False, gpu_used=False,
        files=rows, files_fingerprint=pin(uploader.canonical(rows)))
    return SimpleNamespace(root=root, stage=stage, members=members, plan=plan, upload=uploader)


def repin(plan, upload):
    plan["files_fingerprint"] = pin(upload.canonical(plan["files"]))


def test_both_default_commands_are_inert(uploader, verifier, monkeypatch, capsys):
    monkeypatch.setattr(uploader, "run_upload", lambda: pytest.fail("must not connect"))
    monkeypatch.setattr(verifier, "execute", lambda args: pytest.fail("must not inspect or execute"))
    assert uploader.main([]) == verifier.main([]) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert all(row == dict(state="not_executed", model_loaded=False, gpu_used=False) for row in rows)


def test_fixed_real_plan_metadata_and_both_derived_inventories_agree(uploader, verifier, monkeypatch):
    raw = uploader.PLAN_PATH.read_bytes()
    assert pin(raw) == uploader.PLAN_SHA256
    plan = json.loads(raw)
    inventory = uploader.validate_plan(plan, hash_payloads=False)
    helper = SimpleNamespace(canonical=uploader.canonical)
    monkeypatch.setattr(verifier, "ROOT", PurePosixPath(uploader.TARGET))
    assert verifier.expected_inventory(plan, helper) == inventory
    assert inventory["file_count"] == 701 and inventory["total_bytes"] == 1931276571
    assert pin(uploader.canonical(inventory["files"])) != plan["files_fingerprint"]


def test_local_full_bytes_checked_without_importing_source(plan_fixture):
    tree = plan_fixture
    result = tree.upload.validate_plan(tree.plan)
    assert result["files"]["source/model.py"]["sha256"] == pin(tree.members["source/model.py"])
    target = tree.stage / "weights/model.pth"
    target.write_bytes(b"x" * target.stat().st_size)
    with pytest.raises(ValueError, match="payload_pin_changed"):
        tree.upload.validate_plan(tree.plan)


@pytest.mark.parametrize("relative", ["", ".", "../escape", "/absolute", "a//b", "a/./b", "a\\b", ".transfer/evil", ".upload-owner.json", "a\nb"])
def test_plan_path_escape_or_control_collision_is_rejected(plan_fixture, relative):
    tree = plan_fixture
    tree.plan["files"][0]["relative_path"] = relative
    tree.plan["files"][0]["remote_path"] = tree.upload.TARGET + "/" + relative
    repin(tree.plan, tree.upload)
    with pytest.raises(ValueError, match="file_path_or_pin_invalid"):
        tree.upload.validate_plan(tree.plan)


def test_case_collision_is_rejected_independently_of_link_privilege(plan_fixture):
    tree = plan_fixture
    first = tree.plan["files"][0]["relative_path"]
    tree.plan["files"][1].update(relative_path=first.upper(), remote_path=tree.upload.TARGET + "/" + first.upper())
    repin(tree.plan, tree.upload)
    with pytest.raises(ValueError, match="file_path_or_pin_invalid"):
        tree.upload.validate_plan(tree.plan)


def test_actual_local_hardlink_not_accepted(plan_fixture):
    tree = plan_fixture
    os.link(tree.stage / "weights/model.pth", tree.root / "alias")
    with pytest.raises(ValueError, match="alias_or_kind_invalid"):
        tree.upload.validate_plan(tree.plan)


def test_metadata_json_is_pinned_and_duplicate_keys_rejected(plan_fixture):
    tree = plan_fixture
    path = tree.root / "control.json"
    path.write_bytes(b'{"a":1}')
    assert tree.upload.read_json(path, expected=pin(path.read_bytes())) == {"a": 1}
    with pytest.raises(ValueError, match="metadata_pin_changed"):
        tree.upload.read_json(path, expected="0" * 64)
    path.write_bytes(b'{"a":1,"a":2}')
    with pytest.raises(ValueError, match="duplicate_json"):
        tree.upload.read_json(path)


class Clock:
    def __init__(self):
        self.now = 0
        self.events = []
    def time(self):
        return self.now
    def sleep(self, delay):
        self.events.append(("sleep", delay));self.now += delay


class Sink:
    def __init__(self, clock, *, fail=False):
        self.clock, self.fail, self.closed = clock, fail, False
        self.parts = []
    def __enter__(self):return self
    def __exit__(self, *args):self.closed = True
    def settimeout(self, value):assert value == .5
    def set_pipelined(self, value):assert value is False
    def stat(self):return SimpleNamespace(st_uid=1015, st_mode=stat.S_IFREG | 0o600, st_size=sum(map(len, self.parts)))
    def write(self, raw):
        self.clock.events.append(("write", len(raw)))
        if self.fail:raise OSError("simulated write error")
        self.parts.append(raw)
    def flush(self):pass


def stream_fixture(tree, raw, *, fail=False):
    path = tree.root / "stream.bin";path.write_bytes(raw)
    clock = Clock();sink = Sink(clock, fail=fail)
    sftp = SimpleNamespace(file=lambda remote, mode: sink)
    return path, clock, sink, sftp


def test_transfer_rate_before_each_bounded_write_and_fresh_checks(plan_fixture):
    tree = plan_fixture;raw = b"z" * (tree.upload.CHUNK * 12 + 13)
    path, clock, sink, sftp = stream_fixture(tree, raw)
    checks, journal = [], []
    result = tree.upload.transfer_stream(sftp, path, "/owned/part", len(raw), pin(raw),
        check=lambda remaining: checks.append((clock.time(), remaining)), journal=journal.append,
        sleeper=clock.sleep, clock=clock.time)
    assert result == pin(raw) and b"".join(sink.parts) == raw and sink.closed
    assert max(map(len, sink.parts)) <= 256 * 1024
    events = clock.events
    assert all(events[index - 1][0] == "sleep" and events[index - 1][1] == value / tree.upload.RATE
               for index, (kind, value) in enumerate(events) if kind == "write")
    assert sum(delay for kind, delay in events if kind == "sleep") == pytest.approx(len(raw) / tree.upload.RATE)
    assert checks[0][1] == len(raw) and checks[-1][1] == 0
    assert all(b[0] - a[0] < 2 for a, b in zip(checks, checks[1:]))
    assert journal[-1]["bytes"] == len(raw)


@pytest.mark.parametrize("reason", ["contention", "stale", "write_failure", "local_pin"])
def test_transfer_stops_own_stream_preserving_partial_bytes(plan_fixture, reason):
    tree = plan_fixture;raw = b"z" * (tree.upload.CHUNK + 7)
    path, clock, sink, sftp = stream_fixture(tree, raw, fail=reason == "write_failure")
    def check(remaining):
        if reason == "contention":raise ValueError("dfine_upload_resource_stop_ours_first")
        if reason == "stale":clock.now += 1.01
    with pytest.raises((ValueError, OSError)):
        tree.upload.transfer_stream(sftp, path, "/owned/part", len(raw), "0" * 64 if reason == "local_pin" else pin(raw),
            check=check, journal=lambda row: None, sleeper=clock.sleep, clock=clock.time)
    assert sink.closed and path.read_bytes() == raw
    if reason in ("contention", "stale"):assert sink.parts == []


@pytest.mark.parametrize("field,bad", [("st_uid", 999), ("st_mode", stat.S_IFREG | 0o664), ("st_size", 1)])
def test_stream_never_writes_unknown_handle_identity(plan_fixture, field, bad):
    tree = plan_fixture;raw = b"abc";path, clock, sink, sftp = stream_fixture(tree, raw)
    values = dict(st_uid=1015, st_mode=stat.S_IFREG | 0o600, st_size=0);values[field] = bad
    sink.stat = lambda: SimpleNamespace(**values)
    with pytest.raises(ValueError, match="remote_handle_owner_mode_or_size_changed"):
        tree.upload.transfer_stream(sftp, path, "/owned/part", len(raw), pin(raw), check=lambda size: None,
            journal=lambda row: None, sleeper=clock.sleep, clock=clock.time)
    assert sink.parts == [] and sink.closed


def test_remote_resource_readback_is_typed_and_fails_closed(uploader):
    resource = dict(admitted=True, reasons=[], memory_available_bytes=40 * 1024 ** 3,
                    memory_psi_full_avg10=.1, disk_free_bytes=40 * 1024 ** 3,
                    observed_monotonic=1.2, remaining_file_bytes=123)
    value = dict(ok=True, resource=resource)
    client = SimpleNamespace(remote_json=lambda *args, **kwargs: value)
    assert uploader.remote(client, None, {}, "resource", remaining_file_bytes=123) is value
    for key, bad in (("admitted", False), ("memory_available_bytes", 0), ("memory_psi_full_avg10", float("nan")),
                     ("memory_psi_full_avg10", .51), ("disk_free_bytes", uploader.RESERVE + 122), ("observed_monotonic", None)):
        saved = resource[key];resource[key] = bad
        with pytest.raises(ValueError, match="resource_evidence_unverified"):
            uploader.remote(client, None, {}, "resource", remaining_file_bytes=123)
        resource[key] = saved


def copied_stat(info, uid, mode):
    fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns", "st_file_attributes")
    values = {key: getattr(info, key, 0) for key in fields}
    values.update(st_uid=uid, st_mode=stat.S_IFMT(info.st_mode) | mode)
    if os.name == "nt":values["st_ctime_ns"] = values["st_mtime_ns"]
    return SimpleNamespace(**values)


@pytest.fixture
def asset_tree(plan_fixture, verifier, monkeypatch):
    tree = plan_fixture
    helper = load("_test_dfine_integrity_" + uuid4().hex, "finalize-lab-runtime-permissions.py")
    base = tree.root / "lab";root = base / "assets/dfine-train-seed42-v2";root.mkdir(parents=True)
    monkeypatch.setattr(verifier, "BASE", base);monkeypatch.setattr(verifier, "ROOT", root)
    monkeypatch.setattr(verifier, "COUNT", len(tree.members));monkeypatch.setattr(verifier, "TOTAL", tree.upload.TOTAL_BYTES)
    plan = deepcopy(tree.plan);plan["remote_root"] = str(root)
    for row in plan["files"]:row["remote_path"] = str(root) + "/" + row["relative_path"]
    repin(plan, tree.upload)
    for name, raw in tree.members.items():
        path = root / name;path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(raw)
    controls = root / ".transfer";controls.mkdir()
    inventory = verifier.expected_inventory(plan, helper)
    owner = dict(schema_version=1, kind="fixed_dfine_train_asset_upload", root=str(root), owner_uid=1015,
        transfer_plan_sha256=verifier.PLAN_SHA, source_sha256="c" * 64, inventory_sha256=pin(helper.canonical(inventory)),
        file_count=len(tree.members), total_bytes=tree.upload.TOTAL_BYTES)
    (controls / "inventory.json").write_bytes(helper.canonical(inventory))
    (root / ".upload-owner.json").write_bytes(helper.canonical(owner))
    old_stat, old_fstat = helper._stat, os.fstat
    overrides, delays, advice = {}, [], []
    def linux_stat(path):
        path = Path(path);info = old_stat(path);private = path == base or path.is_relative_to(base)
        mode = 0o700 if private and stat.S_ISDIR(info.st_mode) else 0o755 if stat.S_ISDIR(info.st_mode) else 0o600
        changed = overrides.get(str(path), {})
        return copied_stat(info, changed.get("uid", 1015 if private else 0), changed.get("mode", mode))
    monkeypatch.setattr(helper, "_stat", linux_stat)
    monkeypatch.setattr(os, "fstat", lambda fd: copied_stat(old_fstat(fd), 1015, 0o600))
    monkeypatch.setattr(os, "O_NOFOLLOW", getattr(os, "O_NOFOLLOW", 0), raising=False)
    monkeypatch.setattr(os, "posix_fadvise", lambda *args: advice.append(args), raising=False)
    monkeypatch.setattr(os, "POSIX_FADV_SEQUENTIAL", 2, raising=False);monkeypatch.setattr(os, "POSIX_FADV_DONTNEED", 4, raising=False)
    monkeypatch.setattr(helper.time, "sleep", delays.append)
    return SimpleNamespace(root=root, base=base, controls=controls, plan=plan, helper=helper, verifier=verifier,
        inventory=inventory, owner=owner, overrides=overrides, delays=delays, advice=advice, cwd=base / str(uuid4()))


def verify(tree):
    return tree.verifier.verify_assets(tree.plan, helper=tree.helper, source_sha256="d" * 64, cwd=tree.cwd)


def test_actual_every_asset_byte_hash_with_bounded_cache_policy(asset_tree):
    tree = asset_tree;before = {str(path): path.read_bytes() for path in tree.root.rglob("*") if path.is_file()}
    result = verify(tree)
    assert result["state"] == "dfine_assets_full_sha256_verified"
    assert result["sha256_bytes_actually_read"] == result["total_bytes"] == tree.verifier.TOTAL
    assert result["expected_files_fingerprint"] == result["actual_files_fingerprint"]
    assert result["full_inventory_and_sha256_verified"] is True and result["model_ready"] is None
    assert all(result[name] is False for name in ("package_code_imported", "model_loaded", "gpu_used"))
    assert sum(tree.delays) == pytest.approx(tree.verifier.TOTAL / (64 * 1024 ** 2))
    assert any(row[-1] == 2 for row in tree.advice) and any(row[-1] == 4 for row in tree.advice)
    assert before == {str(path): path.read_bytes() for path in tree.root.rglob("*") if path.is_file()}


@pytest.mark.parametrize("change", ["same_size_tamper", "missing", "extra", "directory", "hardlink", "uid", "mode", "owner_pin", "inventory_pin"])
def test_full_asset_verification_never_trusts_tamper_or_alias(asset_tree, change):
    tree = asset_tree;target = tree.root / "weights/model.pth"
    if change == "same_size_tamper":target.write_bytes(b"x" * target.stat().st_size)
    if change == "missing":target.unlink()
    if change == "extra":(tree.root / "unknown.py").write_bytes(b"x")
    if change == "directory":(tree.root / "extra").mkdir()
    if change == "hardlink":os.link(target, tree.base / "outside-alias")
    if change == "uid":tree.overrides[str(target)] = {"uid": 999}
    if change == "mode":tree.overrides[str(target)] = {"mode": 0o666}
    if change == "owner_pin":
        tree.owner["inventory_sha256"] = "0" * 64;(tree.root / ".upload-owner.json").write_bytes(tree.helper.canonical(tree.owner))
    if change == "inventory_pin":(tree.controls / "inventory.json").write_bytes(b"{}")
    with pytest.raises(ValueError):verify(tree)


def test_real_source_symlink_or_ntfs_junction_is_rejected(asset_tree, tmp_path):
    tree = asset_tree;outside = tmp_path / "outside";outside.mkdir();(outside / "code.py").write_bytes(b"x")
    link = tree.root / "linked"
    try:link.symlink_to(outside, target_is_directory=True)
    except OSError as error:
        if os.name != "nt" or getattr(error, "winerror", None) != 1314:raise
        import _winapi
        _winapi.CreateJunction(str(outside), str(link))
    try:
        with pytest.raises(ValueError, match="link_or_special_forbidden"):verify(tree)
    finally:
        assert link.parent == tree.root and outside.parent == tmp_path
        if link.is_symlink():link.unlink()
        else:os.rmdir(link)


def test_already_hashed_file_metadata_changed_later_is_detected(asset_tree, monkeypatch):
    tree = asset_tree;original = tree.helper.hash_file;first = [None]
    def hash_then_mutate(path, before=None):
        actual = original(path, before)
        if first[0] is None:first[0] = Path(path)
        elif Path(path) != first[0]:first[0].write_bytes(b"x" * first[0].stat().st_size)
        return actual
    monkeypatch.setattr(tree.helper, "hash_file", hash_then_mutate)
    with pytest.raises(ValueError, match="file_changed_after_hash"):verify(tree)


def test_published_receipt_preserves_original_body_on_reverification(asset_tree):
    tree = asset_tree;result = verify(tree)
    sha = tree.verifier.publish_receipt(result, tree.helper, tree.cwd)
    path = tree.controls / "verification-receipt.json";original = path.read_bytes()
    assert pin(original) == sha
    second = dict(result, guard_job_id=str(uuid4()), memory_trace={"samples_before_publication": 2})
    assert tree.verifier.publish_receipt(second, tree.helper, tree.base / str(uuid4())) == sha
    assert path.read_bytes() == original
    with pytest.raises(ValueError, match="prior_receipt_preserved_conflict"):
        tree.verifier.publish_receipt(dict(result, actual_files_fingerprint="0" * 64), tree.helper, tree.cwd)
    assert path.read_bytes() == original


def test_verifier_checks_flags_before_any_tree_or_package_read(verifier, monkeypatch):
    monkeypatch.setattr(verifier, "load_helper", lambda path: pytest.fail("no tree read before OS proof"))
    with pytest.raises(ValueError, match="isolated_no_site_linux_cp310_required"):
        verifier.execute(SimpleNamespace())


def completed_local_report(tree, state="upload_complete_awaiting_guarded_verification"):
    upload = tree.upload;inventory = upload.validate_plan(tree.plan);attempt = str(uuid4())
    report = dict(attempt_id=attempt, state=state, source_sha256="f" * 64, transfer_plan_sha256=upload.PLAN_SHA256,
        root=upload.TARGET, owner_uid=1015, ssh_connection_closed=True, sftp_connection_closed=True,
        completed={name: {} for name in inventory["files"]}, inventory=inventory, remote_sha256_verified=False,
        model_loaded=False, gpu_used=False, upload_result=dict(file_count=upload.FILE_COUNT, total_bytes=upload.TOTAL_BYTES, remote_sha256_verified=False))
    upload.QA.mkdir(parents=True)
    path = upload.QA / (attempt + ".json");path.write_bytes(upload.canonical(report))
    (upload.QA / "transfer-status.json").write_bytes(upload.canonical(dict(attempt_id=attempt, report_sha256=pin(path.read_bytes()))))
    return report, path


def test_cached_completed_transfer_deduplicates_before_connect(plan_fixture, monkeypatch):
    tree = plan_fixture;report, path = completed_local_report(tree)
    original = tree.upload.file_hash
    monkeypatch.setattr(tree.upload, "file_hash", lambda value: "f" * 64 if Path(value) == Path(tree.upload.__file__) else original(value))
    monkeypatch.setattr(tree.upload, "load_client", lambda: pytest.fail("cached completion must not connect"))
    assert tree.upload.run_upload() == 0 and path.read_bytes() == tree.upload.canonical(report)


@pytest.mark.parametrize("change", ["incomplete", "active", "cleanup_unknown", "source", "report_bytes"])
def test_prior_transfer_unknown_or_changed_evidence_blocks_connect(plan_fixture, change):
    tree = plan_fixture;report, path = completed_local_report(tree)
    if change == "incomplete":report["completed"].pop(next(iter(report["completed"])))
    if change == "active":report["state"] = "connected_owned_transfer"
    if change == "cleanup_unknown":report["ssh_connection_closed"] = None
    if change == "source":report["source_sha256"] = "e" * 64
    path.write_bytes(tree.upload.canonical(report))
    if change != "report_bytes":
        (tree.upload.QA / "transfer-status.json").write_bytes(tree.upload.canonical(dict(attempt_id=report["attempt_id"], report_sha256=pin(path.read_bytes()))))
    else:path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="dfine_upload_"):tree.upload.prior_status("f" * 64)


def fake_cuda_report(tree, monkeypatch):
    upload = tree.upload
    folder = tree.root / "qa-output/lab-cuda-smoke";folder.mkdir(parents=True)
    job = str(uuid4());registration = {"root": "fixed-test-runtime"}
    report = dict(job_id=job, state="cuda_arithmetic_and_cleanup_verified", cleanup_verified=True,
        exit_code=0, ssh_connection_closed=True, spec=dict(command=dict(runtime_registration=registration)),
        source_pins={str(tree.root / "tools/run-lab-cuda-smoke.py"): upload.CLIENT_SHA256,
                     str(tree.root / "mnc_harness/lab_guard.py"): upload.GUARD_SHA256},
        post_exit_audit=dict(unit_inactive=True, receipt=dict(state="worker_succeeded"),
            cuda_result=dict(state="cuda_arithmetic_verified", cuda_math_passed=True, model_loaded=False, training_performed=False),
            runtime_receipt=dict(state="completed_runtime_reverified", tree_reverified_after_entrypoint=True, registration=registration)))
    original = folder / (job + ".json");original.write_bytes(upload.canonical(report))
    pointer = folder / "success.json"
    pointer.write_bytes(upload.canonical(dict(report, original_report_sha256=pin(original.read_bytes()))))
    client = SimpleNamespace(reconstruct_spec=lambda data: SimpleNamespace(guardian_sha256=upload.GUARD_SHA256),
                             evaluate_cleanup=lambda audit, spec: dict(cleanup_verified=True))
    return report, pointer, original, client


def test_success_cuda_gate_requires_full_posthash_and_cleanup(plan_fixture, monkeypatch):
    tree = plan_fixture;report, pointer, original, client = fake_cuda_report(tree, monkeypatch)
    assert tree.upload.cuda_evidence(client)["job_id"] == report["job_id"]
    for section, field, bad in ((report, "cleanup_verified", None), (report, "ssh_connection_closed", False),
            (report["post_exit_audit"]["runtime_receipt"], "tree_reverified_after_entrypoint", False),
            (report["post_exit_audit"]["cuda_result"], "cuda_math_passed", False),
            (report["post_exit_audit"]["cuda_result"], "model_loaded", True)):
        old = section[field];section[field] = bad
        original.write_bytes(tree.upload.canonical(report))
        pointer.write_bytes(tree.upload.canonical(dict(report, original_report_sha256=pin(original.read_bytes()))))
        with pytest.raises(ValueError, match="successful_cleaned_cuda_required"):tree.upload.cuda_evidence(client)
        section[field] = old
    original.write_bytes(tree.upload.canonical(report))
    pointer.write_bytes(tree.upload.canonical(dict(report, original_report_sha256="0" * 64)))
    with pytest.raises(ValueError, match="success_pointer_changed"):tree.upload.cuda_evidence(client)


@pytest.mark.parametrize("failure", [None, "contention", "write_failure", "interrupt"])
def test_whole_upload_closes_only_own_connections_and_preserves_attempt(plan_fixture, monkeypatch, failure):
    tree = plan_fixture;upload = tree.upload
    plan_path = tree.root / "transfer-plan.json";plan_path.write_bytes(upload.canonical(tree.plan))
    monkeypatch.setattr(upload, "PLAN_PATH", plan_path);monkeypatch.setattr(upload, "PLAN_SHA256", pin(plan_path.read_bytes()))
    original_hash = upload.file_hash
    monkeypatch.setattr(upload, "file_hash", lambda value: "f" * 64 if Path(value) == Path(upload.__file__) else original_hash(value))
    monkeypatch.setattr(upload, "cuda_evidence", lambda module: dict(job_id=str(uuid4()), verified_fixture=True))
    sinks, clock = {}, Clock()
    def opened(path, mode):
        assert mode == "r+b"
        sink = Sink(clock, fail=failure == "write_failure");sinks[path] = sink;return sink
    sftp = SimpleNamespace(file=opened, closed=False)
    sftp.get_channel = lambda: SimpleNamespace(settimeout=lambda value: None)
    sftp.close = lambda: setattr(sftp, "closed", True)
    client = SimpleNamespace(open_sftp=lambda: sftp, closed=False)
    client.close = lambda: setattr(client, "closed", True)
    client.get_transport = lambda: SimpleNamespace(is_active=lambda: not client.closed)
    module = SimpleNamespace(connect=lambda: client)
    monkeypatch.setattr(upload, "load_client", lambda: module)
    def remote(module, connection, owner, op, **data):
        assert connection is client and owner["owner_uid"] == 1015
        if op == "setup":return dict(inventory_present=True)
        if op == "status":return dict(completed={})
        if op == "prepare":return dict(path="/fixture/owned-partial/" + data["relative_path"], identity={"uid": 1015})
        if op == "resource":
            if failure == "contention":raise ValueError("dfine_upload_resource_stop_ours_first")
            if failure == "interrupt":raise KeyboardInterrupt()
            return {}
        if op == "commit":return dict(record=dict(remote_sha256_verified=False, relative_path=data["relative_path"]))
        if op == "finish":return dict(state="upload_complete_awaiting_guarded_verification", file_count=upload.FILE_COUNT,
                                      total_bytes=upload.TOTAL_BYTES, remote_sha256_verified=False)
        pytest.fail(op)
    monkeypatch.setattr(upload, "remote", remote)
    assert upload.run_upload() == (0 if failure is None else 2)
    assert sftp.closed and client.closed and not (upload.QA / ".upload.lock").exists()
    pointer = upload.read_json(upload.QA / "transfer-status.json")
    report = upload.read_json(upload.QA / (pointer["attempt_id"] + ".json"), expected=pointer["report_sha256"])
    assert report["ssh_connection_closed"] is report["sftp_connection_closed"] is True
    assert report["remote_sha256_verified"] is False and report["model_loaded"] is report["gpu_used"] is False
    if failure:
        assert report["state"] == "failed_or_interrupted" and report["current_partial"]["acknowledged_bytes_are_lower_bound"] is True
        assert (upload.QA / (pointer["attempt_id"] + ".events.jsonl")).read_bytes()
        assert sinks and all(sink.closed for sink in sinks.values())
    else:assert len(report["completed"]) == upload.FILE_COUNT


@pytest.fixture
def remote_fixture(tmp_path, monkeypatch, uploader):
    """Execute the fixed metadata protocol against a local synthetic filesystem.

    Only fixed target/count/bytes constants and Linux stat/platform facts are
    translated. Exclusive writes, hardlink publication and journals are real.
    """
    base = tmp_path / "remote";base.mkdir();root = base / "assets/dfine-train-seed42-v2"
    files = {"source/one.py": b"raise AssertionError('never execute')", "train/a.png": b"abc", "weights/one.pth": b"fake"}
    total = sum(map(len, files.values()))
    rows = {name: dict(bytes=len(raw), sha256=pin(raw), mode=0o600) for name, raw in files.items()}
    inventory = dict(schema_version=1, purpose="fixed_dfine_uploaded_assets_inventory_v1", root=str(root), owner_uid=1015,
        transfer_plan_sha256=uploader.PLAN_SHA256, files=rows, file_count=len(files), total_bytes=total)
    owner = dict(schema_version=1, kind="fixed_dfine_train_asset_upload", root=str(root), owner_uid=1015,
        transfer_plan_sha256=uploader.PLAN_SHA256, source_sha256="f" * 64, inventory_sha256=pin(uploader.canonical(inventory)), file_count=len(files), total_bytes=total)
    old_lstat, old_fstat, old_read_text = Path.lstat, os.fstat, Path.read_text
    overrides = {}
    def linux_lstat(path):
        info = old_lstat(path);mode = 0o700 if stat.S_ISDIR(info.st_mode) else 0o600
        changed = overrides.get(str(path), {})
        return copied_stat(info, changed.get("uid", 1015), changed.get("mode", mode))
    monkeypatch.setattr(Path, "lstat", linux_lstat)
    monkeypatch.setattr(os, "fstat", lambda fd: copied_stat(old_fstat(fd), 1015, 0o600))
    monkeypatch.setattr(os, "O_NOFOLLOW", getattr(os, "O_NOFOLLOW", 0), raising=False)
    monkeypatch.setattr(os, "getuid", lambda: 1015, raising=False)
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: set(range(8)), raising=False)
    monkeypatch.setattr(os, "sched_setaffinity", lambda pid, values: None, raising=False)
    monkeypatch.setattr(os, "PRIO_PROCESS", 0, raising=False)
    monkeypatch.setattr(os, "getpriority", lambda *args: 19, raising=False)
    monkeypatch.setattr(os, "nice", lambda value: None, raising=False)
    pressure = {"psi": 0, "ram": 40 * 1024 ** 3, "disk": 40 * 1024 ** 3}
    def read_text(path, *args, **kwargs):
        if path.as_posix() == "/proc/meminfo":return "MemAvailable: " + str(pressure["ram"] // 1024) + " kB\n"
        if path.as_posix() == "/proc/pressure/memory":return "full avg10=" + str(pressure["psi"]) + " avg60=0 avg300=0 total=0\n"
        return old_read_text(path, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(shutil, "disk_usage", lambda path: SimpleNamespace(free=pressure["disk"]))
    source = uploader.REMOTE.replace("BASE=pathlib.Path('/tmp/mnc-harness-1015')", "BASE=pathlib.Path(" + repr(str(base)) + ")")
    source = source.replace("1931276571", str(total)).replace("701", str(len(files)))
    def call(op, **values):
        constants = dict(owner=owner, op=op, remaining_file_bytes=0, **values)
        output = io.StringIO()
        with redirect_stdout(output):
            try:exec(compile(source, "<fixed-metadata-protocol-fixture>", "exec"), {"c": json.dumps(constants)})
            except SystemExit as error:assert error.code == 0
        return json.loads(output.getvalue())
    return SimpleNamespace(base=base, root=root, files=files, inventory=inventory, owner=owner,
        call=call, uploader=uploader, pressure=pressure, overrides=overrides)


def initialize_remote(tree):
    assert tree.call("setup")["ok"] is True
    attempt = str(uuid4());prepared = tree.call("prepare_inventory", attempt_id=attempt)
    assert prepared["ok"] is True
    Path(prepared["path"]).write_bytes(tree.uploader.canonical(tree.inventory))
    assert tree.call("commit_inventory", attempt_id=attempt)["ok"] is True
    return attempt


def test_remote_metadata_resume_keeps_actual_partials_and_never_claims_sha(remote_fixture):
    tree = remote_fixture;attempt = initialize_remote(tree)
    name, raw = next(iter(tree.files.items()))
    prepared = tree.call("prepare", attempt_id=attempt, relative_path=name)
    part = Path(prepared["path"]);part.write_bytes(raw)
    committed = tree.call("commit", attempt_id=attempt, relative_path=name, local_stream_sha256=pin(raw))
    assert committed["ok"] is True and not part.exists()
    record = committed["record"]
    assert record["remote_sha256_verified"] is False and (tree.root / name).read_bytes() == raw
    second = str(uuid4());name2, raw2 = list(tree.files.items())[1]
    partial = tree.call("prepare", attempt_id=second, relative_path=name2)
    partial_path = Path(partial["path"]);partial_path.write_bytes(raw2[:1])
    result = tree.call("status")
    assert set(result["completed"]) == {name} and all(result["completed"][name][key] == value for key, value in record.items())
    assert partial_path.read_bytes() == raw2[:1]
    third = tree.call("prepare", attempt_id=str(uuid4()), relative_path=name)
    assert third["ok"] is False and third["error_code"] == "dfine_upload_unknown_existing_destination_preserved"
    assert partial_path.read_bytes() == raw2[:1] and (tree.root / name).read_bytes() == raw


def test_remote_commit_rejects_wrong_stream_and_unknown_destination(remote_fixture):
    tree = remote_fixture;attempt = initialize_remote(tree);name, raw = next(iter(tree.files.items()))
    prepared = tree.call("prepare", attempt_id=attempt, relative_path=name);part = Path(prepared["path"]);part.write_bytes(raw)
    result = tree.call("commit", attempt_id=attempt, relative_path=name, local_stream_sha256="0" * 64)
    assert result["ok"] is False and part.read_bytes() == raw and not (tree.root / name).exists()
    (tree.root / name).write_bytes(b"unknown")
    result = tree.call("commit", attempt_id=attempt, relative_path=name, local_stream_sha256=pin(raw))
    assert result["ok"] is False and (tree.root / name).read_bytes() == b"unknown" and part.read_bytes() == raw


@pytest.mark.parametrize("change", ["pressure", "ram", "disk", "owner", "directory_mode"])
def test_remote_metadata_resource_or_owner_unknown_stops_ours_first(remote_fixture, change):
    tree = remote_fixture;initialize_remote(tree)
    if change == "pressure":tree.pressure["psi"] = .51
    if change == "ram":tree.pressure["ram"] = 31 * 1024 ** 3
    if change == "disk":tree.pressure["disk"] = 16 * 1024 ** 3
    if change == "owner":(tree.root / ".upload-owner.json").write_bytes(b"{}")
    if change == "directory_mode":tree.overrides[str(tree.base / "assets")] = {"mode": 0o755}
    before = {str(p): p.read_bytes() for p in tree.root.rglob("*") if p.is_file()}
    result = tree.call("resource")
    assert result["ok"] is False
    assert before == {str(p): p.read_bytes() for p in tree.root.rglob("*") if p.is_file()}
