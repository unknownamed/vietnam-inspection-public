"""Casting API14 only: fixed A512 model, explicit sampled-stop engine, reviewed overlays."""
from pathlib import Path
from uuid import UUID
import json
import os

# Reuse the reviewed bounded unaliased FD/SHA reader; bootstrap pins it before import.
from .product_submission_factory_v4 import ROOT, project_path, read_pin, require

SELF = 'mnc_harness/product_casting_submission_factory_v1.py'
LAUNCHER = 'tools/run-casting-submission-product-v1.py'
READ_HELPER = 'mnc_harness/product_submission_factory_v4.py'
READ_HELPER_SHA = '97cef72ebe83470f1c9edd8f5d76797478f45db82890368214913d01c290cdf7'
BASE = {'path': 'qa-output/product-roi-followup-2026-10-18-v1/Root-source-freeze-v14-v2.json',
        'sha256': '36fcfe73226119a15a9d6391a2199d42f723ee4720ca156299d369bd7f38540f', 'bytes': 16895}
BRIDGE = ('mnc_harness/dinov3_7b_casting_A512_mean_query1_guard_v2.py',
          'tools/run-lab-dinov3-7b-casting-A512-mean-query1-v2.py',
          'mnc_harness/casting_A512_mean_query1_verifier_v2.py',
          'mnc_harness/casting_head512_image_engine_v4.py')
RECOVERY = ('mnc_harness/product_connection_recovery_v1.py',
            'mnc_harness/roi_inspection_static/product-connection-recovery-v1.js')
CANCEL = ('mnc_harness/product_casting_query_cancel_overlay_v1.py',
          'mnc_harness/roi_inspection_static/product-query-cancel-overlay-v2.js')
DRAIN = 'mnc_harness/product_submission_drain_v1.py'
PURPOSE = 'finite_Casting_API14_functional_cancel_and_distinct_photo_v1'


def normalize(rows):
    require(type(rows) is list, 'Casting_explicit_source_graph')
    result = {}
    for row in rows:
        read_pin(row)
        name = str(project_path(row['path']))
        require(name not in result, 'Casting_unique_source_graph')
        result[name] = (row['sha256'], row['bytes'])
    return result


class CastingAuthority:
    def __init__(self, *, base_freeze, supplement, supplement_sha256):
        require(project_path(base_freeze) == project_path(BASE['path']), 'Casting_exact_API14_base')
        self.base_raw = read_pin(BASE)
        self.base = json.loads(self.base_raw)
        require(self.base.get('review_state') == 'Root_reviewed_frozen', 'Casting_original_base_review')
        original = self.base['source_pins']
        require(len(original) == 84, 'Casting_original_84_sources')
        normalize(original)
        path = project_path(supplement)
        self.ref = {'path': str(path), 'sha256': supplement_sha256, 'bytes': path.stat().st_size}
        self.raw = read_pin(self.ref)
        self.data = json.loads(self.raw)
        require(self.data.get('review_state') == 'Root_reviewed_product_submission_composition_v1'
                and self.data.get('scope') == 'casting-api14', 'Casting_Root_fixed_scope_composition')
        require(normalize([self.data['base_source_freeze']]) == normalize([BASE]), 'Casting_same_original_base')
        require(self.data.get('connection_recovery_enabled') is self.data.get('cancellation_enabled') is
                self.data.get('query_cancellation_reviewed') is True, 'Casting_reviewed_recovery_and_cancel_required')
        require(self.data.get('display_freeze') is None, 'Casting_no_Surface_logo_or_other_scope')
        rows = self.data['source_pins']
        expected = {SELF, LAUNCHER, READ_HELPER, DRAIN, *BRIDGE, *RECOVERY, *CANCEL}
        require(len(rows) == len(expected) and {r['path'] for r in rows} == expected,
                'Casting_exact_supplement_sources')
        self.pins = {r['path']: r for r in rows}
        require(self.pins[READ_HELPER]['sha256'] == READ_HELPER_SHA, 'Casting_preserved_registration_reader')
        normalize(rows)
        self.functional_ref = self.data['functional_engine_registration']
        self.functional_raw = read_pin(self.functional_ref)
        self.functional = json.loads(self.functional_raw)
        f = self.functional
        require(f.get('review_state') == 'Root_reviewed_frozen' and f.get('purpose') == PURPOSE
                and f.get('new_model_QUERY_budget') == 2 and f.get('new_optimizer_updates') == 0
                and f.get('existing_products_replaced') is False, 'Casting_finite_two_functional_queries_only')
        require(normalize([f['original_base_freeze']]) == normalize([BASE]), 'Casting_functional_base_authority')
        require(f.get('source_pins', [])[:84] == original
                and normalize(f['source_pins']) == normalize(original + [self.pins[n] for n in BRIDGE]),
                'Casting_original84_prefix_plus_only_four_bridge_sources')
        require(f.get('allowed_historical_source_registrations') ==
                self.base.get('allowed_historical_source_registrations'), 'Casting_original_API12_readonly_history')
        self.budget_ref = f['functional_budget']
        budget = json.loads(read_pin(self.budget_ref))
        require(budget.get('purpose') == PURPOSE
                and budget.get('max_new_query_attempts') == budget.get('max_new_backbone_forwards') == 2
                and budget.get('optimizer_updates') == budget.get('REF_CAL_forward') == 0
                and budget.get('new_GT_scoring') is budget.get('new_policy_selection') is False
                and budget.get('no_automatic_retry') is True, 'Casting_fixed_cancel_and_other_photo_budget')
        self.verify()

    def verify(self):
        require(read_pin(BASE) == self.base_raw and read_pin(self.ref) == self.raw
                and read_pin(self.functional_ref) == self.functional_raw, 'Casting_registration_bytes_unchanged')
        for row in self.pins.values():
            read_pin(row)
        read_pin(self.budget_ref)


def create_app(data_dir, *, scope, base_freeze, supplement, supplement_sha256, session_id):
    require(scope == 'casting-api14' and str(UUID(session_id)) == session_id, 'Casting_scope_and_session_UUID')
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'Casting_local_server_GPU_hidden')
    authority = CastingAuthority(base_freeze=base_freeze, supplement=supplement,
                                 supplement_sha256=supplement_sha256)
    store = project_path(data_dir)
    require(store.is_relative_to(ROOT / 'runtime/casting-head512-image-api-v12'), 'Casting_original_store_namespace')
    from .casting_head512_image_api_v14 import create_app as original_app
    app = original_app(store, source_freeze=project_path(authority.functional_ref['path']))
    from .casting_head512_image_engine_v4 import CastingHeadImageEngine
    # API14 intentionally creates its original engine3. Replace only the execution
    # engine in this separately approved composition, preserving all original routes
    # and their source/history/assessment checks, model, head and CAL policy.
    catalog = next(r for r in authority.functional['source_pins'] if r['path'] == 'mnc_harness/catalog.py')
    engine = CastingHeadImageEngine(app.state.roi_reference_review,
                                    project_path(authority.functional_ref['path']),
                                    catalog_sha256=catalog['sha256'])
    app.state.casting_image_journal.engine = engine
    app.state.casting_image_engine = engine
    from .product_connection_recovery_v1 import install_connection_recovery
    install_connection_recovery(app, script_path='/casting-head512-image-ui-v14.js',
                                source_pins=[authority.pins[n] for n in RECOVERY])
    from .product_casting_query_cancel_overlay_v1 import install_query_cancel_overlay
    install_query_cancel_overlay(app, kind='casting', owner_session_id=session_id,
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
