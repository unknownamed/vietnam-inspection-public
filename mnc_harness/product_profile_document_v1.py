"""Header-first profile document composition over an already qualified native report.

No reader, store, file, browser, model or service operations. The factory supplies
the frozen Fragment class and official brand_html function from checked sources.
Native snapshot/source/Rn CAS checks remain the caller's responsibility.
"""
import base64
import hashlib
from html import escape
from html.parser import HTMLParser

SELF = 'mnc_harness/product_profile_document_v1.py'
LOGO_SHA256 = 'cc2a5ce58254bcd1431fb7a7b401870e5c85d5ee710f4f9dd1bbf0b42b9beddf'
MARKER = '<!--product-profile-document-v1-->'
PROFILES = ('thread-conditional', 'surface-native9', 'team-amf', 'team-anmf')
VOID = frozenset(('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'))
TEAM_HEADER_STYLE = ('<style data-product-profile-header="v1">'
    '.document-header{border-top:4px solid #E35929;padding:4mm 0;margin-bottom:4mm;'
    'color:#231F20;break-inside:avoid-page}.document-header h1{margin:2mm 0;font-size:18pt}'
    '.document-header .brand{font-size:10pt}.document-header img{max-width:30mm;height:auto}'
    '@media print{.document-header{break-after:avoid-page}}</style>')


def require(value, code):
    if value is not True:
        raise ValueError('profile_document_' + code)


class _Structure(HTMLParser):
    """Locate source spans without serializing or changing original markup."""
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.lines = [0]
        self.lines.extend(i + 1 for i, value in enumerate(source) if value == '\n')
        self.stack = []
        self.main = []; self.body = []; self.head = []; self.headers = []; self.styles = []
        self.feed(source); self.close()
        require(not self.stack and len(self.main) == len(self.body) == len(self.head) == 1,
                'one_closed_document_main')
        for span in self.main + self.body + self.head + self.headers + self.styles:
            require(len(span) == 4, 'closed_source_span')
        b, m = self.body[0], self.main[0]
        require(b[1] <= m[0] < m[3] <= b[2]
                and not source[b[1]:m[0]].strip()
                and not source[m[3]:b[2]].strip(), 'main_is_body_content')

    def _source_offset(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        start = self._source_offset(); end = start + len(self.get_starttag_text())
        record = None
        if tag in ('main','body','head'):
            record = [start, end]; getattr(self, tag).append(record)
        elif tag == 'header':
            require(self.stack and self.stack[-1][0] == 'main', 'direct_native_header')
            record = [start, end]; self.headers.append(record)
        elif tag == 'style' and any(name == 'head' for name, _ in self.stack):
            record = [start, end]; self.styles.append(record)
        if tag not in VOID:
            self.stack.append((tag, record))

    def handle_startendtag(self, tag, attrs):
        require(tag not in ('html','head','body','main','header','style'), 'nonempty_structure')

    def handle_endtag(self, tag):
        require(self.stack and self.stack[-1][0] == tag, 'native_structure_nesting')
        _, span = self.stack.pop()
        if span is not None:
            start = self._source_offset(); end = self.source.find('>', start)
            require(end >= start, 'source_close_tag')
            span.extend((start, end + 1))


class _HeaderLogo(HTMLParser):
    def __init__(self, header):
        super().__init__(convert_charrefs=True); self.images = []
        self.feed(header); self.close()

    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            require(len(dict(attrs)) == len(attrs), 'logo_unique_attributes')
            self.images.append(dict(attrs).get('src'))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def _official_header(source, structure):
    require(len(structure.headers) == 1, 'one_original_header')
    header = structure.headers[0]; main = structure.main[0]
    require(main[1] <= header[0] < header[3] <= main[2]
            and not source[main[1]:header[0]].strip(), 'header_first_in_main')
    raw_header = source[header[0]:header[3]]
    images = _HeaderLogo(raw_header).images
    require(len(images) == 1 and type(images[0]) is str
            and images[0].startswith('data:image/png;base64,'), 'inline_official_logo')
    try:
        logo = base64.b64decode(images[0].split(',', 1)[1], validate=True)
    except (ValueError, TypeError):
        raise ValueError('profile_document_logo_encoding') from None
    require(hashlib.sha256(logo).hexdigest() == LOGO_SHA256, 'official_logo_source')
    return header


def _team_header(language, brand_html):
    require(callable(brand_html), 'trusted_brand_provider_required')
    title = '검사 보고서' if language == 'ko' else 'Báo cáo kiểm tra'
    label = '품질검사' if language == 'ko' else 'KIỂM TRA CHẤT LƯỢNG'
    stub = ('<!doctype html><html lang="' + language + '"><head><meta charset="utf-8">'
        '</head><body><main><header class="document-header"><div>'
        '<span class="brand">M&amp;C · ' + escape(label) + '</span><h1>' + escape(title)
        + '</h1></div></header></main></body></html>')
    branded = brand_html(stub)
    require(type(branded) is str and len(branded.encode('utf-8')) <= 256 * 1024,
            'bounded_official_brand_header')
    structure = _Structure(branded); header = _official_header(branded, structure)
    # Brand only the isolated header stub. Never let the existing branding
    # provider's placeholder/wording transforms touch the native inspection body.
    styles = ''.join(branded[a:d] for a, b, c, d in structure.styles)
    require('@import' not in styles.lower() and 'url(' not in styles.lower(),
            'self_contained_brand_styles')
    return branded[header[0]:header[3]], styles + TEAM_HEADER_STYLE


def compose_profile_document(native_document, generated_fragment, *, native_profile,
                             language, fragment_class, brand_html):
    """Return official header → generated summary → unchanged native content.

    Input must be the captured native document BEFORE the old <main> prepend.
    Thread/Surface header and all original bytes are preserved. Only no-header
    Team gets a code-owned localized header from the checked brand provider.
    Empty generated text is supported for native preview; no text is invented.
    """
    require(native_profile in PROFILES and language in ('ko','vi'), 'registered_profile_language')
    require(type(native_document) is bytes and 0 < len(native_document) <= 64 * 1024**2
            and type(generated_fragment) is str, 'document_input_types')
    require(callable(fragment_class), 'trusted_Fragment_required')
    source = native_document.decode('utf-8')
    require(MARKER not in source, 'not_already_composed')
    structure = _Structure(source)
    clean = fragment_class().finish(generated_fragment) if generated_fragment else ''
    require(type(clean) is str, 'filtered_fragment_type')
    if native_profile in ('thread-conditional','surface-native9'):
        header = _official_header(source, structure)
        if not clean:
            return native_document
        result = source[:header[3]] + MARKER + clean + source[header[3]:]
    else:
        require(not structure.headers, 'captured_Team_has_no_header')
        header, styles = _team_header(language, brand_html)
        main = structure.main[0]; head = structure.head[0]
        # Source offsets are applied from right to left. No native text,
        # image/geometry markup, report observation, Rn or CSP is rewritten.
        result = source[:main[1]] + header + MARKER + clean + source[main[1]:]
        result = result[:head[2]] + styles + result[head[2]:]
    return result.encode('utf-8')
