"""CPU-only Team cached semantic/ROI view; no warm preload, query, attach or retirement."""
from pathlib import Path
import argparse, ctypes, hashlib, json, os, sys

ROOT = Path(__file__).resolve().parents[1]
SELF = 'tools/run-Team-warm-multi-roi-product-v1.py'
FACTORY = 'mnc_harness/Team_multi_roi_submission_v1.py'
ORIGINAL = 'qa-output/product-release-actual-v1/Root-Team-warm-service-registration-v7.json'
ORIGINAL_SHA = '63ac50377536019ca0ae755e278d7e391fd8a303c0fcae0c3e77ade7f68fec99'
CONTRACT = 'mnc_harness/team_amf_anmf_contract_v3.py'
CONTRACT_SHA = '599894ffe6e824bf4bf6dd0c46a4dad146a28351ba5908c4752237e7f8ff5b74'


def bootstrap(filename, expected):
    def read(ref):
        if type(ref) is not dict or set(ref) != {'path', 'sha256', 'bytes'}:
            raise ValueError('Team_cached_exact_three_pin')
        p = Path(ref['path']); p = p if p.is_absolute() else ROOT/p
        if '..' in p.parts or not p.resolve().is_relative_to(ROOT): raise ValueError('Team_cached_project_path')
        for q in (p, *p.parents):
            if q == ROOT.parent: break
            if q.is_symlink() or q.is_junction(): raise ValueError('Team_cached_no_aliased_source')
        if type(ref['bytes']) is not int or not 0 < ref['bytes'] <= 8*1024**2:
            raise ValueError('Team_cached_bounded_source')
        b = p.read_bytes()
        if len(b) != ref['bytes'] or hashlib.sha256(b).hexdigest() != ref['sha256']:
            raise ValueError('Team_cached_source_pin_changed')
        return b
    p = Path(filename); p = p if p.is_absolute() else ROOT/p
    ref = {'path': str(p.resolve()), 'sha256': expected, 'bytes': p.stat().st_size}
    raw = read(ref); data = json.loads(raw)
    if data.get('review_state') != 'Root_reviewed_Team_warm_multi_ROI_cached_v1' or data.get('scope') != 'team-amf-anmf':
        raise ValueError('Team_cached_Root_review_required')
    original = data['source_registration']
    if (Path(original['path']).resolve() != ROOT/ORIGINAL or original['sha256'] != ORIGINAL_SHA
            or original['bytes'] != 37067): raise ValueError('Team_cached_exact_original_registration')
    d = json.loads(read(original)); rows = data['source_pins']+data['bridge_source_pins']
    for name in (SELF, FACTORY):
        if len([r for r in rows if r['path'] == name]) != 1: raise ValueError('Team_cached_entry_pin_required')
    source = [r for r in d['source_pins'] if Path(r['path']).resolve() == ROOT/CONTRACT]
    if len(source) != 1 or source[0]['sha256'] != CONTRACT_SHA: raise ValueError('Team_cached_original_reader')
    for row in rows+d['source_pins']: read(row)
    return ref


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--operator-registration', required=True); p.add_argument('--sha256', required=True)
    p.add_argument('--session-id', required=True); p.add_argument('--port', required=True, type=int)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check', action='store_true'); modes.add_argument('--launch', action='store_true')
    a = p.parse_args(); ref = bootstrap(a.operator_registration, a.sha256)
    if a.port != 8900: raise ValueError('Team_cached_fixed_loopback8900')
    os.environ['CUDA_VISIBLE_DEVICES'] = ''; sys.path.insert(0, str(ROOT))
    from mnc_harness.Team_multi_roi_submission_v1 import CachedAuthority, create_app
    authority = CachedAuthority(ref)
    if a.check:
        print(json.dumps({'state':'Team_cached_metadata_only_no_app_model_server', 'new_model_calls':0,
                          'source_registration':authority.original_ref,'port':8900})); return
    if os.name != 'nt': raise ValueError('Team_cached_Windows_private_Job_required')
    k = ctypes.WinDLL('kernel32', use_last_error=True); k.GetCurrentProcess.restype = ctypes.c_void_p
    k.IsProcessInJob.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int))
    member = ctypes.c_int()
    if not bool(k.IsProcessInJob(k.GetCurrentProcess(), None, ctypes.byref(member))) or not bool(member.value):
        raise ValueError('Team_cached_launch_through_owned_Job')
    app = create_app(registration=ref, session_id=a.session_id)
    import uvicorn
    try: uvicorn.run(app, host='127.0.0.1', port=8900, workers=1, access_log=False)
    finally: app.verify()


if __name__ == '__main__': main()
