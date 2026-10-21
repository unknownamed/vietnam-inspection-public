"""Opt-in M&C presentation only; preserve API values and inspection records."""
from __future__ import annotations

import base64
import hashlib
import re

from starlette.responses import Response
from .company_branding_v1 import LOGO, LOGO_SHA256

MARKER = 'data-mnc-company-branding="v2"'
STYLE = '''<style data-mnc-company-branding="v2">
:root{--ink:#231F20;--ink-subtle:#635D5A;--muted:#79716D;--paper:#fff;--surface:#F5F4F3;--surface-raised:#FAF9F8;--line:#E6E1DE;--line-strong:#CEC6C1;--navy:#231F20;--accent:#B94014;--accent-dark:#96330F;--accent-soft:#FFF0E9;--brand-orange:#E35929;--shadow:0 12px 40px #231F2014;color:#231F20;background:#F5F4F3}
.mnc-company-logo{display:block;width:116px;height:auto;object-fit:contain;flex-shrink:0;background:#fff;padding:4px 6px;border-radius:3px}
.app-header{border-top:4px solid #E35929;height:80px;background:#fff}.app-header .brand{display:flex;align-items:center;gap:16px}.app-header .brand-name{font-size:18px;color:#231F20}.app-header .brand-name>span{font-size:11px;letter-spacing:0}
.button.primary{background:#B94014;color:#fff}.button.primary:hover:not(:disabled){background:#96330F}.button.primary:disabled{background:#D7CEC9;color:#514842;opacity:1}.button.secondary{color:#231F20;border-color:#CEC6C1}.roi-row.active,.roi-work-row.active{background:#FFF0E9;border-color:#E35929}.roi-viewer{background:#ECE9E7}.roi-center>section.roi-note{background:#fff;border:1px solid #E6E1DE;border-left:3px solid #E35929;padding:11px 13px;margin:0 0 18px}.roi-detail>section:empty,#message:empty,#rrStatus:empty,#rrMetadata:empty{display:none}.reference-review-v1 #rrPreview{background:#F5F4F3}.reference-review-v1 summary{color:#B94014}.app-footer{background:#fff}
.document-header{border-top-color:#E35929;border-bottom-color:#E6E1DE}.document-header .mnc-company-logo{margin-bottom:12px;padding:0}.document-header .brand,.number,.confidence,a{color:#B94014}.document-header h1{color:#231F20}.decision,.finding{border-color:#E6E1DE}.decision{background:#FAF9F8}dt,h3,.origin,small,footer{color:#635D5A}.state{border-color:#CEC6C1;color:#514842}.meta,.finding,.review-note,footer{border-color:#E6E1DE}
@media(max-width:600px){.app-header{padding:0 17px}.app-header .mnc-company-logo{width:94px}.app-header .brand{gap:10px}.app-header .brand-name{font-size:15px}}
@media print{.document-header .mnc-company-logo{width:96px}:root{background:#fff}}
</style>'''

# Only whole placeholder sections are removed. Required controls, review status,
# validation limitations and actual observations are not recategorized.
_EMPTY_SECTION = re.compile(
    r'<section(?:\s[^>]*)?>\s*<h([23])(?:\s[^>]*)?>[^<]*</h\1>\s*'
    r'(?:(?:<p(?:\s[^>]*)?>\s*</p>)|(?:<ul(?:\s[^>]*)?>\s*</ul>)|\s)*</section>',
    re.IGNORECASE,
)
_PLACEHOLDER_SECTION = re.compile(
    r'<section(?:\s[^>]*)?>\s*<h3(?:\s[^>]*)?>[^<]*</h3>\s*'
    r'<p(?:\s[^>]*)?>\s*(?:미확인|근거 없음|신뢰도 0(?:\.0)?%|자료 부족으로 표시하지 않음|'
    r'Chưa xác định|Không có căn cứ|Độ tin cậy 0(?:\.0)?%)\s*</p>\s*</section>',
    re.IGNORECASE,
)


def brand_html(html: str) -> str:
    """Decorate supported HTML only; source image and record data stay intact."""
    if MARKER in html:
        return html
    raw = LOGO.read_bytes()
    if hashlib.sha256(raw).hexdigest() != LOGO_SHA256:
        raise ValueError('company_logo_source_changed')
    image = ('<img class="mnc-company-logo" alt="M&amp;C Electronics" '
             'width="145" height="61" src="data:image/png;base64,'
             + base64.b64encode(raw).decode('ascii') + '">')
    if '<span class="brand-name">' in html:
        html = html.replace('<span class="brand-name">', image+'<span class="brand-name">', 1)
    elif '<header class="document-header"><div>' in html:
        html = html.replace('<header class="document-header"><div>',
                            '<header class="document-header"><div>'+image, 1)
    else:
        return html
    html = _PLACEHOLDER_SECTION.sub('', _EMPTY_SECTION.sub('', html))
    return html.replace('</head>', STYLE+'</head>', 1)


def install_company_branding(app, *, validate_presentation=None):
    """Decorate home/reports only. Do not touch API JSON or mutation handlers."""
    if getattr(app.state, 'company_branding_v2', False):
        return app

    @app.middleware('http')
    async def company_presentation(request, call_next):
        response = await call_next(request)
        path = request.url.path
        selected = path == '/' or (path.startswith('/api/inspections/') and path.endswith('/report'))
        if (not selected or request.method != 'GET' or response.status_code != 200
                or 'text/html' not in response.headers.get('content-type', '')
                or response.headers.get('content-encoding')):
            return response
        if validate_presentation is not None:
            validate_presentation()
        chunks = [chunk async for chunk in response.body_iterator]
        body = b''.join(chunk if isinstance(chunk, bytes) else chunk.encode('utf-8') for chunk in chunks)
        branded = brand_html(body.decode('utf-8'))
        headers = dict(response.headers)
        for name in ('content-length', 'etag', 'content-md5'):
            headers.pop(name, None)
        return Response(branded.encode('utf-8'), status_code=response.status_code,
                        headers=headers, background=response.background)

    app.state.company_branding_v2 = True
    return app
