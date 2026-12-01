"""Optional operator-report sidecar. No model calls or original journal writes."""
from pathlib import Path
from datetime import datetime, timezone
from uuid import UUID
import hashlib
import html
import inspect
import json
import os
import threading
import base64
from html.parser import HTMLParser
import math

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from .company_branding_v1 import LOGO, LOGO_SHA256

ROOT = Path(__file__).resolve().parents[1]
SELF = 'mnc_harness/team_amf_anmf_report_v1.py'
JS = 'mnc_harness/roi_inspection_static/editable_report_v3.js'
CSS = 'mnc_harness/roi_inspection_static/editable_report_v3.css'
READABLE_PRINT_CSS = '\n@page { size:A4; margin:12mm; }\n@media print {\n .er-readable { font-size:10pt; line-height:1.35; }\n .er-readable main { max-width:none; padding:0; }\n .er-readable header { display:flex; align-items:center; gap:6mm; padding-top:3mm; break-inside:avoid; }\n .er-readable .er-logo { width:28mm; max-width:28mm; height:auto; }\n .er-readable h1 { font-size:16pt; line-height:1.2; margin:0; }\n .er-readable section { margin-top:4mm; padding-top:3mm; }\n .er-readable h2 { font-size:11pt; margin:0 0 2mm; break-after:avoid; }\n .er-readable h3 { font-size:10pt; margin:2mm 0 1mm; break-after:avoid; }\n .er-readable p { margin:1.5mm 0; orphans:3; widows:3; }\n .er-readable dl { grid-template-columns:30mm minmax(0,1fr); gap:1mm 4mm; margin:2mm 0; }\n .er-readable dd { margin:0; }\n .er-readable .er-decision { font-size:13pt; margin:2mm 0; }\n .er-readable section:has(.er-photo) { break-inside:avoid; }\n .er-readable .er-photo { display:inline-block; width:auto; max-width:100%; margin:1mm 0; vertical-align:top; break-inside:avoid; }\n .er-readable .er-photo img { width:auto; height:68mm; max-width:100%; object-fit:contain; }\n .er-readable .er-photo svg { position:absolute; inset:0; width:100%; height:100%; }\n .er-readable ul { margin:1mm 0; padding-left:5mm; }\n .er-readable .er-note { font-size:9pt; }\n .er-readable .er-operator { break-inside:auto; margin:3mm 0 0; padding:2mm 0 0; line-height:1.3; font-size:9.5pt; }\n .er-readable .er-entry { break-inside:avoid; padding:1mm 0; }\n .er-readable .er-entry h3 { font-size:9.5pt; margin:1mm 0 .5mm; }\n .er-readable .er-entry p { margin:.5mm 0; }\n .er-readable .er-entry:last-of-type { break-after:avoid; }\n .er-readable footer { font-size:9pt; margin-top:2mm; padding:0; break-before:avoid; break-inside:avoid; }\n}\n'
FIELDS = ('observations', 'cause_review', 'actions', 'responsible', 'remarks')
TEXT = {
    'ko': {'title': '검사 보고서 편집', 'operator': '작업자 작성 내용',
           'notice': '다음 내용은 작업자가 작성했으며 자동 분석 결과와 구분됩니다.',
           'observations': '관찰 내용', 'cause_review': '원인 검토', 'actions': '조치',
           'responsible': '담당자', 'remarks': '비고', 'save': '새 리비전 저장',
           'preview': '보고서 미리보기', 'print': '인쇄 / PDF용 창 열기', 'history': '저장 이력',
           'print_help': '저장한 보고서를 별도 창에서 확인합니다. 그 창의 브라우저 인쇄 메뉴(Ctrl+P)에서 인쇄하거나 PDF로 저장하세요.', 'original': '원본 분석', 'saved': '저장했습니다.', 'error': '저장하지 못했습니다. 입력을 유지했습니다. 다시 열어 저장 이력을 확인하세요.',
           'author': '작성자', 'revision': '리비전', 'open': '열기'},
    'vi': {'title': 'Chỉnh sửa báo cáo kiểm tra', 'operator': 'Nội dung do người vận hành ghi',
           'notice': 'Nội dung sau do người vận hành ghi, tách biệt với kết quả phân tích tự động.',
           'observations': 'Quan sát', 'cause_review': 'Xem xét nguyên nhân', 'actions': 'Biện pháp',
           'responsible': 'Người phụ trách', 'remarks': 'Ghi chú', 'save': 'Lưu phiên bản mới',
           'preview': 'Xem trước báo cáo', 'print': 'Mở bản in / PDF', 'history': 'Lịch sử lưu',
           'print_help': 'Xem báo cáo đã lưu trong cửa sổ riêng. Dùng menu In của trình duyệt (Ctrl+P) trong cửa sổ đó để in hoặc lưu PDF.', 'original': 'Phân tích gốc', 'saved': 'Đã lưu.', 'error': 'Chưa lưu được. Nội dung đã nhập vẫn được giữ. Mở lại để kiểm tra lịch sử lưu.',
           'author': 'Người lập', 'revision': 'Phiên bản', 'open': 'Mở'},
}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def digest(body):
    return hashlib.sha256(body).hexdigest()


def require(ok, code):
    if not ok:
        raise ValueError(code)


def identifier(value):
    require(isinstance(value, str) and str(UUID(value)).replace('-', '') == value.replace('-', '').lower(), 'report_identity_UUID')
    return value


class RevisionStore:
    """Append-only revisions; failed/interrupted exclusive writes fail closed."""
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.lock = threading.RLock()

    def directory(self, photo, result):
        p = self.root / identifier(photo) / identifier(result)
        require(p.resolve().is_relative_to(self.root), 'report_sidecar_path')
        return p

    def load(self, photo, result, identity):
        p = self.directory(photo, result)
        rows = []
        previous = None
        if p.exists():
            require(not (p / 'writer.lock').exists(), 'report_interrupted_or_active_writer')
            for n, f in enumerate(sorted(p.glob('revision-*.json')), 1):
                require(f.name == f'revision-{n:06d}.json' and f.stat().st_size <= 65536, 'report_revision_sequence')
                raw = f.read_bytes()
                row = json.loads(raw)
                require(row['revision'] == n and row['identity'] == identity and row['previous_sha256'] == previous, 'report_revision_chain_identity')
                require(set(row['fields']) == set(FIELDS), 'report_revision_fields')
                previous = digest(raw)
                rows.append({**row, 'sha256': previous})
        return rows

    def save(self, photo, result, identity, originals, payload):
        require(isinstance(payload, dict) and set(payload) == {'expected_revision', 'author', 'fields'}, 'report_save_schema')
        require(type(payload['expected_revision']) is int and payload['expected_revision'] >= 0, 'report_expected_revision')
        require(isinstance(payload['author'], str) and 0 < len(payload['author'].strip()) <= 120, 'report_author_required')
        require(len(canonical(payload)) <= 60000, 'report_saved_text_bytes_limit')
        require(isinstance(payload['fields'], dict) and set(payload['fields']) == set(FIELDS), 'report_fields_exact')
        values = {}
        for key in FIELDS:
            value = payload['fields'][key]
            require(isinstance(value, str) and len(value) <= 4000 and all(ord(c) >= 32 or c in '\n\t\r' for c in value), 'report_field_text_limit')
            values[key] = value.strip()
        with self.lock:
            rows = self.load(photo, result, identity)
            require(len(rows) == payload['expected_revision'], 'report_revision_conflict_reopen')
            p = self.directory(photo, result)
            p.mkdir(parents=True, exist_ok=True)
            with (p / 'writer.lock').open('xb') as lock:
                lock.write(b'operator_report_exclusive_writer\n')
                lock.flush(); os.fsync(lock.fileno())
            try:
                snapshot = p / 'original-analysis.json'
                if snapshot.exists():
                    original = self.original(photo, result, identity)
                else:
                    original = {'identity': identity, 'html': originals, 'sha256': {k: digest(v.encode('utf-8')) for k, v in originals.items()}}
                    self.write_new(snapshot, original)
                row = {'schema_version': 1, 'revision': len(rows) + 1, 'identity': identity,
                       'created_UTC': datetime.now(timezone.utc).isoformat(), 'author': payload['author'].strip(),
                       'fields': values, 'operator_authored': True, 'machine_analysis_modified': False,
                       'original_analysis_sha256': original['sha256'],
                       'previous_sha256': rows[-1]['sha256'] if rows else None}
                self.write_new(p / f'revision-{row["revision"]:06d}.json', row)
            except BaseException:
                # An ambiguous write retains its lock; never overwrite/retry it as success.
                raise
            else:
                (p / 'writer.lock').unlink()
            return self.load(photo, result, identity)

    def original(self, photo, result, identity):
        p = self.directory(photo, result) / 'original-analysis.json'
        require(p.stat().st_size <= 64 * 1024 * 1024, 'report_original_size')
        value = json.loads(p.read_bytes())
        require(value['identity'] == identity and set(value['html']) == {'ko', 'vi'}, 'report_original_identity')
        require(all(digest(value['html'][k].encode('utf-8')) == value['sha256'][k] for k in ('ko', 'vi')), 'report_original_hash')
        return value

    @staticmethod
    def write_new(path, value):
        raw = canonical(value)
        with path.open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())


def render(original, row, lang):
    """Original measured HTML is intact; escaped human-only appendix is separate."""
    t = TEXT[lang]
    section = ''
    if row:
        entries = ''.join('<div class="er-entry"><h3>' + html.escape(t[k]) + '</h3><p>' + html.escape(v).replace('\n', '<br>') + '</p></div>' for k, v in row['fields'].items() if v)
        if entries:
            section = '<section class="er-operator"><h2>' + t['operator'] + '</h2><p class="er-note">' + t['notice'] + '</p>' + entries + '<footer>' + html.escape(t['author'] + ': ' + row['author'] + ' · ' + t['revision'] + ' ' + str(row['revision']) + ' · ' + row['created_UTC']) + '</footer></section>'
    insert = '<link rel="stylesheet" href="/editable-report-v3.css">' + section
    require('</body>' in original, 'report_original_HTML_body')
    return original.replace('</body>', insert + '</body>', 1)


class _OriginalPhoto(HTMLParser):
    def __init__(self):
        super().__init__(); self.images = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'img' and 'mnc-company-logo' not in a.get('class', '').split():
            src = a.get('src', '')
            if src.startswith('data:image/png;base64,'):
                self.images.append(src)


def _readable_time(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).strftime('%Y-%m-%d %H:%M %Z').strip()
    except (ValueError, TypeError, AttributeError):
        return None


def render_readable(original, row, lang, record, scope, *, current=None, operator_review=None):
    """Display allowlist only. UUID/SHA/logit/cut/internal model codes stay backend."""
    ko = lang == 'ko'
    t = TEXT[lang]
    thread = scope == 'thread-conditional'
    result = record['result']
    request = record['snapshot'] if thread else record['request']
    image = request if thread else request['image']
    size = request['image_size'] if thread else [image['width'], image['height']]
    require(len(size) == 2 and all(type(v) is int and v > 0 for v in size), 'readable_report_original_size')
    parser = _OriginalPhoto(); parser.feed(original)
    require(len(parser.images) == 1, 'readable_report_one_original_photo')
    png = base64.b64decode(parser.images[0].split(',', 1)[1], validate=True)
    require(digest(png) == image['image_sha256'], 'readable_report_same_original_photo_SHA')
    title = ('조건부 나사 결함 유형 보고서' if ko else 'Báo cáo loại lỗi ren có điều kiện') if thread else ('부품 검사 보고서' if ko else 'Báo cáo kiểm tra chi tiết')
    supported = {
        'team-amf-anmf': ('명시적으로 선택한 AMF / ANMF 원본 전체화면 · 이미지 판정·표면 의심 영역', 'AMF / ANMF được chọn rõ ràng · đánh giá toàn ảnh và vùng nghi ngờ bề mặt'),
        'casting-api14': ('원본 512 × 512 전체화면의 이미지 판정', 'Đánh giá toàn ảnh gốc 512 × 512'),
        'surface-native9': ('원본 2448 × 2048 전체화면의 의심 위치 검사', 'Kiểm tra vị trí nghi ngờ trên toàn ảnh gốc 2448 × 2048'),
        'thread-conditional': ('작업자가 확정한 의심 영역의 두 지원 유형 비교', 'So sánh hai loại được hỗ trợ trong vùng nghi vấn đã xác nhận'),
    }[scope][0 if ko else 1]
    if thread:
        from .thread_context25_type_v1 import LABELS
        index = result['source_type_id']
        require(type(index) is int and index in (0, 1), 'readable_report_supported_type')
        decision = LABELS[lang][index]
        box = request['roi_xyxy']
        rois = [{'x':box[0], 'y':box[1], 'width':box[2]-box[0], 'height':box[3]-box[1]}]
        moment = _readable_time(result.get('completed_at') or result.get('created_at'))
    else:
        require(type(result['image_assessment']['is_defect']) is bool, 'readable_report_measured_binary_decision')
        bad = result['image_assessment']['is_defect']
        decision = ('불량 의심' if bad else '정상 기준 범위') if ko else ('Nghi ngờ lỗi' if bad else 'Trong ngưỡng bình thường')
        rois = request['regions']; moment = _readable_time(record.get('created_at'))
    def rect(box, kind):
        x,y,w,h = [box[k] for k in ('x','y','width','height')]
        require(all(type(v) in (int,float) and math.isfinite(v) for v in (x,y,w,h))
                and x >= 0 and y >= 0 and w > 0 and h > 0 and x+w <= size[0] and y+h <= size[1], 'readable_report_verified_box')
        return '<rect class="'+kind+'" x="'+str(x)+'" y="'+str(y)+'" width="'+str(w)+'" height="'+str(h)+'"/>'
    shapes = ''.join(rect(b, 'er-roi') for b in rois)
    locations = result.get('locations', []) if scope == 'surface-native9' else []
    for item in locations:
        b = item['bbox']; shapes += rect({'x':b[0],'y':b[1],'width':b[2]-b[0],'height':b[3]-b[1]}, 'er-location')
    e = html.escape
    logo = 'data:image/png;base64,' + base64.b64encode(LOGO.read_bytes()).decode('ascii')
    metadata = '<dt>'+('검사 모델' if ko else 'Mô hình kiểm tra')+'</dt><dd>DINOv2 ViT-S/14 · AMF / ANMF</dd><dt>'+('적용 범위' if ko else 'Phạm vi áp dụng')+'</dt><dd>'+e(supported)+'</dd>'
    if moment:
        metadata += '<dt>'+('검사 시각' if ko else 'Thời điểm kiểm tra')+'</dt><dd>'+e(moment)+'</dd>'
    if current is False:
        metadata += '<dt>'+('기록 상태' if ko else 'Trạng thái hồ sơ')+'</dt><dd>'+('과거 검사 기록 · 현재 판정에 사용하지 않음' if ko else 'Hồ sơ trước · Không dùng cho đánh giá hiện tại')+'</dd>'
    coords = ''.join('<li>X '+str(b['x'])+' · Y '+str(b['y'])+' · '+('폭' if ko else 'Rộng')+' '+str(b['width'])+' · '+('높이' if ko else 'Cao')+' '+str(b['height'])+'</li>' for b in rois)
    section = ''
    if operator_review:
        decision_label = {'ok':('양품','Đạt'),'ng':('불량','Lỗi')}.get(operator_review.get('decision'))
        review_note = operator_review.get('note', '')
        if decision_label or review_note:
            section = '<section class="er-operator"><h2>'+('작업자 검토' if ko else 'Đánh giá của người vận hành')+'</h2><p>'+t['notice']+'</p>'
            if decision_label: section += '<p>'+decision_label[0 if ko else 1]+'</p>'
            if review_note: section += '<p>'+e(review_note).replace('\n','<br>')+'</p>'
            if operator_review.get('reviewer'): section += '<footer>'+e(operator_review['reviewer'])+'</footer>'
            section += '</section>'
    if row:
        entries = ''.join('<div class="er-entry"><h3>'+e(t[k])+'</h3><p>'+e(v).replace('\n','<br>')+'</p></div>' for k,v in row['fields'].items() if v)
        if entries:
            saved_time = _readable_time(row['created_UTC'])
            section += '<section class="er-operator"><h2>'+t['operator']+'</h2><p>'+t['notice']+'</p>'+entries+'<footer>'+e(t['author']+': '+row['author']+' · '+t['revision']+' '+str(row['revision'])+(' · '+saved_time if saved_time else ''))+'</footer></section>'
    limit = ('검토자가 정한 영역에 대한 조건부 유형 결과입니다. 자동 검출부터의 유형 성능을 나타내지 않습니다.' if ko else 'Đây là kết quả loại lỗi có điều kiện trên vùng do người duyệt chọn; không biểu thị hiệu năng từ phát hiện tự động.') if thread else ('공개 개발 범위의 검사 결과이며 현장 성능 자격을 의미하지 않습니다.' if ko else 'Kết quả trong phạm vi phát triển công khai, không xác nhận hiệu năng tại nhà máy.')
    from .team_amf_anmf_contract_v1 import read as read_team_pin
    from PIL import Image
    import io
    product = result['product']
    require(product in ('AMF', 'ANMF'), 'readable_team_explicit_product')
    title = ('중간 프레임 표면 검사 보고서 · ' if ko else 'Báo cáo kiểm tra bề mặt khung giữa · ') + product
    semantic_body = read_team_pin(result['semantic_map'])
    with Image.open(io.BytesIO(semantic_body)) as mask:
        require(mask.format == 'PNG' and mask.mode == 'RGBA' and mask.size == tuple(size), 'readable_team_same_native_semantic_map')
    semantic_layer = ('<img alt="'+('표면 이상 의심 영역' if ko else 'Vùng bề mặt nghi ngờ bất thường')+'" src="data:image/png;base64,'+base64.b64encode(semantic_body).decode('ascii')+'" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">') if result['semantic_positive_pixels'] > 0 else ''
    limit = ('원본 전체화면 판정과 표면 의심 영역입니다. 개별 결함 박스·유형·발생 확률을 의미하지 않으며 현장 성능 자격은 검증하지 않았습니다.' if ko else 'Đánh giá toàn ảnh gốc và vùng nghi ngờ bề mặt; không phải hộp từng lỗi, loại lỗi hoặc xác suất. Chưa xác nhận hiệu năng tại nhà máy.')
    return '<!doctype html><html lang="'+lang+'"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title><link rel="stylesheet" href="/editable-report-v3.css"><style>'+READABLE_PRINT_CSS+'</style></head><body class="er-readable"><main><header><img class="er-logo" alt="M&amp;C Electronics" src="'+logo+'"><h1>'+title+'</h1></header><section><h2>'+('검사 결과' if ko else 'Kết quả kiểm tra')+'</h2><p class="er-decision">'+e(decision)+'</p><dl>'+metadata+'</dl></section><section><h2>'+('검사 사진·확정 영역' if ko else 'Ảnh kiểm tra và vùng đã xác nhận')+'</h2><p>'+('파란 점선: 확정 전체 검사 영역 · 빨간 음영: 표면 이상 의심 영역' if ko else 'Nét đứt xanh: vùng toàn ảnh đã xác nhận · Vùng đỏ: bề mặt nghi ngờ bất thường')+(' · '+('빨간 실선: 의심 위치' if ko else 'Nét đỏ: vị trí nghi ngờ') if locations else '')+'</p><div class="er-photo"><img alt="'+('검사 사진' if ko else 'Ảnh kiểm tra')+'" src="'+parser.images[0]+'">'+semantic_layer+'<svg viewBox="0 0 '+str(size[0])+' '+str(size[1])+'">'+shapes+'</svg></div><ul>'+coords+'</ul></section><p class="er-note">'+limit+'</p>'+section+'</main></body></html>'


def install_editable_reports(app, *, scope, data_dir, source_pins):
    """Explicit optional composition only; real journal/engine stays authoritative."""
    require(scope in ('team-amf-anmf',), 'editable_report_supported_scope')
    require(not getattr(app.state, 'editable_report_v1', None), 'editable_report_already_installed')
    pins = {r['path']: r for r in source_pins}
    require(len(source_pins) == 3 and set(pins) == {SELF, JS, CSS}, 'editable_report_exact_three_source_pins')

    def validate():
        for name, row in pins.items():
            raw = (ROOT / name).read_bytes()
            require(len(raw) == row['bytes'] and digest(raw) == row['sha256'], 'editable_report_source_changed')
        require(digest(LOGO.read_bytes()) == LOGO_SHA256, 'editable_report_official_logo_changed')
    validate()
    thread = scope == 'thread-conditional'
    route = '/api/thread/inspections/{identity}/results/{result_id}/report' if thread else '/api/inspections/{inspection_id}/report'
    routes = [r for r in app.routes if getattr(r, 'path', '') == route and getattr(r, 'methods', None) == {'GET'}]
    require(len(routes) == 1 and not inspect.iscoroutinefunction(routes[0].endpoint), 'editable_report_original_sync_GET')
    original_endpoint = routes[0].endpoint
    journal = getattr(app.state, {'casting-api14': 'casting_image_journal', 'surface-native9': 'surface_location_journal', 'thread-conditional': 'thread_type_journal', 'team-amf-anmf':'team_product_journal'}[scope])
    store = RevisionStore(Path(data_dir) / 'editable-reports-v1' / scope)

    def display_context(photo, result):
        if thread:
            return {'current': journal.state(photo)['current_result_id'] == result} if hasattr(journal, 'state') else {}
        value = journal.retained(photo, result)
        return {'current': value.get('current'), 'operator_review': value.get('operator_review')}

    def source(photo, result, lang):
        identifier(photo); identifier(result)
        if thread:
            response = original_endpoint(identity=photo, result_id=result, lang=lang)
            record = journal.record(photo, result)
            require(record['result_id'] == result and record['snapshot']['inspection_id'] == photo, 'editable_report_Thread_identity')
        else:
            response = original_endpoint(inspection_id=photo, assessment_id=result, lang=lang)
            record = journal.retained(photo, result)['record']
            require(record['assessment_id'] == result and record['inspection_id'] == photo, 'editable_report_assessment_identity')
        require(response.status_code == 200 and isinstance(response.body, bytes) and len(response.body) <= 24 * 1024 * 1024, 'editable_report_original_response')
        identity = {'scope': scope, 'inspection_id': photo, 'result_id': result,
                    'original_record_sha256': digest(canonical(record))}
        return identity, response.body.decode('utf-8')

    def boundary(fn):
        def call(*args, **kwargs):
            try:
                validate()
                return fn(*args, **kwargs)
            except (ValueError, KeyError, FileNotFoundError, FileExistsError):
                raise HTTPException(409, detail='editable_report_identity_revision_or_source_conflict') from None
        return call

    @app.get('/api/editable-reports/{photo}/{result}')
    def read(photo: str, result: str):
        return boundary(lambda: JSONResponse({'identity': (s := source(photo, result, 'ko'))[0], 'revisions': store.load(photo, result, s[0])}, headers={'Cache-Control': 'no-store'}))()

    @app.post('/api/editable-reports/{photo}/{result}')
    async def save(photo: str, result: str, request: Request):
        if request.headers.get('x-editable-report') != '1' or request.headers.get('content-type', '').split(';')[0] != 'application/json':
            raise HTTPException(415, detail='editable_report_JSON_header_required')
        if request.headers.get('origin') and request.headers['origin'].rstrip('/') != str(request.base_url).rstrip('/'):
            raise HTTPException(403, detail='editable_report_same_origin_required')
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 65536:
                raise HTTPException(413, detail='editable_report_body_limit')
        raw = bytes(body)
        try:
            payload = json.loads(raw)
        except (ValueError, UnicodeError):
            raise HTTPException(400, detail='editable_report_JSON_required') from None
        def action():
            a, ko = source(photo, result, 'ko'); b, vi = source(photo, result, 'vi')
            require(a == b, 'editable_report_language_identity')
            return JSONResponse({'revisions': store.save(photo, result, a, {'ko': ko, 'vi': vi}, payload)}, headers={'Cache-Control': 'no-store'})
        return boundary(action)()

    @app.get('/api/editable-reports/{photo}/{result}/preview')
    def preview(photo: str, result: str, lang: str = 'ko', revision: int = 0):
        def action():
            require(lang in TEXT and revision >= 0, 'editable_report_language_revision')
            identity, original = source(photo, result, lang)
            rows = store.load(photo, result, identity)
            require(revision <= len(rows), 'editable_report_revision_missing')
            if rows:
                original = store.original(photo, result, identity)['html'][lang]
            row = rows[revision - 1] if revision else None
            record = journal.record(photo, result) if thread else journal.retained(photo, result)['record']
            return HTMLResponse(render_readable(original, row, lang, record, scope, **display_context(photo, result)), headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "default-src 'none'; img-src data: 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; frame-ancestors 'none'"})
        return boundary(action)()

    @app.get('/editable-reports/{photo}/{result}')
    def editor(photo: str, result: str, lang: str = 'ko'):
        def action():
            require(lang in TEXT, 'editable_report_language')
            source(photo, result, lang)
            t = TEXT[lang]
            fields = ''.join('<label>' + t[k] + '<textarea name="' + k + '" maxlength="4000" rows="3"></textarea></label>' for k in FIELDS)
            body = '<!doctype html><html lang="' + lang + '"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + t['title'] + '</title><link rel="stylesheet" href="/editable-report-v3.css"></head><body class="er-editor"><main><header><h1>' + t['title'] + '</h1><select id="er-lang" aria-label="Language"><option value="ko">한국어</option><option value="vi">Tiếng Việt</option></select></header><p>' + t['notice'] + '</p><div class="er-layout"><form id="er-form"><label>' + t['author'] + '<input name="author" maxlength="120" required autocomplete="name"></label>' + fields + '<button type="submit">' + t['save'] + '</button><p id="er-status" role="status" aria-live="polite"></p></form><section><div class="er-tools"><label>' + t['history'] + '<select id="er-revisions"></select></label><a id="er-preview" target="_blank" rel="noopener">' + t['preview'] + '</a><button id="er-print" type="button">' + t['print'] + '</button></div><p id="er-preview-help">' + t['print_help'] + '</p></section></div></main><script src="/editable-report-v3.js"></script></body></html>'
            logo = '<img class="er-logo" alt="M&amp;C Electronics" width="145" height="61" src="data:image/png;base64,' + base64.b64encode(LOGO.read_bytes()).decode('ascii') + '">'
            body = body.replace('<header><h1>', '<header>' + logo + '<h1>', 1)
            return HTMLResponse(body, headers={'Cache-Control': 'no-store', 'Content-Security-Policy': "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'none'"})
        return boundary(action)()

    @app.get('/editable-report-v3.js')
    def script():
        validate(); return Response((ROOT / JS).read_bytes(), media_type='text/javascript', headers={'Cache-Control': 'no-store'})

    @app.get('/editable-report-v3.css')
    def style():
        validate(); return Response((ROOT / CSS).read_bytes(), media_type='text/css', headers={'Cache-Control': 'no-store'})

    # Add an action to existing report links, while calling the original script closure.
    script_path = {'casting-api14': '/casting-head512-image-ui-v14.js', 'surface-native9': '/surface-location-ui-v1.js', 'thread-conditional': '/thread-type-v3.js', 'team-amf-anmf':'/team-amf-anmf-ui-v1.js'}[scope]
    originals = [r for r in app.routes if getattr(r, 'path', '') == script_path and getattr(r, 'methods', None) == {'GET'}]
    require(len(originals) == 1 and not inspect.signature(originals[0].endpoint).parameters, 'editable_report_original_script')
    previous = originals[0].endpoint
    @app.get(script_path)
    def augmented_script():
        validate(); response = previous()
        require(response.status_code == 200 and isinstance(response.body, bytes), 'editable_report_original_script_response')
        return Response(response.body + b'\n' + (ROOT / JS).read_bytes(), media_type='text/javascript', headers={'Cache-Control': 'no-store'})
    app.router.routes.remove(originals[0])
    # Capture above stays bound to the original verified machine renderer for
    # immutable snapshots. Only outward HTML is replaced in this new adapter.
    if thread:
        @app.get(route)
        def readable_original_thread(identity: str, result_id: str, lang: str = 'ko'):
            def action():
                require(lang in TEXT, 'editable_report_language')
                _, original = source(identity, result_id, lang)
                record = journal.record(identity, result_id)
                return HTMLResponse(render_readable(original, None, lang, record, scope, **display_context(identity, result_id)), headers={'Cache-Control':'no-store'})
            return boundary(action)()
    else:
        @app.get(route)
        def readable_original_image(inspection_id: str, lang: str = 'ko', assessment_id: str | None = None):
            def action():
                require(lang in TEXT, 'editable_report_language')
                # Original endpoint enforces current-vs-historical permission first.
                response = original_endpoint(inspection_id=inspection_id, assessment_id=assessment_id, lang=lang)
                require(response.status_code == 200 and isinstance(response.body, bytes), 'editable_report_original_response')
                value = journal.retained(inspection_id, assessment_id) if assessment_id else journal.current(inspection_id)
                return HTMLResponse(render_readable(response.body.decode('utf-8'), None, lang, value['record'], scope, current=value.get('current'), operator_review=value.get('operator_review')), headers={'Cache-Control':'no-store'})
            return boundary(action)()
    app.router.routes.remove(routes[0])
    app.state.editable_report_v1 = {'scope': scope, 'store': store}
    return app
