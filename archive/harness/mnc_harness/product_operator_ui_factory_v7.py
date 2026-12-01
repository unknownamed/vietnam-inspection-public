"""Three fixed submission cores with separately pinned optional operator UI.

Returns the original drain object; no model/query/installation is automatic.
"""
from pathlib import Path
import json

from fastapi.responses import Response

from .product_submission_factory_v4 import ROOT, project_path, read_pin, require

SELF = 'mnc_harness/product_operator_ui_factory_v7.py'
LAUNCHER = 'tools/run-operator-submission-product-v7.py'
ROI = ('mnc_harness/product_operator_roi_v1.py',
       'mnc_harness/roi_inspection_static/product-operator-roi-v1.js',
       'mnc_harness/roi_inspection_static/product-operator-roi-thread-v1.js',
       'mnc_harness/roi_inspection_static/product-operator-roi-manual-v1.js',
       'mnc_harness/roi_inspection_static/product-operator-roi-v1.css')
REPORT = ('mnc_harness/editable_report_v5.py',
          'mnc_harness/roi_inspection_static/editable_report_v3.js',
          'mnc_harness/roi_inspection_static/editable_report_v3.css')
CORES = {
    'surface-native9': ('mnc_harness/Surface_submission_factory_v2.py',
                        '99e0557998d3e04cbdd50c50ab42a433fb2056eb0228ca8f1697a07fd3817fec'),
    'thread-conditional': ('mnc_harness/product_submission_factory_v4.py',
                          '97cef72ebe83470f1c9edd8f5d76797478f45db82890368214913d01c290cdf7'),
    'casting-api14': ('mnc_harness/product_casting_submission_factory_v1.py',
                      'ff149ab5c7cb108de682a4695920cf06e8bbebd4147b5186394d313450994a9b'),
}


class OperatorAuthority:
    def __init__(self, *, scope, supplement, supplement_sha256, base_freeze):
        require(scope in CORES, 'operator_UI_three_fixed_scopes')
        path = project_path(supplement)
        self.supplement = {'path': str(path), 'sha256': supplement_sha256,
                           'bytes': path.stat().st_size}
        self.supplement_raw = read_pin(self.supplement)
        core = json.loads(self.supplement_raw)
        require(core.get('review_state') == 'Root_reviewed_product_submission_composition_v1'
                and core.get('scope') == scope, 'operator_UI_original_composition_scope')
        self.ref = core['operator_ui_registration']
        self.raw = read_pin(self.ref)
        self.data = json.loads(self.raw)
        data = self.data
        require(data.get('review_state') == 'Root_reviewed_product_operator_ui_v1'
                and data.get('scope') == scope, 'operator_UI_Root_scope_review')
        require(data.get('automatic_query') is False
                and data.get('original_model_and_policy_preserved') is True,
                'operator_UI_no_query_or_policy_authority')
        require(data.get('base_source_freeze') == core['base_source_freeze']
                and project_path(data['base_source_freeze']['path']) == project_path(base_freeze),
                'operator_UI_same_original_base')
        require(data.get('core_source_pins') == core['source_pins']
                and data.get('functional_engine_registration') == core['functional_engine_registration'],
                'operator_UI_original_graph_and_functional_registration')
        rows = data['source_pins']
        expected = {SELF, LAUNCHER, *ROI, *REPORT}
        require(type(rows) is list and len(rows) == len(expected)
                and {r['path'] for r in rows} == expected, 'operator_UI_exact_ten_sources')
        self.pins = {r['path']: r for r in rows}
        name, digest = CORES[scope]
        exact = [r for r in core['source_pins'] if r['path'] == name]
        require(len(exact) == 1 and exact[0]['sha256'] == digest,
                'operator_UI_exact_existing_factory')
        self.core_pins = core['source_pins']
        self.verify()

    def verify(self):
        require(read_pin(self.supplement) == self.supplement_raw
                and read_pin(self.ref) == self.raw, 'operator_UI_registration_unchanged')
        for ref in (*self.pins.values(), *self.core_pins):
            read_pin(ref)


# Appended only to the manual script. No control request, retry or server state rewrite.
MANUAL_STATUS = r'''
(() => {
 const cancelText={ko:'취소 요청을 확인했습니다. 실행 정리 상태를 확인하세요.',vi:'Đã xác nhận yêu cầu hủy. Vui lòng kiểm tra trạng thái thu dọn.'};
 let bound=null,notice=null;try{bound=JSON.parse(sessionStorage.getItem('product-query-cancel-v1')||'null')?.inspection_id||null;}catch{}
 const currentPhoto=()=>state?.inspection.id||null;
 const language=()=>lang==='vi'?'vi':'ko';
 const panel=()=>document.getElementById('product-query-cancel-panel');
 const oldMessage=message;
 message=function(key,error=false){notice={kind:'message',key,error,photo:currentPhoto()};oldMessage(key,error);sync();};
 const oldNotice=rrNotice;
 rrNotice=function(key,error=false){notice={kind:'reference',key,error,photo:currentPhoto()};oldNotice(key,error);sync();};
 function sync(){
   const p=panel();if(p)p.hidden=!bound||bound!==currentPhoto();
   if(!notice||notice.photo!==currentPhoto())return;
   const content=notice.kind==='cancel'?cancelText[language()]:notice.kind==='reference'?rrText(notice.key):t(notice.key);
   if($('message').textContent!==content)$('message').textContent=content;
   $('message').classList.toggle('error',notice.kind!=='cancel'&&notice.error);
 }
 const responseBinding=Symbol('operator_UI_response_binding');let latestOperation=0;
 const oldFetch=window.fetch.bind(window);
 window.fetch=async function(input,init){
   const response=await oldFetch(input,init),context=init?.[responseBinding];
   if(context&&response.status===409){
     try{const value=await response.clone().json();context.cancelResponse=value.detail?.code==='product_query_cancel_requested_wait_for_closed_status';}catch{}
   }
   return response;
 };
 const oldAPI=api;
 api=async function(path,options={}){
   const operation=++latestOperation,url=new URL(path,location.href),method=(options.method||'GET').toUpperCase();
   const match=url.origin===location.origin&&method==='POST'&&url.pathname.match(/^\/api\/inspections\/([^/]+)\/casting-image-analyze$/);
   if(!match)return oldAPI(path,options);
   const photo=decodeURIComponent(match[1]);let cas=null;try{cas=JSON.parse(options.body);}catch{}
   const sameRequest=()=>photo===currentPhoto()&&cas&&cas.expected_revision===state.inspection.revision&&cas.expected_roi_version===state.roi.roi_version&&cas.expected_review_revision===rrWorkflow?.review.review_revision;
   const context={cancelResponse:false};bound=photo;notice=null;sync();
   try{return await oldAPI(path,{...options,[responseBinding]:context});}
   catch(error){
     // Exact observed response only. A later API operation always keeps its own notice.
     if(context.cancelResponse&&operation===latestOperation&&sameRequest()&&error.message==='product_query_cancel_requested_wait_for_closed_status'){
       notice={kind:'cancel',photo,cas};sync();
     }
     throw error;
   }
 };
 const oldRender=render;render=function(){oldRender();sync();};
 $('language').addEventListener('change',sync);
 new MutationObserver(sync).observe(document.querySelector('main'),{subtree:true,childList:true,characterData:true});
 sync();
})();
'''



REPORT_BINDING = r'''
(() => {
 let switching=0, loading=false;
 const surface=chWords.ko.title.startsWith('Surface');
 const generated = value => /^(?:[a-f0-9]{32,64}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})(?:\.[a-z0-9]+)?$/i.test(value.trim())||/^(?:CASTING512|SURFACE2448)-DEV/i.test(value.trim());
 const photoNames=new WeakMap();
 const caption=n=>(lang==='vi'?'Ảnh kiểm tra ':'검사 사진 ')+n;
 function readablePhotos(){
   let selected=null;
   document.querySelectorAll('#worklist .roi-work-row').forEach((button,index)=>{
     const node=[...button.childNodes].find(n=>n.nodeType===3);
     if(!node)return;
     const original=photoNames.get(button)||{name:node.textContent.trim(),title:button.title};photoNames.set(button,original);
     const small=button.querySelector('small');
     if(generated(original.name)){const text=caption(index+1);if(node.textContent!==text)node.textContent=text;if(button.title!==text)button.title=text;}
     else if(button.title!==original.name)button.title=original.name;
     if(small&&generated(small.textContent)){small.hidden=true;small.removeAttribute('title');}
     if(button.classList.contains('active'))selected=index+1;
   });
   const title=$('imageTitle'),ins=state?.inspection;
   if(title&&ins&&generated(ins.part_number||ins.filename||'')){const text=selected?caption(selected):(lang==='vi'?'Ảnh kiểm tra':'검사 사진');if(title.textContent!==text)title.textContent=text;if(title.title!==text)title.title=text;}
 }
 function sync(){
   const ready=!loading&&chBoundCurrentV14();
   const history=$('chHistory');if(history)history.hidden=!ready;
   const report=$('chReport');if(report)report.hidden=!ready;
   for(const id of ['chLogit','chScore']){const score=$(id);if(score){score.hidden=true;score.textContent='';}}
   const raw=$('chSource');if(raw){
     raw.hidden=!ready;
     if(ready){const href='/api/inspections/'+encodeURIComponent(state.inspection.id)+'/report?assessment_id='+encodeURIComponent(chValue.record.assessment_id)+'&lang='+lang;if(raw.getAttribute('href')!==href)raw.setAttribute('href',href);raw.textContent=lang==='vi'?'Xem căn cứ kiểm tra':'검사 근거 보기';}
     else raw.removeAttribute('href');
   }
   const isVI=lang==='vi';
   $('chTitle').textContent=surface?(isVI?'Kiểm tra vị trí bề mặt':'Surface 의심 위치 검사'):(isVI?'Kiểm tra ảnh đúc':'Casting 이미지 검사');
   const scopeText=surface?(isVI?'Toàn ảnh gốc 2448 × 2048 · ROI đã xác nhận':'원본 2448 × 2048 전체화면 · 확정 검사 영역'):(isVI?'Toàn ảnh gốc 512 × 512 · Đánh giá ảnh':'원본 512 × 512 전체화면 · 이미지 판정');
   $('chScope').textContent=scopeText;
   const note=document.querySelector('.roi-note[data-t="note"]');if(note)note.textContent=scopeText;
   readablePhotos();
   window.__editableReportBindingV3?.({photo:state?.inspection.id||null,assessment:chValue?.record?.assessment_id||null,ready,loading,dirty,language:lang});
 }
 const previousRender=render;render=function(){previousRender();sync();};
 const previousResultRender=chRender;chRender=function(){previousResultRender();sync();};
 const previousLoad=loadInspection;loadInspection=async function(id){
   const serial=++switching;loading=true;sync();
   try{return await previousLoad(id);}finally{if(serial===switching){loading=false;sync();}}
 };
 const worklist=$('worklist');if(worklist)new MutationObserver(readablePhotos).observe(worklist,{childList:true,subtree:true});
 sync();
})();
'''

def _manual_status(app, scope):
    path = '/casting-head512-image-ui-v14.js' if scope == 'casting-api14' else '/surface-location-ui-v1.js'
    routes = [r for r in app.routes if getattr(r, 'path', '') == path
              and getattr(r, 'methods', None) == {'GET'}]
    require(len(routes) == 1, 'operator_UI_Casting_display_route')
    original = routes[0].endpoint

    @app.get(path)
    def script():
        response = original()
        require(response.status_code == 200 and isinstance(response.body, bytes),
                'operator_UI_display_response')
        return Response(response.body+b'\n'+(MANUAL_STATUS if scope == 'casting-api14' else MANUAL_STATUS.replace('casting-image-analyze', 'surface-location-analyze')).encode('utf-8')+b'\n'+REPORT_BINDING.encode('utf-8'),
                        media_type='text/javascript', headers={'Cache-Control': 'no-store'})
    app.router.routes.remove(routes[0])


THREAD_PRESENTATION = r'''
(() => {
 const actor=document.getElementById('actor'),status=document.getElementById('status');
 if(!actor||!status)return;
 const label=document.createElement('label');label.htmlFor='actor';label.id='operator-worker-label-v6';
 actor.insertAdjacentElement('beforebegin',label);
 function sync(){
   const vi=document.documentElement.lang==='vi',text=vi?'Người vận hành':'작업자';
   if(label.textContent!==text)label.textContent=text;
   if(actor.getAttribute('aria-label')!==text)actor.setAttribute('aria-label',text);
   if(actor.placeholder!==text)actor.placeholder=text;
   if(['확정한 영역을 분석하고 있습니다.','Đang phân tích vùng đã xác nhận.','처리 중입니다.','Đang xử lý.'].includes(status.textContent)){
     const neutral=vi?'Đang xử lý.':'처리 중입니다.';if(status.textContent!==neutral)status.textContent=neutral;
   }
 }
 new MutationObserver(sync).observe(document.documentElement,{subtree:true,childList:true,attributes:true,attributeFilter:['lang','placeholder']});sync();
})();
'''


def _thread_presentation(app):
    path = '/thread-type-v3.js'
    routes = [r for r in app.routes if getattr(r, 'path', '') == path and getattr(r, 'methods', None) == {'GET'}]
    require(len(routes) == 1, 'operator_UI_Thread_display_route')
    original = routes[0].endpoint
    @app.get(path)
    def script():
        response = original()
        require(response.status_code == 200 and isinstance(response.body, bytes), 'operator_UI_display_response')
        return Response(response.body+b'\n'+THREAD_PRESENTATION.encode('utf-8'), media_type='text/javascript', headers={'Cache-Control':'no-store'})
    app.router.routes.remove(routes[0])


def create_app(data_dir, *, scope, base_freeze, supplement, supplement_sha256, session_id):
    """Same CLI contract, exact original outer drain and controller instances."""
    authority = OperatorAuthority(scope=scope, supplement=supplement,
                                  supplement_sha256=supplement_sha256, base_freeze=base_freeze)
    if scope == 'thread-conditional':
        from .product_submission_factory_v4 import create_app as existing
    elif scope == 'casting-api14':
        from .product_casting_submission_factory_v1 import create_app as existing
    else:
        from .Surface_submission_factory_v2 import create_app as existing
    outer = existing(data_dir, scope=scope, base_freeze=base_freeze,
                     supplement=supplement, supplement_sha256=supplement_sha256,
                     session_id=session_id)
    from .product_submission_drain_v1 import SubmissionDrainASGI
    require(type(outer) is SubmissionDrainASGI and outer.product_scope == scope
            and outer.session_id == session_id, 'operator_UI_original_outer_drain')
    inner = outer.app
    require(inner.state.submission_scope == scope
            and inner.state.submission_cancellation_enabled is True,
            'operator_UI_original_inner_cancellation')
    original_verify = outer.validate_sources
    from .product_operator_roi_v1 import install_operator_roi
    from .editable_report_v5 import install_editable_reports
    install_operator_roi(inner, scope=scope, source_pins=[authority.pins[n] for n in ROI])
    install_editable_reports(inner, scope=scope, data_dir=project_path(data_dir),
                             source_pins=[authority.pins[n] for n in REPORT])
    if scope in ('casting-api14', 'surface-native9'):
        _manual_status(inner, scope)
    else:
        _thread_presentation(inner)

    def verify_all():
        original_verify()
        authority.verify()

    # Keep gate/tasks/control/controller/owner unchanged, extend source validation only.
    outer.validate_sources = verify_all
    inner.state.operator_ui_registration = authority.ref
    inner.state.operator_ui_verify = verify_all
    verify_all()
    return outer
