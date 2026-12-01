"""Optional Thread/Surface product-report routes in the SAME reviewed host.

The factory supplies qualified recent ORIGINAL readers, not a finite PDF list.
No original model/DB writer, arbitrary upstream URL, process or implicit call.
The existing generated-profile adapter supplies the immutable native snapshot;
the same host SQL request ledger supplies once/UNKNOWN/terminal semantics.
"""
from copy import deepcopy
from html import escape
import json
import os
from pathlib import Path
from threading import RLock
from uuid import UUID

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from .product_codex_report_v5 import (
    MODEL, EFFORT, ProductReportAgent, binding, canonical, digest,
    generation_key, operation_grant, require, validate_generated_wording,
)
from .product_codex_requests_v3 import ProductCall, Requests
from .product_codex_transport_v3 import ProductCodexTransport
from .product_original_profile_handoff_v5 import RecentOriginalResults
from .product_original_profile_report_v2 import render_profile_fragment
from .product_profile_read_phase_v1 import ProfileReadPhase

ROOT = Path(__file__).resolve().parents[1]
SELF = 'mnc_harness/product_codex_profile_api_v12.py'
JS = 'mnc_harness/roi_inspection_static/product-codex-profile-v7.js'
SCRIPT = '/product-codex-profile-v7.js'
PREFIX = '/api/product-profile-reports'
PAGE = '/product-profile-reports'
PROFILES = ('thread', 'surface', 'team-followup')
POLICY_PROFILE = {'thread':'thread','surface':'surface','team-followup':'team-amf-anmf'}
ORIGINAL_UI = {'thread':'http://127.0.0.1:8801/','surface':'http://127.0.0.1:8901/','team-followup':'/photo-registration'}
FILES = (SELF, JS, 'mnc_harness/product_codex_report_v5.py',
    'mnc_harness/product_codex_requests_v3.py', 'mnc_harness/product_codex_transport_v3.py',
    'mnc_harness/product_codex_worker_v3.py', 'mnc_harness/product_original_profile_report_v2.py',
    'mnc_harness/product_original_profile_handoff_v5.py',
    'mnc_harness/product_profile_read_phase_v1.py')
NATIVE = (Path(os.environ['APPDATA']) if os.environ.get('APPDATA') else Path.home()/'AppData'/'Roaming') / 'npm/node_modules/@openai/codex/node_modules/@openai/codex-win32-x64/vendor/x86_64-pc-windows-msvc/bin/codex.exe'
AUTH_HOME = Path.home()/'.codex'


def identity(value):
    require(type(value) is str and str(UUID(value)) == value, 'profile_selection_identity')
    return value


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'duplicate_profile_request_key')
        value[key] = item
    return value


def saved_presentation(saved, language):
    """Code-owned authorship labels on a COPY; stored text and CAS stay raw."""
    require(type(saved)is dict and language in ('ko','vi') and type(saved.get('html'))is str,
        'saved_profile_presentation_input')
    revision=saved.get('report_revision')
    require(type(revision)is int and 1<=revision<=1000000,'saved_profile_presentation_Rn')
    provenance=saved.get('generated_provenance')
    require(type(provenance)is dict and provenance.get('kind')in
        ('product_Codex_generated_not_operator_authored','operator_edited_generated_text'),
        'saved_profile_presentation_authorship')
    if provenance['kind']=='operator_edited_generated_text':
        actor=provenance.get('actor_declaration')
        require(type(actor)is str and 0<len(actor.strip())<=80,'saved_profile_presentation_actor')
        label=('작업자 수정'if language=='ko'else'Người vận hành chỉnh sửa')+' · '+actor
    else:
        label='제안 문안'if language=='ko'else'Nội dung đề xuất'
    label=('문안 R'if language=='ko'else'Nội dung R')+str(revision)+' · '+label
    value=deepcopy(saved)
    value['html']='<p class="product-profile-authorship">'+escape(label)+'</p>'+saved['html']
    return value


# The base API middleware writes DENY after a route response. Apply this exact
# read-only preview policy at the final ASGI boundary, never to another route.
# CSP frame-ancestors permits ONLY the registered loopback parent. The child
# keeps an opaque sandbox origin and has no scripts, forms, requests or frames.
BASE_DOCUMENT_POLICY = b"default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'"
NATIVE_PREVIEW_POLICY = b"default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'; connect-src 'none'; frame-src 'none'; frame-ancestors http://127.0.0.1:8908; sandbox"


def native_preview_response_send(send):
    async def guarded(message):
        if message.get('type') == 'http.response.start' and message.get('status') == 200:
            headers = message.get('headers')
            require(type(headers) is list and all(type(h) in (tuple,list) and len(h)==2
                and type(h[0]) is bytes and type(h[1]) is bytes for h in headers),
                'native_preview_response_header_shape')
            policies = [v for k,v in headers if k.lower()==b'content-security-policy']
            kinds = [v for k,v in headers if k.lower()==b'content-type']
            require(policies == [BASE_DOCUMENT_POLICY] and len(kinds)==1
                and kinds[0].lower()==b'text/html; charset=utf-8',
                'native_preview_expected_base_policy_and_HTML')
            changed = [(k,v) for k,v in headers if k.lower()!=b'content-security-policy']
            changed.append((b'content-security-policy',NATIVE_PREVIEW_POLICY))
            message = {**message,'headers':changed}
        await send(message)
    return guarded


class ProfileOperations:
    """Closed callbacks/ledger bridge; no HTTP or process work at construction.

    Each approved profile has its own closed grant/namespace, but Requests uses
    the SAME repo global active singleton and binding-once index as Team.
    """
    def __init__(self, *, repo, service_owner, grants, read_pin, verify, source_pins,
                 handoff_factory, team_followup_factory, transport_builder, render_document, renderer,
                 authorized=False):
        require(authorized is True and type(grants) is dict and set(grants) <= set(PROFILES),
                'explicit_original_profile_scope')
        require(all(callable(x) for x in (read_pin, verify, handoff_factory, transport_builder,
                                         render_document, renderer)), 'trusted_profile_composition')
        self.repo, self.service_owner = repo, identity(service_owner)
        self.read_pin, self.verify = read_pin, verify
        self.sources, self.store_identity = digest(source_pins), digest({'bundle_database':str(repo.path.resolve())})
        self.transport, self.render_document, self.renderer = transport_builder, render_document, renderer
        self.lock, self.selected, self.hosts, self.ledgers = RLock(), {}, {}, {}
        self.grants = {profile:(ref, read_pin(ref)) for profile,ref in grants.items()}
        self.handoff = handoff_factory(self.commit_generated)
        require(callable(team_followup_factory),'source_bound_Team_followup_factory')
        self.team_followup = team_followup_factory(self.commit_generated)
        require(callable(self.team_followup),'source_bound_Team_followup_resolver')
        require(isinstance(self.handoff, RecentOriginalResults), 'checked_recent_original_handoff')
        with repo.lock,repo.connect()as connection:
            connection.execute('CREATE TABLE IF NOT EXISTS profile_codex_selections_v1('
                'profile TEXT NOT NULL,token TEXT NOT NULL,body TEXT NOT NULL,sha TEXT NOT NULL,'
                'PRIMARY KEY(profile,token))')

    def checked_grant(self, profile):
        require(profile in self.grants, 'profile_operating_grant_not_registered')
        self.verify(); ref, raw = self.grants[profile]
        require(self.read_pin(ref) == raw, 'same_profile_grant')
        grant = json.loads(raw)
        return operation_grant(grant, service_owner=self.service_owner, source_group_sha256=self.sources,
            store_identity_sha256=self.store_identity, profile=POLICY_PROFILE[profile],
            prompt_version='original-profile-report-v1', evidence_revision=grant['evidence_revision'])

    def select(self, profile, token):
        require(profile in PROFILES, 'registered_profile'); identity(token)
        with self.repo.lock,self.repo.connect()as connection:
            retained=connection.execute('SELECT body,sha FROM profile_codex_selections_v1 '
                'WHERE profile=? AND token=?',(profile,token)).fetchone()
        fixed=self.repo.decoded(retained)if retained is not None else None
        key=(profile,token)
        # Cache only the immutable callback capability, never a native proof.
        # Do not nest this object lock around the repo lock below.
        with self.lock:
            cached=self.selected.get(key)
        if cached is not None:
            require(retained is not None and cached['fixed_reader_identity']==fixed,
                'same_durable_cached_original_selection')
            cb=cached
        elif retained is not None:
            cb=self.team_followup(token,fixed)if profile=='team-followup'else self.handoff.restore(profile,token,fixed)
        else:
            cb=self.team_followup(token,None)if profile=='team-followup'else self.handoff.select(profile, token)
        require(cb['repo'] is self.repo and cb['profile'] == POLICY_PROFILE[profile] and cb['selected_key'] == token
            and type(cb['fixed_reader_identity']) is dict and cb['store'].reader.selection
                == cb['fixed_reader_identity']['selection'], 'same_host_selected_original_callbacks')
        expected_native={'thread':('thread-conditional',),'surface':('surface-native9',),
                         'team-followup':('team-amf','team-anmf')}[profile]
        require(cb['native_profile']in expected_native
            and cb['store'].reader.profile==cb['native_profile']
            and cb['original_database_writes']is False and cb['model_or_transport_authority']is False,
            'native_namespace_readonly_callback_contract')
        identity(cb['selected_photo'])
        fixed=cb['fixed_reader_identity']
        require(len(canonical(fixed))<=16384,'bounded_selected_native_identity')
        # Durable internal selection, not a visitor-supplied path/owner/seal.
        # Allows exact historical Rn after the original recent-50 window moves.
        with self.repo.lock,self.repo.connect()as connection:
            connection.execute('BEGIN IMMEDIATE')
            previous=connection.execute('SELECT body,sha FROM profile_codex_selections_v1 '
                'WHERE profile=? AND token=?',(profile,token)).fetchone()
            if previous is None:
                require(cached is None,'cached_original_selection_row_required')
                connection.execute('INSERT INTO profile_codex_selections_v1 VALUES(?,?,?,?)',
                    (profile,token,canonical(fixed).decode(),digest(fixed)))
            else:
                require(self.repo.decoded(previous)==fixed,'same_durable_original_selection')
        if cached is not None:
            # All endpoints still perform their original native/source/owner
            # reads and final CAS. This return skips reconstruction only.
            return cached
        key = (profile, token)
        with self.lock:
            if key in self.selected:
                old = self.selected[key]
                require(old['subject_identity'] == cb['subject_identity']
                    and old['fixed_reader_identity'] == cb['fixed_reader_identity'], 'immutable_selected_profile_reader')
                return old
            # Only this object cache is bounded. It never denies a new photo.
            if len(self.selected) >= 50:
                self.selected.pop(next(iter(self.selected)))
            self.selected[key] = cb
        return cb

    def host(self, profile):
        with self.lock:
            grant = self.checked_grant(profile)
            if profile in self.hosts:
                return self.hosts[profile]
            scope = {key:grant[key] for key in ('owner','profile','store_identity_sha256','source_group_sha256',
                'model','reasoning_effort','prompt_version','evidence_revision','transport_fingerprint')}
            ledger = Requests(self.repo, scope, service_owner=self.service_owner)
            self.ledgers[profile] = ledger

            def admit(photo, token, expected):
                admitted_grant=self.checked_grant(profile); cb = self.select(profile, token)
                require(photo == cb['selected_photo'], 'selected_original_photo')
                require(cb['prompt_version']==admitted_grant['prompt_version']
                    and cb['evidence_revision']==admitted_grant['evidence_revision'], 'profile_prompt_before_claim')
                prepared = cb['prepare_input'](cb['read_current'](photo,token)['snapshot'])
                require(prepared['binding'] == binding(expected), 'profile_current_before_once_claim')
                return prepared

            def agent(photo, token):
                cb = self.select(profile, token)
                return ProductReportAgent(registration=self.grants[profile][0], read_pin=self.read_pin,
                    verify_sources=self.verify, read_current=lambda:cb['read_current'](photo,token)['snapshot'],
                    transport_builder=self.transport,
                    append_generated=lambda prepared,validated,provenance:self.promote(
                        profile,token,prepared,validated,provenance),
                    service_owner=self.service_owner, source_group_sha256=self.sources,
                    store_identity_sha256=self.store_identity, prepare_input=cb['prepare_input'],
                    validate_output=cb['validate_output'], profile=POLICY_PROFILE[profile],
                    prompt_version=cb['prompt_version'], evidence_revision=cb['evidence_revision'])
            host = ProductCall(agent, requests=ledger, admit=admit)
            self.hosts[profile] = host
            return host

    def commit_generated(self, profile, connection, result):
        """Factory passes this callback to compose_profile_callbacks.

        Called inside the original host SQL transaction and the host promotion
        lock; a raised CAS rolls back generated Rn AND terminal/active release.
        """
        host, ledger = self.hosts[profile], self.ledgers[profile]
        require(host.current is not None and host.current['agent'] is not None
            and host.current['agent'].owned_status == 'closed' and not host.stop.is_set(),
            'profile_real_cleanup_before_commit')
        prior = ledger._get(connection, host.current['request']['attempt'])
        require(prior is not None and prior['cancel_requested'] is False, 'profile_cancel_before_Rn_commit')
        ledger.advance_in(connection, host.current['request']['attempt'], state=result['state'],
            terminal=True, result=result, closure='owned_cleanup_verified')

    def promote(self, profile, token, prepared, validated, provenance):
        host = self.hosts[profile]
        with host.lock:
            require(not host.stop.is_set() and host.current is not None
                and host.current['request']['key'] == token and host.current['agent'] is not None
                and host.current['agent'].owned_status == 'closed', 'exact_profile_promotion_owner')
            durable = self.ledgers[profile].get(host.current['request']['attempt'])
            require(durable is not None and durable['cancel_requested'] is False, 'profile_durable_cancel_CAS')
            cb = self.select(profile,token)
            result = cb['append_generated'](prepared,validated,{**provenance,
                'operation_request':{'scope_sha256':self.ledgers[profile].namespace,
                    'attempt':host.current['request']['attempt'],'binding_key':generation_key(prepared)}})
            host.current['promotion_committed'] = True
            return result

    def snapshot(self, profile, token):
        cb = self.select(profile,token)
        native = cb['read_current'](cb['selected_photo'],token)['snapshot']
        value = {'binding':deepcopy(native['binding']), 'binding_sha256':digest(native['binding']), 'current':native['current'],
            'original_result_summary':deepcopy(native['original_result_summary']),
            'regions':deepcopy(native['regions']), 'generation_enabled':False,
            'binding_already_claimed':False, 'original_request':None, 'active_request':None,
            'operation_active':False, 'operation_scope':None, 'binding_once_key':None}
        host = self.host(profile); ledger = self.ledgers[profile]
        if native['current'] is True:
            prepared = cb['prepare_input'](native)
            once = generation_key(prepared)
        else:
            # Lookup identity ONLY, never a prepared/generation-qualified input.
            # Use the same original-profile facts projection without asserting
            # current=True. This keeps old UNKNOWN status/cancel reachable.
            facts = {name:deepcopy(native[name]) for name in
                ('profile','original_result_summary','regions','evidence')}
            once = generation_key({'profile':cb['profile'],'binding':native['binding'],
                'facts_sha256':digest(facts),'prompt_version':cb['prompt_version']})
        original, active = ledger.by_binding(once), ledger.active()
        def descriptor(record):
            if record is None or record.get('foreign_registered_operation'):
                return None
            request = record['original']['request']
            return {'idempotency_key':request['attempt'],'mapping_id':request['key'],
                    'status':ledger.public(record)}
        own = active if active and not active.get('foreign_registered_operation') and active['original']['request']['photo'] == cb['selected_photo'] and active['original']['request']['key'] == token else None
        return {**value, 'original_request':descriptor(original),'active_request':descriptor(own),
            'operation_active':active is not None, 'operation_scope':ledger.namespace,
            'binding_once_key':once, 'generation_enabled':native['current'] is True and not ledger.has_binding(once) and active is None,
            'binding_already_claimed':ledger.has_binding(once)}

    def saved(self, profile, token, revision, language):
        cb = self.select(profile,token)
        phase = ProfileReadPhase(cb,profile=profile,revision=revision,language=language,
            verify=self.verify,render_fragment=render_profile_fragment)
        value = phase.saved_value()
        presented = saved_presentation(value,language)
        phase.finish()  # Fresh source/owner/native and selected generated-row CAS.
        row = phase.row
        return {'report_revision':revision,'current':value['current'],'html':presented['html'],
            'text':deepcopy(row['validated']),'text_origin':row['provenance']['kind'],
            'actor_declaration':row['provenance'].get('actor_declaration')}

    def pdf(self, profile, token, revision, language):
        cb = self.select(profile,token)
        phase = ProfileReadPhase(cb,profile=profile,revision=revision,language=language,
            verify=self.verify,render_fragment=render_profile_fragment)
        value = phase.saved_value()
        document = self.render_document(cb,saved_presentation(value,language),language,read_phase=phase)
        require(type(document) is bytes, 'self_contained_profile_document')
        data = self.renderer(document)
        cleanup = self.renderer.last_receipt['cleanup']
        require(type(data) is bytes and data.startswith(b'%PDF-') and cleanup.get('cleanup_verified') is True
            and type(cleanup.get('remaining_processes')) is int and cleanup['remaining_processes'] == 0,
            'profile_PDF_exact_owned_cleanup')
        phase.finish()  # Fresh original proof after exact owned renderer cleanup.
        return data

    def native_document(self,profile,token,language,revision=None):
        cb = self.select(profile,token)
        phase = ProfileReadPhase(cb,profile=profile,revision=revision,language=language,
            verify=self.verify,render_fragment=render_profile_fragment)
        value = phase.native_value()
        document = self.render_document(cb,value,language,read_phase=phase)
        require(type(document)is bytes and 0<len(document)<=64*1024**2
            and all(token not in document.lower()for token in
                (b'<script',b'<iframe',b'<form',b'<base',b'<link')),'readonly_native_static_document')
        phase.finish()
        return document

    def cancel_existing(self, profile, token, attempt):
        """STOP only this service's already registered exact request/child.

        Cancellation cannot start/reconstruct a host, read native model inputs,
        or wait for a model/source replay. Generation, saved reads and final CAS
        retain their original verification. Foreign/UNKNOWN owners stay blocked.
        """
        require(profile in PROFILES, 'registered_cancel_profile')
        token, attempt = identity(token), identity(attempt)
        with self.lock:
            host, ledger = self.hosts.get(profile), self.ledgers.get(profile)
        require(host is not None and ledger is not None and host.requests is ledger,
                'cancel_existing_host_only')
        record = ledger.get(attempt)
        require(record is not None
                and record['original']['claimed_service_owner'] == self.service_owner
                and record['original']['request']['key'] == token,
                'cancel_exact_current_service_request')
        if not record['terminal']:
            current = host.current
            require(current is not None and current['request']['attempt'] == attempt
                    and current['request']['key'] == token,
                    'cancel_exact_live_registered_operation')
        return host.cancel(record['original']['request']['photo'], token, attempt)

    def drain(self):
        with self.lock:
            hosts = list(self.hosts.values())
        # Always visit every owned controller; do not short circuit cancellation.
        states = [host.drain() for host in hosts]
        return all(states)


def install_profile_reports(outer, *, grants, read_pin, verify, source_pins, handoff_factory,
                            repo, render_document, renderer, team_followup_factory, authorized=False):
    require(authorized is True and outer.app is outer.cached.original.app
        and outer.gate is outer.cached.original.gate and outer.tasks is outer.cached.original.tasks,
        'same_counted_profile_app')
    inner = outer.app
    require(not hasattr(inner.state,'product_codex_profiles_v2'), 'profile_install_once')
    pins = {str((ROOT/row['path']).resolve()):row for row in source_pins}
    require(len(pins) == len(FILES) == len(source_pins)
        and set(pins) == {str(ROOT/name) for name in FILES}, 'exact_profile_source_group')
    def qualified():
        verify()
        for row in pins.values():read_pin(row)
    qualified()
    def transport(grant,folder):
        return ProductCodexTransport(folder,NATIVE,auth_home=AUTH_HOME,model=MODEL,reasoning_effort=EFFORT,
            execution_enabled=True,timeout_seconds=grant['request_wait_seconds'],memory_limit_mb=8192)
    operations = ProfileOperations(repo=repo,service_owner=outer.session_id,grants=grants,
        read_pin=read_pin,verify=qualified,source_pins=source_pins,handoff_factory=handoff_factory,
        transport_builder=transport,team_followup_factory=team_followup_factory,render_document=render_document,renderer=renderer,authorized=True)

    def local(request):
        if (not request.client or request.client.host not in ('127.0.0.1','::1')
            or request.headers.get('host') != '127.0.0.1:8908'
            or request.headers.get('origin') not in (None,'http://127.0.0.1:8908')
            or request.headers.get('sec-fetch-site') not in (None,'none','same-origin')):
            raise HTTPException(403,detail='profile_report_local_only')
    def read_query(request,keys):
        local(request)
        if len(request.query_params.multi_items()) != len(request.query_params) or set(request.query_params) != keys:
            raise HTTPException(422)
    def language(request):
        lang = request.query_params.get('lang')
        if lang not in ('ko','vi'):raise HTTPException(422)
        return lang
    def revision(request):
        value=request.query_params.get('revision','')
        if not value.isascii() or not value.isdigit() or not 1 <= len(value) <= 7 or str(int(value)) != value or not 1 <= int(value) <= 1000000:
            raise HTTPException(422)
        return int(value)
    def reply(fn):
        try:qualified();return JSONResponse(fn(),headers={'Cache-Control':'no-store'})
        except (ValueError,TypeError,KeyError,AttributeError):
            raise HTTPException(409,detail='profile_report_changed_read_original_request') from None
    async def payload(request,keys):
        local(request)
        if request.url.query or request.headers.get('content-type','').split(';')[0] != 'application/json':raise HTTPException(422)
        raw=bytearray()
        async for piece in request.stream():
            raw.extend(piece)
            if len(raw)>256*1024:raise HTTPException(413)
        try:
            value=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in()).throw(ValueError()))
            require(type(value)is dict and set(value)==keys,'closed_profile_HTTP');return value
        except (ValueError,UnicodeError,TypeError):raise HTTPException(422)from None

    @inner.get(PAGE+'/{profile}')
    def recent(profile:str,request:Request):
        read_query(request,{'lang'});lang=language(request);qualified()
        try:body=('<a href="/photo-registration">'+('사진 등록 화면'if lang=='ko'else'Giao diện đăng ký ảnh')+'</a>')if profile=='team-followup'else operations.handoff.render_recent(profile,lang)
        except (ValueError,KeyError,TypeError):raise HTTPException(409,detail='original_profile_unavailable')from None
        return HTMLResponse('<!doctype html><meta charset="utf-8"><a href="/product-start">'
            +('품목 선택'if lang=='ko'else'Chọn sản phẩm')+'</a>'+body,headers={'Cache-Control':'no-store'})

    @inner.get(PAGE+'/{profile}/{token}')
    def page(profile:str,token:str,request:Request):
        read_query(request,{'lang'});lang=language(request);qualified();cb=operations.select(profile,token)
        labels=('원 검사 결과와 문안','문안 읽기','원인·조치 문안 생성','생성 상태','새 문안 취소','수정 문안 저장','작업자','보고서 차수','PDF 다운로드')if lang=='ko'else(
            'Kết quả gốc và nội dung','Đọc nội dung','Tạo nội dung','Trạng thái','Hủy nội dung mới','Lưu bản sửa','Người sửa','Phiên bản','Tải PDF')
        buttons=''.join('<button id="'+key+'" type="button">'+escape(text)+'</button>'for key,text in zip(('read','generate','status','cancel','save'),labels[1:6]))
        body=('<!doctype html><html lang="'+lang+'"><head><meta charset="utf-8"><title>'+escape(labels[0])+'</title></head><body>'
            '<main id="profileReport" data-profile="'+profile+'" data-selection="'+token+'" data-photo="'+cb['selected_photo']+'">'
            '<h1 id="title">'+escape(labels[0])+'</h1><a id="originalLink" href="'+ORIGINAL_UI[profile]+'">'
            +('원 검사 화면'if lang=='ko'else'Giao diện kiểm tra gốc')+'</a>'
            '<a href="/product-start">'+('품목 선택'if lang=='ko'else'Chọn sản phẩm')+'</a>'
            '<label>KO/VI <select id="lang"><option value="ko"'+(' selected'if lang=='ko'else'')+'>KO</option><option value="vi"'+(' selected'if lang=='vi'else'')+'>VI</option></select></label>'
            '<p id="originalSummary"></p><iframe id="nativePreview" sandbox="" title="'+escape(labels[0])+'" referrerpolicy="no-referrer" style="width:100%;height:650px;border:1px solid #ccc"></iframe>'
            +buttons+'<label><span id="authorLabel">'+escape(labels[6])+'</span><input id="author" maxlength="80"></label>'
            '<label><span id="versionLabel">'+escape(labels[7])+'</span><input id="versions" type="number" min="1" max="1000000" step="1"></label><button id="saved" type="button">'+escape(labels[1])+'</button>'
            '<a id="pdf" hidden>'+escape(labels[8])+'</a><p id="message" role="status"></p><section id="editor"></section><section id="content"></section>'
            '</main><script src="'+SCRIPT+'"></script></body></html>')
        return HTMLResponse(body,headers={'Cache-Control':'no-store'})

    @inner.get(PREFIX+'/{profile}/{token}/snapshot')
    def snapshot(profile:str,token:str,request:Request):
        read_query(request,set());return reply(lambda:operations.snapshot(profile,token))
    @inner.post(PREFIX+'/{profile}/{token}/generate')
    async def generate(profile:str,token:str,request:Request):
        value=await payload(request,{'expected_binding','idempotency_key'})
        def action():
            cb=operations.select(profile,token)
            return operations.host(profile).start(cb['selected_photo'],token,value['expected_binding'],value['idempotency_key'])
        return await run_in_threadpool(reply,action)
    @inner.get(PREFIX+'/{profile}/{token}/status')
    def status(profile:str,token:str,request:Request):
        read_query(request,{'attempt'})
        def action():
            host=operations.host(profile);attempt=identity(request.query_params['attempt'])
            record=operations.ledgers[profile].get(attempt)
            require(record is not None and record['original']['request']['key']==identity(token),'exact_durable_profile_request')
            return host.exact(record['original']['request']['photo'],token,attempt)
        return reply(action)
    @inner.post(PREFIX+'/{profile}/{token}/cancel')
    async def cancel(profile:str,token:str,request:Request):
        value=await payload(request,{'idempotency_key'})
        try:
            # Payload/local boundary and exact durable ownership still apply.
            # This safety-only STOP must not queue behind original-model proof.
            result=operations.cancel_existing(profile,token,value['idempotency_key'])
            return JSONResponse(result,headers={'Cache-Control':'no-store'})
        except (ValueError,TypeError,KeyError,AttributeError):
            raise HTTPException(409,detail='profile_exact_owned_cancel_unavailable')from None
    @inner.put(PREFIX+'/{profile}/{token}/text')
    async def edit(profile:str,token:str,request:Request):
        value=await payload(request,{'expected_binding','text','actor'})
        def action():
            # Admission for NEW edits only. Saved historical wording is never
            # rewritten/rejected by the new style guard.
            validate_generated_wording(value['text'])
            return operations.select(profile,token)['edit'](value['expected_binding'],value['text'],value['actor'])
        return await run_in_threadpool(reply,action)
    @inner.get(PREFIX+'/{profile}/{token}/saved')
    def saved(profile:str,token:str,request:Request):
        read_query(request,{'revision','lang'});rn=revision(request);lang=language(request)
        return reply(lambda:operations.saved(profile,token,rn,lang))
    @inner.get(PREFIX+'/{profile}/{token}/pdf')
    def pdf(profile:str,token:str,request:Request):
        read_query(request,{'revision','lang'});rn=revision(request);lang=language(request);qualified()
        try:data=operations.pdf(profile,token,rn,lang)
        except (ValueError,TypeError,KeyError,AttributeError):raise HTTPException(409,detail='profile_saved_PDF_changed')from None
        return Response(data,media_type='application/pdf',headers={'Cache-Control':'no-store',
            'Content-Disposition':'attachment; filename="inspection-report-R'+str(rn)+'-'+lang+'.pdf"'})
    @inner.get(PREFIX+'/{profile}/{token}/native')
    def native(profile:str,token:str,request:Request):
        keys=set(request.query_params)
        if keys not in ({'lang'},{'lang','revision'}):raise HTTPException(422)
        read_query(request,keys);lang=language(request);rn=revision(request)if 'revision'in keys else None
        qualified()
        try:data=operations.native_document(profile,token,lang,rn)
        except (ValueError,TypeError,KeyError,AttributeError):raise HTTPException(409,detail='native_profile_preview_changed')from None
        return Response(data,media_type='text/html',headers={'Cache-Control':'no-store',
            'X-Content-Type-Options':'nosniff','Content-Security-Policy':
            NATIVE_PREVIEW_POLICY.decode('ascii')})
    @inner.get(SCRIPT)
    def script():
        qualified();return Response(read_pin(pins[str(ROOT/JS)]),media_type='text/javascript',headers={'Cache-Control':'no-store'})

    original=outer.cached.original;previous_drain=original.controller_state
    def drain_state():
        before=previous_drain();idle=operations.drain()
        return {**before,'query_controller_idle':before['query_controller_idle']is True and idle,
                'product_Codex_profiles_idle':idle}
    original.controller_state=drain_state
    inner.state.product_codex_profiles_v2={'operations':operations,'verify':qualified,
        'original_model_authority':False,'original_database_writes':False}
    # Same original named page: only a source-pinned GET navigation helper.
    pages=[r for r in inner.routes if getattr(r,'path','')=='/operator-multi-roi/{photo}'
        and getattr(r,'methods',None)=={'GET'}]
    require(len(pages)==1,'one_profile_followup_named_HTML')
    old=pages[0];position=inner.router.routes.index(old);previous=old.endpoint
    @inner.get('/operator-multi-roi/{photo}')
    def named_page(photo:str):
        qualified();response=previous(photo)
        require(response.status_code==200 and type(response.body)is bytes
            and response.body.count(b'</body>')==1 and SCRIPT.encode()not in response.body,
            'profile_followup_exact_HTML_append')
        return HTMLResponse(response.body.replace(b'</body>',
            ('<script src="'+SCRIPT+'"></script></body>').encode()),headers={'Cache-Control':'no-store'})
    new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(position,new)
    return ProfileAdmission(outer)


class ProfileAdmission:
    def __init__(self,outer):self.outer=outer
    def __getattr__(self,name):return getattr(self.outer,name)
    async def __call__(self,scope,receive,send):
        import re
        if scope['type']!='http':return await self.outer(scope,receive,send)
        route=scope.get('path','');method=scope.get('method');uuid=r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}'
        page=re.fullmatch(PAGE+r'/(thread|surface|team-followup)(?:/'+uuid+')?',route)
        api=re.fullmatch(PREFIX+r'/(thread|surface|team-followup)/'+uuid+r'/(snapshot|generate|status|cancel|saved|text|pdf|native)',route)
        allowed=(page and method=='GET')or(route==SCRIPT and method=='GET')or(api and method in {
            'snapshot':('GET',),'generate':('POST',),'status':('GET',),'cancel':('POST',),
            'saved':('GET',),'text':('PUT',),'pdf':('GET',),'native':('GET',)}[api.group(2)])
        if not allowed:return await self.outer(scope,receive,send)
        headers=scope.get('headers',[]);h={k.lower():v for k,v in headers}
        if(len(h)!=len(headers)or scope.get('client',('',))[0]not in('127.0.0.1','::1')
            or h.get(b'host')!=b'127.0.0.1:8908'or h.get(b'origin')not in(None,b'http://127.0.0.1:8908')
            or h.get(b'sec-fetch-site')not in(None,b'none',b'same-origin')):
            return await self.outer.reply(send,403,{'code':'profile_report_local_only'})
        if api is not None and api.group(2)=='cancel' and method=='POST':
            # Exact-owner cleanup only: no model/reader creation or admission.
            # Reaches the closed endpoint even while normal source proof waits
            # or admission drains; its existing controller owns child cleanup.
            return await self.outer.app(scope,receive,send)
        try:self.outer.verify()
        except Exception:return await self.outer.reply(send,503,{'code':'profile_report_source_unqualified'})
        native_preview = api is not None and api.group(2)=='native' and method=='GET'
        selected_send = native_preview_response_send(send) if native_preview else send
        return await self.outer.cached.original._shield_team(scope,receive,selected_send)
