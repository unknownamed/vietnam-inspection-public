"""Validated, model-independent contracts for the inspection workflow."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, model_validator


NonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
DefectType = Literal[
    "scratch", "dent", "burr", "contamination", "crack", "missing", "deformation", "other"
]
ReviewDecision = Literal["pending", "ok", "ng", "hold"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Box(Contract):
    """Image-relative coordinates. Display scaling never changes the stored box."""

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def contained_in_image(self) -> Box:
        if self.x + self.width > 1 or self.y + self.height > 1:
            raise ValueError("The inspection region must remain inside the image.")
        return self


class Evidence(Contract):
    id: NonEmpty
    title: NonEmpty
    source_url: HttpUrl | None = None
    excerpt: NonEmpty | None = None
    title_translations: dict[Literal["ko", "vi"], NonEmpty] = Field(default_factory=dict)
    excerpt_translations: dict[Literal["ko", "vi"], NonEmpty] = Field(default_factory=dict)


class Confidence(Contract):
    """A calibrated value, never a raw detection score or a missing-value fallback."""

    value: float = Field(ge=0, le=1)
    calibration_id: NonEmpty
    product_families: list[NonEmpty] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_scope(self) -> Confidence:
        if len(self.product_families) != len(set(self.product_families)):
            raise ValueError("Calibration product families must be unique.")
        return self


class SupportedClaim(Contract):
    text: NonEmpty
    evidence_ids: list[NonEmpty] = Field(min_length=1)
    text_translations: dict[Literal["ko", "vi"], NonEmpty] = Field(default_factory=dict)

    @model_validator(mode="after")
    def unique_references(self) -> SupportedClaim:
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError("Evidence references must be unique within a claim.")
        return self


class Finding(Contract):
    id: NonEmpty
    box: Box
    defect_type: DefectType
    origin: Literal["model", "operator"] = "operator"
    observation: NonEmpty | None = None
    confidence: Confidence | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    cause_candidates: list[SupportedClaim] = Field(default_factory=list)
    recommended_actions: list[SupportedClaim] = Field(default_factory=list)

    @model_validator(mode="after")
    def grounded_claims(self) -> Finding:
        evidence_ids = [entry.id for entry in self.evidence]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("Evidence IDs must be unique within an inspection region.")
        known = set(evidence_ids)
        for claim in self.cause_candidates + self.recommended_actions:
            if not set(claim.evidence_ids).issubset(known):
                raise ValueError("Every claim must reference evidence from its inspection region.")
        return self


def validate_findings(findings: list[Finding], product_family: str) -> None:
    """Validate scope at the inspection boundary, which has product context."""

    identifiers = [finding.id for finding in findings]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Inspection region IDs must be unique.")
    for finding in findings:
        confidence = finding.confidence
        if confidence is not None and product_family not in confidence.product_families:
            raise ValueError("The calibration does not apply to this inspection's product family.")


def validate_decision(decision: ReviewDecision, findings: list[Finding]) -> None:
    if decision == "ng" and not findings:
        raise ValueError("An NG decision requires at least one inspection region.")
    if decision == "ok" and findings:
        raise ValueError("Resolve or remove inspection regions before an OK decision.")


class Inspection(Contract):
    id: NonEmpty
    part_number: str = ""
    product_family: NonEmpty = "unspecified"
    material: NonEmpty = "unspecified"
    process: str = ""
    operator: str = ""
    filename: NonEmpty
    image_width: int = Field(gt=0)
    image_height: int = Field(gt=0)
    image_url: NonEmpty
    created_at: datetime
    updated_at: datetime
    revision: int = Field(ge=1)
    status: Literal["registered", "analyzed", "reviewed"] = "registered"
    review_decision: ReviewDecision = "pending"
    reviewer: NonEmpty | None = None
    review_note: NonEmpty | None = None
    model_id: NonEmpty | None = None
    model_version: NonEmpty | None = None
    findings: list[Finding] = Field(default_factory=list)

    @model_validator(mode="after")
    def consistent_workflow(self) -> Inspection:
        validate_findings(self.findings, self.product_family)
        validate_decision(self.review_decision, self.findings)
        if (self.model_id is None) != (self.model_version is None):
            raise ValueError("Model identity and version must be recorded together.")
        if self.review_decision in {"ok", "ng"}:
            if self.status != "reviewed" or self.reviewer is None:
                raise ValueError("A final decision requires a named reviewer and reviewed status.")
        elif self.status == "reviewed":
            raise ValueError("Pending or held inspections are not finalized.")
        if self.status == "analyzed" and self.model_id is None:
            raise ValueError("An analyzed inspection requires the model identity and version.")
        return self


class ReviewUpdate(Contract):
    expected_revision: int = Field(ge=1)
    reviewer: NonEmpty
    decision: ReviewDecision
    findings: list[Finding] = Field(default_factory=list)
    note: NonEmpty | None = None

    @model_validator(mode="after")
    def consistent_decision(self) -> ReviewUpdate:
        validate_decision(self.decision, self.findings)
        identifiers = [finding.id for finding in self.findings]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Inspection region IDs must be unique.")
        return self
