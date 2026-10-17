"""Versioned ROI references and photo-specific operator review state.

This adjunct reuses ManualROIStore's native-pixel checks, transactions and result
invalidation. It does not align images, admit an executor or qualify an analysis.
Reference photos are retained as immutable SQLite blobs; no supplied source URL
is fetched. Execution/report code must use its existing receipt verifier as well
as the confirmation binding supplied here.
"""
from __future__ import annotations

import hashlib
import json
from uuid import UUID, uuid4

from pydantic import Field

from .contracts import Inspection
from .manual_roi import (
    Contract, ManualROIStore, ModelBinding, ROIError, canonical, digest,
    request_for, validate_regions,
)
from .operator_store import image_identity
from .storage import RevisionConflict, _now


class ReferenceScope(Contract):
    customer: str = Field(min_length=1, max_length=120)
    product: str = Field(min_length=1, max_length=120)
    view: str = Field(min_length=1, max_length=80)


class PhotoProvenance(Contract):
    source: str = Field(min_length=1, max_length=1000)
    permitted_use: str = Field(min_length=1, max_length=1000)
    development_reference: bool = True


def _uuid(value):
    try:
        valid = type(value) is str and str(UUID(value)) == value
    except ValueError:
        valid = False
    if not valid:
        raise ROIError('roi_reference_canonical_uuid_required')
    return value


def _integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ROIError('roi_reference_integer_required')
    return value


def _actor(value):
    if type(value) is not str or not value.strip() or len(value) > 100:
        raise ROIError('roi_reference_actor_required')
    return value.strip()


class ROIReferenceReviewStore:
    """Server-side state helper; it grants no model execution authority.

    All writes compare the inspection revision, native ROI version and review
    revision. Selecting even an older reference is explicit and invalidates the
    current photo's analysis through the existing ManualROIStore save path.
    """

    def __init__(self, manual: ManualROIStore):
        if type(manual) is not ManualROIStore:
            raise ROIError('roi_reference_typed_manual_store_required')
        self.manual = manual
        self.store = manual.store
        with self.store._connection() as c:
            c.executescript('''
                CREATE TABLE IF NOT EXISTS roi_reference_versions_v1(
                    reference_id TEXT NOT NULL, version INTEGER NOT NULL,
                    document TEXT NOT NULL, document_sha256 TEXT NOT NULL,
                    photo BLOB NOT NULL, PRIMARY KEY(reference_id,version));
                CREATE TABLE IF NOT EXISTS roi_reference_review_state_v1(
                    inspection_id TEXT PRIMARY KEY, document TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS roi_reference_review_history_v1(
                    inspection_id TEXT NOT NULL, revision INTEGER NOT NULL,
                    document TEXT NOT NULL, PRIMARY KEY(inspection_id,revision));
            ''')

    def _reference(self, c, reference_id, version):
        _uuid(reference_id); _integer(version, 1)
        row = c.execute('SELECT * FROM roi_reference_versions_v1 WHERE reference_id=? AND version=?',
                        (reference_id, version)).fetchone()
        if row is None:
            raise ROIError('roi_reference_not_found')
        value = json.loads(row['document'])
        if digest(value) != row['document_sha256']:
            raise ROIError('roi_reference_document_changed')
        return value, row['document_sha256']

    def reference(self, reference_id, version):
        with self.store._connection() as c:
            value, pin = self._reference(c, reference_id, version)
        return {**value, 'document_sha256': pin}

    def reference_photo(self, reference_id, version):
        """Retained canonical PNG, suitable for a reference preview."""
        with self.store._connection() as c:
            value, _ = self._reference(c, reference_id, version)
            raw = bytes(c.execute('SELECT photo FROM roi_reference_versions_v1 WHERE reference_id=? AND version=?',
                                  (reference_id, version)).fetchone()[0])
        if hashlib.sha256(raw).hexdigest() != value['photo']['image_sha256']:
            raise ROIError('roi_reference_photo_changed')
        return raw

    def references(self, scope=None):
        """Every retained version remains selectable, including earlier versions."""
        scope = None if scope is None else ReferenceScope.model_validate(scope).model_dump()
        with self.store._connection() as c:
            rows = c.execute('SELECT reference_id,version FROM roi_reference_versions_v1 ORDER BY reference_id,version DESC').fetchall()
            values = []
            for row in rows:
                value, pin = self._reference(c, row['reference_id'], row['version'])
                if scope is None or value['scope'] == scope:
                    values.append({**value, 'document_sha256': pin})
        return values

    def save_reference(self, *, source_inspection_id, expected_source_revision,
                       scope, regions, provenance, name, actor,
                       reference_id=None, expected_latest_version=0, parent_version=None):
        """Register a source photo or save an edit as a new immutable version.

        No photo-specific review is changed. A caller may select this version in
        a separate action. Existing presets are not rewritten or auto-promoted.
        """
        scope = ReferenceScope.model_validate(scope).model_dump()
        provenance = PhotoProvenance.model_validate(provenance).model_dump()
        actor = _actor(actor)
        if type(name) is not str or not name.strip() or len(name) > 160:
            raise ROIError('roi_reference_name_required')
        _integer(expected_source_revision, 1); _integer(expected_latest_version)
        if reference_id is None:
            if expected_latest_version or parent_version is not None:
                raise ROIError('roi_reference_new_lineage_required')
            reference_id = str(uuid4())
        _uuid(reference_id)
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE')
            current = Inspection.model_validate_json(self.store._row(c, source_inspection_id)['document'])
            if current.revision != expected_source_revision:
                raise RevisionConflict(expected_source_revision, current.revision)
            path, photo = image_identity(self.store, current)
            if scope['product'] != (current.part_number or current.product_family):
                raise ROIError('roi_reference_source_product_mismatch')
            regions = validate_regions(regions, photo['width'], photo['height'])
            if not regions:
                raise ROIError('roi_reference_nonempty_regions_required')
            latest = c.execute('SELECT MAX(version) FROM roi_reference_versions_v1 WHERE reference_id=?',
                               (reference_id,)).fetchone()[0] or 0
            if latest != expected_latest_version:
                raise ROIError('roi_reference_latest_version_conflict')
            parent = None
            if latest:
                _integer(parent_version, 1)
                previous, pin = self._reference(c, reference_id, parent_version)
                if previous['scope'] != scope or previous['product_family'] != current.product_family:
                    raise ROIError('roi_reference_lineage_scope_changed')
                parent = {'reference_id': reference_id, 'version': parent_version, 'document_sha256': pin}
            elif parent_version is not None:
                raise ROIError('roi_reference_parent_without_lineage')
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != photo['image_sha256']:
                raise ROIError('roi_reference_source_photo_changed')
            value = {'schema_version': 1, 'reference_id': reference_id, 'version': latest + 1,
                     'parent': parent, 'scope': scope, 'product_family': current.product_family,
                     'name': name.strip(), 'photo': photo,
                     'photo_provenance': provenance, 'regions': regions,
                     'source_inspection_id': current.id, 'source_inspection_revision': current.revision,
                     'created_at': _now().isoformat(), 'created_by': actor,
                     'factory_approval_asserted': False, 'inspection_ROIs_are_defect_GT': False}
            pin = digest(value)
            c.execute('INSERT INTO roi_reference_versions_v1 VALUES(?,?,?,?,?)',
                      (reference_id, latest + 1, canonical(value), pin, raw))
            c.commit()
        return {**value, 'document_sha256': pin}

    def _review(self, c, inspection_id):
        row = c.execute('SELECT document FROM roi_reference_review_state_v1 WHERE inspection_id=?',
                        (inspection_id,)).fetchone()
        if row:
            return json.loads(row['document'])
        return {'schema_version': 1, 'inspection_id': inspection_id, 'review_revision': 0,
                'reference': None, 'image': None, 'roi_version': None, 'roi_sha256': None,
                'proposal': None, 'manually_resolved': False, 'confirmation': None,
                'reinspection_required': False}

    def _current(self, c, inspection_id, expected_revision, expected_roi_version, expected_review_revision):
        _integer(expected_revision, 1); _integer(expected_roi_version); _integer(expected_review_revision)
        current, image, roi = self.manual._current(c, inspection_id, expected_revision, expected_roi_version)
        review = self._review(c, inspection_id)
        if review['review_revision'] != expected_review_revision:
            raise ROIError('roi_reference_review_revision_conflict')
        return current, image, roi, review

    def _write(self, c, review, event, actor):
        value = {**review, 'review_revision': review['review_revision'] + 1,
                 'event': event, 'actor': _actor(actor), 'updated_at': _now().isoformat()}
        c.execute('INSERT OR REPLACE INTO roi_reference_review_state_v1 VALUES(?,?)',
                  (value['inspection_id'], canonical(value)))
        c.execute('INSERT INTO roi_reference_review_history_v1 VALUES(?,?,?)',
                  (value['inspection_id'], value['review_revision'], canonical(value)))
        return value

    @staticmethod
    def _matches(review, image, roi):
        return (review['image'] == image and review['roi_version'] == roi['roi_version']
                and review['roi_sha256'] == roi['roi_sha256'])

    def _selected(self, c, review, current, roi):
        pin = review['reference']
        if pin is None:
            raise ROIError('roi_reference_selection_required')
        reference, sha = self._reference(c, pin['reference_id'], pin['version'])
        if sha != pin['document_sha256']:
            raise ROIError('roi_reference_selection_changed')
        if (reference['product_family'] != current.product_family
                or reference['scope']['product'] != (current.part_number or current.product_family)
                or reference['scope']['view'] != roi['view']):
            raise ROIError('roi_reference_selected_scope_changed')
        return reference

    def get(self, inspection_id):
        with self.store._connection() as c:
            c.execute('BEGIN')
            current = Inspection.model_validate_json(self.store._row(c, inspection_id)['document'])
            _, image = image_identity(self.store, current)
            roi = self.manual._state(c, current, image)
            review = self._review(c, inspection_id)
            matches = self._matches(review, image, roi)
            scope_current = False
            if review['reference'] is not None:
                selected = review['reference']
                reference, pin = self._reference(c, selected['reference_id'], selected['version'])
                if pin != selected['document_sha256']:
                    raise ROIError('roi_reference_selection_changed')
                scope_current = (reference['product_family'] == current.product_family
                                 and reference['scope']['product'] == (current.part_number or current.product_family)
                                 and reference['scope']['view'] == roi['view'])
            confirmed = matches and scope_current and review['confirmation'] is not None
        return {'inspection_revision': current.revision, 'roi': roi, 'review': review,
                'confirmation_current': confirmed,
                'reference_scope_current': scope_current,
                'review_required': not confirmed,
                'reinspection_required': review['reinspection_required'] or not matches and review['review_revision'] > 0,
                'execution_authorized_by_this_module': False}

    def select(self, inspection_id, *, reference_id, version, actor, **expected):
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE')
            current, image, roi, review = self._current(c, inspection_id, **expected)
            reference, pin = self._reference(c, reference_id, version)
            if (reference['product_family'] != current.product_family
                    or reference['scope']['product'] != (current.part_number or current.product_family)):
                raise ROIError('roi_reference_target_product_mismatch')
            # Selection never copies fixed source coordinates or confirms them.
            self.manual._save(c, current, image, roi, reference['scope']['view'], [], preset=None)
            updated = self.manual._state(c, current, image)
            value = {**review, 'reference': {'reference_id': reference_id, 'version': version, 'document_sha256': pin},
                     'image': image, 'roi_version': updated['roi_version'], 'roi_sha256': updated['roi_sha256'],
                     'proposal': None, 'manually_resolved': False, 'confirmation': None,
                     'reinspection_required': review['reinspection_required'] or current.model_id is not None}
            self._write(c, value, 'reference_selected_manual_review_required', actor); c.commit()
        return self.get(inspection_id)

    def _change_regions(self, inspection_id, *, regions, actor, proposal, manually_resolved, expected):
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE')
            current, image, roi, review = self._current(c, inspection_id, **expected)
            reference = self._selected(c, review, current, roi)
            if proposal is not None:
                if type(proposal) is not dict or set(proposal) != {'method', 'alignment_status', 'reference_photo_sha256', 'target_photo_sha256'}:
                    raise ROIError('roi_reference_proposal_schema_invalid')
                if (type(proposal['method']) is not str or not proposal['method'].strip() or len(proposal['method']) > 160
                        or proposal['alignment_status'] not in ('aligned', 'uncertain', 'failed')
                        or proposal['reference_photo_sha256'] != reference['photo']['image_sha256']
                        or proposal['target_photo_sha256'] != image['image_sha256']):
                    raise ROIError('roi_reference_proposal_image_or_method_invalid')
            self.manual._save(c, current, image, roi, roi['view'], regions, preset=None)
            updated = self.manual._state(c, current, image)
            value = {**review, 'image': image, 'roi_version': updated['roi_version'], 'roi_sha256': updated['roi_sha256'],
                     'proposal': proposal if proposal is not None else review['proposal'],
                     'manually_resolved': manually_resolved, 'confirmation': None,
                     'reinspection_required': review['reinspection_required'] or current.model_id is not None}
            self._write(c, value, 'photo_ROI_edited' if manually_resolved else 'photo_ROI_proposed', actor)
            c.commit()
        return self.get(inspection_id)

    def propose(self, inspection_id, *, regions, proposal, actor, **expected):
        """Retain an engine proposal; even aligned proposals require confirmation."""
        return self._change_regions(inspection_id, regions=regions, proposal=proposal, actor=actor,
                                    manually_resolved=False, expected=expected)

    def edit(self, inspection_id, *, regions, actor, **expected):
        """Photo-only operator resolution. Never changes a saved reference."""
        return self._change_regions(inspection_id, regions=regions, proposal=None, actor=actor,
                                    manually_resolved=True, expected=expected)

    def confirm(self, inspection_id, *, actor, **expected):
        actor = _actor(actor)
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE')
            current, image, roi, review = self._current(c, inspection_id, **expected)
            self._selected(c, review, current, roi)
            if not self._matches(review, image, roi) or not roi['regions']:
                raise ROIError('roi_reference_current_nonempty_review_required')
            if (not review['manually_resolved'] and
                    (review['proposal'] is None or review['proposal']['alignment_status'] != 'aligned')):
                raise ROIError('roi_reference_manual_resolution_required')
            confirmation = {'inspection_id': inspection_id, 'image': image, 'reference': review['reference'],
                            'roi_version': roi['roi_version'], 'roi_sha256': roi['roi_sha256'],
                            'regions': roi['regions'], 'view': roi['view'],
                            'review_revision': review['review_revision'] + 1,
                            'confirmed_by': actor, 'confirmed_at': _now().isoformat()}
            self._write(c, {**review, 'confirmation': confirmation}, 'photo_ROI_confirmed', actor)
            c.commit()
        return self.get(inspection_id)

    def execution_binding(self, inspection_id, *, model: ModelBinding, **expected):
        """Additional confirmation binding; not an execution/cleanup receipt."""
        with self.store._connection() as c:
            c.execute('BEGIN')
            current, image, roi, review = self._current(c, inspection_id, **expected)
            self._selected(c, review, current, roi)
            if not self._matches(review, image, roi) or review['confirmation'] is None:
                raise ROIError('roi_reference_confirmation_required')
            request = request_for(current, roi, image, model)
            confirmation = review['confirmation']
        return {'schema_version': 1, 'role': 'CONFIRMED_ROI_BINDING_NOT_EXECUTION_RECEIPT',
                'request': request, 'confirmation': confirmation,
                'confirmation_sha256': digest(confirmation), 'request_sha256': digest(request)}

    def validate_current_binding(self, inspection_id, binding, *, model: ModelBinding, **expected):
        """Reject stale or relabelled bindings before execution/report publication."""
        current = self.execution_binding(inspection_id, model=model, **expected)
        if canonical(current) != canonical(binding):
            raise ROIError('roi_reference_execution_or_report_binding_changed')
        return current

    def history(self, inspection_id):
        with self.store._connection() as c:
            self.store._row(c, inspection_id)
            rows = c.execute('SELECT document FROM roi_reference_review_history_v1 WHERE inspection_id=? ORDER BY revision',
                             (inspection_id,)).fetchall()
        return [json.loads(row[0]) for row in rows]
