"""Tighten only the completed, externally pinned private runtime directories.

Stdlib only. No package, .pth, pip, network, model, CUDA or source-tree writes.
Run under the owned CPU guard after installer exit and verified cleanup.
"""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
import ctypes
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import signal
import stat
import sys
import time
from uuid import UUID


BASE = Path("/tmp/mnc-harness-1015")
TARGET = BASE / "environments/cuda-cp310-v1"
UID = 1015
GIB = 1024 ** 3
SHA = re.compile(r"[0-9a-f]{64}\Z")
READ_BYTES_PER_SECOND = 64 * 1024 ** 2
_TRACE = None
FIELDS = {"root", "owner_uid", "manifest_sha256", "tree_sha256", "requirements_audit_sha256",
          "lock_sha256", "installer_source_sha256", "input_sha256", "python_sha256", "file_count",
          "site_bytes", "review_ref", "torch_version", "torch_cuda_version"}


class FinalizeError(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise FinalizeError("duplicate_json_key")
        result[key] = value
    return result


def _stat(path):
    return Path(path).lstat()


def key(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
            info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def checked(path, *, directory=False, open_directories=False, private=True):
    info = _stat(path)
    if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400
            or not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode))):
        raise FinalizeError("runtime_link_or_special_forbidden")
    modes = (0o700, 0o750, 0o755, 0o775) if directory and open_directories else (0o700,) if directory else (0o600, 0o700)
    if private and (info.st_uid != UID or stat.S_IMODE(info.st_mode) not in modes):
        raise FinalizeError("runtime_owner_or_mode_invalid")
    if not directory and info.st_nlink != 1:
        raise FinalizeError("runtime_hardlink_forbidden")
    return info


def read_bytes(path, *, limit, expected=None):
    before = checked(path)
    if before.st_size > limit or stat.S_IMODE(before.st_mode) != 0o600:
        raise FinalizeError("control_file_size_or_mode_invalid")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if key(opened) != key(before):
            raise FinalizeError("control_file_changed")
        value = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    if len(value) > limit or key(after) != key(opened) or key(checked(path)) != key(before):
        raise FinalizeError("control_file_changed")
    if expected is not None and hashlib.sha256(value).hexdigest() != expected:
        raise FinalizeError("external_control_pin_changed")
    return value


def read_json(path, *, limit, expected=None):
    return json.loads(read_bytes(path, limit=limit, expected=expected), object_pairs_hook=unique)


def hash_file(path, before=None):
    if any(not hasattr(os, name) for name in ("posix_fadvise", "POSIX_FADV_SEQUENTIAL", "POSIX_FADV_DONTNEED")):
        raise FinalizeError("cache_advice_unavailable")
    before = before or checked(path)
    digest = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if key(opened) != key(before):
            raise FinalizeError("runtime_file_changed")
        os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_SEQUENTIAL)
        offset = 0
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            os.posix_fadvise(stream.fileno(), offset, len(chunk), os.POSIX_FADV_DONTNEED)
            offset += len(chunk)
            if _TRACE is not None:
                _TRACE.sample()
            time.sleep(len(chunk) / READ_BYTES_PER_SECOND)
        os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        after = os.fstat(stream.fileno())
    if key(after) != key(opened) or key(checked(path)) != key(before):
        raise FinalizeError("runtime_file_changed")
    return digest.hexdigest()


class MemoryTrace:
    """Persist only this owned unit's memory evidence; no watcher thread."""

    def __init__(self, cwd):
        cgroups = Path("/proc/self/cgroup").read_text().splitlines()
        path = next(line.split(":", 2)[2] for line in cgroups if line.startswith("0::"))
        if not path.endswith("/mnc-harness-" + cwd.name + ".service") or ".." in PurePosixPath(path).parts:
            raise FinalizeError("own_memory_cgroup_unverified")
        self.root = Path("/sys/fs/cgroup") / path.lstrip("/")
        self.path = cwd / "runtime-memory-samples.jsonl"
        descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.stream = os.fdopen(descriptor, "wb")
        self.last = None
        self.samples = 0

    def sample(self, *, force=False):
        now = time.monotonic()
        if not force and self.last is not None and now - self.last < 1:
            return
        values = {}
        for name in ("memory.current", "memory.peak", "memory.stat", "memory.events", "memory.pressure"):
            try:
                with (self.root / name).open("rb") as stream:
                    raw = stream.read(65537)
                values[name] = {"available": len(raw) <= 65536, "raw": raw.decode("ascii") if len(raw) <= 65536 else None}
            except (OSError, UnicodeError):
                values[name] = {"available": False, "raw": None}
        row = dict(monotonic=now, pid=os.getpid(), uid=UID, cgroup=str(self.root), values=values)
        data = canonical(row) + b"\n"
        if len(data) > 65536:
            raise FinalizeError("own_memory_trace_record_too_large")
        self.stream.write(data)
        self.stream.flush()
        self.last = now
        self.samples += 1

    def close(self):
        self.stream.close()


def validate_registration(registration):
    if (type(registration) is not dict or set(registration) != FIELDS or registration.get("root") != str(TARGET)
            or type(registration.get("owner_uid")) is not int or registration["owner_uid"] != UID
            or not registration.get("review_ref") or registration.get("torch_version") != "2.9.1+cu128"
            or registration.get("torch_cuda_version") != "12.8"
            or type(registration.get("file_count")) is not int or not 0 < registration["file_count"] <= 30000
            or type(registration.get("site_bytes")) is not int or not 0 < registration["site_bytes"] <= 10 * GIB
            or any(not isinstance(registration.get(name), str) or not SHA.fullmatch(registration[name])
                   for name in FIELDS if name.endswith("sha256"))):
        raise FinalizeError("fixed_parent_registration_required")


def check_ancestors():
    for path in (TARGET, *TARGET.parents):
        private = path == BASE or path.is_relative_to(BASE)
        info = checked(path, directory=True, private=private)
        if not private and stat.S_IMODE(info.st_mode) & 0o022 and not (info.st_uid == 0 and info.st_mode & stat.S_ISVTX):
            raise FinalizeError("runtime_ancestor_writable")


@contextmanager
def prepare_lock(owner):
    """Normalize only the original owned empty lock, while holding its flock."""
    check_ancestors()
    expected_keys = {"schema_version", "uid", "target", "lock_sha256", "source_sha256", "python_sha256", "input_sha256"}
    if (type(owner) is not dict or set(owner) != expected_keys or owner.get("schema_version") != 1
            or owner.get("uid") != UID or owner.get("target") != str(TARGET)
            or any(not isinstance(owner.get(name), str) or not SHA.fullmatch(owner[name])
                   for name in expected_keys if name.endswith("sha256"))):
        raise FinalizeError("original_owner_pin_required")
    owner_sha = hashlib.sha256(canonical(owner)).hexdigest()
    if read_json(TARGET / "owner.json", limit=65536, expected=owner_sha) != owner:
        raise FinalizeError("original_owner_pin_changed")
    path = TARGET / ".prepare.lock"
    before = _stat(path)
    if (not stat.S_ISREG(before.st_mode) or getattr(before, "st_file_attributes", 0) & 0x400
            or before.st_uid != UID or before.st_nlink != 1 or before.st_size != 0
            or stat.S_IMODE(before.st_mode) not in (0o600, 0o644, 0o664)):
        raise FinalizeError("original_empty_prepare_lock_invalid")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0))
    record = dict(path=".prepare.lock", before_mode=f"{stat.S_IMODE(before.st_mode):04o}", after_mode=None,
        uid=UID, bytes=0, nlink=1, owner_record_sha256=owner_sha, exclusive_flock_acquired=False,
        payload_files_modified=0)
    try:
        opened = os.fstat(descriptor)
        if key(opened) != key(before):
            raise FinalizeError("original_prepare_lock_changed")
        import fcntl
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        record["exclusive_flock_acquired"] = True
        if key(_stat(path)) != key(before):
            raise FinalizeError("original_prepare_lock_changed")
        if read_json(TARGET / "owner.json", limit=65536, expected=owner_sha) != owner:
            raise FinalizeError("original_owner_pin_changed")
        if stat.S_IMODE(before.st_mode) != 0o600:
            os.fchmod(descriptor, 0o600)
        after = os.fstat(descriptor)
        if ((after.st_dev, after.st_ino, after.st_uid, after.st_nlink, after.st_size, stat.S_IMODE(after.st_mode))
                != (before.st_dev, before.st_ino, UID, 1, 0, 0o600) or key(checked(path)) != key(after)):
            raise FinalizeError("original_prepare_lock_normalization_unverified")
        record.update(after_mode="0600", changed=stat.S_IMODE(before.st_mode) != 0o600)
        yield record
    except BaseException as error:
        error.control_mode_change = record
        raise
    finally:
        os.close(descriptor)


def verify_tree(registration, *, allow_open_directories):
    validate_registration(registration)
    check_ancestors()
    manifest = read_json(TARGET / "tree-manifest.json", limit=16 * 1024 ** 2, expected=registration["manifest_sha256"])
    owner = dict(schema_version=1, uid=UID, target=str(TARGET), lock_sha256=registration["lock_sha256"],
                 source_sha256=registration["installer_source_sha256"], python_sha256=registration["python_sha256"],
                 input_sha256=registration["input_sha256"])
    if (type(manifest.get("schema_version")) is not int or manifest.get("schema_version") != 1
            or manifest.get("kind") != "private_linux_cp310_cuda_wheel_tree_metadata_only"
            or manifest.get("owner") != owner or manifest.get("tree_sha256") != registration["tree_sha256"]
            or manifest.get("requirements_audit_sha256") != registration["requirements_audit_sha256"]
            or manifest.get("pth_processing") != "not_processed; future_entry_must_use_isolated_no_site_and_explicit_sys_path"
            or any(manifest.get(flag) is not False for flag in ("package_code_imported", "model_loaded", "gpu_used", "wheel_entry_scripts_executed"))
            or manifest.get("gpu_ready") is not None):
        raise FinalizeError("runtime_manifest_contract_invalid")
    if read_json(TARGET / "owner.json", limit=65536, expected=hashlib.sha256(canonical(owner)).hexdigest()) != owner:
        raise FinalizeError("runtime_owner_changed")
    read_json(TARGET / "requirements-audit.json", limit=4 * 1024 ** 2, expected=registration["requirements_audit_sha256"])
    files = manifest.get("files")
    if type(files) is not dict or manifest.get("inert_pth_files") != [path for path in files if path.endswith(".pth")]:
        raise FinalizeError("runtime_pth_inventory_changed")
    return verify_expected_site(files, file_count=registration["file_count"], site_bytes=registration["site_bytes"],
        tree_sha256=registration["tree_sha256"], allow_open_directories=allow_open_directories)


def verify_expected_site(files, *, file_count, site_bytes, tree_sha256, allow_open_directories):
    """Exact fixed-site inventory from externally pinned completed wheel plans."""
    if (type(file_count) is not int or not 0 < file_count <= 30000
            or type(site_bytes) is not int or not 0 < site_bytes <= 10 * GIB
            or type(files) is not dict or len(files) != file_count
            or hashlib.sha256(canonical(files)).hexdigest() != tree_sha256):
        raise FinalizeError("runtime_manifest_tree_changed")
    expected_directories, total = {""}, 0
    for relative, entry in files.items():
        path = PurePosixPath(relative)
        if (not relative or "\\" in relative or any(ord(character) < 32 for character in relative)
                or path.is_absolute() or path.as_posix() != relative or any(part in (".", "..") for part in path.parts)
                or type(entry) is not dict or set(entry) != {"bytes", "mode", "sha256"}
                or type(entry["bytes"]) is not int or not 0 <= entry["bytes"] <= 4 * GIB
                or type(entry["mode"]) is not int or entry["mode"] not in (0o600, 0o700)
                or not isinstance(entry["sha256"], str) or not SHA.fullmatch(entry["sha256"])):
            raise FinalizeError("runtime_file_manifest_invalid")
        total += entry["bytes"]
        expected_directories.update(parent.as_posix() if parent.as_posix() != "." else "" for parent in path.parents)
    if total != site_bytes:
        raise FinalizeError("runtime_tree_size_changed")
    site = TARGET / "site"
    directories = {site: checked(site, directory=True, open_directories=allow_open_directories)}
    observed, aliases, pending = set(), set(), [site]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                path = Path(entry.path)
                relative = path.relative_to(site).as_posix()
                is_directory = entry.is_dir(follow_symlinks=False)
                info = checked(path, directory=is_directory, open_directories=allow_open_directories)
                inode = (info.st_dev, info.st_ino)
                if inode in aliases:
                    raise FinalizeError("runtime_inode_alias")
                aliases.add(inode)
                if is_directory:
                    if relative not in expected_directories or len(directories) >= file_count * 20:
                        raise FinalizeError("runtime_extra_directory")
                    directories[path] = info
                    pending.append(path)
                else:
                    row = files.get(relative)
                    if row is None or info.st_size != row["bytes"] or stat.S_IMODE(info.st_mode) != row["mode"] or hash_file(path, info) != row["sha256"]:
                        raise FinalizeError("runtime_file_inventory_or_digest_changed")
                    observed.add(relative)
    if observed != set(files) or {path.relative_to(site).as_posix() if path != site else "" for path in directories} != expected_directories:
        raise FinalizeError("runtime_inventory_changed")
    if any(key(checked(path, directory=True, open_directories=allow_open_directories)) != key(info) for path, info in directories.items()):
        raise FinalizeError("runtime_directory_changed")
    return directories


def tighten_directory(path, before):
    if not path.is_relative_to(TARGET / "site"):
        raise FinalizeError("directory_outside_fixed_site")
    if key(checked(path, directory=True, open_directories=True)) != key(before):
        raise FinalizeError("directory_changed_before_chmod")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        if key(os.fstat(fd)) != key(before):
            raise FinalizeError("directory_changed_before_chmod")
        os.fchmod(fd, 0o700)
        after = os.fstat(fd)
        observed = checked(path, directory=True)
        if (key(after) != key(observed) or (after.st_dev, after.st_ino) != (before.st_dev, before.st_ino)):
            raise FinalizeError("directory_changed_after_chmod")
    finally:
        os.close(fd)


def finalize_permissions(registration):
    """Only chmod verified owned site directories; preserve every payload byte."""
    changed = []
    try:
        before = verify_tree(registration, allow_open_directories=True)
        before_counts = dict(Counter(f"{stat.S_IMODE(info.st_mode):04o}" for info in before.values()))
        for path, info in sorted(before.items(), key=lambda item: len(item[0].parts), reverse=True):
            if stat.S_IMODE(info.st_mode) != 0o700:
                tighten_directory(path, info)
                changed.append(dict(path=path.relative_to(TARGET).as_posix(), before_mode=f"{stat.S_IMODE(info.st_mode):04o}", after_mode="0700"))
        after = verify_tree(registration, allow_open_directories=False)
        return dict(schema_version=1, state="directory_permissions_finalized", registration=registration,
            before_directory_mode_counts=before_counts, after_directory_mode_counts=dict(Counter(f"{stat.S_IMODE(info.st_mode):04o}" for info in after.values())),
            changed_directory_count=len(changed), changed_directories=changed, directory_count=len(after),
            full_tree_verified_before_and_after=True, payload_files_modified=0,
            package_code_imported=False, model_loaded=False, gpu_used=False, gpu_ready=None)
    except BaseException as error:
        error.changed_directories = changed
        raise


def idle_io():
    if os.uname().machine != "x86_64":
        raise FinalizeError("idle_io_unverified")
    libc = ctypes.CDLL(None, use_errno=True)
    desired = 3 << 13
    if libc.syscall(ctypes.c_long(251), ctypes.c_int(1), ctypes.c_int(0), ctypes.c_int(desired)) != 0:
        raise FinalizeError("idle_io_unverified")
    if libc.syscall(ctypes.c_long(252), ctypes.c_int(1), ctypes.c_int(0)) != desired:
        raise FinalizeError("idle_io_unverified")
    return {"state": "idle_verified", "pid": os.getpid(), "changed_other_processes": False}


def publish_result(result):
    """Atomic fixed-root receipt; preserve a prior successful pinned receipt."""
    destination = TARGET / "permissions-finalization-receipt.json"
    if destination.exists() or destination.is_symlink():
        raw = read_bytes(destination, limit=4 * 1024 ** 2)
        previous = json.loads(raw, object_pairs_hook=unique)
        if (previous.get("state") != "directory_permissions_finalized" or previous.get("registration") != result["registration"]
                or previous.get("source_sha256") != result["source_sha256"]
                or previous.get("python_sha256") != result["python_sha256"]
                or previous.get("full_tree_verified_before_and_after") is not True
                or previous.get("after_directory_mode_counts") != result["after_directory_mode_counts"]
                or any(previous.get(flag) is not False for flag in ("package_code_imported", "model_loaded", "gpu_used"))
                or previous.get("payload_files_modified") != 0 or previous.get("gpu_ready") is not None):
            raise FinalizeError("prior_finalization_receipt_changed")
        result["root_receipt_sha256"] = hashlib.sha256(raw).hexdigest()
        result["prior_root_receipt_preserved"] = True
        return
    temporary = TARGET / ("permissions-finalization-receipt." + Path.cwd().name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(canonical(result))
        stream.flush()
        os.fsync(stream.fileno())
    before = checked(temporary)
    os.link(temporary, destination, follow_symlinks=False)
    linked = _stat(destination)
    if (linked.st_dev, linked.st_ino, linked.st_nlink) != (before.st_dev, before.st_ino, 2):
        raise FinalizeError("receipt_publication_identity_changed")
    # Exact file just created in this locked target; never remove unknown files.
    temporary_info = _stat(temporary)
    if (temporary_info.st_dev, temporary_info.st_ino, temporary_info.st_uid, temporary_info.st_nlink) != (before.st_dev, before.st_ino, UID, 2):
        raise FinalizeError("receipt_temporary_identity_changed")
    temporary.unlink()
    raw = read_bytes(destination, limit=4 * 1024 ** 2)
    if raw != canonical(result):
        raise FinalizeError("receipt_publication_changed")
    result["root_receipt_sha256"] = hashlib.sha256(raw).hexdigest()
    result["prior_root_receipt_preserved"] = False


def completed_origin(registration, *, finalizer_source_sha256):
    progress = read_json(TARGET / "progress.json", limit=1024 ** 2)
    if (progress.get("state") in {"site_assembled_metadata_verified", "finished_tree_reverified"}
            and progress.get("source_sha256") == registration["installer_source_sha256"]
            and progress.get("lock_sha256") == registration["lock_sha256"]):
        return {"kind": "original_installer_completed"}
    manifest = read_json(TARGET / "tree-manifest.json", limit=16 * 1024 ** 2, expected=registration["manifest_sha256"])
    completion = read_json(TARGET / "completion-result.json", limit=1024 ** 2)
    provenance = manifest.get("completion_provenance")
    if (type(provenance) is not dict or provenance.get("permission_helper_sha256") != finalizer_source_sha256
            or provenance.get("original_installer_source_sha256") != registration["installer_source_sha256"]
            or not isinstance(provenance.get("completion_source_sha256"), str)
            or not SHA.fullmatch(provenance["completion_source_sha256"])
            or not isinstance(provenance.get("parent_plan_sha256"), str) or not SHA.fullmatch(provenance["parent_plan_sha256"])
            or completion.get("state") != "metadata_tree_recovered_from_completed_receipts"
            or completion.get("completion_provenance") != provenance
            or completion.get("manifest_sha256") != registration["manifest_sha256"]
            or completion.get("requirements_audit_sha256") != registration["requirements_audit_sha256"]
            or completion.get("tree_sha256") != registration["tree_sha256"]
            or completion.get("file_count") != registration["file_count"]
            or completion.get("site_bytes") != registration["site_bytes"]
            or completion.get("target") != registration["root"] or completion.get("owner_uid") != UID
            or any(completion.get(flag) is not False for flag in ("package_code_imported", "model_loaded", "gpu_used"))
            or completion.get("gpu_ready") is not None):
        raise FinalizeError("completed_installer_or_pinned_recovery_required")
    return {"kind": "reviewed_completed56_recovery", "completion_provenance": provenance}


def execute(args):
    global _TRACE
    if (sys.platform != "linux" or sys.version_info[:2] != (3, 10) or os.getuid() != UID
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
        raise FinalizeError("isolated_no_site_linux_cp310_own_uid_required")
    cwd = Path.cwd()
    if cwd.parent != BASE or str(UUID(cwd.name)) != cwd.name or Path(args.registration).parent != cwd:
        raise FinalizeError("independent_owned_job_required")
    checked(cwd, directory=True)
    if (len(os.sched_getaffinity(0)) > 4 or os.getpriority(os.PRIO_PROCESS, 0) != 19
            or Path("/proc/self/oom_score_adj").read_text().strip() != "1000"):
        raise FinalizeError("owned_guard_cpu_controls_required")
    for path in (Path(__file__), Path(args.registration)):
        if path.parent != cwd:
            raise FinalizeError("reviewed_inputs_must_be_in_owned_job")
    if hash_file(Path(__file__)) != args.source_sha256:
        raise FinalizeError("reviewed_finalizer_source_changed")
    interpreter = Path(sys.executable).resolve()
    digest = hashlib.sha256()
    with interpreter.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != args.python_sha256:
        raise FinalizeError("reviewed_interpreter_changed")
    registration = read_json(args.registration, limit=65536, expected=args.registration_sha256)
    validate_registration(registration)
    if registration["python_sha256"] != args.python_sha256:
        raise FinalizeError("registered_interpreter_mismatch")
    priority = idle_io()
    check_ancestors()
    owner = dict(schema_version=1, uid=UID, target=str(TARGET), lock_sha256=registration["lock_sha256"],
        source_sha256=registration["installer_source_sha256"], python_sha256=registration["python_sha256"], input_sha256=registration["input_sha256"])
    trace = MemoryTrace(cwd)
    _TRACE = trace
    try:
        trace.sample(force=True)
        with prepare_lock(owner) as control_mode_change:
            installation_origin = completed_origin(registration, finalizer_source_sha256=args.source_sha256)
            result = finalize_permissions(registration)
            result.update(io_priority=priority, source_sha256=args.source_sha256, python_sha256=args.python_sha256,
                          registration_sha256=args.registration_sha256,
                          installation_completion=installation_origin,
                          control_mode_change=control_mode_change,
                          hash_io_policy=dict(bytes_per_second=READ_BYTES_PER_SECOND, cache_advice="SEQUENTIAL_and_per_chunk_DONTNEED", advisory_only=True),
                          memory_trace=dict(path=str(trace.path), samples_before_publication=trace.samples, own_cgroup=str(trace.root)))
            try:
                publish_result(result)
            except BaseException as error:
                error.changed_directories = result["changed_directories"]
                raise
    finally:
        try:
            trace.sample(force=True)
        finally:
            trace.close()
            _TRACE = None
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    for name in ("registration", "registration-sha256", "source-sha256", "python-sha256"):
        parser.add_argument("--" + name)
    args = parser.parse_args(argv)
    if not args.execute:
        print(json.dumps({"state": "not_executed", "gpu_ready": None}))
        return 0
    if any(not getattr(args, name) for name in ("registration", "registration_sha256", "source_sha256", "python_sha256")):
        parser.error("Explicit parent registration, source and interpreter pins are required")
    def stopped(signum, frame):
        raise FinalizeError("owned_permission_finalization_stopped")
    signal.signal(signal.SIGTERM, stopped)
    try:
        result = execute(args)
        code = 0
    except BaseException as error:
        changed = getattr(error, "changed_directories", [])
        result = dict(schema_version=1, state="permission_finalization_failed", failure_code=str(error) if isinstance(error, FinalizeError) else type(error).__name__,
            changed_directory_count=len(changed), changed_directories=changed, full_tree_verified_before_and_after=False,
            changed_directory_count_is_lower_bound=True,
            package_code_imported=False, model_loaded=False, gpu_used=False, gpu_ready=None,
            source_sha256=args.source_sha256, python_sha256=args.python_sha256, registration_sha256=args.registration_sha256)
        result["control_mode_change"] = getattr(error, "control_mode_change", None)
        code = 1
    # Unique job directory only; never overwrite an earlier attempt's evidence.
    cwd = Path.cwd()
    try:
        valid_cwd = cwd.parent == BASE and str(UUID(cwd.name)) == cwd.name
        if valid_cwd:
            checked(cwd, directory=True)
    except (ValueError, OSError):
        valid_cwd = False
    if valid_cwd:
        descriptor = os.open(cwd / "permissions-result.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(canonical(result))
    print(json.dumps(result))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
