"""Add opt-in translation to an existing journal; never attach v1 routes twice."""
from .manual_roi import ROIError
from .operator_store import image_identity
from .roi_alignment_proposal_v2 import alignment_backend_status, propose_roi_alignment
from .roi_reference_api_v1 import ReviewCAS
from .roi_reference_review_v1 import ROIReferenceReviewStore


def attach_translation_routes(app, *, validate_sources):
    journal = getattr(app.state, 'roi_reference_review', None)
    if type(journal) is not ROIReferenceReviewStore or journal.manual is not app.state.manual_roi:
        raise ROIError('roi_translation_existing_reference_journal_required')
    if any(getattr(route, 'path', '') == '/api/roi-reference-translation-capabilities-v2' for route in app.routes):
        raise ROIError('roi_translation_routes_already_attached')

    @app.get('/api/roi-reference-translation-capabilities-v2')
    def capabilities():
        validate_sources()
        return {'schema_version': 2, **alignment_backend_status(),
                'end_to_end_ROI_workflow_qualified': False}

    @app.post('/api/inspections/{inspection_id}/roi-reference-review/propose-translation-v2')
    def propose(inspection_id: str, payload: ReviewCAS):
        validate_sources()
        selected = journal.get(inspection_id)['review']['reference']
        if selected is None:
            raise ROIError('roi_reference_selection_required')
        reference = journal.reference(selected['reference_id'], selected['version'])
        manual = journal.manual
        path, _ = image_identity(manual.store, manual.store.get_inspection(inspection_id))
        value = propose_roi_alignment(journal.reference_photo(selected['reference_id'], selected['version']),
                                      path.read_bytes(), reference['regions'])
        validate_sources()
        workflow = journal.propose(inspection_id, regions=value['regions'], proposal=value['proposal'],
                                   **payload.model_dump())
        provider = getattr(app.state, 'roi_provider', None)
        state = manual.get(inspection_id) if provider is None else provider.get(inspection_id)
        if (state['inspection']['revision'] != workflow['inspection_revision']
                or state['roi']['roi_version'] != workflow['roi']['roi_version']
                or state['roi']['roi_sha256'] != workflow['roi']['roi_sha256']):
            raise ROIError('roi_reference_snapshot_changed')
        return {'workflow': workflow, 'inspection_state': state,
                'proposal_diagnostics': {key: value[key] for key in (
                    'state', 'diagnostics', 'automatic_confirmation', 'operator_confirmation_required',
                    'feature_alignment_implemented', 'translation_alignment_implemented',
                    'alignment_accuracy_measured')}}

    return journal
