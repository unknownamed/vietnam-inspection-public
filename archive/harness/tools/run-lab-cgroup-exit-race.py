"""Opt-in tiny owned CPU guardian diagnostic. Default inert; no heavy hashes."""
import argparse
from dataclasses import asdict
import hashlib
import importlib.util
import json
import logging
from pathlib import Path
import re
import shlex
import sys
import time
from uuid import uuid4

PROJECT=Path(__file__).resolve().parent.parent
CUDA=PROJECT/'tools/run-lab-cuda-smoke.py'
CUDA_SHA='b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
GUARD=PROJECT/'mnc_harness/lab_diagnostic_guard.py'
WORKER=PROJECT/'tools/lab-cgroup-exit-race-fixture.py'
GUARD_SHA='ae83e1c8577204f9d986ca3b234e0a66ea8ae9e2a9a68d8b17aeedacd12c6a4f'
WORKER_SHA='727fb30c0d3fde2b1c22d6a6b9ddccf9e9e84a7356bf577f788ec7b86d8b40b4'
PRIOR=PROJECT/'qa-output/dfine-training-recovery/00000000-0000-4000-8000-b7f35452c18b.json'
PRIOR_SHA='2ade01221c00e50dafadd7bf15c84178c5a8d050ace8768b980b8346612999f9'
QA=PROJECT/'qa-output/lab-cgroup-exit-race'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path,expected,name):
    raw=path.read_bytes()
    if expected is None or hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('diagnostic_source_not_frozen_or_changed')
    loader=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(loader)
    sys.modules[name]=module;loader.loader.exec_module(module);return module


def dependencies():
    cuda=load(CUDA,CUDA_SHA,'_fixed_tiny_diagnostic_cuda_utility')
    guard=load(GUARD,GUARD_SHA,'_fixed_tiny_diagnostic_guard')
    if WORKER_SHA is None or sha(WORKER)!=WORKER_SHA:raise ValueError('diagnostic_worker_not_frozen_or_changed')
    return cuda,guard


def prior_evidence(cuda):
    if sha(PRIOR)!=PRIOR_SHA:raise ValueError('diagnostic_original_cpu_failure_changed')
    value=cuda.read_json(PRIOR);data=dict(value['spec']);command=dict(data.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(p) for p in command['readonly_file_pins'])
    spec=cuda.JobSpec(**{**data,'policy':cuda.GuardPolicy(**data['policy'])},command=cuda.ReviewedCommand(**command))
    if(value.get('state')!='protected_cpu_recovery_failed_or_unverified' or value.get('cleanup_verified') is not True
            or value.get('ssh_connection_closed') is not True or spec.gpu_uuid is not None
            or value['post_exit_audit'].get('snapshot',{}).get('gpu_telemetry_complete') is not True
            or spec.guardian_sha256!='3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659'
            or cuda.evaluate_cleanup(value['post_exit_audit'],spec).get('cleanup_verified') is not True):
        raise ValueError('diagnostic_prior_cpu_actual_cleanup_required')
    return value


def cleanup_result(cuda,audit,spec):
    value=cuda.evaluate_cleanup(audit,spec)
    if audit.get('snapshot',{}).get('gpu_telemetry_complete') is not True:
        value.update(cleanup_verified=None,reason='diagnostic_actual_complete_nvml_required')
    return value


def artifact_source(cuda):
    return cuda.COMMON+r'''
folder=pathlib.Path(c['cwd']);directory(folder)
names=('guardian-diagnostic-phase.json','protocol-phase.json','protocol-result.json','protocol-failure.json')
rows={};errors=[]
for name in names:
    try:
        path=folder/name
        if path.exists():
            raw=content(path,16384)
            rows[name]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'value':json.loads(raw)}
        else:rows[name]=None
    except(OSError,ValueError):errors.append(name+'_unavailable_or_changed')
print(json.dumps({'artifacts':rows,'artifact_errors':errors,'diagnostic_only':True,'training_qualification_allowed':False}))
'''


def execute(cuda,guard):
    prior_evidence(cuda);QA.mkdir(parents=True,exist_ok=True)
    signature=hashlib.sha256(json.dumps({'guardian':GUARD_SHA,'worker':WORKER_SHA,'prior':PRIOR_SHA},sort_keys=True).encode()).hexdigest()
    claims=QA/'claims';claims.mkdir(exist_ok=True);claim=claims/(signature+'.json')
    job=str(uuid4())
    with claim.open('x',encoding='utf-8') as stream:json.dump({'job_id':job,'signature':signature,'state':'reserved_never_reset'},stream)
    folder=QA/job;folder.mkdir();path=QA/(job+'.json')
    pins={str(p):sha(p) for p in(Path(__file__),CUDA,GUARD,WORKER,PRIOR)}
    for index,p in enumerate((Path(__file__),GUARD,WORKER)):
        with (folder/('%02d-%s'%(index,p.name))).open('xb') as stream:stream.write(p.read_bytes())
    report={'schema_version':1,'job_id':job,'purpose':'tiny_owned_cgroup_child_exit_protocol_diagnostic_v1',
        'started_at':time.time(),'state':'diagnostic_not_launched','source_pins':pins,'original_cpu_failure_sha256':PRIOR_SHA,
        'execution_attempted':False,'cleanup_verified':None,'diagnostic_only':True,'training_qualification_allowed':False,
        'checkpoint_read':False,'runtime_payload_hashed':False,'model_imported':False,'gpu_context_created':False,
        'post_exit_audit':None,'artifacts':None,'ssh_closed':None}
    cuda.save_report(path,report);client=sftp=channel=spec=None
    try:
        client=cuda.connect()
        if cuda.remote_json(client,cuda.SETUP)!={'own_uid':1015,'root':cuda.ROOT,'python_sha256':cuda.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}:raise ValueError('diagnostic_remote_platform_changed')
        cwd=cuda.ROOT+'/'+job;sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        def upload(name,raw):
            with sftp.file(cwd+'/'+name,'wx') as stream:stream.write(raw)
            sftp.chmod(cwd+'/'+name,0o600)
        upload('lab_diagnostic_guard.py',GUARD.read_bytes());upload('lab-cgroup-exit-race-fixture.py',WORKER.read_bytes())
        spec=guard.JobSpec(job_id=job,approved_root=cuda.ROOT,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_diagnostic_guard.py',
            guardian_sha256=GUARD_SHA,command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
                entrypoint=cwd+'/lab-cgroup-exit-race-fixture.py',entrypoint_sha256=WORKER_SHA,
                arguments=('--execute','--source-sha256',WORKER_SHA),readonly_file_pins=(),
                review_ref='fixed-tiny-owned-cgroup-child-exit-diagnostic-no-runtime-or-model'),
            policy=guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-ours-first-diagnostic',mode='cpu',
                max_runtime_seconds=30,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3))
        upload('spec.json',json.dumps(asdict(spec),sort_keys=True,separators=(',',':')).encode())
        report.update(spec=asdict(spec),execution_attempted=True,state='tiny_cpu_diagnostic_running');cuda.save_report(path,report)
        channel=client.get_transport().open_session(timeout=10)
        command=['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
            *guard.systemd_launch_arguments(spec,cwd+'/spec.json')]
        channel.exec_command(shlex.join(command));started=last=time.monotonic();channel.sendall(b'lease\n');discarded=0
        while not channel.exit_status_ready() and time.monotonic()-started<50:
            if time.monotonic()-last>=.5:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            if discarded>1024**2:raise ValueError('diagnostic_guardian_output_limit')
            time.sleep(.05)
        report['exit_code']=channel.recv_exit_status() if channel.exit_status_ready() else None
    except BaseException as error:
        report['error_type']=type(error).__name__
        if isinstance(error,ValueError) and re.fullmatch('diagnostic_[a-z0-9_]+',str(error)):report['error_code']=str(error)
    finally:
        if channel is not None:
            try:channel.shutdown_write();channel.close()
            except Exception:report['lease_close_unverified']=True
        if sftp is not None:
            try:sftp.close()
            except Exception:report['sftp_close_unverified']=True
        if client is not None:
            if spec is not None:
                constants=cuda.audit_constants(spec)
                try:
                    deadline=time.monotonic()+20;first=None
                    while time.monotonic()<deadline:
                        first=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=10,limit=2*1024**2)
                        report['post_exit_audit']=first;report.update(cleanup_result(cuda,first,spec));cuda.save_report(path,report)
                        if first.get('unit_inactive') is True:break
                        time.sleep(.25)
                    if first is not None and first.get('unit_inactive') is True:
                        try:report['artifacts']=cuda.remote_json(client,artifact_source(cuda),constants,timeout=10,limit=128*1024)
                        except Exception as error:report['artifact_error_type']=type(error).__name__
                        fresh=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=10,limit=2*1024**2)
                        report['post_exit_audit']=fresh;report.update(cleanup_result(cuda,fresh,spec))
                except Exception as error:report['audit_error_type']=type(error).__name__
            try:client.close();report['ssh_closed']=True
            except Exception:report['ssh_closed']=False
        report['local_sources_unchanged']=all(sha(p)==expected for p,expected in pins.items())
        receipt=(report.get('post_exit_audit') or {}).get('receipt') or {}
        report.update(ended_at=time.time(),state='tiny_diagnostic_observed' if report['cleanup_verified'] is True
            and report['ssh_closed'] is True and report['local_sources_unchanged'] else 'tiny_diagnostic_unverified')
        report['guardian_diagnostic_failure']=receipt.get('diagnostic_failure')
        report['protocol_cause_proven_for_prior_attempt']=False
        report['elapsed_wall_seconds']=report['ended_at']-report['started_at'];cuda.save_report(path,report)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_context_created':False}));return 0
    logging.disable(logging.CRITICAL)
    try:
        cuda,guard=dependencies();value=execute(cuda,guard)
        print(json.dumps({k:value.get(k) for k in('state','job_id','cleanup_verified','guardian_diagnostic_failure',
            'diagnostic_only','training_qualification_allowed','protocol_cause_proven_for_prior_attempt','ssh_closed')}))
        return 0 if value['state']=='tiny_diagnostic_observed' else 2
    except Exception as error:
        print(json.dumps({'state':'diagnostic_admission_not_ready','error_type':type(error).__name__,'training_qualification_allowed':False}));return 2


if __name__=='__main__':raise SystemExit(main())
