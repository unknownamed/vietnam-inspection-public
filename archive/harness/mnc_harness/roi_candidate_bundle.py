"""Three candidate packages through the existing owned ROI port.

Manifests describe immutable artifacts; they cannot register executable code or
confer native authority. Only trusted application code supplies typed engines
after their real resource/ROI verifier succeeds. No model is imported here.
"""
from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass
import hashlib,json,math,re
from pathlib import Path,PurePosixPath,PureWindowsPath
from threading import RLock
from .manual_roi import ModelBinding,digest,canonical
from .roi_inspection_provider import (OwnedROICropEngine,VerifiedROIAdmission,VerifiedROIExecution,
    ROIProviderUnavailable,checked_admission,admission_document)

PROJECT=Path(__file__).resolve().parents[1]
CATALOG=PROJECT/'configs/roi-model-candidates-v1.json'
IDS=('dfine-x-surface-v1','dinov3-l-lvd-same-boxhead-control-v1','dinov3-7b-lvd-boxhead-v1')
DINO_RECIPE=('qa-output/dinov3-parallel-same-head-recipe-v2-2026-10-16.json',
    '43b35f06740c3d2009bdca855c2b1498bc01abaecf92f8338aa1cfa78e3e24dd')
SCORER_SHA='c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'
DATASET_SHA='79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
COHORT_SHA='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
EVALUATION={'full_DEV':175,'common_clean_DEV':157,'IoU':.5,'scorer_sha256':SCORER_SHA,
    'dataset_and_GT_manifest_sha256':DATASET_SHA,'clean_cohort_sha256':COHORT_SHA,'labels_or_splits_changed':False}

def require(ok,code):
    if ok is not True:raise ROIProviderUnavailable('roi_candidate_'+code)
def sha(value):return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None
def fingerprint(value):return hashlib.sha256(canonical(value).encode()).hexdigest()

def pin(value):
    require(type(value) is dict and set(value)=={'path','sha256'} and type(value.get('path')) is str
        and 0<len(value['path'])<=2048 and sha(value.get('sha256')),'artifact_pin_required')
    p=PureWindowsPath(value['path']) if '\\' in value['path'] else PurePosixPath(value['path'])
    require('..' not in p.parts and '\x00' not in value['path'] and not value['path'].startswith(('http:','https:','file:','\\\\')),
        'immutable_local_artifact_required')
    return value

def source_catalog():
    """Reviewed recipes only. Every actual weights/head/native gate is absent."""
    path=PROJECT/DINO_RECIPE[0];raw=path.read_bytes()
    require(len(raw)<=256*1024 and hashlib.sha256(raw).hexdigest()==DINO_RECIPE[1],'reviewed_recipe_changed')
    reviewed=json.loads(raw);recipe=reviewed['recipe'];rows=[]
    definitions=[{'id':IDS[0],'label':{'ko':'D-FINE-X','vi':'D-FINE-X'},'architecture':{'family':'D-FINE-X','head':'integrated_DFINE_decoder'},
        'preprocessing':{'colour':'RGB','dtype':'FP32','scale':'divide_255','external_normalization':None,'resize':None,'black_pad_to':[1024,1024]},
        'tiles':{'native_side':1024,'stride':512,'last_endpoint_included':True,'operator_ROI_is_the_native_image':True},
        'native_restoration':{'source_box':'normalized_cxcywh_1024_padded_tile','inverse':'A5_restore_box_then_tile_offset_clip_ROI','merge':'global_NMS_0.5_top100'},
        'decision':{'region_threshold':.1,'image_threshold':.3,'score_floor':.005,'scores_are_calibrated_probabilities':False},
        'source_review':{'path':'mnc_harness/adapters/dfine_worker_v5.py','sha256':'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'}}]
    for candidate in recipe['candidates']:
        definitions.append({'id':candidate['id'],'label':{'ko':'DINOv3-L' if candidate['width']==1024 else 'DINOv3-7B','vi':'DINOv3-L' if candidate['width']==1024 else 'DINOv3-7B'},
            'architecture':{'family':candidate['model_id'],'revision':candidate['revision'],'official_source_commit':recipe['official_DINO_commit'],
                'intermediate_layers':candidate['layers'],'head':deepcopy(recipe['head'])},
            'preprocessing':{'colour':'RGB','backbone_dtype':'BF16_reviewed_separate_profile','head_dtype':'FP32','input_side':1024,
                'resize':'bicubic','mean':recipe['geometry']['mean'],'std':recipe['geometry']['std'],'center_crop':False},
            'tiles':{'native_side':512,'stride':256,'last_endpoint_included':True,'full_DEV_image_tiles':63,
                'operator_ROI_is_the_native_image':True,'operator_ROI_native_smoke_required':True},
            'native_restoration':{'inverse':'divide_xyxy_by2_then_add_native_tile_offset_clip_ROI','merge':'global_NMS_0.5_top100'},
            'decision':deepcopy(recipe['prediction']),'source_review':{'path':DINO_RECIPE[0],'sha256':DINO_RECIPE[1]}})
    for definition in definitions:
        rows.append({'schema_version':1,'purpose':'model_neutral_owned_ROI_candidate_bundle_v1','candidate_id':definition.pop('id'),
            'label':definition.pop('label'),'recipe':definition,'recipe_sha256':fingerprint(definition),
            'artifacts':{'weights':None,'learned_head':None,'processor_policy':None,'decision_policy':None,
                'environment':None,'implementation':None,'provenance':None},
            'model_binding':None,'native_verification':None,'use_scope':'development_review','confidence':None,
            'factory_qualified':False,'final_model_selected':False,'scores_are_calibrated_probabilities':False})
    return {'schema_version':1,'purpose':'reviewed_three_ROI_candidates_source_catalog_v1','candidates':rows,'evaluation':deepcopy(EVALUATION)}

def validate_bundle(value,*,active=False):
    require(type(value) is dict and set(value)=={'schema_version','purpose','candidate_id','label','recipe','recipe_sha256','artifacts',
        'model_binding','native_verification','use_scope','confidence','factory_qualified','final_model_selected','scores_are_calibrated_probabilities'}
        and type(value.get('schema_version')) is int and value['schema_version']==1
        and value.get('purpose')=='model_neutral_owned_ROI_candidate_bundle_v1' and value.get('candidate_id') in IDS,
        'fixed_candidate_bundle_required')
    require(type(value['recipe']) is dict and fingerprint(value['recipe'])==value.get('recipe_sha256')
        and type(value['label']) is dict and set(value['label'])=={'ko','vi'} and all(type(v) is str and 0<len(v)<=80 for v in value['label'].values())
        and value.get('use_scope')=='development_review' and value.get('confidence','missing') is None
        and all(value.get(k) is False for k in ('factory_qualified','final_model_selected','scores_are_calibrated_probabilities')),
        'honest_recipe_and_development_scope_required')
    reviewed=next(row for row in source_catalog()['candidates'] if row['candidate_id']==value['candidate_id'])
    require(value['recipe']==reviewed['recipe'],'reviewed_model_preprocessing_geometry_and_decision_required')
    artifacts=value['artifacts'];require(type(artifacts) is dict and set(artifacts)=={'weights','learned_head','processor_policy','decision_policy',
        'environment','implementation','provenance'},'complete_artifact_roles_required')
    for role,row in artifacts.items():
        if row is None:continue
        if role in ('weights','implementation','provenance'):
            require(type(row) is list and 1<=len(row)<=128,'bounded_artifact_closure_required')
            for item in row:pin(item)
        else:pin(row)
    require(len(canonical(value).encode())<=1024**2,'bounded_bundle_required')
    if not active:return value
    require(all(row is not None for row in artifacts.values()),'weights_head_environment_or_source_not_registered')
    binding=ModelBinding.model_validate(value['model_binding']);verification=value.get('native_verification')
    require(type(verification) is dict and set(verification)=={'engine_registration_sha256','qualification_receipt','artifact_closure_sha256','recipe_sha256'}
        and sha(verification.get('engine_registration_sha256')) and verification.get('artifact_closure_sha256')==fingerprint(artifacts)
        and verification.get('recipe_sha256')==value['recipe_sha256'],'typed_native_engine_verification_pending')
    pin(verification['qualification_receipt']);return value

def package_bundle(value):
    """Content-addressed manifest; actual artifacts stay immutable and separate.

    No file hash, copying, model load, source import or native claim occurs here.
    Protected per-model verification is still required to activate this package.
    """
    value=deepcopy(validate_bundle(value));raw=canonical(value).encode()
    return {'bundle':value,'raw':raw,'sha256':hashlib.sha256(raw).hexdigest()}

@dataclass(frozen=True)
class VerifiedCandidateEngine:
    """Trusted verifier output. JSON/HTTP cannot construct execution authority."""
    candidate_id:str
    bundle_sha256:str
    artifact_closure_sha256:str
    recipe_sha256:str
    engine:OwnedROICropEngine

class CandidateSelectionEngine(OwnedROICropEngine):
    def __init__(self,catalog,verified_engines=(),*,allow_test_fixtures=False):
        require(type(catalog) is dict and set(catalog)=={'schema_version','purpose','candidates','evaluation'}
            and type(catalog.get('schema_version')) is int and catalog['schema_version']==1
            and catalog.get('purpose')=='reviewed_three_ROI_candidates_source_catalog_v1'
            and canonical(catalog.get('evaluation'))==canonical(EVALUATION),'fixed_catalog_required')
        rows=catalog['candidates'];require(type(rows) is list and len(rows)==3 and all(type(row) is dict for row in rows)
            and {row.get('candidate_id') for row in rows}==set(IDS),'exact_three_candidates_required')
        self.catalog=deepcopy(catalog);self.bundles={r['candidate_id']:validate_bundle(deepcopy(r)) for r in rows}
        self.lock=RLock();self.selected=None;self.engines={};self.bindings={};self.test_fixture=bool(allow_test_fixtures)
        for registered in verified_engines:
            require(type(registered) is VerifiedCandidateEngine and registered.candidate_id in IDS
                and registered.candidate_id not in self.engines and isinstance(registered.engine,OwnedROICropEngine)
                and (not registered.engine.test_fixture or allow_test_fixtures),'trusted_typed_engine_required')
            bundle=validate_bundle(self.bundles[registered.candidate_id],active=True)
            require(registered.bundle_sha256==package_bundle(bundle)['sha256'] and registered.artifact_closure_sha256==fingerprint(bundle['artifacts'])
                and registered.recipe_sha256==bundle['recipe_sha256'],'verified_engine_bundle_changed')
            self.engines[registered.candidate_id]=registered
        for candidate in self.engines:
            admission=self.verified_admission(candidate);key=fingerprint(admission.model_binding.model_dump())
            require(key not in self.bindings,'candidate_model_binding_collision');self.bindings[key]=candidate

    def verified_admission(self,candidate):
        require(candidate in self.engines,'native_engine_not_registered')
        bundle=self.bundles[candidate];registered=self.engines[candidate];admission=checked_admission(registered.engine)
        expected=bundle['native_verification']
        require(admission.model_binding.model_dump()==bundle['model_binding'] and admission.registration_sha256==expected['engine_registration_sha256']
            and admission.qualification_receipt==expected['qualification_receipt'] and admission.use_scope=='development_review',
            'actual_engine_admission_does_not_match_bundle')
        return admission

    def select(self,candidate):
        require(type(candidate) is str and candidate in IDS,'candidate_id_only')
        admission=self.verified_admission(candidate)
        with self.lock:self.selected=candidate;self.bindings[fingerprint(admission.model_binding.model_dump())]=candidate
        return admission

    def admission(self):
        with self.lock:candidate=self.selected
        require(candidate is not None,'selection_or_native_registration_pending');return self.verified_admission(candidate)

    def candidate_for(self,request):
        require(type(request) is dict and type(request.get('model_binding')) is dict,'request_model_binding_required')
        with self.lock:candidate=self.bindings.get(fingerprint(request['model_binding']))
        require(candidate is not None,'request_engine_was_not_registered');admission=self.verified_admission(candidate)
        require(request.get('provider_registration_sha256')==admission.registration_sha256,'request_registration_changed')
        return candidate

    def admission_for_request(self,request):return self.verified_admission(self.candidate_for(request))
    def execute(self,request,crops):return self.engines[self.candidate_for(request)].engine.execute(deepcopy(request),crops)
    def verify(self,receipt_pin,request):
        proof=self.engines[self.candidate_for(request)].engine.verify(receipt_pin,deepcopy(request))
        require(type(proof) is VerifiedROIExecution,'typed_actual_execution_required');return proof
    def verify_failure(self,request):return self.engines[self.candidate_for(request)].engine.verify_failure(deepcopy(request))
    def public_catalog(self):
        return [{'candidate_id':candidate,'label':self.bundles[candidate]['label'],
            'state':'registered_native_engine' if candidate in self.engines else 'awaiting_weights_head_runtime_and_native_verification',
            'selected':candidate==self.selected,'use_scope':'development_review','confidence':None,
            'factory_qualified':False,'final_model_selected':False} for candidate in IDS]

def verified_dfine_engine(bundle):
    """Concrete existing D-FINE verifier; no manifest-supplied import/command."""
    validate_bundle(bundle,active=True);require(bundle['candidate_id']==IDS[0],'fixed_dfine_factory_required')
    from .dfine_roi_engine import DfineROICropEngine
    engine=DfineROICropEngine(bundle['native_verification']['engine_registration_sha256']);admission=checked_admission(engine)
    native=engine.context;registration=native['registration'];weights=bundle['artifacts']['weights']
    payload=registration['inference_artifact']['payload']
    require(len(weights)==1 and weights[0]=={k:payload[k] for k in ('path','sha256')}
        and bundle['artifacts']['learned_head']==weights[0]
        and bundle['artifacts']['processor_policy']=={'path':'mnc_harness/dfine_training.py','sha256':native['native'].GEOMETRY_SHA}
        and bundle['artifacts']['decision_policy']['sha256']==admission.model_binding.policy_sha256
        and bundle['artifacts']['environment']['sha256']==native['native'].RUNTIME_SHA
        and registration['training_report'] in bundle['artifacts']['provenance']
        and registration['development_report'] in bundle['artifacts']['provenance'],
        'actual_dfine_artifacts_and_scored_provenance_required')
    require(admission.model_binding.model_dump()==bundle['model_binding'] and admission.qualification_receipt==bundle['native_verification']['qualification_receipt'],
        'actual_dfine_native_receipt_required')
    return VerifiedCandidateEngine(IDS[0],package_bundle(bundle)['sha256'],fingerprint(bundle['artifacts']),bundle['recipe_sha256'],engine)
