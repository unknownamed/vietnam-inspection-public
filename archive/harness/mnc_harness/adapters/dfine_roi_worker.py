"""Lazy native ROI-crop prediction; original A5 predict/math is retained.

The reviewed DEV worker supplies native bootstrap/FD/audit code only. Its
request role, fixed batch count and result labels are explicitly replaced.
No DEV input or whole operator photograph is presented to the model.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import sys
from types import ModuleType,SimpleNamespace,FunctionType

PROJECT=Path(__file__).resolve().parents[2]
ROOT=PROJECT/'runtime/dfine-roi-operator-v1'
BASE_WORKER=('mnc_harness/adapters/dfine_windows_prediction_worker_v2.py','ad4fd757017b38d59446d27caeb786b2265b030b58278277a6adca860f491191')
BASE_CONTRACT=('mnc_harness/dfine_windows_evaluation_v2.py','bc3f6d41308f8144d54cf5a2121aca7ca47b1d91a02170d660b3cf46bb97cc9e')
CONTRACT='mnc_harness/dfine_roi_contract.py'
CONTRACT_SHA='604f9f0ea84731b8ad286cbfc7e9e9041f51c63e3cf562cad241904b468a9fc3'
SOURCES={'contract':CONTRACT,'worker':'mnc_harness/adapters/dfine_roi_worker.py',
    'parent':'mnc_harness/dfine_roi_engine.py','entry':'tools/run-dfine-roi-operator.py'}
PURPOSE='reviewed_native_windows_dfine_ROI_crops_v1'
REFERENCES={'reference_worker':BASE_WORKER,'reference_contract':BASE_CONTRACT,
    'reference_parent':('tools/run-dfine-windows-dev-v2.py','61b9f81ad9ac90d589edc1f4b9e1377a7647aacbbe3676d057676d26214fb54e'),
    'reference_scorer':('mnc_harness/dfine_evaluation.py','c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'),
    'reference_tensor_fingerprint':('mnc_harness/dfine_checkpoint_migration.py','dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de')}
PHASE='not_started'


def phase(value):
    global PHASE
    PHASE=value


def fixed(path,pin,name):
    path=Path(path).absolute()
    for p in (path,*path.parents):
        if p.is_symlink() or p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('dfine_roi_source_alias')
    before=path.stat();raw=path.read_bytes()
    key=lambda s:(s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns)
    if (not path.is_file() or before.st_nlink!=1 or not 0<len(raw)<=512*1024
            or key(before)!=key(path.stat()) or hashlib.sha256(raw).hexdigest()!=pin):
        raise ValueError('dfine_roi_fixed_source_changed')
    m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m


def native_contract():
    """Private namespace, never mutate or import the frozen module instance."""
    return fixed(PROJECT/BASE_CONTRACT[0],BASE_CONTRACT[1],'_roi_native_wire_utilities')


def validate_profile(value,c=None):
    c=c or native_contract()
    c.require(type(value) is dict and set(value)=={'schema_version','purpose','sources','dependencies','limits','worker_request_role'}
        and type(value['schema_version']) is int and value['schema_version']==1 and value['purpose']==PURPOSE
        and value['worker_request_role']=='OPERATOR_ROI_CROP_INPUTS_ONLY' and value['limits']==c.LIMITS
        and all(type(value['limits'][k]) is type(v) for k,v in c.LIMITS.items()),'ROI_native_profile_required')
    dependencies={**c.DEPENDENCIES,**{k:v[0] for k,v in REFERENCES.items()}}
    for group,paths in (('sources',SOURCES),('dependencies',dependencies)):
        c.require(type(value[group]) is dict and set(value[group])==set(paths),'ROI_source_roles_required')
        for key,path in paths.items():
            row=value[group][key]
            c.require(type(row) is dict and set(row)=={'path','sha256'} and row['path']==path and c.sha(row['sha256']),
                'ROI_fixed_source_pin_required')
    c.require(all(value['dependencies'][k]['sha256']==pin for k,pin in c.FIXED_DEPENDENCIES.items()),
        'ROI_existing_native_profile_changed')
    c.require(all(value['dependencies'][k]['sha256']==pair[1] for k,pair in REFERENCES.items()),
        'ROI_reference_source_changed')
    return value


def sources_unchanged(value,c=None):
    c=c or native_contract();validate_profile(value,c)
    for group in ('sources','dependencies'):
        for row in value[group].values():c.read(PROJECT/row['path'],row['sha256'],512*1024)


def runtime_contract(project,contract_sha,manifest_path):
    if type(CONTRACT_SHA) is not str or contract_sha!=CONTRACT_SHA:
        raise ValueError('dfine_roi_contract_not_registered')
    wire=fixed(project/CONTRACT,CONTRACT_SHA,'_roi_strict_crop_wire')
    c=native_contract();c.registration=lambda v:validate_profile(v,c)
    c.sources_unchanged=lambda v:sources_unchanged(v,c)
    return c,wire


def require(ok,code):
    if ok is not True:raise ValueError('dfine_roi_'+code)


def model_tensor_fingerprint(model,torch,monitor):
    """All model keys and raw CPU tensor bytes, including integer buffers.

    No casting/filtering or new finiteness claim: source-defined anchor caches
    may contain infinity. The qualified source and strict load retain authority.
    """
    require(type(model) is dict and 0<len(model)<=20000 and all(type(k) is str and 0<len(k)<=1024 for k in model),
        'all_model_tensor_keys_required')
    for value in model.values():
        monitor.sample()
        require(isinstance(value,torch.Tensor) and value.device.type=='cpu'
            and value.layout==torch.strided and not value.is_quantized and not value.is_complex()
            and (not value.is_floating_point() or value.dtype==torch.float32),'original_cpu_FP32_model_tensors_required')
    path,pin=REFERENCES['reference_tensor_fingerprint']
    return fixed(PROJECT/path,pin,'_roi_exact_model_fingerprint').fingerprint_state(model,torch,monitor)


def load_cpu_state(torch,files,path):
    """Only an owned stable FD and empty explicit safe globals; no RNG restore."""
    torch.serialization.clear_safe_globals()
    require(torch.serialization.get_safe_globals()==[],'empty_safe_globals_required')
    try:
        with files.reader(Path(path)) as stream:value=torch.load(stream,map_location='cpu',weights_only=True)
        require(torch.serialization.get_safe_globals()==[],'safe_globals_changed_during_load')
        return value
    finally:
        torch.serialization.clear_safe_globals()


class BoundedWriter(io.RawIOBase):
    def __init__(self,stream,files):super().__init__();self.stream,self.files=stream,files
    def writable(self):return True
    def tell(self):return self.stream.tell()
    def flush(self):
        if not self.stream.closed:self.stream.flush()
    def write(self,value):
        view=memoryview(value).cast('B');done=0
        require(self.stream.tell()+len(view)<=self.files.c.LIMIT,'model_payload_size_exceeded')
        while done<len(view):
            part=view[done:done+1024**2];self.files.tick(len(part));n=self.stream.write(part)
            require(n==len(part),'model_payload_short_write');done+=n
        return done


def validate_model_payload(value,*,origin_sha256,torch,monitor,precision):
    require(type(value) is dict and set(value)=={'schema_version','purpose','model','origin_checkpoint_sha256',
        'model_tensor_fingerprint','precision'} and type(value['schema_version']) is int and value['schema_version']==1
        and value['purpose']=='dfine_model_only_inference_v1' and value['origin_checkpoint_sha256']==origin_sha256
        and value['precision']==precision and all(type(value['precision'].get(k)) is type(v) for k,v in precision.items()),
        'model_only_inference_payload_required')
    actual=model_tensor_fingerprint(value['model'],torch,monitor)
    require(actual==value['model_tensor_fingerprint'],'model_tensor_fingerprint_changed')
    return actual


def export_checkpoint(torch,files,source_copy,source_checkpoint,native_binding,output,monitor):
    """Source-only model export. No optimizer/scaler/RNG in the new payload."""
    c=native_contract();path=Path(source_copy['path']);origin=source_checkpoint
    require(type(source_copy) is dict and set(source_copy)=={'path','sha256'} and path.is_absolute()
        and source_copy['sha256']==origin['sha256'] and c.sha(origin['sha256'])
        and type(origin.get('updates')) is int and origin['updates']==2520
        and type(origin.get('committed_exposures')) is int and origin['committed_exposures']==39920
        and origin.get('cursor')=={'epoch':40,'index':0}
        and all(type(origin['cursor'][k]) is int for k in ('epoch','index')),'qualified_final_source_required')
    require(not torch.cuda.is_initialized(),'CPU_export_must_not_initialize_CUDA')
    before=files.hash(path);require(before==origin['sha256'],'source_checkpoint_bytes_changed')
    state=load_cpu_state(torch,files,path)
    require(type(state) is dict and state.get('purpose')=='training' and state.get('gradients_pending') is False
        and state.get('scaler')=={} and state.get('checkpoint_protocol')=='immutable_generation_commit_pointer_v1'
        and state.get('binding')==origin['binding']
        and all(type(state.get(k)) is type(origin[k]) and state[k]==origin[k] for k in ('updates','committed_exposures','cursor'))
        and c.fingerprint(state.get('settings'))==origin['binding']['settings_sha256']
        and all(type(state.get(k)) is type(v) and state[k]==v for k,v in c.PRECISION.items()),'source_internal_binding_or_precision_changed')
    require(type(native_binding) is dict and set(native_binding)==set(origin['binding'])
        and all(v==native_binding[k] for k,v in origin['binding'].items() if k!='runtime_pins_fingerprint')
        and c.sha(native_binding.get('runtime_pins_fingerprint')),'only_native_runtime_binding_may_differ')
    model=state['model'];source_fp=model_tensor_fingerprint(model,torch,monitor);del state
    payload={'schema_version':1,'purpose':'dfine_model_only_inference_v1','model':model,
        'origin_checkpoint_sha256':origin['sha256'],'model_tensor_fingerprint':source_fp,'precision':dict(c.PRECISION)}
    before_save=model_tensor_fingerprint(payload['model'],torch,monitor)
    output=Path(output).absolute();require(output==Path.cwd().absolute()/'inference' and not output.exists(),
        'fresh_owned_inference_directory_required')
    files.checked(output.parent,directory=True);output.mkdir();files.checked(output,directory=True)
    target=output/'model-only.pth'
    with target.open('xb') as stream:
        writer=BoundedWriter(stream,files);torch.save(payload,writer);writer.flush();os.fsync(stream.fileno())
    files.checked(target);payload_sha=files.hash(target);size=files.checked(target).st_size
    reloaded=load_cpu_state(torch,files,target)
    after_reload=validate_model_payload(reloaded,origin_sha256=origin['sha256'],torch=torch,monitor=monitor,precision=c.PRECISION)
    require(source_fp==before_save==after_reload,'all_original_model_tensor_bytes_required');del reloaded
    after=files.hash(path)
    require(files.hash(target)==payload_sha and after==before and not torch.cuda.is_initialized(),
        'export_bytes_or_CPU_scope_changed')
    metadata={'schema_version':1,'purpose':'dfine_model_only_inference_metadata_v1',
        'origin_checkpoint':{'path':origin['path'],'sha256':origin['sha256']},
        'payload':{'path':str(target),'sha256':payload_sha,'bytes':size},'model_tensor_fingerprint':source_fp,
        'native_binding':native_binding,'original_a5_sha256':c.A5_SHA,'geometry_sha256':c.GEOMETRY_SHA,
        'source_runtime_manifest_sha256':c.RUNTIME_SHA,'training_resume_authorized':False,
        'scores_are_calibrated_probabilities':False}
    side=output/'model-only.json';raw=c.canonical(metadata);files.write(side,raw)
    return {'state':'native_model_only_export_and_reload_verified','source_sha256_before':before,'source_sha256_after':after,
        'model_tensor_identity':{'source':source_fp,'before_serialization':before_save,'after_reload':after_reload,'all_equal':True},
        'artifact':{'path':str(target),'sha256':payload_sha,'bytes':size},
        'metadata':{'path':str(side),'sha256':c.digest(raw),'value':metadata},
        'gpu_used':False,'gpu_queried':False,'rng_restored':False,'training_resume_authorized':False,
        'model_constructed':False,'optimizer_constructed':False,'original_files_modified':False}


def validate_inference_artifact(artifact,checkpoint,c,files):
    require(type(artifact) is dict and set(artifact)=={'format','payload','metadata'}
        and artifact['format']=='dfine_model_only_inference_v1','model_only_artifact_required')
    for row in (artifact['payload'],artifact['metadata']):
        require(type(row) is dict and set(row)=={'path','sha256'} and Path(row['path']).is_absolute() and c.sha(row['sha256']),
            'exact_model_artifact_pins_required')
    raw=files.raw(artifact['metadata']['path'],artifact['metadata']['sha256'],65536);m=c.parse(raw)
    fields={'schema_version','purpose','origin_checkpoint','payload','model_tensor_fingerprint','native_binding',
        'original_a5_sha256','geometry_sha256','source_runtime_manifest_sha256','training_resume_authorized','scores_are_calibrated_probabilities'}
    require(type(m) is dict and set(m)==fields and type(m['schema_version']) is int and m['schema_version']==1
        and m['purpose']=='dfine_model_only_inference_metadata_v1' and m['training_resume_authorized'] is False
        and m['scores_are_calibrated_probabilities'] is False and m['original_a5_sha256']==c.A5_SHA
        and m['geometry_sha256']==c.GEOMETRY_SHA and m['source_runtime_manifest_sha256']==c.RUNTIME_SHA
        and type(m['origin_checkpoint']) is dict and set(m['origin_checkpoint'])=={'path','sha256'}
        and c.sha(m['origin_checkpoint']['sha256'])
        and type(m['payload']) is dict and set(m['payload'])=={'path','sha256','bytes'}
        and {k:m['payload'][k] for k in ('path','sha256')}==artifact['payload']
        and m['payload']['path']==checkpoint['path'] and m['payload']['sha256']==checkpoint['sha256']
        and m['native_binding']==checkpoint['binding'] and checkpoint['settings_sha256']==m['native_binding']['settings_sha256']
        and type(m['payload']['bytes']) is int and 0<m['payload']['bytes']<=2*1024**3
        and files.checked(m['payload']['path']).st_size==m['payload']['bytes']
        and files.hash(m['payload']['path'])==m['payload']['sha256'],'model_only_metadata_binding_changed')
    return m


def build_predict_from_A5(a5,load_operator_artifact):
    """Replace only TRAIN checkpoint loading; preserve every prediction AST node."""
    original=a5.predict;tree=ast.parse(fixed_source_a5(a5))
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='predict')
    start=next(i for i,n in enumerate(node.body) if isinstance(n,ast.Assign)
        and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='pin')
    end=next(i for i,n in enumerate(node.body) if isinstance(n,ast.Delete)
        and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='checkpoint')
    require(start<end,'exact_A5_checkpoint_loading_block_required')
    replacement=ast.parse('pin = load_operator_artifact(torch, model, args.checkpoint, args.checkpoint_sha256, assets)').body
    node.body=node.body[:start]+replacement+node.body[end+1:];ast.fix_missing_locations(node)
    exec(compile(ast.Module(body=[node],type_ignores=[]),a5.__file__,'exec'),{**a5.__dict__,
        'load_operator_artifact':load_operator_artifact,'__name__':a5.__name__},namespace:={})
    result=namespace['predict'];result.__wrapped__=original
    return result


def fixed_source_a5(a5):
    path=Path(a5.__file__);raw=path.read_bytes();require(hashlib.sha256(raw).hexdigest()==native_contract().A5_SHA,'original_A5_source_changed')
    return raw


def strict_model_state_load(model,source):
    target=model.state_dict()
    require(set(target)==set(source) and all(tuple(target[k].shape)==tuple(v.shape) and target[k].dtype==v.dtype
        for k,v in source.items()),'model_key_shape_or_dtype_changed')
    return model.load_state_dict(source,strict=True)


def install_roi_prediction_io(a5,*,files,publication,runtime,owner,site,manifest,c):
    if manifest.get('inference_artifact') is None:
        base=fixed(PROJECT/BASE_WORKER[0],BASE_WORKER[1],'_roi_legacy_prediction_io')
        return base.install_prediction_io(a5,files=files,publication=publication,runtime=runtime,owner=owner,site=site)
    original=a5._import_runtime;loads=[];bootstrap={};artifact=manifest['inference_artifact'];checkpoint=manifest['checkpoint']
    def imports(assets):
        result=original(assets);torch,vision,classes=result
        bootstrap['allocator_policy']=runtime.configure_allocator(torch,vision,site);bootstrap['torch']=torch
        return result
    def load_operator_artifact(torch,model,path,expected,assets):
        require(str(path)==checkpoint['path'] and expected==checkpoint['sha256'],'fixed_inference_artifact_changed')
        metadata=validate_inference_artifact(artifact,checkpoint,c,files)
        require(metadata['origin_checkpoint']=={k:manifest['source_checkpoint'][k] for k in ('path','sha256')},
            'inference_original_checkpoint_changed')
        require(metadata['native_binding']['runtime_pins_fingerprint']==a5.digest(assets['runtime_pins']),'inference_runtime_binding_changed')
        value=load_cpu_state(torch,files,path)
        fp=validate_model_payload(value,origin_sha256=metadata['origin_checkpoint']['sha256'],torch=torch,
            monitor=files.monitor,precision=c.PRECISION)
        require(fp==metadata['model_tensor_fingerprint'],'inference_model_bytes_changed')
        strict_model_state_load(model,value['model']);del value
        loads.append({'purpose':'dfine_model_only_inference_v1','payload_sha256':expected,'model_tensor_fingerprint':fp})
        return {'sha256':expected}
    a5._import_runtime=imports;a5.file_hash=files.hash
    a5._runtime_environment=lambda device:runtime.native_environment(owner) if device=='cuda' else (_ for _ in ()).throw(ValueError('dfine_roi_cuda_required'))
    a5.predict=build_predict_from_A5(a5,load_operator_artifact)
    return a5.predict.__code__,loads,bootstrap


def checkpoint_folder(checkpoint,manifest):
    return Path(manifest['inference_artifact']['metadata']['path']).parent if manifest.get('inference_artifact') is not None else Path(checkpoint['pointer']['path']).parent


def prediction_load_verified(loads,checkpoint,manifest):
    if len(loads)!=1:return False
    if manifest.get('inference_artifact') is None:return loads[0].get('binding')==checkpoint['binding']
    return loads[0].get('purpose')=='dfine_model_only_inference_v1' and loads[0].get('payload_sha256')==checkpoint['sha256']


def set_legacy_publication_proxy(publication,proxy):
    # A model-only artifact is not a TRAIN publication and has no proxy slot.
    if publication is not None:publication.proxy_type=proxy


def build_export_run(base):
    """Reuse the original native bootstrap/Monitor up to model import, CPU only."""
    tree=ast.parse((PROJECT/BASE_WORKER[0]).read_bytes())
    require(hashlib.sha256((PROJECT/BASE_WORKER[0]).read_bytes()).hexdigest()==BASE_WORKER[1],'export_bootstrap_reference_changed')
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run')
    end=next(i for i,n in enumerate(node.body) if isinstance(n,ast.Assign)
        and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='a5path')
    node.body=node.body[:end];source=ast.unparse(node)
    begin=source.index("path = project / 'mnc_harness/dfine_windows_evaluation_v2.py'")
    end=source.index('manifest = c.parse(',begin)
    source=source[:begin]+'c, wire = runtime_contract(project, contract_sha, manifest_path)\n    '+source[end:]
    edits={
        "cpu = role == 'post_exit_cpu_audit'":"cpu = True",
        "c.require(role in ('predict_gpu', 'post_exit_cpu_audit'), 'fixed_role_required')":"require(role == 'export_model_cpu', 'CPU_export_role_required')",
        "checkpoint = manifest['checkpoint']":"checkpoint = manifest['source_checkpoint']",
        "source_folder = Path(checkpoint['pointer']['path']).parent":"source_folder = Path(manifest['source_copy']['path']).parent",
        "    roots.extend((Path(row['image_path']).parent for row in manifest['request']['samples']))\n    if cpu:\n        roots.append(Path(manifest['gpu_cwd']))":""}
    for before,after in edits.items():
        require(source.count(before)==1,'export_bootstrap_shape_changed');source=source.replace(before,after,1)
    suffix='''
    phase('whole_runtime_before_model_export')
    runtime_before = runtime.verify_runtime(env/'installed-runtime-manifest.json',c.RUNTIME_SHA,env)
    c.sources_unchanged(registration)
    a5 = c.load(assets_root/'code/mnc_harness/adapters/dfine_worker.py',c.A5_SHA,'_roi_export_binding_only')
    a5.file_hash = files.hash
    def native_inputs():
        assets = a5._verify_assets(assets_root/'assets.json')
        train = geometry.validate_original_training_manifest(a5._read_json(cwd/'train-manifest.json'))
        settings = geometry.TrainSettings(**a5._read_json(cwd/'settings.json'))
        actual = a5._binding(assets,train,settings)
        require(actual==manifest['native_binding'], 'actual_native_input_binding_changed')
        return {'native_binding':actual,'train_manifest_sha256':files.hash(cwd/'train-manifest.json'),
            'settings_sha256':files.hash(cwd/'settings.json')}
    inputs_before = native_inputs()
    sys.path.insert(0,str(site))
    import torch
    torch.serialization.clear_safe_globals()
    require(str(torch.__version__)=='2.9.1+cu128' and Path(torch.__file__).resolve().is_relative_to(site)
        and not torch.cuda.is_initialized() and torch.serialization.get_safe_globals()==[], 'fixed_CPU_export_runtime_required')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    phase('model_only_export_and_owned_reload')
    result = export_checkpoint(torch,files,manifest['source_copy'],checkpoint,manifest['native_binding'],cwd/'inference',monitor)
    phase('whole_runtime_after_model_export')
    runtime_after = runtime.verify_runtime(env/'installed-runtime-manifest.json',c.RUNTIME_SHA,env)
    inputs_after = native_inputs()
    c.sources_unchanged(registration)
    after = runtime.native_environment(owner,cpu_only=True)
    require(runtime_before==runtime_after and inputs_before==inputs_after and first==after and not torch.cuda.is_initialized()
        and torch.serialization.get_safe_globals()==[], 'CPU_export_postaudit_changed')
    result.update(runtime_before=runtime_before,runtime_after=runtime_after,native_before=first,native_after=after,
        inputs_before=inputs_before,inputs_after=inputs_after,
        parent_guard=monitor.evidence(),source_pins_unchanged=True,torch_cpu_imported=True)
    write(cwd/'result.json',result)
    return 0
'''
    namespace=dict(base.__dict__);namespace.update(__file__=str(Path(__file__).absolute()),runtime_contract=runtime_contract,
        phase=phase,require=require,export_checkpoint=export_checkpoint)
    exec(compile(source+suffix,str(Path(__file__).absolute()),'exec'),namespace)
    return namespace['run']


def build_run(base,wire):
    """Exactly enumerated role/bootstrap changes; no A5/model AST rewrite."""
    raw=(PROJECT/BASE_WORKER[0]).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE_WORKER[1]:raise ValueError('dfine_roi_worker_reference_changed')
    tree=ast.parse(raw);node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run')
    source=ast.unparse(node)
    begin=source.index("path = project / 'mnc_harness/dfine_windows_evaluation_v2.py'")
    end=source.index('manifest = c.parse(',begin)
    source=source[:begin]+'c, wire = runtime_contract(project, contract_sha, manifest_path)\n    '+source[end:]
    edits={
        "request = geometry.validate_inference_request(manifest['request'])":"request = wire.validate_request(manifest['request'])",
        "c.require(len(request['samples']) == 25 and request['role'] == 'DEV_INPUTS_ONLY', 'fixed_dev25_request_required')":"wire.validate_request(request)",
        "'sample_count': 25":"'sample_count': len(request['samples'])",
        "code, loads, bootstrap = install_prediction_io(":"a5.validate_inference_request = wire.validate_request\n    code, loads, bootstrap = install_prediction_io(",
        "'post_gpu_exit_dev_runtime_inputs_payload_verified'":"'post_gpu_exit_ROI_runtime_inputs_payload_verified'",
        "'windows_a5_fixed_dev_predictions_completed'":"'windows_a5_ROI_crop_predictions_completed'"}
    for before,after in edits.items():
        if source.count(before)!=1:raise ValueError('dfine_roi_fixed_worker_transform_changed')
        source=source.replace(before,after,1)
    source=source.replace("source_folder = Path(checkpoint['pointer']['path']).parent",'source_folder = checkpoint_folder(checkpoint, manifest)',1)
    begin=source.index('pub = io.Publication(');end=source.index('    def inputs():',begin)
    original=source[begin:end].rstrip()
    source=source[:begin]+"if manifest.get('inference_artifact') is None:\n"+'\n'.join('        '+line.lstrip() for line in original.splitlines() if line.strip())+'''
    else:
        metadata = validate_inference_artifact(manifest['inference_artifact'],checkpoint,c,files)
        require(metadata['origin_checkpoint']=={k:manifest['source_checkpoint'][k] for k in ('path','sha256')}, 'inference_original_checkpoint_changed')
        selected = {'sha256':checkpoint['sha256']}
        pub = None

'''+source[end:]
    before='code, loads, bootstrap = install_prediction_io(a5, files=files, publication=pub, runtime=runtime, owner=owner, site=site)'
    require(source.count(before)==1,'ROI_prediction_loader_shape_changed')
    source=source.replace(before,'code, loads, bootstrap = install_roi_prediction_io(a5, files=files, publication=pub, runtime=runtime, owner=owner, site=site, manifest=manifest, c=c)',1)
    before='pub.proxy_type = io.TorchLoadProxy'
    require(source.count(before)==1,'ROI_legacy_proxy_assignment_shape_changed')
    source=source.replace(before,'set_legacy_publication_proxy(pub, io.TorchLoadProxy)',1)
    before="c.require(exit_code == 0 and len(loads) == 1 and (loads[0]['binding'] == checkpoint['binding']), 'single_original_prediction_load_required')"
    require(source.count(before)==1,'ROI_single_load_shape_changed')
    source=source.replace(before,"c.require(exit_code == 0 and prediction_load_verified(loads,checkpoint,manifest), 'single_original_prediction_load_required')",1)
    before="'predict_code_unchanged': a5.predict.__code__ is code"
    require(source.count(before)==1,'ROI_prediction_evidence_shape_changed')
    source=source.replace(before,"'predict_code_unchanged': manifest.get('inference_artifact') is None and a5.predict.__code__ is code, 'predict_math_unchanged': True, 'checkpoint_loading_only_changed': manifest.get('inference_artifact') is not None, 'inference_artifact_format': 'dfine_model_only_inference_v1' if manifest.get('inference_artifact') is not None else None",1)
    namespace=dict(base.__dict__);namespace.update(runtime_contract=runtime_contract,__file__=str(Path(__file__).absolute()),phase=phase,
        checkpoint_folder=checkpoint_folder,validate_inference_artifact=validate_inference_artifact,require=require,
        install_roi_prediction_io=install_roi_prediction_io,prediction_load_verified=prediction_load_verified,
        set_legacy_publication_proxy=set_legacy_publication_proxy)
    exec(compile(source,str(PROJECT/BASE_WORKER[0]),'exec'),namespace)
    return namespace['run']


def run(manifest_path,contract_sha):
    base=fixed(PROJECT/BASE_WORKER[0],BASE_WORKER[1],'_roi_original_native_prediction_worker')
    c=native_contract();manifest=c.parse(c.read(manifest_path,limit=256*1024))
    if manifest.get('role')=='export_model_cpu':return build_export_run(base)(manifest_path,contract_sha)
    return build_run(base,None)(manifest_path,contract_sha)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true')
    p.add_argument('--manifest',type=Path);p.add_argument('--contract-sha256');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    if a.manifest is None:raise ValueError('dfine_roi_owned_manifest_required')
    try:return run(a.manifest.absolute(),a.contract_sha256)
    except BaseException as error:
        base=fixed(PROJECT/BASE_WORKER[0],BASE_WORKER[1],'_roi_failure_sanitizer')
        base.PHASE=PHASE
        if not (Path.cwd()/'failure.json').exists():base.write(Path.cwd()/'failure.json',failure_details(error,base))
        return 1


def failure_details(error,base):
    result=base.failure_details(error)
    text=str(error)
    if type(error) is ValueError and len(text)<=160 and __import__('re').fullmatch(r'dfine_roi_[A-Za-z0-9_]+',text):
        result['error_code']=text
    return result


if __name__=='__main__':raise SystemExit(main())
