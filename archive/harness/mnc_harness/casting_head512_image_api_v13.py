"""API12 + opt-in translation review UI; unchanged fullframe-only model gates.

Use create_app with the API12 arguments and a newly reviewed source_freeze that
also pins EXTRA_REQUIRED. Production still requires the original API12 engine
registration and dedicated store namespace; this wrapper never starts inference.
"""
import hashlib
import json

from fastapi.responses import HTMLResponse, Response

from . import casting_head512_image_api_v12 as previous
from .roi_reference_translation_routes_v3 import attach_translation_routes

SCRIPT = 'mnc_harness/roi_inspection_static/roi-translation-overlay-v13.js'
EXTRA_REQUIRED = {'mnc_harness/casting_head512_image_api_v13.py',
                  'mnc_harness/roi_reference_translation_routes_v3.py',
                  'mnc_harness/roi_alignment_proposal_v1.py',
                  'mnc_harness/roi_alignment_proposal_v2.py', SCRIPT}
REQUIRED = previous.REQUIRED | EXTRA_REQUIRED


def create_app(data_dir, *, source_freeze, engine_factory=None, allow_test_fixtures=False):
    raw = previous.read_pin(source_freeze)
    freeze_sha = hashlib.sha256(raw).hexdigest()
    freeze = json.loads(raw)
    previous.require(freeze['review_state'] == 'Root_reviewed_frozen', 'Root_reviewed_source_freeze_required')
    pins = {p['path']: p for p in freeze['source_pins']}
    previous.require(REQUIRED <= set(pins), 'translation_extra_source_pins_required')

    def sources():
        previous.require(hashlib.sha256(previous.read_pin(source_freeze)).hexdigest() == freeze_sha,
                         'translation_source_freeze_changed')
        for name in EXTRA_REQUIRED:
            previous.require(len(previous.read_pin(name, pins[name]['sha256'])) == pins[name]['bytes'],
                             'translation_source_pin_size')

    sources()  # Extra pins must pass before the original factory constructs an engine/store.
    app = previous.create_app(data_dir, source_freeze=source_freeze, engine_factory=engine_factory,
                              allow_test_fixtures=allow_test_fixtures)
    original_sources = app.state.casting_image_journal.sources

    def all_sources():
        sources()
        original_sources()

    app.state.casting_image_journal.sources = all_sources
    attach_translation_routes(app, validate_sources=all_sources)
    old_index = next(route.endpoint for route in app.routes if getattr(route, 'path', '') == '/')
    old_script = next(route.endpoint for route in app.routes
                      if getattr(route, 'path', '') == '/casting-head512-image-ui-v12.js')
    app.router.routes[:] = [route for route in app.routes if getattr(route, 'path', '') != '/']

    @app.get('/casting-head512-image-ui-v13.js')
    def script():
        all_sources()
        body = old_script().body.decode('utf-8') + '\n' + previous.read_pin(SCRIPT).decode('utf-8')
        return Response(body, media_type='text/javascript')

    @app.get('/', response_class=HTMLResponse)
    def index():
        all_sources()
        return HTMLResponse(old_index().body.decode('utf-8').replace(
            '/casting-head512-image-ui-v12.js', '/casting-head512-image-ui-v13.js'))

    return app
