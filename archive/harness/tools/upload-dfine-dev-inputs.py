"""Fixed, opt-in D-FINE exposed DEV175 label-free asset staging; no ML, CUDA or model execution.

SFTP completion is explicitly SHA-unverified until the owned CPU verification
job succeeds. Interrupted partials and append-only attempt history are retained.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
from pathlib import Path, PurePosixPath
import re
import signal
import stat
import sys
import time
from types import ModuleType
from uuid import UUID, uuid4


PROJECT = Path(__file__).resolve().parent.parent
PLAN_PATH = PROJECT / "runtime/dfine-development/dev175-v1/transfer-plan.json"
PLAN_SHA256 = "9b789edeed8ba0aec72c1c3231edff67a1396f971cf9a20e48d6bee93620c3af"
CLIENT_SHA256 = "b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1"
GUARD_SHA256 = "3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659"
TARGET = "/tmp/mnc-harness-1015/assets/dfine-dev175-v1"
FILE_COUNT, TOTAL_BYTES = 184, 520881672
RATE, CHUNK = 8 * 1024 ** 2, 256 * 1024
RESERVE, RAM_RESERVE = 16 * 1024 ** 3, 32 * 1024 ** 3
QA = PROJECT / "qa-output/dfine-dev-input-upload"
SHA = re.compile(r"[0-9a-f]{64}\Z")
STAGE = PROJECT / "runtime/dfine-development/dev175-v1"
SOURCE_MANIFEST_SHA = "79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6"
TRAIN_RECEIPT_SHA = "c5685ea2756167fbeb47cf10952f7841d28620f7467bb3df906ce8fdfcf307c6"
PATCH_RECEIPT_SHA = "26dd5d9e104adac8586e2bdc0e6cc45463156497cbfc1ab0da4fde0e3ca7da8d"
TRAIN_REPORT_SHA = "05a35ef7b41c79f2e5eb6d9e237c3aeb4bd4ab440af1b25d9410740106a53fd4"
PATCH_REPORT_SHA = "58f1d612b2a7e14ce1051fec2e8495d88e18621fc1bf0ec2af0a81bfac2b036f"
METADATA_NAMES = {"dev-inputs.json", "inference-policy.json", *(f"batches/batch-{i:02d}.json" for i in range(7))}
POLICY = {"common_top_k": 5, "comparison": "score_greater_than_or_equal", "global_nms_iou": .5,
    "global_top_k": 100, "image_threshold": .3, "policy_version": "dfine_native1024_stride512_global100_v1",
    "region_threshold": .1, "schema_version": 1, "score_floor": .005, "scores_are_calibrated_probabilities": False,
    "source_class": 0, "stride": 512, "tile_size": 1024}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("dfine_upload_duplicate_json_key")
        result[key] = value
    return result


def local_plain(path, *, file=True):
    path = Path(path)
    if not path.is_absolute() or not path.is_relative_to(PROJECT) or path != path.resolve():
        raise ValueError("dfine_upload_local_path_outside_project")
    for current in (path, *path.parents):
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("dfine_upload_local_link_forbidden")
        if current == PROJECT:
            break
    info = path.lstat()
    if file and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
        raise ValueError("dfine_upload_local_file_alias_or_kind_invalid")
    return info


def read_json(path, *, limit=2 * 1024 ** 2, expected=None):
    info = local_plain(path)
    if info.st_size > limit:
        raise ValueError("dfine_upload_local_metadata_limit")
    def key(value):
        return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_nlink)
    with Path(path).open("rb") as stream:
        opened = os.fstat(stream.fileno());raw = stream.read(limit + 1);after = os.fstat(stream.fileno())
    if any(key(value) != key(info) for value in (opened, after, local_plain(path))) or len(raw) > limit:
        raise ValueError("dfine_upload_local_metadata_changed")
    if expected is not None and digest(raw) != expected:
        raise ValueError("dfine_upload_local_metadata_pin_changed")
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("dfine_upload_nonfinite_json")))


def file_hash(path):
    before = local_plain(path)
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError("dfine_upload_local_file_changed")
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
        after = os.fstat(stream.fileno())
    current = local_plain(path)
    if any((value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns) !=
           (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) for value in (after, current)):
        raise ValueError("dfine_upload_local_file_changed")
    return result.hexdigest()


def validate_plan(plan, *, hash_payloads=True):
    if (type(plan) is not dict or type(plan.get("schema_version")) is not int or plan["schema_version"] != 1
            or plan.get("purpose") != "reviewed_dfine_label_free_exposed_dev175_v1" or plan.get("remote_root") != TARGET
            or plan.get("owner_uid") != 1015 or plan.get("directory_mode") != 0o700
            or plan.get("file_count") != FILE_COUNT or plan.get("total_bytes") != TOTAL_BYTES
            or plan.get("transfer_bytes_per_second") != RATE or plan.get("required_free_reserve_bytes") != RESERVE
            or type(plan.get("samples")) is not int or plan["samples"] != 175
            or type(plan.get("batch_size")) is not int or plan["batch_size"] != 25
            or type(plan.get("batches")) is not int or plan["batches"] != 7
            or plan.get("source_manifest_sha256") != SOURCE_MANIFEST_SHA
            or any(plan.get(flag) is not False for flag in ("ground_truth_transferred", "gpu_used", "model_imported",
                "qualified_for_final", "physical_identity_verified"))
            or type(plan.get("files")) is not list or len(plan["files"]) != FILE_COUNT
            or digest(canonical(plan["files"])) != plan.get("files_fingerprint")):
        raise ValueError("dfine_upload_fixed_plan_contract_invalid")
    expected, seen_local, folded = {}, set(), set()
    for row in plan["files"]:
        if type(row) is not dict or set(row) != {"bytes", "local_path", "mode", "relative_path", "remote_path", "sha256"}:
            raise ValueError("dfine_upload_file_row_invalid")
        relative = row["relative_path"]
        if type(relative) is not str or type(row["local_path"]) is not str:
            raise ValueError("dfine_upload_file_path_or_pin_invalid")
        path = PurePosixPath(relative)
        local = Path(row["local_path"])
        if (type(relative) is not str or not relative or path.is_absolute() or path.as_posix() != relative
                or any(part in (".", "..") for part in path.parts) or "\\" in relative
                or not path.parts or any(ord(character) < 32 for character in relative)
                or path.parts[0] in (".transfer", ".upload-owner.json")
                or relative in expected or relative.casefold() in folded or row["remote_path"] != TARGET + "/" + relative
                or row["mode"] != 0o600 or type(row["mode"]) is not int
                or type(row["bytes"]) is not int or not 0 <= row["bytes"] <= TOTAL_BYTES
                or not isinstance(row["sha256"], str) or not SHA.fullmatch(row["sha256"])
                or str(local) in seen_local
                or local != STAGE.joinpath(*path.parts)
                or not (relative in METADATA_NAMES or re.fullmatch(r"inputs/[0-9a-f]{64}\.image", relative))):
            raise ValueError("dfine_upload_file_path_or_pin_invalid")
        info = local_plain(local)
        if info.st_size != row["bytes"] or hash_payloads and file_hash(local) != row["sha256"]:
            raise ValueError("dfine_upload_local_payload_pin_changed")
        seen_local.add(str(local));folded.add(relative.casefold())
        expected[relative] = dict(bytes=row["bytes"], sha256=row["sha256"], mode=0o600)
    if sum(row["bytes"] for row in expected.values()) != TOTAL_BYTES:
        raise ValueError("dfine_upload_total_bytes_changed")
    validate_label_free_payloads(expected, lambda name: read_json(STAGE / name,
        expected=expected[name]["sha256"]))
    return dict(schema_version=1, purpose="fixed_dfine_uploaded_dev_inputs_inventory_v1", root=TARGET,
        owner_uid=1015, transfer_plan_sha256=PLAN_SHA256, files=expected, file_count=FILE_COUNT, total_bytes=TOTAL_BYTES)


def validate_label_free_payloads(files, read):
    """Exact allowlists: no GT, original filenames, labels or extra metadata."""
    def request(value, size):
        if (type(value) is not dict or set(value) != {"schema_version", "role", "samples"}
                or type(value["schema_version"]) is not int or value["schema_version"] != 1
                or value["role"] != "DEV_INPUTS_ONLY" or type(value["samples"]) is not list
                or len(value["samples"]) != size):
            raise ValueError("dfine_upload_label_free_request_schema_invalid")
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
                raise ValueError("dfine_upload_label_free_sample_invalid")
            seen.add(row["sample_id"])
        return value["samples"]
    whole = request(read("dev-inputs.json"), 175)
    expected_names = METADATA_NAMES | {"inputs/" + row["sample_id"] + ".image" for row in whole}
    if set(files) != expected_names or len({row["image_sha256"] for row in whole}) != 175:
        raise ValueError("dfine_upload_exact_dev_inventory_required")
    for index in range(7):
        if request(read(f"batches/batch-{index:02d}.json"), 25) != whole[index * 25:(index + 1) * 25]:
            raise ValueError("dfine_upload_dev_batch_membership_changed")
    policy = read("inference-policy.json")
    if (type(policy) is not dict or set(policy) != set(POLICY)
            or any(type(policy[key]) is not type(value) or policy[key] != value for key, value in POLICY.items())):
        raise ValueError("dfine_upload_fixed_inference_policy_changed")
    return dict(samples=175, batches=7, batch_size=25, ground_truth_transferred=False,
                qualified_for_final=False, physical_identity_verified=False)


def load_client():
    source = PROJECT / "tools/run-lab-cuda-smoke.py"
    guard = PROJECT / "mnc_harness/lab_guard.py"
    if file_hash(source) != CLIENT_SHA256 or file_hash(guard) != GUARD_SHA256:
        raise ValueError("dfine_upload_reviewed_connection_source_changed")
    raw = source.read_bytes()
    if digest(raw) != CLIENT_SHA256:
        raise ValueError("dfine_upload_reviewed_connection_source_changed")
    name = "_dfine_upload_reviewed_cuda_client"
    module = ModuleType(name);module.__file__ = str(source);sys.modules[name] = module
    exec(compile(raw, str(source), "exec"), module.__dict__)
    return module


def cuda_evidence(client):
    pointer = PROJECT / "qa-output/lab-cuda-smoke/success.json"
    report = read_json(pointer)
    job = report.get("job_id")
    if type(job) is not str or str(UUID(job)) != job:
        raise ValueError("dfine_upload_successful_cuda_required")
    original = pointer.parent / (job + ".json")
    raw_hash = file_hash(original)
    original_value = read_json(original, expected=raw_hash)
    if report.get("original_report_sha256") != raw_hash or any(report.get(key) != value for key, value in original_value.items()):
        raise ValueError("dfine_upload_cuda_success_pointer_changed")
    audit = report.get("post_exit_audit", {})
    cuda, runtime = audit.get("cuda_result") or {}, audit.get("runtime_receipt") or {}
    spec = client.reconstruct_spec(report["spec"])
    cleanup = client.evaluate_cleanup(audit, spec)
    if (report.get("state") != "cuda_arithmetic_and_cleanup_verified" or report.get("cleanup_verified") is not True
            or spec.guardian_sha256 != GUARD_SHA256
            or cleanup.get("cleanup_verified") is not True or report.get("exit_code") != 0
            or report.get("ssh_connection_closed") is not True or audit.get("unit_inactive") is not True
            or (audit.get("receipt") or {}).get("state") != "worker_succeeded"
            or cuda.get("state") != "cuda_arithmetic_verified" or cuda.get("cuda_math_passed") is not True
            or cuda.get("model_loaded") is not False or cuda.get("training_performed") is not False
            or runtime.get("state") != "completed_runtime_reverified" or runtime.get("tree_reverified_after_entrypoint") is not True
            or runtime.get("registration") != report["spec"]["command"]["runtime_registration"]
            or report.get("source_pins", {}).get(str(PROJECT / "tools/run-lab-cuda-smoke.py")) != CLIENT_SHA256
            or report.get("source_pins", {}).get(str(PROJECT / "mnc_harness/lab_guard.py")) != GUARD_SHA256):
        raise ValueError("dfine_upload_successful_cleaned_cuda_required")
    return dict(job_id=job, report_sha256=raw_hash, pointer_sha256=file_hash(pointer), runtime_registration=runtime["registration"])


def prior_asset_evidence(client):
    """Read the immutable actual TRAIN and correction proofs before connecting.

    These are already completed CPU jobs, not a reason to launch any compute.
    The parent schedules this SFTP-only action and its later CPU verifier.
    """
    proofs = {}
    cases = (
        ("train", "qa-output/dfine-lab-upload/asset-verification-success.json", TRAIN_REPORT_SHA,
         "verify_dfine_assets", "asset_verification_verified", "asset_verification_receipt", TRAIN_RECEIPT_SHA,
         "dfine_assets_full_sha256_verified", 701, 1931276571),
        ("correction", "qa-output/dfine-worker-patch/success.json", PATCH_REPORT_SHA,
         "stage_dfine_worker_patch", "worker_correction_verified", "worker_correction_receipt", PATCH_RECEIPT_SHA,
         "dfine_worker_correction_sha256_verified", 5, 60265))
    for name, relative, report_sha, scenario, flag, receipt_key, receipt_sha, state, count, size in cases:
        pointer_path = PROJECT / relative
        report = read_json(pointer_path)
        job = report.get("job_id")
        if type(job) is not str or str(UUID(job)) != job:
            raise ValueError("dfine_upload_actual_asset_prerequisite_missing")
        original_path = PROJECT / "qa-output/lab-guard" / (job + ".json")
        original = read_json(original_path, expected=report_sha)
        audit = report.get("post_exit_audit") or {}
        published = audit.get(receipt_key) or {}
        spec_value = dict(report["spec"])
        command = dict(spec_value.pop("command"))
        command["arguments"] = tuple(command.get("arguments", ()))
        command["readonly_file_pins"] = tuple(tuple(row) for row in command.get("readonly_file_pins", ()))
        if command.get("runtime_registration") is not None:
            raise ValueError("dfine_upload_prior_cpu_spec_changed")
        spec = client.JobSpec(**{**spec_value, "policy": client.GuardPolicy(**spec_value["policy"])},
                              command=client.ReviewedCommand(**command))
        if (spec.policy.mode != "cpu" or spec.gpu_uuid is not None or spec.guardian_sha256 != GUARD_SHA256
                or report.get("original_report_sha256") != report_sha
                or report != {**original, "original_report_sha256": report_sha}
                or report.get("scenario") != scenario or report.get(flag) is not True
                or type(report.get("exit_code")) is not int or report["exit_code"] != 0
                or report.get("cleanup_verified") is not True or report.get("ssh_connection_closed") is not True
                or audit.get(receipt_key + "_sha256") != receipt_sha or digest(canonical(published)) != receipt_sha
                or published.get("state") != state or type(published.get("file_count")) is not int
                or published["file_count"] != count or published.get("total_bytes") != size
                or client.evaluate_cleanup(audit, spec).get("cleanup_verified") is not True):
            raise ValueError("dfine_upload_actual_cleaned_asset_prerequisite_changed")
        proofs[name] = dict(job_id=job, report_sha256=report_sha, receipt_sha256=receipt_sha,
                            pointer_sha256=file_hash(pointer_path))
    return proofs


# Fixed metadata protocol only. Asset bytes are never hashed in this process;
# full byte verification belongs to the separately owned CPU guardian job.
REMOTE = r'''
import json,os,pathlib,stat,time,hashlib,shutil,re,math
c=json.loads(c);BASE=pathlib.Path('/tmp/mnc-harness-1015');ROOT=BASE/'assets/dfine-dev175-v1'
UID=1015;PLAN='9b789edeed8ba0aec72c1c3231edff67a1396f971cf9a20e48d6bee93620c3af'
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def fail(code):raise ValueError('dfine_upload_'+code)
def directory(p,create=False):
 if create and not p.exists():p.mkdir(mode=0o700)
 i=p.lstat()
 if not stat.S_ISDIR(i.st_mode) or stat.S_ISLNK(i.st_mode) or i.st_uid!=UID or stat.S_IMODE(i.st_mode)!=0o700:fail('remote_directory_invalid')
def plain(p):
 i=p.lstat()
 if not stat.S_ISREG(i.st_mode) or i.st_uid!=UID or i.st_nlink!=1 or stat.S_IMODE(i.st_mode)!=0o600:fail('remote_file_owner_or_alias_invalid')
 return i
def identity(i):return {k:getattr(i,'st_'+k) for k in ('dev','ino','uid','size','mtime_ns','ctime_ns','nlink')}
def content(p,limit,expected=None):
 i=plain(p)
 if i.st_size>limit:fail('remote_metadata_limit')
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb') as f:
  a=os.fstat(f.fileno());data=f.read(limit+1);b=os.fstat(f.fileno())
 if identity(a)!=identity(i) or identity(a)!=identity(b) or identity(plain(p))!=identity(i) or len(data)>limit:fail('remote_metadata_changed')
 if expected is not None and hashlib.sha256(data).hexdigest()!=expected:fail('remote_metadata_pin_changed')
 return data
def exclusive(p,data=b''):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb') as f:f.write(data);f.flush()
 return identity(plain(p))
def resource():
 memory={line.split(':',1)[0]:int(line.split()[1])*1024 for line in pathlib.Path('/proc/meminfo').read_text().splitlines() if len(line.split())>=2}
 match=re.search(r'^full .*?avg10=([0-9.]+)',pathlib.Path('/proc/pressure/memory').read_text(),re.M)
 psi=float(match[1]) if match else None;free=shutil.disk_usage(ROOT if ROOT.exists() else BASE).free
 remaining=c.get('remaining_file_bytes',0)
 if type(remaining)is not int or not 0<=remaining<=520881672:fail('remaining_file_invalid')
 reasons=[]
 if psi is None or not math.isfinite(psi) or psi>.5:reasons.append('host_memory_pressure')
 if memory.get('MemAvailable',0)<32*1024**3:reasons.append('host_memory_reserve_low')
 if free<16*1024**3+remaining+1024**2:reasons.append('disk_reserve_and_remaining_file_low')
 return dict(admitted=not reasons,reasons=reasons,observed_monotonic=time.monotonic(),memory_available_bytes=memory.get('MemAvailable'),memory_psi_full_avg10=psi,disk_free_bytes=free,remaining_file_bytes=remaining)
def parents(p,root,create=True):
 if not p.is_relative_to(root):fail('path_outside_fixed_root')
 for parent in reversed(p.relative_to(root).parents):
  if parent!=pathlib.Path('.'):directory(root/parent,create)
def event(v):
 p=ROOT/'.transfer/journal.jsonl';data=canonical(dict(v,plan_sha256=PLAN,source_sha256=owner['source_sha256'],observed_monotonic=time.monotonic()))+b'\n'
 if p.exists():
  i=plain(p)
  if i.st_size>16*1024**2:fail('remote_journal_limit')
  fd=os.open(p,os.O_WRONLY|os.O_APPEND|os.O_NOFOLLOW)
 else:fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'ab') as f:f.write(data);f.flush()
def inventory():
 v=json.loads(content(ROOT/'.transfer/inventory.json',512*1024,owner['inventory_sha256']))
 if v.get('root')!=str(ROOT) or v.get('owner_uid')!=UID or v.get('transfer_plan_sha256')!=PLAN or v.get('file_count')!=184 or v.get('total_bytes')!=520881672 or len(v.get('files',{}))!=184:fail('inventory_contract_changed')
 return v
def relative(v):
 if type(v)is not str:fail('relative_path_invalid')
 p=pathlib.PurePosixPath(v)
 if not v or not p.parts or p.is_absolute() or p.as_posix()!=v or '..'in p.parts or '\\'in v or any(ord(x)<32 for x in v) or p.parts[0]in('.transfer','.upload-owner.json'):fail('relative_path_invalid')
 return p
def publish(part,dest):
 before=plain(part)
 if dest.exists() or dest.is_symlink():fail('unknown_existing_destination_preserved')
 os.link(part,dest,follow_symlinks=False)
 for p in (part,dest):
  i=p.lstat()
  if (i.st_dev,i.st_ino,i.st_uid,i.st_nlink)!=(before.st_dev,before.st_ino,UID,2):fail('publish_identity_changed')
 part.unlink()
 return identity(plain(dest))
try:
 if os.getuid()!=UID:fail('remote_uid_changed')
 os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:4]);os.nice(max(0,19-os.getpriority(os.PRIO_PROCESS,0)))
 directory(BASE);owner=c['owner']
 if owner.get('root')!=str(ROOT) or owner.get('owner_uid')!=UID or owner.get('transfer_plan_sha256')!=PLAN or owner.get('file_count')!=184 or owner.get('total_bytes')!=520881672:fail('owner_contract_invalid')
 if not re.fullmatch('[0-9a-f]{64}',owner.get('source_sha256','')) or not re.fullmatch('[0-9a-f]{64}',owner.get('inventory_sha256','')):fail('owner_pins_invalid')
 status=resource()
 if not status['admitted']:print(json.dumps(dict(ok=False,error_code='dfine_upload_resource_stop_ours_first',resource=status)));raise SystemExit(0)
 op=c['op']
 if op=='setup':
  directory(BASE/'assets',True);fresh=not ROOT.exists();directory(ROOT,True)
  if fresh:exclusive(ROOT/'.upload-owner.json',canonical(owner))
  if content(ROOT/'.upload-owner.json',65536)!=canonical(owner):fail('remote_owner_changed')
  directory(ROOT/'.transfer',True);directory(ROOT/'.transfer/partials',True)
 else:
  directory(BASE/'assets');directory(ROOT);directory(ROOT/'.transfer')
  if content(ROOT/'.upload-owner.json',65536)!=canonical(owner):fail('remote_owner_changed')
 if op in ('setup','resource'):
  ready=(ROOT/'.transfer/inventory.json').exists()
  if ready:inventory()
  output=dict(resource=status,inventory_present=ready)
 elif op=='prepare_inventory':
  attempt=str(__import__('uuid').UUID(c['attempt_id']));part=ROOT/'.transfer'/('inventory.'+attempt+'.part')
  output=dict(path=str(part),identity=exclusive(part),resource=status)
 elif op=='commit_inventory':
  attempt=str(__import__('uuid').UUID(c['attempt_id']));part=ROOT/'.transfer'/('inventory.'+attempt+'.part')
  raw=content(part,512*1024,owner['inventory_sha256']);v=json.loads(raw)
  if v.get('root')!=str(ROOT) or v.get('transfer_plan_sha256')!=PLAN:fail('inventory_contract_changed')
  output=dict(identity=publish(part,ROOT/'.transfer/inventory.json'),inventory_present=True,resource=status)
 elif op in ('prepare','commit','status','finish'):
  v=inventory();files=v['files']
  if op=='status':
   committed={};journal=ROOT/'.transfer/journal.jsonl'
   if journal.exists():
    for line in content(journal,16*1024**2).splitlines():
     row=json.loads(line)
     if row.get('source_sha256')!=owner['source_sha256'] or row.get('plan_sha256')!=PLAN:fail('remote_journal_owner_changed')
     if row.get('kind')=='commit':
      name=row['relative_path'];relative(name)
      if name not in files or row.get('bytes')!=files[name]['bytes'] or row.get('expected_sha256')!=files[name]['sha256'] or row.get('local_stream_sha256')!=files[name]['sha256'] or row.get('remote_sha256_verified')is not False:fail('remote_journal_commit_changed')
      dest=ROOT/name;parents(dest,ROOT,False)
      if identity(plain(dest))!=row['remote_identity']:fail('completed_destination_changed')
      committed[name]=row
   output=dict(completed=committed,resource=status)
  elif op=='finish':
   expected=set(files);seen=set()
   for path in ROOT.rglob('*'):
    if path.relative_to(ROOT).parts[0] in ('.transfer','.upload-owner.json'):continue
    if path.is_dir():directory(path)
    else:
     name=path.relative_to(ROOT).as_posix();i=plain(path)
     if name not in files or i.st_size!=files[name]['bytes']:fail('final_inventory_size_changed')
     seen.add(name)
   if seen!=expected:fail('final_inventory_incomplete')
   event(dict(kind='upload_complete',attempt_id=c['attempt_id'],remote_sha256_verified=False))
   output=dict(state='upload_complete_awaiting_guarded_verification',file_count=len(seen),total_bytes=sum(x['bytes'] for x in files.values()),remote_sha256_verified=False,resource=status)
  else:
   name=c['relative_path'];p=relative(name)
   if name not in files:fail('file_not_in_fixed_inventory')
   row=files[name];attempt=str(__import__('uuid').UUID(c['attempt_id']))
   area=ROOT/'.transfer/partials'/attempt;directory(area,True);part=area/name;parents(part,area)
   dest=ROOT/name;parents(dest,ROOT)
   if op=='prepare':
    if dest.exists() or dest.is_symlink():fail('unknown_existing_destination_preserved')
    metadata=exclusive(part);event(dict(kind='prepare',attempt_id=attempt,relative_path=name,partial_path=str(part),remote_identity=metadata))
    output=dict(path=str(part),identity=metadata,resource=status)
   else:
    i=plain(part)
    if i.st_size!=row['bytes'] or c.get('local_stream_sha256')!=row['sha256']:fail('uploaded_size_or_stream_changed')
    metadata=publish(part,dest)
    record=dict(kind='commit',attempt_id=attempt,relative_path=name,bytes=row['bytes'],expected_sha256=row['sha256'],local_stream_sha256=c['local_stream_sha256'],remote_identity=metadata,remote_sha256_verified=False)
    event(record);output=dict(record=record,resource=status)
 else:fail('unreviewed_protocol_operation')
 print(json.dumps(dict(ok=True,**output)))
except SystemExit:raise
except BaseException as e:
 code=str(e) if isinstance(e,ValueError) and str(e).startswith('dfine_upload_') else 'dfine_upload_remote_'+type(e).__name__
 print(json.dumps(dict(ok=False,error_code=code)))
'''


def remote(client_module, client, owner, op, **data):
    started = time.monotonic()
    value = client_module.remote_json(client, REMOTE, dict(owner=owner, op=op, **data), timeout=2, limit=1024 ** 2)
    if time.monotonic() - started > (.5 if op == "resource" else 2) or type(value) is not dict or value.get("ok") is not True:
        code = value.get("error_code") if type(value) is dict else None
        raise ValueError(code if type(code) is str and code.startswith("dfine_upload_") else "dfine_upload_remote_readback_unverified")
    resource = value.get("resource") or {}
    if (resource.get("admitted") is not True or resource.get("reasons") != []
            or type(resource.get("memory_available_bytes")) is not int or resource["memory_available_bytes"] < RAM_RESERVE
            or type(resource.get("memory_psi_full_avg10")) not in (int, float)
            or not math.isfinite(resource["memory_psi_full_avg10"]) or not 0 <= resource["memory_psi_full_avg10"] <= .5
            or type(resource.get("observed_monotonic")) not in (int, float) or not math.isfinite(resource["observed_monotonic"])
            or type(resource.get("disk_free_bytes")) is not int
            or resource["disk_free_bytes"] < RESERVE + data.get("remaining_file_bytes", 0) + 1024 ** 2):
        raise ValueError("dfine_upload_resource_evidence_unverified")
    return value


def transfer_stream(sftp, local, remote_path, size, expected_sha, *, check, journal, sleeper=time.sleep, clock=time.monotonic):
    before = local_plain(local)
    result, sent, last = hashlib.sha256(), 0, None
    with Path(local).open("rb") as source, sftp.file(remote_path, "r+b") as destination:
        destination.settimeout(.5)
        destination.set_pipelined(False)
        def owned_handle(expected_size):
            info = destination.stat()
            if (getattr(info, "st_uid", None) != 1015 or not stat.S_ISREG(getattr(info, "st_mode", 0))
                    or stat.S_IMODE(info.st_mode) != 0o600 or getattr(info, "st_size", None) != expected_size):
                raise ValueError("dfine_upload_remote_handle_owner_mode_or_size_changed")
        owned_handle(0)
        opened = os.fstat(source.fileno())
        if (opened.st_dev, opened.st_ino, opened.st_size) != (before.st_dev, before.st_ino, size):
            raise ValueError("dfine_upload_local_file_changed")
        while True:
            chunk = source.read(CHUNK)
            if not chunk:
                break
            if sent + len(chunk) > size:
                raise ValueError("dfine_upload_local_file_grew")
            # Rate limit BEFORE the network write, with no queued pipeline.
            sleeper(len(chunk) / RATE)
            if last is None or clock() - last >= .25:
                observed_before_request = clock()
                check(size - sent);last = observed_before_request
            if len(chunk) > CHUNK or last is None or clock() - last > 1:
                raise ValueError("dfine_upload_fresh_resource_observation_required")
            destination.write(chunk)
            sent += len(chunk);result.update(chunk)
            journal(dict(kind="chunk_acknowledged", bytes=sent, remaining_bytes=size - sent))
        destination.flush()
        owned_handle(size)
        after = os.fstat(source.fileno())
    current = local_plain(local)
    if (sent != size or result.hexdigest() != expected_sha
            or any((x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) for x in (after, current))):
        raise ValueError("dfine_upload_local_stream_pin_changed")
    check(0)  # File boundary also gets a fresh resource observation.
    return result.hexdigest()


def save(path, value):
    path = Path(path)
    temporary = path.with_suffix(".tmp")
    if temporary.exists() or temporary.is_symlink():
        raise ValueError("dfine_upload_unknown_local_temporary_preserved")
    with temporary.open("xb") as stream:
        stream.write(canonical(value))
    temporary.replace(path)


def prior_status(source_sha):
    path = QA / "transfer-status.json"
    if not path.exists():
        return None
    pointer = read_json(path)
    attempt = pointer.get("attempt_id")
    if type(attempt) is not str or str(UUID(attempt)) != attempt:
        raise ValueError("dfine_upload_prior_attempt_invalid")
    report_path = QA / (attempt + ".json")
    if file_hash(report_path) != pointer.get("report_sha256"):
        raise ValueError("dfine_upload_prior_report_changed")
    value = read_json(report_path)
    if (value.get("source_sha256") != source_sha or value.get("transfer_plan_sha256") != PLAN_SHA256
            or value.get("root") != TARGET or value.get("owner_uid") != 1015):
        raise ValueError("dfine_upload_prior_owner_or_source_changed")
    if value.get("state") not in ("upload_complete_awaiting_guarded_verification", "failed_or_interrupted") or value.get("ssh_connection_closed") is not True:
        raise ValueError("dfine_upload_previous_connection_cleanup_required")
    if value["state"] == "upload_complete_awaiting_guarded_verification":
        inventory, result = value.get("inventory") or {}, value.get("upload_result") or {}
        if (len(value.get("completed", {})) != FILE_COUNT or set(value["completed"]) != set(inventory.get("files", {}))
                or result.get("file_count") != FILE_COUNT or result.get("total_bytes") != TOTAL_BYTES
                or result.get("remote_sha256_verified") is not False or value.get("remote_sha256_verified") is not False
                or value.get("sftp_connection_closed") is not True or value.get("model_loaded") is not False or value.get("gpu_used") is not False):
            raise ValueError("dfine_upload_cached_completion_incomplete")
    return value


def run_upload():
    logging.disable(logging.CRITICAL)
    source_sha = file_hash(Path(__file__))
    previous = prior_status(source_sha)
    if previous and previous["state"] == "upload_complete_awaiting_guarded_verification":
        print(json.dumps(dict(state=previous["state"], attempt_id=previous["attempt_id"], cached=True, remote_sha256_verified=False)))
        return 0
    if file_hash(PLAN_PATH) != PLAN_SHA256:
        raise ValueError("dfine_upload_transfer_plan_changed")
    plan = read_json(PLAN_PATH, expected=PLAN_SHA256)
    inventory = validate_plan(plan)
    inventory_bytes = canonical(inventory)
    module = load_client()
    cuda = cuda_evidence(module)  # No SSH connection before this proof.
    assets = prior_asset_evidence(module)
    attempt = str(uuid4())
    owner = dict(schema_version=1, kind="fixed_dfine_dev_input_upload", root=TARGET, owner_uid=1015,
        transfer_plan_sha256=PLAN_SHA256, source_sha256=source_sha, inventory_sha256=digest(inventory_bytes),
        file_count=FILE_COUNT, total_bytes=TOTAL_BYTES)
    QA.mkdir(parents=True, exist_ok=True)
    if not stat.S_ISDIR(local_plain(QA, file=False).st_mode):
        raise ValueError("dfine_upload_local_control_directory_invalid")
    report_path, event_path = QA / (attempt + ".json"), QA / (attempt + ".events.jsonl")
    if report_path.exists() or event_path.exists() or report_path.is_symlink() or event_path.is_symlink():
        raise ValueError("dfine_upload_attempt_already_exists")
    history = list(previous.get("history", [])) + [dict(attempt_id=previous["attempt_id"], report_sha256=file_hash(QA / (previous["attempt_id"] + ".json")))] if previous else []
    lock = QA / ".upload.lock"
    descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(canonical(dict(attempt_id=attempt, source_sha256=source_sha, transfer_plan_sha256=PLAN_SHA256, pid=os.getpid())))
    lock_identity = lock.lstat()
    report = dict(schema_version=1, attempt_id=attempt, state="created_not_connected", source_sha256=source_sha,
        transfer_plan_sha256=PLAN_SHA256, inventory_sha256=digest(inventory_bytes), inventory=inventory,
        owner=owner, owner_sha256=digest(canonical(owner)), root=TARGET, owner_uid=1015, cuda_prerequisite=cuda,
        asset_prerequisites=assets, ground_truth_transferred=False, qualified_for_final=False,
        physical_identity_verified=False, exposed_development_inputs=True,
        file_count=FILE_COUNT, total_bytes=TOTAL_BYTES, history=history, completed={},
        remote_sha256_verified=False, model_loaded=False, gpu_used=False, started_at=time.time(), ssh_connection_closed=None)
    def event(value):
        if not event_path.exists():
            with event_path.open("xb"):
                pass
        before = local_plain(event_path)
        with event_path.open("ab") as stream:
            current = os.fstat(stream.fileno())
            if (current.st_dev, current.st_ino, current.st_nlink) != (before.st_dev, before.st_ino, 1):
                raise ValueError("dfine_upload_local_event_identity_changed")
            stream.write(canonical(dict(value, observed_monotonic=time.monotonic())) + b"\n")
    def checkpoint():
        save(report_path, report)
        save(QA / "transfer-status.json", dict(attempt_id=attempt, report_sha256=file_hash(report_path), source_sha256=source_sha, transfer_plan_sha256=PLAN_SHA256))
    client = sftp = None
    def stopped(signum, frame):
        raise InterruptedError("dfine_upload_interrupted")
    signals = {number: signal.signal(number, stopped) for number in (signal.SIGINT, signal.SIGTERM)}
    try:
        checkpoint();event(dict(kind="attempt_started", history=history))
        client = module.connect();report.update(state="connected_owned_transfer", connected=True);checkpoint()
        setup = remote(module, client, owner, "setup", remaining_file_bytes=0)
        sftp = client.open_sftp();sftp.get_channel().settimeout(.5)
        if not setup["inventory_present"]:
            prepared = remote(module, client, owner, "prepare_inventory", attempt_id=attempt, remaining_file_bytes=len(inventory_bytes))
            # This derived metadata has no local source paths or credentials.
            local_inventory = QA / (attempt + ".inventory.json")
            with local_inventory.open("xb") as stream:stream.write(inventory_bytes)
            report["current_partial"] = dict(kind="inventory", remote_path=prepared["path"], identity=prepared["identity"], bytes_acknowledged=0)
            checkpoint()
            transfer_stream(sftp, local_inventory, prepared["path"], len(inventory_bytes), owner["inventory_sha256"],
                check=lambda remaining: remote(module, client, owner, "resource", remaining_file_bytes=remaining), journal=event)
            remote(module, client, owner, "commit_inventory", attempt_id=attempt, remaining_file_bytes=0)
            report.pop("current_partial", None)
        status = remote(module, client, owner, "status", remaining_file_bytes=0)
        report["completed"] = status["completed"];checkpoint()
        for row in plan["files"]:
            name = row["relative_path"]
            if name in report["completed"]:
                event(dict(kind="owned_completed_file_reused", relative_path=name));continue
            prepared = remote(module, client, owner, "prepare", attempt_id=attempt, relative_path=name, remaining_file_bytes=row["bytes"])
            report["current_partial"] = dict(relative_path=name, remote_path=prepared["path"], identity=prepared["identity"], bytes_acknowledged=0)
            checkpoint()
            def chunk_event(value):
                report["current_partial"]["bytes_acknowledged"] = value["bytes"]
                event(dict(value, relative_path=name, partial_path=prepared["path"]))
            stream_sha = transfer_stream(sftp, Path(row["local_path"]), prepared["path"], row["bytes"], row["sha256"],
                check=lambda remaining: remote(module, client, owner, "resource", remaining_file_bytes=remaining),
                journal=chunk_event)
            committed = remote(module, client, owner, "commit", attempt_id=attempt, relative_path=name,
                local_stream_sha256=stream_sha, remaining_file_bytes=0)
            report["completed"][name] = committed["record"]
            report.pop("current_partial", None);checkpoint()
        result = remote(module, client, owner, "finish", attempt_id=attempt, remaining_file_bytes=0)
        report.update(state=result["state"], upload_result=result)
    except BaseException as error:
        report.update(state="failed_or_interrupted", error_code=str(error) if isinstance(error, ValueError) and str(error).startswith("dfine_upload_") else type(error).__name__)
        if report.get("current_partial") is not None:
            report["current_partial"]["acknowledged_bytes_are_lower_bound"] = True
        event(dict(kind="failed_or_interrupted", error_code=report["error_code"], current_partial=report.get("current_partial")))
    finally:
        sftp_closed, ssh_closed = True, True
        if sftp is not None:
            try:sftp.close()
            except BaseException:sftp_closed = False
        if client is not None:
            try:
                client.close()
                transport = client.get_transport()
                ssh_closed = transport is None or not transport.is_active()
            except BaseException:ssh_closed = False
        report.update(sftp_connection_closed=sftp_closed, ssh_connection_closed=ssh_closed, ended_at=time.time())
        checkpoint()
        for number, handler in signals.items():signal.signal(number, handler)
        # Only the exact local control file created by this invocation.
        current_lock = lock.lstat()
        if ((current_lock.st_dev, current_lock.st_ino, current_lock.st_nlink) == (lock_identity.st_dev, lock_identity.st_ino, 1)
                and read_json(lock).get("attempt_id") == attempt):
            lock.unlink()
    print(json.dumps({key:report.get(key) for key in ("state", "attempt_id", "error_code", "ssh_connection_closed", "remote_sha256_verified")}))
    return 0 if report["state"] == "upload_complete_awaiting_guarded_verification" and report["ssh_connection_closed"] is True and report["sftp_connection_closed"] is True else 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)
    if not args.execute:
        print(json.dumps(dict(state="not_executed", model_loaded=False, gpu_used=False)))
        return 0
    try:
        return run_upload()
    except BaseException as error:
        code = str(error) if isinstance(error, ValueError) and str(error).startswith("dfine_upload_") else type(error).__name__
        print(json.dumps(dict(state="not_verified", error_code=code, model_loaded=False, gpu_used=False, remote_sha256_verified=False)))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
