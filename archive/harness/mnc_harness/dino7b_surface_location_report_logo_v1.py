"""Surface report header logo only; preserve frozen app, records and report body."""
from pathlib import Path
import hashlib,json,re
from starlette.responses import Response
from .company_branding_v2 import brand_html as frozen_brand_html

ROOT=Path(__file__).resolve().parents[1]
SELF='mnc_harness/dino7b_surface_location_report_logo_v1.py'
LAUNCHER='tools/run-dino7b_surface_location_report_logo_v1.py'
ANCHOR=re.compile(r'<header>(?=<p class="brand">(?:품질검사|KIỂM TRA CHẤT LƯỢNG)</p>)')


def logo_markup():
    # Reuse the frozen renderer's official asset SHA check and exact img markup.
    surrogate='<html><head></head><body><header class="document-header"><div></div></header></body></html>'
    branded=frozen_brand_html(surrogate)
    images=re.findall(r'<img class="mnc-company-logo"[^>]*>',branded)
    if len(images)!=1:raise ValueError('Surface_report_logo_existing_branding_contract')
    return images[0]


def add_report_logo(html):
    if ('<svg viewBox="0 0 2448 2048"' not in html or 'class="mnc-company-logo"' in html):return html
    if len(ANCHOR.findall(html))!=1:return html
    return ANCHOR.sub(lambda match:match.group(0)+logo_markup(),html,count=1)


def install_surface_report_logo(app,*,validate_presentation=None):
    if getattr(app.state,'surface_report_logo_v1',False):return app
    @app.middleware('http')
    async def surface_report_logo(request,call_next):
        response=await call_next(request)
        if (request.method!='GET' or not request.url.path.startswith('/api/inspections/')
            or not request.url.path.endswith('/report') or response.status_code!=200
            or 'text/html' not in response.headers.get('content-type','')
            or response.headers.get('content-encoding')):return response
        if validate_presentation is not None:validate_presentation()
        chunks=[chunk async for chunk in response.body_iterator]
        body=b''.join(chunk if isinstance(chunk,bytes) else chunk.encode('utf-8') for chunk in chunks)
        value=add_report_logo(body.decode('utf-8')).encode('utf-8')
        headers=dict(response.headers)
        for name in ('content-length','etag','content-md5'):headers.pop(name,None)
        return Response(value,status_code=response.status_code,headers=headers,background=response.background)
    app.state.surface_report_logo_v1=True
    return app


def create_app(data_dir,*,source_freeze,display_freeze,display_freeze_sha):
    path=Path(display_freeze);raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=display_freeze_sha:raise ValueError('Surface_logo_exact_display_freeze')
    extra=json.loads(raw)
    if extra['review_state']!='Root_reviewed_frozen_Surface_report_logo':raise ValueError('Surface_logo_Root_review_required')
    base=Path(source_freeze).resolve();base_raw=base.read_bytes();r=extra['base_freeze']
    if (Path(r['path']).resolve()!=base or hashlib.sha256(base_raw).hexdigest()!=r['sha256'] or len(base_raw)!=r['bytes']):
        raise ValueError('Surface_logo_same_frozen_app')
    if len(extra['source_pins'])!=2 or {r['path'] for r in extra['source_pins']}!={SELF,LAUNCHER}:
        raise ValueError('Surface_logo_exact_two_display_sources')
    def validate():
        if path.read_bytes()!=raw or base.read_bytes()!=base_raw:raise ValueError('Surface_logo_freeze_changed')
        for row in extra['source_pins']:
            body=(ROOT/row['path']).read_bytes()
            if len(body)!=row['bytes'] or hashlib.sha256(body).hexdigest()!=row['sha256']:raise ValueError('Surface_logo_source_changed')
    validate()
    from .dino7b_surface_location_api_v1 import create_app as frozen_create_app
    return install_surface_report_logo(frozen_create_app(data_dir,source_freeze=base),validate_presentation=validate)
