"""Build a review-only operator directory from a fixed source allowlist.

Stdlib only. Does not install packages, start a listener, or import the API.
The existing whole-project package/build configuration is unchanged.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent.parent
MODULES = ("__init__", "catalog", "contracts", "knowledge", "reports", "storage", "operator_api")
EXTERNAL_IMPORTS = {"fastapi", "pydantic", "PIL", "starlette"}
ASSETS = ("mnc_harness/operator_static/index.html", "mnc_harness/operator_static/app.js",
          "mnc_harness/static/styles.css", "requirements/operator-runtime.txt")
ENTRYPOINT = "mnc_harness.operator_api:create_app"
PROFILE = "manual_operator_review_v1"
RUNTIME_REQUIREMENTS = ("fastapi>=0.115,<1", "pydantic>=2.10,<3", "Pillow>=11,<13",
                        "python-multipart>=0.0.20,<1", "uvicorn>=0.30,<1")


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def local_bytes(root: Path, relative: str) -> bytes:
    candidate = root / relative
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError("operator_bundle_path_invalid")
    if not candidate.resolve().is_relative_to(root.resolve()):
        raise ValueError("operator_bundle_path_outside_source")
    if any(part.is_symlink() for part in [candidate, *candidate.parents] if part != root.parent):
        raise ValueError("operator_bundle_source_symlink")
    return candidate.read_bytes()


def check_import_graph(files: dict[str, bytes]) -> dict[str, list[str]]:
    """Reject a new project dependency instead of silently shipping development."""
    graph = {}
    for module in MODULES:
        path = f"mnc_harness/{module}.py"
        imports = set()
        for node in ast.walk(ast.parse(files[path], filename=path)):
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    if node.level != 1 or node.module not in MODULES:
                        raise ValueError("operator_bundle_development_import")
                    imports.add(f"mnc_harness.{node.module}")
                    continue
                names = [node.module or ""]
            elif isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "__import__":
                raise ValueError("operator_bundle_dynamic_import")
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                if top not in sys.stdlib_module_names | EXTERNAL_IMPORTS:
                    raise ValueError("operator_bundle_unregistered_import")
                imports.add(name)
        graph[path] = sorted(imports)
    return graph


def source_files(root: Path = PROJECT) -> tuple[dict[str, bytes], dict]:
    files = {f"mnc_harness/{module}.py": local_bytes(root, f"mnc_harness/{module}.py") for module in MODULES}
    files.update({name: local_bytes(root, name) for name in ASSETS})
    manifest_path = "configs/knowledge/manifest.json"
    files[manifest_path] = local_bytes(root, manifest_path)
    knowledge = json.loads(files[manifest_path])
    for source in knowledge["sources"]:
        snapshot = source["snapshot"]
        name = "configs/knowledge/" + snapshot["path"]
        content = local_bytes(root, name)
        if sha256(content) != snapshot["sha256"]:
            raise ValueError("operator_bundle_reference_sha256_changed")
        files[name] = content
    graph = check_import_graph(files)
    requirements = [line.strip() for line in files["requirements/operator-runtime.txt"].decode().splitlines()
                    if line.strip() and not line.startswith("#")]
    if tuple(requirements) != RUNTIME_REQUIREMENTS:
        raise ValueError("operator_bundle_dependency_set_changed")
    manifest = {"schema_version": 1, "profile": PROFILE, "entrypoint": ENTRYPOINT,
                "inference_registered": False, "research_registered": False,
                "production_model_qualification_claimed": False,
                "requirements": requirements, "project_import_graph": graph,
                "files": {name: {"bytes": len(raw), "sha256": sha256(raw)} for name, raw in sorted(files.items())}}
    return files, manifest


def build(destination: Path, *, source_root: Path = PROJECT) -> dict:
    files, manifest = source_files(source_root)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    for relative, content in files.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(content)
    with (destination / "BUNDLE.json").open("xb") as stream:
        stream.write((json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode())
    return verify(destination)


def verify(destination: Path) -> dict:
    destination = Path(destination).resolve()
    manifest = json.loads(local_bytes(destination, "BUNDLE.json"))
    if (manifest.get("schema_version") != 1 or manifest.get("profile") != PROFILE
            or manifest.get("entrypoint") != ENTRYPOINT
            or any(manifest.get(key) is not False for key in
                   ("inference_registered", "research_registered", "production_model_qualification_claimed"))):
        raise ValueError("operator_bundle_manifest_invalid")
    expected = set(manifest["files"]) | {"BUNDLE.json"}
    knowledge = json.loads(local_bytes(destination, "configs/knowledge/manifest.json"))
    allowed = {f"mnc_harness/{module}.py" for module in MODULES} | set(ASSETS)
    allowed |= {"configs/knowledge/manifest.json"} | {
        "configs/knowledge/" + source["snapshot"]["path"] for source in knowledge["sources"]}
    if set(manifest["files"]) != allowed or manifest.get("requirements") != list(RUNTIME_REQUIREMENTS):
        raise ValueError("operator_bundle_allowlist_changed")
    actual = {path.relative_to(destination).as_posix() for path in destination.rglob("*") if path.is_file()}
    if actual != expected:
        raise ValueError("operator_bundle_inventory_changed")
    files = {}
    for name, pin in manifest["files"].items():
        raw = local_bytes(destination, name)
        if len(raw) != pin["bytes"] or sha256(raw) != pin["sha256"]:
            raise ValueError("operator_bundle_file_changed")
        files[name] = raw
    if check_import_graph(files) != manifest["project_import_graph"]:
        raise ValueError("operator_bundle_import_graph_changed")
    for source in knowledge["sources"]:
        if sha256(files["configs/knowledge/" + source["snapshot"]["path"]]) != source["snapshot"]["sha256"]:
            raise ValueError("operator_bundle_reference_sha256_changed")
    return {"profile": PROFILE, "file_count": len(files), "entrypoint": ENTRYPOINT,
            "manifest_sha256": sha256((destination / "BUNDLE.json").read_bytes()),
            "source_inventory_verified": True, "model_executed": False, "listener_started": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="New directory only; never overwrites an existing bundle.")
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.output:
        result = build(args.output)
    elif args.verify:
        result = verify(args.verify)
    else:
        _, manifest = source_files()
        result = {"profile": PROFILE, "entrypoint": ENTRYPOINT, "file_count": len(manifest["files"]),
                  "requirements": manifest["requirements"], "build_requested": False}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
