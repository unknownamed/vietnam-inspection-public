"""V5 full-FP32/diagnostic contracts using fake tensors only; no ML imports."""

import ast
from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness.adapters import dfine_worker_v5 as worker


class Tensor:
    def __init__(self,*,floating=True,fp32=False,parent=None):
        self.floating=floating;self.fp32=fp32;self.parent=parent;self.requires_grad=True;self.dtype="float32" if fp32 else "float16"
    def is_floating_point(self):return self.floating
    def float(self):return self if self.fp32 else Tensor(fp32=True,parent=self)


def test_fp32_loss_boundary_is_differentiable_recursive_and_preserves_integer_metadata():
    torch=SimpleNamespace(is_tensor=lambda value:isinstance(value,Tensor))
    floating=Tensor();integer=Tensor(floating=False)
    original={'pred_logits':floating,'aux_outputs':[{'pred_boxes':floating}],'meta':(integer,None,300)}
    changed=worker._loss_fp32_tree(torch,original)
    assert changed['pred_logits'].fp32 and changed['pred_logits'].requires_grad
    assert changed['pred_logits'].parent is floating and changed['aux_outputs'][0]['pred_boxes'].parent is floating
    assert changed['meta']==(integer,None,300) and original['pred_logits'] is floating


def fake_torch():
    return SimpleNamespace(float32='float32',is_tensor=lambda value:isinstance(value,Tensor),
        is_autocast_enabled=lambda device:False,
        backends=SimpleNamespace(cuda=SimpleNamespace(matmul=SimpleNamespace(allow_tf32=False)),cudnn=SimpleNamespace(allow_tf32=False)))


def test_full_fp32_model_and_criterion_use_same_targets_and_never_call_autocast():
    torch=fake_torch();torch.autocast=lambda *a,**k:pytest.fail('autocast is forbidden')
    targets=object();image=Tensor(fp32=True);output=Tensor(fp32=True)
    def model(value,passed):
        assert value is image and passed is targets;return {'pred_logits':output}
    def criterion(value,passed):
        assert passed is targets and value['pred_logits'] is output
        return {'loss_vfl':1.,'loss_fgl':2.}
    losses,total=worker._forward_loss(torch,model,criterion,image,targets)
    assert total==3 and set(losses)=={'loss_vfl','loss_fgl'}


@pytest.mark.parametrize('term',['loss_vfl','loss_bbox','loss_giou','loss_fgl','loss_ddf'])
@pytest.mark.parametrize('empty',[True,False])
def test_no_raw_nonfinite_loss_is_replaced_by_zero_even_for_empty_targets(term,empty):
    class Stock:
        def __init__(self,**kwargs):self.weight_dict=kwargs['weight_dict']
        def get_loss(self):return {term:float('nan')}
    class Matcher:
        def __init__(self,**kwargs):pass
    torch=SimpleNamespace(isfinite=lambda value:SimpleNamespace(all=lambda:math.isfinite(value)))
    criterion=worker._criterion(torch,(None,None,None,None,Stock,Matcher));criterion._empty_target=empty
    with pytest.raises(ValueError,match='nonfinite_raw_stock_loss'):criterion.get_loss()
    assert criterion.empty_zero_terms_masked==set()
    assert worker._LOSS_FAILURE_CONTEXT=={'term':term,'stage':'raw','empty_target':empty,'value_status':'nonfinite'}


def test_weighted_nonfinite_loss_cannot_reach_stock_final_nan_to_num():
    class Stock:
        def __init__(self,**kwargs):self.weight_dict=kwargs['weight_dict']
        def get_loss(self):return {'loss_bbox':1e308}
    class Matcher:
        def __init__(self,**kwargs):pass
    torch=SimpleNamespace(isfinite=lambda value:SimpleNamespace(all=lambda:math.isfinite(value)))
    criterion=worker._criterion(torch,(None,None,None,None,Stock,Matcher));criterion._empty_target=False
    with pytest.raises(ValueError,match='nonfinite_weighted_stock_loss'):criterion.get_loss()
    assert worker._LOSS_FAILURE_CONTEXT['stage']=='weighted'


def test_gradient_counts_distinguish_nan_inf_and_finite_norm_without_modifying_gradients():
    entries=[('backbone.weight',100),('decoder.bias',20)]
    values=[[0.,0.,0.,1e300,1e300],[0.,0.,0.,1e300,1e300]]
    summary=worker._gradient_summary(entries,values,phase='negative_after_scaled_backward',scale=65536)
    assert summary['all_elements_finite'] is True and math.isfinite(summary['l2_norm_fp64'])
    assert summary['l2_norm_fp64']==math.hypot(1e300,1e300)
    assert summary['gradient_elements']==120 and summary['gradients_modified_by_diagnostic'] is False
    values[0]=[2.,3.,4.,.5,float('nan')]
    summary=worker._gradient_summary(entries,values,phase='positive_after_scaled_backward',scale=65536)
    assert summary['all_elements_finite'] is False and summary['l2_norm_fp64'] is None
    assert (summary['nan_elements'],summary['positive_inf_elements'],summary['negative_inf_elements'])==(2,3,4)
    assert summary['nonfinite_parameter_examples'][0]['parameter']=='backbone.weight'
    json.dumps(summary,allow_nan=False)


def test_finite_elements_and_failed_norm_reduction_remain_distinct_states():
    summary=worker._gradient_summary([('decoder.bias',1)],[[0.,0.,0.,1.,float('inf')]],phase='after_unscale_before_clip',scale=1)
    assert summary['all_elements_finite'] is True and summary['fp64_norm_reductions_finite'] is False
    assert summary['l2_norm_fp64'] is None


def test_nonfinite_parameter_examples_are_bounded_but_total_counts_are_complete():
    entries=[('decoder.block'+str(i),10) for i in range(40)]
    summary=worker._gradient_summary(entries,[[1.,0.,0.,.1,float('nan')]]*40,phase='fixture',scale=1)
    assert summary['nan_elements']==40 and len(summary['nonfinite_parameter_examples'])==16


def test_negative_ordinary_queries_and_ddf_are_preserved_by_exact_empty_dn_fix():
    from test_dfine_training import _empty_denoising_fixture
    outputs,targets=_empty_denoising_fixture();changed,omitted=worker._omit_exact_empty_denoising(outputs,targets)
    assert omitted is True and changed['pred_logits'] is outputs['pred_logits'] and changed['pred_boxes'] is outputs['pred_boxes']
    assert not {'dn_outputs','dn_pre_outputs','dn_meta'}&changed.keys()


def test_embedded_failure_metadata_is_bounded_relative_and_never_raw_text():
    namespace={};exec(compile("def call(): raise RuntimeError('non-finite super-secret-value')",worker.__file__,'exec'),namespace)
    try:namespace['call']()
    except RuntimeError as error:result=worker.exception_diagnostic(error)
    row=result['exception_chain'][0]
    assert row['category']=='NonfiniteValueOrGradient' and row['frames'][-1]['source']=='worker/dfine_worker.py'
    assert 'super-secret-value' not in json.dumps(result) and result['locals_saved'] is False


def test_frozen6f86_and_unrelated_model_data_geometry_functions_are_unchanged():
    old=Path(worker.__file__).with_name('dfine_worker_v3.py')
    assert hashlib.sha256(old.read_bytes()).hexdigest()=='6f86ba1a43ef5f06f7558c8a1b4002b1297fc54eaf24ca1e1ab1caae285a1045'
    before={node.name:node for node in ast.parse(old.read_text(encoding='utf-8')).body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    after={node.name:node for node in ast.parse(Path(worker.__file__).read_text(encoding='utf-8')).body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    for name,value in before.items():
        if name not in {'_forward_loss','_save_checkpoint','_restore_checkpoint','train','predict'}:assert ast.dump(value)==ast.dump(after[name]),name


def test_worker_import_and_diagnostic_helpers_do_not_import_ml_or_run_external_processes():
    tree=ast.parse(Path(worker.__file__).read_text(encoding='utf-8'))
    imports={alias.name for node in tree.body if isinstance(node,ast.Import) for alias in node.names}
    assert not imports&{'torch','torchvision','transformers','numpy','subprocess'}
    train=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='train')
    calls=[node for node in ast.walk(train) if isinstance(node,ast.Call) and isinstance(node.func,ast.Name)]
    assert sum(node.func.id=='_forward_loss' for node in calls)==2
    assert all(node.func.id!='category' for node in calls)


def test_legacy_settings_are_preserved_but_do_not_claim_active_amp():
    value=worker._precision_evidence('fp16')
    assert value=={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
        'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
        'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.}
    assert worker.FIT_SCOPE=='dfine_x_fp32_micro1_one_optimizer_step_peak_only'


@pytest.mark.parametrize('field,value',[('scaler_enabled',0),('effective_grad_scaler_scale',True),
    ('runtime_precision_override',False),('settings_amp_controls_runtime',True),('precision_policy','legacy_amp')])
def test_fit_receipt_and_checkpoint_boundary_reject_conflicting_precision(field,value):
    receipt=worker._precision_evidence();assert worker._precision_matches(receipt)
    receipt[field]=value;assert worker._precision_matches(receipt) is False


def test_fp32_runtime_rejects_autocast_and_disables_tf32_in_owned_process_only():
    torch=fake_torch();torch.backends.cuda.matmul.allow_tf32=True;torch.backends.cudnn.allow_tf32=True
    worker._configure_fp32_runtime(torch)
    assert torch.backends.cuda.matmul.allow_tf32 is False and torch.backends.cudnn.allow_tf32 is False
    torch.is_autocast_enabled=lambda device:True
    with pytest.raises(ValueError,match='autocast_disabled'):worker._require_fp32_runtime(torch)


def test_fp32_requires_float32_inputs_and_floating_parameters():
    torch=fake_torch()
    with pytest.raises(ValueError,match='input_dtype'):worker._forward_loss(torch,None,None,Tensor(),None)
    model=SimpleNamespace(named_parameters=lambda:[('weight',Tensor())],named_buffers=lambda:[])
    with pytest.raises(ValueError,match='model_dtype'):worker._require_fp32_model(torch,model)
    model.named_parameters=lambda:[('weight',Tensor(fp32=True))]
    model.named_buffers=lambda:[('integer',Tensor(floating=False))]
    worker._require_fp32_model(torch,model)


def test_checkpoint_and_sidecar_record_fp32_override_and_disabled_scaler(tmp_path):
    torch=fake_torch();torch.get_rng_state=lambda:'fixture-cpu-rng'
    torch.cuda=SimpleNamespace(get_rng_state_all=lambda:['fixture-gpu-rng'])
    torch.save=lambda value,stream:stream.write(json.dumps(value).encode())
    model=SimpleNamespace(state_dict=lambda:{'fixture_parameter':1})
    optimizer=SimpleNamespace(state_dict=lambda:{})
    scaler=SimpleNamespace(state_dict=lambda:{})
    settings=worker.TrainSettings();path=tmp_path/'probe-roundtrip.pth'
    state=worker._save_checkpoint(torch,path,model,optimizer,scaler,binding={'fixture':True},settings=settings,
        cursor={'epoch':0,'index':0},updates=1,exposures=2,purpose='fit_probe_discarded')
    side=json.loads(path.with_suffix('.receipt.json').read_text())
    for key,value in worker._precision_evidence().items():assert state[key]==value and side[key]==value
    assert state['scaler']=={} and side['purpose']=='fit_probe_discarded'


def test_train_and_predict_have_no_autocast_and_scaler_is_explicitly_disabled():
    tree=ast.parse(Path(worker.__file__).read_text(encoding='utf-8'))
    calls=[node for node in ast.walk(tree) if isinstance(node,ast.Call)]
    assert not any(isinstance(node.func,ast.Attribute) and node.func.attr=='autocast' for node in calls)
    scalers=[node for node in calls if isinstance(node.func,ast.Attribute) and node.func.attr=='GradScaler']
    assert len(scalers)==1 and any(key.arg=='enabled' and isinstance(key.value,ast.Constant) and key.value.value is False for key in scalers[0].keywords)
    predict=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='predict')
    assert any(isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='_require_fp32_model' for node in ast.walk(predict))
