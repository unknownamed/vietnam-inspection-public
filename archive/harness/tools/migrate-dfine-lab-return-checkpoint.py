"""Fixed Linux owned CPU650 binding-copy worker; default inert, no CUDA."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
from uuid import UUID


def key(s):return s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns


def load(path,pin,name):
    from types import ModuleType
    before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_uid!=1015 or before.st_nlink!=1 or stat.S_IMODE(before.st_mode)!=0o600 or before.st_size>512*1024:
        raise ValueError('lab_return_migration_source_owner_required')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        raw=stream.read(512*1024+1)
        if key(os.fstat(stream.fileno()))!=key(before):raise ValueError('lab_return_migration_source_fd_changed')
    if key(path.lstat())!=key(before) or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('lab_return_migration_source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value;exec(compile(raw,str(path),'exec'),value.__dict__);return value


def publish(original,plan,c,worker,torch,monitor,reference,primitives,legacy,cwd):
    """Call real unchanged A5 publication; attest the separate migration source."""
    migrated,before=c.rebind_state(original,plan,torch,monitor,reference)
    attestation={'purpose':c.PURPOSE,'plan_sha256':c.fingerprint(plan),'old_binding':plan['old_binding'],'new_binding':plan['new_binding'],
        'source_state':before,'migration_helper_sha256':primitives.hash_file(Path(__file__)),
        'actual_publication_function_sha256':c.A5_SHA,'allowed_changes':['binding.runtime_pins_fingerprint'],
        'rng_restored':False,'future_training_bitwise_identity_claimed':False,'training_resume_authorized':False}
    legacy.publish(cwd/'return-state-attestation.json',c.canonical(attestation),primitives)
    output=cwd/'training';output.mkdir(mode=0o700)
    def serializer(stream):
        writer=reference.BoundedWriter(stream,monitor);torch.save(migrated,writer);writer.flush();monitor.sample()
    cp=worker.publish_training_checkpoint(output,serializer,binding=plan['new_binding'],settings_sha256=c.SETTINGS_SHA,
        cursor=plan['cursor'],updates=plan['updates'],exposures=plan['committed_exposures'],migration_attestation_sha256=c.fingerprint(attestation))
    cp=worker.resolve_training_checkpoint(output/'latest.checkpoint.json',expected_binding=plan['new_binding'],expected_settings_sha256=c.SETTINGS_SHA,verify_payload=True)
    return migrated,cp,attestation


def run(args):
    cwd=Path.cwd();base=Path('/tmp/mnc-harness-1015')
    if (sys.platform!='linux' or sys.version_info[:2]!=(3,10) or os.getuid()!=1015 or cwd.parent!=base or str(UUID(cwd.name))!=cwd.name
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or len(os.sched_getaffinity(0))>4 or os.getpriority(os.PRIO_PROCESS,0)!=19
            or Path('/proc/self/oom_score_adj').read_text().strip()!='1000'):
        raise ValueError('lab_return_migration_owned_cpu_only_required')
    c=load(cwd/'return-contract.py',args.contract_sha256,'_lab_return_contract')
    primitives=load(cwd/'fd-primitives.py',c.PRIMITIVES[1],'_lab_return_fd')
    inspector=load(cwd/'cpu-inspector.py',c.INSPECTOR[1],'_lab_return_inspector')
    reference=load(cwd/'state-reference.py',c.REFERENCE[1],'_lab_return_reference')
    legacy=load(cwd/'publication-reference.py',c.REFERENCE_HELPER[1],'_lab_return_publication')
    c.require(primitives.hash_file(Path(__file__))==args.source_sha256 and inspector.system_python_hash(primitives)==reference.PYTHON_SHA,'cpu_source_or_python_changed')
    plan=primitives.read_json(cwd/'return-plan.json',limit=512*1024,expected=args.plan_sha256);c.validate_plan(plan)
    raw=primitives.read_bytes(cwd/'windows-source-report.json',limit=1024**2,expected=plan['source_qualification']['report']['sha256'])
    c.require(c.registered_source_metadata(raw,plan)==plan['source_checkpoint'],'source_proof_changed')
    history_pin=plan['source_qualification'].get('execution_history',plan['source_qualification'].get('windows_history',{})).get('sha256',c.WINDOWS_LEDGER_SHA)
    for name,pin in (('original-lab-ledger.json',c.LAB_LEDGER_SHA),('original-windows-ledger.json',history_pin)):
        primitives.read_bytes(cwd/name,limit=2*1024**2,expected=pin)
    group=next(row.split(':',2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
    control=Path('/sys/fs/cgroup')/group.lstrip('/')
    c.require(group.endswith('/mnc-harness-'+cwd.name+'.service') and 0<int((control/'memory.max').read_text())<=8*1024**3
        and (control/'memory.swap.max').read_text().strip()=='0' and (control/'memory.oom.group').read_text().strip()=='1'
        and os.getpid() in [int(p) for p in (control/'cgroup.procs').read_text().split()],'actual_cpu_memory_controls_required')
    os.environ['CUDA_VISIBLE_DEVICES']='';os.environ['OMP_NUM_THREADS']='4';os.environ['MKL_NUM_THREADS']='4'
    primitives.idle_io();monitor=inspector.Monitor();monitor.start_watch();primitives._TRACE=monitor
    try:
        def runtime():
            directories=primitives.verify_tree(plan['runtime_registration'],allow_open_directories=False)
            return {'state':'full_exact_inventory_and_sha256_verified','registration':plan['runtime_registration'],
                'file_count':plan['runtime_registration']['file_count'],'site_bytes':plan['runtime_registration']['site_bytes'],
                'tree_sha256':plan['runtime_registration']['tree_sha256'],'directory_count':len(directories)}
        def sources():
            return legacy.verify_transaction_sources(reference,primitives,inspector,monitor)
        sources_before=sources();before=runtime();source=Path(c.staged_source_path(cwd.name));inspector.ancestors(source,primitives)
        original_identity=primitives.checked(source);c.require(original_identity.st_size==plan['source_checkpoint']['bytes'] and primitives.hash_file(source,original_identity)==plan['source_checkpoint']['sha256'],'uploaded_source_changed')
        # Pin all package initializers before canonical A5 geometry imports.
        sys.path.insert(0,str(Path(c.ASSETS)/'code'))
        worker=load(Path(reference.WORKER_PATH),c.A5_SHA,'_lab_return_actual_a5')
        legacy.install_bounded_worker_hash(worker,primitives,inspector,monitor)
        def inputs():
            assets=worker._verify_assets(reference.ASSETS_PATH)
            for pin in plan['target_inputs'].values():primitives.read_bytes(Path(pin['path']),limit=2*1024**2,expected=pin['sha256'])
            manifest=worker.validate_original_training_manifest(worker._read_json(plan['target_inputs']['train_manifest']['path']))
            settings=worker.TrainSettings(**worker._read_json(plan['target_inputs']['settings']['path']))
            c.require(worker._binding(assets,manifest,settings)==plan['new_binding'],'target_math_data_binding_changed')
            for sample in manifest['samples']:
                path=Path(sample['image_path']);inspector.ancestors(path,primitives)
                c.require(primitives.hash_file(path)==sample['image_sha256'],'target_train_image_changed')
            return {'train_member_fingerprint':manifest['member_fingerprint'],'image_count':len(manifest['samples']),
                'settings_sha256':settings.fingerprint,'source_tree_fingerprint':assets['source_tree_fingerprint']}
        inputs_before=inputs();site=Path(plan['runtime_registration']['root'])/'site'
        c.require(not any(n=='torch' or n.startswith('torch.') for n in sys.modules),'torch_must_not_be_preloaded')
        sys.path.insert(0,str(site));import torch
        inspector.prepare_weights_only_cpu_torch(torch,site);torch.set_num_threads(4);torch.set_num_interop_threads(1)
        original=inspector.bounded_load(source,original_identity,primitives,torch,monitor)
        migrated,cp,attestation=publish(original,plan,c,worker,torch,monitor,reference,primitives,legacy,cwd)
        path=Path(cp['path']);reloaded=inspector.bounded_load(path,primitives.checked(path),primitives,torch,monitor)
        equality=c.verify_reload(original,migrated,reloaded,plan,torch,monitor,reference)
        c.require(primitives.hash_file(path)==cp['sha256'],'destination_payload_changed_after_reload')
        del original,migrated,reloaded
        import gc;gc.collect()
        c.require(not torch.cuda.is_initialized() and torch.serialization.get_safe_globals()==[],'cuda_or_safe_globals_changed')
        inputs_after=inputs();after=runtime();sources_after=sources()
        c.require(primitives.hash_file(source,original_identity)==plan['source_checkpoint']['sha256'] and key(primitives.checked(source))==key(original_identity),'source_payload_changed_after')
        c.require(before==after and inputs_before==inputs_after and sources_before==sources_after,'prepost_inputs_runtime_or_source_changed')
        destination=legacy.collect_destination(cp,primitives,reference)
        durable={k:cp[k] for k in ('path','sha256','bytes')};durable.update(binding=plan['new_binding'],**{k:plan[k] for k in c.PROGRESS})
        value={'schema_version':1,'purpose':c.PURPOSE,'state':c.STATE,'job_id':cwd.name,'plan_sha256':args.plan_sha256,
            'helper_sha256':args.source_sha256,'contract_sha256':args.contract_sha256,'durable_checkpoint':durable,
            'source_payload_sha256_before':plan['source_checkpoint']['sha256'],'source_payload_sha256_after':plan['source_checkpoint']['sha256'],'source_identity_stable':True,
            'runtime_before':before,'runtime_after':after,'inputs_before':inputs_before,'inputs_after':inputs_after,
            'source_pins_before':sources_before,'source_pins_after':sources_after,'destination':destination,'state_equality':equality,
            'attestation':attestation,'cpu_pressure_checks':monitor.checks,'maximum_cpu_pressure_sample_gap_seconds':monitor.gap,
            **{k:False for k in ('gpu_context_created','rng_restored','model_constructed','optimizer_constructed','training_resume_authorized',
                'old_ledgers_modified','future_training_bitwise_identity_claimed')}}
        c.validate_result(value,plan,cwd.name);legacy.publish(cwd/'return-migration-result.json',c.canonical(value),primitives)
        return value
    finally:monitor.close()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    for name in ('plan-sha256','contract-sha256','source-sha256'):parser.add_argument('--'+name)
    args=parser.parse_args(argv)
    if not args.execute:return 0
    def stop(_signal,_frame):raise InterruptedError('lab_return_migration_own_stop')
    signal.signal(signal.SIGTERM,stop)
    try:result=run(args);print(json.dumps({'state':result['state'],'training_resume_authorized':False}));return 0
    except BaseException as error:
        print(json.dumps({'state':'cpu_return_migration_failed','error_type':type(error).__name__,'training_resume_authorized':False}));return 2


if __name__=='__main__':raise SystemExit(main())
