"""Explicit short LAB CPU-only protocol fixture; default inert, never GPU proof."""
from __future__ import annotations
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
import time
from uuid import UUID,uuid4

PROJECT=Path(__file__).resolve().parents[1]
UTILITY=PROJECT/'tools/run-lab-runtime-metadata-probe-v2.py'
UTILITY_SHA='37db3af7a04e3a8b3692df0e6a0106422731109c9de9371968c9d5a4840f8d3f'
CUDA=PROJECT/'tools/run-lab-cuda-smoke.py'
CUDA_SHA='b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
GUARD=PROJECT/'mnc_harness/lab_owned_worker_reap_guard.py'
GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
PROTOCOL=PROJECT/'mnc_harness/lab_gpu_quiescence_v2.py'
PROTOCOL_SHA='fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b'
WORKER=PROJECT/'tools/lab-gpu-quiescence-cpu-probe.py'
WORKER_SHA='31bf893b035a1b3ba27b1cd6196a56495d6f1253d7fe80aaba0addbe6ef16e66'
TRAIN=PROJECT/'tools/run-lab-dfine-train-v5.py'
TRAIN_SHA='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
RUN='00000000-0000-4000-8000-9b15371571e9'
LEDGER=PROJECT/'qa-output/dfine-lab-training-v3/runs'/IDENTITY/'run.json'
LEDGER_SHA='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
QA=PROJECT/'qa-output/lab-gpu-quiescence-cpu-probe'


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def require(value,code):
    if value is not True:raise ValueError('quiescence_cpu_probe_'+code)


def reconstruct(value,guard):
    data=dict(value);command=dict(data.pop('command'));command['arguments']=tuple(command['arguments'])
    command['readonly_file_pins']=tuple(tuple(v) for v in command['readonly_file_pins'])
    return guard.JobSpec(**{**data,'policy':guard.GuardPolicy(**data['policy'])},command=guard.ReviewedCommand(**command))


def finite(value):return type(value) in (int,float) and math.isfinite(value)


def validate_messages(value,binding):
    messages=value['protocol_messages'];require(type(messages) is dict and set(messages)=={
        'quiescence-'+kind+'-%06d.json'%index for index in range(1,5) for kind in ('ack','release')},'all_messages_required')
    previous=None;history=[]
    for index,stage in enumerate(('initializing','training','cpu_maintenance','training'),1):
        ack=messages['quiescence-ack-%06d.json'%index];release=messages['quiescence-release-%06d.json'%index]
        require(type(ack) is dict and set(ack)=={'schema_version','purpose','binding','sequence','stage','synchronize_started_monotonic',
            'drained_monotonic','synchronize_completed','no_launch_until_release'} and type(ack['schema_version']) is int and ack['schema_version']==1
            and ack['purpose']=='selected_gpu_cuda_drained_quiet_window_v2' and ack['binding']==binding
            and type(ack['sequence']) is int and ack['sequence']==index and ack['stage']==stage
            and finite(ack['synchronize_started_monotonic']) and finite(ack['drained_monotonic'])
            and ack['synchronize_started_monotonic']<=ack['drained_monotonic'] and ack['synchronize_completed'] is True
            and ack['no_launch_until_release'] is True,'actual_ack_packet_changed')
        require(type(release) is dict and set(release)=={'schema_version','purpose','binding','sequence','stage','ack_sha256','released_monotonic',
            'quiet_first_monotonic','quiet_last_monotonic','quiet_sample_count','quiet_max_gap_seconds'}
            and type(release['schema_version']) is int and release['schema_version']==1 and release['purpose']==ack['purpose']
            and release['binding']==binding and type(release['sequence']) is int and release['sequence']==index and release['stage']==stage
            and release['ack_sha256']==hashlib.sha256(canonical(ack)).hexdigest()
            and all(finite(release[k]) for k in ('released_monotonic','quiet_first_monotonic','quiet_last_monotonic','quiet_max_gap_seconds'))
            and release['quiet_first_monotonic']-ack['drained_monotonic']>=1.1
            and release['quiet_last_monotonic']-release['quiet_first_monotonic']>=2.1
            and release['quiet_last_monotonic']<=release['released_monotonic']
            and 0<=release['released_monotonic']-ack['drained_monotonic']<=5.
            and type(release['quiet_sample_count']) is int and release['quiet_sample_count']>=3
            and 0<=release['quiet_max_gap_seconds']<=.5,'actual_release_packet_changed')
        if previous is not None:require(ack['synchronize_started_monotonic']>=previous,'shared_monotonic_regressed')
        previous=release['released_monotonic'];history.append({'sequence':index,'stage':stage,'drained_monotonic':ack['drained_monotonic'],
            'released_monotonic':release['released_monotonic'],'quiet_sample_count':release['quiet_sample_count']})
    require(value['child_result']['pacing']['bounded_window_history']==history,'actual_window_history_changed')
    return release


def dependencies():
    require(type(WORKER_SHA) is str and re.fullmatch('[0-9a-f]{64}',WORKER_SHA) is not None,'worker_registration_pending')
    raw=UTILITY.read_bytes();require(hashlib.sha256(raw).hexdigest()==UTILITY_SHA,'retained_parent_utility_changed')
    from types import ModuleType
    base=ModuleType('_quiescent_cpu_reviewed_utility');base.__file__=str(UTILITY)
    exec(compile(raw,str(UTILITY),'exec'),base.__dict__)
    cuda=base.module(CUDA,CUDA_SHA,'_quiescent_cpu_cuda_utility');guard=base.module(GUARD,GUARD_SHA,'_quiescent_cpu_guard')
    for path,pin in ((PROTOCOL,PROTOCOL_SHA),(WORKER,WORKER_SHA),(TRAIN,TRAIN_SHA)):base.read_pin(path,pin)
    return base,cuda,guard


def has_active(value):
    if type(value) is dict:return any((k.startswith('active_') and k.endswith('_id') and v is not None) or has_active(v) for k,v in value.items())
    if type(value) is list:return any(has_active(v) for v in value)
    return False


@contextmanager
def idle_training_lock(base):
    train=base.module(TRAIN,TRAIN_SHA,'_quiescent_cpu_same_run_lock');path=train.QA/'runs'/IDENTITY/'run.json'
    require(path.is_file() and not path.is_symlink(),'existing_run_required');before=path.read_bytes()
    require(hashlib.sha256(before).hexdigest()==LEDGER_SHA,'fixed_450_history_changed')
    with train.RunLedger(IDENTITY) as ledger:
        require(ledger.value['training_run_id']==RUN and not has_active(ledger.value) and bool(ledger.value['attempts']),'same_run_active_or_missing')
        yield hashlib.sha256(before).hexdigest()
        require(path.read_bytes()==before,'original_ledger_changed')


def make_spec(cuda,guard,job):
    cwd=cuda.ROOT+'/'+job
    return guard.JobSpec(job_id=job,approved_root=cuda.ROOT,cwd=cwd,own_uid=1015,
        guardian_path=cwd+'/lab_owned_worker_reap_guard.py',guardian_sha256=GUARD_SHA,
        command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
            entrypoint=cwd+'/lab-gpu-quiescence-cpu-probe.py',entrypoint_sha256=WORKER_SHA,arguments=('--execute',),
            readonly_file_pins=((cwd+'/lab_owned_worker_reap_guard.py',GUARD_SHA),(cwd+'/lab_gpu_quiescence.py',PROTOCOL_SHA)),
            review_ref='owned-linux-cpu-file-handshake-no-cuda-no-training-qualification'),
        policy=guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-ours-first-cpu-quiescence-protocol-probe',mode='cpu',
            max_runtime_seconds=45,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3))


def artifact_source(cuda):
    return cuda.COMMON+r'''
import base64
folder=pathlib.Path(c['cwd']);directory(folder);path=folder/'cpu-protocol-result.json';raw=content(path,65536)
print(json.dumps({'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
 'raw_base64':base64.b64encode(raw).decode('ascii'),'value':json.loads(raw)}))
'''


def validate_success(report,*,guard,expected_parent_sha256):
    require(report.get('purpose')=='owned_linux_cpu_quiescence_protocol_probe_v1' and report.get('source_profile')=={
        'parent_sha256':expected_parent_sha256,'worker_sha256':WORKER_SHA,'protocol_sha256':PROTOCOL_SHA,
        'guard_sha256':GUARD_SHA,'transport_sha256':CUDA_SHA,'retained_cleanup_utility_sha256':UTILITY_SHA}
        and report.get('execution_attempted') is True and report.get('exit_code')==0 and type(report.get('exit_code')) is int
        and report.get('cleanup_verified') is True and report.get('ssh_closed') is True
        and report.get('local_sources_unchanged') is True and report.get('post_artifact_fresh_audit_verified') is True
        and report.get('training_qualified') is False and report.get('cuda_drained_verified') is False
        and report.get('retained_same_run_ledger_sha256')==report.get('retained_same_run_ledger_post_sha256')==LEDGER_SHA
        and report.get('original_ledger_unchanged') is True,'qualified_cpu_transport_required')
    spec_value=report['spec'];job=report['job_id'];require(str(UUID(job))==job and spec_value['job_id']==job,'job_changed')
    spec=reconstruct(spec_value,guard)
    require(asdict(spec)==asdict(make_spec(type('Fixed',(),{'ROOT':'/tmp/mnc-harness-1015','PYTHON':'/usr/bin/python3.10',
        'PYTHON_SHA':'a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'})(),guard,job)),'cpu_recipe_changed')
    audit=report.get('post_exit_audit') or {};receipt=audit.get('receipt') or {};snapshot=audit.get('snapshot') or {}
    require(audit.get('unit_inactive') is True and audit.get('cgroup_members')==[] and audit.get('guardian_identity_absent') is True
        and audit.get('owned_cwd_processes')==[] and audit.get('proc_scan_complete') is True and audit.get('source_pins_unchanged') is True
        and snapshot.get('gpu_telemetry_complete') is True and receipt.get('worker_cleanup_verified') is True
        and receipt.get('worker_exit_code')==0 and receipt.get('state')=='worker_succeeded'
        and receipt.get('guardian_sha256')==GUARD_SHA and receipt.get('job_id')==job and receipt.get('policy_sha256')==spec.policy.fingerprint,
        'actual_outer_cleanup_required')
    identities=[guard.ProcessIdentity(**receipt[n]) for n in ('guardian','worker')];keys={tuple(v) for v in receipt['owned_identity_keys']}
    for identity in identities:require(identity.key in keys and identity.uid==1015 and identity.cwd==spec.cwd and identity.cgroup.endswith('/'+spec.unit),'outer_identity_changed')
    for name in ('kernel_control_initial','kernel_control_last','kernel_control_cleanup'):
        value=dict(receipt[name]);value['members']=tuple(value['members']);value['cpu_affinities']=tuple((p,tuple(c)) for p,c in value['cpu_affinities'])
        value['nice_values']=tuple(tuple(v) for v in value['nice_values']);value['member_identities']=tuple(guard.ProcessIdentity(**v) for v in value['member_identities'])
        value['retired_members']=tuple(value['retired_members']);control=guard.CgroupEvidence(**value)
        require(not guard._control_reasons(control,spec.policy,now=control.observed_monotonic,expected_unit=spec.unit,expected_main_pid=identities[0].pid),'kernel_controls_changed')
    processes=tuple(guard.GpuProcess(**v) for v in snapshot['gpu_processes'])
    require(guard.finalize_cleanup(receipt,unit_inactive=True,cgroup_members=[],gpu_processes=processes,guardian_identity_absent=True,
        gpu_telemetry_complete=True)['cleanup_verified'] is True,'typed_outer_cleanup_required')
    row=report.get('artifact') or {};raw=base64.b64decode(row.get('raw_base64',''),validate=True)
    require(row.get('path')==spec.cwd+'/cpu-protocol-result.json' and 0<len(raw)<=65536 and row.get('bytes')==len(raw)
        and hashlib.sha256(raw).hexdigest()==row.get('sha256') and json.loads(raw)==row.get('value'),'actual_transport_artifact_required')
    value=row['value'];child=guard.ProcessIdentity(**value['child_identity']);supervisor=guard.ProcessIdentity(**value['supervisor_identity'])
    require(value.get('state')=='cpu_transport_handshake_verified' and value.get('job_id')==job and value.get('child_cleanup_verified') is True
        and value.get('protocol_sha256')==PROTOCOL_SHA and value.get('source_sha256')==WORKER_SHA
        and value.get('actual_linux_identity_and_monotonic') is True and supervisor==identities[1]
        and child.key in keys and child.pid==child.pgid and child.uid==1015 and child.cwd==spec.cwd and child.cgroup==supervisor.cgroup
        and value.get('gpu_snapshot_provenance')=='explicit_synthetic_CPU_fixture'
        and all(value.get(k) is False for k in ('cuda_synchronize_called','cuda_drained_verified','NVML_called','GPU_context_created','model_imported','training_qualified','gpu_resume_authorized')),
        'cpu_fixture_scope_or_identity_changed')
    binding=value['binding']
    require(type(binding) is dict and set(binding)=={'job_id','cwd','boot_id','gpu_uuid','worker','guardian_key','policy_sha256','profile_sha256'}
        and binding['gpu_uuid']=='GPU-CPU-FIXTURE-00000001' and binding['policy_sha256']==spec.policy.fingerprint
        and binding['profile_sha256']==hashlib.sha256(b'owned_linux_cpu_protocol_transport_only_v1').hexdigest(),'fixed_cpu_binding_required')
    require(binding['worker']=={k:getattr(child,k) for k in ('pid','uid','start_ticks','pgid')}
        and binding['guardian_key']==list(supervisor.key) and binding['job_id']==job and binding['cwd']==spec.cwd
        and binding['boot_id']==value['boot_id'],'binding_identity_changed')
    child_pacing=value['child_result']['pacing'];guardian_pacing=value['guardian_pacing']
    require(child_pacing['binding']==guardian_pacing['binding']==binding
        and child_pacing['completed_quiet_windows']==guardian_pacing['completed_quiet_windows']==4
        and child_pacing['training_gate_opened'] is True and value['child_result']['cpu_barrier_calls']==4
        and child_pacing['last_release']==guardian_pacing['last_release'],'two_real_file_windows_required')
    require(validate_messages(value,binding)==child_pacing['last_release'],'last_message_changed')
    require(value['child_result']['full_180_second_maintenance_timeout_tested'] is False
        and finite(value['child_result']['actual_cpu_maintenance_seconds']) and .2<=value['child_result']['actual_cpu_maintenance_seconds']<2.,'actual_short_cpu_maintenance_required')
    return {'state':'owned_cpu_protocol_transport_verified','job_id':job,'cleanup_verified':True,'actual_linux_identity_and_monotonic':True,
        'completed_windows':4,'cuda_drained_verified':False,'gpu_sharing_qualified':False,'training_qualified':False,'original_ledger_modified':False}


def execute(base,cuda,guard,ledger_sha):
    pins={str(p):sha(p) for p in (Path(__file__),UTILITY,CUDA,GUARD,PROTOCOL,WORKER,TRAIN)}
    QA.mkdir(parents=True,exist_ok=True);claims=QA/'claims';claims.mkdir(exist_ok=True);job=str(uuid4());signature=hashlib.sha256(canonical({'pins':pins,'ledger_sha256':ledger_sha})).hexdigest()
    with (claims/(signature+'.json')).open('x') as stream:json.dump({'job_id':job,'created_at':time.time(),'state':'reserved_never_reset'},stream)
    path=QA/(job+'.json');folder=QA/job;folder.mkdir();spec=None;client=sftp=channel=None
    report={'schema_version':1,'purpose':'owned_linux_cpu_quiescence_protocol_probe_v1','job_id':job,'started_at':time.time(),
        'source_profile':{'parent_sha256':pins[str(Path(__file__))],'worker_sha256':WORKER_SHA,'protocol_sha256':PROTOCOL_SHA,
            'guard_sha256':GUARD_SHA,'transport_sha256':CUDA_SHA,'retained_cleanup_utility_sha256':UTILITY_SHA},
        'source_pins':pins,'retained_same_run_ledger_sha256':ledger_sha,'execution_attempted':False,'cleanup_verified':None,
        'post_artifact_fresh_audit_verified':False,'ssh_closed':None,'training_qualified':False,'cuda_drained_verified':False}
    cuda.save_report(path,report)
    try:
        client=cuda.connect();require(cuda.remote_json(client,cuda.SETUP)=={'own_uid':1015,'root':cuda.ROOT,'python_sha256':cuda.PYTHON_SHA,
            'python_version':[3,10,12],'isolated':True,'no_site':True},'remote_platform_changed')
        spec=make_spec(cuda,guard,job);uploads={'lab_owned_worker_reap_guard.py':base.read_pin(GUARD,GUARD_SHA),
            'lab_gpu_quiescence.py':base.read_pin(PROTOCOL,PROTOCOL_SHA),'lab-gpu-quiescence-cpu-probe.py':base.read_pin(WORKER,WORKER_SHA),
            'spec.json':canonical(asdict(spec))}
        sftp=client.open_sftp();sftp.mkdir(spec.cwd,mode=0o700)
        for name,raw in uploads.items():
            with (folder/name).open('xb') as stream:stream.write(raw)
            with sftp.file(spec.cwd+'/'+name,'wx') as stream:sftp.chmod(spec.cwd+'/'+name,0o600);stream.write(raw)
        require(all(sha(p)==pin for p,pin in pins.items()),'source_changed_before_dispatch')
        report.update(spec=asdict(spec),execution_attempted=True,state='cpu_protocol_launch_requested');cuda.save_report(path,report)
        channel=client.get_transport().open_session(timeout=10)
        channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
            *guard.systemd_launch_arguments(spec,spec.cwd+'/spec.json')]))
        started=last=time.monotonic();channel.sendall(b'lease\n');discarded=0
        while not channel.exit_status_ready() and time.monotonic()-started<60:
            if time.monotonic()-last>=.5:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            require(discarded<=1024**2,'output_limit');time.sleep(.05)
        report['exit_code']=channel.recv_exit_status() if channel.exit_status_ready() else None
    except BaseException as error:
        report['error_type']=type(error).__name__
        text=str(error);report['error_code']=text if type(error) is ValueError and re.fullmatch('(?:quiescence_cpu_probe|lab)_[a-z0-9_]{1,140}',text) else None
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
                        report['basic_post_exit_audit']=first;report.update(base.cleanup(cuda,first,spec));cuda.save_report(path,report)
                        if first.get('unit_inactive') is True or time.monotonic()>deadline:break
                        time.sleep(.25)
                    if first.get('unit_inactive') is True:
                        try:report['artifact']=cuda.remote_json(client,artifact_source(cuda),constants,timeout=10,limit=256*1024)
                        except Exception as error:report['artifact_error_type']=type(error).__name__
                        fresh=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=10,limit=2*1024**2)
                        report['post_exit_audit']=fresh;report.update(base.cleanup(cuda,fresh,spec));report['post_artifact_fresh_audit_verified']=True
            except BaseException as error:report['audit_error_type']=type(error).__name__
            finally:
                try:client.close();report['ssh_closed']=True
                except Exception:report['ssh_closed']=False
        report['local_sources_unchanged']=all(sha(p)==pin for p,pin in pins.items());report['elapsed_wall_seconds']=time.time()-report['started_at']
        try:
            report['retained_same_run_ledger_post_sha256']=sha(LEDGER)
            report['original_ledger_unchanged']=ledger_sha==report['retained_same_run_ledger_post_sha256']==LEDGER_SHA
        except Exception as error:report.update(original_ledger_unchanged=False,ledger_readback_error_type=type(error).__name__)
        try:report['verification']=validate_success(report,guard=guard,expected_parent_sha256=sha(__file__));report['state']='cpu_protocol_transport_verified'
        except Exception as error:report.update(state='cpu_protocol_not_verified',verification_error_type=type(error).__name__)
        cuda.save_report(path,report)
    return {'path':str(path),'sha256':sha(path),'state':report['state'],'cleanup_verified':report.get('cleanup_verified'),'cuda_drained_verified':False}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');args=p.parse_args(argv)
    if not args.execute:return 0
    base,cuda,guard=dependencies()
    with idle_training_lock(base) as ledger_sha:value=execute(base,cuda,guard,ledger_sha)
    print(json.dumps(value));return 0 if value['state']=='cpu_protocol_transport_verified' else 1


if __name__=='__main__':raise SystemExit(main())
