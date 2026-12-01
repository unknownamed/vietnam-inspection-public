"""Fixed Surface resident operational slice over the unchanged cold/operator app."""
from pathlib import Path
from .Surface_resident_parent_v5 import ROOT,checked,pin,path
from .Surface_resident_contract_v1 import require
from .Surface_resident_engine_v5 import SurfaceResidentEngine
from .Surface_resident_controller_v3 import install_routes
from .product_operator_ui_factory_v7 import create_app as original_app
from .product_submission_drain_v1 import SubmissionDrainASGI
FILES=('mnc_harness/Surface_resident_contract_v1.py','mnc_harness/Surface_resident_protocol_v1.py',
    'mnc_harness/Surface_resident_guard_v1.py','mnc_harness/Surface_resident_parent_v1.py',
    'mnc_harness/Surface_resident_verifier_v1.py','mnc_harness/Surface_resident_engine_v1.py',
    'mnc_harness/Surface_resident_controller_v1.py','mnc_harness/Surface_resident_factory_v1.py',
    'qa-output/Surface-original7B-resident-product-v1/Surface-resident-worker-v1.py','tools/run-Surface-resident-product-v1.py')
FILES=FILES+('qa-output/Surface-original7B-resident-product-v1/Surface-resident-worker-v2.py', 'mnc_harness/Surface_resident_guard_v2.py', 'mnc_harness/Surface_resident_parent_v2.py', 'mnc_harness/Surface_resident_engine_v2.py', 'mnc_harness/Surface_resident_factory_v2.py', 'mnc_harness/Surface_resident_multi_roi_v2.py', 'tools/run-Surface-resident-multi-roi-v3.py', 'profiles/reviewed-Surface-resident-session-v2/run-owned-Surface-resident-session-v2.py')
FILES=FILES+('mnc_harness/Surface_resident_guard_v4.py', 'mnc_harness/Surface_resident_verifier_v2.py', 'mnc_harness/Surface_resident_parent_v3.py', 'mnc_harness/Surface_resident_engine_v3.py', 'mnc_harness/Surface_resident_factory_v3.py', 'mnc_harness/Surface_resident_multi_roi_v3.py', 'tools/run-Surface-resident-multi-roi-v4.py', 'profiles/reviewed-Surface-resident-session-v4/run-owned-Surface-resident-session-v4.py')
FILES=FILES+('mnc_harness/roi_inspection_static/Surface-resident-connection-v1.js',)
FILES=FILES+('mnc_harness/Surface_resident_parent_v5.py', 'mnc_harness/Surface_resident_controller_v3.py', 'mnc_harness/Surface_resident_engine_v5.py', 'mnc_harness/Surface_resident_factory_v5.py', 'mnc_harness/Surface_resident_multi_roi_v5.py', 'tools/run-Surface-resident-multi-roi-v6.py', 'profiles/reviewed-Surface-resident-session-v6/run-owned-Surface-resident-session-v6.py')

def create_app(data_dir,*,authority,authority_sha256,owner):
    ref=pin(authority);require(ref['sha256']==authority_sha256,'Root_warm_authority_SHA');r=checked(ref)
    require(r.get('review_state')=='Root_reviewed_frozen' and r.get('Surface_original7B_resident_product_reviewed')is True
        and r.get('explicit_confirmed_Surface_requests_only')is True and r.get('automatic_retry')is False
        and r.get('automatic_restart')is False and r.get('maximum_encoder_forwards_per_request')==9
        and r.get('normal_wall_limit_seconds')is None and r.get('idle_reclamation')is False,'Root_fixed_Surface_manual_resident_scope')
    require(path(data_dir)==path(r['data_dir']) and path(data_dir).parent==ROOT/'runtime/dino7b-surface-location-api-v1','same_fixed_Surface_store')
    cold=checked(r['cold_operator_composition']);require(cold['scope']=='surface-native9','Surface_only_cold_composition')
    pins={str(path(x['path'])):x for x in r['source_pins']}
    require(all(str(ROOT/f)in pins for f in FILES),'exact_resident_slice_sources_required')
    def verify():
        require(pin(ref['path'])==ref,'authority_unchanged')
        for f in FILES:require(pin(ROOT/f)==dict(pins[str(ROOT/f)],path=str(ROOT/f)),'resident_slice_source_unchanged')
    verify()
    outer=original_app(data_dir,scope='surface-native9',base_freeze=path(cold['base_source_freeze']['path']),supplement=path(r['cold_operator_composition']['path']),supplement_sha256=r['cold_operator_composition']['sha256'],session_id=owner)
    require(type(outer)is SubmissionDrainASGI and outer.product_scope=='surface-native9' and outer.session_id==owner,'same_reviewed_outer_shield')
    inner=outer.app;journal=inner.state.surface_location_journal;cold_engine=inner.state.surface_location_engine
    engine=SurfaceResidentEngine(cold_engine,authority=authority,owner=owner);journal.engine=engine;inner.state.surface_location_engine=engine
    previous=outer.validate_sources
    def verify_all():previous();verify();engine.verify_sources()
    # Original journal database/CAS methods unchanged. Its engine delegate is explicitly new.
    journal.sources=verify_all;outer.validate_sources=verify_all
    controller=install_routes(inner,outer,engine,journal,verify_all)
    inner.state.product_query_cancel_v1=controller;inner.state.Surface_resident_controller=controller
    inner.state.Surface_resident_session=engine.session;inner.state.Surface_resident_authority=ref
    outer.queries_authorized=True
    # Runtime startup does not preload. Root must explicitly admit and POST preload.
    verify_all();return outer
