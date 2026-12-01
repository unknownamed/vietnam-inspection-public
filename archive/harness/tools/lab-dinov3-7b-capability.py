"""Fixed 7B capability / byte-receiver roles, only inside owned LAB guardians.

This pilot uses two synthetic images. It is neither real TRAIN nor DEV and its
head must never initialize the registered supervised comparison run.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,shutil,stat,sys,time
from pathlib import Path
from types import ModuleType

ROOT=Path('/tmp/mnc-harness-1015');UID=1015
GPU='GPU-00000000-0000-4000-8000-0e268598bb1e'
SCOPE='dinov3_7B_pretrained_frozen_BF16_FP32_head_positive_normal_capability_v1'
RATE=16*1024**2
CPU_HASH_WINDOW_SECONDS=150.

def require(ok,code):
    if ok is not True:raise ValueError('dinov3_7B_pilot_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def key(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def owned(path,size=None):
    p=Path(path);s=p.lstat();require(stat.S_ISREG(s.st_mode) and s.st_uid==UID and stat.S_IMODE(s.st_mode)==0o600
        and s.st_nlink==1 and (size is None or s.st_size==size),'private_single_asset_required');return s
def read(path,limit,pin=None):
    p=Path(path);s=owned(p);require(0<s.st_size<=limit,'bounded_control_required')
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
        require(key(os.fstat(f.fileno()))==key(s),'control_FD_changed');raw=f.read(limit+1)
        require(key(os.fstat(f.fileno()))==key(s)==key(p.lstat()),'control_changed')
    require(len(raw)==s.st_size and (pin is None or hashlib.sha256(raw).hexdigest()==pin),'control_pin_changed');return raw
def write(cwd,name,value):
    require(re.fullmatch(r'(?:receiver-(?:ready|done)|asset-verified-[0-9]{6}|dinov3-7B-capability-result|quiescence-compute-finished|quiescence-ack-[0-9]{6})\.json',name) is not None,'output_name_changed')
    p=cwd/name;temp=cwd/(name+'.'+str(os.getpid())+'.tmp');require(not p.exists(),'immutable_output_exists')
    with os.fdopen(os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as f:f.write(canonical(value));f.flush();os.fsync(f.fileno())
    require(not p.exists(),'immutable_output_exists');os.rename(temp,p)
def load(path,pin,name):
    raw=read(path,512*1024,pin);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m
def private_job():
    cwd=Path.cwd();st=cwd.lstat();require(os.getuid()==UID and sys.flags.isolated and sys.flags.no_site
        and sys.dont_write_bytecode and cwd.parent==ROOT and stat.S_ISDIR(st.st_mode)
        and st.st_uid==UID and stat.S_IMODE(st.st_mode)==0o700,'owned_nosite_job_required')
    require(Path('/proc/self/cgroup').read_text().strip().split(':',2)[-1].endswith('/mnc-harness-'+cwd.name+'.service'),
        'owned_CPU_cgroup_required');return cwd

def receive_assets(manifest_sha):
    cwd=private_job();manifest=json.loads(read(cwd/'asset-manifest.json',32768,manifest_sha))
    require(manifest.get('purpose')=='official_DINOv3_7B_guarded_asset_receiver_v1'
        and manifest.get('job_id')==cwd.name and manifest.get('file_count')==9,'fixed_receiver_manifest_required')
    files=manifest['files'];expected={'config.json': (746, 'b317786dd342ad8f51ce8246f39754ba648c7d375ad75d7b415507fe58d74ce6'), 'preprocessor_config.json': (585, '960c41d1f3a7778b936365769a2d90550b318a6c0a53a0296957adacfe5e0dd7'), 'model.safetensors.index.json': (48723, 'ae26856def93bcf537202109c60ef76ca22d1f373dc85d2b68aeb6fe940c85fd'), 'model-00001-of-00006.safetensors': (4980241600, '7132627f25459ee8797cb2965d3427706a87119ccfcdfef1bd7977dd7580821f'), 'model-00002-of-00006.safetensors': (4967510232, 'a7b17660c408adf235c318328010ecded0ee24181b97b806c1e45b42efc5ff4b'), 'model-00003-of-00006.safetensors': (4967510568, 'b5937a7a7051239798a6984d07e2d68fb1f8f93d0947c63be9ffe1bbbbe8dab7'), 'model-00004-of-00006.safetensors': (4967543448, '569c817cc4424410c1d49df48e053ba4206eb7a1bd2c53381b7f7dfb32c4d57e'), 'model-00005-of-00006.safetensors': (4967543320, '51ab5686ebe67cb48b738caee366d6a0bd0fb19b3f0d37dc37b8e82bf34c0e66'), 'model-00006-of-00006.safetensors': (2013860920, 'd3f77e2cbd0f9a349eeaf2559213f2495e43e4229a02a33f083f48ab5539ecbb')}
    require(type(files) is dict and {k:(v['bytes'],v['sha256']) for k,v in files.items()}==expected,'fixed_7B_asset_pins_required')
    require(len(os.sched_getaffinity(0))==4 and os.getpriority(os.PRIO_PROCESS,0)==19,'receiver_CPU_controls_required')
    started=time.monotonic()
    def boundary():
        require(time.monotonic()-started<3980 and shutil.disk_usage(cwd).free>=16*1024**3,'receiver_time_or_disk_reserve')
    write(cwd,'receiver-ready.json',{'job_id':cwd.name,'manifest_sha256':manifest_sha,'ready':True,'GPU_used':False})
    while not (cwd/'upload-complete.json').exists():boundary();time.sleep(.1)
    done=json.loads(read(cwd/'upload-complete.json',4096));require(done=={'job_id':cwd.name,'manifest_sha256':manifest_sha},'receiver_completion_changed')
    verified={}
    for name,row in sorted(files.items()):
        path=cwd/(name+'.incoming');before=owned(path,row['bytes']);h=hashlib.sha256();read_bytes=0;begin=time.monotonic()
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
            require(key(os.fstat(f.fileno()))==key(before),'receiver_asset_FD_changed')
            for block in iter(lambda:f.read(256*1024),b''):
                boundary();h.update(block);read_bytes+=len(block);delay=read_bytes/RATE-(time.monotonic()-begin)
                if delay>0:time.sleep(delay)
            require(key(os.fstat(f.fileno()))==key(before)==key(path.lstat()),'receiver_asset_changed')
        require(read_bytes==row['bytes'] and h.hexdigest()==row['sha256'],'receiver_full_hash_failed')
        target=cwd/name;require(not target.exists(),'receiver_destination_exists');os.rename(path,target)
        verified[name]={'path':str(target),'bytes':read_bytes,'sha256':h.hexdigest(),'stat_key':list(key(target.lstat()))}
        write(cwd,'asset-verified-'+str(len(verified)).zfill(6)+'.json',{'schema_version':1,'purpose':'committed_official_7B_single_asset_full_SHA_v1',
            'job_id':cwd.name,'manifest_sha256':manifest_sha,'filename':name,'file':verified[name],
            'reusable_only_after_typed_job_cleanup_and_fresh_retained_FD_identity':True})
    write(cwd,'receiver-done.json',{'state':'official_7B_assets_full_SHA_verified','job_id':cwd.name,'manifest_sha256':manifest_sha,
        'files':verified,'rate_limit_bytes_per_second':RATE,'model_loaded':False,'GPU_used':False,'credentials_received':False})
    return 0

def cpu_hash_monitor(pacer):
    """Renew the unchanged 180s CPU window through real drained quiet gates."""
    def check():
        require(pacer.last_release is not None and pacer.last_release['stage']=='cpu_maintenance',
            'CPU_hash_requires_drained_maintenance')
        elapsed=pacer.clock()-pacer.last_release['released_monotonic']
        require(0<=elapsed<=180.,'CPU_hash_maintenance_window_expired')
        if elapsed>=CPU_HASH_WINDOW_SECONDS:
            # The fixed protocol deliberately does not renew a maintenance
            # window in place. Return through its existing compute-stage gate,
            # synchronize and obtain both fresh immutable quiet releases.
            pacer.boundary('training' if pacer.training_started else 'initializing',force=True)
            pacer.boundary('cpu_maintenance',force=True)
        pacer.boundary('cpu_maintenance')
    return check

def run_capability(torch,tv,transformers,safetensors,candidate,loader,pacer,*,cwd,binding,allocator,asset_dir):
    require(torch.__version__=='2.9.1+cu128' and tv.__version__=='0.24.1+cu128'
        and torch.version.cuda=='12.8' and torch.cuda.is_available(),'pinned_GPU_runtime_required')
    pacer.boundary('initializing',force=True)
    pacer.boundary('cpu_maintenance',force=True)
    with loader.retain_assets(asset_dir,cpu_hash_monitor(pacer)) as lease:
        pacer.boundary('initializing',force=True)
        return _run_capability(torch,tv,transformers,safetensors,candidate,loader,pacer,
            cwd=cwd,binding=binding,allocator=allocator,asset_dir=asset_dir,lease=lease)

def _run_capability(torch,tv,transformers,safetensors,candidate,loader,pacer,*,cwd,binding,allocator,asset_dir,lease):
    encoder,backbone=loader.load_7B(torch,transformers,safetensors,asset_dir,lease=lease,monitor=lambda:pacer.boundary('initializing'))
    model=candidate.build_model(torch,tv,encoder,'dinov3-7b-lvd-boxhead-v1',
        backbone_sha256=backbone['source_weight_bundle_sha256'],device='cuda')
    before=candidate.state_fingerprint(candidate.head_state(model));params=[p for p in model.parameters() if p.requires_grad]
    optimizer=torch.optim.AdamW(params,lr=.0003,weight_decay=.01)
    image=torch.linspace(0.,1.,3*1024*1024,dtype=torch.float32,device='cuda').reshape(3,1024,1024)
    pacer.boundary('training',force=True);loss_rows=[];started=time.monotonic();model.train()
    for positive in (True,False):
        target={'boxes':torch.tensor([[256.,256.,768.,768.]] if positive else [],dtype=torch.float32,device='cuda').reshape(-1,4),
            'labels':torch.zeros((1 if positive else 0,),dtype=torch.int64,device='cuda')}
        optimizer.zero_grad(set_to_none=True);losses=model([image],[target]);total=sum(losses.values())
        require(set(losses)=={'classification','bbox_regression','bbox_ctrness'} and bool(torch.isfinite(total))
            and all(v.dtype==torch.float32 for v in losses.values()),'actual_finite_FP32_loss_required')
        if positive:require(float(losses['bbox_regression'].detach())>0 and float(losses['bbox_ctrness'].detach())>0,
            'actual_positive_box_supervision_required')
        total.backward();require(all(p.grad is None or bool(torch.isfinite(p.grad).all()) for p in params),'actual_finite_head_gradients_required')
        norm=torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);require(float(norm)>0,'actual_nonzero_head_gradient_required');optimizer.step()
        loss_rows.append({'synthetic_positive_target':positive,'losses':{k:float(v.detach()) for k,v in losses.items()},'gradient_norm_before_clip':float(norm)})
        pacer.boundary('training',force=True)
    require(all(not p.requires_grad and p.grad is None for p in encoder.parameters()),'frozen_backbone_gradients_required')
    after=candidate.state_fingerprint(candidate.head_state(model));require(before!=after,'actual_head_update_required')
    # save_head performs the weights-only reload into this GPU model, so it
    # remains a compute phase; a CPU-only marker here would be false evidence.
    pacer.boundary('training',force=True)
    evidence={'fit_complete':True,'purpose':'pretrained_7B_synthetic_capability_only_not_TRAIN','optimizer_steps':2,
        'real_TRAIN_or_DEV_images':0,'pretrained_weights_used':True,'candidate_TRAIN_or_accuracy_qualified':False}
    head=candidate.save_head(torch,model,cwd/'synthetic-capability-head.pth',backbone_sha256=backbone['source_weight_bundle_sha256'],training_evidence=evidence)
    head_stat=owned(cwd/'synthetic-capability-head.pth');head['bytes']=head_stat.st_size;head['stat_key']=list(key(head_stat))
    pacer.boundary('training',force=True);model.eval()
    with torch.inference_mode():first=model([image])
    pacer.boundary('training',force=True)
    candidate.load_head(torch,model,cwd/'synthetic-capability-head.pth',backbone_sha256=backbone['source_weight_bundle_sha256'],expected_sha256=head['sha256'])
    with torch.inference_mode():second=model([image])
    identical=all(torch.equal(first[0][k],second[0][k]) for k in ('boxes','scores','labels'))
    close=all(tuple(first[0][k].shape)==tuple(second[0][k].shape)
        and bool(torch.allclose(first[0][k],second[0][k],rtol=1e-5,atol=1e-6)) for k in ('boxes','scores','labels'))
    require(close,'reloaded_predictions_changed')
    peak_allocated=torch.cuda.max_memory_allocated(0);peak_reserved=torch.cuda.max_memory_reserved(0)
    trainable=sum(p.numel() for p in params);del first,second,image,target,optimizer,model,encoder,params,losses,total,norm
    torch.cuda.empty_cache();pacer.boundary('cpu_maintenance',force=True)
    assets_after=loader.verify_retained_after(lease,cpu_hash_monitor(pacer))
    pacer.boundary('training',force=True);pacing=pacer.evidence()
    finished={'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':binding,
        'last_release':pacing['last_release'],'no_more_gpu_launches':True}
    write(cwd,'quiescence-compute-finished.json',finished)
    # No Torch/CUDA call after this marker. Remaining work is JSON serialization.
    result={'schema_version':1,'state':'pretrained_DINOv3_7B_synthetic_head_capability_completed','job_id':cwd.name,
        'gpu_uuid':binding['gpu_uuid'],'worker':binding['worker'],'model_loaded':True,'GPU_used':True,
        'fit_scope':SCOPE,'backbone_load':backbone,'input_shape':[3,1024,1024],'synthetic_optimizer_steps':2,
        'synthetic_positive_steps':1,'synthetic_normal_steps':1,'actual_losses':loss_rows,'head_before':before,'head_after':after,
        'saved_head':head,'reload_predictions_identical':identical,'reload_predictions_close':close,'trainable_head_parameters':trainable,
        'backbone_gradients_absent':True,'peak_allocated_bytes':peak_allocated,'peak_reserved_bytes':peak_reserved,
        'allocator_fraction':allocator['fraction'],'fit_save_reload_and_posthash_wall_seconds':time.monotonic()-started,'pacing':pacing,
        'bulk_asset_FD_proof':assets_after,
        'real_TRAIN_or_DEV_images':0,'candidate_TRAIN_or_accuracy_qualified':False,'probe_weights_must_not_initialize_full_training':True,
        'no_more_gpu_launches_after_finished_marker':True,'hard_compute_partition':False,'zero_impact_claimed':False}
    write(cwd,'dinov3-7B-capability-result.json',result);return result

def capability():
    cwd=private_job();spec=json.loads(read(cwd/'spec.json',4*1024**2));cmd=spec['command'];pins=dict(cmd['readonly_file_pins'])
    require(spec['cwd']==str(cwd) and spec['own_uid']==UID and spec['gpu_uuid']==GPU==os.environ.get('CUDA_VISIBLE_DEVICES')
        and spec['policy']['mode']=='shared_fit_probe' and cmd['fit_probe_scope']==SCOPE and cmd['arguments']==[],
        'fixed_capability_spec_required')
    require(spec['policy']['reviewed_candidate_scope']==SCOPE and spec['policy']['memory_max_bytes']==24*1024**3
        and spec['policy']['gpu_budget_mib']==15360 and spec['policy']['gpu_fraction']==.313
        and spec['policy']['max_runtime_seconds']==3600,'explicit_7B_CPU_GPU_profile_required')
    helper=load(cwd/'quiescence-worker-utils.py',pins[str(cwd/'quiescence-worker-utils.py')],'_dino_quiet_private_utilities')
    protocol=load(cwd/'quiescence-protocol.py',pins[str(cwd/'quiescence-protocol.py')],'_dino_quiet_protocol')
    candidate=load(cwd/'dinov3_detection_candidate.py',pins[str(cwd/'dinov3_detection_candidate.py')],'_fixed_dino_candidate')
    loader=load(cwd/'dinov3_7b_offline_backbone.py',pins[str(cwd/'dinov3_7b_offline_backbone.py')],'_fixed_dino_offline_loader')
    request=json.loads(read(cwd/'candidate-request.json',32768,pins[str(cwd/'candidate-request.json')]))
    binding=json.loads(read(cwd/'quiescence-binding.json',65536));protocol.binding(binding)
    identity=helper.own_identity(os.getpid());guardian=helper.own_identity(binding['guardian_key'][0])
    require(binding['job_id']==cwd.name and binding['cwd']==str(cwd) and binding['gpu_uuid']==GPU
        and binding['profile_sha256']==cmd['quiescence_profile_pin'][1]
        and binding['policy_sha256']==hashlib.sha256(canonical(spec['policy'])).hexdigest()
        and binding['worker']=={k:identity[k] for k in ('pid','uid','start_ticks','pgid')}
        and identity['pid']==identity['pgid'] and identity['cwd']==str(cwd) and identity['uid']==UID
        and guardian['uid']==UID and guardian['cwd']==str(cwd) and guardian['cgroup']==identity['cgroup']
        and binding['guardian_key']==[guardian['pid'],guardian['uid'],guardian['start_ticks']], 'actual_worker_guardian_binding_required')
    allocator=json.loads(read(cwd/'allocator-receipt.json',65536))
    require(allocator['gpu_uuid']==GPU and allocator['fit_probe_scope']==SCOPE,'actual_allocator_scope_required')
    def optional(name):
        require(re.fullmatch(r'quiescence-release-[0-9]{6}\.json',name) is not None,'release_name_changed')
        try:return json.loads(read(cwd/name,65536))
        except FileNotFoundError:return None
    import torch,torchvision,transformers,safetensors
    pacer=protocol.WorkerPacer(binding,write_once=lambda n,v:write(cwd,n,v),read_optional=optional,synchronize=torch.cuda.synchronize)
    run_capability(torch,torchvision,transformers,safetensors,candidate,loader,pacer,cwd=cwd,binding=binding,allocator=allocator,asset_dir=request['asset_dir'])
    return 0

def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('--receive-assets',action='store_true');p.add_argument('--manifest-sha256');args=p.parse_args(argv)
    return receive_assets(args.manifest_sha256) if args.receive_assets else capability()
if __name__=='__main__':raise SystemExit(main())
