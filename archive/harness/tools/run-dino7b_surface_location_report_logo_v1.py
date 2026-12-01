"""Explicit Surface logo display version; registration never triggers a query."""
from pathlib import Path
import argparse,os,sys,json
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-freeze',required=True);p.add_argument('--display-freeze',required=True)
    p.add_argument('--display-freeze-sha',required=True);p.add_argument('--data-dir',required=True)
    p.add_argument('--port',type=int,choices=[8797],required=True);p.add_argument('--check-display-only',action='store_true')
    a=p.parse_args();os.environ['CUDA_VISIBLE_DEVICES']='';sys.path.insert(0,str(ROOT))
    from mnc_harness.dino7b_surface_location_report_logo_v1 import create_app
    app=create_app(Path(a.data_dir),source_freeze=Path(a.source_freeze),display_freeze=Path(a.display_freeze),display_freeze_sha=a.display_freeze_sha)
    if a.check_display_only:
        print(json.dumps({'state':'Surface_report_logo_registration_ready_no_query','server_started':False,'new_model_forwards':0}));return
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8797,workers=1,access_log=False)

if __name__=='__main__':main()
