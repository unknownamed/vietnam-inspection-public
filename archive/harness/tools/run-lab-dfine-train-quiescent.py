"""Explicit aggregate/quiescent LAB TRAIN successor; default inert.

Preserves core1462, A5, every historical run/cost and all frozen sources.
The sole launcher authority is the same original RunLedger OS lock.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
CONTINUATION=PROJECT/'mnc_harness/dfine_shared_quiescent_continuation.py'
CONTINUATION_SHA=None
DEFAULT_PROFILE=PROJECT/'configs/dfine-training-shared-quiescent-v1.json'


def module(path,pin,name):
    raw=Path(path).read_bytes()
    if type(pin) is not str or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('dfine_quiescent_source_registration_pending')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value;exec(compile(raw,str(path),'exec'),value.__dict__);return value


def prepare(path,pin):
    """Source and actual proof replay only; no lock/reservation/credentials."""
    r=module(CONTINUATION,CONTINUATION_SHA,'_reviewed_shared_quiescent_continuation')
    profile=r.validate_profile(PROJECT,path,pin);prior=r.old(PROJECT);historical=prior.historical(PROJECT)
    core=r.module(PROJECT,r.CORE,r.CORE_SHA,'_quiescent_original_core1462')
    auditor=r.module(PROJECT,prior.AUDITOR,prior.AUDITOR_SHA,'_quiescent_original_metadata_reader')
    core.load_fit_parent();core.POST_AUDIT=auditor.patch_post_audit(core.POST_AUDIT)
    raw=r.read(PROJECT,r.CORE,r.CORE_SHA)
    exec(compile(auditor.patched_successor_function(raw),str(PROJECT/r.CORE),'exec'),core.__dict__)
    core.GUARD_SOURCE=PROJECT/r.GUARD;core.GUARD_SHA=r.GUARD_SHA;guard=core.guard_module()
    check=lambda:r.validate_profile(PROJECT,path,pin)
    expected={'profile_version':4,'profile':{'path':str(Path(path).absolute()),'sha256':pin},'core_sha256':r.CORE_SHA,
        'auditor_sha256':prior.AUDITOR_SHA,'continuation_sha256':profile['continuation']['sha256'],
        'wrapper_sha256':profile['wrapper']['sha256'],'guardian_sha256':r.GUARD_SHA,'guardian_physical_source':r.GUARD,
        'guardian_logical_remote_name':'lab_training_guard_v5.py','protocol_sha256':r.PROTOCOL_SHA,'frontend_sha256':r.FRONTEND_SHA,
        'cpu_protocol_report_sha256':r.CPU_REPORT_SHA,'gpu_warmup_report':profile['warmup_report'],
        'per_process_sm_observation_resolved':False,'gpu_sharing_observation_method':'selected_aggregate_cuda_drained_quiet_windows_v2',
        'normal_deadline_continuation_connected':True,'new_unqualified_stop_retry_connected':False}
    original_select=core.select_training_gpu
    def select(preflight,policy,evidence):
        # Native optional samples remain None. Fresh full aggregate inventory,
        # actual selected-device headroom and host limits are required now;
        # independent guardian admission and precompute quiet follow again.
        g=guard;now=preflight.get('observed_monotonic')
        def typed(v):return g.ResourceSnapshot(**{**v,'gpus':tuple(g.GpuState(**x) for x in v['gpus']),
            'gpu_processes':tuple(g.GpuProcess(**x) for x in v['gpu_processes'])})
        a,b=typed(preflight['baseline']),typed(preflight['current']);selected=evidence['gpu_uuid']
        r.require(selected==g.QUIESCENCE_GPU_UUID and type(now) in (int,float) and all(0<=now-v.observed_monotonic<=policy.max_snapshot_age_seconds
            and v.gpu_telemetry_complete is True for v in (a,b)),'fresh_aggregate_inventory_required')
        r.require({x.uuid for x in a.gpus}=={x.uuid for x in b.gpus},'gpu_inventory_changed')
        for snapshot in (a,b):
            gpu=next((x for x in snapshot.gpus if x.uuid==selected),None)
            r.require(gpu is not None and gpu.utilization_percent<=policy.max_initial_gpu_utilization_percent
                and gpu.free_mib>=policy.gpu_budget_mib+policy.gpu_context_reserve_mib+policy.gpu_free_reserve_mib
                and policy.gpu_budget_mib<=gpu.total_mib*policy.gpu_fraction,'fresh_selected_headroom_required')
        r.require(not g.pressure_reasons(a,b,policy,gpu_uuid=selected,now=now),'fresh_selected_or_host_pressure')
        return selected
    core.select_training_gpu=select
    core.verify_fresh_gpu_observation=lambda preflight,policy,selected:r.require(selected==guard.QUIESCENCE_GPU_UUID,'selected_device_changed')
    active_seconds=[1800]
    core.runtime_profile_documents=lambda job:r.profile_documents(PROJECT,profile,job,
        guard.shared_training_policy(shared_authorized_ref='user:2026-10-16-sharing-performance-development',max_runtime_seconds=active_seconds[0]))
    def unique(existing,extra):
        for name,value in extra.items():r.require(name not in existing or existing[name]==value,'conflicting_owned_upload')
        return {name:value for name,value in extra.items() if name not in existing}
    core.unique_runtime_documents=unique
    exec(compile(r.patch_run_chunk(raw),str(PROJECT/r.CORE),'exec'),core.__dict__)
    original_run=core.run_chunk
    def run_chunk(*args,**kw):
        check();r.require(kw.get('audit_job') is None,'historical_or_active_adoption_forbidden')
        active_seconds[0]=kw['seconds'];return original_run(*args,**kw)
    core.run_chunk=run_chunk
    original_approval=core.approval
    def approval(*args,**kw):
        check();value=original_approval(*args,**kw);previous=kw.get('prior');value['normal_deadline_origin_job_id']=None
        if previous is not None and previous.get('purpose')==r.PURPOSE:
            r.require(previous['gpu_admission_report']==previous['gpu_warmup_report']
                and previous.get('legacy_gpu_admission_field_contains')=='quiescent_warmup_proof_not_per_pid_resolution',
                'legacy_claim_warmup_alias_changed')
            value.update(training_mode=guard.SAFE_OBSERVATION_MODE,resource_yield_origin_job_id=previous['original_job_id'])
        value['runtime_audit_profile']={'base_guard_sha256':historical.BASE_GUARD_SHA,'profile_guard_sha256':core.GUARD_SHA,
            'metadata_probe_parent_sha256':historical.META_PARENT_SHA,'metadata_probe_report':{'path':core.ROOT+'/'+value['job_id']+'/runtime-metadata-proof.json',
                'sha256':historical.META_REPORT_SHA}}
        return value
    core.approval=approval
    original_predecessor=core.resource_yield_predecessor
    def predecessor(recovery,job,evidence,g):
        if recovery.get('receipt',{}).get('cause_kind')=='utilization_observation_unavailable':
            return r.predecessor(PROJECT,recovery,job,evidence,profile)
        return original_predecessor(recovery,job,evidence,g)
    core.resource_yield_predecessor=predecessor
    def continue_resource_yield(context,ledger,report):
        check()
        if report['job_id']==prior.ORIGINAL_JOB:
            r.require(core.canonical_bytes(report)==core.canonical_bytes(r.recovery(PROJECT)['original_report']),'original_safety_report_changed')
            ledger.attach_resource_yield(r.pending_recovery(PROJECT,str(uuid4()),profile));return True
        # The original fixed CPU recipe cannot reinterpret a cooperative or
        # unmeasured new stop. Preserve its raw row/cost and require diagnosis.
        return False
    core.continue_resource_yield=continue_resource_yield
    original_save=core.cuda.save_report;owned=set()
    def save_report(destination,value):
        destination=Path(destination)
        if destination.parent==core.QA and type(value) is dict and destination.name==value.get('job_id','')+'.json':
            job=value['job_id']
            if job not in owned:
                r.require(not destination.exists() and value.get('state')=='created_not_connected','historical_report_write_forbidden');owned.add(job)
            value['audit_reader_profile']=expected
        return original_save(destination,value)
    core.cuda.save_report=save_report
    original_classify=core.classify_chunk
    def classify(report,spec,evidence):
        check();r.require(r.canonical(report.get('audit_reader_profile'))==r.canonical(expected),'new_report_profile_changed')
        return original_classify(report,spec,evidence)
    core.classify_chunk=classify
    old_snapshot=core.retain_source_snapshot
    def retain(files,folder):
        check();extra=[Path(__file__),CONTINUATION,Path(path)]
        extra.extend(PROJECT/row['path'] for row in profile.values() if type(row) is dict and set(row)=={'path','sha256'})
        return old_snapshot([*files,*extra],folder)
    core.retain_source_snapshot=retain
    old_modules=core.yield_modules
    def yield_modules():
        result=old_modules();parent=result[1]._sources()[1];parent.TRAIN_GUARD=core.GUARD_SOURCE;return result
    core.yield_modules=yield_modules
    original_ledger=core.RunLedger
    class ProfileLedger(original_ledger):
        def __enter__(self):
            check();super().__enter__()
            try:
                r.require(self.value.get('active_job_id') is None and self.value.get('active_protected_job_id') is None,'existing_owned_job_requires_handoff')
                r.validate_history(PROJECT,self.value,profile);return self
            except BaseException:self.__exit__();raise
        def reserve(self,job,index):
            check();r.validate_history(PROJECT,self.value,profile)
            if getattr(self,'pending_yield',None) is not None:
                r.require(not self.value.get('shared_quiescence_proof_costs'),'auxiliary_cost_duplicate')
                self.value['shared_quiescence_proof_costs']=r.auxiliary_costs(PROJECT,profile)
            return super().reserve(job,index)
    core.RunLedger=ProfileLedger
    return core,r,profile


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--continue-until-complete',action='store_true')
    p.add_argument('--chunk-seconds',type=int,choices=(1800,3600),default=1800);p.add_argument('--runtime-profile',type=Path,default=DEFAULT_PROFILE)
    p.add_argument('--runtime-profile-sha256');args=p.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','execution_attempted':False,'model_loaded':False,'gpu_used':False}));return 0
    try:core,_,_=prepare(args.runtime_profile,args.runtime_profile_sha256)
    except Exception as error:
        print(json.dumps({'state':'quiescent_training_profile_not_ready','error_type':type(error).__name__,
            'error_code':str(error) if isinstance(error,ValueError) and str(error).startswith('dfine_quiescent_') else None,'execution_attempted':False}));return 2
    flags=['--execute','--chunk-seconds',str(args.chunk_seconds)]
    if args.continue_until_complete:flags.append('--continue-until-complete')
    return core.main(flags)


if __name__=='__main__':raise SystemExit(main())
