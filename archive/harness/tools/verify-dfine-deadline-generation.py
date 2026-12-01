"""Opt-in fixed no-deserialization CPU verification of a published D-FINE generation."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import traceback
from types import ModuleType
from uuid import UUID

BASE=Path('/tmp/mnc-harness-1015')
CONTRACT_SHA='cf14876598087c7be8781c796b9ae13d9af2ebe6e0a7b4d7b487d3c074f4fa13'  # Filled only after the transaction TRAIN profile and contract freeze.
PRIMITIVES_SHA='26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a'
INSPECTOR_SHA='ce24df21eb16904ef9655533837093c88d2d1c9e922fa18d3cc0eac2906f62d7'
PHASES=('owned_cpu_admission','cpu_controls_verified','plan_rederived','prior_quiescence_before',
    'sources_before','runtime_before','metadata_before','payload_before','runtime_after','sources_after',
    'metadata_after','prior_quiescence_after','receipt_publication','completed')
_DIAGNOSTICS=None


def key(value):return (value.st_dev,value.st_ino,value.st_uid,value.st_mode,value.st_nlink,value.st_size,value.st_mtime_ns,value.st_ctime_ns)


def load_owned(path,pin,name):
    before=path.lstat()
    if (type(pin) is not str or re.fullmatch('[0-9a-f]{64}',pin) is None or not stat.S_ISREG(before.st_mode)
            or before.st_uid!=1015 or before.st_nlink!=1 or stat.S_IMODE(before.st_mode)!=0o600 or before.st_size>256*1024):
        raise ValueError('dfine_yield_owned_source_required')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(256*1024+1);last=os.fstat(stream.fileno())
    if any(key(v)!=key(before) for v in (first,last,path.lstat())) or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError('dfine_yield_source_changed')
    module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module;exec(compile(raw,str(path),'exec'),module.__dict__)
    return module


class Diagnostics:
    def __init__(self,folder,source):self.folder,self.source,self.sequence,self.current,self.started=folder,source,0,None,time.monotonic();self.owned={}
    def write(self,name,body):
        if name not in ('generation-helper-phase.json','generation-helper-failure.json'):raise ValueError('dfine_yield_diagnostic_name_invalid')
        raw=json.dumps(body,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        if len(raw)>4096:raise ValueError('dfine_yield_diagnostic_limit')
        path=self.folder/name;temporary=self.folder/(name+'.new')
        if path.exists() or path.is_symlink():
            if name not in self.owned or key(path.lstat())!=self.owned[name]:raise ValueError('dfine_yield_unknown_diagnostic_preserved')
        with os.fdopen(os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno());before=os.fstat(stream.fileno())
        if key(temporary.lstat())!=key(before):raise ValueError('dfine_yield_diagnostic_identity_changed')
        os.replace(temporary,path);self.owned[name]=key(path.lstat())
    def phase(self,name):
        if self.sequence>=len(PHASES) or PHASES[self.sequence]!=name:raise ValueError('dfine_yield_phase_order_changed')
        self.sequence+=1;self.current=name
        self.write('generation-helper-phase.json',{'schema_version':1,'job_id':self.folder.name,'source_sha256':self.source,
            'phase':name,'sequence':self.sequence,'elapsed_wall_seconds':time.monotonic()-self.started})
    def failure(self,error):
        frames=[f for f in traceback.extract_tb(error.__traceback__) if Path(f.filename).name==Path(__file__).name]
        frame=frames[-1] if frames else None;code=str(error)
        self.write('generation-helper-failure.json',{'schema_version':1,'job_id':self.folder.name,'source_sha256':self.source,
            'phase':self.current,'exception_type':type(error).__name__[:64],
            'error_code':code if re.fullmatch('(dfine_yield|training_recovery)_[a-z0-9_]{1,100}',code) else None,
            'source_function':None if frame is None else frame.name[:80],'source_line':None if frame is None else frame.lineno,
            'elapsed_wall_seconds':time.monotonic()-self.started,'checkpoint_deserialized':False,'gpu_used':False})


def phase(name):
    if _DIAGNOSTICS is not None:_DIAGNOSTICS.phase(name)


def metadata_read(record,helper,inspector):
    path=Path(record['path']);inspector.ancestors(path,helper);before=helper.checked(path)
    raw=helper.read_bytes(path,limit=16384,expected=record['sha256'])
    if key(before)!=key(helper.checked(path)):raise ValueError('dfine_yield_metadata_identity_changed')
    identity={'device':before.st_dev,'inode':before.st_ino,'uid':before.st_uid,'mode':'%04o'%stat.S_IMODE(before.st_mode),
        'nlink':before.st_nlink,'regular_file':stat.S_ISREG(before.st_mode)}
    actual={'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'value':json.loads(raw),
        'raw_base64':base64.b64encode(raw).decode(),'identity':identity}
    if actual!=record:raise ValueError('dfine_yield_published_metadata_changed')
    return actual,key(before)


def metadata_collect(path,helper,inspector):
    inspector.ancestors(path,helper);before=helper.checked(path);raw=helper.read_bytes(path,limit=16384)
    if key(before)!=key(helper.checked(path)):raise ValueError('dfine_yield_metadata_identity_changed')
    return {'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'value':json.loads(raw),
        'raw_base64':base64.b64encode(raw).decode(),'identity':{'device':before.st_dev,'inode':before.st_ino,
            'uid':before.st_uid,'mode':'%04o'%stat.S_IMODE(before.st_mode),'nlink':before.st_nlink,'regular_file':stat.S_ISREG(before.st_mode)}}


def failure_artifacts(plan,helper,inspector):
    """Read bounded raw failure evidence even when the original audit failed."""
    observations={};root=BASE/plan['original_job_id'];inspector.ancestors(root,helper);helper.checked(root,directory=True)
    for name in ('training','fit-probe'):
        folder=root/name
        if not folder.exists() and not folder.is_symlink():observations[name]={'directory_present':False,'failure_files':[],'numeric':None};continue
        helper.checked(folder,directory=True);before=key(folder.lstat());names=sorted(item.name for item in folder.iterdir())
        if len(names)>1024:raise ValueError('dfine_yield_training_directory_inventory_limit')
        failures=[entry for entry in names if entry=='failure-details.json' or entry.startswith('failure-')]
        for entry in failures:
            # A present failure receipt is always a hold. Validate the private
            # FD first so an alias/unreadable receipt is never called absence.
            helper.read_bytes(folder/entry,limit=256*1024)
        if failures:raise ValueError('dfine_yield_model_failure_artifact_present')
        numeric=None
        if 'numeric-diagnostics.json' in names:
            raw=helper.read_bytes(folder/'numeric-diagnostics.json',limit=256*1024)
            value=json.loads(raw,object_pairs_hook=helper.unique,
                parse_constant=lambda _:(_ for _ in ()).throw(ValueError('dfine_yield_nonfinite_numeric_artifact')))
            if type(value) is not dict or type(value.get('phase')) is not str or len(value['phase'])>100:
                raise ValueError('dfine_yield_numeric_artifact_invalid')
            if value['phase']=='training_gradient_failure_recorded':raise ValueError('dfine_yield_numeric_failure_artifact_present')
            if any(type(value.get(k)) is not type(v) or value[k]!=v for k,v in plan['precision'].items()):
                raise ValueError('dfine_yield_numeric_precision_changed')
            numeric={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'phase':value['phase']}
        if key(folder.lstat())!=before:raise ValueError('dfine_yield_failure_inventory_changed')
        observations[name]={'directory_present':True,'failure_files':[],'numeric':numeric}
    return observations


def normal_stop_artifacts(plan,helper,inspector):
    """Read the actual fixed-worker stop facts; never deserialize a payload."""
    observations={}
    for name,expected in plan['training_stop_artifacts'].items():
        path=Path(expected['path']);inspector.ancestors(path,helper);before=helper.checked(path)
        limit=16*1024**2 if name=='progress_journal' else 256*1024
        raw=helper.read_bytes(path,limit=limit,expected=expected['sha256'])
        if key(before)!=key(helper.checked(path)) or len(raw)!=expected['bytes']:
            raise ValueError('dfine_yield_normal_stop_artifact_changed')
        if name=='progress_journal':
            if not raw.endswith(b'\n'):raise ValueError('dfine_yield_normal_progress_partial_tail')
            last=None
            for line in raw.splitlines():
                if len(line)>16384:raise ValueError('dfine_yield_normal_progress_record_limit')
                value=json.loads(line,object_pairs_hook=helper.unique)
                if value.get('event')=='optimizer_committed':last=value
            if last!=expected['last_optimizer_commit']:
                raise ValueError('dfine_yield_normal_progress_changed')
        elif json.loads(raw,object_pairs_hook=helper.unique)!=expected['value']:
            raise ValueError('dfine_yield_normal_stop_artifact_changed')
        observations[name]={'path':str(path),'sha256':expected['sha256'],'bytes':len(raw)}
    return observations


def load_transaction_worker(contract,helper,inspector,monitor):
    for name,pin in contract.TRANSACTION_FILE_PINS:
        path=Path(name);inspector.ancestors(path,helper);monitor.sample()
        if helper.hash_file(path)!=pin:raise ValueError('dfine_yield_transaction_source_changed')
    # Fixed reviewed source only. Its module import is stdlib+fixed geometry;
    # no TRAIN source, model, Torch, optimizer or deserializer is invoked.
    if any(name=='mnc_harness' or name.startswith('mnc_harness.') for name in sys.modules):
        raise ValueError('dfine_yield_unexpected_package_import_before_worker')
    return load_owned(Path(contract.TRANSACTION_FILE_PINS[-1][0]),contract.WORKER_SHA,'_generation_fixed_transaction_worker')


def discover_generation(plan,helper,inspector,contract,worker,*,selected_pointer=None):
    path=Path(plan['checkpoint_lookup']['current_pointer']);expected=None
    if selected_pointer is not None:path=Path(selected_pointer['path']);expected=selected_pointer['sha256']
    elif not path.exists() and not path.is_symlink():
        fallback=plan['checkpoint_lookup']['initial_pointer']
        if fallback is None:raise ValueError('dfine_yield_no_published_checkpoint')
        path=Path(fallback['path']);expected=fallback['sha256']
    inspector.ancestors(path,helper)
    selected=worker.resolve_training_checkpoint(path,expected_binding=plan['binding'],
        expected_settings_sha256=plan['binding']['settings_sha256'],expected_pointer_sha256=expected,verify_payload=False)
    folder=path.parent;records={'checkpoint_pointer':metadata_collect(path,helper,inspector),
        'checkpoint_commit':metadata_collect(folder/selected['pointer']['commit']['path'],helper,inspector),
        'checkpoint_receipt':metadata_collect(Path(selected['receipt_path']),helper,inspector)}
    names=('latest.checkpoint.json','epoch-10.checkpoint.json','epoch-20.checkpoint.json','epoch-40.checkpoint.json')
    inventory=[name for name in names if (folder/name).exists() or (folder/name).is_symlink()]
    metadata={};payloads={}
    def remember(p):
        record=metadata_collect(p,helper,inspector);metadata[record['path']]=record
    for name in inventory:
        item=worker.resolve_training_checkpoint(folder/name,expected_binding=plan['binding'],
            expected_settings_sha256=plan['binding']['settings_sha256'],verify_payload=False)
        remember(folder/name);remember(folder/item['pointer']['commit']['path']);remember(Path(item['receipt_path']))
        previous=item['commit']['previous_commit']
        if previous is not None:remember(folder/previous['path'])
        p=Path(item['path']);before=helper.checked(p)
        if stat.S_IMODE(before.st_mode)!=0o600 or before.st_size!=item['bytes']:raise ValueError('dfine_yield_related_payload_stat_changed')
        payloads[str(p)]={'path':str(p),'bytes':before.st_size,'identity':{'device':before.st_dev,'inode':before.st_ino,
            'uid':before.st_uid,'mode':'0600','nlink':before.st_nlink,'regular_file':True}}
    if len(metadata)>20 or inventory!=[name for name in names if (folder/name).exists() or (folder/name).is_symlink()]:
        raise ValueError('dfine_yield_named_pointer_inventory_changed')
    related=[metadata[name] for name in sorted(metadata)]
    readback={'path':selected['path'],'sha256':selected['sha256'],'bytes':selected['bytes'],'deserialized':False}
    durable=contract.closure({**records,'checkpoint_related_metadata':related,'checkpoint_readback':readback},plan['binding'])
    contract.recovered_progress(durable,plan)
    return durable,records,related,[payloads[name] for name in sorted(payloads)]


def execute(args):
    global _DIAGNOSTICS
    cwd=Path.cwd()
    if (CONTRACT_SHA is None or args.contract_sha256!=CONTRACT_SHA or sys.platform!='linux' or sys.version_info[:2]!=(3,10)
            or os.getuid()!=1015 or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or cwd.parent!=BASE or str(UUID(cwd.name))!=cwd.name or Path(args.plan)!=cwd/'deadline-generation-plan.json'
            or len(os.sched_getaffinity(0))>4 or os.getpriority(os.PRIO_PROCESS,0)!=19
            or Path('/proc/self/oom_score_adj').read_text().strip()!='1000'):
        raise ValueError('dfine_yield_owned_isolated_cpu_required')
    before=cwd.lstat()
    if not stat.S_ISDIR(before.st_mode) or before.st_uid!=1015 or stat.S_IMODE(before.st_mode)!=0o700:
        raise ValueError('dfine_yield_private_job_directory_required')
    _DIAGNOSTICS=Diagnostics(cwd,args.source_sha256);phase('owned_cpu_admission')
    helper=load_owned(cwd/'finalize-lab-runtime-permissions.py',PRIMITIVES_SHA,'_generation_fd_primitives')
    inspector=load_owned(cwd/'inspection-controls.py',INSPECTOR_SHA,'_generation_owned_cpu_controls')
    helper.checked(cwd,directory=True);helper.checked(BASE,directory=True)
    group=next(row.split(':',2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
    control=Path('/sys/fs/cgroup')/group.lstrip('/')
    if (not group.endswith('/mnc-harness-'+cwd.name+'.service') or '/user-1015.slice/' not in group
            or not 0<int((control/'memory.max').read_text())<=8*1024**3 or (control/'memory.swap.max').read_text().strip()!='0'
            or (control/'memory.oom.group').read_text().strip()!='1'
            or os.getpid() not in [int(v) for v in (control/'cgroup.procs').read_text().split()]):
        raise ValueError('dfine_yield_actual_cpu_memory_controls_required')
    phase('cpu_controls_verified');contract=load_owned(cwd/'deadline-generation-contract.py',CONTRACT_SHA,'_generation_contract')
    if inspector.system_python_hash(helper)!=contract.PYTHON_SHA or helper.hash_file(Path(__file__))!=args.source_sha256:
        raise ValueError('dfine_yield_helper_or_python_changed')
    plan=helper.read_json(args.plan,limit=1024**2,expected=args.plan_sha256)
    registration=contract.source_registration(plan['source_registration'])
    # TRAIN source files are evidence only. They are never imported or executed.
    for name,pin in [('training-guard-source.bin',registration['training_guard_sha256']),
            ('training-parent-source.bin',registration['training_parent_sha256'])]:
        if helper.hash_file(cwd/name)!=pin:raise ValueError('dfine_yield_registered_training_source_changed')
    guardian=load_owned(cwd/'lab_owned_worker_reap_guard.py',contract.CPU_GUARD_SHA,'_generation_current_cpu_guard')
    original=helper.read_bytes(cwd/'original-training-report.json',limit=4*1024**2,expected=plan['original_report_sha256'])
    if plan!=contract.make_plan(original,guard=guardian,registration=registration,clearance_sha256=plan['clearance_sha256']):
        raise ValueError('dfine_yield_plan_not_original_registered_report')
    phase('plan_rederived');os.environ['XDG_RUNTIME_DIR']='/run/user/1015';os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path=/run/user/1015/bus'
    helper.idle_io();monitor=inspector.Monitor();helper._TRACE=monitor;monitor.start_watch()
    try:
        phase('prior_quiescence_before');prior_before=inspector.quiescent(plan,helper)
        def sources():
            for name,pin in plan['source_pins']:
                monitor.sample();p=Path(name);inspector.ancestors(p,helper)
                if helper.hash_file(p)!=pin:raise ValueError('dfine_yield_original_source_changed')
        def runtime():
            directories=helper.verify_tree(plan['runtime_registration'],allow_open_directories=False)
            return {'state':'full_exact_inventory_and_sha256_verified','registration':plan['runtime_registration'],
                'file_count':21218,'site_bytes':7294966618,'tree_sha256':plan['runtime_registration']['tree_sha256'],'directory_count':len(directories)}
        phase('sources_before');sources();phase('runtime_before');runtime_before=runtime()
        phase('metadata_before');failure_before=failure_artifacts(plan,helper,inspector)
        stop_before=normal_stop_artifacts(plan,helper,inspector)
        worker=load_transaction_worker(contract,helper,inspector,monitor)
        durable,before_meta,related_before,payloads_before=discover_generation(plan,helper,inspector,contract,worker,
            selected_pointer=plan['expected_durable_checkpoint']['pointer'])
        path=Path(durable['path']);inspector.ancestors(path,helper);payload_before=helper.checked(path)
        if (stat.S_IMODE(payload_before.st_mode)!=0o600 or not 0<payload_before.st_size<=2*1024**3
                or payload_before.st_size!=durable['bytes']):raise ValueError('dfine_yield_payload_size_changed')
        phase('payload_before');sha_before=helper.hash_file(path,payload_before)
        if sha_before!=durable['sha256']:raise ValueError('dfine_yield_payload_sha256_changed')
        phase('runtime_after');runtime_after=runtime();phase('sources_after');sources()
        phase('metadata_after');failure_after=failure_artifacts(plan,helper,inspector)
        stop_after=normal_stop_artifacts(plan,helper,inspector)
        after_durable,after_meta,related_after,payloads_after=discover_generation(plan,helper,inspector,contract,worker,selected_pointer=durable['pointer'])
        if (after_durable!=durable or before_meta!=after_meta or related_before!=related_after or payloads_before!=payloads_after
                or failure_before!=failure_after or stop_before!=stop_after):
            raise ValueError('dfine_yield_generation_or_failure_evidence_changed')
        sha_after=helper.hash_file(path,payload_before)
        if key(payload_before)!=key(helper.checked(path)) or sha_after!=sha_before:raise ValueError('dfine_yield_payload_changed')
        phase('prior_quiescence_after');prior_after=inspector.quiescent(plan,helper);monitor.sample()
        value={'schema_version':1,'purpose':plan['purpose'],'state':'protected_runtime_checkpoint_verified','guard_job_id':cwd.name,
            'source_sha256':args.source_sha256,'contract_sha256':CONTRACT_SHA,'plan_sha256':args.plan_sha256,
            'original_report_sha256':plan['original_report_sha256'],'clearance_sha256':plan['clearance_sha256'],
            'source_registration':registration,'source_registration_sha256':contract.fingerprint(registration),
            'training_run_id':plan['training_run_id'],'original_job_id':plan['original_job_id'],
            'runtime_before':runtime_before,'runtime_after':runtime_after,'source_pins_verified':plan['source_pins'],
            'durable_checkpoint':durable,'metadata_before':before_meta,'metadata_after':after_meta,
            'related_metadata_before':related_before,'related_metadata_after':related_after,
            'related_payloads_before':payloads_before,'related_payloads_after':payloads_after,'related_payloads_hashed':False,
            'failure_artifacts_before':failure_before,'failure_artifacts_after':failure_after,
            'normal_stop_artifacts_before':stop_before,'normal_stop_artifacts_after':stop_after,
            'recovery_cause':plan['recovery_cause'],'resource_pressure_cause':False,
            'original_runtime_audit_verified':False,'tensor_contents_finite_reverified':False,
            'payload_sha256_before':sha_before,'payload_sha256_after':sha_after,'prior_quiescence_before':prior_before,
            'prior_quiescence_after':prior_after,'checkpoint_deserialized':False,'model_imported':False,'gpu_used':False,
            'original_report_modified':False,'run_ledger_modified':False,
            'hash_io_policy':{'bytes_per_second':64*1024**2,'cache_advice':'SEQUENTIAL_and_per_chunk_DONTNEED',
                'host_memory_reserve_bytes':32*1024**3,'max_memory_psi_full_avg10':.5,'io_priority_idle_verified':True,
                'pressure_checks':monitor.checks,'observed_max_pressure_gap_seconds':monitor.gap}}
        phase('receipt_publication');raw=contract.canonical(value)
        inspector.publish(cwd/'deadline-generation-receipt.json',raw,helper);inspector.publish(cwd/'deadline-generation-result.json',raw,helper)
        phase('completed');return value
    finally:monitor.close()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    for name in ('plan','plan-sha256','source-sha256','contract-sha256'):parser.add_argument('--'+name)
    args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','checkpoint_deserialized':False,'gpu_used':False}));return 0
    try:execute(args);print(json.dumps({'state':'protected_runtime_checkpoint_verified','gpu_used':False}));return 0
    except BaseException as error:
        if _DIAGNOSTICS is not None:
            try:_DIAGNOSTICS.failure(error)
            except Exception:pass
        print(json.dumps({'state':'deadline_generation_failed','error_type':type(error).__name__[:64],'gpu_used':False}));return 2


if __name__=='__main__':raise SystemExit(main())
