"""Opt-in existing KO/VI ROI application. Unregistered inference remains 423."""
import argparse
import json
from pathlib import Path
import sys

PROJECT=Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:sys.path.insert(0,str(PROJECT))


def create_application(data_dir=None,*,bundle_sha256=None):
    from mnc_harness.roi_inspection_api import create_app
    from mnc_harness.storage import Store
    from mnc_harness.roi_inspection_provider import RegisteredROICropAdapter
    from mnc_harness import dfine_roi_engine as engine
    backend=None
    if bundle_sha256 is not None:
        try:owned=engine.DfineROICropEngine(bundle_sha256)
        except (ValueError,OSError):owned=None
        if owned is not None:backend=RegisteredROICropAdapter(owned,Store(data_dir).image_path)
    return create_app(data_dir,backend=backend)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);group=p.add_mutually_exclusive_group()
    group.add_argument('--serve',action='store_true');group.add_argument('--export-model',action='store_true')
    p.add_argument('--bundle-sha256');p.add_argument('--export-plan-sha256');p.add_argument('--data-dir',type=Path)
    a=p.parse_args(argv)
    if a.export_model:
        from mnc_harness.dfine_roi_engine import export_model
        print(json.dumps(export_model(a.export_plan_sha256)));return 0
    if not a.serve:print(json.dumps({'state':'not_executed','server_started':False,'model_imported':False}));return 0
    import uvicorn
    uvicorn.run(create_application(a.data_dir,bundle_sha256=a.bundle_sha256),host='127.0.0.1',port=8000)
    return 0


if __name__=='__main__':raise SystemExit(main())
