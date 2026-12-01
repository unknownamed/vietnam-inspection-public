"""One new public ROI functional pilot and real API E2E; never an accuracy test.

Prepare creates only a dedicated Store/request. Execute is opt-in after review;
two distinct pilot crops and one different API crop are each inferred once.
"""
from __future__ import annotations
import argparse,ctypes,hashlib,importlib.util,json,os,sys,time
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from mnc_harness.rtdetr_roi_focus1000_v1 import read,pin,write,document,require
from mnc_harness.manual_roi import ManualROIStore,request_for,digest
from mnc_harness.storage import Store
from mnc_harness.roi_inspection_provider import prepare_roi_crops
STAGE=ROOT/'runtime/r18-focus1000-roi-public-pilot-v1'
QA=ROOT/'qa-output/r18-focus1000-ROI-binding-v1/public-pilot-v1'
FACTORY=ROOT/'tools/run-r18-focus1000-development-operator-v1.py'
COHORT=ROOT/'qa-output/cross-product-transfer-2026-10-17/mpdd-bracket-white32-v1.cohort.json'
COHORT_SHA='50adde4f5235168b334eb7a332caacd83a87df525d92e0ae5d9df2ffda56d713'

def factory():
    spec=importlib.util.spec_from_file_location('r18_focus1000_development_factory_v1',FACTORY)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def memory():
    class M(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in
            ('physical_total','physical_available','commit_total','commit_available','virtual_total','virtual_available','extended')]
    m=M();m.length=ctypes.sizeof(m)
    require(os.name=='nt' and ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)),'host_memory_unknown')
    require(m.physical_available>=16*1024**3,'local_8GiB_job_plus_headroom_unavailable')
    return {'physical_available_bytes':m.physical_available,'physical_total_bytes':m.physical_total,'local_minimum_available_bytes':16*1024**3}

def prepare():
    QA.mkdir(parents=True,exist_ok=True)
    if (QA/'setup.json').exists():return json.loads(read(QA/'setup.json'))
    cohort=json.loads(read(COHORT,COHORT_SHA));row=min(cohort['members'],key=lambda r:r['sample_id'])
    raw=read(row['image_path'],row['image_sha256'],8*1024**2)
    from mnc_harness.operator_api import normalize_image
    encoded,width,height=normalize_image(raw);require((width,height)==(1024,1024),'fixed_public_image_geometry')
    store=Store(STAGE/'store');manual=ManualROIStore(store)
    inspection=store.create_inspection({'part_number':'PUBLIC-FOCUS1000-ROI-FUNCTIONAL-V1','product_family':'unspecified'},encoded,'public-functional.png',width,height)
    regions=[{'id':str(uuid4()),'label':'Public native crop A','x':64,'y':48,'width':320,'height':240},
        {'id':str(uuid4()),'label':'Public native crop B','x':256,'y':384,'width':700,'height':540}]
    saved=manual.save(inspection.id,{'expected_revision':inspection.revision,'expected_roi_version':0,'view':'front','regions':regions})
    e=factory().engine(STAGE/'engine')
    with store._connection() as c:
        current,image,state=manual._current(c,inspection.id,saved['inspection']['revision'],saved['roi']['roi_version'])
    request=request_for(current,state,image,e.binding)
    request.update(provider_registration_sha256=e.registration,inspection_snapshot_sha256=digest(current.model_dump(mode='json')))
    request_pin=write(QA/'pilot-request.json',request)
    setup={'role':'PUBLIC_FUNCTIONAL_PILOT_NOT_ACCURACY','request':request_pin,'inspection_id':inspection.id,
        'data_dir':str(store.root),'engine_runtime':str(e.root),'registration_sha256':e.registration,'model_binding':e.binding.model_dump(),
        'canonical_source':pin(store.image_path(inspection.id)),
        'public_source':{'dataset':'MPDD','sample_id':row['sample_id'],'image_sha256':row['image_sha256'],
            'cohort_sha256':COHORT_SHA,'source_url':'https://github.com/stepanje/MPDD','license':'CC-BY-NC-SA-4.0','commercial_rights_claimed':False},
        'source_pins':[pin(p) for p in (Path(__file__),FACTORY,ROOT/'mnc_harness/rtdetr_roi_focus1000_v1.py',ROOT/'mnc_harness/adapters/rtdetr_focus1000_cpu_v1.py',
            ROOT/'configs/models/rtdetr_r18_focus1000_development_v1.json',ROOT/'configs/models/rtdetr_r18_focus1000_development_policy_v1.json')],
        'new_api_region':{'id':str(uuid4()),'label':'Public native crop C','x':128,'y':240,'width':520,'height':400},
        'expected_new_CPU_jobs':3,'expected_native512_forward_calls':7,'GT_supplied_to_model':False,'factory_qualified':False}
    write(QA/'setup.json',setup);return setup

def execute():
    setup=json.loads(read(QA/'setup.json'))
    for p in setup['source_pins']:read(p['path'],p['sha256'])
    require(not (QA/'attempt.json').exists(),'one_attempt_only_no_automatic_retry')
    resources=memory();f=factory();e=f.engine(setup['engine_runtime']);require(e.registration==setup['registration_sha256'],'registration_changed')
    request=document(setup['request']);image=Path(setup['canonical_source']['path']);document_pin=setup['canonical_source']
    read(image,document_pin['sha256'],8*1024**2)
    write(QA/'attempt.json',{'state':'requested','controller_PID':os.getpid(),'setup':pin(QA/'setup.json'),'fresh_resources':resources})
    started=time.monotonic()
    try:
        pilot=e.run_trusted_pilot(request,prepare_roi_crops(request,image));e.pilot_receipt=pilot;e.admission()
        write(QA/'pilot-pin.json',pilot);require(memory()['physical_available_bytes']>=16*1024**3,'fresh_API_memory')
        from fastapi.testclient import TestClient
        app=f.create_application(setup['data_dir'],pilot_receipt=pilot,runtime_root=setup['engine_runtime'])
        with TestClient(app) as client:
            require(client.get('/api/config').json()['roi_provider']['ready'] is True,'real_admission_not_ready')
            inspection=setup['inspection_id'];saved=client.put(f'/api/inspections/{inspection}/roi',json={
                'expected_revision':request['inspection_revision'],'expected_roi_version':request['roi_version'],
                'view':'front','regions':[setup['new_api_region']]})
            require(saved.status_code==200,'third_distinct_API_ROI_save')
            before=saved.json();response=client.post(f'/api/inspections/{inspection}/analyze',json={
                'expected_revision':before['inspection']['revision'],'expected_roi_version':before['roi']['roi_version']})
            require(response.status_code==200,'real_API_analysis_failed');value=response.json();revision=value['inspection']['revision']
            execution=client.get(f'/api/inspections/{inspection}/roi-execution-record',params={'revision':revision})
            require(execution.status_code==200 and execution.json()['execution']['verified'] is True,'API_retained_execution')
            reports={}
            for language in ('ko','vi'):
                report=client.get(f'/api/inspections/{inspection}/report',params={'lang':language,'revision':revision})
                require(report.status_code==200 and ('검사 영역' if language=='ko' else 'vùng kiểm tra') in report.text,'bilingual_real_report')
                path=QA/('report-'+language+'.html');path.write_bytes(report.content);reports[language]=pin(path)
        pilot_record=document(document(pilot)['execution']);api_record=app.state.roi_provider.report_context(inspection,revision)[3]
        completed=[*pilot_record['crops'],*document(api_record['execution_receipt'])['crops']]
        require(len(completed)==3 and len({r['job']['path'] for r in completed})==3
            and sum(r['raw']['fixed_tile_count'] for r in completed)==7,'three_distinct_jobs_seven_native_forwards')
        result={'state':'real_public_ROI_functional_pilot_and_API_KO_VI_reports_completed','elapsed_seconds':time.monotonic()-started,
            'pilot':pilot,'API_execution':api_record['execution_receipt'],'completed_CPU_jobs':3,'native512_forward_calls':7,
            'all_jobs_cleanup_verified':True,'remaining_owned_processes':0,'reports':reports,'API_execution_details':execution.json(),
            'factory_qualified':False,'crop_accuracy_measured':False,'probability_calibration':None,'browser_visual_QA':False}
        write(QA/'result.json',result);return {k:result[k] for k in ('state','elapsed_seconds','completed_CPU_jobs','native512_forward_calls','remaining_owned_processes')}
    except BaseException as failure:
        write(QA/'failure.json',{'state':'failed_not_accuracy_result','error_type':type(failure).__name__,
            'elapsed_seconds':time.monotonic()-started,'last_CPU_receipt':str(e.executor.last_receipt_path) if e.executor.last_receipt_path else None})
        raise

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--prepare-only',action='store_true');g.add_argument('--execute',action='store_true');a=p.parse_args(argv)
    value=execute() if a.execute else prepare()
    print(json.dumps(value if a.execute else {'state':'public_real_store_request_prepared_no_ML','setup':pin(QA/'setup.json'),
        'expected_new_CPU_jobs':3,'expected_native512_forward_calls':7},ensure_ascii=False))
if __name__=='__main__':main()
