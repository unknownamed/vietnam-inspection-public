"""Fixed protected CPU generation recovery client; default inert, no model loading."""
import argparse
import base64
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import shlex
import signal
import sys
import time
from types import ModuleType
from uuid import UUID,uuid4

PROJECT=Path(__file__).resolve().parent.parent
QA=PROJECT/'qa-output/dfine-observability-generation'
TRAIN_QA=PROJECT/'qa-output/dfine-lab-training-v3'
CONTRACT=PROJECT/'mnc_harness/dfine_observability_recovery.py'
CONTRACT_SHA='db20721ec1b9885a33d307a9abcbf36f686744c55d93d8e073d1250256f03e51'
HELPER=PROJECT/'tools/verify-dfine-observability-generation.py'
HELPER_SHA='5e32f2b76cd7ce9c4c0107aad94580a53aef93c78b3376ef6e72a50e4375af81'
STAGE=PROJECT/'tools/run-lab-dfine-transaction-stage.py'
STAGE_SHA='a2f304ca23646c518208ffbd69a067f71c3c532355c9b80377cfb1033f035807'
GUARD=PROJECT/'mnc_harness/lab_owned_worker_reap_guard.py'
TRAIN_GUARD=PROJECT/'profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py'
TRAIN_PARENT=PROJECT/'tools/run-lab-dfine-train-v5.py'
INSPECTOR=PROJECT/'tools/inspect-dfine-training-checkpoint-v3.py'
PRIMITIVES=PROJECT/'tools/finalize-lab-runtime-permissions.py'
RESOURCE_GUARD_PATH='/tmp/mnc-harness-1015/00000000-0000-4000-8000-144b27842095/lab_retired_child_guard.py'


def digest(raw):return hashlib.sha256(raw).hexdigest()
def module(path,pin,name):
    raw=Path(path).read_bytes()
    if pin is None or digest(raw)!=pin:raise ValueError('dfine_yield_reviewed_source_not_registered')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value;exec(compile(raw,str(path),'exec'),value.__dict__);return value


def tools():
    if HELPER_SHA is None or digest(HELPER.read_bytes())!=HELPER_SHA:raise ValueError('dfine_yield_helper_not_registered')
    contract=module(CONTRACT,CONTRACT_SHA,'_yield_generation_contract')
    stage=module(STAGE,STAGE_SHA,'_yield_stage_utility');dev,cuda,guard,context=stage.tools()
    return contract,stage,dev,cuda,guard,context


def validate_success(report,registration,context=None):
    contract,stage,dev,cuda,guard,ctx=tools() if context is None else context
    return contract.validate_cpu_report(report,guard=guard,source_registration=registration,expected_helper_sha256=HELPER_SHA,
        expected_contract_sha256=CONTRACT_SHA,expected_parent_sha256=digest(Path(__file__).read_bytes()))


def post_audit(client,spec,cuda,record_basic):
    constants=cuda.audit_constants(spec);initial=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2);record_basic(initial)
    try:
        data=cuda.remote_json(client,cuda.COMMON+'''
import base64
folder=pathlib.Path(c['cwd']);directory(folder);errors={};out={}
for key,name,limit in [('observability_generation_result','observability-generation-result.json',1024*1024),
 ('observability_generation_receipt','observability-generation-receipt.json',1024*1024),
 ('generation_helper_phase','generation-helper-phase.json',4096),('generation_helper_failure','generation-helper-failure.json',4096)]:
    path=folder/name
    if not path.exists() and key=='generation_helper_failure':out[key]=None;continue
    try:
        raw=content(path,limit);value=json.loads(raw)
        out[key]=({'value':value,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)} if key=='generation_helper_phase' else value)
        if key=='observability_generation_receipt':out.update(observability_generation_receipt_raw_base64=base64.b64encode(raw).decode('ascii'),observability_generation_receipt_sha256=hashlib.sha256(raw).hexdigest())
    except(OSError,ValueError) as error:errors[key]=type(error).__name__;out[key]=None
out['generation_metadata_errors']=errors;print(json.dumps(out))
''',constants,timeout=20,limit=4*1024**2)
    except Exception as error:data={'generation_metadata_errors':{'outer':type(error).__name__}}
    try:audit=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2);audit['post_metadata_fresh_audit_verified']=True
    except Exception as error:audit={**initial,'post_metadata_fresh_audit_verified':False,'post_metadata_audit_error_type':type(error).__name__}
    return {**audit,**data,'basic_post_exit_audit':initial}


def poll_resources(original_raw,*,registration,recovery_sha256=None):
    """Fixed metadata-only observer used before CPU verification and before resume."""
    contract,stage,dev,cuda,guard,ctx=tools();registration=contract.source_registration(registration)
    if not isinstance(original_raw,bytes) or not 0<len(original_raw)<=4*1024**2:raise ValueError('dfine_yield_bounded_original_raw_required')
    prior=contract.parse(original_raw);contract.prior_report(prior,guard=guard,registration=registration)
    report={'schema_version':1,'purpose':'fixed_dfine_observability_resource_observation_v1','source_sha256':digest(Path(__file__).read_bytes()),
        'original_training_report_raw_base64':base64.b64encode(original_raw).decode(),'original_report_sha256':digest(original_raw),
        'source_registration':registration,'model_imported':False,'gpu_used':False,'recovery_sha256':recovery_sha256,
        'admission_scope':'cpu_only' if recovery_sha256 is None else 'gpu_successor'}
    client=None;started=time.time()
    try:
        client=cuda.connect()
        constants={'guard_path':RESOURCE_GUARD_PATH,'guard_sha256':contract.CPU_GUARD_SHA,'runtime':cuda.RUNTIME,
            'evidence':ctx['preparation'],'finalizer':ctx['finalizer'],'lock_sha256':cuda.LOCK_SHA,'input_sha256':cuda.INPUT_SHA,
            'installer_sha256':cuda.INSTALLER_SHA,'python_sha256':cuda.PYTHON_SHA,
            'pins':[[RESOURCE_GUARD_PATH,contract.CPU_GUARD_SHA],[cuda.PYTHON,cuda.PYTHON_SHA],*ctx['preparation']['preparation_pins']]}
        report['observation_started_at']=time.time()
        preflight=cuda.remote_json(client,cuda.PREFLIGHT,constants,timeout=20,limit=2*1024**2);report['preflight']=preflight
        report['runtime_registration']=asdict(cuda.registration_from_preflight(preflight,ctx['preparation'],ctx['finalizer']))
        # Load only the production CPU guard for this observer. The old TRAIN
        # guardian is hashed as evidence, never imported by this CPU path.
        audit_constants={**constants,'cwd':prior['spec']['cwd'],'job_id':prior['job_id'],
            'unit':'mnc-harness-'+prior['job_id']+'.service','gpu_uuid':prior['spec']['gpu_uuid'],
            'expected_prior_guard_sha256':registration['training_guard_sha256']}
        needle="receipt.get('guardian_sha256')!=c['guard_sha256']"
        if cuda.POST_AUDIT.count(needle)!=1:raise ValueError('dfine_yield_frozen_metadata_audit_changed')
        source=cuda.POST_AUDIT.replace(needle,"receipt.get('guardian_sha256')!=c['expected_prior_guard_sha256']")
        report['post_exit_audit']=cuda.remote_json(client,source,audit_constants,timeout=20,limit=2*1024**2)
        report['observed_at_unix']=time.time()
    except BaseException as error:
        report['error_type']=type(error).__name__
    finally:
        try:
            if client is not None:client.close()
            report['ssh_connection_closed']=True
        except Exception:report['ssh_connection_closed']=False
    report['elapsed_wall_seconds']=time.time()-started
    raw=contract.canonical(report);path=QA/'resources'/(digest(raw)+'.json');path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError('dfine_yield_resource_receipt_collision')
    else:
        with path.open('xb') as stream:stream.write(raw)
    return {'path':str(path),'sha256':digest(raw),'observed_at_unix':report.get('observed_at_unix')}


def run_protected(original_raw,clearance_raw,*,registration,job_id):
    """Trusted controller callback. Returns a raw-report path/pin; never touches TRAIN ledger."""
    context=tools();contract,stage,dev,cuda,guard,ctx=context;registration=contract.source_registration(registration)
    if not isinstance(original_raw,bytes) or not 0<len(original_raw)<=4*1024**2 or not isinstance(clearance_raw,bytes) or not 0<len(clearance_raw)<=1024**2:
        raise ValueError('dfine_yield_bounded_actual_inputs_required')
    plan=contract.make_plan(original_raw,guard=guard,registration=registration,clearance_sha256=digest(clearance_raw))
    contract.require_clearance(original_raw,clearance_raw,guard=guard,registration=registration,
        expected_parent_sha256=digest(Path(__file__).read_bytes()),started_at=time.time())
    job=str(UUID(job_id))
    if job!=job_id:raise ValueError('dfine_yield_canonical_owned_cpu_uuid_required')
    ledger_path=TRAIN_QA/'runs'/contract.TRAINING_IDENTITY/'run.json'
    ledger_raw=dev.local_bytes(ledger_path,2*1024**2)
    ledger=contract.ledger_quiescence(ledger_raw,original_raw,job)
    QA.mkdir(parents=True,exist_ok=True);cwd=contract.ROOT+'/'+job;path=QA/(job+'.json')
    if path.exists():raise ValueError('dfine_yield_protected_job_already_recorded')
    claim=QA/(contract.fingerprint({'prior':digest(original_raw),'clearance':digest(clearance_raw),'parent':digest(Path(__file__).read_bytes())})+'.claim.json')
    with claim.open('x',encoding='utf8') as stream:stream.write(json.dumps({'job_id':job,'source_sha256':digest(Path(__file__).read_bytes())}))
    report={'schema_version':1,'job_id':job,'state':'created_not_connected','started_at':time.time(),'execution_attempted':False,
        'cleanup_verified':None,'gpu_used':False,'model_imported':False,'checkpoint_deserialized':False,
        'observability_generation_plan':plan,'cause_kind':contract.CAUSE_KIND,'positive_resource_cause_observed':False,
        'positive_safety_observation_stop_observed':True,'training_ledger_before':ledger,
        'original_training_report_raw_base64':base64.b64encode(original_raw).decode(),
        'resource_clearance_raw_base64':base64.b64encode(clearance_raw).decode(),'original_report_modified':False,'run_ledger_modified':False,
        'retirement_validation':ctx['retirement_validation'],'parent_dependencies':ctx['dependencies']}
    files=[Path(__file__),CONTRACT,HELPER,GUARD,TRAIN_GUARD,TRAIN_PARENT,INSPECTOR,PRIMITIVES,STAGE]
    if digest(TRAIN_GUARD.read_bytes())!=registration['training_guard_sha256'] or digest(TRAIN_PARENT.read_bytes())!=registration['training_parent_sha256']:
        raise ValueError('dfine_yield_registered_local_training_source_changed')
    report['source_pins']={str(p):digest(p.read_bytes()) for p in files};snapshot=QA/(job+'-source');snapshot.mkdir()
    for i,p in enumerate(files):(snapshot/(str(i)+'-'+p.name)).write_bytes(dev.local_bytes(p,256*1024,report['source_pins'][str(p)]))
    cuda.save_report(path,report);client=sftp=channel=spec=None
    def interrupted(signum,frame):raise InterruptedError('dfine_yield_parent_interrupted')
    old={n:signal.signal(n,interrupted) for n in (signal.SIGINT,signal.SIGTERM)}
    try:
        client=cuda.connect();report['connected']=True
        if cuda.remote_json(client,cuda.SETUP)!={'own_uid':1015,'root':contract.ROOT,'python_sha256':contract.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}:raise ValueError('dfine_yield_platform_changed')
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        def upload(name,raw):
            with sftp.file(cwd+'/'+name,'wx') as stream:stream.write(raw)
            sftp.chmod(cwd+'/'+name,0o600)
        upload('lab_owned_worker_reap_guard.py',dev.local_bytes(GUARD,256*1024,contract.CPU_GUARD_SHA))
        constants={'guard_path':cwd+'/lab_owned_worker_reap_guard.py','guard_sha256':contract.CPU_GUARD_SHA,'runtime':cuda.RUNTIME,
            'evidence':ctx['preparation'],'finalizer':ctx['finalizer'],'lock_sha256':cuda.LOCK_SHA,'input_sha256':cuda.INPUT_SHA,
            'installer_sha256':cuda.INSTALLER_SHA,'python_sha256':cuda.PYTHON_SHA,
            'pins':[[cwd+'/lab_owned_worker_reap_guard.py',contract.CPU_GUARD_SHA],[cuda.PYTHON,cuda.PYTHON_SHA],*ctx['preparation']['preparation_pins']]}
        preflight=cuda.remote_json(client,cuda.PREFLIGHT,constants);report['preflight']=preflight
        if asdict(cuda.registration_from_preflight(preflight,ctx['preparation'],ctx['finalizer']))!=plan['runtime_registration']:
            raise ValueError('dfine_yield_fresh_runtime_changed')
        inputs=[('verify-dfine-observability-generation.py',dev.local_bytes(HELPER,256*1024,HELPER_SHA)),
            ('observability-generation-contract.py',dev.local_bytes(CONTRACT,256*1024,CONTRACT_SHA)),
            ('finalize-lab-runtime-permissions.py',dev.local_bytes(PRIMITIVES,256*1024,contract.PRIMITIVES_SHA)),
            ('inspection-controls.py',dev.local_bytes(INSPECTOR,256*1024,contract.INSPECTOR_SHA)),
            ('training-guard-source.bin',dev.local_bytes(TRAIN_GUARD,256*1024,registration['training_guard_sha256'])),
            ('training-parent-source.bin',dev.local_bytes(TRAIN_PARENT,256*1024,registration['training_parent_sha256'])),
            ('original-training-report.json',original_raw),('observability-generation-plan.json',contract.canonical(plan))]
        for name,raw in inputs:upload(name,raw)
        pins=tuple((cwd+'/'+name,digest(raw)) for name,raw in inputs if name!='verify-dfine-observability-generation.py')
        spec=guard.JobSpec(job_id=job,own_uid=1015,approved_root=contract.ROOT,cwd=cwd,guardian_path=cwd+'/lab_owned_worker_reap_guard.py',
            guardian_sha256=contract.CPU_GUARD_SHA,policy=stage.policy(guard),command=guard.ReviewedCommand(
                python_executable=cuda.PYTHON,python_sha256=contract.PYTHON_SHA,entrypoint=cwd+'/verify-dfine-observability-generation.py',
                entrypoint_sha256=HELPER_SHA,readonly_file_pins=pins,arguments=('--execute','--plan',cwd+'/observability-generation-plan.json',
                    '--plan-sha256',contract.fingerprint(plan),'--source-sha256',HELPER_SHA,'--contract-sha256',CONTRACT_SHA),
                review_ref='fixed-published-generation-no-deserialization-two-whole-runtime-passes'))
        report['spec']=asdict(spec);upload('spec.json',contract.canonical(asdict(spec)));cuda.save_report(path,report)
        if any(digest(Path(p).read_bytes())!=pin for p,pin in report['source_pins'].items()):raise ValueError('dfine_yield_local_source_changed')
        channel=client.get_transport().open_session(timeout=10);report['execution_attempted']=True;cuda.save_report(path,report)
        channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
            *guard.systemd_launch_arguments(spec,cwd+'/spec.json')]))
        start=last=time.monotonic();channel.sendall(b'lease\n');discarded=0
        while not channel.exit_status_ready() and time.monotonic()-start<935:
            if time.monotonic()-last>=.5:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            if discarded>1024**2:raise ValueError('dfine_yield_guardian_output_limit')
            time.sleep(.05)
        report['exit_code']=channel.recv_exit_status() if channel.exit_status_ready() else None
    except BaseException as error:
        report['error_type']=type(error).__name__
        if isinstance(error,ValueError) and __import__('re').fullmatch('dfine_yield_[a-z0-9_]{1,100}',str(error)):report['error_code']=str(error)
    finally:
        for stream,key in ((channel,'lease_close_unverified'),(sftp,'sftp_close_unverified')):
            if stream is not None:
                try:
                    if stream is channel:stream.shutdown_write()
                    stream.close()
                except Exception:report[key]=True
        try:
            if report.get('connected'):
                if client is None or client.get_transport() is None or not client.get_transport().is_active():
                    if client is not None:client.close()
                    client=cuda.connect()
                if spec is not None and report.get('execution_attempted') is True:
                    def basic(audit):report['post_exit_audit']=audit;report.update(cuda.evaluate_cleanup(audit,spec));cuda.save_report(path,report)
                    audit=post_audit(client,spec,cuda,basic);report['post_exit_audit']=audit;report.update(cuda.evaluate_cleanup(audit,spec))
                else:
                    audit=cuda.remote_json(client,cuda.NO_LAUNCH_AUDIT,cuda.no_launch_constants(job,ctx['finalizer_report']),timeout=20)
                    report['no_launch_audit']=audit;report.update(cuda.evaluate_no_launch(audit,job,execution_attempted=False))
        except Exception as error:report['audit_error_type']=type(error).__name__
        finally:
            try:
                if client is not None:client.close()
                report['ssh_connection_closed']=True
            except Exception:report['ssh_connection_closed']=False
        report.update(ended_at=time.time(),elapsed_wall_seconds=time.time()-report['started_at'],state='observability_generation_not_qualified')
        try:
            after=dev.local_bytes(ledger_path,2*1024**2)
            report['training_ledger_after']=contract.ledger_quiescence(after,original_raw,job)
            if after!=ledger_raw:raise ValueError('dfine_yield_original_training_ledger_changed')
        except Exception as error:report['training_ledger_readback_error_type']=type(error).__name__
        cuda.save_report(path,report)
        try:
            report['state']='observability_generation_cpu_and_cleanup_verified';validate_success(report,registration,context)
        except Exception as error:report['state']='observability_generation_not_qualified';report['qualification_error_type']=type(error).__name__
        cuda.save_report(path,report)
        for signum,handler in old.items():signal.signal(signum,handler)
    return {'path':str(path),'sha256':digest(path.read_bytes()),'job_id':job,'state':report['state'],'cleanup_verified':report.get('cleanup_verified')}


@contextmanager
def existing_training_lock(contract,dev):
    """CLI ownership only; callbacks are already owned by the TRAIN controller.

    Lock the same existing one-byte file without writing or creating it.
    """
    path=TRAIN_QA/'runs'/contract.TRAINING_IDENTITY/'controller.lock'
    try:raw=dev.local_bytes(path,1)
    except OSError:raise ValueError('dfine_yield_training_lock_unreadable_or_owned') from None
    if raw!=b'\0':raise ValueError('dfine_yield_existing_training_lock_required')
    stream=path.open('r+b');locked=False
    try:
        before=path.stat();opened=os.fstat(stream.fileno())
        if (before.st_dev,before.st_ino,before.st_size)!=(opened.st_dev,opened.st_ino,1):
            raise ValueError('dfine_yield_training_lock_identity_changed')
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            locked=True
        except OSError:raise ValueError('dfine_yield_training_controller_already_owned') from None
        yield
    finally:
        if locked:
            stream.seek(0)
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(),fcntl.LOCK_UN)
        stream.close()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--yield-job');parser.add_argument('--yield-report-sha256');parser.add_argument('--clearance-sha256')
    parser.add_argument('--registration-sha256');parser.add_argument('--protected-job');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','gpu_used':False,'checkpoint_deserialized':False}));return 0
    # Exact UUID/SHA under fixed QA roots; no host, command or arbitrary source path.
    contract,stage,dev,*_=tools();job=str(UUID(args.yield_job))
    if job!=args.yield_job or not all(type(v) is str and contract.SHA.fullmatch(v) for v in
            (args.yield_report_sha256,args.clearance_sha256,args.registration_sha256)):
        raise ValueError('dfine_yield_fixed_input_pin_required')
    original=(TRAIN_QA/(job+'.json')).read_bytes();clearance=(QA/'resources'/(args.clearance_sha256+'.json')).read_bytes()
    if digest(original)!=args.yield_report_sha256 or digest(clearance)!=args.clearance_sha256:raise ValueError('dfine_yield_input_bytes_changed')
    registration=(QA/'registrations'/(args.registration_sha256+'.json')).read_bytes()
    if digest(registration)!=args.registration_sha256:raise ValueError('dfine_yield_registered_source_bytes_changed')
    with existing_training_lock(contract,dev):
        result=run_protected(original,clearance,registration=contract.parse(registration),job_id=args.protected_job)
    print(json.dumps(result))
    return 0 if result['state']=='observability_generation_cpu_and_cleanup_verified' else 2


if __name__=='__main__':raise SystemExit(main())
