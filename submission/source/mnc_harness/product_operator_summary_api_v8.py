"""Optional read-only basic summary on a qualified existing inner application.

No query, upload, edit, source-authority replacement or report overwrite. Install
after the existing ROI/report/recovery installers, before ASGI startup. Root must
pin these three new files separately; original engine source graph is unchanged.
"""
from pathlib import Path
from hashlib import sha256
import inspect
from uuid import UUID
from fastapi import HTTPException
from fastapi.responses import HTMLResponse, Response
from .product_operator_summary_v1 import project_summary, render_summary
from .manual_roi import digest

ROOT = Path(__file__).resolve().parents[1]
FILES = ('mnc_harness/product_operator_summary_v1.py',
         'mnc_harness/product_operator_summary_api_v8.py',
         'mnc_harness/roi_inspection_static/product-operator-summary-v4.js')
SCRIPTS = {
    'thread-conditional': ('/thread-type-v3.js',),
    'surface-native9': ('/surface-location-ui-v1.js', '/operator-multi-roi/product-multi-roi-v5.js'),
    'team-amf-anmf': ('/operator-multi-roi/team-multi-roi-v1.js',),
    'casting-api14': ('/casting-head512-image-ui-v14.js',),
}


def install_operator_summary(app, *, scope, source_pins, script_path, component_fragment=None):
    if scope not in SCRIPTS or script_path not in SCRIPTS[scope]:
        raise ValueError('summary_fixed_scope_script')
    pins = {p['path']: p for p in source_pins}
    if len(source_pins) != 3 or set(pins) != set(FILES):
        raise ValueError('summary_exact_three_pins')
    def verify():
        for name, pin in pins.items():
            raw = (ROOT/name).read_bytes()
            if len(raw) != pin['bytes'] or sha256(raw).hexdigest() != pin['sha256']:
                raise ValueError('summary_source_changed')
    verify()
    if hasattr(app.state, 'operator_summary_v1'): raise ValueError('summary_duplicate')
    multi = '/operator-multi-roi/' in script_path
    if multi and not hasattr(app.state, 'product_multi_roi_v1'): raise ValueError('summary_bundle_required')
    journal = getattr(app.state, {'surface-native9':'surface_location_journal',
        'team-amf-anmf':'team_product_journal', 'thread-conditional':'thread_type_journal',
        'casting-api14':'casting_image_journal'}[scope])

    @app.get('/api/operator-summary/{photo}', response_class=HTMLResponse)
    def summary(photo: str, result_id: str | None = None, lang: str = 'ko',
                expected_mapping_id: str | None = None, expected_bundle_revision: int | None = None,
                expected_context_sha256: str | None = None):
        verify()
        if str(UUID(photo)) != photo or lang not in ('ko', 'vi'): raise HTTPException(422)
        mapping = None
        if multi:
            try:
                expected_valid = (str(UUID(expected_mapping_id)) == expected_mapping_id
                                  and type(expected_bundle_revision) is int and expected_bundle_revision >= 1
                                  and type(expected_context_sha256) is str and len(expected_context_sha256) == 64
                                  and all(c in '0123456789abcdef' for c in expected_context_sha256))
            except (ValueError, TypeError, AttributeError):
                expected_valid = False
            if not expected_valid: return HTMLResponse('', headers={'Cache-Control':'no-store'})
            requested = (expected_mapping_id, expected_bundle_revision, expected_context_sha256)
            from .product_multi_roi_v1 import map_original
            side = app.state.product_multi_roi_v1
            side['verify'](); repo = side['store']; bridge = side['bridge']
            context = bridge.context(photo); bundle = repo.get(photo)
            mapping = next((m for m in repo.mappings(photo) if repo.current(bundle, m, context)), None)
            if mapping is None: return HTMLResponse('', headers={'Cache-Control':'no-store'})
            if (mapping['mapping_id'], mapping['bundle_revision'], digest(context)) != requested:
                return HTMLResponse('', headers={'Cache-Control':'no-store'})
            original = bridge.source(photo, mapping['source_analysis_id'])
            fresh = map_original(repo.get(photo, mapping['bundle_revision']), original)
            if any(mapping[k] != v for k, v in fresh.items()): raise HTTPException(409)
            record = journal.retained(photo, mapping['source_analysis_id'])['record']
            current = repo.current(repo.get(photo), mapping, bridge.context(photo))
            actions = True  # Existing bundle detail + immutable operator report notes.
        elif scope == 'thread-conditional':
            from .thread_type_api_v3 import validate_result
            state = journal.state(photo)
            if result_id != state['current_result_id'] or result_id is None:
                return HTMLResponse('', headers={'Cache-Control':'no-store'})
            record = journal.record(photo, result_id)
            engine = app.state.thread_type_engine
            engine.verify_sources()
            validate_result(record['result'], record['snapshot'], record['crop_binding'])
            engine.verify_result(record['result'], record['snapshot'], record['crop_binding'])
            current = (journal.state(photo)['confirmation'] == record['snapshot'] and
                       journal.state(photo)['current_result_id'] == result_id)
            actions = hasattr(app.state, 'editable_report_v1')
        else:
            value = journal.current(photo)
            if value is None or value.get('current') is not True or value.get('record') is None: return HTMLResponse('', headers={'Cache-Control':'no-store'})
            record = value['record']
            if result_id != record['assessment_id']: return HTMLResponse('', headers={'Cache-Control':'no-store'})
            # The original journal current/retained paths retain strict source/engine verification.
            journal.retained(photo, result_id)
            latest = journal.current(photo)
            current = bool(latest and latest.get('current') is True and latest.get('record', {}).get('assessment_id') == result_id)
            actions = hasattr(app.state, 'editable_report_v1')
        # Capture the exact qualified binding used by this fragment. The final
        # current check below is the response linearization point, after all long
        # source verification/rendering; later edits use normal UI invalidation.
        if multi:
            expected = (digest(context), digest(bundle), digest(mapping))
        elif scope == 'thread-conditional':
            expected = digest(record['snapshot'])
        else:
            expected = digest(record)
        value = project_summary(scope=scope, record=record, mapping=mapping,
                                current=current, language=lang, review_actions_available=actions)
        fragment = render_summary(value, lang)
        if component_fragment is not None and multi:
            fragment += component_fragment(photo, mapping, bundle, context, current, lang)
        verify()
        if multi:
            final_context = bridge.context(photo)
            final_bundle = repo.get(photo)
            final_mapping = next((m for m in repo.mappings(photo)
                                  if repo.current(final_bundle, m, final_context)), None)
            same = (final_mapping is not None and final_mapping['mapping_id'] == mapping['mapping_id']
                    and (final_mapping['mapping_id'], final_mapping['bundle_revision'], digest(final_context)) == requested
                    and (digest(final_context), digest(final_bundle), digest(final_mapping)) == expected)
        elif scope == 'thread-conditional':
            final_state = journal.state(photo)
            same = (final_state['current_result_id'] == result_id
                    and final_state['confirmation'] is not None
                    and digest(final_state['confirmation']) == expected)
        else:
            final_value = journal.current(photo)
            same = bool(final_value and final_value.get('current') is True
                        and final_value.get('record', {}).get('assessment_id') == result_id
                        and digest(final_value['record']) == expected)
        if not same: fragment = ''
        return HTMLResponse(fragment, headers={'Cache-Control':'no-store'})

    routes = [r for r in app.routes if getattr(r, 'path', '') == script_path and getattr(r, 'methods', None) == {'GET'}]
    if len(routes) != 1 or inspect.signature(routes[0].endpoint).parameters:
        raise ValueError('summary_exact_existing_script')
    old = routes[0]; index = app.router.routes.index(old); previous = old.endpoint
    @app.get(script_path)
    def appended_script():
        verify(); response = previous()
        if response.status_code != 200 or not isinstance(response.body, bytes): raise HTTPException(503)
        return Response(response.body+b'\n'+(ROOT/FILES[2]).read_bytes(), media_type='text/javascript', headers={'Cache-Control':'no-store'})
    new = app.router.routes.pop()
    app.router.routes.remove(old)
    app.router.routes.insert(index, new)  # Preserve static-before-UUID route precedence.
    app.state.operator_summary_v1 = {'verify': verify, 'scope': scope}
    return app
