"""Current-PC savedGPU1000 public development console; no factory accuracy claim.

Reuses the real ROI pilot/store and frozen CPU4/8GiB execution bridge. This is
not a portable release or promotion of the separate improved-model trials.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FACTORY=('tools/run-r18-focus1000-development-operator-v1.py','680c053d576ed586b24d63ae96fb55c812392b6eb5d84a29b79c19232d7737e5')
SETUP=('qa-output/r18-focus1000-ROI-binding-v1/public-pilot-v1/setup.json','d3f88b880990aed44d30f7ffba9101fff35ab53e5ac7607700bcd6a3be85e947')
PILOT=('qa-output/r18-focus1000-ROI-binding-v1/public-pilot-v1/pilot-pin.json','769c15e9a9fa11e998464ddad02cd07d132a283c868aa3682dc134bba5640765')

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
    spec=importlib.util.spec_from_file_location('r18_frozen_focus1000_development_factory_v1',ROOT/FACTORY[0])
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
        print(json.dumps({'state':'saved1000_public_development_admission_ready','inference_started':False,
            'server_started':False,'factory_qualified':False,'use_scope':'development_review'}));return
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8000)
if __name__=='__main__':main()
