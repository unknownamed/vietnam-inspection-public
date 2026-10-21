"""Fixed Surface/Thread saved-report GET adapter in an existing local app.

No server, original app, Store, engine or controller is constructed. The original
8901/8801 apps remain the sole inspection/editing authority. Only their already
reviewed report metadata and exact saved-preview GETs are read. Missing Root
source/owner/catalogue bindings deny before any loopback connection.
"""
import asyncio
import base64
import ctypes
from ctypes import wintypes
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import re
from pathlib import Path
from types import FunctionType
from urllib.parse import quote
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from uuid import UUID

from fastapi.responses import HTMLResponse, JSONResponse, Response

SELF='mnc_harness/original_saved_report_downloads_v6.py'
JS='mnc_harness/roi_inspection_static/original-saved-report-downloads-v4.js'
CSS='mnc_harness/roi_inspection_static/editable_report_v3.css'
ORIGINAL='mnc_harness/editable_report_v5.py'
PREFIX='/api/local-saved-reports'
PORTS={'surface-native9':8901,'thread-conditional':8801}


def original_owner_verifier(*,read_source,helper,windows_api):
    """Read-only native join; never reopens or claims the original Job handle.

    Exact Job assignment is historical ready evidence. Current PID/start/SID,
    executable, affinity, any-Job membership and fixed TCP listener are reread.
    """
    def current(scope,binding):
        handle=None;api=None
        try:
            ready=json.loads(read_source(binding['ready']))
            owner=ready.get('owner_session_id',ready.get('session_id'))
            require(owner==binding['original_owner_session_id']and ready['port']==PORTS[scope],'original_ready_owner_port')
            expected=ready['listener_identity'];require(expected['is_in_our_private_Job']is True,'original_historical_Job_assignment')
            # The existing helper has a fixed global PORT. A private globals
            # copy avoids mutating that frozen module or cross-scope races.
            namespace=dict(helper.listener_pids.__globals__);namespace['PORT']=PORTS[scope]
            listeners=FunctionType(helper.listener_pids.__code__,namespace)()
            require(listeners=={expected['pid']},'single_exact_original_listener')
            api=windows_api();k=api.kernel
            k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
            handle=k.OpenProcess(0x1000|0x100000,False,expected['pid']);require(bool(handle),'original_PID_open')
            require(k.WaitForSingleObject(handle,0)==0x102 and api.owner_sid(handle)==expected['owner_sid'],'original_live_SID')
            created,exited,system,user=(wintypes.FILETIME()for _ in range(4))
            require(bool(k.GetProcessTimes(handle,ctypes.byref(created),ctypes.byref(exited),ctypes.byref(system),ctypes.byref(user))),'original_start_read')
            require((created.dwHighDateTime<<32)|created.dwLowDateTime==expected['process_created_filetime'],'original_start_exact')
            k.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
            k.QueryFullProcessImageNameW.restype=wintypes.BOOL
            name=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(len(name))
            require(bool(k.QueryFullProcessImageNameW(handle,0,name,ctypes.byref(size)))and Path(name.value).resolve()==Path(expected['executable']).resolve(),'original_exact_executable')
            k.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)];k.GetProcessAffinityMask.restype=wintypes.BOOL
            mask,system_mask=ctypes.c_size_t(),ctypes.c_size_t()
            require(bool(k.GetProcessAffinityMask(handle,ctypes.byref(mask),ctypes.byref(system_mask)))and mask.value==expected['CPU_affinity_mask'],'original_CPU_affinity')
            member=wintypes.BOOL();require(bool(k.IsProcessInJob(handle,None,ctypes.byref(member)))and member.value!=0,'original_current_any_Job')
            return True
        except Exception:return False
        finally:
            if handle and api is not None:api.kernel.CloseHandle(handle)
    return current


class MachinePhoto(HTMLParser):
    def __init__(self):super().__init__();self.images=[];self.decisions=[];self.active=False;self.metadata=[];self.meta=None
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='img'and attrs.get('src','').startswith('data:image/png;base64,'):
            self.images.append(base64.b64decode(attrs['src'].split(',',1)[1],validate=True))
        if tag=='p'and attrs.get('class')=='er-decision':self.active=True
        if tag in('dt','dd'):self.meta=tag;self.metadata.append([tag,''])
    def handle_endtag(self,tag):
        if tag=='p':self.active=False
        if tag in('dt','dd'):self.meta=None
    def handle_data(self,data):
        if self.active:self.decisions.append(data)
        if self.meta:self.metadata[-1][1]+=data


def fixed_named_GET(path,limit):
    """Only original Surface saved map/Rn and same assessment report."""
    patterns=(r'/api/operator-multi-roi/[0-9a-f-]{36}/report/[0-9a-f-]{36}(?:\?report_revision=[1-9][0-9]{0,6})?',
              r'/api/inspections/[0-9a-f-]{36}/report\?assessment_id=[0-9a-f-]{36}&lang=(?:ko|vi)')
    require(any(re.fullmatch(pattern,path)is not None for pattern in patterns),'fixed_Surface_named_read_route')
    url='http://127.0.0.1:8901'+path
    with build_opener(ProxyHandler({}),NoRedirect()).open(Request(url,method='GET',headers={'Cache-Control':'no-store'}),timeout=30)as response:
        require(response.status==200 and response.geturl()==url,'same_named_original_response')
        raw=response.read(limit+1);require(len(raw)<=limit,'named_bounded_response')
        return raw,response.headers.get_content_type()


class SurfaceNamedReports:
    """The Surface BundleStore Rn namespace, never editable-report Rn substitution."""
    def __init__(self,grant,*,authorized=False,verify,check_original_owner,read_source,transport=fixed_named_GET):
        require(authorized is True and grant.get('review_state')=='Root_reviewed_original_saved_report_downloads_v1'
            and grant.get('new_model_authority')is False and grant.get('original_report_writes')is False
            and grant.get('automatic_query')is False and grant.get('arbitrary_upstream')is False
            and grant.get('local_port')==8908,'named_Root_readonly_grant')
        self.grant=grant;self.verify_source=verify;self.owner=check_original_owner;self.read_source=read_source
        self.transport=transport;self.records=grant.get('surface_named_records');self.binding=grant.get('original_bindings',{}).get('surface-native9')
        require(type(self.binding)is dict and set(self.binding)=={'original_owner_session_id','registration','ready'}
            and type(self.records)is list and len(self.records)>0,'named_original_owner_and_catalogue')
        for row in self.records:
            require(type(row)is dict and set(row)=={'photo','mapping','analysis','name','bundle_revision','source_record_sha256','image_sha256'},'named_closed_catalogue_row')
            require(all(str(UUID(row[k]))==row[k]for k in('photo','mapping','analysis'))and type(row['bundle_revision'])is int and row['bundle_revision']>=1,'named_exact_original_identity')
            require(all(re.fullmatch('[0-9a-f]{64}',row[k])for k in('source_record_sha256','image_sha256')),'named_sealed_record_image')
            require(type(row['name'])is str and 0<len(row['name'].strip())<=120 and not any(c in row['name']for c in '/\\\r\n')
                and re.search(r'[0-9a-f]{8}-[0-9a-f-]{27}',row['name'],re.I)is None,'named_human_photo_name')
        require(len({(r['photo'],r['mapping'])for r in self.records})==len(self.records),'named_unique_mapping')
        self.verify()
    def verify(self):
        self.verify_source()
        for key in('registration','ready'):self.read_source(self.binding[key])
    def verify_selected(self,index):
        self.verify();self.row(index)
        if self.owner('surface-native9',self.binding)is not True:raise ScopeUnavailable('named_current_original_owner')
    def row(self,index):
        require(type(index)is int and 1<=index<=len(self.records),'named_catalogue_index');return self.records[index-1]
    def metadata(self,index,revision=None):
        self.verify_selected(index);row=self.row(index)
        path='/api/operator-multi-roi/'+row['photo']+'/report/'+row['mapping']
        if revision is not None:
            require(type(revision)is int and 1<=revision<=1000000,'named_saved_Rn');path+='?report_revision='+str(revision)
        raw,kind=self.transport(path,8*1024**2);require(kind=='application/json','named_metadata_JSON');value=json.loads(raw)
        require(type(value)is dict and set(value)=={'mapping','operator_report','operator_report_history','current'},'named_original_report_DTO')
        m=value['mapping']
        require(m['photo_id']==row['photo']and m['mapping_id']==row['mapping']and m['source_analysis_id']==row['analysis']
            and m['bundle_revision']==row['bundle_revision']and m['source_record_sha256']==row['source_record_sha256']
            and m['image']['image_sha256']==row['image_sha256']and m['source_kind']=='native_locations'
            and m['coverage']=='whole_image_analysis_mapped'and m['independent_region_inference']is False
            and len(m['regions'])>=2 and type(value['current'])is bool,'named_exact_native9_mapping_source_scope')
        require(type(value['operator_report']['revision'])is int and (revision is None or value['operator_report']['revision']==revision),'named_exact_Rn')
        return value
    def catalogue(self):
        self.verify();return {'items':[{'index':n,'scope':'surface-native9','name':v['name']}for n,v in enumerate(self.records,1)]}
    def public_metadata(self,index):
        value=self.metadata(index);return {'name':self.row(index)['name'],'scope':'surface-native9',
            'revisions':[{'revision':n}for n in sorted(value['operator_report_history'])]}
    def snapshot(self,index,revision,language):
        require(language in('ko','vi'),'named_language');before=self.metadata(index,revision);row=self.row(index)
        path='/api/inspections/'+row['photo']+'/report?assessment_id='+row['analysis']+'&lang='+language
        raw,kind=self.transport(path,24*1024**2);require(kind=='text/html','same_original_native9_report')
        parsed=MachinePhoto();parsed.feed(raw.decode('utf-8'));parsed.close()
        matches=[png for png in parsed.images if hashlib.sha256(png).hexdigest()==row['image_sha256']]
        require(len(matches)==1 and len(parsed.decisions)==1,'named_same_original_photo_decision')
        expected=('불량 의심','정상 기준 범위')if language=='ko'else('Nghi ngờ lỗi','Trong ngưỡng bình thường')
        require(parsed.decisions[0]in expected,'named_original_boolean_label')
        require(len(parsed.metadata)%2==0 and all(parsed.metadata[i][0]=='dt'and parsed.metadata[i+1][0]=='dd'for i in range(0,len(parsed.metadata),2)),'original_public_metadata_pairs')
        after=self.metadata(index,revision);require(before==after,'named_final_mapping_Rn_CAS')
        return {**before,'mode':'surface-named','scope':'surface-native9','name':row['name'],'revision':revision,'language':language,
            'photo_png':matches[0],'machine_decision':parsed.decisions[0],
            'machine_metadata':[(parsed.metadata[i][1],parsed.metadata[i+1][1])for i in range(0,len(parsed.metadata),2)]}


class ReportCatalogue:
    """One finite selector over the two existing, distinct report ledgers."""
    def __init__(self,grant,*,authorized=False,verify,check_original_owner,read_source):
        require(authorized is True,'catalogue_Root_reviewed')
        kwargs=dict(authorized=authorized,verify=verify,check_original_owner=check_original_owner,read_source=read_source)
        self.readers=[]
        if grant.get('records'):self.readers.append(OriginalReports(grant,**kwargs))
        if grant.get('surface_named_records'):self.readers.append(SurfaceNamedReports(grant,**kwargs))
        require(len(self.readers)>0,'catalogue_missing_no_network')
        self.items=[(reader,n)for reader in self.readers for n in range(1,len(reader.records)+1)]
    def verify(self):
        for reader in self.readers:reader.verify()
    def pair(self,index):
        require(type(index)is int and 1<=index<=len(self.items),'combined_catalogue_index');return self.items[index-1]
    def catalogue(self):
        self.verify();items=[]
        for index,(reader,n)in enumerate(self.items,1):
            row=reader.row(n);items.append({'index':index,'name':row['name'],'scope':row.get('scope','surface-native9')})
        return {'items':items,'saved_only':True,'inspection_and_editing_remain_original':True}
    def public_metadata(self,index):
        reader,n=self.pair(index)
        try:return reader.public_metadata(n)
        except ScopeUnavailable:
            row=reader.row(n)
            return {'name':row['name'],'scope':row.get('scope','surface-native9'),
                    'blocked':True,'state':'original_scope_unavailable','revisions':[]}
    def snapshot(self,index,revision,language):
        reader,n=self.pair(index);return reader.snapshot(n,revision,language)


class ScopeUnavailable(ValueError):
    """Selected native owner unknown; never suppresses a source/authority error."""


def require(value,code):
    if value is not True:raise ValueError('original_saved_PDF_'+code)


def sha(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError('original_saved_PDF_no_redirect')



def result_identifier(value,scope):
    """Preserve original Thread result key; never normalize to another directory."""
    if type(value)is not str:return False
    canonical=re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',value)is not None
    return canonical or (scope=='thread-conditional'and re.fullmatch(r'[0-9a-f]{32}',value)is not None)


def fixed_GET(scope,path,limit):
    """No caller URL/headers/body/command, no proxy, credentials or POST."""
    require(scope in PORTS,'fixed_scope')
    match=re.fullmatch(r'/api/editable-reports/([0-9a-f-]{36})/([0-9a-f-]{36}|[0-9a-f]{32})(?:/preview\?lang=(?:ko|vi)&revision=[1-9][0-9]{0,6})?',path)
    require(match is not None and str(UUID(match[1]))==match[1]and result_identifier(match[2],scope),'fixed_original_read_route')
    url='http://127.0.0.1:'+str(PORTS[scope])+path
    request=Request(url,method='GET',headers={'Accept':'application/json,text/html','Cache-Control':'no-store'})
    opener=build_opener(ProxyHandler({}),NoRedirect())
    with opener.open(request,timeout=30)as response:
        require(response.status==200 and response.geturl()==url,'same_fixed_original_response')
        raw=response.read(limit+1);require(len(raw)<=limit,'bounded_response')
        return raw,response.headers.get_content_type()


class StaticPreview(HTMLParser):
    """Validate original self-contained report, not arbitrary browser HTML."""
    tags={'html','head','meta','title','style','body','main','header','section','h1','h2','h3','h4','p',
          'dl','dt','dd','div','img','svg','rect','ul','li','footer','br','strong','span'}
    def handle_starttag(self,tag,attrs):
        require(tag in self.tags,'preview_tag')
        for key,value in attrs:
            require(not key.lower().startswith('on')and key not in ('href','srcset','formaction'),'preview_active_attribute')
            if key=='src':require(tag=='img'and value.startswith('data:image/png;base64,'),'inline_PNG_only')
            if key=='style':require('url('not in value.lower(),'no_style_resource')
    def handle_decl(self,decl):require(decl.lower()=='doctype html','HTML_declaration')


def self_contained(original,css,*,scope,language):
    """Reuse exact preview HTML/SVG/print CSS; only inline its fixed CSS link."""
    require(scope in PORTS and language in ('ko','vi'),'preview_scope_language')
    link='<link rel="stylesheet" href="/editable-report-v3.css">'
    require(original.count(link)==1 and original.count('</head>')==1,'original_preview_structure')
    require('@import'not in css.lower()and 'url('not in css.lower()and '</style'not in css.lower(),'fixed_inline_style')
    html=original.replace(link,'<style>'+css+'</style>',1)
    if scope=='thread-conditional':
        labels=('표면까지 이어진 나사산 결함','나사산에만 있는 결함')if language=='ko'else('Lỗi ren lan lên bề mặt','Lỗi chỉ ở ren')
        require(sum(html.count('<p class="er-decision">'+escape(v)+'</p>')for v in labels)==1,'original_supported_Thread_type')
        html=html.replace('<h2>'+('검사 결과'if language=='ko'else'Kết quả kiểm tra')+'</h2>',
                          '<h2>'+('유형'if language=='ko'else'Loại lỗi')+'</h2>',1)
        marker='</dl></section><section>'
        require(html.count(marker)==1,'original_Thread_result_section')
        cause=('나사산의 손상 형태는 가공·취급 중 접촉이나 국부 하중과 관련됐을 수 있습니다.'if language=='ko'else
               'Dạng hư hại của ren có thể liên quan đến tiếp xúc hoặc tải cục bộ khi gia công, thao tác.')
        action=('확정 영역을 확대하고 조명 방향을 바꿔 나사산과 인접 표면의 손상 범위를 비교하세요. 필요하면 허용된 나사 게이지·치수 검사로 기능 적합성을 확인하세요.'if language=='ko'else
                'Phóng đại vùng đã xác nhận và đổi hướng chiếu sáng để so sánh phạm vi trên ren và bề mặt lân cận. Khi cần, kiểm tra độ phù hợp bằng dưỡng ren hoặc phép đo được phép.')
        content='<h3>'+('원인'if language=='ko'else'Nguyên nhân')+'</h3><p>'+cause+'</p><h3>'+('조치'if language=='ko'else'Biện pháp')+'</h3><p>'+action+'</p>'
        html=html.replace(marker,'</dl>'+content+'</section><section>',1)
    # Saved prose, report revision, author/time, native image and overlay remain.
    # These are heading replacements only, never a mutation of saved fields.
    for before,after in ({'원인 검토':'원인','조치':'조치'}if language=='ko'else{'Xem xét nguyên nhân':'Nguyên nhân','Biện pháp':'Biện pháp'}).items():
        html=html.replace('<h3>'+escape(before)+'</h3>','<h3>'+escape(after)+'</h3>')
    html=html.replace('</head>','<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; font-src \'none\'; base-uri \'none\'; form-action \'none\'"></head>',1)
    require('<script'not in html.lower()and '<iframe'not in html.lower()and '<link'not in html.lower(),'no_executable_preview')
    p=StaticPreview();p.feed(html);p.close()
    return html.encode('utf-8')


class OriginalReports:
    def __init__(self,grant,*,authorized=False,verify,check_original_owner,read_source,transport=fixed_GET):
        # This is a distinct Root display grant, never a private query/public flag.
        require(authorized is True and type(grant)is dict
            and grant.get('review_state')=='Root_reviewed_original_saved_report_downloads_v1'
            and grant.get('new_model_authority')is False and grant.get('original_report_writes')is False
            and grant.get('automatic_query')is False and grant.get('arbitrary_upstream')is False,'explicit_Root_readonly_grant')
        require(all(callable(v)for v in (verify,check_original_owner,read_source)),'fixed_reviewed_callbacks')
        require(grant.get('local_port')==8908,'existing_local_app_8908_only')
        self.grant=grant;self.verify_source=verify;self.owner=check_original_owner;self.read_source=read_source
        self.transport=transport;self.records=grant.get('records');self.bindings=grant.get('original_bindings')
        require(type(self.records)is list and self.records and type(self.bindings)is dict and set(self.bindings)<=set(PORTS),'Root_catalogue_and_original_bindings')
        for binding in self.bindings.values():
            require(type(binding)is dict and set(binding)=={'original_owner_session_id','registration','ready'},'original_owner_source_closed_binding')
            require(str(UUID(binding['original_owner_session_id']))==binding['original_owner_session_id'],'original_owner_UUID')
            for name in ('registration','ready'):
                row=binding[name];require(type(row)is dict and set(row)=={'path','sha256','bytes'},'pinned_original_binding')
        seen=set()
        for row in self.records:
            require(type(row)is dict and set(row)=={'scope','photo','result','name','identity'},'closed_catalogue_row')
            require(row['scope']in self.bindings and str(UUID(row['photo']))==row['photo']and result_identifier(row['result'],row['scope']),'canonical_catalogue_subject')
            require(type(row['name'])is str and 0<len(row['name'].strip())<=120 and not any(c in row['name']for c in '/\\\r\n')
                and re.search(r'[0-9a-f]{8}-[0-9a-f-]{27}',row['name'],re.I)is None,'human_photo_name_no_path_UUID')
            require(row['identity']=={'scope':row['scope'],'inspection_id':row['photo'],'result_id':row['result'],
                'original_record_sha256':row['identity'].get('original_record_sha256')}
                and re.fullmatch('[0-9a-f]{64}',row['identity']['original_record_sha256'])is not None,'exact_original_record_identity')
            pair=(row['scope'],row['photo'],row['result']);require(pair not in seen,'unique_saved_subject');seen.add(pair)
        self.verify()
    def verify(self):
        self.verify_source()
        for binding in self.bindings.values():
            for name in ('registration','ready'):self.read_source(binding[name])
    def verify_selected(self,index):
        self.verify();row=self.row(index);scope=row['scope']
        if self.owner(scope,self.bindings[scope])is not True:raise ScopeUnavailable('same_current_original_owner_not_just_old_ready')
    def row(self,index):
        require(type(index)is int and 1<=index<=len(self.records),'Root_catalogue_index')
        return self.records[index-1]
    def catalogue(self):
        self.verify();return {'items':[{'index':n,'scope':v['scope'],'name':v['name']}for n,v in enumerate(self.records,1)],
            'saved_only':True,'inspection_and_editing_remain_original':True}
    def metadata(self,index):
        self.verify_selected(index);row=self.row(index);path='/api/editable-reports/'+row['photo']+'/'+row['result']
        raw,kind=self.transport(row['scope'],path,8*1024**2)
        require(kind=='application/json','original_metadata_JSON');value=json.loads(raw)
        require(type(value)is dict and set(value)=={'identity','revisions'}and value['identity']==row['identity'],'original_identity_exact')
        revisions=value['revisions'];require(type(revisions)is list,'original_revision_list')
        for n,v in enumerate(revisions,1):require(v['revision']==n and v['identity']==row['identity'],'original_contiguous_Rn_identity')
        return value
    def public_metadata(self,index):
        value=self.metadata(index);row=self.row(index)
        return {'name':row['name'],'scope':row['scope'],'revisions':[{'revision':v['revision'],'author':v['author'],'time':v['created_UTC']}for v in value['revisions']]}
    def snapshot(self,index,revision,language):
        require(type(revision)is int and 1<=revision<=1000000 and language in('ko','vi'),'exact_saved_Rn_language')
        before=self.metadata(index);row=self.row(index)
        require(revision<=len(before['revisions']),'saved_Rn_exists')
        route='/api/editable-reports/'+row['photo']+'/'+row['result']+'/preview?lang='+language+'&revision='+str(revision)
        html,kind=self.transport(row['scope'],route,24*1024**2)
        require(kind=='text/html','original_preview_HTML');after=self.metadata(index)
        require(before==after,'original_Rn_record_CAS')
        return {'metadata':before,'original_html':html.decode('utf-8'),'scope':row['scope'],'name':row['name'],'revision':revision,'language':language}


class Admission:
    """Counts new GETs in the EXISTING local app gate/tasks; never upstream drain."""
    def __init__(self,outer):
        self.outer=outer;self.gate=outer.gate;self.tasks=outer.tasks;self.app=outer.app
    def __getattr__(self,name):return getattr(self.outer,name)
    async def __call__(self,scope,receive,send):
        route=scope.get('path','')
        if scope['type']!='http'or not(route.startswith(PREFIX)or route=='/saved-reports'):return await self.outer(scope,receive,send)
        h={k.lower():v for k,v in scope.get('headers',[])}
        allowed=(route=='/saved-reports'or route==PREFIX+'/catalogue'or re.fullmatch(re.escape(PREFIX)+r'/[1-9][0-9]{0,6}(?:/[1-9][0-9]{0,6}/(?:ko|vi)/pdf)?',route)is not None)
        if not(allowed and scope.get('method')=='GET'and not scope.get('query_string')and scope.get('client',('',0))[0]in('127.0.0.1','::1')
            and h.get(b'host')==b'127.0.0.1:8908'and h.get(b'origin')in(None,b'http://127.0.0.1:8908')and(h.get(b'sec-fetch-site')in(None,b'none',b'same-origin')or(route=='/saved-reports'and h.get(b'origin')is None and h.get(b'sec-fetch-site')==b'cross-site'and h.get(b'sec-fetch-mode')==b'navigate'and h.get(b'sec-fetch-dest')==b'document'))):
            return await self.outer.reply(send,403,{'code':'saved_report_fixed_local_GET_only'})
        if not self.gate.admit():return await self.outer.reply(send,503,{'code':'saved_report_local_app_draining'})
        async def work():
            try:return await self.app(scope,receive,send)
            finally:self.gate.leave()
        try:task=asyncio.create_task(work())
        except BaseException:self.gate.leave();raise
        self.tasks.add(task)
        def done(t):
            self.tasks.discard(t)
            if not t.cancelled():t.exception()
        task.add_done_callback(done);return await asyncio.shield(task)


def install(inner,*,outer,reports,renderer,verify,read_source,source_pins,render_document=None):
    """Root mounts in new local presentation composition only; no app creation."""
    require(inner is outer.app and not hasattr(inner.state,'original_saved_reports_v1')and callable(render_document),'one_same_local_app')
    rows={v['path'].replace('\\','/').split('/통합 하네스/')[-1]:v for v in source_pins}
    # Source rows may be absolute or project-relative; Root supplies exact names.
    selected={n:next((v for k,v in rows.items()if k==n or k.endswith('/'+n)),None)for n in (SELF,JS,CSS,ORIGINAL)}
    require(all(selected.values())and len(source_pins)==4,'exact_four_adapter_sources')
    def qualified():
        verify();reports.verify()
        for row in selected.values():read_source(row)
    @inner.get('/saved-reports',response_class=HTMLResponse)
    def page():
        qualified()
        return HTMLResponse('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>M&amp;C · 저장 보고서</title></head><body><main><section data-original-saved-reports></section></main><script src="/original-saved-report-downloads-v4.js"></script></body></html>',headers={'Cache-Control':'no-store','Content-Security-Policy':"default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})
    @inner.get(PREFIX+'/catalogue')
    def catalogue():
        try:qualified();return JSONResponse(reports.catalogue(),headers={'Cache-Control':'no-store'})
        except Exception:return Response(status_code=409,headers={'Cache-Control':'no-store'})
    @inner.get(PREFIX+'/{index}')
    def metadata(index:int):
        try:qualified();return JSONResponse(reports.public_metadata(index),headers={'Cache-Control':'no-store'})
        except Exception:return Response(status_code=409,headers={'Cache-Control':'no-store'})
    @inner.get(PREFIX+'/{index}/{revision}/{language}/pdf')
    def pdf(index:int,revision:int,language:str):
        try:
            qualified();before=reports.snapshot(index,revision,language)
            css=read_source(selected[CSS]).decode('utf-8')
            document=(render_document(before)if before.get('mode')=='surface-named'else self_contained(before['original_html'],css,scope=before['scope'],language=language))
            data=renderer(document)
            cleanup=renderer.last_receipt['cleanup']
            require(type(cleanup)is dict and set(cleanup)=={'cleanup_verified','remaining_processes'}
                and cleanup['cleanup_verified']is True and type(cleanup['remaining_processes'])is int and cleanup['remaining_processes']==0,'renderer_exact_Job0')
            qualified();after=reports.snapshot(index,revision,language);require(before==after,'final_original_preview_Rn_CAS')
            filename=before['name']+'-R'+str(revision)+'-'+language+'.pdf'
            return Response(data,media_type='application/pdf',headers={'Cache-Control':'no-store',
                'Content-Disposition':'attachment; filename="MNC-report-R'+str(revision)+'-'+language+'.pdf"; filename*=UTF-8\'\''+quote(filename,safe='')})
        except Exception:return Response(status_code=409,headers={'Cache-Control':'no-store'})
    @inner.get('/original-saved-report-downloads-v4.js')
    def script():
        qualified();return Response(read_source(selected[JS]),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    inner.state.original_saved_reports_v1={'reader':reports,'original_writes':False,'model_authority':False}
    return Admission(outer)
