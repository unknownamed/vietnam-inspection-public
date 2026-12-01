"""Predeclared32-image intermediate DINO screening; no model execution on import.

This is exposed development screening, not calibration, a model limit, or a
factory qualification. Its raw per-image outputs also serve a later full DEV.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib,json
from types import SimpleNamespace

DATASET_SHA='79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
CLEAN_SHA='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
HEAD_SHA='8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62'
RECIPE_SHA='67ba014f034ce170c8ccf755456a6b6ada936832141dc54879e9d6d251d504e4'
SALT='DINO_screen32_clean157_12positive20normal_v1'
POLICY={'purpose':'predeclared_intermediate_DINO_screening_policy_v1','image_threshold':.1,'region_threshold':.1,
 'global_nms_iou':.5,'native_max_detections':100,'IoU':.5,'thresholds_selected_on_DEV':False,
 'basis':'existing_DINO_proposal_region_cutoff_point1_also_used_as_fixed_diagnostic_image_cutoff',
 'scores_are_calibrated_probabilities':False,'confidence':None,'OOF_calibrated':False}

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('DINO_screen32_'+code)

def cohort_document(dataset,clean):
    require(dataset.manifest_sha256==DATASET_SHA and clean['dataset_manifest_sha256']==DATASET_SHA
        and len(clean['sample_ids'])==157,'original_clean157_required')
    labels={r.sample_id:r for r in dataset.trusted_labels('DEV')};allowed=set(clean['sample_ids'])
    require(allowed<=set(labels) and sum(labels[i].is_defect for i in allowed)==35,'original_clean_labels_required')
    order=lambda i:(hashlib.sha256((SALT+'\0'+i).encode()).hexdigest(),i)
    positive=sorted((i for i in allowed if labels[i].is_defect),key=order)[:12]
    normal=sorted((i for i in allowed if not labels[i].is_defect),key=order)[:20];selected=sorted(positive+normal)
    return {'schema_version':1,'purpose':'predeclared_clean_DEV32_intermediate_screening_v1','cohort_id':'solidair-cleanDEV32-12positive20normal-v1',
        'dataset_manifest_sha256':DATASET_SHA,'parent_clean_cohort_sha256':CLEAN_SHA,'selection_salt':SALT,
        'selection':'within_each_label_stratum_sort_SHA256_salt_NUL_opaque_sample_id_then_take12positive20normal_before_new_DINO_predictions',
        'sample_ids':selected,'membership_sha256':digest(selected),'positive_images':12,'normal_images':20,
        'ground_truth_instances':sum(len(labels[i].boxes) for i in selected),'inference_tiles_per_image':63,'total_inference_tiles':2016,
        'policy':deepcopy(POLICY),'role':'previously_exposed_development_screening','physical_independence_verified':False,
        'factory_qualified':False,'final_model_selected':False,'incomplete_learning_must_not_be_reported_as_model_limit':True}

def validate_cohort(dataset,clean,cohort):
    require(cohort==cohort_document(dataset,clean),'predeclared_members_or_policy_changed');return cohort

def score_predictions(dataset,cohort,predictions):
    from .comparison import evaluate_development_predictions
    labels=dataset.trusted_labels('DEV');selected=set(cohort['sample_ids'])
    require(dataset.manifest_sha256==cohort['dataset_manifest_sha256']==DATASET_SHA
        and len(selected)==32 and len(cohort['sample_ids'])==32 and cohort['membership_sha256']==digest(sorted(selected))
        and cohort['policy']==POLICY and not set(predictions)-selected,'exact_screen32_policy_and_prediction_members_required')
    view=SimpleNamespace(manifest=dataset.manifest,manifest_sha256=dataset.manifest_sha256,
        trusted_labels=lambda role:tuple(v for v in labels if v.sample_id in selected) if role=='DEV' else ())
    report=evaluate_development_predictions(view,predictions,iou_threshold=.5)
    require(report['counts']['expected_samples']==32 and report['counts']['positive_images']==12
        and report['counts']['negative_images']==20 and report['counts']['ground_truth_instances']==cohort['ground_truth_instances'],'screen32_denominators_changed')
    report.update(cohort_id=cohort['cohort_id'],cohort_membership_sha256=cohort['membership_sha256'],comparison_scope='partial_learning_uncalibrated_screening',
        policy=deepcopy(POLICY),thresholds_selected_on_DEV=False,independent_final_test=False,factory_qualified=False,
        model_limit_established=False,proper_OOF_and_full_DEV_still_required_for_selected_model=True)
    return report

def project_raw(head,raw,samples,*,bundle_sha256,candidate_id,common_top5=False):
    from .evaluation import EvaluationPrediction,NormalizedBox
    head.validate_raw(raw,samples,expected_bundle_sha256=bundle_sha256,candidate_id=candidate_id)
    result={}
    for identity,row in raw['samples'].items():
        positive=bool(row['detections'] and row['image_score']>=.1)
        boxes=[r for r in row['detections'] if r['score']>=.1] if positive else []
        if common_top5:boxes=boxes[:5]
        result[identity]=EvaluationPrediction(image_defective=positive,boxes=tuple(NormalizedBox(x=r['bbox'][0],y=r['bbox'][1],
            width=r['bbox'][2]-r['bbox'][0],height=r['bbox'][3]-r['bbox'][1]) for r in boxes))
    return result

def cache_key(*,bundle_sha256,sample):
    return digest({'purpose':'DINO_native63_image_raw_cache_v1','model_bundle_sha256':bundle_sha256,'head_source_sha256':HEAD_SHA,
        'proposal_recipe_sha256':RECIPE_SHA,'sample_id':sample['sample_id'],'image_sha256':sample['image_sha256'],
        'decoded_pixel_sha256':sample['decoded_pixel_sha256'],'width':sample['width'],'height':sample['height']})

def pending_inputs(inputs,completed,*,bundle_sha256):
    require(len({s['sample_id'] for s in inputs})==len(inputs),'unique_input_members_required')
    expected={s['sample_id']:s for s in inputs};require(set(completed)<=set(expected),'unknown_completed_image')
    for identity,row in completed.items():require(row['cache_key']==cache_key(bundle_sha256=bundle_sha256,sample=expected[identity]),'cache_model_or_image_changed')
    return [s for s in inputs if s['sample_id'] not in completed]
