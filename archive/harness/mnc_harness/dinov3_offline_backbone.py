"""Reviewed offline L backbone loader; no network, execution, or device admission.

The fixed parent owns the runtime/source/asset pins and the process. Parameters
are allocated once in BF16 and populated one tensor at a time from the official
FP32 safetensors file. This entry point does not authorize the 7B candidate.
"""
from __future__ import annotations
import hashlib,json,os,stat,time
from contextlib import contextmanager
from pathlib import Path

REVISION='ea8dc2863c51be0a264bab82070e3e8836b02d51'
MODEL_ID='facebook/dinov3-vitl16-pretrain-lvd1689m'
FILES={'config.json':(745,'135ecd23e34a70b6fbed8b083fdecb319b7e3a54e3d849258bbe4ddcf1783bb5'),
    'preprocessor_config.json':(585,'960c41d1f3a7778b936365769a2d90550b318a6c0a53a0296957adacfe5e0dd7'),
    'model.safetensors':(1212559808,'dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179')}
RATE=16*1024**2

def require(ok,code):
    if ok is not True:raise ValueError('dinov3_offline_'+code)

def key(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def hash_retained(stream,path,before,*,expected_bytes,expected_sha256,monitor,clock=time.monotonic,sleep=time.sleep):
    stream.seek(0);h=hashlib.sha256();done=0;started=clock()
    for block in iter(lambda:stream.read(256*1024),b''):
        monitor();require(key(os.fstat(stream.fileno()))==key(before)==key(path.lstat()),'retained_asset_changed')
        h.update(block);done+=len(block);require(done<=expected_bytes,'extra_asset_bytes')
        delay=done/RATE-(clock()-started)
        if delay>0:sleep(delay)
    require(done==expected_bytes and h.hexdigest()==expected_sha256
        and key(os.fstat(stream.fileno()))==key(before)==key(path.lstat()),'retained_asset_full_SHA_changed')
    return {'path':str(path),'bytes':done,'sha256':h.hexdigest(),'stat_key':list(key(before))}

@contextmanager
def retain_assets(root,monitor):
    root=Path(root);streams={};stats={};rows={}
    try:
        for name,(size,pin) in FILES.items():
            path=root/name
            for p in (path,*path.parents):require(not stat.S_ISLNK(p.lstat().st_mode),'alias_forbidden')
            before=path.lstat();require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==size
                and before.st_uid==1015 and stat.S_IMODE(before.st_mode)==0o600,'fixed_private_asset_required')
            stream=os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb');streams[name]=stream;stats[name]=before
            rows[name]=hash_retained(stream,path,before,expected_bytes=size,expected_sha256=pin,monitor=monitor)
        lease={'root':root,'streams':streams,'stats':stats,'before':rows}
        yield lease
    finally:
        for stream in streams.values():stream.close()

def verify_retained_after(lease,monitor):
    rows={}
    for name,(size,pin) in FILES.items():
        rows[name]=hash_retained(lease['streams'][name],lease['root']/name,lease['stats'][name],
            expected_bytes=size,expected_sha256=pin,monitor=monitor)
    require(rows==lease['before'],'same_asset_FD_identity_before_after_required')
    return {'purpose':'retained_DINO_L_assets_before_after_full_SHA_v1','before':lease['before'],'after':rows,
        'same_open_FDs_retained':True,'rate_limit_bytes_per_second':RATE,'model_asset_modified':False}

def checked_file(path,name,monitor):
    path=Path(path);size,pin=FILES[name]
    for p in (path,*path.parents):
        st=p.lstat();require(not stat.S_ISLNK(st.st_mode),'alias_forbidden')
    before=path.lstat();require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==size,'fixed_asset_size_required')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        require(key(os.fstat(stream.fileno()))==key(before),'asset_FD_changed');h=hashlib.sha256()
        for block in iter(lambda:stream.read(1024**2),b''):monitor();h.update(block)
        require(key(os.fstat(stream.fileno()))==key(before)==key(path.lstat()) and h.hexdigest()==pin,'asset_bytes_changed')
    return before

def validate_config(value):
    require(type(value) is dict and value.get('architectures')==['DINOv3ViTModel']
        and value.get('model_type')=='dinov3_vit' and value.get('hidden_size')==1024
        and value.get('num_hidden_layers')==24 and value.get('num_attention_heads')==16
        and value.get('intermediate_size')==4096 and value.get('patch_size')==16
        and value.get('num_register_tokens')==4 and value.get('use_gated_mlp') is False
        and value.get('torch_dtype')=='float32' and value.get('auto_map') is None,'official_L_config_required')
    return value

def load_L(torch,transformers,safetensors,asset_dir,*,lease,monitor=lambda:None):
    require(torch.__version__=='2.9.1+cu128' and transformers.__version__=='4.56.0'
        and safetensors.__version__=='0.8.0','pinned_runtime_required')
    root=Path(asset_dir);require(lease['root']==root and set(lease['streams'])==set(FILES),'retained_asset_lease_required')
    stats=lease['stats']
    for name in FILES:require(key((root/name).lstat())==key(stats[name])==key(os.fstat(lease['streams'][name].fileno())),'retained_asset_identity_changed')
    values=validate_config(json.loads((root/'config.json').read_bytes()))
    cfg=transformers.DINOv3ViTConfig.from_dict(values)
    # Use the pinned Torch SDPA implementation; no optional attention package
    # is loaded. Its actual capability and memory remain pilot measurements.
    cfg._attn_implementation='sdpa'
    with torch.device('meta'):encoder=transformers.DINOv3ViTModel(cfg)
    require(type(encoder).__module__=='transformers.models.dinov3_vit.modeling_dinov3_vit'
        and type(encoder).__name__=='DINOv3ViTModel'
        and all(p.is_meta for p in encoder.parameters()),'reviewed_meta_model_required')
    encoder.to(dtype=torch.bfloat16);encoder.to_empty(device='cpu')
    # to_empty deliberately leaves nonpersistent buffers uninitialized. This
    # official model has exactly one; reconstruct its published formula in FP32
    # before applying the same BF16 conversion as encoder.to(BF16).
    buffers=dict(encoder.named_buffers())
    require(set(buffers)=={'rope_embeddings.inv_freq'},'nonpersistent_buffer_inventory_changed')
    inv=1/cfg.rope_theta**torch.arange(0,1,4/(cfg.hidden_size//cfg.num_attention_heads),dtype=torch.float32)
    encoder.rope_embeddings.inv_freq=inv.to(dtype=torch.bfloat16)
    state=encoder.state_dict();converted=0;maximum=0;payload=root/'model.safetensors'
    with safetensors.safe_open(str(payload),framework='pt',device='cpu') as source:
        require(set(source.keys())==set(state),'complete_parameter_inventory_required')
        with torch.no_grad():
            for name in sorted(state):
                monitor();tensor=source.get_tensor(name);size=tensor.numel()*tensor.element_size();maximum=max(maximum,size)
                require(tensor.device.type=='cpu' and tensor.dtype==torch.float32
                    and tuple(tensor.shape)==tuple(state[name].shape) and size<=64*1024**2
                    and state[name].dtype==torch.bfloat16 and bool(torch.isfinite(tensor).all()),'official_finite_FP32_tensor_required')
                state[name].copy_(tensor);require(bool(torch.isfinite(state[name]).all()),'finite_BF16_conversion_required')
                converted+=tensor.numel();del tensor;monitor()
    require(key(payload.lstat())==key(stats['model.safetensors']) and converted==sum(p.numel() for p in encoder.parameters()),'model_asset_or_inventory_changed')
    encoder.requires_grad_(False);encoder.eval()
    return encoder,{'purpose':'official_DINOv3_L_offline_one_tensor_BF16_load_v1','model_id':MODEL_ID,'revision':REVISION,
        'source_weight_sha256':FILES['model.safetensors'][1],'source_weight_bytes':FILES['model.safetensors'][0],
        'source_precision':'float32','loaded_precision':'bfloat16','tensor_count':len(state),'parameter_count':converted,
        'maximum_single_source_tensor_bytes':maximum,'all_source_tensors_finite':True,'nonpersistent_rope_buffer_reconstructed':True,
        'attention_implementation':'sdpa','network_used':False,'trust_remote_code':False,'training_or_accuracy_qualified':False}
