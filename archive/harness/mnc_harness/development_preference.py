"""Pure development comparison preference, never provenance or release admission.

Callers must first qualify execution, raw scoring proof and model/policy binding.
This module binds the supplied bytes and pins, validates fixed cohort arithmetic,
and applies the predeclared development preference. It never starts a model,
changes GT/thresholds, calibrates probabilities or registers a production model.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re

from .qualification import ExpectedCohort,check_development_targets

DATASET_SHA='79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
COMMON_COHORT_SHA='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
FULL=ExpectedCohort(samples=175,positive=53,negative=122,ground_truth_instances=93)
CLEAN=ExpectedCohort(samples=157,positive=35,negative=122,ground_truth_instances=59)
PREFERENCE_POLICY='fixed_native_clean157_then_full175_development_v1'
ORDER=('clean_image_recall_desc','clean_location_recall_desc','clean_normal_fpr_asc',
    'clean_box_precision_desc','full_image_recall_desc','full_location_recall_desc','candidate_id_asc')
_SHA=re.compile(r'[0-9a-f]{64}\Z')
_ID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}\Z')


def _digest(raw):return hashlib.sha256(raw).hexdigest()


def _parse(raw):
    def pairs(values):
        result={}
        for key,value in values:
            if key in result:raise ValueError('development_preference_duplicate_key')
            result[key]=value
        return result
    def nonfinite(_):raise ValueError('development_preference_nonfinite_json')
    value=json.loads(raw,object_pairs_hook=pairs,parse_constant=nonfinite)
    if type(value) is not dict:raise ValueError('development_preference_report_object_required')
    return value


@dataclass(frozen=True,kw_only=True)
class DevelopmentPreferenceInput:
    """Pins supplied by a separately trusted scorer/controller, not a model.

    ``scoring_proof_sha256`` identifies the caller's independently verified
    proof. Its presence does not make that proof trusted or executed here.
    """
    candidate_id:str
    report_raw:bytes
    report_sha256:str
    model_sha256:str
    inference_policy_sha256:str
    scoring_proof_sha256:str

    def __post_init__(self):
        if (type(self.candidate_id) is not str or not _ID.fullmatch(self.candidate_id)
                or type(self.report_raw) is not bytes or not 0<len(self.report_raw)<=16*1024**2
                or any(type(p) is not str or not _SHA.fullmatch(p) for p in
                    (self.report_sha256,self.model_sha256,self.inference_policy_sha256,self.scoring_proof_sha256))
                or _digest(self.report_raw)!=self.report_sha256):
            raise ValueError('development_preference_exact_raw_bytes_and_pins_required')


def read_preference_input(path,*,report_sha256,model_sha256,inference_policy_sha256,scoring_proof_sha256):
    """Bounded read-only local metadata convenience; not an execution verifier."""
    path=Path(path)
    if not path.is_absolute() or any(p.is_symlink() or p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400
        for p in (path,*path.parents)):
        raise ValueError('development_preference_absolute_plain_report_required')
    before=path.stat()
    if not path.is_file() or before.st_nlink!=1 or not 0<before.st_size<=16*1024**2:
        raise ValueError('development_preference_bounded_regular_report_required')
    with path.open('rb') as stream:raw=stream.read(16*1024**2+1)
    after=path.stat()
    if ((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)):
        raise ValueError('development_preference_report_changed_during_read')
    value=_parse(raw)
    return DevelopmentPreferenceInput(candidate_id=value.get('candidate_id'),report_raw=raw,report_sha256=report_sha256,
        model_sha256=model_sha256,inference_policy_sha256=inference_policy_sha256,scoring_proof_sha256=scoring_proof_sha256)


def _view(value,expected,*,clean=False):
    if (type(value) is not dict or value.get('manifest_sha256')!=DATASET_SHA or value.get('role')!='DEV'
            or value.get('exposure')!='previously_used_validation' or value.get('qualified_for_final') is not False
            or value.get('matching')!='maximum_cardinality_one_to_one_class_agnostic_v1'
            or type(value.get('iou_threshold')) not in (int,float) or value['iou_threshold']!=.5
            or value.get('coordinate_system')!='normalized_xywh'):
        raise ValueError('development_preference_fixed_exposed_native_contract_required')
    if clean and (value.get('cohort_sha256')!=COMMON_COHORT_SHA or value.get('independent_final_test') is not False):
        raise ValueError('development_preference_exact_clean157_required')
    return check_development_targets(value,expected)


def _metrics(view):
    counts=view['counts']
    def ratio(n,d):return n/d if d else None
    return {'image_recall':ratio(counts['tp'],counts['positive_images']),
        'location_recall':ratio(counts['matched_instances'],counts['ground_truth_instances']),
        'normal_image_fpr':ratio(counts['fp'],counts['negative_images']),
        'box_precision':ratio(counts['matched_instances'],counts['predicted_boxes'])}


def _rank(full,clean,candidate_id):
    f,c=full['counts'],clean['counts']
    # Fractions avoid a floating tolerance changing the predeclared tie order.
    box=Fraction(c['matched_instances'],c['predicted_boxes']) if c['predicted_boxes'] else None
    return (-Fraction(c['tp'],35),-Fraction(c['matched_instances'],59),Fraction(c['fp'],122),
        box is None,-box if box is not None else Fraction(0),-Fraction(f['tp'],53),
        -Fraction(f['matched_instances'],93),candidate_id)


def choose_development_preference(inputs):
    """Require both fixed native cohorts to pass 95/2 before any preference.

    Malformed or contradictory evidence raises. Valid incomplete or below-target
    reports remain recorded, receive no rank, and cannot win by comparison alone.
    """
    if type(inputs) not in (list,tuple) or len(inputs)>256 or any(type(row) is not DevelopmentPreferenceInput for row in inputs):
        raise ValueError('development_preference_registered_inputs_required')
    if len({row.candidate_id for row in inputs})!=len(inputs):raise ValueError('development_preference_duplicate_candidate')
    assessments=[];eligible=[]
    for item in inputs:
        if _digest(item.report_raw)!=item.report_sha256:raise ValueError('development_preference_report_pin_changed')
        report=_parse(item.report_raw)
        if report.get('candidate_id')!=item.candidate_id:raise ValueError('development_preference_candidate_changed')
        if 'role' in report and report['role']!='exposed_development':raise ValueError('development_preference_development_only')
        if 'source_labels_supplied_to_model' in report and report['source_labels_supplied_to_model'] is not False:
            raise ValueError('development_preference_source_label_declaration_changed')
        binding=report.get('binding')
        if binding is not None and (type(binding) is not dict or binding.get('model_sha256')!=item.model_sha256
                or binding.get('inference_policy_sha256')!=item.inference_policy_sha256):
            raise ValueError('development_preference_declared_model_policy_changed')
        full=report.get('native_policy');full_check=_view(full,FULL)
        clean_views=report.get('common_clean_dev')
        if clean_views is not None and type(clean_views) is not dict:raise ValueError('development_preference_clean_views_object_required')
        clean=(clean_views or {}).get('native_policy')
        clean_check=_view(clean,CLEAN,clean=True) if clean is not None else None
        if full_check['complete'] and clean_check is not None and clean_check['complete']:
            f,c=full['counts'],clean['counts']
            if (f['fp']!=c['fp'] or f['tn']!=c['tn'] or not 0<=f['tp']-c['tp']<=18
                    or not 0<=f['fn']-c['fn']<=18 or not 0<=f['matched_instances']-c['matched_instances']<=34
                    or f['predicted_boxes']<c['predicted_boxes']):
                raise ValueError('development_preference_full_clean_subset_counts_disagree')
        passed=(full_check['complete'] is True and full_check['development_targets_met'] is True
            and clean_check is not None and clean_check['complete'] is True and clean_check['development_targets_met'] is True)
        entry={'candidate_id':item.candidate_id,'source_report_sha256':item.report_sha256,'model_sha256':item.model_sha256,
            'inference_policy_sha256':item.inference_policy_sha256,'scoring_proof_sha256':item.scoring_proof_sha256,
            'dataset_manifest_sha256':DATASET_SHA,'common_clean_cohort_sha256':COMMON_COHORT_SHA,
            'full_native_targets':full_check,'clean_native_targets':clean_check,'development_preference_eligible':passed,
            'full_native_metrics':_metrics(full) if full_check['complete'] else None,
            'clean_native_metrics':_metrics(clean) if clean_check is not None and clean_check['complete'] else None}
        assessments.append(entry)
        if passed:eligible.append((_rank(full,clean,item.candidate_id),entry))
    eligible.sort(key=lambda row:row[0]);ordered=[entry['candidate_id'] for key,entry in eligible]
    return {'schema_version':1,'kind':'development_comparison_preference','policy':PREFERENCE_POLICY,'predeclared_order':list(ORDER),
        'state':'development_preference_available' if ordered else 'improvement_required',
        'preferred_candidate_id':ordered[0] if ordered else None,'eligible_candidates_in_preference_order':ordered,
        'assessments':sorted(assessments,key=lambda row:row['candidate_id']),
        'selection_role':'exposed_development_only','targets':{'minimum_image_recall':.95,'maximum_normal_image_fpr':.02},
        'provenance_verified_by_selector':False,'execution_qualified_by_selector':False,'automatic_promotion':False,
        'release_qualified':False,'factory_qualified':False,'confidence':None}
