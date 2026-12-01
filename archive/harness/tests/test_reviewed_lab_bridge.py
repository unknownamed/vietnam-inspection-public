"""Source-only bridge contracts and explicit non-ML local child fixtures."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import sys
from threading import Event,Thread
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import reviewed_lab_bridge as bridge
from mnc_harness.research import CandidatePlan,ProviderFailure,ResearchController


def recipe():
    return bridge.ReviewedLabRecipe(method_fingerprint='1'*64,implementation_fingerprint='2'*64,
        data_fingerprint='3'*64,evaluation_contract_fingerprint='4'*64,review_ref='explicit fixture recipe')


def plan(tokens=17):
    r=recipe()
    return CandidatePlan(name='reviewed fixed recipe',hypothesis='explicit fixture, no actual model performance',
        evidence=('fixture-reference',),new_inputs=('fixture-input',),**{k:getattr(r,k) for k in (
            'method_fingerprint','implementation_fingerprint','data_fingerprint','evaluation_contract_fingerprint')},consumed_tokens=tokens)


def full_result():
    def view(n,p,neg,instances):
        return {'complete':True,'counts':{'expected_samples':n,'completed_samples':n,'positive_images':p,'negative_images':neg,
            'ground_truth_instances':instances,'tp':p-1,'fn':1,'fp':2,'tn':neg-2,'matched_instances':3,'predicted_boxes':5}}
    clean=view(157,35,122,59);clean['cohort_sha256']=bridge.COMMON_COHORT_SHA
    return {'native_policy':view(175,53,122,93),'common_clean_dev':{'common_top5':clean},'common_region_cap':5,
            'role':'exposed_development','source_labels_supplied_to_model':False}


class FixtureLease:
    def __init__(self):self.cancelled=False;self.callback=None;self.finished=None
    def set_canceller(self,callback):
        if self.callback is not None:raise ValueError('exactly one resource callback')
        self.callback=callback
    def raise_if_cancelled(self):
        if self.cancelled:raise RuntimeError('fixture cancelled')
    def bind_receipt(self,*args,**kwargs):self.binding=(args,kwargs)
    def finish(self,**kwargs):self.finished=kwargs


class FixtureScope:
    """Explicit local test double; never accepted by production scope graph."""
    def __init__(self):self.lease=FixtureLease();self.registrations=[]
    def register_adapter(self,role,owner):self.registrations.append((role,owner))
    def reserve(self,*args,**kwargs):return self.lease


class FixtureVerifier:
    def __init__(self,*,complete=True,cleanup=True,times=1.25):self.complete=complete;self.cleanup=cleanup;self.times=times;self.calls=[]
    def load(self):return self
    def snapshot(self,stage):self.calls.append(('snapshot',stage));return {'stage':stage}
    def collect(self,stage,before,*,require_complete):
        self.calls.append(('collect',stage,require_complete))
        if self.cleanup is None:raise ValueError('explicit unknown actual remote proof')
        return {'complete':self.complete,'cleanup_verified':self.cleanup,
            'reports':[{'elapsed_wall_seconds':self.times}],
            'metrics':bridge.common157_metrics(full_result()) if stage=='dev' and self.complete else None}


class FixtureExecutor:
    def __init__(self):self.calls=[]
    def run(self,stage,folder,lease):
        self.calls.append(stage);lease.set_canceller(lambda:None)
        return {'exit_code':0,'local_cleanup_verified':True,'local_elapsed_wall_seconds':.1}


@pytest.fixture
def configured(tmp_path,monkeypatch):
    scope=FixtureScope();runner=bridge.ReviewedLabExperimentRunner(tmp_path/'bridge',recipe(),cancellation_scope=scope,execution_enabled=True)
    runner.executor=FixtureExecutor();runner.verifier=FixtureVerifier()
    monkeypatch.setattr(runner,'readiness',lambda:{'ready':True})
    return SimpleNamespace(runner=runner,scope=scope)


def test_construction_and_default_registration_are_inert(tmp_path):
    scope=FixtureScope();root=tmp_path/'not-created';runner=bridge.ReviewedLabExperimentRunner(root,recipe(),cancellation_scope=scope)
    assert not root.exists() and runner.readiness()['ready'] is False
    assert bridge.DEV_SHA is None and bridge.WRAPPER_SHA is None
    assert runner.readiness()['generated_candidate_code_supported'] is False


def test_interpreter_path_and_sha_are_bound_in_scope_configuration(tmp_path):
    runner=bridge.ReviewedLabExperimentRunner(tmp_path/'bridge',recipe(),cancellation_scope=FixtureScope(),execution_enabled=True)
    before=runner.cancellation_configuration()
    runner.executor.python_executable=tmp_path/'different-python.exe'
    after=runner.cancellation_configuration()
    assert before['python_sha256']==bridge.LOCAL_PYTHON_SHA and after!=before
    assert runner.readiness()['ready'] is False


def test_unknown_or_changed_plan_is_rejected_before_runner_resources(configured):
    p=plan();p=CandidatePlan(**{**p.__dict__,'method_fingerprint':'f'*64})
    with pytest.raises(ProviderFailure):configured.runner(p)
    assert configured.runner.executor.calls==[]


def test_full175_then_exact_clean157_counts():
    metrics=bridge.common157_metrics(full_result())
    assert metrics=={'tp':34,'fn':1,'fp':2,'tn':120,'location_recall':3/59,'location_precision':3/5}


@pytest.mark.parametrize('fault',['partial175','partial157','wrongcohort','cap','label','role','boolcount','denominator'])
def test_partial_or_different_comparison_contract_never_returns_metrics(fault):
    result=full_result();clean=result['common_clean_dev']['common_top5']
    if fault=='partial175':result['native_policy']['counts']['completed_samples']=174
    if fault=='partial157':clean['complete']=False
    if fault=='wrongcohort':clean['cohort_sha256']='0'*64
    if fault=='cap':result['common_region_cap']=100
    if fault=='label':result['source_labels_supplied_to_model']=True
    if fault=='role':result['role']='FINAL'
    if fault=='boolcount':clean['counts']['tp']=True
    if fault=='denominator':clean['counts']['fn']=2
    with pytest.raises(ValueError):bridge.common157_metrics(result)


def test_persistent_runner_preserves_explicit_no_token_meter_provenance(configured):
    result=configured.runner(plan());raw=bridge.document(configured.runner.last_receipt_path)
    assert result.status=='completed' and result.consumed_tokens==0
    assert raw['token_usage']['status']=='no_token_meter_applicable'
    assert raw['vision_job_wall_seconds']==2.5 and raw['self_improvement_claimed'] is False
    assert configured.runner.executor.calls==['train','dev'] and len(raw['stages'])==2
    assert configured.scope.lease.finished['cleanup_verified'] is True
    assert configured.scope.lease.finished['receipt_sha256']==bridge.digest(configured.runner.last_receipt_path.read_bytes())
    with pytest.raises(ValueError,match='not_replayed'):configured.runner(plan())


def test_clean_partial_training_is_not_completed_and_never_starts_dev(configured):
    configured.runner.verifier.complete=False
    result=configured.runner(plan());raw=bridge.document(configured.runner.last_receipt_path)
    assert result.status=='failed' and result.metrics is None and result.cleanup_verified is True
    assert configured.runner.executor.calls==['train'] and len(raw['stages'])==1
    assert raw['vision_job_wall_seconds']==1.25  # No double accounting on error.


def test_process_exit_does_not_turn_unknown_remote_cleanup_into_true(configured):
    configured.runner.verifier.cleanup=None
    result=configured.runner(plan());raw=bridge.document(configured.runner.last_receipt_path)
    assert result.status=='failed' and result.cleanup_verified is False
    assert raw['cleanup_verified'] is None and configured.scope.lease.finished['cleanup_verified'] is None
    assert configured.runner.executor.calls==['train'] and raw['metrics'] is None


def test_unknown_vision_time_is_missing_and_separate_from_tokens(configured):
    configured.runner.verifier.times=None;configured.runner(plan())
    raw=bridge.document(configured.runner.last_receipt_path)
    assert raw['vision_job_wall_seconds'] is None and raw['token_usage']['status']=='no_token_meter_applicable'


def test_existing_controller_retains_actual_planner_usage_and_dedup(configured,tmp_path):
    controller=ResearchController(tmp_path/'controller',execution_enabled=True,planner=lambda context:plan(),runner=configured.runner)
    controller.control('start');state=controller.cycle()
    assert state['completed_count']==1 and state['tokens_used']==17
    controller.cycle()
    assert controller.status()['completed_count']==1 and configured.runner.executor.calls==['train','dev']


def test_unknown_planner_tokens_never_become_zero_or_start_lab(configured,tmp_path):
    controller=ResearchController(tmp_path/'controller',execution_enabled=True,planner=lambda context:plan(None),runner=configured.runner)
    controller.control('start');state=controller.cycle()
    assert state['reason']=='planner_usage_unknown' and configured.runner.executor.calls==[]
    with controller._db() as db:
        row=db.execute('SELECT consumed_tokens,usage_status FROM usage_ledger').fetchone()
    assert row['consumed_tokens'] is None and row['usage_status']=='unknown'


def test_cancel_router_tracks_two_sequential_handles_and_does_not_rebind_lease():
    lease=FixtureLease();router=bridge.StageLeaseRouter(lease);calls=[]
    router.set_canceller(lambda:calls.append('train'));lease.callback();router.clear()
    router.set_canceller(lambda:calls.append('dev'));lease.cancelled=True;lease.callback()
    assert calls==['train','dev']


def test_private_cancel_marker_is_idempotent_and_bound_to_request(tmp_path):
    folder=tmp_path/str(uuid4());folder.mkdir();control=bridge.PrivateStageCancel(folder,'a'*64)
    control.request();before=(folder/'cancel.json').read_bytes();control.request()
    assert before==(folder/'cancel.json').read_bytes()
    assert json.loads(before)=={'stage_id':folder.name,'request_sha256':'a'*64}


def test_new_production_scope_rejects_explicit_fixture_graph(tmp_path):
    scope=bridge.OwnedReviewedLabScope(tmp_path/'audit',explicit_fixture=True)
    scope.bind_controller(SimpleNamespace(planner=lambda _:None,runner=lambda _:None))
    assert scope.readiness()['ready'] is False


def test_actual_collect_rejects_unfinished_active_uuid_even_when_no_new_finished_row(tmp_path):
    path=tmp_path/'run.json';old=str(uuid4());reserved=str(uuid4())
    path.write_text(json.dumps({'active_job_id':reserved,'state':'active','attempts':[{'job_id':old,'elapsed_wall_seconds':553.041}]}))
    verifier=bridge.DfineReceiptVerifier()
    verifier.train=SimpleNamespace(parent_evidence=lambda:{},guard_module=lambda:object())
    before={'ledger_path':str(path),'before_job_ids':[old],'prior_costs':[(old,553.041)]}
    with pytest.raises(ValueError,match='reserved_training_identity_cleanup_unknown'):
        verifier.collect('train',before,require_complete=False)


def test_actual_collect_dev_requires_frozen_recomputation_and_exact_result_bytes(tmp_path):
    identity='a'*64;ledger_root=tmp_path/identity;run=str(uuid4());folder=ledger_root/run;folder.mkdir(parents=True)
    result=full_result();raw=bridge.canonical(result);result_path=folder/'evaluation-result.json';result_path.write_bytes(raw)
    ledger={'state':'complete','evaluation_run_id':run,'batches':[],'result_sha256':bridge.digest(raw)}
    ledger_path=ledger_root/'run.json';ledger_path.write_bytes(bridge.canonical(ledger));calls=[]
    class Held:
        def __init__(self,*args):self.value=ledger
        def __enter__(self):return self
        def __exit__(self,*args):pass
    verifier=bridge.DfineReceiptVerifier()
    def recompute(context,protected):calls.append('frozen-full175-actual-execution-verifier');return deepcopy(result)
    verifier.dev=SimpleNamespace(parent_evidence=lambda:{'guard':object(),'cuda':object(),'trained':{'checkpoint':{'sha256':'b'*64}}},
        training_idle_lease=lambda context:Held(),EvaluationLedger=Held,evaluate_complete=recompute,canonical=bridge.canonical)
    before={'ledger_path':str(ledger_path),'before_job_ids':[],'identity':identity}
    actual=verifier.collect('dev',before,require_complete=True)
    assert calls==['frozen-full175-actual-execution-verifier'] and actual['metrics']['tp']==34
    result_path.write_bytes(bridge.canonical({**result,'changed':'post-verification-byte-mutation'}))
    with pytest.raises(ValueError):verifier.collect('dev',before,require_complete=True)


def test_shim_defaults_inert_without_reading_request(capsys):
    spec=importlib.util.spec_from_file_location('_owned_stage_test',bridge.WRAPPER);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    assert module.main([])==0 and json.loads(capsys.readouterr().out)['remote_cleanup_verified'] is None


def test_factory_assembles_real_existing_service_and_api_injection_but_stays_closed(tmp_path):
    from mnc_harness.cancellable_process_runner import CancellableCpuWorkerExecutor
    from mnc_harness.codex_transport import CodexCliTransport
    from mnc_harness.planning import PlanningScope,PlanningReference
    from mnc_harness.api import create_app
    scope=bridge.OwnedReviewedLabScope(tmp_path/'cancellation')
    executor=CancellableCpuWorkerExecutor(tmp_path/'planner-worker',cancellation_scope=scope,cancellation_role='planner',
        worker_module='mnc_harness.codex_worker',module_search_paths=(bridge.PROJECT,),execution_enabled=False)
    executable=tmp_path/'explicit-unexecuted-cli-fixture.exe';executable.write_bytes(b'never executed')
    transport=CodexCliTransport(tmp_path/'transport',executable,executor=executor,execution_enabled=False)
    fingerprints=bridge.registered_fingerprints()
    registered=bridge.ReviewedLabRecipe(method_fingerprint='1'*64,review_ref='source-only fixture',**fingerprints)
    planning=PlanningScope(**fingerprints,transport_fingerprint=transport.fingerprint,
        evidence=(PlanningReference(id='registered-evidence',summary='fixture'),),
        new_inputs=(PlanningReference(id='registered-input',summary='fixture'),))
    app_context=bridge.create_reviewed_lab_research(tmp_path/'assembly',planning_scope=planning,transport=transport,
        recipe=registered,cancellation_scope=scope)
    app=create_app(tmp_path/'app',research_service=app_context.service)
    assert app.state.research_service is app_context.service
    assert app_context.service.status()['service']['controls']['start'] is False
    assert app_context.controller.execution_enabled is False and set(scope._adapters)=={'planner','runtime'}


@pytest.mark.skipif(os.name!='nt',reason='actual private Windows Job fixture')
def test_real_private_windows_job_cancel_fixture_keeps_remote_cleanup_unknown(tmp_path,monkeypatch):
    # This script is an explicit local fixture. It makes no network/model calls.
    wrapper=tmp_path/'fixture-stage.py'
    wrapper.write_text('''import json,pathlib,time
root=pathlib.Path.cwd();(root/'started').write_text('explicit local fixture')
try:
 while not (root/'cancel.json').exists():time.sleep(.01)
finally:
 (root/'parent-finally').write_text('fixture lease would close here; remote unknown')
 (root/'wrapper-result.json').write_text(json.dumps({'parent_exit_code':2,'remote_cleanup_verified':None}))
''',encoding='utf-8')
    parent=tmp_path/'fixture-parent.py';parent.write_text('# non-ML fixture')
    monkeypatch.setattr(bridge,'TRAIN',parent);monkeypatch.setattr(bridge,'TRAIN_SHA',bridge.digest(parent.read_bytes()))
    monkeypatch.setattr(bridge,'WRAPPER',wrapper);monkeypatch.setattr(bridge,'WRAPPER_SHA',bridge.digest(wrapper.read_bytes()))
    folder=tmp_path/str(uuid4());folder.mkdir();lease=FixtureLease()
    def cancel():
        deadline=time.monotonic()+5
        while not (folder/'started').exists() and time.monotonic()<deadline:time.sleep(.01)
        lease.cancelled=True
        if lease.callback is not None:lease.callback()
    thread=Thread(target=cancel);thread.start()
    proof=bridge.OwnedLabStageExecutor().run('train',folder,lease);thread.join(timeout=1)
    assert proof['local_cleanup_verified'] is True and proof['remaining_local_processes']==0
    assert proof['job_assigned_before_resume'] is True and proof['breakaway_allowed'] is False
    assert (folder/'parent-finally').exists() and proof['remote_cleanup_verified'] is None


@pytest.mark.skipif(os.name!='nt',reason='actual private Windows Job SIGINT shim fixture')
def test_real_production_shim_delivers_main_thread_sigint_and_runs_owned_parent_finally(tmp_path):
    from mnc_harness.process_runner import _WindowsJob
    source_root=tmp_path/'explicit-fixture';(source_root/'tools').mkdir(parents=True)
    parent=source_root/'tools/run-lab-dfine-train-v4.py'
    parent.write_text('''import pathlib,signal,time
def main(arguments):
 def interrupted(signum,frame):raise InterruptedError('explicit fixture stop')
 signal.signal(signal.SIGINT,interrupted)
 root=pathlib.Path.cwd();(root/'fixture-ready').write_text('no network/model')
 try:
  while True:time.sleep(.01)
 finally:(root/'fixture-parent-finally').write_text('owned fixture handle closed; remote unknown')
''',encoding='utf-8')
    folder=tmp_path/str(uuid4());folder.mkdir()
    request={'schema_version':1,'stage_id':folder.name,'stage':'train','parent_path':str(parent),
        'parent_sha256':bridge.digest(parent.read_bytes()),'arguments':['--execute','--continue-until-complete'],
        'wrapper_sha256':bridge.digest(bridge.WRAPPER.read_bytes())}
    raw=bridge.canonical(request);request_sha=bridge.digest(raw);(folder/'request.json').write_bytes(raw)
    # Explicit fixture registration lives only in this test bootstrap. The
    # production shim bytes and cancellation implementation are unmodified.
    bootstrap=tmp_path/'fixture-bootstrap.py'
    bootstrap.write_text('import importlib.util,pathlib\n'
        f's=importlib.util.spec_from_file_location("fixture_production_shim",{str(bridge.WRAPPER)!r})\n'
        'm=importlib.util.module_from_spec(s);s.loader.exec_module(m)\n'
        f'm.PROJECT=pathlib.Path({str(source_root)!r});m.PARENT_SHA["train"]={request["parent_sha256"]!r}\n'
        f'raise SystemExit(m.run({str(folder/"request.json")!r},{request_sha!r}))\n',encoding='utf-8')
    child=_WindowsJob();proof=None
    try:
        child.start([str(bridge.LOCAL_PYTHON),'-I','-B',str(bootstrap)],dict(os.environ),folder,256);child.resume()
        deadline=time.monotonic()+5
        while not (folder/'fixture-ready').exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.01)
        assert (folder/'fixture-ready').exists()
        # Exercise a visible partial marker first. The actual shim watcher must
        # survive it and deliver SIGINT once the matching document is complete.
        (folder/'cancel.json').write_bytes(b'{')
        time.sleep(.15)
        assert child.poll() is None
        (folder/'cancel.json').write_bytes(bridge.canonical({'stage_id':folder.name,'request_sha256':request_sha}))
        while child.poll() is None and time.monotonic()<deadline:time.sleep(.01)
        assert child.poll()==2 and (folder/'fixture-parent-finally').exists()
        result=bridge.document(folder/'wrapper-result.json')
        assert result['error_type']=='InterruptedError' and result['cancel_requested'] is True
        assert result['remote_cleanup_verified'] is None
    finally:proof=child.cleanup()
    assert proof['cleanup_verified'] is True and proof['remaining_processes']==0
