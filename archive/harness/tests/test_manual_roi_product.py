"""Actual UI sequence reproduced with explicit synthetic photo bytes only.

Never opens/mutates the live UI review Store or original public photographs.
"""
from copy import deepcopy
import hashlib
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from mnc_harness.manual_roi import ManualROIStore,ROIError
from mnc_harness.manual_roi_api import create_app
from mnc_harness.storage import Store,RevisionConflict
from test_manual_roi import png,region,observation,save,request_fixture


def test_user_edits_part_number_then_saves_ROI_and_preset_via_real_API(tmp_path):
    app=create_app(tmp_path);client=TestClient(app)
    filename='Part10_new_surface_part0_0_20260428_124025_089719.png'
    registered=client.post('/api/inspections',files={'file':(filename,png(2448,2048),'image/png')}).json()
    identity=registered['id'];image_path=app.state.store.image_path(identity);original=image_path.read_bytes()
    roi=region(x=1064,y=303,width=404,height=449)
    saved=client.put(f'/api/inspections/{identity}/roi',json={'expected_revision':1,'expected_roi_version':0,
        'part_number':'QA-ROI-001','view':'front','regions':[roi]})
    assert saved.status_code==200;value=saved.json()
    assert value['inspection']['part_number']==value['roi']['product_key']=='QA-ROI-001'
    preset=client.post(f'/api/inspections/{identity}/roi-preset',json={'expected_revision':2,'expected_roi_version':1,'expected_preset_version':0})
    assert preset.status_code==200 and preset.json()['product_key']=='QA-ROI-001'
    assert image_path.read_bytes()==original and app.state.store.image_path(identity)==image_path
    assert app.state.store.get_inspection(identity).filename==filename


def test_late_product_save_preserves_ROI_and_manual_observations_rebinds_versions(tmp_path):
    store=Store(tmp_path);journal=ManualROIStore(store)
    inspection=store.create_inspection({},png(2448,2048),'wide_original_name.png',2448,2048)
    roi=region(x=1064,y=303,width=404,height=449);value=save(journal,inspection,[roi])
    row=observation(roi);row['box'].update(x=1153,y=446,width=113,height=130)
    before=journal.observations(inspection.id,{'expected_revision':2,'expected_roi_version':1,'reviewer':'UIQA','observations':[row]})
    photo_path=store.image_path(inspection.id);photo=photo_path.read_bytes()
    response=TestClient(create_app(tmp_path)).patch(f'/api/inspections/{inspection.id}/roi-product',
        json={'expected_revision':3,'expected_roi_version':1,'part_number':'QA-ROI-001'})
    assert response.status_code==200;result=response.json()
    assert (result['inspection']['revision'],result['roi']['roi_version'])==(4,2)
    assert result['roi']['product_key']==result['inspection']['part_number']=='QA-ROI-001'
    assert result['roi']['regions']==before['roi']['regions'] and result['roi']['observations']==before['roi']['observations']
    assert result['inspection']['findings']==before['inspection']['findings'] and result['findings_current'] is True
    assert result['roi']['roi_sha256']!=before['roi']['roi_sha256'] and result['roi']['preset'] is None
    assert photo_path.read_bytes()==photo and photo_path==store.image_path(inspection.id)
    assert store.history(inspection.id)[-1]['event']=='manual_roi_product_updated'
    preset=journal.save_preset(inspection.id,{'expected_revision':4,'expected_roi_version':2,'expected_preset_version':0})
    assert preset['product_key']=='QA-ROI-001'
    with pytest.raises(RevisionConflict):journal.part_number(inspection.id,{'expected_revision':3,'expected_roi_version':1,'part_number':'stale'})
    assert journal.get(inspection.id)==result


def test_empty_part_preset_error_is_actionable_and_never_uses_unsaved_UI_text(tmp_path):
    client=TestClient(create_app(tmp_path));inspection=client.post('/api/inspections',files={'file':('image.png',png(),'image/png')}).json()
    identity=inspection['id'];client.put(f'/api/inspections/{identity}/roi',json={'expected_revision':1,'expected_roi_version':0,'view':'front','regions':[region()]})
    response=client.post(f'/api/inspections/{identity}/roi-preset',json={'expected_revision':2,'expected_roi_version':1,'expected_preset_version':0})
    assert response.status_code==422 and response.json()['detail']=={'code':'roi_preset_product_key_required','message':'품번을 입력하고 저장하십시오.'}


def test_metadata_same_value_is_noop_and_failed_atomic_publish_rolls_back(tmp_path,monkeypatch):
    store=Store(tmp_path);journal=ManualROIStore(store);inspection=store.create_inspection({'part_number':'P-01'},png(),'image.png',100,80)
    before=save(journal,inspection);length=len(store.history(inspection.id))
    assert journal.part_number(inspection.id,{'expected_revision':2,'expected_roi_version':1,'part_number':'P-01'})==before
    publish=journal._publish
    def fail(*a,**kw):publish(*a,**kw);raise ROIError('explicit_fixture_atomic_failure')
    monkeypatch.setattr(journal,'_publish',fail)
    with pytest.raises(ROIError,match='atomic_failure'):journal.part_number(inspection.id,{'expected_revision':2,'expected_roi_version':1,'part_number':'P-02'})
    assert journal.get(inspection.id)==before and len(store.history(inspection.id))==length


def test_product_change_invalidates_old_result_scope_and_does_not_carry_model_findings(tmp_path):
    store=Store(tmp_path);journal=ManualROIStore(store);inspection=store.create_inspection({'part_number':'P-01'},png(),'image.png',100,80)
    request,result=request_fixture(journal,inspection)
    journal.part_number(inspection.id,{'expected_revision':2,'expected_roi_version':1,'part_number':'P-02'})
    with pytest.raises(RevisionConflict):journal.validate_current_result(inspection.id,request,result)
    # Explicit Store fixture only: no provider/model was called.
    store.replace_analysis(inspection.id,3,[],'fixture-whole-image','a'*64)
    value=journal.part_number(inspection.id,{'expected_revision':4,'expected_roi_version':2,'part_number':'P-03'})
    assert value['inspection']['model_id'] is None and value['inspection']['findings']==[] and not value['findings_current']


def test_selected_product_prefill_save_request_localized_error_and_filename_truncation_sources():
    root=Path(__file__).parents[1]/'mnc_harness/manual_roi_static'
    js=(root/'manual-roi.js').read_text(encoding='utf-8');css=(root/'manual-roi.css').read_text();html=(root/'index.html').read_text(encoding='utf-8')
    assert "$('partNumber').value=value.inspection.part_number" in js
    assert "part_number:$('partNumber').value.trim()" in js and '/roi-product' in js
    assert 'roi_preset_product_key_required' in js and '품번을 입력하고 저장하십시오.' in js and 'Nhập và lưu mã chi tiết.' in js
    assert 'id="savePartNumber"' in html and 'text-overflow:ellipsis' in css and 'min-width:0' in css
    assert 'b.title=' in js and "$('imageTitle').title=" in js
