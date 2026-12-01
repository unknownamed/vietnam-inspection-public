"""Fixed protected read-only LAB800 download. Root explicitly opts in; no model."""
from __future__ import annotations
import argparse,hashlib,json,os,re,sys,time
from pathlib import Path
from types import ModuleType
from uuid import uuid4
from dataclasses import asdict

PROJECT=Path(__file__).resolve().parents[1]
CORE=PROJECT/'mnc_harness/dfine_lab800_checkpoint_transfer_v2.py'
CORE_SHA='8ad41890f191ca1d598f82df619221494c5b387696842793bb4a42c6697db19c'
WORKER=PROJECT/'tools/download-dfine-lab800-checkpoint-v2.py'
WORKER_SHA='591b8c4cf23c99bc1a95c788a5afdec7acafcead0a40369ade711d9b34403a76'
ROOT=PROJECT/'runtime/dfine-lab800-checkpoint-transfer-v2'
QA=PROJECT/'qa-output/dfine-lab800-checkpoint-transfer-v2'
c=None

def load_contract():
    global c
    if CORE_SHA is None or WORKER_SHA is None:raise ValueError('lab800_transfer_registration_pending')
    raw=CORE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CORE_SHA:raise ValueError('lab800_transfer_contract_changed')
    c=ModuleType('_fixed_LAB800_transfer_contract');c.__file__=str(CORE);sys.modules[c.__name__]=c;exec(compile(raw,str(CORE),'exec'),c.__dict__)
    c.read(WORKER,256*1024,WORKER_SHA);return c

def save(path,value):
    path=Path(path);temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp');c.write_new(temporary,value);temporary.replace(path)

def sha(path):return c.digest(c.read(path,32*1024**2))

def verify_base_and_dependencies(old):
    # Read-only exact base Python/DLL and already-installed SSH dependency pins.
    for relative,pin in old.SOURCES.items():c.read(PROJECT/relative,2*1024**2,pin)
    c.require(old.PYTHON==Path(sys.base_prefix)/'python.exe' and sha(old.PYTHON)==old.PYTHON_SHA,'direct_base_python_changed')
    c.require({p.name for p in old.PYTHON.parent.glob('*.dll')}==set(old.DLLS)
        and all(sha(old.PYTHON.parent/name)==pin for name,pin in old.DLLS.items()),'base_DLLs_changed')
    deps=c.parse(c.read(old.DEPENDENCIES,256*1024,old.DEPENDENCIES_SHA))
    c.require({r['name']:r['version'] for r in deps['packages']}==old.VERSIONS
        and sha(PROJECT/'requirements/dfine-parent-ssh.lock.txt')==deps['ssh_lock_sha256']
        and sha(PROJECT/'qa-output/dfine-parent-ssh-install.json')==deps['install_report_sha256'],'parent_dependencies_changed')


def prepare():
    load_contract();context=c.prepare();old=c.load(c.PREVIOUS_PARENT,'_LAB800_old_transfer_dependency_metadata')
    verify_base_and_dependencies(old)
    context['source_pins'].update({str(CORE):CORE_SHA,str(WORKER):WORKER_SHA,str(Path(__file__).resolve()):sha(Path(__file__)),
        **{str(PROJECT/p):pin for p,pin in old.SOURCES.items()}})
    context['old']=old;return context

def request(context,job):
    return {'schema_version':1,'purpose':c.PURPOSE,'job_id':job,'parent_sha256':sha(Path(__file__)),
        'contract_sha256':CORE_SHA,'worker_sha256':WORKER_SHA,'source_registration':context['source_registration'],
        'transfer_context':context['transfer_context'],'source_pins':context['source_pins'],
        'prepared_metadata':c.metadata_document(context),'metadata_route':c.METADATA_ROUTE}

def owned_child_context(value):
    """The owned -I -S child never invokes the .venv-only historical assembler."""
    load_contract()
    c.require(value.get('metadata_route')==c.METADATA_ROUTE and value.get('parent_sha256')==sha(Path(__file__))
        and value.get('contract_sha256')==CORE_SHA and value.get('worker_sha256')==WORKER_SHA,'prepared_request_source_changed')
    document=c.verify_prepared_metadata(value['prepared_metadata'])
    c.require(document['source_pins'].get(str(CORE))==CORE_SHA and document['source_pins'].get(str(WORKER))==WORKER_SHA
        and document['source_pins'].get(str(Path(__file__).resolve()))==sha(Path(__file__)),'owned_child_source_manifest_required')
    context={**document,'old':c.load(c.PREVIOUS_PARENT,'_LAB800_v2_owned_child_dependencies')}
    verify_base_and_dependencies(context['old'])
    c.require(value==request(context,value['job_id']),'fixed_prepared_request_changed')
    return context


def profile(context):
    return {'purpose':c.PURPOSE,'source_registration':context['source_registration'],'bootstrap_repair':context['bootstrap_repair'],'contract_sha256':CORE_SHA,'worker_sha256':WORKER_SHA,
        'remote_CPU_guard_sha256':c.CPU_GUARD[1],'remote_CPU_seconds':c.REMOTE_SECONDS,'parent_seconds':c.PARENT_SECONDS,
        'stream_seconds':c.TIMEOUT,'local_CPU_count':4,'local_job_memory_max_bytes':c.JOB_MEMORY,'remote_CPU_count':4,
        'remote_RAM_bytes':8*1024**3,'remote_host_reserve_bytes':32*1024**3,'remote_memory_PSI_max':.5,'remote_lease_seconds':5,
        'local_host_reserve_bytes':c.t.HOST_RESERVE,'disk_reserve_bytes':c.t.DISK_RESERVE,'rate_limit_bytes_per_second':c.RATE,
        'checkpoint_deserialization_allowed':False,'migration_authorized':False,'same800_registry_relabelled':False}

def remote_spec(context,job,guard,cuda):
    cwd=cuda.ROOT+'/'+job;raw=c.canonical({'job_id':job,'transfer_context':context['transfer_context'],'source_registration':context['source_registration']})
    return guard.JobSpec(job_id=job,approved_root=cuda.ROOT,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_owned_worker_reap_guard.py',
        guardian_sha256=c.CPU_GUARD[1],policy=guard.GuardPolicy(shared_authorized_ref='user:2026-10-16-protected-qualified-LAB800-local-return',
            mode='cpu',max_runtime_seconds=c.REMOTE_SECONDS,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3),
        command=guard.ReviewedCommand(python_executable=cuda.PYTHON,python_sha256=cuda.PYTHON_SHA,
            entrypoint=cwd+'/lab800-byte-worker.py',entrypoint_sha256=WORKER_SHA,arguments=('--remote-hash','--context-sha256',c.digest(raw)),
            readonly_file_pins=((cwd+'/remote-context.json',c.digest(raw)),(cwd+'/lab_owned_worker_reap_guard.py',c.CPU_GUARD[1])),
            review_ref='fixed-original-qualified800-FD-byte-hash-only-no-model-no-CUDA'))

def validate_remote(leaf,context,*,require_success=True):
    old=context['old'];cuda=c.load(('tools/run-lab-cuda-smoke.py',old.SOURCES['tools/run-lab-cuda-smoke.py']),'_LAB800_verify_transport')
    g=c.load(c.CPU_GUARD,'_LAB800_verify_CPU_guard');utility=c.load(c.UTILITY,'_LAB800_verify_cleanup')
    job=leaf['remote_guard_job_id'];spec=utility.reconstruct(leaf['remote_spec'],g)
    c.require(asdict(spec)==asdict(remote_spec(context,job,g,cuda)),'fixed_remote_spec_required')
    audits=leaf.get('remote_audits');c.require(type(audits) is list and len(audits)==2,'two_fresh_remote_cleanups_required')
    for audit in audits:
        receipt=audit.get('receipt') or {}
        c.require(utility.cleanup(cuda,audit,spec).get('cleanup_verified') is True
            and receipt.get('state') in {'worker_succeeded','worker_failed','worker_timeout','resource_pressure_stop_ours_first',
                'guardian_evidence_or_worker_failed','guardian_interrupted','guardian_failed_before_start','admission_denied',
                'ssh_lease_missing_before_start','ssh_lease_invalid_before_start','ssh_lease_pipe_closed','ssh_lease_invalid','ssh_lease_expired'}
            and receipt.get('worker_cleanup_verified') is True and receipt.get('policy_sha256')==spec.policy.fingerprint
            and receipt.get('guardian_sha256')==c.CPU_GUARD[1] and receipt.get('job_id')==job,'typed_remote_CPU_success_required')
        if require_success:c.require(receipt.get('state')=='worker_succeeded' and type(receipt.get('worker_exit_code')) is int
            and receipt['worker_exit_code']==0,'successful_remote_CPU_worker_required')
        guardian=g.ProcessIdentity(**receipt['guardian']);worker=g.ProcessIdentity(**receipt['worker'])
        keys={tuple(row) for row in receipt.get('owned_identity_keys',[])}
        c.require(guardian.uid==worker.uid==1015 and guardian.cwd==worker.cwd==spec.cwd and guardian.cgroup==worker.cgroup
            and guardian.cgroup.endswith('/'+spec.unit) and '/user-1015.slice/' in guardian.cgroup
            and worker.pid==worker.pgid and guardian.pid!=worker.pid and guardian.key in keys and worker.key in keys,'remote_actual_worker_identity_required')
        for name in ('kernel_control_initial','kernel_control_last','kernel_control_cleanup'):
            value=dict(receipt[name]);value['members']=tuple(value['members'])
            value['cpu_affinities']=tuple((pid,tuple(cores)) for pid,cores in value['cpu_affinities'])
            value['nice_values']=tuple(tuple(v) for v in value['nice_values'])
            value['member_identities']=tuple(g.ProcessIdentity(**v) for v in value.get('member_identities',()))
            value['retired_members']=tuple(value.get('retired_members',()))
            actual=g.CgroupEvidence(**value)
            c.require(not g._control_reasons(actual,spec.policy,now=actual.observed_monotonic,expected_unit=spec.unit,expected_main_pid=guardian.pid)
                and actual.path==guardian.cgroup and set(actual.members)=={v.pid for v in actual.member_identities},'remote_actual_kernel_controls_required')
            for member in actual.member_identities:
                c.require(member.key in keys and member.uid==1015 and member.cwd==spec.cwd and member.cgroup==actual.path,'remote_actual_member_required')
    stamps=[a.get('observed_monotonic') for a in audits]
    snapshots=[a.get('snapshot',{}).get('observed_monotonic') for a in audits]
    c.require(all(type(v) in (int,float) and c.math.isfinite(v) for v in [*stamps,*snapshots])
        and stamps[1]>stamps[0] and snapshots[1]>snapshots[0],'two_distinct_fresh_remote_cleanups_required')
    return spec

def validate_success(report,*,context):
    x=context;c.unchanged(x)
    c.require(type(report) is dict and report.get('state')=='LAB800_checkpoint_bytes_and_owned_cleanup_verified'
        and report.get('profile')==profile(x) and report.get('parent_source_sha256')==sha(Path(__file__))
        and report.get('worker_sha256')==WORKER_SHA and report.get('overall_verified') is True
        and report.get('cleanup_verified') is True and type(report.get('remaining_processes')) is int and report['remaining_processes']==0
        and report.get('source_pins_unchanged') is True and report.get('source_histories_unchanged') is True
        and report.get('job_memory_max_bytes')==c.JOB_MEMORY and report.get('job_assigned_before_resume') is True
        and report.get('breakaway_allowed') is False and type(report.get('exit_code')) is int and report['exit_code']==0
        and report.get('transfer-failure.json') is None and type(report.get('elapsed_wall_seconds')) in (int,float)
        and c.math.isfinite(report['elapsed_wall_seconds']) and report['elapsed_wall_seconds']>0,'complete_local_owned_receipt_required')
    artifact=report['transfer-result.json'];leaf=artifact['value'];cwd=ROOT/report['job_id']
    c.require(str(cwd)==report.get('cwd') and artifact.get('path')==str(cwd/'transfer-result.json')
        and artifact.get('sha256')==c.digest(c.canonical(leaf)),'actual_leaf_raw_binding_required')
    c.require(leaf.get('parent_metadata_route')==c.METADATA_ROUTE
        and leaf.get('prepared_metadata_sha256')==c.digest(c.canonical(c.metadata_document(x))),'actual_prepared_metadata_handoff_required')
    published=c.validate_leaf(leaf,x);validate_remote(leaf,x)
    before=leaf.get('native_controls_before');after=leaf.get('native_controls_after')
    c.require(type(before) is dict and before==after and before.get('pid')==report.get('pid')
        and before.get('owner_sid')==report.get('owner_sid') and before.get('process_created_filetime')==report.get('process_created_filetime')
        and before.get('cpu_count')==4 and before.get('cpu_affinity_mask')==report['controls']['cpu_affinity_mask']
        and before.get('priority_class')=='BELOW_NORMAL' and before.get('job_memory_max_bytes')==c.JOB_MEMORY
        and report['controls']['cpu_count']==4 and report['controls']['priority_class']=='BELOW_NORMAL','actual_native_owner_required')
    members=report.get('observed_owned_members');c.require(type(members) is list and bool(members)
        and all(set(v)=={'pid','owner_sid','process_created_filetime'} and type(v['pid']) is int and v['pid']>0
            and type(v['process_created_filetime']) is int and v['process_created_filetime']>0 and v['owner_sid']==report['owner_sid'] for v in members)
        and any(v['pid']==report['pid'] and v['process_created_filetime']==report['process_created_filetime'] for v in members),'actual_member_history_required')
    st=c.plain(published['path']).lstat();c.require(c.t.stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==c.PAYLOAD_BYTES
        and list(c.key(st))==published['identity'],'published_file_changed')
    return {'published':published,'source_checkpoint':x['source_checkpoint'],'source_report':x['source_report'],
        'b62_terminal_report':x['b62_terminal_report'],'closed_three_row_history':x['closed_three_row_history'],
        'source_registration':x['source_registration'],'cleanup_verified':True,'checkpoint_deserialized':False,
        'training_resume_authorized':False,'binding_migrated':False,'transfer_elapsed_wall_seconds':report['elapsed_wall_seconds']}

def owner_cleanup_authorized(report,context):
    if report.get('cleanup_verified') is not True or report.get('remaining_processes')!=0:return False
    if report.get('execution_attempted') is False:return True
    leaf=(report.get('transfer-result.json') or report.get('transfer-failure.json') or {}).get('value') or {}
    if leaf.get('ssh_connection_closed') is not True or leaf.get('remote_cleanup_verified') is not True:return False
    try:validate_remote(leaf,context,require_success=False)
    except (ValueError,KeyError,TypeError):return False
    return True

def execute_owned(job,cwd,x,controls,job_factory,members):
    path=QA/(job+'.json');started=time.monotonic();child=None;history={};interruption=None
    report={'schema_version':1,'job_id':job,'cwd':str(cwd),'profile':profile(x),'state':'created_not_connected','execution_attempted':False,
        'cleanup_verified':None,'overall_verified':False,'parent_source_sha256':sha(Path(__file__)),'worker_sha256':WORKER_SHA,
        'job_memory_max_bytes':c.JOB_MEMORY,'checkpoint_deserialized':False,'gpu_used':False}
    def observe():
        values=members.observe_job_members(child);members.remember_members(history,values)
        report['observed_owned_members']=[v.value() for _,v in sorted(history.items())];save(path,report);return values
    save(path,report)
    try:
        c.check_host(c.host_resources(cwd),remaining=c.PAYLOAD_BYTES,admission=True)
        c.require(not c.plain(x['transfer_context']['plan']['payload']['local_destination']).exists(),'existing_payload_preserved')
        c.write_new(cwd/'request.json',request(x,job));child=job_factory();env=controls.environment(cwd);env['CUDA_VISIBLE_DEVICES']=''
        child.start([str(x['old'].PYTHON),'-I','-S','-B',str(WORKER),'--execute','--request-sha256',sha(cwd/'request.json')],env,cwd,c.JOB_MEMORY//1024**2)
        report.update(child.evidence);report['controls']=controls.own_controls(child)
        c.require(child.evidence['pid'] in {v.pid for v in observe()},'suspended_leader_missing')
        owner={k:child.evidence[k] for k in ('pid','owner_sid','process_created_filetime','job_assigned_before_resume','breakaway_allowed')}
        owner.update(job_id=job,job_memory_max_bytes=c.JOB_MEMORY,cpu_affinity_mask=report['controls']['cpu_affinity_mask'],priority_class_value=report['controls']['priority_class_value'])
        c.write_new(cwd/'owner-context.json',owner);child.resume();report.update(state='running_readonly_transfer',execution_attempted=True);save(path,report)
        deadline=time.monotonic()+c.PARENT_SECONDS
        while True:
            code=child.poll()
            if code is not None:report['exit_code']=code;break
            c.require(time.monotonic()<=deadline,'private_job_timeout');observe();c.check_host(c.host_resources(cwd));time.sleep(.1)
        c.require(code==0,'worker_failed')
    except BaseException as error:
        report.update(error_type=type(error).__name__,error_code=str(error) if type(error) is ValueError and re.fullmatch('(?:lab800_transfer|checkpoint_transfer)_[a-zA-Z0-9_]+',str(error)) else None)
        if isinstance(error,(KeyboardInterrupt,SystemExit)):interruption=error
    finally:
        try:
            if child is not None and child.job:observe()
        except BaseException as error:report['final_member_observation_error_type']=type(error).__name__
        try:report.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
        except BaseException as error:report.update(cleanup_verified=False,cleanup_error_type=type(error).__name__)
        for name in ('transfer-result.json','transfer-failure.json'):
            try:
                if (cwd/name).exists():raw=c.read(cwd/name,4*1024**2);report[name]={'path':str(cwd/name),'sha256':c.digest(raw),'value':c.parse(raw)}
            except BaseException as error:report[name+'_readback_error_type']=type(error).__name__
        try:
            c.unchanged(x);report['source_pins_unchanged']=True
            report['source_histories_unchanged']=(c.digest(c.read(PROJECT/'runtime/dfine-lab-return-continuation-v1/training-run.json'))==c.HISTORY[1]
                and c.digest(c.read(PROJECT/'runtime/dfine-windows-training-v2/run.json'))==x['source_registration']['Windows_seven_row_history']['sha256'])
        except BaseException as error:report.update(source_pins_unchanged=False,source_readback_error_type=type(error).__name__)
        report['elapsed_wall_seconds']=time.monotonic()-started
        report.update(state='LAB800_checkpoint_bytes_and_owned_cleanup_verified',overall_verified=True)
        try:
            c.require('error_type' not in report and 'final_member_observation_error_type' not in report,'attempt_failed');validate_success(report,context=x)
        except BaseException as error:report.update(state='LAB800_checkpoint_transfer_not_qualified',overall_verified=False,validation_error_type=type(error).__name__)
        report['elapsed_wall_seconds']=time.monotonic()-started;save(path,report)
    if interruption is not None:raise interruption
    return report,path

def execute():
    x=prepare();old=x['old'];returned=x['base_context']['return_context'];win=returned['windows_context'];owner=returned['backend_owner']
    access={'expected_sid':returned['registry_expected_sid'],'sid_reader':returned['registry_sid_reader']}
    controls=c.load(('tools/run-patchcore-local-feature-smoke-v3.py',old.SOURCES['tools/run-patchcore-local-feature-smoke-v3.py']),'_LAB800_owned_controls')
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness import local_gpu_job as members
    with win['migration'].same_lab_run_lock(),win['support'].execution_lock():
        c.unchanged(x);live=PROJECT/'runtime/dfine-lab-return-continuation-v1/training-run.json'
        c.require(c.digest(c.read(live))==c.HISTORY[1],'actual_three_row_idle_history_required')
        c.require(c.digest(c.read(PROJECT/'runtime/dfine-windows-training-v2/run.json'))==x['source_registration']['Windows_seven_row_history']['sha256'],
            'actual_seven_row_idle_Windows_history_required')
        current,pin=owner.require_latest(PROJECT,expected_source_report_sha256=c.SOURCE[1],expected_payload_sha256=c.PAYLOAD_SHA,
            progress={k:x['source_checkpoint'][k] for k in ('updates','committed_exposures','cursor')},requested_backend='lab_cuda',**access)
        c.require(x['parent'].same_source_report(x['pressure_context'],current['latest']['source_report'],x['source_report']),'exact_registry_source_file_required')
        ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True);job=str(uuid4());cwd=ROOT/job;cwd.mkdir()
        signature=c.digest(c.canonical({'profile':profile(x),'parent_sha256':sha(Path(__file__))}));claim=ROOT/(signature+'.claim.json')
        c.write_new(claim,{'job_id':job,'purpose':c.PURPOSE,'reserved_never_reset':True,'started_at':time.time()})
        reservation={'backend':'lab_cuda','attempt_id':job,'parent_source_sha256':sha(Path(__file__)),'registration_sha256':signature}
        active={**current,'revision':current['revision']+1,'previous_sha256':pin,'active':reservation}
        active,active_sha=owner.compare_exchange(PROJECT,pin,active,locks_held=True,**access)
        report=None
        try:report,path=execute_owned(job,cwd,x,controls,_WindowsJob,members)
        finally:
            if report is not None and owner_cleanup_authorized(report,x):
                latest,latest_sha=owner.read(PROJECT,**access);c.require(latest==active and latest_sha==active_sha,'owner_changed_during_download')
                owner.compare_exchange(PROJECT,latest_sha,{**latest,'revision':latest['revision']+1,'previous_sha256':latest_sha,'active':None},locks_held=True,cleanup_verified=True,**access)
        return {'path':str(path),'sha256':sha(path),'job_id':job,'state':report['state'],'cleanup_verified':report.get('cleanup_verified'),'elapsed_wall_seconds':report['elapsed_wall_seconds']}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:result=execute()
    except BaseException as error:
        print(json.dumps({'state':'LAB800_transfer_failed_or_not_ready','error_type':type(error).__name__,'transfer_started':None}));return 2
    print(json.dumps(result));return 0 if result['state']=='LAB800_checkpoint_bytes_and_owned_cleanup_verified' else 1

if __name__=='__main__':raise SystemExit(main())
