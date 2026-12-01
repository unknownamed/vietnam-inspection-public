"""Versioned manual-ROI console; no whole-image backend is relabelled as ROI."""
from pathlib import Path
import sqlite3
from typing import Annotated
from fastapi import File,Form,UploadFile,HTTPException,Query
from fastapi.responses import FileResponse,JSONResponse
from . import operator_api
from .catalog import PRODUCT_FAMILIES,MATERIALS
from .manual_roi import ManualROIStore,ROIUpdate,PartNumberUpdate,PresetSave,PresetApply,ObservationUpdate,BoundVersion,ROIError,ModelBinding,request_for,digest

ASSETS=Path(__file__).parent/'manual_roi_static'


def create_app(data_dir=None,*,knowledge_manifest=None,model_binding=None):
    if model_binding is not None and type(model_binding) is not ModelBinding:raise ROIError('roi_typed_server_model_binding_required')
    location=Path(data_dir) if data_dir is not None else Path.cwd()/'runtime/operator-roi-v1'
    existing=location.resolve()/'inspections.sqlite3'
    if existing.exists():
        connection=sqlite3.connect(existing.as_uri()+'?mode=ro',uri=True)
        try:
            tables={row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables&{'local_operator_identity','operator_store_identity','operational_release_state'}:
                raise ROIError('roi_requires_separate_manual_store')
            if 'inspections' in tables and 'manual_roi_identity' not in tables and connection.execute('SELECT 1 FROM inspections LIMIT 1').fetchone():
                raise ROIError('roi_requires_explicit_store_migration')
        finally:connection.close()
    app=operator_api.create_app(location,knowledge_manifest=knowledge_manifest)
    store=app.state.store;journal=ManualROIStore(store);app.state.manual_roi=journal
    old_config=next(r.endpoint for r in app.routes if getattr(r,'path',None)=='/api/config')
    remove={'/','/static/{asset}','/api/config','/api/inspections/{inspection_id}/analyze','/api/inspections/{inspection_id}/review'}
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in remove]
    app.router.routes[:]=[r for r in app.router.routes if not(getattr(r,'path',None)=='/api/inspections' and 'POST' in getattr(r,'methods',set()))]

    @app.exception_handler(ROIError)
    async def roi_error(_request,error):
        code=str(error)
        messages={'roi_preset_product_key_required':'품번을 입력하고 저장하십시오.',
            'roi_nonempty_preset_required':'검사 영역을 먼저 지정하고 저장하십시오.',
            'roi_preset_product_or_native_geometry_changed':'품번·제품 분류·사진 크기를 확인하십시오.'}
        return JSONResponse({'detail':{'code':code,'message':messages.get(code,'검사 영역이나 버전이 변경되었습니다. 저장 상태를 확인하십시오.')}},
            status_code=409 if 'conflict' in code or 'changed' in code else 422)

    @app.get('/api/config')
    def config():
        value=old_config();value['manual_roi']={'enabled':True,'multiple_regions':True,'max_regions':32,
            'coordinates':'canonical_original_pixels_xywh','ROI_is_defect_GT':False,'auto_ROI_required':False,
            'inference_ready':False,'inference_state':'awaiting_roi_model_registration','confidence':None}
        return value

    @app.post('/api/inspections',status_code=201)
    async def register(file:Annotated[UploadFile,File()],part_number:Annotated[str,Form(max_length=120)]='',
            product_family:Annotated[str,Form(max_length=80)]='unspecified',material:Annotated[str,Form(max_length=80)]='unspecified',
            process:Annotated[str,Form(max_length=240)]='',operator:Annotated[str,Form(max_length=120)]=''):
        try:content=await file.read(operator_api.MAX_UPLOAD_BYTES+1)
        finally:await file.close()
        image,width,height=operator_api.normalize_image(content)
        if width>8192 or height>8192 or width*height>20_000_000 or len(image)>64*1024**2:
            raise HTTPException(413,{'code':'roi_image_bounds','message':'검사 영역용 원본 이미지 크기를 확인하십시오.'})
        if product_family not in {r['id'] for r in PRODUCT_FAMILIES} or material not in {r['id'] for r in MATERIALS}:
            raise HTTPException(422,{'code':'roi_catalog_scope','message':'제품과 소재 분류를 확인하십시오.'})
        filename=Path((file.filename or 'inspection.png').replace('\\','/')).name
        filename=''.join(c for c in filename if c.isprintable())[:160] or 'inspection.png'
        return store.create_inspection({'part_number':part_number.strip(),'product_family':product_family,'material':material,
            'process':process.strip(),'operator':operator.strip()},image,filename,width,height)

    @app.get('/api/inspections/{inspection_id}/roi')
    def roi(inspection_id:str):return journal.get(inspection_id)

    @app.put('/api/inspections/{inspection_id}/roi')
    def save(inspection_id:str,payload:ROIUpdate):return journal.save(inspection_id,payload)

    @app.patch('/api/inspections/{inspection_id}/roi-product')
    def product(inspection_id:str,payload:PartNumberUpdate):return journal.part_number(inspection_id,payload)

    @app.get('/api/roi-presets')
    def presets(product_key:str=Query(min_length=1,max_length=120),view:str=Query(min_length=1,max_length=80),product_family:str=Query(default='unspecified',max_length=80)):
        return {'items':journal.presets(product_key,view,product_family)}

    @app.post('/api/inspections/{inspection_id}/roi-preset')
    def save_preset(inspection_id:str,payload:PresetSave):return journal.save_preset(inspection_id,payload)

    @app.post('/api/inspections/{inspection_id}/roi-preset/apply')
    def apply_preset(inspection_id:str,payload:PresetApply):return journal.apply_preset(inspection_id,payload)

    @app.put('/api/inspections/{inspection_id}/roi-observations')
    def observations(inspection_id:str,payload:ObservationUpdate):return journal.observations(inspection_id,payload)

    @app.patch('/api/inspections/{inspection_id}/review')
    def old_review(inspection_id:str):
        store.get_inspection(inspection_id)
        raise HTTPException(423,{'code':'roi_bound_review_required','message':'검사 영역에 연결된 관찰 저장을 사용하십시오.'})

    @app.post('/api/inspections/{inspection_id}/roi-request')
    def preview_request(inspection_id:str,payload:BoundVersion):
        # This is a metadata preview, never an inference dispatch or receipt.
        with store._connection() as c:
            c.execute('BEGIN')
            current,image,state=journal._current(c,inspection_id,payload.expected_revision,payload.expected_roi_version)
        if model_binding is None:raise HTTPException(423,{'code':'roi_model_binding_missing','roi_version':state['roi_version']})
        request=request_for(current,state,image,model_binding)
        return {'request':request,'request_sha256':digest(request),'execution_started':False,'receipt_verified':False}

    @app.post('/api/inspections/{inspection_id}/analyze')
    def analyze(inspection_id:str):
        state=journal.get(inspection_id)
        raise HTTPException(423,{'code':'roi_executor_not_registered','state':'awaiting_roi_model_registration',
            'roi_version':state['roi']['roi_version'],'execution_started':False,
            'message':'검사 영역을 지원하는 검증된 모델 연결을 기다리고 있습니다.'})

    @app.get('/')
    def index():return FileResponse(ASSETS/'index.html',media_type='text/html')

    @app.get('/static/{asset}')
    def asset(asset:str):
        if asset=='styles.css':return FileResponse(Path(__file__).parent/'static/styles.css',media_type='text/css')
        files={'manual-roi.js':'text/javascript','manual-roi.css':'text/css'}
        if asset not in files:raise HTTPException(404)
        return FileResponse(ASSETS/asset,media_type=files[asset])
    return app
