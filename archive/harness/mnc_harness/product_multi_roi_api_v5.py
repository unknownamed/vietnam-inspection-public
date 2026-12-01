"""Optional Surface/Team ROI-bundle sidecar routes. Never calls an inference API."""
from copy import deepcopy
from pathlib import Path
import base64
import hashlib
from html import escape
import json

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .manual_roi import canonical, digest, ROIError
from .product_multi_roi_v1 import BundleStore, BundleConflict, map_original, identity, require

ROOT = Path(__file__).resolve().parents[1]
SELF = 'mnc_harness/product_multi_roi_api_v5.py'
CORE = 'mnc_harness/product_multi_roi_v1.py'
JS = 'mnc_harness/roi_inspection_static/product-multi-roi-v5.js'
CSS = 'mnc_harness/roi_inspection_static/product-multi-roi-v2.css'
POINTER = 'mnc_harness/roi_inspection_static/product-operator-roi-v1.js'
POINTER_CSS = 'mnc_harness/roi_inspection_static/product-operator-roi-v1.css'


class Change(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_revision: StrictInt = Field(ge=0)
    expected_context_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    regions: list[dict] = Field(max_length=32)


class Confirm(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_revision: StrictInt = Field(ge=1)
    expected_context_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    actor: str = Field(min_length=1, max_length=80)


class Link(BaseModel):
    model_config = ConfigDict(extra='forbid')
    bundle_revision: StrictInt = Field(ge=1)
    source_analysis_id: str = Field(min_length=36, max_length=36)


class Notes(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_report_revision: StrictInt = Field(ge=0)
    regions: dict[str, dict[str, str]]


class OriginalBridge:
    """Read original journals through their strict retained-result verifier."""
    def __init__(self, journal, scope):
        self.journal = journal; self.scope = scope

    def context(self, photo):
        identity(photo); j = self.journal; j.sources()
        base = j.manual.get(photo); review = j.reviews.get(photo)
        try:
            bound = j.reviews.execution_binding(photo, model=j.engine.recipe.binding,
                expected_revision=base['inspection']['revision'],
                expected_roi_version=base['roi']['roi_version'],
                expected_review_revision=review['review']['review_revision'])
        except ROIError:
            bound = None
        return {'scope': self.scope, 'photo_id': photo, 'image': deepcopy(base['roi']['image']),
                'source_inspection_revision': base['inspection']['revision'],
                'source_ROI_version': base['roi']['roi_version'],
                'source_review_revision': review['review']['review_revision'],
                'source_ROI_sha256': base['roi']['roi_sha256'],
                'store_binding_sha256': j.manual.binding_sha256,
                'model_policy_sha256': digest(j.engine.recipe.binding.model_dump()),
                'original_request_sha256': None if bound is None else digest(bound['request']),
                'original_reference_binding_sha256': None if bound is None else digest(bound)}

    def source(self, photo, analysis):
        identity(photo); identity(analysis); j = self.journal
        value = j.retained(photo, analysis)  # Includes original engine.verify_result, source and closure.
        record = value['record']; result = record['result']; request = record['request']
        source = {'verified_original': True, 'analysis_id': analysis, 'record_sha256': value['record_sha256'],
                  'image': deepcopy(request['image']), 'original_request_sha256': digest(request),
                  'original_reference_binding_sha256': digest(record['reference_binding']),
                  'model_policy_sha256': digest(result['model_binding'])}
        if self.scope == 'surface-native9':
            source.update(kind='native_locations', locations=deepcopy(result['locations']))
        else:
            from .team_amf_anmf_contract_v2 import read
            source.update(kind='semantic_mask', semantic_png=read(result['semantic_map'], 8*1024**2),
                          semantic_sha256=result['semantic_map']['sha256'],
                          semantic_positive_pixels=result['semantic_positive_pixels'])
        return source


def install_multi_roi(app, *, scope, data_dir, source_pins):
    """Install on the existing inner app before it starts; Thread batch excluded.

    Root must register four new and two reused pointer pins. This function does
    not alter the original source graph, model request, guard, cut or query route.
    """
    require(scope in ('surface-native9', 'team-amf-anmf'), 'bundle_fixed_mapping_scope')
    pins = {p['path']: p for p in source_pins}
    require(len(source_pins) == 6 and set(pins) == {SELF, CORE, JS, CSS, POINTER, POINTER_CSS}, 'bundle_exact_six_source_pins')
    def read(name):
        row = pins[name]; raw = (ROOT/name).read_bytes()
        require(len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256'], 'bundle_source_changed')
        return raw
    def verify():
        for name in pins: read(name)
    verify()
    require(not hasattr(app.state, 'product_multi_roi_v1'), 'bundle_duplicate_installation')
    journal = getattr(app.state, 'surface_location_journal' if scope == 'surface-native9' else 'team_product_journal')
    # Fixed sidecar below the actual current product store, never a caller-selected HTTP path.
    root = Path(data_dir).resolve()
    require(root == Path(journal.store.root).resolve(), 'bundle_original_store_binding')
    repo = BundleStore(root/'operator-multi-roi-v1.sqlite3'); bridge = OriginalBridge(journal, scope)
    app.state.product_multi_roi_v1 = {'store': repo, 'bridge': bridge, 'scope': scope, 'verify': verify}
    prefix = '/api/operator-multi-roi'

    @app.middleware('http')
    async def boundary(request: Request, call_next):
        if request.url.path.startswith((prefix+'/', '/operator-multi-roi/')):
            try: verify()
            except ValueError: return Response(status_code=503)
            if request.method not in ('GET', 'HEAD'):
                origin = request.headers.get('origin')
                if origin and origin.rstrip('/') != str(request.base_url).rstrip('/'):
                    return Response(status_code=403)
                body = bytearray()
                async for piece in request.stream():
                    body.extend(piece)
                    if len(body) > 2*1024**2: return Response(status_code=413)
                # BaseHTTPMiddleware's cached request forwards this same bounded body.
                request._body = bytes(body)
        try:
            return await call_next(request)
        except BundleConflict:
            return Response(json.dumps({'detail': {'code': 'bundle_revision_changed_reload'}}), 409, media_type='application/json')
        except (ValueError, KeyError, TypeError):
            if request.url.path.startswith(prefix+'/'):
                return Response(json.dumps({'detail': {'code': 'bundle_binding_or_input_not_qualified'}}), 422, media_type='application/json')
            raise

    def state(photo):
        context = bridge.context(photo); bundle = repo.get(photo)
        history = repo.mappings(photo)
        current = next((m for m in history if repo.current(bundle, m, context)), None)
        if current is not None: verified_mapping(photo, current['mapping_id'])
        return {'context': context, 'context_sha256': digest(context), 'bundle': bundle,
                'confirmation_current': bool(bundle and bundle['confirmation'] and bundle['context'] == context),
                'current_mapping': current,
                'bundle_history': repo.versions(photo),
                'mapping_history': [{'mapping_id': m['mapping_id'], 'bundle_revision': m['bundle_revision'],
                    'current': repo.current(bundle, m, context)} for m in history]}

    def verified_mapping(photo, key):
        value = repo.mapping(photo, key); bundle = repo.get(photo, value['bundle_revision'])
        fresh = map_original(bundle, bridge.source(photo, value['source_analysis_id']))
        require(all(value[k] == v for k, v in fresh.items()), 'bundle_original_mapping_changed')
        return value

    @app.get(prefix+'/{photo}')
    def get_state(photo: str): return state(photo)

    @app.get(prefix+'/{photo}/revisions/{revision}')
    def get_revision(photo: str, revision: int):
        bridge.context(photo)
        return repo.get(photo, revision)

    @app.put(prefix+'/{photo}')
    def save_bundle(photo: str, payload: Change):
        context = bridge.context(photo)
        if digest(context) != payload.expected_context_sha256: raise BundleConflict()
        repo.save(photo, payload.expected_revision, context, payload.regions)
        return state(photo)

    @app.post(prefix+'/{photo}/confirm')
    def confirm_bundle(photo: str, payload: Confirm):
        context = bridge.context(photo)
        if digest(context) != payload.expected_context_sha256: raise BundleConflict()
        repo.confirm(photo, payload.expected_revision, context, payload.actor)
        return state(photo)

    @app.get(prefix+'/{photo}/sources')
    def sources(photo: str):
        bridge.context(photo)
        return {'items': [{'analysis_id': r['assessment_id'], 'created_at': r['created_at']}
                          for r in journal.history(photo)['items'][-50:][::-1]]}

    @app.post(prefix+'/{photo}/map')
    def map_source(photo: str, payload: Link):
        repo.link(photo, payload.bundle_revision, bridge.source(photo, payload.source_analysis_id))
        return state(photo)

    @app.get(prefix+'/{photo}/report/{key}')
    def report_data(photo: str, key: str, report_revision: int | None = None):
        value = verified_mapping(photo, key)
        return {'mapping': value, 'operator_report': repo.report(key, report_revision),
                'operator_report_history': repo.report_versions(key),
                'current': repo.current(repo.get(photo), value, bridge.context(photo))}

    @app.put(prefix+'/{photo}/report/{key}')
    def report_notes(photo: str, key: str, payload: Notes):
        verified_mapping(photo, key)
        repo.save_report(photo, key, payload.expected_report_revision, payload.regions)
        return report_data(photo, key)

    @app.get(prefix+'/{photo}/semantic/{analysis}')
    def semantic(photo: str, analysis: str):
        source = bridge.source(photo, analysis)
        require(source['kind'] == 'semantic_mask', 'bundle_semantic_only')
        return Response(source['semantic_png'], media_type='image/png', headers={'Cache-Control': 'no-store'})

    @app.get('/operator-multi-roi/product-multi-roi-v5.js')
    def script(): return Response(read(POINTER)+b'\n'+read(JS), media_type='text/javascript')

    @app.get('/operator-multi-roi/product-multi-roi-v2.css')
    def style(): return Response(read(POINTER_CSS)+b'\n'+read(CSS), media_type='text/css')

    @app.get('/operator-multi-roi/{photo}')
    def page(photo: str):
        identity(photo); bridge.context(photo)
        from .company_branding_v1 import LOGO, LOGO_SHA256
        logo = LOGO.read_bytes(); require(hashlib.sha256(logo).hexdigest() == LOGO_SHA256, 'bundle_official_logo')
        return HTMLResponse('''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>M&C · ROI</title><link rel="stylesheet" href="/operator-multi-roi/product-multi-roi-v2.css"></head><body>'''+
            '<main data-photo="'+escape(photo)+'"><header><img class="logo" alt="M&C" src="data:image/png;base64,'+base64.b64encode(logo).decode()+'"><h1 id="title"></h1><select id="lang"><option value="ko">한국어</option><option value="vi">Tiếng Việt</option></select></header>'+
            '<p id="coverage"></p><nav><button id="add"></button><button id="remove"></button><button id="save"></button><input id="actor" maxlength="80"><button id="confirm"></button><button id="inspectWhole"></button><button id="cancelWhole"></button><a id="sourceApp" href="/" target="_blank" rel="noopener"></a></nav><p id="message" role="status"></p>'+
            '<div class="layout"><section><div class="overview"><img id="photo" alt=""><svg id="overlay"></svg></div><div class="numeric"><label>X<input id="x" type="number"></label><label>Y<input id="y" type="number"></label><label id="widthLabel">W<input id="w" type="number"></label><label id="heightLabel">H<input id="h" type="number"></label></div><label id="nameLabel"><input id="regionName" maxlength="64"></label><div id="detail" class="detail"></div></section><aside><ol id="regions"></ol><select id="source"></select><button id="map"></button><select id="history"></select><button id="report"></button></aside></div><section id="reportPanel" hidden><h2 id="reportTitle"></h2><p id="reportScope"></p><table><tbody id="reportRows"></tbody></table><div id="reportNotes"></div><button id="saveReport"></button><button id="print"></button></section></main><script src="/operator-multi-roi/product-multi-roi-v5.js"></script></body></html>', headers={'Cache-Control': 'no-store'})
    return app
