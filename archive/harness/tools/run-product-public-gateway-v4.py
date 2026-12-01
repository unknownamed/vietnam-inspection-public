"""Root-owned opt-in loopback gateway only; never starts upstream apps/models."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mnc_harness.product_public_gateway_v4 import create_app


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--registration',type=Path,required=True)
    p.add_argument('--sha256',required=True)
    a=p.parse_args();path=a.registration.resolve()
    app=create_app(dict(path=str(path),sha256=a.sha256,bytes=path.stat().st_size))
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8815,workers=1,proxy_headers=False,access_log=False)


if __name__=='__main__': main()
