"""New image-only journal/UI contracts, explicit fake engine, zero ML/SSH."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import hashlib,io,json
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from mnc_harness.casting_head200_image_api_v9 import create_app,REQUIRED,ROOT
from mnc_harness.manual_roi import ModelBinding,digest

CUT=-1.9374415874481201

class FakeEngine:
    test_fixture=True
    def __init__(self,review_store,source_freeze,*,catalog_sha256):
        self.reviews=review_store;self.calls=0;self.logit=1.0
        self.recipe=SimpleNamespace(binding=ModelBinding(model_id='explicit-Casting-test-fake',model_sha256='a'*64,policy_sha256='b'*64,catalog_sha256=catalog_sha256))
    def assess(self,request,image_path):
        self.calls+=1;state=self.reviews.get(request['inspection_id'])
        bound=self.reviews.execution_binding(request['inspection_id'],model=self.recipe.binding,expected_revision=state['inspection_revision'],expected_roi_version=state['roi']['roi_version'],expected_review_revision=state['review']['review_revision'])
        return {'schema_version':1,'role':'CASTING_NATIVE512_IMAGE_ASSESSMENT','request_sha256':digest(request),'model_binding':self.recipe.binding.model_dump(),
            'image':request['image'],'roi_version':request['roi_version'],'roi_sha256':request['roi_sha256'],'reference_binding':bound,'qualification':{'private_path':'DO-NOT-SHARE'},
            'image_assessment':{'is_defect':self.logit>CUT,'logit':self.logit,'cutoff':CUT,'positive_rule':'strict_greater_ties_normal','normal_CAL_count':128,
            'score_is_probability':False,'confidence':None,'localization':None,'defect_type':None,'execution_receipt':{'path':'DO-NOT-SHARE','sha256':'c'*64}},
            'cleanup_verified':True,'remaining_processes':0,'actual_backbone_forwards':1,'new_optimizer_updates':0,'REF_CAL_forwards':0,
            'operator_review_decision_changed':False,'factory_qualified':False,'explicit_fake':True}
    def verify_result(self,result,request,image_path):
        assert result['request_sha256']==digest(request)
    def verify_sources(self):pass
    def public_result(self,result):
        value=deepcopy(result);value.pop('qualification');receipt=value['image_assessment'].pop('execution_receipt')
        value['execution_receipt_sha256']=receipt['sha256'];return value

@pytest.fixture
def setup(tmp_path):
    pins=[]
    for name in REQUIRED:
        raw=(ROOT/name).read_bytes();pins.append({'path':name,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)})
    freeze=tmp_path/'test-freeze.json';freeze.write_text(json.dumps({'review_state':'Root_reviewed_frozen','source_pins':pins}),encoding='utf-8')
    app=create_app(tmp_path/'manual',source_freeze=freeze,engine_factory=FakeEngine,allow_test_fixtures=True)
    client=TestClient(app);out=io.BytesIO();Image.new('RGB',(512,512),'white').save(out,format='PNG')
    item=client.post('/api/inspections',data={'part_number':'CASTING512-DEV','product_family':'other'},files={'file':('fake.png',out.getvalue(),'image/png')}).json()
    roi={'id':str(uuid4()),'label':'','x':0,'y':0,'width':512,'height':512}
    ref=client.post('/api/roi-references',json={'source_inspection_id':item['id'],'expected_source_revision':item['revision'],
        'scope':{'customer':'synthetic','product':'CASTING512-DEV','view':'front'},'regions':[roi],'provenance':{'source':'explicit fake test','permitted_use':'unit test','development_reference':True},'name':'test','actor':'tester'}).json()
    return app,client,item,ref,roi,freeze

def state(c,item):return c.get(f"/api/inspections/{item['id']}/roi-reference-review").json()['workflow']
def cas(c,item):
    s=state(c,item);return dict(expected_revision=s['inspection_revision'],expected_roi_version=s['roi']['roi_version'],expected_review_revision=s['review']['review_revision'])
def confirm(c,item,ref):
    base=f"/api/inspections/{item['id']}/roi-reference-review"
    assert c.post(base+'/select',json={**cas(c,item),'actor':'tester','reference_id':ref['reference_id'],'version':ref['version']}).status_code==200
    assert c.post(base+'/propose',json={**cas(c,item),'actor':'tester'}).status_code==200
    assert c.post(base+'/confirm',json={**cas(c,item),'actor':'tester'}).status_code==200
def analyze(c,item):return c.post(f"/api/inspections/{item['id']}/casting-image-analyze",json=cas(c,item))

def test_confirmation_blocks_fake_dispatch(setup):
    app,c,i,*_=setup
    assert analyze(c,i).status_code in (409,422)
    assert app.state.casting_image_engine.calls==0

def test_explicit_profile_no_old_analyze(setup):
    app,c,i,*_=setup
    assert c.post(f"/api/inspections/{i['id']}/analyze").status_code==423
    assert app.state.casting_image_engine.calls==0

def test_fake_ng_is_image_only_and_does_not_mutate_inspection(setup):
    app,c,i,ref,*_=setup;confirm(c,i,ref);before=c.get(f"/api/inspections/{i['id']}").json()
    response=analyze(c,i);assert response.status_code==200;value=response.json();a=value['record']['result']['image_assessment']
    assert a['is_defect'] is True and a['localization'] is a['defect_type'] is a['confidence'] is None
    assert c.get(f"/api/inspections/{i['id']}").json()==before
    assert 'DO-NOT-SHARE' not in response.text

def test_current_result_reused_no_duplicate_dispatch(setup):
    app,c,i,ref,*_=setup;confirm(c,i,ref);first=analyze(c,i).json();second=analyze(c,i).json()
    assert first==second and app.state.casting_image_engine.calls==1

def test_signed_cut_tie_remains_normal(setup):
    app,c,i,ref,*_=setup;confirm(c,i,ref);app.state.casting_image_engine.logit=CUT
    value=analyze(c,i).json();assert value['record']['result']['image_assessment']['is_defect'] is False

def test_ROI_change_invalidates_current_and_preserves_historical_report(setup):
    app,c,i,ref,roi,_=setup;confirm(c,i,ref);value=analyze(c,i).json();old=value['record']['assessment_id']
    response=c.put(f"/api/inspections/{i['id']}/roi-reference-review/edit",json={**cas(c,i),'actor':'tester','regions':[{**roi,'id':str(uuid4())}]})
    assert response.status_code==200
    current=c.get(f"/api/inspections/{i['id']}/casting-image-assessment").json();assert not current['current'] and current['historical'] and current['reinspection_required']
    assert c.get(f"/api/inspections/{i['id']}/report").status_code==409
    report=c.get(f"/api/inspections/{i['id']}/report?assessment_id={old}");assert report.status_code==200 and '과거 검사 기록' in report.text
    assert app.state.casting_image_engine.calls==1

def test_operator_judgment_separate_and_escaped(setup):
    app,c,i,ref,*_=setup;confirm(c,i,ref);value=analyze(c,i).json();aid=value['record']['assessment_id']
    response=c.post(f"/api/inspections/{i['id']}/casting-image-review",json={**cas(c,i),'assessment_id':aid,'decision':'ok','reviewer':'tester','note':'<script>operator</script>'})
    assert response.status_code==200 and response.json()['operator_review']['decision']=='ok'
    assert response.json()['record']['result']['image_assessment']['is_defect'] is True
    report=c.get(f"/api/inspections/{i['id']}/report");assert '&lt;script&gt;operator&lt;/script&gt;' in report.text and '<script>operator' not in report.text

def test_KO_VI_same_decision_blue_ROI_no_defect_boxes(setup):
    app,c,i,ref,*_=setup;confirm(c,i,ref);analyze(c,i)
    for lang,label in [('ko','불량 의심'),('vi','Nghi ngờ lỗi')]:
        r=c.get(f"/api/inspections/{i['id']}/report?lang={lang}")
        assert r.status_code==200 and label in r.text and '#176da6' in r.text
        assert 'defect-suspect' not in r.text and 'DO-NOT-SHARE' not in r.text
    assert app.state.casting_image_engine.calls==1

def test_sources_change_blocks_read_without_fake_dispatch(setup):
    app,c,i,ref,roi,freeze=setup;confirm(c,i,ref);analyze(c,i);freeze.write_text('{}',encoding='utf-8')
    assert c.get(f"/api/inspections/{i['id']}/casting-image-assessment").status_code==409
    assert app.state.casting_image_engine.calls==1

def test_partial_ROI_refused_before_engine(setup):
    app,c,i,ref,roi,_=setup;confirm(c,i,ref)
    assert c.put(f"/api/inspections/{i['id']}/roi-reference-review/edit",json={**cas(c,i),'actor':'tester','regions':[{**roi,'width':256}]}).status_code==200
    assert c.post(f"/api/inspections/{i['id']}/roi-reference-review/confirm",json={**cas(c,i),'actor':'tester'}).status_code==200
    assert analyze(c,i).status_code==422 and app.state.casting_image_engine.calls==0

def test_repeated_operator_reviews_keep_history_and_model_value(setup):
    app,c,i,ref,*_=setup;confirm(c,i,ref);value=analyze(c,i).json();aid=value['record']['assessment_id']
    for decision in ('ng','ok'):
        r=c.post(f"/api/inspections/{i['id']}/casting-image-review",json={**cas(c,i),'assessment_id':aid,'decision':decision,'reviewer':'tester'})
        assert r.status_code==200
    value=r.json();assert [r['decision'] for r in value['operator_review_history']]==['ng','ok']
    assert value['record']['result']['image_assessment']['is_defect'] is True and app.state.casting_image_engine.calls==1
