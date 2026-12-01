"""Fixed LAB450 -> local byte-only transfer. Default inert; actual V2 fit pinned.

Root opts in after the separately reviewed Windows fresh fit. No arbitrary host,
credential, remote path, command, source override, resume or model CLI exists.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import sys
import time
from types import ModuleType
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
CORE=PROJECT/'mnc_harness/dfine_checkpoint_transfer_v3.py'
CORE_SHA='7dd6c8281a8b694776f1cfd632d32229eea142032823a23829261bb8128867ad'
if hashlib.sha256(CORE.read_bytes()).hexdigest()!=CORE_SHA:raise ValueError('checkpoint_transfer_core_changed_before_import')
if str(PROJECT) not in sys.path:sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_checkpoint_transfer_v3 as c

ROOT=PROJECT/'runtime/dfine-checkpoint-transfer-450-v3'
QA=PROJECT/'qa-output/dfine-checkpoint-transfer-450-v3'
PLAN=PROJECT/'runtime/dfine-development/local-windows-source-450-v1/transfer-plan.json'
CPU_REPORT=PROJECT/'qa-output/dfine-observability-generation/00000000-0000-4000-8000-2f522fcf6d72.json'
WORKER=PROJECT/'tools/download-dfine-checkpoint-450-v3.py'
WORKER_SHA='8ba67b52906bf1af3d25cacd475bb6e47b1e0ef9930df33d270584b0b71f474c'
PARENT_TIMEOUT=330
FAILED_REPORT=PROJECT/'qa-output/dfine-checkpoint-transfer-450-v2/00000000-0000-4000-8000-c8372953f2e3.json'
FAILED_REPORT_SHA='11f127a540a2b527729521f2986f09b5f4a3b351247c70e1e0113c617da91d13'
FAILED_PART=PROJECT/'runtime/dfine-checkpoint-transfer-450-v2/00000000-0000-4000-8000-c8372953f2e3/checkpoint-00000000-0000-4000-8000-c8372953f2e3.part'
FAILED_PART_BYTES=650379264
LOCAL_POSTTIMEOUT=PROJECT/'qa-output/dfine-checkpoint-transfer-450-v2/310521f6-post-timeout-local-cleanup.json'
LOCAL_POSTTIMEOUT_SHA='789b113209705ed3868a7d1aecece7d5287ca0a5e224f2a28d97e482262b1751'
# Exact source/report registration after a real Windows fit. No bool/CLI bypass.
FIT_ADMISSION={
 'parent':{'path':str(PROJECT/'tools/run-dfine-local-fit-v2.py'),'sha256':'b366ec087bc9bc0e9e3b1e9659c722e6c40ba31d7ec90ef3748d4b139f5d4353'},
 'report':{'path':str(PROJECT/'qa-output/dfine-local-fit-v2/00000000-0000-4000-8000-3e8aa7cc9a8d.json'),'sha256':'7f519b7c93a53a6e182e8f09dd15183eb283b1ae1e8608b9270850bd12082523'},
 'validator_source':{'path':str(PROJECT/'mnc_harness/dfine_windows_fit_contract_v2.py'),'sha256':'587136a83075cb9eda00395b1bfc7ab5b844b75c02de7ff6f322c09c7d04cbea'}}
PYTHON=Path(sys._base_executable).resolve()
PYTHON_SHA='b847bb9f4e48c19f585c8bf7d8b355f3f8c6d2125717ece9c9d7e16fb9f09de8'
DLLS={'python3.dll':'fe6a4470d1f6bad6a2bfeb7258884b94538a21a508cf8a23e4ca3ec74962ce49',
 'python312.dll':'2b6fffde96cf24a57fca642aaefd5788816ab5ef8624ea63b722cbceb94d49b1',
 'vcruntime140.dll':'d5e4d9a3e835fa679450145d6a7d94e36573a509317111904d9b3712c30d9066',
 'vcruntime140_1.dll':'1f2d41c4aa5db0bc33ebf7b66d72943a817d7ce6cbe880502a9403823633093f'}
SOURCES={
 'tools/run-lab-cuda-smoke.py':'b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1',
 'tools/check-lab-resources.py':'eb05b74a81df263f23c5e93c88c5a7b8600270adb359045b56b70303e79a88cf',
 'tools/run-patchcore-local-feature-smoke-v3.py':'1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b',
 'mnc_harness/process_runner.py':'320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6',
 'mnc_harness/local_gpu_job.py':'7bcd7c991368d0e36b2b7621164f46fe9b9ffafb8c6f13ca9943d28336058fde',
 'mnc_harness/lab_guard.py':'3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659'}
DEPENDENCIES=PROJECT/'qa-output/dfine-parent-dependencies.json'
DEPENDENCIES_SHA='93d624b1c411699c12acd1de77eb98c8aefb608dffcc3d9965aeae060d4360a9'
VERSIONS={'paramiko':'4.0.0','bcrypt':'5.0.0','cffi':'2.1.1','cryptography':'50.0.2','invoke':'3.0.3','pycparser':'3.11','pynacl':'1.6.2'}


def sha(path):return c.digest(c.read(path,32*1024**2))
def load(path,pin,name):
    if pin is None:raise ValueError('checkpoint_transfer_source_not_registered')
    raw=c.read(path,4*1024**2,pin);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m
def save(path,value):
    temporary=c.plain(path).with_name(Path(path).name+'.'+uuid4().hex+'.tmp');c.write_new(temporary,value);temporary.replace(path)


def qualification():
    if (type(FIT_ADMISSION) is not dict or set(FIT_ADMISSION)!={'parent','report','validator_source'}
            or any(type(p) is not dict or set(p)!={'path','sha256'} or not c.SHA.fullmatch(p.get('sha256','')) for p in FIT_ADMISSION.values())):
        raise ValueError('checkpoint_transfer_fresh_windows_fit_not_registered')
    for p in FIT_ADMISSION.values():c.read(p['path'],4*1024**2,p['sha256'])
    report=c.parse(c.read(FIT_ADMISSION['report']['path'],4*1024**2,FIT_ADMISSION['report']['sha256']))
    validator=load(Path(FIT_ADMISSION['validator_source']['path']),FIT_ADMISSION['validator_source']['sha256'],'_fixed_transfer_fit_validator')
    # This is an explicitly pinned concrete function, never an injected callback.
    validator.validate_actual_fit_report(report,expected_parent_sha256=FIT_ADMISSION['parent']['sha256'])
    return FIT_ADMISSION['report']


def source_metadata():
    """Read-only metadata seam, usable while fresh-fit admission remains closed."""
    if CORE_SHA is None or WORKER_SHA is None:raise ValueError('checkpoint_transfer_source_profile_not_registered')
    c.read(CORE,256*1024,CORE_SHA);c.read(WORKER,256*1024,WORKER_SHA)
    for relative,pin in SOURCES.items():c.read(PROJECT/relative,2*1024**2,pin)
    if PYTHON!=Path(sys.base_prefix)/'python.exe' or sha(PYTHON)!=PYTHON_SHA:
        raise ValueError('checkpoint_transfer_direct_base_python_changed')
    if {p.name for p in PYTHON.parent.glob('*.dll')}!=set(DLLS) or any(sha(PYTHON.parent/name)!=pin for name,pin in DLLS.items()):
        raise ValueError('checkpoint_transfer_base_dlls_changed')
    dependencies=c.parse(c.read(DEPENDENCIES,256*1024,DEPENDENCIES_SHA))
    if ({r['name']:r['version'] for r in dependencies['packages']}!=VERSIONS
            or c.digest(c.read(PROJECT/'requirements/dfine-parent-ssh.lock.txt'))!=dependencies['ssh_lock_sha256']
            or c.digest(c.read(PROJECT/'qa-output/dfine-parent-ssh-install.json'))!=dependencies['install_report_sha256']):
        raise ValueError('checkpoint_transfer_parent_dependency_record_changed')
    ctx=c.expected_context(c.read(PLAN,65536,c.PLAN_SHA),c.read(CPU_REPORT,4*1024**2,c.CPU_REPORT_SHA),PROJECT)
    return ctx


def prior_timeout_lineage():
    if LOCAL_POSTTIMEOUT is None or LOCAL_POSTTIMEOUT_SHA is None:raise ValueError('checkpoint_transfer_posttimeout_local_cleanup_not_registered')
    original_raw=c.read(FAILED_REPORT,4*1024**2,FAILED_REPORT_SHA);original=c.parse(original_raw)
    raw=c.read(LOCAL_POSTTIMEOUT,128*1024,LOCAL_POSTTIMEOUT_SHA);local=c.parse(raw)
    if (original.get('job_id')!='00000000-0000-4000-8000-c8372953f2e3' or original.get('error_code')!='checkpoint_transfer_private_job_timeout'
            or original.get('cleanup_verified') is not True or type(original.get('remaining_processes')) is not int or original['remaining_processes']!=0
            or original.get('overall_verified') is not False or original.get('source_pins_unchanged') is not True
            or original.get('transfer-result.json') is not None or original.get('transfer-failure.json') is not None
            or local.get('schema_version')!=1 or local.get('purpose')!='actual_local_posttimeout_owned_process_and_socket_absence'
            or local.get('source_report_sha256')!=FAILED_REPORT_SHA or local.get('source_job_id')!=original['job_id']
            or Path(local.get('source_report_path',''))!=FAILED_REPORT
            or local.get('recorded_job_cleanup_verified') is not True or type(local.get('recorded_remaining_processes')) is not int or local['recorded_remaining_processes']!=0
            or local.get('all_recorded_instances_absent') is not True or local.get('all_recorded_pid_tcp_sockets_absent') is not True
            or local.get('remote_ssh_close_confirmed','missing') is not None
            or any(local.get(key) is not False for key in ('remote_processes_signalled','GPU_queried','original_partial_file_modified'))):
        raise ValueError('checkpoint_transfer_actual_posttimeout_lineage_required')
    members=local.get('members');expected=original.get('observed_owned_members')
    if (type(members) is not list or type(expected) is not list or len(members)!=len(expected) or not members
            or [{k:row.get(k) for k in ('pid','owner_sid')}|{'process_created_filetime':row.get('recorded_process_created_filetime')} for row in members]!=expected
            or any(row.get('current_process_created_filetime','missing') is not None or row.get('current_pid_alive') is not False
                or row.get('recorded_instance_alive') is not False or type(row.get('pid_tcp_connection_count')) is not int or row['pid_tcp_connection_count']!=0 for row in members)):
        raise ValueError('checkpoint_transfer_all_posttimeout_members_and_sockets_absent_required')
    part=c.plain(FAILED_PART);before=part.lstat()
    if not c.stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=FAILED_PART_BYTES:
        raise ValueError('checkpoint_transfer_old_partial_must_be_preserved')
    if c.key(part.lstat())!=c.key(before):raise ValueError('checkpoint_transfer_old_partial_identity_changed')
    return {'failed_report':{'path':str(FAILED_REPORT),'sha256':FAILED_REPORT_SHA,'bytes':len(original_raw),'value':original},
        'posttimeout_local_cleanup':{'path':str(LOCAL_POSTTIMEOUT),'sha256':LOCAL_POSTTIMEOUT_SHA,'bytes':len(raw),'value':local},
        'partial':{'path':str(FAILED_PART),'bytes':FAILED_PART_BYTES,'identity':list(c.key(before)),'reused':False},
        'prior_elapsed_wall_seconds':original['elapsed_wall_seconds'],'prior_ssh_close_confirmed':None,'fresh_stream_required':True}


def metadata():
    fit=qualification()  # Blocks before credentials, process creation or outputs.
    prior_timeout_lineage()
    return source_metadata(),fit


def profile(fit):
    return {'purpose':c.PURPOSE,'transfer_plan_sha256':c.PLAN_SHA,'source_cpu_report_sha256':c.CPU_REPORT_SHA,
        'fresh_fit_report':fit,'core_sha256':CORE_SHA,'worker_sha256':WORKER_SHA,'sources':SOURCES,
        'python_sha256':PYTHON_SHA,'parent_dependencies_sha256':DEPENDENCIES_SHA,'cpu_count':4,'job_memory_max_bytes':c.JOB_MEMORY,
        'rate_limit_bytes_per_second':c.RATE,'timeout_seconds':c.TIMEOUT,'remote_host_reserve_bytes':32*1024**3,
        'parent_timeout_seconds':PARENT_TIMEOUT,'prior_timeout_report_sha256':FAILED_REPORT_SHA,
        'posttimeout_local_cleanup_sha256':LOCAL_POSTTIMEOUT_SHA,'prior_partial_reuse_allowed':False,
        'remote_memory_psi_max':.5,'local_host_reserve_bytes':c.HOST_RESERVE,'disk_reserve_bytes':c.DISK_RESERVE,
        'checkpoint_deserialization_allowed':False,'migration_authorized':False,'filesystem_network_os_sandbox_claimed':False}


def validate_actual_transfer_report(report, *, expected_parent_sha256):
    """Read-only concrete replay; caller separately pins original report bytes.

    Returns the original published path/SHA/size/identity, without granting
    migration or model authority and without re-reading the payload contents.
    """
    context,fit=metadata()
    if (type(report) is not dict or type(expected_parent_sha256) is not str or not c.SHA.fullmatch(expected_parent_sha256) or sha(Path(__file__))!=expected_parent_sha256
            or report.get('profile')!=profile(fit) or report.get('worker_sha256')!=WORKER_SHA
            or report.get('prior_timeout_lineage')!=prior_timeout_lineage()
            or report.get('transfer-failure.json') is not None or any(k.endswith('_error_type') or k in ('error_type','error_code') for k in report)):
        raise ValueError('checkpoint_transfer_registered_report_required')
    try:valid_job=type(report.get('job_id')) is str and str(c.UUID(report['job_id']))==report['job_id']
    except (ValueError,TypeError,AttributeError):valid_job=False
    if not valid_job:raise ValueError('checkpoint_transfer_original_job_uuid_required')
    cwd=ROOT/report.get('job_id','');artifact=report.get('transfer-result.json',{})
    if (cwd.parent!=ROOT or str(cwd)!=report.get('cwd') or Path(artifact.get('path',''))!=cwd/'transfer-result.json'
            or artifact.get('sha256')!=c.digest(c.canonical(artifact.get('value')))):
        raise ValueError('checkpoint_transfer_original_leaf_bytes_required')
    published=c.validate_receipt(report,context,parent_sha=expected_parent_sha256,worker_sha=WORKER_SHA,fit_report_pin=fit)
    current=c.plain(published['path']).lstat()
    if (not c.stat.S_ISREG(current.st_mode) or current.st_nlink!=1 or current.st_size!=c.PAYLOAD_BYTES
            or list(c.key(current))!=published.get('identity')):
        raise ValueError('checkpoint_transfer_published_file_changed_after_child')
    return published


@contextmanager
def owner_lock():
    import msvcrt
    ROOT.mkdir(parents=True,exist_ok=True);p=c.plain(ROOT/'.transfer-owner.lock')
    with p.open('a+b') as stream:
        stream.seek(0,2)
        if stream.tell()==0:stream.write(b'0');stream.flush()
        stream.seek(0)
        try:msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise ValueError('checkpoint_transfer_owner_already_active') from None
        try:yield
        finally:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)


def reserve(index,signature,job):
    rows=c.parse(c.read(index,1024**2)) if index.exists() else {'schema_version':1,'attempts':[]}
    if rows.get('schema_version')!=1 or type(rows.get('attempts')) is not list:raise ValueError('checkpoint_transfer_attempt_ledger_invalid')
    if any(row.get('profile_sha256')==signature for row in rows['attempts']):
        raise ValueError('checkpoint_transfer_unchanged_attempt_preserved_no_retry')
    rows['attempts'].append({'job_id':job,'profile_sha256':signature,'state':'reserved','started_at':time.time()});save(index,rows)
    return rows


def execute():
    context,fit=metadata()
    if os.name!='nt':raise ValueError('checkpoint_transfer_windows_required')
    controls=load(PROJECT/'tools/run-patchcore-local-feature-smoke-v3.py',SOURCES['tools/run-patchcore-local-feature-smoke-v3.py'],'_transfer_owned_controls')
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness import local_gpu_job as members
    with owner_lock():
        QA.mkdir(parents=True,exist_ok=True);job=str(uuid4());cwd=ROOT/job;cwd.mkdir();index=ROOT/'attempt-index.json'
        signature=c.digest(c.canonical({'profile':profile(fit),'parent_sha256':sha(Path(__file__))}))
        attempts=reserve(index,signature,job)
        result=execute_owned(job,cwd,context,fit,controls,_WindowsJob,members)
        attempts['attempts'][-1].update(state=result['state'],report_sha256=result['sha256'],elapsed_wall_seconds=result['elapsed_wall_seconds'])
        save(index,attempts);return result


def execute_owned(job,cwd,context,fit,controls,job_factory,members):
    path=QA/(job+'.json');started=time.monotonic();child=None;history={};error=None;interruption=None
    report={'schema_version':1,'job_id':job,'cwd':str(cwd),'state':'created_not_connected','execution_attempted':False,
        'cleanup_verified':None,'overall_verified':False,'fresh_fit_report':fit,'profile':profile(fit),'parent_source_sha256':sha(Path(__file__)),
        'worker_sha256':WORKER_SHA,'job_memory_max_bytes':c.JOB_MEMORY,'checkpoint_deserialized':False,'model_imported':False,
        'prior_timeout_lineage':prior_timeout_lineage(),
        'gpu_used':False,'gpu_queried':False,'remote_files_modified':False,'training_ledger_modified':False}
    def observe():
        values=members.observe_job_members(child);members.remember_members(history,values)
        report['observed_owned_members']=[v.value() for _,v in sorted(history.items())];save(path,report);return values
    save(path,report)
    try:
        c.check_host(c.host_resources(cwd),remaining=c.PAYLOAD_BYTES,admission=True)
        if c.plain(context['plan']['payload']['local_destination']).exists():raise ValueError('checkpoint_transfer_existing_payload_preserved')
        request={'schema_version':1,'purpose':c.PURPOSE,'job_id':job,'context':context,'fresh_fit_report':fit,
            'prior_timeout_lineage':report['prior_timeout_lineage'],
            'parent_sha256':report['parent_source_sha256'],'core_sha256':CORE_SHA,'worker_sha256':WORKER_SHA,'source_pins':SOURCES}
        c.write_new(cwd/'request.json',request);child=job_factory();env=controls.environment(cwd);env['CUDA_VISIBLE_DEVICES']=''
        child.start([str(PYTHON),'-I','-S','-B',str(WORKER),'--execute','--request-sha256',sha(cwd/'request.json')],env,cwd,c.JOB_MEMORY//1024**2)
        report.update(child.evidence);report['controls']=controls.own_controls(child)
        if child.evidence['pid'] not in {v.pid for v in observe()}:raise ValueError('checkpoint_transfer_suspended_leader_missing')
        owner={k:child.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
        owner.update(job_id=job,job_memory_max_bytes=c.JOB_MEMORY,cpu_affinity_mask=report['controls']['cpu_affinity_mask'],priority_class_value=report['controls']['priority_class_value'])
        c.write_new(cwd/'owner-context.json',owner)
        report.update(state='running_readonly_transfer',execution_attempted=True);save(path,report);child.resume();deadline=time.monotonic()+PARENT_TIMEOUT
        while True:
            code=child.poll()
            if code is not None:report['exit_code']=code;break
            if time.monotonic()>deadline:raise ValueError('checkpoint_transfer_private_job_timeout')
            observe();c.check_host(c.host_resources(cwd));time.sleep(.1)
        if code!=0:raise ValueError('checkpoint_transfer_worker_failed')
    except BaseException as failure:
        error=str(failure) if type(failure) is ValueError and re.fullmatch(r'checkpoint_transfer_[a-z0-9_]+',str(failure)) else type(failure).__name__
        report.update(error_code=error,error_type=type(failure).__name__)
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finally:
        try:
            if child is not None and child.job:observe()
        except BaseException as failure:report['final_member_observation_error_type']=type(failure).__name__
        try:report.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as failure:report.update(cleanup_verified=False,cleanup_error_type=type(failure).__name__)
        for name in ('transfer-result.json','transfer-failure.json','publication-intent.json'):
            try:
                p=cwd/name
                if p.exists():raw=c.read(p,256*1024);report[name]={'path':str(p),'sha256':c.digest(raw),'value':c.parse(raw)}
            except BaseException as failure:report[name+'_readback_error_type']=type(failure).__name__
        try:metadata();report['source_pins_unchanged']=sha(Path(__file__))==report['parent_source_sha256']
        except BaseException as failure:report.update(source_pins_unchanged=False,source_readback_error_type=type(failure).__name__)
        report.update(state='checkpoint_bytes_transferred_and_cpu_cleanup_verified',overall_verified=True)
        try:
            if error is not None or 'final_member_observation_error_type' in report or report.get('transfer-failure.json') is not None:
                raise ValueError('checkpoint_transfer_attempt_failed')
            published=c.validate_receipt(report,context,parent_sha=report['parent_source_sha256'],worker_sha=WORKER_SHA,fit_report_pin=fit)
            if list(c.key(c.plain(published['path']).lstat()))!=published['identity']:
                raise ValueError('checkpoint_transfer_published_file_changed_after_child')
        except BaseException as failure:
            report.update(state='checkpoint_transfer_not_qualified',overall_verified=False,validation_error_type=type(failure).__name__)
        report['elapsed_wall_seconds']=time.monotonic()-started;save(path,report)
    if interruption is not None:raise interruption
    return {'path':str(path),'sha256':sha(path),'state':report['state'],'overall_verified':report['overall_verified'],'elapsed_wall_seconds':report['elapsed_wall_seconds']}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','network_used':False,'model_imported':False,'gpu_used':False}));return 0
    try:result=execute()
    except BaseException as failure:
        print(json.dumps({'state':'not_started_or_interrupted','error_type':type(failure).__name__,
            'error_code':str(failure) if type(failure) is ValueError and re.fullmatch(r'checkpoint_transfer_[a-z0-9_]+',str(failure)) else None}));return 2
    print(json.dumps(result));return 0 if result['overall_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
