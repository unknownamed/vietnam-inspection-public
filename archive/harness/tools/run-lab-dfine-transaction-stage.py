"""Fixed five-file checkpoint-transaction CPU stage; inert unless --execute."""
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
from types import ModuleType
from uuid import UUID,uuid4

PROJECT=Path(__file__).resolve().parent.parent
ROOT='/tmp/mnc-harness-1015'
TARGET=ROOT+'/assets/dfine-transaction-v6'
PURPOSE='immutable_checkpoint_generation_transaction_v6'
WORKER_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
PLAN=PROJECT/'runtime/dfine-development/transaction-v6/patch-plan.json'
PLAN_SHA='d57e6b334cefc59056c040790f848fadc125aeb6b63df7fa15e6765012e15df7'
TOTAL_BYTES=99728
HELPER=PROJECT/'tools/stage-dfine-transaction-patch.py'
HELPER_SHA='da7b377c42e2722cb7c3d55c01e2c71ea8c1dd726a58492a2ac437db8d16c52d'
GUARD_SOURCE=PROJECT/'mnc_harness/lab_owned_worker_reap_guard.py'
GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
FIT_OLD=PROJECT/'tools/run-lab-dfine-fit-v4.py'
FIT_OLD_SHA='269270aaaba89e49342e8faac2d8d1d68c764c399f847bc3af8871b6eb6334c3'
TINY=PROJECT/'tools/run-lab-worker-reap-validation.py'
TINY_SHA='edc0eb89e7bbd1c0b6a1a0ffeed1ccff93258c71b05d51cef521e8e6b4074130'
TINY_REPORT=PROJECT/'qa-output/lab-worker-reap-validation/00000000-0000-4000-8000-1263fdd37ca9.json'
TINY_REPORT_SHA='046022c3ac61175b54f56f34b589ffdf95c57f20c0aaa5a6898e56da25064c1e'
DEV_PARENT=PROJECT/'tools/run-lab-dfine-dev.py'
DEV_PARENT_SHA='2c53687b055b7131d2e19515122e6415735074fdba31a5491ca2cbbeb2615b2c'
PRIMITIVES=PROJECT/'tools/finalize-lab-runtime-permissions.py'
PRIMITIVES_SHA='26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a'
PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
ORIGINAL_RECEIPT_SHA='c5685ea2756167fbeb47cf10952f7841d28620f7467bb3df906ce8fdfcf307c6'
QA=PROJECT/'qa-output/dfine-transaction-patch'
SHA=re.compile(r'[0-9a-f]{64}\Z')


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def fp(v):return hashlib.sha256(canonical(v)).hexdigest()


def module(path,pin,name):
    raw=Path(path).read_bytes()
    if pin is None or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('transaction_stage_reviewed_source_changed')
    m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m


def plan():
    if sha(PLAN)!=PLAN_SHA or sha(HELPER)!=HELPER_SHA:raise ValueError('transaction_stage_plan_or_helper_changed')
    value=json.loads(PLAN.read_bytes())
    if (value.get('root')!=TARGET or value.get('purpose')!=PURPOSE or value.get('owner_uid')!=1015
            or value.get('worker_sha256')!=WORKER_SHA or len(value.get('files',[]))!=5
            or sum(r['bytes'] for r in value['files'])!=TOTAL_BYTES):raise ValueError('transaction_stage_exact_plan_required')
    for i,row in enumerate(value['files']):
        p=Path(row['local_path']);st=p.lstat()
        if p.is_symlink() or not p.is_file() or st.st_nlink!=1 or row['input_name']!='patch-'+str(i)+'.bin' or sha(p)!=row['sha256'] or st.st_size!=row['bytes']:
            raise ValueError('transaction_stage_local_payload_changed')
    return value


def tools():
    dev=module(DEV_PARENT,DEV_PARENT_SHA,'_transaction_stage_parent_deps');dependencies=dev.dependency_preflight()
    fit=module(FIT_OLD,FIT_OLD_SHA,'_transaction_stage_historical_fit');cuda=fit.cuda
    guard=module(GUARD_SOURCE,GUARD_SHA,'_transaction_stage_guard');tiny=module(TINY,TINY_SHA,'_transaction_stage_tiny')
    raw=dev.local_bytes(TINY_REPORT,1024**2,TINY_REPORT_SHA);proof=tiny.validate_success(json.loads(raw),guard=guard,expected_parent_sha256=TINY_SHA)
    inventory=fit.fixed_plan();assets=fit.asset_evidence(fit.completed_parent_report(fit.ASSET_SUCCESS,PROJECT/'qa-output/lab-guard'),inventory)
    arithmetic=fit.cuda_success_evidence(fit.completed_parent_report(fit.CUDA_SUCCESS,PROJECT/'qa-output/lab-cuda-smoke'))
    preparation=cuda.installer_evidence(cuda.load_preparation_success(),cuda.read_json(PROJECT/'requirements/model-runtime-lab.lock.json'))
    finalizer_report=cuda.read_json(PROJECT/'qa-output/lab-guard/runtime-permissions-finalization.json');finalizer=cuda.finalizer_evidence(finalizer_report)
    if asdict(arithmetic)!=finalizer['registration'] or assets['receipt_sha256']!=ORIGINAL_RECEIPT_SHA:raise ValueError('transaction_stage_original_runtime_assets_changed')
    return dev,cuda,guard,{'dependencies':dependencies,'retirement_validation':proof,'preparation':preparation,'finalizer':finalizer,'finalizer_report':finalizer_report}


def policy(guard):
    return guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-sharing-performance-development',mode='cpu',max_runtime_seconds=900,
        lease_ttl_seconds=15,host_memory_reserve_bytes=32*1024**3)


def reconstruct(data,guard):
    values=dict(data);command=dict(values.pop('command'));command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(row) for row in command['readonly_file_pins'])
    return guard.JobSpec(**{**values,'policy':guard.GuardPolicy(**values['policy'])},command=guard.ReviewedCommand(**command))


def validate_success(report,*,guard):
    job=report.get('job_id');UUID(job);cwd=ROOT+'/'+job;spec=reconstruct(report['spec'],guard);audit=report.get('post_exit_audit') or {}
    value=audit.get('transaction_patch_result') or {};published=audit.get('transaction_patch_receipt') or {};raw=base64.b64decode(audit.get('transaction_patch_receipt_raw_base64') or '',validate=True)
    if sha(TINY_REPORT)!=TINY_REPORT_SHA:raise ValueError('transaction_stage_actual_retirement_proof_changed')
    tiny=module(TINY,TINY_SHA,'_transaction_stage_validator_recheck')
    if report.get('retirement_validation')!=tiny.validate_success(json.loads(TINY_REPORT.read_bytes()),guard=guard,expected_parent_sha256=TINY_SHA):
        raise ValueError('transaction_stage_actual_retirement_proof_required')
    inventory=plan();files={r['relative_path']:{'sha256':r['sha256'],'bytes':r['bytes']} for r in inventory['files']};pins=dict(spec.command.readonly_file_pins)
    expected_args=('--execute','--plan',cwd+'/patch-plan.json','--plan-sha256',PLAN_SHA,'--source-sha256',HELPER_SHA)
    if (report.get('state')!='transaction_patch_cpu_and_cleanup_verified' or report.get('execution_attempted') is not True
            or type(report.get('exit_code')) is not int or report['exit_code']!=0 or report.get('cleanup_verified') is not True or report.get('ssh_connection_closed') is not True
            or report.get('source_pins',{}).get(str(Path(__file__)))!=sha(__file__)
            or spec.job_id!=job or spec.cwd!=cwd or spec.own_uid!=1015 or spec.approved_root!=ROOT or spec.gpu_uuid is not None
            or spec.guardian_path!=cwd+'/lab_retired_child_guard.py' or spec.guardian_sha256!=GUARD_SHA or spec.policy!=policy(guard)
            or spec.command.python_executable!='/usr/bin/python3.10' or spec.command.python_sha256!=PYTHON_SHA or spec.command.runtime_registration is not None
            or spec.command.entrypoint!=cwd+'/stage-dfine-transaction-patch.py' or spec.command.entrypoint_sha256!=HELPER_SHA or spec.command.arguments!=expected_args
            or pins.get(cwd+'/patch-plan.json')!=PLAN_SHA or pins.get(cwd+'/finalize-lab-runtime-permissions.py')!=PRIMITIVES_SHA
            or pins.get(ROOT+'/assets/dfine-train-seed42-v2/.transfer/verification-receipt.json')!=ORIGINAL_RECEIPT_SHA
            or any(pins.get(cwd+'/patch-'+str(i)+'.bin')!=r['sha256'] for i,r in enumerate(inventory['files']))
            or audit.get('post_metadata_fresh_audit_verified') is not True or audit.get('transaction_metadata_errors')!={}
            or not raw or hashlib.sha256(raw).hexdigest()!=audit.get('transaction_patch_receipt_sha256') or json.loads(raw)!=published
            or type(value.get('schema_version')) is not int or value['schema_version']!=1 or value.get('state')!='dfine_transaction_patch_sha256_verified'
            or value.get('purpose')!=PURPOSE or value.get('root')!=TARGET or value.get('owner_uid')!=1015 or value.get('guard_job_id')!=job
            or value.get('plan_sha256')!=PLAN_SHA or value.get('source_sha256')!=HELPER_SHA or value.get('python_sha256')!=PYTHON_SHA
            or value.get('worker_sha256')!=WORKER_SHA or value.get('original_asset_receipt_sha256')!=ORIGINAL_RECEIPT_SHA or value.get('files')!=files
            or type(value.get('file_count')) is not int or value['file_count']!=5 or type(value.get('total_bytes')) is not int or value['total_bytes']!=TOTAL_BYTES
            or type(value.get('original_images_copied')) is not int or value['original_images_copied']!=0
            or value.get('original_labels_or_splits_modified') is not False or value.get('model_imported') is not False or value.get('gpu_used') is not False
            or value.get('published_receipt_sha256')!=hashlib.sha256(raw).hexdigest()
            or {k:v for k,v in value.items() if k!='published_receipt_sha256'}!=published):raise ValueError('transaction_stage_actual_full_sha_result_required')
    g=audit.get('receipt') or {};snapshot=audit.get('snapshot') or {};processes=tuple(guard.GpuProcess(**r) for r in snapshot['gpu_processes'])
    for name in ('guardian','worker'):
        identity=guard.ProcessIdentity(**g[name])
        if identity.uid!=1015 or identity.cwd!=cwd or not identity.cgroup.endswith('/'+spec.unit) or list(identity.key) not in g.get('owned_identity_keys',[]):raise ValueError('transaction_stage_actual_owned_identities_required')
    observed=guard.ResourceSnapshot(**{**snapshot,'gpu_processes':processes,'gpus':tuple(guard.GpuState(**r) for r in snapshot['gpus'])})
    now=audit.get('observed_monotonic')
    if (type(now) not in (int,float) or not -.1<=now-observed.observed_monotonic<=2):raise ValueError('transaction_stage_fresh_snapshot_required')
    if (g.get('state')!='worker_succeeded' or g.get('job_id')!=job or g.get('guardian_sha256')!=GUARD_SHA or g.get('worker_cleanup_verified') is not True
            or type(g.get('worker_exit_code')) is not int or g['worker_exit_code']!=0 or g.get('policy_sha256')!=spec.policy.fingerprint
            or audit.get('unit_inactive') is not True or audit.get('cgroup_members')!=[] or audit.get('guardian_identity_absent') is not True
            or audit.get('owned_cwd_processes')!=[] or audit.get('proc_scan_complete') is not True or audit.get('source_pins_unchanged') is not True
            or snapshot.get('gpu_telemetry_complete') is not True or guard.finalize_cleanup(g,unit_inactive=True,cgroup_members=[],gpu_processes=processes,
                guardian_identity_absent=True,gpu_telemetry_complete=True)['cleanup_verified'] is not True):raise ValueError('transaction_stage_actual_cleanup_required')
    return {'receipt':published,'receipt_sha256':hashlib.sha256(raw).hexdigest(),'owner_sha256':fp({k:published[k] for k in
        ('schema_version','purpose','owner_uid','root','plan_sha256','source_sha256','original_asset_receipt_sha256')}),'files':files}


def post_audit(client,spec,cuda,record_basic):
    constants=cuda.audit_constants(spec);initial=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2);record_basic(initial)
    try:
        data=cuda.remote_json(client,cuda.COMMON+r'''
import base64
folder=pathlib.Path(c['cwd']);directory(folder);errors={};result=receipt=raw=None
try:result=json.loads(content(folder/'transaction-patch-result.json',256*1024))
except(OSError,ValueError) as e:errors['result']=type(e).__name__
try:raw=content(pathlib.Path('/tmp/mnc-harness-1015/assets/dfine-transaction-v6/.transaction-receipt.json'),256*1024);receipt=json.loads(raw)
except(OSError,ValueError) as e:raw=None;errors['receipt']=type(e).__name__
print(json.dumps({'transaction_patch_result':result,'transaction_patch_receipt':receipt,
 'transaction_patch_receipt_sha256':hashlib.sha256(raw).hexdigest() if raw else None,
 'transaction_patch_receipt_raw_base64':base64.b64encode(raw).decode('ascii') if raw else None,'transaction_metadata_errors':errors}))
''',constants,timeout=20,limit=2*1024**2)
    except Exception as error:data={'transaction_metadata_errors':{'outer':type(error).__name__}}
    try:audit=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2);audit['post_metadata_fresh_audit_verified']=True
    except Exception as error:audit={**initial,'post_metadata_fresh_audit_verified':False,'post_metadata_audit_error_type':type(error).__name__}
    return {**audit,**data,'basic_post_exit_audit':initial}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','gpu_used':False}));return 0
    dev,cuda,guard,context=tools();inventory=plan();QA.mkdir(parents=True,exist_ok=True);pointer=QA/'success.json'
    if pointer.exists():
        prior=dev.read(pointer);original=QA/(prior['job_id']+'.json')
        if prior.get('original_report_sha256')!=sha(original):raise ValueError('transaction_stage_prior_original_changed')
        validate_success(prior,guard=guard);print(json.dumps({'state':'existing_verified_stage_reused','executed':False}));return 0
    claim=QA/(fp({'parent':sha(__file__),'helper':HELPER_SHA,'plan':PLAN_SHA})+'.claim.json')
    if claim.exists():raise ValueError('transaction_stage_prior_attempt_preserved_no_replay')
    job=str(uuid4());cwd=ROOT+'/'+job;path=QA/(job+'.json');client=sftp=channel=spec=None
    with claim.open('x',encoding='utf-8') as stream:stream.write(json.dumps({'job_id':job,'parent_sha256':sha(__file__)}))
    report={'schema_version':1,'job_id':job,'state':'created_not_connected','started_at':time.time(),'execution_attempted':False,
        'cleanup_verified':None,'gpu_used':False,'parent_dependencies':context['dependencies'],'retirement_validation':context['retirement_validation']}
    sources=[Path(__file__),HELPER,PLAN,GUARD_SOURCE,PRIMITIVES,FIT_OLD,TINY,TINY_REPORT,DEV_PARENT,*[Path(r['local_path']) for r in inventory['files']]]
    report['source_pins']={str(p):sha(p) for p in sources};snapshot=QA/(job+'-source');snapshot.mkdir()
    for i,p in enumerate(sources):(snapshot/(str(i)+'-'+p.name)).write_bytes(dev.local_bytes(p,4*1024**2,report['source_pins'][str(p)]))
    cuda.save_report(path,report)
    def stopped(signum,frame):raise InterruptedError('transaction_stage_own_parent_interrupted')
    handlers={n:signal.signal(n,stopped) for n in (signal.SIGINT,signal.SIGTERM)}
    try:
        client=cuda.connect()
        if cuda.remote_json(client,cuda.SETUP)!={'own_uid':1015,'root':ROOT,'python_sha256':PYTHON_SHA,'python_version':[3,10,12],'isolated':True,'no_site':True}:raise ValueError('transaction_stage_platform_changed')
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        def upload(name,raw):
            with sftp.file(cwd+'/'+name,'wx') as stream:stream.write(raw)
            sftp.chmod(cwd+'/'+name,0o600)
        upload('lab_retired_child_guard.py',dev.local_bytes(GUARD_SOURCE,256*1024,GUARD_SHA))
        constants={'guard_path':cwd+'/lab_retired_child_guard.py','guard_sha256':GUARD_SHA,'runtime':cuda.RUNTIME,'evidence':context['preparation'],
            'finalizer':context['finalizer'],'lock_sha256':cuda.LOCK_SHA,'input_sha256':cuda.INPUT_SHA,'installer_sha256':cuda.INSTALLER_SHA,
            'python_sha256':PYTHON_SHA,'pins':[[cwd+'/lab_retired_child_guard.py',GUARD_SHA],[cuda.PYTHON,PYTHON_SHA],*context['preparation']['preparation_pins']]}
        preflight=cuda.remote_json(client,cuda.PREFLIGHT,constants);report['preflight']=preflight
        if asdict(cuda.registration_from_preflight(preflight,context['preparation'],context['finalizer']))!=context['finalizer']['registration']:raise ValueError('transaction_stage_runtime_metadata_changed')
        inputs=[(HELPER,'stage-dfine-transaction-patch.py'),(PLAN,'patch-plan.json'),(PRIMITIVES,'finalize-lab-runtime-permissions.py')]
        inputs.extend((Path(r['local_path']),r['input_name']) for r in inventory['files'])
        for p,name in inputs:upload(name,dev.local_bytes(p,4*1024**2,report['source_pins'][str(p)]))
        pins=tuple((cwd+'/'+name,sha(p)) for p,name in inputs)+((ROOT+'/assets/dfine-train-seed42-v2/.transfer/verification-receipt.json',ORIGINAL_RECEIPT_SHA),)
        spec=guard.JobSpec(job_id=job,own_uid=1015,approved_root=ROOT,cwd=cwd,guardian_path=cwd+'/lab_retired_child_guard.py',guardian_sha256=GUARD_SHA,
            policy=policy(guard),command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=PYTHON_SHA,
                entrypoint=cwd+'/stage-dfine-transaction-patch.py',entrypoint_sha256=HELPER_SHA,readonly_file_pins=pins,
                arguments=('--execute','--plan',cwd+'/patch-plan.json','--plan-sha256',PLAN_SHA,'--source-sha256',HELPER_SHA),
                review_ref='fixed-transaction-v6-five-file-whole-byte-CPU-publication'))
        report['spec']=asdict(spec);upload('spec.json',canonical(asdict(spec)));cuda.save_report(path,report)
        if any(sha(p)!=v for p,v in report['source_pins'].items()):raise ValueError('transaction_stage_local_source_changed')
        channel=client.get_transport().open_session(timeout=10);report['execution_attempted']=True;cuda.save_report(path,report)
        channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',*guard.systemd_launch_arguments(spec,cwd+'/spec.json')]))
        start=last=time.monotonic();channel.sendall(b'lease\n');discarded=0
        while not channel.exit_status_ready() and time.monotonic()-start<935:
            if time.monotonic()-last>=.5:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            if discarded>1024**2:raise ValueError('transaction_stage_guard_output_limit')
            time.sleep(.05)
        report['exit_code']=channel.recv_exit_status() if channel.exit_status_ready() else None
    except BaseException as error:report['error_type']=type(error).__name__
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
                    def record_basic(v):report['basic_post_exit_audit']=v;report.update(cuda.evaluate_cleanup(v,spec));cuda.save_report(path,report)
                    deadline=time.monotonic()+25
                    while time.monotonic()<deadline:
                        audit=post_audit(client,spec,cuda,record_basic)
                        if audit.get('unit_inactive') is True:break
                        time.sleep(.5)
                    report['post_exit_audit']=audit;report.update(cuda.evaluate_cleanup(audit,spec))
                else:
                    audit=cuda.remote_json(client,cuda.NO_LAUNCH_AUDIT,cuda.no_launch_constants(job,context['finalizer_report']))
                    report['no_launch_audit']=audit;report.update(cuda.evaluate_no_launch(audit,job,execution_attempted=False))
            except BaseException as error:
                report['audit_error_type']=type(error).__name__
                if report.get('basic_post_exit_audit') is None:report['cleanup_verified']=None
            finally:
                try:client.close();report['ssh_connection_closed']=True
                except Exception as error:report.update(ssh_connection_closed=False,ssh_close_error_type=type(error).__name__)
        for n,handler in handlers.items():signal.signal(n,handler)
    report['ended_at']=time.time();report['elapsed_wall_seconds']=report['ended_at']-report['started_at'];report['state']='transaction_patch_cpu_and_cleanup_verified'
    try:validate_success(report,guard=guard)
    except (ValueError,KeyError,TypeError,OSError):report['state']='transaction_patch_cpu_failed_or_unverified'
    cuda.save_report(path,report)
    if report['state']=='transaction_patch_cpu_and_cleanup_verified':
        with pointer.open('xb') as stream:stream.write(canonical({**report,'original_report_sha256':sha(path),'original_report_path':str(path)}))
    print(json.dumps({k:report.get(k) for k in ('state','job_id','exit_code','cleanup_verified','ssh_connection_closed','elapsed_wall_seconds','error_type','audit_error_type')}))
    return 0 if report['state']=='transaction_patch_cpu_and_cleanup_verified' else 2


if __name__=='__main__':raise SystemExit(main())
