"""Fixed owned-Popen reap repair validation; default inert, no ML."""
import argparse
import ast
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
GUARD=PROJECT/'mnc_harness/lab_owned_worker_reap_fixture_guard.py'
PRODUCTION_GUARD=PROJECT/'mnc_harness/lab_owned_worker_reap_guard.py'
PRODUCTION_GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
WORKER=PROJECT/'tools/lab-worker-reap-fixture.py'
GUARD_SHA='49f8d10155bc5f0ca61848f18482e9ca6dbe6a4697e7a6c8edcca5744c935895'
WORKER_SHA='27e7b08ba72f42dd939bb5455fcae39a86d12fefad4f2fed9c5a95e8072155f6'
PRIOR=PROJECT/'qa-output/dfine-checkpoint-inspection/00000000-0000-4000-8000-6d081fcb6e20.json'
PRIOR_SHA='0f9abc8d6fcd2a7734109bd895439ea7c9120501a5d1fa773078bc42cf8caebc'
PRIOR_QUIESCENCE=PROJECT/'qa-output/lab-cleanup/00000000-0000-4000-8000-6d081fcb6e20-external-00000000-0000-4000-8000-3e7f510b6b4a.json'
PRIOR_QUIESCENCE_SHA='e3142f4a2fff426e7333b7524760605918c11e1018588fa3061f279eceaadc06'
QA=PROJECT/'qa-output/lab-worker-reap-validation'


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
    verify_production_source_equivalence()
    return cuda,guard


def verify_production_source_equivalence():
    if PRODUCTION_GUARD_SHA is None or sha(PRODUCTION_GUARD)!=PRODUCTION_GUARD_SHA or sha(GUARD)!=GUARD_SHA:
        raise ValueError('diagnostic_production_repair_source_not_frozen')
    def definitions(path):
        return {node.name:ast.dump(node) for node in ast.parse(path.read_text(encoding='utf-8')).body
            if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    def module_state(path):
        return [ast.dump(node) for node in ast.parse(path.read_text(encoding='utf-8')).body
            if not isinstance(node,(ast.FunctionDef,ast.ClassDef))
            and not (isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant) and type(node.value.value) is str)]
    if module_state(PRODUCTION_GUARD)!=module_state(GUARD):
        raise ValueError('diagnostic_production_module_state_changed')
    production,fixture=definitions(PRODUCTION_GUARD),definitions(GUARD)
    if (set(fixture)-set(production)!={'fixture_worker_exit_window'}
            or {name for name in production if production[name]!=fixture[name]}!={'read_cgroup_evidence'}):
        raise ValueError('diagnostic_production_repair_functions_changed')
    production_node=next(node for node in ast.parse(PRODUCTION_GUARD.read_text(encoding='utf-8')).body
        if isinstance(node,ast.FunctionDef) and node.name=='read_cgroup_evidence')
    fixture_node=next(node for node in ast.parse(GUARD.read_text(encoding='utf-8')).body
        if isinstance(node,ast.FunctionDef) and node.name=='read_cgroup_evidence')
    calls=[node for node in fixture_node.body if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call)
        and isinstance(node.value.func,ast.Name) and node.value.func.id=='fixture_worker_exit_window']
    if len(calls)!=1:raise ValueError('diagnostic_exactly_one_fixed_fixture_hook_required')
    fixture_node.body.remove(calls[0])
    if ast.dump(fixture_node)!=ast.dump(production_node):raise ValueError('diagnostic_control_capture_changed')
    return True


def prior_evidence(cuda):
    """Retain the failed actual receipt unchanged, require separate real quiescence."""
    if sha(PRIOR)!=PRIOR_SHA or sha(PRIOR_QUIESCENCE)!=PRIOR_QUIESCENCE_SHA:
        raise ValueError('diagnostic_prior_original_bytes_changed')
    old=cuda.read_json(PRIOR);proof=cuda.read_json(PRIOR_QUIESCENCE)
    failure=(old.get('post_exit_audit',{}).get('receipt') or {}).get('diagnostic_failure') or {}
    if(old.get('job_id')!='00000000-0000-4000-8000-6d081fcb6e20' or old.get('cleanup_verified') is not False
            or old.get('ssh_connection_closed') is not True or failure.get('error_code')!='lab_retired_member_still_live'
            or proof.get('original_report_sha256')!=PRIOR_SHA or proof.get('job_id')!=old['job_id']
            or proof.get('original_cleanup_verified') is not False or proof.get('original_report_modified') is not False
            or proof.get('run_ledger_modified') is not False or proof.get('signals_sent') is not False
            or proof.get('ssh_connection_closed') is not True or len(proof.get('observations',[]))!=2):
        raise ValueError('diagnostic_original_failed_receipt_and_separate_quiescence_required')
    receipt=old['post_exit_audit']['receipt'];keys={tuple(k) for k in receipt['owned_identity_keys']}
    for row in proof['observations']:
        audit=row.get('actual_audit') or {};snapshot=audit.get('snapshot') or {}
        observation=row.get('recorded_identity_observation') or {}
        identities=observation.get('identities') or []
        if(row.get('external_quiescence_verified') is not True or audit.get('unit_inactive') is not True
                or audit.get('cgroup_members')!=[] or audit.get('owned_cwd_processes')!=[]
                or audit.get('proc_scan_complete') is not True or audit.get('guardian_identity_absent') is not True
                or audit.get('source_pins_unchanged') is not True or snapshot.get('gpu_telemetry_complete') is not True
                or observation.get('signals_sent') is not False or {tuple(x['recorded_key']) for x in identities}!=keys
                or any(x.get('recorded_identity_absent') is not True or x.get('observed_key') is not None for x in identities)
                or any((p['pid'],p['uid'],p['start_ticks']) in keys for p in snapshot.get('gpu_processes',[]))):
            raise ValueError('diagnostic_actual_prior_owned_quiescence_required')
    return old


def cleanup_result(cuda,audit,spec):
    value=cuda.evaluate_cleanup(audit,spec)
    if audit.get('snapshot',{}).get('gpu_telemetry_complete') is not True:
        value.update(cleanup_verified=None,reason='diagnostic_actual_complete_nvml_required')
    return value


KEY_AUDIT=r'''
module=load_guard();rows=[]
for raw in c['recorded_keys']:
    expected=tuple(raw)
    try:current=module.read_process_key(expected[0]);absent=current!=expected
    except(FileNotFoundError,ProcessLookupError):current=None;absent=True
    rows.append({'recorded_key':list(expected),'observed_key':None if current is None else list(current),
        'recorded_identity_absent':absent})
print(json.dumps({'identities':rows,'observed_monotonic':time.monotonic(),'signals_sent':False}))
'''


def verify_external_quiescence(observations,receipt,*,guard):
    """Actual independent absence, kept separate from guardian cleanup state."""
    keys={tuple(key) for key in receipt.get('owned_identity_keys',[])}
    if not keys or len(observations)!=2:return False
    for item in keys:
        if len(item)!=3 or any(type(v) is not int or v<=0 for v in item) or item[1]!=1015:return False
    for row in observations:
        audit=row.get('actual_audit') or {};recorded=row.get('recorded_identity_observation') or {}
        try:
            value=audit['snapshot']
            snapshot=guard.ResourceSnapshot(**{**value,'gpus':tuple(guard.GpuState(**r) for r in value.get('gpus',())),
                'gpu_processes':tuple(guard.GpuProcess(**r) for r in value.get('gpu_processes',()))})
            identities=recorded['identities'];when=recorded['observed_monotonic']
            if (type(when) not in (int,float) or not math.isfinite(when) or not -.1<=when-snapshot.observed_monotonic<=2
                    or audit.get('unit_inactive') is not True or audit.get('cgroup_members')!=[]
                    or audit.get('guardian_identity_absent') is not True or audit.get('owned_cwd_processes')!=[]
                    or audit.get('proc_scan_complete') is not True or audit.get('source_pins_unchanged') is not True
                    or snapshot.gpu_telemetry_complete is not True or recorded.get('signals_sent') is not False
                    or len(identities)!=len(keys) or {tuple(x['recorded_key']) for x in identities}!=keys
                    or any(x.get('recorded_identity_absent') is not True or x.get('observed_key') is not None for x in identities)
                    or any((p.pid,p.uid,p.start_ticks) in keys for p in snapshot.gpu_processes)):
                return False
        except(KeyError,TypeError,ValueError):return False
    return True


def validate_success(report,*,guard,expected_parent_sha256):
    """Pure source-bound diagnostic validator; proves this fixture only."""
    def require(ok):
        if not ok:raise ValueError('diagnostic_known_worker_exit_window_evidence_invalid')
    require(type(expected_parent_sha256) is str and re.fullmatch('[0-9a-f]{64}',expected_parent_sha256))
    require(GUARD_SHA is not None and WORKER_SHA is not None and PRODUCTION_GUARD_SHA is not None)
    require(report.get('purpose')=='owned_main_popen_reap_repair_validation_v1'
        and report.get('state') in ('tiny_diagnostic_observed','owned_main_popen_reap_repair_validated')
        and report.get('execution_attempted') is True
        and report.get('ssh_closed') is True and report.get('local_sources_unchanged') is True
        and report.get('post_artifact_fresh_audit_verified') is True
        and report.get('diagnostic_only') is True and report.get('training_qualification_allowed') is False
        and report.get('protocol_cause_proven_for_prior_attempt') is False
        and all(report.get(k) is False for k in ('checkpoint_read','runtime_payload_hashed','model_imported','gpu_context_created')))
    profile={'parent_sha256':expected_parent_sha256,'guardian_sha256':GUARD_SHA,'worker_sha256':WORKER_SHA,
        'cuda_utility_sha256':CUDA_SHA,'original_inspection_failure_sha256':PRIOR_SHA,'independent_quiescence_sha256':PRIOR_QUIESCENCE_SHA,
        'production_guard_sha256':PRODUCTION_GUARD_SHA}
    require(report.get('source_profile')==profile and set(profile.values()).issubset(set(report.get('source_pins',{}).values())))
    job=report.get('job_id');require(type(job) is str and str(UUID(job))==job)
    root='/tmp/mnc-harness-1015';cwd=root+'/'+job
    data=dict(report['spec']);command=dict(data.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(p) for p in command['readonly_file_pins'])
    spec=guard.JobSpec(**{**data,'policy':guard.GuardPolicy(**data['policy'])},command=guard.ReviewedCommand(**command))
    expected=guard.JobSpec(job_id=job,approved_root=root,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_owned_worker_reap_fixture_guard.py',
        guardian_sha256=GUARD_SHA,command=guard.ReviewedCommand(python_executable='/usr/bin/python3.10',
            python_sha256='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae',
            entrypoint=cwd+'/lab-worker-reap-fixture.py',entrypoint_sha256=WORKER_SHA,
            arguments=('--execute','--source-sha256',WORKER_SHA),
            readonly_file_pins=((cwd+'/lab_owned_worker_reap_guard.py',PRODUCTION_GUARD_SHA),),
            review_ref='fixed-known-main-worker-exit-window-diagnostic-no-runtime-or-model'),
        policy=guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-ours-first-diagnostic',mode='cpu',
            max_runtime_seconds=30,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3))
    require(asdict(spec)==asdict(expected) and type(report.get('exit_code')) is int and report['exit_code']==1)
    audit=report.get('post_exit_audit') or {};receipt=audit.get('receipt') or {};failure=receipt.get('diagnostic_failure') or {}
    require(receipt.get('job_id')==job and receipt.get('guardian_sha256')==GUARD_SHA
        and receipt.get('state')=='worker_failed' and receipt.get('worker_cleanup_verified') is True
        and type(receipt.get('worker_returncode_after_owned_cleanup')) is int and receipt['worker_returncode_after_owned_cleanup']==23
        and not failure and not receipt.get('diagnostic_cleanup_failure')
        and not receipt.get('stop_reasons') and receipt.get('gpu_uuid') is None)
    guardian=guard.ProcessIdentity(**receipt['guardian']);worker=guard.ProcessIdentity(**receipt['worker'])
    require(guardian.uid==worker.uid==1015 and guardian.cwd==worker.cwd==cwd and worker.pid==worker.pgid
        and guardian.pid!=worker.pid and guardian.cgroup==worker.cgroup and guardian.cgroup.endswith('/'+spec.unit))
    ownkeys={tuple(row) for row in receipt.get('owned_identity_keys',[])}
    require(guardian.key in ownkeys and worker.key in ownkeys)
    events=receipt.get('main_popen_reap_events')
    require(type(events) is list and len(events)==1)
    event=events[0]
    require(event.get('pid')==worker.pid and event.get('identity_key')==list(worker.key)
        and event.get('guardian_key')==list(guardian.key) and event.get('parent_pid')==guardian.pid
        and event.get('observed_proc_state')=='Z' and event.get('owned_popen') is True
        and event.get('exact_cgroup_verified') is True and event.get('wait_returned') is True
        and type(event.get('returncode')) is int and event['returncode']==23
        and type(event.get('wait_timeout_seconds')) is int and event['wait_timeout_seconds']==0
        and event.get('post_reap_proc_absence_checks')==2 and event.get('post_reap_cgroup_absence_checks')==2
        and event.get('signals_sent') is False and event.get('candidate_accepted_while_present') is False)
    facts=receipt.get('retired_member_observations') or []
    require(any(fact.get('pid')==worker.pid and fact.get('proc_absence_checks')==2
        and fact.get('fresh_cgroup_absence_checks')==2 and fact.get('guardian_key')==list(guardian.key) for fact in facts))
    initial_control=None
    for name in ('kernel_control_initial','kernel_control_cleanup'):
        if name=='kernel_control_cleanup' and receipt.get(name) is None:
            require(receipt.get('worker_cleanup_verified') is False and receipt.get('diagnostic_cleanup_failure') is not None)
            continue
        value=dict(receipt[name]);value['members']=tuple(value['members'])
        value['cpu_affinities']=tuple((pid,tuple(cores)) for pid,cores in value['cpu_affinities'])
        value['nice_values']=tuple(tuple(row) for row in value['nice_values'])
        value['member_identities']=tuple(guard.ProcessIdentity(**row) for row in value.get('member_identities',()))
        value['retired_members']=tuple(value.get('retired_members',()))
        control=guard.CgroupEvidence(**value)
        if name=='kernel_control_initial':initial_control=control
        require(not guard._control_reasons(control,spec.policy,now=control.observed_monotonic,expected_unit=spec.unit,expected_main_pid=guardian.pid))
        require(control.members==(guardian.pid,) and control.path==guardian.cgroup and control.oom_score_adjust==1000)
    def typed_snapshot(value):
        return guard.ResourceSnapshot(**{**value,'gpus':tuple(guard.GpuState(**r) for r in value.get('gpus',())),
            'gpu_processes':tuple(guard.GpuProcess(**r) for r in value.get('gpu_processes',()))})
    baseline=typed_snapshot(receipt['baseline']);current=typed_snapshot(receipt['admission_snapshot'])
    admission=guard.admit_shared_job(baseline,current,spec.policy,control=initial_control,
        own_unit=spec.unit,guardian_pid=guardian.pid,now=current.observed_monotonic)
    require(admission.admitted is True and guard.canonical(asdict(admission))==guard.canonical(receipt.get('admission')))
    snapshot=guard.ResourceSnapshot(**{**audit['snapshot'],'gpus':tuple(guard.GpuState(**r) for r in audit['snapshot'].get('gpus',())),
        'gpu_processes':tuple(guard.GpuProcess(**r) for r in audit['snapshot'].get('gpu_processes',()))})
    require(snapshot.gpu_telemetry_complete is True and audit.get('proc_scan_complete') is True
        and audit.get('owned_cwd_processes')==[] and audit.get('source_pins_unchanged') is True and audit.get('cgroup_members')==[]
        and type(audit.get('observed_monotonic')) in (int,float) and -.1<=audit['observed_monotonic']-snapshot.observed_monotonic<=2)
    cleanup=guard.finalize_cleanup(receipt,unit_inactive=audit.get('unit_inactive'),cgroup_members=audit['cgroup_members'],
        gpu_processes=snapshot.gpu_processes,guardian_identity_absent=audit.get('guardian_identity_absent'),gpu_telemetry_complete=True)
    require(cleanup['cleanup_verified'] is True and report.get('cleanup_verified') is True)
    require(report.get('external_quiescence_verified') is True
        and verify_external_quiescence(report.get('independent_quiescence',[]),receipt,guard=guard))
    artifacts=report.get('artifacts') or {};require(artifacts.get('artifact_errors')==[]);rows=artifacts.get('artifacts') or {}
    def artifact(name,limit):
        row=rows.get(name) or {};raw=base64.b64decode(row.get('raw_base64',''),validate=True)
        require(type(row.get('bytes')) is int and 0<len(raw)<=limit and len(raw)==row['bytes']
            and hashlib.sha256(raw).hexdigest()==row.get('sha256') and json.loads(raw)==row.get('value'))
        return row['value']
    require(artifact('guard-receipt.json',131072)==receipt)
    result=artifact('protocol-result.json',16384);marker=artifact('worker-exit-window.json',4096)
    window=artifact('worker-exit-window-observation.json',4096)
    require(result.get('state')=='known_main_worker_exits_after_guard_snapshot'
        and result.get('fixture_protocol')=='owner_popen_exit_window_v1' and result.get('intended_exit_code')==23
        and result.get('worker_pid')==worker.pid and result.get('worker_ppid')==guardian.pid
        and result.get('guard_snapshot_acknowledged') is True and result.get('signals_sent') is False
        and result.get('training_qualification_allowed') is False and rows.get('protocol-failure.json') is None)
    require(marker.get('worker_key')==list(worker.key) and marker.get('guardian_key')==list(guardian.key)
        and marker.get('authenticated_cgroup_contains_worker') is True and marker.get('job_id')==job
        and window.get('job_id')==job and window.get('owner_popen_not_polled_at_window') is True
        and window.get('observation',{}).get('observed_key')==list(worker.key) and window['observation'].get('proc_state')=='Z')
    return {'state':'owned_main_popen_reap_repair_live_verified','job_id':job,'guardian_sha256':GUARD_SHA,
        'worker_sha256':WORKER_SHA,'parent_sha256':expected_parent_sha256,'known_main_worker_zombie_reaped_before_retirement':True,'production_guard_sha256':PRODUCTION_GUARD_SHA,
        'candidate_accepted_as_retired':False,'owner_cleanup_reaped_worker':True,'cleanup_verified':report.get('cleanup_verified'),
        'external_quiescence_verified':True,
        'training_qualification_allowed':False,'original_inspection_failure_cause_proven':False}


def artifact_source(cuda):
    return cuda.COMMON+r'''
import base64
folder=pathlib.Path(c['cwd']);directory(folder)
names=('guard-receipt.json','guardian-diagnostic-phase.json','protocol-phase.json','protocol-result.json','protocol-failure.json','worker-exit-window.json','worker-exit-window-observation.json')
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
    signature=hashlib.sha256(json.dumps({'guardian':GUARD_SHA,'worker':WORKER_SHA,'prior':PRIOR_SHA,'prior_tiny':PRIOR_QUIESCENCE_SHA},sort_keys=True).encode()).hexdigest()
    claims=QA/'claims';claims.mkdir(exist_ok=True);claim=claims/(signature+'.json')
    job=str(uuid4())
    with claim.open('x',encoding='utf-8') as stream:json.dump({'job_id':job,'signature':signature,'state':'reserved_never_reset'},stream)
    folder=QA/job;folder.mkdir();path=QA/(job+'.json')
    pins={str(p):sha(p) for p in(Path(__file__),CUDA,GUARD,PRODUCTION_GUARD,WORKER,PRIOR,PRIOR_QUIESCENCE)}
    for index,p in enumerate((Path(__file__),GUARD,PRODUCTION_GUARD,WORKER)):
        with (folder/('%02d-%s'%(index,p.name))).open('xb') as stream:stream.write(p.read_bytes())
    report={'schema_version':1,'job_id':job,'purpose':'owned_main_popen_reap_repair_validation_v1',
        'started_at':time.time(),'state':'diagnostic_not_launched','source_pins':pins,'original_inspection_failure_sha256':PRIOR_SHA,
        'source_profile':{'parent_sha256':sha(__file__),'guardian_sha256':GUARD_SHA,'worker_sha256':WORKER_SHA,
            'cuda_utility_sha256':CUDA_SHA,'original_inspection_failure_sha256':PRIOR_SHA,'independent_quiescence_sha256':PRIOR_QUIESCENCE_SHA,
        'production_guard_sha256':PRODUCTION_GUARD_SHA},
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
        upload('lab_owned_worker_reap_fixture_guard.py',GUARD.read_bytes());upload('lab-worker-reap-fixture.py',WORKER.read_bytes())
        upload('lab_owned_worker_reap_guard.py',PRODUCTION_GUARD.read_bytes())
        spec=guard.JobSpec(job_id=job,approved_root=cuda.ROOT,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_owned_worker_reap_fixture_guard.py',
            guardian_sha256=GUARD_SHA,command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
                entrypoint=cwd+'/lab-worker-reap-fixture.py',entrypoint_sha256=WORKER_SHA,
                arguments=('--execute','--source-sha256',WORKER_SHA),
            readonly_file_pins=((cwd+'/lab_owned_worker_reap_guard.py',PRODUCTION_GUARD_SHA),),
                review_ref='fixed-known-main-worker-exit-window-diagnostic-no-runtime-or-model'),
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
                        report['post_artifact_fresh_audit_verified']=True
                    receipt=(report.get('post_exit_audit') or {}).get('receipt') or {}
                    constants['recorded_keys']=receipt.get('owned_identity_keys',[])
                    observations=[];report['independent_quiescence']=observations
                    for index in range(2):
                        if index:time.sleep(.3)
                        actual=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=10,limit=2*1024**2)
                        recorded=cuda.remote_json(client,cuda.COMMON+KEY_AUDIT,constants,timeout=10,limit=16384)
                        observations.append({'actual_audit':actual,'recorded_identity_observation':recorded})
                        cuda.save_report(path,report)
                    report['external_quiescence_verified']=verify_external_quiescence(observations,receipt,guard=guard)
                except Exception as error:report['audit_error_type']=type(error).__name__
            try:client.close();report['ssh_closed']=True
            except Exception:report['ssh_closed']=False
        report['local_sources_unchanged']=all(sha(p)==expected for p,expected in pins.items())
        receipt=(report.get('post_exit_audit') or {}).get('receipt') or {}
        report.update(ended_at=time.time(),state='tiny_diagnostic_observed' if report.get('external_quiescence_verified') is True
            and report['ssh_closed'] is True and report['local_sources_unchanged'] else 'tiny_diagnostic_unverified')
        report['guardian_diagnostic_failure']=receipt.get('diagnostic_failure')
        report['protocol_cause_proven_for_prior_attempt']=False
        report['elapsed_wall_seconds']=report['ended_at']-report['started_at'];cuda.save_report(path,report)
    if report['state']=='tiny_diagnostic_observed':
        try:
            report['exit_window_validation']=validate_success(report,guard=guard,expected_parent_sha256=sha(__file__))
            report['state']='owned_main_popen_reap_repair_validated';cuda.save_report(path,report)
            pointer={**report,'original_report_sha256':sha(path),'original_report_path':str(path)}
            with (QA/'success.json').open('x',encoding='utf-8') as stream:json.dump(pointer,stream,ensure_ascii=False,sort_keys=True,indent=2)
        except (ValueError,KeyError,TypeError) as error:
            report['exit_window_validation_error_type']=type(error).__name__;cuda.save_report(path,report)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_context_created':False}));return 0
    logging.disable(logging.CRITICAL)
    try:
        cuda,guard=dependencies();value=execute(cuda,guard)
        print(json.dumps({k:value.get(k) for k in('state','job_id','cleanup_verified','guardian_diagnostic_failure',
            'diagnostic_only','training_qualification_allowed','protocol_cause_proven_for_prior_attempt','ssh_closed')}))
        return 0 if value['state']=='owned_main_popen_reap_repair_validated' else 2
    except Exception as error:
        print(json.dumps({'state':'diagnostic_admission_not_ready','error_type':type(error).__name__,'training_qualification_allowed':False}));return 2


if __name__=='__main__':raise SystemExit(main())
