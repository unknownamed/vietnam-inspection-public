"""Fixed retired-child guarded CPU checkpoint inspection; default inert, no resume."""
import argparse
import base64
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import shlex
import signal
import sys
import time
import traceback
from types import ModuleType
from uuid import uuid4

PROJECT=Path(__file__).resolve().parent.parent
DEV_PARENT=PROJECT/'tools/run-lab-dfine-dev.py'
DEV_PARENT_SHA='2c53687b055b7131d2e19515122e6415735074fdba31a5491ca2cbbeb2615b2c'
HELPER=PROJECT/'tools/inspect-dfine-training-checkpoint-v3.py'
CONTRACT=PROJECT/'mnc_harness/dfine_checkpoint_inspection_v3.py'
HELPER_SHA='ce24df21eb16904ef9655533837093c88d2d1c9e922fa18d3cc0eac2906f62d7'
CONTRACT_SHA='67fae3febe84b48bf09f18cfc11c4c7fc2cf7a5d489fff81e77b7dd85d94fd47'
GUARD_SOURCE=PROJECT/'mnc_harness/lab_owned_worker_reap_guard.py'
HISTORICAL_GUARD=PROJECT/'mnc_harness/lab_retired_child_guard.py'
HISTORICAL_TINY=PROJECT/'tools/run-lab-cgroup-exit-race-v2.py'
HISTORICAL_PROOF=PROJECT/'qa-output/lab-cgroup-exit-race-v2/00000000-0000-4000-8000-e5fb4bd60f8b.json'
TINY_VALIDATOR=PROJECT/'tools/run-lab-worker-reap-validation.py'
RETIREMENT_QA=PROJECT/'qa-output/lab-worker-reap-validation'
FAILED_CPU=PROJECT/'qa-output/dfine-training-recovery/00000000-0000-4000-8000-b7f35452c18b.json'
FAILED_TINY=PROJECT/'qa-output/lab-cgroup-exit-race/00000000-0000-4000-8000-a4e4909d12b9.json'
QA=PROJECT/'qa-output/dfine-checkpoint-inspection-v3'
PRELAUNCH_FAILURE=PROJECT/'qa-output/dfine-checkpoint-inspection-v2/00000000-0000-4000-8000-e50293ac0c17.json'
PREVIOUS_INSPECTION=PROJECT/'qa-output/dfine-checkpoint-inspection/00000000-0000-4000-8000-6d081fcb6e20.json'
PREVIOUS_QUIESCENCE=PROJECT/'qa-output/lab-cleanup/00000000-0000-4000-8000-6d081fcb6e20-external-00000000-0000-4000-8000-3e7f510b6b4a.json'
REAP_DIAGNOSTIC=PROJECT/'qa-output/lab-worker-reap-diagnostic/00000000-0000-4000-8000-70b8cba054cd.json'
PROBE=PROJECT/'qa-output/dfine-checkpoint-journal/00000000-0000-4000-8000-6cd6b5c58f2b.json'
FAILED_CPU2=PROJECT/'qa-output/dfine-training-recovery-v2/00000000-0000-4000-8000-724b3dbd997a.json'
INSPECTION_PLAN=PROJECT/'runtime/dfine-development/checkpoint-inspection-dd7713-v3/inspection-plan.json'
ORIGINAL=PROJECT/'qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-5b95028fe82a.json'
METADATA=PROJECT/'qa-output/dfine-training-metadata-audit/00000000-0000-4000-8000-5b95028fe82a/00000000-0000-4000-8000-c4c49c5e31f5/audit.json'
PLAN=PROJECT/'runtime/dfine-development/recovery-dd7713/recovery-plan.json'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def module(path,expected,name):
    raw=Path(path).read_bytes()
    if expected is None or hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('training_recovery_parent_source_not_frozen')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value;exec(compile(raw,str(path),'exec'),value.__dict__)
    return value


def historical_tools(contract):
    return (module(HISTORICAL_GUARD,contract.HISTORICAL_GUARD_SHA,'_inspection_v2_historical_guard'),
        module(HISTORICAL_TINY,contract.TINY_PARENT_SHA,'_inspection_v2_historical_validator'))


def tools():
    if HELPER_SHA is None or sha(HELPER)!=HELPER_SHA:raise ValueError('training_inspection_helper_not_frozen')
    dev=module(DEV_PARENT,DEV_PARENT_SHA,'_recovery_frozen_non_ml_parent_utility');dependencies=dev.dependency_preflight()
    contract=module(CONTRACT,CONTRACT_SHA,'_recovery_fixed_contract_parent');cuda=dev.cuda_module()
    guardian=module(GUARD_SOURCE,contract.CPU_GUARD_SHA,'_recovery_v2_retired_guard')
    tiny=module(TINY_VALIDATOR,contract.LIVE_PARENT_SHA,'_inspection_v2_live_validator')
    return dev,contract,cuda,dependencies,guardian,tiny


def evidence(dev,contract,cuda,guardian,tiny):
    original=dev.local_bytes(ORIGINAL,4*1024**2,contract.ORIGINAL_SHA);audit=dev.local_bytes(METADATA,4*1024**2,contract.AUDIT_SHA)
    plan=contract.fixed_plan(original,audit);contract.validate_plan(plan)
    if dev.local_bytes(PLAN,256*1024,contract.FIXED_PLAN_SHA)!=contract.canonical(plan):raise ValueError('training_recovery_parent_plan_changed')
    old=contract.parse(original);identity=contract.fingerprint({'binding':old['expected_binding'],
        'runtime_registration':old['spec']['command']['runtime_registration']})
    ledger=PROJECT/'qa-output/dfine-lab-training-v3/runs'/identity/'run.json'
    ledger_raw=dev.local_bytes(ledger,4*1024**2)
    value=contract.parse(ledger_raw)
    if (value.get('training_run_id')!=contract.RUN or value.get('active_job_id') not in (None,contract.JOB) or value.get('state')!='blocked'
            or len(value.get('attempts',[]))!=1 or value['attempts'][0].get('job_id')!=contract.JOB
            or value['attempts'][0].get('ended_at')!=old.get('ended_at') or value['attempts'][0].get('state')!='not_verified'
            or value['attempts'][0].get('elapsed_wall_seconds')!=old['elapsed_wall_seconds']
            or value['attempts'][0].get('report_sha256')!=contract.ORIGINAL_SHA):raise ValueError('training_recovery_original_blocked_ledger_required')
    preparation=cuda.installer_evidence(cuda.load_preparation_success(),cuda.read_json(PROJECT/'requirements/model-runtime-lab.lock.json'))
    finalizer_report=cuda.read_json(PROJECT/'qa-output/lab-guard/runtime-permissions-finalization.json');finalizer=cuda.finalizer_evidence(finalizer_report)
    if finalizer['registration']!=plan['runtime_registration']:raise ValueError('training_recovery_original_registration_changed')
    pointer=dev.read(RETIREMENT_QA/'success.json');job=pointer.get('job_id')
    from uuid import UUID
    if type(job) is not str or str(UUID(job))!=job:raise ValueError('training_recovery_v2_retirement_uuid_invalid')
    proof_path=RETIREMENT_QA/(job+'.json')
    proof_raw=dev.local_bytes(proof_path,1024**2,contract.LIVE_PROOF_SHA);proof=contract.parse(proof_raw)
    if (pointer.get('original_report_sha256')!=contract.LIVE_PROOF_SHA or pointer.get('original_report_path')!=str(proof_path)
            or {k:v for k,v in pointer.items() if k not in ('original_report_sha256','original_report_path')}!=proof):
        raise ValueError('training_recovery_v2_original_retirement_report_required')
    failed_cpu_raw=dev.local_bytes(FAILED_CPU,4*1024**2,contract.FAILED_CPU_SHA)
    failed_tiny_raw=dev.local_bytes(FAILED_TINY,1024**2,contract.FAILED_TINY_SHA)
    inspection_plan=contract.validate_inspection_inputs(dev.local_bytes(PROBE,4*1024**2,contract.PROBE_SHA),dev.local_bytes(FAILED_CPU2,4*1024**2,contract.FAILED_CPU2_SHA))
    if dev.local_bytes(INSPECTION_PLAN,65536,contract.fingerprint(inspection_plan))!=contract.canonical(inspection_plan):raise ValueError('checkpoint_inspection_local_plan_changed')
    historical_guard,historical_tiny=historical_tools(contract)
    historical_raw=dev.local_bytes(HISTORICAL_PROOF,1024**2,contract.RETIREMENT_PROOF_SHA)
    history=contract.history_from_raw(failed_cpu_raw,failed_tiny_raw,historical_raw,guard=historical_guard,retirement_validator=historical_tiny.validate_success)
    live=contract.validate_live_proof(proof_raw,guard=guardian,validator=tiny.validate_success)
    provenance=contract.validate_provenance(dev.local_bytes(PREVIOUS_INSPECTION,4*1024**2,contract.PRIOR_INSPECTION_SHA),
        dev.local_bytes(PREVIOUS_QUIESCENCE,4*1024**2,contract.EXTERNAL_QUIESCENCE_SHA),dev.local_bytes(REAP_DIAGNOSTIC,4*1024**2,contract.REAP_DIAGNOSTIC_SHA),
        dev.local_bytes(PRELAUNCH_FAILURE,4*1024**2,contract.PRELAUNCH_FAILURE_SHA),guard=guardian)
    return {'plan':plan,'original_raw':original,'audit_raw':audit,'ledger_path':ledger,'ledger_sha256':contract.digest(ledger_raw),
        'preparation':preparation,'finalizer':finalizer,'finalizer_report':finalizer_report,'retirement_path':proof_path,
        'retirement_raw':proof_raw,'recovery_history':history,'inspection_plan':inspection_plan,'live_guard_validation':live,'inspection_provenance':provenance}


def validate_resources(preflight,post,plan,guard):
    stop=plan['prior_stop_snapshot'];prior_keys={tuple(row) for row in plan['prior_receipt']['owned_identity_keys']}
    for name,raw in [('baseline',preflight['baseline']),('current',preflight['current']),('after',post['snapshot'])]:
        processes=tuple(guard.GpuProcess(**r) for r in raw['gpu_processes']);states=tuple(guard.GpuState(**r) for r in raw['gpus'])
        snapshot=guard.ResourceSnapshot(**{**raw,'gpu_processes':processes,'gpus':states})
        selected=[gpu for gpu in states if gpu.uuid==plan['prior_receipt']['gpu_uuid']]
        if (snapshot.gpu_telemetry_complete is not True or snapshot.boot_id!=stop['boot_id']
                or snapshot.observed_monotonic<stop['observed_monotonic']+60 or snapshot.memory_available_bytes<32*1024**3
                or not 0<=snapshot.memory_psi_full_avg10<=.5 or len(selected)!=1 or selected[0].free_mib<12000+1024+16384
                or selected[0].utilization_percent>10 or any((p.pid,p.uid,p.start_ticks) in prior_keys for p in processes)):
            raise ValueError('training_recovery_fresh_host_gpu_clearance_required')
    return {'cooldown_seconds_at_least':60,'same_boot_id':stop['boot_id'],'baseline':preflight['baseline'],
        'current':preflight['current'],'after':post['snapshot'],'prior_stop_observed_monotonic':stop['observed_monotonic']}


def post_audit(client,spec,cuda,record_basic=None):
    constants=cuda.audit_constants(spec)
    initial=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2)
    if record_basic is not None:record_basic(initial)
    try:
        data=cuda.remote_json(client,cuda.COMMON+r'''
folder=pathlib.Path(c['cwd']);directory(folder)
diagnostics={};errors={}
for key,name in (('inspection_helper_phase','inspection-helper-phase.json'),('inspection_helper_failure','inspection-helper-failure.json'),
                 ('retired_guard_diagnostic','guardian-diagnostic-phase.json'),('checkpoint_digest','checkpoint-digest.json'),('inspection_model_mismatch','inspection-mismatch.json')):
    try:
        path=folder/name
        if path.exists():
            item=content(path,4096);diagnostics[key]={'sha256':hashlib.sha256(item).hexdigest(),'bytes':len(item),'value':json.loads(item)}
        else:diagnostics[key]=None
    except(OSError,ValueError) as error:diagnostics[key]=None;errors[key]=type(error).__name__
raw=value=None
try:
    path=folder/'checkpoint-inspection-attestation.json';raw=content(path,1024*1024) if path.exists() else None
    if raw is not None:json.loads(raw)
except(OSError,ValueError) as error:raw=None;errors['receipt']=type(error).__name__
try:
    path=folder/'checkpoint-inspection-result.json';value=json.loads(content(path,1024*1024)) if path.exists() else None
except(OSError,ValueError) as error:value=None;errors['result']=type(error).__name__
import base64
print(json.dumps({'checkpoint_inspection_result':value,'checkpoint_inspection_receipt':json.loads(raw) if raw is not None else None,
 'checkpoint_inspection_receipt_sha256':hashlib.sha256(raw).hexdigest() if raw is not None else None,
 'checkpoint_inspection_receipt_raw_base64':base64.b64encode(raw).decode('ascii') if raw is not None else None,
 'inspection_metadata_errors':errors,**diagnostics}))
''',constants,timeout=20,limit=2*1024**2)
    except Exception as error:data={'inspection_metadata_readback_error_type':type(error).__name__}
    # Real typed NVML/proc/unit observations must follow all metadata readback.
    try:
        audit=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2)
        audit.update(post_metadata_fresh_audit_verified=True)
    except Exception as error:
        audit={**initial,'post_metadata_fresh_audit_verified':False,'post_metadata_audit_error_type':type(error).__name__}
    audit.update(data,basic_post_exit_audit=initial);return audit


def validate_success(report,contract,cuda,guardian,tiny):
    historical_guard,historical_tiny=historical_tools(contract)
    result=contract.validate_cpu_report(report,guard=guardian,expected_helper_sha256=HELPER_SHA,
        expected_contract_sha256=CONTRACT_SHA,expected_parent_sha256=sha(__file__),retirement_validator=tiny.validate_success,historical_guard=historical_guard,historical_retirement_validator=historical_tiny.validate_success)
    actual=validate_resources(report['preflight'],report['post_exit_audit'],report['recovery_plan'],cuda)
    if report.get('resource_clearance')!=actual:raise ValueError('training_recovery_recorded_clearance_changed')
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_context_created':False}));return 0
    try:dev,contract,cuda,dependencies,guardian,tiny=tools();context=evidence(dev,contract,cuda,guardian,tiny)
    except (ValueError,OSError,ImportError,KeyError,TypeError) as error:
        print(json.dumps({'state':'recovery_admission_not_ready','error_type':type(error).__name__,'executed':False}));return 2
    pointer=QA/'success.json'
    if pointer.exists():
        prior=dev.read(pointer);original=QA/(prior['job_id']+'.json')
        if sha(original)!=prior.get('original_report_sha256'):raise ValueError('training_recovery_prior_success_report_changed')
        validate_success(prior,contract,cuda,guardian,tiny)
        print(json.dumps({'state':'verified_existing_recovery_reused','job_id':prior['job_id'],'executed':False}));return 0
    # Any recorded unchanged failure or interrupted reservation is retained and
    # blocks repetition. Recovery never clears the training ledger or this claim.
    QA.mkdir(parents=True,exist_ok=True)
    claim=QA/'claims'/(contract.fingerprint({'parent':sha(__file__),'helper':HELPER_SHA,'plan':contract.FIXED_PLAN_SHA})+'.json')
    claim.parent.mkdir(exist_ok=True)
    if claim.exists():raise ValueError('training_recovery_recorded_attempt_requires_changed_reviewed_implementation')
    job=str(uuid4());cwd=contract.ROOT+'/'+job;path=QA/(job+'.json');client=sftp=channel=spec=None
    with claim.open('x',encoding='utf-8') as stream:stream.write(json.dumps({'job_id':job,'helper_sha256':HELPER_SHA,'parent_sha256':sha(__file__)}))
    report={'schema_version':1,'job_id':job,'state':'recovery_not_launched','execution_attempted':False,'cleanup_verified':None,
        'started_at':time.time(),'recovery_plan':context['plan'],'parent_dependencies':dependencies,
        'original_training_report_sha256':contract.ORIGINAL_SHA,'metadata_audit_sha256':contract.AUDIT_SHA,
        'original_run_ledger_sha256':context['ledger_sha256'],'original_training_state_preserved':'not_verified',
        'recovery_history':context['recovery_history'],'inspection_plan':context['inspection_plan'],'resume_authorized':False,'live_guard_validation':context['live_guard_validation'],
        'inspection_provenance':context['inspection_provenance'],
        'model_imported':False,'gpu_context_created':False,'original_report_modified':False,'run_ledger_modified':False}
    sources=[Path(__file__),HELPER,CONTRACT,GUARD_SOURCE,PROJECT/'tools/finalize-lab-runtime-permissions.py',PLAN,ORIGINAL,METADATA,
        FAILED_CPU,FAILED_TINY,TINY_VALIDATOR,context['retirement_path'],PROBE,FAILED_CPU2,INSPECTION_PLAN,HISTORICAL_GUARD,HISTORICAL_TINY,HISTORICAL_PROOF,
        PREVIOUS_INSPECTION,PREVIOUS_QUIESCENCE,REAP_DIAGNOSTIC,PRELAUNCH_FAILURE]
    report['source_pins']={str(p):sha(p) for p in sources};cuda.save_report(path,report)
    snapshot=QA/(job+'-source');snapshot.mkdir()
    report['local_source_snapshot_files']={}
    for index,source in enumerate(sources):
        destination=snapshot/('%02d-%s'%(index,source.name))
        destination.write_bytes(dev.local_bytes(source,4*1024**2,report['source_pins'][str(source)]))
        report['local_source_snapshot_files'][str(source)]=str(destination)
    def stopped(signum,frame):raise InterruptedError('training_recovery_parent_interrupted')
    handlers={n:signal.signal(n,stopped) for n in (signal.SIGINT,signal.SIGTERM)}
    try:
        client=cuda.connect();report['connected']=True
        if cuda.remote_json(client,cuda.SETUP)!={'own_uid':1015,'root':contract.ROOT,'python_sha256':contract.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}:raise ValueError('training_recovery_platform_changed')
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        def upload(name,raw):
            with sftp.file(cwd+'/'+name,'wx') as stream:stream.write(raw)
            sftp.chmod(cwd+'/'+name,0o600)
        guard_path=cwd+'/lab_retired_child_guard.py';upload('lab_retired_child_guard.py',dev.local_bytes(GUARD_SOURCE,256*1024,contract.CPU_GUARD_SHA))
        constants={'guard_path':guard_path,'guard_sha256':contract.CPU_GUARD_SHA,'runtime':cuda.RUNTIME,
            'evidence':context['preparation'],'finalizer':context['finalizer'],'lock_sha256':cuda.LOCK_SHA,'input_sha256':cuda.INPUT_SHA,
            'installer_sha256':cuda.INSTALLER_SHA,'python_sha256':contract.PYTHON_SHA,
            'pins':[[guard_path,contract.CPU_GUARD_SHA],[cuda.PYTHON,cuda.PYTHON_SHA],*context['preparation']['preparation_pins']]}
        preflight=cuda.remote_json(client,cuda.PREFLIGHT,constants)
        if asdict(cuda.registration_from_preflight(preflight,context['preparation'],context['finalizer']))!=context['plan']['runtime_registration']:
            raise ValueError('training_recovery_fresh_runtime_registration_changed')
        validate_resources(preflight,{'snapshot':preflight['current']},context['plan'],cuda)
        inputs=[(HELPER,'inspect-dfine-training-checkpoint-v3.py'),(CONTRACT,'checkpoint-inspection-contract-v3.py'),
            (PROJECT/'tools/finalize-lab-runtime-permissions.py','finalize-lab-runtime-permissions.py'),(PLAN,'recovery-plan.json'),
            (ORIGINAL,'original-report.json'),(METADATA,'metadata-audit.json'),(FAILED_CPU,'failed-cpu-original.json'),
            (FAILED_TINY,'tiny-original.json'),(HISTORICAL_TINY,'tiny-retirement-validator.py'),(HISTORICAL_PROOF,'retirement-proof.json'),
            (HISTORICAL_GUARD,'historical-retirement-guard.py'),(TINY_VALIDATOR,'live-guard-validator.py'),(context['retirement_path'],'live-guard-proof.json'),(PROBE,'checkpoint-journal-probe.json'),
            (FAILED_CPU2,'failed-cpu-v2.json'),(INSPECTION_PLAN,'inspection-plan.json'),
            (PREVIOUS_INSPECTION,'previous-inspection.json'),(PREVIOUS_QUIESCENCE,'previous-inspection-quiescence.json'),(REAP_DIAGNOSTIC,'worker-exit-diagnostic.json'),(PRELAUNCH_FAILURE,'previous-prelaunch-failure.json')]
        for local,name in inputs:upload(name,dev.local_bytes(local,4*1024**2,report['source_pins'][str(local)]))
        pins=tuple((cwd+'/'+name,sha(local)) for local,name in inputs)
        arguments=('--execute','--plan',cwd+'/recovery-plan.json','--plan-sha256',contract.FIXED_PLAN_SHA,
            '--source-sha256',HELPER_SHA,'--contract-sha256',CONTRACT_SHA,'--inspection-plan',cwd+'/inspection-plan.json',
            '--inspection-plan-sha256',contract.fingerprint(context['inspection_plan']))
        spec=guardian.JobSpec(job_id=job,own_uid=1015,approved_root=contract.ROOT,cwd=cwd,guardian_path=guard_path,
            guardian_sha256=contract.CPU_GUARD_SHA,command=guardian.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
                entrypoint=cwd+'/inspect-dfine-training-checkpoint-v3.py',entrypoint_sha256=HELPER_SHA,arguments=arguments,readonly_file_pins=pins,
                review_ref='reviewed-fixed-pressure-stop-runtime-and-checkpoint-recovery'),
            policy=guardian.GuardPolicy(shared_authorized_ref='user:2026-10-16-sharing-performance-development',mode='cpu',
                max_runtime_seconds=900,lease_ttl_seconds=15,host_memory_reserve_bytes=32*1024**3))
        report.update(spec=asdict(spec),preflight=preflight);upload('spec.json',contract.canonical(asdict(spec)))
        report.update(execution_attempted=True,state='protected_cpu_recovery_running');cuda.save_report(path,report)
        channel=client.get_transport().open_session(timeout=10)
        command=['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
            *guardian.systemd_launch_arguments(spec,cwd+'/spec.json')]
        channel.exec_command(shlex.join(command));start=last=time.monotonic();channel.sendall(b'lease\n');discarded=0
        while not channel.exit_status_ready() and time.monotonic()-start<935:
            if time.monotonic()-last>=.5:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            if discarded>1024**2:raise ValueError('training_recovery_guardian_output_limit')
            time.sleep(.05)
        report['exit_code']=channel.recv_exit_status() if channel.exit_status_ready() else None
    except BaseException as error:
        report['error_type']=type(error).__name__
        code=str(error) if isinstance(error,ValueError) else ''
        report['error_code']=code if re.fullmatch(r'(?:dfine|checkpoint_inspection|training_recovery)_[a-z0-9_]{1,100}',code) else None
        frames=[f for f in traceback.extract_tb(error.__traceback__) if Path(f.filename).name==Path(__file__).name]
        frame=frames[-1] if frames else None
        report['parent_error_location']=None if frame is None else {'function':frame.name[:80],'line':frame.lineno}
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
                if client.get_transport() is None or not client.get_transport().is_active():
                    client.close();client=cuda.connect()
                if spec is not None:
                    def record_basic(value):
                        report['basic_post_exit_audit']=value;report.update(cuda.evaluate_cleanup(value,spec));cuda.save_report(path,report)
                    deadline=time.monotonic()+25
                    while time.monotonic()<deadline:
                        audit=post_audit(client,spec,cuda,record_basic=record_basic)
                        if audit.get('unit_inactive') is True:break
                        time.sleep(.5)
                    report['post_exit_audit']=audit;report.update(cuda.evaluate_cleanup(audit,spec))
                    try:report['resource_clearance']=validate_resources(report['preflight'],audit,context['plan'],cuda)
                    except (ValueError,KeyError,TypeError) as error:report['resource_clearance_error_type']=type(error).__name__
                else:
                    constants=cuda.no_launch_constants(job,context['finalizer_report'])
                    audit=cuda.remote_json(client,cuda.NO_LAUNCH_AUDIT,constants);report['no_launch_audit']=audit
                    report.update(cuda.evaluate_no_launch(audit,job,execution_attempted=False))
            except BaseException as error:
                report['audit_error_type']=type(error).__name__
                if report.get('basic_post_exit_audit') is None:report['cleanup_verified']=None
            finally:
                try:client.close();report['ssh_connection_closed']=True
                except Exception as error:report.update(ssh_connection_closed=False,ssh_close_error_type=type(error).__name__)
        for n,handler in handlers.items():signal.signal(n,handler)
    report['ended_at']=time.time();report['elapsed_wall_seconds']=report['ended_at']-report['started_at']
    report['state']='protected_cpu_checkpoint_inspection_and_cleanup_verified'
    try:
        if sha(ORIGINAL)!=contract.ORIGINAL_SHA or sha(METADATA)!=contract.AUDIT_SHA or sha(context['ledger_path'])!=context['ledger_sha256']:
            raise ValueError('training_recovery_original_evidence_changed')
        validate_success(report,contract,cuda,guardian,tiny)
    except (ValueError,KeyError,TypeError,OSError):report['state']='protected_cpu_checkpoint_inspection_failed_or_unverified'
    cuda.save_report(path,report)
    if report['state']=='protected_cpu_checkpoint_inspection_and_cleanup_verified':
        raw=contract.canonical({**report,'original_report_sha256':sha(path),'original_report_path':str(path)})
        with pointer.open('xb') as stream:stream.write(raw)
    output={k:report.get(k) for k in ('state','job_id','exit_code','cleanup_verified','elapsed_wall_seconds','audit_error_type','error_code')}
    audit=report.get('post_exit_audit') or {}
    output['helper_phase']=(audit.get('inspection_helper_phase') or {}).get('value',{}).get('phase')
    failure=(audit.get('inspection_helper_failure') or {}).get('value') or {}
    output['helper_failure']={k:failure.get(k) for k in ('phase','exception_type','error_code','source_function','source_line')}
    output['checkpoint_digest']=(audit.get('checkpoint_digest') or {}).get('value')
    output['model_state_mismatch']=(audit.get('inspection_model_mismatch') or {}).get('value')
    output['guardian_diagnostic_failure']=(audit.get('receipt') or {}).get('diagnostic_failure')
    print(json.dumps(output))
    return 0 if report['state']=='protected_cpu_checkpoint_inspection_and_cleanup_verified' else 2


if __name__=='__main__':raise SystemExit(main())
