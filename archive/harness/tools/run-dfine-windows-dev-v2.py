"""Fixed Windows epoch40 D-FINE DEV175/clean157. Default unregistered/inert.

No SSH, arbitrary checkpoint path, threshold override or model download. Native
protection uses the reviewed native Job primitive and the shared D-FINE parent
sampler. Frozen TRAIN/model/scorer source files are never patched.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
from uuid import UUID,uuid4

PROJECT=Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_evaluation_v2 as c

REGISTRATION=PROJECT/'configs/dfine-windows-dev-v2.json'
REGISTRATION_SHA=None
ROOT=PROJECT/'runtime/dfine-windows-dev-v2'
QA=PROJECT/'qa-output/dfine-windows-dev-v2'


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


def prepare():
    c.require(c.sha(REGISTRATION_SHA),'actual_completed_train_registration_pending')
    registration=c.registration(c.parse(c.read(REGISTRATION,REGISTRATION_SHA,65536)));c.sources_unchanged(registration)
    deps=registration['dependencies'];activation=c.load(PROJECT/deps['train_activation']['path'],deps['train_activation']['sha256'],'_fixed_windows_dev_train_activation')
    base=activation.prepare();train=activation.core_parent()
    c.read(train.__file__,deps['train_parent']['sha256'],512*1024)
    c.require(activation.CONTRACT_SHA==deps['train_contract']['sha256']
        and base['registration']['sources']['io']['sha256']==c.IO_SHA,'fixed_training_profile_required')
    pin=registration['training_report'];raw=c.read(PROJECT/pin['path'],pin['sha256']);report=c.parse(raw)
    proof=activation.validate_success(report,context=base);checkpoint=c.completed_training(proof)
    ledger=train.ledger(base)
    c.require(ledger['state']=='completed' and ledger['active_job_id'] is None and ledger['active_stage_job_id'] is None
        and ledger['attempts'][-1]['report']=={'path':str(PROJECT/pin['path']),'sha256':pin['sha256']},'latest_completed_training_ledger_required')
    source_helper=c.load(PROJECT/deps['train_worker']['path'],deps['train_worker']['sha256'],'_fixed_dev_registered_assets_source_gate')
    assets_preflight=source_helper.verified_assets_code(base['mc'],PROJECT/'runtime/dfine-windows-assets-v1',base['assets_code_pins'])
    parent_guard=c.load(PROJECT/deps['parent_guard']['path'],deps['parent_guard']['sha256'],'_fixed_dev_native_parent_guard')
    control_publisher=c.load(PROJECT/deps['control_publisher']['path'],deps['control_publisher']['sha256'],'_fixed_dev_control_publisher')
    from mnc_harness import dfine_evaluation as shared
    from mnc_harness.development_data import DevelopmentDataPolicy,load_development_dataset
    dataset=load_development_dataset(PROJECT/c.DATASET_PATH,policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    members=shared._development_members(dataset)
    geometry=c.load(PROJECT/'mnc_harness/dfine_training.py',c.GEOMETRY_SHA,'_windows_dev_fixed_geometry')
    original_train=geometry.validate_original_training_manifest(c.parse(base['train_raw']))
    c.require(not {s['image_sha256'] for s in original_train['samples']}&{s['image_sha256'] for s in members.values()}
        and not {s['decoded_pixel_sha256'] for s in original_train['samples']}&{s['decoded_pixel_sha256'] for s in members.values()},'train_dev_overlap')
    return {'registration':registration,'activation':activation,'train':train,'base':base,'dataset':dataset,'checkpoint':checkpoint,
        'runtime':base['runtime'],'support':base['support'],'mc':base['mc'],'binding':checkpoint['binding'],
        'train_raw':base['train_raw'],'settings_raw':base['settings_raw'],'fit_receipt_raw':base['fit_receipt_raw'],
        'assets_code_pins':base['assets_code_pins'],'assets_code_preflight':assets_preflight,
        'parent_guard':parent_guard,'control_publisher':control_publisher,
        'policy':c.parse(c.read(PROJECT/c.POLICY_PATH,c.POLICY_SHA))}


def unchanged(context):
    c.read(REGISTRATION,REGISTRATION_SHA,65536);c.sources_unchanged(context['registration'])
    context['train'].unchanged(context['base'])
    pin=context['registration']['training_report'];c.read(PROJECT/pin['path'],pin['sha256'])


def protected_stage(context,manifest,*,gpu,job_id):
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
            if time.monotonic()>=deadline:raise ValueError('dfine_windows_dev_owned_stage_timeout')
            sampler.sample();result['parent_guard']=sampler.evidence();observe();sampler.assert_fresh()
            if gpu:
                snapshot=support.snapshot();observed=observe();support.monitor_resources(snapshot,result['baseline'],observed)
            sampler.assert_fresh();result['resource_monitor']={'checks':sampler.checks,'max_gap_seconds':sampler.max_gap}
            for name in ('result.json','failure.json'):
                p=cwd/name
                if p.exists():c.require(p.stat().st_size<=1024**2,'bounded_output_required')
            time.sleep(.1)
        c.require(type(code) is int and code==0,'owned_stage_failed')
    except BaseException as failure:
        error=failure;result['error_type']=type(failure).__name__;result['parent_error_diagnostic']=parent_error_diagnostic(failure)
        result['error_code']=str(failure) if type(failure) is ValueError and re.fullmatch(r'dfine_windows_dev_[a-z0-9_]+',str(failure)) else None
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
                    result.update(error_type='ValueError',error_code='dfine_windows_dev_parent_kernel_memory_host_protection_failed')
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
        for name in ('result.json','failure.json'):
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


def actual_stage(pin,value):
    raw=c.read(pin['path'],pin['sha256'],4*1024**2)
    c.require(c.parse(raw)==value,'retained_native_stage_changed')
    for name in ('result.json','failure.json'):
        record=value.get(name)
        if record is not None:
            c.require(Path(record['path'])==ROOT/value['job_id']/name
                and c.parse(c.read(record['path'],record['sha256'],1024**2))==record['value'],'stage_leaf_changed')


def execute():
    context=prepare();c.require(os.name=='nt','windows_required')
    # Same OS locks as local TRAIN and every reviewed local GPU candidate.
    with context['base']['migration'].same_lab_run_lock(),context['support'].execution_lock():
        context=prepare();ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        ledger_path=ROOT/'run.json'
        if ledger_path.exists():
            old=c.parse(c.read(ledger_path));c.require(old.get('source_registration_sha256')==REGISTRATION_SHA,'retained_eval_registration_changed')
            return {'state':'already_completed' if old.get('state')=='completed' else 'existing_attempt_requires_review',
                'new_execution':False,'result':old.get('result'),'prior_cost_preserved':True}
        evaluation=str(uuid4());folder=QA/evaluation;folder.mkdir();started=time.monotonic()
        ledger={'schema_version':1,'evaluation_id':evaluation,'source_registration_sha256':REGISTRATION_SHA,
            'checkpoint_sha256':context['checkpoint']['sha256'],'state':'reserved','active_stage_job_id':None,'batches':[]}
        write(ledger_path,ledger);batches=[];outcome=None
        try:
            from mnc_harness.dfine_evaluation import stage_dfine_development_inputs
            staged=stage_dfine_development_inputs(context['dataset'],folder/'images');rows=staged['samples']
            for index in range(7):
                request={'schema_version':1,'role':'DEV_INPUTS_ONLY','samples':rows[index*25:(index+1)*25]}
                report={'schema_version':1,'index':index,'source_registration_sha256':c.fingerprint(context['registration']),
                    'parent_source_sha256':context['registration']['sources']['parent']['sha256'],'state':'unqualified'}
                path=folder/('batch-%d.json'%index);gpu_id=str(uuid4());ledger.update(state='running',active_stage_job_id=gpu_id,active_stage_role='predict_gpu')
                report['reserved_gpu_job_id']=gpu_id;write(path,report);write(ledger_path,ledger)
                gpu,gpu_pin=protected_stage(context,{'role':'predict_gpu','request':request,'checkpoint':context['checkpoint']},gpu=True,job_id=gpu_id)
                report.update(gpu_stage=gpu,gpu_report=gpu_pin);actual_stage(gpu_pin,gpu);c.native_stage(gpu,gpu=True)
                c.require(gpu.get('result.json') is not None,'prediction_result_missing')
                prediction_path=ROOT/gpu_id/'predictions.json'
                prediction_sha=gpu['result.json']['value']['prediction_sha256']
                audit_id=str(uuid4());ledger.update(active_stage_job_id=audit_id,active_stage_role='post_exit_cpu_audit')
                report['reserved_audit_job_id']=audit_id;write(path,report);write(ledger_path,ledger)
                cpu,cpu_pin=protected_stage(context,{'role':'post_exit_cpu_audit','request':request,'checkpoint':context['checkpoint'],
                    'gpu_cwd':str(ROOT/gpu_id),'gpu_stage_job_id':gpu_id,'prediction_sha256':prediction_sha,
                    'gpu_stage_externally_cleaned':True},gpu=False,job_id=audit_id)
                report.update(audit_stage=cpu,audit_report=cpu_pin);actual_stage(cpu_pin,cpu);unchanged(context)
                report['source_pins_unchanged']=True
                proof=c.verify_batch(report,request=request,checkpoint=context['checkpoint'],registration_value=context['registration'])
                raw=c.read(prediction_path,proof['raw_prediction_sha256'],64*1024**2)
                report.update(state='native_prediction_and_cpu_audit_verified',raw_predictions={'path':str(prediction_path),'sha256':c.digest(raw)})
                write(path,report);ledger['batches'].append({'index':index,'report':{'path':str(path),'sha256':c.digest(c.read(path))}})
                ledger.update(active_stage_job_id=None,active_stage_role=None);write(ledger_path,ledger)
                batches.append({'index':index,'request':request,'raw_pin':report['raw_predictions'],'report':report,'registration':context['registration']})
                del raw
            unchanged(context)
            # This is the frozen arithmetic only; Windows native admission above
            # replaces no c1 verifier and invents no Linux control observations.
            result=c.score_complete(context['dataset'],batches,checkpoint=context['checkpoint'],policy=context['policy'])
            result.update(training_report=context['registration']['training_report'],source_registration_sha256=REGISTRATION_SHA,
                evaluation_id=evaluation,all175_completed=True)
            output=folder/'result.json';write(output,result)
            outcome={'state':'completed','new_execution':True,'result':{'path':str(output),'sha256':c.digest(c.read(output,limit=16*1024**2))},
                'factory_qualified':False,'release_qualified':False,'confidence':None}
            ledger.update(state='completed',result=outcome['result'])
        except BaseException as error:
            ledger.update(state='blocked',error_type=type(error).__name__)
            if 'report' in locals():
                report.update(state='failed_retained',error_type=type(error).__name__);write(path,report)
                ledger['failed_batch_report']={'path':str(path),'sha256':c.digest(c.read(path))}
            outcome={'state':'blocked','new_execution':True,'error_type':type(error).__name__,'performance_qualified':False}
        finally:
            # An interruption before protected_stage returns still has its own
            # reserved report. Unknown ownership remains held, never reset.
            stage=ledger.get('active_stage_job_id')
            if stage:
                try:
                    value=c.parse(c.read(QA/(stage+'.json')))
                    # A failed/timeout stage can be clean without exit0; retain
                    # its failure and hold the attempt, only clear actual Job0.
                    c.native_cleanup(value,gpu=ledger['active_stage_role']=='predict_gpu')
                    ledger.update(active_stage_job_id=None,active_stage_role=None)
                except BaseException as error:ledger['cleanup_readback_error_type']=type(error).__name__
            ledger['elapsed_wall_seconds']=time.monotonic()-started;write(ledger_path,ledger)
        return outcome


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');a=p.parse_args(argv)
    if not a.execute:
        print(json.dumps({'state':'not_executed','ready':False,'reason':'actual_completed_windows_training_registration_pending',
            'model_imported':False,'gpu_used':False}));return 0
    try:result=execute()
    except BaseException as error:
        code=str(error) if type(error) is ValueError else ''
        print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__,
            'error_code':code if len(code)<=160 and re.fullmatch(r'dfine_windows_[a-z0-9_]+',code) else None,
            'parent_error_diagnostic':parent_error_diagnostic(error)}));return 2
    print(json.dumps(result));return 0 if result['state'] in ('completed','already_completed') else 2


if __name__=='__main__':raise SystemExit(main())
