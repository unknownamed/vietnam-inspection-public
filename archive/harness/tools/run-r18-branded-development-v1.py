"""Optional branded entry to the existing qualified R18 development app.

No model, frozen app source, stored result or report is modified in place.
Reports are decorated only when newly served through this presentation layer.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'tools/run-r18-focus1000-qualified-development-v1.py'


def application():
    sys.path.insert(0, str(ROOT))
    spec = importlib.util.spec_from_file_location('_original_r18_development_branding_v1', BASE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # The original entry verifies its own frozen source/admission unchanged.
    app = module.application()
    from mnc_harness.company_branding_v1 import install_company_branding
    return install_company_branding(app)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-branding-only', action='store_true')
    mode.add_argument('--serve', action='store_true')
    args = parser.parse_args()
    if args.check_branding_only:
        sys.path.insert(0, str(ROOT))
        from mnc_harness.company_branding_v1 import LOGO, LOGO_SHA256, brand_html
        assert hashlib.sha256(LOGO.read_bytes()).hexdigest() == LOGO_SHA256
        sample = '<html><head></head><body><span class="brand-name">M&amp;C</span></body></html>'
        assert 'mnc-company-logo' in brand_html(sample)
        print(json.dumps({'state': 'branding_assets_checked', 'model_started': False,
                          'server_started': False, 'existing_application_revalidated': False}))
        return
    import uvicorn
    uvicorn.run(application(), host='127.0.0.1', port=8000)


if __name__ == '__main__':
    main()
