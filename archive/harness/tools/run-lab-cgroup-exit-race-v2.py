"""V2 retired-child guardian validation; old7c965252 source is preserved."""
import argparse
import base64
from dataclasses import asdict
import hashlib
import importlib.util
import json
import logging
from pathlib import Path
import math
import re
import shlex
import sys
import time
from uuid import uuid4
from uuid import UUID

PROJECT=Path(__file__).resolve().parent.parent
CUDA=PROJECT/'tools/run-lab-cuda-smoke.py'
CUDA_SHA='b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
GUARD=PROJECT/'mnc_harness/lab_retired_child_guard.py'
WORKER=PROJECT/'tools/lab-cgroup-exit-race-fixture-v2.py'
GUARD_SHA='baae81accdf0b78eb759f2d4a3e509cf2e6fd71c872f3830702e2ddb6392e756'
WORKER_SHA='76b4a6db2b648f404c93680de39b6546b2772a6cf330e6713ea58894bd7d8580'
PRIOR=PROJECT/'qa-output/dfine-training-recovery/00000000-0000-4000-8000-b7f35452c18b.json'
PRIOR_SHA='2ade01221c00e50dafadd7bf15c84178c5a8d050ace8768b980b8346612999f9'
PRIOR_TINY=PROJECT/'qa-output/lab-cgroup-exit-race/00000000-0000-4000-8000-a4e4909d12b9.json'
PRIOR_TINY_SHA='87d794c68047c95ae18bfc534a7631ca4d65037ef63abf0f89f98fdcc15e3b0f'
QA=PROJECT/'qa-output/lab-cgroup-exit-race-v2'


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
    if sha(PRIOR_TINY)!=PRIOR_TINY_SHA:raise ValueError('diagnostic_prior_tiny_changed')
    tiny=cuda.read_json(PRIOR_TINY);data=dict(tiny['spec']);command=dict(data.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(p) for p in command['readonly_file_pins'])
    spec=cuda.JobSpec(**{**data,'policy':cuda.GuardPolicy(**data['policy'])},command=cuda.ReviewedCommand(**command))
    failure=tiny.get('guardian_diagnostic_failure') or {}
    if(tiny.get('state')!='tiny_diagnostic_observed' or tiny.get('cleanup_verified') is not True or tiny.get('ssh_closed') is not True
            or spec.guardian_sha256!='ae83e1c8577204f9d986ca3b234e0a66ea8ae9e2a9a68d8b17aeedacd12c6a4f'
            or failure.get('exception_type')!='FileNotFoundError' or failure.get('phase')!='live_kernel_read'
            or tiny.get('protocol_cause_proven_for_prior_attempt') is not False
            or tiny['post_exit_audit'].get('snapshot',{}).get('gpu_telemetry_complete') is not True
            or cuda.evaluate_cleanup(tiny['post_exit_audit'],spec).get('cleanup_verified') is not True):
        raise ValueError('diagnostic_prior_tiny_actual_evidence_required')
    return value


def cleanup_result(cuda,audit,spec):
    value=cuda.evaluate_cleanup(audit,spec)
    if audit.get('snapshot',{}).get('gpu_telemetry_complete') is not True:
        value.update(cleanup_verified=None,reason='diagnostic_actual_complete_nvml_required')
    return value


def validate_success(report,*,guard,expected_parent_sha256):
    """Pure evidence verifier. The caller separately pins this source/module.

    No files, credentials, network or imports are read here. Full raw report SHA
    must be retained by the caller; this verifier does not establish its origin.
    """
    def require(ok):
        if not ok:raise ValueError('diagnostic_retirement_success_evidence_invalid')
    def number(value):return type(value) in (int,float) and math.isfinite(value)
    require(type(expected_parent_sha256) is str and re.fullmatch('[0-9a-f]{64}',expected_parent_sha256))
    require(GUARD_SHA is not None and WORKER_SHA is not None)
    require(report.get('purpose')=='retired_child_guard_live_validation_v2'
        and report.get('state') in ('tiny_diagnostic_observed','retired_child_guard_validated')
        and report.get('execution_attempted') is True and report.get('cleanup_verified') is True
        and report.get('ssh_closed') is True and report.get('local_sources_unchanged') is True
        and report.get('diagnostic_only') is True and report.get('training_qualification_allowed') is False
        and report.get('protocol_cause_proven_for_prior_attempt') is False
        and all(report.get(k) is False for k in ('checkpoint_read','runtime_payload_hashed','model_imported','gpu_context_created')))
    profile={'parent_sha256':expected_parent_sha256,'guardian_sha256':GUARD_SHA,'worker_sha256':WORKER_SHA,
        'cuda_utility_sha256':CUDA_SHA,'original_cpu_failure_sha256':PRIOR_SHA,'prior_tiny_failure_sha256':PRIOR_TINY_SHA}
    require(report.get('source_profile')==profile)
    require(type(report.get('source_pins')) is dict and set(profile.values()).issubset(set(report['source_pins'].values())))
    job=report.get('job_id');require(type(job) is str and str(UUID(job))==job)
    root='/tmp/mnc-harness-1015';cwd=root+'/'+job
    data=dict(report['spec']);command=dict(data.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(p) for p in command['readonly_file_pins'])
    spec=guard.JobSpec(**{**data,'policy':guard.GuardPolicy(**data['policy'])},command=guard.ReviewedCommand(**command))
    expected=guard.JobSpec(job_id=job,approved_root=root,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_retired_child_guard.py',
        guardian_sha256=GUARD_SHA,command=guard.ReviewedCommand(python_executable='/usr/bin/python3.10',
            python_sha256='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae',
            entrypoint=cwd+'/lab-cgroup-exit-race-fixture-v2.py',entrypoint_sha256=WORKER_SHA,
            arguments=('--execute','--source-sha256',WORKER_SHA),readonly_file_pins=(),
            review_ref='fixed-tiny-owned-cgroup-child-exit-diagnostic-no-runtime-or-model'),
        policy=guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-ours-first-diagnostic',mode='cpu',
            max_runtime_seconds=30,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3))
    require(asdict(spec)==asdict(expected) and type(report.get('exit_code')) is int and report['exit_code']==0)
    audit=report.get('post_exit_audit') or {};receipt=audit.get('receipt') or {}
    require(receipt.get('job_id')==job and receipt.get('unit')==spec.unit and receipt.get('guardian_sha256')==GUARD_SHA
        and receipt.get('state')=='worker_succeeded' and type(receipt.get('worker_exit_code')) is int and receipt['worker_exit_code']==0
        and type(receipt.get('worker_returncode_after_owned_cleanup')) is int and receipt['worker_returncode_after_owned_cleanup']==0
        and receipt.get('worker_cleanup_verified') is True and receipt.get('gpu_uuid') is None
        and not receipt.get('diagnostic_failure') and not receipt.get('diagnostic_cleanup_failure')
        and receipt.get('training_qualification_allowed') is False and not receipt.get('stop_reasons'))
    guardian=guard.ProcessIdentity(**receipt['guardian']);worker=guard.ProcessIdentity(**receipt['worker'])
    require(guardian.uid==worker.uid==1015 and guardian.cwd==worker.cwd==cwd and worker.pid==worker.pgid
        and guardian.cgroup==worker.cgroup and guardian.cgroup.endswith('/'+spec.unit)
        and '/user-1015.slice/' in guardian.cgroup and guardian.pid!=worker.pid)
    ownkeys={tuple(row) for row in receipt.get('owned_identity_keys',[])}
    require(guardian.key in ownkeys and worker.key in ownkeys)
    for key in ownkeys:require(len(key)==3 and all(type(v) is int and v>0 for v in key) and key[1]==1015)
    initial_control=None
    for name in ('kernel_control_initial','kernel_control_last','kernel_control_cleanup'):
        value=dict(receipt[name]);value['members']=tuple(value['members'])
        value['cpu_affinities']=tuple((pid,tuple(cores)) for pid,cores in value['cpu_affinities'])
        value['nice_values']=tuple(tuple(row) for row in value['nice_values'])
        value['member_identities']=tuple(guard.ProcessIdentity(**row) for row in value.get('member_identities',()))
        value['retired_members']=tuple(value.get('retired_members',()))
        control=guard.CgroupEvidence(**value)
        if name=='kernel_control_initial':initial_control=control
        require(not guard._control_reasons(control,spec.policy,now=control.observed_monotonic,
            expected_unit=spec.unit,expected_main_pid=guardian.pid))
        if name!='kernel_control_last':require(control.members==(guardian.pid,))
        require(control.path==guardian.cgroup and control.oom_score_adjust==1000
            and set(control.members)=={identity.pid for identity in control.member_identities})
        for identity in control.member_identities:
            require(identity.uid==1015 and identity.cwd==cwd and identity.cgroup==guardian.cgroup and identity.key in ownkeys)
    def typed_snapshot(value):
        return guard.ResourceSnapshot(**{**value,'gpus':tuple(guard.GpuState(**row) for row in value.get('gpus',())),
            'gpu_processes':tuple(guard.GpuProcess(**row) for row in value.get('gpu_processes',()))})
    baseline=typed_snapshot(receipt['baseline']);admission_snapshot=typed_snapshot(receipt['admission_snapshot'])
    admission=guard.admit_shared_job(baseline,admission_snapshot,spec.policy,control=initial_control,
        own_unit=spec.unit,guardian_pid=guardian.pid,now=admission_snapshot.observed_monotonic)
    require(admission.admitted is True and guard.canonical(asdict(admission))==guard.canonical(receipt.get('admission')))
    monitor=receipt.get('live_kernel_monitor') or {};finished=receipt.get('guardian_finished_monotonic')
    require(type(monitor.get('checks')) is int and monitor['checks']>=1
        and number(monitor.get('max_gap_seconds')) and 0<=monitor['max_gap_seconds']<=.5
        and number(finished) and number(monitor.get('last_checked_monotonic'))
        and 0<=finished-monitor['last_checked_monotonic']<=spec.policy.max_snapshot_age_seconds)
    facts=receipt.get('retired_member_observations');events=receipt.get('retired_member_events')
    require(type(facts) is list and 1<=len(facts)<=64 and type(events) is int and events>=len(facts))
    retired=receipt.get('retired_pids');retiredkeys={tuple(key) for key in receipt.get('retired_identity_keys',[])}
    require(type(retired) is list and 1<=len(retired)<=4096 and retired==sorted(set(retired)) and retiredkeys.issubset(ownkeys))
    for fact in facts:
        require(type(fact.get('pid')) is int and fact['pid']>0 and fact['pid']!=guardian.pid and fact['pid'] in retired
            and fact.get('proc_absence_checks')==2 and fact.get('fresh_cgroup_absence_checks')==2
            and fact.get('guardian_key')==list(guardian.key) and number(fact.get('observed_monotonic'))
            and fact['observed_monotonic']<=finished)
        key=fact.get('identity_key')
        if key is None:require(fact.get('classification')=='kernel_observed_retired_pid')
        else:require(fact.get('classification')=='known_identity_retired' and tuple(key) in retiredkeys and key[0]==fact['pid'])
    snapshot=typed_snapshot(audit['snapshot'])
    require(snapshot.gpu_telemetry_complete is True and number(audit.get('observed_monotonic'))
        and -.1<=audit['observed_monotonic']-snapshot.observed_monotonic<=spec.policy.max_snapshot_age_seconds
        and audit.get('proc_scan_complete') is True and audit.get('owned_cwd_processes')==[]
        and audit.get('source_pins_unchanged') is True and audit.get('cgroup_members')==[])
    cleanup=guard.finalize_cleanup(receipt,unit_inactive=audit.get('unit_inactive'),cgroup_members=audit['cgroup_members'],
        gpu_processes=snapshot.gpu_processes,guardian_identity_absent=audit.get('guardian_identity_absent'),gpu_telemetry_complete=True)
    require(cleanup['cleanup_verified'] is True)
    artifacts=report.get('artifacts') or {};require(artifacts.get('artifact_errors')==[])
    rows=artifacts.get('artifacts') or {};rawrow=rows.get('guard-receipt.json') or {}
    raw=base64.b64decode(rawrow.get('raw_base64',''),validate=True)
    require(0<len(raw)<=131072 and len(raw)==rawrow.get('bytes') and hashlib.sha256(raw).hexdigest()==rawrow.get('sha256')
        and json.loads(raw)==rawrow.get('value')==receipt)
    resultrow=rows.get('protocol-result.json') or {};resultraw=base64.b64decode(resultrow.get('raw_base64',''),validate=True)
    require(0<len(resultraw)<=16384 and len(resultraw)==resultrow.get('bytes')
        and hashlib.sha256(resultraw).hexdigest()==resultrow.get('sha256') and json.loads(resultraw)==resultrow.get('value'))
    result=resultrow['value']
    require(result.get('state')=='tiny_child_exit_fixture_completed' and result.get('fixture_protocol')=='retired_child_controls_v2'
        and type(result.get('waves')) is int and 1<=result['waves']<=120
        and type(result.get('children_reaped')) is int and result['children_reaped']==4*result['waves']
        and type(result.get('own_unit_queries')) is int and result['own_unit_queries']==(result['waves']-1)//10+1
        and number(result.get('elapsed_seconds')) and 11<=result['elapsed_seconds']<=30
        and result.get('diagnostic_only') is True and result.get('training_qualification_allowed') is False
        and all(result.get(k) is False for k in ('model_imported','gpu_context_created','checkpoint_read'))
        and rows.get('protocol-failure.json') is None)
    return {'state':'retired_child_guard_live_validation_verified','job_id':job,'guardian_sha256':GUARD_SHA,
        'worker_sha256':WORKER_SHA,'parent_sha256':expected_parent_sha256,'retired_member_events':events,
        'guard_receipt_sha256':rawrow['sha256'],'fixture_completed':True,'retirement_branch_exercised':True,
        'cleanup_verified':True,'training_qualification_allowed':False,'original_cpu_failure_cause_proven':False}


def artifact_source(cuda):
    return cuda.COMMON+r'''
import base64
folder=pathlib.Path(c['cwd']);directory(folder)
names=('guard-receipt.json','guardian-diagnostic-phase.json','protocol-phase.json','protocol-result.json','protocol-failure.json')
rows={};errors=[]
for name in names:
    try:
        path=folder/name
        if path.exists():
            raw=content(path,131072 if name=='guard-receipt.json' else 16384)
            rows[name]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'value':json.loads(raw)}
            rows[name]['raw_base64']=base64.b64encode(raw).decode('ascii')
        else:rows[name]=None
    except(OSError,ValueError):errors.append(name+'_unavailable_or_changed')
print(json.dumps({'artifacts':rows,'artifact_errors':errors,'diagnostic_only':True,'training_qualification_allowed':False}))
'''


def execute(cuda,guard):
    prior_evidence(cuda);QA.mkdir(parents=True,exist_ok=True)
    signature=hashlib.sha256(json.dumps({'guardian':GUARD_SHA,'worker':WORKER_SHA,'prior':PRIOR_SHA,'prior_tiny':PRIOR_TINY_SHA},sort_keys=True).encode()).hexdigest()
    claims=QA/'claims';claims.mkdir(exist_ok=True);claim=claims/(signature+'.json')
    job=str(uuid4())
    with claim.open('x',encoding='utf-8') as stream:json.dump({'job_id':job,'signature':signature,'state':'reserved_never_reset'},stream)
    folder=QA/job;folder.mkdir();path=QA/(job+'.json')
    pins={str(p):sha(p) for p in(Path(__file__),CUDA,GUARD,WORKER,PRIOR,PRIOR_TINY)}
    for index,p in enumerate((Path(__file__),GUARD,WORKER)):
        with (folder/('%02d-%s'%(index,p.name))).open('xb') as stream:stream.write(p.read_bytes())
    report={'schema_version':1,'job_id':job,'purpose':'retired_child_guard_live_validation_v2',
        'started_at':time.time(),'state':'diagnostic_not_launched','source_pins':pins,'original_cpu_failure_sha256':PRIOR_SHA,
        'source_profile':{'parent_sha256':sha(__file__),'guardian_sha256':GUARD_SHA,'worker_sha256':WORKER_SHA,
            'cuda_utility_sha256':CUDA_SHA,'original_cpu_failure_sha256':PRIOR_SHA,'prior_tiny_failure_sha256':PRIOR_TINY_SHA},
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
        upload('lab_retired_child_guard.py',GUARD.read_bytes());upload('lab-cgroup-exit-race-fixture-v2.py',WORKER.read_bytes())
        spec=guard.JobSpec(job_id=job,approved_root=cuda.ROOT,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_retired_child_guard.py',
            guardian_sha256=GUARD_SHA,command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
                entrypoint=cwd+'/lab-cgroup-exit-race-fixture-v2.py',entrypoint_sha256=WORKER_SHA,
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
                        try:report['artifacts']=cuda.remote_json(client,artifact_source(cuda),constants,timeout=10,limit=512*1024)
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
    if report['state']=='tiny_diagnostic_observed':
        try:
            report['retirement_validation']=validate_success(report,guard=guard,expected_parent_sha256=sha(__file__))
            report['state']='retired_child_guard_validated';cuda.save_report(path,report)
            pointer={**report,'original_report_sha256':sha(path),'original_report_path':str(path)}
            with (QA/'success.json').open('x',encoding='utf-8') as stream:json.dump(pointer,stream,ensure_ascii=False,sort_keys=True,indent=2)
        except (ValueError,KeyError,TypeError) as error:
            report['retirement_validation_error_type']=type(error).__name__;cuda.save_report(path,report)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_context_created':False}));return 0
    logging.disable(logging.CRITICAL)
    try:
        cuda,guard=dependencies();value=execute(cuda,guard)
        print(json.dumps({k:value.get(k) for k in('state','job_id','cleanup_verified','guardian_diagnostic_failure',
            'diagnostic_only','training_qualification_allowed','protocol_cause_proven_for_prior_attempt','ssh_closed')}))
        return 0 if value['state']=='retired_child_guard_validated' else 2
    except Exception as error:
        print(json.dumps({'state':'diagnostic_admission_not_ready','error_type':type(error).__name__,'training_qualification_allowed':False}));return 2


if __name__=='__main__':raise SystemExit(main())
