"""Surface native9 only: fixed original native9 model, explicit sampled-stop engine, reviewed overlays."""
from pathlib import Path
from uuid import UUID
import json
import os

# Reuse the reviewed bounded unaliased FD/SHA reader; bootstrap pins it before import.
from .product_submission_factory_v4 import ROOT, project_path, read_pin, require

SELF = 'mnc_harness/Surface_submission_factory_v2.py'
LAUNCHER = 'tools/run-Surface-submission-product-v2.py'
READ_HELPER = 'mnc_harness/product_submission_factory_v4.py'
READ_HELPER_SHA = '97cef72ebe83470f1c9edd8f5d76797478f45db82890368214913d01c290cdf7'
BASE = {'path': 'qa-output/surface7b-location-product-preparation-v1/Root-source-freeze-v1.json',
        'sha256': '4962d63de22bdb539468be65432474fb2c40d809d189d67a3df8f417e0057a09', 'bytes': 11538}
BRIDGE = ('mnc_harness/Surface_native9_query_guard_v2.py',
          'tools/run-lab-Surface-native9-query-v2.py',
          'mnc_harness/Surface_native9_query_verifier_v1.py',
          'mnc_harness/Surface_location_engine_v2.py')
RECOVERY = ('mnc_harness/product_connection_recovery_v1.py',
            'mnc_harness/roi_inspection_static/product-connection-recovery-v1.js')
CANCEL = ('mnc_harness/Surface_query_cancel_overlay_v1.py',
          'mnc_harness/roi_inspection_static/product-query-cancel-overlay-v2.js')
DRAIN = 'mnc_harness/product_submission_drain_v1.py'
REPLAY = 'mnc_harness/Surface_saved_result_replay_v3.py'
PURPOSE = 'finite_Surface_native9_functional_cancel_and_distinct_photo_v1'
DISPLAY = 'qa-output/surface7b-location-product-preparation-v1/Root-report-logo-source-freeze-v1.json'
LOGO = ('mnc_harness/dino7b_surface_location_report_logo_v1.py', 'tools/run-dino7b_surface_location_report_logo_v1.py')


def normalize(rows):
    require(type(rows) is list, 'Surface_explicit_source_graph')
    result = {}
    for row in rows:
        read_pin(row)
        name = str(project_path(row['path']))
        require(name not in result, 'Surface_unique_source_graph')
        result[name] = (row['sha256'], row['bytes'])
    return result


class SurfaceAuthority:
    def __init__(self, *, base_freeze, supplement, supplement_sha256):
        require(project_path(base_freeze) == project_path(BASE['path']), 'Surface_exact_API14_base')
        self.base_raw = read_pin(BASE)
        self.base = json.loads(self.base_raw)
        require(self.base.get('review_state') == 'Root_reviewed_frozen', 'Surface_original_base_review')
        original = self.base['source_pins']
        require(len(original) == 57, 'Surface_original_57_sources')
        normalize(original)
        path = project_path(supplement)
        self.ref = {'path': str(path), 'sha256': supplement_sha256, 'bytes': path.stat().st_size}
        self.raw = read_pin(self.ref)
        self.data = json.loads(self.raw)
        require(self.data.get('review_state') == 'Root_reviewed_product_submission_composition_v1'
                and self.data.get('scope') == 'surface-native9', 'Surface_Root_fixed_scope_composition')
        require(normalize([self.data['base_source_freeze']]) == normalize([BASE]), 'Surface_same_original_base')
        require(self.data.get('connection_recovery_enabled') is self.data.get('cancellation_enabled') is
                self.data.get('query_cancellation_reviewed') is True, 'Surface_reviewed_recovery_and_cancel_required')
        self.display_ref = self.data['display_freeze']
        require(project_path(self.display_ref['path']) == project_path(DISPLAY), 'Surface_exact_logo_registration')
        self.display_raw = read_pin(self.display_ref)
        display = json.loads(self.display_raw)
        require(display.get('review_state') == 'Root_reviewed_frozen_Surface_report_logo'
                and normalize([display['base_freeze']]) == normalize([BASE]), 'Surface_original_logo_bound_to_base')
        rows = self.data['source_pins']
        expected = {SELF, LAUNCHER, READ_HELPER, DRAIN, REPLAY, *BRIDGE, *RECOVERY, *CANCEL, *LOGO}
        require(len(rows) == len(expected) and {r['path'] for r in rows} == expected,
                'Surface_exact_supplement_sources')
        self.pins = {r['path']: r for r in rows}
        require(self.pins[READ_HELPER]['sha256'] == READ_HELPER_SHA, 'Surface_preserved_registration_reader')
        normalize(rows)
        require(normalize(display['source_pins']) == normalize([self.pins[n] for n in LOGO]), 'Surface_same_original_logo_sources')
        self.functional_ref = self.data['functional_engine_registration']
        self.functional_raw = read_pin(self.functional_ref)
        self.functional = json.loads(self.functional_raw)
        f = self.functional
        require(f.get('review_state') == 'Root_reviewed_frozen' and f.get('purpose') == PURPOSE
                and f.get('new_model_QUERY_budget') == 2 and f.get('new_optimizer_updates') == 0
                and f.get('existing_products_replaced') is False, 'Surface_finite_two_functional_queries_only')
        require(normalize([f['original_base_freeze']]) == normalize([BASE]), 'Surface_functional_base_authority')
        require(f.get('source_pins', [])[:57] == original
                and normalize(f['source_pins']) == normalize(original + [self.pins[n] for n in BRIDGE]),
                'Surface_original57_prefix_plus_only_four_bridge_sources')
        require(f.get('allowed_historical_source_registrations') == [BASE], 'Surface_original_base_readonly_history')
        self.budget_ref = f['functional_budget']
        budget = json.loads(read_pin(self.budget_ref))
        require(budget.get('purpose') == PURPOSE
                and budget.get('max_new_query_attempts') == 2 and budget.get('max_new_backbone_forwards') == 18
                and budget.get('optimizer_updates') == budget.get('REF_CAL_forward') == 0
                and budget.get('new_GT_scoring') is budget.get('new_policy_selection') is False
                and budget.get('no_automatic_retry') is True, 'Surface_fixed_cancel_and_other_photo_budget')
        self.verify()

    def verify(self):
        require(read_pin(BASE) == self.base_raw and read_pin(self.ref) == self.raw
                and read_pin(self.functional_ref) == self.functional_raw and read_pin(self.display_ref) == self.display_raw, 'Surface_registration_bytes_unchanged')
        for row in self.pins.values():
            read_pin(row)
        read_pin(self.budget_ref)


def create_app(data_dir, *, scope, base_freeze, supplement, supplement_sha256, session_id):
    require(scope == 'surface-native9' and str(UUID(session_id)) == session_id, 'Surface_scope_and_session_UUID')
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'Surface_local_server_GPU_hidden')
    authority = SurfaceAuthority(base_freeze=base_freeze, supplement=supplement,
                                 supplement_sha256=supplement_sha256)
    store = project_path(data_dir)
    require(store.is_relative_to(ROOT / 'runtime/dino7b-surface-location-api-v1'), 'Surface_original_store_namespace')
    from .dino7b_surface_location_report_logo_v1 import create_app as original_app
    app = original_app(store, source_freeze=project_path(BASE['path']),
                       display_freeze=project_path(authority.display_ref['path']),
                       display_freeze_sha=authority.display_ref['sha256'])
    from .Surface_location_engine_v2 import SurfaceLocationEngine
    catalog = next(r for r in authority.functional['source_pins'] if r['path'] == 'mnc_harness/catalog.py')
    engine = SurfaceLocationEngine(app.state.roi_reference_review,
                                   project_path(authority.functional_ref['path']),
                                   catalog_sha256=catalog['sha256'])
    from .Surface_saved_result_replay_v3 import install_saved_result_replay
    install_saved_result_replay(engine, source_pin=authority.pins[REPLAY])
    app.state.surface_location_journal.engine = engine
    app.state.surface_location_engine = engine
    from .product_connection_recovery_v1 import install_connection_recovery
    install_connection_recovery(app, script_path='/surface-location-ui-v1.js',
                                source_pins=[authority.pins[n] for n in RECOVERY])
    from .Surface_query_cancel_overlay_v1 import install_query_cancel_overlay
    install_query_cancel_overlay(app, kind='surface', owner_session_id=session_id,
                                 source_pins=[authority.pins[n] for n in CANCEL])
    controller = app.state.product_query_cancel_v1
    previous = controller.verify

    def all_sources():
        authority.verify()
        previous()
    controller.verify = all_sources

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
    app.state.submission_cancellation_enabled = True
    authority.verify()
    from .product_submission_drain_v1 import SubmissionDrainASGI
    return SubmissionDrainASGI(app, session_id, scope=scope, validate_sources=authority.verify,
                               queries_authorized=True, controller_state=controller_state)
