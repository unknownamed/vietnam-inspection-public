"""DINO-L adapter for the existing immutable-generation checkpoint transport.

No package/model/process execution occurs on import. The original A5 transport
source remains unchanged; a private namespace changes only cursor counting and
precision declarations. Its atomic pointer, raw reader, immutable files and
pruning safeguards are reused, with DINO/run/phase/source binding in every commit.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib,json,math,os,re,stat,sys
from pathlib import Path
from types import ModuleType,SimpleNamespace

PROTOCOL_SOURCE_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
HEAD_SHA='8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62'
TYPED_SHA='dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de'
CANDIDATE='dinov3-l-lvd-same-boxhead-control-v1'
BACKBONE_SHA='dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179'
RECIPE_SHA='67ba014f034ce170c8ccf755456a6b6ada936832141dc54879e9d6d251d504e4'
PAYLOAD_PURPOSE='DINOv3_L_bound_supervised_TRAIN_resume_v1'
MAX_PAYLOAD_BYTES=256*1024**2
STATE_FIELDS={'schema_version','purpose','candidate_id','proposal_recipe_sha256','backbone_sha256','schedule_sha256','held_out_fold',
    'next_cursor','head','optimizer','python_rng','torch_rng','cuda_rng','evidence','positive_images','gradients_pending','state_fingerprint'}

def require(ok,code):
    if ok is not True:raise ValueError('DINO_L_state_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def sha(v):return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None
def pinned_source(path,pin,limit=512*1024):
    p=Path(path);before=p.lstat();require(stat.S_ISREG(before.st_mode) and not p.is_symlink() and before.st_nlink==1
        and not getattr(before,'st_file_attributes',0)&0x400 and 0<before.st_size<=limit,'bounded_source_required')
    with p.open('rb') as f:raw=f.read(limit+1);after=os.fstat(f.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    require(key(before)==key(after)==key(p.lstat()) and len(raw)==before.st_size and hashlib.sha256(raw).hexdigest()==pin,'source_changed')
    return raw

def transport_namespace(path,phase_plan,contract,*,stage=lambda name:None):
    raw=pinned_source(path,PROTOCOL_SOURCE_SHA);name='_reviewed_DINO_L_phase_transport_'+phase_plan['phase']
    m=ModuleType(name);m.__file__=str(Path(path).absolute());m.__package__='mnc_harness.adapters';sys.modules[name]=m
    exec(compile(raw,m.__file__,'exec'),m.__dict__)
    # No model/optimizer/data function is changed or called. Only this private
    # transport instance sees DINO accumulation/cursor and precision metadata.
    def counts(cursor,updates,exposures):
        require(type(cursor) is dict and set(cursor)=={'epoch','index'},'transport_cursor_shape_required')
        value=contract.validate_progress({'candidate_id':CANDIDATE,'optimizer_steps':updates,
            'next_cursor':{'epoch':cursor['epoch'],'visit_index':cursor['index']},'gradients_pending':False,'tile_forwards':exposures},phase_plan)
        require(value['tile_forwards']==exposures,'transport_committed_exposure_changed')
    def precision(settings_amp='fp16'):
        return {'precision_policy':'frozen_BF16_backbone_FP32_FCOS_head_no_autocast_v1','runtime_precision_override':True,
            'settings_amp_declaration':'not_used','settings_amp_controls_runtime':False,'scaler_enabled':False,
            'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.}
    m._checkpoint_counts=counts;m._precision_evidence=precision;m._checkpoint_stage=stage;m._CHECKPOINT_LIMIT=MAX_PAYLOAD_BYTES
    return m

def make_binding(registration,phase_plan,*,worker_sha256,guard_sha256,state_source_sha256,contract_source_sha256):
    require(all(sha(v) for v in (worker_sha256,guard_sha256,state_source_sha256,contract_source_sha256)),'source_pins_required')
    return {'purpose':PAYLOAD_PURPOSE,'candidate_id':CANDIDATE,'run_id':registration['run_id'],
        'registration_sha256':registration['registration_sha256'],'phase':phase_plan['phase'],'schedule_sha256':phase_plan['schedule_sha256'],
        'backbone_sha256':BACKBONE_SHA,'recipe_sha256':RECIPE_SHA,'head_source_sha256':HEAD_SHA,
        'transport_source_sha256':PROTOCOL_SOURCE_SHA,'state_source_sha256':state_source_sha256,
        'contract_source_sha256':contract_source_sha256,'worker_source_sha256':worker_sha256,'guard_source_sha256':guard_sha256}

def validate_state(value,phase_plan,contract,torch,typed,*,monitor=lambda:None):
    require(hashlib.sha256(Path(typed.__file__).read_bytes()).hexdigest()==TYPED_SHA,'typed_fingerprint_utility_changed')
    require(type(value) is dict and set(value)==STATE_FIELDS and type(value['schema_version']) is int and value['schema_version']==1
        and value['purpose']=='DINOv3_supervised_head_training_resume_v1' and value['candidate_id']==CANDIDATE
        and value['proposal_recipe_sha256']==RECIPE_SHA and value['backbone_sha256']==BACKBONE_SHA
        and value['schedule_sha256']==phase_plan['schedule_sha256'] and value['held_out_fold']==phase_plan['held_out_fold']
        and value['gradients_pending'] is False,'exact_head_resume_binding_required')
    e=value['evidence'];require(type(e) is dict and e.get('candidate_id')==CANDIDATE
        and e.get('held_out_fold')==phase_plan['held_out_fold'] and e.get('proposal_recipe_sha256')==RECIPE_SHA
        and e.get('DEV_labels_used') is False and e.get('backbone_optimizer_parameters')==0,
        'actual_TRAIN_only_evidence_required')
    progress=contract.validate_progress({'candidate_id':CANDIDATE,'optimizer_steps':e.get('optimizer_steps'),
        'next_cursor':value['next_cursor'],'gradients_pending':False,'evidence':e},phase_plan)
    preserved={k:v for k,v in value.items() if k!='state_fingerprint'}
    require(typed.fingerprint_state(preserved,torch,SimpleNamespace(sample=monitor))==value['state_fingerprint'],'exact_all_saved_state_tensor_bytes_required')
    require(type(value['head']) is dict and bool(value['head']) and all(type(k) is str and not k.startswith('backbone.encoder.') for k in value['head']),
        'head_only_payload_required')
    for tensor in value['head'].values():
        monitor();require(isinstance(tensor,torch.Tensor) and tensor.device.type=='cpu' and tensor.dtype==torch.float32
            and bool(torch.isfinite(tensor).all()),'finite_CPU_FP32_head_required')
    require(type(value['cuda_rng']) is list and len(value['cuda_rng'])==1
        and isinstance(value['torch_rng'],torch.Tensor) and value['torch_rng'].device.type=='cpu'
        and value['torch_rng'].dtype==torch.uint8 and all(isinstance(t,torch.Tensor) and t.device.type=='cpu' and t.dtype==torch.uint8 for t in value['cuda_rng']),
        'exact_one_GPU_RNG_payload_required')
    if progress['complete']:
        require(value['positive_images']==phase_plan['selected_positive_ids'] and e.get('epochs_completed')==12
            and e.get('positive_nonzero_regression_backward_microbatches',0)>0,'complete_phase_positive_supervision_required')
    return progress

class PhaseStore:
    def __init__(self,folder,protocol,binding,settings_sha256,phase_plan,contract,torch,typed,head,*,monitor=lambda:None):
        require(sha(settings_sha256) and hashlib.sha256(Path(head.__file__).read_bytes()).hexdigest()==HEAD_SHA,'fixed_head_and_settings_required')
        self.folder=Path(folder);self.p=protocol;self.binding=binding;self.settings_sha256=settings_sha256
        self.plan,self.contract,self.torch,self.typed,self.head=phase_plan,contract,torch,typed,head;self.monitor=monitor
    def selected(self,*,expected_pointer_sha256):
        require(sha(expected_pointer_sha256),'explicit_previous_pointer_pin_required')
        return self.p.resolve_training_checkpoint(self.folder/'latest.checkpoint.json',expected_binding=self.binding,
            expected_settings_sha256=self.settings_sha256,expected_pointer_sha256=expected_pointer_sha256,verify_payload=True)
    def read(self,selected):
        require(selected['receipt']['binding']==self.binding and selected['bytes']<=MAX_PAYLOAD_BYTES,'selected_phase_binding_required')
        torch=self.torch;torch.serialization.clear_safe_globals();require(torch.serialization.get_safe_globals()==[],'empty_safe_globals_required')
        # The original head reader retains an exact no-follow FD and hashes the
        # selected bytes again before weights_only=True deserialization.
        with self.head._checkpoint_reader(selected['path'],selected['sha256']) as stream:
            payload=torch.load(stream,map_location='cpu',weights_only=True)
        require(type(payload) is dict and set(payload)=={'schema_version','purpose','binding','state'}
            and type(payload['schema_version']) is int and payload['schema_version']==1
            and payload['purpose']==PAYLOAD_PURPOSE and payload['binding']==self.binding,'bound_phase_payload_required')
        progress=validate_state(payload['state'],self.plan,self.contract,torch,self.typed,monitor=self.monitor)
        require(selected['receipt']['updates']==progress['optimizer_steps'] and selected['receipt']['committed_exposures']==progress['tile_forwards']
            and selected['receipt']['cursor']==progress['next_cursor'],'selected_transport_state_progress_changed')
        return payload['state'],progress
    def publish(self,meta,capture):
        require(callable(capture),'lazy_durable_capture_required');state=capture()
        progress=validate_state(state,self.plan,self.contract,self.torch,self.typed,monitor=self.monitor)
        require(self.contract.validate_progress(meta,self.plan)==progress,'captured_boundary_metadata_changed')
        payload={'schema_version':1,'purpose':PAYLOAD_PURPOSE,'binding':self.binding,'state':state}
        selected=self.p.publish_training_checkpoint(self.folder,lambda stream:self.torch.save(payload,stream),binding=self.binding,
            settings_sha256=self.settings_sha256,cursor=progress['next_cursor'],updates=progress['optimizer_steps'],exposures=progress['tile_forwards'])
        loaded,restored=self.read(selected)
        require(restored==progress and loaded['state_fingerprint']==state['state_fingerprint'],'saved_reloaded_all_state_changed')
        pruning=self.p.prune_training_checkpoints(self.folder,binding=self.binding,settings_sha256=self.settings_sha256)
        return {'selected':selected,'progress':progress,'saved_reloaded_all_state_equal':True,'pruning':pruning}

def finalize_completed_state(state,model,phase_plan,contract,torch,typed,head,*,monitor=lambda:None):
    """Finish a committed epoch12 head without calling fit_phase or optimizer."""
    progress=validate_state(state,phase_plan,contract,torch,typed,monitor=monitor)
    require(progress['complete'] is True and model._dinov3_candidate_id==CANDIDATE and model._dinov3_backbone_sha256==BACKBONE_SHA,
        'completed_same_model_phase_required')
    head._load_head_state(model,state['head'])
    require(head.state_fingerprint(head.head_state(model))==head.state_fingerprint(state['head']),'complete_head_reload_changed')
    evidence=deepcopy(state['evidence']);evidence.update(positive_images_used=len(state['positive_images']),
        positive_image_set_sha256=head.digest(state['positive_images']),fit_complete=True,
        source_and_live_gradient_counter_basis='observed_forward_backward_and_optimizer_calls_not_attribution_of_each_gradient',
        completed_checkpoint_finalized_without_optimizer_steps_or_cursor_rewind=True)
    return evidence
