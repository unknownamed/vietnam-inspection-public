"""G4 exact-main terminal-pending warmup successor; CPU regression gated and default inert.

The reviewed legacy parent owns SSH/host pins, no-site runtime metadata checks,
lease transport and actual cleanup. This new entrypoint registers only the
explicit quiescence profile and full retained proof. No model/TRAIN endpoint.
"""
from __future__ import annotations
import argparse
from base64 import b64decode
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import re
import shlex
import signal
import stat
import sys
import time
from types import ModuleType
from uuid import UUID,uuid4

SELF=Path(__file__).resolve()
PROJECT=SELF.parents[1]
if str(PROJECT) not in sys.path:sys.path.insert(0,str(PROJECT))
BASE_SOURCE=PROJECT/'tools/run-lab-cuda-smoke.py'
BASE_SHA='b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'
GUARD_SOURCE=PROJECT/'profiles/dfine-shared-quiescent-v4/mnc_harness/lab_training_guard_v5.py'
GUARD_SHA='f493ab1f2921a9b7940ac2f66ecf7bf063eb1c3a2d081bee1030749d8856240f'
PROTOCOL_SOURCE=PROJECT/'mnc_harness/lab_gpu_quiescence_v2.py'
PROTOCOL_SHA='fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b'
WORKER_SOURCE=PROJECT/'tools/lab-quiescent-cuda-smoke-v1.py'
WORKER_SHA='6328dc0c9a319b5858b5e3367a22c9f2a50a36c73d7025c7ab28e4d4e2d9aceb'
CPU_PARENT_SOURCE=PROJECT/'tools/run-lab-gpu-quiescence-cpu-probe-v2.py'
CPU_PARENT_SHA='d0de89a4e4df736911bddf44a6371e4376c68c84c9d38da00f72124d65dc7a32'
CPU_GUARD_SOURCE=PROJECT/'mnc_harness/lab_owned_worker_reap_guard.py'
CPU_GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
CPU_REPORT=PROJECT/'qa-output/lab-gpu-quiescence-cpu-probe/00000000-0000-4000-8000-18784699ba63.json'
CPU_REPORT_SHA='8c5d12644b723fc597e94b1c1ba285e0fba7932322600146fcb2388e7142b74d'
ROOT='/tmp/mnc-harness-1015'
RUNTIME=ROOT+'/environments/cuda-cp310-v1'
GPU='GPU-00000000-0000-4000-8000-10eaa1d94080'
SCOPE='private_cuda_runtime_prepost_hash_and_512_matmul'
A5_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
QA=PROJECT/'qa-output/lab-quiescent-cuda-smoke-v4'
LEDGER=PROJECT/'qa-output/dfine-lab-training-v3/runs/f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba/run.json'
_SHA=re.compile(r'[0-9a-f]{64}\Z')

PREVIOUS_PARENT=PROJECT/'tools/run-lab-quiescent-cuda-smoke-v3.py'
PREVIOUS_PARENT_SHA='d1616ff7ddcfd31817c6374861d185f719be9d1b6fa76ee13eab8c070ca2614b'
PREVIOUS_GUARD=PROJECT/'profiles/dfine-shared-quiescent-v3/mnc_harness/lab_training_guard_v5.py'
PREVIOUS_GUARD_SHA='111e1de557dda9ef1e1bcff84088263a01241d623743f5f15d5aecd28ffe5f68'
PREVIOUS_REPORT_RELATIVE='qa-output/lab-quiescent-cuda-smoke-v3/00000000-0000-4000-8000-e2e4340fa91b.json'
PREVIOUS_REPORT=PROJECT/PREVIOUS_REPORT_RELATIVE
PREVIOUS_REPORT_SHA='161e073b8ba0650aea319e35a0dafdaf182cffbc7a7ec7a070b8ad2c9269b98e'
EXIT_AUDIT_RELATIVE='qa-output/lab-quiescent-cuda-smoke-v3/00000000-0000-4000-8000-e2e4340fa91b-external-exit-audit.json'
EXIT_AUDIT=PROJECT/EXIT_AUDIT_RELATIVE
EXIT_AUDIT_SHA='611a3806920964894346375f80300b100f0176464e0be1275dfe8ea980cc4a76'
EXIT_AUDITOR=PROJECT/'tools/audit-lab-quiescent-warmup-exit-v3.py'
EXIT_AUDITOR_SHA='b3a9a9a6ed7f7fed04ee14ace37ac2c5e3e06617dcd88b81b7953a152def4117'
REGRESSION_PARENT=PROJECT/'tools/run-lab-terminal-pending-cpu-probe.py'
REGRESSION_PARENT_SHA='d2ab6170e2e3a87ac750836b775fde9167d54f5a0139ed3ed35f0e024f31a726'
REGRESSION_REPORT=PROJECT/'qa-output/lab-terminal-pending-cpu-probe/00000000-0000-4000-8000-7c7f18c6034d.json'
REGRESSION_REPORT_SHA='c5bfdfebbbed5071137eb6ec98b407d9f0248a61af9f6c87d343c7e5cade4174'
DIAGNOSTIC_SOURCE=PROJECT/'mnc_harness/lab_terminal_diagnostics.py'
DIAGNOSTIC_SHA='05f16006fe0afc12f23841864a0c44e28bb0d86934c629b9975f154025653f8b'
TERMINAL_CPU_PARENT=PROJECT/'tools/run-lab-terminal-lifecycle-cpu-probe.py'
TERMINAL_CPU_PARENT_SHA='62ddecfe40ffda010c5913730a8f23a2a46246443c9a41d2b8aadc4bf8825db4'
TERMINAL_CPU_REPORT_RELATIVE='qa-output/lab-terminal-lifecycle-cpu-probe/00000000-0000-4000-8000-a6d48830b60b.json'
TERMINAL_CPU_REPORT=PROJECT/TERMINAL_CPU_REPORT_RELATIVE
TERMINAL_CPU_REPORT_SHA='88b0be661265ba7ab4dcc6e85d8e3e0c98e2de1267d3dd10439e51004235596f'



def require(value,code):
    if value is not True:raise ValueError('lab_quiescent_parent_'+code)
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def finite(value):return type(value) in (int,float) and math.isfinite(value)


def local_bytes(path,pin=None,limit=2*1024**2):
    path=Path(path);before=path.lstat()
    require(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_nlink==1
        and not getattr(before,'st_file_attributes',0)&0x400 and 0<before.st_size<=limit,'private_bounded_local_file_required')
    with path.open('rb') as stream:
        opened=os.fstat(stream.fileno());raw=stream.read(limit+1);after=os.fstat(stream.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)
    require(key(before)==key(opened)==key(after)==key(path.lstat()) and len(raw)==before.st_size,'local_file_changed')
    if pin is not None:require(type(pin) is str and _SHA.fullmatch(pin) is not None and digest(raw)==pin,'local_source_pin_changed')
    return raw


def load(path,pin,name):
    require(type(pin) is str and _SHA.fullmatch(pin) is not None,'source_registration_pending')
    raw=local_bytes(path,pin,512*1024);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m



def predecessor_record(new_guardian_sha256):
    return {'purpose':'exact_main_terminal_pending_warmup_predecessor_v1',
        'original_report':{'path':PREVIOUS_REPORT_RELATIVE,'sha256':PREVIOUS_REPORT_SHA},
        'external_exit_audit':{'path':EXIT_AUDIT_RELATIVE,'sha256':EXIT_AUDIT_SHA},
        'original_parent_sha256':PREVIOUS_PARENT_SHA,'original_guardian_sha256':PREVIOUS_GUARD_SHA,
        'new_guardian_sha256':new_guardian_sha256,'original_elapsed_wall_seconds':126.45716691017151,
        'original_operational_state':'not_verified','original_worker_cleanup_verified':False,
        'original_final_poll_freshness_verified':False,'original_failure_or_claim_modified':False,
        'separate_external_cleanup_verified':True,'separate_observations':2,
        'primary_rejected_member_pid_proven':True,'primary_rejected_member_pid':1738865,
        'primary_rejected_member_is_registered_main':True,'new_qualified_warmup_required':True,
        'retry_basis':'reviewed_exact_registered_main_source_finished_terminal_pending_then_actual_reap_and_two_absences',
        'operational_algorithm_changed':True,'operational_change_profile':'exact_registered_main_terminal_pending_v1',
        'cwd_unavailable_mechanism_proven':False,
        'behavioral_fix_effectiveness_proven_by_this_record':False,'historical_g2_cause_confirmed':False,
        'terminal_cpu_report':{'path':TERMINAL_CPU_REPORT_RELATIVE,'sha256':TERMINAL_CPU_REPORT_SHA},
        'terminal_cpu_probe_state':'terminal_diagnostic_incomplete','terminal_cpu_trace_count':4,
        'terminal_cpu_complete_success_claimed':False,'terminal_cpu_cleanup_verified':True}


def prior_evidence():
    require(type(GUARD_SHA) is str and _SHA.fullmatch(GUARD_SHA) is not None and GUARD_SHA!=PREVIOUS_GUARD_SHA,'new_terminal_pending_guardian_required')
    previous=load(PREVIOUS_PARENT,PREVIOUS_PARENT_SHA,'_fixed_failed_quiescent_warmup_parent')
    local_bytes(PREVIOUS_GUARD,PREVIOUS_GUARD_SHA,512*1024)
    auditor=load(EXIT_AUDITOR,EXIT_AUDITOR_SHA,'_fixed_separate_warmup_exit_auditor')
    raw=local_bytes(PREVIOUS_REPORT,PREVIOUS_REPORT_SHA);failed=json.loads(raw)
    exit_raw=local_bytes(EXIT_AUDIT,EXIT_AUDIT_SHA);observed=json.loads(exit_raw)
    receipt=failed['post_exit_audit']['receipt'];t=previous.tools();spec=previous.reconstruct_spec(t,failed['spec'])
    claim=failed.get('persistent_claim') or {};claim_path=previous.QA/'claims'/(claim.get('recipe_sha256','invalid')+'.json')
    require(claim.get('path')==str(claim_path),'original_persistent_claim_scope_changed')
    claim_value=json.loads(local_bytes(claim_path,claim.get('sha256'),65536))
    require(claim_value.get('job_id')==spec.job_id and claim_value.get('recipe_sha256')==claim.get('recipe_sha256')
        and claim_value.get('report_path')==str(PREVIOUS_REPORT),'original_persistent_claim_changed')
    require(failed.get('state')=='not_verified' and type(failed.get('exit_code')) is int and failed['exit_code']==1
        and failed.get('elapsed_wall_seconds')==126.45716691017151 and failed.get('ssh_connection_closed') is True
        and receipt.get('guardian_sha256')==PREVIOUS_GUARD_SHA and receipt.get('worker_cleanup_verified') is False
        and receipt.get('quiescence_final_poll_freshness_verified') is False
        and receipt.get('state')=='guardian_evidence_or_worker_failed'
        and receipt.get('diagnostic_failure',{}).get('error_code')=='lab_retired_member_still_live'
        and receipt.get('diagnostic_cleanup_failure',{}).get('exception_type')=='FileNotFoundError',
        'immutable_prior_exit_failure_required')
    require(type(observed.get('schema_version')) is int and observed['schema_version']==1
        and observed.get('purpose')=='separate_readonly_post_exit_cleanup_evidence_v1'
        and observed.get('source_sha256')==EXIT_AUDITOR_SHA and observed.get('original_report_sha256')==PREVIOUS_REPORT_SHA
        and observed.get('parent_sha256')==PREVIOUS_PARENT_SHA and observed.get('job_id')==spec.job_id
        and observed.get('external_cleanup_verified') is True and observed.get('ssh_closed') is True
        and observed.get('original_report_unchanged') is True and observed.get('original_guardian_cleanup_status') is False
        and observed.get('original_failure_rewritten') is False and observed.get('warmup_operational_qualification') is False
        and observed.get('model_or_GPU_execution') is False and observed.get('signals_or_shared_setting_changes') is False
        and type(observed.get('audits')) is list and len(observed['audits'])==2,'separate_actual_exit_audit_required')
    last=None
    for audit in observed['audits']:
        require(auditor.verify_observed_cleanup(audit,spec) is True
            and canonical(audit['receipt'])==canonical(receipt),'same_failed_receipt_and_fresh_absence_required')
        snapshot=t['base'].typed_snapshot(audit['snapshot'])
        require(snapshot.gpu_telemetry_complete is True and snapshot.boot_id==failed['post_exit_audit']['snapshot']['boot_id']
            and (last is None or audit['observed_monotonic']>last),'separate_exit_observation_order_changed')
        last=audit['observed_monotonic']
    traces=previous.validate_terminal_diagnostics(failed.get('terminal_diagnostics'),spec=spec,guard=t['guard'])
    require(len(traces)==5 and all(v.get('target_pid')==receipt['worker']['pid']
        and v['snapshot'].get('same_recorded_main_key') is True and v['snapshot'].get('cwd_readable') is False
        and v['snapshot'].get('same_expected_key') is True for v in traces),'original_exact_main_terminal_trace_required')
    return {'value':predecessor_record(GUARD_SHA),'failed_raw':raw,'exit_audit_raw':exit_raw}


def terminal_cpu_record():
    return {'original_report':{'path':TERMINAL_CPU_REPORT_RELATIVE,'sha256':TERMINAL_CPU_REPORT_SHA},
        'state':'terminal_diagnostic_incomplete','diagnostic_count':4,'complete_cpu_probe_success':False,
        'separate_cleanup_verified':True,'two_fresh_cleanup_observations':True,'historical_g2_cause_confirmed':False,
        'retirement_or_gpu_qualification_authority':False}


def terminal_cpu_evidence():
    validator=load(TERMINAL_CPU_PARENT,TERMINAL_CPU_PARENT_SHA,'_g3_retained_incomplete_terminal_cpu_validator')
    cpu_guard=load(CPU_GUARD_SOURCE,CPU_GUARD_SHA,'_g3_retained_terminal_cpu_guard')
    raw=local_bytes(TERMINAL_CPU_REPORT,TERMINAL_CPU_REPORT_SHA);report=json.loads(raw)
    job=report.get('job_id');require(type(job) is str and str(UUID(job))==job,'terminal_cpu_uuid_changed')
    spec=validator.reconstruct(report['spec'],cpu_guard)
    fixed=type('Fixed',(),{'ROOT':ROOT,'PYTHON':'/usr/bin/python3.10',
        'PYTHON_SHA':'a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'})()
    require(canonical(asdict(spec))==canonical(asdict(validator.make_spec(fixed,cpu_guard,job)))
        and report.get('source_profile')==validator.source_profile(TERMINAL_CPU_PARENT_SHA)
        and report.get('state')=='terminal_diagnostic_incomplete' and report.get('exit_code')==1
        and type(report.get('exit_code')) is int and report.get('artifact_error_type')=='FixedHelperFailure'
        and report.get('verification_error_type')=='ValueError' and report.get('cleanup_verified') is True
        and report.get('ssh_closed') is True and report.get('local_sources_unchanged') is True
        and report.get('post_artifact_fresh_audit_verified') is True and report.get('original_ledger_unchanged') is True
        and report.get('retained_same_run_ledger_sha256')==report.get('retained_same_run_ledger_post_sha256')==validator.LEDGER_SHA
        and all(report.get(k) is False for k in validator.FALSE_FLAGS),'actual_partial_cpu_scope_required')
    expected_sources={str(path):digest(local_bytes(path,limit=2*1024**2)) for path in
        (TERMINAL_CPU_PARENT,validator.CPU_PARENT,validator.CPU_REPORT,validator.CPU_SOURCE,validator.UTILITY,
         validator.CUDA,validator.GUARD,validator.TERMINAL_GUARD,validator.DIAGNOSTIC,validator.WORKER,
         validator.TRAIN,validator.HISTORICAL,validator.EXTERNAL)}
    require(report.get('source_pins')==expected_sources,'actual_partial_cpu_source_closure_changed')
    rows=validator.validate_case_diagnostics(report.get('case_diagnostics'),spec=spec,guard=cpu_guard,complete=False)
    require(set(rows)=={('transient','before-eof'),('transient','terminal'),('transient','before-frozen-call'),('main','before-eof')},
        'actual_partial_cpu_four_trace_coverage_required')
    first=report['basic_post_exit_audit'];last=report['post_exit_audit'];previous=None
    for audit in (first,last):
        cleanup=typed_cleanup(cpu_guard,audit,spec);receipt=audit['receipt']
        require(cleanup.get('cleanup_verified') is True and cleanup.get('remaining_owned_gpu_processes')==0
            and audit.get('unit_inactive') is True and audit.get('cgroup_members')==[]
            and audit.get('guardian_identity_absent') is True and receipt.get('worker_cleanup_verified') is True
            and receipt.get('state')=='guardian_evidence_or_worker_failed'
            and receipt.get('diagnostic_failure',{}).get('error_code')=='lab_retired_member_still_live'
            and receipt.get('worker_returncode_after_owned_cleanup')==-15,'actual_partial_cpu_separate_cleanup_required')
        now=audit['snapshot']['observed_monotonic']
        require(finite(now) and (previous is None or now>previous),'actual_partial_cpu_fresh_order_required');previous=now
        for name in ('kernel_control_initial','kernel_control_last','kernel_control_cleanup'):
            value=dict(receipt[name]);value['members']=tuple(value['members'])
            value['cpu_affinities']=tuple((p,tuple(c)) for p,c in value['cpu_affinities'])
            value['nice_values']=tuple(tuple(v) for v in value['nice_values'])
            value['member_identities']=tuple(cpu_guard.ProcessIdentity(**v) for v in value['member_identities'])
            value['retired_members']=tuple(value['retired_members']);control=cpu_guard.CgroupEvidence(**value)
            require(not cpu_guard._control_reasons(control,spec.policy,now=control.observed_monotonic,
                expected_unit=spec.unit,expected_main_pid=receipt['guardian']['pid']),'actual_partial_cpu_controls_required')
    return {'raw':raw,'value':terminal_cpu_record()}


def regression_record():
    return {'purpose':'actual_exact_registered_main_terminal_pending_cpu_prerequisite_v1',
        'parent_sha256':REGRESSION_PARENT_SHA,'report_sha256':REGRESSION_REPORT_SHA,
        'state':'owned_registered_main_terminal_pending_cpu_verified','cleanup_verified':True,
        'actual_pending_and_cwd_enoent_observed':True,'actual_trusted_popen_reap_and_two_absences':True,
        'gpu_sharing_qualified':False,'cuda_drained_verified':False,'training_qualified':False,'gpu_resume_authorized':False}


def regression_evidence(guard):
    require(REGRESSION_REPORT is not None and type(REGRESSION_REPORT_SHA) is str
        and _SHA.fullmatch(REGRESSION_REPORT_SHA) is not None,'actual_terminal_pending_cpu_regression_unregistered')
    validator=load(REGRESSION_PARENT,REGRESSION_PARENT_SHA,'_g4_fixed_terminal_pending_cpu_validator')
    raw=local_bytes(REGRESSION_REPORT,REGRESSION_REPORT_SHA);proof=validator.validate_success(json.loads(raw),guard=guard,
        expected_parent_sha256=REGRESSION_PARENT_SHA)
    expected=regression_record()
    require(all(proof.get(k)==v for k,v in expected.items() if k not in ('purpose','parent_sha256','report_sha256')),
        'actual_pending_cpu_proof_required_without_gpu_authority')
    return {'raw':raw,'value':expected}


def tools():
    # No credentials, output, lock or transport before all source+actual CPU proof pins.
    for pin in (GUARD_SHA,PROTOCOL_SHA,WORKER_SHA,CPU_PARENT_SHA,CPU_REPORT_SHA,REGRESSION_PARENT_SHA,REGRESSION_REPORT_SHA):
        require(type(pin) is str and _SHA.fullmatch(pin) is not None,'source_or_actual_cpu_proof_unregistered')
    require(CPU_REPORT is not None,'actual_cpu_report_unregistered')
    base=load(BASE_SOURCE,BASE_SHA,'_fixed_legacy_quiescent_smoke_parent')
    guard=load(GUARD_SOURCE,GUARD_SHA,'_fixed_current_quiescent_smoke_guard')
    protocol=load(PROTOCOL_SOURCE,PROTOCOL_SHA,'_fixed_quiescent_smoke_protocol')
    cpu_guard=load(CPU_GUARD_SOURCE,CPU_GUARD_SHA,'_fixed_quiescence_cpu_guard')
    validator=load(CPU_PARENT_SOURCE,CPU_PARENT_SHA,'_fixed_quiescence_cpu_validator')
    worker=local_bytes(WORKER_SOURCE,WORKER_SHA,256*1024)
    cpu_raw=local_bytes(CPU_REPORT,CPU_REPORT_SHA)
    cpu_report=json.loads(cpu_raw);cpu_proof=validator.validate_success(cpu_report,guard=cpu_guard,expected_parent_sha256=CPU_PARENT_SHA)
    require(cpu_proof.get('state')=='owned_cpu_protocol_transport_verified' and cpu_proof.get('cleanup_verified') is True
        and cpu_proof.get('cuda_drained_verified') is False and cpu_proof.get('gpu_sharing_qualified') is False
        and cpu_proof.get('training_qualified') is False,'cpu_transport_proof_must_not_claim_gpu_qualification')
    # Only namespace types for current receipts are rebound; old source bytes,
    # fixed metadata scripts, transport, ownership and cleanup code stay frozen.
    for name in ('GpuProcess','GpuState','GuardPolicy','JobSpec','LinuxRuntimeRegistration','ReviewedCommand',
        'ResourceSnapshot','finalize_cleanup','fingerprint','pressure_reasons','systemd_launch_arguments'):
        setattr(base,name,getattr(guard,name))
    previous=prior_evidence();terminal=terminal_cpu_evidence();regression=regression_evidence(guard)
    return {'base':base,'guard':guard,'protocol':protocol,'cpu_guard':cpu_guard,'cpu_validator':validator,'retry_predecessor':previous['value'],
        'regression_raw':regression['raw'],'regression_proof':regression['value'],
        'terminal_cpu_raw':terminal['raw'],'terminal_cpu_partial_proof':terminal['value'],
        'diagnostic_raw':local_bytes(DIAGNOSTIC_SOURCE,DIAGNOSTIC_SHA,131072),'prior_failed_raw':previous['failed_raw'],'prior_exit_audit_raw':previous['exit_audit_raw'],
        'cpu_report':cpu_report,'cpu_raw':cpu_raw,'cpu_proof':cpu_proof,'worker_raw':worker}


def fixed_policy(guard):
    return guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-sharing',mode='shared_runtime_probe',
        max_runtime_seconds=300,lease_ttl_seconds=15)


def profile(cwd,policy):
    return {'schema_version':1,'purpose':'reviewed_lab_selected_gpu_quiescence_profile_v2','execution_scope':'warmup',
        'protocol_sha256':PROTOCOL_SHA,'frontend_sha256':None,'base_a5_sha256':A5_SHA,'gpu_uuid':GPU,
        'policy_sha256':digest(canonical(asdict(policy))),'cpu_protocol_parent_sha256':CPU_PARENT_SHA,
        'cpu_protocol_report':{'path':cwd+'/quiescence-cpu-protocol-report.json','sha256':CPU_REPORT_SHA},
        'gpu_warmup_parent_sha256':None,'gpu_warmup_report':None}


def parent_evidence(t):
    base=t['base']
    require(digest(local_bytes(PROJECT/'requirements/model-runtime-lab.lock.json'))==base.LOCK_SHA
        and digest(local_bytes(PROJECT/'requirements/model-runtime-lab.in'))==base.INPUT_SHA,'runtime_lock_changed')
    prepared=base.load_preparation_success();evidence=base.installer_evidence(prepared,base.read_json(PROJECT/'requirements/model-runtime-lab.lock.json'))
    finalized=base.read_json(PROJECT/'qa-output/lab-guard/runtime-permissions-finalization.json');finalizer=base.finalizer_evidence(finalized)
    return {'evidence':evidence,'finalizer':finalizer,'finalizer_report':finalized}


@contextmanager
def same_lab_lock():
    import msvcrt
    path=LEDGER.parent/'controller.lock';local_bytes(path,limit=65536)
    with path.open('r+b') as stream:
        try:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise ValueError('lab_quiescent_parent_same_run_controller_active') from None
        try:yield
        finally:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)


def ledger_idle():
    raw=local_bytes(LEDGER);value=json.loads(raw)
    def active(row):
        if type(row) is dict:return any((key.startswith('active_') and key.endswith('_id') and item is not None)
            or active(item) for key,item in row.items())
        if type(row) is list:return any(active(item) for item in row)
        return False
    require(value.get('training_run_id')=='00000000-0000-4000-8000-9b15371571e9'
        and value.get('identity_sha256')=='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
        and type(value.get('attempts')) is list and bool(value['attempts']) and not active(value),
        'same_run_owner_or_ledger_unknown')
    return raw


def source_inputs(t,cwd,policy):
    q=canonical(profile(cwd,policy))
    return {'lab_guard.py':(GUARD_SOURCE,local_bytes(GUARD_SOURCE,GUARD_SHA,512*1024)),
        'lab-quiescent-cuda-smoke-v1.py':(WORKER_SOURCE,t['worker_raw']),
        'quiescence-protocol.py':(PROTOCOL_SOURCE,local_bytes(PROTOCOL_SOURCE,PROTOCOL_SHA,128*1024)),
        'quiescence-cpu-validator.py':(CPU_PARENT_SOURCE,local_bytes(CPU_PARENT_SOURCE,CPU_PARENT_SHA,512*1024)),
        'quiescence-cpu-guard.py':(CPU_GUARD_SOURCE,local_bytes(CPU_GUARD_SOURCE,CPU_GUARD_SHA,512*1024)),
        'quiescence-cpu-protocol-report.json':(CPU_REPORT,t['cpu_raw']),
        'quiescence-profile.json':(None,q),
        'prior-failed-warmup-report.json':(PREVIOUS_REPORT,t['prior_failed_raw']),
        'prior-external-exit-audit.json':(EXIT_AUDIT,t['prior_exit_audit_raw']),
        'lab_terminal_diagnostics.py':(DIAGNOSTIC_SOURCE,t['diagnostic_raw']),
        'prior-incomplete-terminal-cpu-report.json':(TERMINAL_CPU_REPORT,t['terminal_cpu_raw']),
        'terminal-pending-cpu-regression.json':(REGRESSION_REPORT,t['regression_raw'])}


def choose_gpu(t,preflight,policy):
    base=t['base'];first=base.typed_snapshot(preflight['baseline']);last=base.typed_snapshot(preflight['current']);now=preflight.get('observed_monotonic')
    require(finite(now) and first.gpu_telemetry_complete is True and last.gpu_telemetry_complete is True
        and all(0<=now-v.observed_monotonic<=policy.max_snapshot_age_seconds for v in (first,last))
        and {v.uuid for v in first.gpus}=={v.uuid for v in last.gpus},'fresh_complete_shared_inventory_required')
    require(sum(v.uuid==GPU for v in last.gpus)==1,'fixed_selected_gpu_missing')
    selected=next(v for v in last.gpus if v.uuid==GPU)
    require(selected.free_mib>=policy.gpu_budget_mib+policy.gpu_context_reserve_mib+policy.gpu_free_reserve_mib
        and policy.gpu_budget_mib<=selected.total_mib*policy.gpu_fraction
        and selected.utilization_percent<=policy.max_initial_gpu_utilization_percent,'fixed_selected_gpu_headroom_required')
    reasons=t['guard'].pressure_reasons(first,last,policy,gpu_uuid=GPU,now=now)
    require(not reasons,'fixed_selected_gpu_not_admitted');return GPU


def make_spec(t,job,preflight,context,inputs):
    base,g=t['base'],t['guard'];cwd=ROOT+'/'+job;policy=fixed_policy(g)
    registration=base.registration_from_preflight(preflight,context['evidence'],context['finalizer'])
    selected=choose_gpu(t,preflight,policy)
    pins=[(cwd+'/'+name,digest(raw)) for name,(_,raw) in inputs.items()]
    pins.extend(tuple(pin) for pin in context['evidence']['preparation_pins'])
    pins.extend([(RUNTIME+'/tree-manifest.json',registration.manifest_sha256),
        (RUNTIME+'/requirements-audit.json',registration.requirements_audit_sha256),
        (RUNTIME+'/permissions-finalization-receipt.json',context['finalizer']['receipt_sha256'])])
    require(len(pins)==len(dict(pins)),'readonly_pin_alias')
    return g.JobSpec(job_id=job,approved_root=ROOT,cwd=cwd,own_uid=1015,gpu_uuid=selected,
        guardian_path=cwd+'/lab_guard.py',guardian_sha256=GUARD_SHA,policy=policy,
        command=g.ReviewedCommand(python_executable=base.PYTHON,python_sha256=base.PYTHON_SHA,
            entrypoint=cwd+'/lab-quiescent-cuda-smoke-v1.py',entrypoint_sha256=WORKER_SHA,arguments=(),
            review_ref='repository:tools/run-lab-quiescent-cuda-smoke-v4.py:exact_main_terminal_pending_cpu_verified_successor',
            reviewed_allocator_ref='reviewed-guard-pytorch-caching-allocator-before-smoke-1024MiB',
            runtime_probe_scope=SCOPE,readonly_file_pins=tuple(pins),runtime_registration=registration,
            quiescence_profile_pin=(cwd+'/quiescence-profile.json',digest(inputs['quiescence-profile.json'][1]))))


def reconstruct_spec(t,value):
    g=t['guard'];row=dict(value);cmd=dict(row.pop('command'))
    cmd['arguments']=tuple(cmd['arguments']);cmd['readonly_file_pins']=tuple(tuple(v) for v in cmd['readonly_file_pins'])
    cmd['quiescence_profile_pin']=tuple(cmd['quiescence_profile_pin']);cmd['runtime_registration']=g.LinuxRuntimeRegistration(**cmd['runtime_registration'])
    row['policy']=g.GuardPolicy(**row['policy']);return g.JobSpec(**row,command=g.ReviewedCommand(**cmd))


def quiescence_readback_script(base):
    return base.COMMON+r"""
import base64,re
folder=pathlib.Path(c['cwd']);directory(folder)
names=['quiescence-profile.json','quiescence-binding.json','quiescence-compute-finished.json','cuda-smoke-result.json']
for pattern in ('quiescence-ack-*.json','quiescence-release-*.json'):
    found=sorted(p.name for p in folder.glob(pattern))
    if len(found)>16:raise ValueError('cuda_smoke_quiet_artifact_limit')
    names.extend(found)
rows={};total=0
for name in names:
    if not re.fullmatch(r'(?:quiescence-(?:profile|binding|compute-finished|(?:ack|release)-[0-9]{6})|cuda-smoke-result)\.json',name):
        raise ValueError('cuda_smoke_quiet_artifact_name')
    raw=content(folder/name,131072);total+=len(raw)
    if total>1048576:raise ValueError('cuda_smoke_quiet_artifact_total')
    rows[name]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'raw_base64':base64.b64encode(raw).decode(),'value':json.loads(raw)}
print(json.dumps({'purpose':'quiescent_cuda_smoke_actual_artifact_readback_v1','artifacts':rows,'source_pins_unchanged':source_pins()}))
"""


def terminal_readback_script(base):
    return base.COMMON+r"""
import base64,re
folder=pathlib.Path(c['cwd']);directory(folder)
names=sorted(p.name for p in folder.glob('terminal-trace-*.json'))
if len(names)>16:raise ValueError('cuda_smoke_terminal_trace_limit')
rows=[];total=0
for name in names:
    if not re.fullmatch(r'terminal-trace-[0-9]{3}\.json',name):raise ValueError('cuda_smoke_terminal_trace_name')
    raw=content(folder/name,16384);total+=len(raw)
    if total>262144:raise ValueError('cuda_smoke_terminal_trace_total')
    rows.append({'path':str(folder/name),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),
        'raw_base64':base64.b64encode(raw).decode(),'value':json.loads(raw)})
print(json.dumps({'purpose':'readonly_guardian_terminal_trace_collection_v1','artifacts':rows,
    'source_pins_unchanged':source_pins(),'qualification_authority':False}))
"""


def validate_terminal_diagnostics(proof,*,spec,guard):
    require(type(proof) is dict and proof.get('purpose')=='readonly_guardian_terminal_trace_collection_v1'
        and proof.get('source_pins_unchanged') is True and proof.get('qualification_authority') is False
        and type(proof.get('artifacts')) is list and len(proof['artifacts'])<=16,'bounded_readonly_terminal_trace_collection_required')
    previous=0;result=[]
    for pin in proof['artifacts']:
        require(type(pin) is dict and set(pin)=={'path','sha256','bytes','raw_base64','value'},'terminal_trace_raw_pin_required')
        raw=b64decode(pin['raw_base64'],validate=True);row=pin['value'];sequence=row.get('sequence')
        require(type(sequence) is int and previous<sequence<=16 and pin['path']==spec.cwd+'/terminal-trace-%03d.json'%sequence
            and type(pin['bytes']) is int and 0<len(raw)<=16384 and len(raw)==pin['bytes']
            and digest(raw)==pin['sha256'] and json.loads(raw)==row,'actual_terminal_trace_bytes_changed')
        snapshot=row.get('snapshot') or {};pid=row.get('target_pid')
        require(row.get('schema_version')==1 and row.get('purpose')=='readonly_live_guardian_terminal_trace_v1'
            and row.get('job_id')==spec.job_id and row.get('guardian_sha256')==spec.guardian_sha256
            and row.get('operational_source_sha256')==PREVIOUS_GUARD_SHA and row.get('diagnostic_sha256')==DIAGNOSTIC_SHA
            and row.get('phase') in ('before_reconcile','reconcile_exception','before_stop','stop_identity_reader_exception','stop_exception')
            and type(pid) is int and pid>0 and snapshot.get('pid')==pid
            and snapshot.get('purpose')=='bounded_terminal_candidate_diagnostic_v1'
            and snapshot.get('qualification_authority') is False and snapshot.get('signals_sent') is False
            and snapshot.get('wait_or_poll_called') is False and snapshot.get('accepted_as_retired') is False
            and finite(snapshot.get('observed_monotonic')) and finite(snapshot.get('elapsed_seconds'))
            and snapshot['elapsed_seconds']>=0 and row.get('qualification_authority') is False
            and row.get('operational_algorithm_changed') is True
            and row.get('operational_change_profile')=='exact_registered_main_terminal_pending_v1' and row.get('wait_poll_or_signal_called_by_diagnostic') is False,
            'readonly_terminal_trace_scope_changed')
        previous=sequence;result.append(row)
    return result


def validate_artifacts(t,report,spec):
    proof=report.get('quiescence_artifacts') or {};rows=proof.get('artifacts');protocol=t['protocol']
    require(proof.get('source_pins_unchanged') is True and type(rows) is dict and 10<=len(rows)<=36,'actual_quiet_artifacts_required')
    def read(name):
        pin=rows.get(name);require(type(pin) is dict and set(pin)=={'sha256','bytes','raw_base64','value'},'actual_quiet_raw_pin_required')
        raw=b64decode(pin['raw_base64'],validate=True)
        require(type(pin['bytes']) is int and 0<len(raw)<=131072 and len(raw)==pin['bytes']
            and digest(raw)==pin['sha256'] and json.loads(raw)==pin['value'],'actual_quiet_raw_changed')
        return pin['value']
    require(read('quiescence-profile.json')==t['expected_profile'],'actual_reviewed_quiescence_profile_required')
    binding=read('quiescence-binding.json');protocol.binding(binding);receipt=report['post_exit_audit']['receipt']
    worker=receipt['worker'];guardian=receipt['guardian']
    require(binding['job_id']==spec.job_id and binding['cwd']==spec.cwd and binding['gpu_uuid']==GPU
        and binding['policy_sha256']==digest(canonical(asdict(spec.policy))) and binding['profile_sha256']==spec.command.quiescence_profile_pin[1]
        and binding['worker']=={k:worker[k] for k in ('pid','uid','start_ticks','pgid')}
        and binding['guardian_key']==[guardian[k] for k in ('pid','uid','start_ticks')]
        and binding['boot_id']==report['post_exit_audit']['snapshot']['boot_id']==receipt['baseline']['boot_id']
        and worker['uid']==guardian['uid']==1015 and worker['cwd']==guardian['cwd']==spec.cwd
        and worker['pid']==worker['pgid'] and worker['cgroup']==guardian['cgroup'],'owned_pacing_binding_required')
    result=read('cuda-smoke-result.json');finished=read('quiescence-compute-finished.json');pacing=result.get('pacing') or {}
    n=pacing.get('completed_quiet_windows');require(type(n) is int and 3<=n<=16,'three_actual_quiet_windows_required')
    require(set(rows)=={'quiescence-profile.json','quiescence-binding.json','quiescence-compute-finished.json','cuda-smoke-result.json'}
        |{protocol.ack_name(i) for i in range(1,n+1)}|{protocol.release_name(i) for i in range(1,n+1)},'quiet_artifact_closure_changed')
    last=None;history=[]
    for i in range(1,n+1):
        ack=read(protocol.ack_name(i));release=read(protocol.release_name(i))
        protocol.validate_ack(ack,binding,i,now=ack['drained_monotonic'])
        protocol.validate_release(release,binding,i,ack,now=release['released_monotonic'])
        require(last is None or last['released_monotonic']<=ack['synchronize_started_monotonic'],'quiet_window_order_changed');last=release
        history.append({'sequence':i,'stage':ack['stage'],'drained_monotonic':ack['drained_monotonic'],
            'released_monotonic':release['released_monotonic'],'quiet_sample_count':release['quiet_sample_count']})
    guard_pacing=receipt.get('quiescence') or {}
    require(guard_pacing.get('binding')==binding and guard_pacing.get('completed_quiet_windows')==n
        and guard_pacing.get('last_release')==last and guard_pacing.get('source_bound_no_more_gpu_launches') is True
        and guard_pacing.get('hard_compute_partition') is False and guard_pacing.get('zero_impact_claimed') is False,
        'actual_guardian_quiet_observations_required')
    require(pacing.get('purpose')==protocol.PURPOSE and pacing.get('bounded_window_history')==history
        and pacing.get('hard_compute_partition') is False and pacing.get('zero_impact_claimed') is False
        and pacing.get('gpu_fraction_is_memory_only') is True
        and pacing.get('binding')==binding and pacing.get('training_gate_opened') is True and pacing.get('last_release')==last
        and finished=={'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':binding,'last_release':last,'no_more_gpu_launches':True}
        and result==report['post_exit_audit'].get('cuda_result'),'actual_source_bound_completion_required')
    require(result.get('state')=='cuda_arithmetic_verified' and result.get('cuda_math_passed') is True
        and type(result.get('schema_version')) is int and result['schema_version']==1 and result.get('model_loaded') is False
        and result.get('training_performed') is False and result.get('gpu_uuid')==GPU
        and all(result.get(k)==v for k,v in binding['worker'].items())
        and result.get('torch')=='2.9.1+cu128' and result.get('cuda_build')=='12.8'
        and result.get('input_shape')==[512,512] and result.get('dtype')=='float32'
        and finite(result.get('compute_seconds')) and result['compute_seconds']>=0
        and all(type(result.get(k)) is int and 0<=result[k]<=spec.policy.gpu_budget_mib*1024**2
            for k in ('peak_allocated_bytes','peak_reserved_bytes'))
        and result['peak_allocated_bytes']<=result['peak_reserved_bytes']
        and result.get('no_more_gpu_launches_after_finished_marker') is True
        and result.get('training_resume_authorized_by_this_probe') is False
        and result.get('hard_compute_partition') is False and result.get('zero_impact_claimed') is False,'actual_fixed_arithmetic_required')
    return result


def validate_pending_events(receipt):
    events=receipt.get('terminal_pending_events');require(type(events) is list and len(events)<=4,'bounded_pending_events_required')
    worker=receipt['worker'];guardian=receipt['guardian'];key=[worker[k] for k in ('pid','uid','start_ticks')]
    for event in events:
        initial=event.get('initial_structural_observation') or {};samples=event.get('samples')
        require(event.get('purpose')=='exact_registered_main_terminal_pending_v1' and event.get('identity_key')==key
            and event.get('pid')==worker['pid'] and event.get('guardian_key')==[guardian[k] for k in ('pid','uid','start_ticks')]
            and event.get('state')=='natural_exit_and_two_absences_verified' and event.get('wait_completed') is True
            and type(event.get('returncode')) is int and event['returncode']==receipt['worker_exit_code']
            and event.get('signals_sent') is False and event.get('current_directory_verified') is False
            and event.get('retirement_accepted_while_present') is False and event.get('operational_algorithm_changed') is True
            and event.get('proc_absence_checks')==event.get('fresh_cgroup_absence_checks')==2
            and finite(event.get('started_monotonic')) and finite(event.get('ended_monotonic'))
            and 0<=event['ended_monotonic']-event['started_monotonic']<=2,'actual_pending_natural_exit_then_absence_required')
        require(initial.get('key')==key and initial.get('parent_pid')==guardian['pid'] and initial.get('process_group')==worker['pid']
            and initial.get('same_owned_cgroup') is True and initial.get('previous_full_directory_verified') is True
            and initial.get('current_directory_verified') is False and initial.get('current_cwd_error_errno')==2
            and initial.get('accepted_as_retired') is False,'pending_current_directory_must_remain_unknown')
        require(type(samples) is list and len(samples)<=128,'bounded_actual_pending_samples_required')
        previous=None
        for sample in samples:
            now=sample.get('sampled_monotonic');gap=sample.get('actual_gap_seconds')
            require(finite(now) and finite(gap) and 0<=gap<=.5 and (previous is None or now>previous)
                and sample.get('current_main_cwd_verified') is False and sample.get('host_and_kernel_protection_verified') is True
                and sample.get('selected_gpu_protection_checked') is True and guardian['pid'] in sample.get('control_members',[])
                and type(sample.get('control_readback_sha256')) is str and _SHA.fullmatch(sample['control_readback_sha256']) is not None,
                'pending_actual_resource_kernel_and_gpu_protection_required')
            previous=now
        reaps=[v for v in receipt.get('main_popen_reap_events',[]) if v.get('identity_key')==key]
        require(len(reaps)==1 and reaps[0].get('wait_returned') is True and reaps[0].get('current_directory_verified') is False
            and reaps[0].get('signals_sent') is False and reaps[0].get('candidate_accepted_while_present') is False
            and reaps[0].get('post_reap_proc_absence_checks')==reaps[0].get('post_reap_cgroup_absence_checks')==2,
            'actual_pending_popen_reap_receipt_required')
    return len(events)


def typed_cleanup(guard,audit,spec):
    raw=dict(audit['snapshot']);raw['gpus']=tuple(guard.GpuState(**v) for v in raw['gpus'])
    raw['gpu_processes']=tuple(guard.GpuProcess(**v) for v in raw['gpu_processes']);snapshot=guard.ResourceSnapshot(**raw)
    observed=audit.get('observed_monotonic');receipt=audit.get('receipt')
    require(finite(observed) and 0<=observed-snapshot.observed_monotonic<=spec.policy.max_snapshot_age_seconds
        and type(receipt) is dict and receipt.get('job_id')==spec.job_id and receipt.get('gpu_uuid')==spec.gpu_uuid
        and receipt.get('guardian_sha256')==spec.guardian_sha256 and type(audit.get('cgroup_members')) is list
        and audit.get('source_pins_unchanged') is True and audit.get('proc_scan_complete') is True
        and audit.get('owned_cwd_processes')==[],'fresh_owned_cleanup_inventory_required')
    return guard.finalize_cleanup(receipt,unit_inactive=audit.get('unit_inactive'),cgroup_members=audit['cgroup_members'],
        gpu_processes=snapshot.gpu_processes,gpu_telemetry_complete=snapshot.gpu_telemetry_complete,
        guardian_identity_absent=audit.get('guardian_identity_absent'))


def validate_staged_success(report,*,guard,protocol,expected_parent_sha256,expected_guard_sha256,
        expected_protocol_sha256,expected_cpu_parent_sha256,expected_cpu_report_sha256,expected_worker_sha256):
    """Pure proof replay. Caller pins namespaces and compares returned runtime to its spec.

    No files, credentials, process/control APIs or installed packages are read.
    Source namespaces must already be verified from the supplied SHA by caller.
    """
    require(all(type(v) is str and _SHA.fullmatch(v) is not None for v in (expected_parent_sha256,expected_guard_sha256,
        expected_protocol_sha256,expected_cpu_parent_sha256,expected_cpu_report_sha256,expected_worker_sha256)),'registered_proof_sources_required')
    require(expected_guard_sha256!=PREVIOUS_GUARD_SHA,'new_terminal_pending_guardian_required')
    t={'guard':guard,'protocol':protocol};g=guard;spec=reconstruct_spec(t,report['spec']);job=report.get('job_id')
    expected_profile={'schema_version':1,'purpose':'reviewed_lab_selected_gpu_quiescence_profile_v2','execution_scope':'warmup',
        'protocol_sha256':expected_protocol_sha256,'frontend_sha256':None,'base_a5_sha256':A5_SHA,'gpu_uuid':GPU,
        'policy_sha256':digest(canonical(asdict(spec.policy))),'cpu_protocol_parent_sha256':expected_cpu_parent_sha256,
        'cpu_protocol_report':{'path':spec.cwd+'/quiescence-cpu-protocol-report.json','sha256':expected_cpu_report_sha256},
        'gpu_warmup_parent_sha256':None,'gpu_warmup_report':None}
    t['expected_profile']=expected_profile;required_pins={spec.cwd+'/lab_guard.py':expected_guard_sha256,
        spec.cwd+'/lab-quiescent-cuda-smoke-v1.py':expected_worker_sha256,spec.cwd+'/quiescence-profile.json':digest(canonical(expected_profile)),
        spec.cwd+'/quiescence-protocol.py':expected_protocol_sha256,spec.cwd+'/quiescence-cpu-validator.py':expected_cpu_parent_sha256,
        spec.cwd+'/quiescence-cpu-guard.py':CPU_GUARD_SHA,spec.cwd+'/quiescence-cpu-protocol-report.json':expected_cpu_report_sha256,
        spec.cwd+'/lab_terminal_diagnostics.py':DIAGNOSTIC_SHA,
        spec.cwd+'/prior-incomplete-terminal-cpu-report.json':TERMINAL_CPU_REPORT_SHA,
        spec.cwd+'/terminal-pending-cpu-regression.json':REGRESSION_REPORT_SHA,
        spec.cwd+'/prior-failed-warmup-report.json':PREVIOUS_REPORT_SHA,spec.cwd+'/prior-external-exit-audit.json':EXIT_AUDIT_SHA}
    pins=dict(spec.command.readonly_file_pins)
    require(len(pins)==len(spec.command.readonly_file_pins) and all(pins.get(k)==v for k,v in required_pins.items())
        and spec.command.quiescence_profile_pin==(spec.cwd+'/quiescence-profile.json',digest(canonical(expected_profile))),
        'source_bound_profile_and_protocol_closure_required')
    require(type(job) is str and str(UUID(job))==job and spec.job_id==job and spec.guardian_sha256==expected_guard_sha256
        and spec.guardian_path==spec.cwd+'/lab_guard.py' and spec.approved_root==ROOT and spec.cwd==ROOT+'/'+job and spec.own_uid==1015
        and spec.gpu_uuid==GPU and asdict(spec.policy)==asdict(fixed_policy(g)) and spec.command.arguments==()
        and spec.command.entrypoint==spec.cwd+'/lab-quiescent-cuda-smoke-v1.py' and spec.command.entrypoint_sha256==expected_worker_sha256
        and spec.command.python_executable=='/usr/bin/python3.10'
        and spec.command.python_sha256=='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
        and spec.command.runtime_probe_scope==SCOPE and spec.command.training_scope is None and spec.command.fit_probe_scope is None
        and report.get('parent_source_sha256')==expected_parent_sha256 and report.get('state')=='quiescent_cuda_arithmetic_and_cleanup_verified'
        and report.get('cpu_protocol_report_sha256')==expected_cpu_report_sha256
        and type(report.get('exit_code')) is int and report['exit_code']==0 and report.get('execution_attempted') is True
        and report.get('ssh_connection_closed') is True and report.get('model_loaded') is False
        and report.get('training_performed') is False and report.get('other_processes_modified') is False
        and report.get('error_type') is None and report.get('lease_channel_close_unverified') is None
        and report.get('sftp_close_unverified') is None and not any(k.endswith('_error_type') for k in report),'actual_successful_owned_warmup_required')
    require(type(REGRESSION_REPORT_SHA) is str and _SHA.fullmatch(REGRESSION_REPORT_SHA) is not None
        and report.get('terminal_pending_cpu_regression')==regression_record(),'actual_terminal_pending_cpu_regression_required')
    require(report.get('terminal_cpu_partial_proof')==terminal_cpu_record(),'actual_incomplete_cpu_record_required')
    require(report.get('retry_predecessor')==predecessor_record(expected_guard_sha256),'retained_failure_and_separate_exit_lineage_required')
    audit=report['post_exit_audit'];cleanup=typed_cleanup(g,audit,spec)
    require(cleanup.get('cleanup_verified') is True and cleanup.get('remaining_owned_gpu_processes')==0
        and report.get('cleanup_verified') is True and report.get('remaining_owned_gpu_processes')==0
        and audit.get('unit_inactive') is True and audit.get('cgroup_members')==[] and audit.get('owned_cwd_processes')==[]
        and audit.get('guardian_identity_absent') is True,'actual_typed_complete_cleanup_required')
    traces=validate_terminal_diagnostics(report.get('terminal_diagnostics'),spec=spec,guard=g)
    require(any(v['phase']=='before_stop' for v in traces),'actual_own_cleanup_boundary_trace_required')
    receipt=audit['receipt'];require(receipt.get('state')=='worker_succeeded' and type(receipt.get('worker_exit_code')) is int and receipt['worker_exit_code']==0
        and receipt.get('guardian_sha256')==expected_guard_sha256 and receipt.get('policy_sha256')==digest(canonical(asdict(spec.policy)))
        and receipt.get('runtime_probe_scope')==SCOPE and receipt.get('runtime_registration')==asdict(spec.command.runtime_registration)
        and type(receipt.get('quiescence_monitor_checks')) is int and receipt['quiescence_monitor_checks']>=1
        and finite(receipt.get('quiescence_observed_max_gap_seconds')) and 0<=receipt['quiescence_observed_max_gap_seconds']<=.5
        and receipt.get('quiescence_final_poll_freshness_verified') is True,'actual_guardian_scope_and_monitor_required')
    validate_pending_events(receipt)
    runtime=audit.get('runtime_receipt') or {};registration=asdict(spec.command.runtime_registration)
    require(runtime.get('state')=='completed_runtime_reverified' and runtime.get('tree_reverified_after_entrypoint') is True
        and runtime.get('registration')==registration and runtime.get('after_registration')==registration
        and runtime.get('file_count')==21218==runtime.get('after_file_count')
        and runtime.get('site_bytes')==7294966618==runtime.get('after_site_bytes')
        and runtime.get('isolated') is True and runtime.get('no_site') is True and runtime.get('dont_write_bytecode') is True,
        'actual_whole_runtime_prepost_required')
    allocator=audit.get('allocator_receipt') or {}
    require(allocator.get('runtime_probe_scope')==SCOPE and allocator.get('runtime_registration')==registration
        and allocator.get('gpu_uuid')==GPU and allocator.get('allocator_budget_bytes')==1024**3
        and allocator.get('backend')=='pytorch_caching_allocator' and allocator.get('hard_gpu_isolation') is False
        and finite(allocator.get('fraction')) and 0<allocator['fraction']<=spec.policy.gpu_fraction,'actual_allocator_scope_required')
    for name in ('kernel_control_initial','kernel_control_last'):
        value=dict(receipt.get(name) or {})
        if 'members' in value:value['members']=tuple(value['members'])
        controls=g.CgroupEvidence(**value)
        require(not g._control_reasons(controls,spec.policy,now=controls.observed_monotonic,
            expected_unit=spec.unit,expected_main_pid=receipt['guardian']['pid']),'actual_kernel_control_readback_required')
    result=validate_artifacts(t,report,spec)
    require(finite(report.get('elapsed_wall_seconds')) and report['elapsed_wall_seconds']>0
        and result.get('allocator_fraction')==allocator['fraction'] and report.get('run_ledger_modified') is False
        and report.get('lab_ledger_before_sha256')==report.get('lab_ledger_after_sha256')
        and type(report.get('lab_ledger_before_sha256')) is str and _SHA.fullmatch(report['lab_ledger_before_sha256']) is not None,
        'retained_history_and_allocator_binding_required')
    return {'state':'quiescent_cuda_arithmetic_and_cleanup_verified','job_id':job,'cleanup_verified':True,'remaining_owned_gpu_processes':0,
        'whole_runtime_file_count':21218,'whole_runtime_site_bytes':7294966618,'runtime_registration':registration,
        'cpu_protocol_report_sha256':expected_cpu_report_sha256,'gpu_uuid':GPU,'quiet_windows':result['pacing']['completed_quiet_windows'],
        'profile':expected_profile,'policy_sha256':expected_profile['policy_sha256'],
        'training_resume_authorized_by_this_probe':False,'model_loaded':False,'training_performed':False,'hard_compute_partition':False,'zero_impact_claimed':False}


def validate_success(report,*,expected_parent_sha256,guard=None):
    require(type(expected_parent_sha256) is str and _SHA.fullmatch(expected_parent_sha256) is not None
        and digest(local_bytes(SELF,limit=512*1024))==expected_parent_sha256,'actual_parent_source_changed')
    t=tools();g=t['guard'];spec=reconstruct_spec(t,report['spec']);job=report.get('job_id')
    if guard is not None:require(digest(local_bytes(guard.__file__,limit=512*1024))==GUARD_SHA,'validator_guard_namespace_changed')
    context=parent_evidence(t);expected_inputs=source_inputs(t,spec.cwd,spec.policy)
    expected=make_spec(t,job,report['preflight'],context,expected_inputs)
    require(canonical(asdict(spec))==canonical(asdict(expected)),'exact_reviewed_spec_and_readonly_closure_required')
    qualified=validate_staged_success(report,guard=g,protocol=t['protocol'],expected_parent_sha256=expected_parent_sha256,
        expected_guard_sha256=GUARD_SHA,expected_protocol_sha256=PROTOCOL_SHA,expected_cpu_parent_sha256=CPU_PARENT_SHA,
        expected_cpu_report_sha256=CPU_REPORT_SHA,expected_worker_sha256=WORKER_SHA)
    snapshot=QA/(job+'-source');require(report.get('local_source_snapshot')==str(snapshot),'fixed_local_snapshot_required')
    raw_history=local_bytes(snapshot/'lab-run-before.json')
    require(digest(raw_history)==report.get('lab_ledger_before_sha256') and json.loads(raw_history).get('active_job_id') is None,
        'original_idle_history_snapshot_required')
    required_sources=[SELF,BASE_SOURCE,GUARD_SOURCE,WORKER_SOURCE,PROTOCOL_SOURCE,CPU_PARENT_SOURCE,CPU_GUARD_SOURCE,PREVIOUS_PARENT,PREVIOUS_GUARD,EXIT_AUDITOR,DIAGNOSTIC_SOURCE,TERMINAL_CPU_PARENT,REGRESSION_PARENT]
    require(report.get('source_pins')=={str(p):digest(local_bytes(p,limit=512*1024)) for p in required_sources},'actual_source_closure_changed')
    for name,(_,raw) in expected_inputs.items():require(local_bytes(snapshot/name)==raw,'source_snapshot_changed')
    claim=report.get('persistent_claim') or {};claim_path=QA/'claims'/(claim.get('recipe_sha256','invalid')+'.json')
    require(claim.get('path')==str(claim_path),'own_persistent_claim_required')
    value=json.loads(local_bytes(claim_path,claim.get('sha256'),65536))
    recipe={'parent_source_sha256':expected_parent_sha256,'source_pins':report['source_pins'],
        'cpu_protocol_report_sha256':CPU_REPORT_SHA,'retained_same_run_ledger_sha256':report['lab_ledger_before_sha256']}
    require(value.get('recipe')==recipe and value.get('recipe_sha256')==digest(canonical(recipe))==claim['recipe_sha256']
        and value.get('job_id')==job and value.get('report_path')==str(QA/(job+'.json')),'original_persistent_claim_changed')
    return qualified


def execute():
    t=tools();context=parent_evidence(t);base=t['base'];g=t['guard']
    with same_lab_lock():return run_owned(t,context)


def reserve_claim(sources,cpu_report_sha256,history_sha256,job):
    recipe={'parent_source_sha256':sources[str(SELF)],'source_pins':sources,
        'cpu_protocol_report_sha256':cpu_report_sha256,'retained_same_run_ledger_sha256':history_sha256}
    signature=digest(canonical(recipe));folder=QA/'claims';folder.mkdir(parents=True,exist_ok=True)
    path=folder/(signature+'.json')
    value={'schema_version':1,'purpose':'quiescent_cuda_warmup_reserved_never_reset_v1','recipe_sha256':signature,
        'recipe':recipe,'job_id':job,'report_path':str(QA/(job+'.json')),'created_at':time.time()}
    try:
        with path.open('xb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
    except FileExistsError:
        prior=json.loads(local_bytes(path,limit=65536));prior_job=prior.get('job_id')
        require(prior.get('recipe_sha256')==signature and prior.get('recipe')==recipe and type(prior_job) is str
            and str(UUID(prior_job))==prior_job and prior.get('report_path')==str(QA/(prior_job+'.json')),'existing_claim_unknown')
        error=ValueError('lab_quiescent_parent_unchanged_recipe_already_claimed')
        error.prior_report={'job_id':prior_job,'path':prior['report_path'],'claim_sha256':digest(local_bytes(path,limit=65536))}
        raise error
    return {'path':str(path),'sha256':digest(local_bytes(path,limit=65536)),'recipe_sha256':signature}


def run_owned(t,context):
    base=t['base'];g=t['guard'];history=ledger_idle()
    require(digest(history)==t['cpu_report'].get('retained_same_run_ledger_sha256'),'cpu_protocol_original_history_changed')
    local_sources=[SELF,BASE_SOURCE,GUARD_SOURCE,WORKER_SOURCE,PROTOCOL_SOURCE,CPU_PARENT_SOURCE,CPU_GUARD_SOURCE,PREVIOUS_PARENT,PREVIOUS_GUARD,EXIT_AUDITOR,DIAGNOSTIC_SOURCE,TERMINAL_CPU_PARENT,REGRESSION_PARENT]
    sources={str(p):digest(local_bytes(p,limit=512*1024)) for p in local_sources}
    job=str(uuid4());cwd=ROOT+'/'+job
    claim=reserve_claim(sources,CPU_REPORT_SHA,digest(history),job)
    require(not (QA/(job+'.json')).exists(),'fresh_uuid_required')
    path=QA/(job+'.json');snapshot=QA/(job+'-source');snapshot.mkdir()
    policy=fixed_policy(g);inputs=source_inputs(t,cwd,policy)
    for name,(source,raw) in inputs.items():(snapshot/name).write_bytes(raw)
    (snapshot/'lab-run-before.json').write_bytes(history)
    report={'schema_version':1,'job_id':job,'state':'created_not_connected','started_at':time.time(),'model_loaded':False,
        'training_performed':False,'gpu_used':None,'other_processes_modified':False,'execution_attempted':False,
        'cleanup_verified':None,'parent_source_sha256':sources[str(SELF)],'source_pins':sources,
        'local_source_snapshot':str(snapshot),'cpu_protocol_report_sha256':CPU_REPORT_SHA,
        'lab_ledger_before_sha256':digest(history),'run_ledger_modified':False,'persistent_claim':claim,
        'retry_predecessor':t['retry_predecessor'],'terminal_cpu_partial_proof':t['terminal_cpu_partial_proof'],'terminal_pending_cpu_regression':t['regression_proof']}
    base.save_report(path,report);client=channel=sftp=None;spec=None;staging=base.no_launch_constants(job,context['finalizer_report'])
    previous={}
    def interrupted(signum,frame):raise InterruptedError('lab_quiescent_parent_interrupted')
    try:
        previous={n:signal.signal(n,interrupted) for n in (signal.SIGINT,signal.SIGTERM)}
        report['stage']='connect';base.save_report(path,report);client=base.connect();report['connected']=True
        platform=base.remote_json(client,base.SETUP)
        require(platform=={'own_uid':1015,'root':ROOT,'python_sha256':base.PYTHON_SHA,'python_version':[3,10,12],
            'isolated':True,'no_site':True},'fixed_linux_runtime_required')
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        for name,(_,raw) in inputs.items():
            with sftp.file(cwd+'/'+name,'wx') as output:output.write(raw)
            sftp.chmod(cwd+'/'+name,0o600)
        constants={'guard_path':cwd+'/lab_guard.py','guard_sha256':GUARD_SHA,'runtime':RUNTIME,
            'evidence':context['evidence'],'finalizer':context['finalizer'],'lock_sha256':base.LOCK_SHA,'input_sha256':base.INPUT_SHA,
            'installer_sha256':base.INSTALLER_SHA,'python_sha256':base.PYTHON_SHA,
            'pins':[(cwd+'/'+name,digest(raw)) for name,(_,raw) in inputs.items()]+[(base.PYTHON,base.PYTHON_SHA)]+context['evidence']['preparation_pins']}
        preflight=base.remote_json(client,base.PREFLIGHT,constants);spec=make_spec(t,job,preflight,context,inputs)
        report.update(spec=asdict(spec),preflight=preflight,state='preflight_verified_not_launched')
        base.save_report(path,report);base.save_report(snapshot/'spec.json',asdict(spec))
        with sftp.file(cwd+'/spec.json','wx') as output:output.write(canonical(asdict(spec)))
        sftp.chmod(cwd+'/spec.json',0o600)
        require(all(digest(local_bytes(p,limit=512*1024))==pin for p,pin in sources.items()),'source_changed_before_dispatch')
        channel=client.get_transport().open_session(timeout=10)
        launch=['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
            *g.systemd_launch_arguments(spec,cwd+'/spec.json')]
        report.update(execution_attempted=True,state='launch_requested');base.save_report(path,report)
        channel.exec_command(shlex.join(launch));channel.sendall(b'lease\n');started=last=time.monotonic();discarded=0
        while not channel.exit_status_ready() and time.monotonic()-started<335:
            if time.monotonic()-last>=.5:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            require(discarded<=2*1024**2,'guardian_output_limit');time.sleep(.05)
        report.update(discarded_output_bytes=discarded,exit_code=channel.recv_exit_status() if channel.exit_status_ready() else None)
        if report['exit_code'] is None:report['deadline_exceeded']=True
    except BaseException as error:
        report['error_type']=type(error).__name__
        if isinstance(error,base.FixedHelperFailure):report['fixed_helper_failure']=error.diagnostic
        if type(error) is ValueError and re.fullmatch(r'lab_quiescent_parent_[a-z0-9_]+',str(error)):report['error_code']=str(error)
    finally:
        if channel is not None:
            try:channel.shutdown_write()
            except Exception:pass
            try:channel.close()
            except Exception:report['lease_channel_close_unverified']=True
        if sftp is not None:
            try:sftp.close()
            except Exception:report['sftp_close_unverified']=True
        try:
            if client is not None and (client.get_transport() is None or not client.get_transport().is_active()):
                try:client.close()
                except Exception:pass
                client=None
            if client is None and report.get('connected') is True:client=base.connect()
            if client is not None and spec is not None and report.get('execution_attempted') is True:
                audit=None;deadline=time.monotonic()+25
                while True:
                    audit=base.remote_json(client,base.POST_AUDIT,base.audit_constants(spec),timeout=20)
                    report['post_exit_audit']=audit;report.update(base.evaluate_cleanup(audit,spec))
                    if audit.get('unit_inactive') is True or time.monotonic()>=deadline:break
                    time.sleep(.2)
                try:report['quiescence_artifacts']=base.remote_json(client,quiescence_readback_script(base),base.audit_constants(spec),timeout=20)
                except BaseException as error:report['quiescence_metadata_error_type']=type(error).__name__
                report['gpu_used']=True if (audit.get('cuda_result') or {}).get('cuda_math_passed') is True else None
            elif client is not None:
                audit=base.remote_json(client,base.NO_LAUNCH_AUDIT,staging,timeout=20)
                report['no_launch_audit']=audit;report.update(base.evaluate_no_launch(audit,job,execution_attempted=False))
                if report.get('cleanup_verified') is True:report['gpu_used']=False
        except BaseException as error:
            report['audit_error_type']=type(error).__name__
            if isinstance(error,base.FixedHelperFailure):report['audit_fixed_helper_failure']=error.diagnostic
        if client is not None and spec is not None and report.get('execution_attempted') is True:
            try:report['terminal_diagnostics']=base.remote_json(client,terminal_readback_script(base),base.audit_constants(spec),timeout=20)
            except BaseException as error:report['terminal_diagnostic_readback_error_type']=type(error).__name__
        closed=True
        if client is not None:
            try:client.close()
            except Exception:closed=False
        report.update(ssh_connection_closed=closed,ended_at=time.time(),elapsed_wall_seconds=time.time()-report['started_at'])
        try:
            after=local_bytes(LEDGER);report['lab_ledger_after_sha256']=digest(after);require(after==history,'lab_ledger_changed_during_warmup')
        except Exception as error:report['ledger_error_type']=type(error).__name__
        for n,handler in previous.items():signal.signal(n,handler)
        report['state']='quiescent_cuda_arithmetic_and_cleanup_verified'
        try:validate_success(report,expected_parent_sha256=report['parent_source_sha256'])
        except Exception as error:
            report.update(state='not_verified',qualification_error_type=type(error).__name__,
                qualification_error_code=str(error) if type(error) is ValueError and re.fullmatch(r'lab_quiescent_parent_[a-z0-9_]+',str(error)) else None)
        base.save_report(path,report)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_loaded':False,'gpu_used':False}));return 0
    logging.disable(logging.CRITICAL)
    try:result=execute()
    except BaseException as error:
        print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'lab_quiescent_parent_[a-z0-9_]+',str(error)) else None,
            'prior_report':getattr(error,'prior_report',None)}));return 2
    print(json.dumps({k:result.get(k) for k in ('state','job_id','cleanup_verified','remaining_owned_gpu_processes','ssh_connection_closed','error_type','audit_error_type','qualification_error_type')}))
    return 0 if result['state']=='quiescent_cuda_arithmetic_and_cleanup_verified' else 2


if __name__=='__main__':raise SystemExit(main())
