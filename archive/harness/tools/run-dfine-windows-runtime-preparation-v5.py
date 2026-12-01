"""Reviewed CPU-only Windows D-FINE environment preparation owner.

No model imports or GPU queries. A separate preparation lock allows this CPU
recipe to run beside the already owned desktop GPU job, subject to host/disk
reserves. Only Root opts in; source pins initially close the recipe.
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
from types import ModuleType
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_runtime as runtime
ROOT=PROJECT/'runtime/dfine-windows-preparation-v5'
QA=PROJECT/'qa-output/dfine-windows-preparation-v5'
LOCK_ROOT=PROJECT/'runtime/dfine-windows-preparation-v1'
WORKER=PROJECT/'tools/install-dfine-windows-runtime-v5.py'
WORKER_SHA='7dcaa56605c3f6a6c9c1c5c28ca01da78463ab749ee301597e9852f3c1455a58'
RUNTIME_SHA='a920207e2aac10daa17906ed7f5761d9e3ba1b34a18be82fe2ea68a39f1a0c2d'
OWNED_MEMBERS_SOURCE=PROJECT/'mnc_harness/local_gpu_job.py'
OWNED_MEMBERS_SHA='7bcd7c991368d0e36b2b7621164f46fe9b9ffafb8c6f13ca9943d28336058fde'
NATIVE=PROJECT/'mnc_harness/process_runner.py'
NATIVE_SHA='320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'
PYTHON=Path(sys._base_executable).resolve()
PYTHON_SHA='b847bb9f4e48c19f585c8bf7d8b355f3f8c6d2125717ece9c9d7e16fb9f09de8'
SMOKE=PROJECT/'tools/run-patchcore-local-feature-smoke-v3.py'
SMOKE_SHA='1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b'
TIMEOUT=1800
PRIOR_REPORT=PROJECT/'qa-output/dfine-windows-preparation-v1/00000000-0000-4000-8000-cc1911bb654a.json'
PRIOR_REPORT_SHA='d66c272956beffa3ae0e47f451858a0173e17e71a9b36dc3de3177199f3b1d99'


def sha(path):return runtime.file_hash(path)
def write(path,value):
    temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temporary.open('xb') as stream:stream.write(runtime.canonical(value));stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)
def module(path,pin,name):
    if pin is None or sha(path)!=pin:raise ValueError('dfine_windows_preparation_source_unregistered_or_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(path.read_bytes(),str(path),'exec'),value.__dict__);return value


def metadata():
    if any(pin is None for pin in (WORKER_SHA,RUNTIME_SHA,OWNED_MEMBERS_SHA)):
        raise ValueError('dfine_windows_preparation_profile_not_registered')
    if PYTHON!=Path(sys.base_prefix)/'python.exe' or sha(PYTHON)!=PYTHON_SHA:
        raise ValueError('dfine_windows_preparation_direct_base_python_changed')
    runtime.verify_base_python()
    prior_failure()
    worker=module(WORKER,WORKER_SHA,'_fixed_dfine_windows_installer')
    if (worker.RUNTIME_SOURCE_SHA!=RUNTIME_SHA or worker.NATIVE_SOURCE_SHA!=NATIVE_SHA
            or sha(worker.RUNTIME_SOURCE)!=RUNTIME_SHA or sha(worker.LOCK)!=worker.LOCK_SHA
            or sha(worker.FROZEN)!=worker.FROZEN_SHA or sha(worker.PLANNER)!=worker.PLANNER_SHA):
        raise ValueError('dfine_windows_preparation_dependency_source_changed')
    native=module(NATIVE,NATIVE_SHA,'_fixed_dfine_preparation_job')
    members=module(OWNED_MEMBERS_SOURCE,OWNED_MEMBERS_SHA,'_fixed_dfine_preparation_members')
    support=module(SMOKE,SMOKE_SHA,'_fixed_dfine_preparation_controls')
    return worker,native,members,support


def prior_failure():
    reports=(
        (PRIOR_REPORT,PRIOR_REPORT_SHA,'00000000-0000-4000-8000-cc1911bb654a','fsspec',
            'publisher_vs_wheel_equivalent_marker_quote_format'),
        (PROJECT/'qa-output/dfine-windows-preparation-v2/00000000-0000-4000-8000-c6e8746a5ccf.json',
            '9aa7aa5006b8ea76101a2c172d42b0cdb28fe3008ed3c13b30d9ce0638982ec8',
            '00000000-0000-4000-8000-c6e8746a5ccf','idna','publisher_vs_wheel_equivalent_requirement_head_whitespace'),
        (PROJECT/'qa-output/dfine-windows-preparation-v3/00000000-0000-4000-8000-bb29fc1ea554.json',
            '8176db58379eac737ff1483514f82c3c1c9fdd1432d6e1aaa300cc57ddd1dfc9',
            '00000000-0000-4000-8000-bb29fc1ea554','psutil','publisher_vs_wheel_equivalent_PyPA_package_name_separators'),
        (PROJECT/'qa-output/dfine-windows-preparation-v4/00000000-0000-4000-8000-6d054daabb31.json',
            '873186483d4c427b10b23773709e9a3b60a7b441ccdd883644117786d32244d2',
            '00000000-0000-4000-8000-6d054daabb31','win32-setctime','equivalent_version_conjunction_order_and_Windows_RECORD_separator_representation'))
    result=[]
    for path,pin,job,package,cause in reports:
        if sha(path)!=pin:raise ValueError('dfine_windows_preparation_original_failure_changed')
        value=json.loads(path.read_bytes());phase=value.get('preparation-progress.json',{}).get('value',{})
        if (value.get('job_id')!=job or value.get('cleanup_verified') is not True
                or value.get('remaining_processes')!=0 or value.get('overall_verified') is not False or value.get('exit_code')!=1
                or value.get('model_imported') is not False or value.get('gpu_used') is not False
                or phase.get('phase')!='wheel_metadata_record_plan' or phase.get('package')!=package
                or type(value.get('elapsed_wall_seconds')) not in (int,float) or value['elapsed_wall_seconds']<=0):
            raise ValueError('dfine_windows_preparation_original_failure_provenance_invalid')
        if job=='00000000-0000-4000-8000-6d054daabb31':
            audit=value.get('wheel-audit.json',{}).get('value',{})
            if audit.get('passed_count')!=39 or audit.get('conflict_count')!=2 or [row.get('name') for row in audit.get('conflicts',[])]!=['tokenizers','torchvision']:
                raise ValueError('dfine_windows_preparation_original_aggregate_failure_changed')
        result.append({'path':str(path),'sha256':pin,'elapsed_wall_seconds':value['elapsed_wall_seconds'],
            'cleanup_verified':True,'preserved':True,'known_cause':cause})
    return {'attempts':result,'new_attempt_reason':'explicit_PEP508_presentation_equivalence_before_unchanged_strict_record_planner'}


@contextmanager
def owner_lock():
    import msvcrt
    LOCK_ROOT.mkdir(parents=True,exist_ok=True);path=runtime.plain(LOCK_ROOT/'.owner.lock')
    with path.open('a+b') as stream:
        stream.seek(0,2)
        if stream.tell()==0:stream.write(b'0');stream.flush()
        stream.seek(0)
        try:msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise ValueError('dfine_windows_preparation_owner_active') from None
        try:yield
        finally:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)


def execute():
    worker,native,members,m=metadata()
    if os.name!='nt':raise ValueError('dfine_windows_required')
    with owner_lock():
        ROOT.mkdir(parents=True,exist_ok=True)
        if worker.ENV.exists():raise ValueError('dfine_windows_preparation_existing_target_preserved')
        QA.mkdir(parents=True,exist_ok=True);job=str(uuid4());cwd=ROOT/job;cwd.mkdir();path=QA/(job+'.json')
        result={'schema_version':1,'job_id':job,'state':'created_not_started','cwd':str(cwd),'execution_attempted':False,
            'source_pins':{'installer':WORKER_SHA,'runtime_controls':RUNTIME_SHA,'native_job':NATIVE_SHA,'native_members':OWNED_MEMBERS_SHA,
                'python':PYTHON_SHA,'dependency_lock':worker.LOCK_SHA,'wheel_planner':worker.PLANNER_SHA},
            'limits':{'cpu_count':4,'job_private_commit_bytes':runtime.JOB_MEMORY_BYTES,'host_available_reserve_bytes':runtime.HOST_RESERVE_BYTES,
                'disk_free_reserve_bytes':16*1024**3,'timeout_seconds':TIMEOUT,'payload_write_bytes_per_second':worker.WRITE_RATE,
                'sequential_hash_read_bytes_per_second':worker.READ_RATE},'model_imported':False,'gpu_used':False,'gpu_queried':False,
            'source_environment_modified':False,'parent_source_sha256':sha(Path(__file__)),
            'prior_failed_preparation':prior_failure()}
        started=time.monotonic();child=None;history={};error=None;interruption=None
        def observe():
            current=members.observe_job_members(child);members.remember_members(history,current)
            result['observed_owned_members']=[v.value() for _,v in sorted(history.items())];write(path,result);return current
        write(path,result)
        try:
            runtime.check_host(runtime.host_resources(cwd),admission=True)
            child=native._WindowsJob();env=m.environment(cwd);env['CUDA_VISIBLE_DEVICES']=''
            args=[str(PYTHON),'-I','-S','-B',str(WORKER),'--execute','--source-sha256',WORKER_SHA,'--owner-context',str(cwd/'owner-context.json')]
            child.start(args,env,cwd,8192);result.update(child.evidence);controls=m.own_controls(child);result['controls']=controls
            if child.evidence['pid'] not in {v.pid for v in observe()}:raise ValueError('dfine_windows_preparation_suspended_leader_missing')
            owner={k:child.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
            owner.update(job_id=job,gpu_uuid=None,job_memory_max_bytes=runtime.JOB_MEMORY_BYTES,
                cpu_affinity_mask=controls['cpu_affinity_mask'],priority_class_value=controls['priority_class_value'])
            write(cwd/'owner-context.json',owner);runtime.check_host(runtime.host_resources(cwd),admission=True)
            result.update(execution_attempted=True,state='running_cpu_only');write(path,result);child.resume();deadline=time.monotonic()+TIMEOUT
            while True:
                code=child.poll()
                if code is not None:result['exit_code']=code;break
                if time.monotonic()>=deadline:raise ValueError('dfine_windows_preparation_timeout')
                observe();runtime.check_host(runtime.host_resources(cwd))
                for name in ('preparation-progress.json','preparation-failure.json','preparation-result.json','wheel-audit.json'):
                    p=cwd/name
                    if p.exists() and p.stat().st_size>1024**2:raise ValueError('dfine_windows_preparation_output_limit')
                time.sleep(.1)
            if code!=0:raise ValueError('dfine_windows_preparation_worker_failed')
        except BaseException as failure:
            error=str(failure) if type(failure) is ValueError and re.fullmatch(r'dfine_windows_[a-z0-9_]+',str(failure)) else type(failure).__name__
            result.update(error_code=error,parent_error_type=type(failure).__name__)
            if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
        finally:
            try:
                if child is not None and child.job:observe()
            except BaseException as failure:result['final_member_observation_error_type']=type(failure).__name__
            try:result.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
            except BaseException as failure:result.update(cleanup_verified=False,cleanup_error_type=type(failure).__name__)
            for name in ('preparation-progress.json','preparation-failure.json','preparation-result.json','wheel-audit.json'):
                p=cwd/name
                try:
                    if p.exists():
                        if p.stat().st_size>1024**2:raise ValueError('dfine_windows_preparation_metadata_limit')
                        result[name]={'path':str(p),'sha256':sha(p),'value':json.loads(p.read_bytes())}
                except BaseException as failure:result[name+'_readback_error_type']=type(failure).__name__
            source_ok=False
            try:metadata();source_ok=sha(Path(__file__))==result['parent_source_sha256']
            except BaseException as failure:result['source_readback_error_type']=type(failure).__name__
            leaf=result.get('preparation-result.json',{}).get('value',{});audit=result.get('wheel-audit.json',{}).get('value',{});manifest=worker.ENV/'installed-runtime-manifest.json'
            positive=False
            try:
                positive=(audit.get('purpose')=='dfine_windows_all_41_pre_environment_wheel_audit_v1'
                    and audit.get('state')=='all_wheels_verified' and audit.get('conflicts')==[]
                    and all(type(audit.get(k)) is int and audit[k]==41 for k in ('wheel_count','attempted_count','passed_count'))
                    and type(audit.get('conflict_count')) is int and audit['conflict_count']==0
                    and type(audit.get('packages')) is list and len(audit['packages'])==41
                    and len({row['name'] for row in audit['packages']})==41
                    and all(row.get('state')=='verified' for row in audit['packages'])
                    and audit.get('environment_created') is False and audit.get('packages_installed') is False
                    and leaf.get('pre_environment_wheel_audit')=={'path':str(cwd/'wheel-audit.json'),
                        'sha256':result.get('wheel-audit.json',{}).get('sha256'),'conflict_count':0}
                    and leaf.get('state')=='private_runtime_prepared_not_model_probed' and leaf.get('model_imported') is False
                    and leaf.get('gpu_used') is False and leaf.get('source_environment_modified') is False
                    and leaf.get('native_controls_before')==leaf.get('native_controls_after')
                    and leaf.get('native_controls_before',{}).get('pid')==result.get('pid')
                    and leaf.get('native_controls_before',{}).get('owner_sid')==result.get('owner_sid')
                    and leaf.get('native_controls_before',{}).get('process_created_filetime')==result.get('process_created_filetime')
                    and leaf.get('native_controls_before',{}).get('job_memory_max_bytes')==runtime.JOB_MEMORY_BYTES
                    and leaf.get('native_controls_before',{}).get('cpu_count')==4
                    and leaf.get('native_controls_before',{}).get('cpu_affinity_mask')==result.get('controls',{}).get('cpu_affinity_mask')
                    and leaf.get('native_controls_before',{}).get('priority_class')=='BELOW_NORMAL'
                    and leaf.get('native_controls_before',{}).get('gpu_uuid','missing') is None
                    and leaf.get('base_python')==runtime.verify_base_python() and leaf.get('python_sha256')==PYTHON_SHA
                    and leaf.get('payload_write_limit_bytes_per_second')==worker.WRITE_RATE
                    and leaf.get('sequential_read_limit_bytes_per_second')==worker.READ_RATE
                    and result.get('preparation-failure.json') is None
                    and type(leaf.get('package_count')) is int and leaf['package_count']==41 and leaf.get('manifest_path')==str(manifest)
                    and leaf.get('manifest_sha256')==sha(manifest) and type(leaf.get('file_count')) is int and leaf['file_count']>0)
            except BaseException as failure:result['completion_readback_error_type']=type(failure).__name__
            verified=(error is None and positive and source_ok and result.get('cleanup_verified') is True
                and result.get('remaining_processes')==0 and 'final_member_observation_error_type' not in result)
            result.update(source_pins_unchanged=source_ok,overall_verified=verified,state='private_runtime_prepared_and_cpu_cleanup_verified' if verified else 'runtime_preparation_not_qualified',
                elapsed_wall_seconds=time.monotonic()-started);write(path,result)
        if interruption is not None:raise interruption
        return {'path':str(path),'sha256':sha(path),'state':result['state'],'overall_verified':result['overall_verified']}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False,'network_used':False}));return 0
    try:value=execute()
    except BaseException as error:
        print(json.dumps({'state':'preparation_not_started_or_interrupted','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and str(error).startswith('dfine_windows_') else None}));return 2
    print(json.dumps(value));return 0 if value['overall_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
