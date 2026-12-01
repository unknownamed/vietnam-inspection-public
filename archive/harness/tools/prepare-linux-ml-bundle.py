"""Extract pinned Linux CPU wheels into one private library tree; never import them."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import urllib.parse
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "requirements/linux-ml-cpu.lock.json"
BUNDLE = ROOT / "runtime/os-isolation/linux-ml-cpu-v1"
WHEELS = ROOT / "runtime/os-isolation/linux-ml-wheelhouse-v1"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def owned(path):
    resolved = path.resolve()
    if not resolved.is_relative_to((ROOT / "runtime/os-isolation").resolve()):
        raise ValueError("linux_ml_destination_invalid")
    for current in (path, *path.parents):
        if current.is_symlink() or (current.exists() and getattr(current.lstat(), "st_file_attributes", 0) & 0x400):
            raise ValueError("linux_ml_destination_link")
    return path


def main():
    lock = json.loads(LOCK.read_bytes())
    if lock["platform"] != "linux_x86_64" or lock["python"] != "3.12" or lock["cpu_only"] is not True:
        raise ValueError("linux_ml_lock_invalid")
    owned(BUNDLE)
    owned(WHEELS).mkdir(parents=True, exist_ok=True)
    if BUNDLE.exists():
        raise FileExistsError("Existing bundle/partial failure is preserved; inspect it before preparing a new version")

    def download(package):
        parsed = urllib.parse.urlsplit(package["url"])
        if parsed.scheme != "https" or parsed.hostname not in {"download.pytorch.org", "download-r2.pytorch.org", "files.pythonhosted.org"}:
            raise ValueError("linux_ml_source_invalid")
        destination = WHEELS / urllib.parse.unquote(PurePosixPath(parsed.path).name)
        if destination.suffix != ".whl":
            raise ValueError("linux_ml_wheel_required")
        owned(destination)
        if not destination.exists():
            with urllib.request.urlopen(package["url"], timeout=60) as source, destination.open("xb") as output:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    output.write(block)
        if digest(destination) != package["sha256"]:
            raise ValueError("linux_ml_wheel_hash_mismatch")
        return destination

    with ThreadPoolExecutor(max_workers=3) as pool:
        wheels = list(pool.map(download, lock["packages"]))
    libraries = BUNDLE / "site-packages"
    libraries.mkdir(parents=True)
    ignored = []
    for wheel in wheels:
        with zipfile.ZipFile(wheel) as archive:
            for member in archive.infolist():
                path = PurePosixPath(member.filename)
                if path.is_absolute() or ".." in path.parts or "\\" in member.filename or stat.S_ISLNK(member.external_attr >> 16):
                    raise ValueError("linux_ml_wheel_path_invalid")
                if member.is_dir():
                    continue
                parts = path.parts
                if parts[0].endswith(".data"):
                    if len(parts) < 3 or parts[1] not in {"purelib", "platlib"}:
                        ignored.append({"wheel": wheel.name, "member": member.filename})
                        continue
                    parts = parts[2:]
                destination = libraries.joinpath(*parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as output:
                    output.write(archive.read(member))
    files = {path.relative_to(libraries).as_posix(): {"sha256": digest(path), "bytes": path.stat().st_size}
             for path in sorted(libraries.rglob("*")) if path.is_file()}
    manifest = {"schema_version": 1, "kind": "pinned_linux_cpu_ml_wheel_tree",
                "python": "3.12", "platform": "linux_x86_64", "cpu_only": True,
                "requirements_lock_sha256": digest(LOCK), "packages": lock["packages"],
                "files": files, "tree_sha256": hashlib.sha256(canonical(files)).hexdigest(),
                "pth_processing": "disabled_by_isolated_no_site_python_explicit_sys_path_only",
                "inert_pth_files": [name for name in files if name.endswith(".pth")],
                "ignored_wheel_data": ignored, "package_code_imported_by_preparation": False}
    (BUNDLE / "bundle.json").write_bytes(json.dumps(manifest, indent=2).encode() + b"\n")
    print(json.dumps({"bundle": str(BUNDLE), "manifest_sha256": digest(BUNDLE / "bundle.json"),
                      "tree_sha256": manifest["tree_sha256"], "packages": len(wheels), "files": len(files),
                      "total_bytes": sum(value["bytes"] for value in files.values())}))


if __name__ == "__main__":
    main()
