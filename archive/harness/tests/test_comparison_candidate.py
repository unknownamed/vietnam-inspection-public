"""Synthetic predictions, unchanged fixed matchers; no model/SSH/GPU calls."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import comparison_candidate as candidate
from mnc_harness import candidate_runtime as base
from mnc_harness.experiments import FrozenEvaluationBinding,_evaluation_metrics
from mnc_harness.evaluation import ExpectedCounts
from test_dfine_evaluation import evaluation_fixture


@pytest.fixture
def comparison(evaluation_fixture,monkeypatch):
    f=evaluation_fixture
    monkeypatch.setattr(candidate,'COHORT_PATH',f.registration.common_clean_cohort.path)
    monkeypatch.setattr(candidate,'COHORT_SHA',f.registration.common_clean_cohort.sha256)
    binding=FrozenEvaluationBinding(data_fingerprint=candidate.data_fingerprint(),evaluation_contract_fingerprint=candidate.metric_fingerprint(),
        expected_counts=ExpectedCounts(samples=175,positive=53,negative=122,groups=1,target_instances=93),
        sample_ids=tuple(x.sample_id for x in f.dataset.trusted_labels('DEV')),registration_ref='explicit synthetic registry',
        runtime_fingerprint='a'*64)
    predictions={x.sample_id:{'image_defective':x.is_defect,'boxes':[box.normalized_box().model_dump() for box in x.boxes]}
        for x in f.dataset.trusted_labels('DEV')}
    snapshot=SimpleNamespace(fingerprint='b'*64)
    return SimpleNamespace(dataset=f.dataset,binding=binding,predictions=predictions,snapshot=snapshot)


def scored(f,predictions=None):
    return candidate.score_predictions(f.dataset,f.snapshot,f.binding,None,f.predictions if predictions is None else predictions)


def test_same_opaque_native_map_supplies_all_four_fixed_views(comparison):
    f=comparison;original=deepcopy(f.predictions);report=scored(f)
    assert report['counts']['expected_samples']==175 and report['counts']['positive_images']==53
    assert report['primary_pipeline_view']=='full175_native' and report['controller_comparison_view']=='clean157_common5'
    assert set(report['comparison_views'])=={'full175_native','full175_common5','clean157_native','clean157_common5'}
    clean=report['comparison_views']['clean157_common5']
    assert clean['counts']['positive_images']==35 and clean['counts']['ground_truth_instances']==59
    assert report['metrics']['image_recall']==1 and report['metrics']['normal_image_fpr']==0
    assert all(value['development_targets_met'] for value in report['development_targets'].values())
    assert report['candidate_native_policy']['version']=='candidate_declared_order_v1'
    assert report['candidate_native_policy']['raw_region_scores_available'] is False
    assert report['confidence'] is None and report['qualified_for_final'] is False
    assert f.predictions==original
    # Existing pipeline validates full175; it is not handed a disguised157 body.
    assert _evaluation_metrics(report,f.snapshot,f.binding,None)['tp']==53


def test_first_five_are_declared_order_without_score_sort_or_score_invention(comparison):
    f=comparison;values=deepcopy(f.predictions)
    identity=next(x.sample_id for x in f.dataset.trusted_labels('DEV') if x.is_defect and len(x.boxes)==1)
    original=values[identity]['boxes'][0]
    values[identity]['boxes']=[{'x':i/100,'y':.01,'width':.001,'height':.001} for i in range(5)]+[original]
    report=scored(f,values)
    assert report['comparison_views']['full175_native']['counts']['matched_instances']==93
    assert report['comparison_views']['full175_common5']['counts']['matched_instances']==92
    assert values[identity]['boxes'][-1]==original
    assert report['candidate_native_policy']['confidence_sorting_claimed'] is False
    assert 'score' not in candidate.canonical(report['candidate_native_policy']) or report['candidate_native_policy']['scores_are_calibrated_probabilities'] is False


@pytest.mark.parametrize('fault',['missing_excluded18','engine_error'])
def test_missing_or_failed_inputs_preserve175_denominator_and_withhold_clean(comparison,fault):
    f=comparison;values=deepcopy(f.predictions);identity=f.binding.sample_ids[0]
    if fault=='missing_excluded18':del values[identity]
    else:values[identity]={'image_defective':None,'boxes':[],'error':'candidate_predict_failed'}
    report=scored(f,values)
    assert report['complete'] is False and report['metrics'] is None
    assert report['comparison_views'] is None and report['development_targets'] is None
    assert report['counts']['expected_samples']==175 and report['counts']['completed_samples']==174


@pytest.mark.parametrize('fault',['unknown_identity','normal_with_boxes','more_than100'])
def test_native_interface_and_membership_cannot_change_the_registered_policy(comparison,fault):
    f=comparison;values=deepcopy(f.predictions)
    if fault=='unknown_identity':values['unknown']={'image_defective':False,'boxes':[]}
    elif fault=='normal_with_boxes':
        identity=next(k for k,v in values.items() if not v['image_defective'])
        values[identity]['boxes']=[{'x':.1,'y':.1,'width':.1,'height':.1}]
    else:
        identity=next(k for k,v in values.items() if v['image_defective'])
        values[identity]['boxes']=[values[identity]['boxes'][0]]*101
    with pytest.raises(ValueError):scored(f,values)


def test_full175_failure_is_not_hidden_by_clean157_success(comparison):
    f=comparison;values=deepcopy(f.predictions)
    # This source fixture's first18 positives are the pre-registered excluded set.
    labels=f.dataset.trusted_labels('DEV')
    for label in labels[:18]:values[label.sample_id]={'image_defective':False,'boxes':[]}
    report=scored(f,values)
    assert report['development_targets']['full175_native']['development_targets_met'] is False
    assert report['development_targets']['clean157_common5']['development_targets_met'] is True
    assert report['counts']['tp']==35 and report['comparison_views']['clean157_common5']['counts']['tp']==35
    assert report['counts']['positive_images']==53


def test_comparable_math_fingerprint_is_not_disguised_dfine_implementation(comparison):
    from mnc_harness import development_feedback
    contract=candidate.metric_contract()
    assert contract['comparison_source_sha256']==candidate.SOURCE_PINS['comparison.py']
    assert contract['matching']=='maximum_cardinality_one_to_one_class_agnostic_v1'
    assert candidate.metric_fingerprint()!=development_feedback.comparison_fingerprints()['evaluation_contract_fingerprint']
    assert 'dfine' not in candidate.canonical(contract).lower()


def test_registered_constructor_default_and_missing_comparison_pins_stay_closed(tmp_path):
    subject=candidate.ComparisonCandidateRuntime(tmp_path/'missing-manifest.json',tmp_path/'inert-runtime')
    assert subject.readiness()['ready'] is False
    assert subject.readiness()['comparison_implementation_registered'] is False
    assert not subject.runtime_root.exists()
    assert candidate.ComparisonCandidateRuntime.trainer is base.CandidateCpuRuntime.trainer
    assert candidate.ComparisonCandidateRuntime._run is base.CandidateCpuRuntime._run
    assert candidate.ComparisonCandidateRuntime._stage is base.CandidateCpuRuntime._stage
    assert candidate.ComparisonCandidateRuntime._cleanup_evidence is base.CandidateCpuRuntime._cleanup_evidence
