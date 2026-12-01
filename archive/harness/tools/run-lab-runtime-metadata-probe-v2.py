"""V2 CPU metadata probe: fixed own-bus dependency and bounded read failure.

Fork of frozen424fb3543823e3b716d52aeaf9ffed66411f56bdd53cb82a339889782df554c2.
Retains actual91060996 failure/cost; never changes TRAIN/claim/report records.
Only own read-only bus setup and diagnostic facts change in the worker. No
payload/model/GPU context, source edits, automatic retry or qualification.
"""
import argparse
import base64
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import sys
import time
from types import ModuleType
from uuid import UUID,uuid4

PROJECT=Path(__file__).resolve().parent.parent
CUDA=PROJECT/'tools/run-lab-cuda-smoke.py'
CUDA_SHA='b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
BASE=PROJECT/'mnc_harness/lab_guard.py'
BASE_SHA='3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659'
GUARD=PROJECT/'mnc_harness/lab_owned_worker_reap_guard.py'
GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
COOPERATIVE=PROJECT/'mnc_harness/lab_training_guard_v6.py'
COOPERATIVE_SHA='0664eb24995d2c85162dc8aafd797d64a4ac8c9e6df073fa162852df1153d458'
ORIGINAL=PROJECT/'mnc_harness/lab_training_guard_v5.py'
ORIGINAL_SHA='ca1b7c9a2cbb077a5948c2f0f9348ca0b9f41ee3bf519e3564e3a79c71b6885a'
WORKER=PROJECT/'tools/lab-runtime-metadata-probe-v2.py'
WORKER_SHA='b907ceb13e8d4bf21d6196acb6dc01505ceebe668eff866cce991f1e6c8e0735'
RUNTIME_SHA='c5c1875a9a27fee5f12760082221eba63804c4b88fccc8b20b14e92772bc9e6a'
TRAIN=PROJECT/'tools/run-lab-dfine-train-v5.py'
TRAIN_SHA='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
PRIOR=PROJECT/'qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-e808b732001c.json'
PRIOR_SHA='17bd6fb60af7ca1054d99431022da1cd54c27bbf78885bc6f1400b77b9049c59'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
RUN='00000000-0000-4000-8000-9b15371571e9'
QA=PROJECT/'qa-output/lab-runtime-metadata-probe-v2'
PRIOR_PROBE=PROJECT/'qa-output/lab-runtime-metadata-probe/00000000-0000-4000-8000-73ae5c3ea177.json'
PRIOR_PROBE_SHA='a0bdf07b0f1024a86ebd8c9d982085bd249f5c1f0e992a2dc81a38a85881b224'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def read_pin(path,expected,limit=4*1024**2):
    path=Path(path)
    for parent in (path,*path.parents):
        if parent.is_symlink() or parent.exists() and getattr(parent.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('runtime_probe_source_alias')
    before=path.lstat()
    if (type(expected) is not str or re.fullmatch('[0-9a-f]{64}',expected) is None
            or not path.is_file() or before.st_nlink!=1 or not 0<before.st_size<=limit):
        raise ValueError('runtime_probe_source_unregistered')
    raw=path.read_bytes();after=path.lstat();key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if key(before)!=key(after) or hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('runtime_probe_source_changed')
    return raw


def module(path,expected,name):
    raw=read_pin(path,expected);value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def dependencies():
    read_pin(BASE,BASE_SHA)
    cuda=module(CUDA,CUDA_SHA,'_fixed_metadata_probe_cuda');guard=module(GUARD,GUARD_SHA,'_fixed_metadata_probe_guard')
    for path,pin in ((WORKER,WORKER_SHA),(COOPERATIVE,COOPERATIVE_SHA),(ORIGINAL,ORIGINAL_SHA),(TRAIN,TRAIN_SHA)):
        read_pin(path,pin)
    return cuda,guard


def evidence(cuda):
    report=json.loads(read_pin(PRIOR,PRIOR_SHA));audit=report.get('post_exit_audit') or {}
    post=audit.get('guardian_runtime_postexit') or {};receipt=audit.get('receipt') or {}
    original=module(ORIGINAL,ORIGINAL_SHA,'_fixed_prior_metadata_probe_guard')
    spec=reconstruct(report['spec'],original)
    if (report.get('job_id')!=PRIOR.stem or report.get('training_run_id')!=RUN
            or report.get('cleanup_verified') is not True or report.get('ssh_connection_closed') is not True
            or report.get('expanded_post_exit_audit_verified') is not True or report.get('stop_reason')!='runtime_postexit_unverified'
            or spec.guardian_sha256!=ORIGINAL_SHA or receipt.get('state')!='worker_timeout'
            or post.get('monitor_checks')!=1 or post.get('observed_max_monitor_gap_seconds')!=.6937389047816396
            or audit.get('snapshot',{}).get('gpu_telemetry_complete') is not True
            or cuda.evaluate_cleanup(audit,spec).get('cleanup_verified') is not True):
        raise ValueError('runtime_probe_actual_prior_evidence_changed')
    prior_probe=json.loads(read_pin(PRIOR_PROBE,PRIOR_PROBE_SHA))
    cpu=module(GUARD,GUARD_SHA,'_fixed_prior_metadata_cpu_guard')
    prior_spec=reconstruct(prior_probe['spec'],cpu)
    result=(prior_probe.get('artifact') or {}).get('value') or {}
    if (prior_probe.get('cleanup_verified') is not True or prior_probe.get('ssh_closed') is not True
            or prior_probe.get('post_artifact_fresh_audit_verified') is not True
            or prior_probe.get('source_profile',{}).get('parent_sha256')!='424fb3543823e3b716d52aeaf9ffed66411f56bdd53cb82a339889782df554c2'
            or prior_spec.guardian_sha256!=GUARD_SHA or prior_spec.gpu_uuid is not None
            or (prior_probe.get('post_exit_audit') or {}).get('snapshot',{}).get('gpu_telemetry_complete') is not True
            or cuda.evaluate_cleanup(prior_probe['post_exit_audit'],prior_spec).get('cleanup_verified') is not True
            or result.get('state')!='metadata_probe_failed' or result.get('error_type')!='CalledProcessError'
            or result.get('phase')!='metadata_probe_created' or result.get('monitor_checks')!=1
            or result.get('runtime_payload_hashed') is not False or result.get('model_imported') is not False):
        raise ValueError('runtime_probe_prior_tiny_failure_changed')
    return report


@contextmanager
def idle_training_lock():
    train=module(TRAIN,TRAIN_SHA,'_fixed_metadata_probe_training_lock')
    path=train.QA/'runs'/IDENTITY/'run.json'
    if not path.is_file():raise ValueError('runtime_probe_existing_run_required')
    raw=path.read_bytes()
    with train.RunLedger(IDENTITY) as ledger:
        attempts=ledger.value.get('attempts') or []
        def active(value):
            if isinstance(value,dict):
                return any((key in ('active_job_id','active_protected_job_id') and val is not None) or active(val) for key,val in value.items())
            if isinstance(value,list):return any(active(v) for v in value)
            return False
        if (ledger.value.get('training_run_id')!=RUN or active(ledger.value)
                or ledger.value.get('state')!='blocked' or not attempts or attempts[-1].get('job_id')!=PRIOR.stem
                or attempts[-1].get('report_sha256')!=PRIOR_SHA):
            raise ValueError('runtime_probe_training_owner_not_quiescent')
        yield
        if path.read_bytes()!=raw:raise ValueError('runtime_probe_original_ledger_changed')


def reconstruct(value,guard):
    data=dict(value);command=dict(data.pop('command'));command['arguments']=tuple(command['arguments'])
    command['readonly_file_pins']=tuple(tuple(pin) for pin in command['readonly_file_pins'])
    if command.get('runtime_registration') is not None:
        command['runtime_registration']=guard.LinuxRuntimeRegistration(**command['runtime_registration'])
    for name in ('training_approval_pin','inference_approval_pin'):
        if command.get(name) is not None:command[name]=tuple(command[name])
    return guard.JobSpec(**{**data,'policy':guard.GuardPolicy(**data['policy'])},command=guard.ReviewedCommand(**command))


def cleanup(cuda,audit,spec):
    value=cuda.evaluate_cleanup(audit,spec)
    if audit.get('snapshot',{}).get('gpu_telemetry_complete') is not True:value.update(cleanup_verified=None)
    return value


def validate_success(report,*,guard,expected_parent_sha256):
    """Pure nonqualifying proof verifier; source/raw report origin is separate."""
    def require(value):
        if not value:raise ValueError('runtime_probe_success_evidence_invalid')
    def number(value):return type(value) in (int,float) and math.isfinite(value)
    profile={'parent_sha256':expected_parent_sha256,'cpu_guard_sha256':GUARD_SHA,'cooperative_guard_sha256':COOPERATIVE_SHA,
        'original_guard_sha256':ORIGINAL_SHA,'worker_sha256':WORKER_SHA,'cuda_utility_sha256':CUDA_SHA,'prior_report_sha256':PRIOR_SHA,'prior_probe_report_sha256':PRIOR_PROBE_SHA}
    require(type(WORKER_SHA) is str and re.fullmatch('[0-9a-f]{64}',expected_parent_sha256) is not None)
    require(report.get('purpose')=='owned_cpu_runtime_metadata_probe_v2' and report.get('source_profile')==profile
        and report.get('execution_attempted') is True and report.get('cleanup_verified') is True
        and report.get('ssh_closed') is True and report.get('local_sources_unchanged') is True
        and report.get('post_artifact_fresh_audit_verified') is True
        and report.get('training_qualified') is False and report.get('original_job_cause_reinterpreted') is False
        and all(report.get(k) is False for k in ('checkpoint_read','runtime_payload_hashed','model_imported','gpu_context_created'))
        and type(report.get('exit_code')) is int and report['exit_code']==0)
    spec=reconstruct(report['spec'],guard);job=spec.job_id;cwd='/tmp/mnc-harness-1015/'+job
    expected_pins=((cwd+'/lab_owned_worker_reap_guard.py',GUARD_SHA),(cwd+'/runtime-audit-v6.py',COOPERATIVE_SHA),
        (cwd+'/runtime-audit-v5.py',ORIGINAL_SHA),(cwd+'/runtime-registration.json',RUNTIME_SHA))
    require(str(UUID(job))==job and spec.own_uid==1015 and spec.cwd==cwd and spec.approved_root=='/tmp/mnc-harness-1015'
        and spec.gpu_uuid is None and spec.guardian_sha256==GUARD_SHA and spec.guardian_path==cwd+'/lab_owned_worker_reap_guard.py'
        and spec.command.entrypoint==cwd+'/lab-runtime-metadata-probe-v2.py' and spec.command.entrypoint_sha256==WORKER_SHA
        and spec.command.arguments==('--execute',) and spec.command.runtime_registration is None
        and spec.command.python_executable=='/usr/bin/python3.10'
        and spec.command.python_sha256=='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
        and spec.command.readonly_file_pins==expected_pins
        and spec.policy==guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-ours-first-metadata-diagnostic',mode='cpu',
            max_runtime_seconds=45,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3))
    audit=report.get('post_exit_audit') or {};receipt=audit.get('receipt') or {}
    require(audit.get('snapshot',{}).get('gpu_telemetry_complete') is True and audit.get('proc_scan_complete') is True
        and audit.get('source_pins_unchanged') is True and audit.get('owned_cwd_processes')==[]
        and audit.get('unit_inactive') is True and audit.get('guardian_identity_absent') is True and audit.get('cgroup_members')==[]
        and receipt.get('guardian_sha256')==GUARD_SHA and receipt.get('job_id')==job and receipt.get('state')=='worker_succeeded'
        and receipt.get('unit')==spec.unit and receipt.get('policy_sha256')==spec.policy.fingerprint
        and type(receipt.get('worker_exit_code')) is int and receipt['worker_exit_code']==0
        and type(receipt.get('worker_returncode_after_owned_cleanup')) is int and receipt['worker_returncode_after_owned_cleanup']==0
        and not receipt.get('diagnostic_failure') and not receipt.get('diagnostic_cleanup_failure'))
    guardian=guard.ProcessIdentity(**receipt['guardian']);worker=guard.ProcessIdentity(**receipt['worker'])
    require(guardian.uid==worker.uid==1015 and guardian.cwd==worker.cwd==cwd and guardian.cgroup==worker.cgroup
        and guardian.cgroup.endswith('/'+spec.unit) and '/user-1015.slice/' in guardian.cgroup
        and guardian.pid!=worker.pid and worker.pid==worker.pgid)
    keys={tuple(row) for row in receipt.get('owned_identity_keys',[])}
    require(guardian.key in keys and worker.key in keys)
    for name in ('kernel_control_initial','kernel_control_last','kernel_control_cleanup'):
        control=dict(receipt[name]);control['members']=tuple(control['members'])
        control['cpu_affinities']=tuple((pid,tuple(cores)) for pid,cores in control['cpu_affinities'])
        control['nice_values']=tuple(tuple(v) for v in control['nice_values'])
        control['member_identities']=tuple(guard.ProcessIdentity(**v) for v in control.get('member_identities',()))
        control['retired_members']=tuple(control.get('retired_members',()))
        control=guard.CgroupEvidence(**control)
        require(not guard._control_reasons(control,spec.policy,now=control.observed_monotonic,expected_unit=spec.unit,expected_main_pid=guardian.pid)
            and control.path==guardian.cgroup and set(control.members)=={v.pid for v in control.member_identities})
        if name!='kernel_control_last':require(control.members==(guardian.pid,))
        for identity in control.member_identities:
            require(identity.uid==1015 and identity.cwd==cwd and identity.cgroup==control.path and identity.key in keys)
    snapshot=audit['snapshot'];processes=tuple(guard.GpuProcess(**r) for r in snapshot.get('gpu_processes',()))
    typed=guard.ResourceSnapshot(**{**snapshot,'gpus':tuple(guard.GpuState(**v) for v in snapshot.get('gpus',())),
        'gpu_processes':processes})
    require(number(audit.get('observed_monotonic')) and -.1<=audit['observed_monotonic']-typed.observed_monotonic<=2)
    actual=guard.finalize_cleanup(receipt,unit_inactive=audit['unit_inactive'],cgroup_members=audit['cgroup_members'],
        gpu_processes=processes,guardian_identity_absent=audit['guardian_identity_absent'],gpu_telemetry_complete=True)
    require(actual.get('cleanup_verified') is True)
    row=report.get('artifact') or {};raw=base64.b64decode(row.get('raw_base64',''),validate=True)
    require(row.get('path')==cwd+'/metadata-probe-result.json' and type(row.get('bytes')) is int and 0<len(raw)==row['bytes']<=65536
        and hashlib.sha256(raw).hexdigest()==row.get('sha256') and json.loads(raw)==row.get('value'))
    value=row['value']
    require(value.get('purpose')=='runtime_manifest_cooperative_monitor_probe_v2' and value.get('job_id')==job
        and value.get('state')=='metadata_probe_verified' and value.get('metadata_semantics_equal') is True
        and value.get('original_guard_sha256')==ORIGINAL_SHA and value.get('cooperative_guard_sha256')==COOPERATIVE_SHA
        and value.get('source_sha256')==WORKER_SHA and value.get('nvml_closed') is True
        and value.get('own_user_bus_verified') is True
        and value.get('user_bus_runtime_dir')=='/run/user/1015'
        and value.get('user_bus_address')=='unix:path=/run/user/1015/bus'
        and value.get('restored_environment_keys')==['XDG_RUNTIME_DIR','DBUS_SESSION_BUS_ADDRESS']
        and value.get('diagnostic_failure') is None
        and hashlib.sha256(canonical(value.get('registration'))).hexdigest()==RUNTIME_SHA
        and value.get('training_qualified') is False and value.get('cleanup_verified') is None
        and value.get('full_runtime_tree_verified') is False and value.get('original_job_cause_reinterpreted') is False
        and all(value.get(k) is False for k in ('checkpoint_read','runtime_payload_hashed','model_imported','gpu_context_created'))
        and value.get('file_count')==21218 and value.get('declared_site_bytes')==7294966618
        and type(value.get('monitor_checks')) is int and value['monitor_checks']>0
        and value.get('phase')=='manifest_complete')
    for key in ('observed_max_monitor_gap_seconds','max_control_read_seconds','max_resource_read_seconds','max_monitor_call_seconds'):
        require(number(value.get(key)) and 0<=value[key]<=.5)
    for key in ('old_prefix_seconds','new_prefix_seconds','elapsed_wall_seconds'):
        require(number(value.get(key)) and 0<=value[key]<=30)
    return {'state':'runtime_metadata_probe_verified','job_id':job,'metadata_criteria_equal':True,
        'runtime_payload_verified':False,'training_qualified':False,'cleanup_verified':True,
        'original_job_cause_reinterpreted':False}


def artifact_source(cuda):
    return cuda.COMMON+r'''
import base64
folder=pathlib.Path(c['cwd']);directory(folder);path=folder/'metadata-probe-result.json'
raw=content(path,65536)
print(json.dumps({'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
 'raw_base64':base64.b64encode(raw).decode('ascii'),'value':json.loads(raw)}))
'''


def execute(cuda,guard):
    prior=evidence(cuda);QA.mkdir(parents=True,exist_ok=True)
    pins={str(p):sha(p) for p in (Path(__file__),CUDA,BASE,GUARD,COOPERATIVE,ORIGINAL,WORKER,TRAIN,PRIOR,PRIOR_PROBE)}
    signature=hashlib.sha256(canonical(pins)).hexdigest();claims=QA/'claims';claims.mkdir(exist_ok=True)
    job=str(uuid4())
    with (claims/(signature+'.json')).open('x') as stream:json.dump({'job_id':job,'state':'reserved_never_reset'},stream)
    path=QA/(job+'.json');folder=QA/job;folder.mkdir()
    profile={'parent_sha256':pins[str(Path(__file__))],'cpu_guard_sha256':GUARD_SHA,'cooperative_guard_sha256':COOPERATIVE_SHA,
        'original_guard_sha256':ORIGINAL_SHA,'worker_sha256':WORKER_SHA,'cuda_utility_sha256':CUDA_SHA,'prior_report_sha256':PRIOR_SHA,'prior_probe_report_sha256':PRIOR_PROBE_SHA}
    report={'schema_version':1,'job_id':job,'purpose':'owned_cpu_runtime_metadata_probe_v2','source_profile':profile,'source_pins':pins,
        'started_at':time.time(),'execution_attempted':False,'cleanup_verified':None,'post_artifact_fresh_audit_verified':False,
        'training_qualified':False,'original_job_cause_reinterpreted':False,'checkpoint_read':False,
        'runtime_payload_hashed':False,'model_imported':False,'gpu_context_created':False,'ssh_closed':None}
    cuda.save_report(path,report);client=sftp=channel=spec=None
    try:
        client=cuda.connect()
        if cuda.remote_json(client,cuda.SETUP)!={'own_uid':1015,'root':cuda.ROOT,'python_sha256':cuda.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}:raise ValueError('runtime_probe_remote_platform_changed')
        cwd=cuda.ROOT+'/'+job;registration_raw=canonical(prior['runtime_registration'])
        uploads={'lab_owned_worker_reap_guard.py':read_pin(GUARD,GUARD_SHA),'runtime-audit-v6.py':read_pin(COOPERATIVE,COOPERATIVE_SHA),
            'runtime-audit-v5.py':read_pin(ORIGINAL,ORIGINAL_SHA),'lab-runtime-metadata-probe-v2.py':read_pin(WORKER,WORKER_SHA),
            'runtime-registration.json':registration_raw}
        readonly=tuple((cwd+'/'+name,hashlib.sha256(raw).hexdigest()) for name,raw in uploads.items() if name!='lab-runtime-metadata-probe-v2.py')
        spec=guard.JobSpec(job_id=job,approved_root=cuda.ROOT,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_owned_worker_reap_guard.py',
            guardian_sha256=GUARD_SHA,command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
                entrypoint=cwd+'/lab-runtime-metadata-probe-v2.py',entrypoint_sha256=WORKER_SHA,arguments=('--execute',),readonly_file_pins=readonly,
                review_ref='fixed-runtime-metadata-only-timing-diagnostic-no-training-proof'),
            policy=guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-ours-first-metadata-diagnostic',mode='cpu',
                max_runtime_seconds=45,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3))
        uploads['spec.json']=canonical(asdict(spec));sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        for name,raw in uploads.items():
            with (folder/name).open('xb') as stream:stream.write(raw)
            with sftp.file(cwd+'/'+name,'wx') as stream:sftp.chmod(cwd+'/'+name,0o600);stream.write(raw)
        if not all(sha(p)==expected for p,expected in pins.items()):raise ValueError('runtime_probe_source_changed_before_dispatch')
        report.update(spec=asdict(spec),execution_attempted=True,state='metadata_probe_launch_requested');cuda.save_report(path,report)
        channel=client.get_transport().open_session(timeout=10)
        channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
            *guard.systemd_launch_arguments(spec,cwd+'/spec.json')]))
        started=last=time.monotonic();channel.sendall(b'lease\n');discarded=0
        while not channel.exit_status_ready() and time.monotonic()-started<60:
            if time.monotonic()-last>=.5:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            if discarded>1024**2:raise ValueError('runtime_probe_output_limit')
            time.sleep(.05)
        report['exit_code']=channel.recv_exit_status() if channel.exit_status_ready() else None
    except BaseException as error:
        report.update(error_type=type(error).__name__,error_code=str(error) if isinstance(error,ValueError) and re.fullmatch('runtime_probe_[a-z0-9_]+',str(error)) else None)
        if isinstance(error,cuda.FixedHelperFailure):report['fixed_helper_failure']=error.diagnostic
    finally:
        if channel is not None:
            try:channel.shutdown_write();channel.close()
            except Exception:report['lease_close_unverified']=True
        if sftp is not None:
            try:sftp.close()
            except Exception:report['sftp_close_unverified']=True
        if client is not None:
            try:
                if spec is not None and report['execution_attempted']:
                    constants=cuda.audit_constants(spec);deadline=time.monotonic()+20
                    while True:
                        first=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=10,limit=2*1024**2)
                        report['basic_post_exit_audit']=first;report.update(cleanup(cuda,first,spec));cuda.save_report(path,report)
                        if first.get('unit_inactive') is True or time.monotonic()>deadline:break
                        time.sleep(.25)
                    if first.get('unit_inactive') is True:
                        try:report['artifact']=cuda.remote_json(client,artifact_source(cuda),constants,timeout=10,limit=256*1024)
                        except Exception as error:report['artifact_error_type']=type(error).__name__
                        fresh=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=10,limit=2*1024**2)
                        report['post_exit_audit']=fresh;report.update(cleanup(cuda,fresh,spec));report['post_artifact_fresh_audit_verified']=True
            except BaseException as error:report['audit_error_type']=type(error).__name__
            finally:
                try:client.close();report['ssh_closed']=True
                except Exception:report['ssh_closed']=False
        report['local_sources_unchanged']=all(sha(p)==expected for p,expected in pins.items())
        report.update(ended_at=time.time(),state='metadata_probe_observed');report['elapsed_wall_seconds']=max(0,report['ended_at']-report['started_at'])
        try:
            report['verification']=validate_success(report,guard=guard,expected_parent_sha256=sha(__file__));report['state']='metadata_probe_verified'
        except Exception as error:report['verification_error_type']=type(error).__name__
        cuda.save_report(path,report)
    return {'path':str(path),'sha256':sha(path),'state':report['state'],'cleanup_verified':report.get('cleanup_verified')}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:parser.print_help();return 0
    cuda,guard=dependencies()
    with idle_training_lock():value=execute(cuda,guard)
    print(json.dumps(value));return 0 if value['state']=='metadata_probe_verified' else 1


if __name__=='__main__':raise SystemExit(main())
