"""Short owned Linux terminal diagnostic. Default closed; no model/CUDA authority."""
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
CPU_PARENT=PROJECT/'tools/run-lab-gpu-quiescence-cpu-probe-v2.py'
CPU_PARENT_SHA='d0de89a4e4df736911bddf44a6371e4376c68c84c9d38da00f72124d65dc7a32'
CPU_REPORT=PROJECT/'qa-output/lab-gpu-quiescence-cpu-probe/00000000-0000-4000-8000-18784699ba63.json'
CPU_REPORT_SHA='8c5d12644b723fc597e94b1c1ba285e0fba7932322600146fcb2388e7142b74d'
CPU_SOURCE=PROJECT/'tools/lab-gpu-quiescence-cpu-probe.py'
CPU_SOURCE_SHA='31bf893b035a1b3ba27b1cd6196a56495d6f1253d7fe80aaba0addbe6ef16e66'
UTILITY=PROJECT/'tools/run-lab-runtime-metadata-probe-v2.py'
UTILITY_SHA='37db3af7a04e3a8b3692df0e6a0106422731109c9de9371968c9d5a4840f8d3f'
CUDA=PROJECT/'tools/run-lab-cuda-smoke.py'
CUDA_SHA='b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
GUARD=PROJECT/'mnc_harness/lab_owned_worker_reap_guard.py'
GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
TERMINAL_GUARD=PROJECT/'profiles/dfine-shared-quiescent-v2/mnc_harness/lab_training_guard_v5.py'
TERMINAL_GUARD_SHA='b190026bb06ad4d66d6bec86813cc6d50fe7fbcfc142169d13c5c447cbcbdae0'
DIAGNOSTIC=PROJECT/'mnc_harness/lab_terminal_diagnostics.py'
DIAGNOSTIC_SHA='05f16006fe0afc12f23841864a0c44e28bb0d86934c629b9975f154025653f8b'
WORKER=PROJECT/'tools/lab-terminal-lifecycle-cpu-probe.py'
WORKER_SHA='c35440ce63e60798349562ec069711f2b9a74484954768df96427774a0c94e34'
TRAIN=PROJECT/'tools/run-lab-dfine-train-v5.py'
TRAIN_SHA='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
RUN='00000000-0000-4000-8000-9b15371571e9'
LEDGER=PROJECT/'qa-output/dfine-lab-training-v3/runs'/IDENTITY/'run.json'
LEDGER_SHA='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
HISTORICAL=PROJECT/'qa-output/lab-quiescent-cuda-smoke-v2/00000000-0000-4000-8000-b6a5ba74015d.json'
HISTORICAL_SHA='7c6374cc2452265b7cce35f30c5be69d0d91f202418a60f6a9072181f5f4a17c'
EXTERNAL=PROJECT/'qa-output/lab-quiescent-cuda-smoke-v2/00000000-0000-4000-8000-b6a5ba74015d-external-exit-audit.json'
EXTERNAL_SHA='f3b016128e2890997596b9d9858fd991b126c13a96c0f50bfba9f569bb8d9541'
QA=PROJECT/'qa-output/lab-terminal-lifecycle-cpu-probe'
FALSE_FLAGS=('historical_g2_cause_confirmed','cuda_synchronize_called','cuda_drained_verified',
             'GPU_context_created','model_imported','training_qualified','gpu_resume_authorized')


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def require(value,code):
    if value is not True:raise ValueError('terminal_cpu_probe_'+code)


def reconstruct(value,guard):
    data=dict(value);command=dict(data.pop('command'));command['arguments']=tuple(command['arguments'])
    command['readonly_file_pins']=tuple(tuple(v) for v in command['readonly_file_pins'])
    return guard.JobSpec(**{**data,'policy':guard.GuardPolicy(**data['policy'])},command=guard.ReviewedCommand(**command))


def finite(value):return type(value) in (int,float) and math.isfinite(value)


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


def source_profile(parent_sha):
    return {'parent_sha256':parent_sha,'worker_sha256':WORKER_SHA,'guard_sha256':GUARD_SHA,
        'terminal_guard_sha256':TERMINAL_GUARD_SHA,'diagnostic_sha256':DIAGNOSTIC_SHA,
        'cpu_io_source_sha256':CPU_SOURCE_SHA,'prior_cpu_parent_sha256':CPU_PARENT_SHA,
        'prior_cpu_report_sha256':CPU_REPORT_SHA,'transport_sha256':CUDA_SHA,'retained_cleanup_utility_sha256':UTILITY_SHA,
        'historical_g2_report_sha256':HISTORICAL_SHA,'historical_g2_external_exit_sha256':EXTERNAL_SHA}


def dependencies():
    require(type(WORKER_SHA) is str and re.fullmatch('[0-9a-f]{64}',WORKER_SHA) is not None,'worker_registration_pending')
    from types import ModuleType
    raw=CPU_PARENT.read_bytes();require(hashlib.sha256(raw).hexdigest()==CPU_PARENT_SHA,'retained_cpu_parent_changed')
    prior=ModuleType('_terminal_fixed_cpu_parent');prior.__file__=str(CPU_PARENT)
    exec(compile(raw,str(CPU_PARENT),'exec'),prior.__dict__)
    base,cuda,guard=prior.dependencies()
    prior.validate_success(json.loads(base.read_pin(CPU_REPORT,CPU_REPORT_SHA)),guard=guard,expected_parent_sha256=CPU_PARENT_SHA)
    for path,pin in ((CPU_SOURCE,CPU_SOURCE_SHA),(TERMINAL_GUARD,TERMINAL_GUARD_SHA),(DIAGNOSTIC,DIAGNOSTIC_SHA),
                     (WORKER,WORKER_SHA),(HISTORICAL,HISTORICAL_SHA),(EXTERNAL,EXTERNAL_SHA)):
        base.read_pin(path,pin)
    return base,cuda,guard


def make_spec(cuda,guard,job):
    cwd=cuda.ROOT+'/'+job
    return guard.JobSpec(job_id=job,approved_root=cuda.ROOT,cwd=cwd,own_uid=1015,
        guardian_path=cwd+'/lab_owned_worker_reap_guard.py',guardian_sha256=GUARD_SHA,
        command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
            entrypoint=cwd+'/lab-terminal-lifecycle-cpu-probe.py',entrypoint_sha256=WORKER_SHA,arguments=('--execute',),
            readonly_file_pins=((cwd+'/lab_owned_worker_reap_guard.py',GUARD_SHA),
                (cwd+'/lab_training_guard_v5.py',TERMINAL_GUARD_SHA),(cwd+'/lab_terminal_diagnostics.py',DIAGNOSTIC_SHA),
                (cwd+'/quiescence-cpu-source.py',CPU_SOURCE_SHA)),
            review_ref='controlled-owned-linux-terminal-lifecycle-no-cuda-or-training-qualification'),
        policy=guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-ours-first-terminal-cpu-diagnostic',mode='cpu',
            max_runtime_seconds=45,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3))


def artifact_source(cuda):
    return cuda.COMMON+r'''
import base64
folder=pathlib.Path(c['cwd']);directory(folder);path=folder/'terminal-lifecycle-result.json';raw=content(path,65536)
print(json.dumps({'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
 'raw_base64':base64.b64encode(raw).decode('ascii'),'value':json.loads(raw)}))
'''


def case_diagnostic_source(cuda):
    return cuda.COMMON+r'''
import base64
folder=pathlib.Path(c['cwd']);directory(folder);rows=[]
for role in ('transient','main'):
 for phase in ('before-eof','terminal','before-frozen-call'):
  path=folder/('terminal-'+role+'-'+phase+'.json')
  try:path.lstat()
  except FileNotFoundError:continue
  raw=content(path,16384)
  rows.append({'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
   'raw_base64':base64.b64encode(raw).decode('ascii'),'value':json.loads(raw)})
print(json.dumps(rows))
'''


def validate_case_diagnostics(rows,*,spec,guard,complete=False):
    """Retained partial observations grant no cleanup or retirement authority."""
    require(type(rows) is list and len(rows)<=6,'bounded_case_diagnostics_required')
    result={};seen=set()
    for row in rows:
        require(type(row) is dict,'case_diagnostic_record_required')
        raw=base64.b64decode(row.get('raw_base64',''),validate=True)
        require(0<len(raw)<=16384 and type(row.get('bytes')) is int and len(raw)==row['bytes']
            and hashlib.sha256(raw).hexdigest()==row.get('sha256') and json.loads(raw)==row.get('value'),
            'case_diagnostic_raw_changed')
        value=row['value'];role=value.get('role');phase=value.get('phase');key=role,phase
        require(role in ('main','transient') and phase in ('before-eof','terminal','before-frozen-call') and key not in seen
            and row['path']==spec.cwd+'/terminal-'+role+'-'+phase+'.json','case_diagnostic_path_or_duplicate')
        seen.add(key);identity=guard.ProcessIdentity(**value['identity']);main=guard.ProcessIdentity(**value['recorded_main_identity'])
        fact=value.get('snapshot') or {}
        require(type(value.get('schema_version')) is int and value['schema_version']==1
            and value.get('purpose')=='controlled_terminal_case_diagnostic_v1' and value.get('job_id')==spec.job_id
            and value.get('source_sha256')==WORKER_SHA and value.get('terminal_guard_sha256')==TERMINAL_GUARD_SHA
            and value.get('diagnostic_sha256')==DIAGNOSTIC_SHA and value.get('controlled_seam') is True
            and value.get('qualification_authority') is False and value.get('snapshot_requeried_for_pre_call') is False
            and all(value.get(flag) is False for flag in FALSE_FLAGS) and finite(value.get('recorded_monotonic'))
            and identity.uid==main.uid==spec.own_uid and identity.cwd==main.cwd==spec.cwd
            and identity.pid==identity.pgid and main.pid==main.pgid and identity.cgroup==main.cgroup
            and identity.cgroup.endswith('/'+spec.unit) and type(value.get('candidate_is_registered_main')) is bool
            and value['candidate_is_registered_main']==(identity==main),'case_diagnostic_source_and_identity_required')
        require(fact.get('purpose')=='bounded_terminal_candidate_diagnostic_v1' and fact.get('pid')==identity.pid
            and fact.get('expected_key')==list(identity.key) and fact.get('recorded_main_pid')==main.pid
            and fact.get('signals_sent') is False and fact.get('wait_or_poll_called') is False
            and fact.get('qualification_authority') is False and fact.get('accepted_as_retired') is False,
            'read_only_case_diagnostic_required')
        result[key]=value
    if complete:require(len(result)==6,'all_pre_call_case_diagnostics_required')
    return result


def audit_identities(audit,spec,guard):
    receipt=audit.get('receipt') or {};snapshot=audit.get('snapshot') or {}
    require(audit.get('unit_inactive') is True and audit.get('cgroup_members')==[] and audit.get('guardian_identity_absent') is True
        and audit.get('owned_cwd_processes')==[] and audit.get('proc_scan_complete') is True and audit.get('source_pins_unchanged') is True
        and snapshot.get('gpu_telemetry_complete') is True and receipt.get('worker_cleanup_verified') is True
        and receipt.get('worker_exit_code')==0 and type(receipt.get('worker_exit_code')) is int
        and receipt.get('state')=='worker_succeeded' and receipt.get('guardian_sha256')==GUARD_SHA
        and receipt.get('job_id')==spec.job_id and receipt.get('policy_sha256')==spec.policy.fingerprint,'actual_outer_cleanup_required')
    identities=[guard.ProcessIdentity(**receipt[n]) for n in ('guardian','worker')];keys={tuple(v) for v in receipt['owned_identity_keys']}
    for identity in identities:
        require(identity.key in keys and identity.uid==1015 and identity.cwd==spec.cwd
            and identity.cgroup.endswith('/'+spec.unit),'outer_identity_changed')
    for name in ('kernel_control_initial','kernel_control_last','kernel_control_cleanup'):
        value=dict(receipt[name]);value['members']=tuple(value['members']);value['cpu_affinities']=tuple((p,tuple(c)) for p,c in value['cpu_affinities'])
        value['nice_values']=tuple(tuple(v) for v in value['nice_values']);value['member_identities']=tuple(guard.ProcessIdentity(**v) for v in value['member_identities'])
        value['retired_members']=tuple(value['retired_members']);control=guard.CgroupEvidence(**value)
        require(not guard._control_reasons(control,spec.policy,now=control.observed_monotonic,expected_unit=spec.unit,
            expected_main_pid=identities[0].pid),'kernel_controls_changed')
    processes=tuple(guard.GpuProcess(**v) for v in snapshot['gpu_processes'])
    require(guard.finalize_cleanup(receipt,unit_inactive=True,cgroup_members=[],gpu_processes=processes,guardian_identity_absent=True,
        gpu_telemetry_complete=True)['cleanup_verified'] is True,'typed_outer_cleanup_required')
    return identities


def validate_absences(rows,identity,spec):
    require(type(rows) is list and len(rows)==2,'two_child_absences_required')
    prior=None
    for row in rows:
        when=row.get('observed_monotonic')
        require(row.get('purpose')=='bounded_terminal_candidate_diagnostic_v1' and row.get('pid')==identity.pid
            and row.get('expected_key')==list(identity.key) and row.get('proc_present_before') is False
            and row.get('proc_present_after') is False and row.get('fresh_cgroup_contains_pid') is False
            and row.get('read_errors')=={} and row.get('signals_sent') is False and row.get('wait_or_poll_called') is False
            and row.get('accepted_as_retired') is False and row.get('qualification_authority') is False
            and finite(when) and (prior is None or when>prior),'actual_child_absence_required')
        prior=when


def validate_success(report,*,guard,expected_parent_sha256):
    """Pure retained-fact validation; no retirement, GPU or training authority."""
    require(report.get('purpose')=='owned_linux_terminal_lifecycle_probe_v1' and report.get('source_profile')==source_profile(expected_parent_sha256)
        and report.get('execution_attempted') is True and type(report.get('exit_code')) is int and report['exit_code']==0
        and report.get('cleanup_verified') is True and report.get('ssh_closed') is True and report.get('local_sources_unchanged') is True
        and report.get('post_artifact_fresh_audit_verified') is True and all(report.get(k) is False for k in FALSE_FLAGS)
        and report.get('retained_same_run_ledger_sha256')==report.get('retained_same_run_ledger_post_sha256')==LEDGER_SHA
        and report.get('original_ledger_unchanged') is True,'controlled_cpu_scope_required')
    job=report['job_id'];require(str(UUID(job))==job,'job_changed');spec=reconstruct(report['spec'],guard)
    require(asdict(spec)==asdict(make_spec(type('Fixed',(),{'ROOT':'/tmp/mnc-harness-1015','PYTHON':'/usr/bin/python3.10',
        'PYTHON_SHA':'a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'})(),guard,job)),'fixed_cpu_recipe_changed')
    first=report.get('basic_post_exit_audit') or {};last=report.get('post_exit_audit') or {}
    initial=audit_identities(first,spec,guard);identities=audit_identities(last,spec,guard)
    require(initial==identities and finite(first['snapshot']['observed_monotonic'])
        and finite(last['snapshot']['observed_monotonic'])
        and last['snapshot']['observed_monotonic']>first['snapshot']['observed_monotonic'],'two_fresh_outer_audits_required')
    row=report.get('artifact') or {};raw=base64.b64decode(row.get('raw_base64',''),validate=True)
    require(row.get('path')==spec.cwd+'/terminal-lifecycle-result.json' and 0<len(raw)<=65536 and row.get('bytes')==len(raw)
        and hashlib.sha256(raw).hexdigest()==row.get('sha256') and json.loads(raw)==row.get('value'),'actual_terminal_artifact_required')
    value=row['value'];parent=guard.ProcessIdentity(**value['supervisor_identity'])
    require(parent==identities[1] and value.get('state')=='controlled_terminal_lifecycle_observed' and value.get('job_id')==job
        and value.get('controlled_seam') is True and value.get('historical_g2_target_pid_known') is False
        and value.get('terminal_guard_sha256')==TERMINAL_GUARD_SHA and value.get('diagnostic_sha256')==DIAGNOSTIC_SHA
        and value.get('source_sha256')==WORKER_SHA and all(value.get(k) is False for k in FALSE_FLAGS)
        and value.get('all_owned_children_cleaned') is True,'terminal_scope_changed')
    cases=value.get('cases');clean=value.get('child_cleanup')
    require(type(cases) is list and len(cases)==2 and [v.get('role') for v in cases]==['transient','main']
        and type(clean) is list and len(clean)==2,'two_controlled_cases_required')
    traces=validate_case_diagnostics(report.get('case_diagnostics'),spec=spec,guard=guard,complete=True)
    main=guard.ProcessIdentity(**cases[1]['identity']);observed=[]
    require(main.pid==main.pgid,'private_main_group_required')
    for case in cases:
        identity=guard.ProcessIdentity(**case['identity']);before=case['before_eof'];terminal=case['terminal_observations'][-1]
        require(identity.uid==1015 and identity.cwd==spec.cwd and identity.cgroup==parent.cgroup and identity.pid==identity.pgid
            and case.get('recorded_main_identity')==asdict(main) and type(case.get('candidate_is_registered_main')) is bool
            and case['candidate_is_registered_main']==(identity==main) and case.get('controlled_seam') is True
            and case.get('observer_wait_or_signal_authority') is False and case.get('actual_wait_returncode')==23
            and type(case.get('actual_wait_returncode')) is int and case.get('stop_owned_after_wait_returned') is True,'controlled_child_identity_required')
        for fact in (before,terminal,case['immediate_after_call']):
            require(fact.get('pid')==identity.pid and fact.get('expected_key')==list(identity.key)
                and fact.get('recorded_main_pid')==main.pid and fact.get('signals_sent') is False
                and fact.get('wait_or_poll_called') is False and fact.get('qualification_authority') is False,'candidate_main_binding_changed')
        require(before.get('same_expected_key') is True and before.get('own_uid_observed') is True
            and before.get('same_owned_cgroup') is True and before.get('parent_pid')==parent.pid
            and terminal.get('same_expected_key') is True and terminal.get('same_recorded_main_key')==(identity==main)
            and terminal.get('parent_pid')==parent.pid and terminal.get('proc_state') in ('Z','X','x'),'actual_terminal_state_required')
        for phase,expected_snapshot in (('before-eof',before),('terminal',terminal),('before-frozen-call',terminal)):
            trace=traces[(case['role'],phase)]
            require(trace['identity']==asdict(identity) and trace['recorded_main_identity']==asdict(main)
                and trace['snapshot']==expected_snapshot,'final_result_pre_call_diagnostic_changed')
        call=case.get('frozen_call') or {};result=call.get('result');failure=call.get('failure')
        require(call.get('function')=='reconcile_retired_member' and finite(call.get('elapsed_seconds'))
            and 0<=call['elapsed_seconds']<=2 and ((result is None) != (failure is None)),'one_frozen_outcome_required')
        if result is not None:
            require(identity==main and result.get('pid')==identity.pid and result.get('identity_key')==list(identity.key)
                and result.get('proc_absence_checks')==result.get('fresh_cgroup_absence_checks')==2,'frozen_retirement_result_required')
        else:
            require(failure.get('exception_type')=='ValueError' and failure.get('code') in
                ('lab_retired_member_still_live','lab_retired_member_proc_still_present','lab_retired_member_still_in_owned_cgroup')
                and failure.get('raw_message_saved') is False,'bounded_frozen_rejection_required')
        validate_absences(case['after_owned_wait_absences'],identity,spec)
        matches=[v for v in clean if v.get('role')==case['role'] and v.get('identity')==asdict(identity)]
        require(len(matches)==1 and matches[0].get('cleanup_verified') is True and matches[0].get('returncode')==23,
            'actual_owned_child_cleanup_required')
        validate_absences(matches[0]['absence_observations'],identity,spec)
        observed.append({'pid':identity.pid,'role':case['role'],'terminal_state':terminal['proc_state'],
            'candidate_is_registered_main':identity==main,'frozen_error_code':failure['code'] if failure else None})
    return {'state':'controlled_terminal_facts_collected','job_id':job,'controlled_seam':True,'candidate_facts':observed,
        'cleanup_verified':True,'historical_g2_cause_confirmed':False,'gpu_drained_verified':False,
        'training_qualified':False,'gpu_resume_authorized':False,'original_ledger_modified':False}


def execute(base,cuda,guard,ledger_sha):
    pins={str(p):sha(p) for p in (Path(__file__),CPU_PARENT,CPU_REPORT,CPU_SOURCE,UTILITY,CUDA,GUARD,TERMINAL_GUARD,DIAGNOSTIC,WORKER,TRAIN,HISTORICAL,EXTERNAL)}
    QA.mkdir(parents=True,exist_ok=True);claims=QA/'claims';claims.mkdir(exist_ok=True);job=str(uuid4());signature=hashlib.sha256(canonical({'pins':pins,'ledger_sha256':ledger_sha})).hexdigest()
    with (claims/(signature+'.json')).open('x') as stream:json.dump({'job_id':job,'created_at':time.time(),'state':'reserved_never_reset'},stream)
    path=QA/(job+'.json');folder=QA/job;folder.mkdir();spec=None;client=sftp=channel=None
    report={'schema_version':1,'purpose':'owned_linux_terminal_lifecycle_probe_v1','job_id':job,'started_at':time.time(),
        'source_profile':source_profile(pins[str(Path(__file__))]),
        'source_pins':pins,'retained_same_run_ledger_sha256':ledger_sha,'execution_attempted':False,'cleanup_verified':None,
        'post_artifact_fresh_audit_verified':False,'ssh_closed':None,**{k:False for k in FALSE_FLAGS}}
    cuda.save_report(path,report)
    try:
        client=cuda.connect();require(cuda.remote_json(client,cuda.SETUP)=={'own_uid':1015,'root':cuda.ROOT,'python_sha256':cuda.PYTHON_SHA,
            'python_version':[3,10,12],'isolated':True,'no_site':True},'remote_platform_changed')
        spec=make_spec(cuda,guard,job);uploads={'lab_owned_worker_reap_guard.py':base.read_pin(GUARD,GUARD_SHA),
            'lab_training_guard_v5.py':base.read_pin(TERMINAL_GUARD,TERMINAL_GUARD_SHA),
            'lab_terminal_diagnostics.py':base.read_pin(DIAGNOSTIC,DIAGNOSTIC_SHA),
            'quiescence-cpu-source.py':base.read_pin(CPU_SOURCE,CPU_SOURCE_SHA),
            'lab-terminal-lifecycle-cpu-probe.py':base.read_pin(WORKER,WORKER_SHA),
            'spec.json':canonical(asdict(spec))}
        sftp=client.open_sftp();sftp.mkdir(spec.cwd,mode=0o700)
        for name,raw in uploads.items():
            with (folder/name).open('xb') as stream:stream.write(raw)
            with sftp.file(spec.cwd+'/'+name,'wx') as stream:sftp.chmod(spec.cwd+'/'+name,0o600);stream.write(raw)
        require(all(sha(p)==pin for p,pin in pins.items()),'source_changed_before_dispatch')
        report.update(spec=asdict(spec),execution_attempted=True,state='terminal_lifecycle_launch_requested');cuda.save_report(path,report)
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
        text=str(error);report['error_code']=text if type(error) is ValueError and re.fullmatch('(?:terminal_cpu_probe|lab)_[a-z0-9_]{1,140}',text) else None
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
                        try:
                            report['case_diagnostics']=cuda.remote_json(client,case_diagnostic_source(cuda),constants,timeout=10,limit=256*1024)
                            report['collected_case_diagnostic_count']=len(validate_case_diagnostics(report['case_diagnostics'],spec=spec,guard=guard))
                        except Exception as error:report['case_diagnostic_error_type']=type(error).__name__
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
        try:report['verification']=validate_success(report,guard=guard,expected_parent_sha256=sha(__file__));report['state']='controlled_terminal_facts_collected'
        except Exception as error:report.update(state='terminal_diagnostic_incomplete',verification_error_type=type(error).__name__)
        cuda.save_report(path,report)
    return {'path':str(path),'sha256':sha(path),'state':report['state'],'cleanup_verified':report.get('cleanup_verified'),'cuda_drained_verified':False}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');args=p.parse_args(argv)
    if not args.execute:return 0
    base,cuda,guard=dependencies()
    with idle_training_lock(base) as ledger_sha:value=execute(base,cuda,guard,ledger_sha)
    print(json.dumps(value));return 0 if value['state']=='controlled_terminal_facts_collected' else 1


if __name__=='__main__':raise SystemExit(main())
