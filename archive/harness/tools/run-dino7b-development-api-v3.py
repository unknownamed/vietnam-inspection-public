"""Opt-in local development console for selected 7B Casting512 normal query.

Imports/app construction do not run the model. Only an operator's analysis
request starts the protected lab query. Existing R18 launchers are unchanged.
"""
from pathlib import Path
import argparse
import sys

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source-freeze',type=Path,required=True)
    p.add_argument('--store',type=Path,required=True)
    p.add_argument('--port',type=int,default=8788)
    p.add_argument('--serve',action='store_true')
    a=p.parse_args()
    if not a.serve:
        print('source_only_no_execution');return
    from mnc_harness.dino7b_roi_api_v3 import create_app
    import uvicorn
    app=create_app(a.store,source_freeze=a.source_freeze)
    uvicorn.run(app,host='127.0.0.1',port=a.port,access_log=False,log_level='warning')

if __name__=='__main__':main()
