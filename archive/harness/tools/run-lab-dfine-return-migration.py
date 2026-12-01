"""Inert fixed Windows650 -> LAB CPU migration, on the original global lock.

Never starts TRAIN. Old LAB/Windows ledgers and original payload are read-only.
Future qualified operational registration is required before credentials/upload.
"""
import argparse
from dataclasses import asdict
import hashlib,json,os,shlex,signal,sys,time
from pathlib import Path
from uuid import UUID,uuid4
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
CONTRACT=PROJECT/'mnc_harness/dfine_lab_return_migration.py'
HELPER=PROJECT/'tools/migrate-dfine-lab-return-checkpoint.py'
REGISTRATION=PROJECT/'configs/dfine-lab-return-migration-v1.json'
REGISTRATION_SHA='8429fd0cbd501569783b08029b8a0863e4cc752ec719f38b6e7e3af9d6b37123'
QA=PROJECT/'qa-output/dfine-lab-return-migration-v1'
LOCAL_ROOT=PROJECT/'runtime/dfine-lab-return-continuation-v1'
c=None


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def source(path,pin,name):
    raw=Path(path).read_bytes()
    if pin is None or not 0<len(raw)<=512*1024 or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('lab_return_migration_source_not_registered')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value;exec(compile(raw,str(path),'exec'),value.__dict__);return value
def save(path,value):
    raw=c.canonical(value);temp=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temp.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temp.replace(path)


def prepare():
    global c
    if REGISTRATION_SHA is None:raise ValueError('lab_return_migration_future_operational_proof_and_sources_not_registered')
    raw=REGISTRATION.read_bytes()
    if not 0<len(raw)<=65536 or hashlib.sha256(raw).hexdigest()!=REGISTRATION_SHA:raise ValueError('lab_return_migration_registration_changed')
    registration=json.loads(raw)
    if (type(registration) is not dict or set(registration)!={'schema_version','purpose','sources','qualified_operational_probe','qualified_source'}
            or type(registration['schema_version']) is not int or registration['schema_version']!=1
            or registration['purpose']!='reviewed_qualified_V6_lab_return_cpu_migration_v1'
            or type(registration['sources']) is not dict or set(registration['sources'])!={'contract','helper','backend_owner'}):
        raise ValueError('lab_return_migration_fixed_registration_required')
    pins=registration['sources']
    if (pins['contract']['path']!='mnc_harness/dfine_lab_return_migration.py' or pins['helper']['path']!='tools/migrate-dfine-lab-return-checkpoint.py'
            or pins['backend_owner']['path']!='mnc_harness/dfine_backend_owner.py'):
        raise ValueError('lab_return_migration_source_path_changed')
    c=source(CONTRACT,pins['contract']['sha256'],'_lab_return_fixed_contract');context=c.prepare(PROJECT,source_registration=registration['qualified_source'])
    c.require(sha(HELPER)==pins['helper']['sha256'],'helper_source_changed')
    c.require((pins['backend_owner']['path'],pins['backend_owner']['sha256'])==c.BACKEND_OWNER,'fixed_shared_tip_advisory_source_required')
    backend_owner=c.module(PROJECT,c.BACKEND_OWNER,'_lab_return_shared_tip_advisory')
    win_helper=c.module(PROJECT,context['windows_validator'].c.MIGRATION['worker'],'_lab_return_fixed_sid_reader')
    context.update(backend_owner=backend_owner,registry_sid_reader=win_helper.owner_sid,
        registry_expected_sid=c.parse(context['source_raw'])['gpu_stage']['owner_sid'])
    probe=registration['qualified_operational_probe']
    c.require(type(probe) is dict and set(probe)=={'parent','guard','report'}
        and probe['parent']['path']=='tools/run-lab-quiescent-cuda-smoke-v4.py'
        and probe['guard']['path']=='profiles/dfine-shared-quiescent-v4/mnc_harness/lab_training_guard_v5.py'
        and all(c.sha(row.get('sha256')) for row in probe.values()),'future_qualified_operational_probe_required')
    validator=c.module(PROJECT,(probe['parent']['path'],probe['parent']['sha256']),'_lab_return_future_operational_validator')
    gpu_guard=c.module(PROJECT,(probe['guard']['path'],probe['guard']['sha256']),'_lab_return_future_gpu_guard')
    warmup=c.parse(c.read(PROJECT,(probe['report']['path'],probe['report']['sha256'])))
    operational_proof=validator.validate_success(warmup,expected_parent_sha256=probe['parent']['sha256'],guard=gpu_guard)
    c.require(operational_proof.get('training_resume_authorized_by_this_probe') is False,'probe_is_operational_only')
    cuda=c.module(PROJECT,c.CUDA_PARENT,'_lab_return_frozen_ssh_parent');guard=c.module(PROJECT,c.CPU_GUARD,'_lab_return_frozen_cpu_guard')
    preparation=cuda.load_preparation_success();evidence=cuda.installer_evidence(preparation,cuda.read_json(PROJECT/'requirements/model-runtime-lab.lock.json'))
    finalizer_report=cuda.read_json(PROJECT/'qa-output/lab-guard/runtime-permissions-finalization.json');finalizer=cuda.finalizer_evidence(finalizer_report)
    context.update(registration=registration,cuda=cuda,guard=guard,preparation=evidence,finalizer=finalizer,
        finalizer_report=finalizer_report,operational_proof=operational_proof,registration_sha256=REGISTRATION_SHA)
    context['source_pins']={str(p):sha(p) for p in (Path(__file__),CONTRACT,HELPER,REGISTRATION,
        *(PROJECT/row[0] for row in (c.REFERENCE,c.REFERENCE_HELPER,c.INSPECTOR,c.PRIMITIVES,c.CPU_GUARD,c.CUDA_PARENT,c.RECOVERY_PARENT)),
        *(PROJECT/probe[key]['path'] for key in ('parent','guard','report')),PROJECT/pins['backend_owner']['path'],
        *(PROJECT/row['path'] for key,row in registration['qualified_source'].items() if key!='known_failed_suffix'),
        *(PROJECT/row['path'] for row in registration['qualified_source'].get('known_failed_suffix',{}).values()))}
    context['source_pins'].update(context['plan']['history'].get('known_post_source_failed_suffix',{}).get('source_pins',{}))
    return context


def unchanged(context,*,current=False):
    c.require(all(sha(path)==pin for path,pin in context['source_pins'].items()),'reviewed_sources_changed')
    if current:c.current_latest(PROJECT,context)


def documents(context):
    return {'return-contract.py':CONTRACT.read_bytes(),'return-plan.json':c.canonical(context['plan']),'windows-source-report.json':context['source_raw'],
        'original-lab-ledger.json':c.read(PROJECT,(c.LAB_LEDGER,c.LAB_LEDGER_SHA)),
        'original-windows-ledger.json':context['windows_history_raw'],
        'fd-primitives.py':c.read(PROJECT,c.PRIMITIVES,512*1024),'cpu-inspector.py':c.read(PROJECT,c.INSPECTOR,512*1024),
        'state-reference.py':c.read(PROJECT,c.REFERENCE,512*1024),'publication-reference.py':c.read(PROJECT,c.REFERENCE_HELPER,512*1024)}


def ledger_anchor(context):
    """Keep the original costs/progress; this directory grants no new run."""
    return {'schema_version':1,'purpose':'same_run_qualified_tip_lab_return_continuation_v1',
        'training_run_id':c.RUN,'identity_sha256':c.IDENTITY,'global_lock_identity':c.IDENTITY,
        'history':context['plan']['history'],'source_qualification':context['plan']['source_qualification'],
        'initial_checkpoint':context['plan']['source_checkpoint'],'initial_progress':{k:context['plan'][k] for k in c.PROGRESS},
        'original_ledgers_read_only':True,'cpu_migration_advances_global_training_tip':False}


def cpu_ledger_row(report,path):
    return {'job_id':report['job_id'],'report':{'path':str(path),'sha256':sha(path)},
        'registration_sha256':report['registration_sha256'],'plan_sha256':c.fingerprint(report['plan']),
        'elapsed_wall_seconds':report['elapsed_wall_seconds'],'cleanup_verified':report.get('cleanup_verified'),
        'state':report['state'],'training_resume_authorized':False}


def post_audit(client,spec,context,record_basic=None):
    cuda=context['cuda'];constants=cuda.audit_constants(spec)
    first=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2)
    if record_basic is not None:record_basic(first)
    try:metadata=cuda.remote_json(client,cuda.COMMON+r'''
import base64
p=pathlib.Path(c['cwd'])/'return-migration-result.json'
raw=content(p,2*1024**2) if p.exists() else None
print(json.dumps({'result_raw_base64':None if raw is None else base64.b64encode(raw).decode(),
 'result_sha256':None if raw is None else hashlib.sha256(raw).hexdigest()}))
''',constants,timeout=20,limit=3*1024**2)
    except Exception as error:metadata={'metadata_error_type':type(error).__name__}
    try:
        second=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20,limit=2*1024**2)
        return {'cleanup_observations':[first,second],**metadata}
    except Exception as error:return {'cleanup_observations':[first],'fresh_cleanup_error_type':type(error).__name__,**metadata}


def validate_execution(report,*,context):
    unchanged(context);cuda=context['cuda'];guard=context['guard'];job=report.get('job_id');c.staged_source_path(job)
    data=report['spec'];command=dict(data['command']);command['arguments']=tuple(command['arguments'])
    command['readonly_file_pins']=tuple(tuple(v) for v in command['readonly_file_pins'])
    spec=guard.JobSpec(**{**data,'command':guard.ReviewedCommand(**command),'policy':guard.GuardPolicy(**data['policy'])})
    policy=guard.GuardPolicy(mode='cpu',max_runtime_seconds=900,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3,
        shared_authorized_ref='user:2026-10-16-sharing-performance-development')
    c.require(spec.job_id==job and spec.cwd==c.ROOT+'/'+job and spec.approved_root==c.ROOT and spec.own_uid==1015
        and spec.policy==policy and spec.gpu_uuid is None and spec.guardian_sha256==c.CPU_GUARD[1]
        and spec.command.entrypoint_sha256==context['registration']['sources']['helper']['sha256']
        and report.get('registration_sha256')==REGISTRATION_SHA and report.get('plan')==context['plan']
        and type(report.get('exit_code')) is int and report['exit_code']==0 and report.get('ssh_connection_closed') is True
        and report.get('old_ledgers_unchanged') is True and report.get('backend_owner_cleared_after_actual_cleanup') is True,
        'actual_closed_cpu_profile_required')
    cwd=spec.cwd;pins=context['registration']['sources'];docs=documents(context)
    reference=c.module(PROJECT,c.REFERENCE,'_lab_return_verified_recipe_reference')
    expected_pins=tuple((cwd+'/'+name,c.digest(raw)) for name,raw in docs.items())+reference.TRANSACTION_FILE_PINS+tuple(
        (row['path'],row['sha256']) for row in context['plan']['target_inputs'].values())
    expected=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
        entrypoint=cwd+'/migrate-dfine-lab-return-checkpoint.py',entrypoint_sha256=pins['helper']['sha256'],
        arguments=('--execute','--plan-sha256',c.fingerprint(context['plan']),'--contract-sha256',pins['contract']['sha256'],
            '--source-sha256',pins['helper']['sha256']),readonly_file_pins=expected_pins,review_ref='reviewed_fixed_qualified_tip_return_cpu_state_equality')
    c.require(spec.command==expected and spec.guardian_path==cwd+'/lab_owned_worker_reap_guard.py'
        and report.get('source_pins')==context['source_pins'] and type(report.get('elapsed_wall_seconds')) in (int,float)
        and __import__('math').isfinite(report['elapsed_wall_seconds']) and report['elapsed_wall_seconds']>0,'exact_reviewed_cpu_recipe_and_cost_required')
    audits=report['post_exit_audit']['cleanup_observations'];c.require(type(audits) is list and len(audits)==2,'two_actual_cleanup_observations_required')
    previous=None
    for row in audits:
        c.require(cuda.evaluate_cleanup(row,spec).get('cleanup_verified') is True
            and row.get('receipt',{}).get('state')=='worker_succeeded' and row['receipt'].get('worker_cleanup_verified') is True
            and row['receipt'].get('max_runtime_seconds',900)==900
            and (previous is None or row['observed_monotonic']>previous),'fresh_actual_cpu_cleanup_required')
        previous=row['observed_monotonic']
    import base64
    raw=base64.b64decode(report['post_exit_audit']['result_raw_base64'],validate=True)
    c.require(c.digest(raw)==report['post_exit_audit']['result_sha256'],'actual_result_raw_required')
    result=c.parse(raw);cp=c.validate_result(result,context['plan'],job)
    c.require(result['helper_sha256']==spec.command.entrypoint_sha256 and result['contract_sha256']==context['registration']['sources']['contract']['sha256'],
        'actual_cpu_result_sources_changed')
    return {'state':c.STATE,'training_run_id':c.RUN,'identity_sha256':c.IDENTITY,'durable_checkpoint':cp,
        'source_qualified_windows_report':context['plan']['source_qualification']['report'],'history':context['plan']['history'],
        'new_continuation_root':str(LOCAL_ROOT),'global_lock_identity':c.IDENTITY,'independent_parallel_training_allowed':False,
        'gpu_resume_gate':'future_registered_continuation_guard_and_actual_fresh_shared_admission',
        'training_resume_authorized':False,'rng_restored':False,'future_training_bitwise_identity_claimed':False}


def validate_success(report,*,context):
    """Replay actual closed raw/claim; mutable latest may have advanced later."""
    job=report.get('job_id');c.staged_source_path(job);path=QA/(job+'.json')
    raw=c.read(PROJECT,(str(path),sha(path)),4*1024**2)
    c.require(c.parse(raw)==report and report.get('state')==c.STATE,'actual_retained_success_report_required')
    recipe=c.fingerprint({'registration':REGISTRATION_SHA,'plan':context['plan']})
    claim=LOCAL_ROOT/'claims'/(recipe+'.json');claim_raw=c.read(PROJECT,(str(claim),sha(claim)),65536)
    c.require(c.parse(claim_raw)=={'job_id':job,'state':'reserved_never_reset'},'actual_exclusive_claim_required')
    proof=validate_execution(report,context=context)
    c.require(report.get('qualification')==proof,'retained_qualification_changed')
    ledger_path=LOCAL_ROOT/'run.json';ledger=c.parse(c.read(PROJECT,(str(ledger_path),sha(ledger_path)),4*1024**2))
    c.require(all(ledger.get(k)==v for k,v in ledger_anchor(context).items())
        and ledger.get('binding_migration_attempts')==[cpu_ledger_row(report,path)]
        and type(ledger.get('training_attempts')) is list,'continuation_history_or_cpu_cost_changed')
    if context['plan']['purpose']!=c.PURPOSE:
        staged=c.validate_staged_cpu_report(report,guard=context['guard'],expected_parent_sha256=sha(__file__),
            expected_contract_sha256=context['registration']['sources']['contract']['sha256'],
            expected_helper_sha256=context['registration']['sources']['helper']['sha256'])
        c.require(staged['durable_checkpoint']==proof['durable_checkpoint'],'staged_CPU_proof_mismatch')
    return {**proof,'cpu_report':{'path':str(path),'sha256':c.digest(raw)},'elapsed_wall_seconds':report['elapsed_wall_seconds']}


def upload_source(sftp,context,cwd):
    """One captured source FD, actual SID and SHA; no checkpoint deserialization."""
    source=Path(context['plan']['source_checkpoint']['path']);guard=context['windows_context']['parent_guard'];started=time.monotonic();total=0
    info=source.lstat();identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    c.require(info.st_nlink==1 and info.st_size==context['plan']['source_checkpoint']['bytes'] and not source.is_symlink() and not getattr(info,'st_file_attributes',0)&0x400,'plain_owned_windows_source_required')
    expected_sid=c.parse(context['source_raw'])['gpu_stage']['owner_sid'];digestor=hashlib.sha256();sftp.mkdir(cwd+'/input',mode=0o700)
    with source.open('rb',buffering=0) as stream,sftp.file(cwd+'/input/windows-source.pth','wx') as target:
        c.require(identity(os.fstat(stream.fileno()))==identity(info) and guard._stream_owner_sid(stream)==expected_sid,'source_fd_owner_changed')
        while True:
            c.require(time.monotonic()-started<=330,'bounded_upload_deadline')
            block=stream.read(1024**2)
            if not block:break
            digestor.update(block);target.write(block);total+=len(block)
            delay=total/(64*1024**2)-(time.monotonic()-started)
            if delay>0:time.sleep(delay)
            context['windows_context']['runtime'].check_host(context['windows_context']['runtime'].host_resources(LOCAL_ROOT))
        c.require(identity(os.fstat(stream.fileno()))==identity(info) and guard._stream_owner_sid(stream)==expected_sid,'source_fd_identity_changed_after')
    sftp.chmod(cwd+'/input/windows-source.pth',0o600)
    c.require(total==context['plan']['source_checkpoint']['bytes'] and digestor.hexdigest()==context['plan']['source_checkpoint']['sha256'] and identity(source.lstat())==identity(info),'source_upload_bytes_changed')
    return {'bytes':total,'sha256':digestor.hexdigest(),'elapsed_wall_seconds':time.monotonic()-started,'rate_limit_bytes_per_second':64*1024**2}


def execute():
    context=prepare();cuda=context['cuda'];guard=context['guard'];windows=context['windows_context']
    # These are the SAME original f0 controller.lock and common local GPU mutex
    # used by Windows TRAIN, not new UUID locks that could permit parallelism.
    with windows['migration'].same_lab_run_lock(),windows['support'].execution_lock():
        unchanged(context,current=True);QA.mkdir(parents=True,exist_ok=True);LOCAL_ROOT.mkdir(parents=True,exist_ok=True)
        ledger_path=LOCAL_ROOT/'run.json'
        if ledger_path.exists():raise FileExistsError('lab_return_migration_retained_ledger_requires_replay_not_retry')
        claims=LOCAL_ROOT/'claims';claims.mkdir(exist_ok=True);recipe=c.fingerprint({'registration':REGISTRATION_SHA,'plan':context['plan']})
        job=str(uuid4());cwd=c.ROOT+'/'+job
        with (claims/(recipe+'.json')).open('x') as stream:json.dump({'job_id':job,'state':'reserved_never_reset'},stream)
        ledger={**ledger_anchor(context),'active_protected_job_id':job,'binding_migration_attempts':[],'training_attempts':[]}
        with ledger_path.open('xb') as stream:stream.write(c.canonical(ledger));stream.flush();os.fsync(stream.fileno())
        path=QA/(job+'.json');started=time.time();report={'job_id':job,'state':'not_qualified','plan':context['plan'],
            'registration_sha256':REGISTRATION_SHA,'source_pins':context['source_pins'],'execution_attempted':False,'cleanup_verified':None,
            'global_run_lock_identity':c.IDENTITY,'training_resume_authorized':False,'old_ledgers_unchanged':None}
        save(path,report);save(LOCAL_ROOT/'owner.json',{'active_protected_job_id':job,'training_run_id':c.RUN,'global_lock_identity':c.IDENTITY,'report_path':str(path)})
        client=sftp=channel=spec=None
        try:
            registry=context['backend_owner'];kwargs={'expected_sid':context['registry_expected_sid'],'sid_reader':context['registry_sid_reader']}
            tip,tip_sha=registry.require_latest(PROJECT,expected_source_report_sha256=context['plan']['source_qualification']['report']['sha256'],expected_payload_sha256=context['plan']['source_checkpoint']['sha256'],
                progress={k:context['plan'][k] for k in c.PROGRESS},requested_backend='lab_cuda',**kwargs)
            active={'backend':'lab_cuda','attempt_id':job,'parent_source_sha256':sha(__file__),'registration_sha256':REGISTRATION_SHA}
            selected={**tip,'revision':tip['revision']+1,'previous_sha256':tip_sha,'selected_backend':'lab_cuda','active':active}
            registry.compare_exchange(PROJECT,tip_sha,selected,locks_held=True,**kwargs);context['backend_owner_active']=active
            report['backend_owner_active']=active;save(path,report)
            client=cuda.connect()
            c.require(cuda.remote_json(client,cuda.SETUP)=={'own_uid':1015,'root':c.ROOT,'python_sha256':cuda.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True},'actual_linux_runtime_platform_changed')
            sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
            def upload(name,raw):
                with sftp.file(cwd+'/'+name,'wx') as stream:stream.write(raw)
                sftp.chmod(cwd+'/'+name,0o600)
            guard_path=cwd+'/lab_owned_worker_reap_guard.py';upload('lab_owned_worker_reap_guard.py',c.read(PROJECT,c.CPU_GUARD,512*1024))
            constants={'guard_path':guard_path,'guard_sha256':c.CPU_GUARD[1],'runtime':cuda.RUNTIME,'evidence':context['preparation'],
                'finalizer':context['finalizer'],'lock_sha256':cuda.LOCK_SHA,'input_sha256':cuda.INPUT_SHA,'installer_sha256':cuda.INSTALLER_SHA,
                'python_sha256':cuda.PYTHON_SHA,'pins':[[guard_path,c.CPU_GUARD[1]],[cuda.PYTHON,cuda.PYTHON_SHA],*context['preparation']['preparation_pins']]}
            preflight=cuda.remote_json(client,cuda.PREFLIGHT,constants)
            c.require(asdict(cuda.registration_from_preflight(preflight,context['preparation'],context['finalizer']))==context['plan']['runtime_registration'],
                'actual_destination_runtime_registration_changed')
            policy=guard.GuardPolicy(mode='cpu',max_runtime_seconds=900,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3,
                shared_authorized_ref='user:2026-10-16-sharing-performance-development')
            baseline=cuda.typed_snapshot(preflight['baseline']);current=cuda.typed_snapshot(preflight['current'])
            c.require(not guard.pressure_reasons(baseline,current,policy,gpu_uuid=None,now=preflight['observed_monotonic']),'fresh_host_cpu_headroom_required')
            report['source_upload']=upload_source(sftp,context,cwd)
            docs=documents(context)
            for name,raw in docs.items():upload(name,raw)
            upload('migrate-dfine-lab-return-checkpoint.py',HELPER.read_bytes());reference=c.module(PROJECT,c.REFERENCE,'_lab_return_transaction_metadata')
            pins=tuple((cwd+'/'+name,c.digest(raw)) for name,raw in docs.items())+reference.TRANSACTION_FILE_PINS+tuple(
                (row['path'],row['sha256']) for row in context['plan']['target_inputs'].values())
            command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
                entrypoint=cwd+'/migrate-dfine-lab-return-checkpoint.py',entrypoint_sha256=context['registration']['sources']['helper']['sha256'],
                arguments=('--execute','--plan-sha256',c.fingerprint(context['plan']),'--contract-sha256',context['registration']['sources']['contract']['sha256'],
                    '--source-sha256',context['registration']['sources']['helper']['sha256']),readonly_file_pins=pins,review_ref='reviewed_fixed_qualified_tip_return_cpu_state_equality')
            spec=guard.JobSpec(job_id=job,own_uid=1015,approved_root=c.ROOT,cwd=cwd,guardian_path=guard_path,guardian_sha256=c.CPU_GUARD[1],command=command,policy=policy)
            upload('spec.json',c.canonical(asdict(spec)));report.update(spec=asdict(spec),execution_attempted=True);save(path,report);unchanged(context,current=True)
            channel=client.get_transport().open_session(timeout=10);channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015',
                'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',*guard.systemd_launch_arguments(spec,cwd+'/spec.json')]))
            start=last=time.monotonic();channel.sendall(b'lease\n');discarded=0
            while not channel.exit_status_ready() and time.monotonic()-start<935:
                if time.monotonic()-last>=.5:channel.sendall(b'lease\n');last=time.monotonic()
                if channel.recv_ready():discarded+=len(channel.recv(65536))
                if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
                c.require(discarded<=1024**2,'bounded_guard_output_required');time.sleep(.05)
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
                        def basic(audit):
                            report['basic_post_exit_audit']=audit;report.update(cuda.evaluate_cleanup(audit,spec));save(path,report)
                        report['post_exit_audit']=post_audit(client,spec,context,record_basic=basic)
                        report.update(cuda.evaluate_cleanup(report['post_exit_audit']['cleanup_observations'][-1],spec))
                    else:
                        audit=cuda.remote_json(client,cuda.NO_LAUNCH_AUDIT,cuda.no_launch_constants(job,context['finalizer_report']))
                        report['no_launch_audit']=audit;report.update(cuda.evaluate_no_launch(audit,job,execution_attempted=False))
                except BaseException as error:report['audit_error_type']=type(error).__name__
                finally:
                    try:client.close();report['ssh_connection_closed']=True
                    except Exception:report['ssh_connection_closed']=False
            try:unchanged(context,current=True);report['old_ledgers_unchanged']=True
            except BaseException:report['old_ledgers_unchanged']=False
            if report.get('cleanup_verified') is True and context.get('backend_owner_active') is not None:
                try:
                    current,tip_sha=context['backend_owner'].read(PROJECT,**kwargs)
                    c.require(current['active']==context['backend_owner_active'],'actual_own_registry_record_required')
                    ended={**current,'revision':current['revision']+1,'previous_sha256':tip_sha,'active':None}
                    context['backend_owner'].compare_exchange(PROJECT,tip_sha,ended,locks_held=True,cleanup_verified=True,**kwargs)
                    context['backend_owner_active']=None;report['backend_owner_cleared_after_actual_cleanup']=True
                except BaseException as error:report['backend_owner_clear_error_type']=type(error).__name__
            report['elapsed_wall_seconds']=time.time()-started
            try:proof=validate_execution(report,context=context);report['state']=c.STATE;report['qualification']=proof
            except BaseException as error:report['qualification_error_type']=type(error).__name__
            save(path,report)
            try:
                ledger['binding_migration_attempts']=[cpu_ledger_row(report,path)]
                ledger['active_protected_job_id']=None if report.get('cleanup_verified') is True else job
                save(ledger_path,ledger)
            except BaseException as error:
                report['state']='not_qualified';report.pop('qualification',None)
                report['continuation_ledger_error_type']=type(error).__name__;save(path,report)
            save(LOCAL_ROOT/'owner.json',{'active_protected_job_id':None if report.get('cleanup_verified') is True else job,
                'training_run_id':c.RUN,'global_lock_identity':c.IDENTITY,'report':{'path':str(path),'sha256':sha(path)},
                'elapsed_wall_seconds':report['elapsed_wall_seconds'],'state':report['state'],'old_ledgers_modified':False})
        return {'state':report['state'],'job_id':job,'report':{'path':str(path),'sha256':sha(path)},'training_resume_authorized':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:return 0
    try:value=execute();print(json.dumps(value));return 0 if value['state']==c.STATE else 2
    except BaseException as error:print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__}));return 2


if __name__=='__main__':raise SystemExit(main())
