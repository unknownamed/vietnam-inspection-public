"""New display binding regressions only; explicit DOM and engine doubles, no ML."""
import hashlib
import json
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from mnc_harness import casting_head512_image_api_v14 as api14
from mnc_harness.manual_roi import ROIError
from test_casting_head512_image_api_v12_delta import FakeEngine


def freeze_file(tmp_path):
    root = api14.previous.previous.ROOT
    path = tmp_path/'explicit-fake-freeze.json'
    path.write_text(json.dumps({'review_state': 'Root_reviewed_frozen', 'test_fixture': True,
        'source_pins': [{'path': name, 'bytes': (root/name).stat().st_size,
                         'sha256': hashlib.sha256((root/name).read_bytes()).hexdigest()}
                        for name in sorted(api14.REQUIRED)]}), encoding='utf-8')
    return path


def test_binding_sources_fail_before_store_and_engine(tmp_path):
    freeze = freeze_file(tmp_path)
    value = json.loads(freeze.read_text())
    next(p for p in value['source_pins'] if p['path'] == api14.SCRIPT)['sha256'] = '0'*64
    freeze.write_text(json.dumps(value))
    calls = []
    with pytest.raises(ROIError, match='source_changed'):
        api14.create_app(tmp_path/'absent', source_freeze=freeze,
                         engine_factory=lambda *a, **k: calls.append(True), allow_test_fixtures=True)
    assert not calls and not (tmp_path/'absent').exists()


def test_served_binding_script_and_runtime_pin_recheck(tmp_path):
    freeze = freeze_file(tmp_path)
    app = api14.create_app(tmp_path/'explicit-fake-store', source_freeze=freeze,
                           engine_factory=FakeEngine, allow_test_fixtures=True)
    with TestClient(app) as client:
        response = client.get('/')
        assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
        assert '/casting-head512-image-ui-v14.js' in response.text
        response = client.get('/casting-head512-image-ui-v14.js')
        assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
        assert 'chBoundCurrentV14' in response.text and 'rrTranslationV13' in response.text
        script = tmp_path/'served.js'
        script.write_text(response.text, encoding='utf-8')
        subprocess.run([shutil.which('node'), '--check', str(script)], check=True, capture_output=True)
        freeze.write_bytes(freeze.read_bytes()+b'\n')
        assert client.get('/').status_code == 409
        assert client.get('/casting-head512-image-ui-v14.js').status_code == 409


def test_delayed_response_reconfirmation_actions_and_operator_drafts(tmp_path):
    node = shutil.which('node')
    assert node, 'existing Node runtime required'
    harness = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const nodes={};for(const id of ['chReviewer','chReviewDecision','chReviewNote','chResult','chReview','chReport','chSource','chSaveReview','chGate'])
 nodes[id]={value:'',hidden:false,disabled:false,removeAttribute(k){delete this[k]}};
let saves=0;nodes.chSaveReview.onclick=()=>{saves++};
const roi={roi_version:4,roi_sha256:'roi4',view:'front',image:{image_sha256:'photo',width:512,height:512},regions:[{id:'full',x:0,y:0,width:512,height:512}]};
const confirmation={review_revision:6,confirmed_by:'operator-A',roi_version:4,reference:{reference_id:'ref',version:2}};
const request={inspection_id:'photo-id',inspection_revision:1,...roi};
const c={state:{inspection:{id:'photo-id',revision:1},roi},dirty:false,rrBusy:false,chBusy:false,lang:'ko',
 rrWorkflow:{confirmation_current:true,review:{confirmation}},chValue:{current:true,record:{inspection_id:'photo-id',assessment_id:'assessment-A',request,reference_binding:{request,confirmation}},operator_review:null},
 $:id=>nodes[id],rrCurrent:()=>true,chScopeOK:()=>true,chT:k=>k,chRender(){
  for(const id of ['chResult','chReview','chReport'])nodes[id].hidden=!c.chValue?.current;
 }};
vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[2],'utf8'),c);
assert(c.chBoundCurrentV14());assert(!nodes.chResult.hidden);
assert(nodes.chReport.href.includes('lang=ko&assessment_id=assessment-A'));
assert(nodes.chSource.href.endsWith('assessment_id=assessment-A'));
// Delayed old response still says current:true after same-photo ROI changed.
const original=structuredClone(c.state.roi);
for(const change of [{roi_version:5},{roi_sha256:'different'},{view:'back'},
 {image:{...roi.image,image_sha256:'other'}},{regions:[{...roi.regions[0],x:1}]}]){
 c.state.roi={...original,...change};c.chRender();assert(!c.chBoundCurrentV14());assert(nodes.chResult.hidden&&nodes.chReview.hidden&&nodes.chReport.hidden);
 assert(!nodes.chReport.href&&!nodes.chSource.href);assert(nodes.chSaveReview.disabled);
 nodes.chSaveReview.onclick();assert.equal(saves,0);
}
c.state.roi=original;
// Same geometry re-confirmed by another operator is a different binding.
c.rrWorkflow.review.confirmation={...confirmation,review_revision:7,confirmed_by:'operator-B'};
c.chRender();assert(nodes.chResult.hidden);nodes.chSaveReview.onclick();assert.equal(saves,0);
c.rrWorkflow.review.confirmation=confirmation;c.chRender();
nodes.chReviewer.value='draft-A';nodes.chReviewNote.value='must not follow';
c.chRender();assert.equal(nodes.chReviewNote.value,'must not follow');
// A new assessment must not inherit an earlier assessment's unsaved judgment.
c.chValue.record.assessment_id='assessment-B';c.chRender();assert.equal(nodes.chReviewer.value,'');assert.equal(nodes.chReviewNote.value,'');assert.equal(nodes.chReviewDecision.value,'pending');
c.lang='vi';c.chRender();assert(nodes.chReport.href.includes('lang=vi&assessment_id=assessment-B'));
nodes.chSaveReview.onclick();assert.equal(saves,1);
for(const flag of ['dirty','rrBusy']){c[flag]=true;c.chRender();nodes.chSaveReview.onclick();assert.equal(saves,1);assert(nodes.chReport.hidden);c[flag]=false}
c.state.inspection.id='another-photo';c.chRender();assert(nodes.chResult.hidden);
c.state.inspection.id='photo-id';c.state.inspection.revision=2;c.chRender();assert(nodes.chResult.hidden);
console.log('exact binding, stale response, action and draft regressions passed');
'''
    path = tmp_path/'explicit-DOM-double.cjs'
    path.write_text(harness, encoding='utf-8')
    result = subprocess.run([node, str(path), str(api14.previous.previous.ROOT/api14.SCRIPT)],
                            capture_output=True, text=True, check=True)
    assert 'regressions passed' in result.stdout
