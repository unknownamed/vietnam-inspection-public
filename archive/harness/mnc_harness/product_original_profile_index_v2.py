"""Read-only actual Thread/Surface retained-result discovery and exact lookup.

Only the trusted factory constructs this object from pinned original registration
and store bindings. No visitor path/SQL/URL, model, original journal constructor
or writable SQLite connection is accepted. Private native verification remains
the original source-qualified reader's responsibility, not a public DTO boolean.
"""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import sqlite3
import re
from uuid import UUID

NATIVE = {'thread': 'thread-conditional', 'surface': 'surface-native9'}


def require(value, code):
    if value is not True:
        raise ValueError('original_profile_index_' + code)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


def uuid(value):
    require(type(value) is str and str(UUID(value)) == value, 'canonical_native_identity')


class NativeOriginalIndex:
    """Concrete native SQL discovery; factories supply only private seal readers.

    make_fixed_reader(profile, selection, native_record, mapping_or_None) must
    bind OriginalProfileReader2 to the registered store and fixed selected record
    and mapping. It must use the ORIGINAL native receipt verifier, read_current
    only for freshness and canonical-KO saved native Rn. No original constructor
    that creates tables or preload/query path may run in that factory callback.
    verify_store must compare the original actual store marker, not dirname alone.
    """
    def __init__(self, *, workspace, bindings, read_pin, verify_sources,
                 verify_owner, verify_store, make_fixed_reader, authorized=False):
        require(authorized is True and type(bindings) is dict and bool(bindings)
                and set(bindings) <= set(NATIVE) and all(callable(v) for v in
                    (read_pin, verify_sources, verify_owner, verify_store, make_fixed_reader)),
                'source_bound_factory_authority')
        self.workspace = Path(workspace).resolve()
        self.bindings = json.loads(json.dumps(bindings))
        self.read_pin, self.verify = read_pin, verify_sources
        self.owner, self.store, self.make = verify_owner, verify_store, make_fixed_reader
        self.verify()

    def _root(self, profile):
        require(profile in self.bindings, 'registered_native_profile')
        self.verify(); row = self.bindings[profile]
        require(set(row) == {'owner', 'store_id', 'registration'}, 'closed_original_binding')
        uuid(row['owner']); uuid(row['store_id'])
        registration = row['registration']
        require(type(registration) is dict and set(registration) == {'path','sha256','bytes'}, 'registration_pin')
        raw = self.read_pin(registration)
        require(len(raw) == registration['bytes'] and hashlib.sha256(raw).hexdigest() == registration['sha256'], 'original_registration_bytes')
        value = json.loads(raw); raw_root = Path(value['data_dir'])
        require(raw_root.is_absolute() and not raw_root.is_symlink(), 'registered_absolute_store')
        root = raw_root.resolve()
        parent = self.workspace/'runtime'/('submission-product-v1' if profile == 'thread' else 'dino7b-surface-location-api-v1')
        require(root.parent == parent.resolve() and root.is_dir()
                and self.owner(profile, row) is True and self.store(profile, root, row['store_id']) is True,
                'actual_original_owner_store_join')
        return root

    @contextmanager
    def _db(self, root, basename):
        # basename is supplied only by the literal call sites below.
        file = root/basename
        require(file.is_file() and not file.is_symlink() and file.resolve().parent == root,
                'native_database_file')
        c = sqlite3.connect(file.as_uri() + '?mode=ro', uri=True, timeout=2)
        try:
            c.execute('PRAGMA query_only=ON')
            require(c.execute('PRAGMA query_only').fetchone()[0] == 1, 'readonly_query_mode')
            yield c
        finally:
            c.close()

    def _reader(self, profile, root, record, mapping=None):
        if profile == 'thread':
            snap = record['snapshot']; result = record['result_id']; uuid(snap['inspection_id'])
            # Original Thread uses lower 32hex; OriginalProfileReader also verifies
            # the exact native taxonomy, crop/request and owned result seals.
            require(type(result) is str and len(result) in (32, 36), 'original_Thread_result_identity')
            selection = {'photo_id': snap['inspection_id'], 'result_id': result,
                'mapping_sha256': record['crop_binding']['binding_sha256'],
                'confirmation_sha256': snap['confirmation_sha256']}
        else:
            uuid(mapping['photo_id']); uuid(mapping['mapping_id']); uuid(mapping['source_analysis_id'])
            require(mapping['source_record_sha256'] == digest(record)
                    and record['inspection_id'] == mapping['photo_id']
                    and record['assessment_id'] == mapping['source_analysis_id'], 'same_Surface_native_mapping_record')
            selection = {'photo_id': mapping['photo_id'], 'result_id': mapping['source_analysis_id'],
                'mapping_sha256': digest(mapping), 'confirmation_sha256': mapping['confirmation_sha256']}
        reader = self.make(profile, selection, record, mapping)
        row = self.bindings[profile]
        require(reader.profile == NATIVE[profile] and reader.selection == selection
                and reader.owner == row['owner'] and reader.store_id == row['store_id']
                and reader.registration == row['registration'], 'same_fixed_factory_reader')
        # Original reader performs private native validation, current/saved CAS,
        # actual source and owner checks; SQL hashes alone never qualify a result.
        reader.read()
        return reader

    @staticmethod
    def _token(profile, fixed):
        return str(UUID(hex=digest({'profile': profile, 'owner': fixed['owner'],
            'store': fixed['store'], 'registration': fixed['registration'],
            'selection': fixed['selection']})[:32], version=5))

    @staticmethod
    def _navigation_name(profile, number, filename):
        prefixes = {'thread': {'ko': '나사산 검사', 'vi': 'Kiểm tra ren'},
                    'surface': {'ko': '표면 검사', 'vi': 'Kiểm tra bề mặt'}}
        # Source-owned metadata is navigation text only, never result evidence.
        safe = type(filename) is str and 0 < len(filename.strip()) <= 500
        safe = safe and all(ord(c) >= 32 for c in filename) and re.search(
            r'https?://|file:|[A-Za-z]:[\\/]|[0-9a-f]{32,64}|'
            r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|<[^>]*>', filename, re.I) is None
        suffix = filename.strip() if safe else str(number)
        return {language: prefix + ' · ' + suffix for language, prefix in prefixes[profile].items()}

    def _navigation_rows(self, profile, root):
        # Sealed native SQL metadata only. No reader constructor or receipt,
        # PNG decode, map replay, source qualification or generation occurs here.
        if profile == 'thread':
            with self._db(root, 'thread-type-v1.sqlite3') as c:
                raw = c.execute('SELECT document FROM thread_results ORDER BY rowid DESC LIMIT 50').fetchall()
            records = [(json.loads(row[0]), None) for row in raw]
        else:
            with self._db(root, 'operator-multi-roi-v1.sqlite3') as c:
                raw = c.execute('SELECT body,sha FROM bundle_mappings ORDER BY rowid DESC LIMIT 50').fetchall()
            records = []
            for body, sha in raw:
                mapping = json.loads(body)
                require(digest(mapping) == sha, 'original_mapping_digest')
                records.append((self._surface_record(root, mapping), mapping))
        result = []; row = self.bindings[profile]
        for number, (record, mapping) in enumerate(records, 1):
            if profile == 'thread':
                snap = record['snapshot']; native_result = record['result_id']; uuid(snap['inspection_id'])
                require(type(native_result) is str and len(native_result) in (32, 36), 'original_Thread_result_identity')
                selection = {'photo_id': snap['inspection_id'], 'result_id': native_result,
                    'mapping_sha256': record['crop_binding']['binding_sha256'],
                    'confirmation_sha256': snap['confirmation_sha256']}
                metadata = {'record_sha256': digest(record)}; filename = None
            else:
                uuid(mapping['photo_id']); uuid(mapping['mapping_id']); uuid(mapping['source_analysis_id'])
                require(mapping['source_record_sha256'] == digest(record)
                    and record['inspection_id'] == mapping['photo_id']
                    and record['assessment_id'] == mapping['source_analysis_id'], 'same_Surface_native_mapping_record')
                selection = {'photo_id': mapping['photo_id'], 'result_id': mapping['source_analysis_id'],
                    'mapping_sha256': digest(mapping), 'confirmation_sha256': mapping['confirmation_sha256']}
                with self._db(root, 'inspections.sqlite3') as c:
                    inspection = c.execute('SELECT document FROM inspections WHERE id=?', (selection['photo_id'],)).fetchone()
                require(inspection is not None, 'native_photo_metadata')
                metadata = {'record_sha256': digest(record), 'inspection': json.loads(inspection[0])}
                filename = metadata['inspection'].get('filename')
            fixed = {'native_profile': NATIVE[profile], 'owner': row['owner'], 'store': row['store_id'],
                     'registration': dict(row['registration']), 'selection': selection}
            result.append({'fixed_reader_identity': fixed, 'selection_token': self._token(profile, fixed),
                           'name': self._navigation_name(profile, number, filename),
                           'metadata_sha256': digest(metadata), 'current': None,
                           'generation_eligible': None, 'actual_result_qualified': False})
        require(len({v['selection_token'] for v in result}) == len(result), 'unique_navigation_selection')
        return result

    def recent(self, profile):
        """Guarded metadata chooser; it makes no inspection/readiness claim."""
        root = self._root(profile); first = self._navigation_rows(profile, root)
        require(self._root(profile) == root, 'final_navigation_owner_store')
        require(digest(first) == digest(self._navigation_rows(profile, root)), 'final_navigation_metadata_CAS')
        return first

    def select_token(self, profile, token):
        uuid(token)
        selected = [row for row in self.recent(profile) if row['selection_token'] == token]
        require(len(selected) == 1, 'selection_not_in_actual_recent_results')
        fixed = selected[0]['fixed_reader_identity']
        # Only the chosen exact identity enters the ORIGINAL full native reader.
        reader = self.selected(profile, fixed)
        require(self._token(profile, fixed) == token and reader.selection == fixed['selection'],
                'selected_metadata_to_native_identity')
        return reader

    def _surface_record(self, root, mapping):
        with self._db(root, 'inspections.sqlite3') as c:
            row = c.execute('SELECT document,document_sha256 FROM casting_image_assessments_v1 WHERE assessment_id=? AND inspection_id=?',
                (mapping['source_analysis_id'], mapping['photo_id'])).fetchone()
        require(row is not None, 'retained_native_assessment')
        record = json.loads(row[0]); require(digest(record) == row[1], 'native_assessment_digest')
        return record

    def selected(self, profile, fixed_identity):
        """Exact internal durable identity lookup; independent of recent LIMIT50."""
        root = self._root(profile); row = self.bindings[profile]
        require(type(fixed_identity) is dict and set(fixed_identity) ==
                {'native_profile','owner','store','registration','selection'}
                and fixed_identity['native_profile'] == NATIVE[profile]
                and fixed_identity['owner'] == row['owner'] and fixed_identity['store'] == row['store_id']
                and fixed_identity['registration'] == row['registration'], 'same_durable_original_binding')
        selection = fixed_identity['selection']
        require(type(selection) is dict and set(selection) ==
                {'photo_id','result_id','mapping_sha256','confirmation_sha256'}, 'closed_durable_selection')
        uuid(selection['photo_id'])
        if profile == 'thread':
            with self._db(root, 'thread-type-v1.sqlite3') as c:
                found = c.execute('SELECT document FROM thread_results WHERE id=? AND photo=?',
                    (selection['result_id'], selection['photo_id'])).fetchone()
            require(found is not None, 'exact_retained_Thread_record')
            reader = self._reader(profile, root, json.loads(found[0]))
        else:
            uuid(selection['result_id'])
            with self._db(root, 'operator-multi-roi-v1.sqlite3') as c:
                found = c.execute('SELECT body,sha FROM bundle_mappings WHERE photo=? AND sha=? LIMIT 2',
                    (selection['photo_id'], selection['mapping_sha256'])).fetchall()
            require(len(found) == 1, 'exact_retained_Surface_mapping')
            mapping = json.loads(found[0][0]); require(digest(mapping) == found[0][1], 'retained_mapping_digest')
            reader = self._reader(profile, root, self._surface_record(root, mapping), mapping)
        require(reader.selection == selection, 'same_exact_retained_selection')
        return reader
