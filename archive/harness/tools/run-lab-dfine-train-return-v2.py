"""Reviewed metadata-publication fix for the same shared LAB TRAIN continuation.

No transfer or TRAIN is authorized by the successful GPU warmup alone. Both
original locks, actual return CPU proof and the current shared tip are required.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
from dataclasses import asdict
import hashlib,json,math,signal,time
from pathlib import Path
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
HELPER=PROJECT/'mnc_harness/dfine_lab_return_training.py'
HELPER_SHA='d418e665fac70d6167a769bcc3b21b12320e8f27ec3c913a51b8b8cb0c5d41ca'
REGISTRATION=PROJECT/'configs/dfine-lab-return-training-v1.json'
REGISTRATION_SHA='048f7b90b4ab13c1094610c8c6a0e09ff42bf04275a46f4ecd970ba7c987fa43'
QA=PROJECT/'qa-output/dfine-lab-return-training-v1'
LOCAL_ROOT=PROJECT/'runtime/dfine-lab-return-continuation-v1'


def prepare():
    """Read-only source and actual-proof replay; no lock, owner write or SSH."""
    if type(REGISTRATION_SHA) is not str or type(HELPER_SHA) is not str:
        raise ValueError('dfine_lab_return_training_actual_registration_pending')
    from types import ModuleType
    import sys
    raw=HELPER.read_bytes()
    if len(raw)>512*1024 or hashlib.sha256(raw).hexdigest()!=HELPER_SHA:
        raise ValueError('dfine_lab_return_training_helper_changed')
    r=ModuleType('_registered_return_training');r.__file__=str(HELPER);sys.modules[r.__name__]=r
    exec(compile(raw,str(HELPER),'exec'),r.__dict__)
    reg=json.loads(r.read(PROJECT,{'path':str(REGISTRATION),'sha256':REGISTRATION_SHA},65536))
    r.require(set(reg)=={'schema_version','purpose','sources','warmup_report','return_report'}
        and type(reg['schema_version']) is int and reg['schema_version']==1
        and reg['purpose']=='reviewed_latest_tip_shared_LAB_training_return_v1','fixed_registration_required')
    paths={'core':r.CORE[0],'guard':r.GUARD,'frontend':r.FRONTEND,'protocol':r.PROTOCOL[0],
        'warmup_guard':r.WARMUP_GUARD[0],'warmup_parent':r.WARMUP[0],
        'return_contract':'mnc_harness/dfine_lab_return_migration.py',
        'return_helper':'tools/migrate-dfine-lab-return-checkpoint.py',
        'return_parent':'tools/run-lab-dfine-return-migration.py','backend_owner':r.OWNER[0],
        'shared_continuation':r.SHARED[0]}
    r.require(set(reg['sources'])==set(paths),'fixed_source_roles_required')
    for key,path in paths.items():
        row=reg['sources'][key];r.require(type(row) is dict and set(row)=={'path','sha256'} and row['path']==path,'fixed_source_path_required')
        r.read(PROJECT,row,512*1024)
    for key,pair in (('core',r.CORE),('protocol',r.PROTOCOL),('warmup_guard',r.WARMUP_GUARD),
            ('warmup_parent',r.WARMUP),('backend_owner',r.OWNER)):
        r.require(reg['sources'][key]==r.pin(pair),'frozen_source_changed')
    r.require(reg['warmup_report']==r.pin(r.WARMUP_REPORT),'exact_actual_G4_warmup_required')
    return_parent=r.module(PROJECT,reg['sources']['return_parent'],'_registered_return_CPU_parent')
    return_context=return_parent.prepare();return_raw=r.read(PROJECT,reg['return_report'])
    returned=json.loads(return_raw);proof=return_parent.validate_success(returned,context=return_context)
    c=return_parent.c
    r.require(return_context['plan']['purpose']=='qualified_V6_tip_to_lab_same_run_binding_migration_v1'
        and proof['training_resume_authorized'] is False
        and proof['durable_checkpoint']['binding']==return_context['plan']['new_binding'],'actual_latest_return_CPU_required')
    guard=r.module(PROJECT,reg['sources']['guard'],'_registered_return_TRAIN_guard')
    r.require(guard.RETURN_CONTRACT_SHA256==reg['sources']['return_contract']['sha256']
        and guard.RETURN_HELPER_SHA256==reg['sources']['return_helper']['sha256']
        and guard.RETURN_PARENT_SHA256==reg['sources']['return_parent']['sha256']
        and guard.QUIESCENCE_FRONTEND_SHA256==reg['sources']['frontend']['sha256'],'guardian_literal_source_closure_changed')
    warmup=r.module(PROJECT,reg['sources']['warmup_parent'],'_return_qualified_G4_validator')
    warmup.validate_success(json.loads(r.read(PROJECT,reg['warmup_report'])),expected_parent_sha256=r.WARMUP[1])
    shared=r.module(PROJECT,reg['sources']['shared_continuation'],'_return_preserved_shared_adapter')
    core=r.module(PROJECT,reg['sources']['core'],'_return_original_TRAIN_core')
    prior=shared.old(PROJECT);auditor=r.module(PROJECT,{'path':prior.AUDITOR,'sha256':prior.AUDITOR_SHA},'_return_fixed_metadata_auditor')
    core.load_fit_parent();core.POST_AUDIT=auditor.patch_post_audit(core.POST_AUDIT)
    context=core.parent_evidence()
    r.require(context['fit_evidence']['binding']==proof['durable_checkpoint']['binding'],'same_model_and_TRAIN_binding_required')
    core.GUARD_SOURCE=PROJECT/reg['sources']['guard']['path'];core.GUARD_SHA=reg['sources']['guard']['sha256']
    core.HISTORICAL_QA=core.QA
    core.QA=QA
    result={'r':r,'registration':reg,'return_parent':return_parent,'return_context':return_context,
        'return_raw':return_raw,'return_report':returned,'return_proof':proof,'shared':shared,'core':core,
        'guard':guard,'context':context,'warmup':warmup}
    result['source_pins']={str(PROJECT/row['path']):row['sha256'] for row in reg['sources'].values()}
    result['source_pins'].update({str(HELPER):HELPER_SHA,str(REGISTRATION):REGISTRATION_SHA,
        str(Path(__file__).resolve()):hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        str(PROJECT/reg['return_report']['path']):reg['return_report']['sha256'],
        str(PROJECT/reg['warmup_report']['path']):reg['warmup_report']['sha256']})
    configure(result);return result


def unchanged(p):
    r=p['r'];r.require(all(hashlib.sha256(Path(path).read_bytes()).hexdigest()==pin for path,pin in p['source_pins'].items()),'registered_source_changed')
    p['return_parent'].unchanged(p['return_context'])


def source_profile(p):
    return {'purpose':'reviewed_latest_tip_shared_LAB_training_return_v1','registration_sha256':REGISTRATION_SHA,
        'helper_sha256':HELPER_SHA,'guardian':p['registration']['sources']['guard'],
        'frontend':p['registration']['sources']['frontend'],'warmup_report':p['registration']['warmup_report'],
        'return_CPU_report':p['registration']['return_report'],'original_LAB_claim_job':p['guard'].RETURN_ORIGINAL_JOB,
        'G4_pending_algorithm_and_protection_code_unchanged':True,'TRAIN_marker_and_return_admission_added':True,
        'old_ledgers_read_only':True,'automatic_unknown_failure_retry':False}


def configure(p):
    core=p['core'];r=p['r'];g=p['guard'];context=p['context']
    raw=r.read(PROJECT,r.pin(r.CORE),512*1024)
    original_approval=core.approval
    core.approval=lambda *a,**kw:r.approval(core,p,original_approval,*a,**kw)
    core.returned_predecessor=lambda job:r.predecessor(p,job)
    seconds=[1800]
    core.runtime_profile_documents=lambda job:r.runtime_documents(p,job,g.shared_training_policy(
        shared_authorized_ref='user:2026-10-16-sharing-performance-development',max_runtime_seconds=seconds[0]))
    def unique(existing,extra):
        for name,value in extra.items():r.require(name not in existing or existing[name]==value,'conflicting_owned_upload')
        return {name:value for name,value in extra.items() if name not in existing}
    core.unique_runtime_documents=unique
    exec(compile(r.patch_run_chunk(p['shared'],raw),str(PROJECT/r.CORE[0]),'exec'),core.__dict__)
    original_run=core.run_chunk
    def run_chunk(*args,**kwargs):
        unchanged(p);r.require(kwargs.get('audit_job') is None,'unknown_active_adoption_forbidden')
        seconds[0]=kwargs['seconds'];return original_run(*args,**kwargs)
    core.run_chunk=run_chunk
    # Same aggregate/host protection; optional per-process samples stay unknown.
    def select(preflight,policy,evidence):
        def typed(raw):return g.ResourceSnapshot(**{**raw,'gpus':tuple(g.GpuState(**v) for v in raw['gpus']),
            'gpu_processes':tuple(g.GpuProcess(**v) for v in raw['gpu_processes'])})
        first,last=typed(preflight['baseline']),typed(preflight['current']);now=preflight.get('observed_monotonic')
        r.require(type(now) in (int,float) and math.isfinite(now) and evidence['gpu_uuid']==g.QUIESCENCE_GPU_UUID
            and {v.uuid for v in first.gpus}=={v.uuid for v in last.gpus},'fresh_complete_inventory_required')
        for v in (first,last):
            gpu=next((x for x in v.gpus if x.uuid==g.QUIESCENCE_GPU_UUID),None)
            r.require(v.gpu_telemetry_complete is True and 0<=now-v.observed_monotonic<=policy.max_snapshot_age_seconds
                and gpu is not None and gpu.utilization_percent<=policy.max_initial_gpu_utilization_percent
                and gpu.free_mib>=policy.gpu_budget_mib+policy.gpu_context_reserve_mib+policy.gpu_free_reserve_mib
                and policy.gpu_budget_mib<=gpu.total_mib*policy.gpu_fraction,'fresh_selected_headroom_required')
        r.require(not g.pressure_reasons(first,last,policy,gpu_uuid=g.QUIESCENCE_GPU_UUID,now=now),'fresh_shared_or_host_pressure')
        return g.QUIESCENCE_GPU_UUID
    core.select_training_gpu=select
    def verify_fresh(preflight,policy,selected):
        # The patched call immediately follows selection. Repeat the complete
        # typed age/inventory/selected-headroom/host checks, then the guardian
        # obtains its own actual fresh baseline before creating the child.
        r.require(select(preflight,policy,p['context']['fit_evidence'])==selected,'selected_device_changed')
    core.verify_fresh_gpu_observation=verify_fresh
    original_classify=core.classify_chunk
    def classify(report,spec,evidence):
        receipt=(report.get('post_exit_audit') or {}).get('receipt') or {}
        try:p['warmup'].validate_pending_events(receipt)
        except (ValueError,KeyError,TypeError):
            return 'training_chunk_stopped_and_cleanup_verified',None,'terminal_pending_proof_unverified'
        return original_classify(report,spec,evidence)
    core.classify_chunk=classify
    original_retain=core.retain_source_snapshot
    core.retain_source_snapshot=lambda files,folder:original_retain([*files,*(Path(path) for path in p['source_pins'])],folder)
    original_save=core.cuda.save_report;owned=set()
    def save(path,value):
        target=Path(path)
        if target.parent==QA and type(value) is dict and target.name==value.get('job_id','')+'.json':
            unchanged(p);job=value['job_id']
            if job not in owned:
                r.require(not target.exists() and value.get('state')=='created_not_connected','historical_report_write_forbidden')
                owned.add(job)
            value['lab_return_source_profile']=source_profile(p)
        return original_save(target,value)
    core.cuda.save_report=save


def validate_success(report,*,context):
    """Read-only full normal/complete chunk replay; current owner is separate."""
    p=context;r=p['r'];core=p['core'];g=p['guard'];unchanged(p)
    job=report.get('job_id');path=QA/(str(job)+'.json');raw=path.read_bytes()
    r.require(json.loads(raw)==report and report.get('lab_return_source_profile')==source_profile(p),
        'exact_registered_actual_report_required')
    ledger=json.loads((LOCAL_ROOT/'training-run.json').read_bytes());anchor=ledger_anchor(p)
    r.require(all(ledger.get(k)==v for k,v in anchor.items()) and type(ledger.get('attempts')) is list,
        'original_history_or_binding_migration_changed')
    previous=p['return_proof']['durable_checkpoint'];expected_index=4;selected=None
    for row in ledger['attempts']:
        own=QA/(row['job_id']+'.json');stored=own.read_bytes()
        r.require(hashlib.sha256(stored).hexdigest()==row['report_sha256'],'retained_training_row_changed')
        value=json.loads(stored);spec=core.reconstruct_spec(value['spec'],g)
        r.require(value.get('initial_resume')==previous and value.get('chunk_index')==expected_index
            and value.get('training_run_id')==anchor['training_run_id'] and value.get('elapsed_wall_seconds')==row.get('elapsed_wall_seconds')
            and type(row.get('elapsed_wall_seconds')) in (int,float) and math.isfinite(row['elapsed_wall_seconds']) and row['elapsed_wall_seconds']>0
            and value.get('ssh_connection_closed') is True and value.get('lab_return_source_profile')==source_profile(p),
            'same_run_advancing_cost_and_source_chain_required')
        r.require(core.cuda.evaluate_cleanup(value['post_exit_audit'],spec).get('cleanup_verified') is True,
            'actual_typed_TRAIN_cleanup_required')
        state,durable,reason=core.classify_chunk(value,spec,p['context']['fit_evidence'])
        r.require(state==value['state']==row['state'] and durable==value.get('durable_checkpoint')
            and state in ('training_chunk_complete_and_cleanup_verified','training_chunk_paused_and_cleanup_verified'),
            'actual_audited_advancing_normal_or_complete_chunk_required')
        if value['job_id']==job:selected={'state':state,'durable_checkpoint':durable,'original_report':{'path':str(own),
            'sha256':row['report_sha256']},'training_completed':state=='training_chunk_complete_and_cleanup_verified',
            'performance_qualified':False,'confidence':None,'original_history_preserved':True}
        previous=durable;expected_index+=1
    r.require(selected is not None,'actual_retained_TRAIN_row_required');return selected


def ledger_anchor(p):
    r=p['r'];cp=p['return_proof']['durable_checkpoint'];c=p['return_parent'].c
    return {'schema_version':1,'purpose':'same_run_qualified_return_TRAIN_continuation_v1','training_run_id':c.RUN,
        'identity_sha256':c.IDENTITY,'original_history':deepcopy(p['return_context']['plan']['history']),
        'return_cpu_report':p['registration']['return_report'],'initial_checkpoint':cp,
        'old_ledgers_read_only':True,'warmup_grants_training_alone':False}


def execute(*,continuous=False,seconds=1800):
    p=prepare();r=p['r'];core=p['core'];g=p['guard'];returned=p['return_context'];windows=returned['windows_context']
    owner=returned['backend_owner'];access={'expected_sid':returned['registry_expected_sid'],'sid_reader':returned['registry_sid_reader']}
    # No new lock: these are the original f0 lock and common local execution lock.
    with windows['migration'].same_lab_run_lock(),windows['support'].execution_lock():
        unchanged(p);path=LOCAL_ROOT/'training-run.json';anchor=ledger_anchor(p)
        if path.exists():
            value=json.loads(path.read_bytes());r.require(all(value.get(k)==v for k,v in anchor.items()),'retained_history_changed')
            r.require(value.get('active_job_id') is None and value.get('state') in ('paused','complete'),'failed_or_unknown_attempt_holds')
        else:
            p['return_parent'].unchanged(returned,current=True)
            value={**anchor,'state':'paused','active_job_id':None,'attempts':[]}
        holder=core.RunLedger(anchor['identity_sha256']);holder.root=LOCAL_ROOT;holder.path=path;holder.value=value
        holder.pending_recovery=None;holder.pending_yield=None
        original_next=holder.next_chunk
        def next_chunk():
            if not holder.value['attempts']:
                return 4,{'purpose':'qualified_return_pending','expected_binding':anchor['initial_checkpoint']['binding'],
                    'durable_checkpoint':anchor['initial_checkpoint']}
            return original_next()
        holder.next_chunk=next_chunk
        LOCAL_ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        if not path.exists():holder.save()
        while True:
            index,prior=holder.next_chunk()
            if index is None:return {'state':'complete'}
            if not holder.value['attempts']:
                source=returned['plan']['source_qualification']['report'];cp=returned['plan']['source_checkpoint']
            else:
                previous=holder.value['attempts'][-1];source={'path':str(QA/(previous['job_id']+'.json')),'sha256':previous['report_sha256']}
                cp=prior['durable_checkpoint']
            tip,pin=owner.require_latest(PROJECT,expected_source_report_sha256=source['sha256'],expected_payload_sha256=cp['sha256'],
                progress={k:cp[k] for k in ('updates','committed_exposures','cursor')},requested_backend='lab_cuda',**access)
            r.require(tip['selected_backend']=='lab_cuda','backend_selection_pending_Root')
            reservation={'backend':'lab_cuda','attempt_id':str(uuid4()),'parent_source_sha256':p['source_pins'][str(Path(__file__).resolve())],
                'registration_sha256':REGISTRATION_SHA}
            selected={**tip,'revision':tip['revision']+1,'previous_sha256':pin,'active':reservation}
            selected,selected_sha=owner.compare_exchange(PROJECT,pin,selected,locks_held=True,**access)
            report=None
            try:report=core.run_chunk(p['context'],g,holder,seconds=seconds)
            finally:
                if report is not None and report.get('cleanup_verified') is True:
                    current,current_sha=owner.read(PROJECT,**access)
                    r.require(current==selected and current_sha==selected_sha,'shared_owner_changed_during_TRAIN')
                    ended={**current,'revision':current['revision']+1,'previous_sha256':current_sha,'active':None}
                    if report.get('state') in ('training_chunk_complete_and_cleanup_verified','training_chunk_paused_and_cleanup_verified'):
                        durable=report['durable_checkpoint'];ended['latest']={'source_report':{'path':str(QA/(report['job_id']+'.json')),
                            'sha256':core.cuda.hash_file(QA/(report['job_id']+'.json'))},'payload_sha256':durable['sha256'],
                            **{k:durable[k] for k in ('updates','committed_exposures','cursor')},'scope':owner.SCOPE}
                    owner.compare_exchange(PROJECT,current_sha,ended,locks_held=True,cleanup_verified=True,**access)
            if report is None or report['state']=='training_chunk_complete_and_cleanup_verified':return report
            if not continuous or report['state']!='training_chunk_paused_and_cleanup_verified':return report


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true')
    p.add_argument('--continue-until-complete',action='store_true');p.add_argument('--chunk-seconds',type=int,choices=(1800,3600),default=1800)
    a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','training_started':False}));return 0
    def interrupted(signum,frame):raise InterruptedError('dfine_lab_return_training_parent_interrupted')
    handlers={number:signal.signal(number,interrupted) for number in (signal.SIGINT,signal.SIGTERM)}
    try:
        try:value=execute(continuous=a.continue_until_complete,seconds=a.chunk_seconds)
        except Exception as error:
            code=str(error)
            code=code if (len(code)<=160 and code.startswith('dfine_')
                and all(character in 'abcdefghijklmnopqrstuvwxyz0123456789_' for character in code)) else None
            print(json.dumps({'state':'return_training_failed_or_not_ready','error_type':type(error).__name__,
                'error_code':code,'training_started':None,'execution_state':'unknown_after_exception'}));return 2
    finally:
        for number,handler in handlers.items():signal.signal(number,handler)
    return 0 if value and value.get('state') in ('complete','training_chunk_complete_and_cleanup_verified') else 2


if __name__=='__main__':raise SystemExit(main())
