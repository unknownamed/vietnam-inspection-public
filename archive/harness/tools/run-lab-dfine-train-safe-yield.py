"""Reviewed same-run safety-observation recovery. Default invocation is inert.

Core1462, readerdd1 and all historical reports remain immutable. A new guardian
artifact adds only safe-yield admission/claim provenance. Runtime, model math,
resource caps and cleanup stay identical to4b26. No CPU/GPU proof is inferred.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType
from uuid import UUID

PROJECT=Path(__file__).resolve().parent.parent
CONTINUATION=PROJECT/'mnc_harness/dfine_safe_yield_continuation.py'
CONTINUATION_SHA='b76a397037829e8ff20e806f4174c243d92c444621afb598e38dc7e10338b3d2'
DEFAULT_PROFILE=PROJECT/'configs/dfine-training-safe-yield-v1.json'


def module(path,pin,name):
    raw=Path(path).read_bytes()
    if type(pin) is not str or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError('dfine_safe_yield_reviewed_source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def prepare(profile_path,profile_sha256):
    """Read-only source/provenance admission; no reservation/lock/credentials."""
    reviewed=module(CONTINUATION,CONTINUATION_SHA,'_reviewed_safe_yield_continuation')
    profile=reviewed.validate_profile(PROJECT,profile_path,profile_sha256)
    if profile['continuation']['sha256']!=CONTINUATION_SHA:raise ValueError('dfine_safe_yield_executed_source_changed')
    historical=reviewed.historical(PROJECT)
    auditor=reviewed.module(PROJECT,reviewed.AUDITOR,reviewed.AUDITOR_SHA,'_safe_yield_unchanged_reader')
    core=reviewed.module(PROJECT,reviewed.CORE,reviewed.CORE_SHA,'_safe_yield_core1462')
    core.load_fit_parent();core.POST_AUDIT=auditor.patch_post_audit(core.POST_AUDIT)
    exec(compile(auditor.patched_successor_function(auditor.read_pin(PROJECT/reviewed.CORE,reviewed.CORE_SHA)),str(PROJECT/reviewed.CORE),'exec'),core.__dict__)
    core.GUARD_SOURCE=PROJECT/reviewed.GUARD;core.GUARD_SHA=profile['guardian']['sha256'];guard=core.guard_module()
    expected=reviewed.report_profile(profile,profile_path,profile_sha256)
    check=lambda:reviewed.validate_profile(PROJECT,profile_path,profile_sha256)
    old_modules=core.yield_modules;old_constants={name:getattr(core,name) for name in (
        'YIELD_WORKFLOW_SOURCE','YIELD_WORKFLOW_SHA','YIELD_COORDINATOR_SOURCE','YIELD_COORDINATOR_SHA',
        'YIELD_CONTRACT_SOURCE','YIELD_CONTRACT_SHA','YIELD_HELPER_SOURCE','YIELD_HELPER_SHA','YIELD_PARENT_SOURCE','YIELD_PARENT_SHA')}
    active={'safe':False,'origin':None};safe_cache=[None]
    def configure_sources(safe):
        if not safe:
            for name,value in old_constants.items():setattr(core,name,value)
            return
        for role,path,key in (('workflow',reviewed.WORKFLOW,'WORKFLOW'),('coordinator',reviewed.COORDINATOR,'COORDINATOR'),
                ('cpu_contract',reviewed.CONTRACT,'CONTRACT'),('cpu_helper',reviewed.CPU_HELPER,'HELPER'),('cpu_parent',reviewed.CPU_PARENT,'PARENT')):
            setattr(core,'YIELD_'+key+'_SOURCE',PROJECT/path);setattr(core,'YIELD_'+key+'_SHA',profile[role]['sha256'])
    def yield_modules():
        check();configure_sources(active['safe'])
        if not active['safe']:result=old_modules()
        else:
            if safe_cache[0] is None:
                flow=reviewed.module(PROJECT,reviewed.WORKFLOW,profile['workflow']['sha256'],'mnc_harness.resource_yield_recovery_v2')
                coordinator=reviewed.module(PROJECT,reviewed.COORDINATOR,profile['coordinator']['sha256'],'mnc_harness.dfine_safe_yield')
                contract,parent,cpu=coordinator._sources();safe_cache[0]=(flow,coordinator,contract,cpu)
            result=safe_cache[0]
        origin=active['origin'];origin_sha=core.GUARD_SHA if origin is None else origin['spec']['guardian_sha256']
        parent=result[1]._sources()[1]
        if origin_sha==reviewed.PREVIOUS_GUARD_SHA:path=PROJECT/reviewed.PREVIOUS_GUARD
        elif origin_sha==core.GUARD_SHA:path=core.GUARD_SOURCE
        else:raise ValueError('dfine_safe_yield_unregistered_origin_guard')
        if core.cuda.hash_file(path)!=origin_sha:raise ValueError('dfine_safe_yield_origin_guard_changed')
        parent.TRAIN_GUARD=path
        return result
    core.yield_modules=yield_modules
    original_registration=core.yield_registration
    def yield_registration():
        value=original_registration()
        if active['origin'] is not None:value['training_guard_sha256']=active['origin']['spec']['guardian_sha256']
        contract=yield_modules()[2];return contract.source_registration(value)
    core.yield_registration=yield_registration
    old_continue=core.continue_resource_yield
    # One declared scheduling transformation: CPU proof is retained during a
    # bounded GPU-observation wait instead of recomputing library/payload hashes.
    raw=reviewed.read_pin(PROJECT/reviewed.CORE,reviewed.CORE_SHA)
    tree=__import__('ast').parse(raw);node=next(n for n in tree.body if isinstance(n,__import__('ast').FunctionDef) and n.name=='continue_resource_yield')
    source=__import__('ast').get_source_segment(raw.decode(),node)
    before="if state=='waiting_resources' and status.get('next_poll_seconds',0)>0:"
    after="if state in ('waiting_resources','awaiting_fresh_admission') and status.get('next_poll_seconds',0)>0:"
    terminal_before="if state=='coordinator_hold':return False"
    terminal_after="if state in ('coordinator_hold','awaiting_observability_adapter_registration'):return False"
    if source.count(before)!=1 or source.count(terminal_before)!=1:raise ValueError('dfine_safe_yield_wait_source_changed')
    patched=source.replace(before,after,1).replace(terminal_before,terminal_after,1)
    exec(compile(patched,str(PROJECT/reviewed.CORE),'exec'),core.__dict__);continued=core.continue_resource_yield
    def continue_resource_yield(context,ledger,report):
        check();reasons=((report.get('post_exit_audit') or {}).get('receipt') or {}).get('stop_reasons')
        active.update(safe=reasons==[reviewed.OBSERVATION_REASON],origin=report)
        return continued(context,ledger,report)
    core.continue_resource_yield=continue_resource_yield
    original_predecessor=core.resource_yield_predecessor
    def predecessor(recovery,job,evidence,g):
        if recovery['receipt'].get('cause_kind')=='utilization_observation_unavailable':
            return reviewed.predecessor(PROJECT,recovery,job,evidence)
        return original_predecessor(recovery,job,evidence,g)
    core.resource_yield_predecessor=predecessor
    def runtime_profile_documents(job):check();return historical.runtime_documents(PROJECT)
    core.runtime_profile_documents=runtime_profile_documents
    def unique_runtime_documents(existing,extra):
        for name,raw in extra.items():
            if name in existing and existing[name]!=raw:raise ValueError('dfine_safe_yield_conflicting_owned_upload')
        return {name:raw for name,raw in extra.items() if name not in existing}
    core.unique_runtime_documents=unique_runtime_documents
    def verify_fresh_gpu_observation(preflight,policy,selected):
        # The frozen inventory may synthesize zero when NVML has no sample.
        # Only a future independently registered native evidence gate can
        # authorize GPU execution; neither that value nor this CPU proof can.
        raise ValueError('dfine_safe_yield_native_gpu_evidence_not_registered')
    core.verify_fresh_gpu_observation=verify_fresh_gpu_observation
    exec(compile(reviewed.patch_run_chunk(raw),str(PROJECT/reviewed.CORE),'exec'),core.__dict__)
    original_run=core.run_chunk
    def run_chunk(*a,**kw):
        check()
        if kw.get('audit_job') is not None:raise ValueError('dfine_safe_yield_historical_audit_forbidden')
        return original_run(*a,**kw)
    core.run_chunk=run_chunk
    original_approval=core.approval
    def approval(*a,**kw):
        check();value=original_approval(*a,**kw);prior=kw.get('prior');value['normal_deadline_origin_job_id']=None
        if prior is not None and prior.get('purpose')==reviewed.PURPOSE:
            value.update(training_mode=guard.SAFE_OBSERVATION_MODE,resource_yield_origin_job_id=prior['original_job_id'])
        value['runtime_audit_profile']={'base_guard_sha256':historical.BASE_GUARD_SHA,'profile_guard_sha256':core.GUARD_SHA,
            'metadata_probe_parent_sha256':historical.META_PARENT_SHA,
            'metadata_probe_report':{'path':core.ROOT+'/'+value['job_id']+'/runtime-metadata-proof.json','sha256':historical.META_REPORT_SHA}}
        return value
    core.approval=approval
    owned=set();original_save=core.cuda.save_report
    def save_report(path,value):
        path=Path(path)
        if path.parent==core.QA and type(value) is dict and value.get('job_id') is not None and path.name==value['job_id']+'.json':
            job=value['job_id']
            if str(UUID(job))!=job:raise ValueError('dfine_safe_yield_owned_report_path_required')
            if job not in owned:
                if path.exists() or value.get('state')!='created_not_connected':raise ValueError('dfine_safe_yield_historical_report_write_forbidden')
                check();owned.add(job)
            value['audit_reader_profile']=expected
        return original_save(path,value)
    core.cuda.save_report=save_report
    old_snapshot=core.retain_source_snapshot
    def retain(files,folder):
        check();extra=[Path(__file__),CONTINUATION,Path(profile_path),PROJECT/reviewed.HISTORICAL,
            PROJECT/reviewed.PREVIOUS_PROFILE,PROJECT/reviewed.PREVIOUS_GUARD,PROJECT/reviewed.HISTORY,PROJECT/reviewed.ORIGINAL,
            *[PROJECT/row['path'] for row in profile.values() if type(row) is dict and set(row)=={'path','sha256'}]]
        return old_snapshot([*files,*extra],folder)
    core.retain_source_snapshot=retain
    old_classify=core.classify_chunk
    def classify(report,spec,evidence):
        check()
        if reviewed.canonical(report.get('audit_reader_profile'))!=reviewed.canonical(expected):raise ValueError('dfine_safe_yield_report_profile_changed')
        return old_classify(report,spec,evidence)
    core.classify_chunk=classify
    original_ledger=core.RunLedger
    class ProfileLedger(original_ledger):
        def __enter__(self):
            check();super().__enter__()
            try:
                if self.value.get('active_job_id') is not None or self.value.get('active_protected_job_id') is not None:
                    raise ValueError('dfine_safe_yield_existing_resource_requires_owner_handoff')
                reviewed.validate_history(PROJECT,self.value)
                return self
            except BaseException:self.__exit__();raise
    core.RunLedger=ProfileLedger
    return core,reviewed,profile


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--continue-until-complete',action='store_true');parser.add_argument('--chunk-seconds',type=int,choices=(1800,3600),default=1800)
    parser.add_argument('--runtime-profile',type=Path,default=DEFAULT_PROFILE);parser.add_argument('--runtime-profile-sha256')
    args=parser.parse_args(argv)
    if not args.execute:
        print(json.dumps({'state':'not_executed','execution_attempted':False,'model_loaded':False,'gpu_used':False}));return 0
    try:core,reviewed,profile=prepare(args.runtime_profile,args.runtime_profile_sha256)
    except Exception as error:
        print(json.dumps({'state':'safe_yield_profile_not_ready','error_type':type(error).__name__,
            'error_code':str(error) if isinstance(error,ValueError) and str(error).startswith('dfine_safe_yield_') else None,
            'execution_attempted':False}));return 2
    flags=['--execute','--chunk-seconds',str(args.chunk_seconds)]
    if args.continue_until_complete:flags.append('--continue-until-complete')
    return core.main(flags)


if __name__=='__main__':raise SystemExit(main())
