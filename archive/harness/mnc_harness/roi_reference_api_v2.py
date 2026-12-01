"""Opt-in translation endpoint alongside unchanged v1 reference routes.

Call attach_reference_routes_v2(app) instead of the v1 attach function on a NEW
app instance. Existing /propose remains identity-only. A client explicitly posts
the same ReviewCAS body to /propose-translation-v2 to request the new adapter.
No model registration, execution authority or confirmation gate is changed.
"""
from .manual_roi import ROIError
from .operator_store import image_identity
from .roi_alignment_proposal_v2 import alignment_backend_status, propose_roi_alignment
from .roi_reference_api_v1 import ReviewCAS, attach_reference_routes


def attach_reference_routes_v2(app):
    journal = attach_reference_routes(app)
    manual = app.state.manual_roi

    @app.get('/api/roi-reference-translation-capabilities-v2')
    def capabilities():
        return {'schema_version': 2, **alignment_backend_status(),
                'end_to_end_ROI_workflow_qualified': False}

    @app.post('/api/inspections/{inspection_id}/roi-reference-review/propose-translation-v2')
    def propose(inspection_id: str, payload: ReviewCAS):
        selected = journal.get(inspection_id)['review']['reference']
        if selected is None:
            raise ROIError('roi_reference_selection_required')
        reference = journal.reference(selected['reference_id'], selected['version'])
        current = manual.store.get_inspection(inspection_id)
        path, _ = image_identity(manual.store, current)
        value = propose_roi_alignment(journal.reference_photo(selected['reference_id'], selected['version']),
                                      path.read_bytes(), reference['regions'])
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
