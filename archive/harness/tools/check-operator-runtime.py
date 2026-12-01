"""Exercise the standalone operator bundle through ASGI; never bind a socket.

Uses only runtime requirements, not pytest/httpx/TestClient or development code.
Run with an isolated interpreter: python -I -B tools/check-operator-runtime.py
--bundle <built directory>. All inspection data is temporary manual fixture data.
"""

import argparse
import asyncio
from email.parser import Parser
import hashlib
import importlib.abc
import importlib.metadata
import io
import json
import os
import platform
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

DENIED = ("mnc_harness.api", "mnc_harness.research", "mnc_harness.research_service",
          "mnc_harness.research_runtime", "mnc_harness.operational_release", "mnc_harness.qualification",
          "mnc_harness.adapters", "mnc_harness.planning", "mnc_harness.candidate_runtime",
          "mnc_harness.process_runner", "mnc_harness.evaluation", "mnc_harness.development_data",
          "mnc_harness.dfine_training", "torch", "torchvision", "numpy", "paramiko", "pytest", "httpx", "httpx2")


class DenyDevelopment(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if any(fullname == name or fullname.startswith(name + ".") for name in DENIED):
            raise ImportError("operator_probe_development_import_rejected")


def distribution_receipt():
    """Read installed distribution metadata, not model or package binary files."""
    direct = {"fastapi", "pydantic", "Pillow", "python-multipart", "uvicorn"}
    imported = {name.split(".")[0] for name in sys.modules}
    providers = importlib.metadata.packages_distributions()
    selected = set(direct)
    for top in imported - {"mnc_harness"}:
        selected.update(providers.get(top, []))
    rows = []
    seen = set()
    for name in sorted(selected, key=str.casefold):
        distribution = importlib.metadata.distribution(name)
        identity = distribution.metadata["Name"].casefold().replace("_", "-")
        if identity in seen:
            continue
        seen.add(identity)
        metadata = distribution.read_text("METADATA") or ""
        wheel = distribution.read_text("WHEEL") or ""
        direct_url = distribution.read_text("direct_url.json")
        rows.append({"name": distribution.metadata["Name"], "version": distribution.version,
                     "direct_dependency": identity in {value.casefold() for value in direct},
                     "requires_dist": distribution.requires or [],
                     "hash_basis": "utf8_text_returned_by_importlib_metadata_read_text",
                     "metadata_sha256": hashlib.sha256(metadata.encode()).hexdigest(),
                     "wheel_metadata_sha256": hashlib.sha256(wheel.encode()).hexdigest() if wheel else None,
                     "wheel_tags": Parser().parsestr(wheel).get_all("Tag", []),
                     "installer": (distribution.read_text("INSTALLER") or "").strip(),
                     "direct_url_metadata_sha256": hashlib.sha256(direct_url.encode()).hexdigest() if direct_url else None})
    return rows


async def request(app, method, target, body=b"", content_type=None):
    url = urlsplit(target)
    headers = [(b"host", b"testserver")]
    if body:
        headers.extend([(b"content-type", content_type.encode()), (b"content-length", str(len(body)).encode())])
    scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
             "http_version": "1.1", "method": method, "scheme": "http", "path": url.path,
             "raw_path": url.path.encode(), "query_string": url.query.encode(), "root_path": "",
             "headers": headers, "server": ("testserver", 80), "client": ("127.0.0.1", 12345)}
    delivered = False
    messages = []

    async def receive():
        nonlocal delivered
        if not delivered:
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}
        await asyncio.Event().wait()

    async def send(message):
        messages.append(message)

    await app(scope, receive, send)
    status = next(message["status"] for message in messages if message["type"] == "http.response.start")
    content = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
    return status, content


async def exercise(app, picture):
    async with app.router.lifespan_context(app):
        status, raw = await request(app, "GET", "/api/config")
        config = json.loads(raw)
        if status != 200 or config["execution"] != {"inference": False, "research": False, "lab": False}:
            raise ValueError("operator_probe_execution_changed")
        boundary = "MNC-OPERATOR-MANUAL-FIXTURE"
        upload = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="fixture.png"\r\n'
                  'Content-Type: image/png\r\n\r\n').encode() + picture + f"\r\n--{boundary}--\r\n".encode()
        status, raw = await request(app, "POST", "/api/inspections", upload, f"multipart/form-data; boundary={boundary}")
        if status != 201:
            raise ValueError("operator_probe_upload_failed")
        item = json.loads(raw)
        base = "/api/inspections/" + item["id"]
        payload = json.dumps({"expected_revision": 1, "decision": "hold", "reviewer": "Manual fixture", "findings": []}).encode()
        if (await request(app, "PATCH", base + "/review", payload, "application/json"))[0] != 200:
            raise ValueError("operator_probe_review_failed")
        for target in ("/", "/static/app.js", "/static/styles.css", base + "/image", base + "/history",
                       base + "/report?lang=ko&revision=2", base + "/report?lang=vi&revision=2"):
            if (await request(app, "GET", target))[0] != 200:
                raise ValueError("operator_probe_readback_failed")
        if (await request(app, "POST", base + "/analyze"))[0] != 423:
            raise ValueError("operator_probe_inference_not_closed")
        if (await request(app, "GET", "/api/research/status"))[0] != 404:
            raise ValueError("operator_probe_development_route_present")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    root = args.bundle.resolve(strict=True)
    sys.dont_write_bytecode = True
    sys.meta_path.insert(0, DenyDevelopment())
    if any(name in sys.modules for name in DENIED):
        raise ValueError("operator_probe_requires_fresh_process")
    sys.path.insert(0, str(root))
    import mnc_harness.operator_api as api
    from PIL import Image
    import uvicorn
    if not Path(api.__file__).resolve().is_relative_to(root):
        raise ValueError("operator_probe_import_origin_changed")
    image = io.BytesIO()
    Image.new("RGB", (8, 8), (162, 174, 179)).save(image, "PNG")
    previous = Path.cwd()
    with TemporaryDirectory(prefix="mnc-operator-probe-") as directory:
        try:
            os.chdir(directory)
            configuration = uvicorn.Config("mnc_harness.operator_api:create_app", factory=True, log_config=None)
            configuration.load()
            asyncio.run(exercise(api.create_app(Path(directory) / "records"), image.getvalue()))
            if (Path(directory) / "records/research").exists():
                raise ValueError("operator_probe_research_state_created")
        finally:
            os.chdir(previous)
    proof = {"schema_version": 1, "scope": "standalone_manual_operator_bundle",
             "uvicorn_factory_resolved": configuration.loaded, "asgi_lifecycle_verified": True,
             "development_and_test_imports_denied": True, "temporary_data_removed": not Path(directory).exists(),
             "listener_started": False, "model_executed": False,
             "python": {"version": platform.python_version(), "implementation": sys.implementation.name,
                        "executable": sys.executable, "prefix": sys.prefix},
             "dependencies": {name: importlib.metadata.version(name) for name in
                              ("fastapi", "pydantic", "Pillow", "python-multipart", "uvicorn")}}
    proof["distribution_metadata"] = distribution_receipt()
    proof["metadata_scope"] = "direct_requirements_and_distribution_providers_of_imported_runtime_modules"
    proof["wheel_archives_or_package_binary_trees_reverified"] = False
    raw = json.dumps(proof, ensure_ascii=False, sort_keys=True)
    if args.report:
        args.report.write_bytes((raw + "\n").encode("utf-8"))
    summary = {key: value for key, value in proof.items() if key != "distribution_metadata"}
    summary["distribution_count"] = len(proof["distribution_metadata"])
    summary["receipt_sha256"] = hashlib.sha256((raw + "\n").encode()).hexdigest()
    print(json.dumps(summary, ensure_ascii=True, sort_keys=True))


if __name__ == "__main__":
    main()
