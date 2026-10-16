"""Model-neutral integration boundary. Importing this module never loads a model."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .contracts import Finding, Inspection


@dataclass(frozen=True)
class ExecutionPolicy:
    inference_enabled: bool = False
    research_enabled: bool = False
    lab_enabled: bool = False


@dataclass(frozen=True)
class ModelRegistration:
    """Server-owned identity. Registering a candidate does not qualify it."""

    model_id: str
    model_version: str
    display_name: str
    role: str = "candidate"

    def __post_init__(self):
        if any(not isinstance(value, str) or not value.strip() or len(value) > 120
               for value in (self.model_id, self.model_version, self.display_name)):
            raise ValueError("A bounded model identity is required")
        if self.role != "candidate":
            raise ValueError("Production qualification has not been implemented")


class AnalysisOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_id: str = Field(min_length=1, max_length=120)
    model_version: str = Field(min_length=1, max_length=120)
    findings: list[Finding] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def label_model_provenance(self):
        self.findings = [finding.model_copy(update={"origin": "model"}) for finding in self.findings]
        return self


@dataclass(frozen=True)
class CalibrationProof:
    """Server-owned registration of an independently checked calibration report."""

    calibration_id: str
    model_id: str
    model_version: str
    product_families: tuple[str, ...]
    report_path: Path
    report_sha256: str


class CalibrationRegistry:
    """Model output and operator input cannot register their own confidence proof."""

    def __init__(self, proofs: tuple[CalibrationProof, ...] = ()):
        self._proofs = {}
        for proof in proofs:
            if not proof.calibration_id or proof.calibration_id in self._proofs:
                raise ValueError("Invalid calibration registration")
            self._check_report(proof)
            self._proofs[proof.calibration_id] = proof

    @staticmethod
    def _check_report(proof: CalibrationProof):
        raw = proof.report_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != proof.report_sha256:
            raise ValueError("Calibration report version changed")
        report = json.loads(raw)
        expected = {"calibration_id": proof.calibration_id, "model_id": proof.model_id, "model_version": proof.model_version}
        if any(report.get(key) != value for key, value in expected.items()):
            raise ValueError("Calibration report identity mismatch")
        if report.get("split_role") != "calibration_validation" or not report.get("split_fingerprint") or not report.get("method"):
            raise ValueError("Calibration validation provenance missing")
        if type(report.get("sample_count")) is not int or report["sample_count"] <= 0:
            raise ValueError("Calibration validation sample count missing")
        if set(report.get("product_families", [])) != set(proof.product_families):
            raise ValueError("Calibration report scope mismatch")

    def validate(self, result: AnalysisOutput, inspection: Inspection):
        for finding in result.findings:
            if finding.confidence is None:
                continue
            confidence = finding.confidence
            proof = self._proofs.get(confidence.calibration_id)
            if proof is None or proof.model_id != result.model_id or proof.model_version != result.model_version:
                raise ValueError("Confidence has no registered calibration proof")
            if inspection.product_family not in proof.product_families or set(confidence.product_families) != set(proof.product_families):
                raise ValueError("Confidence calibration does not cover this inspection")
            self._check_report(proof)


class InspectionAdapter(Protocol):
    """A selected adapter must return original-image normalized coordinates."""

    def analyze(self, inspection: Inspection, image_path: Path) -> AnalysisOutput: ...
