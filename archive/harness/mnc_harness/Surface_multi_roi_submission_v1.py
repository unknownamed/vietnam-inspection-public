"""Surface-only cached whole-image mapping entry; original authority is unchanged."""
from pathlib import Path
from uuid import UUID
import json

from .product_submission_factory_v4 import ROOT, project_path, read_pin, require

SELF = 'mnc_harness/Surface_multi_roi_submission_v1.py'
LAUNCHER = 'tools/run-Surface-multi-roi-product-v1.py'
PROFILE = 'profiles/reviewed-Surface-multi-roi-session-v1/run-owned-Surface-multi-roi-session-v1.py'
OWNER = 'profiles/reviewed-Surface-multi-roi-session-v1/ownership_v1.py'
CORE_FACTORY = 'mnc_harness/product_operator_ui_factory_v7.py'
CORE_FACTORY_SHA = 'beb944fbfa733c4a43162dc0da15c23c3baf189d86a08a4d8c56fbf232c01dee'
BUNDLE = ('mnc_harness/product_multi_roi_v1.py', 'mnc_harness/product_multi_roi_api_v4.py',
          'mnc_harness/roi_inspection_static/product-multi-roi-v4.js',
          'mnc_harness/roi_inspection_static/product-multi-roi-v1.css',
          'mnc_harness/roi_inspection_static/product-operator-roi-v1.js',
          'mnc_harness/roi_inspection_static/product-operator-roi-v1.css')


class MappingAuthority:
    def __init__(self, supplement, supplement_sha256, data_dir):
        path = project_path(supplement)
        self.supplement = {'path': str(path), 'sha256': supplement_sha256, 'bytes': path.stat().st_size}
        self.raw = read_pin(self.supplement); extra = json.loads(self.raw)
        self.ref = extra['operator_multi_roi_registration']; self.reg_raw = read_pin(self.ref)
        self.data = r = json.loads(self.reg_raw)
        require(r.get('review_state') == 'Root_reviewed_Surface_multi_ROI_cached_mapping_v1'
                and r.get('scope') == 'surface-native9' and r.get('port') == 8898,
                'multi_ROI_fixed_Surface_mapping_registration')
        require(r.get('new_model_calls_allowed') == 0 and type(r.get('new_model_calls_allowed')) is int
                and r.get('automatic_query') is False and r.get('independent_region_inference') is False
                and r.get('coverage') == 'whole_image_analysis_mapped', 'multi_ROI_cached_only')
        self.original_ref = r['original_operator_composition']; self.original_raw = read_pin(self.original_ref)
        original = json.loads(self.original_raw)
        require({k:v for k,v in extra.items() if k != 'operator_multi_roi_registration'} == original,
                'multi_ROI_original_supplement_exact_plus_one_ref')
        self.session_ref = r['original_session_registration']; self.session_raw = read_pin(self.session_ref)
        old_session = json.loads(self.session_raw)
        require(project_path(old_session['data_dir']) == project_path(data_dir) == project_path(r['data_dir'])
                and old_session['scope'] == 'surface-native9'
                and old_session['supplement'] == self.original_ref
                and old_session['base_freeze'] == extra['base_source_freeze']
                and old_session['query_registration'] == extra['functional_engine_registration'],
                'multi_ROI_same_retained_original_store_and_engine')
        require(r['original_base_freeze'] == extra['base_source_freeze']
                and r['functional_engine_registration'] == extra['functional_engine_registration'],
                'multi_ROI_no_model_authority_change')
        require(str(UUID(r['pilot_photo_id'])) == r['pilot_photo_id']
                and str(UUID(r['pilot_assessment_id'])) == r['pilot_assessment_id'], 'multi_ROI_pinned_pilot_UUIDs')
        rows = r['source_pins']; bridges = r['bridge_source_pins']
        require(len(rows) == 6 and {p['path'] for p in rows} == set(BUNDLE), 'multi_ROI_exact_six_pins')
        require(len(bridges) == 4 and {p['path'] for p in bridges} == {SELF, LAUNCHER, PROFILE, OWNER},
                'multi_ROI_exact_four_bridge_pins')
        self.rows = rows+bridges
        # The original operator factory is already required by its old ten-pin registration.
        operator = json.loads(read_pin(original['operator_ui_registration']))
        factory = [p for p in operator['source_pins'] if p['path'] == CORE_FACTORY]
        require(len(factory) == 1 and factory[0]['sha256'] == CORE_FACTORY_SHA, 'multi_ROI_original_operator_factory')
        self.factory_pin = factory[0]; self.verify()

    def verify(self):
        require(read_pin(self.supplement) == self.raw and read_pin(self.ref) == self.reg_raw
                and read_pin(self.original_ref) == self.original_raw
                and read_pin(self.session_ref) == self.session_raw, 'multi_ROI_registration_unchanged')
        for row in (*self.rows, self.factory_pin): read_pin(row)


def create_app(data_dir, *, scope, base_freeze, supplement, supplement_sha256, session_id):
    require(scope == 'surface-native9', 'multi_ROI_Surface_only')
    authority = MappingAuthority(supplement, supplement_sha256, data_dir)
    from .product_operator_ui_factory_v7 import create_app as original
    outer = original(data_dir, scope=scope, base_freeze=base_freeze, supplement=supplement,
                     supplement_sha256=supplement_sha256, session_id=session_id)
    from .product_submission_drain_v1 import SubmissionDrainASGI
    require(type(outer) is SubmissionDrainASGI and outer.product_scope == scope
            and outer.session_id == session_id, 'multi_ROI_original_outer')
    inner = outer.app; original_verify = outer.validate_sources
    from .product_multi_roi_api_v4 import install_multi_roi
    install_multi_roi(inner, scope=scope, data_dir=project_path(data_dir), source_pins=authority.data['source_pins'])

    def verify():
        original_verify(); authority.verify()
        inner.state.product_multi_roi_v1['verify']()

    outer.validate_sources = verify
    # Restrict existing begin/analyze routes with the original reviewed drain's switch.
    # Historical functional budget/engine registration remain untouched evidence.
    outer.queries_authorized = False
    inner.state.multi_roi_verify = verify
    inner.state.multi_roi_registration = authority.ref
    inner.state.multi_roi_cached_only = True
    photo = authority.data['pilot_photo_id']
    originals = [route for route in inner.routes if getattr(route, 'path', '') == '/'
                 and getattr(route, 'methods', None) == {'GET'}]
    require(len(originals) == 1, 'multi_ROI_original_root_route')
    inner.router.routes.remove(originals[0])
    from fastapi.responses import HTMLResponse

    @inner.get('/')
    def landing():
        verify()
        return HTMLResponse('<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width"><title>M&C · 부위 검토</title>'
            '<style>body{font:17px system-ui;margin:32px;color:#231f20}main{max-width:760px;margin:auto}'
            'a{display:block;padding:18px;border:1px solid #b94014;border-radius:6px;color:#96330f;line-height:1.7}'
            'p{line-height:1.8}</style></head><body><main><h1>저장 사진의 부위 검토 / Duyệt vùng ảnh đã lưu</h1>'
            '<p>전체사진의 저장 분석을 부위별로 표시합니다. 이 입구에서는 새 검사를 시작하지 않습니다.<br>'
            'Hiển thị phân tích toàn ảnh đã lưu theo từng vùng. Điểm vào này không chạy kiểm tra mới.</p>'
            '<a href="/operator-multi-roi/'+photo+'">복수 부위 화면 열기 / Mở màn hình nhiều vùng</a>'
            '</main></body></html>', headers={'Cache-Control': 'no-store'})
    verify()
    return outer
