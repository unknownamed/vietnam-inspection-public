"""Current-PC baseline3600 public development console; no factory accuracy claim.

Reuses the real ROI pilot/store and frozen CPU4/8GiB execution bridge. This is
not a portable release or promotion of the separate improved-model trials.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FACTORY=('tools/run-r18-development-operator-v2.py','82d45b70a9a644742cc00da2ca96f57a117f748c96cc85540ddc7f11f1246a3f')
SETUP=('qa-output/r18-selected-product-integration-v1/public-pilot-v2/setup.json','077465e8d78454857c1414d84ab3329938c271f922d8115c360087ecb5e1258e')
PILOT=('qa-output/r18-selected-product-integration-v1/public-pilot-v2/pilot-pin.json','e5f0d29a2beadc624dde2f3c2c499f9e1dcbc5c30819e0c4460a95304b4ec2fe')

def pinned(relative,expected):
    p=ROOT/relative;s=p.lstat()
    if not p.is_file() or p.is_symlink() or getattr(s,'st_file_attributes',0)&0x400 or not 0<s.st_size<=65536:
        raise ValueError('r18_development_required_source_or_pilot_missing')
    raw=p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('r18_development_source_or_pilot_changed')
    return raw

def application():
    setup=json.loads(pinned(*SETUP));pilot=json.loads(pinned(*PILOT));pinned(*FACTORY)
    for source in setup['source_pins']:pinned(source['path'],source['sha256'])
    sys.path.insert(0,str(ROOT))
    spec=importlib.util.spec_from_file_location('r18_frozen_development_factory_v2',ROOT/FACTORY[0])
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    app=module.create_application(data_dir=setup['data_dir'],runtime_root=setup['engine_runtime'],pilot_receipt=pilot)
    ready=app.state.roi_provider.readiness()
    if ready.get('ready') is not True:raise ValueError('r18_development_existing_ROI_admission_unavailable')
    return app

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-only',action='store_true',help='Replay retained admission; no inference or server.')
    mode.add_argument('--serve',action='store_true',help='Open the local development API on 127.0.0.1:8000.')
    args=parser.parse_args(argv);app=application()
    if args.check_only:
        print(json.dumps({'state':'baseline3600_public_development_admission_ready','inference_started':False,
            'server_started':False,'factory_qualified':False,'use_scope':'development_review'}));return
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8000)
if __name__=='__main__':main()
