"""Actual fixed scorer replay with explicit synthetic execution proofs only."""
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import development_feedback as feedback
from mnc_harness import development_data
from mnc_harness.planning import PlanningReference,PlanningScope,CodexPlanningProvider
from mnc_harness.candidates import SeedSnapshot
from mnc_harness.experiments import FrozenEvaluationBinding
from mnc_harness.evaluation import ExpectedCounts
from test_dfine_evaluation import evaluation_fixture,evaluate


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=value if isinstance(value,bytes) else feedback.canonical(value)
    path.write_bytes(raw)
    return feedback.FeedbackPin(path,feedback.digest(raw))


@pytest.fixture
def retained(evaluation_fixture,tmp_path,monkeypatch):
    """No production namespace is claimed: only the parent adapter is inert.

    Real c1 scorer, strict typed proof checks and real local raw pin/ledger/
    projection rechecks remain active, using tiny synthetic publication bytes.
    """
    f=evaluation_fixture
    monkeypatch.setattr(feedback,'COHORT_SHA',f.registration.common_clean_cohort.sha256)
    # Registered UUID/hash nesting exceeds legacy Win32 MAX_PATH in pytest's
    # descriptive temp roots; use the native long-path spelling only here.
    qa=Path('\\\\?\\'+str(tmp_path/'qa')) if os.name=='nt' else tmp_path/'qa'
    identity='a'*64;run=str(uuid4());folder=qa/'runs'/identity/run
    batches=[];rows=[];raw_receipts=[];calls=[]
    for index in range(7):
        old=f.batch(range(index*25,(index+1)*25));root=folder/'batches'/old.owned_root.name
        root.mkdir(parents=True)
        files={'request.json':old.request.path.read_bytes(),'predictions.json':old.result.path.read_bytes(),
            'predictions-scoring-projection.json':old.result.path.read_bytes(),
            'guard-receipt.json':old.guard_receipt.path.read_bytes(),'post-exit-audit.json':feedback.canonical({'explicit_fixture_only':True}),
            'runtime-receipt.json':old.runtime_receipt.path.read_bytes()}
        artifacts={}
        for name,raw in files.items():
            pin=put(root/name,raw)
            if name not in ('predictions-scoring-projection.json','post-exit-audit.json'):
                artifacts[name]={'sha256':pin.sha256}
        report={'job_id':root.name,'batch_index':index,'artifacts':artifacts,'post_exit_audit':{'explicit_fixture_only':True}}
        pin=put(root/'batch-report.json',report)
        rows.append({'job_id':root.name,'batch_index':index,'report_path':str(pin.path),'report_sha256':pin.sha256})
        def filepin(name):
            from mnc_harness.evaluation import FilePin
            return FilePin(path=root/name,sha256=feedback.digest(files[name]))
        from mnc_harness.dfine_evaluation import DfineBatchEvidence
        batches.append(DfineBatchEvidence(root,filepin('request.json'),filepin('predictions-scoring-projection.json'),
            filepin('guard-receipt.json'),filepin('post-exit-audit.json'),filepin('runtime-receipt.json')))
        raw_receipts.append({'job_id':root.name,'batch_report':{'path':str(pin.path),'sha256':pin.sha256},
            'raw_output':{'path':str(root/'predictions.json'),'sha256':feedback.digest(files['predictions.json'])},
            'scoring_projection':{'path':str(root/'predictions-scoring-projection.json'),'sha256':feedback.digest(files['predictions-scoring-projection.json'])},
            'request':{'path':str(root/'request.json'),'sha256':feedback.digest(files['request.json'])}})
    result=evaluate(f,batches);result['raw_output_receipts']=raw_receipts
    registration_pin=put(folder/'evaluation-registration.json',f.registration_pin.path.read_bytes())
    assert registration_pin.sha256==result['candidate_sha256']
    result_pin=put(folder/'evaluation-result.json',result)
    ledger={'state':'complete','evaluation_run_id':run,'identity_sha256':identity,'batches':rows,'result_sha256':result_pin.sha256}
    ledger_pin=put(folder.parent/'run.json',ledger)
    def verify(report,root):
        calls.append(('verify_batch',root.name))
        assert report['job_id']==root.name
        return SimpleNamespace(),{'batch_index':report['batch_index'],'sample_count':25,'sample_offset':0,
            'checkpoint':{'sha256':f.registration.checkpoint.sha256}}
    parent=SimpleNamespace(QA=qa,dependency_preflight=lambda: calls.append(('dependency_preflight',None)),
        verify_batch=verify,scoring_projection=lambda raw,sha:raw,
        ARTIFACT_LIMITS={},MAX_RESULT_BYTES=64*1024**2,
        ConcreteDfineExecutionVerifier=lambda pin,documents:f.verifier)
    def module(path,sha,name):
        assert (str(path.relative_to(feedback.PROJECT)).replace('\\','/'),sha)==feedback.DEV_PROFILES['latest']
        return parent
    monkeypatch.setattr(feedback,'_module',module)
    # Explicit synthetic source registry from c1's existing fixture only.
    real_read=feedback._read
    def read(pin,limit=16*1024**2):
        if pin.path==feedback.PROJECT/'configs/comparison/common-clean-dev.json':
            assert pin.sha256==f.registration.common_clean_cohort.sha256
            return real_read(feedback.FeedbackPin(f.registration.common_clean_cohort.path,pin.sha256),limit)
        return real_read(pin,limit)
    monkeypatch.setattr(feedback,'_read',read)
    monkeypatch.setattr(development_data,'load_development_dataset',lambda *a,**kw:f.dataset)
    return SimpleNamespace(fixture=f,registration=feedback.FeedbackRegistration('latest',ledger_pin,result_pin),
        result=result,ledger=ledger,calls=calls,parent=parent,folder=folder)


def test_complete_concrete_typed_replay_becomes_bounded_observations(retained):
    before=retained.registration.result.path.read_bytes()
    summary=feedback.verified_feedback(retained.registration)
    assert summary['counts']=={'tp':35,'fn':0,'fp':0,'tn':122,'matched_instances':35,'predicted_boxes':35}
    assert summary['observed']['unmatched_ground_truth_regions']==24
    assert summary['role']=='exposed_development' and summary['unused_final_test'] is False
    assert summary['confidence'] is None and summary['factory_qualified'] is False
    assert summary['token_meter']['planner_input_tokens'] is None
    assert summary['token_meter']['status']=='no_token_meter_applicable'
    assert set(summary['views'])=={'full175_native','clean157_native','clean157_common5'}
    assert summary['views']['full175_native']['cohort']['positive_images']==53
    assert summary['views']['clean157_native']['cohort']['positive_images']==35
    assert summary['views']['clean157_common5']['region_cap']==5
    assert summary['raw_report_in_planner_context'] is False and len(feedback.canonical(summary))<8192
    assert len([v for v in retained.calls if v[0]=='verify_batch'])==7
    assert retained.registration.result.path.read_bytes()==before


def test_coherently_rehashed_result_cannot_replace_actual_replay(retained):
    value=deepcopy(retained.result)
    value['common_clean_dev']['common_top5']['counts'].update(tp=34,fn=1)
    pin=put(retained.registration.result.path,value)
    retained.ledger['result_sha256']=pin.sha256
    ledger=put(retained.registration.ledger.path,retained.ledger)
    with pytest.raises(ValueError,match='raw_result_differs_from_verified_replay'):
        feedback.verified_feedback(feedback.FeedbackRegistration('latest',ledger,pin))


@pytest.mark.parametrize('fault',['barebool',('runtime_tree_reverified',False),('remaining_owned_gpu_processes',1)])
def test_copied_cleanup_boolean_or_unknown_real_proof_cannot_feed_planner(retained,fault):
    retained.fixture.verifier.fault=fault
    with pytest.raises(ValueError,match='execution_cleanup_unverified'):
        feedback.verified_feedback(retained.registration)


@pytest.mark.parametrize('change',['partial','reserved','wrong_path','raw_changed'])
def test_interrupted_or_resource_held_execution_is_not_model_performance(retained,change):
    value=deepcopy(retained.ledger)
    if change=='partial':value['batches'].pop()
    if change=='reserved':value['state']='active'
    if change=='wrong_path':value['batches'][0]['report_path']='other.json'
    if change=='raw_changed':
        job=value['batches'][0]['job_id'];(retained.folder/'batches'/job/'predictions.json').write_bytes(b'changed')
    pin=put(retained.registration.ledger.path,value)
    with pytest.raises(ValueError):
        feedback.verified_feedback(feedback.FeedbackRegistration('latest',pin,retained.registration.result))


@pytest.mark.parametrize('field,value',[
    ('confidence',.9),('role','CAL'),('factory_qualified',True),('physical_identity_verified',True),
    ('common_region_cap',100),('clean_view_withheld_until_full175_complete',True)])
def test_projection_cannot_promote_exposed_dev_or_probability(retained,field,value):
    result=deepcopy(retained.result);result[field]=value
    with pytest.raises(ValueError):feedback._diagnostic_summary(result,retained.registration.result.sha256)


def scope():
    return PlanningScope(**feedback.comparison_fingerprints(),implementation_fingerprint='1'*64,
        transport_fingerprint='2'*64,evidence=(PlanningReference(id='original-reference',summary='기존 고정 근거'),),
        new_inputs=(PlanningReference(id='registered-train-data',summary='등록된 TRAIN 입력'),))


def test_existing_planner_prompt_receives_small_reference_without_raw_report_or_call(retained):
    original=scope();augmented=feedback.planning_scope_with_feedback(original,retained.registration)
    class InertTransport:
        fingerprint='2'*64
        def __call__(self,*a):pytest.fail('실제 AI 호출 금지')
    provider=CodexPlanningProvider(retained.folder/'planner',augmented,InertTransport(),execution_enabled=False)
    request,summary=provider._request({'state':'idle','prior_experiments':[]})
    source=json.loads(request['prompt'].split('SOURCE_DATA_BEGIN\n')[1].split('\nSOURCE_DATA_END')[0])
    item=source['registered_scope']['evidence'][-1]
    diagnostic=json.loads(item['summary'])
    assert diagnostic['raw_result_sha256']==retained.registration.result.sha256
    assert 'raw_output_receipts' not in item['summary'] and 'raw_detections' not in item['summary']
    assert 'missed_defect_images' in item['summary'] and 'unmatched_ground_truth_regions' in item['summary']
    assert all(key in diagnostic['views'] for key in ('full175_native','clean157_native','clean157_common5'))
    assert 'confidence":null' in item['summary']
    assert len(original.evidence)==1 and len(augmented.evidence)==2
    assert summary['prior_experiments']==[]  # Baseline is evidence, never a fake experiment row.
    assert not provider.ledger_path.exists()


def test_unchanged_raw_feedback_registration_cannot_be_duplicated(retained):
    augmented=feedback.planning_scope_with_feedback(scope(),retained.registration)
    with pytest.raises(ValueError,match='already_registered'):
        feedback.planning_scope_with_feedback(augmented,retained.registration)


def test_running_scope_cannot_be_changed_or_grow_unbounded_feedback(retained,monkeypatch):
    augmented=feedback.planning_scope_with_feedback(scope(),retained.registration)
    changed=replace(retained.registration,result=replace(retained.registration.result,sha256='0'*64))
    monkeypatch.setattr(feedback,'verified_feedback',lambda *_:pytest.fail('immutable scope must fail before replay'))
    with pytest.raises(ValueError,match='registered_planning_scope_is_immutable'):
        feedback.planning_scope_with_feedback(augmented,changed)


def test_exact_contract_required_before_any_verification_or_planner(monkeypatch,retained):
    wrong=scope().model_copy(update={'evaluation_contract_fingerprint':'0'*64})
    monkeypatch.setattr(feedback,'verified_feedback',lambda *_:pytest.fail('정책 불일치 후 검증을 시작하면 안 됨'))
    with pytest.raises(ValueError,match='planning_comparison_contract_mismatch'):
        feedback.planning_scope_with_feedback(wrong,retained.registration)


def test_novel_candidate_readiness_remains_closed_with_matching_static_bindings(tmp_path):
    value=scope();seed=SeedSnapshot(root=tmp_path,allowed_files=('algorithm.py',),expected_fingerprint='1'*64)
    binding=FrozenEvaluationBinding(**feedback.comparison_fingerprints(),expected_counts=ExpectedCounts(
        samples=175,positive=53,negative=122,groups=1,target_instances=93),
        sample_ids=tuple(str(i) for i in range(175)),registration_ref='explicit synthetic only',runtime_fingerprint='3'*64)
    runtime=SimpleNamespace(fingerprint='3'*64,readiness=lambda:pytest.fail('pure metadata check'))
    result=feedback.candidate_comparison_readiness(scope=value,seed=seed,binding=binding,runtime=runtime)
    assert result['ready'] is False and result['reason']=='fixed_comparison_candidate_scorer_not_registered'
    assert result['usage'] is None and result['novel_candidate_training_connected'] is False
    bad=replace(binding,evaluation_contract_fingerprint='0'*64)
    assert feedback.candidate_comparison_readiness(scope=value,seed=seed,binding=bad,runtime=runtime)['reason'].endswith('comparison_contract_mismatch')
    from mnc_harness.candidate_runtime import CandidateCpuRuntime
    inert=object.__new__(CandidateCpuRuntime);inert._fingerprint='3'*64
    status=feedback.candidate_comparison_readiness(scope=value,seed=seed,binding=binding,runtime=inert)
    assert status['ready'] is False and status['reason']=='candidate_cpu_scorer_has_no_clean157_common5_registration'


def update_image_rates(view):
    c=view['counts'];m=view['metrics'];recall=c['tp']/c['positive_images'];fpr=c['fp']/c['negative_images']
    m.update(image_recall=recall,normal_image_fpr=fpr,image_precision=c['tp']/(c['tp']+c['fp']),
        image_f1=2*c['tp']/(2*c['tp']+c['fp']+c['fn']),balanced_accuracy=(recall+1-fpr)/2)


def test_goal_gaps_are_counts_and_observations_not_automatic_causal_claims(retained):
    value=deepcopy(retained.result)
    value['common_clean_dev']['common_top5']['counts'].update(tp=30,fn=5,fp=3,tn=119)
    update_image_rates(value['common_clean_dev']['common_top5'])
    observed=feedback._diagnostic_summary(value,'a'*64)
    assert observed['below_goal_areas']==['clean157 · 공통 5영역 비교: 불량 사진 미검출','clean157 · 공통 5영역 비교: 정상 사진 오탐']
    assert observed['observed']['defect_recall']==30/35
    assert observed['observed']['normal_false_positive_rate']==3/122
    assert observed['fixed_goals']=={'defect_recall_min':.95,'normal_false_positive_rate_max':.02}
    assert '원인 확정은 아님' in observed['diagnosis_scope']


def test_full175_native_failure_cannot_hide_behind_passing_clean_views(retained,monkeypatch):
    from mnc_harness import qualification
    value=deepcopy(retained.result)
    value['native_policy']['counts'].update(tp=35,fn=18)
    update_image_rates(value['native_policy'])
    calls=[];actual=qualification.check_development_targets
    def checked(report,expected):
        calls.append((expected.samples,expected.positive));return actual(report,expected)
    monkeypatch.setattr(qualification,'check_development_targets',checked)
    summary=feedback._diagnostic_summary(value,'a'*64)
    assert calls==[(175,53),(157,35),(157,35)]
    assert summary['views']['full175_native']['target_assessment']['development_targets_met'] is False
    assert summary['views']['clean157_native']['target_assessment']['development_targets_met'] is True
    assert summary['views']['clean157_common5']['target_assessment']['development_targets_met'] is True
    assert summary['below_goal_areas']==['전체 DEV175 · 원래 정책: 불량 사진 미검출']
    assert len(feedback.canonical(summary))<=8192


def test_even_complete_clean157_is_withheld_when_other18_inputs_failed(retained):
    value=deepcopy(retained.result)
    value['native_policy'].update(complete=False,metrics=None,engine_errors={'opaque':'resource_or_engine_unverified'})
    value['native_policy']['counts']['completed_samples']=157
    with pytest.raises(ValueError,match='incomplete_or_engine_failure_not_performance'):
        feedback._diagnostic_summary(value,'a'*64)


def test_plain_file_pin_detects_bytes_and_hardlink_alias(tmp_path):
    pin=put(tmp_path/'input.json',{'fixture':True})
    assert feedback.parse(feedback._read(pin))=={'fixture':True}
    pin.path.write_bytes(b'changed')
    with pytest.raises(ValueError,match='raw_bytes_changed'):feedback._read(pin)
    pin=put(tmp_path/'input.json',{'fixture':True})
    import os
    os.link(pin.path,tmp_path/'alias.json')
    with pytest.raises(ValueError,match='size_or_links'):feedback._read(pin)


def test_import_and_existing_source_pins_remain_model_free():
    for relative,sha in feedback.DEV_PROFILES.values():
        assert feedback.digest((feedback.PROJECT/relative).read_bytes())==sha
    assert feedback.digest((feedback.PROJECT/'mnc_harness/dfine_evaluation.py').read_bytes())==feedback.SCORER_SHA
    assert feedback.digest((feedback.PROJECT/'configs/data/solidair-surface-v1.manifest.json').read_bytes())==feedback.DATASET_SHA
