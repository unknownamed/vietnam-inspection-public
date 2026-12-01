"""MPDDwhite1024 reference selection and confirmation-gated 7B inspection with historical reports.

The official model/bank/cutoff stay unchanged. A new source registration binds
the review gate. History replays its snapshot, ROI, input and owned receipt.
Changing ROI still blocks the current report until a new analysis succeeds.
"""
from pathlib import Path
import hashlib,json
from html import escape
from typing import Literal
from fastapi.responses import HTMLResponse,Response
from .contracts import Inspection
from .manual_roi import ROIError,digest,canonical,BoundVersion
from .roi_inspection_provider import admission_document,project_execution
from .mpdd_query_v1_engine import create_app as selected_app,require,ROOT,CUT
from .reports import render_report

def create_app(data_dir,*,source_freeze):
    app=selected_app(data_dir,source_freeze=source_freeze)
    from .roi_reference_api_v1 import attach_reference_routes
    from .roi_reference_execution_v1 import ReferenceConfirmedBackend
    attach_reference_routes(app)
    journal=app.state.roi_provider;raw_engine=app.state.dino7b_engine;store=app.state.store
    reviews=app.state.roi_reference_review
    backend=ReferenceConfirmedBackend(journal.backend,reviews,Path(data_dir)/'reference-executions-v1')
    journal.backend=backend
    class ReferenceEvidence:
        def admission_for_request(self,request):return backend.admission_for_request(request)
        def verify(self,pin,request):return backend.verify(pin,request)
        def details(self,pin,request):return backend.details(raw_engine,pin,request)
    engine=ReferenceEvidence()
    paths={'/api/inspections/{inspection_id}/report','/api/inspections/{inspection_id}/dino-evidence',
        '/api/inspections/{inspection_id}/roi-execution-record','/api/inspections/{inspection_id}/roi-source-image',
        '/api/inspections/{inspection_id}/analyze','/roi-provider-ui.js',
        '/api/inspections/{inspection_id}/roi-reference-review'}
    original_script=next(r.endpoint for r in app.routes if getattr(r,'path',None)=='/roi-provider-ui.js')
    app.router.routes[:]=[r for r in app.routes if getattr(r,'path',None) not in paths]

    from fastapi import HTTPException

    @app.get('/roi-provider-ui.js')
    def reference_script():
        raw_engine._sources()
        return Response(original_script().body.decode()+'\n'+(ROOT/'mnc_harness/roi_inspection_static/reference-review-overlay-v1.js').read_text(encoding='utf-8')
            +'\n'+(ROOT/'mnc_harness/roi_inspection_static/company-display-overlay-v2.js').read_text(encoding='utf-8'),media_type='text/javascript')

    @app.post('/api/inspections/{inspection_id}/analyze')
    def analyze(inspection_id:str,payload:BoundVersion):
        # Validate confirmation before the existing journal reserves an owner.
        current=reviews.get(inspection_id)
        reviews.execution_binding(inspection_id,model=backend.admission().model_binding,
            expected_revision=payload.expected_revision,expected_roi_version=payload.expected_roi_version,
            expected_review_revision=current['review']['review_revision'])
        return journal.analyze(inspection_id,payload.expected_revision,payload.expected_roi_version)

    @app.get('/api/inspections/{inspection_id}/roi-reference-review')
    def reference_state(inspection_id:str):
        value=reviews.get(inspection_id);value['execution_current']=False
        if value['confirmation_current']:
            try:
                _old,_pixels,_roi,record=journal.report_context(inspection_id)
                linked=backend.reference_record(record['execution_receipt'],record['request'])
                if linked['reference_binding']['confirmation_sha256']==digest(value['review']['confirmation']):
                    value['execution_current']=True;value['reinspection_required']=False
            except (ROIError,KeyError):pass
        return {'workflow':value,'inspection_state':journal.get(inspection_id)}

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
        binding=record['request']['model_binding'];accepted={r.id for r in old.findings}
        return {'inspection_id':inspection_id,'revision':old.revision,'roi_version':state['roi_version'],
            'regions':record['request']['regions'],
            'findings':[{**r,'accepted':r['id'] in accepted} for r in record['result']['findings']],
            'image':{'url':f'/api/inspections/{inspection_id}/roi-source-image?revision={old.revision}',
                'width':old.image_width,'height':old.image_height},
            'model':{'id':binding['model_id'],'model_sha256':binding['model_sha256'],'policy_sha256':binding['policy_sha256']},
            'use_scope':record['admission']['use_scope'],
            'execution':{'verified':True,'receipt_sha256':record['execution_receipt']['sha256'],
                'record_url':f'/api/inspections/{inspection_id}/roi-execution-record?revision={old.revision}'},
            'historical':historical,'current_decision':not historical,'confidence':None,'factory_qualified':False}

    @app.get('/api/inspections/{inspection_id}/report',response_class=HTMLResponse)
    def report(inspection_id:str,lang:Literal['ko','vi']='ko',revision:int|None=None):
        old,image,state,record,historical=context(inspection_id,revision)
        details=engine.details(record['execution_receipt'],record['request'])
        note=('공개 자료 개발 검사 · 작업자 검토 필요' if lang=='ko' else
              'Kiểm tra phát triển trên dữ liệu công khai · Cần người vận hành xem xét')
        if historical:note=('과거 검사 기록 · 현재 판정에 사용하지 않음' if lang=='ko' else
            'Hồ sơ kiểm tra trước · Không dùng cho đánh giá hiện tại')+' · '+note
        html=render_report(old,image,lang,validation_note=note)
        html=html.replace(escape(f'{old.model_id} · {old.model_version}'),escape(old.model_id or ''))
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
            scope='MPDD bracket_white 공개 개발 사진 · 원본 1024×1024 · 전체 화면 ROI · 64×64 패치 지도.'
            legend='파란 점선: 검사 영역 · 빨간 실선: 의심 위치';source='검증된 실행 기록'
        else:
            title='Căn cứ đánh giá';text=f"32 ảnh tham chiếu bình thường · 64 ảnh hiệu chuẩn bình thường. Điểm bất thường {details['score']:.6f} / Ngưỡng {CUT:.6f}."
            text+=' Hiển thị vùng liên thông của các patch vượt ngưỡng.' if details['is_defect'] else ' Không có patch vượt ngưỡng.'
            text+=' Điểm này không phải xác suất lỗi.'
            scope='Ảnh phát triển công khai MPDD bracket_white · ảnh gốc 1024×1024 · ROI toàn ảnh · bản đồ patch 64×64.'
            legend='Nét đứt xanh: vùng kiểm tra · Nét đỏ: vị trí nghi ngờ';source='Hồ sơ thực thi đã xác minh'
        html=html.replace('<div class="photo">',f'<p>{legend} · ROI v{state["roi_version"]}</p><div class="photo">',1)
        extra=f'<section><h2>{title}</h2><p>{escape(text)}</p><p>{escape(scope)}</p><p>ROI v{state["roi_version"]} · r{old.revision} · {escape(old.model_id or "")}</p><a href="/api/inspections/{inspection_id}/roi-execution-record?revision={old.revision}">{source}</a></section>'
        if details.get('reference_review_applied') is True:
            reference=details['ROI_reference'];confirmation=details['ROI_confirmation']
            label='ROI 기준 · 작업자 확정' if lang=='ko' else 'Mẫu ROI · Người vận hành xác nhận'
            registered=reviews.reference(reference['reference_id'],reference['version'])
            purpose=('ROI 기준 사진은 검사 영역 제안·확정에만 사용합니다. 모델의 정상 참조와 보정 기준은 유지됩니다.' if lang=='ko' else
                'Ảnh mẫu ROI chỉ dùng để đề xuất và xác nhận vùng kiểm tra. Tham chiếu bình thường và ngưỡng hiệu chuẩn của mô hình được giữ nguyên.')
            extra+=f'<section><h2>{label}</h2><p>{escape(registered["name"])} · v{reference["version"]}</p><p>{escape(confirmation["confirmed_by"])} · {escape(confirmation["confirmed_at"])}</p><p>{escape(registered["photo_provenance"]["source"])}</p><p>{escape(purpose)}</p></section>'
        source_title='모델 출처 · 공식 DINOv3-7B' if lang=='ko' else 'Nguồn mô hình · DINOv3-7B chính thức'
        extra+=f'<p><a href="https://huggingface.co/facebook/dinov3-vit7b16-pretrain-lvd1689m" rel="noopener noreferrer">{source_title}</a></p>'
        return HTMLResponse(html.replace('</main>',extra+'</main>',1))
    # Reuse reviewed branding functions without the old Casting v7 wrapper's
    # fixed model registration. Presentation and model policy remain separate.
    from .company_branding_v2 import install_company_branding
    from .company_branding_v3 import install_report_wording
    install_company_branding(app,validate_presentation=raw_engine._sources)
    install_report_wording(app,validate_presentation=raw_engine._sources)
    return app
