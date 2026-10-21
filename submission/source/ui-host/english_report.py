"""English report presentation adapter; trusted existing saved readers/renderer only.

No network, storage writes, model calls or retries. The caller binds the original
source/ownership/STOP verifier, exact saved readers and existing private-Job PDF
Renderer. Unknown prose and authored text remain in their original language.
"""
from dataclasses import dataclass
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json


SYSTEM_HEADINGS = {
    '부위 보고서': 'Region inspection report', 'Báo cáo theo vùng': 'Region inspection report',
    '검사 결과': 'Inspection result', 'Kết quả kiểm tra': 'Inspection result',
    '유형': 'Type', 'Loại lỗi': 'Type', '원인': 'Cause', 'Nguyên nhân': 'Cause',
    '조치': 'Action', 'Biện pháp': 'Action', '관찰': 'Observation', 'Quan sát': 'Observation',
    '담당': 'Responsible person', 'Phụ trách': 'Responsible person', '비고': 'Remarks', 'Ghi chú': 'Remarks',
    '원 검사 결과와 문안': 'Original inspection and report',
    'Kết quả gốc và nội dung': 'Original inspection and report',
    '검사 보고서': 'Inspection report', 'Báo cáo kiểm tra': 'Inspection report',
    '사진': 'Photo', 'Ảnh': 'Photo', '검사 부위': 'Inspection region', 'Vùng kiểm tra': 'Inspection region',
}
_FORBIDDEN = {'script', 'iframe', 'frame', 'frameset', 'object', 'embed', 'form', 'base', 'link'}
_HEADING = {'h1', 'h2', 'th', 'dt'}
_AUTHORED_CLASSES = {'print-notes', 'er-entry', 'er-operator'}


class EnglishReportError(ValueError):
    pass


def _require(value, code):
    if value is not True:
        raise EnglishReportError(code)


def _digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def _binding(value):
    _require(type(value) is dict and set(value) == {'photo_id', 'roi_revision', 'report_revision', 'analysis_id'},
             'explicit_saved_binding')
    _require(all(type(value[k]) is str and 0 < len(value[k]) <= 128
                 for k in ('photo_id', 'analysis_id')), 'saved_photo_analysis_identity')
    _require(all(type(value[k]) is int and 1 <= value[k] <= 1000000
                 for k in ('roi_revision', 'report_revision')), 'saved_ROI_report_revision')
    return dict(value)


class _Document(HTMLParser):
    """Translate only exact system headings outside authored containers."""
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []
        self.stack = []
        self.body_count = 0
        self.html_count = 0
        self.translated = 0

    def handle_decl(self, decl):
        _require(decl.lower() == 'doctype html', 'static_HTML_doctype')
        self.parts.append('<!doctype html>')

    def handle_starttag(self, tag, attrs):
        _require(tag not in _FORBIDDEN, 'static_document_no_executable_resource')
        _require(not any(key.lower().startswith('on') for key, _ in attrs), 'static_document_no_events')
        classes = set(dict(attrs).get('class', '').split())
        authored = bool(classes & _AUTHORED_CLASSES) or tag == 'textarea' or 'data-mnc-authored' in dict(attrs)
        if tag == 'html':
            self.html_count += 1
            attrs = [(key, val) for key, val in attrs if key != 'lang'] + [('lang', 'en')]
        if tag == 'body':
            self.body_count += 1
        self.parts.append('<' + tag + ''.join(' ' + k + ('' if v is None else '="' + escape(v, quote=True) + '"')
                                            for k, v in attrs) + '>')
        if tag not in {'area', 'br', 'col', 'hr', 'img', 'input', 'meta', 'param', 'source', 'track', 'wbr'}:
            self.stack.append((tag, authored))
        if tag == 'body':
            self.parts.append('<aside id="mnc-English-export-notice" style="margin:0 0 16px;padding:12px 16px;'
                              'border:1px solid #e6e1de;border-left:3px solid #e35929;font:13px/1.6 Arial,sans-serif">'
                              '<strong>English report view</strong><br>'
                              'System headings are translated. Saved observations, descriptions and operator-written text '
                              'are preserved in their original language; no automatic translation was applied. '
                              'The original inspection, region and saved revision are unchanged.</aside>')

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()
        self.parts[-1] = self.parts[-1][:-1] + '/>'

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()
        self.parts.append('</' + tag + '>')

    def handle_data(self, data):
        protected = any(protected for _, protected in self.stack)
        if self.stack and self.stack[-1][0] in _HEADING and not protected:
            original = data.strip()
            translated = SYSTEM_HEADINGS.get(original)
            if translated:
                data = data[:len(data)-len(data.lstrip())] + translated + data[len(data.rstrip()):]
                self.translated += 1
        self.parts.append(data)

    def handle_entityref(self, name):
        self.parts.append('&' + name + ';')

    def handle_charref(self, name):
        self.parts.append('&#' + name + ';')

    def handle_comment(self, data):
        # Comments can carry internal provenance; the visible original remains untouched.
        pass


@dataclass(frozen=True)
class PreparedEnglishReport:
    document: bytes
    snapshot_sha256: str
    binding: dict
    translated_system_headings: int
    original_text_preserved: bool = True


def prepare_english_document(*, read_snapshot, read_document, verify, expected_binding):
    """Readers are trusted, fixed callbacks. Snapshot shape: {binding, saved,...}.

    ``read_snapshot()`` must obtain the exact selected saved original revision;
    ``read_document(snapshot)`` must produce its existing static KO/VI HTML.
    ``verify()`` must retain the original source, owner and STOP checks. No HTTP
    path, callback or executable may come from an untrusted browser request.
    """
    _require(all(callable(v) for v in (read_snapshot, read_document, verify)), 'trusted_bound_readers')
    expected = _binding(expected_binding)
    verify()
    before = read_snapshot()
    _require(type(before) is dict and _binding(before.get('binding')) == expected, 'exact_selected_saved_binding')
    fingerprint = _digest(before)
    original = read_document(before)
    _require(type(original) is bytes and 0 < len(original) <= 32 * 1024**2, 'bounded_static_original_HTML')
    parser = _Document()
    parser.feed(original.decode('utf-8'))
    parser.close()
    _require(parser.html_count == 1 and parser.body_count == 1, 'one_self_contained_original_document')
    document = ''.join(parser.parts).encode('utf-8')
    _require(b'<html' in document and b'lang="en"' in document, 'English_document_language')
    verify()
    after = read_snapshot()
    _require(_digest(after) == fingerprint and _binding(after.get('binding')) == expected, 'prepared_saved_revision_CAS')
    verify()
    return PreparedEnglishReport(document, fingerprint, expected, parser.translated)


def export_english_pdf(*, read_snapshot, read_document, verify, expected_binding, renderer):
    """Use the *existing reviewed private-Job Renderer* injected by the caller.

    This function performs no retry. Its bytes are a genuine English-heading
    export with original-language prose, not fully translated authored content.
    """
    _require(callable(renderer), 'existing_private_Job_renderer_required')
    prepared = prepare_english_document(read_snapshot=read_snapshot, read_document=read_document,
                                        verify=verify, expected_binding=expected_binding)
    verify()
    _require(_digest(read_snapshot()) == prepared.snapshot_sha256, 'pre_render_saved_revision_CAS')
    data = renderer(prepared.document)
    receipt = getattr(renderer, 'last_receipt', None)
    cleanup = receipt.get('cleanup') if type(receipt) is dict else None
    _require(type(data) is bytes and data.startswith(b'%PDF-') and type(cleanup) is dict
             and cleanup.get('cleanup_verified') is True and type(cleanup.get('remaining_processes')) is int
             and cleanup['remaining_processes'] == 0, 'original_renderer_exact_private_Job_cleanup')
    verify()
    _require(_digest(read_snapshot()) == prepared.snapshot_sha256, 'final_saved_revision_CAS')
    verify()
    return data, {'language': 'en', 'content_scope': 'English_system_headings_original_saved_prose',
                  'binding': dict(prepared.binding), 'original_text_preserved': True,
                  'translated_system_headings': prepared.translated_system_headings,
                  'new_inference': 0, 'new_generation': 0, 'store_writes': 0}
