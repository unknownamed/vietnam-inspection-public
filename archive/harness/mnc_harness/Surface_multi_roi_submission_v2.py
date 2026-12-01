"""Surface-only confirmed multi-region flow using the unchanged whole-image engine."""
import hashlib
import json
from .product_submission_factory_v4 import project_path, read_pin, require

SELF = 'mnc_harness/Surface_multi_roi_submission_v2.py'
LAUNCHER = 'tools/run-Surface-multi-roi-product-v2.py'
PROFILE = 'profiles/reviewed-Surface-multi-roi-session-v2/run-owned-Surface-multi-roi-session-v2.py'
OWNER = 'profiles/reviewed-Surface-multi-roi-session-v2/ownership_v1.py'
GATE = 'mnc_harness/Surface_multi_roi_query_v1.py'
LINK = 'mnc_harness/roi_inspection_static/product-multi-roi-entry-v1.js'
CORE_FACTORY = 'mnc_harness/product_operator_ui_factory_v7.py'
CORE_FACTORY_SHA = 'beb944fbfa733c4a43162dc0da15c23c3baf189d86a08a4d8c56fbf232c01dee'
BUNDLE = ('mnc_harness/product_multi_roi_v1.py', 'mnc_harness/product_multi_roi_api_v5.py',
          'mnc_harness/roi_inspection_static/product-multi-roi-v5.js',
          'mnc_harness/roi_inspection_static/product-multi-roi-v2.css',
          'mnc_harness/roi_inspection_static/product-operator-roi-v1.js',
          'mnc_harness/roi_inspection_static/product-operator-roi-v1.css')
FLOW = (SELF, LAUNCHER, PROFILE, OWNER, GATE, LINK)


class FlowAuthority:
    def __init__(self, supplement, supplement_sha256, data_dir):
        p = project_path(supplement)
        self.supplement = {'path': str(p), 'sha256': supplement_sha256, 'bytes': p.stat().st_size}
        self.raw = read_pin(self.supplement); extra = json.loads(self.raw)
        self.ref = extra['operator_multi_roi_flow_registration']; self.reg_raw = read_pin(self.ref)
        self.data = r = json.loads(self.reg_raw)
        require(r.get('review_state') == 'Root_reviewed_Surface_multi_ROI_finite_flow_v1'
                and r.get('scope') == 'surface-native9' and r.get('port') == 8899,
                'multi_ROI_fixed_Surface_flow_registration')
        require(r.get('automatic_query') is False and r.get('independent_region_inference') is False
                and r.get('coverage') == 'whole_image_analysis_mapped', 'multi_ROI_original_whole_image_only')
        self.original_ref = r['original_operator_composition']; self.original_raw = read_pin(self.original_ref)
        original = json.loads(self.original_raw)
        require({k:v for k,v in extra.items() if k != 'operator_multi_roi_flow_registration'} == original,
                'multi_ROI_original_supplement_exact_plus_one_flow_ref')
        self.session_ref = r['original_session_registration']; self.session_raw = read_pin(self.session_ref)
        session = json.loads(self.session_raw)
        require(project_path(session['data_dir']) == project_path(data_dir) == project_path(r['data_dir'])
                and session['scope'] == 'surface-native9' and session['supplement'] == self.original_ref
                and session['base_freeze'] == extra['base_source_freeze']
                and session['query_registration'] == extra['functional_engine_registration'],
                'multi_ROI_same_original_store_engine_and_history')
        rows, flow = r['source_pins'], r['flow_source_pins']
        require(len(rows) == 6 and {p['path'] for p in rows} == set(BUNDLE), 'multi_ROI_exact_six_bundle_sources')
        require(len(flow) == 6 and {p['path'] for p in flow} == set(FLOW), 'multi_ROI_exact_six_flow_sources')
        self.rows = rows+flow
        operator = json.loads(read_pin(original['operator_ui_registration']))
        factory = [p for p in operator['source_pins'] if p['path'] == CORE_FACTORY]
        require(len(factory) == 1 and factory[0]['sha256'] == CORE_FACTORY_SHA, 'multi_ROI_preserved_operator_factory7')
        self.factory_pin = factory[0]
        self.budget_ref = r['finite_functional_budget']; self.budget_raw = read_pin(self.budget_ref)
        budget = json.loads(self.budget_raw)
        require(budget.get('review_state') == 'Root_reviewed_finite_Surface_multi_ROI_functional_budget_v1'
                and budget.get('scope') == 'surface-native9'
                and budget.get('purpose') == 'finite_Surface_fresh_photo_multi_ROI_one_whole_image_query_v1',
                'multi_ROI_new_explicit_finite_authority_required')
        require(type(budget.get('max_new_query_attempts')) is int and budget['max_new_query_attempts'] == 1
                and type(budget.get('max_new_backbone_forwards')) is int and budget['max_new_backbone_forwards'] == 9
                and type(budget.get('optimizer_updates')) is int and budget['optimizer_updates'] == 0
                and type(budget.get('REF_CAL_forward')) is int and budget['REF_CAL_forward'] == 0
                and budget.get('new_GT_scoring') is budget.get('new_policy_selection') is False
                and budget.get('no_automatic_retry') is True and budget.get('automatic_query') is False
                and budget.get('current_original_resource_admission_required') is True,
                'multi_ROI_one_attempt_native9_no_retry_or_training')
        require(budget.get('source_pins') == self.rows
                and budget.get('original_operator_composition') == self.original_ref
                and budget.get('original_base_freeze') == extra['base_source_freeze']
                and budget.get('historical_functional_engine_registration') == extra['functional_engine_registration']
                and budget.get('data_dir') == r['data_dir']
                and budget.get('photo_policy') == 'new_upload_no_retained_analysis'
                and budget.get('historical_budget_reset_or_expanded') is False,
                'multi_ROI_separate_budget_exact_sources_store_original_model')
        self.verify()

    def verify(self):
        require(read_pin(self.supplement) == self.raw and read_pin(self.ref) == self.reg_raw
                and read_pin(self.original_ref) == self.original_raw and read_pin(self.session_ref) == self.session_raw
                and read_pin(self.budget_ref) == self.budget_raw, 'multi_ROI_flow_metadata_unchanged')
        for row in (*self.rows, self.factory_pin): read_pin(row)


def create_app(data_dir, *, scope, base_freeze, supplement, supplement_sha256, session_id):
    require(scope == 'surface-native9', 'multi_ROI_Surface_flow_only')
    authority = FlowAuthority(supplement, supplement_sha256, data_dir)
    from .product_operator_ui_factory_v7 import create_app as original
    outer = original(data_dir, scope=scope, base_freeze=base_freeze, supplement=supplement,
                     supplement_sha256=supplement_sha256, session_id=session_id)
    from .product_submission_drain_v1 import SubmissionDrainASGI
    require(type(outer) is SubmissionDrainASGI and outer.product_scope == scope
            and outer.session_id == session_id and outer.queries_authorized is True, 'multi_ROI_original_counted_drain')
    inner = outer.app; original_verify = outer.validate_sources
    from .product_multi_roi_api_v5 import install_multi_roi
    install_multi_roi(inner, scope=scope, data_dir=project_path(data_dir), source_pins=authority.data['source_pins'])
    controller = inner.state.product_query_cancel_v1; original_controller_verify = controller.verify

    def verify():
        original_verify(); original_controller_verify(); authority.verify()
        inner.state.product_multi_roi_v1['verify']()

    from .Surface_multi_roi_query_v1 import install_finite_query
    install_finite_query(inner, budget_sha256=authority.budget_ref['sha256'], owner_session_id=session_id, verify=verify)
    controller.verify = verify; outer.validate_sources = verify
    scripts = [r for r in inner.routes if getattr(r, 'path', '') == '/surface-location-ui-v1.js'
               and getattr(r, 'methods', None) == {'GET'}]
    require(len(scripts) == 1, 'multi_ROI_original_manual_script')
    route = scripts[0]; previous = route.endpoint
    from fastapi.responses import Response

    @inner.get('/surface-location-ui-v1.js')
    def script():
        verify(); result = previous()
        require(result.status_code == 200 and isinstance(result.body, bytes), 'multi_ROI_original_script_response')
        row = next(p for p in authority.rows if p['path'] == LINK)
        addition = read_pin(row)
        headers = {k:v for k,v in result.headers.items() if k not in ('content-length', 'etag', 'content-md5')}
        headers['cache-control'] = 'no-store'
        return Response(result.body+b'\n'+addition, media_type='text/javascript', headers=headers)
    inner.router.routes.remove(route)
    inner.state.multi_roi_verify = verify
    inner.state.multi_roi_registration = authority.ref
    inner.state.multi_roi_cached_only = False
    verify()
    return outer
