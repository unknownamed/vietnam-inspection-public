"""Versioned exact-type cache runtime registration over frozen comparison6d51.

Only phase-scoped readonly feature-cache execution is added. The planner,
pipeline, controller, scoring, token ledger and owned cancellation are reused.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3

from .comparison_candidate import metric_contract,metric_fingerprint,data_fingerprint
from .comparison_cache import PhaseScopedComparisonCandidateRuntime as ComparisonCandidateRuntime
from . import candidate_runtime as base
from .candidates import CandidateSnapshot,CandidateStore,SeedSnapshot,canonical,sha256,_plain,inspect_seed
from .coding import CodexCandidateBuilder
from .experiments import ExperimentPipeline,TrainingArtifact,ArtifactFile,FrozenEvaluationBinding
from .planning import CodexPlanningProvider,PlanningScope
from .research import ResearchController,ExperimentResult,ProviderFailure,ExecutionPaused
from .research_cancellation import OwnedCancellationScope
from .research_runtime import ResearchLoop
from .research_service import ResearchService
from .model_port import ExecutionPolicy

APPLICATION_PINS={'comparison_autonomy.py':'6d51bcd25cd271627568f2f74e58c2b02c75601cfe53e8b7dda3a74b6d95fa2b',
    'comparison_candidate.py':'737ae6d22fca43779d4729141a6d4daec76b99734ac97bc4b36aa15c903daa00',
    'comparison_cache.py':'6645486096e1bb9768195bf25900869c3833dd646fb01123f4daeeec38d44199','experiments.py':'6ff91aaf86dc4d8a1133d73f8385a5aaa44dc60949ca1d22ad160685a909e646',
    'planning.py':'cd0298b7ed077c913dc48cfb51ac2dbb36e4f1a639ace178466a2dce1c574a07',
    'research.py':'d2a4a4f0d747f1e14e37a3ee3b8d1b3630635982b0626085f04569d220c1bc32',
    'research_cancellation.py':'078d0ff701798c6860b2cb2cad52a6a080adb855f9da2c1cd05ae91f2e73981c',
    'coding.py':'cd1b186cf1c284eb1d08ad298cecfec9f7725f4999b19fe9c214bfb0b91cfc00',
    'codex_transport.py':'17648732e5c8b90a04c1f1a9fa24429e2d6f6c5fe5d35da3c8b05bd25284c915',
    'research_runtime.py':'f556ef5bf18f017821f8bfd3dd25753bfdcfdf6269ddb53a9e18cb42018f0c47',
    'research_service.py':'1b2c122dfb17bb3f24d7d6ef0ec256baddf37f55b422744a9930ecb73600fdc8',
    'cancellable_process_runner.py':'c506511e5caeddc7bcb2baa999f041cb0276004e4efe701e2eac0785257cfd17',
    'cancellable_wsl.py':'be4b0f58e5a1a4c444fc2d1341b73fff5a0edb958efc1f15d34fbf5c04c453e7'}


def inspect_application_implementation():
    root=Path(__file__).parent
    return tuple(ArtifactFile(path=root/name,sha256=base._hash_file(root/name))
        for name in sorted((*APPLICATION_PINS,'comparison_cache_autonomy.py')))


def diagnostic_feedback(report):
    """Only verified candidate views enter this bounded next-plan projection."""
    views=report.get('comparison_views')
    if report.get('complete') is not True or type(views) is not dict:
        return {'state':'execution_or_integrity_unverified','metrics':None,'performance_failure_claimed':False}
    from .qualification import ExpectedCohort,check_development_targets
    out={};gaps=[]
    labels={'full175_native':'전체 DEV175 · 후보 원래 순서','clean157_native':'clean157 · 후보 원래 순서',
        'clean157_common5':'clean157 · 후보 순서의 첫 5영역'}
    for name,label in labels.items():
        cohort=ExpectedCohort(samples=175,positive=53,negative=122,ground_truth_instances=93) if name.startswith('full175') else ExpectedCohort(samples=157,positive=35,negative=122,ground_truth_instances=59)
        assessment=check_development_targets(views[name],cohort);counts=views[name]['counts']
        if assessment['image_recall']<.95:gaps.append(label+': 불량 사진 미검출')
        if assessment['normal_image_fpr']>.02:gaps.append(label+': 정상 사진 오탐')
        out[name]={'label':label,'target_assessment':assessment,
            'counts':{key:counts[key] for key in ('expected_samples','positive_images','negative_images',
                'ground_truth_instances','tp','fn','fp','tn','matched_instances','predicted_boxes')},
            'unmatched_ground_truth_regions':cohort.ground_truth_instances-counts['matched_instances']}
    value={'schema_version':1,'purpose':'verified_candidate_comparison_diagnostic_feedback_v1',
        'retained_comparison':report['retained_comparison'],'candidate_source_fingerprint':report['artifact_fingerprint'],
        'comparable_metric_contract_sha256':metric_fingerprint(),'candidate_native_policy':report['candidate_native_policy'],
        'views':out,'below_goal_areas':gaps,'diagnosis_scope':'검출 관측이며 원인 확정은 아님',
        'role':'exposed_development','unused_final_test':False,'calibration_data':False,'confidence':None,
        'factory_qualified':False,'raw_predictions_in_context':False,
        'feedback_projection_token_meter':'no_token_meter_applicable','actual_planner_token_usage':None}
    if len(canonical(value).encode())>8192:raise ValueError('comparison_autonomy_feedback_too_large')
    return value


class ComparisonRunner:
    """Keep the existing pipeline ledger; return a separately labelled view."""
    def __init__(self,pipeline,runtime,*,application_implementation_pins=()):
        if type(pipeline) is not ExperimentPipeline or type(runtime) is not ComparisonCandidateRuntime:
            raise ValueError('comparison_autonomy_exact_pipeline_runtime_required')
        if (getattr(pipeline.validator,'__self__',None) is not runtime
                or getattr(pipeline.evaluator,'__self__',None) is not runtime
                or getattr(pipeline.trainer,'__self__',None) is not runtime or pipeline.training_required is not True):
            raise ValueError('comparison_autonomy_same_runtime_callbacks_required')
        self.pipeline,self.runtime=pipeline,runtime
        self.application_implementation_pins=tuple(application_implementation_pins)

    def _registered(self):
        root=Path(__file__).parent;pins=self.application_implementation_pins
        return ({x.path.name for x in pins}==set(APPLICATION_PINS)|{'comparison_cache_autonomy.py'}
            and len(pins)==len(APPLICATION_PINS)+1 and all(x.path.parent==root for x in pins)
            and all(x.sha256==APPLICATION_PINS[x.path.name] for x in pins if x.path.name in APPLICATION_PINS))

    def _verify_sources(self):
        if not self._registered():raise ProviderFailure('comparison_autonomy_implementation_missing',consumed_tokens=0,cleanup_verified=True)
        for pin in self.application_implementation_pins:
            if base._hash_file(pin.path)!=pin.sha256:
                raise ProviderFailure('comparison_autonomy_implementation_changed',consumed_tokens=0,cleanup_verified=True)

    @property
    def execution_enabled(self):return self.pipeline.execution_enabled
    @property
    def proposal_resolver(self):return self.pipeline.proposal_resolver
    @property
    def builder(self):return self.pipeline.builder
    @property
    def validator(self):return self.pipeline.validator
    @property
    def trainer(self):return self.pipeline.trainer
    @property
    def evaluator(self):return self.pipeline.evaluator
    @property
    def training_required(self):return self.pipeline.training_required

    def readiness(self):
        value=self.pipeline.readiness()
        registered=self._registered()
        return {**value,'ready':value['ready'] and registered,
            'reason':value['reason'] if not value['ready'] else 'comparison_autonomy_implementation_missing' if not registered else 'ready',
            'application_implementation_registered':registered,'comparison_view':'clean157_common5','pipeline_view':'full175_native',
            'candidate_native_policy':'candidate_declared_order_v1','native_dfine_gpu_training_registered':False}

    def _rows(self):
        path=self.pipeline.ledger_path;_plain(path)
        if not path.exists():return []
        with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
            db.row_factory=sqlite3.Row
            return [dict(row) for row in db.execute('SELECT * FROM jobs ORDER BY rowid')]

    def _verified(self,row):
        self._verify_sources()
        if row['status']!='completed' or row['cleanup_verified']!=1 or type(row['consumed_tokens']) is not int:
            raise ValueError('comparison_autonomy_completed_pipeline_required')
        value=json.loads(row['result']);report=value['report'];fingerprint=row['artifact']
        if row['binding']!=self.pipeline.binding.fingerprint:raise ValueError('comparison_autonomy_pipeline_binding_changed')
        directory=self.pipeline.store.root/fingerprint;manifest_path=directory/'manifest.json';_plain(manifest_path)
        manifest=json.loads(manifest_path.read_bytes())
        snapshot=CandidateSnapshot(fingerprint=fingerprint,workspace=directory/'workspace',manifest_path=manifest_path,
            baseline_fingerprint=manifest['baseline_fingerprint'],file_hashes=manifest['file_hashes'],
            manifest_sha256=base._hash_file(manifest_path))
        if snapshot.baseline_fingerprint!=self.pipeline.seed.expected_fingerprint:
            raise ValueError('comparison_autonomy_candidate_seed_changed')
        self.pipeline.store.verify(snapshot)
        output=self.pipeline.root/'training'/row['identity'];_plain(output)
        training_manifest=output/'output-manifest.json';fitted=json.loads(training_manifest.read_bytes())
        pins=[ArtifactFile(path=training_manifest,sha256=base._hash_file(training_manifest))]
        for item in fitted['files'].values():
            path=output/item['path'];_plain(path)
            if not path.resolve().is_relative_to(output.resolve()) or base._hash_file(path)!=item['sha256']:
                raise ValueError('comparison_autonomy_training_artifact_changed')
            pins.append(ArtifactFile(path=path,sha256=item['sha256']))
        if {p.resolve() for p in output.rglob('*') if p.is_file()}!={p.path.resolve() for p in pins}:
            raise ValueError('comparison_autonomy_training_inventory_changed')
        artifact=TrainingArtifact(files=tuple(pins),fingerprint=sha256(canonical(sorted(p.sha256 for p in pins)).encode()))
        if artifact.fingerprint!=report['trained_artifact_fingerprint']:
            raise ValueError('comparison_autonomy_training_binding_changed')
        saved=self.runtime.verify_retained(report,snapshot,self.pipeline.binding,artifact)
        from .experiments import _evaluation_metrics
        if (value.get('status')!='completed' or value.get('cleanup_verified') is not True
                or value.get('consumed_tokens')!=row['consumed_tokens']
                or value.get('metrics')!=_evaluation_metrics(report,snapshot,self.pipeline.binding,artifact)):
            raise ValueError('comparison_autonomy_pipeline_result_changed')
        return report,saved

    def __call__(self,plan):
        self._verify_sources()
        outcome=self.pipeline(plan)
        if outcome.status!='completed':return outcome
        identity=sha256(canonical([plan.identity,self.pipeline.binding.fingerprint,self.pipeline.seed.expected_fingerprint,True]).encode())
        rows=[row for row in self._rows() if row['identity']==identity]
        if len(rows)!=1:raise ProviderFailure('comparison_autonomy_pipeline_receipt_missing',consumed_tokens=outcome.consumed_tokens,cleanup_verified=None)
        try:
            report,_=self._verified(rows[0]);counts=report['comparison_views']['clean157_common5']['counts']
            metrics={key:counts[key] for key in ('tp','fn','fp','tn')}
            metrics['location_recall']=counts['matched_instances']/59
            if counts['predicted_boxes']:metrics['location_precision']=counts['matched_instances']/counts['predicted_boxes']
            projection={'schema_version':1,'source_comparison':report['retained_comparison'],
                'pipeline_job_identity':identity,'pipeline_view':'full175_native','controller_view':'clean157_common5',
                'comparable_metric_contract_sha256':metric_fingerprint(),'metrics':metrics,
                'consumed_tokens':outcome.consumed_tokens,'cleanup_verified':True}
            path=Path(report['retained_comparison']['path']).parent/'controller-projection.json';raw=canonical(projection).encode()
            if path.exists():
                if path.is_symlink() or path.read_bytes()!=raw:raise ValueError('comparison_autonomy_projection_changed')
            else:
                with path.open('xb') as stream:stream.write(raw)
            return ExperimentResult(status='completed',consumed_tokens=outcome.consumed_tokens,cleanup_verified=True,metrics=metrics)
        except Exception:
            raise ProviderFailure('comparison_autonomy_projection_unverified',consumed_tokens=outcome.consumed_tokens,cleanup_verified=None) from None

    def feedback_context(self):
        rows=self._rows();completed=[row for row in rows if row['status']=='completed']
        if not completed:return None
        report,_=self._verified(completed[-1]);value=diagnostic_feedback(report)
        later=rows[rows.index(completed[-1])+1:]
        value['later_failed_or_pending_jobs']=sum(row['status']!='completed' for row in later)
        value['observations_are_latest_verified_success_not_failure_metrics']=True
        return value


class ComparisonPlanningProvider(CodexPlanningProvider):
    def __call__(self,context):
        if not self.execution_enabled:raise ExecutionPaused('계획 제공자 실행이 보류되어 있습니다.')
        runner=getattr(self,'application_runner',None)
        if type(runner) is not ComparisonRunner:
            raise ProviderFailure('comparison_autonomy_runner_unregistered',consumed_tokens=0,cleanup_verified=True)
        runner._verify_sources();runner.runtime._require_enabled()
        return super().__call__(context)

    def _request(self,context):
        request,summary=super()._request(context)
        feedback=context.get('comparison_feedback')
        if feedback is None:return request,summary
        if (type(feedback) is not dict or feedback.get('purpose')!='verified_candidate_comparison_diagnostic_feedback_v1'
                or feedback.get('comparable_metric_contract_sha256')!=metric_fingerprint()
                or len(canonical(feedback).encode())>8192):raise ValueError('comparison_autonomy_feedback_invalid')
        summary={**summary,'comparison_feedback':feedback}
        begin,end='SOURCE_DATA_BEGIN\n','\nSOURCE_DATA_END\n'
        prefix,rest=request['prompt'].split(begin,1);_,suffix=rest.rsplit(end,1)
        request={**request,'prompt':prefix+begin+canonical({'registered_scope':self.scope.model_dump(mode='json'),
            'controller_summary':summary})+end+suffix}
        return request,summary


class ComparisonController(ResearchController):
    def status(self):
        value=super().status()
        return {**value,'comparison_scope':{'controller_metric_view':'clean157_common5',
            'pipeline_evaluation_view':'full175_native','full_evaluation_samples':175,'controller_samples':157,
            'candidate_region_order':'candidate_declared_order_v1','confidence_sorting_claimed':False,
            'comparable_metric_contract_sha256':metric_fingerprint(),'role':'exposed_development',
            'unused_final_test':False,'native_dfine_gpu_training_registered':False}}

    def _planning_context(self):
        value=super()._planning_context()
        if type(self.runner) is not ComparisonRunner:raise ValueError('comparison_autonomy_exact_runner_required')
        feedback=self.runner.feedback_context()
        if feedback is not None:value['comparison_feedback']=feedback
        return value


class ComparisonCancellationScope(OwnedCancellationScope):
    def _identity(self):
        value=super()._identity();runner=getattr(self.controller,'runner',None)
        value['comparison_pipeline']={'pipeline_identity':id(getattr(runner,'pipeline',None)),
            'metric_contract_sha256':metric_fingerprint(),
            'runtime_fingerprint':getattr(getattr(runner,'runtime',None),'fingerprint',None),
            'planner_runner_identity':id(getattr(getattr(self.controller,'planner',None),'application_runner',None)),
            'application_implementation_pins':[{"path":str(x.path),"sha256":x.sha256}
                for x in getattr(runner,'application_implementation_pins',())],
            'binding_fingerprint':getattr(getattr(getattr(runner,'pipeline',None),'binding',None),'fingerprint',None),
            'seed_fingerprint':getattr(getattr(getattr(runner,'pipeline',None),'seed',None),'expected_fingerprint',None),
            'planning_scope':getattr(getattr(self.controller,'planner',None),'scope',None).model_dump(mode='json')
                if isinstance(getattr(getattr(self.controller,'planner',None),'scope',None),PlanningScope) else None}
        return value

    def _known_graph(self):
        if self.explicit_fixture:return True
        from .codex_transport import CodexCliTransport
        from .cancellable_process_runner import CancellableCpuWorkerExecutor
        from .cancellable_wsl import CancellableWslBubblewrapExecutor
        planner,runner=self.controller.planner,self.controller.runner
        if type(planner) is not ComparisonPlanningProvider or type(runner) is not ComparisonRunner:return False
        pipeline,runtime=runner.pipeline,runner.runtime
        if (type(pipeline) is not ExperimentPipeline or type(runtime) is not ComparisonCandidateRuntime
                or planner.application_runner is not runner or not runner._registered()
                or type(planner.transport) is not CodexCliTransport or planner.transport._executor is not self._adapters['planner']
                or type(self._adapters['planner']) is not CancellableCpuWorkerExecutor
                or type(runner.builder) is not CodexCandidateBuilder or type(runner.builder.transport) is not CodexCliTransport
                or runner.builder.transport._executor is not self._adapters['codegen']
                or type(self._adapters['codegen']) is not CancellableCpuWorkerExecutor
                or getattr(runner.proposal_resolver,'__self__',None) is not planner
                or getattr(runner.proposal_resolver,'__func__',None) is not CodexPlanningProvider.resolve
                or runtime.isolating_executor is not self._adapters['runtime']
                or type(self._adapters['runtime']) is not CancellableWslBubblewrapExecutor
                or self._adapters['runtime'].readiness().get('ready') is not True):return False
        expected={'validator':base.CandidateCpuRuntime.validator,'trainer':base.CandidateCpuRuntime.trainer,
            'evaluator':ComparisonCandidateRuntime.evaluator}
        return all(getattr(getattr(runner,name),'__self__',None) is runtime
            and getattr(getattr(runner,name),'__func__',None) is function for name,function in expected.items())


@dataclass(frozen=True)
class ComparisonDevelopment:
    planner:ComparisonPlanningProvider
    builder:CodexCandidateBuilder
    pipeline:ExperimentPipeline
    runner:ComparisonRunner
    runtime:ComparisonCandidateRuntime
    controller:ComparisonController
    loop:ResearchLoop
    service:ResearchService
    cancellation:ComparisonCancellationScope


def create_cached_comparison_development(root,*,scope,seed,binding,planning_transport,coding_transport,runtime,
                                  cancellation_scope,execution_policy=None,application_implementation_pins=()):
    """Explicit application injection. Construction starts no worker or AI call."""
    from .codex_transport import CodexCliTransport
    from .cancellable_wsl import CancellableWslBubblewrapExecutor
    policy=execution_policy or ExecutionPolicy();root=Path(root).absolute();_plain(root)
    if (type(policy) is not ExecutionPolicy or any(type(x) is not bool for x in
            (policy.research_enabled,policy.inference_enabled,policy.lab_enabled)) or policy.lab_enabled or type(scope) is not PlanningScope
            or type(seed) is not SeedSnapshot or type(binding) is not FrozenEvaluationBinding
            or type(runtime) is not ComparisonCandidateRuntime or type(cancellation_scope) is not ComparisonCancellationScope
            or cancellation_scope.explicit_fixture or type(planning_transport) is not CodexCliTransport
            or type(coding_transport) is not CodexCliTransport
            or type(runtime.isolating_executor) is not CancellableWslBubblewrapExecutor):
        raise ValueError('comparison_autonomy_application_registration_invalid')
    if (scope.data_fingerprint!=data_fingerprint() or scope.evaluation_contract_fingerprint!=metric_fingerprint()
            or binding.data_fingerprint!=scope.data_fingerprint or binding.evaluation_contract_fingerprint!=scope.evaluation_contract_fingerprint
            or scope.implementation_fingerprint!=seed.expected_fingerprint or binding.runtime_fingerprint!=runtime.fingerprint
            or runtime.execution_enabled is not policy.research_enabled or scope.transport_fingerprint!=planning_transport.fingerprint
            or inspect_seed(seed.root,seed.allowed_files)!=seed.expected_fingerprint):
        raise ValueError('comparison_autonomy_binding_changed')
    for path in (root,runtime.runtime_root):
        if path.resolve().is_relative_to(seed.root.resolve()) or seed.root.resolve().is_relative_to(path.resolve()):
            raise ValueError('comparison_autonomy_seed_runtime_overlap')
    enabled=policy.research_enabled
    planner=ComparisonPlanningProvider(root/'planning',scope,planning_transport,execution_enabled=enabled)
    builder=CodexCandidateBuilder(root/'coding',coding_transport,execution_enabled=enabled)
    pipeline=ExperimentPipeline(root/'experiments',seed=seed,binding=binding,proposal_resolver=planner.resolve,builder=builder,
        validator=runtime.validator,trainer=runtime.trainer,evaluator=runtime.evaluator,training_required=True,execution_enabled=enabled)
    runner=ComparisonRunner(pipeline,runtime,application_implementation_pins=application_implementation_pins)
    planner.application_runner=runner
    controller=ComparisonController(root/'controller',execution_enabled=enabled,planner=planner,runner=runner)
    cancellation_scope.bind_controller(controller);loop=ResearchLoop(controller,execution_enabled=enabled)
    service=ResearchService(controller,loop,cancellation=cancellation_scope,readiness=runner.readiness,join_timeout_seconds=30)
    return ComparisonDevelopment(planner,builder,pipeline,runner,runtime,controller,loop,service,cancellation_scope)
