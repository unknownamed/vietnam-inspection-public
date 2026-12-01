"""V3 precision/diagnostic contracts using fake tensors only; no ML imports."""

import ast
from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness.adapters import dfine_worker_v3 as worker


class Tensor:
    def __init__(self,*,floating=True,fp32=False,parent=None):
        self.floating=floating;self.fp32=fp32;self.parent=parent;self.requires_grad=True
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


def test_model_only_autocast_then_explicit_fp32_criterion_uses_same_targets():
    events=[];state={'enabled':None}
    @contextmanager
    def autocast(device,**kwargs):
        before=state['enabled'];state['enabled']=kwargs.get('enabled',True);events.append(('enter',state['enabled']))
        yield
        events.append(('exit',state['enabled']));state['enabled']=before
    torch=SimpleNamespace(autocast=autocast,float16='fp16',is_tensor=lambda value:isinstance(value,Tensor))
    targets=object();image=object();output=Tensor()
    def model(value,passed):
        assert value is image and passed is targets and state['enabled'] is True;return {'pred_logits':output}
    def criterion(value,passed):
        assert state['enabled'] is False and passed is targets
        assert value['pred_logits'].fp32 and value['pred_logits'].parent is output
        return {'loss_vfl':1.,'loss_fgl':2.}
    losses,total=worker._forward_loss(torch,model,criterion,image,targets)
    assert total==3 and set(losses)=={'loss_vfl','loss_fgl'}
    assert events==[('enter',True),('exit',True),('enter',False),('exit',False)]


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


def test_frozen83_and_unrelated_model_data_geometry_functions_are_unchanged():
    old=Path(worker.__file__).with_name('dfine_worker_v2.py')
    assert hashlib.sha256(old.read_bytes()).hexdigest()=='83ad4bfff67231ac0e851d4d389aa733622bec7efa8eb68a06ece0ce3654d3a7'
    before={node.name:node for node in ast.parse(old.read_text(encoding='utf-8')).body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    after={node.name:node for node in ast.parse(Path(worker.__file__).read_text(encoding='utf-8')).body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    for name,value in before.items():
        if name not in {'_criterion','train','main'}:assert ast.dump(value)==ast.dump(after[name]),name


def test_worker_import_and_diagnostic_helpers_do_not_import_ml_or_run_external_processes():
    tree=ast.parse(Path(worker.__file__).read_text(encoding='utf-8'))
    imports={alias.name for node in tree.body if isinstance(node,ast.Import) for alias in node.names}
    assert not imports&{'torch','torchvision','transformers','numpy','subprocess'}
    train=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='train')
    calls=[node for node in ast.walk(train) if isinstance(node,ast.Call) and isinstance(node.func,ast.Name)]
    assert sum(node.func.id=='_forward_loss' for node in calls)==2
    assert all(node.func.id!='category' for node in calls)
