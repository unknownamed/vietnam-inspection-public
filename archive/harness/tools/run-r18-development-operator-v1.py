"""Development-only KO/VI manual ROI API; no operational release is granted.

The trusted local crop pilot uses public, canonical RGB PNG input and the same
engine. No HTTP payload can select a model, executable or qualification file.
"""
from __future__ import annotations
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mnc_harness.rtdetr_roi_selected_v1 import R18OwnedROICropEngine,read

def engine(runtime_root=None,*,pilot_receipt=None):
    return R18OwnedROICropEngine(runtime_root or ROOT/'runtime/operator-r18-development-v1',
        pilot_receipt=pilot_receipt,factory_source=Path(__file__))

def create_application(data_dir=None,*,pilot_receipt=None,runtime_root=None):
    from mnc_harness.storage import Store
    from mnc_harness.roi_inspection_api import create_app
    from mnc_harness.roi_inspection_provider import RegisteredROICropAdapter
    data_dir=Path(data_dir or ROOT/'runtime/operator-r18-development-data-v1')
    backend=RegisteredROICropAdapter(engine(runtime_root,pilot_receipt=pilot_receipt),Store(data_dir).image_path)
    app=create_app(data_dir,backend=backend)
    app.state.r18_use_scope='public_development_review_not_factory_qualified'
    return app

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--serve',action='store_true');g.add_argument('--pilot-request',type=Path)
    p.add_argument('--pilot-image',type=Path);p.add_argument('--pilot-receipt',type=Path);p.add_argument('--pilot-sha256')
    p.add_argument('--data-dir',type=Path);a=p.parse_args(argv)
    if a.pilot_request:
        from mnc_harness.roi_inspection_provider import prepare_roi_crops
        if not a.pilot_image:p.error('--pilot-image is required')
        e=engine();request=json.loads(read(a.pilot_request))
        # Request generation is a trusted local step; current model/source pins
        # must be explicit rather than silently replacing caller expectations.
        print(json.dumps(e.run_trusted_pilot(request,prepare_roi_crops(request,a.pilot_image))))
    else:
        if bool(a.pilot_receipt)!=bool(a.pilot_sha256):p.error('both pilot pin fields are required')
        receipt={'path':str(a.pilot_receipt.resolve()),'sha256':a.pilot_sha256} if a.pilot_receipt else None
        import uvicorn
        uvicorn.run(create_application(a.data_dir,pilot_receipt=receipt),host='127.0.0.1',port=8000)
if __name__=='__main__':main()
