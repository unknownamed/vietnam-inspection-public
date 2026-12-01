"""Historical ROI reports for the v3 7B console; no new model execution.

The v3 execution registration stays unchanged. Retained history is rendered
only after replaying its snapshot, original ROI, input and owned receipt.
Changing ROI still blocks the current report until a new analysis succeeds.
"""
from pathlib import Path
import hashlib,json
from html import escape
from typing import Literal
from fastapi.responses import HTMLResponse,Response
from .contracts import Inspection
from .manual_roi import ROIError,digest,canonical
from .roi_inspection_provider import admission_document,project_execution
from .dino7b_roi_api_v3 import create_app as selected_app,require,ROOT,CUT
from .reports import render_report

def create_app(data_dir,*,source_freeze):
    # Separate UI/history source registration preserves the v3 execution
    # registration so its completed owned query remains replayable.
    freeze_path=ROOT/'qa-output/dino-7B-operator-crop-api-v4/source-freeze-v4.json'
    frozen=json.loads(freeze_path.read_bytes())
    require(frozen['review_state']=='Root_reviewed_frozen'
            and frozen['execution_registration_sha256']==hashlib.sha256(Path(source_freeze).read_bytes()).hexdigest(),
            'history_source_registration')
    for p in frozen['source_pins']:
        raw=(ROOT/p['path']).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==p['sha256'] and len(raw)==p['bytes'],'history_source_changed')
    app=selected_app(data_dir,source_freeze=source_freeze)
    journal=app.state.roi_provider;engine=app.state.dino7b_engine;store=app.state.store
    paths={'/api/inspections/{inspection_id}/report','/api/inspections/{inspection_id}/dino-evidence',
        '/api/inspections/{inspection_id}/roi-execution-record','/api/inspections/{inspection_id}/roi-source-image'}
    app.router.routes[:]=[r for r in app.routes if getattr(r,'path',None) not in paths]

    def context(inspection_id,revision=None):
        current=store.get_inspection(inspection_id)
        if revision is None or revision==current.revision:
            return (*journal.report_context(inspection_id,revision),False)
        with store._connection() as c:
            snapshot=c.execute('SELECT snapshot FROM inspection_history WHERE inspection_id=? AND revision=?',
                (inspection_id,revision)).fetchone()
            retained=c.execute('SELECT document FROM roi_provider_results WHERE inspection_id=? AND revision=?',
                (inspection_id,revision)).fetchone()
            require(snapshot is not None and retained is not None,'retained_history_required')
            historical=Inspection.model_validate_json(snapshot[0]);record=json.loads(retained[0]);request=record['request']
            state=c.execute('SELECT document FROM manual_roi_history WHERE inspection_id=? AND version=?',
                (inspection_id,request['roi_version'])).fetchone()
            require(state is not None,'retained_ROI_history_required');state=json.loads(state[0])
        require(historical.id==inspection_id and historical.revision==revision==record['committed_revision']
            and digest(historical.model_dump(mode='json'))==record['snapshot_sha256']
            and state['image']==request['image'] and state['roi_sha256']==request['roi_sha256']
            and state['regions']==request['regions'] and state['store_binding_sha256']==journal.manual.binding_sha256,
            'historical_snapshot_ROI_and_original_image')
        admission=engine.admission_for_request(request)
        require(admission_document(admission)==record['admission'],'historical_model_registration')
        proof=engine.verify(record['execution_receipt'],request)
        require(canonical(project_execution(proof,request,admission))==canonical(record['result']),
            'historical_result_replay')
        image=store.image_path(inspection_id).read_bytes()
        require(hashlib.sha256(image).hexdigest()==request['image']['image_sha256'],'historical_original_photo_changed')
        return historical,image,state,record,True

    @app.get('/api/inspections/{inspection_id}/dino-evidence')
    def evidence(inspection_id:str,revision:int|None=None):
        old,_image,_state,record,historical=context(inspection_id,revision)
        return {**engine.details(record['execution_receipt'],record['request']),
            'inspection_revision':old.revision,'historical':historical,'current_decision':not historical}

    @app.get('/api/inspections/{inspection_id}/roi-source-image')
    def image(inspection_id:str,revision:int|None=None):
        _old,pixels,_state,_record,_historical=context(inspection_id,revision)
        return Response(pixels,media_type='image/png',headers={'Cache-Control':'no-store'})

    @app.get('/api/inspections/{inspection_id}/roi-execution-record')
    def execution(inspection_id:str,revision:int|None=None):
        old,_image,state,record,historical=context(inspection_id,revision)
        return {'inspection_id':inspection_id,'revision':old.revision,'roi_version':state['roi_version'],
            'regions':record['request']['regions'],'model':record['request']['model_binding'],
            'execution':{'verified':True,'receipt_sha256':record['execution_receipt']['sha256']},
            'historical':historical,'current_decision':not historical,'confidence':None,'factory_qualified':False}

    @app.get('/api/inspections/{inspection_id}/report',response_class=HTMLResponse)
    def report(inspection_id:str,lang:Literal['ko','vi']='ko',revision:int|None=None):
        old,image,state,record,historical=context(inspection_id,revision)
        details=engine.details(record['execution_receipt'],record['request'])
        note=('개발 검사 · 작업자 검토 필요 · 공장 성능 미검증' if lang=='ko' else
              'Kiểm tra phát triển · Cần người vận hành xem xét · Chưa kiểm chứng tại nhà máy')
        if historical:note=('과거 검사 기록 · 현재 판정에 사용하지 않음' if lang=='ko' else
            'Hồ sơ kiểm tra trước · Không dùng cho đánh giá hiện tại')+' · '+note
        html=render_report(old,image,lang,validation_note=note)
        rectangles=''.join(f'<rect class="inspection-roi" x="{r["x"]}" y="{r["y"]}" width="{r["width"]}" height="{r["height"]}"/>' for r in state['regions'])
        html=html.replace('</svg></div>',rectangles+'</svg></div>',1)
        html=html.replace('</style>','.photo svg rect{stroke:#bd3636}.photo svg rect.inspection-roi{fill:none;stroke:#176da6;stroke-dasharray:8 5}</style>',1)
        from .catalog import defect_label
        generic='표면 결함 의심' if lang=='ko' else 'Nghi ngờ khuyết tật bề mặt'
        html=html.replace('>'+escape(defect_label('other',lang))+'</h2>','>'+generic+'</h2>')
        html=html.replace('<h3>판정 근거</h3>','<h3>실행 출처</h3>').replace('<h3>Căn cứ đánh giá</h3>','<h3>Nguồn thực thi</h3>')
        if lang=='ko':
            title='판정 근거';text=f"정상 참조 32장 · 정상 보정 64장. 이상 점수 {details['score']:.6f} / 기준 {CUT:.6f}."
            text+=' 기준 초과 패치의 연결 영역을 표시했습니다.' if details['is_defect'] else ' 기준 초과 패치가 없습니다.'
            text+=' 점수는 불량 확률이 아닙니다.'
            scope='Casting 공개 개발 사진 · 원본 512×512 · 전체 화면 ROI. 불량 유형 분류·원인 추정·공장 성능은 미검증입니다.'
            legend='파란 점선: 검사 영역 · 빨간 실선: 의심 위치';source='검증된 실행 기록'
        else:
            title='Căn cứ đánh giá';text=f"32 ảnh tham chiếu bình thường · 64 ảnh hiệu chuẩn bình thường. Điểm bất thường {details['score']:.6f} / Ngưỡng {CUT:.6f}."
            text+=' Hiển thị vùng liên thông của các patch vượt ngưỡng.' if details['is_defect'] else ' Không có patch vượt ngưỡng.'
            text+=' Điểm này không phải xác suất lỗi.'
            scope='Ảnh phát triển công khai Casting · ảnh gốc 512×512 · ROI toàn ảnh. Chưa xác minh phân loại lỗi, nguyên nhân và hiệu năng tại nhà máy.'
            legend='Nét đứt xanh: vùng kiểm tra · Nét đỏ: vị trí nghi ngờ';source='Hồ sơ thực thi đã xác minh'
        html=html.replace('<div class="photo">',f'<p>{legend} · ROI v{state["roi_version"]}</p><div class="photo">',1)
        extra=f'<section><h2>{title}</h2><p>{escape(text)}</p><p>{escape(scope)}</p><p>ROI v{state["roi_version"]} · r{old.revision} · {escape(old.model_id or "")}</p><a href="/api/inspections/{inspection_id}/roi-execution-record?revision={old.revision}">{source}</a></section>'
        return HTMLResponse(html.replace('</main>',extra+'</main>',1))
    return app
