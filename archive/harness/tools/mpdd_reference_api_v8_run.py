"""Opt-in 7B MPDDwhite native1024 development console with preserved historical reports."""
from pathlib import Path
import argparse,sys
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
def main():
    p=argparse.ArgumentParser();p.add_argument('--source-freeze',type=Path,required=True)
    p.add_argument('--store',type=Path,required=True);p.add_argument('--port',type=int,default=8790)
    p.add_argument('--serve',action='store_true');a=p.parse_args()
    if not a.serve:print('source_only_no_execution');return
    from mnc_harness.mpdd_reference_api_v8 import create_app
    import uvicorn
    uvicorn.run(create_app(a.store,source_freeze=a.source_freeze),host='127.0.0.1',port=a.port,access_log=False,log_level='warning')
if __name__=='__main__':main()
