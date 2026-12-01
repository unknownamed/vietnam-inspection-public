import hashlib
import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from mnc_harness.api import create_app
from mnc_harness.contracts import Finding
from mnc_harness.model_port import AnalysisOutput, CalibrationProof, CalibrationRegistry, ExecutionPolicy


def png():
    stream = io.BytesIO()
    Image.new("RGB", (40, 30)).save(stream, format="PNG")
    return stream.getvalue()


def finding():
    return Finding.model_validate({
        "id": "test-region", "defect_type": "scratch",
        "box": {"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2},
        "confidence": {"value": 0.8, "calibration_id": "test-calibration-only", "product_families": ["bracket"]},
    })


def output():
    return AnalysisOutput(model_id="test-model", model_version="1", findings=[finding()])


def registration(tmp_path):
    report = {"calibration_id": "test-calibration-only", "model_id": "test-model", "model_version": "1", "product_families": ["bracket"], "split_role": "calibration_validation", "split_fingerprint": "unit-test-split", "method": "unit-test-method", "sample_count": 10}
    path = tmp_path / "test-calibration.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    return CalibrationProof("test-calibration-only", "test-model", "1", ("bracket",), path, hashlib.sha256(path.read_bytes()).hexdigest())


def register(client, family="bracket"):
    response = client.post("/api/inspections", files={"file": ("unit.png", png(), "image/png")}, data={"product_family": family})
    assert response.status_code == 201
    return response.json()


class TestOnlyAdapter:
    __test__ = False

    def analyze(self, *_):
        return output()


def test_analysis_origin_is_set_by_server():
    assert finding().origin == "operator"
    assert output().findings[0].origin == "model"


def test_model_cannot_self_assert_calibration(tmp_path):
    with TestClient(create_app(tmp_path, adapter=TestOnlyAdapter(), execution_policy=ExecutionPolicy(inference_enabled=True))) as client:
        record = register(client)
        assert client.post(f'/api/inspections/{record["id"]}/analyze').status_code == 502
        unchanged = client.get(f'/api/inspections/{record["id"]}').json()
        assert unchanged["revision"] == 1 and unchanged["findings"] == []


def test_registered_model_scope_and_report_hash_are_required(tmp_path):
    proof = registration(tmp_path)
    registry = CalibrationRegistry((proof,))
    with TestClient(create_app(tmp_path / "store", adapter=TestOnlyAdapter(), calibrations=registry, execution_policy=ExecutionPolicy(inference_enabled=True))) as client:
        record = register(client)
        result = client.post(f'/api/inspections/{record["id"]}/analyze')
        assert result.status_code == 200, result.text
        assert result.json()["findings"][0]["origin"] == "model"
        report = client.get(f'/api/inspections/{record["id"]}/report').text
        assert "test-model · 1" in report
        assert "test-calibration-only" in report and "80.0%" in report
        wrong_family = register(client, "housing")
        assert client.post(f'/api/inspections/{wrong_family["id"]}/analyze').status_code == 502
        proof.report_path.write_text("{}", encoding="utf-8")
        assert client.post(f'/api/inspections/{record["id"]}/analyze').status_code == 502
        assert client.get(f'/api/inspections/{record["id"]}').json()["revision"] == 2


def test_invalid_report_identity_is_rejected(tmp_path):
    proof = registration(tmp_path)
    bad_proof = CalibrationProof(proof.calibration_id, proof.model_id, "another-version", proof.product_families, proof.report_path, proof.report_sha256)
    with pytest.raises(ValueError, match="identity"):
        CalibrationRegistry((bad_proof,))


def test_running_analysis_cannot_overwrite_a_new_review(tmp_path):
    class ConcurrentTestAdapter:
        def analyze(self, inspection, _image_path):
            client.patch(f"/api/inspections/{inspection.id}/review", json={"expected_revision": inspection.revision, "reviewer": "QC", "decision": "ok", "findings": []}).raise_for_status()
            return AnalysisOutput(model_id="test-only", model_version="1", findings=[])

    with TestClient(create_app(tmp_path, adapter=ConcurrentTestAdapter(), execution_policy=ExecutionPolicy(inference_enabled=True))) as client:
        record = register(client)
        assert client.post(f'/api/inspections/{record["id"]}/analyze').status_code == 409
        current = client.get(f'/api/inspections/{record["id"]}').json()
        assert current["revision"] == 2 and current["review_decision"] == "ok"
        assert current["model_id"] is None
