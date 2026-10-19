"""Local registration/reference metadata only, on the existing reviewed Team app.

This optional layer never proxies a supplied URL or opens a model/control route.
The existing original handlers retain image validation, CAS, history and explicit
reference confirmation. It must be explicitly authorized by a new Root entry.
"""
from uuid import UUID
from fastapi import HTTPException
from fastapi.responses import HTMLResponse, Response
from .team_amf_anmf_contract_v3 import ROOT, path, read, require
from .company_branding_v3 import brand_html
from .operator_api import MAX_UPLOAD_BYTES

SELF='mnc_harness/Team_photo_registration_api_v3.py'
HTML='mnc_harness/roi_inspection_static/Team-photo-registration-v4.html'
JS='mnc_harness/roi_inspection_static/Team-photo-registration-v4.js'
FILES=(SELF,HTML,JS)
PAGE='/photo-registration'
SCRIPT='/Team-photo-registration-v4.js'


def canonical_uuid(value):
    try:return str(UUID(value))==value
    except (ValueError,TypeError,AttributeError):return False


def positive_version(value):
    return (type(value)is str and 1<=len(value)<=7 and value.isascii()and value.isdecimal()
            and not value.startswith('0')and 1<=int(value)<=1_000_000)


def registration_route(route,method):
    """Exact small metadata allowlist; all other paths keep their old denial."""
    if route in (PAGE,SCRIPT,'/api/config'):return method=='GET'
    if route=='/api/inspections':return method=='POST'
    if route=='/api/roi-references':return method in ('GET','POST')
    pieces=route.split('/')
    if len(pieces)==5 and pieces[:3]==['','api','roi-references']:
        return method=='GET'and canonical_uuid(pieces[3])and positive_version(pieces[4])
    if len(pieces)==6 and pieces[:3]==['','api','roi-references']and pieces[5]=='photo':
        return method=='GET'and canonical_uuid(pieces[3])and positive_version(pieces[4])
    if len(pieces)not in (5,6)or pieces[:3]!=['','api','inspections']or not canonical_uuid(pieces[3]):return False
    if len(pieces)==5:
        return (pieces[4]=='roi'and method in ('GET','PUT'))or (pieces[4]in ('image','roi-reference-review')and method=='GET')
    return pieces[4]=='roi-reference-review'and ((pieces[5]in ('select','confirm')and method=='POST')or(pieces[5]=='edit'and method=='PUT'))


class RegistrationAdmissionASGI:
    """Reuse original shared admission/task ownership for exact metadata calls."""
    def __init__(self,outer,*,verify,authorized):
        require(authorized is True,'registration_explicit_new_local_metadata_authority')
        self.previous=outer;self.verify=verify
        original=outer.cached.original
        require(outer.gate is original.gate and outer.tasks is original.tasks and outer.app is original.app,
                'registration_same_original_gate_tasks_app')

    def __getattr__(self,name):return getattr(self.previous,name)

    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or not registration_route(scope.get('path',''),scope.get('method','')):
            return await self.previous(scope,receive,send)
        headers={key.lower():value for key,value in scope.get('headers',[])}
        base_local=(scope.get('client',('',0))[0]in ('127.0.0.1','::1')and headers.get(b'host')==b'127.0.0.1:8905')
        ordinary=(headers.get(b'origin')in (None,b'http://127.0.0.1:8905')
                  and headers.get(b'sec-fetch-site')in (None,b'same-origin',b'none'))
        # Initial address/navigation from another origin may show this fixed,
        # data-free HTML. No configuration, photo/reference data, script or
        # mutation inherits the document exception; writes stay same-origin.
        entry_document=(scope.get('method')=='GET'and scope.get('path')==PAGE
            and scope.get('query_string',b'')==b''and headers.get(b'origin')is None
            and headers.get(b'sec-fetch-site')==b'cross-site'
            and headers.get(b'sec-fetch-mode')==b'navigate'
            and headers.get(b'sec-fetch-dest')==b'document')
        if not(base_local and(ordinary or entry_document)):
            return await self.previous.reply(send,403,{'code':'registration_local_same_origin_only'})
        try:self.verify()
        except BaseException:
            return await self.previous.reply(send,503,{'code':'registration_source_unqualified'})
        method=scope.get('method','');limit=(MAX_UPLOAD_BYTES+128*1024)if scope.get('path')=='/api/inspections'else 16*1024
        if method in ('POST','PUT'):
            length=headers.get(b'content-length')
            if length is not None and (not 1<=len(length)<=10 or not length.isascii()or not length.isdigit()or int(length)>limit):
                return await self.previous.reply(send,413,{'code':'registration_body_too_large'})
        total=0
        async def bounded_receive():
            nonlocal total
            message=await receive()
            if message['type']=='http.request':
                total+=len(message.get('body',b''))
                if total>limit:raise HTTPException(413,'registration_body_too_large')
            return message
        return await self.previous.cached.original._shield_team(scope,bounded_receive,send)


def install_registration_page(outer,*,verify,source_pins,authorized):
    """Attach to the one existing Store/manual journal; never create a model."""
    require(authorized is True and callable(verify),'registration_explicit_metadata_layer')
    rows={str(path(row['path'])):row for row in source_pins}
    require(len(source_pins)==len(rows)==3 and set(rows)=={str(ROOT/name)for name in FILES},'registration_exact_three_sources')
    inner=outer.app
    require(inner.state.store is inner.state.manual_roi.store,'registration_same_existing_manual_store')
    require(not any(getattr(route,'path','')in (PAGE,SCRIPT)for route in inner.routes),'registration_not_already_installed')
    verify()
    @inner.get(PAGE)
    def page():
        verify();body=read(rows[str(ROOT/HTML)]).decode('utf-8')
        return HTMLResponse(brand_html(body),headers={'Cache-Control':'no-store'})
    @inner.get(SCRIPT)
    def script():
        verify();return Response(read(rows[str(ROOT/JS)]),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    return RegistrationAdmissionASGI(outer,verify=verify,authorized=authorized)
