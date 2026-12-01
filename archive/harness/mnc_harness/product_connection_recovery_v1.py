"""Append connection feedback to the two frozen manual-ROI product scripts."""
from pathlib import Path
import hashlib
import inspect

from fastapi.responses import Response

ROOT = Path(__file__).resolve().parents[1]
SELF = 'mnc_harness/product_connection_recovery_v1.py'
SCRIPT = 'mnc_harness/roi_inspection_static/product-connection-recovery-v1.js'
SUPPORTED = {'/casting-head512-image-ui-v14.js', '/surface-location-ui-v1.js'}


def install_connection_recovery(app, *, script_path, source_pins):
    """Root composes this into a new factory; no server, store or model is started."""
    if script_path not in SUPPORTED:
        raise ValueError('connection_recovery_supported_script_required')
    pins = {row['path']: row for row in source_pins}
    if set(pins) != {SELF, SCRIPT} or len(source_pins) != 2:
        raise ValueError('connection_recovery_exact_two_source_pins')

    def validate():
        for name, row in pins.items():
            body = (ROOT / name).read_bytes()
            if len(body) != row['bytes'] or hashlib.sha256(body).hexdigest() != row['sha256']:
                raise ValueError('connection_recovery_source_changed')

    validate()
    if getattr(app.state, 'connection_recovery_v1', False):
        raise ValueError('connection_recovery_already_installed')
    routes = [r for r in app.routes if getattr(r, 'path', '') == script_path]
    if len(routes) != 1 or routes[0].methods != {'GET'}:
        raise ValueError('connection_recovery_exact_GET_script_required')
    previous = routes[0].endpoint
    if inspect.iscoroutinefunction(previous) or inspect.signature(previous).parameters:
        raise ValueError('connection_recovery_parameterless_sync_script_required')

    @app.get(script_path)
    def connection_recovery_script():
        validate()
        response = previous()  # Retain the original runtime/source checks.
        if response.status_code != 200 or not isinstance(response.body, bytes):
            raise ValueError('connection_recovery_original_script_response')
        headers = dict(response.headers)
        for name in ('content-length', 'etag', 'content-md5'):
            headers.pop(name, None)
        headers['cache-control'] = 'no-store'
        return Response(response.body + b'\n' + (ROOT / SCRIPT).read_bytes(),
                        media_type='text/javascript', headers=headers)

    # The new route replaces only this display asset; API/assessment routes stay exact.
    app.router.routes.remove(routes[0])
    app.state.connection_recovery_v1 = True
    return app
