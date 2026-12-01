"""Explicit reviewed AMF/ANMF product only. Run under an owned Windows Job."""
from pathlib import Path
import argparse,ctypes,hashlib,json,os,sys
ROOT=Path(__file__).resolve().parents[1]
SELF='tools/run-team-amf-anmf-product-v15.py'

def bootstrap(reference,expected):
    p=Path(reference);p=p if p.is_absolute() else ROOT/p
    if not p.resolve().is_relative_to(ROOT) or p.is_symlink() or not 0<p.stat().st_size<=8*1024**2:raise ValueError('team_registered_private_document')
    raw=p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('team_registration_SHA')
    d=json.loads(raw)
    if d.get('review_state')!='Root_reviewed_team_AMF_ANMF_warm_service_v3' or d.get('purpose')!='warm_team_AMF_ANMF_registered_capture_service_v3':raise ValueError('team_Root_functional_review')
    required={SELF,'mnc_harness/team_amf_anmf_api_v15.py','mnc_harness/team_amf_anmf_contract_v4.py','mnc_harness/team_amf_anmf_contract_v3.py','mnc_harness/team_amf_anmf_runner_v12.py','mnc_harness/team_component_type_feature_v1.py','mnc_harness/team_numeric_type_head_v1.py','mnc_harness/team_amf_anmf_engine_v15.py','mnc_harness/team_amf_anmf_runner_v15.py','mnc_harness/windows_nvml_snapshot_v1.py','mnc_harness/team_amf_anmf_held_source_v1.py','mnc_harness/team_amf_anmf_session_v3.py','mnc_harness/team_amf_anmf_report_v1.py','tools/team-amf-anmf-warm-worker-v8.py','runtime/environments/patchcore-cuda-cp312-v1/pyvenv.cfg'}
    found=set()
    for ref in d['source_pins']:
        source=Path(ref['path']);source=source if source.is_absolute() else ROOT/source
        if not source.resolve().is_relative_to(ROOT) or source.is_symlink() or source.is_junction() or not 0<ref['bytes']<=8*1024**2:raise ValueError('team_source_path')
        b=source.read_bytes()
        if len(b)!=ref['bytes'] or hashlib.sha256(b).hexdigest()!=ref['sha256']:raise ValueError('team_source_pin')
        found.add(source.resolve().relative_to(ROOT).as_posix())
    if not required<=found:raise ValueError('team_exact_fixed_entry_graph')
    return {'path':str(p.resolve()),'sha256':expected,'bytes':len(raw)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--registration',required=True);p.add_argument('--registration-sha256',required=True);p.add_argument('--data-dir',required=True);p.add_argument('--session-id',required=True);p.add_argument('--port',required=True,type=int);mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--check',action='store_true');mode.add_argument('--launch',action='store_true');a=p.parse_args()
    ref=bootstrap(a.registration,a.registration_sha256);os.environ['CUDA_VISIBLE_DEVICES']='';sys.path.insert(0,str(ROOT))
    from mnc_harness.team_amf_anmf_contract_v4 import Registration,path,require
    from mnc_harness.team_amf_anmf_runner_v15 import validate_typed_runtime
    reg=Registration(ref);validate_typed_runtime(reg.data,ROOT);require(a.port==8904,'component_service_loopback8904')
    from uuid import UUID
    target=path(a.data_dir);require(target.parent==ROOT/'runtime/team-AMF-ANMF-public-demo-v3' and str(UUID(target.name))==target.name and str(UUID(a.session_id))==a.session_id,'independent_service_store_and_owner_UUID')
    if a.check:
        print(json.dumps({'state':'team_metadata_registration_checked_no_store_server_model','products':['AMF','ANMF'],'server_started':False,'model_forwards':0,'scope':'fixed_wholeframe_image_semantic_and_separate_internal_component_candidates'}));return
    require(os.name=='nt','Windows_owned_session');k=ctypes.WinDLL('kernel32',use_last_error=True);k.GetCurrentProcess.restype=ctypes.c_void_p;k.IsProcessInJob.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_int)];member=ctypes.c_int();require(bool(k.IsProcessInJob(k.GetCurrentProcess(),None,ctypes.byref(member))) and bool(member.value),'launch_through_private_owned_runner')
    require(not (ROOT/'runtime/product-query-cancel-v1/active-query.json').exists(),'unresolved_common_query_claim')
    from mnc_harness.team_amf_anmf_api_v15 import create_app
    app=create_app(a.data_dir,registration=ref,session_id=a.session_id)
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=a.port,log_level='warning',access_log=False)

if __name__=='__main__':main()
