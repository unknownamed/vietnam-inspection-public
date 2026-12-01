"""Geometry, atomic revision and stale-result boundaries; no model/provider."""
from copy import deepcopy
import io
import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError
import pytest

from mnc_harness.manual_roi import (ManualROIStore,ROIError,ROIUpdate,ModelBinding,request_for,validate_result,digest,
    validate_regions,crop_box_to_native)
from mnc_harness.manual_roi_api import create_app
from mnc_harness.storage import Store,RevisionConflict


def png(width=100,height=80,color='white'):
    out=io.BytesIO();Image.new('RGB',(width,height),color).save(out,format='PNG');return out.getvalue()


def region(**changes):return {'id':str(uuid4()),'label':'검사부','x':10,'y':10,'width':40,'height':30,**changes}


@pytest.fixture
def fixture(tmp_path):
    store=Store(tmp_path);journal=ManualROIStore(store)
    inspection=store.create_inspection({'part_number':'P-01'},png(),'original.png',100,80)
    return store,journal,inspection


def save(journal,inspection,regions=None,view='front'):
    value=journal.get(inspection.id)
    return journal.save(inspection.id,{'expected_revision':value['inspection']['revision'],'expected_roi_version':value['roi']['roi_version'],
        'view':view,'regions':[region()] if regions is None else regions})


def test_multiple_native_ROIs_are_separate_from_findings_and_change_atomically(fixture):
    store,journal,inspection=fixture;a=region();b=region(x=60,width=30)
    value=save(journal,inspection,[a,b]);assert value['roi']['regions']==[a,b]
    assert value['inspection']['revision']==2 and value['roi']['roi_version']==1 and value['inspection']['findings']==[]
    assert value['roi']['image']['width']==100 and len(value['roi']['image']['decoded_pixel_sha256'])==64
    with store._connection() as c:assert c.execute('SELECT COUNT(*) FROM manual_roi_history').fetchone()[0]==1
    assert len(store.history(inspection.id))==2


@pytest.mark.parametrize('changes',[{'x':-1},{'width':0},{'x':99,'width':2},{'height':100},{'x':True},{'width':1.5},{'id':'not-uuid'}])
def test_invalid_geometry_or_boolean_integer_does_not_mutate_revision(fixture,changes):
    store,journal,inspection=fixture
    with pytest.raises((ROIError,ValidationError)):save(journal,inspection,[region(**changes)])
    assert store.get_inspection(inspection.id).revision==1 and journal.get(inspection.id)['roi']['roi_version']==0


def test_duplicate_region_id_and_more_than32_rejected():
    a=region()
    with pytest.raises(ROIError):validate_regions([a,a],100,80)
    with pytest.raises(ROIError):validate_regions([region() for _ in range(33)],100,80)


def test_stale_revision_and_roi_version_never_overwrite(fixture):
    store,journal,inspection=fixture;value=save(journal,inspection)
    with pytest.raises(RevisionConflict):journal.save(inspection.id,{'expected_revision':1,'expected_roi_version':0,'view':'front','regions':[]})
    with pytest.raises(ROIError,match='version_conflict'):journal.save(inspection.id,{'expected_revision':2,'expected_roi_version':0,'view':'front','regions':[]})
    assert journal.get(inspection.id)==value


def test_image_encoded_or_pixels_changed_rejects_ROI_reuse(fixture):
    store,journal,inspection=fixture;save(journal,inspection);store.image_path(inspection.id).write_bytes(png(color='black'))
    with pytest.raises(ROIError,match='image_identity_changed'):journal.get(inspection.id)


def test_presets_bound_product_view_size_version_and_image_source(fixture):
    store,journal,inspection=fixture;value=save(journal,inspection,view='back')
    preset=journal.save_preset(inspection.id,{'expected_revision':2,'expected_roi_version':1,'expected_preset_version':0})
    assert preset['source_image_sha256']==value['roi']['image']['image_sha256']
    other=store.create_inspection({'part_number':'P-01'},png(color='black'),'other.png',100,80)
    applied=journal.apply_preset(other.id,{'expected_revision':1,'expected_roi_version':0,'preset_key':preset['preset_key'],'preset_version':1})
    assert applied['roi']['view']=='back' and applied['roi']['regions']==preset['regions']
    assert applied['roi']['image']['image_sha256']!=preset['source_image_sha256'] and applied['roi']['preset']['sha256']==digest(preset)
    for part,width in [('P-02',100),('P-01',101)]:
        bad=store.create_inspection({'part_number':part},png(width),'bad.png',width,80)
        with pytest.raises(ROIError,match='product_or_native_geometry'):journal.apply_preset(bad.id,{'expected_revision':1,'expected_roi_version':0,'preset_key':preset['preset_key'],'preset_version':1})
    journal.save_preset(inspection.id,{'expected_revision':2,'expected_roi_version':1,'expected_preset_version':1})
    with pytest.raises(ROIError,match='preset_version_conflict'):journal.apply_preset(other.id,{'expected_revision':2,'expected_roi_version':1,'preset_key':preset['preset_key'],'preset_version':1})


def test_preset_requires_explicit_product_key(fixture):
    store,journal,_=fixture;inspection=store.create_inspection({},png(),'blank.png',100,80);save(journal,inspection)
    with pytest.raises(ROIError,match='product_key_required'):journal.save_preset(inspection.id,{'expected_revision':2,'expected_roi_version':1,'expected_preset_version':0})


def test_same_part_number_different_catalog_family_does_not_inherit_preset(fixture):
    store,journal,inspection=fixture;save(journal,inspection)
    preset=journal.save_preset(inspection.id,{'expected_revision':2,'expected_roi_version':1,'expected_preset_version':0})
    other=store.create_inspection({'part_number':'P-01','product_family':'housing'},png(),'housing.png',100,80)
    with pytest.raises(ROIError,match='product_or_native_geometry'):journal.apply_preset(other.id,
        {'expected_revision':1,'expected_roi_version':0,'preset_key':preset['preset_key'],'preset_version':1})


def observation(roi,**changes):
    identity=str(uuid4());return {'id':identity,'roi_id':roi['id'],'box':region(id=identity,x=15,y=15,width=10,height=5),
        'defect_type':'other','observation':'작업자 확인 필요',**changes}


def test_observations_insideROI_separate_redboxes_and_invalidate_afterROI_edit(fixture):
    store,journal,inspection=fixture;roi=region();save(journal,inspection,[roi]);row=observation(roi)
    result=journal.observations(inspection.id,{'expected_revision':2,'expected_roi_version':1,'reviewer':'작업자','observations':[row]})
    assert result['findings_current'] and result['roi']['observations']==[row]
    finding=result['inspection']['findings'][0];assert finding['origin']=='operator' and finding['confidence'] is None
    assert finding['box']=={'x':.15,'y':.1875,'width':.1,'height':.0625}
    changed=save(journal,inspection,[])
    assert changed['roi']['roi_version']==2 and changed['inspection']['findings']==[] and not changed['findings_current']
    assert any(item['event']=='manual_roi_observations_saved' for item in store.history(inspection.id))


def test_observation_outside_ROI_never_clips_into_fake_valid_finding(fixture):
    store,journal,inspection=fixture;roi=region();save(journal,inspection,[roi]);row=observation(roi)
    row['box']['x']=0
    with pytest.raises(ROIError,match='outside'):journal.observations(inspection.id,{'expected_revision':2,'expected_roi_version':1,'reviewer':'A','observations':[row]})
    assert store.get_inspection(inspection.id).revision==2


def test_crop_inverse_uses_native_geometry_and_clips_only_with_explicit_policy():
    roi=region(x=200,y=300,width=600,height=400)
    assert crop_box_to_native(roi,[100,50,200,150],input_width=300,input_height=200)=={'x':400.,'y':400.,'width':200.,'height':200.}
    assert crop_box_to_native(roi,[-10,-10,400,300],input_width=300,input_height=200)=={'x':200.,'y':300.,'width':600.,'height':400.}
    for values in ([400,0,500,10],[1,1,1,5],[0,0,float('nan'),2]):
        with pytest.raises(ROIError):crop_box_to_native(roi,values,input_width=300,input_height=200)


def request_fixture(journal,inspection):
    state=save(journal,inspection);current=journal.store.get_inspection(inspection.id)
    model=ModelBinding(model_id='explicit-schema-fixture-no-executor',model_sha256='a'*64,policy_sha256='b'*64,catalog_sha256='c'*64)
    request=request_for(current,state['roi'],state['roi']['image'],model)
    result={'schema_version':1,'role':'OPERATOR_MANUAL_ROI_RESULT','request_sha256':digest(request),
        **{k:request[k] for k in ('inspection_revision','store_binding_sha256','roi_version','roi_sha256','image','model_binding')},'findings':[],'confidence':None}
    return request,result


@pytest.mark.parametrize('field',['roi_version','roi_sha256','inspection_revision','image','model_binding','request_sha256','confidence'])
def test_result_exact_roi_image_revision_model_policy_binding(fixture,field):
    _,journal,inspection=fixture;request,result=request_fixture(journal,inspection);assert validate_result(result,request)==result
    if field in ('roi_version','inspection_revision'):result[field]+=1
    elif field=='image':result[field]={**result[field],'image_sha256':'f'*64}
    elif field=='model_binding':result[field]={**result[field],'policy_sha256':'f'*64}
    elif field=='confidence':result[field]=0
    else:result[field]='f'*64
    with pytest.raises(ROIError):validate_result(result,request)


def test_stale_result_and_compatible_metadata_never_bypass_missing_execution_verifier(fixture):
    _,journal,inspection=fixture;request,result=request_fixture(journal,inspection)
    with pytest.raises(ROIError,match='verifier_not_registered'):journal.validate_current_result(inspection.id,request,result)
    save(journal,inspection,[])
    with pytest.raises(RevisionConflict):journal.validate_current_result(inspection.id,request,result)


def test_boolean_roi_version_does_not_equal_integer_one(fixture):
    _,journal,inspection=fixture;request,result=request_fixture(journal,inspection);result['roi_version']=True
    with pytest.raises(ROIError,match='binding_changed'):validate_result(result,request)


def test_result_finding_must_belong_to_exactROI_native_box(fixture):
    _,journal,inspection=fixture;request,result=request_fixture(journal,inspection)
    result['findings']=[{'id':'fixture-finding','roi_id':request['regions'][0]['id'],'box':{'x':15,'y':15,'width':10,'height':5},
        'defect_type':'surface_defect_suspected','confidence':None}]
    assert validate_result(result,request)==result
    result['findings'][0]['box']['x']=0
    with pytest.raises(ROIError,match='outside'):validate_result(result,request)


def test_API_rejects_provider_or_existing_manual_store_before_mutation(fixture):
    store,journal,inspection=fixture
    with store._connection() as c:c.execute('CREATE TABLE local_operator_identity(id INTEGER)')
    before=store.db_path.read_bytes()
    with pytest.raises(ROIError,match='separate_manual_store'):create_app(store.root)
    assert store.db_path.read_bytes()==before


def test_ROI_removal_retains_original_history_and_never_becomes_a_negative_model_result(fixture):
    store,journal,inspection=fixture;save(journal,inspection);value=save(journal,inspection,[])
    assert value['inspection']['status']=='registered' and value['inspection']['review_decision']=='pending'
    assert value['inspection']['model_id'] is None and value['execution']['ready'] is False
    with store._connection() as c:
        history=[json.loads(row[0]) for row in c.execute('SELECT document FROM manual_roi_history ORDER BY version')]
    assert len(history[0]['regions'])==1 and history[1]['regions']==[]


def test_API_manual_workflow_roi_defaultclosed_and_original_assets_unmodified(tmp_path):
    app=create_app(tmp_path);client=TestClient(app)
    created=client.post('/api/inspections',files={'file':('photo.png',png(),'image/png')},data={'part_number':'P-01'}).json();identity=created['id']
    roi=region();saved=client.put(f'/api/inspections/{identity}/roi',json={'expected_revision':1,'expected_roi_version':0,'view':'front','regions':[roi]})
    assert saved.status_code==200 and saved.json()['roi']['roi_version']==1
    response=client.post(f'/api/inspections/{identity}/analyze')
    assert response.status_code==423 and response.json()['detail']['execution_started'] is False
    assert client.patch(f'/api/inspections/{identity}/review',json={}).status_code==423
    assert client.get('/api/config').json()['manual_roi']['inference_ready'] is False
    html=client.get('/').text;js=client.get('/static/manual-roi.js').text;css=client.get('/static/manual-roi.css').text
    assert 'roiLayer' in html and 'defectLayer' in html and '검사 영역' in js and 'Vùng kiểm tra' in js
    assert 'stroke-dasharray' in css and 'defect-suspect' in css and 'inspection-roi' in css
    assert client.get('/static/app.js').status_code==404


def test_API_admits_only_supported_native_size_before_creating_record(tmp_path,monkeypatch):
    from mnc_harness import operator_api
    app=create_app(tmp_path);client=TestClient(app)
    monkeypatch.setattr(operator_api,'normalize_image',lambda raw:(png(),9000,80))
    response=client.post('/api/inspections',files={'file':('oversize.png',b'explicit-dimension-fixture','image/png')})
    assert response.status_code==413 and app.state.store.list_inspections()==[]


def test_EXIF_orientation_is_canonical_native_frame_not_viewport_or_ROI_crop(tmp_path):
    image=Image.new('RGB',(2,3),'white');exif=image.getexif();exif[274]=6
    stream=io.BytesIO();image.save(stream,format='JPEG',exif=exif)
    app=create_app(tmp_path);client=TestClient(app)
    response=client.post('/api/inspections',files={'file':('rotated.jpg',stream.getvalue(),'image/jpeg')})
    inspection=response.json();assert (inspection['image_width'],inspection['image_height'])==(3,2)
    value=client.put(f"/api/inspections/{inspection['id']}/roi",json={'expected_revision':1,'expected_roi_version':0,'view':'front',
        'regions':[region(x=1,y=0,width=2,height=2)]})
    assert value.status_code==200 and value.json()['roi']['regions'][0]['x']==1
