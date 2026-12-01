# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""Opt-in product report routes on the SAME original local Team ASGI app.

No new server, vision call, search, command/URL parameter or API-key endpoint.
Root's next frozen composition must checked-raw load the closed source group,
bind the original component projector and source authority, and explicitly opt in.
"""
from copy import deepcopy
import json
from pathlib import Path
from threading import Event, RLock
from uuid import UUID

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from .product_codex_report_v2 import (
    MODEL, EFFORT, ProductReportAgent, binding, canonical, digest, prepare,
    require, validate_response,
)
from .product_codex_report_store_v2 import GeneratedReports
from .product_codex_transport_v2 import ProductCodexTransport

ROOT = Path(__file__).resolve().parents[1]
SELF = 'mnc_harness/product_codex_report_api_v4.py'
JS = 'mnc_harness/roi_inspection_static/product-codex-report-v3.js'
SCRIPT = '/product-codex-report-v3.js'
PREFIX = '/api/product-codex-report'
WEAR = 'qa-output/AMF-ANMF-summary-source-applicability-v1/general-contact-wear-source-v2.json'
WEAR_SHA = 'f236481a97027c98f3be4ce6438262a2504cb7e33262cf5c65d7f454bf105ce0'
NATIVE = Path('<HOST_PRIVATE_PATH>')
AUTH_HOME = Path('<HOST_PRIVATE_PATH>')  # CLI alone reads credentials; never serialized to UI/prompt.
FILES = (SELF, JS, 'mnc_harness/product_codex_report_v2.py',
         'mnc_harness/product_codex_report_store_v2.py',
         'mnc_harness/product_codex_transport_v2.py',
         'mnc_harness/product_codex_worker_v2.py', WEAR)


def identity(value):
    require(type(value) is str and str(UUID(value)) == value, 'canonical_local_identity')
    return value


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'duplicate_request_key')
        value[key] = item
    return value


def team_reader(inner, photo, key, *, verify, project_components, evidence_raw):
    """Exact original retained/sealed type + NEAREST native-pixel membership.

    Only short detached facts enter the product prompt. Image bytes, filenames,
    raw probabilities, vectors, geometry, UUIDs and private paths never do.
    No operator-supplied cause/GT is required to state a qualitative possibility.
    """
    identity(photo); identity(key)
    verify()
    side = inner.state.product_multi_roi_v1
    side['verify']()
    repo, bridge = side['store'], side['bridge']
    journal = inner.state.team_product_journal
    layer = inner.state.operator_r01_r02_v1['store']
    mapping = repo.mapping(photo, key)
    bundle = repo.get(photo)
    context = bridge.context(photo)
    require(repo.current(bundle, mapping, context), 'current_confirmed_named_result')
    retained = journal.retained(photo, mapping['source_analysis_id'])
    result = retained['record']['result']
    assessment_digest = result['component_type_assessment_sha256']
    projected = project_components(retained, declared_assessment_digest=assessment_digest,
        bundle=bundle, mapping=mapping, declared_mapping_digest=digest(mapping),
        current_bundle=bundle, current_context=context, current=True, language='ko')
    require(projected['current'] is True and projected['independent_operator_ROI_prediction'] is False,
            'original_whole_image_scope_not_ROI_verdict')
    components = result['component_type_assessment']['components']
    regions, region_ids = [], []
    for source, mapped in zip(projected['regions'], mapping['regions']):
        codes = sorted({components[row['component_number']-1]['internal_type_code']
                        for row in source['components']
                        if row['positive_native_pixels_in_region'] > 0
                        and components[row['component_number']-1]['internal_type_code'] in (1, 2, 3)})
        if not codes:
            continue  # Unprocessed/outside/unknown never becomes a normal/type verdict.
        region_ids.append(mapped['region_id'])
        regions.append({'region_ref': 'R'+str(len(regions)+1), 'name': mapped['name'],
            'supported_types': codes,
            'image_features': ['원 전체사진 분석에서 처리한 검출 영역이 이 부위의 실제 픽셀에 연결됨. '
                               '유형은 거친 모델 예측이며 실제 균열·함몰·오염이나 발생 공정을 확인한 것이 아님.']})
    require(len(regions) > 0, 'actual_supported_type_in_named_region_required')
    source = json.loads(evidence_raw)['source']
    # A new prompt applies the actual excerpt as a general principle. It does
    # not silently execute the old operator-observation-dependent R02 rule.
    evidence = [{'source_ref': 'E1', 'title': source['title'],
        'edition': source['edition'] or '판본 미표기 · 검토 고정 발췌',
        'position': source['location'], 'excerpt': source['excerpt'], 'applicable_type_codes':[1],
        'applicability': '일반적인 접촉·마찰 및 비파괴 표면 검토의 참고 원리. 특정 사진의 실제 공정·합금·'
            '접촉체나 원인을 입증하지 않음. 실제 접촉체가 확인되지 않았다면 그 존재를 단정하거나 '
            '구체 부품·지그에서 확인을 이미 했다고 쓰지 않음.'}]
    report = repo.report(key)
    r01, r02 = layer.get(mapping, report['revision']), layer.get_r02(mapping, report['revision'])
    snapshot = {'binding': {'photo_sha256': mapping['image']['image_sha256'],
        'ROI_revision': mapping['bundle_revision'], 'confirmation_sha256': mapping['confirmation_sha256'],
        'assessment_sha256': assessment_digest, 'mapping_sha256': digest(mapping),
        'report_revision': report['revision'], 'evidence_revision': 2},
        'actual_result_qualified': True,
        'original_result_summary': '원 전체사진 분석에서 실제 처리한 검출 영역과 지원 유형 예측을 '
            '확정된 이름 있는 부위에 연결함. 부위별 독립 판정이나 미처리 영역의 정상 판정이 아님.',
        'regions': regions, 'evidence': evidence}
    expected = (digest(context), digest(bundle), digest(mapping), digest(report), digest(r01), digest(r02))
    verify()
    # Final context FIRST; no source scan follows this response linearization.
    ctx = bridge.context(photo); bun = repo.get(photo); mp = repo.mapping(photo, key); rn = repo.report(key)
    require(repo.current(bun, mp, ctx) and expected == (digest(ctx), digest(bun), digest(mp), digest(rn),
        digest(layer.get(mp, rn['revision'])), digest(layer.get_r02(mp, rn['revision']))), 'qualified_facts_final_CAS')
    return {'photo': photo, 'key': key, 'snapshot': snapshot, 'region_ids': region_ids,
        'context_reader': lambda: bridge.context(photo), 'context_sha256': digest(context),
        'report_sha256': digest(report) if report['revision'] else digest(None),
        'r01_sha256': digest(r01), 'r02_sha256': digest(r02), 'notes': deepcopy(report['regions'])}


class ProductCall:
    """One owned synchronous call tracked independently of an HTTP connection."""
    def __init__(self, make_agent):
        self.make_agent = make_agent
        self.lock = RLock()
        self.stop = Event()
        self.current = None
        self.draining = False

    def start(self, photo, key, expected, attempt):
        identity(attempt)
        request = {'photo': photo, 'key': key, 'binding': binding(expected), 'attempt': attempt}
        with self.lock:
            if self.current is not None:
                require(self.current['request'] == request, 'different_or_previous_request_no_retry')
                return self.public()
            require(not self.draining, 'product_call_draining')
            self.current = {'request': request, 'state': 'running', 'terminal': False,
                            'result': None, 'cancel_requested': False}
        agent = None
        try:
            agent = self.make_agent(photo, key)
            result = agent.generate_once(expected, stop=self.stop)
            with self.lock:
                self.current.update(state=result['state'], result=result, terminal=True)
        except BaseException as error:
            with self.lock:
                # Do not translate unknown cleanup / InterruptedJob into idle.
                self.current.update(state='failed_preserved_no_retry', error_type=type(error).__name__,
                                    terminal=agent is None or agent.owned_status in ('not_started','closed'))
            raise
        return self.public()

    def public(self):
        with self.lock:
            if self.current is None:
                return {'state': 'not_started', 'terminal': True, 'cancel_requested': False, 'report_revision': None}
            value = self.current
            return {'state': value['state'], 'terminal': value['terminal'],
                    'cancel_requested': value['cancel_requested'],
                    'report_revision': (value['result'] or {}).get('report_revision')}

    def exact(self, photo, key, attempt):
        identity(attempt)
        with self.lock:
            require(self.current is not None and all(self.current['request'][k] == v
                for k, v in (('photo', photo), ('key', key), ('attempt', attempt))), 'same_original_product_request')
            return self.public()

    def cancel(self, photo, key, attempt):
        with self.lock:
            self.exact(photo, key, attempt)
            if not self.current['terminal'] and not self.current.get('promotion_committed',False):
                self.current['cancel_requested'] = True
                self.stop.set()  # Discard new prose after owned terminal, never stop a vision model.
            return self.public()

    def drain(self):
        with self.lock:
            self.draining = True
            if self.current and not self.current['terminal'] and not self.current.get('promotion_committed',False):
                self.current['cancel_requested'] = True
                self.stop.set()
            return self.current is None or self.current['terminal'] is True


def install_product_codex_report(outer, *, registration, read_pin, verify, source_pins,
                                 project_components, authorized=False, local_port=8908):
    """Install before startup in a NEW explicitly reviewed same-port composition.

    All callbacks are factory-owned checked code, never HTTP payload values.
    The disabled registration is permitted for UI/source preparation; it never
    authorizes a Codex call, credential access, intent, model or a background job.
    """
    require(authorized is True and local_port == 8908 and callable(project_components), 'new_explicit_local_product_authority')
    inner, original = outer.app, outer.cached.original
    require(outer.app is original.app and outer.gate is original.gate and outer.tasks is original.tasks,
            'same_original_counted_app')
    require(not hasattr(inner.state, 'product_codex_report_v2'), 'install_once')
    pins = {str((ROOT/row['path']).resolve()): row for row in source_pins}
    require(len(pins) == len(FILES) == len(source_pins) and set(pins) == {str(ROOT/name) for name in FILES},
            'exact_product_sources')
    evidence_ref = pins[str(ROOT/WEAR)]
    require(evidence_ref['sha256'] == WEAR_SHA and evidence_ref['bytes'] == 3421, 'reviewed_primary_excerpt_only')

    def qualified():
        verify()
        for row in pins.values():
            read_pin(row)

    qualified()
    evidence_raw = read_pin(evidence_ref)
    combined = inner.state.operator_r01_r02_v1['store']
    # One connection factory/lock/store; never copy a private database or result.
    stores = {}

    def reader(photo, key):
        return team_reader(inner, photo, key, verify=qualified,
                           project_components=project_components, evidence_raw=evidence_raw)

    def store(photo, key):
        pair = (identity(photo), identity(key))
        if pair not in stores:
            require(len(stores)<32,'bounded_same_app_report_handles')
            stores[pair] = GeneratedReports(combined, read_snapshot=lambda: reader(*pair), verify=qualified)
        return stores[pair]

    def transport(grant, folder):
        return ProductCodexTransport(folder, NATIVE, auth_home=AUTH_HOME, model=MODEL,
            reasoning_effort=EFFORT, execution_enabled=True,
            timeout_seconds=grant['request_wait_seconds'], memory_limit_mb=8192)

    def agent(photo, key):
        return ProductReportAgent(registration=registration, read_pin=read_pin, verify_sources=qualified,
            read_current=lambda: reader(photo, key)['snapshot'], transport_builder=transport,
            append_generated=lambda prepared,validated,provenance: promote(photo,key,prepared,validated,provenance),
            service_owner=outer.session_id,source_group_sha256=digest(source_pins))

    host = ProductCall(agent)

    def promote(photo,key,prepared,validated,provenance):
        # Cancel and the actual Rn commit share this lock. An accepted cancel
        # cannot slip between the last stop check and promotion. Cancellation
        # arriving after committed promotion cannot relabel it as discarded.
        with host.lock:
            require(not host.stop.is_set(),'cancelled_before_atomic_Rn_commit')
            result=store(photo,key).append(prepared,validated,provenance)
            require(host.current is not None,'tracked_original_product_request')
            host.current['promotion_committed']=True
            return result
    previous_drain = original.controller_state

    def drain_state():
        before = previous_drain()
        idle = host.drain()
        return {**before, 'query_controller_idle': before['query_controller_idle'] is True and idle,
                'product_Codex_controller_idle': idle}

    original.controller_state = drain_state

    def local(request):
        if (not request.client or request.client.host not in ('127.0.0.1', '::1')
            or request.headers.get('host') != '127.0.0.1:8908'
            or request.headers.get('origin') not in (None, 'http://127.0.0.1:8908')
            or request.headers.get('sec-fetch-site') not in (None, 'none', 'same-origin')):
            raise HTTPException(403, detail='product_report_local_same_origin_only')

    async def payload(request, keys):
        local(request)
        if request.url.query or request.headers.get('content-type', '').split(';')[0] != 'application/json':
            raise HTTPException(422)
        raw = bytearray()
        async for piece in request.stream():
            raw.extend(piece)
            if len(raw) > 256*1024:
                raise HTTPException(413)
        try:
            value = json.loads(raw, object_pairs_hook=unique,
                parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
            require(type(value) is dict and set(value) == keys, 'closed_HTTP_request')
            return value
        except (ValueError, UnicodeError, TypeError):
            raise HTTPException(422) from None

    def reply(fn):
        try:
            qualified()
            return JSONResponse(fn(), headers={'Cache-Control': 'no-store'})
        except (ValueError, TypeError, KeyError, AttributeError):
            raise HTTPException(409, detail='product_report_binding_changed_read_original_request') from None

    @inner.get(PREFIX+'/{photo}/{key}/snapshot')
    def snapshot(photo: str, key: str, request: Request):
        local(request)
        if request.url.query:
            raise HTTPException(422)
        def action():
            value = reader(photo, key)
            prepared = prepare(value['snapshot'])
            with host.lock:
                original_request=None
                if host.current is not None and host.current['request']['photo']==photo and host.current['request']['key']==key:
                    original_request={'idempotency_key':host.current['request']['attempt'],'status':host.public()}
            return {'binding': prepared['binding'], 'regions': prepared['facts']['regions'],
                    'original_request':original_request,
                    'binding_sha256':prepared['binding_sha256'],
                    'notes': value['notes'], 'generation_enabled': json.loads(read_pin(registration)).get('execution_enabled') is True}
        return reply(action)

    @inner.post(PREFIX+'/{photo}/{key}/generate')
    async def generate(photo: str, key: str, request: Request):
        identity(photo); identity(key)
        value = await payload(request, {'expected_binding', 'idempotency_key'})
        # The ORIGINAL shield retains this request task across client abort.
        return await run_in_threadpool(reply,
            lambda: host.start(photo, key, value['expected_binding'], value['idempotency_key']))

    @inner.get(PREFIX+'/{photo}/{key}/status')
    def status(photo: str, key: str, request: Request, attempt: str):
        local(request)
        require(len(request.query_params.multi_items()) == 1, 'exact_status_query')
        return reply(lambda: host.exact(identity(photo), identity(key), attempt))

    @inner.post(PREFIX+'/{photo}/{key}/cancel')
    async def cancel(photo: str, key: str, request: Request):
        value = await payload(request, {'idempotency_key'})
        return reply(lambda: host.cancel(identity(photo), identity(key), value['idempotency_key']))

    @inner.put(PREFIX+'/{photo}/{key}/text')
    async def edit(photo: str, key: str, request: Request):
        value = await payload(request, {'expected_binding', 'text', 'actor'})
        return await run_in_threadpool(reply,
            lambda: store(photo, key).edit(value['expected_binding'], value['text'], value['actor']))

    @inner.get(PREFIX+'/{photo}/{key}/saved')
    def saved(photo: str, key: str, request: Request, revision: int, lang: str = 'ko'):
        local(request)
        require(lang in ('ko', 'vi') and type(revision) is int and revision >= 1
                and len(request.query_params.multi_items()) == len(request.query_params)
                and set(request.query_params) == {'revision', 'lang'}
                and str(revision) == request.query_params.get('revision'), 'saved_text_exact_Rn_query')
        def action():
            identity(photo); identity(key)
            value = original_saved(photo, key, revision, lang)
            record = store(photo, key).get(key, revision)
            return {'report_revision': revision, 'current': value['current'],
                    'html': attach(value, lang)['html'][len(value['html']):],
                    'text_origin': record['provenance']['kind'] if record else None,
                    'actor_declaration':record['provenance'].get('actor_declaration') if record else None,
                    'text': deepcopy(record['validated']) if record else None}
        return reply(action)

    @inner.get(SCRIPT)
    def script():
        qualified()
        return Response(read_pin(pins[str(ROOT/JS)]), media_type='text/javascript', headers={'Cache-Control': 'no-store'})

    state = inner.state.operator_r01_r02_v1
    original_saved, original_current = state['read_saved'], state['read_current']

    def attach(value, language):
        mapping = value['mapping']
        retained = inner.state.team_product_journal.retained(mapping['photo_id'], mapping['source_analysis_id'])
        require(retained['record_sha256'] == mapping['source_record_sha256'], 'saved_text_original_native_seal')
        value = {**value, 'codex_assessment_sha256': retained['record']['result']['component_type_assessment_sha256']}
        output = store(mapping['photo_id'], mapping['mapping_id']).saved(value, language)
        qualified()
        # Final context/map/Rn/evidence checks of the original reader are repeated
        # AFTER the source pass; no new call or generation is performed here.
        final = original_saved(mapping['photo_id'], mapping['mapping_id'], value['operator_report']['revision'], language)
        row=store(mapping['photo_id'], mapping['mapping_id']).get(mapping['mapping_id'], value['operator_report']['revision'])
        require(digest(final) == digest(value_without_added(value))
                and (digest(row)if row is not None else None)==output['codex_generated_sha256'], 'saved_text_final_Rn_CAS')
        return output

    def value_without_added(value):
        return {k: v for k, v in value.items() if k != 'codex_assessment_sha256'}

    state['read_saved'] = lambda photo, key, revision, lang: attach(original_saved(photo, key, revision, lang), lang)
    state['read_current'] = lambda photo, key, lang: attach(original_current(photo, key, lang), lang)
    inner.state.product_codex_report_v2 = {'host': host, 'verify': qualified,
        'read_saved': state['read_saved'], 'read_current': state['read_current'],
        'snapshot': reader, 'original_analysis_changed': False}
    # Only append a pinned script tag to the exact named HTML route. No base JS,
    # R01/R02 source, report CSS, model handler or saved report bytes are edited.
    pages = [r for r in inner.routes if getattr(r, 'path', '') == '/operator-multi-roi/{photo}'
             and getattr(r, 'methods', None) == {'GET'}]
    require(len(pages) == 1, 'one_original_named_HTML')
    old = pages[0]; position = inner.router.routes.index(old); previous = old.endpoint

    @inner.get('/operator-multi-roi/{photo}')
    def page(photo: str):
        qualified(); response = previous(photo)
        require(response.status_code == 200 and type(response.body) is bytes
                and response.body.count(b'</body>') == 1 and SCRIPT.encode() not in response.body, 'exact_HTML_append')
        return HTMLResponse(response.body.replace(b'</body>', ('<script src="'+SCRIPT+'"></script></body>').encode()),
                            headers={'Cache-Control': 'no-store'})
    new = inner.router.routes.pop(); inner.router.routes.remove(old); inner.router.routes.insert(position, new)
    return ProductReportAdmission(outer)


class ProductReportAdmission:
    def __init__(self, outer):
        self.outer = outer
    def __getattr__(self, name):
        return getattr(self.outer, name)
    async def __call__(self, scope, receive, send):
        import re
        route = scope.get('path', '')
        if scope['type'] != 'http':
            return await self.outer(scope, receive, send)
        uuid = r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}'
        match = re.fullmatch(PREFIX+'/'+uuid+'/'+uuid+'/(snapshot|generate|status|cancel|saved|text)', route)
        allowed = (match and scope.get('method') in
            {'snapshot': ('GET',), 'generate': ('POST',), 'status': ('GET',),
             'cancel': ('POST',), 'saved': ('GET',), 'text': ('PUT',)}[match.group(1)])
        if not allowed and not (route == SCRIPT and scope.get('method') == 'GET'):
            return await self.outer(scope, receive, send)
        headers = scope.get('headers', [])
        h = {k.lower(): v for k, v in headers}
        if (len(h) != len(headers) or scope.get('client', ('',))[0] not in ('127.0.0.1', '::1')
            or h.get(b'host') != b'127.0.0.1:8908'
            or h.get(b'origin') not in (None, b'http://127.0.0.1:8908')
            or h.get(b'sec-fetch-site') not in (None, b'none', b'same-origin')):
            return await self.outer.reply(send, 403, {'code': 'product_report_local_only'})
        try:
            self.outer.verify()
        except Exception:
            return await self.outer.reply(send, 503, {'code': 'product_report_source_unqualified'})
        return await self.outer.cached.original._shield_team(scope, receive, send)
