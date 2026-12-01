"""Small fixed landing on the existing local app; never an API proxy."""
from fastapi.responses import HTMLResponse, Response
from .company_branding_v3 import brand_html
from .team_amf_anmf_contract_v4 import ROOT, path, read, require

SELF='mnc_harness/product_start_v1.py'
HTML='mnc_harness/roi_inspection_static/product-start-v1.html'
JS='mnc_harness/roi_inspection_static/product-start-v1.js'
FILES=(SELF,HTML,JS)
PAGE='/product-start'
SCRIPT='/product-start-v1.js'
REGISTERED_SCOPE={'surface-profile':'surface-native9','thread-profile':'thread-conditional',
    'team-amf':'AMF','team-anmf':'ANMF','company_part_number':False,
    'material_process_assertion':False,'automatic_photo_identification':False}


def install_product_start(outer,*,verify,source_pins,authorized):
    require(authorized is True and callable(verify),'product_start_explicit_new_Root_authority')
    rows={str(path(row['path'])):row for row in source_pins}
    require(len(rows)==len(source_pins)==3 and set(rows)=={str(ROOT/n)for n in FILES},'product_start_exact_three_sources')
    inner=outer.app
    require(not any(getattr(route,'path','')in(PAGE,SCRIPT)for route in inner.routes),'product_start_once')
    verify()
    @inner.get(PAGE)
    def page():
        verify();return HTMLResponse(brand_html(read(rows[str(ROOT/HTML)]).decode('utf-8')),headers={'Cache-Control':'no-store'})
    @inner.get(SCRIPT)
    def script():
        verify();return Response(read(rows[str(ROOT/JS)]),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    return ProductStartAdmission(outer)


class ProductStartAdmission:
    def __init__(self,outer):
        self.outer=outer;original=outer.cached.original
        require(outer.gate is original.gate and outer.tasks is original.tasks and outer.app is original.app,'product_start_same_owner_shield')
    def __getattr__(self,name):return getattr(self.outer,name)
    async def __call__(self,scope,receive,send):
        route=scope.get('path','')
        if scope['type']!='http'or scope.get('method')!='GET'or route not in(PAGE,SCRIPT):return await self.outer(scope,receive,send)
        headers={k.lower():v for k,v in scope.get('headers',[])}
        local=scope.get('client',('',0))[0]in('127.0.0.1','::1')and headers.get(b'host')==b'127.0.0.1:8908'
        same=headers.get(b'origin')in(None,b'http://127.0.0.1:8908')and headers.get(b'sec-fetch-site')in(None,b'none',b'same-origin')
        entry=(route==PAGE and not scope.get('query_string')and headers.get(b'origin')is None
            and headers.get(b'sec-fetch-site')==b'cross-site'and headers.get(b'sec-fetch-mode')==b'navigate'and headers.get(b'sec-fetch-dest')==b'document')
        if not(local and(same or entry)):return await self.outer.reply(send,403,{'code':'product_start_local_only'})
        try:self.outer.verify()
        except BaseException:return await self.outer.reply(send,503,{'code':'product_start_source_unqualified'})
        return await self.outer.cached.original._shield_team(scope,receive,send)
