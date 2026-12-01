"""Same-run Windows A5 owner. Default closed; no fresh COCO or arbitrary CLI.

First --execute proves one resumed update. --continue-until-complete requires
that actual capability in this same append-only local ledger. LAB history is
read-only. Every CUDA stage ends and is externally cleaned before CPU audit.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_training_contract as c

REGISTRATION=PROJECT/'configs/dfine-windows-training-v1.json'
REGISTRATION_SHA=None
ROOT=PROJECT/'runtime/dfine-windows-training-v1'
QA=PROJECT/'qa-output/dfine-windows-training-v1'


def write(path,value):
    raw=c.canonical(value);temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def prepare():
    c.require(c.sha(REGISTRATION_SHA),'reviewed_sources_fit_transfer_migration_unregistered')
    mc=c.load(PROJECT/c.MIGRATION['contract'][0],c.MIGRATION['contract'][1],'_windows_train_frozen_metadata')
    raw=mc.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536);registration=c.registration(mc.parse(raw));context=c.prerequisites(registration)
    context.update(registration=registration,mc=mc)
    runtime=c.load(PROJECT/'mnc_harness/dfine_windows_runtime.py',c.RUNTIME_SOURCE_SHA,'_windows_train_native_runtime')
    support=c.load(PROJECT/'tools/run-patchcore-local-feature-smoke-v3.py',
        '1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b','_windows_train_common_owner')
    io=c.load(PROJECT/registration['sources']['io']['path'],registration['sources']['io']['sha256'],'_windows_train_registered_io')
    fit=context['fit_report'];fit_root=Path(fit['cwd']);train_raw=mc.bounded_raw(fit_root/'train-manifest.json',limit=2*1024**2)
    settings_raw=mc.bounded_raw(fit_root/'settings.json',mc.SETTINGS_SHA,65536)
    geometry=c.load(PROJECT/'mnc_harness/dfine_training.py',c.GEOMETRY_SHA,'_windows_train_fixed_geometry')
    train=geometry.validate_original_training_manifest(mc.parse(train_raw));geometry.TrainSettings(**mc.parse(settings_raw))
    c.require(train['member_fingerprint']==context['binding']['train_member_fingerprint'],'original_train_members_changed')
    fit_record=fit['fit-probe_fit-probe-receipt.json'];fit_raw=c.canonical(fit_record['value'])
    c.require(c.digest(fit_raw)==fit_record['sha256'],'actual_fit_receipt_raw_changed')
    context.update(runtime=runtime,support=support,io=io,train_raw=train_raw,settings_raw=settings_raw,fit_receipt_raw=fit_raw,
        assets_code_pins=fit['manifest.json']['value']['source_pins'])
    return context


def unchanged(context):
    mc=context['mc'];mc.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536)
    for p in context['registration']['sources'].values():mc.bounded_raw(PROJECT/p['path'],p['sha256'],512*1024)
    pin=context['registration']['migration_activation'];mc.bounded_raw(PROJECT/pin['path'],pin['sha256'],512*1024)
    c.require(context['migration_activation'].activation_provenance(context['migration'])==context['migration_context']['activation_provenance'],
        'migration_activation_changed')
    migration=context['migration'];migration.source_pins_unchanged(context['migration_context'])


def read_report(pin,context):
    raw=context['mc'].bounded_raw(pin['path'],pin['sha256']);return context['mc'].parse(raw)


def ledger(context):
    path=ROOT/'run.json'
    anchor={'training_run_id':c.RUN,'original_identity_sha256':c.IDENTITY,
        'original_lab_history':context['original_history'],'migration_report':context['registration']['migration_report'],
        'source_registration_sha256':c.fingerprint(context['registration']),'runtime_manifest_sha256':c.RUNTIME_SHA}
    if path.exists():
        value=context['mc'].parse(context['mc'].bounded_raw(path))
        c.require(value.get('anchor')==anchor and value.get('schema_version')==1 and type(value.get('attempts')) is list,
            'same_run_cost_anchor_changed')
        c.require(value.get('active_job_id') is None and value.get('active_stage_job_id') is None,'existing_active_owner_requires_audit')
        c.require(value.get('state') in ('capability_verified','paused','completed'),'existing_failure_hold_no_unchanged_retry')
        prior=context['initial_resume']
        for index,row in enumerate(value['attempts']):
            report=read_report(row['report'],context)
            c.require(report.get('elapsed_wall_seconds')==row.get('elapsed_wall_seconds') and report.get('state')==row.get('state'),
                'retained_cost_or_state_changed')
            c.require(c.finite(report.get('elapsed_wall_seconds')) and report['elapsed_wall_seconds']>0
                and report.get('initial_resume')==prior,'same_run_progress_and_cost_chain_required')
            proof=c.classify(report,registration_value=context['registration'],initial_resume=prior,io=context['io'])
            c.require(proof==report.get('qualification') and (index!=0 or report['mode']=='resume_capability'),
                'retained_actual_capability_and_chunk_proof_required')
            prior=proof['durable_checkpoint']
        c.require(bool(value['attempts']) and value.get('capability_report')==value['attempts'][0]['report'],
            'first_actual_capability_raw_pin_required')
        return value
    return {'schema_version':1,'anchor':anchor,'state':'pending_capability','active_job_id':None,'active_stage_job_id':None,
        'active_stage_role':None,'attempts':[],'capability_report':None}


def own_stage(context,manifest,*,gpu,job_id):
    """One own suspended Job and continuous native/host/GPU proof. No other kill."""
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness import local_gpu_job as members
    from uuid import UUID
    c.require(type(job_id) is str and str(UUID(job_id))==job_id,'pre_reserved_stage_uuid_required')
    job=job_id;cwd=ROOT/job;cwd.mkdir();path=QA/(job+'.json');started=time.monotonic();child=None;history={};error=None;interruption=None
    runtime,support,mc=context['runtime'],context['support'],context['mc']
    result={'job_id':job,'cwd':str(cwd),'execution_attempted':False,'cleanup_verified':None,'gpu_cleanup_verified':None,
        'gpu_used':None if gpu else False,'gpu_queried':False,'role':manifest['role'],'state':'preparing',
        'source_registration_sha256':c.fingerprint(context['registration'])}
    def observe():
        current=members.observe_job_members(child);members.remember_members(history,current)
        result['observed_owned_members']=[v.value() for _,v in sorted(history.items())];write(path,result);return current
    write(path,result)
    try:
        runtime.check_host(runtime.host_resources(cwd),admission=True);unchanged(context)
        for name,raw in [('train-manifest.json',context['train_raw']),('settings.json',context['settings_raw']),('fit-receipt.json',context['fit_receipt_raw'])]:
            with (cwd/name).open('xb') as stream:stream.write(raw)
        manifest={**manifest,'source_registration':context['registration'],'source_registration_sha256':c.fingerprint(context['registration']),
            'binding':context['binding'],'assets_code_pins':context['assets_code_pins'],'fit_receipt_sha256':c.digest(context['fit_receipt_raw'])}
        if gpu:
            first=support.checked_snapshot(support.snapshot());result['gpu_queried']=True
            c.require(first['free_mib']*1024**2>=10*1024**3,'six_gib_plus_four_gib_headroom_required')
        child=_WindowsJob();env=support.environment(cwd)
        if not gpu:env['CUDA_VISIBLE_DEVICES']=''
        worker=PROJECT/context['registration']['sources']['worker']['path'];python=Path(sys._base_executable).resolve()
        args=[str(python),'-I','-S','-B',str(worker),'--execute','--manifest',str(cwd/'manifest.json'),
            '--contract-sha256',context['registration']['sources']['contract']['sha256']]
        child.start(args,env,cwd,8192);result.update(child.evidence);controls=support.own_controls(child);result['controls']=controls
        c.require(child.evidence['pid'] in {m.pid for m in observe()},'suspended_owned_leader_missing')
        if gpu:
            second=support.checked_snapshot(support.snapshot());result['baseline']=support.admit_baseline(first,second)
            c.require(second['free_mib']*1024**2>=10*1024**3,'gpu_headroom_changed');result['baseline_snapshots']={'first':first,'second':second}
        owner={k:child.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
        owner.update(job_id=job,gpu_uuid=c.GPU if gpu else None,job_memory_max_bytes=8*1024**3,
            cpu_affinity_mask=controls['cpu_affinity_mask'],priority_class_value=controls['priority_class_value'])
        write(cwd/'owner-context.json',owner);write(cwd/'manifest.json',manifest);unchanged(context)
        result['invocation']={'arguments':args,'manifest_sha256':c.fingerprint(manifest)}
        runtime.check_host(runtime.host_resources(cwd),admission=True);result['execution_attempted']=True;write(path,result);child.resume()
        deadline=time.monotonic()+(1800 if gpu else 900);last=time.monotonic();checks=0;max_gap=0.
        while True:
            code=child.poll()
            if code is not None:result['exit_code']=code;break
            if time.monotonic()>=deadline:raise ValueError('dfine_windows_train_owned_stage_timeout')
            observe();runtime.check_host(runtime.host_resources(cwd))
            if gpu:
                snapshot=support.snapshot();observed=observe();support.monitor_resources(snapshot,result['baseline'],observed)
            now=time.monotonic();max_gap=max(max_gap,now-last);c.require(now-last<=5,'live_resource_monitor_gap');last=now;checks+=1
            result['resource_monitor']={'checks':checks,'max_gap_seconds':max_gap}
            for name in ('result.json','failure.json','training/numeric-diagnostics.json','training/training-result.json'):
                p=cwd/name
                if p.exists():c.require(p.stat().st_size<=1024**2,'bounded_output_required')
            time.sleep(.1)
        c.require(type(code) is int and (code in (0,75) if gpu else code==0),'owned_stage_failed')
    except BaseException as failure:
        error=failure;result['error_type']=type(failure).__name__
        result['error_code']=str(failure) if type(failure) is ValueError and re.fullmatch(r'dfine_windows_train_[a-z0-9_]+',str(failure)) else None
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finally:
        try:
            if child is not None and child.job:observe()
        except BaseException as failure:result['final_member_observation_error_type']=type(failure).__name__
        try:result.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as failure:result.update(cleanup_verified=False,cleanup_error_type=type(failure).__name__)
        if gpu:
            try:
                last_gpu=support.checked_snapshot(support.snapshot());absent=members.absence_for_all_observed(last_gpu['process_ids'],history) if history else child is None
                result.update(gpu_cleanup_verified=absent,post_gpu_all_owned_members_absent=absent,post_gpu_snapshot=last_gpu)
            except BaseException as failure:result['post_gpu_error_type']=type(failure).__name__
        for name in ('result.json','failure.json','training/numeric-diagnostics.json','training/training-result.json'):
            try:
                p=cwd/name;result[name]=None
                if p.exists():
                    raw=mc.bounded_raw(p,limit=1024**2);result[name]={'path':str(p),'sha256':c.digest(raw),'value':mc.parse(raw)}
            except BaseException as failure:result[name+'_readback_error_type']=type(failure).__name__
        if gpu and result.get('result.json') is not None:
            result['gpu_used']=result['result.json']['value'].get('gpu_used')
        result['elapsed_wall_seconds']=time.monotonic()-started;result['state']='owned_stage_ended';write(path,result)
    if interruption is not None:raise interruption
    return result,{'path':str(path),'sha256':c.digest(mc.bounded_raw(path))}


def execute(continuous=False):
    context=prepare();c.require(os.name=='nt','windows_required')
    with context['migration'].same_lab_run_lock(),context['support'].execution_lock():
        context=prepare();unchanged(context);ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        state=ledger(context)
        if state['state']=='completed':return {'state':'already_completed','training_run_id':c.RUN,'new_execution':False}
        c.require(not continuous or state.get('capability_report') is not None,'actual_resume_capability_required_before_full_training')
        if state['attempts']:
            previous=read_report(state['attempts'][-1]['report'],context);initial=previous['qualification']['durable_checkpoint']
        else:initial=context['initial_resume']
        while True:
            mode='continue_training' if continuous else 'resume_capability'
            c.require(mode!='resume_capability' or not state['attempts'],'capability_not_replayed')
            attempt=str(uuid4());report_path=QA/(attempt+'-attempt.json')
            state.update(active_job_id=attempt,state='active');write(ROOT/'run.json',state)
            report={'schema_version':1,'attempt_id':attempt,'training_run_id':c.RUN,'mode':mode,'initial_resume':initial,
                'source_registration_sha256':c.fingerprint(context['registration']),'original_lab_history':context['original_history'],
                'confidence':None,'state':'not_qualified'};started=time.monotonic()
            try:
                gpu_job=str(uuid4());report['reserved_gpu_job_id']=gpu_job;state.update(active_stage_job_id=gpu_job,active_stage_role='train_gpu')
                write(report_path,report);write(ROOT/'run.json',state)
                manifest={'role':'train_gpu','mode':mode,'resume':initial,'soft_deadline_monotonic':time.monotonic()+1620}
                gpu,gpu_pin=own_stage(context,manifest,gpu=True,job_id=gpu_job);report.update(gpu_stage=gpu,gpu_report=gpu_pin)
                c.native(gpu,gpu=True)
                c.require(gpu.get('error_type') is None and gpu.get('failure.json') is None and gpu.get('result.json') is not None,'gpu_failure_holds_before_audit')
                selected=str(Path(gpu['cwd'])/'training')
                audit_job=str(uuid4());report['reserved_audit_job_id']=audit_job;state.update(active_stage_job_id=audit_job,active_stage_role='post_exit_cpu_audit')
                write(report_path,report);write(ROOT/'run.json',state)
                audit,audit_pin=own_stage(context,{'role':'post_exit_cpu_audit','mode':mode,'resume':initial,'selected_output':selected,
                    'gpu_stage_externally_cleaned':True,'gpu_stage_job_id':gpu['job_id']},gpu=False,job_id=audit_job)
                report.update(audit_stage=audit,audit_report=audit_pin);unchanged(context)
                report.update(source_pins_unchanged=True,original_ledger_unchanged=True)
                proof=c.classify(report,registration_value=context['registration'],initial_resume=initial,io=context['io'])
                report.update(qualification=proof,state=proof['state'])
            except BaseException as error:
                report.update(error_type=type(error).__name__,error_code=str(error) if type(error) is ValueError and str(error).startswith('dfine_windows_train_') else None)
                state['state']='blocked'
                if isinstance(error,(KeyboardInterrupt,SystemExit)):
                    report['interrupted']=True
            finally:
                # A parent interruption can happen after the stage wrote actual
                # cleanup but before returning. Re-read only that reserved UUID;
                # missing/unknown evidence keeps ownership active and held.
                stage_job=state.get('active_stage_job_id');stage_clean=False
                if stage_job is not None:
                    try:
                        raw=context['mc'].bounded_raw(QA/(stage_job+'.json'));observed=context['mc'].parse(raw)
                        c.native(observed,gpu=state['active_stage_role']=='train_gpu');stage_clean=True
                        report['last_stage_cleanup_report']={'path':str(QA/(stage_job+'.json')),'sha256':c.digest(raw)}
                    except BaseException as read_error:report['last_stage_cleanup_error_type']=type(read_error).__name__
                report['elapsed_wall_seconds']=time.monotonic()-started;write(report_path,report)
                pin={'path':str(report_path),'sha256':c.digest(context['mc'].bounded_raw(report_path))}
                state['attempts'].append({'report':pin,'state':report['state'],'elapsed_wall_seconds':report['elapsed_wall_seconds']})
                if stage_clean:state.update(active_job_id=None,active_stage_job_id=None,active_stage_role=None)
                if 'qualification' in report:
                    state['state']='capability_verified' if mode=='resume_capability' else ('completed' if report['qualification']['training_completed'] else 'paused')
                    if mode=='resume_capability':state['capability_report']=pin
                write(ROOT/'run.json',state)
            if state['state']=='blocked' or not continuous or state['state']=='completed':
                return {'state':state['state'],'training_run_id':c.RUN,'report':pin,'new_execution':True,'performance_qualified':False,'confidence':None}
            initial=report['qualification']['durable_checkpoint']


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--continue-until-complete',action='store_true');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:value=execute(a.continue_until_complete)
    except BaseException as error:
        print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and str(error).startswith('dfine_windows_train_') else None}));return 2
    print(json.dumps(value));return 0 if value['state'] in ('capability_verified','completed','already_completed') else 2


if __name__=='__main__':raise SystemExit(main())
