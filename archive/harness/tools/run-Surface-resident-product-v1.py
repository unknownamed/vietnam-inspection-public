"""Fixed loopback Surface original7B resident source slice; no automatic preload/query."""
from pathlib import Path
import argparse,ctypes,hashlib,json,os,sys
ROOT=Path(__file__).resolve().parents[1]
SELF='tools/run-Surface-resident-product-v1.py';FACTORY='mnc_harness/Surface_resident_factory_v1.py'

def main():
    p=argparse.ArgumentParser();p.add_argument('--authority',required=True);p.add_argument('--authority-sha256',required=True);p.add_argument('--owner',required=True);p.add_argument('--port',required=True,type=int);p.add_argument('--check-display-only',action='store_true');a=p.parse_args()
    if a.port!=8901:raise ValueError('fixed_loopback_Surface_resident_8901')
    source=Path(a.authority).resolve()
    if not source.is_relative_to(ROOT)or source.is_symlink()or source.is_junction()or source.stat().st_size>512*1024:raise ValueError('bounded_Root_authority')
    raw=source.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=a.authority_sha256:raise ValueError('Root_authority_SHA')
    r=json.loads(raw);pins={str((ROOT/x['path']).resolve()):x for x in r['source_pins']}
    # Exact registered stdlib bootstrap before importing any new product code.
    for name in ('mnc_harness/Surface_resident_contract_v1.py', 'mnc_harness/Surface_resident_protocol_v1.py', 'mnc_harness/Surface_resident_guard_v1.py', 'mnc_harness/Surface_resident_parent_v1.py', 'mnc_harness/Surface_resident_verifier_v1.py', 'mnc_harness/Surface_resident_engine_v1.py', 'mnc_harness/Surface_resident_controller_v1.py', 'mnc_harness/Surface_resident_factory_v1.py', 'qa-output/Surface-original7B-resident-product-v1/Surface-resident-worker-v1.py', 'tools/run-Surface-resident-product-v1.py'):
        f=(ROOT/name).resolve();ref=pins[str(f)]
        if not f.is_relative_to(ROOT)or f.is_symlink()or f.is_junction():raise ValueError('fixed_registered_resident_source_path')
        v=f.read_bytes()
        if len(v)!=ref['bytes']or hashlib.sha256(v).hexdigest()!=ref['sha256']:raise ValueError('fixed_registered_resident_source')
    # Preserve all reused original import/recipe inputs before importing the old factory.
    for ref in r['source_pins']:
        f=Path(ref['path']);f=(f if f.is_absolute()else ROOT/f).resolve()
        if not f.is_relative_to(ROOT)or f.is_symlink()or f.is_junction()or not 0<f.stat().st_size<=16*1024**2:raise ValueError('bounded_registered_source')
        v=f.read_bytes()
        if len(v)!=ref['bytes']or hashlib.sha256(v).hexdigest()!=ref['sha256']:raise ValueError('unchanged_registered_source')
    if os.name!='nt':raise ValueError('Windows_private_Job_only')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.GetCurrentProcess.restype=ctypes.c_void_p;kernel.IsProcessInJob.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_int)]
    member=ctypes.c_int()
    if not kernel.IsProcessInJob(kernel.GetCurrentProcess(),None,ctypes.byref(member))or not member.value:raise ValueError('owned_API_private_Job_required')
    os.environ['CUDA_VISIBLE_DEVICES']='';sys.path.insert(0,str(ROOT))
    from mnc_harness.Surface_resident_factory_v1 import create_app
    app=create_app(r['data_dir'],authority=source,authority_sha256=a.authority_sha256,owner=a.owner)
    if a.check_display_only:
        print(json.dumps({'state':'Surface_resident_metadata_registered_no_model_or_server','automatic_preload':False,'new_forwards':0,'port':8901}));return
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8901,workers=1,access_log=False)
if __name__=='__main__':main()
