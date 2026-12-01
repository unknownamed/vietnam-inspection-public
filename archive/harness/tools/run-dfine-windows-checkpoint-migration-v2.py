"""Fixed LAB450 -> Windows owned CPU migration owner. Default inert.

--inspect-plan reads bounded retained metadata only. --execute is closed until
the reviewed registration pins actual fresh Windows fit and protected transfer.
No source override, arbitrary payload, command, GPU, reset or TRAIN CLI exists.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_checkpoint_migration_v2 as c

ROOT=PROJECT/'runtime/dfine-windows-checkpoint-migration-v2'
QA=PROJECT/'qa-output/dfine-windows-checkpoint-migration-v2'
REGISTRATION=PROJECT/'configs/dfine-windows-checkpoint-migration-v2.json'
# Trusted application registration only, after review. Never supplied by a
# model, HTTP request, a successful probe boolean, or arbitrary CLI path.
REGISTRATION_SHA=None
LEDGER=PROJECT/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json'
ENV=PROJECT/'runtime/environments/dfine-cuda-cp312-v1'
MANIFEST=ENV/'installed-runtime-manifest.json'
PYTHON_SHA='b847bb9f4e48c19f585c8bf7d8b355f3f8c6d2125717ece9c9d7e16fb9f09de8'


def write(path,value):
    raw=c.canonical(value);temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def metadata_modules():
    for relative,pin in c.FROZEN_SOURCES.items():c.bounded_raw(PROJECT/relative,pin,512*1024)
    return {name:c.load_verified(PROJECT/relative,c.FROZEN_SOURCES[relative],'_windows_cpu_migration_'+name)
        for name,relative in [('lab','mnc_harness/dfine_observability_recovery.py'),
            ('guard','mnc_harness/lab_owned_worker_reap_guard.py'),('runtime','mnc_harness/dfine_windows_runtime.py'),
            ('support','tools/run-patchcore-local-feature-smoke-v3.py')]}


def source_evidence(modules):
    raw=c.bounded_raw(PROJECT/c.CPU_REPORT,c.CPU_REPORT_SHA)
    source=c.qualified_lab_source(raw,contract=modules['lab'],guard=modules['guard'])
    return raw,source


def inspect_plan():
    """Pure metadata diagnostic; does not reserve, import Torch or read weights."""
    modules=metadata_modules();raw,source=source_evidence(modules)
    return {'state':'source_plan_only','training_run_id':c.RUN,'source_cpu_report_sha256':c.digest(raw),
        'source_payload_sha256':c.SOURCE_SHA,'source_payload_bytes':c.SOURCE_BYTES,**c.PROGRESS,
        'old_binding':source['durable_checkpoint']['binding'],'new_binding':c.windows_binding(source['durable_checkpoint']['binding'],PROJECT),
        'runtime_manifest_sha256':c.RUNTIME_SHA,'pending':['registered_actual_fresh_windows_fit',
            'registered_protected_transfer','reviewed_migration_registration','future_windows_training_resume_adapter'],
        'actual_source_payload_locally_read':False,'torch_imported':False,'gpu_used':False,'execution_attempted':False,
        'source_files_modified':False,'run_ledger_modified':False,'training_resume_authorized':False,
        'backend_training_bitwise_identity_claimed':False}


def prepare():
    # Registration is required before source loading, output/lock creation, any
    # model import, process start, GPU access or reading the 751MB checkpoint.
    c.require(c.sha(REGISTRATION_SHA),'reviewed_registration_not_published')
    registration_raw=c.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536);registration=c.parse(registration_raw)
    c.validate_registration(registration,project=PROJECT)
    for pin in registration['sources'].values():c.bounded_raw(PROJECT/pin['path'],pin['sha256'],512*1024)
    modules=metadata_modules();lab_raw,source=source_evidence(modules)
    for name in ('fit_contract','transfer_parent'):
        pin=registration['sources'][name];modules[name]=c.load_verified(PROJECT/pin['path'],pin['sha256'],'_windows_cpu_migration_'+name)
    fit_raw=c.bounded_raw(PROJECT/registration['fresh_fit_report']['path'],registration['fresh_fit_report']['sha256'])
    transfer_raw=c.bounded_raw(PROJECT/registration['transfer_report']['path'],registration['transfer_report']['sha256'])
    plan=c.make_plan(source,fit_raw,transfer_raw,registration,fit_validator=modules['fit_contract'].validate_actual_fit_report,
        transfer_validator=modules['transfer_parent'].validate_actual_transfer_report,project=PROJECT)
    c.validate_plan(plan,project=PROJECT)
    history_raw=c.bounded_raw(LEDGER,limit=2*1024**2);history=c.validate_history(history_raw,source)
    runtime=modules['runtime'];runtime.verify_base_python();manifest_raw=c.bounded_raw(MANIFEST,c.RUNTIME_SHA,8*1024**2)
    c.require(c.parse(manifest_raw).get('purpose')=='dfine_windows_private_runtime_inventory_v1','runtime_metadata_changed')
    return {'modules':modules,'source':source,'plan':plan,'registration':registration,'registration_raw':registration_raw,
        'history_raw':history_raw,'history':history,'lab_raw':lab_raw,'fit_raw':fit_raw,'transfer_raw':transfer_raw}


@contextmanager
def same_lab_run_lock():
    """Same frozen TRAIN controller.lock; no ledger initialization or reset."""
    import msvcrt
    path=LEDGER.parent/'controller.lock'
    # Existing nonempty owned lock only: do not fabricate a second lock name.
    c.bounded_raw(path,limit=65536)
    with path.open('r+b') as stream:
        try:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise ValueError('dfine_windows_migration_same_lab_run_owner_active') from None
        try:yield
        finally:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)


def source_pins_unchanged(context):
    c.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536)
    for pin in context['registration']['sources'].values():c.bounded_raw(PROJECT/pin['path'],pin['sha256'],512*1024)
    for relative,pin in c.FROZEN_SOURCES.items():c.bounded_raw(PROJECT/relative,pin,512*1024)
    for name,raw in [('fresh_fit_report',context['fit_raw']),('transfer_report',context['transfer_raw'])]:
        p=context['registration'][name];c.require(c.bounded_raw(PROJECT/p['path'],p['sha256'])==raw,'original_report_changed')
    c.require(c.bounded_raw(LEDGER,limit=2*1024**2)==context['history_raw'],'same_run_history_changed')


def validate_success(report, *, context):
    plan=context['plan'];registration=context['registration'];leaf=report.get('migration-result.json',{}).get('value')
    c.require(report.get('parent_source_sha256')==registration['sources']['parent']['sha256']
        and report.get('registration_sha256')==REGISTRATION_SHA and report.get('plan')==plan
        and report.get('state')=='windows_checkpoint_migrated_and_cpu_cleanup_verified' and report.get('overall_verified') is True
        and report.get('execution_attempted') is True and type(report.get('exit_code')) is int and report['exit_code']==0
        and report.get('cleanup_verified') is True and type(report.get('remaining_processes')) is int and report['remaining_processes']==0
        and report.get('source_pins_unchanged') is True and report.get('history_before')==context['history']
        and report.get('history_after')==context['history'] and report.get('migration-failure.json') is None
        and not any(key.endswith('_error_type') for key in report), 'actual_cpu_job_cleanup_and_source_required')
    for flag in ('gpu_used','gpu_queried','training_started','training_resume_authorized','run_ledger_modified'):
        c.require(report.get(flag) is False,'cpu_only_report_required')
    native=leaf.get('native_controls_before',{}) if type(leaf) is dict else {}
    c.require(report.get('process_group')=='private_windows_job' and report.get('job_assigned_before_resume') is True
        and report.get('breakaway_allowed') is False and report.get('job_memory_max_bytes')==8*1024**3
        and native.get('pid')==report.get('pid') and native.get('owner_sid')==report.get('owner_sid')
        and native.get('process_created_filetime')==report.get('process_created_filetime')
        and native.get('cpu_affinity_mask')==report.get('controls',{}).get('cpu_affinity_mask')
        and type(native.get('cpu_affinity_mask')) is int and native['cpu_affinity_mask'].bit_count()==4
        and native.get('priority_class')=='BELOW_NORMAL','native_cpu_identity_required')
    history=report.get('observed_owned_members');c.require(type(history) is list and 1<=len(history)<=4096,'all_native_members_required')
    for member in history:
        c.require(type(member) is dict and set(member)=={'pid','owner_sid','process_created_filetime'}
            and type(member['pid']) is int and member['pid']>0 and type(member['process_created_filetime']) is int
            and member['process_created_filetime']>0 and member['owner_sid']==report['owner_sid'],'native_member_changed')
    c.require(any(m['pid']==report['pid'] and m['process_created_filetime']==report['process_created_filetime'] for m in history),'native_leader_missing')
    c.require(c.sha(report['migration-result.json'].get('sha256')) and c.fingerprint(leaf)==report['migration-result.json']['sha256'],
        'raw_worker_result_pin_changed')
    c.validate_result(leaf,plan)
    return {'state':'windows_checkpoint_migrated_and_cpu_cleanup_verified','durable_checkpoint':leaf['durable_checkpoint'],
        'training_run_id':c.RUN,'source_cpu_report_sha256':c.CPU_REPORT_SHA,'runtime_manifest_sha256':c.RUNTIME_SHA,
        'same_lab_four_attempts_preserved':True,'new_migration_cost_seconds':report['elapsed_wall_seconds'],
        'rng_bytes_preserved':True,'rng_restored':False,'training_resume_authorized':False,'confidence':None}


def execute():
    context=prepare()  # No process or output can precede actual evidence.
    c.require(os.name=='nt','windows_required');support=context['modules']['support']
    with same_lab_run_lock(),support.execution_lock():
        context=prepare();source_pins_unchanged(context)
        ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        signature=c.fingerprint({'registration':REGISTRATION_SHA,'plan':context['plan'],'history':context['history']['sha256']})
        marker=ROOT/(signature+'.claim.json');job=str(uuid4());cwd=ROOT/job
        # A failure/cancel retains the claim and cost. No unchanged replay.
        with marker.open('x',encoding='utf8') as stream:json.dump({'job_id':job,'signature':signature,'created_at':time.time()},stream)
        cwd.mkdir();return execute_owned(job,cwd,context)


def execute_owned(job,cwd,context):
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness import local_gpu_job as members
    runtime=context['modules']['runtime'];support=context['modules']['support'];registration=context['registration']
    path=QA/(job+'.json');started=time.monotonic();child=None;history={};interruption=None;error=None
    report={'schema_version':1,'job_id':job,'cwd':str(cwd),'state':'preparing','execution_attempted':False,
        'parent_source_sha256':registration['sources']['parent']['sha256'],'registration_sha256':REGISTRATION_SHA,
        'plan':context['plan'],'history_before':context['history'],'cleanup_verified':None,'overall_verified':False,
        **{k:False for k in ('gpu_used','gpu_queried','training_started','training_resume_authorized','run_ledger_modified')}}
    def observe():
        current=members.observe_job_members(child);members.remember_members(history,current)
        report['observed_owned_members']=[v.value() for _,v in sorted(history.items())];write(path,report);return current
    write(path,report)
    try:
        for name,raw in [('lab450-cpu-report.json',context['lab_raw']),('fresh-windows-fit.json',context['fit_raw']),('protected-transfer.json',context['transfer_raw'])]:
            with (cwd/name).open('xb') as stream:stream.write(raw)
        manifest={'registration':registration,'plan':context['plan']};write(cwd/'manifest.json',manifest)
        runtime.check_host(runtime.host_resources(cwd),admission=True)
        child=_WindowsJob();environment=support.environment(cwd);environment['CUDA_VISIBLE_DEVICES']=''
        worker=PROJECT/registration['sources']['worker']['path'];args=[str(Path(sys._base_executable).resolve()),'-I','-S','-B',str(worker),
            '--execute','--manifest',str(cwd/'manifest.json'),'--contract-sha256',registration['sources']['contract']['sha256']]
        source_pins_unchanged(context);child.start(args,environment,cwd,8192);report.update(child.evidence)
        controls=support.own_controls(child);report['controls']=controls
        c.require(child.evidence['pid'] in {m.pid for m in observe()},'suspended_owned_leader_required')
        owner={k:child.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
        owner.update(job_id=job,gpu_uuid=None,job_memory_max_bytes=8*1024**3,cpu_affinity_mask=controls['cpu_affinity_mask'],priority_class_value=controls['priority_class_value'])
        write(cwd/'owner-context.json',owner);runtime.check_host(runtime.host_resources(cwd),admission=True);source_pins_unchanged(context)
        report.update(execution_attempted=True,state='running_owned_cpu');write(path,report);child.resume();deadline=time.monotonic()+c.TIMEOUT
        while True:
            code=child.poll()
            if code is not None:report['exit_code']=code;break
            if time.monotonic()>=deadline:raise ValueError('dfine_windows_migration_timeout')
            observe();runtime.check_host(runtime.host_resources(cwd))
            for name in ('migration-result.json','migration-failure.json','migration-progress.json'):
                p=cwd/name
                if p.exists() and p.stat().st_size>1024**2:raise ValueError('dfine_windows_migration_output_limit')
            time.sleep(.1)
        c.require(type(code) is int and code==0,'cpu_worker_failed')
    except BaseException as failure:
        error=failure;report['parent_error_type']=type(failure).__name__
        report['error_code']=str(failure) if type(failure) is ValueError and re.fullmatch(r'dfine_windows_migration_[a-z0-9_]+',str(failure)) else None
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finally:
        try:
            if child is not None and child.job:observe()
        except BaseException as failure:report['final_member_observation_error_type']=type(failure).__name__
        # Retain independent actual basic cleanup even artifact/source reads fail.
        try:report.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as failure:report.update(cleanup_verified=False,cleanup_error_type=type(failure).__name__)
        for name in ('migration-result.json','migration-failure.json','migration-progress.json'):
            try:
                p=cwd/name;report[name]=None
                if p.exists():
                    raw=c.bounded_raw(p,limit=1024**2);report[name]={'path':str(p),'sha256':c.digest(raw),'value':c.parse(raw)}
            except BaseException as failure:report[name+'_readback_error_type']=type(failure).__name__
        try:
            source_pins_unchanged(context);report['source_pins_unchanged']=True
            report['history_after']=c.validate_history(c.bounded_raw(LEDGER,limit=2*1024**2),context['source'])
        except BaseException as failure:report['source_readback_error_type']=type(failure).__name__
        report['elapsed_wall_seconds']=time.monotonic()-started
        try:
            c.require(error is None,'owned_cpu_operation_failed')
            candidate={**report,'state':'windows_checkpoint_migrated_and_cpu_cleanup_verified','overall_verified':True}
            report['qualification']=validate_success(candidate,context=context);report.update(state=candidate['state'],overall_verified=True)
        except BaseException as failure:
            report.update(state='windows_migration_not_qualified',overall_verified=False,qualification_error_type=type(failure).__name__)
        write(path,report)
    if interruption is not None:raise interruption
    return {'path':str(path),'sha256':c.digest(c.bounded_raw(path)),'state':report['state'],'overall_verified':report['overall_verified']}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);group=p.add_mutually_exclusive_group()
    group.add_argument('--execute',action='store_true');group.add_argument('--inspect-plan',action='store_true');a=p.parse_args(argv)
    if not a.execute and not a.inspect_plan:print(json.dumps({'state':'not_executed','torch_imported':False,'gpu_used':False}));return 0
    try:result=execute() if a.execute else inspect_plan()
    except BaseException as error:
        print(json.dumps({'state':'not_started_or_interrupted','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and str(error).startswith('dfine_windows_migration_') else None}));return 2
    print(json.dumps(result,ensure_ascii=False));return 0 if not a.execute or result['overall_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
