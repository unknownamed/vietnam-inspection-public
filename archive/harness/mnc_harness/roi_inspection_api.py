"""Existing manual ROI UI with a trusted, replaceable owned inference port."""
from html import escape
from pathlib import Path
from typing import Literal
from fastapi import HTTPException,Query
from fastapi.responses import HTMLResponse,Response,JSONResponse
from .manual_roi_api import create_app as manual_app,ASSETS
from .manual_roi import BoundVersion,ROIError,ROIUpdate,PartNumberUpdate,ObservationUpdate,PresetApply
from .roi_inspection_provider import ROIInspectionJournal,ROIProviderUnavailable,ROIReview
from .reports import render_report

OVERLAY=Path(__file__).parent/'roi_inspection_static/provider-overlay.js'


def create_app(data_dir=None,*,knowledge_manifest=None,backend=None,allow_test_fixtures=False):
    app=manual_app(data_dir,knowledge_manifest=knowledge_manifest)
    journal=ROIInspectionJournal(app.state.manual_roi,backend,allow_test_fixtures=allow_test_fixtures)
    app.state.roi_provider=journal
    config=next(r.endpoint for r in app.routes if getattr(r,'path',None)=='/api/config')
    remove={'/','/api/config','/api/inspections/{inspection_id}/roi','/api/inspections/{inspection_id}/analyze',
        '/api/inspections/{inspection_id}/report','/api/inspections/{inspection_id}/roi-product',
        '/api/inspections/{inspection_id}/roi-observations','/api/inspections/{inspection_id}/roi-preset/apply'}
    app.router.routes[:]=[r for r in app.routes if getattr(r,'path',None) not in remove]

    @app.exception_handler(ROIProviderUnavailable)
    async def unavailable(_request,error):
        return JSONResponse({'detail':{'code':str(error),'execution_started':False}},status_code=423)

    @app.get('/api/config')
    def configuration():
        value=config();ready=journal.readiness();value['manual_roi'].update(inference_ready=ready['ready'],inference_state=ready['state'])
        value['roi_provider']={**ready,'model_selection_required_for_interface':False,'auto_ROI_required':False}
        return value

    @app.get('/api/inspections/{inspection_id}/roi')
    def roi(inspection_id:str):return journal.get(inspection_id)

    @app.put('/api/inspections/{inspection_id}/roi')
    def save(inspection_id:str,payload:ROIUpdate):
        journal.manual.save(inspection_id,payload);return journal.get(inspection_id)

    @app.patch('/api/inspections/{inspection_id}/roi-product')
    def product(inspection_id:str,payload:PartNumberUpdate):
        journal.manual.part_number(inspection_id,payload);return journal.get(inspection_id)

    @app.put('/api/inspections/{inspection_id}/roi-observations')
    def observations(inspection_id:str,payload:ObservationUpdate):
        journal.manual.observations(inspection_id,payload);return journal.get(inspection_id)

    @app.post('/api/inspections/{inspection_id}/roi-preset/apply')
    def preset(inspection_id:str,payload:PresetApply):
        journal.manual.apply_preset(inspection_id,payload);return journal.get(inspection_id)

    @app.post('/api/inspections/{inspection_id}/analyze')
    def analyze(inspection_id:str,payload:BoundVersion):
        try:return journal.analyze(inspection_id,payload.expected_revision,payload.expected_roi_version)
        except ROIError:raise
        except Exception:raise HTTPException(502,{'code':'roi_provider_execution_failed','message':'분석을 완료하지 못했습니다. 검토 상태를 확인하십시오.'}) from None

    @app.post('/api/inspections/{inspection_id}/roi-review')
    def review(inspection_id:str,payload:ROIReview):return journal.review(inspection_id,payload)

    def execution_details(inspection_id,revision):
        current,_image,state,record=journal.report_context(inspection_id,revision)
        accepted={r.id for r in current.findings};request=record['request'];binding=request['model_binding']
        return {'inspection_id':current.id,'revision':current.revision,'roi_version':state['roi_version'],
            'image':{'url':f'/api/inspections/{current.id}/roi-source-image?revision={current.revision}',
                'width':current.image_width,'height':current.image_height},
            'regions':request['regions'],'findings':[{**r,'accepted':r['id'] in accepted} for r in record['result']['findings']],
            'model':{'id':binding['model_id'],'model_sha256':binding['model_sha256'],'policy_sha256':binding['policy_sha256']},
            'use_scope':record['admission']['use_scope'],'execution':{'verified':True,'kind':'owned_roi_execution_provenance',
                'receipt_sha256':record['execution_receipt']['sha256'],
                'record_url':f'/api/inspections/{current.id}/roi-execution-record?revision={current.revision}'},
            'confidence':None,'factory_qualified':False,'final_model_selected':False}

    @app.get('/api/inspections/{inspection_id}/roi-execution-record')
    def execution_record(inspection_id:str,revision:int=Query(ge=1)):
        # Replays retained provider/ownership proof, current source and revisions.
        # No model inference or external reference is created by this read.
        return execution_details(inspection_id,revision)

    @app.get('/api/inspections/{inspection_id}/roi-source-image')
    def source_image(inspection_id:str,revision:int=Query(ge=1)):
        _current,image,_state,_record=journal.report_context(inspection_id,revision)
        return Response(image,media_type='image/png',headers={'Cache-Control':'no-store'})

    @app.get('/api/inspections/{inspection_id}/report',response_class=HTMLResponse)
    def report(inspection_id:str,lang:Literal['ko','vi']='ko',revision:int|None=Query(default=None,ge=1)):
        current,image,state,record=journal.report_context(inspection_id,revision)
        scope=record['admission']['use_scope'];text=('개발 후보 · 작업자 검토 필요 · 공장 검증 대기' if lang=='ko' else
            'Ứng viên phát triển · Cần người vận hành xem xét · Chờ kiểm chứng tại nhà máy') if scope=='development_review' else (
            '등록된 ROI 검증 범위 · 작업자 검토 필요 · 공장 전체 검증 아님' if lang=='ko' else
            'Phạm vi ROI đã đăng ký · Cần người vận hành xem xét · Chưa kiểm chứng toàn nhà máy')
        html=render_report(current,image,lang,validation_note=text)
        rectangles=''.join(f'<rect class="inspection-roi" x="{r["x"]}" y="{r["y"]}" width="{r["width"]}" height="{r["height"]}"/>' for r in state['regions'])
        html=html.replace('</svg></div>',rectangles+'</svg></div>',1)
        html=html.replace('</style>','.photo svg rect{stroke:#bd3636}.photo svg rect.inspection-roi{fill:none;stroke:#176da6;stroke-dasharray:8 5}</style>',1)
        legend=('파란 점선: 검사 영역 · 빨간 실선: 의심 위치' if lang=='ko' else 'Nét đứt xanh: vùng kiểm tra · Nét đỏ: vị trí nghi ngờ')
        html=html.replace('<div class="photo">',f'<p>{escape(legend)} · ROI v{state["roi_version"]}</p><div class="photo">',1)
        # Current source catalog class0 means generic surface suspicion only.
        from .catalog import defect_label
        generic='표면 결함 의심' if lang=='ko' else 'Nghi ngờ khuyết tật bề mặt'
        html=html.replace('>'+escape(defect_label('other',lang))+'</h2>','>'+generic+'</h2>')
        html=html.replace(escape(f'{current.model_id} · {current.model_version}'),escape(current.model_id or ''))
        # Execution provenance is distinct from a supported judgement/explanation.
        html=html.replace('<h3>판정 근거</h3>','<h3>실행 출처</h3>').replace('<h3>Căn cứ đánh giá</h3>','<h3>Nguồn thực thi</h3>')
        title='분석 기록 · 원본 좌표' if lang=='ko' else 'Hồ sơ phân tích · Tọa độ ảnh gốc'
        source='검증된 실행 기록' if lang=='ko' else 'Hồ sơ thực thi đã xác minh'
        locator=f'/api/inspections/{current.id}/roi-execution-record?revision={current.revision}'
        provenance=f'<section><h2>{title}</h2><p>ROI v{state["roi_version"]} · {escape(current.model_id or "")}</p><p><a href="{escape(locator)}">{source}</a></p></section>'
        html=html.replace('</main>',provenance+'</main>',1)
        return HTMLResponse(html)

    @app.get('/')
    def index():
        html=(ASSETS/'index.html').read_text(encoding='utf-8')
        return HTMLResponse(html.replace('/static/manual-roi.js','/roi-provider-ui.js'))

    @app.get('/roi-provider-ui.js')
    def script():
        # Reuse the original module in the same lexical scope; no full UI copy.
        return Response((ASSETS/'manual-roi.js').read_text(encoding='utf-8')+'\n'+OVERLAY.read_text(encoding='utf-8'),media_type='text/javascript')
    return app
