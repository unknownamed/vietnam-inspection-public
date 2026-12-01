# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""CPU-only cached Team semantic mapping; never attaches or signals the warm worker."""
import json
from uuid import UUID

from .team_amf_anmf_contract_v4 import ROOT, Registration, path, read, require

SELF = 'mnc_harness/Team_multi_roi_submission_v10.py'
LAUNCHER = 'tools/run-Team-named-ROI-operator-v33.py'
PROFILE = 'profiles/reviewed-Team-named-ROI-local-session-v33/run-owned-Team-named-ROI-local-session-v33.py'
OWNER = 'profiles/reviewed-Team-warm-multi-roi-session-v1/ownership_v1.py'
ORIGINAL = '<HOST_PRIVATE_METADATA>'
API = 'mnc_harness/team_amf_anmf_api_v15.py'
ENGINE = 'mnc_harness/team_amf_anmf_engine_v15.py'
RESTORATION_NAMESPACE = 'qa-output/team-component-type-functional15-v1'
BUNDLE = ('mnc_harness/product_multi_roi_v1.py', 'mnc_harness/product_multi_roi_api_team_v1.py',
          'mnc_harness/roi_inspection_static/team-multi-roi-v1.js',
          'mnc_harness/roi_inspection_static/product-multi-roi-v2.css',
          'mnc_harness/roi_inspection_static/product-operator-roi-v1.js',
          'mnc_harness/roi_inspection_static/product-operator-roi-v1.css')


class CachedAuthority:
    def __init__(self, registration):
        self.ref = registration; self.raw = read(registration); r = self.data = json.loads(self.raw)
        require(r.get('review_state') == 'Root_reviewed_Team_warm_multi_ROI_cached_v10'
                and r.get('scope') == 'team-amf-anmf' and r.get('port') == 8908,
                'Team_multi_ROI_cached_fixed_scope')
        require(type(r.get('new_model_calls_allowed')) is int and r['new_model_calls_allowed'] == 0
                and r.get('automatic_query') is False and r.get('independent_region_inference') is False
                and r.get('resident_service_signals_allowed') is False
                and r.get('coverage') == 'whole_image_analysis_mapped', 'Team_multi_ROI_no_model_or_borrowed_control')
        self.original_ref = r['source_registration']
        require(path(self.original_ref['path']) == ROOT/ORIGINAL,
                'Team_multi_ROI_original_Team15_registration_fixed_namespace')
        self.original = Registration(self.original_ref)
        for key, name in (('original_api_source',API),('original_engine_source',ENGINE)):
            approved = r[key]; read(approved)
            members = [p for p in self.original.data['source_pins'] if path(p['path']) == ROOT/name]
            require(path(approved['path']) == ROOT/name and len(members) == 1 and members[0] == approved,
                    'Team_multi_ROI_exact_API15_engine15_source_graph')
        self.store = path(r['data_dir'])
        require(self.store.parent == ROOT/'runtime/team-AMF-ANMF-public-demo-v3'
                and str(UUID(self.store.name)) == self.store.name, 'Team_multi_ROI_original_store_namespace')
        self.marker_ref = r['store_marker']; self.marker_raw = read(self.marker_ref)
        require(path(self.marker_ref['path']) == self.store/'team-warm-service-identity-v3.json'
                and json.loads(self.marker_raw) == {'schema':'team_warm_service_store_v3',
                    'source_registration':self.original_ref,'private_history_imported':False},
                'Team_multi_ROI_original_marker_registration_not_replaced')
        self.history_ref = r['original_restoration_qualification']; self.history_raw = read(self.history_ref)
        require(path(self.history_ref['path']).parent == ROOT/RESTORATION_NAMESPACE,
                'Team_multi_ROI_exact_Team15_restoration_namespace_not_history_copy')
        restored = json.loads(self.history_raw); self.ready_ref = r['original_API_ready']; self.ready_raw = read(self.ready_ref)
        ready = json.loads(self.ready_raw)
        self.worker_ref = restored['status']['ready']; self.worker_raw = read(self.worker_ref)
        worker = json.loads(self.worker_raw)
        warm_owner = r['existing_warm_owner_session_id']
        require(str(UUID(warm_owner)) == warm_owner,'Team_multi_ROI_canonical_original_owner')
        require(restored.get('state') == 'actual_owned15_preload1_ready_before_bounded_query1'
                and self.original_ref == worker['registration']
                and restored['owner'] == ready['session_id'] == worker['owner_session_id'] == warm_owner
                and restored['store'] == self.store.name
                and path(ready['store']) == self.store and ready['listener']['is_in_our_private_Job'] is True
                and path(self.ready_ref['path']) == ROOT/'qa-output/team-AMF-ANMF-owned-session-v3'/warm_owner/'ready.json'
                and path(self.worker_ref['path']) == ROOT/'runtime/team-AMF-ANMF-warm-workers-v3'/warm_owner/'ready.json'
                and ready['model_ready']['ready'] == dict(self.worker_ref, path=str(path(self.worker_ref['path']))) and ready['model_ready']['model_ready'] is True
                and worker['state'] == 'warm_model_and_head_loaded_quiescent' and worker['model_loaded'] is True
                and worker['source_post_verified'] is True
                and worker.get('type_head_load_count') == 1
                and worker.get('type_component_attempts') == worker.get('type_component_completed') == worker.get('type_requests_completed') == 0
                and restored['status']['loaded']['model_bundle_load_count'] == worker['model_bundle_load_count'] == worker['backbone_load_count'] == worker['head_load_count'] == 1
                and ready['model_ready']['loaded']['model_bundle_load_count'] == ready['model_ready']['loaded']['backbone_load_count'] == ready['model_ready']['loaded']['head_load_count'] == 1
                and restored['new_model_queries'] == ready['model_forwards_by_parent'] == worker['forward_attempts'] == worker['forward_completed'] == 0
                and restored['new_optimizer_CAL_GT_quantization'] == 0,
                'Team_multi_ROI_actual_fresh_restoration_not_prior_query_or_R1_qualification')
        rows, bridges = r['source_pins'], r['bridge_source_pins']
        require(len(rows) == 6 and {p['path'] for p in rows} == set(BUNDLE), 'Team_multi_ROI_exact_six_bundle_sources')
        require(len(bridges) == 4 and {p['path'] for p in bridges} == {SELF, LAUNCHER, PROFILE, OWNER},
                'Team_multi_ROI_exact_four_entry_sources')
        self.rows = rows+bridges; self.verify()

    def verify(self):
        require(read(self.ref) == self.raw and read(self.marker_ref) == self.marker_raw
                and read(self.history_ref) == self.history_raw and read(self.ready_ref) == self.ready_raw
                and read(self.worker_ref) == self.worker_raw,
                'Team_multi_ROI_optional_registration_and_marker_unchanged')
        self.original.verify()
        for row in self.rows: read(row)


class CachedTeamASGI:
    """Original Team outer drain counts cached sidecar requests; query routes denied."""
    def __init__(self, original, verify):
        self.original = original; self.app = original.app; self.verify = verify
        self.control = original.control; self.session_id = original.session_id

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.original(scope, receive, send)
        self.verify(); route = scope.get('path', ''); method = scope.get('method', '')
        sidecar = route.startswith(('/api/operator-multi-roi/', '/operator-multi-roi/'))
        # Cached adapter cannot upload/edit original inputs, query, preload or retire.
        # In particular this cached layer cannot signal the separate 8903 worker.
        if route.startswith(('/_TeamWarmSession/', '/api/product-query/')) or (
            method not in ('GET', 'HEAD') and not sidecar and route != self.control):
            return await self.original.reply(send, 423, {'code':'Team_multi_ROI_cached_mapping_only'})
        if sidecar:
            return await self.original._shield_team(scope, receive, send)
        return await self.original(scope, receive, send)


def create_app(*, registration, session_id):
    authority = CachedAuthority(registration)
    require(str(UUID(session_id)) == session_id
            and session_id != authority.data['existing_warm_owner_session_id'],
            'Team_multi_ROI_new_CPU_owner_never_existing_warm_owner')
    from .team_amf_anmf_api_v15 import create_app as original
    outer = original(authority.store, registration=authority.original_ref, session_id=session_id)
    from .team_amf_anmf_session_v3 import TeamDrainASGI
    require(type(outer) is TeamDrainASGI and outer.session_id == session_id, 'Team_multi_ROI_original_outer_drain')
    inner = outer.app; engine = inner.state.team_product_engine; controller = inner.state.team_product_controller
    require(engine.source_pin == authority.original_ref, 'Team_multi_ROI_same_exact_retained_verifier')

    def dormant():
        require(engine.warm.owner == session_id and engine.warm.job is None and engine.warm.monitor is None
                and engine.warm.phase == 'not_preloaded' and engine.warm.preload_attempted is False
                and controller.current is None, 'Team_multi_ROI_CPU_only_no_resident_manager_or_query')
    dormant()

    def forbidden(*_args, **_kwargs):
        raise ValueError('Team_multi_ROI_cached_no_query_preload_run_or_retirement')
    # Instance-only defense. Original frozen classes/worker service are untouched.
    controller.begin = forbidden; controller.execute = forbidden; engine.assess = forbidden
    engine.warm.preload = forbidden; engine.warm.run = forbidden; engine.warm.retire = forbidden
    from .product_multi_roi_api_team_v1 import install_multi_roi
    install_multi_roi(inner, scope='team-amf-anmf', data_dir=authority.store, source_pins=authority.data['source_pins'])
    previous = outer.validate_sources

    def verify():
        previous(); authority.verify(); dormant(); inner.state.product_multi_roi_v1['verify']()
    outer.validate_sources = verify
    inner.state.multi_roi_verify = verify; inner.state.multi_roi_registration = registration
    roots = [r for r in inner.routes if getattr(r, 'path', '') == '/' and getattr(r, 'methods', None) == {'GET'}]
    require(len(roots) == 1, 'Team_multi_ROI_original_root_route')
    inner.router.routes.remove(roots[0])
    from fastapi.responses import HTMLResponse
    from .company_branding_v3 import brand_html

    @inner.get('/')
    def landing():
        verify()
        with inner.state.team_product_journal.store._connection() as c:
            rows = c.execute('SELECT id FROM inspections ORDER BY rowid DESC LIMIT 100').fetchall()
        history = {'rows': [{'inspection_id': row[0]} for row in rows]}
        links = ''.join('<p><a href="/operator-multi-roi/'+str(UUID(row['inspection_id']))+'">'
                        '저장 사진 '+str(n)+' · Ảnh đã lưu '+str(n)+'</a></p>'
                        for n, row in enumerate(history['rows'], 1))
        return HTMLResponse(brand_html('<!doctype html><html lang="ko"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width"><title>M&C · 부위 검토</title>'
            '<style>body{font:17px system-ui;color:#231f20;margin:32px}main{max-width:760px;margin:auto}'
            'a{display:block;padding:16px;border:1px solid #b94014;border-radius:6px;color:#96330f}p{line-height:1.7}</style>'
            '<main><h1>저장 사진의 부위 검토 / Duyệt vùng ảnh đã lưu</h1>'
            '<p>전체사진 분석의 표시 영역을 부위별로 확인합니다. 새 검사를 실행하지 않습니다.<br>'
            'Duyệt vùng hiển thị từ phân tích toàn ảnh đã lưu. Không chạy kiểm tra mới.</p>'+links+'</main></html>'),
            headers={'Cache-Control':'no-store'})
    verify()
    return CachedTeamASGI(outer, verify)
