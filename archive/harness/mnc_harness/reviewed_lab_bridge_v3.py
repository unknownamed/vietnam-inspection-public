"""Version 3 same-run audited transaction TRAIN -> full DEV research adapter.

Forked from frozen V2 SHA50d270e043334ca8139f29d11f25baec783c54cdb9aa69f3189abfdcf3e51791.
The previous bridge, wrapper and all TRAIN/DEV sources remain unchanged.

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
TRAIN=PROJECT/'tools/run-lab-dfine-train-v5.py'
TRAIN_SHA='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
TRAIN_EXECUTOR=PROJECT/'tools/run-lab-dfine-train-audited.py'
TRAIN_EXECUTOR_SHA='e4adce22e8fa4f65962bddee3a5fb6e7e0d2567c364ea56884511664a670aa57'
AUDITOR=PROJECT/'mnc_harness/dfine_audit_reader.py'
AUDITOR_SHA='dd1ad0fc701be932ba60a8ea27c2c5e059602928d48cbd8f757b8cd9469a524a'
AUDIT_PROFILE=PROJECT/'configs/dfine-training-audited-v1.json'
AUDIT_PROFILE_SHA='36d85ceaa89ce003096063ff3421855443e890304387f692a9f08cf91e354632'
TRAIN_ARGUMENTS=['--execute','--continue-until-complete','--audit-reader-profile-sha256',AUDIT_PROFILE_SHA]
DEV=PROJECT/'tools/run-lab-dfine-dev-v3.py'
DEV_SHA='50a6f55cb6ca9d4e5da3ee4b8ce13b19b86acbba2ec2339a9e5aa25ea0fa9ac4'
WRAPPER=PROJECT/'tools/run-reviewed-lab-stage-v3.py'
WRAPPER_SHA='ef721172465c127691222cfcc385d3ced2293d95a31b6c64cb1febd1d54d548a'
LOCAL_PYTHON=PROJECT/'.venv/Scripts/python.exe'
LOCAL_PYTHON_SHA='82264b3fe4248d1ff3564a0296cbb4a266ef968799bd85902ab5eaaf3e17eb62'
_SHA=re.compile(r'[0-9a-f]{64}\Z')
COMMON_COHORT_SHA='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
SCORER_SHA='c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'
TRAIN_RUN_ID='00000000-0000-4000-8000-9b15371571e9'
TRAIN_IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
ORIGINAL_FAILURE_SHA='577cd779e12555557a7d8a598a5a3fd2ab4b1bb7d7aed7423dfe57608224cdf3'


def canonical(value):return _canonical(value).encode('utf-8')
def digest(raw):return hashlib.sha256(raw).hexdigest()


def registered_fingerprints():
    return {'implementation_fingerprint':digest(canonical({'train':TRAIN_SHA,'audited_train':TRAIN_EXECUTOR_SHA,'auditor':AUDITOR_SHA,'audit_profile':AUDIT_PROFILE_SHA,'dev':DEV_SHA,'wrapper':WRAPPER_SHA,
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
    def pairs(values):
        result={}
        for key,value in values:
            if key in result:raise ValueError('reviewed_lab_duplicate_document_key')
            result[key]=value
        return result
    return json.loads(bytes_at(path,expected=expected),object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite')))


def frozen_module(path,sha,name):
    if type(sha) is not str or not _SHA.fullmatch(sha):raise ValueError('reviewed_lab_profile_not_registered')
    raw=bytes_at(path,2*1024**2,sha);module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(raw,str(path),'exec'),module.__dict__);return module


def registered_audit_profile():
    """Read only the exact application-owned audit profile and verified code."""
    auditor=frozen_module(AUDITOR,AUDITOR_SHA,'_reviewed_lab_registered_audit_reader')
    value=auditor.validate_profile(PROJECT,AUDIT_PROFILE,AUDIT_PROFILE_SHA)
    if value['wrapper']['sha256']!=TRAIN_EXECUTOR_SHA or value['core']['sha256']!=TRAIN_SHA:
        raise ValueError('reviewed_lab_audited_training_profile_changed')
    return auditor,auditor.report_profile(value,AUDIT_PROFILE,AUDIT_PROFILE_SHA)


def validate_training_auditor_profile(report,*,require=False):
    """Additional metadata authority; no replacement of TRAIN/DEV validators.

    Old failed rows keep their original source profile. Every qualified new
    TRAIN report must carry this profile and retain its exact source snapshots.
    The same function can guard the frozen named DEV training-evidence seam.
    """
    pins=report.get('source_pins') or {};marker=report.get('audit_reader_profile')
    registered={str(TRAIN_EXECUTOR):TRAIN_EXECUTOR_SHA,str(AUDITOR):AUDITOR_SHA,str(AUDIT_PROFILE):AUDIT_PROFILE_SHA}
    if marker is None:
        if require or any(key in pins for key in registered):
            raise ValueError('reviewed_lab_audited_training_profile_required')
        return False
    auditor,expected=registered_audit_profile();auditor.validate_report_profile(report,expected)
    if type(pins) is not dict or any(pins.get(key)!=value for key,value in registered.items()):
        raise ValueError('reviewed_lab_audited_training_sources_missing')
    from uuid import UUID
    job=report.get('job_id')
    if type(job) is not str or str(UUID(job))!=job:
        raise ValueError('reviewed_lab_audited_training_job_invalid')
    folder=_plain(PROJECT/'qa-output/dfine-lab-training-v3'/(job+'-source'))
    if report.get('local_source_snapshot')!=str(folder):
        raise ValueError('reviewed_lab_audited_training_snapshot_root_changed')
    copies=report.get('local_source_snapshot_files') or {}
    for original,pin in registered.items():
        copied=_plain(copies.get(original,''))
        if copied.parent!=folder:
            raise ValueError('reviewed_lab_audited_training_snapshot_missing')
        bytes_at(copied,2*1024**2,pin)
    return True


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
        if stage=='train':registered_audit_profile()
        if self.python_executable!=LOCAL_PYTHON or self.python_sha256!=LOCAL_PYTHON_SHA:
            raise ValueError('reviewed_lab_registered_interpreter_required')
        bytes_at(self.python_executable,8*1024**2,self.python_sha256)
        parent,parent_sha,args=(TRAIN_EXECUTOR,TRAIN_EXECUTOR_SHA,list(TRAIN_ARGUMENTS)) if stage=='train' else (DEV,DEV_SHA,['--execute'])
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
        registered_audit_profile()
        original=self.dev.training_evidence
        def audited_training_evidence(train,report,guard):
            validate_training_auditor_profile(report,require=True)
            return original(train,report,guard)
        self.dev.training_evidence=audited_training_evidence
        return self

    def _training_ledger(self):
        if self.train is None:self.load()
        context=self.train.parent_evidence();identity=self.train.training_identity(context['fit_evidence'])
        path=self.train.QA/'runs'/identity/'run.json';raw=bytes_at(path,4*1024**2);value=document(path,digest(raw))
        if (identity!=TRAIN_IDENTITY or value.get('identity_sha256')!=identity or value.get('training_run_id')!=TRAIN_RUN_ID
                or type(value.get('attempts')) is not list or not 1<=len(value['attempts'])<=512):
            raise ValueError('reviewed_lab_same_training_lineage_required')
        old=value['attempts'][0];original=context['recovery']['original_report']
        if (old.get('report_sha256')!=ORIGINAL_FAILURE_SHA or old.get('job_id')!=self.train.RECOVERY_ORIGINAL_JOB
                or old.get('cleanup_verified') is not None or old.get('state')!='not_verified'
                or any(old.get(k)!=original.get(k) for k in
                       ('job_id','chunk_index','state','cleanup_verified','elapsed_wall_seconds','started_at','ended_at','stop_reason'))):
            raise ValueError('reviewed_lab_original_failure_or_cost_changed')
        records=[]
        for row in value['attempts']:
            job=row.get('job_id')
            from uuid import UUID
            if type(job) is not str or str(UUID(job))!=job:raise ValueError('reviewed_lab_training_job_invalid')
            report_path=self.train.QA/(job+'.json');report=document(report_path,row['report_sha256'])
            if (report.get('training_run_id')!=TRAIN_RUN_ID or any(row.get(k)!=report.get(k) for k in
                    ('job_id','chunk_index','state','cleanup_verified','elapsed_wall_seconds'))):
                raise ValueError('reviewed_lab_training_attempt_changed')
            if job!=self.train.RECOVERY_ORIGINAL_JOB and report.get('source_pins',{}).get(str(TRAIN))!=TRAIN_SHA:
                raise ValueError('reviewed_lab_actual_training_source_required')
            if job!=self.train.RECOVERY_ORIGINAL_JOB:
                validate_training_auditor_profile(report,require=report.get('state') in
                    ('training_chunk_paused_and_cleanup_verified','training_chunk_complete_and_cleanup_verified'))
            seconds=report.get('elapsed_wall_seconds')
            if seconds is not None and (type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds<0):
                raise ValueError('reviewed_lab_training_cost_invalid')
            records.append({'job_id':job,'path':str(report_path),'sha256':row['report_sha256'],
                'state':report['state'],'elapsed_wall_seconds':seconds,'cleanup_verified':report.get('cleanup_verified')})
        return context,path,value,raw,records

    def observe_training(self):
        """Read-only local evidence. Active external resources are never adopted."""
        context,path,value,raw,records=self._training_ledger()
        active=value.get('active_job_id');protected=value.get('active_protected_job_id')
        known=[r['elapsed_wall_seconds'] for r in records if r['elapsed_wall_seconds'] is not None]
        unknown=[r['job_id'] for r in records if r['elapsed_wall_seconds'] is None]
        durable=value['attempts'][-1].get('durable_updates')
        return {'schema_version':1,'stage':'train','training_run_id':TRAIN_RUN_ID,'identity':TRAIN_IDENTITY,
            'state':value['state'],'active_training_job_id':active,'active_protected_job_id':protected,
            'external_controller_active':active is not None or protected is not None or value['state']=='active',
            'cleanup_verified':None if active is not None or protected is not None else records[-1]['cleanup_verified'],
            'last_recorded_durable_updates':durable,'original_failed_attempt_preserved':True,
            'migration':{'report_sha256':context['recovery']['cpu_original_sha256'],
                'updates':context['recovery']['durable_checkpoint']['updates'],
                'committed_exposures':context['recovery']['durable_checkpoint']['committed_exposures']},
            'attempts':records,'ledger':{'path':str(path),'sha256':digest(raw)},
            'costs':{'training_attempt_known_wall_seconds_subtotal':sum(known),
                'unknown_training_wall_cost_records':unknown,'training_attempt_total_wall_seconds':None if unknown else sum(known),
                'migration_wall_seconds':context['recovery']['report'].get('elapsed_wall_seconds'),
                'resource_workflows':value.get('resource_yield_workflows',{}),
                'resource_workflow_subtotals_include_original_gpu_yield':True,'gpu_seconds':None,
                'active_training_wall_seconds':None,'active_training_time_record_pending':active is not None},
            'stage_contract':{'train_parent_sha256':TRAIN_SHA,'train_guard_sha256':self.train.GUARD_SHA,
                'dev_parent_sha256':DEV_SHA,'dev_guard_sha256':self.dev.GUARD_SHA,
                'audited_train_parent_sha256':TRAIN_EXECUTOR_SHA,'audit_reader_profile_sha256':AUDIT_PROFILE_SHA,
                'checkpoint_protocol':'immutable_generation_commit_pointer_v1','development_role':'exposed_development',
                'dev_samples_required':175,'clean_common_samples_required':157,'common_region_cap':5},
            'planner_usage':{'status':'not_invoked_by_observation','consumed_tokens':None,'cost':None},
            'advisory_status_only':True,'checkpoint_payload_bytes_reverified':False,
            'training_completed':False,'performance_targets_achieved':False,'factory_qualified':False,
            'autonomy_scope':'registered_same_run_train_then_fixed_DEV',
            'novel_candidate_generation_connected':False,'post_DEV_autonomous_improvement_connected':False,'metrics':None}

    def execution_gate(self):
        observed=self.observe_training()
        if observed['external_controller_active']:
            return {'ready':False,'reason':'reviewed_lab_external_training_or_cpu_active','observation':observed}
        if observed['state'] not in ('blocked','paused','complete'):
            return {'ready':False,'reason':'reviewed_lab_unrecognized_training_state','observation':observed}
        if observed['state']=='blocked':
            last=observed['attempts'][-1]
            if last['job_id']!=self.train.RECOVERY_ORIGINAL_JOB:
                report=document(last['path'],last['sha256'])
                core,module,contract,cpu=self.train.yield_modules()
                contract.prior_report(report,guard=cpu,registration=self.train.yield_registration())
        elif observed['state'] in ('paused','complete'):
            last=observed['attempts'][-1];report=document(last['path'],last['sha256'])
            context=self.train.parent_evidence();guard=self.train.guard_module()
            spec=self.train.reconstruct_spec(report['spec'],guard)
            state,durable,reason=self.train.classify_chunk(report,spec,context['fit_evidence'])
            expected='training_chunk_complete_and_cleanup_verified' if observed['state']=='complete' else 'training_chunk_paused_and_cleanup_verified'
            if state!=expected or durable is None:raise ValueError('reviewed_lab_training_predecessor_not_qualified')
        # The fixed TRAIN parent performs its full migration/claim/source
        # admission. An arbitrary new run or failed source is never selected.
        return {'ready':True,'reason':'ready','observation':observed}

    def _workflow_cleanup(self,ledger):
        """Revalidate every retained CPU resource receipt, not only GPU rows."""
        workflows=ledger.get('resource_yield_workflows') or {}
        if type(workflows) is not dict or len(workflows)>512:raise ValueError('reviewed_lab_resource_workflow_invalid')
        if not workflows:return []
        core,module,contract,cpu=self.train.yield_modules();registration=self.train.yield_registration();reports=[]
        folder=_plain(self.train.QA/'runs'/TRAIN_IDENTITY/'resource-yield'/'evidence')
        for status in workflows.values():
            if type(status) is not dict or status.get('active_protected_job_id') is not None:
                raise ValueError('reviewed_lab_reserved_cpu_identity_cleanup_unknown')
            rows=status.get('protected_attempts')
            if type(rows) is not list or len(rows)>512:raise ValueError('reviewed_lab_resource_workflow_invalid')
            for pin in rows:
                if (type(pin) is not dict or set(pin)!={'path','sha256'} or not _SHA.fullmatch(pin.get('sha256',''))
                        or _plain(pin['path'])!=folder/(pin['sha256']+'.json')):
                    raise ValueError('reviewed_lab_cpu_receipt_outside_owned_workflow')
                report=document(pin['path'],pin['sha256'])
                kwargs={'guard':cpu,'source_registration':registration,'expected_helper_sha256':self.train.YIELD_HELPER_SHA,
                    'expected_contract_sha256':self.train.YIELD_CONTRACT_SHA,'expected_parent_sha256':self.train.YIELD_PARENT_SHA}
                try:contract.validate_cpu_report(report,**kwargs)
                except ValueError:contract.cpu_resource_yield(report,**kwargs)
                reports.append({'job_id':report['job_id'],'path':pin['path'],'sha256':pin['sha256'],
                    'elapsed_wall_seconds':report.get('elapsed_wall_seconds'),'cleanup_verified':True,'stage':'protected_resource_verification'})
        return list({record['sha256']:record for record in reports}.values())

    def snapshot(self,stage):
        if stage=='train':
            context,path,value,raw,records=self._training_ledger();identity=value['identity_sha256']
            if value.get('active_job_id') is not None or value.get('active_protected_job_id') is not None:
                raise ValueError('reviewed_lab_existing_training_parent_active')
            return {'stage':stage,'identity':identity,'ledger_path':str(path),'before_job_ids':[r['job_id'] for r in value['attempts']],
                    'prior_costs':[(r['job_id'],r.get('elapsed_wall_seconds')) for r in value['attempts']],
                    'prior_record_pins':[{k:r[k] for k in ('job_id','sha256')} for r in records],
                    'already_complete':value.get('state')=='complete'}
        context=self.dev.parent_evidence();identity=self.dev.evaluation_identity(context)
        path=self.dev.QA/'runs'/identity/'run.json';value=document(path) if path.exists() else {'batches':[]}
        if value.get('state') not in (None,'new','complete'):raise ValueError('reviewed_lab_prior_dev_attempt_requires_reconciliation')
        return {'stage':stage,'identity':identity,'ledger_path':str(path),'before_job_ids':[r['job_id'] for r in value['batches']],
                'already_complete':value.get('state')=='complete'}

    def collect(self,stage,before,*,require_complete):
        ledger_path=Path(before['ledger_path']);ledger=document(ledger_path)
        if stage=='train':
            context,checked_path,checked,checked_raw,records=self._training_ledger()
            if checked_path!=ledger_path or checked!=ledger:raise ValueError('reviewed_lab_training_ledger_changed_during_capture')
            guard=self.train.guard_module();rows=ledger['attempts'];new=[]
            if ledger.get('active_job_id') is not None or ledger.get('active_protected_job_id') is not None:
                # A reservation may precede ledger.finish and therefore have
                # no completed row. Local Job exit never proves its retirement.
                raise ValueError('reviewed_lab_reserved_training_identity_cleanup_unknown')
            if ([r['job_id'] for r in rows[:len(before['before_job_ids'])]]!=before['before_job_ids']
                    or [(r['job_id'],r.get('elapsed_wall_seconds')) for r in rows[:len(before['before_job_ids'])]]!=before['prior_costs']):
                raise ValueError('reviewed_lab_original_attempt_or_cost_removed')
            prior_pins=before.get('prior_record_pins')
            if prior_pins is not None and prior_pins!=[{'job_id':r['job_id'],'sha256':r['report_sha256']} for r in rows[:len(prior_pins)]]:
                raise ValueError('reviewed_lab_prior_raw_report_replaced')
            cpu_reports=self._workflow_cleanup(ledger)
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
                if (self.train.cuda.evaluate_cleanup(report.get('post_exit_audit') or {},spec).get('cleanup_verified') is not True
                        or report.get('ssh_connection_closed') is not True):raise ValueError('reviewed_lab_actual_training_cleanup_required')
                if complete:
                    # Reconstruct the published original trained report through
                    # the DEV parent's strict source/runtime/checkpoint verifier.
                    trained=self.dev.parent_evidence()['trained']
                    complete=trained['checkpoint']['sha256']==durable['sha256'] and trained['report']['job_id']==report['job_id']
            if require_complete and not complete:raise ValueError('reviewed_lab_training_not_complete')
            return {'complete':complete,'cleanup_verified':True,'reports':new,'ledger':{'path':str(ledger_path),'sha256':digest(bytes_at(ledger_path))},
                    'protected_cpu_reports':cpu_reports,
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
                'train_sha256':TRAIN_SHA,'audited_train_sha256':TRAIN_EXECUTOR_SHA,'auditor_sha256':AUDITOR_SHA,'audit_profile_sha256':AUDIT_PROFILE_SHA,'dev_sha256':DEV_SHA,'wrapper_sha256':WRAPPER_SHA,
                'implementation_sha256':{name:digest(bytes_at(PROJECT/'mnc_harness'/name,2*1024**2)) for name in
                    ('reviewed_lab_bridge_v3.py','process_runner.py','research_cancellation.py','research.py','research_service.py','research_runtime.py')},
                'python_executable':str(getattr(self.executor,'python_executable',None)),
                'python_sha256':getattr(self.executor,'python_sha256',None),
                'executor_type':type(self.executor).__module__+'.'+type(self.executor).__name__,
                'verifier_type':type(self.verifier).__module__+'.'+type(self.verifier).__name__}

    def readiness(self):
        try:
            registered=all(type(v) is str and _SHA.fullmatch(v) for v in (TRAIN_SHA,DEV_SHA,WRAPPER_SHA))
            source_ok=registered and all(digest(bytes_at(p,2*1024**2))==s for p,s in ((TRAIN,TRAIN_SHA),(TRAIN_EXECUTOR,TRAIN_EXECUTOR_SHA),(AUDITOR,AUDITOR_SHA),(AUDIT_PROFILE,AUDIT_PROFILE_SHA),(DEV,DEV_SHA),(WRAPPER,WRAPPER_SHA)))
            registration_ok=all(getattr(self.recipe,k)==v for k,v in registered_fingerprints().items())
            configuration_ok=digest(canonical(self.cancellation_configuration()))==self.fingerprint
            python_ok=(type(self.executor) is OwnedLabStageExecutor and self.executor.python_executable==LOCAL_PYTHON and self.executor.python_sha256==LOCAL_PYTHON_SHA
                and digest(bytes_at(LOCAL_PYTHON,8*1024**2))==LOCAL_PYTHON_SHA)
            ready=self.execution_enabled and source_ok and registration_ok and configuration_ok and python_ok and os.name=='nt' and type(self.executor) is OwnedLabStageExecutor and type(self.verifier) is DfineReceiptVerifier
            gate=self.verifier.load().execution_gate() if ready else None
            if gate is not None:ready=gate['ready'] is True
        except (OSError,ValueError,KeyError,TypeError):ready=False;gate=None
        return {'ready':bool(ready),'reason':'ready' if ready else gate['reason'] if gate is not None else 'reviewed_lab_registration_or_execution_closed',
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
                'planner_usage':{'status':'not_invoked_by_runner','consumed_tokens':None,'cost':None},
                'vision_job_wall_seconds':None,'vision_gpu_seconds':None,'self_improvement_claimed':False}
        before=stage=proof=None;failure=None;cleanup=None
        try:
            observation=getattr(self.verifier,'observe_training',None)
            if callable(observation):result['preserved_training_lineage_before']=observation()
            for stage in ('train','dev'):
                lease.raise_if_cancelled();before=self.verifier.snapshot(stage)
                owned=folder/(stage+'-parents');owned.mkdir()
                stage_folder=owned/str(uuid4());stage_folder.mkdir()
                if before.get('already_complete') is True:
                    proof={'execution_attempted':False,'retained_completed_stage_reused':True,
                        'exit_code':0,'local_cleanup_verified':True,'local_elapsed_wall_seconds':None}
                else:proof=self.executor.run(stage,stage_folder,router)
                router.clear()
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
        if type(planner) is RegisteredContinuationPlanner:
            return (not self.explicit_fixture and executor is planner and planner.cancellation_scope is self
                and planner.execution_enabled is self.controller.execution_enabled and planner.recipe==runner.recipe
                and type(runner) is ReviewedLabExperimentRunner and self._adapters.get('runtime') is runner
                and runner.cancellation_scope is self and runner.readiness()['ready'] is True)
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


from .research import ResearchController


class ReviewedLabController(ResearchController):
    """Existing API/controller contract with an advisory retained-evidence view."""
    def __init__(self,*args,lab_observer=None,**kwargs):
        self.lab_observer=lab_observer or DfineReceiptVerifier()
        super().__init__(*args,**kwargs)

    def status(self):
        result=super().status()
        try:
            observed=self.lab_observer.observe_training()
            with self._db() as db:
                rows=db.execute("SELECT consumed_tokens,usage_status FROM usage_ledger WHERE phase='planning'").fetchall()
            known=bool(rows) and all(row['usage_status']=='reported' and type(row['consumed_tokens']) is int for row in rows)
            fixed=type(self.planner) is RegisteredContinuationPlanner
            observed['planner_usage']={'status':'not_applicable_fixed_continuation' if fixed else 'reported' if known else 'unknown' if rows else 'not_invoked',
                'consumed_tokens':sum(row['consumed_tokens'] for row in rows) if known and not fixed else None,'cost':None}
            if fixed:observed['deterministic_dispatch_usage']={'status':'no_token_meter_applicable',
                'controller_compatibility_tokens':0,'model_called':False,'recipe_fingerprint':self.planner.fingerprint}
            result['reviewed_lab_pipeline']=observed
        except (ValueError,OSError,KeyError,TypeError,ImportError):
            result['reviewed_lab_pipeline']={'state':'retained_evidence_unavailable','advisory_status_only':True,
                'cleanup_verified':None,'training_completed':False,'metrics':None,
                'planner_usage':{'status':'not_invoked_by_observation','consumed_tokens':None,'cost':None}}
        return result


def create_reviewed_lab_status_controller(root):
    """Read-only lab projection for create_app(research_controller=...), no worker."""
    return ReviewedLabController(_plain(root),execution_enabled=False)


def registered_continuation_recipe():
    """Server-owned fixed intent; neither HTTP nor a model supplies commands."""
    method=digest(canonical({'worker_sha256':'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e',
        'training_run_id':TRAIN_RUN_ID,'checkpoint_protocol':'immutable_generation_commit_pointer_v1',
        'stages':['qualified_same_run_train','fixed_full_DEV175_then_common157_top5'],
        'threshold_tuning':False,'new_candidate_code':False}))
    return ReviewedLabRecipe(method_fingerprint=method,**registered_fingerprints(),
        review_ref='repository:reviewed_lab_bridge_v3:fixed-retained-run-continuation')


class RegisteredContinuationPlanner:
    """Pure predeclared intent dispatcher. It never invokes an AI/CLI/transport."""
    cancellation_role='planner'
    cancellation_mechanism='pure_registered_intent_no_external_resources'

    def __init__(self,recipe,*,cancellation_scope,execution_enabled=False):
        if type(recipe) is not ReviewedLabRecipe or type(execution_enabled) is not bool:
            raise ValueError('reviewed_lab_continuation_registration_invalid')
        self.recipe=recipe;self.execution_enabled=execution_enabled;self.cancellation_scope=cancellation_scope
        self.fingerprint=digest(canonical(self.cancellation_configuration()));cancellation_scope.register_adapter('planner',self)

    def cancellation_configuration(self):
        return {'recipe':asdict(self.recipe),'execution_enabled':self.execution_enabled,
            'implementation_sha256':digest(bytes_at(__file__,2*1024**2)),
            'model_or_transport_connected':False,'usage_status':'no_token_meter_applicable'}

    def __call__(self,context):
        if not self.execution_enabled:raise ExecutionPaused('reviewed_lab_continuation_paused')
        if digest(canonical(self.cancellation_configuration()))!=self.fingerprint:
            raise ProviderFailure('reviewed_lab_continuation_registration_changed',consumed_tokens=0,cleanup_verified=True)
        return CandidatePlan(name='D-FINE fixed TRAIN and DEV continuation',
            hypothesis='Continue the registered run; measure the fixed exposed DEV cohort without threshold changes.',
            evidence=('registered-fixed-recipe-no-model-invocation',ORIGINAL_FAILURE_SHA),new_inputs=(TRAIN_RUN_ID,),
            **{k:getattr(self.recipe,k) for k in ('method_fingerprint','implementation_fingerprint','data_fingerprint','evaluation_contract_fingerprint')},
            consumed_tokens=0)


def create_reviewed_lab_continuation(root,*,execution_policy=None,cancellation_scope=None):
    """Connect existing API lifecycle to fixed parents without any AI provider.

    Construction is inert. A foreign active TRAIN/CPU owner blocks readiness;
    the bridge never adopts its lease or sends cancellation to that process.
    """
    from .model_port import ExecutionPolicy
    from .research_runtime import ResearchLoop
    from .research_service import ResearchService
    policy=execution_policy or ExecutionPolicy();scope=cancellation_scope or OwnedReviewedLabScope(_plain(root)/'cancellation')
    if (type(policy) is not ExecutionPolicy or any(type(getattr(policy,k)) is not bool for k in
            ('research_enabled','inference_enabled','lab_enabled')) or type(scope) is not OwnedReviewedLabScope or scope.explicit_fixture):
        raise ValueError('reviewed_lab_trusted_continuation_configuration_required')
    root=_plain(root);enabled=policy.research_enabled and policy.lab_enabled;recipe=registered_continuation_recipe()
    planner=RegisteredContinuationPlanner(recipe,cancellation_scope=scope,execution_enabled=enabled)
    runner=ReviewedLabExperimentRunner(root/'lab-stages',recipe,cancellation_scope=scope,execution_enabled=enabled)
    controller=ReviewedLabController(root/'controller',execution_enabled=enabled,planner=planner,runner=runner,lab_observer=runner.verifier)
    scope.bind_controller(controller);loop=ResearchLoop(controller,execution_enabled=enabled)
    service=ResearchService(controller,loop,cancellation=scope,readiness=runner.readiness,max_cycles=1,join_timeout_seconds=30)
    return ReviewedLabResearch(controller=controller,loop=loop,service=service,cancellation=scope,runner=runner)


def create_reviewed_lab_development_app(root,*,research=None,execution_policy=None):
    """Explicit application factory; the default shows evidence with no worker."""
    from .api import create_app
    from .model_port import ExecutionPolicy
    policy=execution_policy or ExecutionPolicy();root=_plain(root)
    if research is None:
        if policy.research_enabled or policy.lab_enabled:raise ValueError('reviewed_lab_trusted_service_injection_required')
        return create_app(root/'product',execution_policy=policy,research_controller=create_reviewed_lab_status_controller(root/'research'))
    if type(research) is not ReviewedLabResearch:raise ValueError('reviewed_lab_exact_service_bundle_required')
    return create_app(root/'product',execution_policy=policy,research_service=research.service)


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
    controller=ReviewedLabController(root/'controller',execution_enabled=enabled,planner=planner,runner=runner,
        lab_observer=runner.verifier)
    cancellation_scope.bind_controller(controller)
    loop=ResearchLoop(controller,execution_enabled=enabled)
    service=ResearchService(controller,loop,cancellation=cancellation_scope,readiness=runner.readiness,max_cycles=1,join_timeout_seconds=30)
    return ReviewedLabResearch(controller=controller,loop=loop,service=service,cancellation=cancellation_scope,runner=runner)
