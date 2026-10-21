"""Offline, explicitly scoped retrieval of curated industrial reference material.

This module does not interpret pixels, choose a defect type, call a model, or
establish a factory root cause. A missing scope match produces no claims.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, HttpUrl, StringConstraints, model_validator

from .contracts import Contract, DefectType, Evidence, Finding, Inspection, NonEmpty, SupportedClaim


Language = Literal["ko", "vi"]
Code = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]*$", min_length=1)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class LocalizedText(Contract):
    """Editorial translations; never silently fall back to another language."""

    ko: NonEmpty
    vi: NonEmpty

    def in_language(self, language: Language) -> str:
        if language not in {"ko", "vi"}:
            raise ValueError("Knowledge language must be ko or vi.")
        return getattr(self, language)


class ScopeCode(Contract):
    id: Code
    labels: LocalizedText


class SourceSnapshot(Contract):
    """Digest of our saved source note, not a digest of the publisher's page."""

    path: NonEmpty
    sha256: Sha256
    kind: Literal["curated_primary_source_paraphrase"]


class KnowledgeSource(Contract):
    id: Code
    publisher: NonEmpty
    title: NonEmpty
    display_title: LocalizedText
    source_url: HttpUrl
    supporting_section: NonEmpty
    accessed_on: date
    original_language: Literal["en"]
    summary: LocalizedText
    snapshot: SourceSnapshot

    def note_payload(self) -> dict:
        return self.model_dump(mode="json", exclude={"snapshot"})


class KnowledgeScope(Contract):
    product_families: list[Code] = Field(min_length=1)
    materials: list[Code] = Field(min_length=1)
    processes: list[Code] = Field(min_length=1)
    defect_types: list[DefectType] = Field(min_length=1)
    description: LocalizedText

    @model_validator(mode="after")
    def explicit_scope(self) -> KnowledgeScope:
        for values in (self.product_families, self.materials, self.processes, self.defect_types):
            if len(values) != len(set(values)):
                raise ValueError("Knowledge scope codes must be unique.")
        if "other" in self.defect_types:
            raise ValueError("An unspecified defect cannot support a knowledge diagnosis.")
        if any(code in {"other", "unspecified", "all", "any"} for code in self.product_families + self.materials + self.processes):
            raise ValueError("Knowledge requires specific product and process codes.")
        return self


class KnowledgeClaim(Contract):
    text: LocalizedText
    source_ids: list[Code] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_sources(self) -> KnowledgeClaim:
        if len(self.source_ids) != len(set(self.source_ids)):
            raise ValueError("Knowledge claim source references must be unique.")
        return self


class KnowledgeEntry(Contract):
    id: Code
    title: LocalizedText
    scope: KnowledgeScope
    cause_candidates: list[KnowledgeClaim] = Field(default_factory=list)
    recommended_actions: list[KnowledgeClaim] = Field(default_factory=list)

    @model_validator(mode="after")
    def contains_supported_content(self) -> KnowledgeEntry:
        if not (self.cause_candidates or self.recommended_actions):
            raise ValueError("A knowledge entry must contain a supported claim.")
        return self


class KnowledgeManifest(Contract):
    schema_version: Literal[1]
    id: Code
    version: NonEmpty
    product_families: list[ScopeCode] = Field(min_length=1)
    materials: list[ScopeCode] = Field(min_length=1)
    processes: list[ScopeCode] = Field(min_length=1)
    sources: list[KnowledgeSource] = Field(min_length=1)
    entries: list[KnowledgeEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def valid_references(self) -> KnowledgeManifest:
        for collection in (self.product_families, self.materials, self.processes, self.sources, self.entries):
            ids = [item.id for item in collection]
            if len(ids) != len(set(ids)):
                raise ValueError("Knowledge manifest IDs must be unique within each collection.")
        families = {item.id for item in self.product_families}
        materials = {item.id for item in self.materials}
        processes = {item.id for item in self.processes}
        sources = {item.id for item in self.sources}
        used_sources: set[str] = set()
        for entry in self.entries:
            if not set(entry.scope.product_families).issubset(families):
                raise ValueError("Knowledge entry references an unknown product family.")
            if not set(entry.scope.materials).issubset(materials):
                raise ValueError("Knowledge entry references an unknown material.")
            if not set(entry.scope.processes).issubset(processes):
                raise ValueError("Knowledge entry references an unknown process.")
            for claim in entry.cause_candidates + entry.recommended_actions:
                if not set(claim.source_ids).issubset(sources):
                    raise ValueError("Knowledge claim references an unknown source.")
                used_sources.update(claim.source_ids)
        if used_sources != sources:
            raise ValueError("Every knowledge source must support an actual entry claim.")
        return self


class KnowledgeSuggestion(Contract):
    manifest_id: NonEmpty
    manifest_version: NonEmpty
    manifest_sha256: Sha256
    language: Language
    matched_entry_ids: list[NonEmpty] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    cause_candidates: list[SupportedClaim] = Field(default_factory=list)
    recommended_actions: list[SupportedClaim] = Field(default_factory=list)


def _normalized(value: str) -> str:
    # No token/substring/fuzzy matching: "bracket" does not imply steel or stamping.
    return value.strip().casefold()


def _evidence_detail(source: KnowledgeSource, scope: KnowledgeScope, language: Language) -> str:
    if language == "ko":
        return (
            f"번역 요약: {source.summary.ko} 적용: {scope.description.ko} "
            f"문서 절: {source.supporting_section}. 조회일: {source.accessed_on.isoformat()}."
        )
    return (
        f"Tóm tắt bản dịch: {source.summary.vi} Phạm vi: {scope.description.vi} "
        f"Mục: {source.supporting_section}. Ngày truy cập: {source.accessed_on.isoformat()}."
    )


class KnowledgeBase:
    """Load a local manifest once; retrieve using explicit inspection context."""

    def __init__(self, manifest: KnowledgeManifest, manifest_sha256: str):
        self.manifest = manifest.model_copy(deep=True)
        self.manifest_sha256 = manifest_sha256
        self._sources = {source.id: source for source in self.manifest.sources}
        self._prefix = f"kb:{self.manifest.id}:"

    @classmethod
    def load(cls, manifest_path: str | Path) -> KnowledgeBase:
        path = Path(manifest_path).resolve()
        raw = path.read_bytes()
        manifest = KnowledgeManifest.model_validate_json(raw)
        for source in manifest.sources:
            note_path = Path(source.snapshot.path)
            if note_path.is_absolute() or note_path.drive or ".." in note_path.parts:
                raise ValueError("Knowledge source snapshot must stay inside the manifest directory.")
            resolved = (path.parent / note_path).resolve()
            if not resolved.is_relative_to(path.parent):
                raise ValueError("Knowledge source snapshot must stay inside the manifest directory.")
            note_bytes = resolved.read_bytes()
            if hashlib.sha256(note_bytes).hexdigest() != source.snapshot.sha256:
                raise ValueError(f"Knowledge source snapshot SHA-256 mismatch: {source.id}")
            if json.loads(note_bytes) != source.note_payload():
                raise ValueError(f"Knowledge source snapshot metadata mismatch: {source.id}")
        return cls(manifest, hashlib.sha256(raw).hexdigest())

    def suggestions(
        self, finding: Finding, inspection: Inspection, language: Language = "ko"
    ) -> KnowledgeSuggestion:
        if language not in {"ko", "vi"}:
            raise ValueError("Knowledge language must be ko or vi.")
        result = KnowledgeSuggestion(
            manifest_id=self.manifest.id,
            manifest_version=self.manifest.version,
            manifest_sha256=self.manifest_sha256,
            language=language,
        )
        if finding.defect_type == "other":
            return result
        family = _normalized(inspection.product_family)
        material = _normalized(getattr(inspection, "material", "unspecified"))
        process = _normalized(inspection.process)
        for entry in self.manifest.entries:
            scope = entry.scope
            if not (
                family in scope.product_families
                and material in scope.materials
                and process in scope.processes
                and finding.defect_type in scope.defect_types
            ):
                continue
            result.matched_entry_ids.append(entry.id)
            evidence_ids: dict[str, str] = {}
            for claim in entry.cause_candidates + entry.recommended_actions:
                for source_id in claim.source_ids:
                    if source_id in evidence_ids:
                        continue
                    source = self._sources[source_id]
                    evidence_id = f"{self._prefix}{self.manifest_sha256}:{entry.id}:{source_id}"
                    evidence_ids[source_id] = evidence_id
                    titles = {
                        lang: f"{source.publisher} — {source.display_title.in_language(lang)}"
                        for lang in ("ko", "vi")
                    }
                    excerpts = {lang: _evidence_detail(source, scope, lang) for lang in ("ko", "vi")}
                    result.evidence.append(Evidence(
                        id=evidence_id,
                        title=titles[language],
                        title_translations=titles,
                        source_url=source.source_url,
                        excerpt=excerpts[language],
                        excerpt_translations=excerpts,
                    ))
            for field in ("cause_candidates", "recommended_actions"):
                for claim in getattr(entry, field):
                    getattr(result, field).append(SupportedClaim(
                        text=claim.text.in_language(language),
                        text_translations=claim.text.model_dump(),
                        evidence_ids=[evidence_ids[source_id] for source_id in claim.source_ids],
                    ))
        return result

    def enrich(self, finding: Finding, inspection: Inspection, language: Language = "ko") -> Finding:
        """Replace this manifest's claims; preserve observation, type and calibration.

        Old knowledge is also removed on a non-match. The store must still
        invalidate source-linked claims when an operator edits a region/context.
        """
        suggestion = self.suggestions(finding, inspection, language)
        removed = {item.id for item in finding.evidence if item.id.startswith(self._prefix)}
        payload = finding.model_dump(mode="json")
        payload["evidence"] = [item.model_dump(mode="json") for item in finding.evidence if item.id not in removed]
        payload["evidence"].extend(item.model_dump(mode="json") for item in suggestion.evidence)
        for field in ("cause_candidates", "recommended_actions"):
            payload[field] = [
                item.model_dump(mode="json") for item in getattr(finding, field)
                if not set(item.evidence_ids).intersection(removed)
            ]
            payload[field].extend(item.model_dump(mode="json") for item in getattr(suggestion, field))
        return Finding.model_validate(payload)
