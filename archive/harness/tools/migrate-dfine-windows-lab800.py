"""Owned CPU-only LAB800 state rebind. Default inert; Root parent only."""
from __future__ import annotations
import argparse,gc,hashlib,json,os,re,sys
from pathlib import Path
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
_FILES=None
_PHASE='not_started'

def contract(pin):
    path=PROJECT/'mnc_harness/dfine_windows_lab800_migration.py';raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('dfine_windows_migration_contract_source_changed')
    m=ModuleType('_native_LAB800_contract');m.__file__=str(path);sys.modules[m.__name__]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m

def run(manifest_path,contract_sha):
    global _FILES,_PHASE
    c=contract(contract_sha);cwd=Path.cwd().absolute()
    c.require(os.name=='nt' and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
        and manifest_path==cwd/'manifest.json' and cwd.parent==PROJECT/c.ROOT_RELATIVE,'owned_isolated_startup_required')
    manifest=c.parse(c.bounded_raw(manifest_path));registration=manifest['registration'];c.validate_registration(registration)
    c.require(c.digest(c.bounded_raw(__file__,limit=512*1024))==registration['sources']['worker']['sha256'],'worker_source_changed')
    for relative,pin in c.FROZEN_SOURCES.items():c.bounded_raw(PROJECT/relative,pin,512*1024)
    for pin in registration['sources'].values():c.bounded_raw(PROJECT/pin['path'],pin['sha256'],512*1024)
    old=c.load(c.OLD_WORKER,'_LAB800_owned_IO_primitives')
    runtime=c.load((c.RUNTIME_SOURCE,c.RUNTIME_SOURCE_SHA),'_LAB800_owned_runtime12')
    guard=c.load((c.PARENT_GUARD_SOURCE,c.PARENT_GUARD_SHA),'_LAB800_owned_parent_guard12')
    reference=c.load(('mnc_harness/dfine_checkpoint_migration.py',c.REFERENCE_SHA),'_LAB800_state_fingerprint')
    sys.path.insert(0,str(PROJECT))
    owner=c.parse(c.bounded_raw(cwd/'owner-context.json'));header=manifest['parent_guard']
    c.require(header['parent_source_sha256']==registration['sources']['parent']['sha256']
        and header['registration_sha256']==manifest['registration_sha256'],'registered_parent_guard_required')
    monitor=old.Monitor(runtime,owner,cwd,contract=c,parent_guard=guard,header=header);monitor.sample();runtime.verify_base_python()
    files=old.Files(c,monitor,owner['owner_sid'],[cwd,PROJECT/c.LOCAL_RELATIVE]);_FILES=files;old._FILES=files
    def phase(value):
        global _PHASE
        _PHASE=value;old.phase(value)
    phase('actual_donor_fit_download_proofs')
    for path,pin in manifest['source_pins'].items():files.raw(path,pin,32*1024**2)
    # The approved .venv parent alone assembles source/history/download evidence.
    # Direct-base CPU children must not impersonate that environment. This
    # serializable proof is bound by the exact registered parent, raw receipt,
    # plan and source closure, all checked here before touching the checkpoint.
    downloaded=manifest['validated_download_proof']
    fit_pin=registration['sources']['fit_contract'];fit=c.load((fit_pin['path'],fit_pin['sha256']),'_LAB800_CPU_fit_validator')
    fit_raw=files.raw(cwd/'fresh-windows-fit.json',registration['fresh_fit_report']['sha256'],8*1024**2)
    download_raw=files.raw(cwd/'protected-download.json',registration['download_report']['sha256'],16*1024**2)
    origin_raw=files.raw(cwd/'origin-qualified800.json',c.SOURCE_REPORT['sha256'],16*1024**2)
    c.require(c.parse(origin_raw)['durable_checkpoint']==downloaded['source_checkpoint'],'original_donor_changed')
    ledger_path=PROJECT/c.HISTORY_PATH;ledger_before=files.raw(ledger_path,c.LAB_LEDGER_SHA,2*1024**2);c.validate_history(ledger_before)
    env=PROJECT/'runtime/environments/dfine-cuda-cp312-v1';manifest_raw=files.raw(env/'installed-runtime-manifest.json',c.RUNTIME_SHA,8*1024**2)
    c.validate_prepared_download(download_raw,downloaded,registration)
    source={'source_checkpoint':downloaded['source_checkpoint'],'source_report':downloaded['source_report']}
    plan=c.make_plan(source,fit_raw,download_raw,registration,fit_validator=fit.validate_actual_fit_report,
        download_validator=lambda *a,**k:downloaded,download_context=None,manifest=c.parse(manifest_raw))
    c.require(plan==manifest['plan'],'plan_not_independently_rederived')
    files.bind_runtime(env/'installed-runtime-manifest.json',env);runtime.file_hash=files.runtime_hash
    phase('whole_runtime_before');before=runtime.verify_runtime(env/'installed-runtime-manifest.json',c.RUNTIME_SHA,env)
    path=Path(plan['local_checkpoint']['path']);source_before=old.key(files.checked(path))
    # Transport key order is dev/ino/nlink/size/mtime; Files uses
    # dev/ino/size/mtime/nlink. Compare actual facts, not unlike tuple codecs.
    c.require([source_before[i] for i in (0,1,4,2,3)]==plan['local_checkpoint']['identity'],'downloaded_file_identity_changed')
    phase('source_payload_sha_before');c.require(path.stat().st_size==c.SOURCE_BYTES and files.hash(path)==c.SOURCE_SHA,'source_payload_changed')
    c.require(not any(n=='torch' or n.startswith('torch.') for n in sys.modules),'torch_preloaded')
    sys.path.insert(0,str(env/'Lib/site-packages'))
    import torch
    torch.serialization.clear_safe_globals()
    c.require(torch.__version__=='2.9.1+cu128' and Path(torch.__file__).resolve().is_relative_to(env/'Lib/site-packages')
        and not torch.cuda.is_initialized() and torch.serialization.get_safe_globals()==[],'cpu_weights_only_runtime_required')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    phase('source_weights_only_cpu_load')
    with files.reader(path) as stream:original=torch.load(stream,map_location='cpu',weights_only=True)
    # Only the generation label changes in the exact original publication code.
    ns=dict(old.__dict__);publish=c.adapted_function(c.OLD_WORKER,'publish_generation',
        [('checkpoint-u00000450-','checkpoint-u00000800-',1)],ns)
    durable,records,equality=publish(original,plan,torch,files,reference,cwd/'training',project=PROJECT,stage=phase)
    del original;gc.collect()
    phase('source_payload_sha_after');c.require(files.hash(path)==c.SOURCE_SHA and old.key(files.checked(path))==source_before,'original_payload_changed_after')
    phase('whole_runtime_after');after=runtime.verify_runtime(env/'installed-runtime-manifest.json',c.RUNTIME_SHA,env);monitor.sample()
    c.require(files.raw(ledger_path,c.LAB_LEDGER_SHA,2*1024**2)==ledger_before,'closed_history_changed_after')
    for path,pin in manifest['source_pins'].items():files.raw(path,pin,32*1024**2)
    c.require(before==after and not torch.cuda.is_initialized() and torch.serialization.get_safe_globals()==[],'runtime_or_cuda_changed_after')
    result={'schema_version':1,'purpose':c.PURPOSE,'state':'windows_checkpoint_migrated_and_cpu_reloaded','training_run_id':c.RUN,
        'plan_sha256':c.fingerprint(plan),'old_binding':plan['old_binding'],'new_binding':plan['new_binding'],**c.PROGRESS,**c.PRECISION,
        'checkpoint_protocol':c.PROTOCOL,'state_equality':equality,'durable_checkpoint':durable,**records,
        'runtime_prepost':{'before':before,'after':after},'native_controls_before':monitor.first,
        'native_controls_after':runtime.native_environment(owner,cpu_only=True),'parent_guard':monitor.evidence(),'io_diagnostic':files.io_evidence(),
        'source_sha256_before':c.SOURCE_SHA,'source_sha256_after':c.SOURCE_SHA,'torch_cpu_imported':True,
        'source_run_ledger_sha256_before':c.LAB_LEDGER_SHA,'source_run_ledger_sha256_after':c.LAB_LEDGER_SHA,
        'publication_source_sha256':registration['sources']['worker']['sha256'],
        'io_policy':{'aggregate_read_write_bytes_per_second':c.RATE,'actual_io_bytes':files.total,'checks':monitor.checks,
            'max_gap_seconds':monitor.max_gap,'windows_sequential_read_hint':True,'linux_dontneed_claimed':False},
        'storage_policy':'file_fsync_then_atomic_MoveFileExW_WRITE_THROUGH_pointer_v1',
        **{k:False for k in ('gpu_used','gpu_queried','model_constructed','optimizer_constructed','rng_restored','training_started',
            'original_files_modified','run_ledger_modified','training_resume_authorized','backend_training_bitwise_identity_claimed','power_loss_directory_durability_claimed')}}
    c.validate_result(result,plan);phase('completed_cpu_state_equality');files.write(cwd/'migration-result.json',c.canonical(result));return result

def diagnostic(error):
    frames=[];tb=error.__traceback__;allowed={Path(__file__).name,'dfine_windows_lab800_migration.py','migrate-dfine-windows-checkpoint-v5.py',
        'dfine_windows_checkpoint_migration_v5.py','dfine_checkpoint_migration.py','dfine_windows_runtime.py','dfine_windows_parent_guard.py'}
    while tb:
        source=Path(tb.tb_frame.f_code.co_filename).name
        if source in allowed:frames.append({'source':source,'function':tb.tb_frame.f_code.co_name,'line':tb.tb_lineno})
        tb=tb.tb_next
    return {'phase':_PHASE,'last_io':_FILES.io_evidence() if _FILES else None,'frames':frames[-12:],'raw_message_saved':False}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--manifest',type=Path);p.add_argument('--contract-sha256');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','torch_imported':False,'gpu_used':False}));return 0
    try:run(a.manifest.absolute(),a.contract_sha256);return 0
    except BaseException as error:
        code=str(error) if type(error) is ValueError and re.fullmatch('dfine_windows_migration_[a-z0-9_]{1,130}',str(error)) else None
        failure={'state':'windows_migration_not_qualified','error_type':type(error).__name__,'error_code':code,'diagnostic':diagnostic(error),
            'training_resume_authorized':False,'gpu_used':False,'original_files_modified':False}
        try:
            with (Path.cwd()/'migration-failure.json').open('x',encoding='utf8') as stream:json.dump(failure,stream)
        except OSError:pass
        return 1

if __name__=='__main__':raise SystemExit(main())
