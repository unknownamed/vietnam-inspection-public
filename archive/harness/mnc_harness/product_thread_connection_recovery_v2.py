"""Thread-only appended transport feedback; preserves the frozen closure and APIs."""
from pathlib import Path
import hashlib
import inspect

from fastapi.responses import Response

ROOT = Path(__file__).resolve().parents[1]
SELF = 'mnc_harness/product_thread_connection_recovery_v2.py'
SCRIPT = 'mnc_harness/roi_inspection_static/product-thread-connection-recovery-v2.js'
SCRIPT_PATH = '/thread-type-v3.js'


def install_thread_connection_recovery(app, *, source_pins):
    """Install after the real Thread create_app; importing starts no operation."""
    pins = {p['path']: p for p in source_pins}
    if len(source_pins) != 2 or set(pins) != {SELF, SCRIPT}:
        raise ValueError('Thread_recovery_exact_two_source_pins')

    def validate():
        for name, row in pins.items():
            body = (ROOT/name).read_bytes()
            if len(body) != row['bytes'] or hashlib.sha256(body).hexdigest() != row['sha256']:
                raise ValueError('Thread_recovery_source_changed')

    validate()
    if getattr(app.state, 'thread_connection_recovery_v2', False):
        raise ValueError('Thread_recovery_already_installed')
    routes = [r for r in app.routes if getattr(r, 'path', '') == SCRIPT_PATH]
    if len(routes) != 1 or routes[0].methods != {'GET'}:
        raise ValueError('Thread_recovery_exact_GET_script_required')
    previous = routes[0].endpoint
    if inspect.iscoroutinefunction(previous) or inspect.signature(previous).parameters:
        raise ValueError('Thread_recovery_parameterless_sync_script_required')

    @app.get(SCRIPT_PATH)
    def thread_recovery_script():
        validate()
        response = previous()
        if response.status_code != 200 or not isinstance(response.body, bytes):
            raise ValueError('Thread_recovery_original_script_response')
        headers = dict(response.headers)
        for name in ('content-length', 'etag', 'content-md5'):
            headers.pop(name, None)
        headers['cache-control'] = 'no-store'
        return Response(response.body+b'\n'+(ROOT/SCRIPT).read_bytes(),
                        media_type='text/javascript', headers=headers)

    app.router.routes.remove(routes[0])
    app.state.thread_connection_recovery_v2 = True
    return app
