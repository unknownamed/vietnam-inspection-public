"""Read-only named-report English export adapter for the existing local v58 API.

Source prepared for review; constructing/exporting is an explicit main action.
No arbitrary URL, POST, inference, report write, model lifecycle or retry.
"""
import ast
import ctypes
import datetime
import hashlib
from html import escape
from html.parser import HTMLParser
import http.client
import json
import os
from pathlib import Path
import re
import threading
from types import ModuleType
from uuid import UUID, uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PINS = {
    'mnc_harness/operator_saved_report_pdf_v2.py': '8610cdb4548b086b55bb4cea6caa75c1baa80e9092f77256109d1cb7153fd5d3',
    'mnc_harness/process_runner.py': '320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6',
    'profiles/reviewed-product-session-v7/ownership_v1.py': 'e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7',
    'mnc_harness/roi_inspection_static/product-multi-roi-v2.css': '7eb2e5f5a65a9fd4d5827f1cc754cc5f900eca33455cf54ea7f4ca1847c7da6d',
    'mnc_harness/roi_inspection_static/product-operator-roi-v1.css': '9e47142ee1f30fdd5c184b247aeb6114bcc1dc86fb20bcc12e7998b8e30f67bb',
    'mnc_harness/branding_static/mnc-electronics-logo.png': 'cc2a5ce58254bcd1431fb7a7b401870e5c85d5ee710f4f9dd1bbf0b42b9beddf',
}
PDF_NAME = 'mnc_harness/operator_saved_report_pdf_v2.py'
PDF_DEFINITIONS = {'require', 'stable_bytes', 'png_uri', 'Fragment', 'static_document', 'Renderer'}
PDF_CONSTANTS = {'CHROME', 'CHROME_SHA', 'CHROME_BYTES', 'MAX_IMAGE', 'MAX_PDF', 'SELF', 'JS', 'STYLE', 'POINTER_STYLE'}
PROTECTED = {'print-notes', 'er-entry', 'er-operator', 'operator-r01-observation', 'operator-r02-observation'}


def need(value, code):
    if value is not True:
        raise ValueError('English_named_PDF_' + code)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def fixed_bytes(path, expected):
    """Pin source bytes without executing them; reject aliases and changing FD."""
    path = Path(path).absolute()
    for item in (path, *path.parents):
        info = item.lstat()
        need(not item.is_symlink() and not getattr(info, 'st_file_attributes', 0) & 0x400, 'plain_source')
    before = path.stat()
    need(path.is_file() and before.st_nlink == 1 and 0 < before.st_size <= 16 * 1024**2, 'source_bounds')
    with path.open('rb') as stream:
        first = os.fstat(stream.fileno()); raw = stream.read(16 * 1024**2 + 1); last = os.fstat(stream.fileno())
    after = path.stat()
    identity = lambda row: (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    need(identity(before) == identity(first) == identity(last) == identity(after)
         and len(raw) == before.st_size and hashlib.sha256(raw).hexdigest() == expected, 'source_pin')
    return raw


def load_pdf_subset(raw):
    """Compile untouched nodes from the pinned original, excluding FastAPI only."""
    tree = ast.parse(raw, filename=PDF_NAME)
    selected = []; names = set(); constants = set()
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            module = node.module if isinstance(node, ast.ImportFrom) else ''
            if not module.startswith('fastapi'):
                selected.append(node)
        elif isinstance(node, ast.Assign) and all(isinstance(n, ast.Name) for n in node.targets):
            declared = {n.id for n in node.targets}
            if declared <= PDF_CONSTANTS:
                constants |= declared; selected.append(node)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in PDF_DEFINITIONS:
            names.add(node.name); selected.append(node)
    need(names == PDF_DEFINITIONS and constants == PDF_CONSTANTS, 'exact_original_AST_subset')
    module = ModuleType('_MNC_original_saved_PDF_readonly_subset')
    module.__file__ = str(ROOT / PDF_NAME)
    exec(compile(ast.Module(body=selected, type_ignores=[]), module.__file__, 'exec'), module.__dict__)
    return module


def dictionary(raw):
    text = raw.decode('utf-8')
    match = re.search(r'const rows=`([^`]*)`;', text)
    need(match is not None and '${' not in match[1], 'fixed_display_dictionary')
    result = {}
    for line in match[1].splitlines():
        fields = line.split('|')
        if len(fields) == 3 and all(fields):
            ko, en, vi = fields
            result[ko] = en; result[vi] = en
    result.update({'부위 보고서': 'Region inspection report', 'Báo cáo theo vùng': 'Region inspection report',
                   '현재 차수': 'Current revision', '과거 차수 · 현재 검사 아님': 'Historical revision · not the current inspection',
                   '관찰': 'Observation', '담당': 'Responsible person', '비고': 'Remarks'})
    return result


class EnglishDocument(HTMLParser):
    """Exact system phrase map; protect all known original authored blocks."""
    def __init__(self, words, *, preserve_texts=()):
        super().__init__(convert_charrefs=False)
        self.words = words; self.parts = []; self.stack = []; self.changed = 0; self.unmapped = set()
        self.preserve_texts = frozenset(preserve_texts)
        self.bodies = 0; self.htmls = 0

    def handle_decl(self, value):
        need(value.lower() == 'doctype html', 'doctype'); self.parts.append('<!doctype html>')

    def handle_starttag(self, tag, attrs):
        need(tag not in {'script', 'iframe', 'form', 'base', 'link', 'object', 'embed'}, 'static_no_executable')
        need(not any(k.lower().startswith('on') for k, _ in attrs), 'static_no_events')
        authored = bool(set(dict(attrs).get('class', '').split()) & PROTECTED) or tag == 'textarea'
        if tag == 'html':
            self.htmls += 1; attrs = [(k, v) for k, v in attrs if k != 'lang'] + [('lang', 'en')]
        self.parts.append('<' + tag + ''.join(' ' + k + ('' if v is None else '="' + escape(v, quote=True) + '"')
                                            for k, v in attrs) + '>')
        if tag not in {'img', 'meta', 'br', 'hr', 'input', 'source', 'wbr', 'col'}:
            self.stack.append((tag, authored))
        if tag == 'body':
            self.bodies += 1
            self.parts.append('<aside style="padding:12px 16px;margin-bottom:16px;border:1px solid #ddd;'
                              'border-left:3px solid #e35929;font:12px/1.6 Arial,sans-serif">'
                              '<strong>English inspection report</strong><br>'
                              'Reviewed system phrases are translated. Operator-written region names, observations and notes '
                              'remain in their saved language. Any remaining non-English system descriptions are untranslated. '
                              'No new inspection, generation '
                              'or report revision was created.</aside>')

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1][0] == tag: self.stack.pop()
        self.parts[-1] = self.parts[-1][:-1] + '/>'

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][0] == tag: self.stack.pop()
        self.parts.append('</' + tag + '>')

    def handle_data(self, value):
        protected = any(p for _, p in self.stack)
        if not protected and self.stack and self.stack[-1][0] not in {'style', 'title'} and value.strip() not in self.preserve_texts:
            stripped = value.strip(); translated = self.words.get(stripped)
            if translated is None:
                # Preserve exact ROI/Rn/numeric identifiers, translate only reviewed prefixes.
                for old, new in [('현재 차수 · ROI v', 'Current revision · ROI v'),
                                 ('표시 영역(픽셀): ', 'Displayed area (pixels): '),
                                 ('검출 위치 수: ', 'Detection count: ')]:
                    if stripped.startswith(old) and re.fullmatch(r'[0-9 ·vR]+', stripped[len(old):]):
                        translated = new + stripped[len(old):]; break
            if translated is not None:
                value = value[:len(value)-len(value.lstrip())] + translated + value[len(value.rstrip()):]
                self.changed += 1
            elif re.search('[가-힣]', value):
                self.unmapped.add(hashlib.sha256(stripped.encode()).hexdigest())
        self.parts.append(value)

    def handle_entityref(self, value): self.parts.append('&' + value + ';')
    def handle_charref(self, value): self.parts.append('&#' + value + ';')
    def handle_comment(self, value): pass


class EnglishNamedPDF:
    """One trusted Root configuration; the browser supplies only photo/map/Rn.

    ``verify_host`` is mandatory and must verify the exact existing API owner,
    sources and STOP state, not merely TCP readiness. It must raise on failure.
    Caller must run this module in its existing verified private CPU Job.
    """
    def __init__(self, *, verify_host, dictionary_sha256, dictionary_file=None):
        need(callable(verify_host) and re.fullmatch('[0-9a-f]{64}', dictionary_sha256) is not None,
             'trusted_Root_configuration')
        self.verify_host = verify_host; self.dictionary_sha256 = dictionary_sha256
        self.dictionary_file = HERE / 'i18n.js' if dictionary_file is None else Path(dictionary_file).absolute()
        relative = self.dictionary_file.relative_to(HERE)
        need(relative.parts == ('i18n.js',) or
             (len(relative.parts) == 3 and relative.parts[0] == 'builds' and
              re.fullmatch('[0-9]{3}', relative.parts[1]) is not None and relative.parts[2] == 'report.js'),
             'Root_fixed_immutable_dictionary_path')
        self.lock = threading.Lock(); self.last_receipt = None
        phase_sources = self.verify()
        self.pdf = load_pdf_subset(phase_sources[PDF_NAME])
        helpers = []
        for name in ('mnc_harness/process_runner.py', 'profiles/reviewed-product-session-v7/ownership_v1.py'):
            mod = ModuleType('_English_named_' + Path(name).stem); mod.__file__ = str(ROOT / name)
            exec(compile(phase_sources[name], mod.__file__, 'exec'), mod.__dict__); helpers.append(mod)
        self.renderer = self.pdf.Renderer(ROOT / 'runtime/local-operator-redesign-English-PDF-v1',
            job_type=helpers[0]._WindowsJob, bind_cpu=helpers[1].bind_owned_CPU_two_processors, verify=self.verify_runtime)

    def verify_runtime(self):
        """Live exact owner/STOP checks; source bytes are checked at phase boundaries."""
        need(os.name == 'nt', 'Windows_private_Job_required')
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.IsProcessInJob.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int))
        member = ctypes.c_int()
        need(bool(kernel.IsProcessInJob(kernel.GetCurrentProcess(), None, ctypes.byref(member))) and bool(member.value),
             'existing_UI_private_Job_required')
        need(self.verify_host() in (None, True), 'source_owner_STOP_verifier')

    def verify(self):
        """A full source phase. Reuse these exact held bytes within this phase."""
        self.verify_runtime()
        sources = {name: fixed_bytes(ROOT / name, pin) for name, pin in PINS.items()}
        sources['i18n.js'] = fixed_bytes(self.dictionary_file, self.dictionary_sha256)
        return sources

    def get(self, path, *, kind, limit):
        # Paths are built exclusively below from canonical UUIDs and integers.
        uuid = r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}'
        allowed = (r'/api/operator-multi-roi/'+uuid+r'/r01-report/'+uuid+r'\?report_revision=[1-9][0-9]{0,6}&lang=ko',
                   r'/api/inspections/'+uuid+r'/image',
                   r'/api/operator-multi-roi/'+uuid+r'/semantic/'+uuid,
                   r'/api/operator-summary-report/'+uuid+'/'+uuid+r'\?report_revision=[1-9][0-9]{0,6}&lang=ko')
        need(type(path) is str and any(re.fullmatch(pattern, path) for pattern in allowed), 'fixed_readonly_route')
        connection = http.client.HTTPConnection('127.0.0.1', 8908, timeout=60)
        try:
            connection.request('GET', path, headers={'Host': '127.0.0.1:8908', 'Origin': 'http://127.0.0.1:8908',
                                                   'Accept-Encoding': 'identity', 'Cache-Control': 'no-store'})
            response = connection.getresponse()
            need(response.status == 200 and response.getheader('Content-Encoding') in (None, 'identity'), 'original_GET_response')
            need(response.getheader('Content-Type', '').split(';')[0].strip() == kind, 'original_GET_type')
            data = response.read(limit + 1); need(0 < len(data) <= limit, 'original_GET_bounds')
            return data
        finally:
            connection.close()

    def export(self, photo, mapping, rn):
        need(all(type(v) is str and str(UUID(v)) == v for v in (photo, mapping))
             and type(rn) is int and 1 <= rn <= 1000000, 'canonical_selected_saved_identity')
        need(self.lock.acquire(blocking=False), 'export_busy_no_retry')
        receipt = {'state': 'FAILED', 'UTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   'language': 'en', 'new_model_queries': 0, 'new_Codex_requests': 0, 'report_writes': 0,
                   'automatic_retry': False, 'operator_text_preserved': True}
        try:
            phase_sources = self.verify()
            path = '/api/operator-multi-roi/' + photo + '/r01-report/' + mapping + '?report_revision=' + str(rn) + '&lang=ko'
            before = json.loads(self.get(path, kind='application/json', limit=8*1024**2))
            value = before['mapping']; report = before['operator_report']; image = value['image']
            need(value['photo_id'] == photo and value['mapping_id'] == mapping and report['revision'] == rn
                 and before['current'] is True and type(value['bundle_revision']) is int
                 and value['bundle_revision'] >= 1, 'exact_current_saved_Rn')
            analysis = value['source_analysis_id']; need(type(analysis) is str and str(UUID(analysis)) == analysis, 'source_analysis')
            need(re.fullmatch('[0-9a-f]{64}', value['source_record_sha256']) is not None, 'original_source_record_binding')
            photo_png = self.get('/api/inspections/' + photo + '/image', kind='image/png', limit=64*1024**2)
            need(hashlib.sha256(photo_png).hexdigest() == image['image_sha256'], 'native_image_SHA')
            semantic = None
            if value['source_kind'] == 'semantic_mask':
                semantic = self.get('/api/operator-multi-roi/' + photo + '/semantic/' + analysis, kind='image/png', limit=64*1024**2)
            summary_path = '/api/operator-summary-report/' + photo + '/' + mapping + '?report_revision=' + str(rn) + '&lang=ko'
            fragment_bytes = self.get(summary_path, kind='text/html', limit=2*1024**2)
            fragment_sha256 = hashlib.sha256(fragment_bytes).hexdigest()
            fragment = fragment_bytes.decode('utf-8')
            css = '\n'.join(phase_sources[name].decode('utf-8') for name in
                            ('mnc_harness/roi_inspection_static/product-operator-roi-v1.css',
                             'mnc_harness/roi_inspection_static/product-multi-roi-v2.css'))
            document = self.pdf.static_document(before, language='ko', css=css, photo_png=photo_png,
                semantic_png=semantic, logo_png=phase_sources['mnc_harness/branding_static/mnc-electronics-logo.png'], fragment=fragment)
            preserve_texts = {str(row['name']) for row in value['regions']}
            preserve_texts.update(str(row['number']) + '. ' + str(row['name']) for row in value['regions'])
            parser = EnglishDocument(dictionary(phase_sources['i18n.js']), preserve_texts=preserve_texts)
            parser.feed(document.decode('utf-8')); parser.close()
            need(parser.bodies == parser.htmls == 1, 'static_English_document')
            document = ''.join(parser.parts).encode('utf-8')
            self.verify_runtime()
            need(digest(json.loads(self.get(path, kind='application/json', limit=8*1024**2))) == digest(before), 'pre_render_Rn_CAS')
            need(hashlib.sha256(self.get(summary_path, kind='text/html', limit=2*1024**2)).hexdigest() == fragment_sha256,
                 'pre_render_exact_summary_bytes_CAS')
            data = self.renderer(document)
            self.verify_runtime()
            need(digest(json.loads(self.get(path, kind='application/json', limit=8*1024**2))) == digest(before), 'final_Rn_CAS')
            need(hashlib.sha256(self.get(summary_path, kind='text/html', limit=2*1024**2)).hexdigest() == fragment_sha256,
                 'final_exact_summary_bytes_CAS')
            cleanup = self.renderer.last_receipt['cleanup']
            need(type(data) is bytes and data.startswith(b'%PDF-') and cleanup.get('cleanup_verified') is True
                 and type(cleanup.get('remaining_processes')) is int and cleanup['remaining_processes'] == 0, 'private_Job0')
            receipt.update(state='COMPLETE_ENGLISH_SYSTEM_TEXT_ORIGINAL_AUTHORED_PROSE', translated_phrases=parser.changed,
                           unmapped_original_system_text_count=len(parser.unmapped), saved_snapshot_sha256=digest(before),
                           saved_summary_bytes_sha256=fragment_sha256, preserved_region_titles=len(preserve_texts),
                           PDF_sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), cleanup=cleanup)
            self.verify()
            return data
        except BaseException as error:
            receipt['error_type'] = type(error).__name__
            raise
        finally:
            self.last_receipt = receipt
            try:
                out = ROOT / 'qa-output/local-operator-redesign-v1/english-named-pdf-receipts'
                out.mkdir(parents=True, exist_ok=True)
                with (out / (str(uuid4()) + '.json')).open('x', encoding='utf-8') as stream:
                    json.dump(receipt, stream, ensure_ascii=False, indent=2)
            finally:
                self.lock.release()
