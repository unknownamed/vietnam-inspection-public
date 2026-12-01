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
from mnc_harness import dfine_windows_evaluation as c

REGISTRATION=PROJECT/'configs/dfine-windows-dev-v1.json'
REGISTRATION_SHA=None
ROOT=PROJECT/'runtime/dfine-windows-dev-v1'
QA=PROJECT/'qa-output/dfine-windows-dev-v1'


def write(path,value):
    raw=c.canonical(value);temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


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
        'assets_code_pins':base['assets_code_pins'],'policy':c.parse(c.read(PROJECT/c.POLICY_PATH,c.POLICY_SHA))}


def unchanged(context):
    c.read(REGISTRATION,REGISTRATION_SHA,65536);c.sources_unchanged(context['registration'])
    context['train'].unchanged(context['base'])
    pin=context['registration']['training_report'];c.read(PROJECT/pin['path'],pin['sha256'])


def protected_stage(context,manifest,*,gpu,job_id):
    """Fixed reviewed Job lifecycle plus the shared real parent sampler."""
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness import local_gpu_job as members
    c.require(type(job_id) is str and str(UUID(job_id))==job_id,'reserved_stage_uuid_required')
    cwd=ROOT/job_id;cwd.mkdir();path=QA/(job_id+'.json');started=time.monotonic();child=None;history={};sampler=None;interruption=None
    runtime,support,mc=context['runtime'],context['support'],context['mc']
    pin=context['registration']['dependencies']['parent_guard'];guard=c.load(PROJECT/pin['path'],pin['sha256'],'_fixed_windows_dev_parent_guard')
    result={'job_id':job_id,'cwd':str(cwd),'execution_attempted':False,'cleanup_verified':None,'gpu_cleanup_verified':None,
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
            c.require(first['free_mib']*1024**2>=10*1024**3,'six_plus_four_headroom_required')
        child=_WindowsJob();env=support.environment(cwd)
        if not gpu:env['CUDA_VISIBLE_DEVICES']=''
        worker=PROJECT/context['registration']['sources']['worker']['path'];python=Path(sys._base_executable).resolve()
        args=[str(python),'-I','-S','-B',str(worker),'--execute','--manifest',str(cwd/'manifest.json'),
            '--contract-sha256',context['registration']['sources']['contract']['sha256']]
        child.start(args,env,cwd,8192);result.update(child.evidence);controls=support.own_controls(child);result['controls']=controls
        c.require(child.evidence['pid'] in {m.pid for m in observe()},'suspended_owned_leader_missing')
        if gpu:
            second=support.checked_snapshot(support.snapshot());result['baseline']=support.admit_baseline(first,second)
            c.require(second['free_mib']*1024**2>=10*1024**3,'headroom_changed');result['baseline_snapshots']={'first':first,'second':second}
        owner={k:child.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
        owner.update(job_id=job_id,gpu_uuid=c.GPU if gpu else None,job_memory_max_bytes=8*1024**3,
            cpu_affinity_mask=controls['cpu_affinity_mask'],priority_class_value=controls['priority_class_value'])
        header=guard.make_header(job_id=job_id,cwd=cwd,owner=owner,parent_identity=guard.current_identity(child.api),
            parent_source_sha256=context['registration']['sources']['parent']['sha256'],registration_sha256=c.fingerprint(context['registration']),controls=controls)
        manifest['parent_resource_header']=header;sampler=guard.ParentSampler(child,runtime,members,header,cwd,write)
        sampler.sample();write(cwd/'owner-context.json',owner);write(cwd/'manifest.json',manifest);unchanged(context)
        result['invocation']={'arguments':args,'manifest_sha256':c.fingerprint(manifest)}
        runtime.check_host(runtime.host_resources(cwd),admission=True);result['execution_attempted']=True;write(path,result);child.resume()
        deadline=time.monotonic()+(1800 if gpu else 900);last=time.monotonic();checks=0;max_gap=0.
        while True:
            code=child.poll()
            if code is not None:sampler.assert_fresh(final=True);result['exit_code']=code;break
            if time.monotonic()>=deadline:raise ValueError('dfine_windows_dev_owned_stage_timeout')
            observe();sampler.sample()
            if gpu:
                snapshot=support.snapshot();observed=observe();support.monitor_resources(snapshot,result['baseline'],observed)
            sampler.assert_fresh();now=time.monotonic();max_gap=max(max_gap,now-last)
            c.require(now-last<=5,'live_monitor_gap');last=now;checks+=1;result['resource_monitor']={'checks':checks,'max_gap_seconds':max_gap}
            for name in ('result.json','failure.json'):
                p=cwd/name
                if p.exists():c.require(p.stat().st_size<=1024**2,'bounded_output_required')
            time.sleep(.1)
        c.require(type(code) is int and code==0,'owned_stage_failed')
    except BaseException as error:
        result['error_type']=type(error).__name__
        if type(error) is ValueError and re.fullmatch(r'(?:dfine_windows|local_smoke)_[a-z0-9_]{1,160}',str(error)):result['error_code']=str(error)
        if isinstance(error,(KeyboardInterrupt,SystemExit)):interruption=error
    finally:
        if sampler is not None:
            try:
                result['parent_resource_sampler']=sampler.evidence()
                for row in result['parent_resource_sampler']['observed_owned_members']:
                    member=members.OwnedJobMember(row['pid'],row['process_created_filetime'],row['owner_sid']);history[(member.pid,member.process_created_filetime)]=member
            except BaseException as error:result['parent_sampler_readback_error_type']=type(error).__name__
        try:
            if child is not None and child.job:observe()
        except BaseException as error:result['final_member_observation_error_type']=type(error).__name__
        try:result.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as error:result.update(cleanup_verified=False,cleanup_error_type=type(error).__name__)
        if gpu:
            try:
                snapshot=support.checked_snapshot(support.snapshot());absent=members.absence_for_all_observed(snapshot['process_ids'],history) if history else child is None
                result.update(gpu_cleanup_verified=absent,post_gpu_all_owned_members_absent=absent,post_gpu_snapshot=snapshot)
            except BaseException as error:result['post_gpu_error_type']=type(error).__name__
        for name in ('result.json','failure.json'):
            try:
                p=cwd/name;result[name]=None
                if p.exists():
                    raw=mc.bounded_raw(p,limit=1024**2);result[name]={'path':str(p),'sha256':c.digest(raw),'value':mc.parse(raw)}
            except BaseException as error:result[name+'_readback_error_type']=type(error).__name__
        result['observed_owned_members']=[v.value() for _,v in sorted(history.items())]
        if gpu and result.get('result.json') is not None:result['gpu_used']=result['result.json']['value'].get('gpu_used')
        result.update(elapsed_wall_seconds=time.monotonic()-started,state='owned_stage_ended');write(path,result)
    if interruption is not None:raise interruption
    return result,{'path':str(path),'sha256':c.digest(mc.bounded_raw(path))}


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
        print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__}));return 2
    print(json.dumps(result));return 0 if result['state'] in ('completed','already_completed') else 2


if __name__=='__main__':raise SystemExit(main())
