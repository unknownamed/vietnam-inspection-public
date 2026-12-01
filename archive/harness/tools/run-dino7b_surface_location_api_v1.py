"""Explicit Surface development API; no model/query runs during registration."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
SELF = 'tools/run-dino7b_surface_location_api_v1.py'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-freeze', required=True)
    parser.add_argument('--data-dir', required=True)
    parser.add_argument('--port', type=int, default=8797)
    parser.add_argument('--check-display-only', action='store_true')
    args = parser.parse_args()
    freeze = json.loads(Path(args.source_freeze).read_text(encoding='utf-8'))
    if freeze.get('review_state') != 'Root_reviewed_frozen':
        raise ValueError('Surface_Root_reviewed_freeze_required')
    own = next((p for p in freeze['source_pins'] if p['path'] == SELF), None)
    raw = Path(__file__).read_bytes()
    if own is None or len(raw) != own['bytes'] or hashlib.sha256(raw).hexdigest() != own['sha256']:
        raise ValueError('Surface_exact_launcher_source_pin_required')
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    sys.path.insert(0, str(ROOT))
    from mnc_harness.dino7b_surface_location_api_v1 import create_app
    app = create_app(Path(args.data_dir), source_freeze=Path(args.source_freeze))
    if args.check_display_only:
        print(json.dumps({'state': 'Surface_native9_API_registration_ready_no_query', 'server_started': False,
                          'new_model_forwards': 0, 'factory_qualified': False, 'default_product_replaced': False}))
        return
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=args.port, workers=1, access_log=False)


if __name__ == '__main__':
    main()
