"""One owned CPU-only diagnostic of failed Windows fit9412; default inert."""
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
WORKER=PROJECT/'tools/diagnose-dfine-windows-checkpoint.py'
WORKER_SHA='c5fc70e531018c553b59bde0e24a800e46f717b3e8203d3d4d4cf8415bd44376'
ROOT=PROJECT/'runtime/dfine-windows-checkpoint-diagnostic-v1'
QA=PROJECT/'qa-output/dfine-windows-checkpoint-diagnostic-v1'
TIMEOUT=900


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,value):
    temp=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temp.open('xb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
    temp.replace(path)
def load(path,pin,name):
    raw=path.read_bytes()
    if pin is None or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('dfine_windows_checkpoint_diagnostic_source_not_registered_or_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def metadata():
    worker=load(WORKER,WORKER_SHA,'_fixed_checkpoint_diagnostic_worker')
    report,side=worker.source_context()
    fit=worker.fixed_module(worker.FIT_PARENT,worker.FIT_PARENT_SHA,'_cpu_diagnostic_frozen_fit')
    fit.metadata();runtime=fit.runtime
    from mnc_harness import process_runner,local_gpu_job
    before=worker.file_identity(worker.PAYLOAD)
    if before.st_size!=worker.PAYLOAD_BYTES:raise ValueError('dfine_windows_checkpoint_diagnostic_source_payload_size_changed')
    return worker,fit,runtime,process_runner,local_gpu_job


@contextmanager
def owner_lock(runtime):
    import msvcrt
    ROOT.mkdir(parents=True,exist_ok=True);path=runtime.plain(ROOT/'.diagnostic-owner.lock')
    with path.open('a+b') as stream:
        stream.seek(0,2)
        if stream.tell()==0:stream.write(b'0');stream.flush()
        stream.seek(0)
        try:msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise ValueError('dfine_windows_checkpoint_diagnostic_owner_active') from None
        try:yield
        finally:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)


def profile(worker,fit,runtime):
    return {'purpose':'fixed_failed_9412_cpu_checkpoint_path_vs_file_handle_diagnostic_v1',
        'source_fit_report_sha256':worker.FIT_REPORT_SHA,'failed_fit_parent_sha256':worker.FIT_PARENT_SHA,
        'source_payload_sha256':worker.PAYLOAD_SHA,'source_payload_bytes':worker.PAYLOAD_BYTES,
        'source_sidecar_sha256':worker.SIDECAR_SHA,'runtime_manifest_sha256':worker.MANIFEST_SHA,
        'worker_sha256':WORKER_SHA,'runtime_sha256':worker.RUNTIME_SHA,'python_sha256':fit.PYTHON_SHA,
        'cpu_count':4,'job_memory_max_bytes':runtime.JOB_MEMORY_BYTES,'host_reserve_bytes':runtime.HOST_RESERVE_BYTES,
        'disk_reserve_bytes':16*1024**3,'timeout_seconds':TIMEOUT,'gpu_used':False,'gpu_queried':False,
        'fit_or_training_or_performance_qualification_allowed':False}


def execute():
    worker,fit,runtime,native,members=metadata()
    if os.name!='nt':raise ValueError('dfine_windows_checkpoint_diagnostic_windows_required')
    controls=fit.support()
    with owner_lock(runtime):
        QA.mkdir(parents=True,exist_ok=True);index=ROOT/'attempt-index.json';signature=sha(Path(__file__))+hashlib.sha256(canonical(profile(worker,fit,runtime))).hexdigest()
        ledger=json.loads(index.read_bytes()) if index.exists() else {'schema_version':1,'attempts':[]}
        if any(row.get('source_profile')==signature for row in ledger['attempts']):raise ValueError('dfine_windows_checkpoint_diagnostic_unchanged_attempt_preserved')
        job=str(uuid4());cwd=ROOT/job;cwd.mkdir();ledger['attempts'].append({'job_id':job,'source_profile':signature,'state':'reserved'})
        write(index,ledger);result=execute_owned(job,cwd,worker,fit,runtime,native,members,controls)
        ledger['attempts'][-1].update(state=result['state'],report_sha256=result['sha256']);write(index,ledger);return result


def execute_owned(job,cwd,worker,fit,runtime,native,members,controls):
    path=QA/(job+'.json');started=time.monotonic();child=None;error=None;history={};interruption=None
    report={'schema_version':1,'job_id':job,'cwd':str(cwd),'parent_source_sha256':sha(Path(__file__)),
        'profile':profile(worker,fit,runtime),'state':'created_not_started','execution_attempted':False,'cleanup_verified':None,
        'overall_verified':False,'fit_qualified':False,'training_qualified':False,'performance_qualified':False,
        'gpu_used':False,'gpu_queried':False,'network_used':False,'original_fit_report_modified':False}
    def observe():
        current=members.observe_job_members(child);members.remember_members(history,current)
        report['observed_owned_members']=[value.value() for _,value in sorted(history.items())];write(path,report);return current
    write(path,report)
    try:
        runtime.check_host(runtime.host_resources(cwd),admission=True)
        child=native._WindowsJob();env=controls.environment(cwd);env['CUDA_VISIBLE_DEVICES']=''
        args=[str(fit.PYTHON),'-I','-S','-B',str(WORKER),'--execute','--source-sha256',WORKER_SHA]
        child.start(args,env,cwd,8192);report.update(child.evidence);report['controls']=controls.own_controls(child)
        if child.evidence['pid'] not in {value.pid for value in observe()}:raise ValueError('dfine_windows_checkpoint_diagnostic_leader_missing')
        owner={key:child.evidence[key] for key in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
        owner.update(job_id=job,gpu_uuid=None,job_memory_max_bytes=runtime.JOB_MEMORY_BYTES,
            cpu_affinity_mask=report['controls']['cpu_affinity_mask'],priority_class_value=report['controls']['priority_class_value'])
        write(cwd/'owner-context.json',owner);report.update(execution_attempted=True,state='running_cpu_only_diagnostic');write(path,report)
        runtime.check_host(runtime.host_resources(cwd),admission=True);child.resume();deadline=time.monotonic()+TIMEOUT
        report['resource_monitor']={'checks':0,'max_gap_seconds':0.};last=time.monotonic()
        while True:
            code=child.poll()
            if code is not None:report['exit_code']=code;break
            if time.monotonic()>=deadline:raise ValueError('dfine_windows_checkpoint_diagnostic_timeout')
            observe();runtime.check_host(runtime.host_resources(cwd));now=time.monotonic();gap=now-last
            if gap>5:raise ValueError('dfine_windows_checkpoint_diagnostic_monitor_gap')
            report['resource_monitor']['checks']+=1;report['resource_monitor']['max_gap_seconds']=max(gap,report['resource_monitor']['max_gap_seconds']);last=now
            for name in ('diagnostic-phase.json','diagnostic-result.json','diagnostic-failure.json'):
                p=cwd/name
                if p.exists() and p.stat().st_size>1024**2:raise ValueError('dfine_windows_checkpoint_diagnostic_output_limit')
            time.sleep(.1)
        if code!=0:raise ValueError('dfine_windows_checkpoint_diagnostic_child_failed')
    except BaseException as failure:
        error=str(failure) if type(failure) is ValueError and re.fullmatch(r'dfine_windows_checkpoint_diagnostic_[a-z0-9_]+',str(failure)) else type(failure).__name__
        report.update(error_code=error,error_type=type(failure).__name__)
        if isinstance(failure,(KeyboardInterrupt,SystemExit)):interruption=failure
    finally:
        try:
            if child is not None and child.job:observe()
        except BaseException as failure:report['final_member_observation_error_type']=type(failure).__name__
        try:report.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as failure:report.update(cleanup_verified=False,cleanup_error_type=type(failure).__name__)
        for name in ('diagnostic-phase.json','diagnostic-result.json','diagnostic-failure.json'):
            try:
                p=cwd/name
                if p.exists():
                    runtime.plain(p)
                    if p.stat().st_size>1024**2:raise ValueError('dfine_windows_checkpoint_diagnostic_output_limit')
                    raw=p.read_bytes();report[name]={'path':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'value':json.loads(raw)}
            except BaseException as failure:report[name+'_readback_error_type']=type(failure).__name__
        try:metadata();report['source_pins_unchanged']=sha(Path(__file__))==report['parent_source_sha256']
        except BaseException as failure:report.update(source_pins_unchanged=False,source_readback_error_type=type(failure).__name__)
        leaf=report.get('diagnostic-result.json',{}).get('value',{});attempts=leaf.get('load_attempts',[])
        verified=(error is None and report.get('exit_code')==0 and report.get('cleanup_verified') is True and report.get('remaining_processes')==0
            and report.get('source_pins_unchanged') is True and not any(key.endswith('_error_type') for key in report)
            and report.get('diagnostic-failure.json') is None and leaf.get('state')=='cpu_checkpoint_diagnostic_completed_not_fit_qualified'
            and leaf.get('original_fit_report_sha256')==worker.FIT_REPORT_SHA and leaf.get('source_payload_sha256')==worker.PAYLOAD_SHA
            and leaf.get('payload_before')==leaf.get('payload_after') and leaf.get('payload_before',{}).get('sha256')==worker.PAYLOAD_SHA
            and leaf.get('runtime_prepost',{}).get('before')==leaf.get('runtime_prepost',{}).get('after')
            and leaf.get('runtime_prepost',{}).get('before',{}).get('manifest_sha256')==worker.MANIFEST_SHA
            and leaf.get('runtime_prepost',{}).get('before',{}).get('actual_all_file_sha256_verified') is True
            and leaf.get('native_controls_before')==leaf.get('native_controls_after')
            and leaf.get('native_controls_before',{}).get('pid')==report.get('pid')
            and leaf.get('native_controls_before',{}).get('owner_sid')==report.get('owner_sid')
            and leaf.get('native_controls_before',{}).get('process_created_filetime')==report.get('process_created_filetime')
            and leaf.get('native_controls_before',{}).get('cpu_count')==4
            and leaf.get('native_controls_before',{}).get('job_memory_max_bytes')==runtime.JOB_MEMORY_BYTES
            and leaf.get('native_controls_before',{}).get('gpu_uuid','missing') is None
            and type(attempts) is list and len(attempts)==2 and all(type(v) is dict for v in attempts)
            and [v.get('method') for v in attempts]==['path','owned_file_handle']
            and all(v.get('outcome') in ('loaded','failed') and v.get('weights_only') is True and v.get('map_location')=='cpu' for v in attempts)
            and leaf.get('cuda_initialized_before') is False and leaf.get('cuda_initialized_after') is False
            and type(report.get('resource_monitor',{}).get('checks')) is int and report['resource_monitor']['checks']>0
            and all(leaf.get(k) is False for k in ('gpu_used','gpu_queried','model_constructed','optimizer_constructed','rng_restored','fit_qualified','training_qualified','performance_qualified','original_payload_or_sidecar_modified','network_used')))
        report.update(overall_verified=verified,state='cpu_diagnostic_and_cleanup_verified_not_fit_qualified' if verified else 'cpu_diagnostic_not_verified',elapsed_wall_seconds=time.monotonic()-started)
        write(path,report)
    if interruption is not None:raise interruption
    return {'path':str(path),'sha256':sha(path),'state':report['state'],'overall_verified':report['overall_verified'],
        'load_outcomes':[{'method':value.get('method'),'outcome':value.get('outcome'),'error':value.get('error')}
            for value in (attempts if type(attempts) is list else []) if type(value) is dict]}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False,'network_used':False}));return 0
    try:value=execute()
    except BaseException as error:
        print(json.dumps({'state':'diagnostic_not_started_or_interrupted','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_checkpoint_diagnostic_[a-z0-9_]+',str(error)) else None}));return 2
    print(json.dumps(value));return 0 if value['overall_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
