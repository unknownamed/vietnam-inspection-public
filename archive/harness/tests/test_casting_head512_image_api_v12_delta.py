"""Only A512 import/registration, cutoff and display deltas; fake engine, no ML."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import hashlib,json
import pytest
from fastapi.testclient import TestClient
from mnc_harness.casting_head512_image_api_v12 import (
    create_app,REQUIRED,ROOT,SCRIPT,HISTORY_SCRIPT,CUT,CastingImageJournal,render_image_report)
from mnc_harness.manual_roi import ModelBinding,ROIError,digest


class FakeEngine:
    def __init__(self,review_store,source_freeze,*,catalog_sha256):
        self.recipe=SimpleNamespace(binding=ModelBinding(model_id='explicit-A512-delta-fake',
            model_sha256='a'*64,policy_sha256='b'*64,catalog_sha256=catalog_sha256))
    def verify_sources(self):pass
    def verify_result(self,result,request,image_path):assert result['request_sha256']==digest(request)


def test_startup_new_import_sources_namespace_and_TRAIN512_script(tmp_path):
    pins=[dict(path=name,sha256=hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),bytes=(ROOT/name).stat().st_size)
          for name in REQUIRED]
    freeze=tmp_path/'fake-freeze.json';freeze.write_text(json.dumps({'review_state':'Root_reviewed_frozen','source_pins':pins}))
    with pytest.raises(ROIError):
        create_app(ROOT/'runtime/casting-head200-image-api-v10/should-not-write',source_freeze=freeze)
    app=create_app(tmp_path/'fake-new-A512',source_freeze=freeze,engine_factory=FakeEngine,allow_test_fixtures=True)
    with TestClient(app) as client:
        assert client.get('/api/config').json()['casting_image_profile']['name']=='TRAIN512 head200 CAL128'
        assert '/casting-head512-image-ui-v12.js' in client.get('/').text
        script=client.get('/casting-head512-image-ui-v12.js').text
        assert 'TRAIN512 head200 CAL128' in script and 'TRAIN256' not in script
        assert (ROOT/HISTORY_SCRIPT).read_text('utf-8') in script
    old=(ROOT/'mnc_harness/roi_inspection_static/casting-head200-image-overlay-v9.js').read_bytes()
    assert old.count(b'TRAIN256')==2 and (ROOT/SCRIPT).read_bytes()==old.replace(b'TRAIN256',b'TRAIN512')
    assert 'mnc_harness/casting_head512_image_engine_v2.py' in REQUIRED
    assert 'mnc_harness/casting_head512_cal128_profile_v1.py' in REQUIRED


def test_new_fixed_cut_accepted_old_profile_cut_rejected_without_query():
    fake=FakeEngine(None,None,catalog_sha256='c'*64)
    journal=CastingImageJournal.__new__(CastingImageJournal)
    journal.engine=fake;journal.store=SimpleNamespace(image_path=lambda _:Path('explicit-fake-no-read.png'))
    request={'inspection_id':'fake','image':{'width':512,'height':512},'roi_version':1,'roi_sha256':'d'*64}
    result={'role':'CASTING_NATIVE512_IMAGE_ASSESSMENT','request_sha256':digest(request),
        'model_binding':fake.recipe.binding.model_dump(),'image':request['image'],'roi_version':1,'roi_sha256':'d'*64,
        'image_assessment':{'is_defect':True,'logit':0.0,'cutoff':CUT,'positive_rule':'strict_greater_ties_normal',
            'normal_CAL_count':128,'score_is_probability':False,'confidence':None,'localization':None,'defect_type':None},
        'cleanup_verified':True,'remaining_processes':0,'actual_backbone_forwards':1,'new_optimizer_updates':0,
        'REF_CAL_forwards':0,'operator_review_decision_changed':False,'factory_qualified':False}
    assert CUT==-2.891763687133789
    assert journal.validate_result(result,request)['cutoff']==CUT
    wrong=deepcopy(result);wrong['image_assessment']['cutoff']=-1.9374415874481201
    with pytest.raises(ROIError):journal.validate_result(wrong,request)


def test_KO_VI_report_only_profile_metadata_delta():
    value={'current':True,'operator_review':None,'record':{'inspection_id':'explicit-fake',
        'created_at':'2026-10-17T00:00:00Z','request':{'roi_version':1,'regions':[{'x':0,'y':0,'width':512,'height':512}]},
        'reference_binding':{'confirmation':{'reference':{'reference_id':'fake-reference','version':1},
            'confirmed_by':'fake-operator','confirmed_at':'2026-10-17T00:00:00Z'}},
        'result':{'image_assessment':{'is_defect':False,'logit':-3.0,'cutoff':CUT},
            'model_binding':{'model_id':'explicit-A512-delta-fake'},'execution_receipt_sha256':'e'*64}}}
    for lang in ('ko','vi'):
        html=render_image_report(value,b'explicit-fake-display-bytes-no-inference',lang)
        assert 'TRAIN512 · head200 · CAL128' in html and 'TRAIN256' not in html
        assert '#176da6' in html and '-2.891764' in html
