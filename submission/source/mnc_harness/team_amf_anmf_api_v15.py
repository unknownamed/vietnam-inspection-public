"""Team AMF/ANMF only, reusing the original manual/reference and append-only journal."""
from copy import deepcopy
from pathlib import Path
from typing import Annotated
from uuid import uuid4
import base64,hashlib,json,math
from fastapi import HTTPException,Request,UploadFile,File,Form
from fastapi.responses import HTMLResponse,Response,JSONResponse
from .manual_roi import canonical,digest,ROIError
from .manual_roi_api import create_app as manual_app,ASSETS
from .roi_reference_api_v1 import attach_reference_routes
from .casting_head512_image_api_v12 import CastingImageJournal,AssessmentCAS,ImageOperatorReview
from .team_amf_anmf_contract_v4 import ROOT,ROLE,CALIBRATION,Registration,path,read,pin,save,require
from .team_amf_anmf_engine_v15 import TeamImageEngine
from .team_amf_anmf_session_v3 import TeamController,TeamDrainASGI
from .company_branding_v3 import brand_html
from .storage import _now
from . import operator_api
from .catalog import PRODUCT_FAMILIES,MATERIALS

SCRIPT='mnc_harness/roi_inspection_static/team-amf-anmf-ui-v1.js'
SCRIPT_PATH='/team-amf-anmf-ui-v1.js'

async def body_json(request):
    if request.headers.get('content-type','').split(';')[0]!='application/json':raise HTTPException(415,'JSON_required')
    raw=bytearray()
    async for piece in request.stream():
        raw.extend(piece)
        if len(raw)>8192:raise HTTPException(413,'bounded_product_control_body')
    try:value=json.loads(raw)
    except (ValueError,UnicodeError):raise HTTPException(400,'product_JSON_required') from None
    if type(value) is not dict:raise HTTPException(400,'product_object_required')
    return value

class TeamJournal(CastingImageJournal):
    def binding(self,identity,payload):
        bound=self.reviews.execution_binding(identity,model=self.engine.recipe.binding,expected_revision=payload.expected_revision,expected_roi_version=payload.expected_roi_version,expected_review_revision=payload.expected_review_revision)
        self.engine.registration.product(bound['request'],self.store.image_path(identity));return bound
    def validate_result(self,result,request):
        require(result['role']==ROLE and result['request_sha256']==digest(request) and result['model_binding']==self.engine.recipe.binding.model_dump() and result['image']==request['image'] and result['roi_version']==request['roi_version'] and result['roi_sha256']==request['roi_sha256'],'result_original_request')
        name=self.engine.registration.product(request,self.store.image_path(request['inspection_id']));a=result['image_assessment'];s=a['raw_score'];cut=CALIBRATION[name][1]
        require(type(s) is float and math.isfinite(s) and 0<=s<=1 and a['cutoff']==cut and type(a['is_defect']) is bool and a['is_defect']==(s>cut) and a['positive_rule']=='strict_greater_ties_normal' and a['score_is_probability'] is False,'raw_not_rounded_decision')
        require(a['confidence'] is a['defect_type'] is a['instance_boxes'] is None and result['actual_backbone_forwards']==1 and result['new_optimizer_updates']==result['REF_CAL_forwards']==0 and type(result['type_model_calls'])is int and 0<=result['type_model_calls']<=5 and result['query_completion_verified'] is True and result['warm_worker_retained'] is True and result['cleanup_verified'] is False and result['remaining_processes']==1 and result['source_post_verified'] is True,'closed_request_resident_worker_not_retired_or_unqualified_output')
        self.engine.verify_result(result,request,self.store.image_path(request['inspection_id']));return a
    def public(self,value):
        v=deepcopy(value)
        if v['record'] is not None:v['record']['result']=self.engine.public_result(v['record']['result'])
        return v
    def assess(self,identity,payload):
        self.sources();bound=self.binding(identity,payload)
        require(self.lock.acquire(False),'one_journal_query')
        try:
            require(not self.current(identity)['current'],'cached_binding_has_no_new_model_entry')
            request=deepcopy(bound['request']);result=self.engine.assess(request,self.store.image_path(identity));self.validate_result(result,request)
            require(result['reference_binding']==bound,'exact_reference_confirmation')
            record={'schema_version':1,'assessment_id':str(uuid4()),'created_at':_now().isoformat(),'inspection_id':identity,'store_binding_sha256':self.manual.binding_sha256,'request':request,'reference_binding':bound,'result':result}
            # Cancellation and database promotion are serialized through this one lock.
            with self.controller.lock,self.store._connection() as c:
                require(self.controller.current is not None and not self.controller.current['cancel_requested'],'accepted_cancel_never_promoted')
                c.execute('BEGIN IMMEDIATE');self.reviews.validate_current_binding(identity,bound,model=self.engine.recipe.binding,expected_revision=payload.expected_revision,expected_roi_version=payload.expected_roi_version,expected_review_revision=payload.expected_review_revision)
                c.execute('INSERT INTO casting_image_assessments_v1 VALUES(?,?,?,?,?)',(record['assessment_id'],identity,record['created_at'],canonical(record),digest(record)));c.commit()
                self.controller.current['result_promoted']=True
            return self.current(identity)
        finally:self.lock.release()

def create_app(data_dir,*,registration,session_id):
    reg=Registration(registration);target=path(data_dir);namespace=ROOT/'runtime/team-AMF-ANMF-public-demo-v3'
    require(target.parent==namespace,'independent_team_store')
    from uuid import UUID
    require(str(UUID(target.name))==target.name,'canonical_service_store_UUID')
    require(str(UUID(session_id))==session_id,'canonical_service_owner_UUID')
    marker=target/'team-warm-service-identity-v3.json'
    identity={'schema':'team_warm_service_store_v3','source_registration':registration,'private_history_imported':False}
    if marker.exists():require(json.loads(read(pin(marker)))==identity,'exact_existing_service_store_registration')
    else:
        require(not target.exists() or not any(target.iterdir()),'unregistered_or_private_store_import_refused')
        save(marker,identity)
    app=manual_app(target);reviews=attach_reference_routes(app);manual=app.state.manual_roi;store=app.state.store
    catalogue=next(r for r in reg.data['source_pins'] if path(r['path'])==ROOT/'mnc_harness/catalog.py')
    engine=TeamImageEngine(reviews,registration,catalogue['sha256']);engine.attach_owner(session_id);journal=TeamJournal(manual,reviews,engine,engine.verify_sources)
    app.state.team_product_journal=journal;app.state.team_product_engine=engine;app.state.team_product_scope='team-amf-anmf'
    controller=TeamController(engine,journal,session_id,engine.verify_sources);journal.controller=controller
    app.state.team_product_controller=controller
    def root_control(request):
        require(request.client is not None and request.client.host in ('127.0.0.1','::1'),'warm_control_loopback_only')
        engine.verify_sources()
    @app.post('/_TeamWarmSession/'+session_id+'/preload')
    def preload(request:Request):
        root_control(request)
        with controller.lock:
            require(not controller.draining and controller.current is None,'warm_preload_before_drain_query_only')
            return engine.warm.preload()
    @app.get('/_TeamWarmSession/'+session_id+'/status')
    def warm_status(request:Request):root_control(request);return engine.warm.status()
    @app.post('/_TeamWarmSession/'+session_id+'/retire')
    def retire(request:Request):
        root_control(request)
        with controller.lock:
            require(controller.draining and controller.current is None,'retire_only_after_admission_drained_controller_idle')
            ref=engine.warm.retire('exact_Root_session_drain');closed=json.loads(read(ref))
            require(engine.warm.monitor is None or not engine.warm.monitor.is_alive(),'resident_monitor_joined')
            return {'retirement':ref,'receipt':closed,'monitor_joined':True}
    # Reject the two known private functional photos before a DB/photo/history write.
    # No import/migration route from the v1 private store is installed.
    app.router.routes[:]=[r for r in app.routes if not(getattr(r,'path','')=='/api/inspections' and 'POST' in getattr(r,'methods',set()))]
    @app.post('/api/inspections',status_code=201)
    async def register(file:Annotated[UploadFile,File()],part_number:Annotated[str,Form(max_length=120)]='',
            product_family:Annotated[str,Form(max_length=80)]='unspecified',material:Annotated[str,Form(max_length=80)]='unspecified',
            process:Annotated[str,Form(max_length=240)]='',operator:Annotated[str,Form(max_length=120)]=''):
        try:content=await file.read(operator_api.MAX_UPLOAD_BYTES+1)
        finally:await file.close()
        require(part_number.strip() in CALIBRATION,'explicit_AMF_ANMF_before_photo_registration')
        require(hashlib.sha256(content).hexdigest() not in reg.data['denied_private_encoded_SHA256'],'private_encoded_upload_excluded')
        image,width,height=operator_api.normalize_image(content);reg.check_user_image(image,part_number.strip())
        if product_family not in {r['id'] for r in PRODUCT_FAMILIES} or material not in {r['id'] for r in MATERIALS}:
            raise HTTPException(422,{'code':'roi_catalog_scope','message':'제품과 소재 분류를 확인하십시오.'})
        filename=Path((file.filename or 'inspection.png').replace('\\','/')).name
        filename=''.join(c for c in filename if c.isprintable())[:160] or 'inspection.png'
        return store.create_inspection({'part_number':part_number.strip(),'product_family':product_family,'material':material,
            'process':process.strip(),'operator':operator.strip()},image,filename,width,height)
    # Keep original readonly config, reference/ROI mutations and their CAS semantics.
    oldconfig=next(r.endpoint for r in app.routes if getattr(r,'path','')=='/api/config')
    app.router.routes[:]=[r for r in app.routes if getattr(r,'path','') not in ('/','/api/config','/api/inspections/{inspection_id}/report')]
    @app.get('/api/config')
    def config():
        value=oldconfig();value['team_product_profile']={'products':['AMF','ANMF'],'capture_profiles':reg.data['capture_profiles'],'fullframe_only':True,'automatic_product_classification':False,'model_name':'DINOv2 ViT-S/14 · AMF / ANMF','semantic_map_only':True,'instance_boxes':False,'defect_type':None,'confidence':None,'component_type_scope':'same_forward_original_detected_components_not_operator_ROI_independent_prediction','component_type_state':'internal_candidates_pending_operator_type_qualification','component_type_qualification':None,'component_probability':None,'component_cause':None,'mode':'operator_supplied_manual_service','automatic_queries':False,'maximum_backbone_forwards_per_request':1};return value
    @app.post('/api/inspections/{inspection_id}/team-image-analyze')
    def analyze(inspection_id:str,payload:AssessmentCAS,request:Request):
        return journal.public(controller.execute(inspection_id,payload,request.headers.get('x-product-query-token')))
    @app.get('/api/inspections/{inspection_id}/team-image-assessment')
    def assessment(inspection_id:str,assessment_id:str|None=None):return journal.public(journal.retained(inspection_id,assessment_id) if assessment_id else journal.current(inspection_id))
    @app.get('/api/inspections/{inspection_id}/team-image-history')
    def history(inspection_id:str):return journal.history(inspection_id)
    @app.post('/api/inspections/{inspection_id}/team-image-review')
    def review(inspection_id:str,payload:ImageOperatorReview):return journal.public(journal.review(inspection_id,payload))
    @app.get('/api/inspections/{inspection_id}/team-semantic-map')
    def semantic(inspection_id:str,assessment_id:str):
        v=journal.retained(inspection_id,assessment_id);return Response(read(v['record']['result']['semantic_map']),media_type='image/png',headers={'Cache-Control':'no-store'})
    @app.get('/api/inspections/{inspection_id}/report')
    def report(inspection_id:str,lang:str='ko',assessment_id:str|None=None):
        require(lang in ('ko','vi'),'report_language');v=journal.retained(inspection_id,assessment_id) if assessment_id else journal.current(inspection_id)
        require(v['record'] is not None and (assessment_id is not None or v['current']),'current_or_explicit_retained_report')
        # Original verified machine snapshot retained by the optional report adapter.
        photo=base64.b64encode(store.image_path(inspection_id).read_bytes()).decode()
        return HTMLResponse('<html><body><p>'+v['record']['result']['product']+'</p><img src="data:image/png;base64,'+photo+'"></body></html>')
    @app.post('/api/product-query/begin')
    async def begin(request:Request):
        v=await body_json(request);require(set(v)=={'inspection_id','CAS'},'begin_fields')
        try:cas=AssessmentCAS.model_validate(v['CAS'])
        except ValueError:raise HTTPException(422,'product_CAS_required') from None
        return controller.begin(v['inspection_id'],cas)
    @app.post('/api/product-query/cancel')
    async def cancel(request:Request):
        return controller.cancel(await body_json(request))
    @app.post('/api/product-query/status')
    async def status(request:Request):
        return controller.status(await body_json(request))
    @app.get(SCRIPT_PATH)
    def script():
        engine.verify_sources();pins={str(path(r['path'])):r for r in reg.data['source_pins']}
        def raw(n):return read(pins[str(ROOT/n)])
        # Existing generic ROI/refversion and exact reviewed touch/manual extensions.
        core=raw('mnc_harness/roi_inspection_static/product-operator-roi-v1.js')
        manualjs=raw('mnc_harness/roi_inspection_static/product-operator-roi-manual-v1.js')
        style=raw('mnc_harness/roi_inspection_static/product-operator-roi-v1.css').decode()
        extension=('\n{const s=document.createElement("style");s.textContent='+json.dumps(style)+';document.head.append(s);}\n').encode()
        return Response(raw('mnc_harness/manual_roi_static/manual-roi.js')+b'\n'+raw('mnc_harness/roi_inspection_static/reference-review-overlay-v1.js')+b'\n'+raw(SCRIPT)+extension+core+b'\n'+manualjs,media_type='text/javascript',headers={'Cache-Control':'no-store'})
    @app.get('/')
    def index():
        engine.verify_sources();body=(ASSETS/'index.html').read_text(encoding='utf-8').replace('/static/manual-roi.js',SCRIPT_PATH)
        body=body.replace('<input id="partNumber" maxlength="120">','<select id="partNumber" aria-label="AMF / ANMF"><option value="">품목 선택 / Chọn sản phẩm</option><option value="AMF">AMF</option><option value="ANMF">ANMF</option></select>')
        return HTMLResponse(brand_html(body),headers={'Cache-Control':'no-store'})
    # Same origin mutations only, with no caller supplied filesystem/command/profile.
    @app.middleware('http')
    async def same_origin(request,call_next):
        if request.method in ('POST','PUT','PATCH','DELETE') and request.headers.get('origin') and request.headers['origin'].rstrip('/')!=str(request.base_url).rstrip('/'):
            return JSONResponse({'detail':'same_origin_required'},status_code=403)
        return await call_next(request)
    from .team_amf_anmf_report_v1 import install_editable_reports,SELF,JS,CSS
    named={str(path(p['path'])):p for p in reg.data['source_pins']}
    reportpins=[dict(named[str(ROOT/n)],path=n) for n in (SELF,JS,CSS)]
    install_editable_reports(app,scope='team-amf-anmf',data_dir=target,source_pins=reportpins)
    return TeamDrainASGI(app,session_id,engine.verify_sources,controller)
