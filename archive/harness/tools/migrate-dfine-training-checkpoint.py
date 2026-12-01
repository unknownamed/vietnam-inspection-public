"""Explicit protected CPU copy to a new binding/generation; default inert.

No source checkpoint, sidecar, failed report or training ledger is modified.
Model/optimizer objects and CUDA are never constructed. Only CPU weights-only
state mappings are read, compared and serialized by the reviewed new worker.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import sys
import time
import traceback
from uuid import UUID

BASE=Path('/tmp/mnc-harness-1015')
CONTRACT_SHA='dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de'
INSPECTION_HELPER_SHA='ce24df21eb16904ef9655533837093c88d2d1c9e922fa18d3cc0eac2906f62d7'
PRIMITIVES_SHA='26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a'
HISTORICAL_GUARD_SHA='baae81accdf0b78eb759f2d4a3e509cf2e6fd71c872f3830702e2ddb6392e756'
HISTORICAL_TINY_SHA='ee97eba17b9443dd1724467144eb314a58b39fcd754d99730bb6d0362f8c0a35'
_DIAGNOSTICS=None
_MONITOR=None
PHASES=('owned_cpu_admission','source_and_kernel_verified','inspection_report_verified','fresh_fit_parent_approval_verified',
    'prior_quiescence_before','original_sources_before','runtime_before','original_pair_digest_before','new_worker_binding_verified',
    'cpu_torch_import','reference_mapping_load','source_mapping_load','source_mapping_verified','prepublication_equality',
    'prepublication_attestation_published','new_generation_published','new_generation_cpu_reload','reloaded_equality_verified',
    'original_pair_digest_after','runtime_after','original_sources_after','destination_metadata_recheck','final_receipt_publication','completed')


def key(value):return (value.st_dev,value.st_ino,value.st_uid,value.st_mode,value.st_nlink,value.st_size,value.st_mtime_ns,value.st_ctime_ns)


class Diagnostics:
    """Two bounded owned files; no exception text, locals, tensor or samples."""
    def __init__(self,folder,source):
        self.folder,self.source,self.started=folder,source,time.monotonic();self.sequence=0;self.current=None;self.owned={}
    def write(self,name,value):
        if name not in ('migration-helper-phase.json','migration-helper-failure.json'):raise ValueError('checkpoint_migration_diagnostic_name_invalid')
        raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode();path=self.folder/name
        if len(raw)>4096:raise ValueError('checkpoint_migration_diagnostic_size_limit')
        if path.exists() or path.is_symlink():
            if name not in self.owned or key(path.lstat())!=self.owned[name]:raise ValueError('checkpoint_migration_unknown_diagnostic_preserved')
        temp=self.folder/(name+'.new');fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno());before=os.fstat(stream.fileno())
        if key(temp.lstat())!=key(before):raise ValueError('checkpoint_migration_diagnostic_identity_changed')
        os.replace(temp,path);self.owned[name]=key(path.lstat())
    def phase(self,name):
        if name not in PHASES or self.sequence>=len(PHASES):raise ValueError('checkpoint_migration_phase_invalid')
        self.current=name;self.sequence+=1
        self.write('migration-helper-phase.json',{'schema_version':1,'job_id':self.folder.name,'source_sha256':self.source,
            'phase':name,'sequence':self.sequence,'elapsed_wall_seconds':time.monotonic()-self.started})
    def failure(self,error):
        frames=[row for row in traceback.extract_tb(error.__traceback__) if Path(row.filename).name==Path(__file__).name]
        row=frames[-1] if frames else None;text=str(error)
        code=text if re.fullmatch('(checkpoint_migration|checkpoint_inspection|dfine|training_recovery|lab)_[a-z0-9_]{1,100}',text) else None
        self.write('migration-helper-failure.json',{'schema_version':1,'job_id':self.folder.name,'source_sha256':self.source,
            'phase':self.current,'exception_type':type(error).__name__[:64],'error_code':code,
            'source_function':None if row is None else row.name[:80],'source_line':None if row is None else row.lineno,
            'elapsed_wall_seconds':time.monotonic()-self.started,'raw_message_stored':False,
            'gpu_context_created':False,'original_files_modified':False})


def phase(name):
    if _DIAGNOSTICS is not None:_DIAGNOSTICS.phase(name)


def load_owned(path,expected,name):
    """Pure source module, verified FD; does not execute any entrypoint."""
    from types import ModuleType
    before=path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_uid!=1015 or before.st_nlink!=1
            or stat.S_IMODE(before.st_mode)!=0o600 or before.st_size>256*1024):raise ValueError('checkpoint_migration_source_owner_invalid')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(256*1024+1);last=os.fstat(stream.fileno())
    if any(key(value)!=key(before) for value in (first,last,path.lstat())) or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('checkpoint_migration_source_changed')
    module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(raw,str(path),'exec'),module.__dict__);return module


def publish(path,raw,helper):
    """Exclusive owned metadata publication and containing-directory fsync."""
    if path.exists() or path.is_symlink():raise ValueError('checkpoint_migration_existing_artifact_preserved')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if helper.read_bytes(path,limit=1024**2)!=raw:raise ValueError('checkpoint_migration_artifact_readback_changed')
    sync_directory(path.parent)


def sync_directory(path):
    directory=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(directory)
    finally:os.close(directory)


def verify_transaction_sources(contract,helper,inspector,monitor):
    verified=[]
    for name,expected in contract.TRANSACTION_FILE_PINS:
        path=Path(name);monitor.sample();inspector.ancestors(path,helper)
        before=helper.checked(path)
        if before.st_size>256*1024 or helper.hash_file(path,before)!=expected:
            raise ValueError('checkpoint_migration_transaction_source_changed')
        verified.append([name,expected])
    return verified


def file_identity(value):
    return {'device':value.st_dev,'inode':value.st_ino,'uid':value.st_uid,'mode':'%04o'%stat.S_IMODE(value.st_mode),
        'nlink':value.st_nlink,'regular_file':stat.S_ISREG(value.st_mode)}


def metadata(path,helper,contract):
    before=helper.checked(path);raw=helper.read_bytes(path,limit=16384)
    if key(before)!=key(helper.checked(path)):raise ValueError('checkpoint_migration_metadata_identity_changed')
    return {'path':str(path),'sha256':contract.digest(raw),'bytes':len(raw),'value':contract.parse(raw),
        'raw_base64':base64.b64encode(raw).decode(),'identity':file_identity(before)}


def collect_destination(selected,helper,contract):
    pointer=Path(selected['pointer_path']);folder=pointer.parent
    return {'checkpoint':{k:selected[k] for k in ('path','sha256','bytes')},'payload_bytes_reverified':True,
        'checkpoint_pointer':metadata(pointer,helper,contract),
        'checkpoint_commit':metadata(folder/selected['pointer']['commit']['path'],helper,contract),
        'checkpoint_receipt':metadata(Path(selected['receipt_path']),helper,contract)}


def install_bounded_worker_hash(worker,helper,inspector,monitor):
    """CPU-migration-only IO adapter; frozen worker/math/state stays unchanged.

    The worker's transaction hash already has64MiB/s/cache advice. Its imported
    geometry file_hash used by _verify_assets is a plain hash loop, so this
    adapter routes that separate source/COCO path through owned-FD primitives.
    """
    def bounded(path):
        path=Path(path);inspector.ancestors(path,helper);monitor.sample()
        result=helper.hash_file(path,helper.checked(path));monitor.sample();return result
    worker.file_hash=bounded


def publish_migrated_state(original,plan,worker,torch,monitor,cwd,helper,contract,*,load_checkpoint):
    """One explicit CPU state copy. Caller owns inspection/runtime/OS admission."""
    migrated,state_fingerprint=contract.rebind_state(original,plan,torch,monitor);phase('prepublication_equality')
    attestation=contract.prepublication_attestation(plan,state_fingerprint);attestation_raw=contract.canonical(attestation)
    publish(cwd/'migration-state-attestation.json',attestation_raw,helper);phase('prepublication_attestation_published')
    output=cwd/'training';output.mkdir(mode=0o700)
    def serializer(stream):
        writer=contract.BoundedWriter(stream,monitor);torch.save(migrated,writer);writer.flush();monitor.sample()
    selected=worker.publish_training_checkpoint(output,serializer,binding=plan['new_binding'],settings_sha256=plan['settings_sha256'],
        cursor=plan['cursor'],updates=plan['updates'],exposures=plan['committed_exposures'],migration_attestation_sha256=contract.digest(attestation_raw))
    phase('new_generation_published')
    selected=worker.resolve_training_checkpoint(output/'latest.checkpoint.json',expected_binding=plan['new_binding'],
        expected_settings_sha256=plan['settings_sha256'],verify_payload=True)
    destination_path=Path(selected['path']);destination_before=helper.checked(destination_path)
    phase('new_generation_cpu_reload');reloaded=load_checkpoint(destination_path,destination_before)
    equality=contract.verify_reloaded_state(original,migrated,reloaded,plan,torch,monitor)
    if torch.cuda.is_initialized() or torch.serialization.get_safe_globals()!=[]:raise ValueError('checkpoint_migration_cuda_or_safe_globals_changed')
    phase('reloaded_equality_verified');del migrated,reloaded
    return selected,equality,attestation,attestation_raw


def execute(args):
    global _MONITOR
    try:return execute_body(args)
    finally:
        if _MONITOR is not None:_MONITOR.close()


def execute_body(args):
    global _DIAGNOSTICS,_MONITOR
    cwd=Path.cwd()
    if (CONTRACT_SHA is None or sys.platform!='linux' or sys.version_info[:2]!=(3,10) or os.getuid()!=1015
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode or cwd.parent!=BASE
            or str(UUID(cwd.name))!=cwd.name or Path(args.plan)!=cwd/'migration-plan.json' or args.contract_sha256!=CONTRACT_SHA
            or len(os.sched_getaffinity(0))>4 or os.getpriority(os.PRIO_PROCESS,0)!=19
            or Path('/proc/self/oom_score_adj').read_text().strip()!='1000'):
        raise ValueError('checkpoint_migration_reviewed_owned_cpu_required')
    _DIAGNOSTICS=Diagnostics(cwd,args.source_sha256);phase('owned_cpu_admission')
    helper=load_owned(cwd/'finalize-lab-runtime-permissions.py',PRIMITIVES_SHA,'_migration_fd_primitives')
    inspector=load_owned(cwd/'inspection-helper.py',INSPECTION_HELPER_SHA,'_migration_reviewed_cpu_inspector')
    helper.checked(cwd,directory=True);helper.checked(BASE,directory=True)
    group=next(row.split(':',2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
    control=Path('/sys/fs/cgroup')/group.lstrip('/')
    if (not group.endswith('/mnc-harness-'+cwd.name+'.service') or not 0<int((control/'memory.max').read_text())<=8*1024**3
            or (control/'memory.swap.max').read_text().strip()!='0' or (control/'memory.oom.group').read_text().strip()!='1'
            or os.getpid() not in [int(row) for row in (control/'cgroup.procs').read_text().split()]):
        raise ValueError('checkpoint_migration_actual_memory_controls_required')
    contract=load_owned(cwd/'checkpoint-migration-contract.py',CONTRACT_SHA,'_migration_contract')
    if helper.hash_file(Path(__file__))!=args.source_sha256 or inspector.system_python_hash(helper)!=contract.PYTHON_SHA:
        raise ValueError('checkpoint_migration_python_or_source_changed')
    phase('source_and_kernel_verified')
    inspect_contract=load_owned(cwd/'checkpoint-inspection-contract.py',contract.INSPECTION_CONTRACT_SHA,'_migration_inspection_contract')
    inspector._CONTRACT=inspect_contract
    guardian=load_owned(cwd/'lab_owned_worker_reap_guard.py',contract.CPU_GUARD_SHA,'_migration_current_guard')
    tiny=load_owned(cwd/'live-guard-validator.py',contract.TINY_PARENT_SHA,'_migration_live_guard_validator')
    historical=load_owned(cwd/'historical-retirement-guard.py',HISTORICAL_GUARD_SHA,'_migration_historical_guard')
    historical_tiny=load_owned(cwd/'historical-retirement-validator.py',HISTORICAL_TINY_SHA,'_migration_historical_tiny')
    plan=helper.read_json(args.plan,limit=256*1024,expected=args.plan_sha256);contract.validate_plan(plan)
    raw=helper.read_bytes(cwd/'inspection-parent-report.json',limit=4*1024**2,expected=plan['inspection_report_sha256'])
    inspected=contract.parse(raw)
    derived=contract.plan_from_inspection(inspected,inspection_validator=inspect_contract.validate_cpu_report,
        guard=guardian,retirement_validator=tiny.validate_success,historical_guard=historical,
        historical_retirement_validator=historical_tiny.validate_success,inspection_report_raw=raw)
    if plan!=derived:raise ValueError('checkpoint_migration_plan_not_actual_inspection')
    inspection=inspect_contract.validate_cpu_report(inspected,guard=guardian,retirement_validator=tiny.validate_success,
        expected_helper_sha256=contract.INSPECTION_HELPER_SHA,expected_contract_sha256=contract.INSPECTION_CONTRACT_SHA,
        expected_parent_sha256=contract.INSPECTION_PARENT_SHA,historical_guard=historical,historical_retirement_validator=historical_tiny.validate_success)
    phase('inspection_report_verified')
    approval=helper.read_json(cwd/'migration-approval.json',limit=65536,expected=args.approval_sha256)
    contract.validate_parent_approval(approval,plan,cwd.name)
    fit_raw=helper.read_bytes(cwd/'fresh-fit-parent-report.json',limit=4*1024**2,expected=approval['fit_parent_report_sha256'])
    fit_guard=load_owned(cwd/'fresh-fit-guard.py',contract.FIT_GUARD_SHA,'_migration_actual_fit_guard')
    contract.validate_fit_approval_bytes(fit_raw,approval,plan,fit_guard=fit_guard)
    phase('fresh_fit_parent_approval_verified')
    os.environ['XDG_RUNTIME_DIR']='/run/user/1015';os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path=/run/user/1015/bus'
    os.environ['CUDA_VISIBLE_DEVICES']='';os.environ['OMP_NUM_THREADS']='4';os.environ['MKL_NUM_THREADS']='4'
    helper.idle_io();monitor=inspector.Monitor();_MONITOR=monitor;monitor.start_watch();helper._TRACE=monitor
    original_plan=inspected['recovery_plan']
    phase('prior_quiescence_before');quiescence_before=inspector.quiescent(original_plan,helper)
    source_pins=inspection['source_pins_verified']
    def sources():
        for name,expected in source_pins:
            monitor.sample();path=Path(name);inspector.ancestors(path,helper)
            if helper.hash_file(path)!=expected:raise ValueError('checkpoint_migration_original_source_changed')
    def runtime():
        directories=helper.verify_tree(plan['runtime_registration'],allow_open_directories=False)
        return {'state':'full_exact_inventory_and_sha256_verified','registration':plan['runtime_registration'],
            'file_count':plan['runtime_registration']['file_count'],'site_bytes':plan['runtime_registration']['site_bytes'],
            'tree_sha256':plan['runtime_registration']['tree_sha256'],'directory_count':len(directories)}
    phase('original_sources_before');sources();phase('runtime_before');runtime_before=runtime()
    cp=plan['source_checkpoint'];path=Path(cp['path']);side=Path(cp['original_sidecar']['path']);inspector.ancestors(path,helper)
    before=helper.checked(path);side_before=helper.checked(side)
    if (before.st_size!=cp['bytes'] or file_identity(before)!={k:cp['identity'][k] for k in file_identity(before)}
            or before.st_mtime_ns!=cp['identity']['mtime_ns'] or before.st_ctime_ns!=cp['identity']['ctime_ns']):
        raise ValueError('checkpoint_migration_original_identity_changed')
    side_raw=helper.read_bytes(side,limit=128*1024,expected=cp['original_sidecar']['sha256'])
    phase('original_pair_digest_before')
    payload_sha_before=helper.hash_file(path,before)
    if payload_sha_before!=cp['sha256']:raise ValueError('checkpoint_migration_original_payload_changed')
    # Package initializers execute during the trusted worker's geometry import.
    # Pin every reviewed small transaction file before importing any of them.
    transaction_pins=verify_transaction_sources(contract,helper,inspector,monitor)
    worker=load_owned(Path(contract.WORKER_PATH),contract.WORKER_SHA,'_migration_transaction_worker')
    install_bounded_worker_hash(worker,helper,inspector,monitor)
    assets=worker._verify_assets(contract.ASSETS_PATH)
    original_report=helper.read_json(cwd/'original-training-report.json',limit=4*1024**2,expected=contract.ORIGINAL_REPORT_SHA)
    original_args=original_report['spec']['command']['arguments']
    train_path=original_args[original_args.index('--train-manifest')+1];settings_path=original_args[original_args.index('--settings')+1]
    manifest=worker.validate_original_training_manifest(worker._read_json(train_path));settings=worker.TrainSettings(**worker._read_json(settings_path))
    if worker._binding(assets,manifest,settings)!=plan['new_binding']:raise ValueError('checkpoint_migration_new_worker_binding_changed')
    phase('new_worker_binding_verified')
    site=Path(plan['runtime_registration']['root'])/'site'
    if any(name=='torch' or name.startswith('torch.') for name in sys.modules):raise ValueError('checkpoint_migration_torch_preloaded')
    sys.path.insert(0,str(site));phase('cpu_torch_import')
    import torch
    inspector.prepare_weights_only_cpu_torch(torch,site);torch.set_num_threads(4);torch.set_num_interop_threads(1)
    phase('reference_mapping_load')
    reference_path=Path(assets['weights_path']);reference_before=helper.checked(reference_path)
    reference=inspector.bounded_load(reference_path,reference_before,helper,torch,monitor)
    ref=reference.get('ema',{}).get('module') if type(reference) is dict and isinstance(reference.get('ema'),dict) else None
    if not isinstance(ref,dict):ref=reference.get('model') if type(reference) is dict else None
    if not isinstance(ref,dict):raise ValueError('checkpoint_migration_reference_mapping_invalid')
    phase('source_mapping_load');original=inspector.bounded_load(path,before,helper,torch,monitor)
    with torch.no_grad():internal,content=inspector.inspect_state(original,ref,torch,original_plan)
    if internal!=inspection['checkpoint']['internal']:raise ValueError('checkpoint_migration_internal_state_changed_since_inspection')
    phase('source_mapping_verified');del ref,reference
    selected,equality,attestation,attestation_raw=publish_migrated_state(original,plan,worker,torch,monitor,cwd,helper,contract,
        load_checkpoint=lambda path,before:inspector.bounded_load(path,before,helper,torch,monitor))
    del original
    phase('original_pair_digest_after')
    payload_sha_after=helper.hash_file(path,before)
    if (payload_sha_after!=cp['sha256'] or key(before)!=key(helper.checked(path)) or key(side_before)!=key(helper.checked(side))
            or helper.read_bytes(side,limit=128*1024,expected=cp['original_sidecar']['sha256'])!=side_raw):
        raise ValueError('checkpoint_migration_original_pair_changed')
    phase('runtime_after');runtime_after=runtime();phase('original_sources_after');sources()
    quiescence_after=inspector.quiescent(original_plan,helper);monitor.sample();phase('destination_metadata_recheck')
    destination=collect_destination(selected,helper,contract)
    durable=contract.validate_destination(destination,plan,cwd.name,contract.digest(attestation_raw))
    result={'schema_version':1,'purpose':contract.RECEIPT_PURPOSE,'state':contract.STATE,'job_id':cwd.name,
        'training_run_id':contract.RUN,'original_job_id':contract.ORIGINAL_JOB,'source_sha256':args.source_sha256,
        'contract_sha256':CONTRACT_SHA,'plan_sha256':args.plan_sha256,'approval_sha256':args.approval_sha256,
        'plan':plan,'approval':approval,'runtime_registration':plan['runtime_registration'],'runtime_before':runtime_before,'runtime_after':runtime_after,
        'inspection_report_sha256':plan['inspection_report_sha256'],'inspection_receipt_sha256':plan['inspection_receipt_sha256'],
        'source_checkpoint':cp,'old_binding':plan['old_binding'],'new_binding':plan['new_binding'],
        'prepublication_attestation':{'path':str(cwd/'migration-state-attestation.json'),'sha256':contract.digest(attestation_raw),
            'bytes':len(attestation_raw),'value':attestation,'raw_base64':base64.b64encode(attestation_raw).decode()},
        'state_equality':equality,'destination':destination,'durable_checkpoint':durable,
        'source_pins_verified':source_pins,'prior_quiescence_before':quiescence_before,'prior_quiescence_after':quiescence_after,
        'original_files_modified':False,'original_report_modified':False,'run_ledger_modified':False,'migration_completed':True,
        'torch_cpu_imported':True,'model_architecture_imported':False,'model_constructed':False,'optimizer_constructed':False,
        'rng_restored':False,'gpu_context_created':False,'training_resume_authorized':False,
        'worker_io_hash_adapter':'migration_bounded_owned_fd_sha256_v1','transaction_file_pins_verified':transaction_pins,
        'source_payload_sha256_before':payload_sha_before,'source_payload_sha256_after':payload_sha_after,
        'hash_io_policy':{'bytes_per_second':64*1024**2,'host_memory_reserve_bytes':32*1024**3,'max_memory_psi_full_avg10':.5,
            'io_priority_idle_verified':True,'pressure_checks':monitor.checks,'observed_max_pressure_gap_seconds':monitor.gap}}
    contract.validate_result(result,plan,cwd.name);phase('final_receipt_publication')
    raw=contract.canonical(result);publish(cwd/'checkpoint-migration-receipt.json',raw,helper);publish(cwd/'checkpoint-migration-result.json',raw,helper)
    phase('completed');return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    for name in ('plan','plan-sha256','approval-sha256','source-sha256','contract-sha256'):parser.add_argument('--'+name)
    args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','gpu_context_created':False,'original_files_modified':False}));return 0
    def stopped(signum,frame):raise InterruptedError('checkpoint_migration_owned_cpu_stopped')
    signal.signal(signal.SIGTERM,stopped)
    try:result=execute(args);print(json.dumps({'state':result['state'],'training_resume_authorized':False}));return 0
    except BaseException as error:
        if _DIAGNOSTICS is not None:
            try:_DIAGNOSTICS.failure(error)
            except BaseException:pass
        print(json.dumps({'state':'checkpoint_migration_failed','error_type':type(error).__name__,'training_resume_authorized':False}));return 2


if __name__=='__main__':raise SystemExit(main())
