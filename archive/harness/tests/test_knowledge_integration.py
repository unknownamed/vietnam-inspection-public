"""In-process API checks with synthetic images and an explicit test-only adapter.

These checks never start a server, load a model, or contact a source publisher.
"""

from copy import deepcopy
import hashlib
from html import escape
import io
from pathlib import Path
import re

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from mnc_harness.api import create_app
from mnc_harness.contracts import Finding
from mnc_harness.knowledge import KnowledgeBase
from mnc_harness.model_port import AnalysisOutput, ExecutionPolicy


MANIFEST = Path(__file__).resolve().parents[1] / "configs" / "knowledge" / "manifest.json"
SCOPE = {"product_family": "bracket", "material": "ahss_sheet", "process": "cold_stamping"}
SCRATCH_SOURCE = "https://ahssinsights.org/forming/tooling/tooling-and-die-wear/"


def synthetic_photo():
    stream = io.BytesIO()
    Image.new("RGB", (80, 60), (150, 160, 170)).save(stream, format="PNG")
    return stream.getvalue()


def register(client, **metadata):
    response = client.post(
        "/api/inspections",
        files={"file": ("synthetic-part.png", synthetic_photo(), "image/png")},
        data={**SCOPE, **metadata},
    )
    assert response.status_code == 201, response.text
    return response.json()


def manual_region(**changes):
    return {
        "id": "synthetic-area",
        "box": {"x": 0.1, "y": 0.2, "width": 0.3, "height": 0.2},
        "defect_type": "scratch",
        "origin": "operator",
        "observation": "표면에 선형 흔적을 표시했습니다.",
        "confidence": None,
        "evidence": [],
        "cause_candidates": [],
        "recommended_actions": [],
        **changes,
    }


def review_response(client, record, finding):
    return client.patch(
        f'/api/inspections/{record["id"]}/review',
        json={
            "expected_revision": record["revision"], "reviewer": "시험 검토자",
            "decision": "ng", "findings": [finding],
        },
    )


def save_review(client, record, finding):
    response = review_response(client, record, finding)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def client(tmp_path):
    # Exercise the packaged manifest's default API wiring with execution paused.
    with TestClient(create_app(tmp_path)) as instance:
        assert instance.get("/api/config").json()["execution"] == {
            "inference": False, "research": False, "lab": False,
        }
        yield instance


def assert_missing_probability(finding):
    assert finding["confidence"] is None


def assert_no_claims(finding):
    assert_missing_probability(finding)
    assert finding["evidence"] == []
    assert finding["cause_candidates"] == []
    assert finding["recommended_actions"] == []


def test_exact_manual_scope_enriches_the_saved_revision_and_preserves_provenance(client, tmp_path):
    record = register(client, part_number="SYNTHETIC-102")
    assert record["material"] == "ahss_sheet"
    assert record["process"] == "cold_stamping"
    assert record["findings"] == []
    submitted = manual_region()
    saved = save_review(client, record, submitted)
    result = saved["findings"][0]
    assert saved["revision"] == 2 and saved["status"] == "reviewed"
    for field in ("id", "box", "defect_type", "origin", "observation", "confidence"):
        assert result[field] == submitted[field]
    assert_missing_probability(result)
    assert len(result["evidence"]) == 1
    evidence = result["evidence"][0]
    manifest_digest = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
    assert evidence["id"] == (
        f"kb:industrial-visual:{manifest_digest}:ahss-stamping-scratch:worldautosteel-tooling"
    )
    assert evidence["source_url"] == SCRATCH_SOURCE
    assert "2026-10-15" in evidence["excerpt"]
    assert "Stamping Tool Failure Modes" in evidence["excerpt"]
    assert set(evidence["title_translations"]) == {"ko", "vi"}
    assert set(evidence["excerpt_translations"]) == {"ko", "vi"}
    assert result["cause_candidates"] and result["recommended_actions"]
    for claim in result["cause_candidates"] + result["recommended_actions"]:
        assert claim["evidence_ids"] == [evidence["id"]]
        assert set(claim["text_translations"]) == {"ko", "vi"}
    assert client.get(f'/api/inspections/{record["id"]}').json() == saved
    history = client.get(f'/api/inspections/{record["id"]}/history').json()["items"]
    assert [entry["revision"] for entry in history] == [1, 2]
    assert history[0]["snapshot"]["findings"] == []
    assert history[1]["snapshot"] == saved
    # Provenance is persisted in the inspection snapshot, not added only to HTML.
    with TestClient(create_app(tmp_path)) as reopened:
        assert reopened.get(f'/api/inspections/{record["id"]}').json() == saved


@pytest.mark.parametrize("language", ["ko", "vi"])
def test_report_uses_the_requested_language_for_evidence_and_each_supported_claim(client, language):
    record = register(client)
    saved = save_review(client, record, manual_region())
    finding = saved["findings"][0]
    response = client.get(
        f'/api/inspections/{record["id"]}/report',
        params={"lang": language, "revision": saved["revision"]},
    )
    assert response.status_code == 200
    document = response.text
    assert f'<html lang="{language}">' in document
    assert "data:image/png;base64," in document
    opposite = "vi" if language == "ko" else "ko"
    for evidence in finding["evidence"]:
        assert escape(evidence["title_translations"][language]) in document
        assert escape(evidence["excerpt_translations"][language]) in document
        assert escape(evidence["title_translations"][opposite]) not in document
        assert escape(evidence["excerpt_translations"][opposite]) not in document
        assert f'href="{escape(evidence["source_url"], quote=True)}"' in document
    for claim in finding["cause_candidates"] + finding["recommended_actions"]:
        assert escape(claim["text_translations"][language]) in document
        assert escape(claim["text_translations"][opposite]) not in document
    assert escape(finding["observation"]) in document
    assert '<span class="confidence">' not in document
    visible = re.sub(r"<style>.*?</style>", "", document, flags=re.S)
    assert "근거 없음" not in visible and "0%" not in visible
    assert "검증 신뢰도" not in visible and "Độ tin cậy đã kiểm chứng" not in visible
    # Exporting a translated report must not change the revision or stored text.
    assert client.get(f'/api/inspections/{record["id"]}').json() == saved


@pytest.mark.parametrize("metadata,defect_type", [
    ({"material": "unspecified"}, "scratch"),
    ({"material": "mild_steel_sheet"}, "scratch"),
    ({"process": "unspecified"}, "scratch"),
    ({"process": ""}, "scratch"),
    ({"process": "cold_stamping fast"}, "scratch"),
    ({"process": "unknown-process"}, "scratch"),
    ({"process": "machining"}, "scratch"),
    ({"product_family": "unspecified"}, "scratch"),
    ({"product_family": "other"}, "scratch"),
    ({}, "other"),
    ({}, "dent"),
])
def test_unknown_or_mismatched_scope_never_creates_claims(client, metadata, defect_type):
    record = register(client, **metadata)
    finding = manual_region(defect_type=defect_type, observation="scratch, burr, crack")
    saved = save_review(client, record, finding)
    assert_no_claims(saved["findings"][0])
    assert saved["findings"][0]["defect_type"] == defect_type
    assert saved["findings"][0]["observation"] == "scratch, burr, crack"
    history = client.get(f'/api/inspections/{record["id"]}/history').json()["items"]
    assert_no_claims(history[-1]["snapshot"]["findings"][0])


@pytest.mark.parametrize("metadata", [{"material": "unknown-material"}, {"product_family": "unknown-family"}])
def test_unknown_catalog_material_or_family_is_rejected_before_registration(client, metadata):
    response = client.post(
        "/api/inspections",
        files={"file": ("synthetic-part.png", synthetic_photo(), "image/png")},
        data={**SCOPE, **metadata},
    )
    assert response.status_code == 422
    assert client.get("/api/inspections").json()["items"] == []


class RecordingKnowledge:
    def __init__(self):
        self.base = KnowledgeBase.load(MANIFEST)
        self.received = []

    def enrich(self, finding, inspection):
        self.received.append(finding.model_copy(deep=True))
        return self.base.enrich(finding, inspection)


class ExplicitTestOnlyAdapter:
    def analyze(self, _inspection, image_path):
        assert image_path.is_file()
        return AnalysisOutput(
            model_id="synthetic-test-only", model_version="fixture-1",
            findings=[Finding.model_validate(manual_region(
                origin="model",
                evidence=[{"id": "synthetic-model-proof", "title": "시험용 모델 참조"}],
                cause_candidates=[{"text": "시험용 원인 후보", "evidence_ids": ["synthetic-model-proof"]}],
                recommended_actions=[{"text": "시험용 조치", "evidence_ids": ["synthetic-model-proof"]}],
            ))],
        )


@pytest.mark.parametrize("correction", ["box", "defect_type"])
def test_region_correction_invalidates_original_proof_before_eligible_knowledge_is_regenerated(tmp_path, correction):
    knowledge = RecordingKnowledge()
    with TestClient(create_app(
        tmp_path, adapter=ExplicitTestOnlyAdapter(), knowledge_base=knowledge,
        execution_policy=ExecutionPolicy(inference_enabled=True),
    )) as client:
        record = register(client)
        response = client.post(f'/api/inspections/{record["id"]}/analyze')
        assert response.status_code == 200, response.text
        analyzed = response.json()
        original = analyzed["findings"][0]
        assert {item["id"] for item in original["evidence"]} >= {"synthetic-model-proof"}
        assert len(original["evidence"]) == 2
        submitted = deepcopy(original)
        if correction == "box":
            submitted["box"]["x"] = 0.4
        else:
            submitted["defect_type"] = "other"
        saved = save_review(client, analyzed, submitted)
        received = knowledge.received[-1]
        assert received.origin == "operator" and received.confidence is None
        assert received.evidence == received.cause_candidates == received.recommended_actions == []
        corrected = saved["findings"][0]
        assert corrected["origin"] == "operator"
        assert corrected["box"] == submitted["box"]
        assert corrected["defect_type"] == submitted["defect_type"]
        assert_missing_probability(corrected)
        if correction == "defect_type":
            assert_no_claims(corrected)
            # Returning to an eligible type retrieves fresh KB claims only.
            submitted = deepcopy(corrected)
            submitted["defect_type"] = "scratch"
            saved = save_review(client, saved, submitted)
            corrected = saved["findings"][0]
        assert len(corrected["evidence"]) == 1
        assert corrected["evidence"][0]["source_url"] == SCRATCH_SOURCE
        assert "synthetic-model-proof" not in str(corrected)
        assert corrected["cause_candidates"] and corrected["recommended_actions"]
        history = client.get(f'/api/inspections/{record["id"]}/history').json()["items"]
        assert history[1]["snapshot"] == analyzed
        assert history[-1]["snapshot"] == saved


@pytest.mark.parametrize("field", ["evidence", "cause_candidates", "recommended_actions", "confidence"])
def test_client_cannot_rewrite_saved_proof_translations_or_invent_probability(client, field):
    record = register(client)
    saved = save_review(client, record, manual_region())
    submitted = deepcopy(saved["findings"][0])
    if field == "evidence":
        submitted[field][0]["title_translations"]["vi"] = "Nội dung do máy khách tự tạo"
    elif field == "confidence":
        submitted[field] = {"value": 0.99, "calibration_id": "invented", "product_families": ["bracket"]}
    else:
        submitted[field][0]["text_translations"]["vi"] = "Nội dung do máy khách tự tạo"
    response = review_response(client, saved, submitted)
    assert response.status_code == 422, response.text
    assert client.get(f'/api/inspections/{record["id"]}').json() == saved
    assert len(client.get(f'/api/inspections/{record["id"]}/history').json()["items"]) == 2


def test_client_cannot_attach_a_real_kb_reference_to_a_new_region(client):
    record = register(client)
    saved = save_review(client, record, manual_region())
    # Even an exact copy of valid KB proof is untrusted for a newly submitted ID.
    submitted = deepcopy(saved["findings"][0])
    submitted["id"] = "new-client-region"
    response = review_response(client, saved, submitted)
    assert response.status_code == 422, response.text
    assert client.get(f'/api/inspections/{record["id"]}').json() == saved


@pytest.mark.parametrize("mode", ["returned_copy", "in_place"])
@pytest.mark.parametrize("field,value", [
    ("id", "rewritten-by-enricher"),
    ("box", {"x": 0.4, "y": 0.2, "width": 0.3, "height": 0.2}),
    ("defect_type", "dent"),
    ("origin", "model"),
    ("confidence", {"value": 0.99, "calibration_id": "invented", "product_families": ["bracket"]}),
    ("observation", "자료 검색기가 임의로 변경한 관찰"),
])
def test_storage_callback_cannot_change_authoritative_observation_even_in_place(tmp_path, mode, field, value):
    class InvalidEnricher:
        def enrich(self, finding, _inspection):
            changed = Finding.model_validate({**finding.model_dump(mode="json"), field: value})
            if mode == "returned_copy":
                return changed
            if field == "box":
                # Nested mutation also requires a deep pre-callback snapshot.
                finding.box.x = changed.box.x
            else:
                setattr(finding, field, getattr(changed, field))
            return finding

    with TestClient(create_app(tmp_path, knowledge_base=InvalidEnricher())) as client:
        record = register(client)
        response = review_response(client, record, manual_region())
        assert response.status_code == 422, response.text
        assert client.get(f'/api/inspections/{record["id"]}').json() == record
        assert len(client.get(f'/api/inspections/{record["id"]}/history').json()["items"]) == 1
