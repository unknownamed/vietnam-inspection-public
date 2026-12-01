"""Fixed owned-CPU full-byte verification of uploaded D-FINE exposed DEV175 label-free assets.

Default is inert. Never imports package/model code or opens an SSH connection.
The parent must run this under the reviewed CPU guardian and audit cleanup.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import signal
import stat
import sys
from types import ModuleType
from uuid import UUID


BASE = Path("/tmp/mnc-harness-1015")
ROOT = BASE / "assets/dfine-dev175-v1"
PLAN_SHA = "9b789edeed8ba0aec72c1c3231edff67a1396f971cf9a20e48d6bee93620c3af"
PYTHON_SHA = "a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae"
HELPER_SHA = "26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a"
UPLOADER_SHA = "d0fc9b0173bdf653aee725fb51ba0bece2a265d54e2a24245b9dadc73192bee2"
COUNT, TOTAL, UID = 184, 520881672, 1015
SHA = re.compile(r"[0-9a-f]{64}\Z")


class AssetError(ValueError):
    pass


TARGET = "/tmp/mnc-harness-1015/assets/dfine-dev175-v1"
SOURCE_MANIFEST_SHA = "79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6"

METADATA_NAMES = {"dev-inputs.json", "inference-policy.json", *(f"batches/batch-{i:02d}.json" for i in range(7))}

POLICY = {"common_top_k": 5, "comparison": "score_greater_than_or_equal", "global_nms_iou": .5,
    "global_top_k": 100, "image_threshold": .3, "policy_version": "dfine_native1024_stride512_global100_v1",
    "region_threshold": .1, "schema_version": 1, "score_floor": .005, "scores_are_calibrated_probabilities": False,
    "source_class": 0, "stride": 512, "tile_size": 1024}

def validate_label_free_payloads(files, read):
    """Exact allowlists: no GT, original filenames, labels or extra metadata."""
    def request(value, size):
        if (type(value) is not dict or set(value) != {"schema_version", "role", "samples"}
                or type(value["schema_version"]) is not int or value["schema_version"] != 1
                or value["role"] != "DEV_INPUTS_ONLY" or type(value["samples"]) is not list
                or len(value["samples"]) != size):
            raise AssetError("dfine_upload_label_free_request_schema_invalid")
        seen = set()
        for row in value["samples"]:
            if (type(row) is not dict or set(row) != {"sample_id", "image_path", "image_sha256", "decoded_pixel_sha256", "width", "height"}
                    or any(type(row[key]) is not str or not SHA.fullmatch(row[key])
                           for key in ("sample_id", "image_sha256", "decoded_pixel_sha256"))
                    or row["sample_id"] in seen
                    or any(type(row[key]) is not int or not 1 <= row[key] <= 8192 for key in ("width", "height"))
                    or row["width"] * row["height"] > 20_000_000
                    or row["image_path"] != TARGET + "/inputs/" + row["sample_id"] + ".image"
                    or files.get("inputs/" + row["sample_id"] + ".image", {}).get("sha256") != row["image_sha256"]):
                raise AssetError("dfine_upload_label_free_sample_invalid")
            seen.add(row["sample_id"])
        return value["samples"]
    whole = request(read("dev-inputs.json"), 175)
    expected_names = METADATA_NAMES | {"inputs/" + row["sample_id"] + ".image" for row in whole}
    if set(files) != expected_names or len({row["image_sha256"] for row in whole}) != 175:
        raise AssetError("dfine_upload_exact_dev_inventory_required")
    for index in range(7):
        if request(read(f"batches/batch-{index:02d}.json"), 25) != whole[index * 25:(index + 1) * 25]:
            raise AssetError("dfine_upload_dev_batch_membership_changed")
    policy = read("inference-policy.json")
    if (type(policy) is not dict or set(policy) != set(POLICY)
            or any(type(policy[key]) is not type(value) or policy[key] != value for key, value in POLICY.items())):
        raise AssetError("dfine_upload_fixed_inference_policy_changed")
    return dict(samples=175, batches=7, batch_size=25, ground_truth_transferred=False,
                qualified_for_final=False, physical_identity_verified=False)


def load_helper(cwd):
    path = cwd / "finalize-lab-runtime-permissions.py"
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != UID or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) not in (0o600, 0o700) or info.st_size > 256 * 1024):
        raise AssetError("asset_verifier_dependency_owner_invalid")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno());raw = stream.read(256 * 1024 + 1);after = os.fstat(stream.fileno())
    def key(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_nlink,
                value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    if key(info) != key(opened) or key(opened) != key(after) or key(path.lstat()) != key(info) or hashlib.sha256(raw).hexdigest() != HELPER_SHA:
        raise AssetError("asset_verifier_dependency_pin_changed")
    module = ModuleType("_reviewed_dfine_asset_integrity")
    module.__file__ = str(path);sys.modules[module.__name__] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def expected_inventory(plan, helper):
    if (type(plan) is not dict or type(plan.get("schema_version")) is not int or plan["schema_version"] != 1
            or plan.get("purpose") != "reviewed_dfine_label_free_exposed_dev175_v1" or plan.get("remote_root") != str(ROOT)
            or plan.get("owner_uid") != UID or plan.get("file_count") != COUNT or plan.get("total_bytes") != TOTAL
            or plan.get("directory_mode") != 0o700 or type(plan.get("samples")) is not int or plan["samples"] != 175
            or type(plan.get("batches")) is not int or plan["batches"] != 7
            or type(plan.get("batch_size")) is not int or plan["batch_size"] != 25
            or plan.get("source_manifest_sha256") != SOURCE_MANIFEST_SHA
            or any(plan.get(flag) is not False for flag in ("ground_truth_transferred", "gpu_used", "model_imported",
                "qualified_for_final", "physical_identity_verified"))
            or type(plan.get("files")) is not list or len(plan["files"]) != COUNT
            or hashlib.sha256(helper.canonical(plan["files"])).hexdigest() != plan.get("files_fingerprint")):
        raise AssetError("asset_verifier_fixed_plan_invalid")
    files, folded = {}, set()
    for row in plan["files"]:
        if (type(row) is not dict or set(row) != {"bytes", "local_path", "mode", "relative_path", "remote_path", "sha256"}
                or type(row["relative_path"]) is not str):
            raise AssetError("asset_verifier_relative_inventory_invalid")
        relative = row["relative_path"];path = PurePosixPath(relative)
        if (not relative or path.is_absolute() or path.as_posix() != relative or "\\" in relative
                or any(part in (".", "..") for part in path.parts) or any(ord(x) < 32 for x in relative)
                or not path.parts or path.parts[0] in (".transfer", ".upload-owner.json") or relative in files or relative.casefold() in folded
                or row.get("remote_path") != str(ROOT) + "/" + relative or row.get("mode") != 0o600
                or type(row.get("mode")) is not int
                or type(row.get("bytes")) is not int or not 0 <= row["bytes"] <= TOTAL
                or not (relative in METADATA_NAMES or re.fullmatch(r"inputs/[0-9a-f]{64}\.image", relative))
                or not isinstance(row.get("sha256"), str) or not SHA.fullmatch(row["sha256"])):
            raise AssetError("asset_verifier_relative_inventory_invalid")
        files[relative] = dict(bytes=row["bytes"], sha256=row["sha256"], mode=0o600);folded.add(relative.casefold())
    if sum(value["bytes"] for value in files.values()) != TOTAL:
        raise AssetError("asset_verifier_inventory_bytes_changed")
    return dict(schema_version=1, purpose="fixed_dfine_uploaded_dev_inputs_inventory_v1", root=str(ROOT),
        owner_uid=UID, transfer_plan_sha256=PLAN_SHA, files=files, file_count=COUNT, total_bytes=TOTAL)


def verify_assets(plan, *, helper, source_sha256, cwd):
    inventory = expected_inventory(plan, helper)
    inventory_raw = helper.canonical(inventory)
    inventory_sha = hashlib.sha256(inventory_raw).hexdigest()
    for path in (ROOT, *ROOT.parents):
        private = path == BASE or path.is_relative_to(BASE)
        info = helper.checked(path, directory=True, private=private)
        if not private and stat.S_IMODE(info.st_mode) & 0o022 and not (info.st_uid == 0 and info.st_mode & stat.S_ISVTX):
            raise AssetError("asset_verifier_ancestor_writable")
    control = ROOT / ".transfer"
    helper.checked(control, directory=True)
    if helper.read_bytes(control / "inventory.json", limit=512 * 1024, expected=inventory_sha) != inventory_raw:
        raise AssetError("asset_verifier_parent_inventory_changed")
    owner_raw = helper.read_bytes(ROOT / ".upload-owner.json", limit=65536)
    owner = json.loads(owner_raw, object_pairs_hook=helper.unique)
    if (owner.get("schema_version") != 1 or owner.get("kind") != "fixed_dfine_dev_input_upload"
            or owner.get("root") != str(ROOT) or owner.get("owner_uid") != UID
            or owner.get("transfer_plan_sha256") != PLAN_SHA or owner.get("inventory_sha256") != inventory_sha
            or owner.get("file_count") != COUNT or owner.get("total_bytes") != TOTAL
            or owner.get("source_sha256") != UPLOADER_SHA):
        raise AssetError("asset_verifier_upload_owner_changed")
    expected = inventory["files"]
    expected_dirs = {""}
    for name in expected:
        expected_dirs.update(parent.as_posix() if parent.as_posix() != "." else "" for parent in PurePosixPath(name).parents)
    directories = {ROOT: helper.checked(ROOT, directory=True)}
    observed, file_infos, aliases, pending = {}, {}, set(), [ROOT]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                path = Path(entry.path)
                if path.parent == ROOT and entry.name in (".transfer", ".upload-owner.json"):
                    continue
                name = path.relative_to(ROOT).as_posix();is_directory = entry.is_dir(follow_symlinks=False)
                info = helper.checked(path, directory=is_directory)
                inode = (info.st_dev, info.st_ino)
                if inode in aliases:
                    raise AssetError("asset_verifier_inode_alias")
                aliases.add(inode)
                if is_directory:
                    if name not in expected_dirs:
                        raise AssetError("asset_verifier_unknown_directory")
                    directories[path] = info;pending.append(path)
                else:
                    row = expected.get(name)
                    if row is None or info.st_size != row["bytes"] or stat.S_IMODE(info.st_mode) != 0o600:
                        raise AssetError("asset_verifier_file_inventory_changed")
                    actual = helper.hash_file(path, info)
                    if actual != row["sha256"]:
                        raise AssetError("asset_verifier_full_byte_hash_changed")
                    file_infos[path] = info
                    observed[name] = dict(bytes=info.st_size, sha256=actual, mode=0o600)
    if observed != expected or {path.relative_to(ROOT).as_posix() if path != ROOT else "" for path in directories} != expected_dirs:
        raise AssetError("asset_verifier_incomplete_inventory")
    if any(helper.key(helper.checked(path, directory=True)) != helper.key(info) for path, info in directories.items()):
        raise AssetError("asset_verifier_directory_changed")
    if any(helper.key(helper.checked(path)) != helper.key(info) for path, info in file_infos.items()):
        raise AssetError("asset_verifier_file_changed_after_hash")
    if helper.read_bytes(ROOT / ".upload-owner.json", limit=65536) != owner_raw or helper.read_bytes(control / "inventory.json", limit=512 * 1024) != inventory_raw:
        raise AssetError("asset_verifier_control_changed_during_scan")
    validate_label_free_payloads(expected, lambda name: helper.read_json(ROOT / name,
        limit=2 * 1024**2, expected=expected[name]["sha256"]))
    fingerprint = hashlib.sha256(helper.canonical(observed)).hexdigest()
    return dict(schema_version=1, state="dfine_dev_inputs_full_sha256_verified", root=str(ROOT), owner_uid=UID,
        guard_job_id=cwd.name, source_sha256=source_sha256, python_sha256=PYTHON_SHA, integrity_helper_sha256=HELPER_SHA,
        transfer_plan_sha256=PLAN_SHA, inventory_sha256=inventory_sha, upload_owner_sha256=hashlib.sha256(owner_raw).hexdigest(),
        uploader_source_sha256=owner["source_sha256"], file_count=len(observed), total_bytes=sum(row["bytes"] for row in observed.values()),
        expected_files_fingerprint=hashlib.sha256(helper.canonical(expected)).hexdigest(), actual_files_fingerprint=fingerprint,
        full_inventory_and_sha256_verified=True, sha256_bytes_actually_read=TOTAL, package_code_imported=False,
        model_loaded=False, gpu_used=False, model_ready=None, gpu_ready=None,
        ground_truth_transferred=False, qualified_for_final=False, physical_identity_verified=False,
        exposed_development_inputs=True, source_manifest_sha256=SOURCE_MANIFEST_SHA,
        samples=175, batches=7, batch_size=25,
        hash_io_policy=dict(bytes_per_second=helper.READ_BYTES_PER_SECOND, cache_advice="SEQUENTIAL_and_per_chunk_DONTNEED", advisory_only=True))


def publish_receipt(result, helper, cwd):
    destination = ROOT / ".transfer/verification-receipt.json"
    data = helper.canonical(result)
    if destination.exists() or destination.is_symlink():
        raw = helper.read_bytes(destination, limit=1024 * 1024)
        previous = json.loads(raw, object_pairs_hook=helper.unique)
        stable = ("state", "root", "owner_uid", "source_sha256", "python_sha256", "integrity_helper_sha256",
            "transfer_plan_sha256", "inventory_sha256", "upload_owner_sha256", "uploader_source_sha256", "file_count",
            "total_bytes", "expected_files_fingerprint", "actual_files_fingerprint", "full_inventory_and_sha256_verified",
            "sha256_bytes_actually_read", "package_code_imported", "model_loaded", "gpu_used", "model_ready", "gpu_ready", "ground_truth_transferred",
            "qualified_for_final", "physical_identity_verified", "exposed_development_inputs", "source_manifest_sha256", "samples", "batches", "batch_size")
        if any(previous.get(name) != result.get(name) for name in stable):
            raise AssetError("asset_verifier_prior_receipt_preserved_conflict")
        return hashlib.sha256(raw).hexdigest()
    temporary = ROOT / ".transfer" / (cwd.name + ".verification.tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    before = helper.checked(temporary)
    os.link(temporary, destination, follow_symlinks=False)
    for path in (temporary, destination):
        info = helper._stat(path)
        if (info.st_dev, info.st_ino, info.st_uid, info.st_nlink) != (before.st_dev, before.st_ino, UID, 2):
            raise AssetError("asset_verifier_receipt_publication_identity_changed")
    temporary.unlink()
    if helper.read_bytes(destination, limit=1024 * 1024) != data:
        raise AssetError("asset_verifier_receipt_publication_changed")
    return hashlib.sha256(data).hexdigest()


def system_python_hash(helper):
    path = Path(sys.executable).resolve()
    if path != Path('/usr/bin/python3.10'):
        raise AssetError('asset_verifier_fixed_system_python_required')
    before = helper.checked(path, private=False)
    if before.st_uid != 0 or before.st_mode & 0o022 or not 0 < before.st_size <= 8*1024**2:
        raise AssetError('asset_verifier_system_python_owner_invalid')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno());raw = stream.read(8*1024**2 + 1);after = os.fstat(stream.fileno())
    if len(raw) > 8*1024**2 or any(helper.key(value) != helper.key(before)
            for value in (opened, after, helper.checked(path, private=False))):
        raise AssetError('asset_verifier_system_python_changed')
    return hashlib.sha256(raw).hexdigest()


def execute(args):
    if (sys.platform != "linux" or sys.version_info[:2] != (3, 10) or os.getuid() != UID
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
        raise AssetError("asset_verifier_isolated_no_site_linux_cp310_required")
    cwd = Path.cwd()
    if (cwd.parent != BASE or str(UUID(cwd.name)) != cwd.name or Path(args.plan) != cwd / "transfer-plan.json"
            or args.plan_sha256 != PLAN_SHA or args.python_sha256 != PYTHON_SHA
            or cwd.is_symlink() or cwd.lstat().st_uid != UID or stat.S_IMODE(cwd.lstat().st_mode) != 0o700
            or len(os.sched_getaffinity(0)) > 4 or os.getpriority(os.PRIO_PROCESS, 0) != 19
            or Path("/proc/self/oom_score_adj").read_text().strip() != "1000"):
        raise AssetError("asset_verifier_fixed_owned_cpu_guard_required")
    helper = load_helper(cwd)
    if helper.hash_file(Path(__file__)) != args.source_sha256:
        raise AssetError("asset_verifier_source_changed")
    if system_python_hash(helper) != PYTHON_SHA:
        raise AssetError("asset_verifier_interpreter_changed")
    plan = helper.read_json(args.plan, limit=2 * 1024 ** 2, expected=PLAN_SHA)
    priority = helper.idle_io();trace = helper.MemoryTrace(cwd);helper._TRACE = trace
    try:
        trace.sample(force=True)
        result = verify_assets(plan, helper=helper, source_sha256=args.source_sha256, cwd=cwd)
        result.update(io_priority=priority, memory_trace=dict(path=str(trace.path), own_cgroup=str(trace.root), samples_before_publication=trace.samples))
        result["verification_receipt_sha256"] = publish_receipt(result, helper, cwd)
    finally:
        try:trace.sample(force=True)
        finally:trace.close();helper._TRACE = None
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__);parser.add_argument("--execute", action="store_true")
    for name in ("plan", "plan-sha256", "source-sha256", "python-sha256"):parser.add_argument("--" + name)
    args = parser.parse_args(argv)
    if not args.execute:
        print(json.dumps(dict(state="not_executed", model_loaded=False, gpu_used=False)));return 0
    if any(not getattr(args, name) for name in ("plan", "plan_sha256", "source_sha256", "python_sha256")):
        parser.error("Fixed parent plan, source and interpreter pins are required")
    def stopped(signum, frame):raise AssetError("asset_verifier_owned_job_stopped")
    signal.signal(signal.SIGTERM, stopped)
    try:result, code = execute(args), 0
    except BaseException as error:
        result, code = dict(schema_version=1, state="dfine_dev_input_verification_failed", source_sha256=args.source_sha256,
            transfer_plan_sha256=PLAN_SHA, error_code=str(error) if isinstance(error, AssetError) or type(error).__name__ == "FinalizeError" else type(error).__name__,
            full_inventory_and_sha256_verified=False, package_code_imported=False, model_loaded=False, gpu_used=False), 1
    cwd = Path.cwd()
    try:valid = cwd.parent == BASE and str(UUID(cwd.name)) == cwd.name and cwd.lstat().st_uid == UID and stat.S_IMODE(cwd.lstat().st_mode) == 0o700
    except (ValueError, OSError):valid = False
    if valid:
        fd = os.open(cwd / "dev-input-verification-result.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:stream.write(json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode())
    print(json.dumps(result));return code


if __name__ == "__main__":raise SystemExit(main())
