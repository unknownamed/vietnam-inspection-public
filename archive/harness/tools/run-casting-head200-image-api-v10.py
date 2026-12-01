"""Explicit independent Casting image-head development page. No work on import."""
from pathlib import Path
import argparse,json,os,sys
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--source-freeze',required=True);p.add_argument('--data-dir',required=True)
    p.add_argument('--port',type=int,default=8790);p.add_argument('--check-display-only',action='store_true');a=p.parse_args()
    os.environ['CUDA_VISIBLE_DEVICES']=''
    sys.path.insert(0,str(ROOT))
    from mnc_harness.casting_head200_image_api_v10 import create_app
    app=create_app(Path(a.data_dir),source_freeze=Path(a.source_freeze))
    if a.check_display_only:print(json.dumps({'state':'source_and_page_routes_ready_no_query','new_model_forwards':0,'server_started':False}));return
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=a.port,workers=1,access_log=False)
if __name__=='__main__':main()
