"""Fixed CPU checkpoint migration parent; default inert, same original run.

New actual inspection and actual new-worker fit are required before credentials
or SSH. The original ledger OS lock is held but the ledger itself is not edited.
"""
import argparse
import base64
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import shlex
import signal
import sys
import time
import traceback
from uuid import UUID,uuid4

PROJECT=Path(__file__).resolve().parent.parent
CONTRACT=PROJECT/'mnc_harness/dfine_checkpoint_migration.py'
HELPER=PROJECT/'tools/migrate-dfine-training-checkpoint.py'
CONTRACT_SHA='dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de'
HELPER_SHA='255b7569218f9b7b5f58443d445152fa178e25fb76f5d8b72941c62a09aab0c8'
FIT_PARENT=PROJECT/'tools/run-lab-dfine-fit-v5.py'
FIT_PARENT_SHA='73a72b092a3c8114c800bb9f92646b2c7a4c6259894a2db8e407102a594a4260'
INSPECTION_PARENT=PROJECT/'tools/run-lab-dfine-checkpoint-inspection-v3.py'
INSPECTION_PARENT_SHA='8a8d088fe0d17626fa2437f80bb18ac2579a9f76dc83e97ff473aa9579e24fe0'
ARCHIVED_TRAIN=PROJECT/'tools/run-lab-dfine-train-v3.py'
ARCHIVED_TRAIN_SHA='64944abc05337424102f0ecd095600f9d9f6a066e29ad208a89b3e98892e5abf'
QA=PROJECT/'qa-output/dfine-checkpoint-migration'
INSPECTION_QA=PROJECT/'qa-output/dfine-checkpoint-inspection-v3'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bounded_failure(error):
    frames=[row for row in traceback.extract_tb(error.__traceback__) if Path(row.filename).name==Path(__file__).name]
    row=frames[-1] if frames else None;code=str(error)
    import re
    return {'error_type':type(error).__name__[:64],
        'error_code':code if isinstance(error,ValueError) and re.fullmatch('checkpoint_migration_[a-z0-9_]{1,100}',code) else None,
        'source_function':None if row is None else row.name[:80],'source_line':None if row is None else row.lineno,
        'raw_message_stored':False}


def module(path,expected,name):
    raw=Path(path).read_bytes()
    if expected is None or hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('checkpoint_migration_parent_source_not_frozen')
    from types import ModuleType
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def tools():
    if HELPER_SHA is None or sha(HELPER)!=HELPER_SHA:raise ValueError('checkpoint_migration_helper_not_frozen')
    contract=module(CONTRACT,CONTRACT_SHA,'_fixed_checkpoint_migration_contract_parent')
    inspector=module(INSPECTION_PARENT,INSPECTION_PARENT_SHA,'_fixed_checkpoint_migration_inspection_parent')
    dev,inspection,cuda,deps,guardian,tiny=inspector.tools()
    fit=module(FIT_PARENT,FIT_PARENT_SHA,'_fixed_checkpoint_migration_fresh_fit_parent')
    if FIT_PARENT_SHA!=contract.FIT_PARENT_SHA or fit.CURRENT_GUARD_SHA!=contract.FIT_GUARD_SHA:
        raise ValueError('checkpoint_migration_fresh_fit_profile_not_registered')
    archived=module(ARCHIVED_TRAIN,ARCHIVED_TRAIN_SHA,'_fixed_checkpoint_migration_original_ledger_lock')
    return contract,inspector,dev,inspection,cuda,deps,guardian,tiny,fit,archived


def original_success(dev,contract,folder):
    pointer=dev.read(folder/'success.json');job=pointer.get('job_id')
    if type(job) is not str or str(UUID(job))!=job:raise ValueError('checkpoint_migration_success_uuid_invalid')
    original_sha=pointer.get('original_report_sha256')
    if type(original_sha) is not str or not contract.SHA.fullmatch(original_sha):
        raise ValueError('checkpoint_migration_original_success_raw_sha_required')
    path=folder/(job+'.json');raw=dev.local_bytes(path,4*1024**2,original_sha)
    value=contract.parse(raw)
    if (pointer.get('original_report_path')!=str(path)
            or {k:v for k,v in pointer.items() if k not in ('original_report_path','original_report_sha256')}!=value):
        raise ValueError('checkpoint_migration_original_success_raw_required')
    return value,raw,path


def evidence(namespace):
    contract,inspector,dev,inspection,cuda,deps,guardian,tiny,fit,archived=namespace
    report,raw,path=original_success(dev,contract,INSPECTION_QA)
    historical,historical_tiny=inspector.historical_tools(inspection)
    plan=contract.plan_from_inspection(report,inspection_validator=inspection.validate_cpu_report,guard=guardian,
        retirement_validator=tiny.validate_success,historical_guard=historical,historical_retirement_validator=historical_tiny.validate_success,
        inspection_report_raw=raw)
    inspected=inspector.validate_success(report,inspection,cuda,guardian,tiny)
    fit_report,fit_raw,fit_path=original_success(dev,contract,fit.QA)
    spec=fit.reconstruct_spec(fit_report['spec']);audit=fit_report.get('post_exit_audit') or {};binding=fit_report.get('expected_binding')
    # These are the actual reviewed validators, not copied booleans from a pointer.
    if (fit_report.get('state')!='fit_probe_and_cleanup_verified' or fit_report.get('cleanup_verified') is not True
            or fit_report.get('exit_code')!=0 or type(fit_report.get('exit_code')) is not int
            or fit_report.get('model_loaded') is not True or fit_report.get('gpu_used') is not True
            or binding!=plan['new_binding'] or asdict(spec.command.runtime_registration)!=plan['runtime_registration']
            or not fit.fit_result_verified(audit,spec,binding) or not fit.numeric_result_verified(audit,binding)
            or fit_report.get('source_pins',{}).get(str(FIT_PARENT))!=FIT_PARENT_SHA
            or spec.command.entrypoint!=contract.WORKER_PATH or spec.command.entrypoint_sha256!=contract.WORKER_SHA):
        raise ValueError('checkpoint_migration_actual_new_worker_fit_required')
    previous=inspector.evidence(dev,inspection,cuda,guardian,tiny)
    original=contract.parse(previous['original_raw']);identity=contract.fingerprint({'binding':plan['old_binding'],
        'runtime_registration':plan['runtime_registration']})
    ledger_path=archived.QA/'runs'/identity/'run.json'
    ledger_raw=dev.local_bytes(ledger_path,4*1024**2)
    ledger=contract.parse(ledger_raw)
    if (ledger.get('training_run_id')!=contract.RUN or ledger.get('state')!='blocked'
            or ledger.get('active_job_id') not in (None,contract.ORIGINAL_JOB) or len(ledger.get('attempts',[]))!=1
            or ledger['attempts'][0].get('report_sha256')!=contract.ORIGINAL_REPORT_SHA
            or ledger['attempts'][0].get('elapsed_wall_seconds')!=original['elapsed_wall_seconds']):
        raise ValueError('checkpoint_migration_original_same_run_blocked_ledger_required')
    return {'plan':plan,'inspection_report':report,'inspection_raw':raw,'inspection_path':path,'inspected':inspected,
        'fit_report':fit_report,'fit_raw':fit_raw,'fit_path':fit_path,'fit_spec':spec,'previous':previous,
        'identity':identity,'ledger_path':ledger_path,'ledger_raw':ledger_raw,'ledger':ledger}


def approval(job,context,contract):
    fit=context['fit_report'];audit=fit['post_exit_audit']
    value={'schema_version':1,'purpose':'trusted_parent_after_actual_new_worker_fit_and_cpu_inspection_v1',
        'approved_by':'reviewed_fixed_migration_parent','job_id':job,'training_run_id':contract.RUN,
        'plan_sha256':contract.fingerprint(context['plan']),'binding':context['plan']['new_binding'],
        'runtime_registration':context['plan']['runtime_registration'],'fit_parent_sha256':FIT_PARENT_SHA,
        'fit_guard_sha256':contract.FIT_GUARD_SHA,'fit_parent_report_sha256':contract.digest(context['fit_raw']),
        'fit_job_id':fit['job_id'],'fit_receipt_sha256':audit['fit_receipt']['sha256'],
        'fit_numeric_sha256':audit['numeric_diagnostics']['sha256'],'fit_sidecar_sha256':audit['checkpoint_receipt']['sha256'],
        'fit_validators_run':['fit_result_verified','numeric_result_verified'],'training_resume_authorized':False}
    contract.validate_parent_approval(value,context['plan'],job);return value


def post_audit(client,spec,cuda,record_basic=None):
    constants=cuda.audit_constants(spec)
    basic=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2)
    if record_basic is not None:record_basic(basic)
    try:
        metadata=cuda.remote_json(client,cuda.COMMON+r'''
import base64
folder=pathlib.Path(c['cwd']);directory(folder);errors={};rows={}
for key,name in [('migration_helper_phase','migration-helper-phase.json'),('migration_helper_failure','migration-helper-failure.json')]:
    try:
        p=folder/name
        if p.exists():
            raw=content(p,4096);rows[key]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'value':json.loads(raw)}
        else:rows[key]=None
    except(OSError,ValueError) as error:rows[key]=None;errors[key]=type(error).__name__
raw=result=None
try:
    p=folder/'checkpoint-migration-receipt.json'
    if p.exists():raw=content(p,1024*1024);json.loads(raw)
except(OSError,ValueError) as error:raw=None;errors['receipt']=type(error).__name__
try:
    p=folder/'checkpoint-migration-result.json'
    if p.exists():result=json.loads(content(p,1024*1024))
except(OSError,ValueError) as error:errors['result']=type(error).__name__
print(json.dumps({'checkpoint_migration_result':result,'checkpoint_migration_receipt':None if raw is None else json.loads(raw),
 'checkpoint_migration_receipt_sha256':None if raw is None else hashlib.sha256(raw).hexdigest(),
 'checkpoint_migration_receipt_raw_base64':None if raw is None else base64.b64encode(raw).decode(),
 'migration_metadata_errors':errors,**rows}))
''',constants,timeout=20,limit=3*1024**2)
    except Exception as error:metadata={'migration_metadata_readback_error_type':type(error).__name__}
    try:
        fresh=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2)
        fresh['post_metadata_fresh_audit_verified']=True
    except Exception as error:fresh={**basic,'post_metadata_fresh_audit_verified':False,'post_metadata_audit_error_type':type(error).__name__}
    return {**fresh,**metadata,'basic_post_exit_audit':basic}


def validate_success(report,namespace):
    contract,inspector,dev,inspection,cuda,deps,guardian,tiny,fit,archived=namespace
    historical,historical_tiny=inspector.historical_tools(inspection)
    return contract.validate_cpu_report(report,guard=guardian,fit_guard=fit.get_guard(),inspection_validator=inspection.validate_cpu_report,
        retirement_validator=tiny.validate_success,historical_guard=historical,historical_retirement_validator=historical_tiny.validate_success,
        expected_helper_sha256=HELPER_SHA,expected_contract_sha256=CONTRACT_SHA,expected_parent_sha256=sha(__file__))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','gpu_context_created':False,'original_files_modified':False}));return 0
    try:namespace=tools();context=evidence(namespace)
    except Exception as error:
        print(json.dumps({'state':'checkpoint_migration_admission_not_ready','error_type':type(error).__name__,'execution_attempted':False}));return 2
    archived=namespace[-1]
    with archived.RunLedger(context['identity']) as lock:
        if lock.value!=context['ledger']:raise ValueError('checkpoint_migration_existing_ledger_changed_before_lock')
        return execute(namespace,context)


def execute(namespace,context):
    contract,inspector,dev,inspection,cuda,deps,guardian,tiny,fit,archived=namespace
    QA.mkdir(parents=True,exist_ok=True);success=QA/'success.json'
    if success.exists():
        old,raw,path=original_success(dev,contract,QA);validate_success(old,namespace)
        print(json.dumps({'state':'verified_existing_migration_reused','job_id':old['job_id'],'executed':False}));return 0
    signature=contract.fingerprint({'parent':sha(__file__),'helper':HELPER_SHA,'plan':context['plan']})
    claims=QA/'claims';claims.mkdir(exist_ok=True);claim=claims/(signature+'.json')
    job=str(uuid4());cwd=contract.ROOT+'/'+job;path=QA/(job+'.json')
    approved=approval(job,context,contract)
    contract.validate_fit_approval_bytes(context['fit_raw'],approved,context['plan'],fit_guard=fit.get_guard())
    with claim.open('x',encoding='utf-8') as stream:stream.write(json.dumps({'job_id':job,'state':'reserved_never_reset','signature':signature}))
    report={'schema_version':1,'job_id':job,'training_run_id':contract.RUN,'state':'migration_not_launched',
        'started_at':time.time(),'execution_attempted':False,'cleanup_verified':None,'parent_dependencies':deps,
        'migration_plan':context['plan'],'migration_approval':approved,'original_training_report_sha256':contract.ORIGINAL_REPORT_SHA,
        'inspection_parent_report_raw_base64':base64.b64encode(context['inspection_raw']).decode(),
        'fresh_fit_parent_report_raw_base64':base64.b64encode(context['fit_raw']).decode(),
        'original_files_modified':False,'run_ledger_modified':False,'training_resume_authorized':False,
        'original_ledger_path':str(context['ledger_path']),'original_ledger_sha256':contract.digest(context['ledger_raw'])}
    documents={'checkpoint-migration-contract.py':CONTRACT.read_bytes(),'inspection-helper.py':inspector.HELPER.read_bytes(),
        'checkpoint-inspection-contract.py':inspector.CONTRACT.read_bytes(),
        'finalize-lab-runtime-permissions.py':(PROJECT/'tools/finalize-lab-runtime-permissions.py').read_bytes(),
        'live-guard-validator.py':inspector.TINY_VALIDATOR.read_bytes(),
        'historical-retirement-guard.py':inspector.HISTORICAL_GUARD.read_bytes(),
        'historical-retirement-validator.py':inspector.HISTORICAL_TINY.read_bytes(),
        'migration-plan.json':contract.canonical(context['plan']),'migration-approval.json':contract.canonical(approved),
        'inspection-parent-report.json':context['inspection_raw'],'fresh-fit-parent-report.json':context['fit_raw'],
        'original-training-report.json':context['previous']['original_raw'],'fresh-fit-guard.py':fit.CURRENT_GUARD.read_bytes()}
    sources=[Path(__file__),CONTRACT,HELPER,INSPECTION_PARENT,FIT_PARENT,ARCHIVED_TRAIN,inspector.GUARD_SOURCE,
        inspector.HELPER,inspector.CONTRACT,inspector.TINY_VALIDATOR,inspector.HISTORICAL_GUARD,inspector.HISTORICAL_TINY,
        context['inspection_path'],context['fit_path'],fit.CURRENT_GUARD,PROJECT/'tools/finalize-lab-runtime-permissions.py']
    report['source_pins']={str(p):sha(p) for p in sources};snapshot=QA/(job+'-source');snapshot.mkdir()
    for index,source in enumerate(sources):(snapshot/('%02d-%s'%(index,source.name))).write_bytes(dev.local_bytes(source,4*1024**2,report['source_pins'][str(source)]))
    cuda.save_report(path,report);client=sftp=channel=spec=None
    def stopped(signum,frame):raise InterruptedError('checkpoint_migration_parent_interrupted')
    handlers={n:signal.signal(n,stopped) for n in (signal.SIGINT,signal.SIGTERM)}
    try:
        client=cuda.connect()
        if cuda.remote_json(client,cuda.SETUP)!={'own_uid':1015,'root':contract.ROOT,'python_sha256':contract.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}:raise ValueError('checkpoint_migration_platform_changed')
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        def upload(name,raw):
            with sftp.file(cwd+'/'+name,'wx') as stream:stream.write(raw)
            sftp.chmod(cwd+'/'+name,0o600)
        guard_path=cwd+'/lab_owned_worker_reap_guard.py';upload('lab_owned_worker_reap_guard.py',inspector.GUARD_SOURCE.read_bytes())
        prior=context['previous'];constants={'guard_path':guard_path,'guard_sha256':contract.CPU_GUARD_SHA,'runtime':cuda.RUNTIME,
            'evidence':prior['preparation'],'finalizer':prior['finalizer'],'lock_sha256':cuda.LOCK_SHA,'input_sha256':cuda.INPUT_SHA,
            'installer_sha256':cuda.INSTALLER_SHA,'python_sha256':contract.PYTHON_SHA,
            'pins':[[guard_path,contract.CPU_GUARD_SHA],[cuda.PYTHON,cuda.PYTHON_SHA],*prior['preparation']['preparation_pins']]}
        preflight=cuda.remote_json(client,cuda.PREFLIGHT,constants)
        if asdict(cuda.registration_from_preflight(preflight,prior['preparation'],prior['finalizer']))!=context['plan']['runtime_registration']:
            raise ValueError('checkpoint_migration_actual_runtime_registration_changed')
        for name,raw in documents.items():upload(name,raw)
        upload('migrate-dfine-training-checkpoint.py',dev.local_bytes(HELPER,256*1024,HELPER_SHA))
        pins=tuple((cwd+'/'+name,contract.digest(raw)) for name,raw in documents.items())+contract.TRANSACTION_FILE_PINS
        spec=guardian.JobSpec(job_id=job,own_uid=1015,approved_root=contract.ROOT,cwd=cwd,guardian_path=guard_path,guardian_sha256=contract.CPU_GUARD_SHA,
            command=guardian.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
                entrypoint=cwd+'/migrate-dfine-training-checkpoint.py',entrypoint_sha256=HELPER_SHA,
                arguments=('--execute','--plan',cwd+'/migration-plan.json','--plan-sha256',contract.fingerprint(context['plan']),
                    '--approval-sha256',contract.fingerprint(approved),'--source-sha256',HELPER_SHA,'--contract-sha256',CONTRACT_SHA),
                readonly_file_pins=pins,review_ref='reviewed-fixed-cpu-state-equal-binding-migration-no-cuda'),
            policy=guardian.GuardPolicy(shared_authorized_ref='user:2026-10-16-sharing-performance-development',mode='cpu',
                max_runtime_seconds=900,lease_ttl_seconds=15,host_memory_reserve_bytes=32*1024**3))
        report.update(spec=asdict(spec),preflight=preflight);upload('spec.json',contract.canonical(asdict(spec)))
        report.update(execution_attempted=True,state='protected_cpu_checkpoint_migration_running');cuda.save_report(path,report)
        channel=client.get_transport().open_session(timeout=10)
        command=['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
            *guardian.systemd_launch_arguments(spec,cwd+'/spec.json')]
        if any(sha(local)!=expected for local,expected in report['source_pins'].items()):
            raise ValueError('checkpoint_migration_local_source_changed_before_launch')
        channel.exec_command(shlex.join(command));started=last=time.monotonic();channel.sendall(b'lease\n');discarded=0
        while not channel.exit_status_ready() and time.monotonic()-started<935:
            if time.monotonic()-last>=.5:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            if discarded>1024**2:raise ValueError('checkpoint_migration_guardian_output_limit')
            time.sleep(.05)
        report['exit_code']=channel.recv_exit_status() if channel.exit_status_ready() else None
    except BaseException as error:
        report['parent_failure']=bounded_failure(error);report['error_type']=type(error).__name__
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
                if client.get_transport() is None or not client.get_transport().is_active():client.close();client=cuda.connect()
                if spec is not None:
                    def basic(value):
                        report['basic_post_exit_audit']=value;report.update(cuda.evaluate_cleanup(value,spec));cuda.save_report(path,report)
                    deadline=time.monotonic()+25
                    while time.monotonic()<deadline:
                        audit=post_audit(client,spec,cuda,record_basic=basic)
                        if audit.get('unit_inactive') is True:break
                        time.sleep(.5)
                    report['post_exit_audit']=audit;report.update(cuda.evaluate_cleanup(audit,spec))
                else:
                    constants=cuda.no_launch_constants(job,context['previous']['finalizer_report'])
                    audit=cuda.remote_json(client,cuda.NO_LAUNCH_AUDIT,constants);report['no_launch_audit']=audit
                    report.update(cuda.evaluate_no_launch(audit,job,execution_attempted=False))
            except BaseException as error:
                report['audit_error_type']=type(error).__name__
                if report.get('basic_post_exit_audit') is None:report['cleanup_verified']=None
            finally:
                try:client.close();report['ssh_connection_closed']=True
                except Exception:report['ssh_connection_closed']=False
        for n,handler in handlers.items():signal.signal(n,handler)
    report.update(ended_at=time.time());report['elapsed_wall_seconds']=report['ended_at']-report['started_at']
    report['state']='protected_cpu_checkpoint_migration_and_cleanup_verified'
    try:
        if context['ledger_path'].read_bytes()!=context['ledger_raw']:raise ValueError('checkpoint_migration_original_ledger_changed')
        validate_success(report,namespace)
    except Exception as error:
        report['qualification_failure']=bounded_failure(error)
        report['state']='protected_cpu_checkpoint_migration_failed_or_unverified'
    cuda.save_report(path,report)
    if report['state']=='protected_cpu_checkpoint_migration_and_cleanup_verified':
        with success.open('xb') as stream:stream.write(contract.canonical({**report,'original_report_sha256':sha(path),'original_report_path':str(path)}))
    print(json.dumps({k:report.get(k) for k in ('state','job_id','exit_code','cleanup_verified','elapsed_wall_seconds','audit_error_type')}))
    return 0 if report['state']=='protected_cpu_checkpoint_migration_and_cleanup_verified' else 2


if __name__=='__main__':raise SystemExit(main())
