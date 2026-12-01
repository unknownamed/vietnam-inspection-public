"""Explicit separate Thread development app. Check mode performs no query."""
from pathlib import Path
import argparse
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-freeze', required=True)
    parser.add_argument('--data-dir', required=True)
    parser.add_argument('--port', type=int, default=8795)
    parser.add_argument('--check-display-only', action='store_true')
    args = parser.parse_args()
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    sys.path.insert(0, str(ROOT))
    from mnc_harness.thread_type_api_v1 import create_app, source_verifier
    source_verifier(args.source_freeze)()
    from mnc_harness.thread_context25_type_engine_v1 import ThreadContext25TypeEngine
    engine = ThreadContext25TypeEngine(data_dir=Path(args.data_dir), source_freeze=Path(args.source_freeze))
    app = create_app(Path(args.data_dir), engine=engine, source_freeze=Path(args.source_freeze))
    if args.check_display_only:
        print(json.dumps({'state': 'Thread_conditional_type_real_engine_registered_no_query',
                          'server_started': False, 'new_model_forwards': 0,
                          'existing_product_replaced': False}))
        return
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=args.port, workers=1, access_log=False)


if __name__ == '__main__':
    main()
