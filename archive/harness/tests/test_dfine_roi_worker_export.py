"""Tiny fake Torch/tensors and owned temporary bytes only; no model/native/GPU."""
import array
import ast
from copy import deepcopy
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from mnc_harness.adapters import dfine_roi_worker as w


class Tensor:
    def __init__(self,values,dtype='torch.float32'):
        self.values=array.array('f' if dtype=='torch.float32' else 'q',values)
        self.shape=(len(values),);self.dtype=dtype;self.device=SimpleNamespace(type='cpu')
        self.layout='strided';self.is_quantized=False
    def detach(self):return self
    def contiguous(self):return self
    def numpy(self):return self.values
    def is_complex(self):return False
    def is_floating_point(self):return self.dtype.startswith('torch.float')


@pytest.fixture
def case(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=w.native_contract();calls=[]
    monitor=SimpleNamespace(sample=lambda:calls.append('sample'))
    class Files:
        c=SimpleNamespace(LIMIT=2*1024**3)
        def __init__(self):self.monitor=monitor
        def checked(self,path,**kwargs):return Path(path).stat()
        def hash(self,path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
        def reader(self,path):calls.append(('FD',str(path)));return Path(path).open('rb')
        def tick(self,size):monitor.sample();calls.append(('write_bytes',size))
        def write(self,path,raw):
            with Path(path).open('xb') as stream:stream.write(raw)
        def raw(self,path,expected=None,limit=16384):
            raw=Path(path).read_bytes();assert len(raw)<=limit
            assert expected is None or c.digest(raw)==expected
            return raw
    class Torch:
        Tensor=Tensor;strided='strided';float32='torch.float32'
        def __init__(self):
            self.objects={};self.globals=[];self.fail=None
            self.serialization=SimpleNamespace(clear_safe_globals=lambda:self.globals.clear(),get_safe_globals=lambda:list(self.globals))
            self.cuda=SimpleNamespace(is_initialized=lambda:False)
        def load(self,stream,**kwargs):
            assert hasattr(stream,'read') and kwargs=={'map_location':'cpu','weights_only':True}
            calls.append(('load',stream.name,dict(kwargs)))
            if self.fail is not None:raise self.fail
            return deepcopy(self.objects[stream.name])
        def save(self,value,writer):
            assert set(value)=={'schema_version','purpose','model','origin_checkpoint_sha256','model_tensor_fingerprint','precision'}
            self.objects[writer.stream.name]=deepcopy(value)
            writer.write(b'explicit-fake-model-only-serialized-bytes')
    torch=Torch();files=Files();path=tmp_path/'source.pth';path.write_bytes(b'explicit-qualified-fake-source')
    settings={'seed':42};binding={'settings_sha256':c.fingerprint(settings),'runtime_pins_fingerprint':'a'*64}
    state={'purpose':'training','gradients_pending':False,'scaler':{},'checkpoint_protocol':'immutable_generation_commit_pointer_v1',
        'binding':binding,'updates':2520,'committed_exposures':39920,'cursor':{'epoch':40,'index':0},'settings':settings,
        'model':{'float.weight':Tensor([1.,-0.,float('inf')]),'integer.buffer':Tensor([1,2],'torch.int64')},
        'optimizer':{'unused':'preserved only in source'},'python_rng':'never_restored','torch_rng':'never_restored',**c.PRECISION}
    torch.objects[str(path)]=state
    origin={'path':'/tmp/mnc-harness-1015/qualified/training/checkpoints/final.pth','sha256':files.hash(path),
        'binding':deepcopy(binding),'updates':2520,'committed_exposures':39920,'cursor':{'epoch':40,'index':0}}
    native={**binding,'runtime_pins_fingerprint':'b'*64}
    return SimpleNamespace(c=c,files=files,torch=torch,monitor=monitor,source=path,origin=origin,native=native,
        copy={'path':str(path),'sha256':origin['sha256']},state=state,calls=calls,output=tmp_path/'inference')


def export(v):return w.export_checkpoint(v.torch,v.files,v.copy,v.origin,v.native,v.output,v.monitor)


def test_all_model_tensor_bytes_roundtrip_without_training_state_or_RNG_restore(case):
    v=case;before=v.source.read_bytes();result=export(v)
    assert result['state']=='native_model_only_export_and_reload_verified'
    assert result['model_tensor_identity']['all_equal'] is True
    assert result['model_tensor_identity']['source']==result['model_tensor_identity']['after_reload']
    assert result['model_tensor_identity']['source']['tensor_count']==2
    payload=v.torch.objects[result['artifact']['path']]
    assert set(payload)=={'schema_version','purpose','model','origin_checkpoint_sha256','model_tensor_fingerprint','precision'}
    assert payload['purpose']=='dfine_model_only_inference_v1' and set(payload['model'])==set(v.state['model'])
    assert payload['model']['integer.buffer'].dtype=='torch.int64'
    assert result['metadata']['value']['native_binding']==v.native
    assert set(result['metadata']['value'])=={'schema_version','purpose','origin_checkpoint','payload','model_tensor_fingerprint',
        'native_binding','original_a5_sha256','geometry_sha256','source_runtime_manifest_sha256','training_resume_authorized',
        'scores_are_calibrated_probabilities'}
    assert all(result[k] is False for k in ('gpu_used','gpu_queried','rng_restored','training_resume_authorized','model_constructed'))
    assert v.source.read_bytes()==before and v.torch.serialization.get_safe_globals()==[]


@pytest.mark.parametrize('mutation',['source_hash','progress','cursor_bool','binding','precision','dtype','non_tensor','native_extra'])
def test_unknown_or_changed_source_never_produces_qualified_export(case,mutation):
    v=case
    if mutation=='source_hash':v.source.write_bytes(b'changed')
    elif mutation=='progress':v.origin['updates']=700
    elif mutation=='cursor_bool':v.origin['cursor']['index']=False
    elif mutation=='binding':v.state['binding']={**v.state['binding'],'other':'changed'}
    elif mutation=='precision':v.state['autocast_enabled']=True
    elif mutation=='dtype':v.state['model']['float.weight'].dtype='torch.float64'
    elif mutation=='non_tensor':v.state['model']['integer.buffer']=[]
    else:v.native['other']='changed'
    with pytest.raises((ValueError,AssertionError)):export(v)
    assert not v.output.exists()


def test_original_load_error_identity_and_empty_globals_even_on_failure(case):
    error=RuntimeError('private not published');case.torch.fail=error;case.torch.globals=['fixture']
    with pytest.raises(RuntimeError) as got:export(case)
    assert got.value is error and case.torch.globals==[] and not case.output.exists()


def test_existing_export_is_never_overwritten_or_adopted(case):
    export(case);before=(case.output/'model-only.pth').read_bytes()
    with pytest.raises(ValueError,match='fresh_owned'):export(case)
    assert (case.output/'model-only.pth').read_bytes()==before


def test_model_only_payload_rejects_training_or_extra_fields_and_byte_mutation(case):
    v=case;result=export(v);value=v.torch.objects[result['artifact']['path']]
    for bad in [{**value,'purpose':'training'},{**value,'optimizer':{}},{**value,'precision':{}}]:
        with pytest.raises(ValueError):w.validate_model_payload(bad,origin_sha256=v.origin['sha256'],torch=v.torch,monitor=v.monitor,precision=v.c.PRECISION)
    value['model']['integer.buffer'].values[0]=3
    with pytest.raises(ValueError,match='fingerprint_changed'):
        w.validate_model_payload(value,origin_sha256=v.origin['sha256'],torch=v.torch,monitor=v.monitor,precision=v.c.PRECISION)


@pytest.mark.parametrize('change',['keys','shape','float_dtype','int_dtype'])
def test_strict_model_loader_rejects_implicit_dtype_or_shape_conversion_before_load(case,change):
    source=case.state['model'];target=deepcopy(source);called=[]
    if change=='keys':target.pop('integer.buffer')
    elif change=='shape':target['float.weight'].shape=(1,3)
    elif change=='float_dtype':target['float.weight'].dtype='torch.float64'
    else:target['integer.buffer'].dtype='torch.int32'
    model=SimpleNamespace(state_dict=lambda:target,load_state_dict=lambda *a,**kw:called.append(1))
    with pytest.raises(ValueError,match='model_key_shape_or_dtype'):w.strict_model_state_load(model,source)
    assert called==[]


def test_only_the_reviewed_checkpoint_loading_AST_block_is_replaced():
    c=w.native_contract();a5=c.load(w.PROJECT/'mnc_harness/adapters/dfine_worker_v5.py',c.A5_SHA,'_roi_export_AST_original')
    old=a5.predict;new=w.build_predict_from_A5(a5,lambda *args:None)
    tree=ast.parse(w.fixed_source_a5(a5));node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='predict')
    start=next(i for i,n in enumerate(node.body) if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='pin')
    end=next(i for i,n in enumerate(node.body) if isinstance(n,ast.Delete) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='checkpoint')
    assert new.__wrapped__ is old and a5.predict is old and new.__code__ is not old.__code__
    # Compare compiled expected function: exact before/after nodes retained,
    # only a call to the owned inference-artifact loader occupies this block.
    node.body=node.body[:start]+ast.parse('pin = load_operator_artifact(torch, model, args.checkpoint, args.checkpoint_sha256, assets)').body+node.body[end+1:]
    ast.fix_missing_locations(node);scope={**a5.__dict__,'load_operator_artifact':None}
    exec(compile(ast.Module(body=[node],type_ignores=[]),a5.__file__,'exec'),scope)
    assert new.__code__.co_code==scope['predict'].__code__.co_code
    assert new.__code__.co_consts==scope['predict'].__code__.co_consts
    assert set(new.__code__.co_names)-set(old.__code__.co_names)=={'load_operator_artifact'}


def test_both_native_run_variants_compile_in_new_worker_source_namespace():
    base=w.fixed(w.PROJECT/w.BASE_WORKER[0],w.BASE_WORKER[1],'_roi_export_native_bootstrap')
    for value in (w.build_run(base,None),w.build_export_run(base)):
        assert value.__globals__['__file__']==str(Path(w.__file__).absolute())
        assert value.__globals__['phase'] is w.phase
    cpu=w.build_export_run(base)
    assert 'is_initialized' in cpu.__code__.co_names  # Bookkeeping only, not a CUDA/device query.
    assert not {'get_device_properties','max_memory_allocated','max_memory_reserved','synchronize','configure_allocator'}&set(cpu.__code__.co_names)


def test_model_only_GPU_bootstrap_has_no_training_publication_proxy_assignment():
    base=w.fixed(w.PROJECT/w.BASE_WORKER[0],w.BASE_WORKER[1],'_roi_no_publication_proxy_fixture')
    adapted=w.build_run(base,None)
    assert adapted.__globals__['set_legacy_publication_proxy'] is w.set_legacy_publication_proxy
    assert 'set_legacy_publication_proxy' in adapted.__code__.co_names
    assert 'proxy_type' not in adapted.__code__.co_names
    w.set_legacy_publication_proxy(None,object())
    publication=SimpleNamespace();proxy=object();w.set_legacy_publication_proxy(publication,proxy)
    assert publication.proxy_type is proxy


def test_model_only_metadata_pins_and_origin_are_independently_required(case):
    v=case;r=export(v)
    artifact={'format':'dfine_model_only_inference_v1','payload':{k:r['artifact'][k] for k in ('path','sha256')},
        'metadata':{k:r['metadata'][k] for k in ('path','sha256')}}
    cp={'path':r['artifact']['path'],'sha256':r['artifact']['sha256'],'binding':v.native,'settings_sha256':v.native['settings_sha256']}
    assert w.validate_inference_artifact(artifact,cp,v.c,v.files)==r['metadata']['value']
    (v.output/'model-only.pth').write_bytes(b'changed')
    with pytest.raises(ValueError):w.validate_inference_artifact(artifact,cp,v.c,v.files)


def test_actual_model_only_loader_uses_owned_FD_and_exact_state_without_training_envelope(case):
    v=case;runtime_pins=[{'explicit_fake_asset':'unchanged'}]
    v.native['runtime_pins_fingerprint']=v.c.fingerprint(runtime_pins);r=export(v)
    artifact={'format':'dfine_model_only_inference_v1','payload':{k:r['artifact'][k] for k in ('path','sha256')},
        'metadata':{k:r['metadata'][k] for k in ('path','sha256')}}
    cp={'path':r['artifact']['path'],'sha256':r['artifact']['sha256'],'binding':v.native,'settings_sha256':v.native['settings_sha256']}
    manifest={'inference_artifact':artifact,'checkpoint':cp,'source_checkpoint':v.origin}
    a5=v.c.load(w.PROJECT/'mnc_harness/adapters/dfine_worker_v5.py',v.c.A5_SHA,'_roi_model_only_loader_fake_torch')
    original=a5.predict;classes=object();vision=object();imported=(v.torch,vision,classes);a5._import_runtime=lambda assets:imported
    allocator={'explicit_fake_allocator':True};runtime=SimpleNamespace(configure_allocator=lambda *args:allocator)
    code,loads,bootstrap=w.install_roi_prediction_io(a5,files=v.files,publication=None,runtime=runtime,
        owner={},site=Path.cwd(),manifest=manifest,c=v.c)
    assert a5.predict.__code__ is code and a5.predict.__wrapped__ is original
    assert a5._import_runtime({}) is imported
    target=deepcopy(v.state['model']);seen=[]
    def strict_load(source,*,strict):
        assert strict is True;seen.append(source);return 'unchanged-return'
    model=SimpleNamespace(state_dict=lambda:target,load_state_dict=strict_load)
    loader=a5.predict.__globals__['load_operator_artifact']
    assert loader(v.torch,model,Path(cp['path']),cp['sha256'],{'runtime_pins':runtime_pins})=={'sha256':cp['sha256']}
    assert len(seen)==1 and set(seen[0])==set(v.state['model'])
    assert loads==[{'purpose':'dfine_model_only_inference_v1','payload_sha256':cp['sha256'],
        'model_tensor_fingerprint':r['metadata']['value']['model_tensor_fingerprint']}]
    assert bootstrap['torch'] is v.torch and v.torch.globals==[]
    assert 'binding' not in loads[0] and 'cursor' not in loads[0]
    manifest['source_checkpoint']={**v.origin,'sha256':'0'*64}
    with pytest.raises(ValueError,match='original_checkpoint_changed'):
        loader(v.torch,model,Path(cp['path']),cp['sha256'],{'runtime_pins':runtime_pins})
