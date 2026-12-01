import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from mnc_harness.api import create_app
from mnc_harness.integration import create_baseline_app
from mnc_harness.model_port import AnalysisOutput, ExecutionPolicy, ModelRegistration


def _photo():
    stream = io.BytesIO()
    Image.new("RGB", (80, 60), "gray").save(stream, format="PNG")
    return stream.getvalue()


def test_candidate_factory_registers_identity_but_never_enables_execution(tmp_path, monkeypatch):
    import mnc_harness.process_runner as processes

    def forbidden(*args, **kwargs):
        raise AssertionError("Paused factory cannot create a worker")

    monkeypatch.setattr(processes.CpuWorkerExecutor, "__call__", forbidden)
    with TestClient(create_baseline_app(tmp_path)) as client:
        config = client.get("/api/config").json()
        assert config["model"]["role"] == "candidate"
        assert config["model"]["id"] and config["model"]["version"]
        assert config["execution"] == {"inference": False, "research": False, "lab": False}
        record = client.post("/api/inspections", files={"file": ("unit.png", _photo(), "image/png")}).json()
        assert client.post(f'/api/inspections/{record["id"]}/analyze').status_code == 423
        assert client.get(f'/api/inspections/{record["id"]}').json()["revision"] == 1
    assert not (tmp_path / "model-jobs").exists()


def test_registered_model_cannot_persist_a_different_model_result(tmp_path):
    class TestOnlyAdapter:
        def analyze(self, record, path: Path):
            return AnalysisOutput(model_id="different-fixture", model_version="1", findings=[])

    registration = ModelRegistration("expected-fixture", "1", "시험용 후보")
    with TestClient(create_app(tmp_path, adapter=TestOnlyAdapter(),
                               execution_policy=ExecutionPolicy(inference_enabled=True),
                               model_registration=registration)) as client:
        record = client.post("/api/inspections", files={"file": ("unit.png", _photo(), "image/png")}).json()
        response = client.post(f'/api/inspections/{record["id"]}/analyze')
        assert response.status_code == 502
        current = client.get(f'/api/inspections/{record["id"]}').json()
        assert current == record


def test_candidate_registration_never_claims_production_qualification():
    import pytest

    with pytest.raises(ValueError):
        ModelRegistration("fixture", "1", "fixture", role="production")
