from datetime import datetime, timezone

from pydantic import ValidationError
import pytest

from mnc_harness.contracts import Box, Confidence, Evidence, Finding, Inspection, ReviewUpdate


def region(**changes):
    values = {
        "id": "region-1",
        "box": {"x": 0.1, "y": 0.2, "width": 0.2, "height": 0.3},
        "defect_type": "scratch",
    }
    values.update(changes)
    return Finding.model_validate(values)


def inspection(**changes):
    now = datetime.now(timezone.utc)
    values = {
        "id": "inspection-1",
        "filename": "part.png",
        "image_width": 100,
        "image_height": 80,
        "image_url": "/api/inspections/inspection-1/image",
        "created_at": now,
        "updated_at": now,
        "revision": 1,
    }
    values.update(changes)
    return Inspection.model_validate(values)


@pytest.mark.parametrize(
    "changes",
    [
        {"x": -0.1},
        {"x": 0.9, "width": 0.2},
        {"y": 0.9, "height": 0.2},
        {"width": 0},
        {"height": -0.1},
        {"x": float("nan")},
        {"height": float("inf")},
    ],
)
def test_reject_invalid_or_out_of_frame_regions(changes):
    values = {"x": 0.1, "y": 0.2, "width": 0.2, "height": 0.3}
    values.update(changes)
    with pytest.raises(ValidationError):
        Box.model_validate(values)


def test_missing_confidence_remains_missing():
    result = region()
    assert result.confidence is None
    assert result.model_dump(mode="json")["confidence"] is None


@pytest.mark.parametrize(
    "value",
    [
        {"value": 0.8},
        {"value": 0.8, "calibration_id": "", "product_families": ["bracket"]},
        {"value": 0.8, "calibration_id": "c1", "product_families": []},
        {"value": 1.1, "calibration_id": "c1", "product_families": ["bracket"]},
        {"value": 0.8, "calibration_id": "c1", "product_families": ["bracket", "bracket"]},
    ],
)
def test_reject_uncalibrated_or_invalid_confidence(value):
    with pytest.raises(ValidationError):
        Confidence.model_validate(value)


def test_calibration_scope_must_match_inspection_product_family():
    finding = region(
        confidence={"value": 0.83, "calibration_id": "c1", "product_families": ["bracket"]}
    )
    assert inspection(product_family="bracket", findings=[finding]).findings[0].confidence.value == 0.83
    with pytest.raises(ValidationError):
        inspection(product_family="sheet-metal", findings=[finding])
    with pytest.raises(ValidationError):
        inspection(findings=[finding])  # unspecified is not an implicit wildcard


@pytest.mark.parametrize("url", ["file:///secret.txt", "javascript:alert(1)", "ftp://example.org/a"])
def test_evidence_accepts_only_web_links(url):
    with pytest.raises(ValidationError):
        Evidence(id="e1", title="Reference", source_url=url)


def test_cause_and_action_require_local_reference_ids():
    evidence = [{"id": "e1", "title": "Surface damage guide", "source_url": "https://example.org/guide"}]
    finding = region(
        evidence=evidence,
        cause_candidates=[{"text": "Handling contact is a possible cause.", "evidence_ids": ["e1"]}],
        recommended_actions=[{"text": "Inspect contact surfaces.", "evidence_ids": ["e1"]}],
    )
    assert finding.recommended_actions[0].evidence_ids == ["e1"]
    with pytest.raises(ValidationError):
        region(evidence=evidence, cause_candidates=[{"text": "Claim", "evidence_ids": ["unknown"]}])
    with pytest.raises(ValidationError):
        region(recommended_actions=[{"text": "Claim", "evidence_ids": []}])
    with pytest.raises(ValidationError):
        region(evidence=evidence + evidence)


def test_duplicate_region_ids_are_rejected():
    with pytest.raises(ValidationError):
        inspection(findings=[region(), region()])


def test_final_decision_requires_consistent_regions_and_named_reviewer():
    with pytest.raises(ValidationError):
        ReviewUpdate(expected_revision=1, reviewer="Kim", decision="ng", findings=[])
    with pytest.raises(ValidationError):
        ReviewUpdate(expected_revision=1, reviewer="Kim", decision="ok", findings=[region()])
    with pytest.raises(ValidationError):
        ReviewUpdate(expected_revision=1, reviewer=" ", decision="hold")
    with pytest.raises(ValidationError):
        inspection(status="reviewed", review_decision="ok")
    with pytest.raises(ValidationError):
        inspection(status="reviewed", review_decision="pending", reviewer="Kim")


def test_hold_allows_unresolved_findings_without_finalizing():
    update = ReviewUpdate(expected_revision=1, reviewer="Kim", decision="hold", findings=[region()])
    assert update.decision == "hold"
