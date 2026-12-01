"""Versioned concrete local-model entrypoint using the existing KO/VI console.

The old manual/development factories remain unchanged. Registration is explicit
server configuration; HTTP cannot select weights, scripts, policies or a device.
"""
from pathlib import Path
from typing import Annotated,Literal

from fastapi import File,Form,HTTPException,Query,UploadFile
from fastapi.responses import HTMLResponse

from . import operator_api
from .catalog import MATERIALS,PRODUCT_FAMILIES
from .local_operator_provider import LocalModelProvider,LocalOperatorJournal,LABELS,SCOPE_NOTES
from .local_operator_wire import OPERATOR_FAMILY
from .reports import render_report
from .storage import RevisionConflict

def create_app(data_dir=None,*,registration_pin=None,knowledge_manifest=None):
    app=operator_api.create_app(data_dir,knowledge_manifest=knowledge_manifest)
    store=app.state.store;provider=LocalModelProvider(registration_pin)
    journal=LocalOperatorJournal(store,provider) if registration_pin is not None else None
    app.state.local_model_provider=provider;app.state.local_operator_journal=journal
    original_config=next(r.endpoint for r in app.router.routes if getattr(r,'path',None)=='/api/config')
    replaced={'/api/config','/api/inspections/{inspection_id}/analyze','/api/inspections/{inspection_id}/report',
        '/api/inspections/{inspection_id}/history'}
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in replaced
        and not (getattr(r,'path',None)=='/api/inspections' and 'POST' in getattr(r,'methods',set()))]
    def ready():return journal is not None and journal.readiness()['ready'] is True
    @app.get('/api/config')
    def config():
        value=original_config();enabled=ready()
        value['execution']['inference']=enabled
        value['product_families']=PRODUCT_FAMILIES+(provider.catalog_entries() if enabled else [])
        value['local_model']={'registered':registration_pin is not None,'ready':enabled,'factory_qualified':False,
            'scope_notes':SCOPE_NOTES,'confidence':None}
        if enabled:
            admission=provider.admission();model=admission['model'];value['model']={'id':model.model_id,'name':model.display_name}
        return value
    @app.post('/api/inspections',status_code=201)
    async def register(file:Annotated[UploadFile,File()],part_number:Annotated[str,Form(max_length=120)]='',
            product_family:Annotated[str,Form(max_length=80)]='unspecified',material:Annotated[str,Form(max_length=80)]='unspecified',
            process:Annotated[str,Form(max_length=240)]='',operator:Annotated[str,Form(max_length=120)]=''):
        try:content=await file.read(operator_api.MAX_UPLOAD_BYTES+1)
        finally:await file.close()
        normalized,width,height=operator_api.normalize_image(content)
        families=PRODUCT_FAMILIES+(provider.catalog_entries() if ready() else [])
        if product_family not in {r['id'] for r in families} or material not in {r['id'] for r in MATERIALS}:
            raise HTTPException(422,{'code':'classification_scope','message':'제품과 소재 분류를 확인하십시오.'})
        filename=Path((file.filename or 'inspection.png').replace('\\','/')).name
        filename=''.join(c for c in filename if c.isprintable())[:160] or 'inspection.png'
        return store.create_inspection({'part_number':part_number.strip(),'product_family':product_family,'material':material,
            'process':process.strip(),'operator':operator.strip()},normalized,filename,width,height)
    @app.post('/api/inspections/{inspection_id}/analyze')
    def analyze(inspection_id:str):
        current=store.get_inspection(inspection_id)
        if not ready():raise HTTPException(423,{'code':'model_not_qualified','message':'검증된 검사 모델 등록을 기다리는 중입니다.'})
        try:return journal.analyze(inspection_id,current.revision)
        except RevisionConflict:raise
        except Exception:raise HTTPException(502,{'code':'analysis_failed','message':'분석을 완료하지 못했습니다. 검토 상태를 확인하십시오.'}) from None
    @app.get('/api/inspections/{inspection_id}/history')
    def history(inspection_id:str):
        items=store.history(inspection_id)
        if journal:
            receipts={r['revision']:r for r in journal.history_receipts(inspection_id)}
            for item in items:
                if item['revision'] in receipts:item['local_model_execution']=receipts[item['revision']]
        return {'items':items}
    @app.get('/api/inspections/{inspection_id}/report',response_class=HTMLResponse)
    def report(inspection_id:str,lang:Literal['ko','vi']='ko',revision:Annotated[int|None,Query(ge=1)]=None):
        current=store.get_inspection(inspection_id)
        if revision is not None and revision!=current.revision:raise RevisionConflict(revision,current.revision)
        return HTMLResponse(render_report(current,store.image_path(inspection_id).read_bytes(),lang,
            family_labels={OPERATOR_FAMILY:LABELS[lang]},
            validation_note=SCOPE_NOTES[lang] if current.product_family==OPERATOR_FAMILY else None))
    return app
