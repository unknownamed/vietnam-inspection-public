"""Explicit fake AI and stdlib candidate/Windows Job fixtures; no ML or SSH."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import comparison_candidate as candidate
from mnc_harness import comparison_autonomy as app
from mnc_harness import candidate_runtime as base
from mnc_harness.candidates import SeedSnapshot,inspect_seed,sha256
from mnc_harness.planning import PlanningScope,PlanningReference
from mnc_harness.coding import CodexCandidateBuilder
from mnc_harness.experiments import ExperimentPipeline,FrozenEvaluationBinding
from mnc_harness.evaluation import ExpectedCounts
from mnc_harness.research_runtime import ResearchLoop
from test_dfine_evaluation import evaluation_fixture,request_row
from test_candidate_runtime import ExplicitStdlibTestBoundary


def payload(request):return json.loads(request['prompt'].split('SOURCE_DATA_BEGIN\n')[1].split('\nSOURCE_DATA_END')[0])


SOURCE='''
import json
from pathlib import Path
ITERATION = {iteration}
def fit(samples, output_dir, config):
    assert len(samples) == 2
    assert all('is_defect' in value for value in samples)
    path = output_dir / 'inert-training.json'
    path.write_text(json.dumps({{'explicit_fixture_only': True, 'iteration': ITERATION}}))
    return {{'checkpoint': path.name}}
def predict(image_path, artifact, config):
    assert len(image_path.stem) == 64
    stored = json.loads(Path(artifact['checkpoint']).read_bytes())
    assert stored['explicit_fixture_only'] is True
    i = json.loads(image_path.read_bytes())[1]
    positive = i < 53 and (ITERATION > 1 or i >= 5)
    boxes = [{{'x': .2, 'y': .2, 'width': .1, 'height': .1}}] if positive else []
    if positive and (i < 16 or 18 <= i < 42):
        boxes.append({{'x': .6, 'y': .6, 'width': .1, 'height': .1}})
    return {{'image_defective': positive, 'boxes': boxes}}
'''


class ExplicitTransport:
    execution_enabled=True
    cancellation_mechanism='explicit_fixture_no_external_AI_resource'
    def __init__(self,role,scope,shared):
        self.cancellation_role=role;self.cancellation_scope=scope;self.shared=shared
        self.fingerprint=sha256(('explicit comparison '+role).encode());self.unknown_usage=False;self.duplicate=False
        scope.register_adapter(role,self)
    def cancellation_configuration(self):return {'role':self.cancellation_role,'fingerprint':self.fingerprint}
    def __call__(self,request):
        data=payload(request);self.shared['sequence'].append(self.cancellation_role)
        if self.cancellation_role=='planner':
            self.shared['contexts'].append(data['controller_summary']);n=len(self.shared['contexts'])
            if self.duplicate:n=1
            proposal={'name':'명시적 fixture 후보 '+str(n),'hypothesis':'실제 모델 성능을 주장하지 않는 연결 검사',
                'evidence_ids':['fixture-reference'],'new_input_ids':['fixture-input'],
                'method':{'description':'명시적 stdlib fixture','change_steps':['fixture 알고리즘 '+str(n)],
                    'validation_steps':['고정 전체175와clean157 검사'],'expected_outcome':'검사 후에만 관측'}}
            usage={'input_tokens':7,'output_tokens':3,'cached_input_tokens':None,'reasoning_output_tokens':None} if not self.unknown_usage else None
        else:
            n=len(self.shared['contexts']);original=data['sources']['src/algorithm.py']
            source=SOURCE.format(iteration=n)
            if getattr(self,'invalid_regions',False) and n==1:
                source=source.replace("'boxes': boxes}","'boxes': boxes * 101}")
            proposal={'changes':[{'path':'src/algorithm.py','prior_sha256':original['sha256'],'source':source}]}
            usage={'input_tokens':5,'output_tokens':2}
        return {'schema_version':1,'ok':True,'proposal':proposal,'usage':usage,'cleanup_verified':True,
            'error_code':None,'receipt_path':None}


class ExplicitBoundary(ExplicitStdlibTestBoundary):
    cancellation_role='runtime';cancellation_mechanism='explicit_stdlib_private_Job_fixture_not_OS_sandbox'
    def __init__(self,scope):
        super().__init__();self.cancellation_scope=scope;scope.register_adapter('runtime',self)
    def cancellation_configuration(self):return {'explicit_fixture':True,'configuration_fingerprint':self.configuration_fingerprint}
    def verify_cleanup_receipt(self,path,*,request_sha256,manifest_sha256,cpu_executor):
        value=json.loads(path.read_bytes())
        return (path==cpu_executor.last_receipt_path and value.get('request_sha256')==request_sha256
            and value.get('manifest_sha256')==manifest_sha256 and value.get('cleanup_verified') is True
            and value.get('payload_cleanup_verified') is True and value.get('remaining_processes')==0)


@pytest.fixture
def connected(evaluation_fixture,tmp_path,monkeypatch):
    f=evaluation_fixture
    monkeypatch.setattr(candidate,'COHORT_PATH',f.registration.common_clean_cohort.path)
    monkeypatch.setattr(candidate,'COHORT_SHA',f.registration.common_clean_cohort.sha256)
    dataset=f.dataset;old_labels=dataset.trusted_labels;dev_labels=old_labels('DEV')
    blobs={row['sample_id']:candidate.canonical(['bytes',i]).encode() for i,row in enumerate(f.rows)}
    class Descriptor:
        def __init__(self,row):self.values={'sample_id':row['sample_id'],'image_ref':row['image_sha256'],
            'image_sha256':row['image_sha256'],'width':row['width'],'height':row['height']};self.sample_id=row['sample_id']
        def model_dump(self,**kwargs):return dict(self.values)
    dev=tuple(Descriptor(row) for row in f.rows);train_rows=[request_row(1000),request_row(1001)]
    train=tuple(Descriptor(row) for row in train_rows)
    for i,row in enumerate(train_rows):blobs[row['sample_id']]=candidate.canonical(['bytes',1000+i]).encode()
    dataset.manifest.image_root=tmp_path/'explicit-fixture-images'
    dataset.model_inputs=lambda role:dev if role=='DEV' else train
    dataset.trusted_labels=lambda role:dev_labels if role=='DEV' else tuple(SimpleNamespace(
        sample_id=row['sample_id'],is_defect=False,boxes=()) for row in train_rows)
    dataset.read_model_image=lambda identity:blobs[identity]
    source=tmp_path/'readonly-seed';(source/'src').mkdir(parents=True)
    (source/'src/algorithm.py').write_text('# 원본 fixture seed: 실행하지 않음\n',encoding='utf-8')
    seed=SeedSnapshot(root=source,allowed_files=('src/algorithm.py',),expected_fingerprint=inspect_seed(source,('src/algorithm.py',)))
    cancellation=app.ComparisonCancellationScope(tmp_path/'cancel',explicit_fixture=True)
    boundary=ExplicitBoundary(cancellation)
    runtime=candidate.ComparisonCandidateRuntime(dataset.manifest_path,tmp_path/'runtime',execution_enabled=True,
        isolating_executor=boundary,implementation_pins=base.inspect_runtime_implementation(),
        comparison_implementation_pins=candidate.inspect_comparison_implementation(),timeout_seconds=15,memory_limit_mb=256)
    binding=FrozenEvaluationBinding(data_fingerprint=candidate.data_fingerprint(),evaluation_contract_fingerprint=candidate.metric_fingerprint(),
        expected_counts=ExpectedCounts(samples=175,positive=53,negative=122,groups=1,target_instances=93),
        sample_ids=tuple(row['sample_id'] for row in f.rows),registration_ref='explicit synthetic source registry',
        training_data_ref='explicit TRAIN-only fixture',training_data_fingerprint='a'*64,runtime_fingerprint=runtime.fingerprint)
    def checked(value):
        assert value==binding;return dataset
    # Only dataset decoding is a fixture. Real source, candidate-store, isolated
    # stdlib worker, Windows Job cleanup, artifacts, fixed scorers and ledgers run.
    monkeypatch.setattr(runtime,'_dataset',checked)
    shared={'sequence':[],'contexts':[]};planning=ExplicitTransport('planner',cancellation,shared)
    coding=ExplicitTransport('codegen',cancellation,shared)
    scope=PlanningScope(data_fingerprint=binding.data_fingerprint,evaluation_contract_fingerprint=binding.evaluation_contract_fingerprint,
        implementation_fingerprint=seed.expected_fingerprint,transport_fingerprint=planning.fingerprint,
        evidence=(PlanningReference(id='fixture-reference',summary='명시적 모델 없는 fixture'),),
        new_inputs=(PlanningReference(id='fixture-input',summary='고정 synthetic DEV'),))
    planner=app.ComparisonPlanningProvider(tmp_path/'planning',scope,planning,execution_enabled=True)
    builder=CodexCandidateBuilder(tmp_path/'coding',coding,execution_enabled=True)
    pipeline=ExperimentPipeline(tmp_path/'experiments',seed=seed,binding=binding,proposal_resolver=planner.resolve,builder=builder,
        validator=runtime.validator,trainer=runtime.trainer,evaluator=runtime.evaluator,training_required=True,execution_enabled=True)
    runner=app.ComparisonRunner(pipeline,runtime,application_implementation_pins=app.inspect_application_implementation())
    planner.application_runner=runner
    controller=app.ComparisonController(tmp_path/'controller',execution_enabled=True,planner=planner,runner=runner)
    cancellation.bind_controller(controller);loop=ResearchLoop(controller,execution_enabled=True)
    return SimpleNamespace(runtime=runtime,binding=binding,pipeline=pipeline,runner=runner,planner=planner,controller=controller,
        cancellation=cancellation,loop=loop,shared=shared,planning_transport=planning,coding_transport=coding,seed=seed)


def test_two_existing_loop_cycles_generate_train_score_diagnose_and_replan(connected):
    f=connected;f.controller.control('start');result=f.loop.run(max_cycles=2)
    assert result['cycles']==2 and result['status']['completed_count']==2,(result['status']['reason'],result['status']['events'][-3:])
    assert f.shared['sequence']==['planner','codegen','planner','codegen']
    assert 'comparison_feedback' not in f.shared['contexts'][0]
    feedback=f.shared['contexts'][1]['comparison_feedback']
    assert feedback['views']['full175_native']['counts']['fn']==5
    assert feedback['views']['clean157_common5']['counts']['fn']==0
    assert feedback['views']['full175_native']['target_assessment']['development_targets_met'] is False
    assert feedback['candidate_native_policy']['confidence_sorting_claimed'] is False
    assert len(candidate.canonical(feedback).encode())<8192 and 'raw_detections' not in candidate.canonical(feedback)
    assert result['status']['tokens_used']==34  # Actual explicit transport totals17 per cycle; CPU has no AI calls.
    rows=f.runner._rows();assert len(rows)==2
    for row in rows:
        report=json.loads(row['result'])['report']
        assert report['counts']['positive_images']==53 and report['primary_pipeline_view']=='full175_native'
        projection=json.loads((Path(report['retained_comparison']['path']).parent/'controller-projection.json').read_bytes())
        assert projection['controller_view']=='clean157_common5' and projection['metrics']['tp']==35
        assert report['comparison_execution']['usage_provenance'].startswith('no_token_meter_applicable')
        receipt=json.loads(Path(report['comparison_execution']['receipt']['path']).read_bytes())
        assert receipt['cleanup_verified'] is True and receipt['remaining_processes']==0
    assert not list((f.runtime.runtime_root/'staging').iterdir())


def test_unknown_planner_usage_holds_without_fabricating_zero_or_retraining(connected):
    f=connected;f.controller.control('start');assert f.loop.run(max_cycles=1)['status']['completed_count']==1
    f.planning_transport.unknown_usage=True
    result=f.loop.run(max_cycles=1)
    assert result['status']['state']=='blocked' and result['status']['tokens_used']==17
    assert f.shared['sequence']==['planner','codegen','planner']
    assert len(f.runner._rows())==1
    with f.controller._db() as db:
        assert db.execute("SELECT COUNT(*) FROM usage_ledger WHERE consumed_tokens IS NULL").fetchone()[0]==1


def test_same_method_name_changes_do_not_replay_completed_work(connected):
    f=connected;f.controller.control('start');assert f.loop.run(max_cycles=1)['status']['completed_count']==1
    f.planning_transport.duplicate=True
    result=f.loop.run(max_cycles=1)
    assert result['status']['state']=='blocked' and result['status']['reason']=='duplicate_experiment'
    assert f.shared['sequence']==['planner','codegen','planner'] and len(f.runner._rows())==1


def test_unknown_retained_cleanup_blocks_feedback_and_new_paid_planning(connected,monkeypatch):
    f=connected;f.controller.control('start');assert f.loop.run(max_cycles=1)['status']['completed_count']==1
    monkeypatch.setattr(f.runtime.isolating_executor,'verify_cleanup_receipt',lambda *a,**k:None)
    result=f.loop.run(max_cycles=1)
    assert result['status']['state']=='blocked' and f.shared['sequence']==['planner','codegen']
    assert result['status']['tokens_used']==17


def test_fixture_graph_cannot_be_claimed_as_production_ready(connected):
    f=connected;assert f.cancellation.readiness()['ready'] is True
    f.cancellation.explicit_fixture=False
    assert f.cancellation.readiness()['ready'] is False
    assert not f.cancellation.audit_root.exists()


def test_missing_application_source_registration_stops_before_transport(connected):
    f=connected;f.runner.application_implementation_pins=()
    assert f.runner.readiness()['ready'] is False
    assert f.controller.control('start')['state']=='blocked'
    assert f.shared['sequence']==[] and not f.planner.ledger_path.exists()


def test_bad_candidate_region_contract_records_failure_then_replans_without_metrics(connected):
    f=connected;f.coding_transport.invalid_regions=True;f.controller.control('start')
    result=f.loop.run(max_cycles=2)
    assert result['cycles']==2 and result['status']['completed_count']==1
    assert result['status']['tokens_used']==34
    rows=f.runner._rows();assert [r['status'] for r in rows]==['failed','completed']
    failure=json.loads(rows[0]['result'])
    assert failure['metrics'] is None and failure['failure_fingerprint']=='candidate_interface_invalid'
    assert failure['cleanup_verified'] is True
    assert 'comparison_feedback' not in f.shared['contexts'][1]


def assembled(connected,tmp_path,*,pins=True,**changes):
    """Real production classes, constructor-only; no WSL/AI process invoked."""
    from mnc_harness.cancellable_process_runner import CancellableCpuWorkerExecutor
    from mnc_harness.cancellable_wsl import CancellableWslBubblewrapExecutor
    from mnc_harness.codex_transport import CodexCliTransport
    f=connected;scope=app.ComparisonCancellationScope(tmp_path/'production-cancel')
    executors={role:CancellableCpuWorkerExecutor(tmp_path/('owned-'+role),cancellation_scope=scope,
        cancellation_role=role) for role in ('planner','codegen')}
    provider=CancellableWslBubblewrapExecutor(cancellation_scope=scope,distribution='Ubuntu-24.04',
        bubblewrap_path=tmp_path/'bwrap',bubblewrap_sha256='a'*64,supervisor_sha256='b'*64,
        linux_python_sha256='c'*64,seccomp_library_sha256='d'*64,evidence_ref='constructor-only fixture')
    transports={role:CodexCliTransport(tmp_path/('owned-'+role),tmp_path/'missing-codex.exe',
        executor=executors[role]) for role in ('planner','codegen')}
    runtime=candidate.ComparisonCandidateRuntime(f.runtime.manifest_path,tmp_path/'production-runtime',
        isolating_executor=provider,python_executable_sha256='e'*64,
        implementation_pins=base.inspect_runtime_implementation(),
        comparison_implementation_pins=candidate.inspect_comparison_implementation())
    binding=replace(f.binding,runtime_fingerprint=runtime.fingerprint)
    planning_scope=f.planner.scope.model_copy(update={'transport_fingerprint':transports['planner'].fingerprint})
    kwargs={'scope':planning_scope,'seed':f.seed,'binding':binding,'planning_transport':transports['planner'],
        'coding_transport':transports['codegen'],'runtime':runtime,'cancellation_scope':scope,
        'application_implementation_pins':app.inspect_application_implementation() if pins else ()}
    kwargs.update(changes)
    result=app.create_comparison_development(tmp_path/'production-application',**kwargs)
    return result,provider,executors


def test_production_factory_default_is_inert_and_retains_existing_service(connected,tmp_path):
    from mnc_harness.research_service import ResearchService
    result,provider,executors=assembled(connected,tmp_path)
    assert type(result.service) is ResearchService and result.loop.controller is result.controller
    assert result.service.readiness()['ready'] is False
    assert result.service.readiness()['reason']=='execution_paused'
    assert result.runner.readiness()['native_dfine_gpu_training_registered'] is False
    assert not result.runtime.runtime_root.exists() and not provider.path_mapping
    assert all(not x.runtime_root.exists() for x in executors.values())
    assert not result.planner.ledger_path.exists() and not result.builder.path.exists()
    result.service.shutdown()


@pytest.mark.parametrize('change',['planner_executor','runtime','trainer','binding','scope','implementation','mapping','transport'])
def test_registered_production_nested_graph_closes_on_any_changed_authority(connected,tmp_path,monkeypatch,change):
    result,provider,executors=assembled(connected,tmp_path)
    # Isolates graph admission only. Actual WSL mapping/provider enforcement is
    # neither started nor certified by this fixture.
    monkeypatch.setattr(provider,'readiness',lambda:{'ready':True})
    assert result.cancellation.readiness()['ready'] is True
    if change=='planner_executor':result.planner.transport._executor=lambda *a:None
    elif change=='runtime':result.runtime.isolating_executor=object()
    elif change=='trainer':result.pipeline.trainer=lambda *a:None
    elif change=='binding':result.pipeline.binding=replace(result.pipeline.binding,data_fingerprint='0'*64)
    elif change=='scope':result.planner.scope=result.planner.scope.model_copy(update={'evaluation_contract_fingerprint':'0'*64})
    elif change=='implementation':result.runner.application_implementation_pins=()
    elif change=='mapping':monkeypatch.setattr(provider,'readiness',lambda:{'ready':False})
    elif change=='transport':result.builder.transport=result.planner.transport
    assert result.cancellation.readiness()['ready'] is False
    with pytest.raises(ValueError,match='run_not_ready'):result.cancellation.begin_run('1'*32)
    assert not result.cancellation.audit_root.exists()


def test_factory_rejects_explicit_fixture_even_when_runtime_ready(connected,tmp_path):
    f=connected
    with pytest.raises(ValueError,match='application_registration_invalid'):
        app.create_comparison_development(tmp_path/'not-production',scope=f.planner.scope,seed=f.seed,
            binding=f.binding,planning_transport=f.planning_transport,coding_transport=f.coding_transport,
            runtime=f.runtime,cancellation_scope=f.cancellation)
    assert f.shared['sequence']==[]


def test_candidate_or_application_source_change_blocks_before_paid_planning(connected,monkeypatch):
    f=connected;f.controller.control('start');original=base._hash_file
    monkeypatch.setattr(base,'_hash_file',lambda path:'0'*64 if Path(path).name=='comparison_candidate.py' else original(path))
    result=f.loop.run(max_cycles=1)
    assert result['status']['state']=='blocked' and f.shared['sequence']==[]
    assert result['status']['tokens_used']==0


def test_new_scope_preserves_owned_cancel_lifecycle_implementation():
    from mnc_harness.research_cancellation import OwnedCancellationScope
    for name in ('reserve','begin_run','request_cancel','cleanup_receipt'):
        assert getattr(app.ComparisonCancellationScope,name) is getattr(OwnedCancellationScope,name)


def test_existing_api_injects_new_service_and_default_controls_cannot_start(connected,tmp_path):
    from fastapi.testclient import TestClient
    from mnc_harness.api import create_app
    from mnc_harness.model_port import ExecutionPolicy
    result,provider,executors=assembled(connected,tmp_path)
    application=create_app(tmp_path/'product',execution_policy=ExecutionPolicy(),research_service=result.service)
    with TestClient(application) as client:
        status=client.get('/api/research/status').json()
        assert status['service']['worker_alive'] is False
        assert status['comparison_scope']['controller_metric_view']=='clean157_common5'
        assert status['comparison_scope']['pipeline_evaluation_view']=='full175_native'
        assert client.post('/api/research/control',json={'action':'start'}).status_code==423
        assert result.service._thread is None and not result.runtime.runtime_root.exists()
    assert application.state.research_shutdown['service']['closed'] is True
