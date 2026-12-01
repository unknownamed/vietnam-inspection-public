"""새 이미지-only 경계만 실제 ROI 확정 저장소+명시적 fake로 확인한다."""
from array import array
from copy import deepcopy
from dataclasses import replace
import hashlib,io,json
from pathlib import Path
from uuid import uuid4
from PIL import Image
import pytest

from mnc_harness.storage import Store
from mnc_harness.manual_roi import ManualROIStore,digest
from mnc_harness.roi_reference_review_v1 import ROIReferenceReviewStore
from mnc_harness.casting_head200_cal128_profile_v1 import CastingHeadCAL128Recipe,CUT
from mnc_harness.adapters.casting_head200_cal128_v1 import (CastingHeadAssessmentAdapter,OwnedCastingMeanQueryVerifier,VerifiedCastingMeanQuery,FixedCastingCPUHead,FixedHeadLogit,assessment_presentation)

def png(color):
    out=io.BytesIO();Image.new('RGB',(512,512),color).save(out,format='PNG');return out.getvalue()
def full():return {'id':str(uuid4()),'label':'전체화면','x':0,'y':0,'width':512,'height':512}
def expected(review,identity):
    state=review.get(identity)
    return {'expected_revision':state['inspection_revision'],'expected_roi_version':state['roi']['roi_version'],'expected_review_revision':state['review']['review_revision']}
def write(path,value):
    raw=json.dumps(value,sort_keys=True).encode();path.write_bytes(raw);return {'path':str(path),'sha256':hashlib.sha256(raw).hexdigest()}

class FakeVerifier(OwnedCastingMeanQueryVerifier):
    test_fixture=True
    def __init__(self,tmp):
        self.receipt=write(tmp/'closed-query.json',{'explicit_synthetic':True});self.freeze=write(tmp/'fake-freeze.json',{'explicit_synthetic':True})
        self.calls=[];self.hook=None;self.change=None
    def verify(self,receipt_pin,feature_request):
        self.calls.append(deepcopy(feature_request));raw=array('f',[1.0]+[0.0]*4095).tobytes()
        value=VerifiedCastingMeanQuery(digest(feature_request),feature_request['image_sha256'],feature_request['decoded_pixel_sha256'],raw,hashlib.sha256(raw).hexdigest(),receipt_pin,self.freeze)
        if self.change:value=replace(value,**self.change)
        if self.hook:self.hook()
        return value
class FakeHead(FixedCastingCPUHead):
    test_fixture=True
    def __init__(self,value):self.value=value;self.calls=0;self.hook=None
    def score(self,raw):
        self.calls+=1
        if self.hook:self.hook()
        return FixedHeadLogit(float(self.value))

@pytest.fixture
def setup(tmp_path):
    store=Store(tmp_path/'store');manual=ManualROIStore(store);review=ROIReferenceReviewStore(manual)
    source=store.create_inspection({'part_number':'CASTING512-DEV','product_family':'other'},png('white'),'source.png',512,512)
    target=store.create_inspection({'part_number':'CASTING512-DEV','product_family':'other'},png('gray'),'target.png',512,512)
    reference=review.save_reference(source_inspection_id=source.id,expected_source_revision=source.revision,scope={'customer':'개발','product':'CASTING512-DEV','view':'front'},regions=[full()],provenance={'source':'synthetic','permitted_use':'offline test'},name='합성 기준',actor='작업자')
    recipe=CastingHeadCAL128Recipe(catalog_sha256='a'*64);verifier=FakeVerifier(tmp_path);head=FakeHead(CUT+1)
    adapter=CastingHeadAssessmentAdapter(recipe,review,verifier,cpu_head=head,allow_test_fixtures=True)
    return {'store':store,'review':review,'target':target,'reference':reference,'recipe':recipe,'verifier':verifier,'head':head,'adapter':adapter}
def ready(s):
    review=s['review'];identity=s['target'].id;ref=s['reference']
    review.select(identity,reference_id=ref['reference_id'],version=ref['version'],actor='작업자',**expected(review,identity))
    review.edit(identity,regions=[full()],actor='작업자',**expected(review,identity))
    review.confirm(identity,actor='검토자',**expected(review,identity))
def request(s):
    review=s['review'];identity=s['target'].id
    return review.execution_binding(identity,model=s['recipe'].binding,**expected(review,identity))['request']
def assess(s,req=None):return s['adapter'].assess(req or request(s),s['store'].image_path(s['target'].id),s['verifier'].receipt)

def test_confirmation_missing_blocks_both_feature_and_CPU(setup):
    s=setup
    # 현재 저장된 원 ROI 요청을 만들 수 있어도 reference 확정 없이는 실행하지 않는다.
    from mnc_harness.manual_roi import request_for
    manual=s['review'].manual;state=manual.get(s['target'].id)
    manual.save(s['target'].id,{'expected_revision':state['inspection']['revision'],'expected_roi_version':state['roi']['roi_version'],'view':'front','regions':[full()]})
    state=manual.get(s['target'].id);inspection=s['store'].get_inspection(s['target'].id)
    req=request_for(inspection,state['roi'],state['roi']['image'],s['recipe'].binding)
    with pytest.raises(Exception):assess(s,req)
    assert s['verifier'].calls==[] and s['head'].calls==0

@pytest.mark.parametrize('offset,is_defect',[(-1,False),(0,False),(1,True)])
def test_single_image_gate_has_null_location_type_probability_and_KO_VI_match(setup,offset,is_defect):
    s=setup;ready(s);s['head'].value=CUT+offset;value=assess(s)
    a=value['image_assessment'];assert a['is_defect'] is is_defect and a['localization'] is a['defect_type'] is a['confidence'] is None and a['score_is_probability'] is False
    assert 'findings' not in value and 'patch_map' not in value and value['operator_review_decision_changed'] is False
    assert value['reference_binding']['confirmation']['reference']['reference_id']==s['reference']['reference_id'] and s['head'].calls==1
    ko=assessment_presentation(value,'ko');vi=assessment_presentation(value,'vi')
    assert ko['decision']==('불량 의심' if is_defect else '정상 기준 범위') and vi['decision']==('Nghi ngờ lỗi' if is_defect else 'Trong ngưỡng bình thường')
    assert ko['logit']==vi['logit']==a['logit'] and ko['execution_receipt']==vi['execution_receipt']==a['execution_receipt']
    assert ko['localization'] is ko['defect_type'] is ko['confidence'] is None and ko['render_suspect_boxes'] is ko['render_type_or_cause_sections'] is False

@pytest.mark.parametrize('change',[{'cleanup_verified':False},{'new_optimizer_updates':False},{'raw_RGB_sha256':'b'*64},{'scope':'foreign'},{'mean_feature_bytes':b'\0'*16384,'mean_feature_sha256':hashlib.sha256(b'\0'*16384).hexdigest()}])
def test_unverified_or_relabelled_features_block_CPU(setup,change):
    s=setup;ready(s);s['verifier'].change=change
    with pytest.raises(ValueError):assess(s)
    assert s['head'].calls==0

def test_ROI_changed_after_feature_verification_preserves_cleanup_and_blocks_commit(setup):
    s=setup;ready(s);req=request(s)
    s['verifier'].hook=lambda:s['review'].edit(s['target'].id,regions=[full()],actor='수정자',**expected(s['review'],s['target'].id))
    with pytest.raises(Exception):assess(s,req)
    assert s['adapter'].last_verified_feature.cleanup_verified is True and s['head'].calls==0

def test_ROI_changed_during_CPU_blocks_projection(setup):
    s=setup;ready(s);req=request(s)
    s['head'].hook=lambda:s['review'].edit(s['target'].id,regions=[full()],actor='수정자',**expected(s['review'],s['target'].id))
    with pytest.raises(Exception):assess(s,req)
    assert s['adapter'].last_verified_feature.cleanup_verified is True and s['head'].calls==1

def test_arbitrary_ROI_rejected_before_feature_or_CPU(setup):
    s=setup;ready(s);req=request(s);req['regions'][0]['width']=256
    with pytest.raises(ValueError):assess(s,req)
    assert s['verifier'].calls==[] and s['head'].calls==0

def test_fake_backend_cannot_be_registered_as_product_by_default(setup):
    s=setup
    with pytest.raises(ValueError):CastingHeadAssessmentAdapter(s['recipe'],s['review'],s['verifier'],cpu_head=s['head'])

def test_CPU_head_lock_serializes_lazy_profile_without_importing_torch(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import threading,time,sys
    head=FixedCastingCPUHead();state={'active':0,'peak':0,'calls':0};lock=threading.Lock()
    def fake_locked(raw):
        with lock:state['active']+=1;state['calls']+=1;state['peak']=max(state['peak'],state['active'])
        time.sleep(.01)
        with lock:state['active']-=1
        return FixedHeadLogit(CUT)
    monkeypatch.setattr(head,'_score_locked',fake_locked)
    with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(head.score,[b'first',b'second']))
    assert state['calls']==2 and state['peak']==1 and 'torch' not in sys.modules

def test_engine_public_projection_has_no_private_receipt_or_mean_path(setup):
    from mnc_harness.casting_head200_image_engine_v1 import CastingHeadImageEngine
    s=setup;ready(s);value=assess(s)
    value.update(recipe_id=s['recipe'].policy()['recipe_id'],query_session_id=str(uuid4()),query_job_id=str(uuid4()),closed_query_report=s['verifier'].receipt)
    public=CastingHeadImageEngine.public_result(object(),value)
    encoded=json.dumps(public,ensure_ascii=False)
    assert '"path"' not in encoded and str(s['verifier'].receipt['path']) not in encoded and 'mean_feature' not in encoded
    assert public['execution_receipt_sha256']==s['verifier'].receipt['sha256'] and public['image_assessment']['localization'] is None

def test_engine_history_replays_old_confirmation_after_current_ROI_changes(setup,tmp_path,monkeypatch):
    import mnc_harness.casting_head200_image_engine_v1 as module
    s=setup;ready(s);req=request(s);feature_request=s['adapter'].feature_request(req,s['store'].image_path(s['target'].id));value=assess(s)
    engine=object.__new__(module.CastingHeadImageEngine);engine.recipe=s['recipe'];engine.review=s['review'];engine.verifier=s['verifier'];engine.verifier._sources=lambda:None
    engine.source_pin=s['verifier'].freeze
    session=str(uuid4());value.update(recipe_id=s['recipe'].policy()['recipe_id'],query_session_id=session,query_job_id=str(uuid4()),closed_query_report=s['verifier'].receipt,feature_request=feature_request,source_registration=engine.source_pin)
    monkeypatch.setattr(module,'ROOT',tmp_path)
    path=tmp_path/module.QA/session/'image-assessment.json';path.parent.mkdir(parents=True);retained=write(path,value);result={**value,'retained_assessment':retained}
    s['review'].edit(s['target'].id,regions=[full()],actor='새차수',**expected(s['review'],s['target'].id))
    assert engine.verify_result(result,req,s['store'].image_path(s['target'].id))==result
    changed=deepcopy(result);changed['image_assessment']['logit']+=1
    with pytest.raises(ValueError):engine.verify_result(changed,req,s['store'].image_path(s['target'].id))
