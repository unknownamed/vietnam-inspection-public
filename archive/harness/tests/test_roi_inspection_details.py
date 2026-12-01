"""Source/UI state boundaries with explicit fake execution; no model/server."""
from dataclasses import replace
from pathlib import Path
import json
import subprocess

from fastapi.testclient import TestClient
import pytest
from mnc_harness.roi_inspection_api import create_app
from test_roi_inspection_provider import FakeOwnedBackend
from test_manual_roi import png,region

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def analyzed(tmp_path):
    backend=FakeOwnedBackend();app=create_app(tmp_path,backend=backend,allow_test_fixtures=True);client=TestClient(app)
    current=client.post('/api/inspections',files={'file':('part.png',png(),'image/png')},data={'part_number':'P'}).json()
    url=f'/api/inspections/{current["id"]}'
    assert client.put(url+'/roi',json={'expected_revision':1,'expected_roi_version':0,'view':'front','regions':[region()]}).status_code==200
    value=client.post(url+'/analyze',json={'expected_revision':2,'expected_roi_version':1}).json()
    return client,backend,app,url,value


def test_expanded_details_replay_real_receipt_contract_and_native_roi_mapping(analyzed):
    client,backend,app,url,value=analyzed
    response=client.get(url+'/roi-execution-record?revision=3');assert response.status_code==200
    details=response.json();row=details['findings'][0]
    assert row['box']=={'x':20.,'y':20.,'width':20.,'height':10.} and row['roi_id']==details['regions'][0]['id']
    assert details['image']=={'url':url+'/roi-source-image?revision=3','width':100,'height':80}
    source=client.get(details['image']['url']);assert source.content==png() and source.headers['cache-control']=='no-store'
    assert details['execution']=={'verified':True,'kind':'owned_roi_execution_provenance','receipt_sha256':'f'*64,
        'record_url':url+'/roi-execution-record?revision=3'}
    assert details['model']['id']=='explicit-fixture-candidate' and details['use_scope']=='development_review'
    assert details['confidence'] is None and details['factory_qualified'] is False and details['final_model_selected'] is False
    assert not {'causes','actions','reference','probability'} & details.keys() and len(backend.calls)==1


def test_rejected_checkbox_persists_across_save_and_reload_and_can_be_corrected_without_inference(analyzed):
    client,backend,app,url,value=analyzed;fid=value['model_result']['findings'][0]['id']
    reviewed=client.post(url+'/roi-review',json={'expected_revision':3,'expected_roi_version':1,'reviewer':'QA',
        'decision':'ok','accepted_finding_ids':[]}).json()
    current=client.get(url+'/roi').json()
    assert current==reviewed and current['inspection']['revision']==4
    assert current['model_result']['accepted_finding_ids']==[] and current['model_result']['review_persisted'] is True
    assert current['model_result']['findings']==[] and current['model_result']['all_findings'][0]['id']==fid
    assert current['model_result']['request_sha256']==value['model_result']['request_sha256']
    assert client.get(url+'/roi-execution-record?revision=3').status_code==409
    assert client.get(url+'/roi-source-image?revision=3').status_code==409
    assert client.get(url+'/roi-execution-record?revision=4').json()['findings'][0]['accepted'] is False
    corrected=client.post(url+'/roi-review',json={'expected_revision':4,'expected_roi_version':1,'reviewer':'QA',
        'decision':'ng','accepted_finding_ids':[fid]}).json()
    assert corrected['model_result']['accepted_finding_ids']==[fid] and corrected['inspection']['findings'][0]['id']==fid
    assert len(backend.calls)==1
    for lang,title in [('ko','실행 출처'),('vi','Nguồn thực thi')]:
        html=client.get(url+f'/report?lang={lang}&revision=5').text
        assert title in html and url+'/roi-execution-record?revision=5' in html
        assert 'f'*12 in html and 'b'*64 not in html and 'explicit-fixture-execution' not in html
        assert ('판정 근거' if lang=='ko' else 'Căn cứ đánh giá') not in html
        assert '<span class="confidence">' not in html


@pytest.mark.parametrize('changed',['roi','image','model','receipt'])
def test_expanded_details_never_show_stale_or_unverified_execution(analyzed,changed):
    client,backend,app,url,value=analyzed
    if changed=='roi':
        assert client.put(url+'/roi',json={'expected_revision':3,'expected_roi_version':1,'view':'front','regions':[region(x=11)]}).status_code==200
        response=client.get(url+'/roi-execution-record?revision=4')
    else:
        if changed=='image':app.state.roi_provider.store.image_path(value['inspection']['id']).write_bytes(png(color='black'))
        elif changed=='model':backend.value=replace(backend.value,registration_sha256='0'*64)
        else:backend.mode='wrong_request'
        response=client.get(url+'/roi-execution-record?revision=3')
    assert response.status_code==(409 if changed in ('image','model') else 422)
    assert 'owned_roi_execution_provenance' not in response.text and len(backend.calls)==1


def test_actual_frontend_selection_helper_does_not_reselect_rejected_rows_or_reset_unsaved_choices(analyzed):
    client,backend,app,url,value=analyzed
    source=ROOT/'mnc_harness/roi_inspection_static/provider-overlay.js'
    script=r'''
const fs=require('fs'),vm=require('vm'),source=fs.readFileSync(process.argv[1],'utf8');
const helper=source.slice(source.indexOf('function roiReviewSelection('),source.indexOf('// End pure review state helper.'));
const select=vm.runInNewContext(helper+';roiReviewSelection'),v=JSON.parse(fs.readFileSync(0,'utf8'));
let first=select(v,null),unchecked={...first,ids:[]};
let rerender=select({...v,inspection:{...v.inspection,revision:9}},unchecked);
let saved={...v,inspection:{...v.inspection,revision:4},model_result:{...v.model_result,review_persisted:true,accepted_finding_ids:[]}};
let after=select(saved,first),reload=select(saved,null);
let next=select({...saved,model_result:{...v.model_result,receipt_sha256:'new_receipt'}},after);
console.log(JSON.stringify({first:first.ids,rerender:rerender.ids,after:after.ids,reload:reload.ids,next:next.ids}));
'''
    run=subprocess.run(['node','-e',script,str(source)],input=json.dumps(value),text=True,capture_output=True,check=True)
    result=json.loads(run.stdout);fid=value['model_result']['findings'][0]['id']
    assert result=={'first':[fid],'rerender':[],'after':[],'reload':[],'next':[fid]}


def test_combined_existing_ui_and_overlay_has_valid_module_syntax():
    combined=(ROOT/'mnc_harness/manual_roi_static/manual-roi.js').read_text(encoding='utf-8')+'\n'+(
        ROOT/'mnc_harness/roi_inspection_static/provider-overlay.js').read_text(encoding='utf-8')
    subprocess.run(['node','--check','--input-type=module'],input=combined,text=True,encoding='utf-8',capture_output=True,check=True)
