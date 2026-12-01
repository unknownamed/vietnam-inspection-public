"""Fixed loopback named-ROI resident product; never preloads or queries at startup."""
from pathlib import Path
import argparse,ctypes,hashlib,json,os,sys
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--authority',required=True);p.add_argument('--authority-sha256',required=True)
    p.add_argument('--owner',required=True);p.add_argument('--port',required=True,type=int)
    a=p.parse_args()
    if a.port!=8901:raise ValueError('fixed_loopback_resident_multi_ROI_8901')
    source=Path(a.authority).resolve()
    if not source.is_relative_to(ROOT)or source.is_symlink()or source.is_junction()or source.stat().st_size>512*1024:
        raise ValueError('bounded_Root_authority')
    raw=source.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=a.authority_sha256:raise ValueError('Root_authority_SHA')
    r=json.loads(raw)
    names=set()
    for ref in r['source_pins']:
        f=Path(ref['path']);f=(f if f.is_absolute()else ROOT/f).resolve()
        if not f.is_relative_to(ROOT)or f.is_symlink()or f.is_junction()or not 0<f.stat().st_size<=16*1024**2:
            raise ValueError('bounded_registered_source')
        if str(f) in names:raise ValueError('duplicate_registered_source')
        names.add(str(f));v=f.read_bytes()
        if len(v)!=ref['bytes']or hashlib.sha256(v).hexdigest()!=ref['sha256']:raise ValueError('unchanged_registered_source')
    for name in ('mnc_harness/Surface_resident_multi_roi_v5.py', 'tools/run-Surface-resident-multi-roi-v6.py'):
        if str(ROOT/name)not in names:raise ValueError('registered_fixed_resident_ROI_sources_required')
    if os.name!='nt':raise ValueError('Windows_private_Job_only')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.GetCurrentProcess.restype=ctypes.c_void_p
    kernel.IsProcessInJob.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_int)]
    member=ctypes.c_int()
    if not kernel.IsProcessInJob(kernel.GetCurrentProcess(),None,ctypes.byref(member))or not member.value:
        raise ValueError('owned_API_private_Job_required')
    os.environ['CUDA_VISIBLE_DEVICES']='';sys.path.insert(0,str(ROOT))
    from mnc_harness.Surface_resident_multi_roi_v5 import create_app
    app=create_app(r['data_dir'],authority=source,authority_sha256=a.authority_sha256,owner=a.owner)
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8901,workers=1,access_log=False)
if __name__=='__main__':main()
