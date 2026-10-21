"""Optional company branding layer; never changes inspection or inference data.

Original logo bytes are retained from the company website. Existing frozen
apps remain unchanged; a new entry point may install this presentation layer.
"""
from __future__ import annotations

import base64
import hashlib
from pathlib import Path

from starlette.responses import Response

LOGO = Path(__file__).with_name('branding_static') / 'mnc-electronics-logo.png'
LOGO_SHA256 = 'cc2a5ce58254bcd1431fb7a7b401870e5c85d5ee710f4f9dd1bbf0b42b9beddf'
MARKER = 'data-mnc-company-branding="v1"'
STYLE = '''<style data-mnc-company-branding="v1">
.mnc-company-logo{width:116px;height:auto;object-fit:contain;flex-shrink:0;background:#fff;padding:4px 6px;border-radius:3px}
.app-header .brand{display:flex;align-items:center;gap:12px}
.document-header .mnc-company-logo{display:block;margin-bottom:10px;padding:0;background:transparent}
@media(max-width:600px){.app-header .mnc-company-logo{width:92px}.app-header .brand{gap:8px}}
@media print{.document-header .mnc-company-logo{width:96px}}
</style>'''


def brand_html(html: str) -> str:
    """Decorate existing supported headers without inventing inspection content."""
    if MARKER in html:
        return html
    raw = LOGO.read_bytes()
    if hashlib.sha256(raw).hexdigest() != LOGO_SHA256:
        raise ValueError('company_logo_source_changed')
    image = ('<img class="mnc-company-logo" alt="M&amp;C Electronics" '
             'width="145" height="61" src="data:image/png;base64,'
             + base64.b64encode(raw).decode('ascii') + '">')
    if '<span class="brand-name">' in html:
        html = html.replace('<span class="brand-name">', image + '<span class="brand-name">', 1)
    elif '<header class="document-header"><div>' in html:
        html = html.replace('<header class="document-header"><div>',
                            '<header class="document-header"><div>' + image, 1)
    else:
        return html
    return html.replace('</head>', STYLE + '</head>', 1)


def install_company_branding(app):
    """Wrap HTML headers only; API JSON and model execution are untouched."""
    if getattr(app.state, 'company_branding_v1', False):
        return app

    @app.middleware('http')
    async def company_header(request, call_next):
        response = await call_next(request)
        path = request.url.path
        selected = path == '/' or (path.startswith('/api/inspections/') and path.endswith('/report'))
        if (not selected or request.method != 'GET' or response.status_code != 200
                or 'text/html' not in response.headers.get('content-type', '')
                or response.headers.get('content-encoding')):
            return response
        chunks = [chunk async for chunk in response.body_iterator]
        body = b''.join(chunk if isinstance(chunk, bytes) else chunk.encode('utf-8') for chunk in chunks)
        html = body.decode('utf-8')
        branded = brand_html(html)
        headers = dict(response.headers)
        for name in ('content-length', 'etag', 'content-md5'):
            headers.pop(name, None)
        return Response(branded.encode('utf-8'), status_code=response.status_code,
                        headers=headers, background=response.background)

    app.state.company_branding_v1 = True
    return app
