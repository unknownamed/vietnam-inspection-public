"""Explicit fake owned backend only. No model, process, network or GPU calls."""
from copy import deepcopy
from dataclasses import replace
import json
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from mnc_harness.manual_roi import ManualROIStore,ModelBinding,ROIError,digest
from mnc_harness.roi_inspection_provider import (OwnedROIBackend,VerifiedROIAdmission,VerifiedROIExecution,
    ROIInspectionJournal,ROIProviderUnavailable,project_execution,OwnedROICropEngine,RegisteredROICropAdapter,prepare_roi_crops)
from mnc_harness.roi_inspection_api import create_app
from mnc_harness.storage import Store,RevisionConflict
from test_manual_roi import png,region,save


class FakeOwnedBackend(OwnedROIBackend):
    test_fixture=True
    def __init__(self):
        self.calls=[];self.hook=None;self.mode='complete';self.value=VerifiedROIAdmission('a'*64,
            ModelBinding(model_id='explicit-fixture-candidate',model_sha256='b'*64,policy_sha256='c'*64,catalog_sha256='d'*64),
            ('unspecified',),('front',),('surface_defect_suspected',),{'path':'explicit-fixture-qualification','sha256':'e'*64})
    def admission(self):return self.value
    def execute(self,request,image_path):
        self.calls.append(deepcopy(request));self.path=image_path
        if self.hook:self.hook()
        if self.mode.startswith('raise'):raise RuntimeError('explicit_fixture_execution_failure')
        return {'path':'explicit-fixture-execution','sha256':'f'*64}
    def verify(self,pin,request):
        raw={'role':'OPERATOR_ROI_CROP_PREDICTIONS','request_sha256':digest(request),'crops':[
            {'roi_id':r['id'],'region':r,'crop_pixel_sha256':'1'*64,'input_width':20,'input_height':15,
             'resize_policy':'affine_resize_without_padding_clip_to_ROI_v1',
             'detections':[{'xyxy':[5,5,15,10],'defect_type':'surface_defect_suspected'}]} for r in request['regions']]}
        if self.mode=='whole_image':raw['role']='OPERATOR_INPUTS_ONLY'
        if self.mode=='missing_roi':raw['crops']=[]
        if self.mode=='wrong_region':raw['crops'][0]['region']={**raw['crops'][0]['region'],'x':11}
        if self.mode=='padding':raw['crops'][0]['resize_policy']='unknown_letterbox'
        if self.mode=='unsupported_type':raw['crops'][0]['detections'][0]['defect_type']='scratch'
        if self.mode=='nan':raw['crops'][0]['detections'][0]['xyxy'][0]=float('nan')
        if self.mode=='empty_box':raw['crops'][0]['detections'][0]['xyxy']=[1,1,1,1]
        proof=VerifiedROIExecution(digest(request),request['provider_registration_sha256'],raw,pin,True,0)
        if self.mode=='wrong_request':proof=replace(proof,request_sha256='0'*64)
        if self.mode=='cleanup_unknown':proof=replace(proof,cleanup_verified=False)
        if self.mode=='bool_remaining':proof=replace(proof,remaining_processes=False)
        if self.mode=='wrong_reg':proof=replace(proof,registration_sha256='0'*64)
        return proof
    def verify_failure(self,request):
        if self.mode!='raise_clean':return None
        return self.verify({'path':'explicit-fixture-failure','sha256':'f'*64},request)


@pytest.fixture
def prepared(tmp_path):
    store=Store(tmp_path);manual=ManualROIStore(store);backend=FakeOwnedBackend()
    current=store.create_inspection({'part_number':'PART-ROI'},png(),'part.png',100,80)
    state=save(manual,current)
    journal=ROIInspectionJournal(manual,backend,allow_test_fixtures=True)
    return store,manual,backend,journal,current,state


def analyze(t):return t[3].analyze(t[4].id,2,1)


def test_complete_owned_roi_mapping_atomic_commit_review_and_replay(prepared):
    store,manual,backend,journal,current,_=prepared;value=analyze(prepared)
    assert value['inspection']['revision']==3 and value['inspection']['status']=='analyzed'
    row=value['model_result']['findings'][0]
    assert row['box']=={'x':20.,'y':20.,'width':20.,'height':10.}
    finding=value['inspection']['findings'][0]
    assert finding['box']=={'x':.2,'y':.25,'width':.2,'height':.125} and finding['confidence'] is None
    assert finding['origin']=='model' and finding['defect_type']=='other' and finding['evidence'][0]['id']=='roi-execution'
    assert value['model_result']['factory_qualified'] is False and value['model_result']['final_model_selected'] is False
    assert backend.calls[0]['roi_version']==1 and backend.calls[0]['model_binding']['policy_sha256']=='c'*64
    reviewed=journal.review(current.id,{'expected_revision':3,'expected_roi_version':1,'reviewer':'검토자',
        'decision':'ng','accepted_finding_ids':[finding['id']]})
    assert reviewed['inspection']['status']=='reviewed' and reviewed['inspection']['review_decision']=='ng'
    record,image,state,receipt=journal.report_context(current.id,4)
    assert record.reviewer=='검토자' and receipt['execution_receipt']['sha256']=='f'*64
    assert len(backend.calls)==1 and image==png()


@pytest.mark.parametrize('mode',['whole_image','missing_roi','wrong_region','padding','unsupported_type','nan','empty_box',
    'wrong_request','cleanup_unknown','bool_remaining','wrong_reg'])
def test_invalid_receipt_or_crop_mapping_cannot_commit(prepared,mode):
    store,manual,backend,journal,current,before=prepared;backend.mode=mode
    with pytest.raises(ROIError):analyze(prepared)
    assert store.get_inspection(current.id).revision==2 and manual.get(current.id)==before
    assert journal.get(current.id)['model_result'] is None
    if mode in ('wrong_request','cleanup_unknown','bool_remaining','wrong_reg'):
        assert journal.readiness()['ready'] is False
        with pytest.raises(ROIError,match='cleanup_unknown'):analyze(prepared)
        assert len(backend.calls)==1


@pytest.mark.parametrize('mutation',['roi','product','image','registration'])
def test_result_stale_after_concurrent_user_or_provider_change(prepared,mutation):
    store,manual,backend,journal,current,_=prepared
    def hook():
        if mutation=='roi':manual.save(current.id,{'expected_revision':2,'expected_roi_version':1,'view':'front','regions':[region(x=11)]})
        elif mutation=='product':manual.part_number(current.id,{'expected_revision':2,'expected_roi_version':1,'part_number':'PART-NEW'})
        elif mutation=='image':store.image_path(current.id).write_bytes(png(color='black'))
        else:backend.value=replace(backend.value,registration_sha256='0'*64)
    backend.hook=hook
    with pytest.raises((ROIError,RevisionConflict)):analyze(prepared)
    assert store.get_inspection(current.id).model_id is None
    with store._connection() as c:
        assert c.execute('SELECT COUNT(*) FROM roi_provider_results').fetchone()[0]==0
        assert c.execute('SELECT state FROM roi_provider_attempts').fetchone()[0]=='failed_cleanup_verified'


@pytest.mark.parametrize('mode',['raise_unknown','raise_clean'])
def test_failed_provider_retains_attempt_and_blocks_only_unknown_cleanup(prepared,mode):
    store,manual,backend,journal,current,_=prepared;backend.mode=mode
    with pytest.raises(RuntimeError):analyze(prepared)
    assert store.get_inspection(current.id).revision==2 and journal.get(current.id)['model_result'] is None
    with store._connection() as c:
        row=c.execute('SELECT state,document FROM roi_provider_attempts').fetchone();document=json.loads(row['document'])
    assert row['state']==('failed_cleanup_verified' if mode=='raise_clean' else 'cleanup_unknown')
    assert document['error_type']=='RuntimeError' and document['ended_at']>=document['started_at']
    assert journal.readiness()['ready']==(mode=='raise_clean')


def test_roi_change_invalidates_model_review_and_report_but_retains_history(prepared):
    store,manual,backend,journal,current,_=prepared;analyze(prepared)
    manual.save(current.id,{'expected_revision':3,'expected_roi_version':1,'view':'front','regions':[region()]})
    assert journal.get(current.id)['model_result'] is None
    with pytest.raises(ROIError,match='current_model_receipt'):journal.report_context(current.id)
    with pytest.raises(RevisionConflict):journal.review(current.id,{'expected_revision':3,'expected_roi_version':1,
        'reviewer':'QA','decision':'ng','accepted_finding_ids':[]})
    with store._connection() as c:assert c.execute('SELECT COUNT(*) FROM roi_provider_results').fetchone()[0]==1


def test_review_can_reject_false_suspect_without_relabelling_model_provenance(prepared):
    value=analyze(prepared);current=prepared[4];journal=prepared[3]
    reviewed=journal.review(current.id,{'expected_revision':3,'expected_roi_version':1,'reviewer':'QA',
        'decision':'ok','accepted_finding_ids':[],'note':'작업자 확인'})
    assert reviewed['inspection']['findings']==[] and reviewed['model_result']['findings']==[]
    assert reviewed['inspection']['review_decision']=='ok' and reviewed['inspection']['model_id']=='explicit-fixture-candidate'


def test_unqualified_or_incompatible_provider_never_dispatches(prepared):
    _,manual,backend,journal,current,_=prepared
    with pytest.raises(ROIProviderUnavailable):ROIInspectionJournal(manual,backend)
    with pytest.raises(ROIProviderUnavailable):ROIInspectionJournal(manual,object())
    unregistered=ROIInspectionJournal(manual)
    with pytest.raises(ROIProviderUnavailable):unregistered.analyze(current.id,2,1)
    backend.value=replace(backend.value,product_families=('different-family',))
    with pytest.raises(ROIProviderUnavailable):analyze(prepared)
    assert backend.calls==[]


def test_provider_swap_requires_new_analysis_before_report(prepared):
    analyze(prepared);backend=prepared[2];journal=prepared[3];current=prepared[4]
    backend.value=replace(backend.value,registration_sha256='0'*64)
    with pytest.raises(ROIError,match='registration_changed'):journal.report_context(current.id)


def test_api_reuses_ui_and_complete_roi_review_bilingual_reports(tmp_path):
    backend=FakeOwnedBackend();app=create_app(tmp_path,backend=backend,allow_test_fixtures=True);client=TestClient(app)
    row=client.post('/api/inspections',files={'file':('part.png',png(),'image/png')},data={'part_number':'P'}).json();url=f'/api/inspections/{row["id"]}'
    saved=client.put(url+'/roi',json={'expected_revision':1,'expected_roi_version':0,'view':'front','regions':[region()]}).json()
    assert saved['execution']['ready'] is True
    value=client.post(url+'/analyze',json={'expected_revision':2,'expected_roi_version':1}).json()
    fid=value['inspection']['findings'][0]['id']
    assert client.post(url+'/roi-review',json={'expected_revision':3,'expected_roi_version':1,'reviewer':'QA',
        'decision':'ng','accepted_finding_ids':[fid]}).status_code==200
    for language,needle in (('ko','표면 결함 의심'),('vi','Nghi ngờ khuyết tật bề mặt')):
        response=client.get(url+'/report',params={'lang':language,'revision':4})
        assert response.status_code==200 and needle in response.text and 'inspection-roi' in response.text and 'ROI v1' in response.text
        assert ('개발 후보' if language=='ko' else 'Ứng viên phát triển') in response.text
        assert '<span class="confidence">' not in response.text
    assert '/roi-provider-ui.js' in client.get('/').text
    overlay=client.get('/roi-provider-ui.js').text
    assert 'saveROIReview' in overlay and 'createSVGPoint' in overlay and 'providerBusy' in overlay
    assert client.get('/api/config').json()['roi_provider']['model_selection_required_for_interface'] is False


def test_default_api_pending_and_report_requires_current_verified_model(tmp_path):
    client=TestClient(create_app(tmp_path));row=client.post('/api/inspections',files={'file':('p.png',png(),'image/png')}).json()
    url=f'/api/inspections/{row["id"]}'
    client.put(url+'/roi',json={'expected_revision':1,'expected_roi_version':0,'view':'front','regions':[region()]})
    response=client.post(url+'/analyze',json={'expected_revision':2,'expected_roi_version':1})
    assert response.status_code==423 and response.json()['detail']['execution_started'] is False
    assert client.get(url+'/report').status_code==422
    assert client.get('/api/config').json()['manual_roi']['inference_ready'] is False


def test_concrete_crop_adapter_supplies_immutable_native_roi_bytes_not_whole_photo(prepared):
    from PIL import Image
    import io
    store,manual,_,_,current,_=prepared
    class Engine(OwnedROICropEngine):
        test_fixture=True
        def __init__(self):self.fixture=FakeOwnedBackend();self.crops=None
        def admission(self):return self.fixture.admission()
        def execute(self,request,crops):self.crops=crops;return {'path':'explicit-crop-receipt','sha256':'f'*64}
        def verify(self,pin,request):
            proof=self.fixture.verify(pin,request)
            for row,crop in zip(proof.predictions['crops'],self.crops):row['crop_pixel_sha256']=crop.pixel_sha256
            return proof
    engine=Engine();backend=RegisteredROICropAdapter(engine,store.image_path)
    journal=ROIInspectionJournal(manual,backend,allow_test_fixtures=True)
    value=journal.analyze(current.id,2,1)
    assert len(engine.crops)==1 and (engine.crops[0].width,engine.crops[0].height)==(40,30)
    assert type(engine.crops[0].encoded_png) is bytes
    with Image.open(io.BytesIO(engine.crops[0].encoded_png)) as image:assert image.size==(40,30)
    assert value['model_result']['findings'][0]['box']=={'x':20.,'y':20.,'width':20.,'height':10.}


def test_crop_preparation_checks_original_encoded_pixels_and_aggregate_budget(prepared):
    store,manual,backend,journal,current,_=prepared
    analyze(prepared);request=backend.calls[0];path=store.image_path(current.id)
    crops=prepare_roi_crops(request,path);assert len(crops)==1 and len(crops[0].pixel_sha256)==64
    wrong=deepcopy(request);wrong['image']['decoded_pixel_sha256']='0'*64
    with pytest.raises(ROIError,match='source_pixels_changed'):prepare_roi_crops(wrong,path)
    wrong=deepcopy(request);wrong['regions']=[{**wrong['regions'][0],'width':20_000_001,'height':1}]
    with pytest.raises(ROIError,match='total_crop_pixels'):prepare_roi_crops(wrong,path)
    path.write_bytes(png(color='black'))
    with pytest.raises(ROIError,match='source_image_changed'):prepare_roi_crops(request,path)
