"""Fixed Windows A5 TRAIN/resume and CPU post-exit audit roles; inert on import."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
from types import ModuleType,SimpleNamespace


def write(path,value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    temporary=path.with_suffix('.tmp')
    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def run(manifest_path,contract_sha):
    project=Path(__file__).resolve().parents[2];cwd=Path.cwd().absolute()
    if os.name!='nt' or not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode or manifest_path!=cwd/'manifest.json':
        raise ValueError('dfine_windows_train_owned_nosite_start_required')
    import hashlib
    raw=(project/'mnc_harness/dfine_windows_training_contract_v2.py').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=contract_sha:raise ValueError('dfine_windows_train_contract_changed')
    contract=ModuleType('_fixed_windows_training_contract');contract.__file__=str(project/'mnc_harness/dfine_windows_training_contract_v2.py')
    sys.modules[contract.__name__]=contract;exec(compile(raw,contract.__file__,'exec'),contract.__dict__)
    mc=contract.load(project/contract.MIGRATION['contract'][0],contract.MIGRATION['contract'][1],'_fixed_windows_migration_reader')
    manifest=mc.parse(mc.bounded_raw(manifest_path));registration=contract.registration(manifest['source_registration'])
    if mc.fingerprint(registration)!=manifest['source_registration_sha256']:raise ValueError('dfine_windows_train_profile_changed')
    for pin in registration['sources'].values():mc.bounded_raw(project/pin['path'],pin['sha256'],512*1024)
    mc.bounded_raw(__file__,registration['sources']['worker']['sha256'],512*1024)
    io_pin=registration['sources']['io'];adapter=contract.load(project/io_pin['path'],io_pin['sha256'],'_fixed_windows_train_io')
    file_helpers=contract.load(project/contract.MIGRATION['worker'][0],contract.MIGRATION['worker'][1],'_fixed_windows_owned_fd_io')
    assets_root=project/'runtime/dfine-windows-assets-v1'
    for relative,pin in manifest['assets_code_pins'].items():mc.bounded_raw(assets_root/relative,pin,512*1024)
    sys.path.insert(0,str(assets_root/'code'))
    from mnc_harness import dfine_windows_runtime as runtime
    from mnc_harness import dfine_training as geometry
    mc.bounded_raw(runtime.__file__,contract.RUNTIME_SOURCE_SHA);mc.bounded_raw(geometry.__file__,contract.GEOMETRY_SHA)
    cpu=manifest['role']=='post_exit_cpu_audit';contract.require(manifest['role'] in ('train_gpu','post_exit_cpu_audit'),'fixed_role_required')
    owner=mc.parse(mc.bounded_raw(cwd/'owner-context.json'));first=runtime.native_environment(owner,cpu_only=cpu)
    parent_guard=contract.load(project/contract.SOURCES['parent_guard'],contract.FIXED_CONTROL_SOURCES['parent_guard'],
        '_fixed_windows_train_parent_guard')
    header=manifest['parent_guard'];parent_guard.validate_header(header)
    contract.require(header['child']=={k:owner[k] for k in ('pid','owner_sid','process_created_filetime')}
        and header['job_id']==owner['job_id'] and header['cwd']==str(cwd)
        and header['parent_source_sha256']==registration['sources']['parent']['sha256']
        and header['registration_sha256']==manifest['source_registration_sha256'],'parent_guard_header_changed')
    class Monitor:
        def __init__(self):self.checks=0;self.sequence=0;self.last_heartbeat=None;self.maximum_read_seconds=0.;self.heartbeat_bytes=0
        def sample(self):
            started=time.monotonic()
            contract.require(runtime.native_environment(owner,cpu_only=cpu)==first,'native_context_changed')
            runtime.check_host(runtime.host_resources(cwd))
            raw=parent_guard.read_heartbeat_snapshot(cwd/'parent-control-heartbeat.json',header);self.heartbeat_bytes+=len(raw)
            value=mc.parse(raw);checked=time.monotonic()
            self.sequence=parent_guard.validate_heartbeat(value,header,now=checked,previous_sequence=self.sequence)
            self.maximum_read_seconds=max(self.maximum_read_seconds,checked-started)
            contract.require(0<=checked-started<=5,'direct_native_or_heartbeat_read_stall')
            self.last_heartbeat=value;self.checks+=1
        def evidence(self):
            return {'header':header,'observed_sequence':self.sequence,'last_heartbeat':self.last_heartbeat,
                'direct_native_checks':self.checks,'maximum_direct_check_duration_seconds':self.maximum_read_seconds,
                'inter_io_elapsed_is_resource_gap':False}
    monitor=Monitor();files=file_helpers.Files(mc,monitor,owner['owner_sid'],[cwd,Path(manifest['resume']['path']).parent.parent])
    env=project/'runtime/environments/dfine-cuda-cp312-v1';site=env/'Lib/site-packages';runtime.verify_base_python()
    files.bind_runtime(env/'installed-runtime-manifest.json',env);runtime.file_hash=files.runtime_hash
    raw=mc.bounded_raw(assets_root/'code/mnc_harness/adapters/dfine_worker.py',contract.A5_SHA,512*1024)
    a5=ModuleType('_fixed_registered_windows_training_a5');a5.__file__=str(assets_root/'code/mnc_harness/adapters/dfine_worker.py')
    sys.modules[a5.__name__]=a5;exec(compile(raw,a5.__file__,'exec'),a5.__dict__)
    original_train=a5.train;train_code=original_train.__code__;a5.file_hash=files.hash
    def inputs():
        assets=a5._verify_assets(assets_root/'assets.json')
        data=geometry.validate_original_training_manifest(a5._read_json(cwd/'train-manifest.json'))
        settings=geometry.TrainSettings(**a5._read_json(cwd/'settings.json'))
        contract.require(a5._binding(assets,data,settings)==manifest['binding'],'unchanged_windows_binding_required')
        for sample in data['samples']:
            contract.require(files.hash(sample['image_path'])==sample['image_sha256'],'original_train_image_changed')
        return {'source_tree_fingerprint':assets['source_tree_fingerprint'],'weights_sha256':assets['weights_sha256'],
            'train_member_fingerprint':data['member_fingerprint'],'settings_sha256':settings.fingerprint,'image_count':len(data['samples'])}
    runtime_before=runtime.verify_runtime(env/'installed-runtime-manifest.json',contract.RUNTIME_SHA,env);inputs_before=inputs()
    publication=adapter.Publication(files,output=cwd/'training',readable_folders=[Path(manifest['resume']['path']).parent.parent,
        Path(manifest['selected_output'])] if cpu else [Path(manifest['resume']['path']).parent.parent],binding=manifest['binding'],
        publisher_sha256=io_pin['sha256'],registered_publishers={io_pin['sha256'],contract.MIGRATION['worker'][1]},monitor=monitor)
    if cpu:
        contract.require(manifest.get('gpu_stage_externally_cleaned') is True,'gpu_exit_must_precede_cpu_audit')
        selected=publication.resolve(Path(manifest['selected_output'])/'latest.checkpoint.json',verify_payload=True)
        durable=durable_record(selected)
        monitor.sample()
        write(cwd/'result.json',{'state':'post_gpu_exit_runtime_inputs_checkpoint_verified','runtime':runtime_before,'inputs':inputs_before,
            'durable_checkpoint':durable,'publication_source_sha256':selected['receipt']['publication_source_sha256'],
            'gpu_stage_job_id':manifest['gpu_stage_job_id'],'selected_payload_bytes_reverified':True,'gpu_used':False,'gpu_queried':False,
            'source_pins_unchanged':True,'native_before':first,'native_after':runtime.native_environment(owner,cpu_only=True),
            'parent_guard':monitor.evidence()})
        return 0
    sys.path.insert(0,str(site));original_import=a5._import_runtime
    def imports(assets):
        torch,vision,classes=original_import(assets);runtime.configure_allocator(torch,vision,site);return torch,vision,classes
    a5._import_runtime=imports;a5._runtime_environment=lambda device:runtime.native_environment(owner) if device=='cuda' else (_ for _ in ()).throw(ValueError('dfine_windows_train_cuda_required'))
    # The original import is only invoked from unchanged A5.train below.
    resume=manifest['resume'];expected={k:resume[k] for k in ('cursor','updates','committed_exposures')}
    state=adapter.install(a5,torch_runtime=None,publication=publication,files=files,output=cwd/'training',resume_expected=expected,
        capability=manifest['mode']=='resume_capability',stop_path=cwd/'cancel.json',soft_deadline=manifest['soft_deadline_monotonic'],clock=time.monotonic,
        memory_snapshot=lambda torch:memory_snapshot(torch,runtime,owner))
    args=SimpleNamespace(mode='train',assets=assets_root/'assets.json',output=cwd/'training',device='cuda',train_manifest=cwd/'train-manifest.json',
        settings=cwd/'settings.json',resume=Path(resume['path']),resume_sha256=resume['sha256'],
        fit_receipt=cwd/'fit-receipt.json',fit_receipt_sha256=manifest['fit_receipt_sha256'])
    failure=None
    try:
        contract.require(a5.train.__code__ is train_code,'original_train_code_changed')
        code=a5.train(args,probe=False)
        selected=publication.resolve(cwd/'training/latest.checkpoint.json',verify_payload=True)
        receipt=mc.parse(files.raw(cwd/'training/training-result.json',limit=1024**2))
        monitor.sample()
        write(cwd/'result.json',{'state':'windows_a5_training_exited','binding':manifest['binding'],'runtime_before':runtime_before,'inputs_before':inputs_before,
            'original_a5_sha256':contract.A5_SHA,'train_code_unchanged':a5.train.__code__ is train_code,'model_math_unchanged':True,
            'native_before':first,'native_after':runtime.native_environment(owner),
            'resume_from_coco':False,'restore_evidence':state['restore'],'new_committed':state['committed'],
            'checkpoint_lifecycle':state['checkpoint_lifecycle'],
            'stop_requested':state['stop_requested'],'training_result':receipt,'durable_checkpoint':durable_record(selected),
            'backend_training_bitwise_identity_claimed':False,'gpu_used':True,'source_pins_unchanged':True,'parent_guard':monitor.evidence()})
        return code
    except BaseException as error:
        failure=error
        write(cwd/'failure.json',{'error_type':type(error).__name__,'phase':a5._CURRENT_PHASE,'diagnostic':a5.exception_diagnostic(error),
            'restore_evidence':state['restore'],'new_committed':state['committed'],'checkpoint_lifecycle':state['checkpoint_lifecycle'],
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_train_[a-z0-9_]+',str(error)) else None,
            'training_qualified':False,'parent_guard':monitor.evidence()})
        raise
    finally:
        state['objects']=None  # No retained model/optimizer reference during parent teardown/audit.


def memory_snapshot(torch,runtime,owner):
    # Reuse the separately frozen V2 own-memory reader only, not its probe-only
    # restore wrapper. Exact source is verified before this function is called.
    project=Path(__file__).resolve().parents[2];path=project/'mnc_harness/adapters/dfine_windows_worker_v2.py'
    import hashlib
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!='533b2a6b3f9cfbfd0be21cf68d7200310cf97e93cf09e70a5bbfe0ea11e72a6f':
        raise ValueError('dfine_windows_train_memory_reader_source_changed')
    module=ModuleType('_fixed_train_own_memory_reader');module.__file__=str(path)
    exec(compile(raw,str(path),'exec'),module.__dict__)
    return module.memory_snapshot(torch,runtime=runtime,owner=owner)


def durable_record(selected):
    s=selected['receipt']
    return {**{k:s[k] for k in ('binding','settings_sha256','cursor','updates','committed_exposures','purpose','gradients_pending','checkpoint_protocol')},
        **{k:selected[k] for k in ('path','sha256','bytes')},'receipt':{'path':selected['receipt_path'],'sha256':selected['receipt_sha256']},
        'pointer':{'path':selected['pointer_path'],'sha256':selected['pointer_sha256']},
        'commit':{'path':str(Path(selected['pointer_path']).parent/selected['pointer']['commit']['path']),'sha256':selected['pointer']['commit']['sha256']},
        **{k:s[k] for k in ('precision_policy','runtime_precision_override','settings_amp_declaration','settings_amp_controls_runtime',
            'scaler_enabled','autocast_enabled','tf32_allowed','effective_grad_scaler_scale')}}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--manifest',type=Path);p.add_argument('--contract-sha256')
    a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:return run(a.manifest.absolute(),a.contract_sha256)
    except BaseException as error:
        if not (Path.cwd()/'failure.json').exists():write(Path.cwd()/'failure.json',{'error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_train_[a-z0-9_]+',str(error)) else None,
            'training_qualified':False})
        return 1


if __name__=='__main__':raise SystemExit(main())
