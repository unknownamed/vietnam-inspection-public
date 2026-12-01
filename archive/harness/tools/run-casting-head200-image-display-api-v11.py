"""Explicit display-only v11 above the original actual v10 source/store."""
from pathlib import Path
import argparse,json,os,sys
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--source-freeze',required=True);p.add_argument('--presentation-freeze',required=True)
    p.add_argument('--data-dir',required=True);p.add_argument('--port',type=int,default=8791);p.add_argument('--check-display-only',action='store_true');a=p.parse_args()
    os.environ['CUDA_VISIBLE_DEVICES']='';sys.path.insert(0,str(ROOT))
    from mnc_harness.casting_head200_image_display_api_v11 import create_app
    app=create_app(Path(a.data_dir),source_freeze=Path(a.source_freeze),presentation_freeze=Path(a.presentation_freeze))
    if a.check_display_only:print(json.dumps({'state':'v11_history_language_display_ready_original_v10_authority','new_model_forwards':0,'server_started':False}));return
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=a.port,workers=1,access_log=False)
if __name__=='__main__':main()
