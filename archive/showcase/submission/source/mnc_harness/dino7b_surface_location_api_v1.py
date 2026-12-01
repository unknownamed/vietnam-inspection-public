"""Surface development-only ROI/reference/history UI; explicit native9 query."""
from pathlib import Path
import base64
import hashlib
import json
from html import escape
from typing import Literal

from fastapi import HTTPException
from fastapi.responses import HTMLResponse, Response

from .casting_head512_image_api_v12 import CastingImageJournal, AssessmentCAS, ImageOperatorReview
from .company_branding_v3 import brand_html
from .dino7b_surface_location_contract_v1 import (
    ROOT, BEST, CUT, PRODUCT, canonical, digest, read_pin, require, require_native_request,
)
from .manual_roi_api import create_app as manual_app, ASSETS
from .roi_reference_api_v1 import attach_reference_routes

SCRIPT = 'mnc_harness/roi_inspection_static/dino7b_surface_location_overlay_v1.js'
BINDING_SCRIPT = 'mnc_harness/roi_inspection_static/casting-assessment-binding-v14.js'
HISTORY_SCRIPT = 'mnc_harness/roi_inspection_static/casting-head-history-language-v11.js'
REQUIRED = {BEST, SCRIPT, BINDING_SCRIPT, HISTORY_SCRIPT,
    'mnc_harness/dino7b_surface_location_contract_v1.py',
    'mnc_harness/dino7b_surface_location_engine_v1.py',
    'mnc_harness/dino7b_surface_location_api_v1.py',
    'tools/run-dino7b_surface_location_api_v1.py',
    'mnc_harness/dino_surface_geometry_v1.py', 'mnc_harness/casting_head512_image_api_v12.py',
    'mnc_harness/manual_roi.py', 'mnc_harness/manual_roi_api.py', 'mnc_harness/operator_api.py',
    'mnc_harness/operator_store.py', 'mnc_harness/storage.py', 'mnc_harness/catalog.py',
    'mnc_harness/roi_reference_api_v1.py', 'mnc_harness/roi_reference_review_v1.py',
    'mnc_harness/roi_inspection_provider.py', 'mnc_harness/company_branding_v3.py',
    'mnc_harness/manual_roi_static/index.html', 'mnc_harness/manual_roi_static/manual-roi.js',
    'mnc_harness/manual_roi_static/manual-roi.css', 'mnc_harness/static/styles.css',
    'mnc_harness/roi_inspection_static/reference-review-overlay-v1.js'}


# Imported journal/ROI/branding dependencies remain exact bytes in this profile.
REQUIRED |= {'mnc_harness/__init__.py', 'mnc_harness/contracts.py',
    'mnc_harness/dfine_operator_contract.py', 'mnc_harness/model_port.py',
    'mnc_harness/knowledge.py', 'mnc_harness/reports.py',
    'mnc_harness/roi_alignment_proposal_v1.py',
    'mnc_harness/casting_head512_cal128_profile_v1.py',
    'mnc_harness/company_branding_v1.py', 'mnc_harness/company_branding_v2.py',
    'mnc_harness/branding_static/mnc-electronics-logo.png',
    'mnc_harness/branding_static/SOURCE.json', 'configs/knowledge/manifest.json',
    'configs/knowledge/sources/twi-weld-cleaning.json',
    'configs/knowledge/sources/worldautosteel-cutting.json',
    'configs/knowledge/sources/worldautosteel-tooling.json'}


class SurfaceLocationJournal(CastingImageJournal):
    """Reuse append-only assessment/CAS/confirmation history in a separate DB.

    The legacy adjunct table names stay internal; no Casting store is opened.
    Model boxes never become operator-created observations or defect types.
    """
    def binding(self, inspection_id, payload):
        bound = self.reviews.execution_binding(inspection_id, model=self.engine.recipe.binding,
            expected_revision=payload.expected_revision, expected_roi_version=payload.expected_roi_version,
            expected_review_revision=payload.expected_review_revision)
        require_native_request(bound['request'], self.engine.recipe.binding)
        return bound

    def validate_result(self, result, request):
        require(type(result) is dict and result['role'] == 'SURFACE_NATIVE9_LOCATION_ASSESSMENT'
                and result['request_sha256'] == digest(request) and result['image'] == request['image']
                and result['model_binding'] == self.engine.recipe.binding.model_dump()
                and result['roi_version'] == request['roi_version'] and result['roi_sha256'] == request['roi_sha256'],
                'actual_surface_result_request')
        self.engine.verify_result(result, request, self.store.image_path(request['inspection_id']))
        return result['image_assessment']

    def public(self, value):
        from copy import deepcopy
        value = deepcopy(value)
        if value['record'] is not None:
            value['record']['result'] = self.engine.public_result(value['record']['result'])
        return value


def render_surface_report(value, image, lang):
    require(lang in ('ko', 'vi'), 'report_language')
    ko = lang == 'ko'
    record = value['record']
    result, request = record['result'], record['request']
    assessment = result['image_assessment']
    confirmation = record['reference_binding']['confirmation']
    e = lambda value: escape(str(value))
    title = '부품 검사 보고서' if ko else 'Báo cáo kiểm tra chi tiết'
    state = ('현재 검사' if value['current'] else '과거 검사 기록 · 현재 판정에 사용하지 않음') if ko else (
        'Kết quả hiện tại' if value['current'] else 'Hồ sơ trước · Không dùng cho đánh giá hiện tại')
    decision = ('불량 의심' if assessment['is_defect'] else '정상 기준 범위') if ko else (
        'Nghi ngờ lỗi' if assessment['is_defect'] else 'Trong ngưỡng bình thường')
    reference = confirmation['reference']
    rectangles = ''.join(f'<rect class="location" x="{r["bbox"][0]}" y="{r["bbox"][1]}" '
        f'width="{r["bbox"][2]-r["bbox"][0]}" height="{r["bbox"][3]-r["bbox"][1]}"/>' for r in result['locations'])
    roi = ''.join('<rect class="roi" x="{x}" y="{y}" width="{width}" height="{height}"/>'.format(**r)
                  for r in request['regions'])
    scope = ('Surface 공개 개발 DEV32 · TP3/FN9/FP0/TN20 · 원 GT 위치 2/20 · 예측 박스 3 · 박스 정밀도 2/3. 현장 성능은 검증하지 않았습니다.' if ko else
        'Surface công khai, DEV32 · TP3/FN9/FP0/TN20 · Định vị GT gốc 2/20 · 3 hộp dự đoán · Độ chính xác hộp 2/3. Chưa xác minh tại nhà máy.')
    review = value.get('operator_review')
    labels = {'pending': '검토 대기', 'ok': '양품', 'ng': '불량'} if ko else {'pending': 'Chờ đánh giá', 'ok': 'Đạt', 'ng': 'Lỗi'}
    operator = labels[review['decision']] if review else labels['pending']
    note = '<p>'+e(review['note'])+'</p>' if review and review['note'] else ''
    reviewer = '<p>'+e(review['reviewer'])+'</p>' if review else ''
    photo = base64.b64encode(image).decode('ascii')
    html = f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{title}</title><style>
body{{font:14px system-ui;color:#231F20;margin:0;background:white}}main{{max-width:960px;margin:auto;padding:32px}}header{{border-top:4px solid #E35929;padding-top:18px}}section{{margin-top:24px;border-top:1px solid #E6E1DE;padding-top:16px}}.photo{{position:relative}}.photo img{{width:100%;display:block}}.photo svg{{position:absolute;inset:0;width:100%;height:100%}}rect{{fill:none;stroke-width:4}}.roi{{stroke:#176da6;stroke-dasharray:12 8}}.location{{stroke:#bd3636}}p{{overflow-wrap:anywhere}}</style></head><body><main>
<header><p class="brand">{'품질검사' if ko else 'KIỂM TRA CHẤT LƯỢNG'}</p><h1>{title}</h1><p>{e(state)}</p></header>
<section><h2>{'이미지 판정' if ko else 'Đánh giá ảnh'}</h2><p>{e(decision)}</p><p>logit {assessment['logit']:.6f} / {'기준' if ko else 'Ngưỡng'} {CUT:.6f}</p><p>{'점수는 불량 확률이 아닙니다.' if ko else 'Điểm không phải xác suất lỗi.'}</p></section>
<section><h2>{'검사 영역·의심 위치' if ko else 'ROI và vị trí nghi ngờ'}</h2><p>{'파란 점선: 확정 검사 영역 · 빨간 실선: 의심 위치' if ko else 'Nét đứt xanh: ROI đã xác nhận · Nét đỏ: vị trí nghi ngờ'}</p><div class="photo"><img alt="{'검사 사진' if ko else 'Ảnh kiểm tra'}" src="data:image/png;base64,{photo}"><svg viewBox="0 0 2448 2048" aria-hidden="true">{roi}{rectangles}</svg></div></section>
<section><h2>{'작업자 판정' if ko else 'Đánh giá của người vận hành'}</h2><p>{e(operator)}</p>{reviewer}{note}</section>
<section><h2>{'실행 근거' if ko else 'Nguồn thực thi'}</h2><p>{e(scope)}</p><p>{'원본 2448×2048 · 전체화면 ROI · native1024 타일 9개' if ko else 'Ảnh gốc 2448×2048 · ROI toàn ảnh · 9 ô native1024'}</p><p>ROI v{request['roi_version']} · {e(reference['reference_id'])} / v{reference['version']}</p><p>{e(confirmation['confirmed_by'])} · {e(confirmation['confirmed_at'])}</p><p>{e(record['assessment_id'])}</p><p>SHA {e(result['execution_receipt_sha256'])}</p></section>
</main></body></html>'''
    return brand_html(html)


def create_app(data_dir, *, source_freeze, engine_factory=None, allow_test_fixtures=False):
    if not allow_test_fixtures:
        namespace = (ROOT/'runtime/dino7b-surface-location-api-v1').resolve()
        target = Path(data_dir).resolve()
        require(target == namespace or target.is_relative_to(namespace), 'independent_Surface_store_required')
    raw = read_pin(source_freeze)
    frozen_sha = hashlib.sha256(raw).hexdigest()
    freeze = json.loads(raw)
    require(freeze['review_state'] == 'Root_reviewed_frozen', 'Root_reviewed_source_freeze_required')
    pins = {p['path']: p for p in freeze['source_pins']}
    require(REQUIRED <= set(pins), 'API_and_display_source_pins_required')
    def sources():
        require(hashlib.sha256(read_pin(source_freeze)).hexdigest() == frozen_sha, 'source_freeze_changed')
        for name in REQUIRED:
            require(len(read_pin(name, pins[name]['sha256'])) == pins[name]['bytes'], 'source_pin_size')
    sources()
    app = manual_app(data_dir)
    reviews = attach_reference_routes(app)
    if engine_factory is None:
        from .dino7b_surface_location_engine_v1 import SurfaceLocationEngine
        engine_factory = SurfaceLocationEngine
    else:
        require(allow_test_fixtures, 'explicit_test_fixture_only')
    engine = engine_factory(reviews, source_freeze, catalog_sha256=pins['mnc_harness/catalog.py']['sha256'])
    def all_sources():
        sources()
        engine.verify_sources()
    all_sources()
    journal = SurfaceLocationJournal(app.state.manual_roi, reviews, engine, all_sources)
    app.state.surface_location_journal = journal
    app.state.surface_location_engine = engine
    store = app.state.store
    old_config = next(r.endpoint for r in app.routes if getattr(r, 'path', '') == '/api/config')
    remove = {'/', '/api/config', '/api/inspections/{inspection_id}/analyze', '/api/inspections/{inspection_id}/report'}
    app.router.routes[:] = [r for r in app.routes if getattr(r, 'path', '') not in remove]

    @app.get('/api/config')
    def config():
        value = old_config()
        value['surface_location_profile'] = {'model_binding': engine.recipe.binding.model_dump(),
            'native_size': [2448, 2048], 'fullframe_only': True, 'native_tiles': 9, 'patch_grid': [64, 64],
            'test_fixture': allow_test_fixtures, 'factory_qualified': False, 'defect_type': None, 'confidence': None}
        return value

    @app.post('/api/inspections/{inspection_id}/analyze')
    def old_analyze(inspection_id: str):
        raise HTTPException(423, {'code': 'surface_location_explicit_profile_route_required'})

    @app.post('/api/inspections/{inspection_id}/surface-location-analyze')
    def analyze(inspection_id: str, payload: AssessmentCAS):
        return journal.public(journal.assess(inspection_id, payload))

    @app.get('/api/inspections/{inspection_id}/surface-location-assessment')
    def assessment(inspection_id: str, assessment_id: str | None = None):
        return journal.public(journal.retained(inspection_id, assessment_id) if assessment_id else journal.current(inspection_id))

    @app.get('/api/inspections/{inspection_id}/surface-location-history')
    def history(inspection_id: str):
        return journal.history(inspection_id)

    @app.post('/api/inspections/{inspection_id}/surface-location-review')
    def review(inspection_id: str, payload: ImageOperatorReview):
        return journal.public(journal.review(inspection_id, payload))

    @app.get('/api/inspections/{inspection_id}/report', response_class=HTMLResponse)
    def report(inspection_id: str, lang: Literal['ko', 'vi'] = 'ko', assessment_id: str | None = None):
        value = journal.retained(inspection_id, assessment_id) if assessment_id else journal.current(inspection_id)
        require(value['record'] is not None, 'actual_assessment_report_required')
        require(assessment_id is not None or value['current'], 'ROI_changed_reinspection_required')
        return HTMLResponse(render_surface_report(journal.public(value), store.image_path(inspection_id).read_bytes(), lang),
                            headers={'Cache-Control': 'no-store'})

    @app.get('/surface-location-ui-v1.js')
    def script():
        all_sources()
        body = (ASSETS/'manual-roi.js').read_text(encoding='utf-8')+'\n'+read_pin(
            'mnc_harness/roi_inspection_static/reference-review-overlay-v1.js').decode('utf-8')
        body += '\n'+read_pin(SCRIPT).decode('utf-8')+'\n'+read_pin(HISTORY_SCRIPT).decode('utf-8')
        body += '\n'+read_pin(BINDING_SCRIPT).decode('utf-8')
        # Exact current-assessment UI predicate is reused from API14, while the
        # endpoint names remain explicitly Surface-only in this served bundle.
        body = body.replace('/casting-image-assessment?', '/surface-location-assessment?')
        return Response(body, media_type='text/javascript', headers={'Cache-Control': 'no-store'})

    @app.get('/', response_class=HTMLResponse)
    def index():
        all_sources()
        html = (ASSETS/'index.html').read_text(encoding='utf-8').replace('/static/manual-roi.js', '/surface-location-ui-v1.js')
        return HTMLResponse(brand_html(html), headers={'Cache-Control': 'no-store'})

    return app
