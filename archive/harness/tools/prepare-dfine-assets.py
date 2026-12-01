"""Acquire official D-FINE-X source/COCO weights; never import or load a model."""

import hashlib
import json
from pathlib import Path
import urllib.request
import zipfile


COMMIT = "956d1709314c2c6a4df6f34de232054578a7449f"
SOURCE = "https://codeload.github.com/Peterande/D-FINE/zip/" + COMMIT
WEIGHTS = "https://github.com/Peterande/storage/releases/download/dfinev1.0/dfine_x_coco.pth"
EXPECTED_WEIGHT_BYTES = 252_128_986


def download(url, path, *, expected_size=None):
    partial = path.with_suffix(path.suffix + ".partial")
    if path.exists():
        raise FileExistsError("Preserve an existing unregistered download for audit")
    size = 0
    digest = hashlib.sha256()
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "mnc-harness-asset-preparation/1"})
        with urllib.request.urlopen(request, timeout=60) as response, partial.open("xb") as stream:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > (expected_size if expected_size else 32 * 1024 * 1024):
                    raise ValueError("Asset exceeds its reviewed size")
                digest.update(chunk)
                stream.write(chunk)
        if expected_size is not None and size != expected_size:
            raise ValueError("Official release asset size differs")
        partial.replace(path)
        return {"path": str(path), "url": url, "bytes": size, "sha256": digest.hexdigest()}
    finally:
        if partial.exists():
            partial.unlink()


def main():
    root = Path(__file__).resolve().parent.parent
    folder = root / "runtime/model-assets/dfine-x-coco"
    folder.mkdir(parents=True, exist_ok=True)
    manifest_path = folder / "acquisition.json"
    if manifest_path.exists():
        prior = json.loads(manifest_path.read_bytes())
        if prior.get("state") != "acquired_not_executed" or set(prior.get("assets", {})) != {"source", "weights"}:
            raise ValueError("Prior incomplete acquisition requires evidence-based recovery")
        for item in prior["assets"].values():
            path = Path(item["path"])
            if path.stat().st_size != item["bytes"] or hashlib.file_digest(path.open("rb"), "sha256").hexdigest() != item["sha256"]:
                raise ValueError("Registered asset changed")
        print(json.dumps({"state": "already_acquired_and_verified", "model_loaded": False}))
        return
    report = {"state": "acquiring", "official_repository": "https://github.com/Peterande/D-FINE",
              "source_commit": COMMIT, "model_loaded": False, "gpu_used": False,
              "checkpoint_deserialized": False, "assets": {}}
    try:
        report["assets"]["source"] = download(SOURCE, folder / "source.zip")
        with zipfile.ZipFile(folder / "source.zip") as archive:
            prefix = "D-FINE-" + COMMIT + "/"
            for entry in archive.infolist():
                if not entry.filename.startswith(prefix) or ".." in Path(entry.filename).parts or entry.file_size > 16 * 1024 * 1024:
                    raise ValueError("Unexpected source archive member")
            license_bytes = archive.read(prefix + "LICENSE")
            if b"Apache License" not in license_bytes:
                raise ValueError("Reviewed source license differs")
            report["source_license"] = {"id": "Apache-2.0", "sha256": hashlib.sha256(license_bytes).hexdigest()}
        report["assets"]["weights"] = download(WEIGHTS, folder / "dfine_x_coco.pth", expected_size=EXPECTED_WEIGHT_BYTES)
        with zipfile.ZipFile(folder / "dfine_x_coco.pth") as archive:
            report["checkpoint_zip_members"] = len(archive.infolist())
            report["checkpoint_container_only_checked"] = True
        report["weights_publisher_digest_available"] = False
        report["weights_hash_basis"] = "Locally computed SHA256 of official GitHub release bytes; publisher supplies no digest."
        report["state"] = "acquired_not_executed"
    except Exception as error:
        report["state"] = "failed"
        report["error_type"] = type(error).__name__
        raise
    finally:
        manifest_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"state": report["state"], "model_loaded": False, "gpu_used": False,
                          "acquired_assets": list(report["assets"])}))


if __name__ == "__main__":
    main()
