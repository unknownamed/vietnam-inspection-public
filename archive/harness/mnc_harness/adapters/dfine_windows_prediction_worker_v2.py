"""Fixed DEV25 A5 prediction or post-GPU CPU audit. No arbitrary photo CLI."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from types import ModuleType,SimpleNamespace

PHASE='not_started'


def phase(value):
    global PHASE
    PHASE=value


def failure_details(error):
    allowed={'dfine_windows_prediction_worker_v2.py','dfine_windows_evaluation_v2.py','dfine_windows_parent_guard.py',
        'migrate-dfine-windows-checkpoint-v5.py','dfine_windows_runtime.py','dfine_windows_training_io.py','dfine_worker.py',
        'dfine_windows_training_worker_v4.py'}
    frames=[];tb=error.__traceback__
    while tb is not None:
        frame=tb.tb_frame.f_code;name=Path(frame.co_filename).name
        if name in allowed and re.fullmatch('[A-Za-z_][A-Za-z0-9_]{0,100}',frame.co_name):
            frames.append({'source':name,'function':frame.co_name,'line':tb.tb_lineno})
        tb=tb.tb_next
    text=str(error)
    return {'exception_type':type(error).__name__,'phase':PHASE,'frames':frames[-12:],
        'error_code':text if type(error) is ValueError and len(text)<=160 and re.fullmatch(r'dfine_windows_[a-z0-9_]+',text) else None,
        'evaluation_qualified':False}


def write(path,value):
    raw=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    with Path(path).open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())


def install_prediction_io(a5,*,files,publication,runtime,owner,site):
    """Bootstrap/I/O only: the original predict code object is retained."""
    original=a5._import_runtime;code=a5.predict.__code__;loads=[];bootstrap={}
    def capture(value):
        # Keep bounded metadata, never a second retained model/optimizer state.
        loads.append({'binding':value.get('binding'),'cursor':value.get('cursor'),
            'updates':value.get('updates'),'committed_exposures':value.get('committed_exposures')})
    proxy=publication.proxy_type
    def imports(assets):
        torch,vision,classes=original(assets);bootstrap['allocator_policy']=runtime.configure_allocator(torch,vision,site);bootstrap['torch']=torch
        return proxy(torch,files,SimpleNamespace(append=capture)),vision,classes
    a5._import_runtime=imports;a5.file_hash=files.hash
    a5._published_training_payload=publication.published
    a5._runtime_environment=lambda device:runtime.native_environment(owner) if device=='cuda' else (_ for _ in ()).throw(ValueError('dfine_windows_dev_cuda_required'))
    return code,loads,bootstrap


def run(manifest_path,contract_sha):
    phase('owned_startup')
    project=Path(__file__).resolve().parents[2];cwd=Path.cwd().absolute()
    if os.name!='nt' or not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode or manifest_path!=cwd/'manifest.json':
        raise ValueError('dfine_windows_dev_owned_nosite_start_required')
    path=project/'mnc_harness/dfine_windows_evaluation_v2.py';raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=contract_sha:raise ValueError('dfine_windows_dev_contract_changed')
    c=ModuleType('_fixed_windows_dev_contract');c.__file__=str(path);sys.modules[c.__name__]=c
    exec(compile(raw,str(path),'exec'),c.__dict__)
    manifest=c.parse(c.read(manifest_path,limit=256*1024));registration=c.registration(manifest['source_registration'])
    c.require(manifest['source_registration_sha256']==c.fingerprint(registration),'profile_changed');c.sources_unchanged(registration)
    c.read(__file__,registration['sources']['worker']['sha256'],512*1024)
    dependencies=registration['dependencies']
    migration=c.load(project/dependencies['migration_contract']['path'],dependencies['migration_contract']['sha256'],'_windows_dev_fd_contract')
    helper=c.load(project/dependencies['migration_worker']['path'],dependencies['migration_worker']['sha256'],'_windows_dev_fd_helper')
    io=c.load(project/dependencies['train_io']['path'],dependencies['train_io']['sha256'],'_windows_dev_publication')
    parent_guard=c.load(project/dependencies['parent_guard']['path'],dependencies['parent_guard']['sha256'],'_windows_dev_parent_heartbeat')
    assets_root=project/'runtime/dfine-windows-assets-v1';env=project/'runtime/environments/dfine-cuda-cp312-v1';site=env/'Lib/site-packages'
    phase('registered_assets_code')
    source_helper=c.load(project/dependencies['train_worker']['path'],dependencies['train_worker']['sha256'],'_fixed_dev_assets_source_gate')
    source_helper.verified_assets_code(migration,assets_root,manifest['assets_code_pins'])
    sys.path.insert(0,str(assets_root/'code'))
    runtime=c.load(project/dependencies['runtime_profile']['path'],dependencies['runtime_profile']['sha256'],
        '_fixed_windows_dev_explicit_twelve_gib_runtime')
    from mnc_harness import dfine_training as geometry
    c.read(runtime.__file__,c.RUNTIME_SOURCE_SHA);c.read(geometry.__file__,c.GEOMETRY_SHA)
    role=manifest['role'];cpu=role=='post_exit_cpu_audit';c.require(role in ('predict_gpu','post_exit_cpu_audit'),'fixed_role_required')
    owner=c.parse(c.read(cwd/'owner-context.json'));first=runtime.native_environment(owner,cpu_only=cpu)
    header=manifest['parent_guard'];parent_guard.validate_header(header)
    c.require(header['child']=={k:owner[k] for k in ('pid','owner_sid','process_created_filetime')}
        and header['job_id']==owner['job_id'] and header['cwd']==str(cwd)
        and header['parent_source_sha256']==registration['sources']['parent']['sha256']
        and header['registration_sha256']==c.fingerprint(registration),'parent_header_binding_changed')
    class Monitor:
        def __init__(self):self.checks=0;self.sequence=0;self.last_heartbeat=None;self.max_read=0.;self.heartbeat_bytes=0
        def sample(self):
            started=time.monotonic()
            c.require(runtime.native_environment(owner,cpu_only=cpu)==first,'native_context_changed')
            runtime.check_host(runtime.host_resources(cwd))
            raw=parent_guard.read_heartbeat_snapshot(cwd/'parent-control-heartbeat.json',header)
            self.heartbeat_bytes+=len(raw)
            value=c.parse(raw);now=time.monotonic()
            self.sequence=parent_guard.validate_heartbeat(value,header,now=now,previous_sequence=self.sequence)
            c.require(0<=now-started<=5,'direct_control_read_stall');self.max_read=max(self.max_read,now-started)
            self.last_heartbeat=value;self.checks+=1
        def evidence(self):
            return {'header':header,'observed_sequence':self.sequence,'last_heartbeat':self.last_heartbeat,
                'direct_native_checks':self.checks,'maximum_direct_check_duration_seconds':self.max_read,
                'inter_io_elapsed_is_resource_gap':False}
    monitor=Monitor();checkpoint=manifest['checkpoint'];source_folder=Path(checkpoint['pointer']['path']).parent
    roots=[cwd,assets_root,env,source_folder]
    roots.extend(Path(row['image_path']).parent for row in manifest['request']['samples'])
    if cpu:roots.append(Path(manifest['gpu_cwd']))
    files=helper.Files(migration,monitor,owner['owner_sid'],roots)
    phase('bind_registered_runtime');files.bind_runtime(env/'installed-runtime-manifest.json',env)
    runtime.file_hash=files.runtime_hash;runtime.verify_base_python()
    a5path=assets_root/'code/mnc_harness/adapters/dfine_worker.py'
    a5=c.load(a5path,c.A5_SHA,'_fixed_windows_dev_original_a5');a5.file_hash=files.hash
    request=geometry.validate_inference_request(manifest['request'])
    c.require(len(request['samples'])==25 and request['role']=='DEV_INPUTS_ONLY','fixed_dev25_request_required')
    pub=io.Publication(files,output=cwd/'unused-training-output',readable_folders=[source_folder],binding=checkpoint['binding'],
        publisher_sha256=c.IO_SHA,registered_publishers={c.IO_SHA},monitor=monitor)
    phase('published_checkpoint_sha');selected=pub.resolve(checkpoint['pointer']['path'],expected_binding=checkpoint['binding'],
        expected_settings_sha256=checkpoint['settings_sha256'],expected_pointer_sha256=checkpoint['pointer']['sha256'],verify_payload=True)
    c.require(selected['path']==checkpoint['path'] and selected['sha256']==checkpoint['sha256']
        and selected['receipt_sha256']==checkpoint['receipt']['sha256'],'published_checkpoint_changed')
    def inputs():
        assets=a5._verify_assets(assets_root/'assets.json')
        train=geometry.validate_original_training_manifest(a5._read_json(cwd/'train-manifest.json'))
        settings=geometry.TrainSettings(**a5._read_json(cwd/'settings.json'))
        c.require(a5._binding(assets,train,settings)==checkpoint['binding'],'trained_binding_changed')
        for sample in request['samples']:
            c.require(files.hash(sample['image_path'])==sample['image_sha256'],'fixed_dev_image_bytes_changed')
        return {'binding':checkpoint['binding'],'sample_count':25,'request_sha256':c.fingerprint(request)}
    phase('whole_runtime_before' if not cpu else 'whole_runtime_after_gpu')
    runtime_before=runtime.verify_runtime(env/'installed-runtime-manifest.json',c.RUNTIME_SHA,env)
    phase('fixed_dev_inputs');inputs_before=inputs()
    if cpu:
        c.require(manifest.get('gpu_stage_externally_cleaned') is True,'gpu_cleanup_before_cpu_required')
        prediction=Path(manifest['gpu_cwd'])/'predictions.json';pin=files.hash(prediction)
        c.require(pin==manifest['prediction_sha256'],'prediction_changed_after_gpu')
        c.sources_unchanged(registration)
        write(cwd/'result.json',{'state':'post_gpu_exit_dev_runtime_inputs_payload_verified','runtime':runtime_before,'inputs':inputs_before,
            'request_sha256':c.fingerprint(request),'checkpoint_sha256':selected['sha256'],'selected_payload_bytes_reverified':True,
            'prediction_sha256':pin,'gpu_stage_job_id':manifest['gpu_stage_job_id'],'gpu_used':False,'gpu_queried':False,
            'parent_guard':monitor.evidence(),
            'native_before':first,'native_after':runtime.native_environment(owner,cpu_only=True)})
        return 0
    write(cwd/'request.json',request);sys.path.insert(0,str(site));pub.proxy_type=io.TorchLoadProxy
    code,loads,bootstrap=install_prediction_io(a5,files=files,publication=pub,runtime=runtime,owner=owner,site=site)
    args=SimpleNamespace(assets=assets_root/'assets.json',request=cwd/'request.json',checkpoint=Path(checkpoint['path']),
        checkpoint_sha256=checkpoint['sha256'],device='cuda',output=cwd/'predictions.json')
    phase('original_a5_predict');c.require(a5.predict.__code__ is code,'original_predict_changed');exit_code=a5.predict(args)
    c.require(exit_code==0 and len(loads)==1 and loads[0]['binding']==checkpoint['binding'],'single_original_prediction_load_required')
    raw=c.read(cwd/'predictions.json',limit=64*1024**2);value=c.parse(raw)
    c.require(value['checkpoint_sha256']==checkpoint['sha256'] and set(value['samples'])=={s['sample_id'] for s in request['samples']},'prediction_members_changed')
    c.sources_unchanged(registration)
    write(cwd/'result.json',{'state':'windows_a5_fixed_dev_predictions_completed','original_a5_sha256':c.A5_SHA,
        'predict_code_unchanged':a5.predict.__code__ is code,'request_sha256':c.fingerprint(request),'checkpoint_sha256':checkpoint['sha256'],
        'runtime_before':runtime_before,'inputs_before':inputs_before,'FD_weights_only_cpu_load':True,
        'safe_globals_cleared_and_empty':True,'model_optimizer_rng_math_changed':False,'prediction_sha256':c.digest(raw),
        'allocator_policy':bootstrap['allocator_policy'],'peak_allocated_bytes':bootstrap['torch'].cuda.max_memory_allocated(),
        'peak_reserved_bytes':bootstrap['torch'].cuda.max_memory_reserved(),
        'parent_guard':monitor.evidence(),
        'gpu_used':True,'native_before':first,'native_after':runtime.native_environment(owner)})
    return 0


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--manifest',type=Path);p.add_argument('--contract-sha256')
    a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:return run(a.manifest.absolute(),a.contract_sha256)
    except BaseException as error:
        # Do not dump tensors, input identities, environment or arbitrary text.
        if not (Path.cwd()/'failure.json').exists():write(Path.cwd()/'failure.json',failure_details(error))
        return 1


if __name__=='__main__':raise SystemExit(main())
