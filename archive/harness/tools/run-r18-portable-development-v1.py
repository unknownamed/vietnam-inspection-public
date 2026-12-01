"""Relocatable development console with fresh, explicit local ROI admission.

Prepare writes an empty dedicated store plus one supplied public image/request;
execute-pilot runs its two crops once. Existing source-PC qualification is never
imported. A compatible Python environment is supplied by the operator, not shipped.
"""
from __future__ import annotations
import argparse,json,sys,time
from pathlib import Path
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mnc_harness.rtdetr_roi_portable_v1 import R18OwnedROICropEngine,read,pin,write,document,require

def engine(runtime_root=None,*,python_executable,pilot_receipt=None):
    return R18OwnedROICropEngine(runtime_root or ROOT/'var/operator/engine',python_executable=python_executable,
        pilot_receipt=pilot_receipt,factory_source=Path(__file__))

def create_application(data_dir=None,*,python_executable,pilot_receipt=None,runtime_root=None):
    from mnc_harness.storage import Store
    from mnc_harness.roi_inspection_api import create_app
    from mnc_harness.roi_inspection_provider import RegisteredROICropAdapter
    data_dir=Path(data_dir or ROOT/'var/operator/store').resolve()
    require(data_dir.is_relative_to(ROOT/'var'),'portable_store_location')
    backend=RegisteredROICropAdapter(engine(runtime_root,python_executable=python_executable,pilot_receipt=pilot_receipt),Store(data_dir).image_path)
    app=create_app(data_dir,knowledge_manifest=ROOT/'configs/knowledge/manifest.json',backend=backend)
    app.state.r18_use_scope='public_development_review_not_factory_qualified'
    return app

def prepare(state_root,pilot_image,python_executable,source_url,source_license):
    from mnc_harness.operator_api import normalize_image
    from mnc_harness.storage import Store
    from mnc_harness.manual_roi import ManualROIStore,request_for,digest
    state_root.mkdir(parents=True,exist_ok=True)
    require(not any(state_root.iterdir()),'new_empty_state_root_required')
    raw=read(pilot_image,limit=8*1024**2);encoded,width,height=normalize_image(raw)
    require((width,height)==(1024,1024),'public_pilot_requires_1024_square_input')
    require(source_url.startswith('https://') and 0<len(source_license)<=120,'public_source_metadata')
    store=Store(state_root/'store');manual=ManualROIStore(store)
    inspection=store.create_inspection({'part_number':'PUBLIC-PORTABLE-ROI-FUNCTIONAL-V1','product_family':'unspecified'},
        encoded,'public-functional.png',width,height)
    regions=[{'id':str(uuid4()),'label':'Public native crop A','x':64,'y':48,'width':320,'height':240},
        {'id':str(uuid4()),'label':'Public native crop B','x':256,'y':384,'width':700,'height':540}]
    saved=manual.save(inspection.id,{'expected_revision':inspection.revision,'expected_roi_version':0,'view':'front','regions':regions})
    e=engine(state_root/'engine',python_executable=python_executable)
    with store._connection() as connection:
        current,image,state=manual._current(connection,inspection.id,saved['inspection']['revision'],saved['roi']['roi_version'])
    request=request_for(current,state,image,e.binding)
    request.update(provider_registration_sha256=e.registration,inspection_snapshot_sha256=digest(current.model_dump(mode='json')))
    qualification=state_root/'qualification';qualification.mkdir()
    request_pin=write(qualification/'pilot-request.json',request)
    setup={'role':'NEW_RELOCATED_PUBLIC_ROI_FUNCTIONAL_PILOT_NOT_ACCURACY','request':request_pin,
        'inspection_id':inspection.id,'data_dir':str(store.root),'engine_runtime':str(e.root),
        'python_executable':str(e.python),'registration_sha256':e.registration,'model_binding':e.binding.model_dump(),
        'canonical_source':pin(store.image_path(inspection.id)),
        'public_source':{'source_url':source_url,'license':source_license,'commercial_rights_claimed':False},
        'new_api_region':{'id':str(uuid4()),'label':'Public native crop C','x':128,'y':240,'width':520,'height':400},
        'expected_pilot_CPU_jobs':2,'expected_pilot_native512_forward_calls':5,
        'GT_supplied_to_model':False,'factory_qualified':False,'self_contained_python':False}
    return write(qualification/'setup.json',setup)

def execute_pilot(state_root,python_executable):
    from mnc_harness.roi_inspection_provider import prepare_roi_crops
    qualification=state_root/'qualification';setup=json.loads(read(qualification/'setup.json'))
    require(Path(setup['python_executable'])==Path(python_executable).resolve(),'pilot_python_changed')
    e=engine(setup['engine_runtime'],python_executable=python_executable)
    require(e.registration==setup['registration_sha256'],'fresh_relocated_registration_changed')
    require(Path(setup['data_dir'])==state_root/'store' and e.root==state_root/'engine','prepared_state_location')
    request=document(setup['request']);image=Path(setup['canonical_source']['path'])
    read(image,setup['canonical_source']['sha256'],limit=8*1024**2)
    write(qualification/'attempt.json',{'state':'requested_once','setup':pin(qualification/'setup.json')})
    started=time.monotonic()
    try:
        pilot=e.run_trusted_pilot(request,prepare_roi_crops(request,image));e.pilot_receipt=pilot;e.admission()
        write(qualification/'pilot-pin.json',pilot)
        result={'state':'relocated_public_ROI_functional_pilot_completed','elapsed_seconds':time.monotonic()-started,
            'pilot':pilot,'completed_CPU_jobs':2,'native512_forward_calls':5,'all_jobs_cleanup_verified':True,
            'remaining_owned_processes':0,'factory_qualified':False,'crop_accuracy_measured':False,
            'self_contained_python':False,'platform_support_verified':False}
        write(qualification/'result.json',result);return result
    except BaseException as failure:
        write(qualification/'failure.json',{'state':'failed_not_accuracy_result','error_type':type(failure).__name__,
            'elapsed_seconds':time.monotonic()-started,'last_CPU_receipt':str(e.executor.last_receipt_path) if e.executor.last_receipt_path else None})
        raise

def application(state_root,python_executable):
    qualification=state_root/'qualification';setup=json.loads(read(qualification/'setup.json'))
    pilot=json.loads(read(qualification/'pilot-pin.json'))
    require(Path(setup['data_dir'])==state_root/'store' and Path(setup['engine_runtime'])==state_root/'engine','prepared_state_location')
    app=create_application(setup['data_dir'],python_executable=python_executable,pilot_receipt=pilot,runtime_root=setup['engine_runtime'])
    require(app.state.roi_provider.readiness().get('ready') is True,'fresh_portable_admission_not_ready')
    return app

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare',action='store_true');mode.add_argument('--execute-pilot',action='store_true')
    mode.add_argument('--check-only',action='store_true');mode.add_argument('--serve',action='store_true')
    parser.add_argument('--python',type=Path,required=True,help='Existing compatible CPU Python; no environment is installed.')
    parser.add_argument('--state-root',type=Path,default=ROOT/'var/operator')
    parser.add_argument('--pilot-image',type=Path);parser.add_argument('--public-source-url');parser.add_argument('--public-license')
    args=parser.parse_args(argv);state=args.state_root.resolve()
    require(state.is_relative_to(ROOT/'var'),'state_must_be_inside_bundle_var')
    if args.prepare:
        if not all((args.pilot_image,args.public_source_url,args.public_license)):
            parser.error('--prepare requires --pilot-image, --public-source-url and --public-license')
        print(json.dumps({'state':'fresh_public_pilot_prepared_no_ML','setup':prepare(state,args.pilot_image,args.python,args.public_source_url,args.public_license)}));return
    if args.execute_pilot:
        result=execute_pilot(state,args.python)
        print(json.dumps({k:result[k] for k in ('state','elapsed_seconds','completed_CPU_jobs','native512_forward_calls','remaining_owned_processes')}));return
    app=application(state,args.python)
    if args.check_only:
        print(json.dumps({'state':'fresh_relocated_development_admission_ready','inference_started':False,'server_started':False,'factory_qualified':False}));return
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8000)

if __name__=='__main__':main()
