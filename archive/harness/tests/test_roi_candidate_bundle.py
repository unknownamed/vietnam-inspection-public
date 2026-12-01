"""Explicit fake crop engines only; no model, native Job, process or network."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
import runpy

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from mnc_harness import roi_candidate_bundle as c
from mnc_harness.manual_roi import ModelBinding,digest
from mnc_harness.roi_inspection_provider import (OwnedROICropEngine,VerifiedROIAdmission,
    VerifiedROIExecution,ROIProviderUnavailable)
from test_manual_roi import png,region

ENTRY=Path(__file__).resolve().parents[1]/'tools/run-roi-candidate-operator.py'


class FakeCropEngine(OwnedROICropEngine):
    test_fixture=True
    def __init__(self,candidate,index):
        self.calls=[];self.crops={};self.unknown_cleanup=False
        h=lambda value:hashlib.sha256(value.encode()).hexdigest()
        self.value=VerifiedROIAdmission(h('registration'+candidate),ModelBinding(model_id=candidate,
            model_sha256=h('actual-native-800-fixture-'+candidate),policy_sha256=h('policy'+candidate),catalog_sha256=h('catalog'+candidate)),
            ('unspecified',),('front',),('surface_defect_suspected',),
            {'path':'explicit-fixture-ROI-qualification-'+str(index),'sha256':h('qualification'+candidate)})
    def admission(self):return self.value
    def execute(self,request,crops):
        self.calls.append(deepcopy(request));self.crops[digest(request)]=crops
        return {'path':'explicit-fixture-execution-'+digest(request),'sha256':digest(request)}
    def verify(self,pin,request):
        crops=self.crops[digest(request)]
        raw={'role':'OPERATOR_ROI_CROP_PREDICTIONS','request_sha256':digest(request),'crops':[
            {'roi_id':crop.roi_id,'region':json.loads(crop.region_json),'crop_pixel_sha256':crop.pixel_sha256,
             'input_width':crop.width,'input_height':crop.height,'resize_policy':'affine_resize_without_padding_clip_to_ROI_v1',
             'detections':[{'xyxy':[5,5,15,10],'defect_type':'surface_defect_suspected'}]} for crop in crops]}
        return VerifiedROIExecution(digest(request),request['provider_registration_sha256'],raw,pin,not self.unknown_cleanup,0)


def fixture_catalog():
    catalog=c.source_catalog();engines=[];verified=[]
    for index,bundle in enumerate(catalog['candidates']):
        engine=FakeCropEngine(bundle['candidate_id'],index);engines.append(engine)
        p=lambda role:{'path':'explicit-fixture/'+bundle['candidate_id']+'/'+role,'sha256':hashlib.sha256(role.encode()).hexdigest()}
        bundle['artifacts']={role:[p(role)] if role in ('weights','implementation','provenance') else p(role) for role in bundle['artifacts']}
        bundle['model_binding']=engine.value.model_binding.model_dump()
        bundle['native_verification']={'engine_registration_sha256':engine.value.registration_sha256,
            'qualification_receipt':deepcopy(engine.value.qualification_receipt),'artifact_closure_sha256':c.fingerprint(bundle['artifacts']),
            'recipe_sha256':bundle['recipe_sha256']}
        verified.append(c.VerifiedCandidateEngine(bundle['candidate_id'],c.package_bundle(bundle)['sha256'],
            c.fingerprint(bundle['artifacts']),bundle['recipe_sha256'],engine))
    return catalog,engines,verified


def application(tmp_path,monkeypatch,*,registered=True):
    catalog,engines,verified=fixture_catalog();monkeypatch.setattr(c,'source_catalog',lambda:deepcopy(catalog))
    app=runpy.run_path(str(ENTRY))['create_application'](tmp_path,verified_engines=verified if registered else (),allow_test_fixtures=True)
    return app,engines,verified


def upload_roi(client):
    response=client.post('/api/inspections',files={'file':('company-part.png',png(),'image/png')},data={'part_number':'P-800'})
    assert response.status_code==201;row=response.json();assert row['product_family']=='unspecified'
    url=f'/api/inspections/{row["id"]}'
    saved=client.put(url+'/roi',json={'expected_revision':1,'expected_roi_version':0,'view':'front','regions':[region()]}).json()
    assert saved['roi']['roi_version']==1 and saved['inspection']['product_family']=='unspecified'
    return url


def test_source_packages_preserve_three_distinct_reviewed_recipes_and_default_closed():
    catalog=c.source_catalog();assert set(r['candidate_id'] for r in catalog['candidates'])==set(c.IDS)
    assert catalog['evaluation']==c.EVALUATION
    selector=c.CandidateSelectionEngine(catalog)
    for value in catalog['candidates']:
        package=c.package_bundle(value);assert package['sha256']==hashlib.sha256(package['raw']).hexdigest()
        assert json.loads(package['raw'])==value and all(v is None for v in value['artifacts'].values())
        with pytest.raises(ROIProviderUnavailable):selector.select(value['candidate_id'])
    with pytest.raises(ROIProviderUnavailable):selector.admission()
    by_id={r['candidate_id']:r['recipe'] for r in catalog['candidates']}
    assert by_id[c.IDS[0]]['tiles']['native_side']==1024
    assert by_id[c.IDS[1]]['tiles']['native_side']==512 and by_id[c.IDS[2]]['preprocessing']['head_dtype']=='FP32'
    assert by_id[c.IDS[1]]['architecture']['head']==by_id[c.IDS[2]]['architecture']['head']
    assert by_id[c.IDS[1]]['architecture']['revision']!=by_id[c.IDS[2]]['architecture']['revision']


@pytest.mark.parametrize('mutation',['recipe','scorer','split','confidence','factory','final','artifact_path','role'])
def test_manifest_cannot_rewrite_model_math_scores_or_evaluation(mutation):
    catalog=c.source_catalog();row=catalog['candidates'][0]
    if mutation=='recipe':row['recipe']['tiles']['stride']=1024;row['recipe_sha256']=c.fingerprint(row['recipe'])
    elif mutation=='scorer':catalog['evaluation']['scorer_sha256']='0'*64
    elif mutation=='split':catalog['evaluation']['full_DEV']=174
    elif mutation=='confidence':row['confidence']=.95
    elif mutation=='factory':row['factory_qualified']=True
    elif mutation=='final':row['final_model_selected']=True
    elif mutation=='artifact_path':row['artifacts']['learned_head']={'path':'../other.pth','sha256':'1'*64}
    else:row['artifacts']['command']='import arbitrary'
    with pytest.raises(ROIProviderUnavailable):c.CandidateSelectionEngine(catalog)


def test_typed_engine_and_actual_native_receipt_required_without_final_metric_gate():
    catalog,engines,verified=fixture_catalog()
    with pytest.raises(ROIProviderUnavailable):c.CandidateSelectionEngine(catalog,verified)
    with pytest.raises(ROIProviderUnavailable):c.CandidateSelectionEngine(catalog,[verified[0].__dict__],allow_test_fixtures=True)
    selector=c.CandidateSelectionEngine(catalog,verified,allow_test_fixtures=True)
    # Explicit fixture proves development admission is independent of final
    # TRAIN/DEV goals; it is not an actual native model qualification claim.
    for candidate in c.IDS:
        assert selector.select(candidate).use_scope=='development_review'
    engines[0].value=replace(engines[0].value,qualification_receipt={'path':'different','sha256':'0'*64})
    with pytest.raises(ROIProviderUnavailable):selector.select(c.IDS[0])
    assert selector.admission().model_binding.model_id==c.IDS[2]


def test_api_upload_ROI_three_engine_swap_and_prior_KO_VI_reports(tmp_path,monkeypatch):
    app,engines,_=application(tmp_path,monkeypatch);client=TestClient(app);records=[]
    for index,candidate in enumerate(c.IDS):
        selected=client.post('/api/roi-candidates/select',json={'candidate_id':candidate})
        assert selected.status_code==200 and selected.json()['model_execution_started'] is False
        url=upload_roi(client);response=client.post(url+'/analyze',json={'expected_revision':2,'expected_roi_version':1})
        assert response.status_code==200;value=response.json();assert value['model_result']['model_id']==candidate
        assert value['model_result']['confidence'] is None and value['model_result']['factory_qualified'] is False
        fid=value['inspection']['findings'][0]['id']
        assert client.post(url+'/roi-review',json={'expected_revision':3,'expected_roi_version':1,'reviewer':'QA',
            'decision':'ng','accepted_finding_ids':[fid]}).status_code==200
        records.append((url,candidate))
        engine=next(engine for engine in engines if engine.value.model_binding.model_id==candidate)
        request=engine.calls[0];crops=engine.crops[digest(request)]
        assert request['role']=='OPERATOR_MANUAL_ROI_INPUTS_ONLY' and request['product_family']=='unspecified'
        assert request['inspection_ROIs_are_defect_GT'] is False
        assert 'GT' not in request and 'source_path' not in request and len(crops)==1
        assert crops[0].width==40 and crops[0].height==30 and type(crops[0].encoded_png) is bytes
        with Image.open(io.BytesIO(crops[0].encoded_png)) as image:assert image.mode=='RGB' and image.size==(40,30)
    # Current selection is 7B; old D-FINE/L reports still replay THEIR actual
    # request/receipt/engine instead of assigning the latest model to old boxes.
    for url,candidate in records:
        for lang in ('ko','vi'):
            report=client.get(url+'/report',params={'lang':lang,'revision':4})
            assert report.status_code==200 and candidate in report.text
            assert '<span class="confidence">' not in report.text
        record=client.get(url+'/roi-execution-record?revision=4').json()
        assert record['model']['id']==candidate and record['confidence'] is None
    assert [len(engine.calls) for engine in engines]==[1,1,1]
    ui=client.get('/roi-provider-ui.js').text
    assert 'roiCandidate' in ui and '분석 모델' in ui and 'Mô hình phân tích' in ui
    assert 'candidateSelect.onchange' in ui and 'quiescent' not in ui


def test_unregistered_HTTP_cannot_supply_paths_commands_or_qualification(tmp_path,monkeypatch):
    app,engines,_=application(tmp_path,monkeypatch,registered=False);client=TestClient(app)
    url=upload_roi(client)
    assert client.post('/api/roi-candidates/select',json={'candidate_id':c.IDS[0]}).status_code==423
    for body in ({'candidate_id':c.IDS[0],'path':'weights.pth'},{'command':'python model.py'},{'candidate_id':'unknown'}):
        assert client.post('/api/roi-candidates/select',json=body).status_code==423
    assert client.post(url+'/analyze',json={'expected_revision':2,'expected_roi_version':1}).status_code==423
    assert all(not engine.calls for engine in engines)
    assert all(row['state'].startswith('awaiting_') for row in client.get('/api/roi-candidates').json()['candidates'])


def test_unknown_owned_cleanup_blocks_candidate_selection_and_new_dispatch(tmp_path,monkeypatch):
    app,engines,_=application(tmp_path,monkeypatch);client=TestClient(app)
    assert client.post('/api/roi-candidates/select',json={'candidate_id':c.IDS[0]}).status_code==200
    engines[0].unknown_cleanup=True;url=upload_roi(client)
    assert client.post(url+'/analyze',json={'expected_revision':2,'expected_roi_version':1}).status_code==422
    assert client.post('/api/roi-candidates/select',json={'candidate_id':c.IDS[1]}).status_code==422
    assert len(engines[0].calls)==1 and engines[1].calls==[]


def test_selector_reconstruction_retains_all_registered_request_bindings(tmp_path,monkeypatch):
    app,engines,verified=application(tmp_path,monkeypatch);client=TestClient(app)
    client.post('/api/roi-candidates/select',json={'candidate_id':c.IDS[0]});url=upload_roi(client)
    assert client.post(url+'/analyze',json={'expected_revision':2,'expected_roi_version':1}).status_code==200
    restarted=runpy.run_path(str(ENTRY))['create_application'](tmp_path,verified_engines=verified,
        candidate_id=c.IDS[2],allow_test_fixtures=True)
    response=TestClient(restarted).get(url+'/report?lang=ko&revision=3')
    assert response.status_code==200 and c.IDS[0] in response.text and len(engines[0].calls)==1


def test_default_CLI_is_inert_without_server_or_model(monkeypatch,capsys):
    import socket,subprocess
    def forbidden(*a,**kw):raise AssertionError('actual operation forbidden')
    monkeypatch.setattr(socket,'create_connection',forbidden);monkeypatch.setattr(subprocess,'Popen',forbidden)
    assert runpy.run_path(str(ENTRY))['main']([])==0
    assert json.loads(capsys.readouterr().out)=={'state':'not_executed','server_started':False,'model_imported':False}
