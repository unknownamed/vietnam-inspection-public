"""Pure source and proof rejection tests. No WSL, ML import or fixture run."""
import ast,hashlib,json,sys
from copy import deepcopy
from pathlib import Path
from types import ModuleType
import pytest

ROOT=Path(__file__).resolve().parents[1]
def subject():
    path=ROOT/'tools/run-dinov3-tiny-resume-fixture-v1.py';m=ModuleType('_tiny_resume_launcher_test');m.__file__=str(path)
    exec(compile(path.read_bytes(),str(path),'exec'),m.__dict__);return m

def test_inert_default_never_prepares_or_runs(monkeypatch,capsys):
    m=subject();monkeypatch.setattr(m,'prepare',lambda:pytest.fail('implicit source preparation'))
    monkeypatch.setattr(m,'execute',lambda:pytest.fail('implicit actual execution'))
    assert m.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'
    assert all(name not in sys.modules for name in ('torch','torchvision','transformers'))

def test_exact_prior_boundary_and_standard_package_are_staged(tmp_path):
    m=subject();base,staged,derived,pins=m.prepare();request,manifest,executor=m.stage_invocation(base,tmp_path,staged)
    assert m.sha(derived)==m.DERIVED_SHA and m.sha(base.pinned(base.BASE))==base.BASE[1]
    assert set(manifest['file_hashes'])=={'src/algorithm.py','src/mnc_harness/__init__.py',
        'src/mnc_harness/dinov3_detection_candidate.py','src/mnc_harness/dfine_checkpoint_migration.py'}
    for name,raw in staged.items():
        assert (Path(manifest['source_root'])/name).read_bytes()==raw
        assert manifest['file_hashes'][name]==hashlib.sha256(raw).hexdigest()
    assert manifest['file_hashes']['src/algorithm.py']==m.FIXTURE[1]
    assert manifest['readonly_assets']==[] and manifest['artifact'] is None
    assert request['config']=={'purpose':m.PURPOSE} and len(request['samples'])==1
    assert request['samples'][0]['boxes']==[] and request['samples'][0]['is_defect'] is False
    assert (executor.max_cpu_threads,executor.memory_limit_mb,executor.timeout_seconds)==(4,4096,180)
    assert pins[base.HEAD[0]]==base.HEAD[1] and pins[m.TYPED[0]]==m.TYPED[1]

def test_foreign_launcher_bytes_block_before_import(monkeypatch):
    m=subject();monkeypatch.setattr(m,'BASE',(m.BASE[0],'0'*64))
    with pytest.raises(ValueError,match='fixed_prior_launcher_changed'):m.load_base()

def test_invocation_binding_uses_same_UTF8_order_as_fixed_parent_protocol():
    m=subject();value={'z':'한국어','a':{'q':1}}
    assert m.invocation_bytes(value)==json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    assert m.invocation_bytes(value)!=m.canonical(value)

def fake_metrics(m):
    fp={'algorithm':'typed_containers_and_exact_cpu_tensor_bytes_sha256_v1','sha256':'1'*64,
        'tensor_count':1,'tensor_bytes':4,'container_count':1,'scalar_count':1}
    micro=[{'positive':i%2==0,'losses':{'classification':1.,'bbox_regression':1. if i%2==0 else 0.,'bbox_ctrness':1. if i%2==0 else 0.}}
        for i in range(8)]
    value={'purpose':'actual_synthetic_tiny_CPU_resume_next_update_equivalence_v1','fixture_id':'fixture_only_not_L_or_7B_resume_v1',
        'fixed_head_sha256':'8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62','typed_utility_sha256':m.TYPED[1],
        'real_TRAIN_or_DEV_images':0,'actual_optimizer_calls':3,'actual_forward_backward_microbatches':24,
        'resume_cursor':{'epoch':0,'visit_index':8},'next_cursor':{'epoch':1,'visit_index':0},
        'captured_state_fingerprint':fp,'restored_state_fingerprint':deepcopy(fp),'uninterrupted_next_state_fingerprint':fp,
        'restored_next_state_fingerprint':deepcopy(fp),'head_initial':{'sha256':'2'*64},'head_after':{'sha256':'3'*64},
        'first_update':{'microbatches':micro,'gradient_norm_before_clip':1.},'next_update':{'microbatches':deepcopy(micro),'gradient_norm_before_clip':2.}}
    for name in ('saved_and_weights_only_reloaded','actual_fixed_restore_called','head_optimizer_Python_Torch_RNG_and_cursor_exact',
        'next_update_exact','backbone_gradients_absent','CPU_only'):value[name]=True
    for name in ('CUDA_initialized','pretrained_weights_used','L_7B_runtime_memory_or_accuracy_qualified','OS_cleanup_qualified_by_this_function'):value[name]=False
    return value

@pytest.mark.parametrize('bad',['no_RNG','head_only','wrong_cursor','missing_microbatch','zero_box','zero_norm','infinite_loss','extra_actual_step','real_photo','CUDA'])
def test_missing_resume_or_positive_supervision_cannot_qualify(bad):
    m=subject();v=fake_metrics(m)
    assert m.metrics_valid(deepcopy(v))==v
    if bad=='no_RNG':v['head_optimizer_Python_Torch_RNG_and_cursor_exact']=False
    elif bad=='head_only':v['restored_next_state_fingerprint']={}
    elif bad=='wrong_cursor':v['next_cursor']['visit_index']=8
    elif bad=='missing_microbatch':v['first_update']['microbatches'].pop()
    elif bad=='zero_box':v['next_update']['microbatches'][0]['losses']['bbox_regression']=0.
    elif bad=='zero_norm':v['first_update']['gradient_norm_before_clip']=0.
    elif bad=='infinite_loss':v['first_update']['microbatches'][0]['losses']['classification']=float('inf')
    elif bad=='extra_actual_step':v['actual_optimizer_calls']=4
    elif bad=='real_photo':v['real_TRAIN_or_DEV_images']=1
    elif bad=='CUDA':v['CUDA_initialized']=True
    with pytest.raises(ValueError):m.metrics_valid(v)

def test_production_uses_unchanged_provider_cleanup_and_atomic_persistent_intent():
    m=subject();source=Path(m.__file__).read_bytes();tree=ast.parse(source,feature_version=(3,10))
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call)]
    cleanup=[n for n in calls if isinstance(n.func,ast.Attribute) and n.func.attr=='verify_cleanup_receipt']
    assert len(cleanup)==1 and {k.arg for k in cleanup[0].keywords}=={'request_sha256','manifest_sha256','cpu_executor'}
    assert b"with intent.open('xb')" in source
    assert b'provider.execute(request,manifest,cpu_executor=executor)' in source
    assert b'original_GPU' not in source and b'SSH' not in source
