"""Surface cached whole-image multi-region mapping; no new inference."""
from pathlib import Path
import argparse
import ctypes
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
SELF = 'tools/run-Surface-multi-roi-product-v1.py'
FACTORY = 'mnc_harness/Surface_multi_roi_submission_v1.py'
READER = 'mnc_harness/product_submission_factory_v4.py'
READER_SHA = '97cef72ebe83470f1c9edd8f5d76797478f45db82890368214913d01c290cdf7'


def bootstrap(path, digest, scope):
    """Stdlib bootstrap before importing any new factory or installer."""
    def read(ref):
        if type(ref) is not dict or set(ref) != {'path', 'sha256', 'bytes'}:
            raise ValueError('operator_UI_exact_three_pin')
        p = Path(ref['path']);p = p if p.is_absolute() else ROOT/p
        if '..' in p.parts or not p.resolve().is_relative_to(ROOT):
            raise ValueError('operator_UI_private_project_path')
        for part in (p, *p.parents):
            if part == ROOT.parent:
                break
            if part.is_symlink() or part.is_junction():
                raise ValueError('operator_UI_no_linked_source')
        if type(ref['bytes']) is not int or not 0 < ref['bytes'] <= 8*1024*1024:
            raise ValueError('operator_UI_bounded_source')
        raw = p.read_bytes()
        if len(raw) != ref['bytes'] or hashlib.sha256(raw).hexdigest() != ref['sha256']:
            raise ValueError('operator_UI_bootstrap_pin_changed')
        return raw
    path = Path(path);path = path if path.is_absolute() else ROOT/path
    raw = read({'path': str(path), 'sha256': digest, 'bytes': path.stat().st_size})
    data = json.loads(raw)
    if data.get('review_state') != 'Root_reviewed_product_submission_composition_v1' or data.get('scope') != scope:
        raise ValueError('operator_UI_Root_original_scope')
    operator = json.loads(read(data['operator_multi_roi_registration']))
    if operator.get('review_state') != 'Root_reviewed_Surface_multi_ROI_cached_mapping_v1' or operator.get('scope') != scope:
        raise ValueError('operator_UI_Root_scope')
    for name, refs in ((SELF, operator['bridge_source_pins']), (FACTORY, operator['bridge_source_pins']),
                       (READER, data['source_pins'])):
        rows = [r for r in refs if r['path'] == name]
        if len(rows) != 1:
            raise ValueError('operator_UI_bootstrap_source_required')
        if name == READER and rows[0]['sha256'] != READER_SHA:
            raise ValueError('operator_UI_preserved_exact_reader')
        read(rows[0])
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope', required=True, choices=('surface-native9',))
    for name in ('base-freeze', 'supplement', 'supplement-sha256', 'data-dir', 'session-id'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--port', type=int, required=True)
    parser.add_argument('--check-display-only', action='store_true')
    args = parser.parse_args()
    if args.port != 8898:
        raise ValueError('operator_UI_valid_loopback_port')
    supplement = bootstrap(args.supplement, args.supplement_sha256, args.scope)
    if os.name != 'nt':
        raise ValueError('operator_UI_Windows_owned_Job_required')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.IsProcessInJob.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int))
    assigned = ctypes.c_int()
    if not kernel.IsProcessInJob(kernel.GetCurrentProcess(), None, ctypes.byref(assigned)) or not assigned.value:
        raise ValueError('operator_UI_launch_through_owned_Job')
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    sys.path.insert(0, str(ROOT))
    from mnc_harness.Surface_multi_roi_submission_v1 import create_app
    app = create_app(Path(args.data_dir), scope=args.scope, base_freeze=Path(args.base_freeze),
                     supplement=supplement, supplement_sha256=args.supplement_sha256,
                     session_id=args.session_id)
    if args.check_display_only:
        app.app.state.multi_roi_verify()
        print(json.dumps({'state': 'multi_ROI_cached_registered_no_server_or_query', 'scope': args.scope,
                          'drain_path': app.control, 'server_started': False,
                          'new_model_forwards': 0, 'operator_multi_roi_registration': app.app.state.multi_roi_registration,
                          'cancellation_enabled': app.app.state.submission_cancellation_enabled,
                          'default_product_replaced': False}))
        return
    import uvicorn
    try:
        uvicorn.run(app, host='127.0.0.1', port=args.port, workers=1, access_log=False)
    finally:
        app.app.state.multi_roi_verify()


if __name__ == '__main__':
    main()
