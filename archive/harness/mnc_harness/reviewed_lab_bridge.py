"""Source-pinned TRAIN -> full DEV adapter for the durable research controller.

This connects a reviewed fixed recipe, not generated candidate code. The
production DEV/wrapper registration defaults closed. No constructor starts a
process, opens SSH, imports ML or overrides an evaluation contract.
"""
from __future__ import annotations

from dataclasses import asdict,dataclass
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
from threading import Lock
import time
from types import ModuleType
from uuid import uuid4

from .research import CandidatePlan,ExperimentResult,ExecutionPaused,ProviderFailure
from .research_cancellation import OwnedCancellationScope,_canonical,_plain

PROJECT=Path(__file__).resolve().parent.parent
TRAIN=PROJECT/'tools/run-lab-dfine-train-v4.py'
TRAIN_SHA='9d0ea5d1ec4677aa73d4f9686965468455497704dc7307a54a2318938351f0c9'
DEV=PROJECT/'tools/run-lab-dfine-dev-v2.py'
DEV_SHA=None  # Register only a reviewed, frozen final profile.
WRAPPER=PROJECT/'tools/run-reviewed-lab-stage.py'
WRAPPER_SHA=None
LOCAL_PYTHON=PROJECT/'.venv/Scripts/python.exe'
LOCAL_PYTHON_SHA='82264b3fe4248d1ff3564a0296cbb4a266ef968799bd85902ab5eaaf3e17eb62'
_SHA=re.compile(r'[0-9a-f]{64}\Z')
COMMON_COHORT_SHA='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
SCORER_SHA='c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'


def canonical(value):return _canonical(value).encode('utf-8')
def digest(raw):return hashlib.sha256(raw).hexdigest()


def registered_fingerprints():
    return {'implementation_fingerprint':digest(canonical({'train':TRAIN_SHA,'dev':DEV_SHA,'wrapper':WRAPPER_SHA,
            'adapter_sha256':digest(bytes_at(__file__,2*1024**2)),'local_python_sha256':LOCAL_PYTHON_SHA})),
        'data_fingerprint':digest(canonical({'dataset_manifest_sha256':digest(bytes_at(PROJECT/'configs/data/solidair-surface-v1.manifest.json')),
            'common_clean_cohort_sha256':COMMON_COHORT_SHA})),
        'evaluation_contract_fingerprint':digest(canonical({'scorer_sha256':SCORER_SHA,'view':'common_clean_dev.common_top5',
            'common_clean_cohort_sha256':COMMON_COHORT_SHA,'full175_required':True}))}


def bytes_at(path,limit=16*1024**2,expected=None):
    path=_plain(path);before=path.lstat()
    if not path.is_file() or before.st_nlink!=1 or before.st_size>limit:raise ValueError('reviewed_lab_artifact_invalid')
    with path.open('rb') as stream:raw=stream.read(limit+1)
    after=path.lstat()
    if (len(raw)>limit or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
            or expected is not None and digest(raw)!=expected):raise ValueError('reviewed_lab_artifact_changed')
    return raw


def document(path,expected=None):
    return json.loads(bytes_at(path,expected=expected),parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite')))


def frozen_module(path,sha,name):
    if type(sha) is not str or not _SHA.fullmatch(sha):raise ValueError('reviewed_lab_profile_not_registered')
    raw=bytes_at(path,2*1024**2,sha);module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(raw,str(path),'exec'),module.__dict__);return module


@dataclass(frozen=True,kw_only=True)
class ReviewedLabRecipe:
    """Application registration; never constructed from model/HTTP commands."""
    method_fingerprint:str
    implementation_fingerprint:str
    data_fingerprint:str
    evaluation_contract_fingerprint:str
    review_ref:str

    def __post_init__(self):
        if not self.review_ref or any(type(v) is not str or not _SHA.fullmatch(v) for v in (
                self.method_fingerprint,self.implementation_fingerprint,self.data_fingerprint,self.evaluation_contract_fingerprint)):
            raise ValueError('reviewed_lab_recipe_invalid')

    def accepts(self,plan):
        return (type(plan) is CandidatePlan and plan.split_role=='DEV' and all(getattr(plan,k)==getattr(self,k) for k in (
            'method_fingerprint','implementation_fingerprint','data_fingerprint','evaluation_contract_fingerprint')))


class StageLedger:
    """Separate append-only attempt admission; original lab ledgers stay intact."""
    def __init__(self,root):
        self.root=_plain(root)

    @contextmanager
    def _db(self):
        self.root.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.root/'reviewed-lab.sqlite3',timeout=10)
        db.execute('CREATE TABLE IF NOT EXISTS attempts(identity TEXT PRIMARY KEY, receipt_path TEXT NOT NULL, state TEXT NOT NULL)')
        try:
            yield db;db.commit()
        except BaseException:db.rollback();raise
        finally:db.close()

    def reserve(self,identity,path):
        with self._db() as db:
            try:db.execute('INSERT INTO attempts VALUES(?,?,?)',(identity,str(path),'reserved'))
            except sqlite3.IntegrityError:raise ValueError('reviewed_lab_recorded_attempt_not_replayed') from None

    def finish(self,identity,state):
        with self._db() as db:db.execute('UPDATE attempts SET state=? WHERE identity=?',(state,identity))


class PrivateStageCancel:
    def __init__(self,folder,request_sha):self.folder,self.request_sha,self.lock=folder,request_sha,Lock()
    def request(self):
        # No process wait, SSH or broad PID signal in the UI cancellation path.
        if not self.lock.acquire(blocking=False):return
        try:
            path=self.folder/'cancel.json'
            if path.exists():return
            with path.open('xb') as stream:stream.write(canonical({'stage_id':self.folder.name,'request_sha256':self.request_sha}))
        finally:self.lock.release()


class StageLeaseRouter:
    """One scope resource follows sequential child handles without rebinding."""
    def __init__(self,lease):
        self.lease=lease;self.current=None;self.lock=Lock();lease.set_canceller(self.request)
    @property
    def cancelled(self):return self.lease.cancelled
    def raise_if_cancelled(self):return self.lease.raise_if_cancelled()
    def set_canceller(self,callback):
        with self.lock:self.current=callback
        if self.cancelled:callback()
    def clear(self):
        with self.lock:self.current=None
    def request(self):
        with self.lock:callback=self.current
        if callback is not None:callback()


class OwnedLabStageExecutor:
    """Private Windows Job + bounded cooperative parent-finally cancellation."""
    def __init__(self,python_executable=None):
        self.python_executable=Path(python_executable or LOCAL_PYTHON).absolute()
        self.python_sha256=LOCAL_PYTHON_SHA

    def run(self,stage,folder,lease):
        from .process_runner import _WindowsJob
        if os.name!='nt':raise ValueError('reviewed_lab_private_windows_job_required')
        if self.python_executable!=LOCAL_PYTHON or self.python_sha256!=LOCAL_PYTHON_SHA:
            raise ValueError('reviewed_lab_registered_interpreter_required')
        bytes_at(self.python_executable,8*1024**2,self.python_sha256)
        parent,parent_sha,args=(TRAIN,TRAIN_SHA,['--execute','--continue-until-complete']) if stage=='train' else (DEV,DEV_SHA,['--execute'])
        bytes_at(parent,2*1024**2,parent_sha);bytes_at(WRAPPER,65536,WRAPPER_SHA)
        request={'schema_version':1,'stage_id':folder.name,'stage':stage,'parent_path':str(parent),'parent_sha256':parent_sha,
                 'arguments':args,'wrapper_sha256':WRAPPER_SHA}
        raw=canonical(request);request_sha=digest(raw)
        with (folder/'request.json').open('xb') as stream:stream.write(raw)
        child=_WindowsJob();control=PrivateStageCancel(folder,request_sha);lease.set_canceller(control.request)
        proof={'stage':stage,'stage_id':folder.name,'request_sha256':request_sha,'parent_sha256':parent_sha,
               'python_executable':str(self.python_executable),'python_sha256':self.python_sha256,
               'local_cleanup_verified':None,'remote_cleanup_verified':None,'execution_attempted':False}
        cancel_started=None;started=time.monotonic()
        try:
            lease.raise_if_cancelled()
            command=[str(self.python_executable),'-I','-B',str(WRAPPER),'--execute','--request',str(folder/'request.json'),'--request-sha256',request_sha]
            child.start(command,dict(os.environ),folder,1024);proof.update(child.evidence);proof['execution_attempted']=True
            bytes_at(self.python_executable,8*1024**2,self.python_sha256)
            lease.raise_if_cancelled();child.resume()
            while child.poll() is None:
                if lease.cancelled:
                    control.request();cancel_started=cancel_started or time.monotonic()
                    # Parent audit can take up to 70s. A hard local stop closes
                    # SSH and lease, but leaves remote cleanup UNKNOWN.
                    if time.monotonic()-cancel_started>90:break
                time.sleep(.05)
            proof['exit_code']=child.poll()
        finally:
            try:
                local=child.cleanup();proof.update(local_cleanup_verified=local['cleanup_verified'],remaining_local_processes=local['remaining_processes'])
            except Exception as error:proof.update(local_cleanup_verified=None,local_cleanup_error_type=type(error).__name__)
            proof['local_elapsed_wall_seconds']=time.monotonic()-started
            if (folder/'wrapper-result.json').exists():proof['wrapper']=document(folder/'wrapper-result.json')
        return proof


class DfineReceiptVerifier:
    """Actual frozen validators, independent of CLI stdout/dataclass booleans."""
    def __init__(self):self.train=self.dev=None

    def load(self):
        self.train=frozen_module(TRAIN,TRAIN_SHA,'_reviewed_lab_train_parent')
        self.dev=frozen_module(DEV,DEV_SHA,'_reviewed_lab_dev_parent')
        self.dev.dependency_preflight()  # All non-ML dependencies before SSH.
        return self

    def snapshot(self,stage):
        if stage=='train':
            context=self.train.parent_evidence();identity=self.train.training_identity(context['fit_evidence'])
            path=self.train.QA/'runs'/identity/'run.json'
            value=document(path)
            if value.get('active_job_id') not in (None,self.train.RECOVERY_ORIGINAL_JOB):
                raise ValueError('reviewed_lab_existing_training_parent_active')
            return {'stage':stage,'identity':identity,'ledger_path':str(path),'before_job_ids':[r['job_id'] for r in value['attempts']],
                    'prior_costs':[(r['job_id'],r.get('elapsed_wall_seconds')) for r in value['attempts']]}
        context=self.dev.parent_evidence();identity=self.dev.evaluation_identity(context)
        path=self.dev.QA/'runs'/identity/'run.json';value=document(path) if path.exists() else {'batches':[]}
        if value.get('state') not in (None,'new','complete'):raise ValueError('reviewed_lab_prior_dev_attempt_requires_reconciliation')
        return {'stage':stage,'identity':identity,'ledger_path':str(path),'before_job_ids':[r['job_id'] for r in value['batches']]}

    def collect(self,stage,before,*,require_complete):
        ledger_path=Path(before['ledger_path']);ledger=document(ledger_path)
        if stage=='train':
            context=self.train.parent_evidence();guard=self.train.guard_module();rows=ledger['attempts'];new=[]
            if ledger.get('active_job_id') is not None:
                # A reservation may precede ledger.finish and therefore have
                # no completed row. Local Job exit never proves its retirement.
                raise ValueError('reviewed_lab_reserved_training_identity_cleanup_unknown')
            if ([r['job_id'] for r in rows[:len(before['before_job_ids'])]]!=before['before_job_ids']
                    or [(r['job_id'],r.get('elapsed_wall_seconds')) for r in rows[:len(before['before_job_ids'])]]!=before['prior_costs']):
                raise ValueError('reviewed_lab_original_attempt_or_cost_removed')
            for row in rows:
                if row['job_id'] in before['before_job_ids']:continue
                path=self.train.QA/(row['job_id']+'.json');report=document(path,row['report_sha256'])
                spec=self.train.reconstruct_spec(report['spec'],guard)
                if report.get('source_pins',{}).get(str(TRAIN))!=TRAIN_SHA:raise ValueError('reviewed_lab_actual_training_source_required')
                cleanup=self.train.cuda.evaluate_cleanup(report.get('post_exit_audit') or {},spec).get('cleanup_verified')
                if cleanup is not True or report.get('ssh_connection_closed') is not True:raise ValueError('reviewed_lab_actual_training_cleanup_required')
                new.append({'job_id':row['job_id'],'path':str(path),'sha256':row['report_sha256'],
                            'elapsed_wall_seconds':report.get('elapsed_wall_seconds'),'cleanup_verified':True})
            last=rows[-1];path=self.train.QA/(last['job_id']+'.json');report=document(path,last['report_sha256'])
            complete=False
            if ledger.get('state')=='complete':
                spec=self.train.reconstruct_spec(report['spec'],guard);state,durable,reason=self.train.classify_chunk(report,spec,context['fit_evidence'])
                complete=state=='training_chunk_complete_and_cleanup_verified' and report.get('training_completed') is True
                if complete:
                    # Reconstruct the published original trained report through
                    # the DEV parent's strict source/runtime/checkpoint verifier.
                    trained=self.dev.parent_evidence()['trained']
                    complete=trained['checkpoint']['sha256']==durable['sha256'] and trained['report']['job_id']==report['job_id']
            if require_complete and not complete:raise ValueError('reviewed_lab_training_not_complete')
            return {'complete':complete,'cleanup_verified':True,'reports':new,'ledger':{'path':str(ledger_path),'sha256':digest(bytes_at(ledger_path))},
                    'checkpoint_sha256':(report.get('durable_checkpoint') or {}).get('sha256'),'original_cost_records_preserved':True}
        context=self.dev.parent_evidence();guard=context['guard'];cuda=context['cuda'];new=[]
        folder=ledger_path.parent/ledger['evaluation_run_id']
        if [r['job_id'] for r in ledger['batches'][:len(before['before_job_ids'])]]!=before['before_job_ids']:
            raise ValueError('reviewed_lab_original_dev_attempt_removed')
        for row in ledger['batches']:
            if row['job_id'] in before['before_job_ids']:continue
            path=Path(row['report_path']);report=document(path,row['report_sha256']);spec=self.dev.reconstruct_spec(report['spec'],guard)
            if path!=folder/'batches'/row['job_id']/'batch-report.json':raise ValueError('reviewed_lab_dev_report_outside_owned_batch')
            if cuda.evaluate_cleanup(report.get('post_exit_audit') or {},spec).get('cleanup_verified') is not True or report.get('ssh_connection_closed') is not True:
                raise ValueError('reviewed_lab_actual_dev_cleanup_required')
            new.append({'job_id':row['job_id'],'path':str(path),'sha256':row['report_sha256'],
                        'elapsed_wall_seconds':report.get('elapsed_wall_seconds'),'cleanup_verified':True})
        complete=ledger.get('state')=='complete';result=None
        if require_complete:
            if not complete:raise ValueError('reviewed_lab_full_dev_required')
            with self.dev.training_idle_lease(context),self.dev.EvaluationLedger(before['identity']) as protected:
                result=self.dev.evaluate_complete(context,protected)
                result_path=folder/'evaluation-result.json'
                if bytes_at(result_path,16*1024**2,protected.value['result_sha256'])!=self.dev.canonical(result):
                    raise ValueError('reviewed_lab_recomputed_dev_changed')
            metrics=common157_metrics(result)
        else:metrics=None
        return {'complete':complete,'cleanup_verified':True,'reports':new,'metrics':metrics,
                'result':None if result is None else {'path':str(result_path),'sha256':digest(bytes_at(result_path))},
                'checkpoint_sha256':context['trained']['checkpoint']['sha256']}


def common157_metrics(result):
    """Full175 first; controller receives frozen clean157 common-top5 counts."""
    full=result.get('native_policy') or {};native=full.get('counts') or {}
    clean=(result.get('common_clean_dev') or {}).get('common_top5') or {};counts=clean.get('counts') or {}
    if (full.get('complete') is not True or clean.get('complete') is not True
            or clean.get('cohort_sha256')!=COMMON_COHORT_SHA or result.get('common_region_cap')!=5
            or result.get('role')!='exposed_development' or result.get('source_labels_supplied_to_model') is not False
            or any(type(native.get(k)) is not int or native[k]!=v for k,v in
                   {'expected_samples':175,'completed_samples':175,'positive_images':53,'negative_images':122,'ground_truth_instances':93}.items())
            or any(type(counts.get(k)) is not int or counts[k]!=v for k,v in
                   {'expected_samples':157,'completed_samples':157,'positive_images':35,'negative_images':122,'ground_truth_instances':59}.items())):
        raise ValueError('reviewed_lab_complete_fixed_cohorts_required')
    if any(type(counts.get(k)) is not int or counts[k]<0 for k in ('tp','fn','fp','tn','matched_instances','predicted_boxes')):
        raise ValueError('reviewed_lab_exact_counts_required')
    if counts['tp']+counts['fn']!=35 or counts['fp']+counts['tn']!=122 or counts['matched_instances']>min(59,counts['predicted_boxes']):
        raise ValueError('reviewed_lab_count_denominators_changed')
    out={k:counts[k] for k in ('tp','fn','fp','tn')};out['location_recall']=counts['matched_instances']/59
    if counts['predicted_boxes']:out['location_precision']=counts['matched_instances']/counts['predicted_boxes']
    return out


class ReviewedLabExperimentRunner:
    cancellation_role='runtime'
    cancellation_mechanism='private_windows_job_owned_lab_parent_marker_and_verified_remote_receipts'
    def __init__(self,root,recipe,*,cancellation_scope,execution_enabled=False):
        if type(recipe) is not ReviewedLabRecipe or type(execution_enabled) is not bool:raise ValueError('reviewed_lab_configuration_invalid')
        self.root=_plain(root);self.recipe=recipe;self.execution_enabled=execution_enabled
        self.cancellation_scope=cancellation_scope;self.executor=OwnedLabStageExecutor();self.verifier=DfineReceiptVerifier()
        self.last_receipt_path=None;self.ledger=StageLedger(self.root)
        cancellation_scope.register_adapter('runtime',self)
        self.fingerprint=digest(canonical(self.cancellation_configuration()))

    def cancellation_configuration(self):
        return {'root':str(self.root),'recipe':asdict(self.recipe),'execution_enabled':self.execution_enabled,
                'train_sha256':TRAIN_SHA,'dev_sha256':DEV_SHA,'wrapper_sha256':WRAPPER_SHA,
                'implementation_sha256':{name:digest(bytes_at(PROJECT/'mnc_harness'/name,2*1024**2)) for name in
                    ('reviewed_lab_bridge.py','process_runner.py','research_cancellation.py','research.py','research_service.py','research_runtime.py')},
                'python_executable':str(getattr(self.executor,'python_executable',None)),
                'python_sha256':getattr(self.executor,'python_sha256',None),
                'executor_type':type(self.executor).__module__+'.'+type(self.executor).__name__,
                'verifier_type':type(self.verifier).__module__+'.'+type(self.verifier).__name__}

    def readiness(self):
        try:
            registered=all(type(v) is str and _SHA.fullmatch(v) for v in (TRAIN_SHA,DEV_SHA,WRAPPER_SHA))
            source_ok=registered and all(digest(bytes_at(p,2*1024**2))==s for p,s in ((TRAIN,TRAIN_SHA),(DEV,DEV_SHA),(WRAPPER,WRAPPER_SHA)))
            registration_ok=all(getattr(self.recipe,k)==v for k,v in registered_fingerprints().items())
            configuration_ok=digest(canonical(self.cancellation_configuration()))==self.fingerprint
            python_ok=(type(self.executor) is OwnedLabStageExecutor and self.executor.python_executable==LOCAL_PYTHON and self.executor.python_sha256==LOCAL_PYTHON_SHA
                and digest(bytes_at(LOCAL_PYTHON,8*1024**2))==LOCAL_PYTHON_SHA)
            ready=self.execution_enabled and source_ok and registration_ok and configuration_ok and python_ok and os.name=='nt' and type(self.executor) is OwnedLabStageExecutor and type(self.verifier) is DfineReceiptVerifier
        except (OSError,ValueError):ready=False
        return {'ready':bool(ready),'reason':'ready' if ready else 'reviewed_lab_registration_or_execution_closed',
                'generated_candidate_code_supported':False,'self_improvement_claimed':False}

    def __call__(self,plan):
        if not self.execution_enabled:raise ExecutionPaused('reviewed_lab_execution_paused')
        if not self.recipe.accepts(plan):raise ProviderFailure('reviewed_lab_unregistered_plan',consumed_tokens=0,cleanup_verified=True)
        if not self.readiness()['ready']:raise ProviderFailure('reviewed_lab_not_ready',consumed_tokens=0,cleanup_verified=True)
        self.verifier.load();self.root.mkdir(parents=True,exist_ok=True)
        invocation=str(uuid4());folder=self.root/invocation;folder.mkdir();path=folder/'receipt.json';self.last_receipt_path=path
        identity=digest(canonical({'plan':plan.identity,'profile':self.fingerprint}));self.ledger.reserve(identity,path)
        lease=self.cancellation_scope.reserve('runtime',request_sha256=digest(canonical(asdict(plan))),manifest_sha256=self.fingerprint)
        lease.bind_receipt(invocation,folder,path,runtime_root=self.root)
        router=StageLeaseRouter(lease)
        result={'schema_version':1,'invocation_id':invocation,'plan_identity':plan.identity,'profile_fingerprint':self.fingerprint,'stages':[],
                'state':'reserved','metrics':None,'cleanup_verified':None,'token_usage':{'status':'no_token_meter_applicable',
                'provenance':'source-pinned reviewed deterministic TRAIN/DEV CLIs; planner usage is recorded by its actual transport'},
                'vision_job_wall_seconds':None,'vision_gpu_seconds':None,'self_improvement_claimed':False}
        before=stage=proof=None;failure=None;cleanup=None
        try:
            for stage in ('train','dev'):
                lease.raise_if_cancelled();before=self.verifier.snapshot(stage)
                owned=folder/(stage+'-parents');owned.mkdir()
                stage_folder=owned/str(uuid4());stage_folder.mkdir()
                proof=self.executor.run(stage,stage_folder,router);router.clear()
                actual=self.verifier.collect(stage,before,require_complete=not lease.cancelled and proof.get('exit_code')==0)
                row={'stage':stage,'local_process':proof,'actual':actual};result['stages'].append(row)
                cleanup=proof.get('local_cleanup_verified') is True and actual.get('cleanup_verified') is True
                before=None
                if not cleanup or lease.cancelled or proof.get('exit_code')!=0 or actual.get('complete') is not True:
                    raise ValueError('reviewed_lab_stage_incomplete_or_cancelled')
                before=stage=proof=None
            result['metrics']=result['stages'][-1]['actual']['metrics'];result['state']='full_train_and_fixed_dev_verified'
        except BaseException as error:
            failure=type(error).__name__;result['state']='failed_or_unverified'
            if before is not None:
                try:
                    actual=self.verifier.collect(stage,before,require_complete=False)
                    cleanup=proof is not None and proof.get('local_cleanup_verified') is True and actual.get('cleanup_verified') is True
                    result['stages'].append({'stage':stage,'local_process':proof,'actual':actual,'after_failure':True})
                except Exception as audit_error:cleanup=None;result['cleanup_error_type']=type(audit_error).__name__
            result['failure_type']=failure
        finally:
            result['cleanup_verified']=cleanup
            times=[r['elapsed_wall_seconds'] for s in result['stages'] for r in s['actual'].get('reports',[])]
            result['vision_job_wall_seconds']=sum(times) if times and all(type(t) in (int,float) and math.isfinite(t) and t>=0 for t in times) else None
            with path.open('xb') as stream:stream.write(canonical(result))
            self.ledger.finish(identity,result['state'])
            lease.finish(cleanup_verified=cleanup,evidence_ref=str(path),receipt_sha256=digest(bytes_at(path)))
        # Known no-LLM stage use has an explicit durable N/A provenance above.
        # It is projected to the legacy controller's integer-only token field.
        return ExperimentResult(status='completed' if result['state']=='full_train_and_fixed_dev_verified' else 'failed',
            consumed_tokens=0,cleanup_verified=cleanup is True,metrics=result['metrics'],
            failure_fingerprint=None if failure is None else digest(canonical({'failure':failure,'profile':self.fingerprint})))


class OwnedReviewedLabScope(OwnedCancellationScope):
    """Exact planner CPU owner + fixed lab runner graph, no codegen substitute."""
    def _known_graph(self):
        from .planning import CodexPlanningProvider
        from .codex_transport import CodexCliTransport
        from .cancellable_process_runner import CancellableCpuWorkerExecutor
        planner=self.controller.planner;runner=self.controller.runner
        executor=self._adapters.get('planner')
        return (not self.explicit_fixture and type(planner) is CodexPlanningProvider and type(planner.transport) is CodexCliTransport
                and type(executor) is CancellableCpuWorkerExecutor and executor.worker_module=='mnc_harness.codex_worker'
                and executor.module_search_paths==(PROJECT,) and executor.python_executable==LOCAL_PYTHON
                and executor.execution_enabled is self.controller.execution_enabled
                and planner.transport.execution_enabled is self.controller.execution_enabled
                and planner.transport._executor is executor
                and type(runner) is ReviewedLabExperimentRunner and self._adapters.get('runtime') is runner
                and runner.cancellation_scope is self and runner.readiness()['ready'] is True)

    def readiness(self):
        try:ready=(self.controller is not None and set(self._adapters)=={'planner','runtime'}
            and _canonical(self._identity())==self._snapshot and self._known_graph())
        except Exception:ready=False
        return {'ready':ready,'reason':'ready' if ready else 'reviewed_lab_full_cancellation_graph_not_ready',
                'registered_roles':sorted(self._adapters),'all_nested_resources_registered':ready}


@dataclass(frozen=True)
class ReviewedLabResearch:
    controller:object
    loop:object
    service:object
    cancellation:OwnedReviewedLabScope
    runner:ReviewedLabExperimentRunner


def create_reviewed_lab_research(root,*,planning_scope,transport,recipe,cancellation_scope,execution_policy=None):
    """Application-owned injection into existing create_app(research_service=...).

    HTTP and AI output cannot register scripts or turn execution on. The caller
    first constructs the real cancellable planner executor on this scope. A
    registered fixed recipe can train/evaluate; novel source generation remains
    the existing isolated candidate pipeline and is not authorized by this path.
    """
    from .planning import CodexPlanningProvider,PlanningScope
    from .codex_transport import CodexCliTransport
    from .model_port import ExecutionPolicy
    from .research import ResearchController
    from .research_runtime import ResearchLoop
    from .research_service import ResearchService
    policy=execution_policy or ExecutionPolicy()
    if (type(policy) is not ExecutionPolicy or type(planning_scope) is not PlanningScope
            or any(type(getattr(policy,k)) is not bool for k in ('research_enabled','inference_enabled','lab_enabled'))
            or type(transport) is not CodexCliTransport or type(cancellation_scope) is not OwnedReviewedLabScope
            or cancellation_scope.explicit_fixture or type(recipe) is not ReviewedLabRecipe
            or any(getattr(planning_scope,k)!=getattr(recipe,k) for k in
                   ('implementation_fingerprint','data_fingerprint','evaluation_contract_fingerprint'))
            or getattr(transport._executor,'cancellation_scope',None) is not cancellation_scope):
        raise ValueError('reviewed_lab_application_registration_invalid')
    if planning_scope.transport_fingerprint!=transport.fingerprint:raise ValueError('reviewed_lab_planning_transport_changed')
    enabled=policy.research_enabled and policy.lab_enabled
    root=_plain(root)
    planner=CodexPlanningProvider(root/'planning',planning_scope,transport,execution_enabled=enabled)
    runner=ReviewedLabExperimentRunner(root/'lab-stages',recipe,cancellation_scope=cancellation_scope,execution_enabled=enabled)
    controller=ResearchController(root/'controller',execution_enabled=enabled,planner=planner,runner=runner)
    cancellation_scope.bind_controller(controller)
    loop=ResearchLoop(controller,execution_enabled=enabled)
    service=ResearchService(controller,loop,cancellation=cancellation_scope,readiness=runner.readiness,max_cycles=1,join_timeout_seconds=30)
    return ReviewedLabResearch(controller=controller,loop=loop,service=service,cancellation=cancellation_scope,runner=runner)
