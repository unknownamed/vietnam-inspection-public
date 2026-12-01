"""Explicit local operator console. No server/model starts without --serve."""
from pathlib import Path
import argparse
import sys

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serve',action='store_true')
    parser.add_argument('--registration',type=Path)
    parser.add_argument('--registration-sha256')
    args=parser.parse_args()
    if not args.serve:parser.print_help();return
    if (args.registration is None)!=(args.registration_sha256 is None):parser.error('registration path/SHA must be supplied together')
    from mnc_harness.evaluation import FilePin
    from mnc_harness.local_operator_api import create_app
    registered=None if args.registration is None else FilePin(path=args.registration.resolve(),sha256=args.registration_sha256)
    app=create_app(PROJECT/'runtime/local-model-operator-store-v1',registration_pin=registered)
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8001,access_log=False)

if __name__=='__main__':main()
