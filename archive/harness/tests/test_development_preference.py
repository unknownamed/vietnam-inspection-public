"""Arithmetic and immutable metadata only; no model, SSH, GPU or report edits."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import pytest
from mnc_harness import development_preference as selector


def view(*,clean=False,tp=None,fp=1,matched=None,predicted=None):
    pos,negative,gt=(35,122,59) if clean else (53,122,93)
    tp=tp if tp is not None else pos-1;matched=matched if matched is not None else 45 if clean else 70
    predicted=predicted if predicted is not None else 140 if clean else 180
    c={'expected_samples':pos+negative,'completed_samples':pos+negative,'positive_images':pos,'negative_images':negative,
        'ground_truth_instances':gt,'tp':tp,'fn':pos-tp,'fp':fp,'tn':negative-fp,'matched_instances':matched,'predicted_boxes':predicted}
    result={'complete':True,'manifest_sha256':selector.DATASET_SHA,'role':'DEV','exposure':'previously_used_validation',
        'qualified_for_final':False,'matching':'maximum_cardinality_one_to_one_class_agnostic_v1','iou_threshold':.5,
        'coordinate_system':'normalized_xywh','missing_sample_ids':[],'engine_errors':{},'counts':c,
        'metrics':{'image_recall':tp/pos,'normal_image_fpr':fp/negative,'image_precision':tp/(tp+fp),
            'image_f1':2*tp/(2*tp+fp+c['fn']),'balanced_accuracy':(tp/pos+1-fp/negative)/2,
            'location_recall':matched/gt,'box_precision':matched/predicted if predicted else None,
            'image_location_hit_recall':min(tp,matched)/pos,
            'per_source_class_location_recall':[{'source_class':0,'matched':matched,'total':gt,'recall':matched/gt}]}}
    if clean:result.update(cohort_sha256=selector.COMMON_COHORT_SHA,independent_final_test=False)
    return result


def report(candidate='fixture-a',*,full=None,clean=None):
    return {'candidate_id':candidate,'binding':{'model_sha256':'1'*64,'inference_policy_sha256':'2'*64},
        'role':'exposed_development','source_labels_supplied_to_model':False,'native_policy':full or view(),
        'common_clean_dev':{'native_policy':clean or view(clean=True)}}


def evidence(value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    return selector.DevelopmentPreferenceInput(candidate_id=value['candidate_id'],report_raw=raw,
        report_sha256=hashlib.sha256(raw).hexdigest(),model_sha256='1'*64,inference_policy_sha256='2'*64,scoring_proof_sha256='3'*64)


def test_only_both_fixed_native_targets_allow_development_preference_without_release():
    item=evidence(report());result=selector.choose_development_preference([item])
    assert result['preferred_candidate_id']=='fixture-a' and result['state']=='development_preference_available'
    row=result['assessments'][0]
    assert row['source_report_sha256']==item.report_sha256 and row['scoring_proof_sha256']=='3'*64
    assert row['model_sha256']=='1'*64 and row['inference_policy_sha256']=='2'*64
    assert result['release_qualified'] is False and result['factory_qualified'] is False and result['confidence'] is None
    assert result['automatic_promotion'] is False and result['provenance_verified_by_selector'] is False
    assert result['execution_qualified_by_selector'] is False


@pytest.mark.parametrize('which',['full','clean','both'])
def test_better_than_another_failed_model_is_still_no_selection(which):
    failed=report('better-but-failed',full=view(tp=50) if which in ('full','both') else view(),
        clean=view(clean=True,tp=33) if which in ('clean','both') else view(clean=True))
    if which=='clean':failed['native_policy']=view(tp=51)
    worse=report('worse',full=view(tp=49,fp=47),clean=view(clean=True,tp=31,fp=47))
    result=selector.choose_development_preference([evidence(failed),evidence(worse)])
    assert result['state']=='improvement_required' and result['preferred_candidate_id'] is None
    assert result['eligible_candidates_in_preference_order']==[]


def test_fpr_two_passes_three_fails_for_shared122_normals():
    passed=report('pass',full=view(fp=2),clean=view(clean=True,fp=2))
    failed=report('fail',full=view(fp=3),clean=view(clean=True,fp=3))
    result=selector.choose_development_preference([evidence(failed),evidence(passed)])
    assert result['eligible_candidates_in_preference_order']==['pass']


@pytest.mark.parametrize('field',['complete','counts','cohort','manifest','ratio','missing','matching','iou','role','precision_bool','NaN','subset'])
def test_changed_incomplete_or_contradictory_contract_cannot_be_promoted(field):
    value=report();full=value['native_policy'];clean=value['common_clean_dev']['native_policy']
    if field=='complete':full['complete']=1
    if field=='counts':clean['counts']['tp']=True
    if field=='cohort':clean['cohort_sha256']='0'*64
    if field=='manifest':full['manifest_sha256']='0'*64
    if field=='ratio':clean['metrics']['image_recall']=1.
    if field=='missing':full['missing_sample_ids']=['one-missing']
    if field=='matching':clean['matching']='greedy'
    if field=='iou':full['iou_threshold']=.4
    if field=='role':full['role']='FINAL'
    if field=='precision_bool':clean['metrics']['box_precision']=True
    if field=='subset':value['native_policy']=view(fp=0)
    if field=='NaN':
        raw=json.dumps(value).replace('0.5','NaN',1).encode()
        item=selector.DevelopmentPreferenceInput(candidate_id=value['candidate_id'],report_raw=raw,report_sha256=hashlib.sha256(raw).hexdigest(),
            model_sha256='1'*64,inference_policy_sha256='2'*64,scoring_proof_sha256='3'*64)
    else:item=evidence(value)
    with pytest.raises(ValueError):selector.choose_development_preference([item])


def test_valid_incomplete_full_and_withheld_clean_return_improvement_without_metrics():
    value=report();f=value['native_policy'];f.update(complete=False,missing_sample_ids=['fixture-missing'],metrics=None)
    f['counts']['completed_samples']=174;value['common_clean_dev']=None
    result=selector.choose_development_preference([evidence(value)])
    assert result['preferred_candidate_id'] is None and result['state']=='improvement_required'
    assert result['assessments'][0]['full_native_metrics'] is None and result['assessments'][0]['clean_native_metrics'] is None


@pytest.mark.parametrize('change',['candidate','model','policy','raw_pin','duplicate'])
def test_pins_and_identity_changes_are_rejected(change):
    item=evidence(report())
    if change=='duplicate':
        with pytest.raises(ValueError):selector.choose_development_preference([item,item])
        return
    values=dict(vars(item))
    if change=='candidate':values['candidate_id']='other'
    if change=='model':values['model_sha256']='4'*64
    if change=='policy':values['inference_policy_sha256']='4'*64
    if change=='raw_pin':values['report_sha256']='4'*64
    with pytest.raises(ValueError):selector.choose_development_preference([selector.DevelopmentPreferenceInput(**values)])


@pytest.mark.parametrize('priority',['clean_recall','clean_location','clean_fpr','box_precision','full_recall','full_location','id'])
def test_fixed_performance_order_does_not_use_speed_cost_or_input_order(priority):
    a=report('z-candidate');b=report('a-candidate')
    if priority=='clean_recall':a=report('z-candidate',full=view(tp=53),clean=view(clean=True,tp=35))
    if priority=='clean_location':a=report('z-candidate',clean=view(clean=True,matched=46))
    if priority=='clean_fpr':a=report('z-candidate',full=view(fp=0),clean=view(clean=True,fp=0))
    if priority=='box_precision':a=report('z-candidate',clean=view(clean=True,predicted=100))
    if priority=='full_recall':
        a=report('z-candidate',full=view(tp=53),clean=view(clean=True,tp=35))
        b=report('a-candidate',clean=view(clean=True,tp=35))
    if priority=='full_location':a=report('z-candidate',full=view(matched=71))
    a['arbitrary_cost_seconds']=999999;b['arbitrary_cost_seconds']=0
    expected='a-candidate' if priority=='id' else 'z-candidate'
    assert selector.choose_development_preference([evidence(b),evidence(a)])['preferred_candidate_id']==expected
    assert selector.choose_development_preference([evidence(a),evidence(b)])['preferred_candidate_id']==expected


def test_readonly_existing_two_actual_models_are_both_improvement_required():
    root=Path(__file__).parents[1];path=root/'qa-output/model-comparison-2026-10-16.json';raw=path.read_bytes()
    proof_sha='271c34524474046992e79893c759abb721f6a79df5cd250245613bf44abf75b8'
    assert hashlib.sha256(raw).hexdigest()==proof_sha
    inputs=[];before={path:raw}
    for value in json.loads(raw)['models'].values():
        pin=value['result_pin'];binding=value['assessments']['native_policy']['binding'];p=Path(pin['path']);before[p]=p.read_bytes()
        inputs.append(selector.read_preference_input(p,report_sha256=pin['sha256'],model_sha256=binding['model_sha256'],
            inference_policy_sha256=binding['inference_policy_sha256'],scoring_proof_sha256=proof_sha))
    result=selector.choose_development_preference(inputs)
    assert result['state']=='improvement_required' and result['preferred_candidate_id'] is None
    assert all(row['development_preference_eligible'] is False for row in result['assessments'])
    assert result['release_qualified'] is False and result['confidence'] is None
    assert all(path.read_bytes()==original for path,original in before.items())
