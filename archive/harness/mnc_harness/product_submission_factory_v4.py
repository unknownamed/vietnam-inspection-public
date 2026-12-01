"""Reviewed fixed product compositions. Import starts no app, server, query or model."""
from pathlib import Path
from uuid import UUID
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parents[1]
SELF = 'mnc_harness/product_submission_factory_v4.py'
LAUNCHER = 'tools/run-submission-product-v4.py'
DRAIN = 'mnc_harness/product_submission_drain_v1.py'
RECOVERY = ('mnc_harness/product_connection_recovery_v1.py',
            'mnc_harness/roi_inspection_static/product-connection-recovery-v1.js')
THREAD_RECOVERY = ('mnc_harness/product_thread_connection_recovery_v2.py',
                   'mnc_harness/roi_inspection_static/product-thread-connection-recovery-v2.js')
CANCEL = ('mnc_harness/product_query_cancel_overlay_v4.py',
          'mnc_harness/roi_inspection_static/product-query-cancel-overlay-v2.js')
BRIDGE = ('mnc_harness/thread_context25_type_query1_guard_v3.py',
          'tools/run-lab-thread-context25-type-query1-v3.py',
          'mnc_harness/thread_context25_type_query_verifier_v3.py',
          'mnc_harness/thread_context25_type_engine_v4.py')
FUNCTIONAL_PURPOSE = 'finite_product_functional_acceptance_cancel_stop_phase_repair_v3'
FUNCTIONAL_HISTORY = {
    'path': 'qa-output/product-first-actual-acceptance-v1/Root-Thread-functional-engine-registration-v1.json',
    'sha256': 'b139ae5a1e79dd19af3b1890d02993daf8e547690a4d13d38d5f3b8b5ad4d908', 'bytes': 11178,
}
HISTORY_QUALIFICATION = {
    'path': 'qa-output/product-first-actual-acceptance-v1/Root-natural-product-query-qualification-v1.json',
    'sha256': '52e1fb13c6167965ebb77d2741d40048feb3eca6705954c7eebe88671d3f80b4', 'bytes': 4183,
}
BASES = {
    'casting-api14': ('qa-output/product-roi-followup-2026-10-18-v1/Root-source-freeze-v14-v2.json',
                      '36fcfe73226119a15a9d6391a2199d42f723ee4720ca156299d369bd7f38540f', 16895),
    'surface-native9': ('qa-output/surface7b-location-product-preparation-v1/Root-source-freeze-v1.json',
                        '4962d63de22bdb539468be65432474fb2c40d809d189d67a3df8f417e0057a09', 11538),
    'thread-conditional': ('qa-output/thread-context25-history-api-v1/Root-source-freeze-v1.json',
                           '68314238664e5e1bcf6cee060818dfe68326d38bf8f0e4c1fe9ca31046f736c0', 10671),
}
DISPLAY = 'qa-output/surface7b-location-product-preparation-v1/Root-report-logo-source-freeze-v1.json'
SCRIPT_PATHS = {'casting-api14': '/casting-head512-image-ui-v14.js',
                'surface-native9': '/surface-location-ui-v1.js', 'thread-conditional': '/thread-type-v3.js'}
KINDS = {'casting-api14': 'casting', 'surface-native9': 'surface', 'thread-conditional': 'thread'}


def require(value, code):
    if value is not True:
        raise ValueError('Submission_' + code)


def project_path(value):
    p = Path(value)
    p = p if p.is_absolute() else ROOT / p
    require(p.is_relative_to(ROOT) and '..' not in p.parts, 'private_project_path')
    for q in (p, *p.parents):
        if q == ROOT.parent:
            break
        require(not q.is_symlink() and not q.is_junction(), 'no_linked_registration')
    require(p.resolve().is_relative_to(ROOT), 'resolved_project_path')
    return p.resolve()


def read_pin(ref):
    require(type(ref) is dict and set(ref) == {'path', 'sha256', 'bytes'}, 'exact_three_pin')
    require(type(ref['bytes']) is int and 0 < ref['bytes'] <= 8 * 1024 * 1024, 'bounded_source_or_small_head')
    require(type(ref['sha256']) is str and len(ref['sha256']) == 64
            and all(c in '0123456789abcdef' for c in ref['sha256']), 'canonical_SHA256')
    p = project_path(ref['path'])
    with p.open('rb') as stream:
        before = os.fstat(stream.fileno())
        require(before.st_size == ref['bytes'], 'registered_size')
        raw = stream.read(8 * 1024 * 1024 + 1)
        after = os.fstat(stream.fileno())
    def identity(s):
        return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns,
                s.st_birthtime_ns if os.name == 'nt' else s.st_ctime_ns)
    require(identity(before) == identity(after) == identity(p.stat()), 'registered_FD_identity')
    require(hashlib.sha256(raw).hexdigest() == ref['sha256'], 'registered_SHA256')
    return raw


class SourceAuthority:
    def __init__(self, *, scope, base_freeze, supplement, supplement_sha256):
        require(scope in BASES, 'explicit_fixed_scope')
        self.scope = scope
        name, digest, size = BASES[scope]
        self.base = {'path': name, 'sha256': digest, 'bytes': size}
        require(project_path(base_freeze) == project_path(name), 'same_qualified_base_registration')
        self.base_raw = read_pin(self.base)
        base = json.loads(self.base_raw)
        require(base.get('review_state') == 'Root_reviewed_frozen', 'base_Root_review')
        refs = base.get('source_pins')
        require(type(refs) is list and 0 < len(refs) <= 256
                and sum(x['bytes'] for x in refs) <= 32 * 1024 * 1024, 'bounded_base_closure')
        require(len({str(project_path(x['path'])) for x in refs}) == len(refs), 'unique_base_source_pins')
        for ref in refs:
            read_pin(ref)
        self.functional = None
        self.functional_raw = None
        self.functional_budget = None
        self.history_qualification = None
        path = project_path(supplement)
        self.ref = {'path': str(path), 'sha256': supplement_sha256, 'bytes': path.stat().st_size}
        self.raw = read_pin(self.ref)
        self.data = json.loads(self.raw)
        require(self.data.get('review_state') == 'Root_reviewed_product_submission_composition_v1'
                and self.data.get('scope') == scope, 'supplement_Root_scope_review')
        b = self.data.get('base_source_freeze')
        require(type(b) is dict and set(b) == {'path', 'sha256', 'bytes'}
                and project_path(b['path']) == project_path(name)
                and b['sha256'] == digest and b['bytes'] == size, 'supplement_exact_base_authority')
        require(self.data.get('connection_recovery_enabled') is True, 'recovery_explicitly_reviewed')
        require(type(self.data.get('cancellation_enabled')) is bool, 'explicit_cancellation_selection')
        self.functional = self.data.get('functional_engine_registration')
        require(scope != 'thread-conditional' or self.functional is not None,
                'new_Thread_bridge_requires_explicit_functional_registration')
        if self.functional is not None:
            require(scope == 'thread-conditional', 'functional_override_Thread_only')
            self.functional_raw = read_pin(self.functional)
            functional = json.loads(self.functional_raw)
            require(functional.get('review_state') == 'Root_reviewed_frozen'
                    and functional.get('purpose') == FUNCTIONAL_PURPOSE
                    and functional.get('new_model_QUERY_budget') == 7
                    and functional.get('new_optimizer_updates') == 0
                    and functional.get('existing_products_replaced') is False,
                    'finite_functional_registration_authority')
            origin = functional.get('original_base_freeze')
            require(type(origin) is dict and set(origin) == {'path', 'sha256', 'bytes'}
                    and project_path(origin['path']) == project_path(name)
                    and origin['sha256'] == digest and origin['bytes'] == size,
                    'functional_exact_original_base')
            def normalized(rows):
                require(type(rows) is list, 'explicit_source_graph')
                mapped = {}
                for row in rows:
                    read_pin(row)
                    name = str(project_path(row['path']))
                    require(name not in mapped, 'unique_functional_sources')
                    mapped[name] = (row['sha256'], row['bytes'])
                return mapped
            extra_refs = [r for r in self.data.get('source_pins', []) if r['path'] in BRIDGE]
            require(len(extra_refs) == len(BRIDGE) and {r['path'] for r in extra_refs} == set(BRIDGE),
                    'four_explicit_reviewed_Thread_bridge_sources')
            history = functional.get('additional_functional_history')
            require(type(history) is dict and set(history) == {'registration', 'qualification', 'read_only'}
                    and history['read_only'] is True, 'one_explicit_readonly_functional_history')
            require(normalized([history['registration']]) == normalized([FUNCTIONAL_HISTORY])
                    and normalized([history['qualification']]) == normalized([HISTORY_QUALIFICATION]),
                    'only_known_natural_query_history_qualified')
            prior = json.loads(read_pin(history['registration']))
            require(prior['source_pins'] == base['source_pins']
                    and prior.get('scope') == base.get('scope')
                    and prior.get('allowed_historical_source_registrations') ==
                    base.get('allowed_historical_source_registrations')
                    and prior.get('purpose') == 'finite_product_functional_acceptance_not_new_accuracy_or_training'
                    and prior.get('new_model_QUERY_budget') == 4
                    and prior.get('new_optimizer_updates') == 0, 'history_original_fixed_engine_authority')
            self.history_qualification = history['qualification']
            allowed = functional.get('allowed_historical_source_registrations')
            old_allowed = base.get('allowed_historical_source_registrations', [])
            require(type(allowed) is list and len(allowed) == len(old_allowed) + 1
                    and allowed[:-1] == old_allowed
                    and normalized([allowed[-1]]) == normalized([FUNCTIONAL_HISTORY]),
                    'original_history_prefix_plus_only_known_functional_history')
            require(functional.get('source_pins', [])[:len(base['source_pins'])] == base['source_pins']
                    and normalized(functional.get('source_pins')) ==
                    normalized(base['source_pins'] + extra_refs + [history['registration']])
                    and functional.get('scope') == base.get('scope'), 'functional_exact_54_source_graph')
            self.functional_budget = functional.get('functional_budget')
            budget = json.loads(read_pin(self.functional_budget))
            require(budget.get('purpose') == FUNCTIONAL_PURPOSE
                    and budget.get('max_new_query_attempts') == budget.get('max_new_backbone_forwards') == 7
                    and budget.get('optimizer_updates') == budget.get('REF_CAL_forward') == 0
                    and budget.get('new_GT_scoring') is budget.get('new_policy_selection') is False
                    and budget.get('no_automatic_retry') is True, 'finite_repair_two_additional_branches_only')
        self.recovery = THREAD_RECOVERY if scope == 'thread-conditional' else RECOVERY
        expected = {SELF, LAUNCHER, DRAIN, *self.recovery}
        if self.data['cancellation_enabled']:
            require(self.data.get('query_cancellation_reviewed') is True, 'cancellation_Root_review')
            expected.update(CANCEL)
        if self.functional is not None:
            expected.update(BRIDGE)
        refs = self.data.get('source_pins')
        require(type(refs) is list and len(refs) == len(expected)
                and {r['path'] for r in refs} == expected, 'exact_supplement_source_set')
        self.pins = {r['path']: r for r in refs}
        self.display = None
        if scope == 'surface-native9':
            self.display = self.data.get('display_freeze')
            require(type(self.display) is dict and project_path(self.display['path']) == project_path(DISPLAY),
                    'existing_Surface_logo_registration')
            display = json.loads(read_pin(self.display))
            require(display.get('review_state') == 'Root_reviewed_frozen_Surface_report_logo', 'Surface_logo_review')
            base_ref = display['base_freeze']
            require(project_path(base_ref['path']) == project_path(name)
                    and base_ref['sha256'] == digest and base_ref['bytes'] == size, 'Surface_logo_same_base')
            # The existing logo factory verifies its own exact two source pins too.
            require({r['path'] for r in display['source_pins']} == {
                'mnc_harness/dino7b_surface_location_report_logo_v1.py',
                'tools/run-dino7b_surface_location_report_logo_v1.py'}
                and len(display['source_pins']) == 2, 'Surface_logo_exact_sources')
            for row in display['source_pins']:
                read_pin(row)
        else:
            require(self.data.get('display_freeze') is None, 'no_cross_scope_display_registration')
        self.verify()

    def verify(self):
        require(read_pin(self.ref) == self.raw and read_pin(self.base) == self.base_raw,
                'original_source_authority_preserved')
        for ref in self.pins.values():
            read_pin(ref)
        if self.display is not None:
            read_pin(self.display)
        if self.functional is not None:
            require(read_pin(self.functional) == self.functional_raw, 'functional_registration_unchanged')
            read_pin(self.functional_budget)
            read_pin(self.history_qualification)


def create_app(data_dir, *, scope, base_freeze, supplement, supplement_sha256, session_id):
    """Create only the fixed existing app, then reviewed presentation/cancellation overlays."""
    require(str(UUID(session_id)) == session_id, 'canonical_session_UUID')
    authority = SourceAuthority(scope=scope, base_freeze=base_freeze, supplement=supplement,
                                supplement_sha256=supplement_sha256)
    store = project_path(data_dir)
    require(store.is_relative_to(ROOT / 'runtime'), 'private_runtime_store')
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'server_GPU_hidden')
    if scope == 'casting-api14':
        from .casting_head512_image_api_v14 import create_app as existing
        app = existing(store, source_freeze=project_path(base_freeze))
    elif scope == 'surface-native9':
        from .dino7b_surface_location_report_logo_v1 import create_app as existing
        app = existing(store, source_freeze=project_path(base_freeze),
                       display_freeze=project_path(authority.display['path']),
                       display_freeze_sha=authority.display['sha256'])
    else:
        from .thread_context25_type_engine_v4 import ThreadContext25TypeEngine
        from .thread_type_api_v3 import create_app as existing
        engine_freeze = project_path(authority.functional['path']) if authority.functional is not None else project_path(base_freeze)
        engine = ThreadContext25TypeEngine(data_dir=store, source_freeze=engine_freeze)
        app = existing(store, engine=engine, source_freeze=engine_freeze)
    recovery_pins = [authority.pins[name] for name in authority.recovery]
    if scope == 'thread-conditional':
        from .product_thread_connection_recovery_v2 import install_thread_connection_recovery
        install_thread_connection_recovery(app, source_pins=recovery_pins)
    else:
        from .product_connection_recovery_v1 import install_connection_recovery
        install_connection_recovery(app, script_path=SCRIPT_PATHS[scope], source_pins=recovery_pins)
    if authority.data['cancellation_enabled']:
        from .product_query_cancel_overlay_v4 import install_query_cancel_overlay
        install_query_cancel_overlay(app, kind=KINDS[scope], owner_session_id=session_id,
                                     source_pins=[authority.pins[name] for name in CANCEL])
    controller_state = None
    if authority.data['cancellation_enabled']:
        controller = app.state.product_query_cancel_v1
        original_verify = controller.verify

        def all_controller_sources():
            authority.verify()
            original_verify()
        controller.verify = all_controller_sources

        def controller_state():
            with controller.lock:
                row = controller.current
                if row is not None and row['started'] is False:
                    controller.cancel({k: row[k] for k in ('token', 'inspection_id', 'revision', 'session_id')})
                row = controller.current
                return {'query_controller_idle': row is None,
                        'cancel_controller_state': None if row is None else row['state']}
    app.state.submission_scope = scope
    app.state.submission_supplement = authority.ref
    app.state.submission_cancellation_enabled = authority.data['cancellation_enabled']
    authority.verify()
    from .product_submission_drain_v1 import SubmissionDrainASGI
    return SubmissionDrainASGI(app, session_id, scope=scope, validate_sources=authority.verify,
                               queries_authorized=scope != 'thread-conditional' or authority.functional is not None,
                               controller_state=controller_state)
