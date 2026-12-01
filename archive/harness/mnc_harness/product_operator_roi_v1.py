"""Optional pinned operator ROI display and Thread CAS deletion adapter.

Imports start no server/model. Original app/journal/queries/reports stay intact.
"""
from pathlib import Path
import hashlib
import inspect
import json

from fastapi import HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt

ROOT = Path(__file__).resolve().parents[1]
SELF = 'mnc_harness/product_operator_roi_v1.py'
ASSET = 'mnc_harness/roi_inspection_static/'
CORE = ASSET+'product-operator-roi-v1.js'
THREAD = ASSET+'product-operator-roi-thread-v1.js'
MANUAL = ASSET+'product-operator-roi-manual-v1.js'
CSS = ASSET+'product-operator-roi-v1.css'
ORIGINAL_THREAD = ASSET+'thread-type-v3.js'
SCRIPTS = {'thread-conditional': '/thread-type-v3.js',
           'casting-api14': '/casting-head512-image-ui-v14.js',
           'surface-native9': '/surface-location-ui-v1.js'}


class DeleteROI(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_revision: StrictInt = Field(ge=1)
    actor: str = Field(min_length=1, max_length=80)


def delete_thread_roi(journal, identity, revision, actor):
    """Reuse original transaction/CAS/storage; retain results and delete audit."""
    if not actor.strip():
        raise ValueError('explicit_operator_required')
    with journal.lock, journal.connection() as c:
        c.execute('BEGIN IMMEDIATE')
        before = journal._load(c, identity)
        journal.cas(before, revision)
        if before['roi_xyxy'] is None:
            return before
        after = dict(before)
        after.update(revision=before['revision']+1,
                     roi_revision=before['roi_revision']+1, roi_xyxy=None,
                     confirmation=None, current_result_id=None)
        c.execute('CREATE TABLE IF NOT EXISTS operator_roi_deletions_v1 '
                  '(photo TEXT NOT NULL, revision INTEGER NOT NULL, document TEXT NOT NULL, '
                  'PRIMARY KEY(photo,revision))')
        audit = {'action': 'operator_ROI_delete', 'actor': actor.strip(),
                 'before': before, 'after': after}
        c.execute('INSERT INTO operator_roi_deletions_v1 VALUES(?,?,?)',
                  (identity, after['revision'], json.dumps(audit, ensure_ascii=False,
                   sort_keys=True, separators=(',', ':'), allow_nan=False)))
        journal._save(c, after)
    return after


def install_operator_roi(app, *, scope, source_pins):
    """Install after the qualified factory and its recovery/cancel wrappers.

    Only a Thread DELETE endpoint is added. Full-frame model gates are unchanged.
    """
    if scope not in SCRIPTS:
        raise ValueError('operator_ROI_fixed_scope')
    required = {SELF, CORE, THREAD, MANUAL, CSS}
    pins = {p['path']: p for p in source_pins}
    if len(source_pins) != len(required) or set(pins) != required:
        raise ValueError('operator_ROI_exact_five_pins')

    def read(name):
        row = pins[name]
        body = (ROOT/name).read_bytes()
        if len(body) != row['bytes'] or hashlib.sha256(body).hexdigest() != row['sha256']:
            raise ValueError('operator_ROI_source_changed')
        return body

    def verify():
        for name in required:
            read(name)

    verify()
    if getattr(app.state, 'product_operator_roi_v1', False):
        raise ValueError('operator_ROI_duplicate_installation')
    route_path = SCRIPTS[scope]
    routes = [r for r in app.routes if getattr(r, 'path', None) == route_path]
    if len(routes) != 1 or routes[0].methods != {'GET'}:
        raise ValueError('operator_ROI_exact_GET_script')
    previous = routes[0].endpoint
    if inspect.iscoroutinefunction(previous) or inspect.signature(previous).parameters:
        raise ValueError('operator_ROI_sync_parameterless_script')
    if scope == 'thread-conditional':
        journal = app.state.thread_type_journal
        if any(getattr(r, 'path', '') == '/api/thread/inspections/{identity}/operator-roi'
               for r in app.routes):
            raise ValueError('operator_ROI_delete_route_already_present')
        source_routes = [r for r in app.routes if getattr(r, 'path', '') ==
                         '/api/thread/inspections/{identity}' and r.methods == {'GET'}]
        if len(source_routes) != 1:
            raise ValueError('operator_ROI_original_state_source_gate')
        original_state = source_routes[0].endpoint

        @app.delete('/api/thread/inspections/{identity}/operator-roi')
        def delete_roi(identity: str, value: DeleteROI):
            verify()
            original_state(identity)  # Preserve original source verification.
            try:
                return delete_thread_roi(journal, identity, value.expected_revision, value.actor)
            except ValueError as error:
                # Original Conflict handler remains responsible for CAS conflicts.
                from .thread_type_journal_v1 import Conflict
                if isinstance(error, Conflict):
                    raise
                raise HTTPException(422, 'explicit_operator_required') from error

    @app.get(route_path)
    def operator_script():
        verify()
        response = previous()
        if response.status_code != 200 or not isinstance(response.body, bytes):
            raise ValueError('operator_ROI_original_script_response')
        style = ('\n{const s=document.createElement("style");s.textContent='+
                 json.dumps(read(CSS).decode('utf-8'))+';document.head.append(s);}\n').encode()
        extension = style+read(CORE)+b'\n'
        body = response.body
        if scope == 'thread-conditional':
            # Exact whole frozen prefix; appended cancel/recovery suffix remains byte-identical.
            frozen = (ROOT/ORIGINAL_THREAD).read_bytes()
            if not body.startswith(frozen) or not frozen.rstrip().endswith(b'})();'):
                raise ValueError('operator_ROI_exact_Thread_closure_prefix')
            anchor = frozen.rfind(b'})();')
            body = frozen[:anchor]+extension+read(THREAD)+b'\n'+frozen[anchor:]+body[len(frozen):]
        else:
            body += extension+read(MANUAL)
        headers = dict(response.headers)
        for name in ('content-length', 'etag', 'content-md5'):
            headers.pop(name, None)
        headers['cache-control'] = 'no-store'
        return Response(body, media_type='text/javascript', headers=headers)

    app.router.routes.remove(routes[0])
    app.state.product_operator_roi_v1 = True
    return app
