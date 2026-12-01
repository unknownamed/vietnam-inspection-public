"""One separately approved Surface whole-image query bound to a confirmed ROI bundle.

Original controller, journal, engine and cleanup remain authoritative. No new model
method, retry, background worker or cancellation mechanism is introduced.
"""
from copy import deepcopy
import json
import sqlite3
from threading import RLock

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, StrictInt, Field

from .manual_roi import canonical, digest
from .product_multi_roi_v1 import identity, require


class Begin(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: str = Field(pattern=r'^surface$')
    inspection_id: str
    bundle_revision: StrictInt = Field(ge=1)
    expected_context_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')


class FiniteBundleQuery:
    def __init__(self, app, *, budget_sha256, owner_session_id, verify):
        self.verify = verify; self.budget = budget_sha256; self.owner = owner_session_id
        self.bundle = app.state.product_multi_roi_v1
        self.repo, self.bridge = self.bundle['store'], self.bundle['bridge']
        self.controller = app.state.product_query_cancel_v1
        require(self.controller.kind == 'surface' and self.controller.owner == self.owner,
                'multi_ROI_original_Surface_controller_owner')
        self.lock = RLock()
        self.path = self.repo.path.parent/'operator-multi-roi-query-v1.sqlite3'
        with sqlite3.connect(self.path) as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS attempt(
              budget TEXT PRIMARY KEY,body TEXT NOT NULL,sha TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS event(
              number INTEGER PRIMARY KEY AUTOINCREMENT,budget TEXT NOT NULL,
              body TEXT NOT NULL,sha TEXT NOT NULL);''')
        self.old_begin = self.controller.begin; self.old_invoke = self.controller.invoke
        # All old begin URLs still run through the original outer drain, but only
        # the replacement endpoint below may grant a bundle-bound reservation.
        self.controller.begin = self.reject_legacy_begin
        self.controller.invoke = self.invoke

    def reject_legacy_begin(self, *_args, **_kwargs):
        raise ValueError('multi_ROI_confirmed_bundle_begin_required')

    def event(self, value):
        value = deepcopy(value)
        with sqlite3.connect(self.path) as c:
            c.execute('INSERT INTO event(budget,body,sha) VALUES(?,?,?)',
                      (self.budget, canonical(value), digest(value)))

    def attempt(self):
        with sqlite3.connect(self.path) as c:
            row = c.execute('SELECT body,sha FROM attempt WHERE budget=?', (self.budget,)).fetchone()
        require(row is not None, 'multi_ROI_budget_not_reserved')
        value = json.loads(row[0]); require(digest(value) == row[1], 'multi_ROI_attempt_unchanged')
        require(value['owner_session_id'] == self.owner, 'multi_ROI_attempt_same_owner')
        return value

    def reservation(self, token):
        with sqlite3.connect(self.path) as c:
            rows = c.execute('SELECT body,sha FROM event WHERE budget=? ORDER BY number', (self.budget,)).fetchall()
        values = []
        for body, sha in rows:
            item = json.loads(body); require(digest(item) == sha, 'multi_ROI_event_unchanged')
            if item.get('phase') == 'reserved': values.append(item)
        require(len(values) == 1 and values[0]['query']['token'] == token,
                'multi_ROI_exact_single_reserved_token')
        return values[0]

    def begin(self, value):
        self.verify(); photo = identity(value.inspection_id)
        # Same-process sidecar edits and controller reservation are serialized at
        # capture. The SQLite unique budget claim also closes cross-process races.
        with self.lock, self.repo.lock, self.controller.lock:
            context = self.bridge.context(photo); bundle = self.repo.get(photo)
            require(bundle is not None and bundle['confirmation'] is not None
                    and len(bundle['regions']) >= 2 and bundle['revision'] == value.bundle_revision
                    and bundle['context'] == context and digest(context) == value.expected_context_sha256,
                    'multi_ROI_current_confirmed_bundle_required')
            require(context['original_request_sha256'] is not None,
                    'multi_ROI_original_fullframe_reference_confirmation_required')
            require(self.bridge.journal.history(photo)['items'] == [],
                    'multi_ROI_fresh_photo_no_retained_analysis_required')
            from .casting_head512_image_api_v12 import AssessmentCAS
            cas = AssessmentCAS(expected_revision=context['source_inspection_revision'],
                expected_roi_version=context['source_ROI_version'],
                expected_review_revision=context['source_review_revision'])
            original_request, cached = self.controller.resolve(photo, cas)
            require(cached is False and digest(original_request) == context['original_request_sha256'],
                    'multi_ROI_same_original_wholeframe_request')
            capture = {'owner_session_id': self.owner, 'photo_id': photo,
                       'bundle': deepcopy(bundle), 'context_sha256': digest(context),
                       'CAS': cas.model_dump(), 'original_request_sha256': digest(original_request),
                       'budget_sha256': self.budget, 'maximum_backbone_forwards': 9}
            with sqlite3.connect(self.path) as c:
                c.execute('BEGIN IMMEDIATE')
                require(c.execute('SELECT 1 FROM attempt WHERE budget=?', (self.budget,)).fetchone() is None,
                        'multi_ROI_finite_one_attempt_already_consumed_no_retry')
                c.execute('INSERT INTO attempt VALUES(?,?,?)', (self.budget, canonical(capture), digest(capture)))
            # Consumed even when reservation fails/cancels before engine entry.
            # This does not reset or expand the historical functional budget.
            try:
                row = self.old_begin(photo, cas)
                require(row.get('token') is not None, 'multi_ROI_new_query_token_required')
                self.event({'phase': 'reserved', 'query': row, 'capture_sha256': digest(capture)})
                return {'query': row, 'CAS': cas.model_dump()}
            except Exception as error:
                self.event({'phase': 'reservation_failed_no_retry', 'error_type': type(error).__name__})
                raise

    def invoke(self, photo, payload, token, old, id_parameter, payload_parameter):
        self.verify()
        with self.lock, self.repo.lock, self.controller.lock:
            capture = self.attempt(); reserved = self.reservation(token)
            require(photo == capture['photo_id'] and payload.model_dump() == capture['CAS']
                    and reserved['capture_sha256'] == digest(capture), 'multi_ROI_exact_bundle_query_token')
            context = self.bridge.context(photo); bundle = self.repo.get(photo)
            require(bundle == capture['bundle'] and digest(context) == capture['context_sha256'],
                    'multi_ROI_bundle_changed_before_engine_entry')
            row = self.controller.current
            require(row is not None and row['token'] == token
                    and self.controller.owner == self.owner
                    and digest(row['snapshot']) == capture['original_request_sha256'],
                    'multi_ROI_original_controller_snapshot')
        # Never hold the bundle lock during inference: edits remain possible.
        # Original invoke counts/shields/drains/cancels and revalidates original CAS.
        result = self.old_invoke(photo, payload, token, old, id_parameter, payload_parameter)
        with self.controller.lock:
            closed = self.controller.completed.get(token)
            require(closed is not None and closed['closure_verified'] is True
                    and closed['result_promoted'] is True and closed['runtime_qualified'] is True,
                    'multi_ROI_strict_original_success_before_link')
        try:
            analysis = identity(result['record']['assessment_id'])
            source = self.bridge.source(photo, analysis)  # Original retained + strict engine verifier.
            require(source['original_request_sha256'] == capture['original_request_sha256'],
                    'multi_ROI_retained_exact_captured_request')
            mapped = self.repo.link(photo, capture['bundle']['revision'], source)
            current = self.repo.current(self.repo.get(photo), mapped, self.bridge.context(photo))
            linked = {'state': 'mapped', 'mapping_id': mapped['mapping_id'], 'current': current}
            self.event({'phase': 'mapped', 'analysis_id': analysis, **linked})
        except Exception as error:
            # Original closed result remains stored, without model retry or fake mapping.
            linked = {'state': 'original_retained_mapping_failed', 'mapping_id': None, 'current': False}
            self.event({'phase': 'mapping_failed_original_retained_no_retry', 'error_type': type(error).__name__})
        return {**result, 'operator_multi_roi_link': linked}


def install_finite_query(app, *, budget_sha256, owner_session_id, verify):
    require(not hasattr(app.state, 'multi_roi_finite_query_v1'), 'multi_ROI_finite_install_once')
    gate = FiniteBundleQuery(app, budget_sha256=budget_sha256, owner_session_id=owner_session_id, verify=verify)
    routes = [r for r in app.routes if getattr(r, 'path', None) == '/api/product-query/begin'
              and getattr(r, 'methods', None) == {'POST'}]
    require(len(routes) == 1, 'multi_ROI_original_counted_begin_route')
    app.router.routes.remove(routes[0])

    @app.post('/api/product-query/begin')
    def begin(payload: Begin):
        try:
            return gate.begin(payload)
        except (ValueError, KeyError) as error:
            raise HTTPException(409, {'code': str(error)}) from None

    app.state.multi_roi_finite_query_v1 = gate
    return gate
