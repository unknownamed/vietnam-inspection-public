"""Append-only ROI bundles and mappings of verified whole-image analyses.

No inference, threshold fitting, source journal mutation or instance conversion.
"""
from copy import deepcopy
from contextlib import contextmanager
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
import json
import hashlib
import sqlite3
import threading
from uuid import UUID, uuid4

from .manual_roi import canonical, digest, validate_regions


class BundleConflict(ValueError):
    pass


def require(value, code):
    if value is not True:
        raise ValueError(code)


def identity(value):
    require(type(value) is str and str(UUID(value)) == value, 'bundle_canonical_UUID')
    return value


def regions_for(values, image):
    require(type(values) is list, 'bundle_region_list')
    values = validate_regions(values, image['width'], image['height'])
    require(all(bool(r['label'].strip()) for r in values), 'bundle_region_name_required')
    return [{**r, 'label': r['label'].strip()} for r in values]


def intersection(a, b):
    box = [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]
    return box if box[0] < box[2] and box[1] < box[3] else None


def region_box(r):
    return [r['x'], r['y'], r['x']+r['width'], r['y']+r['height']]


def map_original(bundle, source):
    """Caller supplies only an original-journal/engine-verified source record."""
    require(bundle['confirmation'] is not None, 'bundle_explicit_confirmation_required')
    context = bundle['context']
    require(source['verified_original'] is True, 'bundle_original_verifier_required')
    for key in ('original_request_sha256', 'original_reference_binding_sha256', 'model_policy_sha256'):
        require(context.get(key) is not None and source[key] == context[key], 'bundle_source_context_changed')
    require(source['image'] == context['image'], 'bundle_original_photo_changed')
    image = context['image']; w, h = image['width'], image['height']
    findings = []; alpha = None
    if source['kind'] == 'native_locations':
        require(len(source['locations']) <= 4096, 'bundle_source_locations_bound')
        for index, original in enumerate(source['locations']):
            box = original['bbox']
            require(type(box) is list and len(box) == 4 and all(type(x) is int for x in box)
                    and 0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h,
                    'bundle_original_native_bbox')
            findings.append({'id': digest([source['record_sha256'], index, original]),
                             'kind': 'native_location', 'native_bbox': box[:],
                             'original_finding_sha256': digest(original)})
    elif source['kind'] == 'semantic_mask':
        from PIL import Image
        raw = source['semantic_png']
        require(type(raw) is bytes and 0 < len(raw) <= 8*1024**2, 'bundle_semantic_bytes_bound')
        require(hashlib.sha256(raw).hexdigest() == source['semantic_sha256'], 'bundle_semantic_source_SHA')
        with Image.open(BytesIO(raw)) as mask:
            require(mask.format == 'PNG' and mask.mode == 'RGBA' and mask.size == (w, h),
                    'bundle_semantic_original_native_RGBA')
            alpha = mask.getchannel('A').point(lambda x: 255 if x else 0)
        pixels = sum(alpha.histogram()[1:])
        require(type(source['semantic_positive_pixels']) is int and pixels == source['semantic_positive_pixels'],
                'bundle_semantic_original_pixel_count')
        findings.append({'id': digest([source['record_sha256'], source['semantic_sha256']]),
                         'kind': 'semantic_mask_not_instance', 'semantic_sha256': source['semantic_sha256'],
                         'native_size': [w, h], 'positive_pixels': pixels})
    else:
        raise ValueError('bundle_supported_original_source_kind')
    rows = []; used = set(); outside_pixels = None
    for number, region in enumerate(bundle['regions'], 1):
        box = region_box(region); refs = []
        if alpha is not None:
            crop = alpha.crop(tuple(box)); count = sum(crop.histogram()[1:]); local = crop.getbbox()
            refs.append({'finding_id': findings[0]['id'], 'semantic_positive_pixels': count,
                         'intersection_native_bbox': None if local is None else
                         [local[0]+box[0], local[1]+box[1], local[2]+box[0], local[3]+box[1]]})
            used.add(findings[0]['id'])
            status = 'semantic_observation_not_region_verdict'
        else:
            for finding in findings:
                clipped = intersection(box, finding['native_bbox'])
                if clipped is not None:
                    refs.append({'finding_id': finding['id'], 'intersection_native_bbox': clipped})
                    used.add(finding['id'])
            status = 'location_intersections' if refs else 'no_location_intersection_not_normal'
        rows.append({'region_id': region['id'], 'number': number, 'name': region['label'],
                     'native_bbox': box, 'processing_status': status, 'finding_refs': refs,
                     'score': None, 'is_good': None, 'defect_type': None, 'probability': None})
    if alpha is not None:
        from PIL import Image, ImageChops
        covered = Image.new('L', (w, h), 0)
        for r in bundle['regions']: covered.paste(255, tuple(region_box(r)))
        outside_pixels = sum(ImageChops.subtract(alpha, covered).histogram()[1:])
    return {'coverage': 'whole_image_analysis_mapped', 'independent_region_inference': False,
            'bundle_revision': bundle['revision'], 'bundle_digest': bundle['bundle_digest'],
            'confirmation_sha256': digest(bundle['confirmation']), 'image': deepcopy(image),
            'source_analysis_id': source['analysis_id'], 'source_record_sha256': source['record_sha256'],
            'source_policy_sha256': source['model_policy_sha256'], 'source_kind': source['kind'],
            'findings': findings, 'regions': rows,
            'outside_region_finding_ids': [f['id'] for f in findings
                if f['id'] not in used or alpha is not None and outside_pixels > 0],
            'outside_region_semantic_positive_pixels': outside_pixels,
            'outside_and_unprocessed_are_normal': False}


class BundleStore:
    """Sidecar DB only; original image/ROI/analysis databases are never written."""
    def __init__(self, path):
        self.path = Path(path); self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        with self.connect() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS bundle_versions(
              photo TEXT,revision INTEGER,body TEXT,sha TEXT,PRIMARY KEY(photo,revision));
              CREATE TABLE IF NOT EXISTS bundle_heads(photo TEXT PRIMARY KEY,revision INTEGER);
              CREATE TABLE IF NOT EXISTS bundle_mappings(
              id TEXT PRIMARY KEY,photo TEXT,body TEXT,sha TEXT,derived TEXT,
              UNIQUE(photo,derived));
              CREATE TABLE IF NOT EXISTS bundle_reports(
              mapping TEXT,revision INTEGER,body TEXT,sha TEXT,PRIMARY KEY(mapping,revision));''')

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def decoded(row):
        value = json.loads(row[0]); require(digest(value) == row[1], 'bundle_sidecar_bytes_changed')
        return value

    def _get(self, c, photo, revision=None):
        identity(photo)
        if revision is None:
            head = c.execute('SELECT revision FROM bundle_heads WHERE photo=?', (photo,)).fetchone()
            if head is None:
                return None
            revision = head[0]
        row = c.execute('SELECT body,sha FROM bundle_versions WHERE photo=? AND revision=?', (photo, revision)).fetchone()
        require(row is not None, 'bundle_revision_missing')
        return self.decoded(row)

    def get(self, photo, revision=None):
        with self.lock, self.connect() as c:
            return self._get(c, photo, revision)

    def versions(self, photo):
        with self.lock, self.connect() as c:
            values = [self.decoded(r) for r in c.execute(
                'SELECT body,sha FROM bundle_versions WHERE photo=? ORDER BY revision DESC', (identity(photo),))]
        return [{'revision': v['revision'], 'confirmed': v['confirmation'] is not None,
                 'region_count': len(v['regions'])} for v in values]

    @staticmethod
    def cas(current, expected):
        if type(expected) is not int or expected != (current['revision'] if current else 0):
            raise BundleConflict('bundle_revision_changed_reload')

    def _append(self, c, photo, value):
        c.execute('INSERT INTO bundle_versions VALUES(?,?,?,?)',
                  (photo, value['revision'], canonical(value), digest(value)))
        c.execute('INSERT INTO bundle_heads VALUES(?,?) ON CONFLICT(photo) DO UPDATE SET revision=excluded.revision',
                  (photo, value['revision']))

    def save(self, photo, expected, context, regions):
        identity(photo); require(context['photo_id'] == photo, 'bundle_photo_context')
        values = regions_for(regions, context['image'])
        with self.lock, self.connect() as c:
            c.execute('BEGIN IMMEDIATE'); old = self._get(c, photo); self.cas(old, expected)
            value = {'photo_id': photo, 'revision': expected+1, 'context': deepcopy(context),
                     'regions': values, 'confirmation': None}
            value['bundle_digest'] = digest({k:value[k] for k in ('context', 'regions')})
            self._append(c, photo, value)
        return value

    def confirm(self, photo, expected, context, actor):
        require(type(actor) is str and 0 < len(actor.strip()) <= 80, 'bundle_operator_required')
        with self.lock, self.connect() as c:
            c.execute('BEGIN IMMEDIATE'); value = self._get(c, photo); self.cas(value, expected)
            require(value is not None and len(value['regions']) >= 2, 'bundle_two_named_regions_required')
            require(value['context'] == context and context.get('original_request_sha256') is not None,
                    'bundle_original_reference_confirmation_required')
            value['revision'] += 1
            value['confirmation'] = {'actor': actor.strip(), 'bundle_digest': value['bundle_digest'],
                                     'revision': value['revision'], 'context_sha256': digest(context),
                                     'confirmed_at': datetime.now(timezone.utc).isoformat()}
            self._append(c, photo, value)
        return value

    def link(self, photo, revision, source):
        # A result arriving after an edit is retained against the old revision only.
        with self.lock, self.connect() as c:
            c.execute('BEGIN IMMEDIATE'); value = self._get(c, photo, revision)
            mapped = map_original(value, source)
            derived = digest(mapped)
            old = c.execute('SELECT body,sha FROM bundle_mappings WHERE photo=? AND derived=?',
                            (photo, derived)).fetchone()
            if old is not None:
                return self.decoded(old)
            mapped.update(mapping_id=str(uuid4()), photo_id=photo)
            c.execute('INSERT INTO bundle_mappings VALUES(?,?,?,?,?)',
                      (mapped['mapping_id'], photo, canonical(mapped), digest(mapped), derived))
        return mapped

    def mapping(self, photo, mapping_id):
        identity(photo); identity(mapping_id)
        with self.lock, self.connect() as c:
            row = c.execute('SELECT body,sha FROM bundle_mappings WHERE id=? AND photo=?', (mapping_id, photo)).fetchone()
            require(row is not None, 'bundle_mapping_missing')
            return self.decoded(row)

    def mappings(self, photo):
        with self.lock, self.connect() as c:
            return [self.decoded(row) for row in c.execute('SELECT body,sha FROM bundle_mappings WHERE photo=? ORDER BY rowid DESC LIMIT 50', (identity(photo),)).fetchall()]

    @staticmethod
    def current(bundle, mapping, context):
        return bool(bundle and bundle['confirmation'] and bundle['context'] == context and
                    mapping['bundle_revision'] == bundle['revision'] and
                    mapping['bundle_digest'] == bundle['bundle_digest'] and
                    mapping['confirmation_sha256'] == digest(bundle['confirmation']))

    def report(self, mapping_id, revision=None):
        with self.lock, self.connect() as c:
            if revision is None:
                row = c.execute('SELECT body,sha FROM bundle_reports WHERE mapping=? ORDER BY revision DESC LIMIT 1', (identity(mapping_id),)).fetchone()
            else:
                require(type(revision) is int and revision >= 1, 'bundle_report_revision')
                row = c.execute('SELECT body,sha FROM bundle_reports WHERE mapping=? AND revision=?', (identity(mapping_id), revision)).fetchone()
                require(row is not None, 'bundle_report_revision_missing')
            return self.decoded(row) if row else {'revision': 0, 'regions': {}}

    def report_versions(self, mapping_id):
        with self.lock, self.connect() as c:
            return [r[0] for r in c.execute('SELECT revision FROM bundle_reports WHERE mapping=? ORDER BY revision DESC', (identity(mapping_id),))]

    def save_report(self, photo, mapping_id, expected, notes):
        mapping = self.mapping(photo, mapping_id); ids = {r['region_id'] for r in mapping['regions']}
        fields = {'observations', 'cause_review', 'actions', 'responsible', 'remarks'}
        require(type(notes) is dict and set(notes) <= ids, 'bundle_report_region_identity')
        require(all(type(v) is dict and set(v) <= fields and
                    all(type(t) is str and len(t) <= 4000 for t in v.values()) for v in notes.values()),
                'bundle_operator_text_only')
        with self.lock, self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row = c.execute('SELECT body,sha FROM bundle_reports WHERE mapping=? ORDER BY revision DESC LIMIT 1', (mapping_id,)).fetchone()
            old = self.decoded(row) if row else None; self.cas(old, expected)
            value = {'revision': expected+1, 'mapping_id': mapping_id, 'mapping_sha256': digest(mapping),
                     'regions': deepcopy(notes), 'operator_authored_not_model': True}
            c.execute('INSERT INTO bundle_reports VALUES(?,?,?,?)',
                      (mapping_id, value['revision'], canonical(value), digest(value)))
        return value
