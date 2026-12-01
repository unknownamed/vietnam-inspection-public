import io
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from mnc_harness.api import create_app
from mnc_harness.contracts import Finding
from mnc_harness.model_port import AnalysisOutput, ExecutionPolicy


def photo_bytes(size=(80, 60), *, format="PNG", exif=None):
    stream = io.BytesIO()
    image = Image.new("RGB", size, (160, 166, 174))
    options = {"exif": exif} if exif else {}
    image.save(stream, format=format, **options)
    return stream.getvalue()


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as instance:
        yield instance


def register(client, **metadata):
    response = client.post("/api/inspections", files={"file": ("part.png", photo_bytes(), "image/png")}, data=metadata)
    assert response.status_code == 201, response.text
    return response.json()


def manual_finding():
    return {"id": "area-01", "box": {"x": 0.1, "y": 0.2, "width": 0.3, "height": 0.2}, "defect_type": "scratch", "origin": "operator", "observation": "표면에 선형 흔적이 관찰됩니다.", "confidence": None, "evidence": [], "cause_candidates": [], "recommended_actions": []}


def test_real_photo_review_history_and_two_language_reports(client):
    record = register(client, part_number="P-102", product_family="bracket", process="가공", operator="등록자")
    identifier = record["id"]
    assert record["findings"] == [] and record["review_decision"] == "pending"
    image_response = client.get(record["image_url"])
    assert image_response.status_code == 200
    assert Image.open(io.BytesIO(image_response.content)).size == (80, 60)
    result = client.patch(f"/api/inspections/{identifier}/review", json={"expected_revision": record["revision"], "reviewer": "검토자", "decision": "ng", "findings": [manual_finding()], "note": "추가 확인을 요청합니다."})
    assert result.status_code == 200, result.text
    current = result.json()
    assert current["status"] == "reviewed" and current["revision"] == 2
    assert len(client.get(f"/api/inspections/{identifier}/history").json()["items"]) == 2
    for lang, title in [("ko", "부품 불량 분석 보고서"), ("vi", "Báo cáo phân tích lỗi chi tiết")]:
        report = client.get(f"/api/inspections/{identifier}/report", params={"lang": lang, "revision": 2})
        assert report.status_code == 200
        assert title in report.text and "P-102" in report.text and "data:image/png;base64," in report.text
        visible = re.sub(r"<style>.*?</style>", "", report.text, flags=re.S)
        assert "근거 없음" not in visible and ">0%<" not in visible
        assert "검증 신뢰도" not in report.text
    assert client.get(f"/api/inspections/{identifier}/report?lang=en").status_code == 422


def test_revision_conflicts_and_previous_report_invalidated(client):
    record = register(client)
    endpoint = f'/api/inspections/{record["id"]}/review'
    payload = {"expected_revision": 1, "reviewer": "QC", "decision": "ok", "findings": []}
    assert client.patch(endpoint, json=payload).status_code == 200
    conflict = client.patch(endpoint, json=payload)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["actual_revision"] == 2
    assert client.get(f'/api/inspections/{record["id"]}/report?revision=1').status_code == 409


def test_hold_never_becomes_pass_or_confirmed(client):
    record = register(client)
    result = client.patch(f'/api/inspections/{record["id"]}/review', json={"expected_revision": 1, "reviewer": "QC", "decision": "hold", "findings": []})
    assert result.status_code == 200
    assert result.json()["status"] != "reviewed"
    report = client.get(f'/api/inspections/{record["id"]}/report')
    assert "판정 보류" in report.text
    assert 'class="state">검토 중' in report.text


def test_default_pause_does_not_invoke_adapter_or_create_findings(tmp_path):
    class ForbiddenAdapter:
        def analyze(self, *_):
            pytest.fail("A real model must never be called in paused mode")

    with TestClient(create_app(tmp_path, adapter=ForbiddenAdapter())) as client:
        record = register(client)
        assert client.post(f'/api/inspections/{record["id"]}/analyze').status_code == 423
        assert client.get(f'/api/inspections/{record["id"]}').json() == record
        assert client.post("/api/research/control", json={"action": "start"}).status_code == 423
        assert client.post("/api/research/control", json={"action": "pause"}).status_code == 200
        assert client.get("/api/config").json()["execution"] == {"inference": False, "research": False, "lab": False}


def test_unselected_model_stays_blocked_even_when_policy_enabled(tmp_path):
    with TestClient(create_app(tmp_path, execution_policy=ExecutionPolicy(inference_enabled=True))) as client:
        record = register(client)
        response = client.post(f'/api/inspections/{record["id"]}/analyze')
        assert response.status_code == 423
        assert response.json()["detail"]["code"] == "model_not_selected"


def test_explicit_test_adapter_preserves_model_port_and_resets_review(tmp_path):
    class TestOnlyAdapter:
        calls = 0

        def analyze(self, record, image_path):
            assert isinstance(image_path, Path) and image_path.exists()
            self.calls += 1
            finding = manual_finding()
            finding["origin"] = "model"
            return AnalysisOutput(model_id="unit-test-only", model_version="fixture-1", findings=[Finding.model_validate(finding)])

    adapter = TestOnlyAdapter()
    with TestClient(create_app(tmp_path, adapter=adapter, execution_policy=ExecutionPolicy(inference_enabled=True))) as client:
        record = register(client)
        assert client.patch(f'/api/inspections/{record["id"]}/review', json={"expected_revision": 1, "reviewer": "QC", "decision": "ok", "findings": []}).status_code == 200
        response = client.post(f'/api/inspections/{record["id"]}/analyze')
        assert response.status_code == 200, response.text
        result = response.json()
        assert adapter.calls == 1
        assert result["revision"] == 3 and result["review_decision"] == "pending"
        assert result["reviewer"] is None and result["status"] == "analyzed"
        assert result["model_id"] == "unit-test-only"


def test_invalid_upload_does_not_create_record(client):
    response = client.post("/api/inspections", files={"file": ("bad.png", b"not an image", "image/png")})
    assert response.status_code == 415
    assert client.get("/api/inspections").json() == {"items": []}


def test_exif_rotation_normalizes_original_coordinate_space(client):
    exif = Image.Exif()
    exif[274] = 6
    response = client.post("/api/inspections", files={"file": ("rotated.jpg", photo_bytes((80, 40), format="JPEG", exif=exif), "image/jpeg")})
    assert response.status_code == 201, response.text
    record = response.json()
    assert (record["image_width"], record["image_height"]) == (40, 80)


def test_report_escapes_user_content_and_remains_standalone(client):
    record = register(client, part_number='<script>alert("x")</script>')
    finding = manual_finding()
    finding["observation"] = '<img src=x onerror="alert(1)">'
    result = client.patch(f'/api/inspections/{record["id"]}/review', json={"expected_revision": 1, "reviewer": "QC", "decision": "ng", "findings": [finding]})
    assert result.status_code == 200
    report = client.get(f'/api/inspections/{record["id"]}/report').text
    assert "<script>" not in report and "<img src=x" not in report
    assert "&lt;script&gt;" in report and "&lt;img" in report
    assert 'src="/api/' not in report


def test_missing_and_foreign_origin_are_rejected(client):
    assert client.get("/api/inspections/missing").status_code == 404
    assert client.get("/api/inspections/missing/image").status_code == 404
    assert client.get("/", headers={"host": "attacker.example"}).status_code == 400
    response = client.post("/api/inspections", headers={"origin": "https://attacker.example"}, files={"file": ("a.png", photo_bytes(), "image/png")})
    assert response.status_code == 403


def test_ui_and_config_have_no_example_predictions(client):
    assert client.get("/").status_code == 200
    config = client.get("/api/config").json()
    assert config["model"]["id"] is None
    assert config["languages"] == ["ko", "vi"]
    assert client.get("/api/inspections").json()["items"] == []


def test_client_cannot_invent_probability_or_evidence(client):
    record = register(client, product_family="bracket")
    finding = manual_finding()
    finding["confidence"] = {"value": 0.99, "calibration_id": "invented", "product_families": ["bracket"]}
    response = client.patch(f'/api/inspections/{record["id"]}/review', json={"expected_revision": 1, "reviewer": "QC", "decision": "ng", "findings": [finding]})
    assert response.status_code == 422
    assert client.get(f'/api/inspections/{record["id"]}').json()["findings"] == []


def test_overlapping_model_requests_do_not_duplicate_computation(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    entered, release = Event(), Event()

    class BlockingTestAdapter:
        calls = 0

        def analyze(self, *_):
            self.calls += 1
            entered.set()
            assert release.wait(5)
            return AnalysisOutput(model_id="unit-test-only", model_version="1", findings=[])

    adapter = BlockingTestAdapter()
    with TestClient(create_app(tmp_path, adapter=adapter, execution_policy=ExecutionPolicy(inference_enabled=True))) as client:
        first, second = register(client), register(client)
        with ThreadPoolExecutor(max_workers=1) as workers:
            future = workers.submit(client.post, f'/api/inspections/{first["id"]}/analyze')
            try:
                assert entered.wait(3)
                response = client.post(f'/api/inspections/{second["id"]}/analyze')
                assert response.status_code == 409
                assert response.json()["detail"]["code"] == "analysis_in_progress"
            finally:
                release.set()
            assert future.result(timeout=3).status_code == 200
        assert adapter.calls == 1
