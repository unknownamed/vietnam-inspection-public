"""Explicit API14 assessment-binding page; importing or checking runs no model."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
SELF = 'tools/run-casting-head512-image-api-v14.py'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-freeze', required=True)
    parser.add_argument('--data-dir', required=True)
    parser.add_argument('--port', type=int, default=8795)
    parser.add_argument('--check-display-only', action='store_true')
    args = parser.parse_args()
    freeze = json.loads(Path(args.source_freeze).read_text(encoding='utf-8'))
    if freeze.get('review_state') != 'Root_reviewed_frozen':
        raise ValueError('API14_Root_reviewed_freeze_required')
    pins = {row['path']: row for row in freeze['source_pins']}
    raw = Path(__file__).read_bytes()
    own = pins.get(SELF)
    if own is None or len(raw) != own['bytes'] or hashlib.sha256(raw).hexdigest() != own['sha256']:
        raise ValueError('API14_exact_launcher_pin_required')
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    sys.path.insert(0, str(ROOT))
    from mnc_harness.casting_head512_image_api_v14 import create_app
    app = create_app(Path(args.data_dir), source_freeze=Path(args.source_freeze))
    if args.check_display_only:
        print(json.dumps({'state': 'API14_real_engine_registration_and_display_routes_ready_no_query',
                          'new_model_forwards': 0, 'server_started': False,
                          'default_product_replaced': False}))
        return
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=args.port, workers=1, access_log=False)


if __name__ == '__main__':
    main()
