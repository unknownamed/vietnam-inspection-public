"""Synthetic transport/FD fixtures and real local DEV hashes only; no SSH/ML.

The Linux UID/mode seams are explicit on Windows. Bytes, inode/link counts,
exclusive publication and stream hashes are real local filesystem operations.
"""

import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest

import test_dfine_lab_assets as legacy


PROJECT = Path(__file__).resolve().parent.parent


def load(filename):
    spec = importlib.util.spec_from_file_location("_dev_stage_test_" + uuid4().hex, PROJECT / "tools" / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def pin(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def up():
    return load("upload-dfine-dev-inputs.py")


@pytest.fixture
def verifier():
    return load("verify-dfine-dev-inputs.py")


@pytest.fixture
def plan_fixture(tmp_path, monkeypatch, up):
    root = tmp_path / "project"
    stage = root / "runtime/dfine-development/dev175-v1"
    stage.mkdir(parents=True)
    monkeypatch.setattr(up, "PROJECT", root)
    monkeypatch.setattr(up, "STAGE", stage)
    monkeypatch.setattr(up, "QA", root / "qa-output/dfine-dev-input-upload")
    members, samples = {}, []
    for index in range(175):
        identity = pin(str(index).encode())
        raw = ("synthetic opaque image bytes " + str(index)).encode()
        members["inputs/" + identity + ".image"] = raw
        samples.append(dict(sample_id=identity, image_path=up.TARGET + "/inputs/" + identity + ".image",
            image_sha256=pin(raw), decoded_pixel_sha256=pin(b"decoded" + raw), width=2448, height=2048))
    def request(rows):
        return dict(schema_version=1, role="DEV_INPUTS_ONLY", samples=rows)
    members["dev-inputs.json"] = up.canonical(request(samples))
    for index in range(7):
        members[f"batches/batch-{index:02d}.json"] = up.canonical(request(samples[index*25:(index+1)*25]))
    members["inference-policy.json"] = up.canonical(up.POLICY)
    rows = []
    for name, raw in sorted(members.items()):
        path = stage / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        rows.append(dict(bytes=len(raw), local_path=str(path), mode=0o600, relative_path=name,
                         remote_path=up.TARGET + "/" + name, sha256=pin(raw)))
    monkeypatch.setattr(up, "TOTAL_BYTES", sum(row["bytes"] for row in rows))
    plan = dict(schema_version=1, purpose="reviewed_dfine_label_free_exposed_dev175_v1", remote_root=up.TARGET,
        owner_uid=1015, directory_mode=0o700, file_count=184, total_bytes=up.TOTAL_BYTES,
        transfer_bytes_per_second=up.RATE, required_free_reserve_bytes=up.RESERVE, samples=175, batches=7,
        batch_size=25, source_manifest_sha256=up.SOURCE_MANIFEST_SHA, ground_truth_transferred=False,
        model_imported=False, gpu_used=False, qualified_for_final=False, physical_identity_verified=False,
        files=rows, files_fingerprint=pin(up.canonical(rows)))
    return SimpleNamespace(root=root, stage=stage, plan=plan, members=members, samples=samples, upload=up)


def payloads(tree):
    return {name: json.loads(raw) for name, raw in tree.members.items() if name.endswith(".json")}


def repin(tree):
    tree.plan["files_fingerprint"] = pin(tree.upload.canonical(tree.plan["files"]))


def test_defaults_are_inert(up, verifier, monkeypatch, capsys):
    monkeypatch.setattr(up, "run_upload", lambda: pytest.fail("no connect"))
    monkeypatch.setattr(verifier, "execute", lambda args: pytest.fail("no CPU work"))
    assert up.main([]) == verifier.main([]) == 0
    assert all(json.loads(line) == dict(state="not_executed", model_loaded=False, gpu_used=False)
               for line in capsys.readouterr().out.splitlines())


def test_real_175_pack_full_local_bytes_and_both_inventories_agree(up, verifier, monkeypatch):
    plan = up.read_json(up.PLAN_PATH, expected=up.PLAN_SHA256)
    inventory = up.validate_plan(plan)  # All 520,881,672 local bytes really read.
    monkeypatch.setattr(verifier, "ROOT", PurePosixPath(up.TARGET))
    assert inventory == verifier.expected_inventory(plan, SimpleNamespace(canonical=up.canonical))
    assert inventory["file_count"] == 184 and inventory["total_bytes"] == 520881672
    assert pin(up.canonical(inventory)) == "7d9f0407ae562544cf5626b4075b11c57823c57234483b0478b7d02e0c78018c"
    assert pin(up.canonical(inventory["files"])) == "ee50a04efdab1c8d5d6fc54e12a7bb0dcde0b70f4305f6888bf59e0c4d278c6b"


def test_actual_completed_cuda_train_and_correction_proofs_are_read_only(up):
    client = up.load_client()  # No connect method is called.
    assert up.cuda_evidence(client)["job_id"] == "00000000-0000-4000-8000-e8cd08eeabf8"
    proofs = up.prior_asset_evidence(client)
    assert proofs["train"]["receipt_sha256"] == up.TRAIN_RECEIPT_SHA
    assert proofs["correction"]["receipt_sha256"] == up.PATCH_RECEIPT_SHA


@pytest.mark.parametrize("fault", ["train_missing", "correction_missing", "pointer_changed", "original_changed"])
def test_prior_actual_asset_proof_tamper_blocks_before_connect(up, tmp_path, monkeypatch, fault):
    root = tmp_path / "project"
    pointers = ("qa-output/dfine-lab-upload/asset-verification-success.json", "qa-output/dfine-worker-patch/success.json")
    for name in pointers:
        original_pointer = PROJECT / name
        report = json.loads(original_pointer.read_bytes())
        target = root / name;target.parent.mkdir(parents=True, exist_ok=True);target.write_bytes(original_pointer.read_bytes())
        original = PROJECT / "qa-output/lab-guard" / (report["job_id"] + ".json")
        dest = root / "qa-output/lab-guard" / original.name;dest.parent.mkdir(parents=True, exist_ok=True);dest.write_bytes(original.read_bytes())
    client = up.load_client()
    monkeypatch.setattr(up, "PROJECT", root)
    if fault == "train_missing":(root / pointers[0]).unlink()
    if fault == "correction_missing":(root / pointers[1]).unlink()
    if fault == "pointer_changed":
        target = root / pointers[1];report = json.loads(target.read_bytes());report["cleanup_verified"] = None;target.write_bytes(up.canonical(report))
    if fault == "original_changed":next((root / "qa-output/lab-guard").iterdir()).write_bytes(b"{}")
    with pytest.raises((ValueError,OSError)):up.prior_asset_evidence(client)


@pytest.mark.parametrize("role", ["TEST", "TRAIN", "FINAL", "CAL", "DEV"])
def test_only_label_free_dev_input_role_allowed(plan_fixture, role):
    tree = plan_fixture;docs = payloads(tree)
    docs["dev-inputs.json"]["role"] = role
    with pytest.raises(ValueError, match="request_schema"):
        tree.upload.validate_label_free_payloads(tree.upload.validate_plan(tree.plan)["files"], docs.__getitem__)


@pytest.mark.parametrize("field", ["is_defect", "boxes", "label", "annotation", "original_filename", "source_path",
    "original_split", "effective_role", "class_id", "ground_truth"])
def test_no_sample_gt_source_filename_or_annotation_field_crosses(plan_fixture, field):
    tree = plan_fixture;docs = payloads(tree)
    docs["dev-inputs.json"]["samples"][0][field] = "forbidden"
    with pytest.raises(ValueError, match="label_free_sample"):
        tree.upload.validate_label_free_payloads(tree.upload.validate_plan(tree.plan)["files"], docs.__getitem__)


@pytest.mark.parametrize("fault", ["batch_label", "batch_order", "batch_duplicate", "full_extra", "boolean_schema",
    "boolean_dimensions", "path", "sha", "policy_extra", "policy_threshold", "policy_probability"])
def test_batches_dimensions_hashes_paths_and_policy_are_exact(plan_fixture, fault):
    tree = plan_fixture;docs = payloads(tree)
    batch = docs["batches/batch-00.json"];whole = docs["dev-inputs.json"]
    if fault == "batch_label":batch["samples"][0]["is_defect"] = True
    if fault == "batch_order":batch["samples"].reverse()
    if fault == "batch_duplicate":batch["samples"][1] = deepcopy(batch["samples"][0])
    if fault == "full_extra":whole["annotations"] = []
    if fault == "boolean_schema":whole["schema_version"] = True
    if fault == "boolean_dimensions":whole["samples"][0]["width"] = True
    if fault == "path":whole["samples"][0]["image_path"] = "/original/company-rawname.png"
    if fault == "sha":whole["samples"][0]["image_sha256"] = "0" * 64
    if fault == "policy_extra":docs["inference-policy.json"]["labels"] = []
    if fault == "policy_threshold":docs["inference-policy.json"]["image_threshold"] = .01
    if fault == "policy_probability":docs["inference-policy.json"]["scores_are_calibrated_probabilities"] = True
    with pytest.raises(ValueError):
        tree.upload.validate_label_free_payloads(tree.upload.validate_plan(tree.plan)["files"], docs.__getitem__)


@pytest.mark.parametrize("fault", ["extra", "escape", "source", "hardlink", "local_tamper", "final_claim", "case_alias"])
def test_fixed_plan_never_substitutes_unknown_local_assets(plan_fixture, fault):
    tree = plan_fixture;row = tree.plan["files"][0]
    if fault in ("extra", "escape"):
        name = "original-labels.json" if fault == "extra" else "../escape"
        row.update(relative_path=name, remote_path=tree.upload.TARGET + "/" + name)
    if fault == "source":row["local_path"] = str(tree.root / "other-source.json")
    if fault == "hardlink":os.link(row["local_path"], tree.root / "alias")
    if fault == "local_tamper":Path(row["local_path"]).write_bytes(b"x" * row["bytes"])
    if fault == "final_claim":tree.plan["qualified_for_final"] = True
    if fault == "case_alias":
        tree.plan["files"][1].update(relative_path=row["relative_path"].upper(), remote_path=tree.upload.TARGET + "/" + row["relative_path"].upper())
    repin(tree)
    with pytest.raises(ValueError):tree.upload.validate_plan(tree.plan)


def test_actual_bounded_stream_rate_and_freshness(plan_fixture):
    legacy.test_transfer_rate_before_each_bounded_write_and_fresh_checks(plan_fixture)


@pytest.mark.parametrize("fault", ["contention", "stale", "write_failure", "local_pin"])
def test_stream_failure_closes_own_handle_and_preserves_partial(plan_fixture, fault):
    legacy.test_transfer_stops_own_stream_preserving_partial_bytes(plan_fixture, fault)


@pytest.mark.parametrize("failure", [None, "contention", "write_failure", "interrupt"])
def test_entire_new_uploader_closes_owned_connections_and_keeps_history(plan_fixture, monkeypatch, failure):
    monkeypatch.setattr(plan_fixture.upload,"prior_asset_evidence",lambda client: {"explicit_fixture_only":True})
    legacy.test_whole_upload_closes_only_own_connections_and_preserves_attempt(plan_fixture, monkeypatch, failure)


def test_completed_dedup_and_unsettled_cleanup_never_connect(plan_fixture, monkeypatch):
    legacy.test_cached_completed_transfer_deduplicates_before_connect(plan_fixture, monkeypatch)


def test_missing_prerequisite_never_connects(plan_fixture, monkeypatch):
    tree = plan_fixture;up = tree.upload
    plan = tree.root / "transfer-plan.json";plan.write_bytes(up.canonical(tree.plan))
    monkeypatch.setattr(up,"PLAN_PATH",plan);monkeypatch.setattr(up,"PLAN_SHA256",pin(plan.read_bytes()))
    old = up.file_hash
    monkeypatch.setattr(up,"file_hash",lambda path: "f"*64 if Path(path)==Path(up.__file__) else old(path))
    monkeypatch.setattr(up,"load_client",lambda: SimpleNamespace(connect=lambda:pytest.fail("no connect before prerequisites")))
    monkeypatch.setattr(up,"cuda_evidence",lambda client:{"explicit_fixture_only":True})
    def missing(client):raise ValueError("dfine_upload_actual_asset_prerequisite_missing")
    monkeypatch.setattr(up,"prior_asset_evidence",missing)
    with pytest.raises(ValueError,match="prerequisite_missing"):up.run_upload()
    assert not up.QA.exists()


def test_protocol_stream_and_close_helpers_preserve_frozen_transport_logic(up):
    old = ast.parse((PROJECT / "tools/upload-dfine-lab-assets.py").read_text(encoding="utf-8"))
    new = ast.parse(Path(up.__file__).read_text(encoding="utf-8"))
    functions = lambda tree: {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    a, b = functions(old), functions(new)
    for name in ("transfer_stream", "remote", "prior_status", "local_plain", "read_json", "file_hash", "save"):
        assert ast.dump(a[name]) == ast.dump(b[name]), name
    prior = next(node.value.value for node in old.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "REMOTE" for t in node.targets))
    expected = prior.replace("dfine-train-seed42-v2", "dfine-dev175-v1").replace("f36b5081b38bb1d7a57585194f9a2c06ef6302a0d67503816f7b85ea1ca7c219", up.PLAN_SHA256).replace("1931276571", "520881672").replace("701", "184")
    assert up.REMOTE == expected


@pytest.fixture
def asset_tree(plan_fixture, verifier, monkeypatch):
    tree = plan_fixture
    helper = load("finalize-lab-runtime-permissions.py")
    base = tree.root / "lab";root = base / "assets/dfine-dev175-v1";root.mkdir(parents=True)
    monkeypatch.setattr(verifier, "BASE", base);monkeypatch.setattr(verifier, "ROOT", root)
    monkeypatch.setattr(verifier, "TOTAL", tree.upload.TOTAL_BYTES)
    plan = deepcopy(tree.plan);plan["remote_root"] = str(root)
    for row in plan["files"]:row["remote_path"] = str(root) + "/" + row["relative_path"]
    plan["files_fingerprint"] = pin(tree.upload.canonical(plan["files"]))
    for name, raw in tree.members.items():
        path = root / name;path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(raw)
    controls = root / ".transfer";controls.mkdir()
    inventory = verifier.expected_inventory(plan, helper)
    owner = dict(schema_version=1, kind="fixed_dfine_dev_input_upload", root=str(root), owner_uid=1015,
        transfer_plan_sha256=verifier.PLAN_SHA, source_sha256=getattr(verifier, "UPLOADER_SHA", "c"*64),
        inventory_sha256=pin(helper.canonical(inventory)), file_count=184, total_bytes=tree.upload.TOTAL_BYTES)
    (controls / "inventory.json").write_bytes(helper.canonical(inventory))
    (root / ".upload-owner.json").write_bytes(helper.canonical(owner))
    old_stat, old_fstat = helper._stat, os.fstat
    overrides, delays, advice = {}, [], []
    def linux_stat(path):
        path = Path(path);info = old_stat(path);private = path == base or path.is_relative_to(base)
        mode = 0o700 if private and stat.S_ISDIR(info.st_mode) else 0o755 if stat.S_ISDIR(info.st_mode) else 0o600
        changed = overrides.get(str(path), {})
        return legacy.copied_stat(info, changed.get("uid", 1015 if private else 0), changed.get("mode", mode))
    monkeypatch.setattr(helper, "_stat", linux_stat)
    monkeypatch.setattr(os, "fstat", lambda fd: legacy.copied_stat(old_fstat(fd), 1015, 0o600))
    monkeypatch.setattr(os, "O_NOFOLLOW", getattr(os, "O_NOFOLLOW", 0), raising=False)
    monkeypatch.setattr(os, "posix_fadvise", lambda *args: advice.append(args), raising=False)
    monkeypatch.setattr(os, "POSIX_FADV_SEQUENTIAL", 2, raising=False);monkeypatch.setattr(os, "POSIX_FADV_DONTNEED", 4, raising=False)
    monkeypatch.setattr(helper.time, "sleep", delays.append)
    return SimpleNamespace(root=root, base=base, controls=controls, plan=plan, helper=helper, verifier=verifier,
        inventory=inventory, owner=owner, overrides=overrides, delays=delays, advice=advice, cwd=base / str(uuid4()))


def verify(tree):
    return tree.verifier.verify_assets(tree.plan, helper=tree.helper, source_sha256="d"*64, cwd=tree.cwd)


def test_cpu_full_bytes_no_import_and_preserved_receipt(asset_tree):
    tree = asset_tree
    result = verify(tree)
    assert result["state"] == "dfine_dev_inputs_full_sha256_verified"
    assert result["file_count"] == 184 and result["sha256_bytes_actually_read"] == tree.verifier.TOTAL
    assert result["actual_files_fingerprint"] == result["expected_files_fingerprint"]
    assert all(result[key] is False for key in ("model_loaded", "gpu_used", "package_code_imported", "ground_truth_transferred", "qualified_for_final", "physical_identity_verified"))
    assert sum(tree.delays) == pytest.approx(tree.verifier.TOTAL / (64*1024**2))
    assert {row[-1] for row in tree.advice} == {2, 4}
    sha = tree.verifier.publish_receipt(result, tree.helper, tree.cwd)
    raw = (tree.controls / "verification-receipt.json").read_bytes()
    assert pin(raw) == sha and "verification_receipt_sha256" not in json.loads(raw)
    assert tree.verifier.publish_receipt(dict(result, guard_job_id=str(uuid4())), tree.helper, tree.cwd) == sha
    with pytest.raises(ValueError, match="preserved_conflict"):
        tree.verifier.publish_receipt(dict(result, qualified_for_final=True), tree.helper, tree.cwd)
    assert (tree.controls / "verification-receipt.json").read_bytes() == raw


@pytest.mark.parametrize("fault", ["same_size", "missing", "extra", "directory", "hardlink", "uid", "mode", "owner", "inventory", "uploader_source"])
def test_cpu_byte_inventory_owner_alias_and_permissions_fail_closed(asset_tree, fault):
    tree = asset_tree;target = next((tree.root / "inputs").iterdir())
    if fault == "same_size":target.write_bytes(b"x" * target.stat().st_size)
    if fault == "missing":target.unlink()
    if fault == "extra":(tree.root / "annotations.json").write_bytes(b"{}")
    if fault == "directory":(tree.root / "unknown").mkdir()
    if fault == "hardlink":os.link(target, tree.base / "outside-alias")
    if fault == "uid":tree.overrides[str(target)] = {"uid":999}
    if fault == "mode":tree.overrides[str(target)] = {"mode":0o664}
    if fault == "owner":(tree.root / ".upload-owner.json").write_bytes(b"{}")
    if fault == "uploader_source":
        tree.owner["source_sha256"] = "0"*64
        (tree.root / ".upload-owner.json").write_bytes(tree.helper.canonical(tree.owner))
    if fault == "inventory":(tree.controls / "inventory.json").write_bytes(b"{}")
    with pytest.raises(ValueError):verify(tree)


def test_real_ntfs_junction_or_symlink_rejected(asset_tree, tmp_path):
    legacy.test_real_source_symlink_or_ntfs_junction_is_rejected(asset_tree, tmp_path)


def test_already_hashed_file_later_change_rejected(asset_tree, monkeypatch):
    legacy.test_already_hashed_file_metadata_changed_later_is_detected(asset_tree, monkeypatch)


def test_root_owned_system_python_uses_actual_fd_without_private_uid_rule(verifier, tmp_path, monkeypatch):
    helper = load("finalize-lab-runtime-permissions.py")
    target = tmp_path / "python3.10";target.write_bytes(b"fixed synthetic interpreter bytes")
    original_stat, original_fstat = helper._stat, os.fstat
    overrides = {"uid":0, "mode":0o755}
    def mapped(path):
        return legacy.copied_stat(original_stat(path), overrides["uid"], overrides["mode"])
    monkeypatch.setattr(helper, "_stat", mapped)
    monkeypatch.setattr(os, "fstat", lambda fd: legacy.copied_stat(original_fstat(fd), overrides["uid"], overrides["mode"]))
    monkeypatch.setattr(os, "O_NOFOLLOW", getattr(os, "O_NOFOLLOW", 0), raising=False)
    monkeypatch.setattr(os, "O_NONBLOCK", getattr(os, "O_NONBLOCK", 0), raising=False)
    executable = sys.executable
    monkeypatch.setattr(verifier, "Path", lambda value: target if str(value) in (executable, "/usr/bin/python3.10") else Path(value))
    with pytest.raises(ValueError):helper.checked(target)
    assert verifier.system_python_hash(helper) == pin(target.read_bytes())
    for uid, mode in ((1015,0o755),(0,0o775),(0,0o757)):
        overrides.update(uid=uid,mode=mode)
        with pytest.raises(ValueError):verifier.system_python_hash(helper)
    overrides.update(uid=0,mode=0o755)
    os.link(target,tmp_path/"alias")
    with pytest.raises(ValueError):verifier.system_python_hash(helper)


def test_import_and_remote_syntax_are_stdlib_only_python310(up, verifier):
    for module in (up,verifier):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"), feature_version=(3,10))
        imported = {alias.name for node in tree.body if isinstance(node,ast.Import) for alias in node.names}
        assert not imported & {"torch","numpy","PIL","paramiko"}
    ast.parse(up.REMOTE,feature_version=(3,10))


def test_historical_sources_remain_byte_identical():
    frozen = {"upload-dfine-lab-assets.py":"544fc40ac2c3362ccefee463541a716df3c3365e8a5a6c0f82ff813384e4ff73",
        "verify-dfine-lab-assets.py":"02f40949a0ed356d11bee42c9accab4ddced4dd31d5bac6aaeda54e4ee1e98aa",
        "stage-dfine-worker-patch.py":"8828f6de1b995de43a2378eac19710be59eff17289b11d4ff7053362ab6d2210"}
    assert all(pin((PROJECT/"tools"/name).read_bytes())==expected for name,expected in frozen.items())
    assert pin((PROJECT/"mnc_harness/lab_guard.py").read_bytes())=="3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659"


def test_verifier_rejects_unproven_startup_before_dependency_read(verifier, monkeypatch):
    monkeypatch.setattr(verifier,"load_helper",lambda cwd:pytest.fail("must verify isolated Linux startup first"))
    with pytest.raises(ValueError,match="isolated_no_site_linux_cp310_required"):
        verifier.execute(SimpleNamespace())
