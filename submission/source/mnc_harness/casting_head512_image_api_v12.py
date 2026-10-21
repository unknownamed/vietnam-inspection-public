"""Separate Casting image-head page and immutable assessment journal.

The existing manual/reference store is reused. Model assessments never become
Finding boxes or mutate Inspection/ReviewDecision. Only the explicit POST
dispatches the owned, fixed-head engine; reading history performs no inference.
"""
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from uuid import uuid4
import base64,hashlib,json,math,threading
from html import escape
from typing import Literal
from fastapi import HTTPException
from fastapi.responses import HTMLResponse,Response
from pydantic import Field
from .manual_roi import Contract,ROIError,BoundVersion,canonical,digest
from .manual_roi_api import create_app as manual_app,ASSETS
from .roi_reference_api_v1 import attach_reference_routes
from .company_branding_v3 import brand_html
from .storage import _now
from .casting_head512_cal128_profile_v1 import CUT

ROOT=Path(__file__).resolve().parents[1]
SCRIPT='mnc_harness/roi_inspection_static/casting-head512-image-overlay-v12.js'
HISTORY_SCRIPT='mnc_harness/roi_inspection_static/casting-head-history-language-v11.js'
REQUIRED={'mnc_harness/casting_head512_image_api_v12.py',SCRIPT,HISTORY_SCRIPT,'tools/run-casting-head512-image-api-v12.py','mnc_harness/casting_head512_cal128_profile_v1.py',
    'mnc_harness/casting_head512_image_engine_v2.py',
    'mnc_harness/catalog.py','mnc_harness/manual_roi_api.py','mnc_harness/manual_roi.py',
    'mnc_harness/roi_reference_api_v1.py','mnc_harness/roi_reference_review_v1.py',
    'mnc_harness/storage.py','mnc_harness/operator_api.py','mnc_harness/operator_store.py',
    'mnc_harness/company_branding_v1.py','mnc_harness/company_branding_v2.py','mnc_harness/company_branding_v3.py',
    'mnc_harness/manual_roi_static/index.html','mnc_harness/manual_roi_static/manual-roi.js',
    'mnc_harness/manual_roi_static/manual-roi.css','mnc_harness/static/styles.css',
    'mnc_harness/roi_inspection_static/reference-review-overlay-v1.js'}

def require(ok,code):
    if ok is not True:raise ROIError('casting_image_'+code)
def read_pin(path,expected=None):
    path=Path(path);path=path if path.is_absolute() else ROOT/path
    for p in (path,*path.parents):require(not p.is_symlink() and not (p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400),'source_alias')
    before=path.stat();require(path.is_file() and before.st_nlink==1 and 0<before.st_size<=8*1024**2,'bounded_source')
    raw=path.read_bytes();after=path.stat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
        and (expected is None or hashlib.sha256(raw).hexdigest()==expected),'source_changed')
    return raw

class AssessmentCAS(BoundVersion):
    expected_review_revision:int=Field(ge=0)

class ImageOperatorReview(AssessmentCAS):
    assessment_id:str=Field(min_length=36,max_length=36)
    decision:Literal['pending','ok','ng']
    reviewer:str=Field(min_length=1,max_length=100)
    note:str=Field(default='',max_length=4000)

class CastingImageJournal:
    """Only this image-only profile's append-only adjunct to the manual DB."""
    def __init__(self,manual,reviews,engine,validate_sources):
        self.manual=manual;self.store=manual.store;self.reviews=reviews;self.engine=engine;self.sources=validate_sources
        self.lock=threading.Lock()
        with self.store._connection() as c:c.executescript('''
            CREATE TABLE IF NOT EXISTS casting_image_assessments_v1(
                assessment_id TEXT PRIMARY KEY,inspection_id TEXT NOT NULL,created_at TEXT NOT NULL,
                document TEXT NOT NULL,document_sha256 TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS casting_image_operator_reviews_v1(
                review_id TEXT PRIMARY KEY,assessment_id TEXT NOT NULL,created_at TEXT NOT NULL,document TEXT NOT NULL);
        ''')

    def binding(self,inspection_id,payload):
        value=self.reviews.execution_binding(inspection_id,model=self.engine.recipe.binding,
            expected_revision=payload.expected_revision,expected_roi_version=payload.expected_roi_version,
            expected_review_revision=payload.expected_review_revision)
        request=value['request'];regions=request['regions']
        require(request['product_key']=='CASTING512-DEV' and request['product_family']=='other' and request['view']=='front'
            and request['image']['width']==request['image']['height']==512 and len(regions)==1
            and all(type(regions[0][k]) is int and regions[0][k]==v for k,v in {'x':0,'y':0,'width':512,'height':512}.items()),
            'confirmed_native512_fullframe_only')
        return value

    def validate_result(self,result,request):
        require(type(result) is dict and result['role']=='CASTING_NATIVE512_IMAGE_ASSESSMENT'
            and result['request_sha256']==digest(request) and result['model_binding']==self.engine.recipe.binding.model_dump()
            and result['image']==request['image'] and result['roi_version']==request['roi_version'] and result['roi_sha256']==request['roi_sha256'],
            'actual_result_request_binding')
        a=result['image_assessment']
        require(type(a['is_defect']) is bool and type(a['logit']) is float and math.isfinite(a['logit'])
            and a['cutoff']==CUT and a['is_defect']==(a['logit']>a['cutoff'])
            and a['positive_rule']=='strict_greater_ties_normal' and a['normal_CAL_count']==128
            and a['score_is_probability'] is False and a['confidence'] is a['localization'] is a['defect_type'] is None,
            'fixed_signed_image_only_decision')
        require(result['cleanup_verified'] is True and result['remaining_processes']==0
            and result['actual_backbone_forwards']==1 and result['new_optimizer_updates']==result['REF_CAL_forwards']==0
            and result['operator_review_decision_changed'] is result['factory_qualified'] is False,'actual_closed_image_query_only')
        verifier=getattr(self.engine,'verify_result',None)
        require(callable(verifier),'retained_receipt_verifier_required')
        verifier(result,request,self.store.image_path(request['inspection_id']))
        return a

    def public(self,value):
        value=deepcopy(value)
        if value['record'] is not None:
            public=self.engine.public_result(value['record']['result'])
            require(public['role']=='CASTING_NATIVE512_IMAGE_ASSESSMENT','public_image_role')
            value['record']['result']=public
        return value

    def assess(self,inspection_id,payload):
        self.sources();bound=self.binding(inspection_id,payload)
        if not self.lock.acquire(blocking=False):raise HTTPException(409,{'code':'casting_image_busy'})
        try:
            current=self.current(inspection_id)
            if current['current']:
                require(current['record']['reference_binding']==bound,'current_binding_changed')
                return current
            request=deepcopy(bound['request']);result=self.engine.assess(request,self.store.image_path(inspection_id))
            self.validate_result(result,request)
            require(result['reference_binding']==bound,'actual_reference_confirmation')
            record={'schema_version':1,'assessment_id':str(uuid4()),'created_at':_now().isoformat(),
                'inspection_id':inspection_id,'store_binding_sha256':self.manual.binding_sha256,
                'request':request,'reference_binding':bound,'result':result}
            with self.store._connection() as c:
                c.execute('BEGIN IMMEDIATE')
                self.reviews.validate_current_binding(inspection_id,bound,model=self.engine.recipe.binding,
                    expected_revision=payload.expected_revision,expected_roi_version=payload.expected_roi_version,
                    expected_review_revision=payload.expected_review_revision)
                c.execute('INSERT INTO casting_image_assessments_v1 VALUES(?,?,?,?,?)',
                    (record['assessment_id'],inspection_id,record['created_at'],canonical(record),digest(record)))
                c.commit()
            return self.current(inspection_id)
        finally:self.lock.release()

    def retained(self,inspection_id,assessment_id):
        self.sources()
        with self.store._connection() as c:
            self.store._row(c,inspection_id)
            row=c.execute('SELECT document,document_sha256 FROM casting_image_assessments_v1 WHERE assessment_id=? AND inspection_id=?',
                (assessment_id,inspection_id)).fetchone()
            require(row is not None,'retained_assessment_required');record=json.loads(row[0])
            require(digest(record)==row[1] and record['store_binding_sha256']==self.manual.binding_sha256,'journal_bytes_or_store_changed')
            old=c.execute('SELECT document FROM manual_roi_history WHERE inspection_id=? AND version=?',
                (inspection_id,record['request']['roi_version'])).fetchone()
            require(old is not None,'retained_ROI_history_required');old=json.loads(old[0])
            review_rows=c.execute('SELECT document FROM casting_image_operator_reviews_v1 WHERE assessment_id=? ORDER BY created_at,rowid',
                (assessment_id,)).fetchall()
        request=record['request'];bound=record['reference_binding'];confirmation=bound['confirmation']
        require(bound['request']==request and bound['request_sha256']==digest(request)
            and bound['confirmation_sha256']==digest(confirmation) and confirmation['image']==request['image']
            and confirmation['roi_sha256']==request['roi_sha256'] and confirmation['roi_version']==request['roi_version']
            and confirmation['regions']==request['regions'] and old['roi_sha256']==request['roi_sha256']
            and old['regions']==request['regions'] and old['image']==request['image'],'retained_reference_photo_ROI_link')
        selected=confirmation['reference'];reference=self.reviews.reference(selected['reference_id'],selected['version'])
        require(reference['document_sha256']==selected['document_sha256']
            and any(r.get('confirmation')==confirmation for r in self.reviews.history(inspection_id)),
            'retained_real_operator_confirmation')
        self.validate_result(record['result'],request)
        review_history=[json.loads(row[0]) for row in review_rows]
        require(all(r['assessment_id']==assessment_id and r['assessment_sha256']==digest(record)
            and r['decision'] in ('pending','ok','ng') and r['operator_judgment_separate_from_model'] is True
            for r in review_history),'retained_operator_review_assessment_link')
        is_current=False
        try:
            state=self.reviews.get(inspection_id)
            now=self.reviews.execution_binding(inspection_id,model=self.engine.recipe.binding,
                expected_revision=state['inspection_revision'],expected_roi_version=state['roi']['roi_version'],
                expected_review_revision=state['review']['review_revision'])
            is_current=canonical(now)==canonical(bound)
        except ROIError:pass
        return {'record':record,'record_sha256':digest(record),'current':is_current,'historical':not is_current,
            'operator_review':review_history[-1] if review_history else None,'operator_review_history':review_history,'reinspection_required':not is_current}

    def current(self,inspection_id):
        with self.store._connection() as c:
            self.store._row(c,inspection_id)
            row=c.execute('SELECT assessment_id FROM casting_image_assessments_v1 WHERE inspection_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1',
                (inspection_id,)).fetchone()
        return self.retained(inspection_id,row[0]) if row else {'record':None,'current':False,'historical':False,'operator_review':None,'reinspection_required':True}

    def history(self,inspection_id):
        with self.store._connection() as c:
            self.store._row(c,inspection_id)
            rows=c.execute('SELECT assessment_id,created_at,document_sha256 FROM casting_image_assessments_v1 WHERE inspection_id=? ORDER BY created_at,rowid',(inspection_id,)).fetchall()
        return {'items':[dict(assessment_id=r[0],created_at=r[1],record_sha256=r[2]) for r in rows]}

    def review(self,inspection_id,payload):
        bound=self.binding(inspection_id,payload);value=self.retained(inspection_id,payload.assessment_id)
        require(value['current'] and value['record']['reference_binding']==bound,'current_assessment_review_required')
        actor=payload.reviewer.strip();require(bool(actor),'reviewer_required')
        record={'schema_version':1,'assessment_id':payload.assessment_id,'assessment_sha256':value['record_sha256'],
            'created_at':_now().isoformat(),'decision':payload.decision,'reviewer':actor,'note':payload.note.strip(),
            'operator_judgment_separate_from_model':True}
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE')
            self.reviews.validate_current_binding(inspection_id,bound,model=self.engine.recipe.binding,
                expected_revision=payload.expected_revision,expected_roi_version=payload.expected_roi_version,
                expected_review_revision=payload.expected_review_revision)
            c.execute('INSERT INTO casting_image_operator_reviews_v1 VALUES(?,?,?,?)',(str(uuid4()),payload.assessment_id,record['created_at'],canonical(record)));c.commit()
        return self.current(inspection_id)

def render_image_report(value,image,lang):
    require(lang in ('ko','vi'),'report_language');ko=lang=='ko';record=value['record'];result=record['result'];a=result['image_assessment']
    decision=('불량 의심' if a['is_defect'] else '정상 기준 범위') if ko else ('Nghi ngờ lỗi' if a['is_defect'] else 'Trong ngưỡng bình thường')
    label={'ok':'양품','ng':'불량','pending':'검토 대기'} if ko else {'ok':'Đạt','ng':'Lỗi','pending':'Chờ đánh giá'}
    review=value['operator_review'];operator=label[review['decision']] if review else label['pending']
    request=record['request'];confirmation=record['reference_binding']['confirmation'];reference=confirmation['reference']
    title='부품 검사 보고서' if ko else 'Báo cáo kiểm tra chi tiết'
    scope='Casting 공개 개발 · 원본512×512 전체화면 · 이미지 판정. 현장 성능은 검증하지 않았습니다.' if ko else 'Casting công khai để phát triển · ảnh gốc512×512 toàn ảnh · đánh giá ảnh. Chưa xác minh hiệu năng tại nhà máy.'
    state=('현재 검사' if value['current'] else '과거 검사 기록 · 현재 판정에 사용하지 않음') if ko else ('Kết quả hiện tại' if value['current'] else 'Hồ sơ trước · Không dùng cho đánh giá hiện tại')
    regions=''.join('<rect x="{x}" y="{y}" width="{width}" height="{height}"/>'.format(**r) for r in request['regions'])
    photo=base64.b64encode(image).decode('ascii');name='품질검사' if ko else 'KIỂM TRA CHẤT LƯỢNG'
    e=lambda v:escape(str(v));note='<p>'+e(review['note'])+'</p>' if review and review['note'] else ''
    text=f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{title}</title><style>
body{{font:14px system-ui;margin:0;color:#231F20;background:#fff}}main{{max-width:960px;margin:auto;padding:32px}}.document-header{{border-top:4px solid #E35929;padding-top:18px}}.meta{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}dt{{font-size:12px;color:#635D5A}}dd{{margin:3px 0;overflow-wrap:anywhere}}section{{margin-top:24px;padding-top:16px;border-top:1px solid #E6E1DE}}.photo{{position:relative}}.photo img{{width:100%;display:block}}.photo svg{{position:absolute;inset:0;width:100%;height:100%}}.photo rect{{fill:none;stroke:#176da6;stroke-width:2;stroke-dasharray:8 5}}.decision{{padding:16px;background:#FAF9F8}}a{{color:#B94014}}</style></head><body><main>
<header class="document-header"><div><p class="brand">{name}</p><h1>{title}</h1><p>{e(state)}</p></div></header>
<dl class="meta"><div><dt>{'검사 ID' if ko else 'Mã kiểm tra'}</dt><dd>{e(record['inspection_id'])}</dd></div><div><dt>{'개선 프로필' if ko else 'Hồ sơ cải tiến'}</dt><dd>TRAIN512 · head200 · CAL128</dd></div><div><dt>ROI</dt><dd>v{request['roi_version']} · {e(reference['reference_id'])} / v{reference['version']}</dd></div><div><dt>{'검사 시각' if ko else 'Thời điểm kiểm tra'}</dt><dd>{e(record['created_at'])}</dd></div></dl>
<section class="decision"><h2>{'이미지 판정' if ko else 'Đánh giá ảnh'}</h2><p>{e(decision)}</p><p>logit {a['logit']:.6f} / {'기준' if ko else 'Ngưỡng'} {a['cutoff']:.6f}</p></section>
<section><h2>{'검사 영역' if ko else 'Vùng kiểm tra'}</h2><p>{'파란 점선: 확정 검사 영역' if ko else 'Nét đứt xanh: ROI đã xác nhận'}</p><div class="photo"><img alt="{'검사 사진' if ko else 'Ảnh kiểm tra'}" src="data:image/png;base64,{photo}"><svg viewBox="0 0 512 512" aria-hidden="true">{regions}</svg></div></section>
<section><h2>{'작업자 판정' if ko else 'Đánh giá của người vận hành'}</h2><p>{e(operator)}</p>{('<p>'+e(review['reviewer'])+'</p>') if review else ''}{note}</section>
<section><h2>{'실행 근거' if ko else 'Nguồn thực thi'}</h2><p>{e(scope)}</p><p>{e(result['model_binding']['model_id'])}</p><p>{'정상 보정128장 · 점수는 불량 확률이 아닙니다.' if ko else '128 ảnh hiệu chuẩn bình thường · Điểm không phải xác suất lỗi.'}</p><p>SHA {e(result['execution_receipt_sha256'])}</p><p>{e(confirmation['confirmed_by'])} · {e(confirmation['confirmed_at'])}</p></section></main></body></html>'''
    return brand_html(text)

def create_app(data_dir,*,source_freeze,engine_factory=None,allow_test_fixtures=False):
    if not allow_test_fixtures:
        target=Path(data_dir).resolve();namespace=(ROOT/'runtime/casting-head512-image-api-v12').resolve()
        require(target==namespace or target.is_relative_to(namespace),'independent_image_profile_store_required')
        for item in (Path(data_dir),*Path(data_dir).parents):
            require(not item.is_symlink() and not (item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400),'store_alias')
    freeze_raw=read_pin(source_freeze);freeze_sha=hashlib.sha256(freeze_raw).hexdigest();freeze=json.loads(freeze_raw)
    require(freeze['review_state']=='Root_reviewed_frozen','Root_reviewed_source_freeze_required')
    pins={p['path']:p for p in freeze['source_pins']};require(REQUIRED<=set(pins),'API_UI_launcher_catalog_source_pins_required')
    def sources():
        require(hashlib.sha256(read_pin(source_freeze)).hexdigest()==freeze_sha,'source_freeze_changed')
        for name in REQUIRED:require(len(read_pin(name,pins[name]['sha256']))==pins[name]['bytes'],'source_pin_size')
    sources();app=manual_app(data_dir);reviews=attach_reference_routes(app);manual=app.state.manual_roi;store=app.state.store
    if engine_factory is None:
        from .casting_head512_image_engine_v2 import CastingHeadImageEngine
        engine_factory=CastingHeadImageEngine
    else:require(allow_test_fixtures,'explicit_test_engine_only')
    engine=engine_factory(reviews,source_freeze,catalog_sha256=pins['mnc_harness/catalog.py']['sha256'])
    def all_sources():sources();engine.verify_sources()
    all_sources()
    journal=CastingImageJournal(manual,reviews,engine,all_sources);app.state.casting_image_journal=journal
    app.state.casting_image_engine=engine
    original_config=next(r.endpoint for r in app.routes if getattr(r,'path',None)=='/api/config')
    remove={'/','/api/config','/api/inspections/{inspection_id}/analyze','/api/inspections/{inspection_id}/report'}
    app.router.routes[:]=[r for r in app.routes if getattr(r,'path',None) not in remove]
    @app.get('/api/config')
    def config():
        value=original_config();value['casting_image_profile']={'model_binding':engine.recipe.binding.model_dump(),'name':'TRAIN512 head200 CAL128',
            'native_size':[512,512],'fullframe_only':True,'image_assessment_separate_from_operator_review':True,'factory_qualified':False,'test_fixture':allow_test_fixtures};return value
    @app.post('/api/inspections/{inspection_id}/analyze')
    def disallow_old(inspection_id:str):raise HTTPException(423,{'code':'casting_image_explicit_profile_route_required'})
    @app.post('/api/inspections/{inspection_id}/casting-image-analyze')
    def analyze(inspection_id:str,payload:AssessmentCAS):return journal.public(journal.assess(inspection_id,payload))
    @app.get('/api/inspections/{inspection_id}/casting-image-assessment')
    def assessment(inspection_id:str,assessment_id:str|None=None):return journal.public(journal.retained(inspection_id,assessment_id) if assessment_id else journal.current(inspection_id))
    @app.get('/api/inspections/{inspection_id}/casting-image-history')
    def history(inspection_id:str):return journal.history(inspection_id)
    @app.post('/api/inspections/{inspection_id}/casting-image-review')
    def review(inspection_id:str,payload:ImageOperatorReview):return journal.public(journal.review(inspection_id,payload))
    @app.get('/api/inspections/{inspection_id}/report',response_class=HTMLResponse)
    def report(inspection_id:str,lang:Literal['ko','vi']='ko',assessment_id:str|None=None):
        value=journal.retained(inspection_id,assessment_id) if assessment_id else journal.current(inspection_id)
        require(value['record'] is not None,'actual_assessment_report_required')
        require(assessment_id is not None or value['current'],'ROI_changed_reinspection_required')
        return HTMLResponse(render_image_report(journal.public(value),store.image_path(inspection_id).read_bytes(),lang))
    @app.get('/casting-head512-image-ui-v12.js')
    def script():
        all_sources();return Response((ASSETS/'manual-roi.js').read_text(encoding='utf-8')+'\n'+(ROOT/'mnc_harness/roi_inspection_static/reference-review-overlay-v1.js').read_text(encoding='utf-8')+'\n'+read_pin(SCRIPT).decode('utf-8')+'\n'+read_pin(HISTORY_SCRIPT).decode('utf-8'),media_type='text/javascript')
    @app.get('/',response_class=HTMLResponse)
    def index():
        all_sources();html=(ASSETS/'index.html').read_text(encoding='utf-8').replace('/static/manual-roi.js','/casting-head512-image-ui-v12.js')
        return HTMLResponse(brand_html(html))
    return app
