"""Optional local geometry reuse on the existing named-ROI store, not inference.

Root must compose and pin this installer/controller in a NEW display entry.
Original reference selection and full-frame engine admission remain unchanged.
"""
from copy import deepcopy
from typing import Literal
from uuid import UUID, uuid4
from datetime import datetime, timezone
import re

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .manual_roi import canonical, digest
from .product_multi_roi_v1 import BundleConflict, identity, regions_for, require

PREFIX = '/api/operator-roi-reuse-v1/'


def display_name(value):
    if (type(value)is not str or not 0 < len(value) <= 160 or '\n'in value or '\r'in value
            or re.search(r'(?i)(?:[a-z]:[\\/]|\\\\|file:|https?://|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|[0-9a-f]{32,64})',value)):
        return None
    return value.strip() or None


class Choice(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    kind: Literal['reference', 'bundle', 'named_reference']
    source_id: str = Field(pattern=r'^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$')
    version: StrictInt = Field(ge=1, le=1_000_000)


class Draft(Choice):
    expected_revision: StrictInt = Field(ge=0)
    expected_context_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    expected_source_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    regions: list[dict] = Field(max_length=32)


class Baseline(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    expected_revision: StrictInt = Field(ge=1)
    expected_context_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    save_key: str = Field(pattern=r'^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$')
    name: str = Field(min_length=1, max_length=160)
    actor: str = Field(min_length=1, max_length=80)
    reference_id: str | None = None
    expected_latest_version: StrictInt = Field(default=0, ge=0)
    parent_version: StrictInt | None = Field(default=None, ge=1)


def canonical_save_key(value):
    try: return str(UUID(value)) == value
    except (ValueError, TypeError, AttributeError): return False


def named_reference(side, reference_id, version):
    with side['store'].connect() as connection:
        row = connection.execute('SELECT body,sha FROM named_geometry_references_v1 WHERE reference_id=? AND version=?',
                                 (identity(reference_id), version)).fetchone()
    require(row is not None, 'named_reference_missing')
    return side['store'].decoded(row)


def named_latest(side, reference_id):
    with side['store'].connect() as connection:
        return connection.execute('SELECT MAX(version) FROM named_geometry_references_v1 WHERE reference_id=?',
                                  (identity(reference_id),)).fetchone()[0] or 0


def initialize_named_references(repo):
    with repo.connect() as connection:
        connection.execute('CREATE TABLE IF NOT EXISTS named_geometry_references_v1(reference_id TEXT,version INTEGER,save_key TEXT UNIQUE,body TEXT,sha TEXT,PRIMARY KEY(reference_id,version))')


def save_named_reference(side, photo, payload):
    """One separate geometry-only lineage in the existing named sidecar DB.

    This is not an execution reference: never selectable as the original engine's
    full-frame baseline. The original reference tables/versions are untouched.
    """
    identity(photo); identity(payload.save_key)
    require(payload.name.strip() != '' and payload.actor.strip() != '', 'named_reference_name_actor')
    request_sha = digest(dict(photo=photo, payload=payload.model_dump()))
    scope = scope_for(side, photo); context = side['bridge'].context(photo); repo = side['store']
    if digest(context) != payload.expected_context_sha256: raise BundleConflict()
    with repo.lock, repo.connect() as connection:
        connection.execute('BEGIN IMMEDIATE')
        prior = connection.execute('SELECT body,sha FROM named_geometry_references_v1 WHERE save_key=?', (payload.save_key,)).fetchone()
        if prior is not None:
            value = repo.decoded(prior)
            require(value['request_sha256'] == request_sha, 'named_reference_save_key_conflict')
            return value
        bundle = repo._get(connection, photo); repo.cas(bundle, payload.expected_revision)
        require(bundle is not None and bundle['context'] == context and len(bundle['regions']) >= 2,
                'named_reference_current_persisted_multiple_ROI_required')
        values = regions_for(deepcopy(bundle['regions']), context['image'])
        ref_id = payload.reference_id
        if ref_id is None:
            require(payload.expected_latest_version == 0 and payload.parent_version is None, 'named_reference_new_lineage')
            ref_id = str(uuid4())
        else: identity(ref_id)
        latest = connection.execute('SELECT MAX(version) FROM named_geometry_references_v1 WHERE reference_id=?', (ref_id,)).fetchone()[0] or 0
        if latest != payload.expected_latest_version: raise BundleConflict()
        parent = None
        if latest:
            row = connection.execute('SELECT body,sha FROM named_geometry_references_v1 WHERE reference_id=? AND version=?', (ref_id, payload.parent_version)).fetchone()
            require(row is not None, 'named_reference_explicit_parent_required')
            old = repo.decoded(row)
            require(old['scope'] == scope, 'named_reference_lineage_scope_changed')
            parent = dict(reference_id=ref_id, version=payload.parent_version, document_sha256=digest(old))
        else: require(payload.parent_version is None, 'named_reference_parent_without_lineage')
        require(side['bridge'].context(photo) == context and scope_for(side, photo) == scope, 'named_reference_source_context_changed')
        value = dict(schema_version=1, reference_id=ref_id, version=latest+1, parent=parent,
            scope=scope, image=deepcopy(context['image']), regions=values, name=payload.name.strip(),
            actor=payload.actor.strip(), created_at=datetime.now(timezone.utc).isoformat(),
            source_photo_id=photo, source_bundle_revision=bundle['revision'], source_bundle_sha256=digest(bundle),
            source_context_sha256=digest(context), save_key=payload.save_key, request_sha256=request_sha,
            kind='named_geometry_only_not_original_engine_reference', factory_approval_asserted=False,
            execution_authority=False, defect_GT=False)
        connection.execute('INSERT INTO named_geometry_references_v1 VALUES(?,?,?,?,?)',
                           (ref_id, latest+1, payload.save_key, canonical(value), digest(value)))
    return value


def scope_for(side, photo):
    """Derive scope from the original selected immutable reference, not HTTP labels."""
    identity(photo); journal = side['bridge'].journal
    base = journal.manual.get(photo); review = journal.reviews.get(photo)
    selected = review['review']['reference']
    require(selected is not None and review['reference_scope_current'] is True, 'reuse_original_reference_scope_required')
    ref = journal.reviews.reference(selected['reference_id'], selected['version'])
    require(ref['document_sha256'] == selected['document_sha256'], 'reuse_reference_selection_changed')
    scope = ref['scope']; inspection = base['inspection']
    require(scope['product'] == inspection['part_number'] and scope['view'] == base['roi']['view']
            and scope['customer'].strip() != '', 'reuse_exact_customer_product_view')
    return deepcopy(scope)


def geometry_choice(side, photo, kind, source_id, version):
    """Only names and native geometry can cross photographs; no finding/report data."""
    target_scope = scope_for(side, photo); context = side['bridge'].context(photo)
    journal = side['bridge'].journal
    if kind == 'named_reference':
        original = named_reference(side, identity(source_id), version)
        require(original['scope'] == target_scope, 'reuse_named_scope_mismatch')
        image = original['image']; values = original['regions']
        source = dict(kind=kind, source_id=source_id, version=version,
                      document_sha256=digest(original), scope=target_scope)
    elif kind == 'reference':
        original = journal.reviews.reference(identity(source_id), version)
        require(original['scope'] == target_scope, 'reuse_reference_scope_mismatch')
        image = original['photo']; values = original['regions']
        source = dict(kind=kind, source_id=source_id, version=version,
                      document_sha256=original['document_sha256'], scope=target_scope)
    else:
        require(kind == 'bundle' and source_id != photo, 'reuse_explicit_previous_photo_required')
        original = side['store'].get(identity(source_id), version)
        require(scope_for(side, source_id) == target_scope, 'reuse_previous_scope_mismatch')
        # Old bundles did not store readable scope. Only reuse when the exact
        # original context still binds that photo; never relabel old geometry.
        require(original['context'] == side['bridge'].context(source_id), 'reuse_previous_context_changed')
        image = original['context']['image']; values = original['regions']
        source = dict(kind=kind, source_id=source_id, version=version,
                      document_sha256=digest(original), scope=target_scope)
    require(all(image[k] == context['image'][k] for k in ('width', 'height')), 'reuse_native_dimensions_differ_no_scaling')
    require(2 <= len(values) <= 32, 'reuse_two_to_32_named_regions')
    values = regions_for(deepcopy(values), context['image'])
    # Fresh IDs separate this draft from the original finding/report keys.
    geometry = [dict(id=str(uuid4()), label=r['label'], x=r['x'], y=r['y'],
                     width=r['width'], height=r['height']) for r in values]
    preview = ('/api/roi-references/'+source_id+'/'+str(version)+'/photo') if kind == 'reference' else '/api/inspections/'+(original['source_photo_id'] if kind == 'named_reference' else source_id)+'/image'
    latest = named_latest(side, source_id) if kind == 'named_reference' else None
    return dict(source=source, source_sha256=digest(source), regions=geometry, preview_url=preview, latest_version=latest,
                expected_revision=(side['store'].get(photo) or {}).get('revision', 0),
                expected_context_sha256=digest(context), image=deepcopy(context['image']))


def save_draft(side, photo, payload):
    """Reuse original BundleStore CAS/append transaction; never change source rows."""
    choice = geometry_choice(side, photo, payload.kind, payload.source_id, payload.version)
    require(choice['source_sha256'] == payload.expected_source_sha256, 'reuse_source_changed')
    context = side['bridge'].context(photo)
    if digest(context) != payload.expected_context_sha256: raise BundleConflict()
    values = regions_for(deepcopy(payload.regions), context['image'])
    # User edits are allowed; source geometry is provenance, never an answer/GT.
    for value in values: value['id'] = str(uuid4())
    repo = side['store']
    with repo.lock, repo.connect() as connection:
        connection.execute('BEGIN IMMEDIATE')
        repo.cas(repo._get(connection, photo), payload.expected_revision)
        require(side['bridge'].context(photo) == context and scope_for(side, photo) == choice['source']['scope'],
                'reuse_target_context_changed')
        value = dict(photo_id=photo, revision=payload.expected_revision+1, context=deepcopy(context),
                     regions=values, confirmation=None, geometry_source=choice['source'])
        value['bundle_digest'] = digest({k:value[k] for k in ('context','regions')})
        repo._append(connection, photo, value)
    return dict(bundle=value, source_sha256=choice['source_sha256'])


def install_roi_reuse(inner, *, verify, authorized):
    require(authorized is True and callable(verify), 'reuse_Root_new_metadata_authority_required')
    require(not hasattr(inner.state, 'operator_roi_reuse_v2'), 'reuse_install_once')
    side = inner.state.product_multi_roi_v1
    require(side['scope'] == 'team-amf-anmf', 'reuse_fixed_registered_Team_scope')
    inner.state.operator_roi_reuse_v2 = True
    initialize_named_references(side['store'])

    @inner.middleware('http')
    async def safe_errors(request, call_next):
        try: return await call_next(request)
        except (BundleConflict, ValueError, KeyError, TypeError):
            if request.url.path.startswith(PREFIX):
                return JSONResponse({'code':'reuse_scope_geometry_or_revision_changed'}, status_code=409)
            raise

    @inner.get(PREFIX+'{photo}')
    def choices(photo: str):
        verify(); target_scope = scope_for(side, photo); candidates = []
        target_image = side['bridge'].journal.manual.get(photo)['roi']['image']
        # Read a finite recent window. This is not a complete catalogue/latest
        # version claim, and no schema or original inspection record is created.
        with side['bridge'].journal.store._connection() as connection:
            refs = connection.execute('SELECT reference_id,version FROM roi_reference_versions_v1 ORDER BY rowid DESC LIMIT 101').fetchall()
        with side['store'].connect() as connection:
            bundles = connection.execute('SELECT photo,revision FROM bundle_versions ORDER BY rowid DESC LIMIT 101').fetchall()
            named = connection.execute('SELECT reference_id,version FROM named_geometry_references_v1 ORDER BY rowid DESC LIMIT 101').fetchall()
        for kind, rows in (('named_reference', named), ('reference', refs), ('bundle', bundles)):
            for index, row in enumerate(rows[:100], 1):
                try:
                    if kind == 'named_reference':
                        value = named_reference(side, row[0], row[1]); image = value['image']
                        require(value['scope'] == target_scope, 'reuse_list_scope')
                    elif kind == 'reference':
                        value = side['bridge'].journal.reviews.reference(row[0], row[1])
                        require(value['scope'] == target_scope, 'reuse_list_scope')
                        image = value['photo']
                    else:
                        require(row[0] != photo and scope_for(side, row[0]) == target_scope, 'reuse_list_scope')
                        value = side['store'].get(row[0], row[1]); image = value['context']['image']
                    require(all(image[k] == target_image[k] for k in ('width','height'))
                            and 2 <= len(value['regions']) <= 32, 'reuse_list_geometry')
                except (ValueError, KeyError, TypeError): continue
                candidates.append(dict(kind=kind, source_id=row[0], version=row[1],
                    region_count=len(value['regions']), ordinal=index, display_name=display_name(value.get('name'))))
        verify()
        return dict(items=candidates, recent_window_only=True, truncated=len(refs)>100 or len(bundles)>100 or len(named)>100)

    @inner.get(PREFIX+'{photo}/choice')
    def choice(photo: str, kind: Literal['reference','bundle','named_reference'], source_id: str, version: int):
        verify(); payload = Choice(kind=kind, source_id=source_id, version=version)
        value = geometry_choice(side, photo, payload.kind, payload.source_id, payload.version)
        verify(); return value

    @inner.post(PREFIX+'{photo}/draft')
    def save(photo: str, payload: Draft):
        verify(); result = save_draft(side, photo, payload); verify(); return result


    @inner.post(PREFIX+'{photo}/references')
    def save_reference(photo: str, payload: Baseline):
        verify(); value = save_named_reference(side, photo, payload); verify(); return value

    @inner.get(PREFIX+'{photo}/reference-save/{save_key}')
    def recover_reference(photo: str, save_key: str):
        verify(); identity(photo); identity(save_key)
        with side['store'].connect() as connection:
            row = connection.execute('SELECT body,sha FROM named_geometry_references_v1 WHERE save_key=?', (save_key,)).fetchone()
        if row is None: raise HTTPException(404, 'named_reference_save_not_observed')
        value = side['store'].decoded(row)
        require(value['source_photo_id'] == photo and value['scope'] == scope_for(side, photo), 'named_reference_recovery_scope')
        verify(); return value


class ReuseAdmissionASGI:
    """Only the new fixed metadata routes borrow original admission/task ownership."""
    def __init__(self, outer, *, verify, authorized):
        require(authorized is True, 'reuse_Root_new_entry_required')
        self.outer = outer; self.verify = verify
        original = outer.cached.original
        require(outer.gate is original.gate and outer.tasks is original.tasks and outer.app is original.app,
                'reuse_same_original_shield')

    def __getattr__(self, name): return getattr(self.outer, name)

    async def __call__(self, scope, receive, send):
        route = scope.get('path',''); method = scope.get('method',''); parts = route[len(PREFIX):].split('/')
        try: canonical = route.startswith(PREFIX) and str(UUID(parts[0])) == parts[0]
        except (ValueError, TypeError): canonical = False
        exact = canonical and (
            (len(parts)==1 and method=='GET') or
            (len(parts)==2 and ((parts[1]=='choice' and method=='GET') or
                               (parts[1]in('draft','references') and method=='POST'))) or
            (len(parts)==3 and parts[1]=='reference-save' and method=='GET' and canonical_save_key(parts[2])))
        if scope['type'] != 'http' or not exact: return await self.outer(scope, receive, send)
        headers = {k.lower():v for k,v in scope.get('headers',[])}
        if not (scope.get('client',('',0))[0] in ('127.0.0.1','::1') and headers.get(b'host')==b'127.0.0.1:8908'
                and headers.get(b'origin') in (None,b'http://127.0.0.1:8908')
                and headers.get(b'sec-fetch-site') in (None,b'none',b'same-origin')):
            return await self.outer.reply(send,403,{'code':'reuse_local_same_origin_only'})
        try: self.verify()
        except BaseException: return await self.outer.reply(send,503,{'code':'reuse_source_unqualified'})
        total = 0
        async def bounded():
            nonlocal total
            message = await receive()
            if message['type']=='http.request':
                total += len(message.get('body',b''))
                if total > 32768: raise HTTPException(413,'reuse_body_bound')
            return message
        return await self.outer.cached.original._shield_team(scope,bounded,send)
