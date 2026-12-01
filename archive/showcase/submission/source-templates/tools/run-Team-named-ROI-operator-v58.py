# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""Fixed local named-ROI Team delegate candidate. No model/preload/query on startup."""
from pathlib import Path
import argparse,ctypes,hashlib,json,os,sys,time
ROOT=Path(__file__).resolve().parents[1]
SELF='tools/run-Team-named-ROI-operator-v58.py'
CONTRACT='mnc_harness/team_amf_anmf_contract_v4.py'
CONTRACT_SHA='3cb5f5da10b3fe26226c063b67151f154fbb3de5d9e209a7a8da7e22a9f033af'
ORIGINAL='<HOST_PRIVATE_METADATA>'

def bootstrap(filename,sha):
    def read(ref):
        if type(ref)is not dict or set(ref)!={'path','sha256','bytes'}:raise ValueError('Team_named_ROI_exact_3pin')
        p=Path(ref['path']);p=p if p.is_absolute()else ROOT/p
        if '..'in p.parts or not p.resolve().is_relative_to(ROOT):raise ValueError('Team_named_ROI_project_path')
        if any(x.is_symlink()or x.is_junction()for x in(p,*p.parents)if x!=ROOT.parent):raise ValueError('Team_named_ROI_no_alias')
        if type(ref['bytes'])is not int or not 0<ref['bytes']<=8*1024**2:raise ValueError('Team_named_ROI_bounded')
        raw=p.read_bytes()
        if len(raw)!=ref['bytes']or hashlib.sha256(raw).hexdigest()!=ref['sha256']:raise ValueError('Team_named_ROI_source_changed')
        return raw
    p=Path(filename);p=p if p.is_absolute()else ROOT/p
    ref={'path':str(p.resolve()),'sha256':sha,'bytes':p.stat().st_size};data=json.loads(read(ref))
    if data.get('review_state')!='Root_reviewed_Team_named_ROI_local_typed_delegate_v12':raise ValueError('Team_named_ROI_Root_review_required')
    original=data['Team_registration'];raw=read(original);old=json.loads(raw)
    original_path=Path(original['path']);original_path=original_path if original_path.is_absolute()else ROOT/original_path
    if original_path.resolve()!=ROOT/ORIGINAL:raise ValueError('Team_named_ROI_fixed_Team15_registration')
    for key,name in(('original_api_source','team_amf_anmf_api_v15.py'),('original_engine_source','team_amf_anmf_engine_v15.py')):
        expected=data[key];read(expected)
        members=[r for r in old['source_pins']if (Path(r['path'])if Path(r['path']).is_absolute()else ROOT/r['path']).resolve()==ROOT/'mnc_harness'/name]
        if len(members)!=1 or members[0]!=expected:raise ValueError('Team_named_ROI_exact_Team15_API_engine')
    core={'mnc_harness/Team_named_ROI_local_delegate_v13.py','mnc_harness/Team_named_ROI_local_factory_v23.py'}
    declared={str(Path(row['path'])if Path(row['path']).is_absolute()else ROOT/row['path'])for row in data['source_pins']}
    if not {str(ROOT/name)for name in core}<=declared:raise ValueError('Team_named_ROI_registered_same_phase_core_required')
    rows=data['source_pins']+old['source_pins']
    contract=[r for r in old['source_pins']if (Path(r['path'])if Path(r['path']).is_absolute()else ROOT/r['path']).resolve()==ROOT/CONTRACT]
    if len(contract)!=1 or contract[0]['sha256']!=CONTRACT_SHA:raise ValueError('Team_named_ROI_original_reader')
    for r in rows:read(r)
    return ref


def product_factory(authority):
    from types import ModuleType
    from mnc_harness.team_amf_anmf_contract_v4 import read
    name='mnc_harness/Team_named_ROI_operator_factory_v58.py'
    rows=[r for r in authority.rows if(Path(r['path'])if Path(r['path']).is_absolute()else ROOT/r['path']).resolve()==ROOT/name]
    if len(rows)!=1:raise ValueError('Codex_exact_new_factory_source')
    data=read(rows[0]);module=ModuleType('_Team46_checked_factory');module.__file__=str(ROOT/name);module.__package__='mnc_harness'
    exec(compile(data,module.__file__,'exec',dont_inherit=True),module.__dict__)
    return module


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--registration',required=True);p.add_argument('--sha256',required=True)
    p.add_argument('--owner',required=True);p.add_argument('--port',type=int,default=8908)
    m=p.add_mutually_exclusive_group(required=True);m.add_argument('--check',action='store_true');m.add_argument('--launch',action='store_true')
    a=p.parse_args();ref=bootstrap(a.registration,a.sha256)
    if a.port!=8908:raise ValueError('Team_named_ROI_fixed_loopback8908')
    os.environ['CUDA_VISIBLE_DEVICES']='';sys.path.insert(0,str(ROOT))
    from mnc_harness.Team_named_ROI_local_delegate_v13 import Authority
    authority=Authority(ref)
    if authority.data['owner_session_id']!=a.owner:raise ValueError('Team_named_ROI_same_API_owner')
    factory=product_factory(authority)
    factory.summary_authority(ref,a.owner)
    if a.check:print(json.dumps({'state':'metadata_only_source_candidate_no_HTTP_model','port':8908,'startup_query_count':0,'model_load_count':0}));return
    if os.name!='nt':raise ValueError('Team_named_ROI_private_Windows_Job_required')
    k=ctypes.WinDLL('kernel32',use_last_error=True);k.GetCurrentProcess.restype=ctypes.c_void_p
    k.IsProcessInJob.argtypes=(ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_int));v=ctypes.c_int()
    if not bool(k.IsProcessInJob(k.GetCurrentProcess(),None,ctypes.byref(v)))or not v.value:raise ValueError('Team_named_ROI_owned_CPU_Job_required')
    app=factory.create_app(registration=ref,owner=a.owner)
    import uvicorn
    try:uvicorn.run(app,host='127.0.0.1',port=8908,workers=1,access_log=False)
    finally:
        # Never kill/retire the borrowed model merely because this API is closing.
        # Active exact request must reach its real original closure; no wall deadline.
        while not(app.controller.drain()['query_controller_idle']and app.cached.original.controller_state()['query_controller_idle']):time.sleep(.25)
        app.verify()
if __name__=='__main__':main()
