"""Fixed DINOv3 L/7B frozen-encoder FPN/FCOS candidate, not an executor.

Imports are stdlib-only. Verified workers inject their pinned Torch/TV/Pillow
libraries and an already verified offline backbone. No network or model loader
is hidden here. Resource/ownership qualification belongs to the protected parent.
"""
from __future__ import annotations
from collections import OrderedDict
from copy import deepcopy
from contextlib import contextmanager
import hashlib,json,math,os,random,re,stat
from pathlib import Path
from uuid import uuid4

RECIPE_SHA='67ba014f034ce170c8ccf755456a6b6ada936832141dc54879e9d6d251d504e4'
DATASET_SHA='79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
SEED=20261016
CANDIDATES={
 'dinov3-l-lvd-same-boxhead-control-v1':{'width':1024,'layers':(5,11,17,23),'model_id':'facebook/dinov3-vitl16-pretrain-lvd1689m','revision':'ea8dc2863c51be0a264bab82070e3e8836b02d51'},
 'dinov3-7b-lvd-boxhead-v1':{'width':4096,'layers':(9,19,29,39),'model_id':'facebook/dinov3-vit7b16-pretrain-lvd1689m','revision':'b80367753773648a6793235ab9c65cdbb029506f'}}
SETTINGS={'epochs':12,'microbatch':1,'accumulation':8,'learning_rate':.0003,'weight_decay':.01,
    'clip_grad_norm':1.,'warmup_epochs':1,'input_side':1024,'native_tile':512,'native_stride':256,
    'normal_views_per_epoch':8,'head_channels':256,'FCOS_classes':1,'FCOS_convs':4,'center_sampling_radius':1.5,
    'score_floor':.005,'region_threshold':.1,'nms_iou':.5,'native_cap':100,'backbone_precision':'bfloat16',
    'head_precision':'float32','frozen_backbone':True,'TF32':False,'confidence':None}

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('dinov3_candidate_'+code)
def sha(v):return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def candidate_spec(identity):
    require(identity in CANDIDATES,'fixed_candidate_required');return deepcopy(CANDIDATES[identity])

def configure_numeric_profile(torch):
    """Owned process policy; these backend flags create no CUDA context."""
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    torch.set_float32_matmul_precision('highest')
    require(torch.backends.cuda.matmul.allow_tf32 is False and torch.backends.cudnn.allow_tf32 is False
        and torch.get_float32_matmul_precision()=='highest' and not torch.is_autocast_enabled()
        and not torch.is_autocast_enabled('cpu'),'explicit_no_TF32_or_autocast_required')
    return {'backbone':'bfloat16_frozen_no_grad','head':'float32','TF32':False,'float32_matmul_precision':'highest','autocast':False}

def fixed_tiles(width=2448,height=2048):
    require(type(width) is int and type(height) is int and (width,height)==(2448,2048),'fixed_native_geometry_required')
    def positions(size):
        rows=list(range(0,size-512+1,256))
        if rows[-1]!=size-512:rows.append(size-512)
        return rows
    return tuple({'x':x,'y':y,'width':512,'height':512} for y in positions(height) for x in positions(width))

def validate_box(box,width,height):
    require(type(box) in (list,tuple) and len(box)==4 and all(finite(x) for x in box)
        and 0<=box[0]<box[2]<=width and 0<=box[1]<box[3]<=height,'pixel_box_required');return tuple(float(v) for v in box)

def intersection_targets(boxes,tile,*,flip=False,input_side=1024):
    scale=input_side/tile['width'];out=[];x,y=tile['x'],tile['y']
    for item in boxes:
        box=item['xyxy'];a,b,c,d=max(box[0],x),max(box[1],y),min(box[2],x+tile['width']),min(box[3],y+tile['height'])
        if a<c and b<d:
            row=[(a-x)*scale,(b-y)*scale,(c-x)*scale,(d-y)*scale]
            if flip:row=[input_side-row[2],row[1],input_side-row[0],row[3]]
            out.append(row)
    return out

def normal_views(sample_id,epoch):
    require(sha(sample_id) and type(epoch) is int and 0<=epoch<12,'normal_schedule_identity_required')
    tiles=sorted(fixed_tiles(),key=lambda t:(digest({'purpose':'dinov3_normal_tile_permutation_v2','seed':SEED,'sample_id':sample_id,'tile':t}),t['x'],t['y']))
    return tuple(tiles[(8*epoch+k)%63] for k in range(8))

def validate_training_samples(samples):
    require(type(samples) is list and bool(samples) and len({s.get('sample_id') for s in samples})==len(samples),'unique_TRAIN_samples_required')
    fields={'sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height','original_split','effective_role','is_defect','boxes'}
    for s in samples:
        require(type(s) is dict and set(s)==fields and all(sha(s[k]) for k in ('sample_id','image_sha256','decoded_pixel_sha256'))
            and s['effective_role']=='TRAIN' and s['original_split']=='train' and type(s['is_defect']) is bool
            and type(s['boxes']) is list and s['is_defect']==bool(s['boxes']) and (s['width'],s['height'])==(2448,2048)
            and type(s['width']) is int and type(s['height']) is int and type(s['image_path']) is str
            and Path(s['image_path']).name==s['sample_id']+'.image','TRAIN_only_opaque_input_required')
        for b in s['boxes']:
            require(type(b) is dict and set(b)=={'source_class','xyxy'} and type(b['source_class']) is int and b['source_class']==0,'generic_class_zero_required')
            validate_box(b['xyxy'],s['width'],s['height'])
    return samples

def fold_assignments(samples,groups):
    validate_training_samples(samples);ids={s['sample_id'] for s in samples}
    require(type(groups) is dict and set(groups)==ids and all(type(v) is str and re.fullmatch('part_number_[0-9]+',v) for v in groups.values()),'trusted_provisional_groups_required')
    strata={}
    for s in samples:strata.setdefault((groups[s['sample_id']],s['is_defect']),[]).append(s['sample_id'])
    folds={}
    for rows in strata.values():
        rows.sort(key=lambda k:(digest({'purpose':'dinov3_train_fold_v2','seed':SEED,'sample_id':k}),k))
        for i,k in enumerate(rows):folds[k]=i%3
    return folds

def epoch_visits(samples,epoch,*,folds=None,held_out_fold=None):
    validate_training_samples(samples);require(type(epoch) is int and 0<=epoch<12,'fixed_epoch_required')
    require((folds is None and held_out_fold is None) or type(folds) is dict and set(folds)=={s['sample_id'] for s in samples}
        and type(held_out_fold) is int and 0<=held_out_fold<3,'image_fold_isolation_required')
    phase='final' if held_out_fold is None else 'fold';fold='final' if held_out_fold is None else held_out_fold;rows=[]
    for s in samples:
        identity=s['sample_id']
        if folds is not None and folds[identity]==held_out_fold:continue
        selected=tuple(t for t in fixed_tiles() if intersection_targets(s['boxes'],t)) if s['is_defect'] else normal_views(identity,epoch)
        for tile in selected:
            base={'seed':SEED,'phase':phase,'fold_or_final':fold,'epoch_zero_based':epoch,'sample_id':identity,'tile':tile}
            flip=int(digest({'purpose':'dinov3_horizontal_flip_v2',**base}),16)<2**255
            rows.append({'sample_id':identity,'tile':tile,'flip':flip,'targets':intersection_targets(s['boxes'],tile,flip=flip),
                'order_sha256':digest({'purpose':'dinov3_epoch_tile_order_v2',**base})})
    rows.sort(key=lambda r:(r['order_sha256'],r['sample_id'],r['tile']['x'],r['tile']['y']))
    return rows

def training_plan(manifest,groups):
    # Preserve the registered source data protocol; this is no D-FINE model claim.
    from . import dfine_training as geometry
    require(hashlib.sha256(Path(geometry.__file__).read_bytes()).hexdigest()==GEOMETRY_SHA,'fixed_data_validator_changed')
    geometry.validate_original_training_manifest(manifest);samples=manifest['samples'];folds=fold_assignments(samples,groups)
    positive=sum(len([t for t in fixed_tiles() if intersection_targets(s['boxes'],t)]) for s in samples if s['is_defect'])
    require(positive==265 and len(samples)==542 and sum(s['is_defect'] for s in samples)==43,'registered_TRAIN_recipe_counts_changed')
    epochs=[epoch_visits(samples,e) for e in range(12)]
    require(all(len(e)==4257 for e in epochs),'epoch_visit_count_changed')
    return {'schema_version':1,'purpose':'dinov3_same_head_TRAIN_only_fixed_schedule_v1','proposal_recipe_sha256':RECIPE_SHA,
        'settings':deepcopy(SETTINGS),'train_member_fingerprint':manifest['member_fingerprint'],'folds':folds,
        'folds_sha256':digest(folds),'epoch_schedule_sha256':[digest(e) for e in epochs],
        'per_epoch_visits':4257,'final_fit_visits':51084,'all_fit_visits':153252,'OOF_inference_visits':34146,'DEV_inference_visits':11025,
        'total_visits_excluding_capability':198423,'positive_TRAIN_images':43,'positive_TRAIN_boxes':56,
        'actual_gradient_updates':None,'actual_qualified':False,'physical_identity_verified':False,'DEV_used_in_training':False}

def _build_model(torch,tv,encoder,spec,*,input_side,device,seed):
    require(torch.__version__.split('+')[0]=='2.9.1' and tv.__version__.split('+')[0]=='0.24.1','pinned_Torch_TV_required')
    configure_numeric_profile(torch)
    cfg=encoder.config
    require(cfg.hidden_size==spec['width'] and cfg.patch_size==16 and len(encoder.layer)==spec['layers'][-1]+1
        and type(cfg.num_register_tokens) is int and 0<=cfg.num_register_tokens<=64,'DINOv3_config_layer_contract_required')
    require(input_side%64==0 and input_side>=64,'patch_pyramid_geometry_required')
    torch.manual_seed(seed);encoder.requires_grad_(False);encoder.to(device=device,dtype=torch.bfloat16).eval()
    functional=torch.nn.functional
    class FrozenPyramid(torch.nn.Module):
        out_channels=256
        def __init__(self):
            super().__init__();self.encoder=encoder
            self.projections=torch.nn.ModuleList([torch.nn.Conv2d(spec['width'],256,1) for _ in range(4)]).float()
            self.fpn=tv.ops.FeaturePyramidNetwork([256]*4,256,extra_blocks=tv.ops.feature_pyramid_network.LastLevelMaxPool()).float()
        def train(self,mode=True):
            super().train(mode);self.encoder.eval();return self
        def forward(self,images):
            require(tuple(images.shape[-2:])==(input_side,input_side) and images.dtype==torch.float32,'fixed_FP32_normalized_input_required')
            captured={};handles=[];grid=input_side//16
            def hook(index):
                def capture(module,args,output):captured[index]=output
                return capture
            try:
                for i in spec['layers']:handles.append(self.encoder.layer[i].register_forward_hook(hook(i)))
                with torch.no_grad():
                    self.encoder.eval();self.encoder(pixel_values=images.to(dtype=torch.bfloat16))
                    require(set(captured)==set(spec['layers']),'four_actual_intermediate_features_required')
                    features=[]
                    for i in spec['layers']:
                        value=self.encoder.norm(captured[i]);tokens=1+cfg.num_register_tokens
                        require(tuple(value.shape)==(images.shape[0],tokens+grid*grid,spec['width']),'class_register_patch_layout_changed')
                        features.append(value[:,tokens:,:].transpose(1,2).reshape(images.shape[0],spec['width'],grid,grid))
            finally:
                for handle in handles:handle.remove()
            projected=[p(f.float()) for p,f in zip(self.projections,features)]
            pyramid=OrderedDict((str(i),v) for i,v in enumerate((
                functional.interpolate(projected[0],scale_factor=2.,mode='bilinear',align_corners=False),projected[1],
                functional.avg_pool2d(projected[2],2),functional.avg_pool2d(projected[3],4))))
            return self.fpn(pyramid)
    neck=FrozenPyramid()
    model=tv.models.detection.fcos.FCOS(neck,num_classes=1,min_size=input_side,max_size=input_side,
        image_mean=[.485,.456,.406],image_std=[.229,.224,.225],center_sampling_radius=1.5,
        score_thresh=.005,nms_thresh=.5,detections_per_img=100,topk_candidates=1000)
    model.head.float();model.to(device=device);model._dinov3_fit_started=False
    model._dinov3_candidate_spec=deepcopy(spec);model._dinov3_input_side=input_side
    require(all(not p.requires_grad for p in encoder.parameters()),'backbone_must_remain_frozen')
    return model

def build_model(torch,tv,encoder,candidate_id,*,backbone_sha256,device='cuda'):
    require(sha(backbone_sha256),'verified_backbone_byte_pin_required')
    spec=candidate_spec(candidate_id)
    require(type(encoder).__module__=='transformers.models.dinov3_vit.modeling_dinov3_vit'
        and type(encoder).__name__=='DINOv3ViTModel','reviewed_DINOv3ViTModel_required')
    model=_build_model(torch,tv,encoder,spec,input_side=1024,device=device,seed=SEED)
    model._dinov3_candidate_id=candidate_id;model._dinov3_backbone_sha256=backbone_sha256;return model

def learning_rate(step,total,warmup):
    require(all(type(v) is int and v>0 for v in (total,warmup)) and type(step) is int and 0<=step<total and warmup<total,'learning_rate_schedule_required')
    if step<warmup:return .0003*(step+1)/warmup
    return .0003*.5*(1+math.cos(math.pi*(step-warmup)/max(1,total-warmup-1)))

def read_photo(Image,sample,monitor):
    path=Path(sample['image_path']).absolute()
    for node in (path,*path.parents):
        st=node.lstat();require(not stat.S_ISLNK(st.st_mode) and not getattr(st,'st_file_attributes',0)&0x400,'input_alias_forbidden')
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    before=path.stat();require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=64*1024**2,'bounded_single_input_required')
    h=hashlib.sha256()
    with path.open('rb') as stream:
        require(key(os.fstat(stream.fileno()))==key(before),'input_FD_changed')
        for block in iter(lambda:stream.read(1024**2),b''):monitor();h.update(block)
        require(h.hexdigest()==sample['image_sha256'],'input_bytes_changed');stream.seek(0)
        with Image.open(stream) as source:
            require(source.size==(sample['width'],sample['height']),'input_dimensions_changed');image=source.convert('RGB')
        require(key(os.fstat(stream.fileno()))==key(before)==key(path.stat()),'input_changed_after_decode')
    raw=image.tobytes();h=hashlib.sha256(f"RGB:{image.width}x{image.height}:".encode('ascii'))
    for offset in range(0,len(raw),1024**2):monitor();h.update(memoryview(raw)[offset:offset+1024**2])
    if h.hexdigest()!=sample['decoded_pixel_sha256']:image.close();raise ValueError('dinov3_candidate_input_pixels_changed')
    return image

def tile_tensor(torch,Image,image,tile,*,flip,device):
    crop=image.crop((tile['x'],tile['y'],tile['x']+tile['width'],tile['y']+tile['height']))
    resized=crop.resize((1024,1024),Image.Resampling.BICUBIC);crop.close()
    if flip:flipped=resized.transpose(Image.Transpose.FLIP_LEFT_RIGHT);resized.close();resized=flipped
    try:return torch.frombuffer(bytearray(resized.tobytes()),dtype=torch.uint8).reshape(1024,1024,3).permute(2,0,1).float().div_(255).to(device)
    finally:resized.close()

def _cpu_tree(value,torch):
    if isinstance(value,torch.Tensor):return value.detach().cpu().clone()
    if type(value) is dict:return {k:_cpu_tree(v,torch) for k,v in value.items()}
    if type(value) is tuple:return tuple(_cpu_tree(v,torch) for v in value)
    if type(value) is list:return [_cpu_tree(v,torch) for v in value]
    require(value is None or type(value) in (str,int,bool,float),'plain_checkpoint_state_required');return value

def _resume_fingerprint(value,torch,monitor):
    from types import SimpleNamespace
    from . import dfine_checkpoint_migration as typed
    require(hashlib.sha256(Path(typed.__file__).read_bytes()).hexdigest()=='dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de','typed_byte_utility_changed')
    return typed.fingerprint_state(value,torch,SimpleNamespace(sample=monitor))

def _load_head_state(model,saved):
    actual=head_state(model);require(type(saved) is dict and set(saved)==set(actual),'resume_head_keys_changed')
    for key in actual:require(saved[key].dtype==actual[key].dtype and tuple(saved[key].shape)==tuple(actual[key].shape),'resume_head_dtype_or_shape_changed')
    current=model.state_dict();current.update(saved);model.load_state_dict(current,strict=True)
    require(state_fingerprint(head_state(model))==state_fingerprint(saved),'resume_head_reload_changed')

def _restore_resume(torch,model,optimizer,resume,*,schedule,phases,fold,monitor,device):
    fields={'schema_version','purpose','candidate_id','proposal_recipe_sha256','backbone_sha256','schedule_sha256','held_out_fold',
        'next_cursor','head','optimizer','python_rng','torch_rng','cuda_rng','evidence','positive_images','gradients_pending','state_fingerprint'}
    require(type(resume) is dict and set(resume)==fields and type(resume['schema_version']) is int and resume['schema_version']==1
        and resume['purpose']=='DINOv3_supervised_head_training_resume_v1' and resume['candidate_id']==model._dinov3_candidate_id
        and resume['proposal_recipe_sha256']==RECIPE_SHA and resume['backbone_sha256']==model._dinov3_backbone_sha256
        and resume['schedule_sha256']==schedule and resume['held_out_fold']==fold and resume['gradients_pending'] is False,'resume_provenance_changed')
    cursor=resume['next_cursor'];count=len(phases[0]);per_epoch=math.ceil(count/8)
    require(type(cursor) is dict and set(cursor)=={'epoch','visit_index'} and all(type(v) is int for v in cursor.values())
        and 0<=cursor['epoch']<12 and 0<=cursor['visit_index']<count and cursor['visit_index']%8==0,'incomplete_accumulation_or_completed_resume_forbidden')
    preserved={k:v for k,v in resume.items() if k!='state_fingerprint'}
    require(_resume_fingerprint(preserved,torch,monitor)==resume['state_fingerprint'],'resume_typed_bytes_changed')
    prefix=[v for epoch in phases[:cursor['epoch']] for v in epoch]+phases[cursor['epoch']][:cursor['visit_index']]
    evidence=deepcopy(resume['evidence']);positive=set(resume['positive_images'])
    require(type(evidence) is dict and evidence.get('candidate_id')==model._dinov3_candidate_id and evidence.get('held_out_fold')==fold
        and evidence.get('proposal_recipe_sha256')==RECIPE_SHA and type(evidence.get('optimizer_steps')) is int
        and evidence['optimizer_steps']==cursor['epoch']*per_epoch+cursor['visit_index']//8
        and evidence.get('tile_forwards')==len(prefix) and evidence.get('epochs_completed')==cursor['epoch']
        and evidence.get('positive_target_forwards')==sum(bool(v['targets']) for v in prefix)
        and evidence.get('positive_bbox_rows')==sum(len(v['targets']) for v in prefix)
        and positive=={v['sample_id'] for v in prefix if v['targets']} and len(positive)==len(resume['positive_images']),
        'resume_schedule_exposure_or_optimizer_count_changed')
    _load_head_state(model,resume['head']);optimizer.load_state_dict(resume['optimizer'])
    require(_resume_fingerprint(_cpu_tree(optimizer.state_dict(),torch),torch,monitor)==_resume_fingerprint(resume['optimizer'],torch,monitor),'optimizer_bytes_changed_on_restore')
    random.setstate(resume['python_rng']);torch.set_rng_state(resume['torch_rng'])
    if device=='cuda':
        require(type(resume['cuda_rng']) is list and len(resume['cuda_rng'])==1,'one_selected_CUDA_rng_required')
        torch.cuda.set_rng_state_all(resume['cuda_rng'])
    else:require(resume['cuda_rng']==[],'CPU_resume_CUDA_rng_forbidden')
    require(torch.equal(torch.get_rng_state(),resume['torch_rng']) and random.getstate()==resume['python_rng'],'CPU_RNG_restore_changed')
    if device=='cuda':require(all(torch.equal(a,b) for a,b in zip(torch.cuda.get_rng_state_all(),resume['cuda_rng'])),'CUDA_RNG_restore_changed')
    return cursor,evidence,positive

def fit_phase(torch,Image,model,samples,groups,*,held_out_fold=None,resume=None,checkpoint=None,monitor=lambda:None,device='cuda'):
    numeric=configure_numeric_profile(torch)
    validate_training_samples(samples);require(len(samples)==542 and sum(s['is_defect'] for s in samples)==43
        and sum(len(s['boxes']) for s in samples)==56,'registered_TRAIN_counts_required')
    require(model._dinov3_fit_started is False and model._dinov3_input_side==1024 and sha(model._dinov3_backbone_sha256)
        and callable(checkpoint),'fresh_fold_head_and_durable_callback_required')
    model._dinov3_fit_started=True;folds=fold_assignments(samples,groups)
    phases=[epoch_visits(samples,e,folds=folds if held_out_fold is not None else None,held_out_fold=held_out_fold) for e in range(12)]
    require(all(phases) and all(len(p)==len(phases[0]) for p in phases),'fixed_phase_visits_required')
    by_id={s['sample_id']:s for s in samples};params=[p for p in model.parameters() if p.requires_grad]
    require(bool(params) and all(p.dtype==torch.float32 for p in params),'FP32_trainable_head_required')
    optimizer=torch.optim.AdamW(params,lr=.0003,weight_decay=.01);per_epoch=math.ceil(len(phases[0])/8);total=per_epoch*12
    evidence={'schema_version':1,'purpose':'actual_DINO_frozen_backbone_supervised_head_fit_observation_v1','proposal_recipe_sha256':RECIPE_SHA,
        'held_out_fold':held_out_fold,'epochs_completed':0,'optimizer_steps':0,'tile_forwards':0,'positive_target_forwards':0,
        'positive_bbox_rows':0,'positive_nonzero_regression_backward_microbatches':0,'optimizer_steps_with_positive_nonzero_regression':0,
        'candidate_id':model._dinov3_candidate_id,'backbone_optimizer_parameters':0,'DEV_labels_used':False,'numeric_profile':numeric,
        'scores_are_calibrated_probabilities':False,'confidence':None,'resource_or_execution_qualification':False}
    schedule=digest(phases);cursor={'epoch':0,'visit_index':0};positive_ids=set();last_image=None;last_id=None
    if resume is not None:cursor,evidence,positive_ids=_restore_resume(torch,model,optimizer,resume,schedule=schedule,phases=phases,fold=held_out_fold,monitor=monitor,device=device)
    def capture(next_cursor):
        # Called lazily by the fixed publisher only at completed accumulation.
        # No forward/step/RNG reset occurs during publication.
        value={'schema_version':1,'purpose':'DINOv3_supervised_head_training_resume_v1','candidate_id':model._dinov3_candidate_id,
            'proposal_recipe_sha256':RECIPE_SHA,'backbone_sha256':model._dinov3_backbone_sha256,'schedule_sha256':schedule,
            'held_out_fold':held_out_fold,'next_cursor':deepcopy(next_cursor),'head':head_state(model),
            'optimizer':_cpu_tree(optimizer.state_dict(),torch),'python_rng':random.getstate(),'torch_rng':torch.get_rng_state().clone(),
            'cuda_rng':[_cpu_tree(v,torch) for v in torch.cuda.get_rng_state_all()] if device=='cuda' else [],
            'evidence':deepcopy(evidence),'positive_images':sorted(positive_ids),'gradients_pending':False}
        value['state_fingerprint']=_resume_fingerprint(value,torch,monitor);return value
    try:
        model.train()
        for epoch in range(cursor['epoch'],12):
            visits=phases[epoch]
            for start in range(cursor['visit_index'] if epoch==cursor['epoch'] else 0,len(visits),8):
                chunk=visits[start:start+8];optimizer.zero_grad(set_to_none=True);has_regression=False
                lr=learning_rate(evidence['optimizer_steps'],total,per_epoch)
                for group in optimizer.param_groups:group['lr']=lr
                for visit in chunk:
                    monitor();sample=by_id[visit['sample_id']]
                    if last_id!=sample['sample_id']:
                        if last_image is not None:last_image.close()
                        last_image=read_photo(Image,sample,monitor);last_id=sample['sample_id']
                    image=tile_tensor(torch,Image,last_image,visit['tile'],flip=visit['flip'],device=device)
                    boxes=torch.tensor(visit['targets'],dtype=torch.float32,device=device).reshape(-1,4)
                    target={'boxes':boxes,'labels':torch.zeros((len(visit['targets']),),dtype=torch.int64,device=device)}
                    losses=model([image],[target]);monitor()
                    require(type(losses) is dict and set(losses)=={'classification','bbox_regression','bbox_ctrness'}
                        and all(v.dtype==torch.float32 and bool(torch.isfinite(v).all()) for v in losses.values()),'finite_FP32_FCOS_losses_required')
                    regression=float(losses['bbox_regression'].detach().cpu())
                    loss=sum(losses.values())/len(chunk);loss.backward();monitor()
                    evidence['tile_forwards']+=1
                    if visit['targets']:
                        positive_ids.add(sample['sample_id']);evidence['positive_target_forwards']+=1;evidence['positive_bbox_rows']+=len(visit['targets'])
                        if regression>0:evidence['positive_nonzero_regression_backward_microbatches']+=1;has_regression=True
                    del image,boxes,target,losses,loss
                require(all(p.grad is None or p.grad.dtype==torch.float32 and bool(torch.isfinite(p.grad).all()) for p in params),'finite_FP32_head_gradients_required')
                torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();monitor();evidence['optimizer_steps']+=1
                if has_regression:evidence['optimizer_steps_with_positive_nonzero_regression']+=1
                optimizer.zero_grad(set_to_none=True)
                next_cursor={'epoch':epoch+1,'visit_index':0} if start+len(chunk)==len(visits) else {'epoch':epoch,'visit_index':start+len(chunk)}
                if next_cursor['epoch']==epoch+1:evidence['epochs_completed']=epoch+1
                checkpoint({'candidate_id':model._dinov3_candidate_id,'optimizer_steps':evidence['optimizer_steps'],
                    'next_cursor':deepcopy(next_cursor),'gradients_pending':False},lambda where=deepcopy(next_cursor):capture(where))
        expected={s['sample_id'] for s in samples if s['is_defect'] and (held_out_fold is None or folds[s['sample_id']]!=held_out_fold)}
        require(positive_ids==expected and evidence['optimizer_steps']==total and evidence['epochs_completed']==12
            and evidence['positive_nonzero_regression_backward_microbatches']>0,'all_selected_positive_supervision_required')
        evidence.update(positive_images_used=len(positive_ids),positive_image_set_sha256=digest(sorted(positive_ids)),
            fit_complete=True,source_and_live_gradient_counter_basis='observed_forward_backward_and_optimizer_calls_not_attribution_of_each_gradient')
        return evidence
    finally:
        if last_image is not None:last_image.close()
        optimizer.zero_grad(set_to_none=True)

def restore_box(box,tile,width,height):
    require(type(box) in (list,tuple) and len(box)==4 and all(finite(v) for v in box),'finite_detection_box_required')
    a,b,c,d=box;values=[max(0.,min(float(width),a/2+tile['x'])),max(0.,min(float(height),b/2+tile['y'])),
        max(0.,min(float(width),c/2+tile['x'])),max(0.,min(float(height),d/2+tile['y']))]
    if values[0]>=values[2] or values[1]>=values[3]:return None
    return [values[0]/width,values[1]/height,values[2]/width,values[3]/height]

def iou(a,b):
    w=max(0.,min(a[2],b[2])-max(a[0],b[0]));h=max(0.,min(a[3],b[3])-max(a[1],b[1]))
    intersection=w*h;union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection
    return intersection/union if union>0 else 0.

def global_nms(rows):
    require(type(rows) is list and len(rows)<=6300,'bounded63_tile_raw_predictions_required')
    for row in rows:
        require(type(row) is dict and set(row)=={'bbox','score','source_class','tile_index','query_index'}
            and finite(row['score']) and .005<=row['score']<=1 and type(row['source_class']) is int and row['source_class']==0
            and type(row['tile_index']) is int and 0<=row['tile_index']<63 and type(row['query_index']) is int
            and 0<=row['query_index']<100,'native_detection_row_required')
        validate_box(row['bbox'],1,1)
    require(len({(r['tile_index'],r['query_index']) for r in rows})==len(rows),'duplicate_tile_detection_forbidden')
    ordered=sorted(rows,key=lambda r:(-r['score'],r['tile_index'],r['query_index']));selected=[]
    for row in ordered:
        if all(iou(row['bbox'],s['bbox'])<=.5 for s in selected):selected.append(row)
        if len(selected)==100:break
    return selected

def predict(torch,Image,model,samples,*,model_bundle_sha256,monitor=lambda:None,device='cuda'):
    require(sha(model_bundle_sha256),'actual_model_bundle_pin_required')
    numeric=configure_numeric_profile(torch)
    allowed={'sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'}
    require(type(samples) is list and bool(samples) and len(samples)<=542 and len({s.get('sample_id') for s in samples})==len(samples),'unique_inference_samples_required')
    for s in samples:
        require(type(s) is dict and set(s)==allowed and all(sha(s[k]) for k in ('sample_id','image_sha256','decoded_pixel_sha256')),'label_free_inference_inputs_required')
        fixed_tiles(s['width'],s['height'])
    result={};model.eval()
    with torch.inference_mode():
        for sample in samples:
            image=read_photo(Image,sample,monitor);rows=[]
            try:
                for index,tile in enumerate(fixed_tiles(sample['width'],sample['height'])):
                    monitor();tensor=tile_tensor(torch,Image,image,tile,flip=False,device=device);output=model([tensor]);monitor()
                    require(type(output) is list and len(output)==1,'one_FCOS_image_result_required')
                    boxes=output[0]['boxes'].float().cpu().tolist();scores=output[0]['scores'].float().cpu().tolist();labels=output[0]['labels'].cpu().tolist()
                    require(len(boxes)==len(scores)==len(labels) and len(boxes)<=100,'bounded_native_tile_results_required')
                    for query,(box,score,label) in enumerate(zip(boxes,scores,labels)):
                        require(finite(score) and 0<=score<=1 and type(label) is int and label==0,'generic_raw_score_required')
                        restored=restore_box(box,tile,sample['width'],sample['height'])
                        if score>=.005 and restored:rows.append({'bbox':restored,'score':float(score),'source_class':0,'tile_index':index,'query_index':query})
                    del tensor,output
            finally:image.close()
            detections=global_nms(rows)
            result[sample['sample_id']]={'raw_detections':rows,'detections':detections,'tile_count':63,'image_sha256':sample['image_sha256'],
                'image_score':detections[0]['score'] if detections else 0.}
    return {'schema_version':1,'purpose':'DINOv3_native512_fixed63_raw_detections_v1','candidate_id':model._dinov3_candidate_id,
        'model_bundle_sha256':model_bundle_sha256,'proposal_recipe_sha256':RECIPE_SHA,'samples':result,'score_floor':.005,'global_nms_iou':.5,'global_top_k':100,
        'coordinate_system':'normalized_original_xyxy','scores_are_calibrated_probabilities':False,'confidence':None,'execution_qualified':False,'numeric_profile':numeric}

def head_state(model):
    state={k:v.detach().cpu() for k,v in model.state_dict().items() if not k.startswith('backbone.encoder.')}
    require(bool(state) and all(str(v.dtype)=='torch.float32' for v in state.values()),'FP32_head_only_state_required');return state

def state_fingerprint(state):
    h=hashlib.sha256();total=0
    for name,tensor in sorted(state.items()):
        require(type(name) is str and tensor.device.type=='cpu' and str(tensor.dtype)=='torch.float32','typed_head_tensor_required')
        header=canonical({'name':name,'shape':list(tensor.shape),'dtype':str(tensor.dtype)});h.update(str(len(header)).encode()+b':'+header)
        view=memoryview(tensor.detach().contiguous().numpy()).cast('B');total+=len(view);h.update(str(len(view)).encode()+b':')
        for i in range(0,len(view),1024**2):h.update(view[i:i+1024**2])
    return {'sha256':h.hexdigest(),'tensor_count':len(state),'tensor_bytes':total,'algorithm':'sorted_named_FP32_head_tensor_bytes_v1'}

@contextmanager
def _checkpoint_reader(path,expected_sha256):
    path=Path(path).absolute()
    for node in (path,*path.parents):
        st=node.lstat();require(not stat.S_ISLNK(st.st_mode) and not getattr(st,'st_file_attributes',0)&0x400,'head_alias_forbidden')
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    before=path.stat();require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=256*1024**2,'bounded_FP32_head_required')
    with path.open('rb') as stream:
        require(key(os.fstat(stream.fileno()))==key(before),'head_FD_changed');h=hashlib.sha256()
        for block in iter(lambda:stream.read(1024**2),b''):h.update(block)
        require(h.hexdigest()==expected_sha256,'head_bytes_changed');stream.seek(0)
        try:yield stream
        finally:require(key(os.fstat(stream.fileno()))==key(before)==key(path.stat()),'head_changed_after_load')

def load_head(torch,model,path,*,backbone_sha256,expected_sha256):
    require(sha(backbone_sha256) and sha(expected_sha256),'backbone_and_head_byte_pins_required')
    torch.serialization.clear_safe_globals();require(torch.serialization.get_safe_globals()==[],'empty_safe_globals_required')
    with _checkpoint_reader(path,expected_sha256) as stream:value=torch.load(stream,map_location='cpu',weights_only=True)
    require(type(value) is dict and set(value)=={'schema_version','purpose','candidate_id','proposal_recipe_sha256','backbone_sha256','head','head_fingerprint','training_evidence'}
        and value['schema_version']==1 and type(value['schema_version']) is int and value['purpose']=='DINOv3_frozen_backbone_trained_head_v1'
        and value['candidate_id']==model._dinov3_candidate_id and value['proposal_recipe_sha256']==RECIPE_SHA and value['backbone_sha256']==backbone_sha256,'head_bundle_binding_changed')
    actual=head_state(model);saved=value['head'];require(type(saved) is dict and set(saved)==set(actual),'head_keys_changed')
    for k in actual:require(tuple(saved[k].shape)==tuple(actual[k].shape) and saved[k].dtype==actual[k].dtype,'head_dtype_or_shape_coercion_forbidden')
    require(state_fingerprint(saved)==value['head_fingerprint'],'head_tensor_fingerprint_changed')
    current=model.state_dict();current.update(saved);model.load_state_dict(current,strict=True)
    require(state_fingerprint(head_state(model))==value['head_fingerprint'],'head_reload_changed')
    return value

def save_head(torch,model,path,*,backbone_sha256,training_evidence):
    require(sha(backbone_sha256) and training_evidence.get('fit_complete') is True,'actual_completed_fit_and_backbone_required')
    path=Path(path).absolute();require(path.resolve().is_relative_to(Path.cwd().resolve()) and path.suffix=='.pth' and not path.exists() and path.parent.is_dir()
        and '..' not in path.parts,'fresh_owned_head_output_required')
    state=head_state(model);fp=state_fingerprint(state)
    value={'schema_version':1,'purpose':'DINOv3_frozen_backbone_trained_head_v1','candidate_id':model._dinov3_candidate_id,
        'proposal_recipe_sha256':RECIPE_SHA,'backbone_sha256':backbone_sha256,'head':state,'head_fingerprint':fp,'training_evidence':training_evidence}
    temp=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    try:
        with temp.open('xb') as stream:torch.save(value,stream);stream.flush();os.fsync(stream.fileno())
        pin=hashlib.sha256(temp.read_bytes()).hexdigest();load_head(torch,model,temp,backbone_sha256=backbone_sha256,expected_sha256=pin)
        require(not path.exists(),'existing_head_preserved');os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()
    return {'path':str(path),'sha256':pin,'head_fingerprint':fp,'weights_only_CPU_reload_verified':True,
        'backbone_sha256':backbone_sha256,'proposal_recipe_sha256':RECIPE_SHA,'training_resume_authorized':False,'execution_qualified':False}

def validate_raw(raw,samples,*,expected_bundle_sha256,candidate_id):
    candidate_spec(candidate_id);require(sha(expected_bundle_sha256),'bundle_pin_required')
    fields={'schema_version','purpose','candidate_id','model_bundle_sha256','proposal_recipe_sha256','samples','score_floor','global_nms_iou',
        'global_top_k','coordinate_system','scores_are_calibrated_probabilities','confidence','execution_qualified','numeric_profile'}
    require(type(raw) is dict and set(raw)==fields and type(raw['schema_version']) is int and raw['schema_version']==1
        and raw['purpose']=='DINOv3_native512_fixed63_raw_detections_v1' and raw['candidate_id']==candidate_id
        and raw['model_bundle_sha256']==expected_bundle_sha256 and raw['proposal_recipe_sha256']==RECIPE_SHA
        and raw['score_floor']==.005 and raw['global_nms_iou']==.5 and type(raw['global_top_k']) is int and raw['global_top_k']==100
        and raw['coordinate_system']=='normalized_original_xyxy' and raw['scores_are_calibrated_probabilities'] is False
        and raw['confidence'] is None and raw['execution_qualified'] is False
        and raw['numeric_profile']=={'backbone':'bfloat16_frozen_no_grad','head':'float32','TF32':False,'float32_matmul_precision':'highest','autocast':False},'raw_prediction_binding_changed')
    expected={s['sample_id']:s for s in samples};require(len(expected)==len(samples) and type(raw['samples']) is dict and set(raw['samples'])==set(expected),'exact_once_prediction_coverage_required')
    for identity,s in expected.items():
        v=raw['samples'][identity];require(type(v) is dict and set(v)=={'raw_detections','detections','tile_count','image_sha256','image_score'}
            and type(v['tile_count']) is int and v['tile_count']==63 and v['image_sha256']==s['image_sha256'],'native_prediction_image_changed')
        selected=global_nms(v['raw_detections']);score=selected[0]['score'] if selected else 0.
        require(v['detections']==selected and finite(v['image_score']) and v['image_score']==score,'global_policy_or_image_score_changed')
    return raw

def project_predictions(raw,samples,policy,*,expected_bundle_sha256,candidate_id,common_top5=False):
    from .evaluation import EvaluationPrediction,NormalizedBox
    validate_raw(raw,samples,expected_bundle_sha256=expected_bundle_sha256,candidate_id=candidate_id)
    require(type(common_top5) is bool and type(policy) is dict and policy.get('purpose')=='DINOv3_TRAIN_OOF_image_cutoff_v1'
        and policy.get('proposal_recipe_sha256')==RECIPE_SHA and finite(policy.get('image_threshold')) and 0<=policy['image_threshold']<=1
        and policy.get('region_threshold')==.1 and policy.get('scores_are_calibrated_probabilities') is False,'TRAIN_only_decision_policy_required')
    result={}
    for identity,v in raw['samples'].items():
        positive=bool(v['detections'] and v['image_score']>=policy['image_threshold'])
        selected=[r for r in v['detections'] if r['score']>=.1] if positive else []
        if common_top5:selected=selected[:5]
        result[identity]=EvaluationPrediction(image_defective=positive,boxes=tuple(NormalizedBox(x=r['bbox'][0],y=r['bbox'][1],
            width=r['bbox'][2]-r['bbox'][0],height=r['bbox'][3]-r['bbox'][1]) for r in selected))
    return result

def select_oof_policy(samples,folds,results_by_fold,bundles_by_fold,*,candidate_id):
    """Trusted CPU parent only: exactly held-out TRAIN predictions, no DEV."""
    from types import SimpleNamespace
    from .evaluation import match_boxes,NormalizedBox
    validate_training_samples(samples);candidate_spec(candidate_id)
    require(len(samples)==542 and sum(s['is_defect'] for s in samples)==43 and sum(len(s['boxes']) for s in samples)==56
        and set(folds)=={s['sample_id'] for s in samples} and set(results_by_fold)==set(bundles_by_fold)=={0,1,2},'full_image_heldout_TRAIN_required')
    collected={};pins={}
    for fold in range(3):
        rows=[s for s in samples if folds[s['sample_id']]==fold]
        raw=validate_raw(results_by_fold[fold],rows,expected_bundle_sha256=bundles_by_fold[fold],candidate_id=candidate_id)
        collected.update(raw['samples']);pins[str(fold)]=digest(raw)
    require(len(collected)==542,'all_TRAIN_OOF_predictions_required')
    normals=sorted(collected[s['sample_id']]['image_score'] for s in samples if not s['is_defect']);require(len(normals)==499,'normal499_OOF_required')
    candidates=[]
    for q in (.98,.99,.995):
        threshold=normals[math.ceil(len(normals)*q)-1];tp=fp=matched=0
        for s in samples:
            v=collected[s['sample_id']];positive=bool(v['detections'] and v['image_score']>=threshold)
            if positive and s['is_defect']:tp+=1
            if positive and not s['is_defect']:fp+=1
            selected=[r for r in v['detections'] if r['score']>=.1] if positive else []
            predictions=tuple(NormalizedBox(x=r['bbox'][0],y=r['bbox'][1],width=r['bbox'][2]-r['bbox'][0],height=r['bbox'][3]-r['bbox'][1]) for r in selected)
            targets=tuple(SimpleNamespace(box=NormalizedBox(x=b['xyxy'][0]/2448,y=b['xyxy'][1]/2048,
                width=(b['xyxy'][2]-b['xyxy'][0])/2448,height=(b['xyxy'][3]-b['xyxy'][1])/2048)) for b in s['boxes'])
            matched+=len(match_boxes(predictions,targets,.5))
        candidates.append({'quantile':q,'image_threshold':threshold,'TP':tp,'FN':43-tp,'FP':fp,'TN':499-fp,'matched_boxes':matched,
            'GT':56,'eligible':fp*100<=499*2})
    eligible=[r for r in candidates if r['eligible']]
    selected=(sorted(eligible,key=lambda r:(-r['TP'],-r['matched_boxes'],r['FP'],-r['image_threshold']))[0] if eligible
        else sorted(candidates,key=lambda r:(r['FP'],-r['TP'],-r['image_threshold']))[0])
    return {'purpose':'DINOv3_TRAIN_OOF_image_cutoff_v1','proposal_recipe_sha256':RECIPE_SHA,'image_threshold':selected['image_threshold'],
        'region_threshold':.1,'selection':'eligible_recall_location_FP_cutoff' if eligible else 'diagnostic_only_no_eligible_cutoff',
        'quantile_rule':'nearest_rank','candidates':candidates,'selected_counts':selected,'folds_sha256':digest(folds),'OOF_predictions_sha256':pins,
        'normal_support':499,'positive_support':43,'independent_CAL':False,'DEV_used':False,'scores_are_calibrated_probabilities':False,'confidence':None}

def score_complete_views(dataset,raw,policy,*,expected_bundle_sha256,candidate_id):
    """Pure exposed-DEV arithmetic; caller must first verify owned execution.

    Uses the SAME shared matcher/cohort functions called by frozen c1. No Linux
    D-FINE execution receipt or its implementation identity is fabricated.
    """
    from .comparison import evaluate_development_predictions,evaluate_common_clean_subset
    from .qualification import ExpectedCohort,check_development_targets
    require(dataset.manifest_sha256==DATASET_SHA,'fixed_DEV_contract_required')
    rows=[v.model_dump() for v in dataset.model_inputs('DEV')]
    # model_inputs carries image_ref, which is a parent descriptor, not worker data.
    rows=[{k:v for k,v in r.items() if k!='image_ref'} for r in rows]
    require(len(rows)==175 and set(raw['samples'])=={s['sample_id'] for s in rows},'full175_before_clean_required')
    native=project_predictions(raw,rows,policy,expected_bundle_sha256=expected_bundle_sha256,candidate_id=candidate_id)
    common=project_predictions(raw,rows,policy,expected_bundle_sha256=expected_bundle_sha256,candidate_id=candidate_id,common_top5=True)
    project=Path(__file__).resolve().parents[1];cohort=project/'configs/comparison/common-clean-dev.json'
    cohort_sha='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
    require(hashlib.sha256(cohort.read_bytes()).hexdigest()==cohort_sha,'fixed_clean157_changed')
    pin={'path':str(cohort),'sha256':cohort_sha,'bytes':cohort.stat().st_size}
    views={'full175_native':evaluate_development_predictions(dataset,native),'full175_common5':evaluate_development_predictions(dataset,common),
        'clean157_native':evaluate_common_clean_subset(dataset,native,pin),'clean157_common5':evaluate_common_clean_subset(dataset,common,pin)}
    targets={k:check_development_targets(v,ExpectedCohort(samples=175,positive=53,negative=122,ground_truth_instances=93)
        if k.startswith('full175') else ExpectedCohort(samples=157,positive=35,negative=122,ground_truth_instances=59)) for k,v in views.items()}
    require(all(v['complete'] for v in views.values()),'complete_all_four_views_required')
    return {'comparison_views':views,'development_targets':targets,'model_bundle_sha256':expected_bundle_sha256,'policy_sha256':digest(policy),
        'raw_predictions_sha256':digest(raw),'role':'exposed_development','clean_only_after_full175':True,'confidence':None,
        'factory_qualified':False,'execution_qualification_supplied_by_protected_parent':False}

def tiny_fixture_fit(samples,output_dir,config):
    """Opt-in isolated CPU fixture adapter; never called by production fit.

    Stage this SAME source with ``fit=tiny_fixture_fit`` in the existing reviewed
    WSL fit interface. Requires a separately registered CPU TV/transformers tree.
    No pretrained weights, real TRAIN/DEV images, CUDA or accuracy claim.
    """
    require(config=={'purpose':'reviewed_DINO_FPN_FCOS_tiny_CPU_fixture_v1'},'explicit_tiny_fixture_required')
    import torch,torchvision,transformers
    require(transformers.__version__=='4.56.0','pinned_transformers_required')
    torch.set_num_threads(2);torch.manual_seed(SEED)
    cfg=transformers.DINOv3ViTConfig(hidden_size=32,intermediate_size=64,num_hidden_layers=4,num_attention_heads=4,
        image_size=64,patch_size=16,num_register_tokens=2)
    encoder=transformers.DINOv3ViTModel(cfg)
    model=_build_model(torch,torchvision,encoder,{'width':32,'layers':(0,1,2,3),'model_id':'untrained_tiny_fixture','revision':'fixture'},
        input_side=64,device='cpu',seed=SEED)
    model._dinov3_candidate_id='fixture_only_not_L_or_7B';initial=state_fingerprint(head_state(model))
    params=[p for p in model.parameters() if p.requires_grad];optimizer=torch.optim.AdamW(params,lr=.0003,weight_decay=.01)
    observations=[];image=torch.linspace(0.,1.,3*64*64,dtype=torch.float32).reshape(3,64,64)
    model.train()
    for positive in (True,False):
        target={'boxes':torch.tensor([[16.,16.,48.,48.]] if positive else [],dtype=torch.float32).reshape(-1,4),
            'labels':torch.zeros((1 if positive else 0,),dtype=torch.int64)}
        optimizer.zero_grad(set_to_none=True);losses=model([image],[target]);total=sum(losses.values())
        require(set(losses)=={'classification','bbox_regression','bbox_ctrness'} and bool(torch.isfinite(total))
            and all(v.dtype==torch.float32 for v in losses.values()),'tiny_finite_actual_loss_required')
        total.backward();require(all(p.grad is None or bool(torch.isfinite(p.grad).all()) for p in params),'tiny_finite_actual_gradients_required')
        norm=torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step()
        observations.append({'positive_fixture_target':positive,'losses':{k:float(v.detach()) for k,v in losses.items()},'gradient_norm_before_clip':float(norm)})
    after=state_fingerprint(head_state(model));require(after!=initial,'tiny_actual_head_update_required')
    # Actual generated tiny backbone bytes, never a pretrained model-file pin.
    h=hashlib.sha256()
    for name,t in sorted(encoder.state_dict().items()):
        h.update(canonical({'name':name,'shape':list(t.shape),'dtype':str(t.dtype)}));h.update(t.detach().contiguous().view(torch.uint8).numpy().tobytes())
    backbone_pin=h.hexdigest();model.eval()
    with torch.inference_mode():before=model([image])
    evidence={'fit_complete':True,'purpose':'tiny_CPU_fixture_only_not_candidate_TRAIN','optimizer_steps':2,'positive_fixture_steps':1,
        'real_TRAIN_or_DEV_images':0,'pretrained_weights_used':False,'candidate_capability_or_accuracy_qualified':False}
    path=Path(output_dir)/'tiny-head.pth';artifact=save_head(torch,model,path,backbone_sha256=backbone_pin,training_evidence=evidence)
    with torch.inference_mode():reloaded=model([image])
    require(all(torch.equal(before[0][k],reloaded[0][k]) for k in ('boxes','scores','labels')),'tiny_reload_prediction_changed')
    require(not torch.cuda.is_initialized(),'tiny_CPU_CUDA_context_forbidden')
    metrics={'schema_version':1,'purpose':'DINO_FPN_FCOS_actual_isolated_CPU_fixture_only_v1','optimizer_steps':2,
        'head_before':initial,'head_after':after,'actual_losses':observations,'saved_and_weights_only_reloaded':True,
        'reload_predictions_identical':True,'head_artifact':artifact,'frozen_backbone_parameters':sum(p.numel() for p in encoder.parameters()),
        'trainable_head_parameters':sum(p.numel() for p in params),'backbone_gradients_absent':all(p.grad is None for p in encoder.parameters()),
        'CPU_only':True,'CUDA_initialized':False,'pretrained_downloaded':False,'real_TRAIN_or_DEV_used':False,
        'L_7B_runtime_memory_or_accuracy_qualified':False,'OS_cleanup_qualified_by_this_function':False}
    metrics_path=Path(output_dir)/'tiny-metrics.json';metrics_path.write_bytes(canonical(metrics))
    return {'checkpoint':path.name,'fit_metrics':metrics_path.name}
