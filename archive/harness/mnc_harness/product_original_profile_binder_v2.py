"""Source-owned original native readers for the common profile report host.

No original Store/Journal/Review/Bundle constructor runs. Their ORIGINAL read
methods execute through mode=ro/query_only connections. Only original verifier
methods are admitted: no inspect/assess/preload/submit/control route is exposed.
The factory provides checked-raw original modules and verification-only engines.
"""
from contextlib import contextmanager
from copy import deepcopy
from html import escape
from pathlib import Path
from threading import RLock
import base64
import hashlib
import json
import os
import re
import sqlite3
from types import SimpleNamespace
from uuid import UUID

FILES = {
    'adapter': 'product_original_profile_report_v2.py',
    'storage': 'storage.py', 'manual': 'manual_roi.py',
    'reviews': 'roi_reference_review_v1.py',
    'surface_api': 'dino7b_surface_location_api_v1.py',
    'multi': 'product_multi_roi_v1.py', 'multi_api': 'product_multi_roi_api_v1.py',
    'thread_journal': 'thread_type_journal_v1.py',
    'thread_core': 'thread_context25_type_v1.py',
    'thread_api': 'thread_type_api_v3.py', 'editable': 'editable_report_v5.py'}


def require(value, code):
    if value is not True:
        raise ValueError('original_profile_binder_' + code)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


def human_fragment(value, maximum=180):
    """Hide a suspicious source fragment whole; never substitute a fake label."""
    if (type(value) is not str or not 0 < len(value.strip()) <= maximum
            or any(ord(c) < 32 for c in value)
            or re.search(r'https?://|file:|[A-Za-z]:[\\/]|[\\/]|[0-9a-f]{32,64}|'
                         r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|<[^>]*>', value, re.I)):
        return None
    return value.strip()


@contextmanager
def readonly(file):
    file = Path(file)
    require(file.is_absolute() and file.is_file() and not file.is_symlink(), 'registered_native_database')
    c = sqlite3.connect(file.as_uri() + '?mode=ro', uri=True, timeout=2)
    c.row_factory = sqlite3.Row
    try:
        c.execute('PRAGMA query_only=ON')
        require(c.execute('PRAGMA query_only').fetchone()[0] == 1, 'native_readonly_connection')
        yield c
    finally:
        if c.in_transaction:
            c.rollback()
        c.close()


def native_bytes(file, expected_sha):
    """Bounded original PNG read; no file is created or rewritten."""
    file = Path(file)
    require(file.is_file() and not file.is_symlink() and not file.parent.is_symlink(), 'native_image_no_links')
    before = file.stat()
    with file.open('rb') as stream:
        first = os.fstat(stream.fileno()); raw = stream.read(16*1024**2+1); last = os.fstat(stream.fileno())
    after = file.stat()
    stable = lambda v: (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
    require(stable(before) == stable(after) and stable(first) == stable(last)
            and (before.st_dev, before.st_ino) == (first.st_dev, first.st_ino)
            and len(raw) <= 16*1024**2 and hashlib.sha256(raw).hexdigest() == expected_sha,
            'same_original_image_bytes')
    return raw


def named_native_fragment(native, image, language):
    """Original selected map/notes only; no per-ROI prediction or generated text."""
    mapping = native['mapping']; width, height = mapping['image']['width'], mapping['image']['height']
    photo = base64.b64encode(image).decode('ascii')
    parts = ['<section><h2>' + ('검사 부위' if language == 'ko' else 'Vùng kiểm tra')
        + '</h2><div class="er-photo"><img alt="ROI" src="data:image/png;base64,' + photo
        + '"><svg viewBox="0 0 ' + str(width) + ' ' + str(height) + '">']
    for region in mapping['regions']:
        x0, y0, x1, y1 = region['native_bbox']
        parts.append('<rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="#176da6" stroke-width="4"/>' %
            (x0, y0, x1-x0, y1-y0))
    parts.append('</svg></div>')
    fields = {'observations': ('관찰','Quan sát'), 'cause_review': ('원인 검토','Xem xét nguyên nhân'),
        'actions': ('조치','Biện pháp'), 'responsible': ('담당','Người phụ trách'), 'remarks': ('비고','Ghi chú')}
    authored = native['operator_report']['regions']
    for region in mapping['regions']:
        parts.append('<h3>' + escape(region['name']) + '</h3>')
        notes = authored.get(region['region_id'], {})
        for key, labels in fields.items():
            value = notes.get(key, '')
            if value:
                parts.append('<p><strong>' + labels[0 if language == 'ko' else 1] + '</strong> · ' + escape(value) + '</p>')
    return ''.join(parts) + '</section>'


def native_store_pins(bindings, value):
    """Root-owned marker pins, separate from the logical registration folder."""
    if value is None:value={}
    require(type(value)is dict and set(value)==({'surface'}if 'surface'in bindings else set()),
        'explicit_native_store_identity_pins')
    for spec in value.values():
        require(type(spec)is dict and set(spec)=={'document','canonical_document_sha256'}
            and type(spec['document'])is dict
            and set(spec['document'])=={'schema_version','store_uuid','root','database'},'closed_native_store_identity_pin')
        document=spec['document'];sha=spec['canonical_document_sha256']
        require(type(document['schema_version'])is int and document['schema_version']==1
            and type(document['store_uuid'])is str and str(UUID(document['store_uuid']))==document['store_uuid']
            and type(document['root'])is str and type(document['database'])is str
            and Path(document['root']).is_absolute()and Path(document['database']).is_absolute(),
            'canonical_native_store_identity_document')
        require(type(sha)is str and re.fullmatch('[0-9a-f]{64}',sha)is not None
            and digest(document)==sha,'pinned_native_store_identity_digest')
    return deepcopy(value)


class OriginalReaderBinder:
    """Factory47+ capability binder, not an HTTP-configurable adapter.

    modules are exact checked-raw ORIGINAL modules named in FILES, belonging to
    source_pins. engines contains only recipe, verify_sources, verify_result and
    public_result capabilities from the original engines (no model constructor).
    Surface resident results need the ORIGINAL resident verifier, not the cold
    verifier alone. Root's original authority/owner/store pins stay unchanged.
    """
    def __init__(self, *, modules, source_pins, bindings, engines, read_pin,
                 verify_sources, verify_owner, evidence_revision, native_store_identities=None, authorized=False):
        require(authorized is True and type(modules) is dict and set(modules) == set(FILES)
                and type(bindings) is dict and bool(bindings) and set(bindings) <= {'thread','surface'}
                and type(engines) is dict and set(engines) == set(bindings)
                and callable(read_pin) and callable(verify_sources) and callable(verify_owner), 'explicit_factory_source_authority')
        self.m, self.bindings, self.engines = modules, deepcopy(bindings), engines
        self.native_store_identities=native_store_pins(bindings,native_store_identities)
        self.read_pin, self.verify, self.owner = read_pin, verify_sources, verify_owner
        require(type(evidence_revision) is int and evidence_revision > 0, 'registered_evidence_revision')
        self.evidence_revision = evidence_revision
        rows = {str(Path(row['path']).resolve()): row for row in source_pins}
        require(len(rows) == len(source_pins), 'unique_original_source_pins')
        self.verify()
        for name, basename in FILES.items():
            file = Path(modules[name].__file__).resolve()
            require(file.name == basename and str(file) in rows, 'checked_raw_original_module_member')
            self.read_pin(rows[str(file)])
        for profile, engine in engines.items():
            for method_name in ('verify_sources', 'verify_result'):
                method = getattr(engine, method_name)
                file = str(Path(method.__func__.__code__.co_filename).resolve())
                require(file in rows, 'original_engine_verifier_source_member')
                self.read_pin(rows[file])
        self.facades = {}

    def _root(self, profile):
        require(profile in self.bindings, 'registered_profile')
        self.verify(); row = self.bindings[profile]
        document = json.loads(self.read_pin(row['registration']))
        raw_root = Path(document['data_dir'])
        require(raw_root.is_absolute() and not raw_root.is_symlink(), 'registered_original_root')
        root = raw_root.resolve()
        require(root.is_dir() and self.owner(profile, row) is True, 'same_original_root_owner')
        self.engines[profile].verify_sources()
        return root

    def verify_store(self, profile, root, store_id):
        require(root == self._root(profile) and store_id == self.bindings[profile]['store_id'], 'fixed_store_join')
        if profile == 'surface':
            with readonly(root/'inspections.sqlite3') as c:
                row = c.execute('SELECT document FROM manual_roi_identity WHERE id=1').fetchone()
            require(row is not None, 'original_manual_store_marker')
            identity = json.loads(row[0])
            expected=self.native_store_identities['surface']
            require(root.name==store_id and type(identity)is dict
                    and identity==expected['document'] and digest(identity)==expected['canonical_document_sha256']
                    and Path(identity['root']).resolve()==root
                    and Path(identity['database']).resolve()==root/'inspections.sqlite3', 'actual_Surface_store_identity')
        else:
            # Original Thread store identity is the approved data_dir UUID;
            # original registration/ready joins remain the owner's verifier.
            require(root.name == store_id and (root/'thread-type-v1.sqlite3').is_file(), 'actual_Thread_store_identity')
        return True

    def _facade(self, profile):
        root = self._root(profile)
        self.verify_store(profile, root, self.bindings[profile]['store_id'])
        if profile in self.facades:
            return self.facades[profile]
        if profile == 'thread':
            journal = object.__new__(self.m['thread_journal'].ThreadTypeJournal)
            journal.root, journal.lock = root, RLock()
            journal.connection = lambda: readonly(root/'thread-type-v1.sqlite3')
            self.facades[profile] = (journal, None, None)
            return self.facades[profile]
        # Preserve the original class methods and type checks, while replacing
        # only this private instance's connection capability with read-only IO.
        store = object.__new__(self.m['storage'].Store)
        store.root, store.images, store.db_path = root, root/'images', root/'inspections.sqlite3'
        store._connection = lambda: readonly(store.db_path)
        with store._connection() as c:
            identity = json.loads(c.execute('SELECT document FROM manual_roi_identity WHERE id=1').fetchone()[0])
        manual = object.__new__(self.m['manual'].ManualROIStore)
        manual.store, manual.binding_sha256 = store, digest(identity)
        reviews = object.__new__(self.m['reviews'].ROIReferenceReviewStore)
        reviews.manual, reviews.store = manual, store
        journal = object.__new__(self.m['surface_api'].SurfaceLocationJournal)
        journal.manual, journal.store, journal.reviews = manual, store, reviews
        journal.engine, journal.sources, journal.lock = self.engines[profile], self.verify, RLock()
        repo = object.__new__(self.m['multi'].BundleStore)
        repo.path, repo.lock = root/'operator-multi-roi-v1.sqlite3', RLock()
        repo.connect = lambda: readonly(repo.path)
        bridge = self.m['multi_api'].OriginalBridge(journal, 'surface-native9')
        self.facades[profile] = (journal, repo, bridge)
        return self.facades[profile]

    def make_fixed_reader(self, profile, selection, native_record, native_mapping):
        journal, repo, bridge = self._facade(profile)
        root = self._root(profile); selected = deepcopy(selection); frozen = deepcopy(native_record)
        row = self.bindings[profile]; photo, result = selected['photo_id'], selected['result_id']
        if profile == 'thread':
            require(native_mapping is None, 'Thread_original_crop_only')
            reports = object.__new__(self.m['editable'].RevisionStore)
            reports.root, reports.lock = root/'editable-reports-v1/thread-conditional', RLock()
            def original():
                record = journal.record(photo, result)
                require(record == frozen, 'immutable_selected_Thread_record')
                return record
            def current(): return journal.state(photo)
            def saved(revision):
                record = original()
                identity = {'scope': 'thread-conditional', 'inspection_id': photo,
                    'result_id': result, 'original_record_sha256': digest(record)}
                rows = reports.load(photo, result, identity)
                number = len(rows) if revision is None else revision
                require(type(number) is int and 0 <= number <= len(rows), 'selected_native_Thread_Rn')
                image = native_bytes(journal.image_path(photo), record['snapshot']['image_sha256'])
                base = self.m['thread_api'].report_html(record, image, 'ko')
                readable = self.m['editable'].render_readable(base, rows[number-1] if number else None,
                    'ko', record, 'thread-conditional', current=current()['current_result_id'] == result)
                return {'scope': 'thread-conditional', 'revision': number, 'language': 'ko',
                    'metadata': {'identity': identity, 'revisions': rows}, 'original_html': readable}
            def validate(record, state, native_saved):
                require(record == original(), 'private_Thread_record_CAS')
                self.m['thread_core'].verify_crop_binding(record['crop_binding'])
                self.m['thread_api'].validate_result(record['result'], record['snapshot'], record['crop_binding'])
                self.engines[profile].verify_result(record['result'], record['snapshot'], record['crop_binding'])
            def document(language, native_revision=None):
                require(language in ('ko','vi'), 'native_document_language')
                record = original(); native = saved(native_revision); number = native['revision']
                image = native_bytes(journal.image_path(photo), record['snapshot']['image_sha256'])
                base = self.m['thread_api'].report_html(record, image, language)
                html = self.m['editable'].render_readable(base,
                    native['metadata']['revisions'][number-1] if number else None, language,
                    record, 'thread-conditional', current=current()['current_result_id'] == result)
                return {'html': html, 'native_snapshot': native, 'photo_png': image,
                    'image_sha256': record['snapshot']['image_sha256']}
        else:
            mapping_id = native_mapping['mapping_id']; frozen_map = deepcopy(native_mapping)
            public_metadata = {}
            def original():
                value = journal.retained(photo, result)
                require(value['record'] == frozen, 'immutable_selected_Surface_record')
                return value
            def mapping():
                value = repo.mapping(photo, mapping_id)
                require(value == frozen_map, 'immutable_selected_Surface_mapping')
                bundle = repo.get(photo, value['bundle_revision'])
                replay = self.m['multi'].map_original(bundle, bridge.source(photo, result))
                require(all(value[key] == val for key, val in replay.items()), 'original_native_mapping_replay')
                return value
            def current():
                inspection = journal.store.get_inspection(photo).model_dump(mode='json')
                public_metadata.clear()
                public_metadata.update({name: inspection[name] for name in ('filename','part_number','created_at')})
                return {'bundle': repo.get(photo), 'context': bridge.context(photo),
                    'public_label_metadata': deepcopy(public_metadata)}
            def saved(revision):
                value = mapping(); versions = repo.report_versions(mapping_id)
                if revision == 0:
                    report = {'revision': 0, 'regions': {}}
                else:
                    report = repo.report(mapping_id, revision)
                # R0 is an explicit absence of authored notes, bound to the
                # actual map; these fields do not fabricate an authored Rn.
                if report['revision'] == 0:
                    report = {**report, 'mapping_id': mapping_id, 'mapping_sha256': digest(value)}
                context = bridge.context(photo)
                return {'scope': 'surface-native9', 'mapping': value, 'operator_report': report,
                    'operator_report_history': versions,
                    'current': repo.current(repo.get(photo), value, context)}
            def validate(retained, context, native_saved):
                # Invokes original reference/history/receipt/native9 replay;
                # SQL digests and private flags never substitute for it.
                require(retained == journal.retained(photo, result)
                        and native_saved['mapping'] == mapping(), 'private_Surface_retained_and_map_CAS')
            def document(language, native_revision=None):
                require(language in ('ko','vi'), 'native_document_language')
                retained = original(); native = saved(native_revision)
                image = native_bytes(journal.store.image_path(photo), frozen['request']['image']['image_sha256'])
                base = self.m['surface_api'].render_surface_report(retained, image, language)
                readable = self.m['editable'].render_readable(base, None, language, frozen,
                    'surface-native9', current=retained['current'], operator_review=retained['operator_review'])
                require('</main>' in readable, 'original_readable_document_root')
                readable = readable.replace('</main>', named_native_fragment(native, image, language) + '</main>', 1)
                return {'html': readable, 'native_snapshot': deepcopy(native), 'photo_png': image,
                    'image_sha256': frozen['request']['image']['image_sha256']}
        reader = self.m['adapter'].OriginalProfileReader(
            profile='thread-conditional' if profile == 'thread' else 'surface-native9',
            owner=row['owner'], store_id=row['store_id'], registration=row['registration'],
            evidence_revision=self.evidence_revision, selection=selected,
            read_original=original, read_current=current, read_saved=saved,
            verify_original=validate, verify_sources=self.verify,
            verify_owner=lambda: self.owner(profile, row), authorized=True)
        # This private callback is never serialized into prompts or source CAS.
        # Surface returns exact PNG separately: saved DTOs remain JSON-safe.
        reader.read_native_document = document
        def public_label(language):
            require(language in ('ko','vi'), 'public_label_language')
            if profile == 'thread':
                snapshot = frozen['snapshot']; code = frozen['result']['source_type_id']
                parts = ['나사산 검사' if language == 'ko' else 'Kiểm tra ren',
                    self.m['adapter'].THREAD_LABELS[language][code]]
                actor = human_fragment(snapshot['confirmed_by'], 80)
                if actor: parts.append(actor)
                x0, y0, x1, y1 = snapshot['roi_xyxy']
                parts.append('ROI ' + ', '.join(str(v) for v in (x0,y0,x1-x0,y1-y0)))
            else:
                # Populated by the same read_current copies covered by the
                # reader's final native CAS. No timestamp or filename invented.
                require(bool(public_metadata), 'qualified_original_label_metadata')
                parts = ['표면 검사' if language == 'ko' else 'Kiểm tra bề mặt']
                for key in ('filename','part_number','created_at'):
                    fragment = human_fragment(public_metadata[key])
                    if fragment and not (key == 'part_number' and re.search(r'(?:^|[-_])DEV\d*$', fragment, re.I)):
                        parts.append(fragment)
            return ' · '.join(parts)
        reader.public_label = public_label
        return reader


def build_handoff(repo, *, original_modules, profile_modules, original_bindings,
                  engine_verifiers, source_pins, read_pin, verify_sources,
                  verify_owner, commit_generated, evidence_revision, native_store_identities=None, authorized=False):
    """Complete source binding for the optional common host profile installer.

    Original modules/engine verification objects are checked-raw factory-owned
    capabilities. No arbitrary module import, source path from HTTP, original
    model manager construction or upstream request is performed here.
    commit_generated(profile,c,result) is supplied by the installed operating
    request state, after exact owned Codex cleanup, in the SAME repo transaction.
    """
    require(authorized is True and type(profile_modules) is dict
            and set(profile_modules) == {'handoff','index'} and callable(commit_generated),
            'source_bound_operating_profile_composition')
    rows = {str(Path(row['path']).resolve()): row for row in source_pins}
    for name, basename in {'handoff':'product_original_profile_handoff_v4.py',
                           'index':'product_original_profile_index_v1.py'}.items():
        file = Path(profile_modules[name].__file__).resolve()
        require(file.name == basename and str(file) in rows, 'profile_module_source_member')
        read_pin(rows[str(file)])
    binder = OriginalReaderBinder(modules=original_modules, source_pins=source_pins,
        bindings=original_bindings, engines=engine_verifiers, read_pin=read_pin,
        verify_sources=verify_sources, verify_owner=verify_owner,
        evidence_revision=evidence_revision, native_store_identities=native_store_identities, authorized=True)
    index = profile_modules['index'].NativeOriginalIndex(
        workspace=Path(__file__).resolve().parents[1], bindings=original_bindings,
        read_pin=read_pin, verify_sources=verify_sources, verify_owner=verify_owner,
        verify_store=binder.verify_store, make_fixed_reader=binder.make_fixed_reader, authorized=True)
    def bind(reader):
        profile = {'thread-conditional':'thread', 'surface-native9':'surface'}[reader.profile]
        return original_modules['adapter'].compose_profile_callbacks(repo, reader,
            verify=verify_sources,
            commit_generated=lambda connection, result: commit_generated(profile, connection, result),
            authorized=True)
    handoff = profile_modules['handoff'].RecentOriginalResults(
        reader_type=original_modules['adapter'].OriginalProfileReader,
        read_recent_readers=index.recent, read_selected_reader=index.selected,
        bind_callbacks=bind, verify_sources=verify_sources,
        verify_owners=lambda profile: verify_owner(profile, original_bindings[profile]), authorized=True)
    return handoff


def build_verification_engines(*, engine_modules, original_bindings,
                               thread_freeze, surface_cold_freeze,
                               surface_warm_authority, catalog_sha256,
                               read_pin, source_pins, authorized=False):
    """Construct ONLY original proof readers; never a resident session/manager.

    ThreadEngine4 and the cold SurfaceEngine1 constructors perform source/recipe
    verification and leave head/backbone unloaded. The resident SurfaceEngine5
    constructor is deliberately NOT called because it constructs a session.
    Its original verification methods are bound to a verification-only instance
    with the same source/recipe authority fields; no session attribute exists.
    """
    require(authorized is True and set(engine_modules) == {'thread','surface_cold','surface_warm'},
            'original_engine_module_set')
    rows = {str(Path(row['path']).resolve()): row for row in source_pins}
    for name, basename in {'thread':'thread_context25_type_engine_v4.py',
                           'surface_cold':'dino7b_surface_location_engine_v1.py',
                           'surface_warm':'Surface_resident_engine_v5.py'}.items():
        file = Path(engine_modules[name].__file__).resolve()
        require(file.name == basename and str(file) in rows, 'checked_original_engine_module')
        read_pin(rows[str(file)])
    for row in (thread_freeze, surface_cold_freeze, surface_warm_authority):
        read_pin(row)
    thread_root = Path(json.loads(read_pin(original_bindings['thread']['registration']))['data_dir']).resolve()
    thread = engine_modules['thread'].ThreadContext25TypeEngine(
        data_dir=thread_root, source_freeze=Path(thread_freeze['path']).resolve())
    require(thread._torch is None and thread._state is None, 'Thread_head_backbone_not_loaded')
    cold = engine_modules['surface_cold'].SurfaceLocationEngine(
        None, Path(surface_cold_freeze['path']).resolve(), catalog_sha256=catalog_sha256)
    warm = object.__new__(engine_modules['surface_warm'].SurfaceResidentEngine)
    warm.cold, warm.recipe, warm.reviews = cold, cold.recipe, None
    warm.source_pin = dict(surface_warm_authority, path=str(Path(surface_warm_authority['path']).resolve()))
    warm.static = json.loads(read_pin(surface_warm_authority))
    require(warm.static.get('review_state') == 'Root_reviewed_frozen'
            and warm.static.get('Surface_original7B_resident_product_reviewed') is True
            and warm.static['cold_product_registration'] == cold.source_pin,
            'same_original_Surface_warm_cold_verification_authority')
    thread.verify_sources(); warm.verify_sources()
    return {'thread': SimpleNamespace(verify_sources=thread.verify_sources, verify_result=thread.verify_result),
            'surface': SimpleNamespace(recipe=warm.recipe, verify_sources=warm.verify_sources,
                verify_result=warm.verify_result, public_result=warm.public_result)}


def build_team_followup(inner, repo, *, adapter_module, verify, project_components, map_original,
                        commit_generated, owner, store_id, registration,
                        verify_original_owner, evidence_revision,
                        read_native_document, authorized=False):
    """Separate original-profile prompt for Team with NO eligible mapped types.

    The positive supported-types core/grant remains unchanged. This closure is
    factory-owned; the new operating route admits only this separate prompt and
    exact original request binding, under the same host request ledger.
    """
    require(authorized is True and all(callable(v) for v in (verify, project_components, map_original,
        commit_generated, verify_original_owner, read_native_document)), 'explicit_Team_followup_source_authority')
    side = inner.state.product_multi_roi_v1
    native_repo, bridge = side['store'], side['bridge']
    journal = inner.state.team_product_journal
    def resolve(photo, key):
        adapter_module.identifier(photo); adapter_module.identifier(key)
        verify(); require(verify_original_owner() is True, 'same_original_Team_owner')
        selected_map = native_repo.mapping(photo, key)
        selected_result = selected_map['source_analysis_id']
        retained = journal.retained(photo, selected_result)
        product = retained['record']['result']['product']
        require(product in ('AMF','ANMF'), 'original_registered_Team_product')
        native_profile = {'AMF':'team-amf','ANMF':'team-anmf'}[product]
        selection = {'photo_id': photo, 'result_id': selected_result,
            'mapping_sha256': digest(selected_map), 'confirmation_sha256': selected_map['confirmation_sha256']}
        def mapping():
            value = native_repo.mapping(photo, key)
            require(value == selected_map, 'fixed_Team_followup_mapping')
            source = bridge.source(photo, selected_result)
            bundle = native_repo.get(photo, value['bundle_revision'])
            replay = map_original(bundle, source)
            require(all(value[name] == field for name, field in replay.items()), 'original_Team_mapping_replay')
            return value
        def original(): return journal.retained(photo, selected_result)
        def no_types(value, mapped, context):
            bundle = native_repo.get(photo, mapped['bundle_revision'])
            current_bundle = native_repo.get(photo)
            current = native_repo.current(current_bundle, mapped, context)
            result = value['record']['result']
            projected = project_components(value,
                declared_assessment_digest=result['component_type_assessment_sha256'],
                bundle=bundle, mapping=mapped, declared_mapping_digest=digest(mapped),
                current_bundle=current_bundle, current_context=context,
                current=current, language='ko')
            require(projected['current'] is current and projected['independent_operator_ROI_prediction'] is False,
                    'original_Team_whole_image_scope')
            components = result['component_type_assessment']['components']
            eligible = any(component['positive_native_pixels_in_region'] > 0
                and components[component['component_number']-1]['internal_type_code'] in (1,2,3)
                for region in projected['regions'] for component in region['components'])
            require(eligible is False, 'no_eligible_actual_native_mapped_types')
            return True
        def current():
            context = bridge.context(photo); mapped = mapping()
            return {'bundle': native_repo.get(photo), 'context': context,
                'no_eligible_mapped_types': no_types(original(), mapped, context)}
        def saved(revision):
            mapped = mapping()
            report = native_repo.report(key, revision) if revision != 0 else {'revision':0,'regions':{}}
            if report['revision'] == 0:
                report = {**report, 'mapping_id': key, 'mapping_sha256': digest(mapped)}
            layer = inner.state.operator_r01_r02_v1['store']
            # Private source provenance, not rewritten machine facts or a new
            # authored native Rn. Including it in the selected report snapshot
            # preserves exact original R01/R02 records for saved/PDF CAS.
            report = {**report, 'original_authored_records': {
                'r01': layer.get(mapped, report['revision']),
                'r02': layer.get_r02(mapped, report['revision'])}}
            return {'scope': native_profile, 'mapping': mapped, 'operator_report': report,
                'operator_report_history': native_repo.report_versions(key),
                'current': native_repo.current(native_repo.get(photo), mapped, bridge.context(photo))}
        def validate(value, context, native_saved):
            require(value == journal.retained(photo, selected_result)
                    and native_saved['mapping'] == mapping(), 'private_Team_followup_retained_map_CAS')
            no_types(value, native_saved['mapping'], context['context'])
        reader = adapter_module.OriginalProfileReader(profile=native_profile,
            owner=owner, store_id=store_id, registration=registration,
            evidence_revision=evidence_revision, selection=selection,
            read_original=original, read_current=current, read_saved=saved,
            verify_original=validate, verify_sources=verify,
            verify_owner=verify_original_owner, authorized=True)
        def document(language, native_revision=None):
            native = saved(native_revision)
            value = read_native_document(photo, key, language, deepcopy(native))
            require(type(value) is dict and set(value) == {'html','photo_png','image_sha256'},
                    'Team_native_captured_DTO_document')
            return {**value, 'native_snapshot': native}
        reader.read_native_document = document
        callbacks = adapter_module.compose_profile_callbacks(repo, reader, verify=verify,
            commit_generated=lambda c, result: commit_generated('team-followup', c, result), authorized=True)
        snapshot = reader.read()
        def bound_current(selected_photo, selected_key):
            require(selected_photo == photo and selected_key == key, 'same_Team_followup_photo_key')
            return {'snapshot': callbacks['store'].current(), 'notes': {}}
        return {**callbacks, 'read_current': bound_current, 'repo': repo,
            'selected_photo': photo, 'selected_key': key,
            'subject_identity': callbacks['store'].subject(snapshot),
            'fixed_reader_identity': {'native_profile': native_profile, 'owner': owner,
                'store': store_id, 'registration': deepcopy(registration), 'selection': selection}}
    return resolve


def read_native_document(reader, language, native_revision=None, *, static_document):
    """Factory source-bound static renderer; PNG bytes stay outside JSON facts.

    static_document is the existing checked PDF helper that inlines its exact
    CSS/logo and strips active/network content. Caller applies its same-owner
    route shield and sandbox iframe; no browser/renderer is started here.
    """
    require(language in ('ko','vi') and callable(static_document)
            and callable(getattr(reader, 'read_native_document', None)), 'qualified_native_document_callback')
    before = reader.read(native_revision)
    value = reader.read_native_document(language, native_revision)
    require(type(value) is dict and set(value) == {'html','native_snapshot','photo_png','image_sha256'}
            and type(value['html']) is str and type(value['photo_png']) is bytes
            and value['native_snapshot'] == before['original_saved_snapshot']
            and value['image_sha256'] == before['binding']['photo_sha256']
            and hashlib.sha256(value['photo_png']).hexdigest() == value['image_sha256'], 'same_native_photo_map_Rn_document')
    document = static_document(value['html'])
    require(type(document) is bytes and len(document) > 0, 'selfcontained_native_document_bytes')
    require(digest(reader.read(native_revision)) == digest(before), 'native_document_final_original_CAS')
    return {'document': document, 'snapshot_sha256': digest(before),
        'original_saved_Rn_provenance': deepcopy(before['original_saved_Rn_provenance'])}
