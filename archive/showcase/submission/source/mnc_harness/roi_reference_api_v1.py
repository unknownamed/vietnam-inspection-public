"""Attach reference-version/review REST routes to an existing manual ROI app.

This module does not replace analysis routes, register a model, fetch a supplied
URL or accept server file paths. New reference photos use the existing canonical
image upload route and are retained from a server-owned inspection record.
"""
from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import Path as RoutePath, Query
from fastapi.responses import Response
from pydantic import ConfigDict, Field, StrictInt

from .manual_roi import Contract, ManualROIStore, Region, ROIError
from .operator_store import image_identity
from .roi_alignment_proposal_v1 import alignment_backend_status, propose_roi_alignment
from .roi_reference_review_v1 import PhotoProvenance, ReferenceScope, ROIReferenceReviewStore


REFERENCE_REVIEW_OVERLAY = Path(__file__).parent / 'roi_inspection_static/reference-review-overlay-v1.js'
UUID_PATTERN = '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'


class StrictRequest(Contract):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False, str_strip_whitespace=True)


class Scope(ReferenceScope):
    model_config = StrictRequest.model_config


class Provenance(PhotoProvenance):
    model_config = StrictRequest.model_config


class ReferenceSave(StrictRequest):
    source_inspection_id: str = Field(pattern=UUID_PATTERN)
    expected_source_revision: StrictInt = Field(ge=1)
    scope: Scope
    regions: list[Region] = Field(min_length=1, max_length=32)
    provenance: Provenance
    name: str = Field(min_length=1, max_length=160)
    actor: str = Field(min_length=1, max_length=100)
    reference_id: str | None = Field(default=None, pattern=UUID_PATTERN)
    expected_latest_version: StrictInt = Field(default=0, ge=0)
    parent_version: StrictInt | None = Field(default=None, ge=1)


class ReviewCAS(StrictRequest):
    expected_revision: StrictInt = Field(ge=1)
    expected_roi_version: StrictInt = Field(ge=0)
    expected_review_revision: StrictInt = Field(ge=0)
    actor: str = Field(min_length=1, max_length=100)


class ReferenceSelect(ReviewCAS):
    reference_id: str = Field(pattern=UUID_PATTERN)
    version: StrictInt = Field(ge=1)


class PhotoEdit(ReviewCAS):
    regions: list[Region] = Field(max_length=32)


def attach_reference_routes(app):
    """Return the attached journal. Existing inference authority is unchanged.

    Mutations return both workflow state and the existing app's inspection state
    so the frontend can adopt the actual native ROI/inspection revisions.
    """
    manual = getattr(app.state, 'manual_roi', None)
    if type(manual) is not ManualROIStore:
        raise ROIError('roi_reference_existing_manual_app_required')
    if getattr(app.state, 'roi_reference_review', None) is not None:
        raise ROIError('roi_reference_routes_already_attached')
    journal = ROIReferenceReviewStore(manual)
    app.state.roi_reference_review = journal

    def snapshot(inspection_id, workflow=None):
        workflow = journal.get(inspection_id) if workflow is None else workflow
        provider = getattr(app.state, 'roi_provider', None)
        state = manual.get(inspection_id) if provider is None else provider.get(inspection_id)
        if (state['inspection']['revision'] != workflow['inspection_revision']
                or state['roi']['roi_version'] != workflow['roi']['roi_version']
                or state['roi']['roi_sha256'] != workflow['roi']['roi_sha256']):
            raise ROIError('roi_reference_snapshot_changed')
        return {'workflow': workflow, 'inspection_state': state}

    @app.get('/api/roi-reference-capabilities')
    def capabilities():
        return {'schema_version': 1, 'reference_versions': True, 'photo_specific_review': True,
                'manual_confirmation_required': True, 'automatic_confirmation': False,
                'nonidentity_alignment': alignment_backend_status(),
                'changes_existing_analysis_route': False,
                'model_execution_implemented_by_these_routes': False,
                'end_to_end_ROI_workflow_qualified': False}

    @app.get('/api/roi-references')
    def references(customer: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
                   product: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
                   view: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
                   offset: Annotated[int, Query(ge=0)] = 0,
                   limit: Annotated[int, Query(ge=1, le=200)] = 100):
        filters = {k: v for k, v in {'customer': customer, 'product': product, 'view': view}.items() if v is not None}
        values = [r for r in journal.references() if all(r['scope'][k] == v for k, v in filters.items())]
        return {'items': values[offset:offset + limit], 'total': len(values), 'offset': offset, 'limit': limit}

    @app.post('/api/roi-references', status_code=201)
    def save_reference(payload: ReferenceSave):
        return journal.save_reference(**payload.model_dump())

    @app.get('/api/roi-references/{reference_id}/{version}')
    def reference(reference_id: str, version: Annotated[int, RoutePath(ge=1)]):
        return journal.reference(reference_id, version)

    @app.get('/api/roi-references/{reference_id}/{version}/photo')
    def reference_photo(reference_id: str, version: Annotated[int, RoutePath(ge=1)]):
        value = journal.reference(reference_id, version)
        return Response(journal.reference_photo(reference_id, version), media_type='image/png',
                        headers={'ETag': '"' + value['photo']['image_sha256'] + '"', 'Cache-Control': 'no-store'})

    @app.get('/api/inspections/{inspection_id}/roi-reference-review')
    def review_state(inspection_id: str):
        return snapshot(inspection_id)

    @app.get('/api/inspections/{inspection_id}/roi-reference-review/history')
    def review_history(inspection_id: str):
        return {'items': journal.history(inspection_id)}

    @app.post('/api/inspections/{inspection_id}/roi-reference-review/select')
    def select_reference(inspection_id: str, payload: ReferenceSelect):
        return snapshot(inspection_id, journal.select(inspection_id, **payload.model_dump()))

    @app.post('/api/inspections/{inspection_id}/roi-reference-review/propose')
    def propose(inspection_id: str, payload: ReviewCAS):
        state = journal.get(inspection_id)
        selected = state['review']['reference']
        if selected is None:
            raise ROIError('roi_reference_selection_required')
        reference = journal.reference(selected['reference_id'], selected['version'])
        current = manual.store.get_inspection(inspection_id)
        path, _identity = image_identity(manual.store, current)
        value = propose_roi_alignment(journal.reference_photo(selected['reference_id'], selected['version']),
                                      path.read_bytes(), reference['regions'])
        workflow = journal.propose(inspection_id, regions=value['regions'], proposal=value['proposal'],
                                   **payload.model_dump())
        return {**snapshot(inspection_id, workflow), 'proposal_diagnostics': {
            key: value[key] for key in ('state', 'diagnostics', 'automatic_confirmation',
                                       'operator_confirmation_required', 'feature_alignment_implemented',
                                       'alignment_accuracy_measured')}}

    @app.put('/api/inspections/{inspection_id}/roi-reference-review/edit')
    def edit(inspection_id: str, payload: PhotoEdit):
        return snapshot(inspection_id, journal.edit(inspection_id, **payload.model_dump()))

    @app.post('/api/inspections/{inspection_id}/roi-reference-review/confirm')
    def confirm(inspection_id: str, payload: ReviewCAS):
        return snapshot(inspection_id, journal.confirm(inspection_id, **payload.model_dump()))

    return journal
