"""Reviewed offline 7B backbone loader; no network, execution, or device admission.

The fixed parent owns the runtime/source/asset pins and the process. Parameters
are allocated once in BF16 and populated one tensor at a time from the official
FP32 safetensors shards. This entry point does not authorize the L candidate.
"""
from __future__ import annotations
import hashlib,json,os,stat,time
from contextlib import contextmanager
from pathlib import Path

REVISION='b80367753773648a6793235ab9c65cdbb029506f'
MODEL_ID='facebook/dinov3-vit7b16-pretrain-lvd1689m'
FILES={'config.json': (746, 'b317786dd342ad8f51ce8246f39754ba648c7d375ad75d7b415507fe58d74ce6'), 'preprocessor_config.json': (585, '960c41d1f3a7778b936365769a2d90550b318a6c0a53a0296957adacfe5e0dd7'), 'model.safetensors.index.json': (48723, 'ae26856def93bcf537202109c60ef76ca22d1f373dc85d2b68aeb6fe940c85fd'), 'model-00001-of-00006.safetensors': (4980241600, '7132627f25459ee8797cb2965d3427706a87119ccfcdfef1bd7977dd7580821f'), 'model-00002-of-00006.safetensors': (4967510232, 'a7b17660c408adf235c318328010ecded0ee24181b97b806c1e45b42efc5ff4b'), 'model-00003-of-00006.safetensors': (4967510568, 'b5937a7a7051239798a6984d07e2d68fb1f8f93d0947c63be9ffe1bbbbe8dab7'), 'model-00004-of-00006.safetensors': (4967543448, '569c817cc4424410c1d49df48e053ba4206eb7a1bd2c53381b7f7dfb32c4d57e'), 'model-00005-of-00006.safetensors': (4967543320, '51ab5686ebe67cb48b738caee366d6a0bd0fb19b3f0d37dc37b8e82bf34c0e66'), 'model-00006-of-00006.safetensors': (2013860920, 'd3f77e2cbd0f9a349eeaf2559213f2495e43e4229a02a33f083f48ab5539ecbb')}
SHARDS=tuple(sorted(n for n in FILES if n.endswith('.safetensors')))
WEIGHT_BYTES=sum(FILES[n][0] for n in SHARDS)
WEIGHT_BUNDLE_SHA256=hashlib.sha256(json.dumps({'model_id':MODEL_ID,'revision':REVISION,'files':FILES},sort_keys=True,separators=(',',':')).encode()).hexdigest()
RATE=16*1024**2

def require(ok,code):
    if ok is not True:raise ValueError('dinov3_7b_offline_'+code)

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
    return {'purpose':'retained_DINO_7B_assets_before_after_full_SHA_v1','before':lease['before'],'after':rows,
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
        and value.get('model_type')=='dinov3_vit' and value.get('hidden_size')==4096
        and value.get('num_hidden_layers')==40 and value.get('num_attention_heads')==32
        and value.get('intermediate_size')==8192 and value.get('patch_size')==16
        and value.get('num_register_tokens')==4 and value.get('use_gated_mlp') is True
        and value.get('torch_dtype')=='float32' and value.get('auto_map') is None,'official_7B_config_required')
    return value


def load_7B(torch,transformers,safetensors,asset_dir,*,lease,monitor=lambda:None):
    require(torch.__version__=='2.9.1+cu128' and transformers.__version__=='4.56.0'
        and safetensors.__version__=='0.8.0','pinned_runtime_required')
    root=Path(asset_dir);require(lease['root']==root and set(lease['streams'])==set(FILES),'retained_asset_lease_required')
    stats=lease['stats']
    for name in FILES:require(key((root/name).lstat())==key(stats[name])==key(os.fstat(lease['streams'][name].fileno())),'retained_asset_identity_changed')
    values=validate_config(json.loads((root/'config.json').read_bytes()))
    index=json.loads((root/'model.safetensors.index.json').read_bytes())
    require(index.get('metadata')=={'total_parameters':6716035072,'total_size':26864140288}
        and type(index.get('weight_map')) is dict and len(index['weight_map'])==687
        and set(index['weight_map'].values())==set(SHARDS),'complete_official_six_shard_index_required')
    cfg=transformers.DINOv3ViTConfig.from_dict(values);cfg._attn_implementation='sdpa'
    with torch.device('meta'):encoder=transformers.DINOv3ViTModel(cfg)
    require(type(encoder).__module__=='transformers.models.dinov3_vit.modeling_dinov3_vit'
        and type(encoder).__name__=='DINOv3ViTModel' and all(p.is_meta for p in encoder.parameters()),'reviewed_meta_model_required')
    # The protected 7B worker has an explicit 24 GiB CPU cgroup, not L's 8 GiB.
    encoder.to(dtype=torch.bfloat16);encoder.to_empty(device='cpu')
    buffers=dict(encoder.named_buffers());require(set(buffers)=={'rope_embeddings.inv_freq'},'nonpersistent_buffer_inventory_changed')
    inv=1/cfg.rope_theta**torch.arange(0,1,4/(cfg.hidden_size//cfg.num_attention_heads),dtype=torch.float32)
    encoder.rope_embeddings.inv_freq=inv.to(dtype=torch.bfloat16)
    state=encoder.state_dict();require(set(state)==set(index['weight_map']),'complete_parameter_inventory_required')
    converted=0;maximum=0;seen=set()
    for shard in SHARDS:
        payload=root/shard;expected={n for n,f in index['weight_map'].items() if f==shard}
        # Only one shard is mapped and one FP32 tensor is materialized at a time.
        # There is never a full FP32 model/state dictionary allocation.
        with safetensors.safe_open(str(payload),framework='pt',device='cpu') as source:
            require(set(source.keys())==expected,'complete_shard_tensor_inventory_required')
            with torch.no_grad():
                for name in sorted(expected):
                    monitor();tensor=source.get_tensor(name);size=tensor.numel()*tensor.element_size();maximum=max(maximum,size)
                    require(name not in seen and tensor.device.type=='cpu' and tensor.dtype==torch.float32
                        and tuple(tensor.shape)==tuple(state[name].shape) and size<=128*1024**2
                        and state[name].dtype==torch.bfloat16 and bool(torch.isfinite(tensor).all()),'official_finite_FP32_tensor_required')
                    state[name].copy_(tensor);require(bool(torch.isfinite(state[name]).all()),'finite_BF16_conversion_required')
                    converted+=tensor.numel();seen.add(name);del tensor;monitor()
        require(key(payload.lstat())==key(stats[shard])==key(os.fstat(lease['streams'][shard].fileno())),'model_asset_changed')
    require(seen==set(state) and converted==6716035072==sum(p.numel() for p in encoder.parameters())
        and maximum==128*1024**2,'complete_official_parameter_count_required')
    encoder.requires_grad_(False);encoder.eval()
    return encoder,{'purpose':'official_DINOv3_7B_offline_one_tensor_BF16_load_v1','model_id':MODEL_ID,'revision':REVISION,
        'source_weight_bundle_sha256':WEIGHT_BUNDLE_SHA256,'source_weight_identity_algorithm':'canonical_official_nine_file_inventory_v1',
        'source_weight_files':{n:{'bytes':FILES[n][0],'sha256':FILES[n][1]} for n in SHARDS},'source_weight_bytes':WEIGHT_BYTES,
        'source_precision':'float32','loaded_precision':'bfloat16','tensor_count':len(state),'parameter_count':converted,
        'maximum_single_source_tensor_bytes':maximum,'all_source_tensors_finite':True,'nonpersistent_rope_buffer_reconstructed':True,
        'attention_implementation':'sdpa','network_used':False,'trust_remote_code':False,'training_or_accuracy_qualified':False}
