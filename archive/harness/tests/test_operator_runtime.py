"""Manual fixture data only: no listener, network client, model or development job."""

from html.parser import HTMLParser
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sqlite3
import sys

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from mnc_harness.operator_api import create_app

ROOT = Path(__file__).resolve().parents[1]


def builder():
    spec = importlib.util.spec_from_file_location("operator_bundle", ROOT / "tools/build-operator-bundle.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def photo():
    target = io.BytesIO()
    Image.new("RGB", (80, 60), (162, 174, 179)).save(target, format="PNG")
    return target.getvalue()


def register(client, **metadata):
    response = client.post("/api/inspections", data=metadata,
                           files={"file": ("fixture.png", photo(), "image/png")})
    assert response.status_code == 201, response.text
    return response.json()


def finding():
    return {"id": "fixture-region", "origin": "operator", "defect_type": "scratch",
            "box": {"x": .1, "y": .2, "width": .3, "height": .2},
            "observation": "시험용 표면 관찰", "confidence": None}


def test_manual_workflow_references_revision_history_and_bilingual_report(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        config = client.get("/api/config").json()
        assert config["execution"] == {"inference": False, "research": False, "lab": False}
        assert config["knowledge"] == {"available": True}
        assert config["model"] == {"id": None, "name": None}
        record = register(client, part_number="FIXTURE-01", product_family="bracket",
                          material="ahss_sheet", process="cold_stamping")
        assert client.get(record["image_url"]).content == photo()
        payload = {"expected_revision": 1, "decision": "ng", "reviewer": "Fixture reviewer",
                   "findings": [finding()], "note": "시험용 검토"}
        response = client.patch(f'/api/inspections/{record["id"]}/review', json=payload)
        assert response.status_code == 200, response.text
        current = response.json()
        result = current["findings"][0]
        assert result["origin"] == "operator" and result["confidence"] is None
        assert result["evidence"] and result["cause_candidates"] and result["recommended_actions"]
        assert all(item["evidence_ids"] for item in result["cause_candidates"])
        assert client.get(f'/api/inspections/{record["id"]}/history').json()["items"][-1]["revision"] == 2
        for language, title in [("ko", "부품 불량 분석 보고서"), ("vi", "Báo cáo phân tích lỗi chi tiết")]:
            report = client.get(f'/api/inspections/{record["id"]}/report?lang={language}&revision=2')
            assert report.status_code == 200 and title in report.text and "FIXTURE-01" in report.text
            assert "https://" in report.text and "data:image/png;base64," in report.text
            assert "검증 신뢰도" not in report.text and ">0%<" not in report.text
        assert client.get(f'/api/inspections/{record["id"]}/report?revision=1').status_code == 409
        assert client.patch(f'/api/inspections/{record["id"]}/review', json=payload).status_code == 409
        assert client.get(f'/api/inspections/{record["id"]}/report?lang=en').status_code == 422
        assert client.post(f'/api/inspections/{record["id"]}/analyze').status_code == 423
        assert client.get(f'/api/inspections/{record["id"]}').json() == current
    assert not (tmp_path / "research").exists()


def test_no_execution_injection_development_routes_or_static_directory_exposure(tmp_path):
    with pytest.raises(TypeError):
        create_app(tmp_path, adapter=object())
    with TestClient(create_app(tmp_path)) as client:
        schema = client.get("/api/openapi.json").json()
        assert not any("research" in path or "lab" in path for path in schema["paths"])
        for route in ["/api/research/status", "/api/research/control", "/static/index.html", "/static/research.js"]:
            assert client.get(route).status_code == 404
        for route in ["/", "/static/app.js", "/static/styles.css"]:
            response = client.get(route)
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
            assert response.headers["x-content-type-options"] == "nosniff"
        assert client.get("/api/health", headers={"host": "attacker.invalid"}).status_code == 400
        assert client.post("/api/inspections", headers={"origin": "https://attacker.invalid"}).status_code == 403
        invalid = client.post("/api/inspections", files={"file": ("x.png", b"not an image", "image/png")})
        assert invalid.status_code == 415
        assert client.get("/api/inspections/not-found").status_code == 404


def test_missing_or_tampered_offline_reference_fails_startup(tmp_path):
    with pytest.raises(FileNotFoundError):
        create_app(tmp_path / "data", knowledge_manifest=tmp_path / "missing.json")
    module = builder()
    module.build(tmp_path / "bundle")
    source = tmp_path / "bundle/configs/knowledge/sources/worldautosteel-tooling.json"
    source.write_bytes(source.read_bytes() + b" ")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        create_app(tmp_path / "data", knowledge_manifest=tmp_path / "bundle/configs/knowledge/manifest.json")
    assert not (tmp_path / "data").exists()


def test_release_owned_store_is_rejected_before_storage_changes(tmp_path):
    database = tmp_path / "inspections.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE operational_analysis_receipts (receipt TEXT)")
    before = hashlib.sha256(database.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="operator_review_requires_manual_store"):
        create_app(tmp_path)
    assert hashlib.sha256(database.read_bytes()).hexdigest() == before
    assert not (tmp_path / "images").exists()


def test_bundle_fixed_inventory_and_rejects_new_development_import(tmp_path):
    module = builder()
    result = module.build(tmp_path / "bundle")
    assert result["file_count"] == 15 and result["source_inventory_verified"] is True
    files, manifest = module.source_files()
    assert set(path.split("/")[1] for path in files if path.endswith(".py")) == {f"{name}.py" for name in module.MODULES}
    assert len(manifest["requirements"]) == 5
    for denied in [b"from .research import ResearchController\n", b"import torch\n", b"from .operational_release import OperationalRelease\n"]:
        changed = dict(files)
        changed["mnc_harness/operator_api.py"] += denied
        with pytest.raises(ValueError):
            module.check_import_graph(changed)
    with pytest.raises(FileExistsError):
        module.build(tmp_path / "bundle")
    extra = tmp_path / "bundle/mnc_harness/research.py"
    extra.write_text("# do not ship development", encoding="utf-8")
    with pytest.raises(ValueError, match="inventory_changed"):
        module.verify(tmp_path / "bundle")


def test_isolated_bundle_import_and_request_lifecycle_with_development_imports_forbidden(tmp_path):
    bundle = tmp_path / "bundle"
    builder().build(bundle)
    # Fresh -I interpreter, real standalone bundle, direct ASGI lifecycle.
    # The probe actively denies development AND testing dependencies.
    done = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools/check-operator-runtime.py"),
                           "--bundle", str(bundle), "--report", str(tmp_path / "dependency-proof.json")],
                          cwd=tmp_path, capture_output=True, timeout=30)
    assert done.returncode == 0, done.stderr.decode("utf-8", errors="replace")
    proof = json.loads(done.stdout)
    assert proof["development_and_test_imports_denied"] is True
    assert proof["uvicorn_factory_resolved"] is True and proof["asgi_lifecycle_verified"] is True
    assert proof["temporary_data_removed"] is True and len(proof["dependencies"]) == 5
    assert proof["listener_started"] is False and proof["model_executed"] is False
    receipt = json.loads((tmp_path / "dependency-proof.json").read_bytes())
    assert receipt["python"]["executable"] == sys.executable
    assert {row["name"].casefold() for row in receipt["distribution_metadata"] if row["direct_dependency"]} == {
        "fastapi", "pydantic", "pillow", "python-multipart", "uvicorn"}
    assert all(len(row["metadata_sha256"]) == 64 for row in receipt["distribution_metadata"])


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.operator = []
        self.capturing = False
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if "id" in data:
            self.ids.append(data["id"])
        if data.get("id") == "inspectionView":
            self.capturing = True
        if self.capturing:
            self.operator.append((tag, attrs))
            if tag == "section":
                self.depth += 1

    def handle_endtag(self, tag):
        if self.capturing and tag == "section":
            self.depth -= 1
            if self.depth == 0:
                self.capturing = False


def test_operator_dom_preserved_without_development_navigation_and_requests():
    existing, operator = Markup(), Markup()
    existing.feed((ROOT / "mnc_harness/static/index.html").read_text(encoding="utf-8"))
    operator.feed((ROOT / "mnc_harness/operator_static/index.html").read_text(encoding="utf-8"))
    assert existing.operator == operator.operator
    assert len(operator.ids) == len(set(operator.ids))
    assert "researchTab" not in operator.ids and "researchView" not in operator.ids
    script = (ROOT / "mnc_harness/operator_static/app.js").read_text(encoding="utf-8")
    assert "/api/research" not in script and "renderResearch" not in script
    assert "request(\"/api/config\")" in script and "request(\"/api/inspections\")" in script
    assert 'state.language === "ko"' in script and "vi-VN" in script
