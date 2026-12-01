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
from mnc_harness import dfine_windows_checkpoint_migration_v5 as c

ROOT=PROJECT/'runtime/dfine-windows-checkpoint-migration-v5'
QA=PROJECT/'qa-output/dfine-windows-checkpoint-migration-v5'
REGISTRATION=PROJECT/'configs/dfine-windows-checkpoint-migration-v5.json'
# Trusted application registration only, after review. Never supplied by a
# model, HTTP request, a successful probe boolean, or arbitrary CLI path.
REGISTRATION_SHA=None
LEDGER=PROJECT/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json'
ENV=PROJECT/'runtime/environments/dfine-cuda-cp312-v1'
MANIFEST=ENV/'installed-runtime-manifest.json'
PYTHON_SHA='b847bb9f4e48c19f585c8bf7d8b355f3f8c6d2125717ece9c9d7e16fb9f09de8'
_CONTROL=None


def publication_evidence(state):
    return {'publisher_sha256':c.FROZEN_SOURCES['mnc_harness/dfine_windows_control_publish.py'],
        'budget_seconds':.5,'completed_calls':state['completed'],'failed_calls':state['failed'],
        'total_retries':state['retries'],'maximum_publication_seconds':state['maximum'],
        'retry_winerrors':dict(state['codes']),'last_by_kind':dict(state['last']),
        'sample_values_regenerated':False,'immutable_payload_or_source_modified':False}


def write(path,value):
    state=_CONTROL;path=Path(path)
    if state is not None and (path==state['cwd']/'parent-control-heartbeat.json' or path==QA/(state['job_id']+'.json')):
        if path.parent==QA:value={**value,'control_publication':publication_evidence(state),'publication_snapshot_excludes_current_report_call':True}
        def fresh():
            if state['live'] and state['sampler'] is not None:state['sampler'].assert_fresh()
            else:state['runtime'].check_host(state['runtime'].host_resources(state['cwd']))
        try:
            result=state['publisher'].publish_control(path,value,cwd=state['cwd'],job_id=state['job_id'],qa_directory=QA,check_fresh=fresh)
        except BaseException as error:
            state['failed']+=1;raise
        state['completed']+=1;state['retries']+=result['retries'];state['maximum']=max(state['maximum'],result['elapsed_seconds'])
        for code in result['retry_winerrors']:state['codes'][str(code)]=state['codes'].get(str(code),0)+1
        state['last'][result['kind']]=result;return result
    raw=c.canonical(value);temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def metadata_modules():
    for relative,pin in c.FROZEN_SOURCES.items():c.bounded_raw(PROJECT/relative,pin,512*1024)
    return {name:c.load_verified(PROJECT/relative,c.FROZEN_SOURCES[relative],'_windows_cpu_migration_'+name)
        for name,relative in [('lab','mnc_harness/dfine_observability_recovery.py'),
            ('guard','mnc_harness/lab_owned_worker_reap_guard.py'),('runtime','mnc_harness/dfine_windows_runtime.py'),
            ('support','tools/run-patchcore-local-feature-smoke-v3.py'),('parent_guard','mnc_harness/dfine_windows_parent_guard.py'),
            ('control_publish','mnc_harness/dfine_windows_control_publish.py')]}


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


def validate_parent_guard(report,leaf,context):
    registration=context['registration'];history=report['observed_owned_members']
    guard=context['modules']['parent_guard'];proof=report.get('parent_guard') or {};worker=leaf.get('parent_guard') or {}
    header=proof.get('header');guard.validate_header(header)
    c.require(header['job_id']==report['job_id'] and header['cwd']==report['cwd']
        and header['parent_source_sha256']==registration['sources']['parent']['sha256'] and header['registration_sha256']==REGISTRATION_SHA
        and header['child']=={k:report[k] for k in ('pid','owner_sid','process_created_filetime')}
        and proof.get('readonly_native_sampling') is True and proof.get('child_io_duration_is_resource_gap') is False
        and type(proof.get('checks')) is int and proof['checks']>=1
        and guard.finite(proof.get('observed_max_gap_seconds')) and 0<=proof['observed_max_gap_seconds']<=guard.GAP
        and proof.get('final_freshness_checked') is True and guard.finite(proof.get('final_check_monotonic')),
        'actual_parent_native_guard_required')
    guard.validate_heartbeat(proof['first'],header,now=proof['first']['sampled_monotonic'])
    guard.validate_heartbeat(proof['last'],header,now=proof['final_check_monotonic'],previous_sequence=proof['checks'])
    c.require(proof['first']['sequence']==1 and proof['last']['sequence']==proof['checks']
        and type(proof.get('observed_owned_members')) is list and all(row in history for row in proof['observed_owned_members'])
        and worker.get('header')==header and type(worker.get('observed_sequence')) is int
        and 1<=worker['observed_sequence']<=proof['checks'] and worker.get('inter_io_elapsed_is_resource_gap') is False
        and worker.get('last_heartbeat',{}).get('sequence')==worker['observed_sequence']
        and type(worker.get('direct_native_checks')) is int and worker['direct_native_checks']>=1
        and guard.finite(worker.get('maximum_direct_check_duration_seconds')) and 0<=worker['maximum_direct_check_duration_seconds']<=guard.GAP,
        'child_parent_guard_freshness_required')
    guard.validate_heartbeat(worker['last_heartbeat'],header,now=worker['last_heartbeat']['sampled_monotonic'],previous_sequence=worker['observed_sequence'])
    c.require(proof['first']['sampled_monotonic']<=worker['last_heartbeat']['sampled_monotonic']<=proof['last']['sampled_monotonic']
        <=proof['final_check_monotonic'] and (proof['checks']!=1 or proof['first']==proof['last']),
        'actual_parent_guard_time_order_required')


def validate_publication(value):
    c.require(type(value) is dict and value.get('publisher_sha256')==c.FROZEN_SOURCES['mnc_harness/dfine_windows_control_publish.py']
        and type(value.get('budget_seconds')) is float and value['budget_seconds']==.5
        and type(value.get('completed_calls')) is int and value['completed_calls']>=1
        and type(value.get('failed_calls')) is int and value['failed_calls']==0
        and type(value.get('total_retries')) is int and value['total_retries']>=0
        and type(value.get('maximum_publication_seconds')) in (int,float) and 0<=value['maximum_publication_seconds']<=.5
        and type(value.get('retry_winerrors')) is dict and set(value['retry_winerrors'])<={'5'}
        and all(type(n) is int and n>=0 for n in value['retry_winerrors'].values())
        and sum(value['retry_winerrors'].values())==value['total_retries']
        and value.get('sample_values_regenerated') is False and value.get('immutable_payload_or_source_modified') is False,
        'bounded_control_publication_required')
    rows=value.get('last_by_kind');c.require(type(rows) is dict and set(rows)=={'heartbeat','report'},'control_publication_kinds_required')
    for kind,row in rows.items():
        c.require(type(row) is dict and row.get('kind')==kind and row.get('budget_seconds')==.5
            and type(row.get('elapsed_seconds')) in (int,float) and 0<=row['elapsed_seconds']<=value['maximum_publication_seconds']
            and type(row.get('retries')) is int and 0<=row['retries']<=64 and type(row.get('attempts')) is int
            and row['attempts']==row['retries']+1 and row.get('retry_winerrors')==[5]*row['retries']
            and row.get('atomic_publish_succeeded') is True and row.get('same_prepared_temporary') is True
            and row.get('sample_values_regenerated') is False and row.get('immutable_payload_or_source_modified') is False,
            'completed_control_publish_call_required')


def validate_execution(report, *, context):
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
    validate_parent_guard(report,leaf,context)
    validate_publication(report.get('control_publication'))
    c.require(report.get('publication_snapshot_excludes_current_report_call') is True,'publication_snapshot_scope_required')
    return {'state':'windows_checkpoint_migrated_and_cpu_cleanup_verified','durable_checkpoint':leaf['durable_checkpoint'],
        'training_run_id':c.RUN,'source_cpu_report_sha256':c.CPU_REPORT_SHA,'runtime_manifest_sha256':c.RUNTIME_SHA,
        'same_lab_four_attempts_preserved':True,'new_migration_cost_seconds':report['elapsed_wall_seconds'],
        'rng_bytes_preserved':True,'rng_restored':False,'training_resume_authorized':False,'confidence':None}


def validate_success(report, *, context):
    qualified=validate_execution(report,context=context)
    path=ROOT/report['job_id']/'control-publication-receipt.json';value=c.parse(c.bounded_raw(path,limit=65536))
    c.require(value.get('schema_version')==1 and type(value.get('schema_version')) is int
        and value.get('purpose')=='completed_windows_control_report_publication_v1' and value.get('job_id')==report['job_id']
        and value.get('report_sha256')==c.fingerprint(report)
        and value.get('parent_source_sha256')==context['registration']['sources']['parent']['sha256']
        and value.get('registration_sha256')==REGISTRATION_SHA and value.get('cleanup_verified') is True
        and type(value.get('remaining_processes')) is int and value['remaining_processes']==0,'final_control_publication_receipt_required')
    validate_publication(value.get('control_publication'))
    c.require(value['control_publication']['completed_calls']==report['control_publication']['completed_calls']+1
        and value['control_publication']['last_by_kind']['heartbeat']==report['control_publication']['last_by_kind']['heartbeat']
        and value['control_publication']['total_retries']>=report['control_publication']['total_retries'],
        'final_control_publication_counter_required')
    return {**qualified,'control_publication_receipt_sha256':c.fingerprint(value)}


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
    global _CONTROL
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness import local_gpu_job as members
    runtime=context['modules']['runtime'];support=context['modules']['support'];registration=context['registration']
    path=QA/(job+'.json');started=time.monotonic();child=None;history={};interruption=None;error=None;sampler=None
    report={'schema_version':1,'job_id':job,'cwd':str(cwd),'state':'preparing','execution_attempted':False,
        'parent_source_sha256':registration['sources']['parent']['sha256'],'registration_sha256':REGISTRATION_SHA,
        'plan':context['plan'],'history_before':context['history'],'cleanup_verified':None,'overall_verified':False,
        **{k:False for k in ('gpu_used','gpu_queried','training_started','training_resume_authorized','run_ledger_modified')}}
    _CONTROL={'publisher':context['modules']['control_publish'],'runtime':runtime,'cwd':cwd,'job_id':job,'sampler':None,'live':False,
        'completed':0,'failed':0,'retries':0,'maximum':0.,'codes':{},'last':{}}
    def observe():
        if sampler is not None:members.remember_members(history,tuple(sampler.observed_members.values()))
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
        guard=context['modules']['parent_guard']
        header=guard.make_header(job_id=job,cwd=cwd,owner=owner,parent_identity=guard.current_identity(child.api),
            parent_source_sha256=registration['sources']['parent']['sha256'],registration_sha256=REGISTRATION_SHA,controls=controls)
        write(cwd/'manifest.json',{**manifest,'parent_guard':header})
        sampler=guard.ParentSampler(child,runtime,members,header,cwd,write);sampler.sample();report['parent_guard']=sampler.evidence()
        _CONTROL['sampler']=sampler;_CONTROL['live']=True
        report['job_memory_max_bytes']=sampler.latest['native_controls']['job_memory_max_bytes']
        report.update(execution_attempted=True,state='running_owned_cpu');write(path,report);sampler.assert_fresh();child.resume();deadline=time.monotonic()+c.TIMEOUT
        while True:
            sampler.assert_fresh()
            code=child.poll()
            if code is not None:sampler.assert_fresh(final=True);report['exit_code']=code;break
            if time.monotonic()>=deadline:raise ValueError('dfine_windows_migration_timeout')
            sampler.sample();report['parent_guard']=sampler.evidence();observe();sampler.assert_fresh()
            for name in ('migration-result.json','migration-failure.json','migration-progress.json'):
                p=cwd/name
                if p.exists() and p.stat().st_size>1024**2:raise ValueError('dfine_windows_migration_output_limit')
            time.sleep(.1)
        c.require(type(code) is int and code==0,'cpu_worker_failed')
    except BaseException as failure:
        error=failure;report['parent_error_type']=type(failure).__name__
        report['parent_error_diagnostic']=parent_error_diagnostic(failure)
        report['error_code']=str(failure) if type(failure) is ValueError and re.fullmatch(r'dfine_windows_migration_[a-z0-9_]+',str(failure)) else None
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finally:
        if sampler is not None:report['parent_guard']=sampler.evidence()
        try:
            if child is not None and child.job:observe()
        except BaseException as failure:report['final_member_observation_error_type']=type(failure).__name__
        # Retain independent actual basic cleanup even artifact/source reads fail.
        try:report.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as failure:report.update(cleanup_verified=False,cleanup_error_type=type(failure).__name__)
        # The frozen cleanup closes its own Job handles in finally even when
        # absence remains unknown. No further worker execution is authorized.
        # Retain a failure report using host-only publication after that attempt.
        _CONTROL['live']=False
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
        report['control_publication']=publication_evidence(_CONTROL);report['publication_snapshot_excludes_current_report_call']=True
        try:
            c.require(error is None,'owned_cpu_operation_failed')
            candidate={**report,'state':'windows_checkpoint_migrated_and_cpu_cleanup_verified','overall_verified':True}
            report['qualification']=validate_execution(candidate,context=context);report.update(state=candidate['state'],overall_verified=True)
        except BaseException as failure:
            report.update(state='windows_migration_not_qualified',overall_verified=False,qualification_error_type=type(failure).__name__)
        write(path,report)
        if report['overall_verified']:
            receipt={'schema_version':1,'purpose':'completed_windows_control_report_publication_v1','job_id':job,
                'report_sha256':c.digest(c.bounded_raw(path)),'parent_source_sha256':registration['sources']['parent']['sha256'],
                'registration_sha256':REGISTRATION_SHA,'cleanup_verified':True,'remaining_processes':0,
                'control_publication':publication_evidence(_CONTROL)}
            with (cwd/'control-publication-receipt.json').open('xb') as stream:
                stream.write(c.canonical(receipt));stream.flush();os.fsync(stream.fileno())
    if interruption is not None:raise interruption
    return {'path':str(path),'sha256':c.digest(c.bounded_raw(path)),'state':report['state'],'overall_verified':report['overall_verified']}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);group=p.add_mutually_exclusive_group()
    group.add_argument('--execute',action='store_true');group.add_argument('--inspect-plan',action='store_true');a=p.parse_args(argv)
    if not a.execute and not a.inspect_plan:print(json.dumps({'state':'not_executed','torch_imported':False,'gpu_used':False}));return 0
    try:result=execute() if a.execute else inspect_plan()
    except BaseException as error:
        print(json.dumps({'state':'not_started_or_interrupted','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and str(error).startswith('dfine_windows_migration_') else None,
            'diagnostic':parent_error_diagnostic(error)}));return 2
    print(json.dumps(result,ensure_ascii=False));return 0 if not a.execute or result['overall_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
