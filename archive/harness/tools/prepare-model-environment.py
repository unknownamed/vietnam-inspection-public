"""Prepare the pinned CPU environment; never import or execute an inspection model.

The default is a read-only plan. ``--install`` creates/modifies only this
repository's fixed, separately owned runtime/environments/rtdetr-cpu venv.
Third-party dependencies must be prebuilt wheels with a locked SHA-256.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys
import time
from urllib.parse import unquote, urlsplit
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
ENV_RELATIVE = Path("runtime/environments/rtdetr-cpu")
MARKER = ".mnc-environment-owner.json"
LOCK_RELATIVE = Path("requirements/model-runtime-cpu.lock.txt")
MANIFEST_RELATIVE = Path("configs/models/rtdetr_r18_baseline.json")
ALLOWED_HOSTS = {"files.pythonhosted.org", "download.pytorch.org", "download-r2.pytorch.org"}


class EnvironmentPreparationError(RuntimeError):
    pass


def canonical_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_lock(path: Path) -> dict[str, dict]:
    """Only direct official wheel URLs with one exact version and hash are accepted."""
    result = {}
    pattern = re.compile(
        r"([A-Za-z0-9][A-Za-z0-9_.-]*) @ (https://\S+) "
        r"--hash=sha256:([0-9a-f]{64}) # version=([A-Za-z0-9.+!-]+)"
    )
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.startswith("#"):
            continue
        match = pattern.fullmatch(raw)
        if match is None:
            raise EnvironmentPreparationError("invalid_lock_requirement")
        name, url, digest, version = match.groups()
        parsed = urlsplit(url)
        if parsed.hostname not in ALLOWED_HOSTS or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.port:
            raise EnvironmentPreparationError("unapproved_wheel_source")
        filename = unquote(parsed.path.rsplit("/", 1)[-1])
        if not filename.endswith(".whl"):
            raise EnvironmentPreparationError("source_build_forbidden")
        key = canonical_name(name)
        if key in result:
            raise EnvironmentPreparationError("duplicate_lock_requirement")
        if key in {"torch", "torchvision"}:
            if not version.endswith("+cpu") or parsed.hostname not in {"download.pytorch.org", "download-r2.pytorch.org"} or "/whl/cpu/" not in parsed.path:
                raise EnvironmentPreparationError("cpu_wheel_required")
        elif parsed.hostname != "files.pythonhosted.org":
            raise EnvironmentPreparationError("pypi_wheel_required")
        # Link filename and annotated version, so annotations cannot hide drift.
        wheel_name, wheel_version, *_ = filename.split("-")
        if canonical_name(wheel_name) != key or wheel_version != version:
            raise EnvironmentPreparationError("wheel_identity_mismatch")
        result[key] = {"name": name, "version": version, "url": url, "sha256": digest, "filename": filename}
    if not result:
        raise EnvironmentPreparationError("empty_lock")
    return result


def checked_environment_path(root: Path) -> Path:
    root = root.resolve()
    target = root / ENV_RELATIVE
    current = root
    for part in ENV_RELATIVE.parts:
        current = current / part
        if current.exists():
            info = current.lstat()
            if current.is_symlink() or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
                raise EnvironmentPreparationError("environment_path_reparse_point")
    if target.resolve().parent != (root / "runtime/environments").resolve() or not target.resolve().is_relative_to(root):
        raise EnvironmentPreparationError("environment_path_outside_repository")
    return target


def build_plan(root: Path = ROOT) -> dict:
    root = root.resolve()
    env_path = checked_environment_path(root)
    lock = read_lock(root / LOCK_RELATIVE)
    manifest = json.loads((root / MANIFEST_RELATIVE).read_text(encoding="utf-8"))
    expected = manifest["runtime"]["package_versions"]
    for name, version in expected.items():
        key = canonical_name(name)
        installed_version = lock.get(key, {}).get("version", "")
        base = installed_version.removesuffix("+cpu") if key in {"torch", "torchvision"} else installed_version
        if base != version:
            raise EnvironmentPreparationError("manifest_pin_mismatch")
    return {
        "schema_version": 1,
        "state": "planned",
        "environment_path": str(env_path),
        "python_executable": str(env_path / "Scripts/python.exe"),
        "base_python_executable": sys.executable,
        "supported_platform": "CPython 3.12 / Windows x86-64",
        "platform_matches": sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 12) and os.name == "nt" and platform.machine().lower() in {"amd64", "x86_64"},
        "model_id": manifest["model_id"],
        "model_version": manifest["model_version"],
        "model_manifest_sha256": sha256_file(root / MANIFEST_RELATIVE),
        "lock_sha256": sha256_file(root / LOCK_RELATIVE),
        "model_pin_count": len(expected),
        "locked_package_count": len(lock),
        "expected_packages": {name: entry["version"] for name, entry in lock.items()},
        "model_imported": False,
        "inference_executed": False,
        "performance_evaluation_executed": False,
        "runtime_compatibility_verified": False,
        "execution_authorization": "held",
    }


def _write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _append_event(path: Path, event: dict):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), **event}, ensure_ascii=False) + "\n")


@contextmanager
def _preparation_lease(preparation: Path):
    """Never run overlapping installers or automatically steal a stale lease."""
    path = preparation / "preparation.lock"
    identity = json.dumps({"pid": os.getpid(), "lease_id": uuid4().hex}, sort_keys=True).encode("utf-8")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise EnvironmentPreparationError("environment_preparation_in_progress_or_interrupted") from None
    try:
        os.write(fd, identity)
        os.fsync(fd)
        yield
    finally:
        os.close(fd)
        if path.is_symlink() or not path.is_file() or path.read_bytes() != identity:
            raise EnvironmentPreparationError("environment_lease_ownership_changed")
        path.unlink()


def _owned_environment(root: Path, env_path: Path, *, create: bool):
    marker_path = env_path / MARKER
    identity = {"schema_version": 1, "repository_root": str(root.resolve()), "relative_path": ENV_RELATIVE.as_posix(), "purpose": "pinned_cpu_model_environment"}
    if env_path.exists():
        if not marker_path.is_file() or marker_path.is_symlink():
            raise EnvironmentPreparationError("existing_environment_not_owned")
        if json.loads(marker_path.read_text(encoding="utf-8")) != identity:
            raise EnvironmentPreparationError("environment_owner_mismatch")
    elif create:
        env_path.mkdir(parents=True, exist_ok=False)
        _write_json(marker_path, identity)
    else:
        raise EnvironmentPreparationError("environment_missing")


def _safe_environment(env_path: Path) -> dict[str, str]:
    keep = {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "COMSPEC"}
    env = {key: value for key, value in os.environ.items() if key.upper() in keep}
    temp = env_path / ".preparation/temp"
    cache = env_path / ".preparation/pip-cache"
    temp.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    env.update({"TEMP": str(temp), "TMP": str(temp), "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PIP_CONFIG_FILE": os.devnull, "PIP_CACHE_DIR": str(cache), "CUDA_VISIBLE_DEVICES": "-1", "HIP_VISIBLE_DEVICES": "", "ROCR_VISIBLE_DEVICES": ""})
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[key] = "2"
    return env


def _run_contained(args: list[str], root: Path, env_path: Path, operation: str, ledger: Path, *, timeout: int = 600) -> dict:
    """Put this installer and all descendants in a private Windows Job before resume."""
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from mnc_harness.process_runner import _WindowsJob

    child = _WindowsJob()
    record = {"operation": operation, "state": "starting", "cwd": str(root), "python_executable": args[0], "cleanup_verified": False}
    _append_event(ledger, record)
    failure = None
    try:
        child.start(args, _safe_environment(env_path), root, memory_limit_mb=4096)
        record.update(child.evidence)
        child.resume()
        deadline = time.monotonic() + timeout
        while (exit_code := child.poll()) is None:
            if time.monotonic() >= deadline:
                raise EnvironmentPreparationError("preparation_operation_timeout")
            time.sleep(0.05)
        record.update({"exit_code": exit_code, "state": "succeeded" if exit_code == 0 else "failed"})
        if exit_code:
            failure = EnvironmentPreparationError("preparation_" + operation + "_failed")
    except BaseException as error:
        record["state"] = "interrupted" if not isinstance(error, Exception) else "failed"
        record["error_code"] = str(error) if isinstance(error, EnvironmentPreparationError) else "preparation_operation_interrupted_or_failed"
        failure = error
    finally:
        try:
            record.update(child.cleanup())
        except Exception:
            record["cleanup_verified"] = False
            failure = EnvironmentPreparationError("preparation_cleanup_unverified")
        _append_event(ledger, record)
    if failure is not None:
        failure._environment_operation_record = record
        raise failure
    return record


METADATA_CODE = r'''
import hashlib, importlib.metadata as md, json, pathlib, sys
lock=json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
rows={}
for name in lock:
    try:
        dist=md.distribution(name)
        direct=json.loads(dist.read_text("direct_url.json") or "null")
        rows[name]={"version":dist.version,"direct_url":direct,"wheel_metadata":dist.read_text("WHEEL")}
    except md.PackageNotFoundError:
        rows[name]={"version":None}
project=md.distribution("mnc-inspection-harness")
payload={"python_executable":sys.executable,"python_version":sys.version,"packages":rows,"project_version":project.version,"project_direct_url":json.loads(project.read_text("direct_url.json") or "null"),"model_modules_loaded":sorted(name for name in sys.modules if name.split(".")[0] in {"torch","torchvision","mnc_harness"})}
pathlib.Path(sys.argv[2]).write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
'''


def validate_metadata(metadata: dict, lock: dict[str, dict], root: Path, env_path: Path) -> dict:
    if Path(metadata["python_executable"]).resolve() != (env_path / "Scripts/python.exe").resolve():
        raise EnvironmentPreparationError("metadata_python_mismatch")
    if metadata.get("model_modules_loaded"):
        raise EnvironmentPreparationError("unexpected_model_import")
    for name, entry in lock.items():
        actual = metadata.get("packages", {}).get(name, {})
        direct = actual.get("direct_url") or {}
        digest = direct.get("archive_info", {}).get("hashes", {}).get("sha256")
        if actual.get("version") != entry["version"]:
            raise EnvironmentPreparationError("installed_pin_mismatch")
        if direct.get("url") != entry["url"] or digest != entry["sha256"]:
            raise EnvironmentPreparationError("installed_wheel_provenance_mismatch")
    project_direct = metadata.get("project_direct_url") or {}
    if project_direct.get("url") != root.resolve().as_uri() or project_direct.get("dir_info", {}).get("editable") is not True:
        raise EnvironmentPreparationError("editable_project_mismatch")
    return {"all_locked_versions_match": True, "all_wheel_hashes_match": True, "cpu_wheels_verified_from_metadata": True, "editable_project_verified": True, "project_version": metadata["project_version"]}


def prepare(*, install: bool = False, check: bool = False, root: Path = ROOT) -> dict:
    if install and check:
        raise EnvironmentPreparationError("install_and_check_are_exclusive")
    root = root.resolve()
    plan = build_plan(root)
    if not install and not check:
        return plan
    if not plan["platform_matches"]:
        raise EnvironmentPreparationError("unsupported_environment_platform")
    env_path = checked_environment_path(root)
    _owned_environment(root, env_path, create=install)
    preparation = env_path / ".preparation"
    preparation.mkdir(exist_ok=True)
    if preparation.is_symlink() or getattr(preparation.lstat(), "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
        raise EnvironmentPreparationError("environment_path_reparse_point")
    with _preparation_lease(preparation):
        return _prepare_attempt(plan, root, env_path, install=install)


def _prepare_attempt(plan: dict, root: Path, env_path: Path, *, install: bool) -> dict:
    preparation = env_path / ".preparation"
    ledger = preparation / "events.jsonl"
    attempt_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    attempt_dir = preparation / attempt_id
    attempt_dir.mkdir()
    report_path = root / "qa-output/model-environment.json"
    report = {**plan, "state": "preparing", "attempt_id": attempt_id, "pip_check_passed": False, "cleanup_verified": False}
    lock = read_lock(root / LOCK_RELATIVE)
    _write_json(attempt_dir / "expected-lock.json", lock)
    _write_json(report_path, report)
    _append_event(ledger, {"attempt_id": attempt_id, "state": "started", "install_requested": install, "lock_sha256": plan["lock_sha256"]})
    records = []
    try:
        python = env_path / "Scripts/python.exe"
        if install:
            if not python.is_file():
                records.append(_run_contained([sys.executable, "-m", "venv", str(env_path)], root, env_path, "create_venv", ledger))
            pip = [str(python), "-m", "pip", "--isolated", "--disable-pip-version-check", "--no-input"]
            base = ["install", "--only-binary=:all:", "--no-deps", "--require-hashes", "--requirement", str(root / LOCK_RELATIVE), "--index-url", "https://pypi.org/simple"]
            records.append(_run_contained(pip + ["--log", str(attempt_dir / "dry-run.log")] + base + ["--dry-run", "--ignore-installed", "--report", str(attempt_dir / "dry-run.json")], root, env_path, "dry_run", ledger))
            records.append(_run_contained(pip + ["--log", str(attempt_dir / "install.log")] + base + ["--report", str(attempt_dir / "install.json")], root, env_path, "install_wheels", ledger))
            # The sole editable build is this trusted local project. No third-party
            # build backend or dependency is downloaded during this step.
            records.append(_run_contained(pip + ["--log", str(attempt_dir / "editable.log"), "install", "--no-deps", "--no-build-isolation", "--editable", str(root)], root, env_path, "install_editable_project", ledger))
        pip = [str(python), "-m", "pip", "--isolated", "--disable-pip-version-check"]
        records.append(_run_contained(pip + ["--log", str(attempt_dir / "pip-check.log"), "check"], root, env_path, "pip_check", ledger))
        report["pip_check_passed"] = True
        # -I removes cwd from sys.path: the repository's build-time .egg-info
        # must not shadow the venv's editable .dist-info provenance.
        records.append(_run_contained([str(python), "-I", "-B", "-c", METADATA_CODE, str(attempt_dir / "expected-lock.json"), str(attempt_dir / "metadata.json")], root, env_path, "metadata", ledger))
        metadata = json.loads((attempt_dir / "metadata.json").read_text(encoding="utf-8"))
        report.update(validate_metadata(metadata, lock, root, env_path))
        report["installed_packages"] = {name: row["version"] for name, row in metadata["packages"].items()}
        report["state"] = "prepared_metadata_verified"
    except BaseException as error:
        failed_record = getattr(error, "_environment_operation_record", None)
        if failed_record is not None:
            records.append(failed_record)
        report["state"] = "blocked" if isinstance(error, Exception) else "interrupted"
        report["error_code"] = str(error) if isinstance(error, EnvironmentPreparationError) else "preparation_interrupted_or_failed"
        raise
    finally:
        report["cleanup_verified"] = all(record.get("cleanup_verified") for record in records)
        # Failed operations have their own cleanup receipt in the append-only ledger.
        report["operation_count"] = len(records)
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        _write_json(attempt_dir / "report.json", report)
        _write_json(report_path, report)
        _append_event(ledger, {"attempt_id": attempt_id, "state": report["state"], "error_code": report.get("error_code"), "cleanup_verified": report["cleanup_verified"]})
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--install", action="store_true", help="Prepare the fixed, independent CPU venv. Does not run a model.")
    modes.add_argument("--check", action="store_true", help="Check existing pinned package metadata and pip dependencies only.")
    args = parser.parse_args()
    try:
        report = prepare(install=args.install, check=args.check)
    except EnvironmentPreparationError as error:
        print(json.dumps({"state": "blocked", "error_code": str(error), "execution_authorization": "held"}))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
