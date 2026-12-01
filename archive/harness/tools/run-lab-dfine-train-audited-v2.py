"""Reviewed normal-deadline continuation and cooperative guardian profile.

Loads frozen core1462 and readerdd1 from exact bytes. The actual new guardian
physical artifact retains the V5 logical wire filename, with its real origin
and SHA recorded explicitly. Import/default CLI never starts any resource.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType
from uuid import UUID

PROJECT=Path(__file__).resolve().parent.parent
CONTINUATION=PROJECT/'mnc_harness/dfine_deadline_continuation.py'
CONTINUATION_SHA='d091d1fa85eefe11e9f502d8f91b214309e24cc69264cdcf9f400c3bb2dc8454'
DEFAULT_PROFILE=PROJECT/'configs/dfine-training-runtime-v6.json'


def module(path,pin,name):
    raw=Path(path).read_bytes()
    if type(pin) is not str or len(pin)!=64 or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError('dfine_deadline_continuation_reviewed_source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def prepare(profile_path,profile_sha256):
    """Validate local retained evidence only; no lock/reserve/credentials/SSH."""
    reviewed=module(CONTINUATION,CONTINUATION_SHA,'_reviewed_deadline_continuation')
    profile=reviewed.validate_profile(PROJECT,profile_path,profile_sha256)
    if profile['continuation']['sha256']!=CONTINUATION_SHA:
        raise ValueError('dfine_deadline_continuation_executed_source_changed')
    recovery=reviewed.recovery(PROJECT)
    auditor=reviewed.module(PROJECT,reviewed.AUDITOR,reviewed.AUDITOR_SHA,'_reviewed_deadline_old_reader')
    core=reviewed.module(PROJECT,reviewed.CORE,reviewed.CORE_SHA,'_reviewed_deadline_core_v5')
    core.load_fit_parent();core.POST_AUDIT=auditor.patch_post_audit(core.POST_AUDIT)
    exec(compile(auditor.patched_successor_function(auditor.read_pin(PROJECT/reviewed.CORE,reviewed.CORE_SHA)),str(PROJECT/reviewed.CORE),'exec'),core.__dict__)
    core.GUARD_SOURCE=PROJECT/reviewed.GUARD;core.GUARD_SHA=profile['guardian']['sha256']
    expected=reviewed.report_profile(profile,profile_path,profile_sha256)
    check=lambda:reviewed.validate_profile(PROJECT,profile_path,profile_sha256)
    guard=core.guard_module()
    if guard.NORMAL_DEADLINE_CPU_REPORT_SHA256!=reviewed.CPU_REPORT_SHA:
        raise ValueError('dfine_deadline_continuation_guard_proof_changed')

    def bind_resource_parent():
        # This is explicit trusted source-path configuration, not altered067
        # code or a source falsely attributed to the oldca1 physical file.
        workflow,coordinator,contract,cpu=core.yield_modules()
        c,parent,g=coordinator._sources()
        parent.TRAIN_GUARD=core.GUARD_SOURCE
        if (parent.digest(parent.TRAIN_GUARD.read_bytes())!=core.GUARD_SHA
                or parent.digest(parent.TRAIN_PARENT.read_bytes())!=reviewed.CORE_SHA):
            raise ValueError('dfine_deadline_continuation_resource_source_mapping_changed')
        return parent
    bind_resource_parent()

    owned=set();original_save=core.cuda.save_report
    def save_report(path,value):
        path=Path(path)
        if path.parent==core.QA and type(value) is dict and value.get('job_id') is not None and path.name==value['job_id']+'.json':
            job=value['job_id']
            if str(UUID(job))!=job:raise ValueError('dfine_deadline_continuation_owned_report_path_required')
            if job not in owned:
                if path.exists() or value.get('state')!='created_not_connected':
                    raise ValueError('dfine_deadline_continuation_historical_report_write_forbidden')
                check();owned.add(job)
            value['audit_reader_profile']=expected
        return original_save(path,value)
    core.cuda.save_report=save_report

    original_snapshot=core.retain_source_snapshot
    def retain(files,folder):
        check();extra=[Path(__file__),CONTINUATION,Path(profile_path),PROJECT/reviewed.BASE_GUARD,
            PROJECT/reviewed.AUDITOR,PROJECT/reviewed.CONTRACT,PROJECT/reviewed.HELPER,PROJECT/reviewed.CPU_PARENT,
            PROJECT/reviewed.META_PARENT,PROJECT/reviewed.META_REPORT,PROJECT/reviewed.HISTORY,recovery['report_path']]
        return original_snapshot([*files,*extra],folder)
    core.retain_source_snapshot=retain
    original_classify=core.classify_chunk
    def classify(report,spec,evidence):
        check()
        if reviewed.canonical(report.get('audit_reader_profile'))!=reviewed.canonical(expected):
            raise ValueError('dfine_deadline_continuation_report_profile_changed')
        return original_classify(report,spec,evidence)
    core.classify_chunk=classify

    def runtime_profile_documents(job):
        check();return reviewed.runtime_documents(PROJECT)
    def normal_deadline_predecessor(proof,job,evidence):
        check();return reviewed.predecessor(PROJECT,proof,job,evidence)
    def normal_deadline_provenance(proof):
        return {'kind':'normal_timeout_runtime_audit_incomplete','original_job_id':reviewed.ORIGINAL_JOB,
            'original_report_sha256':reviewed.ORIGINAL_SHA,'cpu_parent_report':proof['cpu_report_pin'],
            'cpu_recovery_receipt':proof['receipt_pin'],'resume_updates':378,'resume_committed_exposures':5988,
            'runtime_metadata_probe_sha256':reviewed.META_REPORT_SHA,'original_failed_runtime_audit_preserved':True,
            'resource_pressure_cause':False,'original_failure_and_cost_preserved':True,
            'protected_cpu_elapsed_wall_seconds':proof['report']['elapsed_wall_seconds']}
    core.runtime_profile_documents=runtime_profile_documents
    core.normal_deadline_predecessor=normal_deadline_predecessor
    core.normal_deadline_provenance=normal_deadline_provenance
    def unique_runtime_documents(recovery_uploads,runtime_uploads):
        result={}
        for name,raw in runtime_uploads.items():
            if name in recovery_uploads:
                if recovery_uploads[name]!=raw:raise ValueError('dfine_deadline_continuation_conflicting_owned_upload')
            else:result[name]=raw
        return result
    core.unique_runtime_documents=unique_runtime_documents
    exec(compile(reviewed.patch_run_chunk(reviewed.read_pin(PROJECT/reviewed.CORE,reviewed.CORE_SHA)),str(PROJECT/reviewed.CORE),'exec'),core.__dict__)
    original_run=core.run_chunk
    def run_chunk(*args,**kwargs):
        check();bind_resource_parent()
        if kwargs.get('audit_job') is not None:
            raise ValueError('dfine_deadline_continuation_historical_audit_forbidden')
        return original_run(*args,**kwargs)
    core.run_chunk=run_chunk

    original_approval=core.approval
    def approval(*args,**kwargs):
        check();value=original_approval(*args,**kwargs);prior=kwargs.get('prior')
        value['normal_deadline_origin_job_id']=None
        if prior is not None and prior.get('purpose')==reviewed.PURPOSE:
            value.update(training_mode=guard.NORMAL_DEADLINE_MODE,normal_deadline_origin_job_id=prior['original_job_id'])
        value['runtime_audit_profile']={'base_guard_sha256':reviewed.BASE_GUARD_SHA,'profile_guard_sha256':core.GUARD_SHA,
            'metadata_probe_parent_sha256':reviewed.META_PARENT_SHA,
            'metadata_probe_report':{'path':core.ROOT+'/'+value['job_id']+'/runtime-metadata-proof.json','sha256':reviewed.META_REPORT_SHA}}
        return value
    core.approval=approval

    original_ledger=core.RunLedger
    class ProfileLedger(original_ledger):
        def __enter__(self):
            check();super().__enter__();self.pending_deadline=None
            try:
                if self.value.get('active_job_id') is not None or self.value.get('active_protected_job_id') is not None:
                    raise ValueError('dfine_deadline_continuation_existing_resource_requires_owner_handoff')
                if self.value.get('normal_deadline_recoveries'):
                    reviewed.validate_history(PROJECT,self.value)
                    reviewed.existing_link(self.value,recovery,profile_sha256=profile_sha256,guardian_sha256=core.GUARD_SHA)
                else:
                    reviewed.validate_history(PROJECT,self.value,initial=True);reviewed.admit_ledger(self.value,recovery)
                    self.pending_deadline=recovery
                return self
            except BaseException:
                self.__exit__();raise
        def next_chunk(self):
            if self.pending_deadline is not None:
                proof=self.pending_deadline
                return proof['original_report']['chunk_index']+1,{'purpose':'verified_normal_deadline_pending',
                    'expected_binding':proof['durable_checkpoint']['binding'],'durable_checkpoint':proof['durable_checkpoint']}
            return super().next_chunk()
        def reserve(self,job,index):
            check()
            if self.pending_deadline is None:return super().reserve(job,index)
            proof=self.pending_deadline;reviewed.admit_ledger(self.value,proof)
            if str(UUID(job))!=job or index!=3 or any(row.get('job_id')==job for row in self.value['attempts']):
                raise ValueError('dfine_deadline_continuation_successor_reservation_invalid')
            link=reviewed.recovery_link(proof,job,profile_sha256,core.GUARD_SHA)
            self.value.setdefault('normal_deadline_recoveries',[]).append(link)
            self.value.update(active_job_id=job,state='active',reserved_chunk_index=index)
            self.save();self.pending_deadline=None
    core.RunLedger=ProfileLedger
    return core,reviewed,profile,recovery


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--continue-until-complete',action='store_true');parser.add_argument('--chunk-seconds',type=int,choices=(1800,3600),default=1800)
    parser.add_argument('--runtime-profile',type=Path,default=DEFAULT_PROFILE);parser.add_argument('--runtime-profile-sha256')
    args=parser.parse_args(argv)
    if not args.execute:
        print(json.dumps({'state':'not_executed','execution_attempted':False,'model_loaded':False,'gpu_used':False}));return 0
    try:core,reviewed,profile,recovery=prepare(args.runtime_profile,args.runtime_profile_sha256)
    except Exception as error:
        print(json.dumps({'state':'runtime_continuation_not_ready','error_type':type(error).__name__,
            'error_code':str(error) if isinstance(error,ValueError) and str(error).startswith('dfine_deadline_continuation_') else None,
            'execution_attempted':False}));return 2
    flags=['--execute','--chunk-seconds',str(args.chunk_seconds)]
    if args.continue_until_complete:flags.append('--continue-until-complete')
    return core.main(flags)


if __name__=='__main__':raise SystemExit(main())
