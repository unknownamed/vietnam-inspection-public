"""Read-only CPU candidate checks. No model imports, subprocesses or scoring."""

from __future__ import annotations

import argparse
from collections import Counter
from importlib import metadata
import json
from pathlib import Path
import sys

from .adapters.rtdetr import fixed_tiles, validate_manifest, verify_assets
from .evaluation import load_dataset


def package_inventory(expected: dict[str, str]) -> list[dict]:
    checks = []
    for name, required in expected.items():
        try:
            installed = metadata.version(name)
        except metadata.PackageNotFoundError:
            installed = None
        # CPU/CUDA wheel build suffixes do not make the interpreter use a GPU.
        # The worker independently enforces CPU execution and exact base versions.
        compatible = installed is not None and installed.split("+", 1)[0] == required
        checks.append({"package": name, "required": required, "installed": installed,
                       "status": "ready" if compatible else "missing" if installed is None else "version_mismatch"})
    return checks


def check_baseline(model_manifest: Path, dataset_manifest: Path) -> dict:
    """Verify pinned bytes and geometry; never calculate performance metrics."""
    manifest = validate_manifest(json.loads(Path(model_manifest).read_text(encoding="utf-8")))
    checks = package_inventory(manifest["runtime"]["package_versions"])
    model_assets = {"status": "unchecked"}
    try:
        verified = verify_assets(manifest)
        model_assets = {"status": "verified", "pinned_files": len(verified["tracked"])}
    except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        model_assets = {"status": "blocked", "error_type": type(error).__name__}
    bundle = load_dataset(dataset_manifest, verify_images=True)
    incompatible = []
    geometry = Counter()
    for sample in bundle.samples:
        try:
            tiles = fixed_tiles(sample.image_width, sample.image_height)
        except ValueError:
            incompatible.append(sample.id)
        else:
            geometry[len(tiles)] += 1
    blockers = []
    if model_assets["status"] != "verified":
        blockers.append("model_assets_unverified")
    if any(check["status"] != "ready" for check in checks):
        blockers.append("inference_dependencies_unready")
    if incompatible:
        blockers.append("native_input_geometry_unsupported")
    return {
        "schema_version": 1, "check": "read_only_baseline_preflight",
        "execution": {"inference": False, "training": False, "gpu": False, "lab": False},
        "model": {"id": manifest["model_id"], "version": manifest["model_version"],
                  "role": "candidate", "production_selected": False, "assets": model_assets},
        "interpreter": {"path": sys.executable, "version": sys.version.split()[0]},
        "packages": checks,
        "dataset": {"id": bundle.manifest.dataset_id, "role": bundle.manifest.role,
                    "exposure": bundle.manifest.exposure, "manifest_sha256": bundle.manifest_sha256,
                    "counts": bundle.manifest.expected_counts.model_dump(),
                    "images_verified": bundle.images_verified,
                    "native_tile_counts": {str(count): total for count, total in sorted(geometry.items())},
                    "unsupported_sample_ids": incompatible},
        "compatibility": "blocked" if blockers else "ready_for_authorized_execution",
        "blockers": blockers, "performance_evaluated": False,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only model/data preflight; no execution option.")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        report = check_baseline(args.model, args.dataset)
    except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        report = {"check": "read_only_baseline_preflight", "compatibility": "blocked",
                  "error_type": type(error).__name__, "performance_evaluated": False}
    serialized = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)
    return 0 if report["compatibility"] == "ready_for_authorized_execution" else 2


if __name__ == "__main__":
    raise SystemExit(main())
