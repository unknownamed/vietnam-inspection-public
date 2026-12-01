"""Verified bounded feedback only; no model/AI/process or DB writes."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import comparison_training_feedback as m,comparison_artifact_successor as v2
from mnc_harness.planning import PlanningScope


@pytest.fixture(scope='module')
def actual():
    proof=json.loads(m.pinned(m.PROOF,m.PROOF_SHA))
    raw=m.original.read_pin(Path(proof['comparison']['path']),proof['comparison']['sha256'])
    report=json.loads(raw);report['retained_comparison']=proof['comparison']
    old_app=v2.modules()[1]
    runner=SimpleNamespace(_rows=lambda:[{'status':'completed'}],_verified=lambda row:(report,report))
    baseline=old_app.ComparisonRunner.feedback_context(runner)
    return SimpleNamespace(proof=proof,baseline=baseline,runner=runner)


def test_actual_composition_bounded_and_not_live_claim(actual):
    extra=m.verified_composition(actual.baseline)
    assert len(m.original.canonical(extra))<=2048
    fit=extra['latest_fit_training']
    assert fit['positive_samples_used_for_fitting']==0 and fit['available_original_positive_TRAIN']==43
    assert fit['metadata_reported_updates']==449 and fit['live_optimizer_counter_observed'] is False
    assert fit['positive_usage_measured_by_live_counter'] is False
    requirement=extra['next_plan_requirement']
    assert requirement['normal_only_requires_new_reason'] is True
    assert requirement['declaration_is_not_actual_gradient_or_performance_proof'] is True
    assert requirement['requirement']=='materially_use_existing_original_TRAIN43_supervision'


def test_hook_preserves_every_original_metric_and_claim(actual):
    new_app=m.modules()[2]
    value=new_app.ComparisonRunner.feedback_context(actual.runner)
    assert {k:v for k,v in value.items() if k not in ('latest_fit_training','next_plan_requirement')}==actual.baseline
    assert value['views']==actual.baseline['views']
    assert value['factory_qualified'] is False and value['confidence'] is None


def test_frozen_v2_module_objects_and_methods_are_not_mutated():
    old_app=v2.modules()[1];new_app=m.modules()[2]
    assert old_app is not new_app
    assert old_app.ComparisonRunner.feedback_context.__code__.co_filename!=new_app.ComparisonRunner.feedback_context.__code__.co_filename
    for cls,name in [('ComparisonRunner','_verified'),('ComparisonPlanningProvider','__call__'),('ComparisonPlanningProvider','_request'),
        ('ComparisonController','_planning_context'),('ComparisonCancellationScope','_known_graph')]:
        assert getattr(getattr(old_app,cls),name).__code__.co_code==getattr(getattr(new_app,cls),name).__code__.co_code
    assert m.modules()[1].CodexCandidateBuilder.__call__.__code__.co_code==v2.modules()[0].CodexCandidateBuilder.__call__.__code__.co_code
    assert 'comparison_training_feedback.py' not in old_app.APPLICATION_PINS


def test_new_source_binding_and_same_registration_scope():
    _,_,app,launcher=m.modules();runner=object.__new__(app.ComparisonRunner)
    runner.application_implementation_pins=app.inspect_application_implementation()
    assert runner._registered() is True;runner._verify_sources()
    old=json.loads(m.pinned(m.PREDECESSOR_REGISTRATION,m.PREDECESSOR_SHA));new=m.registration_template()
    assert {k:v for k,v in old.items() if k!='source_pins'}=={k:v for k,v in new.items() if k!='source_pins'}
    assert all(new['source_pins'][k]==v for k,v in old['source_pins'].items())
    assert m.OWN_SOURCE in new['source_pins'] and m.CLI_SOURCE in new['source_pins']
    assert launcher.ROOT==v2.original.ROOT and launcher.SEED==v2.original.SEED


def test_all_four_historical_plans_resolve_and_failed_cost_remains():
    value=m.verify_history(m.PROJECT/m.original.ROOT)
    assert value['all_four_historical_plans_resolve'] is True
    assert value['reported_tokens']==193198 and value['original_four_cycle_tokens']==193198


def test_request_changes_only_comparison_feedback_no_scope_schema_or_raw_metrics(actual):
    history=json.loads(m.pinned(m.HISTORY,m.HISTORY_SHA));scope=PlanningScope.model_validate_json(json.dumps(history['unchanged_planning_scope']))
    old_provider=object.__new__(v2.modules()[1].ComparisonPlanningProvider);old_provider.scope=scope
    new_provider=object.__new__(m.modules()[2].ComparisonPlanningProvider);new_provider.scope=scope
    old_request,_=old_provider._request({'state':'running','comparison_feedback':actual.baseline})
    new_feedback={**actual.baseline,**m.verified_composition(actual.baseline)}
    new_request,_=new_provider._request({'state':'running','comparison_feedback':new_feedback})
    begin,end='SOURCE_DATA_BEGIN\n','\nSOURCE_DATA_END\n'
    def split(value):
        prefix,rest=value['prompt'].split(begin);data,suffix=rest.rsplit(end);return prefix,json.loads(data),suffix
    a,b=split(old_request),split(new_request)
    assert old_request['schema']==new_request['schema'] and a[0]==b[0] and a[2]==b[2]
    assert a[1]['registered_scope']==b[1]['registered_scope']
    new_summary=deepcopy(b[1]['controller_summary']);feedback=new_summary['comparison_feedback']
    del feedback['latest_fit_training'];del feedback['next_plan_requirement']
    assert new_summary==a[1]['controller_summary']


def test_latest_comparison_mismatch_holds(actual):
    changed=deepcopy(actual.baseline);changed['retained_comparison']['sha256']='0'*64
    with pytest.raises(ValueError,match='latest_verified_comparison_changed'):m.verified_composition(changed)


def test_changed_raw_proof_rejected_before_claims(actual,tmp_path,monkeypatch):
    changed=deepcopy(actual.proof);changed['training_updates_and_positive_usage']['original_positive_examples_used_for_fit']=43
    p=tmp_path/'changed.json';p.write_bytes(m.original.canonical(changed));monkeypatch.setattr(m,'PROOF',str(p))
    with pytest.raises(ValueError):m.verified_composition(actual.baseline)


def test_four_cycle_prefix_mutation_holds(monkeypatch):
    previous,_,app,_=m.modules();old=previous._query
    def changed(root,database,table,order='rowid'):
        rows=deepcopy(old(root,database,table,order))
        if table=='jobs':rows[3]['consumed_tokens']=0
        return rows
    monkeypatch.setattr(previous,'_query',changed)
    with pytest.raises(ValueError,match='four_cycle_prefix_changed'):m.verify_history(m.PROJECT/m.original.ROOT,previous=previous,app=app)


def test_cli_default_inert(monkeypatch,capsys):
    path=m.PROJECT/m.CLI_SOURCE;spec=importlib.util.spec_from_file_location('feedback_cli_test',path)
    cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
    monkeypatch.setattr(m,'modules',lambda:pytest.fail('default graph construction'))
    assert cli.main([])==0
    assert json.loads(capsys.readouterr().out)['state']=='not_executed'
