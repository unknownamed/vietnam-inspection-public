"""Manual inspection ROI console. No server or inference starts by default."""
import argparse
from pathlib import Path
import sys
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--serve',action='store_true')
    parser.add_argument('--port',type=int,default=8766);parser.add_argument('--data-dir',type=Path,default=PROJECT/'runtime/operator-roi-v1')
    args=parser.parse_args(argv)
    if not args.serve:
        print('Manual ROI source ready; server and inference not started.');return 0
    if not 1024<=args.port<=65535:parser.error('a local nonprivileged port is required')
    from mnc_harness.manual_roi_api import create_app
    import uvicorn
    uvicorn.run(create_app(args.data_dir),host='127.0.0.1',port=args.port);return 0


if __name__=='__main__':raise SystemExit(main())
