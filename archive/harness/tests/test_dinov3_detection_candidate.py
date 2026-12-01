"""Pure geometry, schedule, fake-feature, and scoring tests. No Torch import."""
from collections import Counter,OrderedDict
from contextlib import nullcontext
from copy import deepcopy
import hashlib,json
from pathlib import Path
from types import SimpleNamespace

import pytest
from mnc_harness import dinov3_detection_candidate as d
from test_dfine_checkpoint_migration import Tensor as _BaseCpuTensor

class CpuTensorFixture(_BaseCpuTensor):
    def cpu(self):return self

ROOT=Path(__file__).resolve().parents[1]
L='dinov3-l-lvd-same-boxhead-control-v1';B='dinov3-7b-lvd-boxhead-v1'

@pytest.fixture(scope='module')
def registered():
    manifest=json.loads((ROOT/'runtime/dfine-local-fit-v2/00000000-0000-4000-8000-3e8aa7cc9a8d/train-manifest.json').read_bytes())
    records=json.loads((ROOT/'configs/data/solidair-surface-v1.records.json').read_bytes())
    groups={hashlib.sha256(('solidair-surface-provisional-development-v1\0'+r['sample_id']).encode()).hexdigest():r['group_id']
        for r in records if r['effective_role']=='TRAIN'}
    return manifest,groups

def test_full63_endpoint_and_rotating8_include_every_normal_spatial_position():
    tiles=d.fixed_tiles();assert len(tiles)==63 and tiles[0]=={'x':0,'y':0,'width':512,'height':512}
    assert tiles[-1]=={'x':1936,'y':1536,'width':512,'height':512}
    rows=[d.normal_views('a'*64,e) for e in range(12)];counts=Counter(d.digest(t) for epoch in rows for t in epoch)
    assert all(len({d.digest(t) for t in epoch})==8 for epoch in rows)
    assert len({d.digest(t) for epoch in rows[:8] for t in epoch})==63
    assert Counter(counts.values())=={1:30,2:33}

def test_registered_TRAIN_same_folds_and4257_visits_without_images(registered,monkeypatch):
    manifest,groups=registered
    original=Path.open
    def no_images(path,*a,**k):
        assert path.suffix not in ('.image','.png','.pth');return original(path,*a,**k)
    monkeypatch.setattr(Path,'open',no_images)
    plan=d.training_plan(manifest,groups)
    assert plan['positive_TRAIN_images']==43 and plan['positive_TRAIN_boxes']==56
    assert Counter(plan['folds'].values())=={0:185,1:181,2:176}
    assert plan['total_visits_excluding_capability']==198423 and plan['final_fit_visits']==51084
    assert plan['actual_gradient_updates'] is None and plan['DEV_used_in_training'] is False
    assert len(set(plan['epoch_schedule_sha256']))==12

def test_each_original_image_entirely_excluded_from_heldout_fold_and_backbone_independent(registered):
    manifest,groups=registered;samples=manifest['samples'];folds=d.fold_assignments(samples,groups)
    for fold in range(3):
        rows=d.epoch_visits(samples,0,folds=folds,held_out_fold=fold)
        assert all(folds[r['sample_id']]!=fold for r in rows)
    # Neither candidate identity nor feature width is an argument to scheduling.
    assert d.epoch_visits(samples,1)==d.epoch_visits(deepcopy(samples),1)
    assert d.candidate_spec(L)['layers']==(5,11,17,23) and d.candidate_spec(B)['width']==4096

@pytest.mark.parametrize('change',['DEV','extra_label','duplicate','wrong_class'])
def test_TRAIN_only_role_class_and_opaque_schema_hold(registered,change):
    rows=deepcopy(registered[0]['samples'])
    if change=='DEV':rows[0]['effective_role']='DEV'
    elif change=='extra_label':rows[0]['DEV_target']=True
    elif change=='duplicate':rows[1]=deepcopy(rows[0])
    else:next(r for r in rows if r['is_defect'])['boxes'][0]['source_class']=1
    with pytest.raises(ValueError):d.validate_training_samples(rows)

def test_clipped_targets_and_horizontal_flip_restore_original_coordinates():
    tile={'x':256,'y':512,'width':512,'height':512};boxes=[{'source_class':0,'xyxy':[250.,520.,300.,550.]},{'source_class':0,'xyxy':[20.,20.,30.,30.]}]
    assert d.intersection_targets(boxes,tile)==[[0.,16.,88.,76.]]
    assert d.intersection_targets(boxes,tile,flip=True)==[[936.,16.,1024.,76.]]
    assert d.restore_box([0.,16.,88.,76.],tile,2448,2048)==[256/2448,520/2048,300/2448,550/2048]

def row(box,score,tile=0,query=0):return {'bbox':box,'score':score,'source_class':0,'tile_index':tile,'query_index':query}

def test_overlap_global_NMS_uses_original_box_and_deterministic_score_ties():
    a=row([.1,.1,.2,.2],.8,1);b=row([.1,.1,.2,.2],.8,0);c=row([.4,.4,.5,.5],.7,2)
    assert d.global_nms([a,c,b])==[b,c]
    assert d.iou(a['bbox'],b['bbox'])==1.
    with pytest.raises(ValueError):d.global_nms([a,a])
    bad=row([.1,.1,.2,.2],.5,63)
    with pytest.raises(ValueError):d.global_nms([bad])

def raw_for(samples,*,candidate=L,bundle='a'*64,positive_ids=()):
    out={}
    for s in samples:
        detections=[]
        if s['sample_id'] in positive_ids:
            for i,b in enumerate(s['boxes']):
                x,y,z,w=b['xyxy'];detections.append(row([x/2448,y/2048,z/2448,w/2048],.8,0,i))
        out[s['sample_id']]={'raw_detections':detections,'detections':d.global_nms(detections),'tile_count':63,'image_sha256':s['image_sha256'],
            'image_score':.8 if detections else 0.}
    return {'schema_version':1,'purpose':'DINOv3_native512_fixed63_raw_detections_v1','candidate_id':candidate,'model_bundle_sha256':bundle,
        'proposal_recipe_sha256':d.RECIPE_SHA,'samples':out,'score_floor':.005,'global_nms_iou':.5,'global_top_k':100,
        'coordinate_system':'normalized_original_xyxy','scores_are_calibrated_probabilities':False,'confidence':None,'execution_qualified':False,
        'numeric_profile':{'backbone':'bfloat16_frozen_no_grad','head':'float32','TF32':False,'float32_matmul_precision':'highest','autocast':False}}

def test_TRAIN_OOF_threshold_uses_all499_normals43_positive_and_never_DEV(registered):
    samples=registered[0]['samples'];folds=d.fold_assignments(samples,registered[1]);positives={s['sample_id'] for s in samples if s['is_defect']}
    raws={f:raw_for([s for s in samples if folds[s['sample_id']]==f],bundle=str(f+1)*64,positive_ids=positives) for f in range(3)}
    policy=d.select_oof_policy(samples,folds,raws,{f:str(f+1)*64 for f in range(3)},candidate_id=L)
    assert policy['selected_counts']['TP']==43 and policy['selected_counts']['FP']==0 and policy['selected_counts']['matched_boxes']==56
    assert policy['independent_CAL'] is False and policy['DEV_used'] is False and policy['region_threshold']==.1
    del raws[0]['samples'][next(iter(raws[0]['samples']))]
    with pytest.raises(ValueError,match='coverage'):d.select_oof_policy(samples,folds,raws,{f:str(f+1)*64 for f in range(3)},candidate_id=L)

def test_raw_model_identity_fullcoverage_and_nms_are_independently_checked(registered):
    samples=registered[0]['samples'][:1];raw=raw_for(samples)
    assert d.validate_raw(raw,samples,expected_bundle_sha256='a'*64,candidate_id=L) is raw
    with pytest.raises(ValueError):d.validate_raw(raw,samples,expected_bundle_sha256='b'*64,candidate_id=L)
    bad=deepcopy(raw);bad['samples'][samples[0]['sample_id']]['image_score']=.5
    with pytest.raises(ValueError):d.validate_raw(bad,samples,expected_bundle_sha256='a'*64,candidate_id=L)

def test_FP32_head_learning_rate_exact_remainder_endpoints():
    assert d.learning_rate(0,120,10)==pytest.approx(.00003)
    assert d.learning_rate(9,120,10)==pytest.approx(.0003)
    assert d.learning_rate(119,120,10)==0.
    assert len(list(range(0,4257,8)))==533 and 4257%8==1

class Tensor:
    def __init__(self,shape,dtype='float32'):self.shape=tuple(shape);self.dtype=dtype
    def to(self,**kw):return Tensor(self.shape,kw.get('dtype',self.dtype))
    def float(self):return Tensor(self.shape,'float32')
    def transpose(self,a,b):s=list(self.shape);s[a],s[b]=s[b],s[a];return Tensor(s,self.dtype)
    def reshape(self,*shape):assert mathprod(shape)==mathprod(self.shape);return Tensor(shape,self.dtype)
    def __getitem__(self,key):
        shape=[]
        for size,item in zip(self.shape,key):
            if isinstance(item,slice):shape.append(len(range(*item.indices(size))))
        return Tensor(shape,self.dtype)

def mathprod(shape):
    out=1
    for x in shape:out*=x
    return out

class Parameter:
    def __init__(self):self.requires_grad=True;self.dtype='float32'

class Module:
    def __init__(self):self.training=True
    def __call__(self,*a,**k):return self.forward(*a,**k)
    def _children(self):return [v for v in self.__dict__.values() if isinstance(v,Module)]
    def train(self,mode=True):
        self.training=mode
        for c in self._children():c.train(mode)
        return self
    def eval(self):return self.train(False)
    def parameters(self):return [p for c in self._children() for p in c.parameters()]
    def to(self,**kw):
        for c in self._children():c.to(**kw)
        return self
    def float(self):return self

class ModuleList(Module,list):
    def __init__(self,values):list.__init__(self,values);Module.__init__(self)
    def _children(self):return list(self)

class Conv(Module):
    def __init__(self,i,o,k):super().__init__();self.out=o;self.p=Parameter()
    def parameters(self):return [self.p]
    def forward(self,x):return Tensor((x.shape[0],self.out,*x.shape[-2:]))

class Layer:
    def __init__(self):self.hooks=[]
    def register_forward_hook(self,hook):
        self.hooks.append(hook);return SimpleNamespace(remove=lambda:self.hooks.remove(hook))

class Encoder(Module):
    def __init__(self,width,depth):
        super().__init__();self.config=SimpleNamespace(hidden_size=width,patch_size=16,num_register_tokens=4)
        self.layer=[Layer() for _ in range(depth)];self.p=Parameter();self.norm=lambda x:x;self.calls=[]
    def requires_grad_(self,v):self.p.requires_grad=v;return self
    def parameters(self):return [self.p]
    def to(self,**kw):self.p.dtype=kw.get('dtype',self.p.dtype);return self
    def forward(self,*,pixel_values):
        self.calls.append((pixel_values.shape,pixel_values.dtype,self.training))
        value=Tensor((pixel_values.shape[0],5+(pixel_values.shape[-1]//16)**2,self.config.hidden_size),'bfloat16')
        for layer in self.layer:
            for hook in list(layer.hooks):assert hook(layer,(),value) is None
        return SimpleNamespace(last_hidden_state=value)

class FPN(Module):
    def __init__(self,channels,out,extra_blocks):super().__init__();assert channels==[256]*4 and out==256
    def forward(self,pyramid):
        out=OrderedDict(pyramid);x=next(reversed(out.values()));out['pool']=Tensor((x.shape[0],256,max(1,x.shape[-2]//2),max(1,x.shape[-1]//2)))
        return out

class FCOS(Module):
    def __init__(self,backbone,**kw):super().__init__();self.backbone=backbone;self.head=Module();self.kw=kw

def fake_libraries():
    functional=SimpleNamespace(interpolate=lambda x,**k:Tensor((*x.shape[:-2],int(x.shape[-2]*k['scale_factor']),int(x.shape[-1]*k['scale_factor']))),
        avg_pool2d=lambda x,k:Tensor((*x.shape[:-2],x.shape[-2]//k,x.shape[-1]//k)))
    state=SimpleNamespace(precision='high')
    torch=SimpleNamespace(__version__='2.9.1+cu128',bfloat16='bfloat16',float32='float32',manual_seed=lambda s:None,no_grad=nullcontext,
        backends=SimpleNamespace(cuda=SimpleNamespace(matmul=SimpleNamespace(allow_tf32=True)),cudnn=SimpleNamespace(allow_tf32=True)),
        set_float32_matmul_precision=lambda v:setattr(state,'precision',v),get_float32_matmul_precision=lambda:state.precision,is_autocast_enabled=lambda *a:False,
        nn=SimpleNamespace(Module=Module,ModuleList=ModuleList,Conv2d=Conv,functional=functional))
    tv=SimpleNamespace(__version__='0.24.1+cu128',ops=SimpleNamespace(FeaturePyramidNetwork=FPN,feature_pyramid_network=SimpleNamespace(LastLevelMaxPool=lambda:object())),
        models=SimpleNamespace(detection=SimpleNamespace(fcos=SimpleNamespace(FCOS=FCOS))))
    return torch,tv

@pytest.mark.parametrize('candidate',[L,B])
def test_real_builder_four_exact_layers_normalization_register_strip_and_five_scales(candidate):
    torch,tv=fake_libraries();spec=d.candidate_spec(candidate)
    cls=type('DINOv3ViTModel',(Encoder,),{'__module__':'transformers.models.dinov3_vit.modeling_dinov3_vit'})
    encoder=cls(spec['width'],spec['layers'][-1]+1);model=d.build_model(torch,tv,encoder,candidate,backbone_sha256='a'*64,device='fixture')
    model.train();out=model.backbone(Tensor((1,3,1024,1024)))
    assert [v.shape[-2:] for v in out.values()]==[(128,128),(64,64),(32,32),(16,16),(8,8)]
    assert encoder.calls==[((1,3,1024,1024),'bfloat16',False)] and encoder.p.requires_grad is False
    assert all(not layer.hooks for layer in encoder.layer)
    assert model.kw['num_classes']==1 and model.kw['score_thresh']==.005 and model.kw['nms_thresh']==.5
    assert all(p.dtype=='float32' for p in model.backbone.projections.parameters())

def test_wrong_backbone_type_or_patch_layout_is_not_silently_accepted():
    torch,tv=fake_libraries()
    with pytest.raises(ValueError,match='DINOv3ViTModel'):d.build_model(torch,tv,Encoder(1024,24),L,backbone_sha256='a'*64)
    cls=type('DINOv3ViTModel',(Encoder,),{'__module__':'transformers.models.dinov3_vit.modeling_dinov3_vit'})
    encoder=cls(1024,24);encoder.config.patch_size=14
    with pytest.raises(ValueError):d.build_model(torch,tv,encoder,L,backbone_sha256='a'*64)

def test_tiny_fixture_is_explicit_and_no_ML_import_precedes_gate(monkeypatch):
    import builtins
    original=builtins.__import__
    def forbidden(name,*a,**k):
        assert name not in ('torch','torchvision','transformers');return original(name,*a,**k)
    monkeypatch.setattr(builtins,'__import__',forbidden)
    with pytest.raises(ValueError,match='explicit_tiny'):d.tiny_fixture_fit([],Path('.'),{})

class Loss:
    dtype='float32'
    def __init__(self,value,calls):self.value=float(value);self.calls=calls
    def __add__(self,other):return Loss(self.value+(other.value if isinstance(other,Loss) else other),self.calls)
    def __radd__(self,other):return self+other
    def __truediv__(self,n):return Loss(self.value/n,self.calls)
    def detach(self):return self
    def cpu(self):return self
    def __float__(self):return self.value
    def backward(self):self.calls.append(self.value)

def test_full_real_fit_control_flow_uses43_positive_targets_6396_steps_and_actual_tail_divisor(registered,monkeypatch):
    manifest,groups=registered;backward=[];steps=[];clips=[]
    params=[SimpleNamespace(requires_grad=True,dtype='float32',grad=SimpleNamespace(dtype='float32'))]
    class Model:
        _dinov3_fit_started=False;_dinov3_input_side=1024;_dinov3_candidate_id=L;_dinov3_backbone_sha256='a'*64
        def parameters(self):return params
        def train(self):return self
        def __call__(self,images,targets):
            assert len(images)==len(targets)==1
            positive=targets[0]['boxes'].count>0
            return {k:Loss(v,backward) for k,v in {'classification':1.,'bbox_regression':1. if positive else 0.,'bbox_ctrness':1. if positive else 0.}.items()}
    class BoxTensor:
        def __init__(self,rows):self.count=len(rows)
        def reshape(self,*s):assert s==(-1,4);return self
    class Optimizer:
        def __init__(self,actual,**kw):assert actual==params and kw=={'lr':.0003,'weight_decay':.01};self.param_groups=[{'lr':kw['lr']}]
        def zero_grad(self,**kw):assert kw=={'set_to_none':True}
        def step(self):steps.append(self.param_groups[0]['lr'])
    torch=SimpleNamespace(float32='float32',int64='int64',tensor=lambda rows,**kw:BoxTensor(rows),zeros=lambda *a,**kw:None,
        isfinite=lambda v:SimpleNamespace(all=lambda:True),optim=SimpleNamespace(AdamW=Optimizer),
        nn=SimpleNamespace(utils=SimpleNamespace(clip_grad_norm_=lambda p,n,**kw:clips.append((p,n,kw)))))
    policy_torch,_=fake_libraries()
    for k in ('backends','set_float32_matmul_precision','get_float32_matmul_precision','is_autocast_enabled'):setattr(torch,k,getattr(policy_torch,k))
    monkeypatch.setattr(d,'read_photo',lambda *a:SimpleNamespace(close=lambda:None));monkeypatch.setattr(d,'tile_tensor',lambda *a,**k:object())
    boundaries=[]
    proof=d.fit_phase(torch,object(),Model(),manifest['samples'],groups,monitor=lambda:None,device='fake',checkpoint=lambda meta,capture:boundaries.append(meta))
    assert proof['optimizer_steps']==6396==len(steps)==len(clips)
    assert proof['tile_forwards']==51084==len(backward) and proof['positive_images_used']==43 and proof['positive_target_forwards']==3180
    assert proof['positive_nonzero_regression_backward_microbatches']==3180 and proof['optimizer_steps_with_positive_nonzero_regression']>0
    assert proof['epochs_completed']==12 and proof['DEV_labels_used'] is False and proof['resource_or_execution_qualification'] is False
    assert all(v in (1.,3.) if i%4257==4256 else v in (.125,.375) for i,v in enumerate(backward))
    assert steps[0]==pytest.approx(.0003/533) and steps[-1]==0.
    assert all(n==1. and kw=={'error_if_nonfinite':True} for _,n,kw in clips)
    assert len(boundaries)==6396 and boundaries[-1]['next_cursor']=={'epoch':12,'visit_index':0}

def test_small_fake_head_save_reload_exact_dtype_and_byte_corruption(tmp_path,monkeypatch):
    import pickle
    class Model:
        _dinov3_candidate_id=L
        def __init__(self):self.state={'backbone.encoder.weight':CpuTensorFixture([9.]),'head.weight':CpuTensorFixture([.25,-0.]),'backbone.projections.0.weight':CpuTensorFixture([.5])}
        def state_dict(self):return self.state
        def load_state_dict(self,state,strict):assert strict is True;self.state=state
    model=Model();calls=[]
    def load(stream,**kwargs):calls.append(kwargs);return pickle.load(stream)
    # Explicit tiny pickle fixture, not Torch or a deserializer of external data.
    torch=SimpleNamespace(save=lambda value,stream:pickle.dump(value,stream),load=load,
        serialization=SimpleNamespace(clear_safe_globals=lambda:None,get_safe_globals=lambda:[]))
    monkeypatch.chdir(tmp_path);artifact=d.save_head(torch,model,tmp_path/'head.pth',backbone_sha256='a'*64,training_evidence={'fit_complete':True})
    assert artifact['weights_only_CPU_reload_verified'] is True and calls==[{'map_location':'cpu','weights_only':True}]
    assert artifact['head_fingerprint']['tensor_count']==2 and model.state['backbone.encoder.weight'].values[0]==9.
    wrong=tmp_path/'changed.pth';wrong.write_bytes((tmp_path/'head.pth').read_bytes()+b'x')
    with pytest.raises(ValueError,match='head_bytes'):d.load_head(torch,model,wrong,backbone_sha256='a'*64,expected_sha256=artifact['sha256'])
    with pytest.raises(ValueError,match='fresh_owned'):d.save_head(torch,model,tmp_path/'head.pth',backbone_sha256='a'*64,training_evidence={'fit_complete':True})

def test_head_FD_mutation_and_hardlink_fail_closed(tmp_path):
    path=tmp_path/'head.pth';path.write_bytes(b'fixture');pin=hashlib.sha256(b'fixture').hexdigest()
    with pytest.raises(ValueError,match='changed_after_load'):
        with d._checkpoint_reader(path,pin):path.write_bytes(b'changed')
    path.write_bytes(b'fixture');alias=tmp_path/'alias.pth'
    try:__import__('os').link(path,alias)
    except OSError:pytest.skip('hardlink fixture unavailable')
    with pytest.raises(ValueError,match='bounded_FP32_head'):
        with d._checkpoint_reader(path,pin):pass
