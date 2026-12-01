"""Explicit Root-owned product composition. Check creates the existing app, never a query/server."""
from pathlib import Path
import argparse
import ctypes
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
SELF = 'tools/run-casting-submission-product-v1.py'
FACTORY = 'mnc_harness/product_casting_submission_factory_v1.py'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope', required=True, choices=('casting-api14',))
    for name in ('base-freeze', 'supplement', 'supplement-sha256', 'data-dir', 'session-id'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--port', type=int, required=True)
    parser.add_argument('--check-display-only', action='store_true')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        raise ValueError('Submission_valid_loopback_port')
    # Bootstrap authority before importing any new composition or existing API code.
    supplement = Path(args.supplement)
    if not supplement.is_absolute():
        supplement = ROOT / supplement
    if not supplement.resolve().is_relative_to(ROOT) or supplement.stat().st_size > 8 * 1024 * 1024:
        raise ValueError('Submission_bounded_private_supplement')
    raw = supplement.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.supplement_sha256:
        raise ValueError('Submission_exact_supplement_SHA')
    extra = json.loads(raw)
    if (extra.get('review_state') != 'Root_reviewed_product_submission_composition_v1'
            or extra.get('scope') != args.scope):
        raise ValueError('Submission_Root_scope_review')
    refs = extra['source_pins']
    for name in (SELF, FACTORY, 'mnc_harness/product_submission_factory_v4.py'):
        rows = [r for r in refs if r['path'] == name]
        if len(rows) != 1:
            raise ValueError('Submission_exact_bootstrap_source')
        body = (ROOT / name).read_bytes()
        if len(body) != rows[0]['bytes'] or hashlib.sha256(body).hexdigest() != rows[0]['sha256']:
            raise ValueError('Submission_bootstrap_source_changed')
    if os.name != 'nt':
        raise ValueError('Submission_Windows_owned_Job_required')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.IsProcessInJob.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int))
    assigned = ctypes.c_int()
    if not kernel.IsProcessInJob(kernel.GetCurrentProcess(), None, ctypes.byref(assigned)) or not assigned.value:
        raise ValueError('Submission_launch_through_Root_owned_Job')
    # Containment only; the Root wrapper verifies exact private Job ownership and shutdown.
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    sys.path.insert(0, str(ROOT))
    from mnc_harness.product_casting_submission_factory_v1 import create_app
    app = create_app(Path(args.data_dir), scope=args.scope, base_freeze=Path(args.base_freeze),
                     supplement=supplement, supplement_sha256=args.supplement_sha256, session_id=args.session_id)
    if args.check_display_only:
        print(json.dumps({'state': 'submission_registered_display_only_no_query', 'scope': args.scope,
                          'server_started': False, 'existing_store_opened': True, 'new_model_forwards': 0,
                          'cancellation_enabled': app.app.state.submission_cancellation_enabled,
                          'drain_path': app.control, 'factory_qualified': False,
                          'default_product_replaced': False}))
        return
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=args.port, workers=1, access_log=False)


if __name__ == '__main__':
    main()
