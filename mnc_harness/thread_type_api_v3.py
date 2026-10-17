"""Thread conditional-type v3 history restoration; no model is selected here."""
from pathlib import Path
from threading import Lock
import base64
import html
import io
import json

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from . import thread_context25_type_v1 as core
from .company_branding_v2 import brand_html
from .thread_type_journal_v1 import Conflict, ThreadTypeJournal

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT/'mnc_harness/roi_inspection_static'
REQUIRED = {
    'mnc_harness/thread_type_api_v3.py', 'mnc_harness/thread_type_journal_v1.py',
    'mnc_harness/thread_context25_type_v1.py', 'configs/product/thread-context25-type-v1.json',
    'mnc_harness/roi_inspection_static/thread-type-v3.js',
    'mnc_harness/roi_inspection_static/thread-type-v2.css',
    'mnc_harness/company_branding_v2.py', 'mnc_harness/company_branding_v1.py', 'mnc_harness/branding_static/mnc-electronics-logo.png',
    'tools/run-thread-type-api-v3.py',
}
ROLE = 'THREAD_CONTEXT25_CONDITIONAL_TYPE_OWNED_RESULT_V1'

EVIDENCE_LABELS = {
    'ko': {'request_sha256': '확정 영역', 'crop_binding_sha256': '영역 처리',
           'feature_sha256': '영상 특징', 'checkpoint_sha256': '유형 모델',
           'owned_receipt_sha256': '실행 기록'},
    'vi': {'request_sha256': 'Vùng đã xác nhận', 'crop_binding_sha256': 'Xử lý vùng ảnh',
           'feature_sha256': 'Đặc trưng ảnh', 'checkpoint_sha256': 'Mô hình loại lỗi',
           'owned_receipt_sha256': 'Biên bản thực thi'},
}


def confirmation_matches(state, snapshot):
    """Current display requires the exact confirmed photo/ROI revision."""
    return (type(snapshot) is dict and state['confirmation'] == snapshot and
            snapshot.get('inspection_revision') == state['revision'] and
            all(snapshot.get(k) == state[k] for k in ('inspection_id', 'image_sha256',
                'decoded_RGB_sha256', 'image_size', 'roi_id', 'roi_revision', 'roi_xyxy')))


class CAS(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    expected_revision: StrictInt = Field(ge=1)


class Edit(CAS):
    roi_xyxy: list[float] = Field(min_length=4, max_length=4)

    @field_validator('roi_xyxy', mode='before')
    @classmethod
    def coordinates(cls, value):
        core.require(type(value) is list and all(type(v) in (int, float) for v in value),
                     'API_numeric_ROI')
        return value


class Confirm(CAS):
    actor: str = Field(min_length=1, max_length=80)


def source_verifier(source_freeze):
    freeze_path = Path(source_freeze)
    original = freeze_path.read_bytes()
    freeze = json.loads(original)
    core.require(freeze['review_state'] == 'Root_reviewed_frozen', 'API_source_registration')
    refs = freeze['source_pins']
    named = {row['path'] for row in refs}
    core.require(REQUIRED <= named and len(named) == len(refs), 'API_source_pins')
    def verify():
        core.require(freeze_path.read_bytes() == original, 'API_registration_changed')
        for ref in refs:
            core.read_pin(ROOT, ref)
    verify()
    return verify


def validate_result(result, snapshot, binding):
    core.require(type(result) is dict and result['role'] == ROLE and
                 result['request_sha256'] == core.sha(core.canonical(snapshot)) and
                 result['crop_binding_sha256'] == binding['binding_sha256'] and
                 result['owned_query_verified'] is True and
                 result['checkpoint_sha256'] == core.HEAD_SHA and
                 result['head_state_sha256'] == core.STATE_SHA and
                 type(result['source_type_id']) is int and result['source_type_id'] in (0, 1) and
                 result['type_code'] == core.TYPES[result['source_type_id']], 'API_owned_type_result')
    core.require(all(name in result and result[name] is None for name in
                     ('probability', 'confidence', 'normal', 'automatic_localization',
                      'end_to_end_type_performance')), 'API_conditional_only')
    receipt = result['owned_receipt']
    core.require(type(receipt) is dict and set(receipt) == {'path', 'sha256', 'bytes'} and
                 type(receipt['path']) is str and type(receipt['bytes']) is int and
                 receipt['bytes'] > 0 and len(receipt['sha256']) == 64 and
                 type(result['evidence']) is dict and bool(result['evidence']) and
                 type(result['feature_sha256']) is str and len(result['feature_sha256']) == 64,
                 'API_owned_evidence')


def public_record(record):
    result = record['result']
    return {'result_id': record['result_id'], 'inspection_id': record['snapshot']['inspection_id'],
            'revision': record['snapshot']['inspection_revision'],
            'roi_revision': record['snapshot']['roi_revision'],
            'roi_xyxy': record['snapshot']['roi_xyxy'],
            'type_code': result['type_code'], 'labels': {lang:core.LABELS[lang][result['source_type_id']]
                                                       for lang in ('ko', 'vi')},
            'evidence': {'request_sha256': result['request_sha256'],
                         'crop_binding_sha256': result['crop_binding_sha256'],
                         'feature_sha256': result['feature_sha256'],
                         'checkpoint_sha256': result['checkpoint_sha256'],
                         'owned_receipt_sha256': result['owned_receipt']['sha256']}}


def report_html(record, original_png, language):
    core.require(language in ('ko', 'vi'), 'API_report_language')
    ko = language == 'ko'
    value = public_record(record)
    title = 'Thread 조건부 유형 검토' if ko else 'Đánh giá loại lỗi ren có điều kiện'
    scope = ('검토자가 확정한 의심 ROI의 두 유형 비교 · 개발용' if ko else
             'So sánh hai loại lỗi trong ROI nghi vấn đã duyệt · Dùng cho phát triển')
    limit = ('검토자 ROI의 정확도와 자동 검출부터의 유형 성능은 아직 평가하지 않았습니다.' if ko else
             'Chưa đánh giá độ chính xác trên ROI do người duyệt chọn hoặc toàn bộ quy trình phát hiện.')
    evidence_title = '실행 근거' if ko else 'Bằng chứng thực thi'
    box = record['snapshot']['roi_xyxy']
    rect = '<rect x="%s" y="%s" width="%s" height="%s"/>' % (box[0], box[1], box[2]-box[0], box[3]-box[1])
    body = '''<!doctype html><html lang="%s"><head><meta charset="utf-8"><title>%s</title>
<style>body{font:15px Arial,sans-serif;color:#231F20;margin:32px}header{border-top:5px solid #E35929;padding:20px 0}.photo{position:relative;max-width:800px}.photo img{width:100%%;display:block}.photo svg{position:absolute;inset:0;width:100%%;height:100%%}rect{fill:none;stroke:#1D4ED8;stroke-width:6;stroke-dasharray:24 16}dt{font-size:12px;color:#555}dd{margin:4px 0 14px;overflow-wrap:anywhere}@media print{button{display:none}}</style></head>
<body><header class="document-header"><div><h1>%s</h1><p>%s</p></div></header>
<p>%s · %s %s</p><h2>%s</h2><div class="photo"><img alt="ROI" src="data:image/png;base64,%s"><svg viewBox="0 0 2448 2048">%s</svg></div>
<p>%s</p><h3>%s</h3><dl>%s</dl></body></html>''' % (
        language, html.escape(title), html.escape(title), html.escape(scope),
        html.escape(value['inspection_id']), ('영역 버전' if ko else 'Phiên bản vùng'), value['roi_revision'], html.escape(value['labels'][language]),
        base64.b64encode(original_png).decode(), rect, html.escape(limit), html.escape(evidence_title),
        ''.join('<dt>%s</dt><dd>%s</dd>' % (html.escape(EVIDENCE_LABELS[language][k]), html.escape(v))
                for k,v in value['evidence'].items()))
    return brand_html(body)


def create_app(data_dir, *, engine, source_freeze, allow_test_fixtures=False):
    verify_sources = source_verifier(source_freeze)
    core.require(not getattr(engine, 'test_fixture', False) or allow_test_fixtures,
                 'API_explicit_fixture_only')
    core.require(all(callable(getattr(engine, name, None)) for name in
                     ('verify_sources', 'inspect', 'verify_result')), 'API_owned_engine_required')
    engine.verify_sources()
    journal = ThreadTypeJournal(data_dir)
    execution = Lock()
    app = FastAPI(title='Thread conditional type development')
    app.state.thread_type_journal = journal
    app.state.thread_type_engine = engine
    def sources():
        verify_sources()
        engine.verify_sources()
    def verified(record):
        sources()
        validate_result(record['result'], record['snapshot'], record['crop_binding'])
        engine.verify_result(record['result'], record['snapshot'], record['crop_binding'])
        return record
    @app.exception_handler(Conflict)
    async def conflict(_request, error):
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail': str(error)}, status_code=409)
    @app.exception_handler(KeyError)
    async def missing(_request, _error):
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail': 'record_not_found'}, status_code=404)
    @app.exception_handler(ValueError)
    async def invalid(_request, error):
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail': str(error)}, status_code=422)
    @app.get('/', response_class=HTMLResponse)
    def page():
        sources()
        return brand_html('''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Thread ROI</title><link rel="stylesheet" href="/thread-type-v2.css"></head><body><header class="app-header"><div class="brand"><span class="brand-name">M&amp;C · Thread ROI</span></div><select id="lang"><option value="ko">한국어</option><option value="vi">Tiếng Việt</option></select></header><main><h1 data-text="title"></h1><p data-text="scope" class="muted"></p><section class="panel"><label data-text="photo"></label><input id="upload" type="file" accept="image/png"><p data-text="format" class="muted"></p></section><section class="panel"><label for="recent" data-text="recent"></label> <select id="recent"></select> <button id="refresh" data-text="refresh"></button><p data-text="recentOrder" class="muted"></p></section><section id="workspace" hidden><div class="canvas"><img id="photo" alt="ROI"><svg id="overlay" viewBox="0 0 2448 2048"><rect id="roi"/></svg></div><div class="controls panel"><label>X <input id="x" type="number" min="0" step="1"></label><label>Y <input id="y" type="number" min="0" step="1"></label><label>W <input id="w" type="number" min="1" step="1"></label><label>H <input id="h" type="number" min="1" step="1"></label><button id="save" data-text="save"></button><input id="actor" maxlength="80" aria-label="reviewer"><button id="confirm" data-text="confirm"></button><button id="inspect" data-text="inspect"></button></div><p id="status" role="status"></p><section id="result" class="panel" hidden></section><section class="panel"><h2 data-text="history"></h2><div id="history"></div></section></section><p id="error" role="alert"></p></main><script src="/thread-type-v3.js"></script></body></html>''')
    @app.get('/thread-type-v3.js')
    def script():
        sources()
        return Response((ASSETS/'thread-type-v3.js').read_bytes(), media_type='text/javascript')
    @app.get('/thread-type-v2.css')
    def stylesheet():
        sources()
        return Response((ASSETS/'thread-type-v2.css').read_bytes(), media_type='text/css')
    @app.post('/api/thread/inspections')
    async def upload(request: Request):
        sources()
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 32*1024**2:
                raise HTTPException(413, 'PNG_too_large')
        from PIL import Image
        try:
            with Image.open(io.BytesIO(raw)) as image:
                core.require(image.format == 'PNG' and image.mode == 'RGB' and image.size == (2448, 2048)
                             and getattr(image, 'n_frames', 1) == 1 and
                             image.getexif().get(274, 1) == 1, 'original_RGB_PNG_2448x2048_required')
                image.load()
                rgb_sha = core.sha(image.tobytes())
        except OSError:
            raise HTTPException(422, 'original_RGB_PNG_2448x2048_required')
        return journal.create(bytes(raw), size=[2448, 2048], RGB_sha256=rgb_sha, media_type='image/png')
    @app.get('/api/thread/inspections')
    def recent():
        sources()
        # SQLite rowid is registration order; never order by mutable ROI revision.
        with journal.lock, journal.connection() as c:
            rows = c.execute('SELECT document FROM thread_photos ORDER BY rowid DESC LIMIT 50').fetchall()
        items = []
        for row in rows:
            value = json.loads(row[0])
            journal.image_path(value['inspection_id'])  # Canonical server-owned UUID only.
            items.append({'inspection_id': value['inspection_id'], 'revision': value['revision'],
                          'roi_revision': value['roi_revision'],
                          'confirmation_current': confirmation_matches(value, value['confirmation'])})
        return {'order': 'newest_registered_first', 'limit': 50, 'inspections': items}
    @app.get('/api/thread/inspections/{identity}/resume')
    def resume(identity: str):
        sources()
        value = journal.state(identity)
        record = None
        if value['current_result_id'] is not None and confirmation_matches(value, value['confirmation']):
            try:
                candidate = journal.record(identity, value['current_result_id'])
            except KeyError:
                candidate = None
            if (candidate is not None and candidate['result_id'] == value['current_result_id']
                    and confirmation_matches(value, candidate['snapshot'])):
                record = public_record(verified(candidate))
        # Validation performs no query. Reject a revision edited while reading.
        if journal.state(identity) != value:
            raise Conflict('revision_changed_reload_required')
        return {'inspection': value, 'current_record': record}
    @app.get('/api/thread/inspections/{identity}')
    def state(identity: str):
        sources()
        return journal.state(identity)
    @app.get('/api/thread/inspections/{identity}/photo')
    def photo(identity: str):
        sources()
        raw, media = journal.image(identity)
        return Response(raw, media_type=media, headers={'Cache-Control': 'no-store'})
    @app.put('/api/thread/inspections/{identity}/roi')
    def edit(identity: str, value: Edit):
        sources()
        return journal.edit(identity, value.expected_revision, value.roi_xyxy)
    @app.post('/api/thread/inspections/{identity}/confirm')
    def confirm(identity: str, value: Confirm):
        sources()
        return journal.confirm(identity, value.expected_revision, value.actor)
    @app.post('/api/thread/inspections/{identity}/inspect')
    def inspect(identity: str, value: CAS):
        sources()
        if not execution.acquire(False):
            raise Conflict('owned_query_busy')
        try:
            snapshot, cached = journal.confirmed(identity, value.expected_revision)
            if cached is not None:
                verified(cached)
                journal.confirmed(identity, value.expected_revision)
                return {'state': 'reused_exact_binding', 'record': public_record(cached)}
            raw, _ = journal.image(identity)
            crop, binding = core.prepare_confirmed_crop(raw, snapshot)
            result = engine.inspect(snapshot, crop, binding)
            sources()
            validate_result(result, snapshot, binding)
            engine.verify_result(result, snapshot, binding)
            record, current = journal.retain(identity, snapshot, binding, result)
            if not current:
                raise HTTPException(409, {'state': 'stale_result_retained',
                                          'result_id': record['result_id']})
            return {'state': 'complete_conditional_type', 'record': public_record(record)}
        finally:
            execution.release()
    @app.get('/api/thread/inspections/{identity}/results')
    def history(identity: str):
        return [public_record(verified(row)) for row in journal.history(identity)]
    @app.get('/api/thread/inspections/{identity}/results/{result_id}/report', response_class=HTMLResponse)
    def report(identity: str, result_id: str, lang: str = 'ko'):
        record = verified(journal.record(identity, result_id))
        raw, _ = journal.image(identity)
        return HTMLResponse(report_html(record, raw, lang), headers={'Cache-Control': 'no-store'})
    return app
