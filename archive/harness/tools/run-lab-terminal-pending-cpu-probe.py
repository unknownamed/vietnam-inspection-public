"""Fixed G4 registered-main terminal-pending CPU regression; never GPU proof."""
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
GUARD=PROJECT/'profiles/dfine-shared-quiescent-v4/mnc_harness/lab_training_guard_v5.py'
GUARD_SHA='f493ab1f2921a9b7940ac2f66ecf7bf063eb1c3a2d081bee1030749d8856240f'
DIAGNOSTIC=PROJECT/'mnc_harness/lab_terminal_diagnostics.py'
DIAGNOSTIC_SHA='05f16006fe0afc12f23841864a0c44e28bb0d86934c629b9975f154025653f8b'
WORKER=PROJECT/'tools/lab-terminal-pending-cpu-fixture-v1.py'
WORKER_SHA='a9b604b985a544d60f3f8d63924a5b5f8a94cbaedef92a963cce839e5a4e2d5c'
TRAIN=PROJECT/'tools/run-lab-dfine-train-v5.py'
TRAIN_SHA='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
RUN='00000000-0000-4000-8000-9b15371571e9'
LEDGER=PROJECT/'qa-output/dfine-lab-training-v3/runs'/IDENTITY/'run.json'
LEDGER_SHA='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
QA=PROJECT/'qa-output/lab-terminal-pending-cpu-probe'
PREVIOUS_REPORT=PROJECT/'qa-output/lab-quiescent-cuda-smoke-v3/00000000-0000-4000-8000-e2e4340fa91b.json'
PREVIOUS_REPORT_SHA='161e073b8ba0650aea319e35a0dafdaf182cffbc7a7ec7a070b8ad2c9269b98e'
PREVIOUS_EXIT=PROJECT/'qa-output/lab-quiescent-cuda-smoke-v3/00000000-0000-4000-8000-e2e4340fa91b-external-exit-audit.json'
PREVIOUS_EXIT_SHA='611a3806920964894346375f80300b100f0176464e0be1275dfe8ea980cc4a76'



def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def require(value,code):
    if value is not True:raise ValueError('quiescence_cpu_probe_'+code)


def reconstruct(value,guard):
    data=dict(value);command=dict(data.pop('command'));command['arguments']=tuple(command['arguments'])
    command['readonly_file_pins']=tuple(tuple(v) for v in command['readonly_file_pins'])
    return guard.JobSpec(**{**data,'policy':guard.GuardPolicy(**data['policy'])},command=guard.ReviewedCommand(**command))


def finite(value):return type(value) in (int,float) and math.isfinite(value)


def dependencies():
    require(all(type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None for v in (WORKER_SHA,GUARD_SHA)),'worker_registration_pending')
    raw=UTILITY.read_bytes();require(hashlib.sha256(raw).hexdigest()==UTILITY_SHA,'retained_parent_utility_changed')
    from types import ModuleType
    base=ModuleType('_quiescent_cpu_reviewed_utility');base.__file__=str(UTILITY)
    exec(compile(raw,str(UTILITY),'exec'),base.__dict__)
    cuda=base.module(CUDA,CUDA_SHA,'_quiescent_cpu_cuda_utility');guard=base.module(GUARD,GUARD_SHA,'_quiescent_cpu_guard')
    for path,pin in ((DIAGNOSTIC,DIAGNOSTIC_SHA),(WORKER,WORKER_SHA),(TRAIN,TRAIN_SHA),
                     (PREVIOUS_REPORT,PREVIOUS_REPORT_SHA),(PREVIOUS_EXIT,PREVIOUS_EXIT_SHA)):base.read_pin(path,pin)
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
        guardian_path=cwd+'/lab_guard.py',guardian_sha256=GUARD_SHA,
        command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
            entrypoint=cwd+'/terminal-pending-cpu-fixture.py',entrypoint_sha256=WORKER_SHA,arguments=('--execute',),
            readonly_file_pins=((cwd+'/lab_guard.py',GUARD_SHA),(cwd+'/lab_terminal_diagnostics.py',DIAGNOSTIC_SHA)),
            review_ref='exact-main-cwd-missing-natural-exit-cpu-regression-no-gpu-qualification'),
        policy=guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-ours-first-cpu-quiescence-protocol-probe',mode='cpu',
            max_runtime_seconds=45,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3))


def artifact_source(cuda):
    return cuda.COMMON+r"""
import base64,re
folder=pathlib.Path(c['cwd']);directory(folder)
names=['terminal-pending-cpu-finished.json']+sorted(p.name for p in folder.glob('terminal-trace-*.json'))
if len(names)>17:raise ValueError('cuda_smoke_terminal_artifact_limit')
rows={};total=0
for name in names:
    if name!='terminal-pending-cpu-finished.json' and not re.fullmatch(r'terminal-trace-[0-9]{3}\.json',name):
        raise ValueError('cuda_smoke_terminal_artifact_name')
    raw=content(folder/name,16384);total+=len(raw)
    if total>278528:raise ValueError('cuda_smoke_terminal_artifact_total')
    rows[name]={'path':str(folder/name),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
        'raw_base64':base64.b64encode(raw).decode(),'value':json.loads(raw)}
print(json.dumps({'purpose':'terminal_pending_cpu_actual_artifacts_v1','artifacts':rows,'source_pins_unchanged':source_pins()}))
"""


def validate_success(report,*,guard,expected_parent_sha256):
    """Pure receipt replay. CPU terminal lifecycle only; never CUDA permission."""
    require(report.get('purpose')=='owned_linux_terminal_pending_cpu_regression_v1' and report.get('source_profile')=={
        'parent_sha256':expected_parent_sha256,'worker_sha256':WORKER_SHA,'diagnostic_sha256':DIAGNOSTIC_SHA,
        'guard_sha256':GUARD_SHA,'transport_sha256':CUDA_SHA,'retained_cleanup_utility_sha256':UTILITY_SHA,
        'historical_g3_report_sha256':PREVIOUS_REPORT_SHA,'historical_separate_exit_sha256':PREVIOUS_EXIT_SHA}
        and report.get('execution_attempted') is True and type(report.get('exit_code')) is int and report['exit_code']==0
        and report.get('cleanup_verified') is True and report.get('ssh_closed') is True and report.get('local_sources_unchanged') is True
        and report.get('post_artifact_fresh_audit_verified') is True and report.get('training_qualified') is False
        and report.get('cuda_drained_verified') is False and report.get('original_ledger_unchanged') is True
        and report.get('retained_same_run_ledger_sha256')==report.get('retained_same_run_ledger_post_sha256')==LEDGER_SHA,
        'actual_owned_cpu_regression_and_cleanup_required')
    job=report['job_id'];require(type(job) is str and str(UUID(job))==job,'job_changed');spec=reconstruct(report['spec'],guard)
    fixed=type('Fixed',(),{'ROOT':'/tmp/mnc-harness-1015','PYTHON':'/usr/bin/python3.10',
        'PYTHON_SHA':'a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'})()
    require(canonical(asdict(spec))==canonical(asdict(make_spec(fixed,guard,job))),'fixed_cpu_recipe_changed')
    previous=None;receipt=None
    for audit in (report.get('basic_post_exit_audit') or {},report.get('post_exit_audit') or {}):
        r=audit.get('receipt') or {};snapshot=audit.get('snapshot') or {};now=audit.get('observed_monotonic')
        require(audit.get('unit_inactive') is True and audit.get('cgroup_members')==[] and audit.get('guardian_identity_absent') is True
            and audit.get('owned_cwd_processes')==[] and audit.get('source_pins_unchanged') is True and audit.get('proc_scan_complete') is True
            and snapshot.get('gpu_telemetry_complete') is True and finite(now) and finite(snapshot.get('observed_monotonic'))
            and 0<=now-snapshot['observed_monotonic']<=spec.policy.max_snapshot_age_seconds
            and (previous is None or now>previous),'two_fresh_actual_outer_absences_required')
        previous=now
        require(r.get('job_id')==job and r.get('guardian_sha256')==GUARD_SHA and r.get('gpu_uuid') is None
            and r.get('state')=='worker_succeeded' and type(r.get('worker_exit_code')) is int and r['worker_exit_code']==0
            and r.get('worker_cleanup_verified') is True and r.get('policy_sha256')==spec.policy.fingerprint
            and r.get('quiescence_final_poll_freshness_verified') is True
            and type(r.get('quiescence_monitor_checks')) is int and r['quiescence_monitor_checks']>0
            and finite(r.get('quiescence_observed_max_gap_seconds')) and 0<=r['quiescence_observed_max_gap_seconds']<=.5,
            'actual_owned_cpu_success_and_fresh_guard_required')
        identities=[guard.ProcessIdentity(**r[k]) for k in ('guardian','worker')]
        require(all(x.uid==1015 and x.cwd==spec.cwd and x.cgroup.endswith('/'+spec.unit) for x in identities)
            and identities[1].pid==identities[1].pgid,'exact_registered_cpu_worker_required')
        processes=tuple(guard.GpuProcess(**v) for v in snapshot['gpu_processes'])
        require(guard.finalize_cleanup(r,unit_inactive=True,cgroup_members=[],gpu_processes=processes,
            gpu_telemetry_complete=True,guardian_identity_absent=True)['cleanup_verified'] is True,'typed_outer_cleanup_required')
        for name in ('kernel_control_initial','kernel_control_last','kernel_control_cleanup'):
            control=dict(r[name]);control['members']=tuple(control['members']);control['cpu_affinities']=tuple((p,tuple(c)) for p,c in control['cpu_affinities'])
            control['nice_values']=tuple(tuple(v) for v in control['nice_values']);control['retired_members']=tuple(control['retired_members'])
            control['member_identities']=tuple(guard.ProcessIdentity(**v) for v in control['member_identities']);value=guard.CgroupEvidence(**control)
            require(not guard._control_reasons(value,spec.policy,now=value.observed_monotonic,expected_unit=spec.unit,
                expected_main_pid=identities[0].pid),'actual_unchanged_kernel_caps_required')
        if receipt is not None:require(canonical(receipt)==canonical(r),'same_closed_receipt_required')
        receipt=r
    events=receipt.get('terminal_pending_events');reaps=receipt.get('main_popen_reap_events');worker=receipt['worker'];guardian=receipt['guardian']
    require(type(events) is list and len(events)==1 and type(reaps) is list and len(reaps)==1,'actual_pending_path_and_reap_required')
    event=events[0];initial=event.get('initial_structural_observation') or {};reap=reaps[0];key=[worker[k] for k in ('pid','uid','start_ticks')]
    require(event.get('purpose')=='exact_registered_main_terminal_pending_v1' and event.get('pid')==worker['pid']
        and event.get('identity_key')==key and event.get('guardian_key')==[guardian[k] for k in ('pid','uid','start_ticks')]
        and event.get('state')=='natural_exit_and_two_absences_verified' and event.get('current_directory_verified') is False
        and event.get('signals_sent') is False and event.get('wait_completed') is True and type(event.get('returncode')) is int and event['returncode']==0
        and event.get('operational_algorithm_changed') is True
        and event.get('retirement_accepted_while_present') is False and event.get('proc_absence_checks')==event.get('fresh_cgroup_absence_checks')==2
        and finite(event.get('started_monotonic')) and finite(event.get('ended_monotonic'))
        and 0<=event['ended_monotonic']-event['started_monotonic']<=2,'actual_natural_wait_then_absence_required')
    require(initial.get('key')==key and initial.get('parent_pid')==guardian['pid'] and initial.get('process_group')==worker['pid']
        and initial.get('same_owned_cgroup') is True and initial.get('previous_full_directory_verified') is True
        and initial.get('current_directory_verified') is False and initial.get('current_cwd_error_errno')==2
        and initial.get('accepted_as_retired') is False and type(initial.get('proc_state')) is str,
        'observed_missing_cwd_not_invented_current_directory_required')
    samples=event.get('samples');require(type(samples) is list and 1<=len(samples)<=128,'actual_pending_samples_required')
    previous=None
    for sample in samples:
        when=sample.get('sampled_monotonic');gap=sample.get('actual_gap_seconds')
        require(finite(when) and finite(gap) and 0<=gap<=.5 and (previous is None or when>previous)
            and sample.get('current_main_cwd_verified') is False and sample.get('host_and_kernel_protection_verified') is True and sample.get('selected_gpu_protection_checked') is False
            and guardian['pid'] in sample.get('control_members',[]) and type(sample.get('control_readback_sha256')) is str
            and re.fullmatch('[0-9a-f]{64}',sample['control_readback_sha256']) is not None,'continuous_pending_protection_required')
        previous=when
    require(reap.get('identity_key')==key and reap.get('owned_popen') is True and reap.get('wait_returned') is True
        and type(reap.get('returncode')) is int and reap['returncode']==0 and reap.get('signals_sent') is False and reap.get('candidate_accepted_while_present') is False
        and reap.get('current_directory_verified') is False and reap.get('post_reap_proc_absence_checks')==reap.get('post_reap_cgroup_absence_checks')==2,
        'actual_reaped_and_twice_absent_required')
    proof=report.get('artifact') or {};rows=proof.get('artifacts');require(proof.get('purpose')=='terminal_pending_cpu_actual_artifacts_v1'
        and proof.get('source_pins_unchanged') is True and type(rows) is dict and 'terminal-pending-cpu-finished.json' in rows,'actual_source_marker_required')
    pin=rows['terminal-pending-cpu-finished.json'];raw=base64.b64decode(pin['raw_base64'],validate=True)
    require(pin.get('path')==spec.cwd+'/terminal-pending-cpu-finished.json' and type(pin.get('bytes')) is int
        and 0<len(raw)<=16384 and len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin.get('sha256')
        and json.loads(raw)==pin.get('value')=={'schema_version':1,'purpose':'owned_cpu_terminal_pending_fixture_finished_v1','job_id':job,
            'worker':{k:worker[k] for k in ('pid','uid','start_ticks','pgid')},'guardian_key':[guardian[k] for k in ('pid','uid','start_ticks')],
            'worker_sha256':WORKER_SHA,'no_GPU_calls':True},'actual_fixed_cpu_completion_marker_required')
    return {'state':'owned_registered_main_terminal_pending_cpu_verified','job_id':job,'cleanup_verified':True,
        'actual_pending_and_cwd_enoent_observed':True,'actual_trusted_popen_reap_and_two_absences':True,'gpu_sharing_qualified':False,
        'cuda_drained_verified':False,'training_qualified':False,'gpu_resume_authorized':False,'historical_g3_failure_rewritten':False}


def execute(base,cuda,guard,ledger_sha):
    pins={str(p):sha(p) for p in (Path(__file__),UTILITY,CUDA,GUARD,DIAGNOSTIC,WORKER,TRAIN,PREVIOUS_REPORT,PREVIOUS_EXIT)}
    QA.mkdir(parents=True,exist_ok=True);claims=QA/'claims';claims.mkdir(exist_ok=True);job=str(uuid4());signature=hashlib.sha256(canonical({'pins':pins,'ledger_sha256':ledger_sha})).hexdigest()
    with (claims/(signature+'.json')).open('x') as stream:json.dump({'job_id':job,'created_at':time.time(),'state':'reserved_never_reset'},stream)
    path=QA/(job+'.json');folder=QA/job;folder.mkdir();spec=None;client=sftp=channel=None
    report={'schema_version':1,'purpose':'owned_linux_terminal_pending_cpu_regression_v1','job_id':job,'started_at':time.time(),
        'source_profile':{'parent_sha256':pins[str(Path(__file__))],'worker_sha256':WORKER_SHA,'diagnostic_sha256':DIAGNOSTIC_SHA,
            'guard_sha256':GUARD_SHA,'transport_sha256':CUDA_SHA,'retained_cleanup_utility_sha256':UTILITY_SHA,
        'historical_g3_report_sha256':PREVIOUS_REPORT_SHA,'historical_separate_exit_sha256':PREVIOUS_EXIT_SHA},
        'source_pins':pins,'retained_same_run_ledger_sha256':ledger_sha,'execution_attempted':False,'cleanup_verified':None,
        'post_artifact_fresh_audit_verified':False,'ssh_closed':None,'training_qualified':False,'cuda_drained_verified':False}
    cuda.save_report(path,report)
    try:
        client=cuda.connect();require(cuda.remote_json(client,cuda.SETUP)=={'own_uid':1015,'root':cuda.ROOT,'python_sha256':cuda.PYTHON_SHA,
            'python_version':[3,10,12],'isolated':True,'no_site':True},'remote_platform_changed')
        spec=make_spec(cuda,guard,job);uploads={'lab_guard.py':base.read_pin(GUARD,GUARD_SHA),
            'lab_terminal_diagnostics.py':base.read_pin(DIAGNOSTIC,DIAGNOSTIC_SHA),'terminal-pending-cpu-fixture.py':base.read_pin(WORKER,WORKER_SHA),
            'spec.json':canonical(asdict(spec))}
        sftp=client.open_sftp();sftp.mkdir(spec.cwd,mode=0o700)
        for name,raw in uploads.items():
            with (folder/name).open('xb') as stream:stream.write(raw)
            with sftp.file(spec.cwd+'/'+name,'wx') as stream:sftp.chmod(spec.cwd+'/'+name,0o600);stream.write(raw)
        require(all(sha(p)==pin for p,pin in pins.items()),'source_changed_before_dispatch')
        report.update(spec=asdict(spec),execution_attempted=True,state='terminal_pending_cpu_launch_requested');cuda.save_report(path,report)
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
                        try:report['artifact']=cuda.remote_json(client,artifact_source(cuda),constants,timeout=10,limit=1024*1024)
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
        try:report['verification']=validate_success(report,guard=guard,expected_parent_sha256=sha(__file__));report['state']='terminal_pending_cpu_verified'
        except Exception as error:
            code=str(error) if type(error) is ValueError else ''
            report.update(state='terminal_pending_cpu_not_verified',verification_error_type=type(error).__name__,
                verification_error_code=code if re.fullmatch('(?:quiescence_cpu_probe|lab)_[a-z0-9_]{1,140}',code) else None)
        cuda.save_report(path,report)
    return {'path':str(path),'sha256':sha(path),'state':report['state'],'cleanup_verified':report.get('cleanup_verified'),'cuda_drained_verified':False}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');args=p.parse_args(argv)
    if not args.execute:return 0
    base,cuda,guard=dependencies()
    with idle_training_lock(base) as ledger_sha:value=execute(base,cuda,guard,ledger_sha)
    print(json.dumps(value));return 0 if value['state']=='terminal_pending_cpu_verified' else 1


if __name__=='__main__':raise SystemExit(main())
