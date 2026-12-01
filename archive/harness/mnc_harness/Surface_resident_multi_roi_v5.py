"""Confirmed named regions over the original resident whole-image Surface engine.

Fresh-photo requests use the unchanged journal/CAS/controller. Region mapping is
an explicit whole-image result projection, never independent region inference.
"""
from copy import deepcopy
from pathlib import Path
import json
import sqlite3
from threading import RLock

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .manual_roi import canonical, digest
from .product_multi_roi_v1 import identity, require
from .Surface_resident_factory_v5 import create_app as resident_app
from .Surface_resident_parent_v1 import checked, pin, path

SELF = 'mnc_harness/Surface_resident_multi_roi_v5.py'
CLI = 'tools/run-Surface-resident-multi-roi-v6.py'
BUNDLE = (
    'mnc_harness/product_multi_roi_v1.py',
    'mnc_harness/product_multi_roi_api_v5.py',
    'mnc_harness/roi_inspection_static/product-multi-roi-v5.js',
    'mnc_harness/roi_inspection_static/product-multi-roi-v2.css',
    'mnc_harness/roi_inspection_static/product-operator-roi-v1.js',
    'mnc_harness/roi_inspection_static/product-operator-roi-v1.css',
)
ENTRY = 'mnc_harness/roi_inspection_static/product-multi-roi-entry-v1.js'
CONNECTION = 'mnc_harness/roi_inspection_static/Surface-resident-connection-v1.js'


class Begin(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: str = Field(pattern=r'^surface$')
    inspection_id: str
    bundle_revision: StrictInt = Field(ge=1)
    expected_context_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')


class ConfirmedBundleQuery:
    def __init__(self, app, *, owner, verify):
        self.owner, self.verify = owner, verify
        self.repo = app.state.product_multi_roi_v1['store']
        self.bridge = app.state.product_multi_roi_v1['bridge']
        self.controller = app.state.Surface_resident_controller
        require(self.controller.session.owner == owner, 'resident_bundle_same_owner')
        self.lock = RLock()
        self.path = self.repo.path.parent/'operator-resident-multi-roi-query-v1.sqlite3'
        with sqlite3.connect(self.path) as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS attempt(
              binding TEXT PRIMARY KEY,body TEXT NOT NULL,sha TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS event(
              number INTEGER PRIMARY KEY AUTOINCREMENT,binding TEXT NOT NULL,
              body TEXT NOT NULL,sha TEXT NOT NULL);''')
        self.old_begin = self.controller.begin
        self.old_invoke = self.controller.invoke
        self.controller.begin = self.reject_legacy_begin
        self.controller.invoke = self.invoke

    def reject_legacy_begin(self, *_args, **_kwargs):
        raise ValueError('resident_confirmed_named_bundle_begin_required')

    def event(self, key, value):
        with sqlite3.connect(self.path) as c:
            c.execute('INSERT INTO event(binding,body,sha) VALUES(?,?,?)',
                      (key, canonical(value), digest(value)))

    def begin(self, value):
        self.verify()
        photo = identity(value.inspection_id)
        with self.lock, self.repo.lock, self.controller.lock:
            context = self.bridge.context(photo)
            bundle = self.repo.get(photo)
            require(bundle is not None and bundle['confirmation'] is not None
                    and len(bundle['regions']) >= 2 and bundle['revision'] == value.bundle_revision
                    and bundle['context'] == context and digest(context) == value.expected_context_sha256,
                    'resident_current_confirmed_bundle_required')
            require(context['original_request_sha256'] is not None,
                    'resident_original_fullframe_confirmation_required')
            # Existing retained analyses are connected by the separate mapping UI.
            # This route never silently reruns an old confirmed model request.
            require(self.bridge.journal.history(photo)['items'] == [],
                    'resident_fresh_photo_required_use_retained_mapping_for_existing_result')
            from .casting_head512_image_api_v12 import AssessmentCAS
            cas = AssessmentCAS(expected_revision=context['source_inspection_revision'],
                expected_roi_version=context['source_ROI_version'],
                expected_review_revision=context['source_review_revision'])
            bound = self.controller.resolve(photo, cas)
            require(digest(bound['request']) == context['original_request_sha256'],
                    'resident_same_original_wholeframe_request')
            capture = {'owner_session_id': self.owner, 'photo_id': photo,
                       'bundle': deepcopy(bundle), 'context_sha256': digest(context),
                       'CAS': cas.model_dump(), 'original_request_sha256': digest(bound['request'])}
            key = digest({'photo': photo, 'context': context, 'bundle': bundle})
            with sqlite3.connect(self.path) as c:
                c.execute('BEGIN IMMEDIATE')
                require(c.execute('SELECT 1 FROM attempt WHERE binding=?',(key,)).fetchone() is None,
                        'resident_bundle_attempt_consumed_no_automatic_retry')
                c.execute('INSERT INTO attempt VALUES(?,?,?)', (key,canonical(capture),digest(capture)))
            try:
                row = self.old_begin(photo, cas)
                require(row.get('token') is not None, 'resident_new_query_token_required')
                self.event(key, {'phase':'reserved','query':row,'capture_sha256':digest(capture)})
                return {'query':row,'CAS':cas.model_dump()}
            except BaseException as error:
                self.event(key,{'phase':'reservation_failed_no_retry','error_type':type(error).__name__})
                raise

    def capture(self, token):
        # Only the exact active controller request can select the private capture.
        row = self.controller.current
        require(row is not None and row['token'] == token, 'resident_exact_active_token')
        with sqlite3.connect(self.path) as c:
            values = c.execute('SELECT binding,body,sha FROM event ORDER BY number DESC').fetchall()
            hits = []
            for key, body, sha in values:
                event = json.loads(body)
                require(digest(event) == sha, 'resident_bundle_event_integrity')
                if event.get('phase') == 'reserved' and event['query']['token'] == token:
                    hits.append((key,event))
            require(len(hits) == 1, 'resident_one_reserved_capture')
            key, event = hits[0]
            body, sha = c.execute('SELECT body,sha FROM attempt WHERE binding=?',(key,)).fetchone()
        value = json.loads(body)
        require(digest(value) == sha == event['capture_sha256']
                and value['owner_session_id'] == self.owner, 'resident_exact_private_capture')
        return key, value

    def invoke(self, photo, payload, token):
        self.verify()
        with self.lock, self.repo.lock, self.controller.lock:
            key, capture = self.capture(token)
            require(photo == capture['photo_id'] and payload.model_dump() == capture['CAS'],
                    'resident_bundle_exact_photo_CAS')
            require(self.repo.get(photo) == capture['bundle']
                    and digest(self.bridge.context(photo)) == capture['context_sha256']
                    and digest(self.controller.current['request']) == capture['original_request_sha256'],
                    'resident_bundle_changed_before_original_engine')
        result = self.old_invoke(photo, payload, token)
        with self.controller.lock:
            closed = self.controller.completed.get(token)
            require(closed is not None and closed['closure_verified'] is True
                    and closed['result_promoted'] is True
                    and closed['closure_kind'] == 'request_quiescent_session_resources_retained',
                    'resident_strict_quiescent_original_success')
        try:
            analysis = identity(result['record']['assessment_id'])
            source = self.bridge.source(photo, analysis)
            require(source['original_request_sha256'] == capture['original_request_sha256'],
                    'resident_retained_exact_original_request')
            mapped = self.repo.link(photo, capture['bundle']['revision'], source)
            current = self.repo.current(self.repo.get(photo), mapped, self.bridge.context(photo))
            linked = {'state':'mapped','mapping_id':mapped['mapping_id'],'current':current}
            self.event(key,{'phase':'mapped','analysis_id':analysis,**linked})
        except BaseException as error:
            linked = {'state':'original_retained_mapping_failed','mapping_id':None,'current':False}
            self.event(key,{'phase':'mapping_failed_original_retained_no_retry','error_type':type(error).__name__})
        return {**result,'operator_multi_roi_link':linked}


def create_app(data_dir, *, authority, authority_sha256, owner):
    ref = pin(authority)
    require(ref['sha256'] == authority_sha256, 'resident_multi_ROI_Root_authority_SHA')
    r = checked(ref)
    require(r.get('resident_named_ROI_adapter_reviewed') is True
            and r.get('resident_ROI_scope') == 'whole_image_analysis_mapped'
            and r.get('independent_region_inference') is False, 'resident_multi_ROI_explicit_scope')
    rows = {str(path(x['path'])): x for x in r['source_pins']}
    def sources():
        require(pin(authority) == ref, 'resident_multi_ROI_authority_unchanged')
        for name in (SELF,CLI,*BUNDLE,ENTRY,CONNECTION):
            p = path(name); expected = rows[str(p)]
            require(pin(p) == dict(expected,path=str(p)), 'resident_multi_ROI_source_unchanged')
    sources()
    outer = resident_app(data_dir,authority=authority,authority_sha256=authority_sha256,owner=owner)
    inner = outer.app
    from .product_multi_roi_api_v5 import install_multi_roi
    install_multi_roi(inner,scope='surface-native9',data_dir=path(data_dir),
        source_pins=[dict(rows[str(path(n))],path=n) for n in BUNDLE])
    original_verify = outer.validate_sources
    def verify():
        original_verify();sources();inner.state.product_multi_roi_v1['verify']()
    controller = inner.state.Surface_resident_controller
    controller.verify = verify
    inner.state.surface_location_journal.sources = verify
    outer.validate_sources = verify
    gate = ConfirmedBundleQuery(inner,owner=owner,verify=verify)
    originals = [x for x in inner.routes if getattr(x,'path',None) == '/api/product-query/begin'
                 and getattr(x,'methods',None) == {'POST'}]
    require(len(originals) == 1, 'resident_original_begin_route')
    inner.router.routes.remove(originals[0])
    @inner.post('/api/product-query/begin')
    def begin(payload: Begin):
        try:return gate.begin(payload)
        except (ValueError,KeyError) as error:raise HTTPException(409,{'code':str(error)}) from None
    scripts = [x for x in inner.routes if getattr(x,'path',None) == '/surface-location-ui-v1.js'
               and getattr(x,'methods',None) == {'GET'}]
    require(len(scripts) == 1,'resident_original_UI_entry')
    original_script = scripts[0].endpoint
    inner.router.routes.remove(scripts[0])
    from fastapi.responses import Response
    @inner.get('/surface-location-ui-v1.js')
    def script():
        verify();result=original_script()
        require(result.status_code == 200 and isinstance(result.body,bytes),'resident_original_script_response')
        headers={k:v for k,v in result.headers.items() if k not in ('content-length','etag','content-md5')}
        headers['cache-control']='no-store'
        return Response(result.body+b'\n'+path(ENTRY).read_bytes(),media_type='text/javascript',headers=headers)
    roi_scripts = [x for x in inner.routes if getattr(x,'path',None) == '/operator-multi-roi/product-multi-roi-v5.js'
                   and getattr(x,'methods',None) == {'GET'}]
    require(len(roi_scripts) == 1,'resident_original_multi_ROI_script')
    roi_original_script = roi_scripts[0].endpoint
    roi_script_index = inner.router.routes.index(roi_scripts[0])
    inner.router.routes.remove(roi_scripts[0])
    @inner.get('/operator-multi-roi/product-multi-roi-v5.js')
    def roi_script():
        verify();result=roi_original_script()
        require(result.status_code == 200 and isinstance(result.body,bytes),'resident_ROI_script_response')
        headers={k:v for k,v in result.headers.items() if k not in ('content-length','etag','content-md5')}
        headers['cache-control']='no-store'
        return Response(result.body+b'\n'+path(CONNECTION).read_bytes()+
            ('\nmncSurfaceResidentConnection('+json.dumps(owner)+');\n').encode(),media_type='text/javascript',headers=headers)
    # Preserve static-before-photo routing. Appending lets {photo} swallow the JS filename.
    replacement = inner.router.routes.pop()
    require(replacement.path == '/operator-multi-roi/product-multi-roi-v5.js', 'resident_exact_script_replacement')
    inner.router.routes.insert(roi_script_index, replacement)
    inner.state.resident_multi_roi_gate = gate
    verify()
    return outer
