"""API13 with exact current-assessment display binding; no model gate changes."""
import hashlib
import json

from fastapi.responses import HTMLResponse, Response

from . import casting_head512_image_api_v13 as previous

SCRIPT = 'mnc_harness/roi_inspection_static/casting-assessment-binding-v14.js'
EXTRA_REQUIRED = {'mnc_harness/casting_head512_image_api_v14.py', SCRIPT,
                  'mnc_harness/casting_head512_image_engine_v3.py',
                  'tools/run-casting-head512-image-api-v14.py'}
REQUIRED = previous.REQUIRED | EXTRA_REQUIRED


def create_app(data_dir, *, source_freeze, engine_factory=None, allow_test_fixtures=False):
    base = previous.previous
    raw = base.read_pin(source_freeze)
    freeze_sha = hashlib.sha256(raw).hexdigest()
    freeze = json.loads(raw)
    base.require(freeze['review_state'] == 'Root_reviewed_frozen', 'Root_reviewed_source_freeze_required')
    pins = {p['path']: p for p in freeze['source_pins']}
    base.require(REQUIRED <= set(pins), 'assessment_binding_extra_source_pins_required')

    def sources():
        base.require(hashlib.sha256(base.read_pin(source_freeze)).hexdigest() == freeze_sha,
                     'assessment_binding_source_freeze_changed')
        for name in EXTRA_REQUIRED:
            base.require(len(base.read_pin(name, pins[name]['sha256'])) == pins[name]['bytes'],
                         'assessment_binding_source_pin_size')

    sources()
    app = previous.create_app(data_dir, source_freeze=source_freeze, engine_factory=engine_factory,
                              allow_test_fixtures=allow_test_fixtures)
    if not allow_test_fixtures:
        from .casting_head512_image_engine_v3 import CastingHeadImageEngine
        engine = CastingHeadImageEngine(app.state.roi_reference_review, source_freeze,
                                        catalog_sha256=pins['mnc_harness/catalog.py']['sha256'])
        app.state.casting_image_journal.engine = engine
        app.state.casting_image_engine = engine
    original_sources = app.state.casting_image_journal.sources

    def all_sources():
        sources()
        original_sources()
        app.state.casting_image_engine.verify_sources()

    app.state.casting_image_journal.sources = all_sources
    old_index = next(r.endpoint for r in app.routes if getattr(r, 'path', '') == '/')
    old_script = next(r.endpoint for r in app.routes
                      if getattr(r, 'path', '') == '/casting-head512-image-ui-v13.js')
    app.router.routes[:] = [r for r in app.routes if getattr(r, 'path', '') != '/']

    @app.get('/casting-head512-image-ui-v14.js')
    def script():
        all_sources()
        return Response(old_script().body.decode('utf-8') + '\n' + base.read_pin(SCRIPT).decode('utf-8'),
                        media_type='text/javascript', headers={'Cache-Control': 'no-store'})

    @app.get('/', response_class=HTMLResponse)
    def index():
        all_sources()
        return HTMLResponse(old_index().body.decode('utf-8').replace(
            '/casting-head512-image-ui-v13.js', '/casting-head512-image-ui-v14.js'),
            headers={'Cache-Control': 'no-store'})

    return app
