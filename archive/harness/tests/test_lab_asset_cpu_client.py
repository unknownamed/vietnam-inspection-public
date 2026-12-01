"""Fixed CPU asset client evidence gates; no SSH, model or GPU execution."""

from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest


PROJECT = Path(__file__).resolve().parent.parent


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def pin(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def client():
    name = "_test_lab_asset_cpu_" + uuid4().hex
    spec = importlib.util.spec_from_file_location(name, PROJECT / "tools/check-lab-guardian.py")
    module = importlib.util.module_from_spec(spec);sys.modules[name] = module;spec.loader.exec_module(module)
    return module


@pytest.fixture
def transfer(tmp_path, monkeypatch, client):
    plan = json.loads((PROJECT / "runtime/dfine-development/lab-stage-v2/transfer-plan.json").read_bytes())
    root = "/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2"
    files = {row["relative_path"]: dict(bytes=row["bytes"], sha256=row["sha256"], mode=row["mode"]) for row in plan["files"]}
    inventory = dict(schema_version=1, purpose="fixed_dfine_uploaded_assets_inventory_v1", root=root, owner_uid=1015,
        transfer_plan_sha256="f36b5081b38bb1d7a57585194f9a2c06ef6302a0d67503816f7b85ea1ca7c219", files=files,
        file_count=701, total_bytes=1931276571)
    source = "544fc40ac2c3362ccefee463541a716df3c3365e8a5a6c0f82ff813384e4ff73"
    inventory_sha = pin(canonical(inventory))
    owner = dict(schema_version=1, kind="fixed_dfine_train_asset_upload", root=root, owner_uid=1015,
        transfer_plan_sha256=inventory["transfer_plan_sha256"], source_sha256=source,
        inventory_sha256=inventory_sha, file_count=701, total_bytes=1931276571)
    folder = tmp_path / "qa-output/dfine-lab-upload";folder.mkdir(parents=True)
    attempt = str(uuid4());path = folder / (attempt + ".json")
    report = dict(attempt_id=attempt, state="upload_complete_awaiting_guarded_verification", ssh_connection_closed=True,
        sftp_connection_closed=True, remote_sha256_verified=False, model_loaded=False, gpu_used=False,
        root=root, owner_uid=1015, transfer_plan_sha256=inventory["transfer_plan_sha256"], file_count=701,
        total_bytes=1931276571, source_sha256=source, inventory=inventory, inventory_sha256=inventory_sha,
        owner=owner, owner_sha256=pin(canonical(owner)), completed={name: {} for name in files},
        upload_result=dict(file_count=701, total_bytes=1931276571, remote_sha256_verified=False))
    pointer = dict(attempt_id=attempt, source_sha256=source, transfer_plan_sha256=inventory["transfer_plan_sha256"])
    def write():
        path.write_bytes(canonical(report));pointer["report_sha256"] = pin(path.read_bytes())
        (folder / "transfer-status.json").write_bytes(canonical(pointer))
    write();old_hash = client.hash_file
    monkeypatch.setattr(client, "PROJECT", tmp_path)
    monkeypatch.setattr(client, "hash_file", lambda value: source if Path(value) == tmp_path / "tools/upload-dfine-lab-assets.py" else old_hash(value))
    return SimpleNamespace(client=client, report=report, pointer=pointer, path=path, folder=folder, write=write)


def test_exact_fixed_transfer_contract_passes(transfer):
    tree = transfer
    assert tree.client.asset_transfer_evidence() == tree.report
    assert tree.report["inventory_sha256"] == "990d50b3d49f2353a0b5b56fe6a8e8b487ba225fe97f80e401caadfbcdca2241"
    assert tree.report["owner_sha256"] == "719884d25b032f075d06f2ce1c3f91db80065c89307debe1ef6a963c00a48814"


@pytest.mark.parametrize("field,bad", [("state", "running"), ("ssh_connection_closed", None), ("sftp_connection_closed", False),
    ("remote_sha256_verified", True), ("model_loaded", True), ("gpu_used", True), ("root", "/tmp/other"),
    ("owner_uid", 0), ("file_count", 700), ("total_bytes", 1), ("transfer_plan_sha256", "0" * 64),
    ("source_sha256", "0" * 64), ("inventory_sha256", "0" * 64), ("owner_sha256", "0" * 64)])
def test_transfer_missing_or_changed_required_evidence_rejected(transfer, field, bad):
    tree = transfer;tree.report[field] = bad;tree.write()
    with pytest.raises(ValueError, match="Completed owned fixed asset transfer required"):
        tree.client.asset_transfer_evidence()


@pytest.mark.parametrize("change", ["completed_missing", "upload_size", "upload_sha_claim", "owner_source", "inventory_bytes", "pointer_source", "pointer_plan", "original_bytes", "uuid"])
def test_transfer_original_hash_and_exact_pins_cannot_be_relabelled(transfer, change):
    tree = transfer
    if change == "completed_missing":tree.report["completed"].pop(next(iter(tree.report["completed"])))
    if change == "upload_size":tree.report["upload_result"]["total_bytes"] -= 1
    if change == "upload_sha_claim":tree.report["upload_result"]["remote_sha256_verified"] = True
    if change == "owner_source":tree.report["owner"]["source_sha256"] = "0" * 64
    if change == "inventory_bytes":tree.report["inventory"]["files"][next(iter(tree.report["inventory"]["files"]))]["bytes"] += 1
    if change == "pointer_source":tree.pointer["source_sha256"] = "0" * 64
    if change == "pointer_plan":tree.pointer["transfer_plan_sha256"] = "0" * 64
    if change == "uuid":tree.pointer["attempt_id"] = "../escape"
    tree.write()
    if change == "original_bytes":tree.path.write_bytes(tree.path.read_bytes() + b" ")
    with pytest.raises(ValueError):tree.client.asset_transfer_evidence()


def test_changed_reviewed_audit_source_never_executes(client, tmp_path, monkeypatch):
    tools = tmp_path / "tools";tools.mkdir();marker = tmp_path / "executed"
    (tools / "run-lab-cuda-smoke.py").write_text("raise AssertionError('must not execute')\n")
    monkeypatch.setattr(client, "PROJECT", tmp_path)
    with pytest.raises(ValueError, match="Reviewed CUDA audit client changed"):client.reviewed_cuda_client()
    assert not marker.exists()


def test_post_audit_reads_exact_published_body_and_real_audit_path(client, monkeypatch):
    receipt = {"state": "dfine_assets_full_sha256_verified", "guard_job_id": "prior-verified-job"}
    metadata = dict(asset_verification_result={"guard_job_id": "current-job"},
                    asset_verification_receipt=receipt, asset_verification_receipt_sha256=pin(canonical(receipt)))
    audit = dict(receipt={"state": "worker_succeeded"}, unit_inactive=True, snapshot={"gpu_telemetry_complete": True},
                 owned_cwd_processes=[], source_pins_unchanged=True)
    calls = []
    constants = {"fixed": "spec"}
    module = SimpleNamespace(COMMON="FIXED-COMMON\n", POST_AUDIT="FIXED-POST-AUDIT", audit_constants=lambda spec: constants)
    def remote(connection, source, value, **kwargs):
        calls.append((connection, source, value, kwargs))
        return deepcopy(metadata if len(calls) == 1 else audit)
    module.remote_json = remote
    monkeypatch.setattr(client, "reviewed_cuda_client", lambda: module)
    connection, spec = object(), object()
    result = client.asset_post_audit(connection, spec)
    assert result == dict(audit, **metadata) and len(calls) == 2
    assert calls[0][0] is connection and calls[0][2] is constants
    assert "verification-receipt.json" in calls[0][1] and "json.loads(raw)" in calls[0][1]
    assert calls[1][1] == module.POST_AUDIT and calls[1][2] is constants
    assert result["asset_verification_receipt"]["guard_job_id"] != result["asset_verification_result"]["guard_job_id"]


@pytest.fixture
def completion(client, monkeypatch):
    job = str(uuid4())
    result = dict(schema_version=1, state="dfine_assets_full_sha256_verified",
        root="/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2", owner_uid=1015, guard_job_id=job,
        source_sha256="02f40949a0ed356d11bee42c9accab4ddced4dd31d5bac6aaeda54e4ee1e98aa",
        python_sha256="a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae",
        integrity_helper_sha256="26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a",
        transfer_plan_sha256="f36b5081b38bb1d7a57585194f9a2c06ef6302a0d67503816f7b85ea1ca7c219",
        inventory_sha256="990d50b3d49f2353a0b5b56fe6a8e8b487ba225fe97f80e401caadfbcdca2241",
        upload_owner_sha256="719884d25b032f075d06f2ce1c3f91db80065c89307debe1ef6a963c00a48814",
        uploader_source_sha256="544fc40ac2c3362ccefee463541a716df3c3365e8a5a6c0f82ff813384e4ff73",
        file_count=701, total_bytes=1931276571, sha256_bytes_actually_read=1931276571,
        expected_files_fingerprint="d48ac9fb355fd41ebf5227a84d7213c72b2390c94e1c3e6e059cbeb1e838878f",
        actual_files_fingerprint="d48ac9fb355fd41ebf5227a84d7213c72b2390c94e1c3e6e059cbeb1e838878f",
        full_inventory_and_sha256_verified=True, package_code_imported=False, model_loaded=False, gpu_used=False,
        model_ready=None, gpu_ready=None,
        hash_io_policy=dict(bytes_per_second=64 * 1024 ** 2, cache_advice="SEQUENTIAL_and_per_chunk_DONTNEED", advisory_only=True),
        io_priority={"idle": True}, memory_trace={"samples_before_publication": 4})
    published = deepcopy(result);sha = pin(canonical(published));result["verification_receipt_sha256"] = sha
    report = dict(scenario="verify_dfine_assets", job_id=job, exit_code=0, cleanup_verified=True, ssh_connection_closed=True,
        post_exit_audit=dict(receipt=dict(state="worker_succeeded"), asset_verification_result=result,
            asset_verification_receipt=published, asset_verification_receipt_sha256=sha))
    monkeypatch.setattr(client, "reviewed_cuda_client", lambda: SimpleNamespace(fingerprint=lambda value: pin(canonical(value))))
    return SimpleNamespace(client=client, report=report, result=result, published=published)


def test_actual_full_byte_success_qualifies_only_with_exact_published_binding(completion):
    tree = completion
    assert tree.client.validate_asset_completion(tree.report) is True


def test_preserved_prior_receipt_job_and_memory_can_differ_but_byte_sha_must_match(completion):
    tree = completion
    tree.published.update(guard_job_id=str(uuid4()), memory_trace={"samples_before_publication": 99}, io_priority={"idle": True, "old_probe": 1})
    sha = pin(canonical(tree.published))
    tree.report["post_exit_audit"]["asset_verification_receipt_sha256"] = sha
    tree.result["verification_receipt_sha256"] = sha
    assert tree.client.validate_asset_completion(tree.report) is True


@pytest.mark.parametrize("field,bad", [("scenario", "success"), ("exit_code", None), ("exit_code", 1),
    ("cleanup_verified", None), ("ssh_connection_closed", False)])
def test_completion_needs_actual_exit_and_cleanup(completion, field, bad):
    tree = completion;tree.report[field] = bad
    with pytest.raises(ValueError, match="Actual cleaned asset verification required"):
        tree.client.validate_asset_completion(tree.report)


@pytest.mark.parametrize("field,bad", [("file_count", 700), ("file_count", 701.0), ("total_bytes", 1931276570),
    ("total_bytes", 1931276571.0), ("owner_uid", 1015.0), ("schema_version", True),
    ("sha256_bytes_actually_read", 0), ("full_inventory_and_sha256_verified", 1),
    ("package_code_imported", 0), ("model_loaded", True), ("gpu_used", True), ("model_ready", True),
    ("gpu_ready", True), ("source_sha256", "0" * 64), ("python_sha256", "0" * 64),
    ("integrity_helper_sha256", "0" * 64), ("transfer_plan_sha256", "0" * 64), ("upload_owner_sha256", "0" * 64),
    ("inventory_sha256", "0" * 64), ("uploader_source_sha256", "0" * 64),
    ("actual_files_fingerprint", "0" * 64), ("expected_files_fingerprint", "0" * 64)])
def test_both_result_and_published_typed_contract_cannot_be_relabelled(completion, field, bad):
    tree = completion
    for value in (tree.result, tree.published):value[field] = bad
    sha = pin(canonical(tree.published));tree.result["verification_receipt_sha256"] = sha
    tree.report["post_exit_audit"]["asset_verification_receipt_sha256"] = sha
    with pytest.raises(ValueError, match="receipt binding changed"):
        tree.client.validate_asset_completion(tree.report)


@pytest.mark.parametrize("change", ["worker_only", "published_missing", "receipt_sha", "reported_sha", "current_job", "extra_key", "stable_difference"])
def test_worker_success_alone_or_changed_published_body_never_qualifies(completion, change):
    tree = completion;audit = tree.report["post_exit_audit"]
    if change == "worker_only":audit["asset_verification_result"] = None
    if change == "published_missing":audit["asset_verification_receipt"] = None
    if change == "receipt_sha":audit["asset_verification_receipt_sha256"] = "0" * 64
    if change == "reported_sha":tree.result["verification_receipt_sha256"] = "0" * 64
    if change == "current_job":tree.result["guard_job_id"] = str(uuid4())
    if change == "extra_key":tree.published["unreviewed_extra"] = True
    if change == "stable_difference":tree.published["hash_io_policy"]["bytes_per_second"] = 1024
    with pytest.raises(ValueError):tree.client.validate_asset_completion(tree.report)


@pytest.mark.parametrize("change,successful", [(None, True), ("flag_missing", False), ("flag_false", False), ("worker_only", False), ("body_changed", False)])
def test_recorded_asset_stage_needs_same_full_qualification(completion, tmp_path, monkeypatch, change, successful):
    tree = completion;report = tree.report;report["asset_verification_verified"] = True
    report["spec"] = dict(command=dict(entrypoint_sha256="02f40949a0ed356d11bee42c9accab4ddced4dd31d5bac6aaeda54e4ee1e98aa"))
    if change == "flag_missing":report.pop("asset_verification_verified")
    if change == "flag_false":report["asset_verification_verified"] = False
    if change == "worker_only":report["post_exit_audit"]["asset_verification_result"] = None
    if change == "body_changed":report["post_exit_audit"]["asset_verification_receipt_sha256"] = "0" * 64
    folder = tmp_path / "qa-output/lab-guard";folder.mkdir(parents=True)
    (folder / (report["job_id"] + ".json")).write_bytes(canonical(report))
    monkeypatch.setattr(tree.client, "PROJECT", tmp_path)
    monkeypatch.setattr(tree.client, "hash_file", lambda path: "02f40949a0ed356d11bee42c9accab4ddced4dd31d5bac6aaeda54e4ee1e98aa")
    result = tree.client.recorded_stage("verify_dfine_assets")
    assert result["executed"] is False and result["successful"] is successful
