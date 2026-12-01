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

from mnc_harness import reviewed_lab_bridge_v2 as bridge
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
    assert bridge.DEV_SHA and bridge.WRAPPER_SHA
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


def test_actual_collect_rejects_unfinished_active_uuid_even_when_no_new_finished_row(tmp_path,monkeypatch):
    path=tmp_path/'run.json';old=str(uuid4());reserved=str(uuid4())
    path.write_text(json.dumps({'active_job_id':reserved,'state':'active','attempts':[{'job_id':old,'elapsed_wall_seconds':553.041}]}))
    verifier=bridge.DfineReceiptVerifier()
    verifier.train=SimpleNamespace(parent_evidence=lambda:{},guard_module=lambda:object())
    before={'ledger_path':str(path),'before_job_ids':[old],'prior_costs':[(old,553.041)]}
    monkeypatch.setattr(verifier,'_training_ledger',lambda:({},path,bridge.document(path),path.read_bytes(),[]))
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
    parent=source_root/'tools/run-lab-dfine-train-v5.py'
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


@pytest.fixture
def private_history(tmp_path):
    """Copy only original retained metadata; no live ledger writes or resources."""
    verifier=bridge.DfineReceiptVerifier().load();context=verifier.train.parent_evidence()
    original=context['recovery']['original_report'];job=verifier.train.RECOVERY_ORIGINAL_JOB
    root=tmp_path/'training-qa';root.mkdir();path=root/(job+'.json')
    # Preserve the actual raw bytes/SHA rather than resigning the old failure.
    path.write_bytes((verifier.train.QA/(job+'.json')).read_bytes())
    row={key:original.get(key) for key in ('job_id','chunk_index','state','cleanup_verified','elapsed_wall_seconds',
        'started_at','ended_at','stop_reason')}
    row.update(report_sha256=bridge.ORIGINAL_FAILURE_SHA,durable_updates=None)
    ledger={'schema_version':1,'identity_sha256':bridge.TRAIN_IDENTITY,'training_run_id':bridge.TRAIN_RUN_ID,
        'state':'blocked','active_job_id':None,'attempts':[row]}
    ledger_path=root/'runs'/bridge.TRAIN_IDENTITY/'run.json';ledger_path.parent.mkdir(parents=True)
    def save():ledger_path.write_bytes(bridge.canonical(ledger))
    save();verifier.train=SimpleNamespace(**vars(verifier.train));verifier.train.QA=root
    verifier.train.parent_evidence=lambda:context
    return SimpleNamespace(verifier=verifier,context=context,ledger=ledger,path=ledger_path,save=save)


def test_retained_failed_cost_and_real_63_migration_remain_distinct_without_ai_or_checkpoint_reads(private_history):
    h=private_history;before=h.path.read_bytes();value=h.verifier.observe_training()
    assert value['training_run_id']==bridge.TRAIN_RUN_ID and value['advisory_status_only'] is True
    assert value['migration']['updates']==63 and value['migration']['committed_exposures']==998
    assert value['costs']['training_attempt_total_wall_seconds']==553.0417819023132
    assert value['attempts'][0]['cleanup_verified'] is None
    assert value['planner_usage']=={'status':'not_invoked_by_observation','consumed_tokens':None,'cost':None}
    assert value['checkpoint_payload_bytes_reverified'] is False and value['training_completed'] is False
    assert h.path.read_bytes()==before


@pytest.mark.parametrize('field',['active_job_id','active_protected_job_id'])
def test_existing_gpu_or_cpu_owner_prevents_dispatch_and_is_not_adopted(private_history,field):
    h=private_history;identifier=str(uuid4());h.ledger[field]=identifier;h.ledger['state']='active';h.save()
    gate=h.verifier.execution_gate()
    assert gate['ready'] is False and gate['reason']=='reviewed_lab_external_training_or_cpu_active'
    assert gate['observation']['cleanup_verified'] is None
    with pytest.raises(ValueError,match='parent_active'):h.verifier.snapshot('train')
    assert bridge.document(h.path)[field]==identifier


@pytest.mark.parametrize('mutation',['cost','failure_sha','raw_report','run_id'])
def test_same_failure_cost_or_raw_evidence_cannot_be_reset_in_new_bridge(private_history,mutation):
    h=private_history
    if mutation=='cost':h.ledger['attempts'][0]['elapsed_wall_seconds']=0
    if mutation=='failure_sha':h.ledger['attempts'][0]['report_sha256']='0'*64
    if mutation=='run_id':h.ledger['training_run_id']=str(uuid4())
    if mutation=='raw_report':
        p=Path(h.verifier.train.QA)/(h.ledger['attempts'][0]['job_id']+'.json');p.write_bytes(p.read_bytes()+b' ')
    h.save()
    with pytest.raises(ValueError):h.verifier.observe_training()


def test_known_completed_train_is_verified_and_reused_before_dev_without_retraining(configured):
    verifier=configured.runner.verifier;original=verifier.snapshot
    verifier.snapshot=lambda stage:{**original(stage),'already_complete':stage=='train'}
    result=configured.runner(plan());receipt=bridge.document(configured.runner.last_receipt_path)
    assert result.status=='completed' and configured.runner.executor.calls==['dev']
    assert verifier.calls==[('snapshot','train'),('collect','train',True),('snapshot','dev'),('collect','dev',True)]
    assert receipt['stages'][0]['local_process']['execution_attempted'] is False
    assert receipt['planner_usage']['consumed_tokens'] is None


def test_preflight_blocks_active_external_parent_before_actual_planner_or_service_worker(private_history,tmp_path,monkeypatch):
    from mnc_harness.research_cancellation import OwnedCancellationScope
    from mnc_harness.research_runtime import ResearchLoop
    from mnc_harness.research_service import ResearchService,ResearchServiceUnavailable
    h=private_history;h.ledger.update(active_job_id=str(uuid4()),state='active');h.save()
    scope=OwnedCancellationScope(tmp_path/'scope',explicit_fixture=True)
    registered=bridge.ReviewedLabRecipe(method_fingerprint='1'*64,review_ref='explicit inert fixture',**bridge.registered_fingerprints())
    runner=bridge.ReviewedLabExperimentRunner(tmp_path/'runner',registered,cancellation_scope=scope,execution_enabled=True)
    runner.verifier=h.verifier;monkeypatch.setattr(h.verifier,'load',lambda:h.verifier)
    calls=[]
    controller=ResearchController(tmp_path/'controller',execution_enabled=True,planner=lambda ctx:calls.append('forbidden planner'),runner=runner)
    scope.bind_controller(controller);service=ResearchService(controller,ResearchLoop(controller,execution_enabled=True),cancellation=scope)
    with pytest.raises(ResearchServiceUnavailable):service.control('start')
    assert calls==[] and service.status()['service']['worker_alive'] is False
    assert not runner.root.exists()


def test_existing_status_api_can_show_retained_pipeline_with_no_planner_or_execution(private_history,tmp_path):
    from fastapi.testclient import TestClient
    from mnc_harness.api import create_app
    controller=bridge.ReviewedLabController(tmp_path/'status-controller',lab_observer=private_history.verifier)
    app=create_app(tmp_path/'product',research_controller=controller)
    with TestClient(app) as client:
        status=client.get('/api/research/status').json()
        assert status['reviewed_lab_pipeline']['migration']['updates']==63
        assert status['reviewed_lab_pipeline']['costs']['training_attempt_total_wall_seconds']==553.0417819023132
        assert status['reviewed_lab_pipeline']['planner_usage']['consumed_tokens'] is None
        assert client.post('/api/research/control',json={'action':'start'}).status_code==423


def test_wrapper_source_fork_preserves_every_cancellation_function_and_global_other_than_fixed_profile():
    import ast
    def tree(path):return ast.parse(Path(path).read_text(encoding='utf-8'))
    old=tree(bridge.PROJECT/'tools/run-reviewed-lab-stage.py');new=tree(bridge.WRAPPER)
    assert {n.name:ast.dump(n) for n in old.body if isinstance(n,ast.FunctionDef)}=={
        n.name:ast.dump(n) for n in new.body if isinstance(n,ast.FunctionDef)}
    def globals(t):
        return [ast.dump(n) for n in t.body if not isinstance(n,(ast.FunctionDef,ast.Expr))
            and not isinstance(n,ast.Assign) or isinstance(n,ast.Assign) and all(
                not isinstance(target,ast.Name) or target.id not in ('PARENTS','PARENT_SHA') for target in n.targets)]
    assert globals(old)==globals(new)


def test_registered_continuation_is_pure_no_transport_and_ai_usage_stays_missing(tmp_path,private_history):
    scope=bridge.OwnedReviewedLabScope(tmp_path/'scope');registered=bridge.registered_continuation_recipe()
    dispatcher=bridge.RegisteredContinuationPlanner(registered,cancellation_scope=scope,execution_enabled=True)
    planned=dispatcher({'explicit_fixture':True})
    assert registered.accepts(planned) and planned.consumed_tokens==0
    assert dispatcher.cancellation_configuration()['model_or_transport_connected'] is False
    controller=bridge.ReviewedLabController(tmp_path/'controller',planner=dispatcher,lab_observer=private_history.verifier)
    with controller._db() as db:controller._record_usage(db,'planning',0)
    status=controller.status()['reviewed_lab_pipeline']
    assert status['planner_usage']=={'status':'not_applicable_fixed_continuation','consumed_tokens':None,'cost':None}
    assert status['deterministic_dispatch_usage']['controller_compatibility_tokens']==0
    assert status['novel_candidate_generation_connected'] is False
    assert status['post_DEV_autonomous_improvement_connected'] is False


def test_fixed_continuation_factory_does_not_start_or_enable_any_worker(tmp_path):
    bundle=bridge.create_reviewed_lab_continuation(tmp_path/'continuation')
    assert type(bundle.controller.planner) is bridge.RegisteredContinuationPlanner
    assert bundle.controller.execution_enabled is False
    assert bundle.service.status()['service']['controls']['start'] is False
    assert not bundle.runner.root.exists()


def test_actual_service_runs_two_fixture_stages_without_ai_and_deduplicates_persistent_intent(tmp_path,monkeypatch,private_history):
    from mnc_harness.model_port import ExecutionPolicy
    monkeypatch.setattr(bridge.DfineReceiptVerifier,'load',lambda self:self)
    monkeypatch.setattr(bridge.DfineReceiptVerifier,'execution_gate',lambda self:{'ready':True,'reason':'explicit inert fixture'})
    monkeypatch.setattr(bridge.DfineReceiptVerifier,'observe_training',lambda self:private_history.verifier._training_ledger()[2])
    monkeypatch.setattr(bridge.DfineReceiptVerifier,'snapshot',lambda self,stage:{'stage':stage})
    monkeypatch.setattr(bridge.DfineReceiptVerifier,'collect',lambda self,stage,before,**kwargs:{'complete':True,'cleanup_verified':True,
        'reports':[{'elapsed_wall_seconds':1.25}],'metrics':bridge.common157_metrics(full_result()) if stage=='dev' else None})
    calls=[]
    def execute(self,stage,folder,lease):
        calls.append(stage);lease.set_canceller(lambda:None)
        return {'exit_code':0,'local_cleanup_verified':True,'local_elapsed_wall_seconds':.1,'explicit_inert_fixture':True}
    monkeypatch.setattr(bridge.OwnedLabStageExecutor,'run',execute)
    bundle=bridge.create_reviewed_lab_continuation(tmp_path/'run',execution_policy=ExecutionPolicy(research_enabled=True,lab_enabled=True))
    bundle.service.control('start');deadline=time.monotonic()+3
    while bundle.service.status()['service']['worker_alive'] and time.monotonic()<deadline:time.sleep(.01)
    status=bundle.service.status()
    assert calls==['train','dev'] and status['completed_count']==1
    assert status['reviewed_lab_pipeline']['planner_usage']['consumed_tokens'] is None
    assert status['service']['cleanup_verified'] is True
    # A new deterministic plan cannot erase the recorded completed identity.
    bundle.controller.control('start');bundle.controller.cycle()
    assert calls==['train','dev'] and bundle.controller.status()['completed_count']==1
    bundle.service.shutdown()


def test_observer_app_factory_requires_trusted_service_for_execution(tmp_path,monkeypatch,private_history):
    from fastapi.testclient import TestClient
    from mnc_harness.model_port import ExecutionPolicy
    monkeypatch.setattr(bridge.DfineReceiptVerifier,'observe_training',lambda self:private_history.verifier._training_ledger()[2])
    app=bridge.create_reviewed_lab_development_app(tmp_path/'view')
    with TestClient(app) as client:
        assert client.get('/api/research/status').json()['reviewed_lab_pipeline']['training_run_id']==bridge.TRAIN_RUN_ID
        assert client.post('/api/research/control',json={'action':'start'}).status_code==423
    with pytest.raises(ValueError,match='trusted_service'):
        bridge.create_reviewed_lab_development_app(tmp_path/'blocked',execution_policy=ExecutionPolicy(research_enabled=True))
