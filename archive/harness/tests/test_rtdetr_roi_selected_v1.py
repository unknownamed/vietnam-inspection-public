"""New pure ROI geometry/admission contracts; no model, UI or process runs."""
import hashlib
import json
from uuid import uuid4
import pytest
from mnc_harness.manual_roi import crop_box_to_native
from mnc_harness.rtdetr_roi_selected_v1 import R18OwnedROICropEngine,crop_boxes
from mnc_harness.roi_inspection_provider import ROIProviderUnavailable

def test_small_crop_padding_clips_discards_and_preserves_native_mapping():
    rows=[{'bbox':[0,0,.5,.5]},{'bbox':[.5,.5,.75,.75]},{'bbox':[0,.1,.1,.2]}]
    boxes,censored=crop_boxes(rows,100,200)
    assert boxes==[{'xyxy':[0,0,100,200],'defect_type':'surface_defect_suspected'},
        {'xyxy':[0,51.2,51.2,102.4],'defect_type':'surface_defect_suspected'}]
    assert censored==[True,False]  # Padding-only box is absent, no fabricated negative.
    region={'id':str(uuid4()),'label':'','x':40,'y':60,'width':100,'height':200}
    assert crop_box_to_native(region,boxes[0]['xyxy'],input_width=100,input_height=200)=={'x':40,'y':60,'width':100,'height':200}
    assert all('score' not in b and 'confidence' not in b for b in boxes)

def test_nonsquare_native_scale_and_invalid_coordinates():
    boxes,censored=crop_boxes([{'bbox':[.1,.1,.9,.9]}],900,80)
    assert boxes[0]['xyxy']==[90,51.2,810,80] and censored==[True]
    boxes,censored=crop_boxes([{'bbox':[.1,.2,.9,.8]}],900,600)
    assert boxes[0]['xyxy']==[90,120,810,480] and censored==[False]
    for bad in ([0,0,float('nan'),1],[-.1,0,.5,1],[.5,0,.4,1]):
        with pytest.raises(ROIProviderUnavailable):crop_boxes([{'bbox':bad}],100,200)

def test_actual_pilot_gate_is_closed_and_changed_source_is_rejected(tmp_path):
    e=R18OwnedROICropEngine(tmp_path/'runtime')
    assert not (tmp_path/'runtime').exists()  # Construction starts no worker/service.
    with pytest.raises(ROIProviderUnavailable,match='real_crop_pilot_required'):e.admission()
    assert e.manifest['model_version'].startswith('step3600-') and e.config['factory_qualified'] is False
    # Explicit receipt-shaped fixture checks parsing/types, never OS ownership.
    from mnc_harness.process_runner import _json_bytes
    from mnc_harness.rtdetr_roi_selected_v1 import pin
    directory=e.executor.runtime_root/str(uuid4());directory.mkdir(parents=True)
    q={'device':'cpu'};raw={};r={'schema_version':1,'run_id':directory.name,'cwd':str(directory),'device':'cpu',
        'python_executable':str(e.executor.python_executable),'worker_module':e.executor.worker_module,
        'request_sha256':hashlib.sha256(_json_bytes(q)).hexdigest(),'manifest_sha256':hashlib.sha256(_json_bytes(e.manifest)).hexdigest(),
        'max_cpu_threads':4,'memory_limit_mb':8192,'timeout_seconds':180.0,'process_group':'private_windows_job',
        'breakaway_allowed':False,'job_assigned_before_resume':True,'stdout_stderr':'discarded','cleanup_verified':True,
        'payload_cleanup_verified':True,'remaining_processes':0,'pid':123,'process_created_filetime':456,'owner_sid':'S-1-fixture',
        'state':'succeeded','exit_code':0,'output_sha256':hashlib.sha256(json.dumps(raw).encode()).hexdigest()}
    receipt=directory/'receipt.json';receipt.write_text(json.dumps(r));e._job(pin(receipt),q,raw)
    for field,bad in (('remaining_processes',False),('cleanup_verified',False),('job_assigned_before_resume',False),('request_sha256','0'*64)):
        receipt.write_text(json.dumps({**r,field:bad}))
        with pytest.raises(ROIProviderUnavailable):e._job(pin(receipt),q,raw)
    path=tmp_path/'explicit-source-fixture.txt';path.write_bytes(b'before')
    e.sources=[{'path':str(path),'sha256':hashlib.sha256(b'before').hexdigest()}]
    path.write_bytes(b'after')
    with pytest.raises(ROIProviderUnavailable,match='pin_changed'):e.admission()
