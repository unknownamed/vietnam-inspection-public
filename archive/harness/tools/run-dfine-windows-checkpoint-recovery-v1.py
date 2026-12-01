"""One fixed CPU650 recovery. No GPU admission, TRAIN retry or original-ledger write."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from types import ModuleType
from uuid import uuid4,UUID
PROJECT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(PROJECT))
REGISTRATION=PROJECT/'configs/dfine-windows-checkpoint-recovery-v1.json'
REGISTRATION_SHA='685faee41bf55a3a79d76ca0e4223bd6e4ebed7da22149ad51c222d72e2c9cd8'
ROOT=PROJECT/'runtime/dfine-windows-checkpoint-recovery-v1'
QA=PROJECT/'qa-output/dfine-windows-checkpoint-recovery-v1'
c=None


def prepare():
    global c
    if type(REGISTRATION_SHA) is not str or re.fullmatch('[0-9a-f]{64}',REGISTRATION_SHA) is None:
        raise ValueError('dfine_windows_train_recovery_registration_pending')
    raw=REGISTRATION.read_bytes()
    if not 0<len(raw)<=65536 or hashlib.sha256(raw).hexdigest()!=REGISTRATION_SHA:
        raise ValueError('dfine_windows_train_recovery_configuration_changed')
    config=json.loads(raw)
    if (type(config) is not dict or set(config)!={'schema_version','purpose','review_ref','sources'}
        or type(config['schema_version']) is not int or config['schema_version']!=1
        or config['purpose']!='reviewed_fixed_cpu650_recovery_configuration_v1'
        or type(config['review_ref']) is not str or not config['review_ref'].startswith('repository:')
        or type(config['sources']) is not dict or set(config['sources'])!={'contract','worker'}):
        raise ValueError('dfine_windows_train_recovery_configuration_required')
    pin=config['sources']['contract'];path=PROJECT/'mnc_harness/dfine_windows_checkpoint_recovery_v1.py'
    if pin.get('path')!='mnc_harness/dfine_windows_checkpoint_recovery_v1.py':raise ValueError('dfine_windows_train_recovery_contract_path_changed')
    verified=path.read_bytes()
    if not 0<len(verified)<=512*1024 or hashlib.sha256(verified).hexdigest()!=pin.get('sha256'):
        raise ValueError('dfine_windows_train_recovery_contract_source_changed')
    c=ModuleType('_fixed_cpu650_recovery_contract');c.__file__=str(path);sys.modules[c.__name__]=c
    exec(compile(verified,str(path),'exec'),c.__dict__);context=c.prepare()
    sources={key:dict(context['training_registration']['sources'][key]) for key in c.SOURCES if key not in ('contract','parent','worker')}
    sources.update(contract=pin,worker=config['sources']['worker'],parent={'path':c.SOURCES['parent'],'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    registration={'schema_version':1,'purpose':'reviewed_windows_stopped_checkpoint_cpu_recovery_v1','configuration':{'path':str(REGISTRATION),'sha256':REGISTRATION_SHA},
        'sources':sources,'training_registration':{'path':c.TRAIN_REGISTRATION[0],'sha256':c.TRAIN_REGISTRATION[1]}}
    c.registration(registration);context.update(registration=registration,cpu_configuration=config)
    unchanged(context);return context


def unchanged(context):
    c.unchanged(context)
    c.require(hashlib.sha256(REGISTRATION.read_bytes()).hexdigest()==REGISTRATION_SHA,'configuration_changed_during_operation')

def write(path,value,*,control=None,check_fresh=None):
    if control is not None:
        return control['module'].publish_control(path,value,cwd=control['cwd'],job_id=control['job_id'],
            qa_directory=QA,check_fresh=check_fresh)
    raw=c.canonical(value);temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def publication_evidence(state):
    return {'publisher_sha256':c.FIXED_CONTROL_SOURCES['control_publisher'],
        'budget_seconds':.5,'completed_calls':state['completed'],'failed_calls':state['failed'],
        'total_retries':state['retries'],'maximum_publication_seconds':state['maximum'],
        'retry_winerrors':dict(state['codes']),'last_by_kind':dict(state['last']),
        'sample_values_regenerated':False,'immutable_payload_or_source_modified':False}


def parent_error_diagnostic(error):
    frames=[];tb=error.__traceback__
    allowed={Path(__file__).name,'dfine_windows_parent_guard.py','dfine_windows_control_publish.py','pathlib.py'}
    while tb:
        code=tb.tb_frame.f_code;source=Path(code.co_filename).name;function=code.co_name
        if source in allowed and re.fullmatch(r'[A-Za-z_<>][A-Za-z0-9_<>.]{0,79}',function):
            frames.append({'source':source,'function':function,'line':tb.tb_lineno})
        tb=tb.tb_next
    number=lambda k:getattr(error,k,None) if type(getattr(error,k,None)) is int and 0<=getattr(error,k)<=65535 else None
    return {'errno':number('errno'),'winerror':number('winerror'),'frames':frames[-12:],
        'publication':getattr(error,'publication',None),'raw_message_saved':False}


def parent_kernel_job_memory(child,runtime,cwd,job_id):
    """Query this parent's still-owned Job before closing any Job handles."""
    import ctypes
    c.require(child is not None and bool(child.job),'parent_owned_job_handle_required')
    started=time.monotonic();api=child.api;limits=api.ExtendedLimits()
    api.checked(api.kernel.QueryInformationJobObject(child.job,9,ctypes.byref(limits),ctypes.sizeof(limits),None))
    flags=int(limits.BasicLimitInformation.LimitFlags)
    native_ok=flags&(0x2000|0x100|0x200)==(0x2000|0x100|0x200) and not flags&(0x800|0x1000) and (
        int(limits.ProcessMemoryLimit)==int(limits.JobMemoryLimit)==c.LIMITS['job_memory_max_bytes'])
    value={'purpose':'parent_kernel_owned_job_peak_memory_v1','job_id':job_id,
        'job_memory_limit_bytes':int(limits.JobMemoryLimit),'peak_process_commit_bytes':int(limits.PeakProcessMemoryUsed),
        'peak_job_commit_bytes':int(limits.PeakJobMemoryUsed),'host_available_ram_bytes':None,
        'queried_parent_owned_job_handle':True,'child_reported_estimate':False,'native_limits_verified':bool(native_ok),
        'host_check_status':'unknown','host_error_type':None,'host_error_code':None,'protection_verified':False}
    interruption=None
    try:
        host=runtime.host_resources(cwd);value['host_available_ram_bytes']=host.get('available_ram_bytes')
        runtime.check_host(host);value['host_check_status']='verified'
    except BaseException as failure:
        value['host_check_status']='failed';value['host_error_type']=type(failure).__name__
        code=str(failure) if type(failure) is ValueError else ''
        value['host_error_code']=code if len(code)<=160 and re.fullmatch(r'dfine_windows_[a-z0-9_]+',code) else None
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finished=time.monotonic();value.update(observed_monotonic=finished,sample_duration_seconds=finished-started)
    value['protection_verified']=bool(native_ok and value['host_check_status']=='verified' and 0<=finished-started<=5)
    if interruption is not None:
        interruption.kernel_memory_observation=value
        raise interruption
    return value


def own_stage(context,manifest,*,gpu,job_id):
    """One own suspended Job and continuous native/host/GPU proof. No other kill."""
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness import local_gpu_job as members
    from uuid import UUID
    c.require(type(job_id) is str and str(UUID(job_id))==job_id,'pre_reserved_stage_uuid_required')
    job=job_id;cwd=ROOT/job;cwd.mkdir();path=QA/(job+'.json');started=time.monotonic();child=None;history={};error=None;interruption=None;sampler=None
    runtime,support,mc=context['runtime'],context['support'],context['mc']
    result={'job_id':job,'cwd':str(cwd),'execution_attempted':False,'cleanup_verified':None,'gpu_cleanup_verified':None,
        'gpu_used':None if gpu else False,'gpu_queried':False,'role':manifest['role'],'state':'preparing',
        'source_registration_sha256':c.fingerprint(context['registration'])}
    publication={'completed':0,'failed':0,'retries':0,'maximum':0.,'codes':{},'last':{}}
    live=False
    def fresh():
        if live and sampler is not None:sampler.assert_fresh()
        else:runtime.check_host(runtime.host_resources(cwd))
    def emit(target,value):
        if target==path:
            value={**value,'control_publication':publication_evidence(publication),
                'publication_snapshot_excludes_current_report_call':True}
        try:
            evidence=write(target,value,control={'module':context['control_publisher'],'cwd':cwd,'job_id':job},check_fresh=fresh)
        except BaseException:
            publication['failed']+=1;raise
        publication['completed']+=1;publication['retries']+=evidence['retries']
        publication['maximum']=max(publication['maximum'],evidence['elapsed_seconds'])
        for code in evidence['retry_winerrors']:publication['codes'][str(code)]=publication['codes'].get(str(code),0)+1
        publication['last'][evidence['kind']]=evidence
        return evidence
    def observe():
        if sampler is not None:members.remember_members(history,tuple(sampler.observed_members.values()))
        current=members.observe_job_members(child);members.remember_members(history,current)
        result['observed_owned_members']=[v.value() for _,v in sorted(history.items())];emit(path,result);return current
    emit(path,result)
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
        worker=PROJECT/context['registration']['sources']['worker']['path'];base_python=runtime.verify_base_python();python=Path(base_python['path'])
        args=[str(python),'-I','-S','-B',str(worker),'--execute','--manifest',str(cwd/'manifest.json'),
            '--contract-sha256',context['registration']['sources']['contract']['sha256']]
        child.start(args,env,cwd,12288);result.update(child.evidence);controls=support.own_controls(child);result['controls']=controls
        c.require(child.evidence['pid'] in {m.pid for m in observe()},'suspended_owned_leader_missing')
        if gpu:
            second=support.checked_snapshot(support.snapshot());result['baseline']=support.admit_baseline(first,second)
            c.require(second['free_mib']*1024**2>=10*1024**3,'gpu_headroom_changed');result['baseline_snapshots']={'first':first,'second':second}
        owner={k:child.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
        owner.update(job_id=job,gpu_uuid=c.GPU if gpu else None,job_memory_max_bytes=c.LIMITS['job_memory_max_bytes'],
            cpu_affinity_mask=controls['cpu_affinity_mask'],priority_class_value=controls['priority_class_value'])
        guard=context['parent_guard']
        header=guard.make_header(job_id=job,cwd=cwd,owner=owner,parent_identity=guard.current_identity(child.api),
            parent_source_sha256=context['registration']['sources']['parent']['sha256'],
            registration_sha256=c.fingerprint(context['registration']),controls=controls)
        manifest['parent_guard']=header
        write(cwd/'owner-context.json',owner);write(cwd/'manifest.json',manifest);unchanged(context)
        result['invocation']={'arguments':args,'manifest_sha256':c.fingerprint(manifest)}
        runtime.check_host(runtime.host_resources(cwd),admission=True)
        sampler=guard.ParentSampler(child,runtime,members,header,cwd,emit);sampler.sample();live=True;result['parent_guard']=sampler.evidence()
        result['job_memory_max_bytes']=sampler.latest['native_controls']['job_memory_max_bytes']
        result['execution_attempted']=True;emit(path,result);sampler.assert_fresh();child.resume()
        deadline=time.monotonic()+(1800 if gpu else 900)
        while True:
            sampler.assert_fresh()
            code=child.poll()
            if code is not None:sampler.assert_fresh(final=True);result['exit_code']=code;break
            if time.monotonic()>=deadline:raise ValueError('dfine_windows_train_owned_stage_timeout')
            sampler.sample();result['parent_guard']=sampler.evidence();observe();sampler.assert_fresh()
            if gpu:
                snapshot=support.snapshot();observed=observe();support.monitor_resources(snapshot,result['baseline'],observed)
            sampler.assert_fresh();result['resource_monitor']={'checks':sampler.checks,'max_gap_seconds':sampler.max_gap}
            for name in ('result.json','failure.json','training/numeric-diagnostics.json','training/training-result.json','training-failure-boundaries.json'):
                p=cwd/name
                if p.exists():c.require(p.stat().st_size<=1024**2,'bounded_output_required')
            time.sleep(.1)
        c.require(type(code) is int and (code in (0,75) if gpu else code==0),'owned_stage_failed')
    except BaseException as failure:
        error=failure;result['error_type']=type(failure).__name__;result['parent_error_diagnostic']=parent_error_diagnostic(failure)
        result['error_code']=str(failure) if type(failure) is ValueError and re.fullmatch(r'dfine_windows_train_[a-z0-9_]+',str(failure)) else None
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finally:
        if sampler is not None:
            result['parent_guard']=sampler.evidence()
            result['resource_monitor']={'checks':sampler.checks,'max_gap_seconds':sampler.max_gap}
        try:
            if child is not None and child.job:observe()
        except BaseException as failure:result['final_member_observation_error_type']=type(failure).__name__
        try:
            if child is not None and child.job:
                result['parent_kernel_job_memory']=parent_kernel_job_memory(child,runtime,cwd,job)
                if result['parent_kernel_job_memory']['protection_verified'] is not True and result.get('error_type') is None:
                    result.update(error_type='ValueError',error_code='dfine_windows_train_parent_kernel_memory_host_protection_failed')
                if sampler is not None:sampler.assert_fresh(final=True)
        except BaseException as failure:
            result['parent_kernel_job_memory_error_type']=type(failure).__name__
            if type(getattr(failure,'kernel_memory_observation',None)) is dict:
                result['parent_kernel_job_memory']=failure.kernel_memory_observation
            if isinstance(failure,(KeyboardInterrupt,SystemExit)) and interruption is None:interruption=failure
        try:result.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as failure:result.update(cleanup_verified=False,cleanup_error_type=type(failure).__name__)
        # cleanup() always closes this owner's Job handles, including failure.
        # Retained reporting uses fresh actual host observations after cleanup.
        live=False
        if gpu:
            try:
                last_gpu=support.checked_snapshot(support.snapshot());absent=members.absence_for_all_observed(last_gpu['process_ids'],history) if history else child is None
                result.update(gpu_cleanup_verified=absent,post_gpu_all_owned_members_absent=absent,post_gpu_snapshot=last_gpu)
            except BaseException as failure:result['post_gpu_error_type']=type(failure).__name__
        for name in ('result.json','failure.json','training/numeric-diagnostics.json','training/training-result.json','training-failure-boundaries.json'):
            try:
                p=cwd/name;result[name]=None
                if p.exists():
                    raw=mc.bounded_raw(p,limit=1024**2);result[name]={'path':str(p),'sha256':c.digest(raw),'value':mc.parse(raw)}
            except BaseException as failure:result[name+'_readback_error_type']=type(failure).__name__
        if gpu and result.get('result.json') is not None:
            result['gpu_used']=result['result.json']['value'].get('gpu_used')
        result['elapsed_wall_seconds']=time.monotonic()-started;result['state']='owned_stage_ended'
        try:
            emit(path,result)
            # Qualifiers require proof that the final report returned within the
            # publication budget; publishing bytes before a late error is insufficient.
            raw=mc.bounded_raw(path)
            receipt={'schema_version':1,'purpose':'completed_windows_control_report_publication_v1','job_id':job,
                'report_sha256':c.digest(raw),'parent_source_sha256':context['registration']['sources']['parent']['sha256'],
                'registration_sha256':c.fingerprint(context['registration']),'cleanup_verified':result.get('cleanup_verified'),
                'remaining_processes':result.get('remaining_processes'),'control_publication':publication_evidence(publication)}
            with (cwd/'control-publication-receipt.json').open('xb') as stream:
                stream.write(c.canonical(receipt));stream.flush();os.fsync(stream.fileno())
        except BaseException as publication_error:
            # A separate immutable diagnostic preserves cleanup/cost if the
            # CONTROL target itself could not publish. It grants no qualification.
            retained={**result,'control_publication':publication_evidence(publication),
                'final_publication_error_type':type(publication_error).__name__,
                'parent_error_diagnostic':parent_error_diagnostic(publication_error),'qualification_granted':False}
            try:
                with (cwd/'stage-ended-unpublished.json').open('xb') as stream:
                    stream.write(c.canonical(retained));stream.flush();os.fsync(stream.fileno())
            except Exception:pass
            raise
    if interruption is not None:raise interruption
    # emit accounts the final publication only after its bytes were committed.
    # Return exactly those retained bytes, whose summary is explicitly prior calls.
    raw=mc.bounded_raw(path)
    return mc.parse(raw),{'path':str(path),'sha256':c.digest(raw)}


def validate_success(report,*,context):
    """Immutable completed recovery replay; current TRAIN suffix may advance."""
    unchanged(context);mc=context['mc'];job=report.get('job_id')
    c.require(type(job) is str and str(UUID(job))==job,'actual_recovery_job_required')
    path=QA/(job+'-recovery.json');raw=mc.bounded_raw(path)
    c.require(mc.parse(raw)==report and report.get('state')=='windows_stopped_checkpoint_cpu_recovery_verified'
        and report.get('source_registration')==context['registration']
        and report.get('source_registration_sha256')==c.fingerprint(context['registration'])
        and report.get('plan')==context['plan'] and report.get('original_ledger_pre_sha256')==report.get('original_ledger_post_sha256')==c.STOPPED_LEDGER[1]
        and report.get('original_ledger_unchanged') is True and c.finite(report.get('elapsed_wall_seconds'))
        and report['elapsed_wall_seconds']>0,'actual_recovery_raw_and_five_row_preservation_required')
    pin=report.get('protected_stage_report') or {}
    c.require(pin.get('path')==str(QA/(job+'.json')),'exact_cpu_stage_report_required')
    stage=mc.parse(mc.bounded_raw(pin['path'],pin['sha256']))
    c.require(stage==report.get('cpu_stage') and stage.get('cwd')==str(ROOT/job),'actual_owned_cpu_stage_required')
    leaf=c.validate_cpu_stage(stage,context=context)
    return {'state':'windows_stopped_checkpoint_cpu_recovery_verified','training_run_id':c.RUN,
        'durable_checkpoint':leaf['durable_checkpoint'],'source_registration_sha256':c.fingerprint(context['registration']),
        'cpu_report':{'path':str(path),'sha256':c.digest(raw)},'protected_stage_report':pin,
        'cpu_cost':report['elapsed_wall_seconds'],'cpu_stage_wall_seconds':stage['elapsed_wall_seconds'],
        'cost_accounting':'count_outer_recovery_wall_once_stage_time_is_included',
        **{k:context['plan'][k] for k in ('old_ledger_pin','original_failed_attempt','original_gpu_stage')},
        'initial600':context['plan']['initial600'],'payload_deserialized_weights_only_cpu':True,
        'rng_schema_verified':True,'rng_restored':False,'training_attempt_qualified':False,'original_failure_rewritten':False,
        'cause_kind':'parent_resource_observation_branch_unknown','positive_resource_cause_observed':False}


def execute():
    started=time.monotonic();context=prepare();c.require(os.name=='nt','windows_required')
    with context['migration'].same_lab_run_lock(),context['support'].execution_lock():
        context=prepare();mc=context['mc']
        # The live exact-five gate belongs to execution, never historical replay.
        c.require(mc.bounded_raw(c.LIVE_LEDGER,c.STOPPED_LEDGER[1])==context['stopped_ledger_bytes'],'actual_stopped_five_rows_required')
        ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True);claims=ROOT/'claims';claims.mkdir(exist_ok=True)
        job=str(uuid4());signature=c.fingerprint({'sources':context['registration'],'old_ledger':c.STOPPED_LEDGER[1],'payload':c.PAYLOAD_SHA})
        with (claims/(signature+'.json')).open('x') as stream:
            json.dump({'job_id':job,'state':'reserved_never_reset','created_at':time.time()},stream)
        path=QA/(job+'-recovery.json');report={'schema_version':1,'job_id':job,'state':'not_qualified','plan':context['plan'],
            'source_registration':context['registration'],'source_registration_sha256':c.fingerprint(context['registration']),
            'original_ledger_pre_sha256':c.STOPPED_LEDGER[1],'training_attempt_qualified':False,'original_failure_rewritten':False}
        write(path,report);write(ROOT/'recovery-owner.json',{'active_protected_job_id':job,'report_path':str(path),'state':'cpu_reserved'})
        try:
            stage,pin=own_stage(context,{'role':'post_exit_cpu_audit','mode':'stopped_checkpoint_recovery',
                'resume':context['initial_resume'],'selected_output':str(c.SELECTED),'gpu_stage_externally_cleaned':True,
                'gpu_stage_job_id':c.STOPPED_JOB,'recovery_plan':context['plan']},gpu=False,job_id=job)
            report.update(cpu_stage=stage,protected_stage_report=pin);c.validate_cpu_stage(stage,context=context)
            unchanged(context)
            c.require(mc.bounded_raw(c.LIVE_LEDGER,c.STOPPED_LEDGER[1])==context['stopped_ledger_bytes'],'old_ledger_changed_during_cpu')
            report['state']='windows_stopped_checkpoint_cpu_recovery_verified'
        except BaseException as error:
            report.update(error_type=type(error).__name__,error_code=str(error) if type(error) is ValueError
                and len(str(error))<=160 and re.fullmatch(r'dfine_[a-z0-9_]+',str(error)) else None)
            if isinstance(error,(KeyboardInterrupt,SystemExit)):report['interrupted']=True
        finally:
            clean=False
            try:
                stage_raw=mc.bounded_raw(QA/(job+'.json'));observed=mc.parse(stage_raw);context['core'].c.native(observed,gpu=False)
                clean=True;report['last_cpu_cleanup_report']={'path':str(QA/(job+'.json')),'sha256':c.digest(stage_raw)}
            except BaseException as error:report['cleanup_readback_error_type']=type(error).__name__
            try:
                last=mc.bounded_raw(c.LIVE_LEDGER);report.update(original_ledger_post_sha256=c.digest(last),
                    original_ledger_unchanged=last==context['stopped_ledger_bytes'])
            except BaseException as error:report.update(original_ledger_unchanged=False,ledger_readback_error_type=type(error).__name__)
            if not clean or report.get('original_ledger_unchanged') is not True:report['state']='not_qualified'
            report['elapsed_wall_seconds']=time.monotonic()-started;write(path,report)
            raw=mc.bounded_raw(path);pin={'path':str(path),'sha256':c.digest(raw)}
            write(ROOT/'recovery-owner.json',{'active_protected_job_id':None if clean else job,'state':report['state'],
                'attempts':[{'report':pin,'elapsed_wall_seconds':report['elapsed_wall_seconds']}],
                'old_ledger_pin':context['plan']['old_ledger_pin'],'original_ledger_unchanged':report['original_ledger_unchanged']})
        return {'state':report['state'],'report':pin,'cleanup_verified':clean,'gpu_used':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:return 0
    try:value=execute()
    except BaseException as error:
        print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__}));return 2
    print(json.dumps(value));return 0 if value['state']=='windows_stopped_checkpoint_cpu_recovery_verified' else 2


if __name__=='__main__':raise SystemExit(main())
