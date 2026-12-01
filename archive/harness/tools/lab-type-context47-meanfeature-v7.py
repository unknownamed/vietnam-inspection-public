"""Finite47 oracleGT ROI512 mean-feature export. No type labels or classifier loaded."""
from __future__ import annotations
import hashlib,io,json,os,sys,time
from pathlib import Path
from types import ModuleType

SCOPE='thread_oracleROI47_context25_native512_meanfeature_v4'
GPU='GPU-00000000-0000-4000-8000-6cbaa692d330'
LOADER_SHA='2f5ce23511552718505b9e44c423a9fdd1d507914ff0b4cf3724966e4a1756d2'
IDENTITY_SHA='bdb100503549d282eff8ef82ed8283b7d54e46cbf595191e37a3f3e82a969148'
COHORT_SHA='0c7e4bc6002426a54429eecef01587143c3fac2c0b1fb28b3b29362e06725fda'
FEATURE_RECIPE='FP32_L2_each_final1024_patch_then_mean_then_L2_4096'

def require(ok,code):
    if ok is not True:raise ValueError('thread_oracleROI47_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def read(path,pin=None,limit=4*1024**2):
    p=Path(path);s=p.lstat()
    require(p.is_file() and not p.is_symlink() and s.st_uid==1015 and s.st_nlink==1 and s.st_mode&0o777==0o600 and 0<s.st_size<=limit,'private_metadata')
    with p.open('rb') as f:raw=f.read(limit+1);require(key(os.fstat(f.fileno()))==key(s),'metadata_FD')
    require(key(s)==key(p.lstat()) and len(raw)<=limit and (pin is None or digest(raw)==pin),'metadata_changed')
    return raw
def module(path,pin,name):
    raw=read(path,pin);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m
def write_raw(path,raw):
    p=Path(path)
    with p.open('xb') as f:os.chmod(p,0o600);f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':str(p),'sha256':digest(raw),'bytes':len(raw)}
def write(path,v):return write_raw(path,canonical(v))
def configure_quiet_timing(protocol):
    require(protocol.PURPOSE=='selected_gpu_cuda_drained_quiet_window_v2' and (protocol.QUIET_SECONDS,protocol.SAMPLE_GAP_SECONDS,protocol.BURST_SECONDS)==(2.1,.5,4.),'quiet_protocol')
    protocol.SETTLE_SECONDS=2.6;protocol.RELEASE_WAIT_SECONDS=7.
def validate_profile(spec,*,guard):
    p=json.loads(read(*spec.command.quiescence_profile_pin));pins=dict(spec.command.readonly_file_pins)
    require(p['schema_version']==1 and p['purpose']==SCOPE and p['gpu_uuid']==spec.gpu_uuid==GPU
        and p['policy_sha256']==spec.policy.fingerprint and p['worker_sha256']==spec.command.entrypoint_sha256
        and p['protocol_sha256']==guard.QUIESCENCE_PROTOCOL_SHA256 and p['maximum_model_forwards']==47
        and p['total_wall_limit_seconds'] is None and p['patch_feature_shape']==[1024,4096]
        and p['feature_recipe']==FEATURE_RECIPE and p['cohort_sha256']==COHORT_SHA
        and p['head_optimizer_updates']==p['backbone_optimizer_updates']==0 and p['reference_bank_recomputed'] is False
        and p['evaluation_scope']=='GT_ROI_oracle_conditional_only' and p['labels_loaded'] is False and p['CLS_exported'] is False
        and p['private_memory_max_bytes']==p['private_memory_high_bytes']==48*1024**3
        and pins.get(spec.cwd+'/fixed-offline-loader.py')==LOADER_SHA
        and pins.get(spec.cwd+'/asset-identity.py')==IDENTITY_SHA
        and pins.get(spec.cwd+'/cohort.json')==COHORT_SHA,'profile_binding')
    return p
def validate_approval(spec,*,guard,monitor=None):
    p=validate_profile(spec,guard=guard);pins=dict(spec.command.readonly_file_pins)
    a=json.loads(read(*spec.command.training_approval_pin,limit=65536))
    require(a=={'schema_version':1,'purpose':SCOPE,'training_run_id':spec.job_id,'chunk_index':0,'request_sha256':pins.get(spec.cwd+'/image-feature-request.json')},'approval')
    r=json.loads(read(spec.cwd+'/image-feature-request.json',a['request_sha256']))
    require(r['purpose']==SCOPE and r['job_id']==spec.job_id and r['profile_sha256']==spec.command.quiescence_profile_pin[1]
        and r['schema_version']==1 and r['cohort_sha256']==COHORT_SHA
        and r['input_source_sha256']==p['original_inputs_sha256'] and r['inputs_sha256']==pins.get(spec.cwd+'/label-free-inputs.json')
        and r['asset_identity_sha256']==pins.get(spec.cwd+'/asset-identity.json'),'request')
    rows=json.loads(read(spec.cwd+'/label-free-inputs.json',r['inputs_sha256']))['samples']
    cohort=json.loads(read(spec.cwd+'/cohort.json',COHORT_SHA))
    require(len(rows)==len(cohort['rows'])==47 and [r['role'] for r in rows]==['TRAIN']*20+['DEV']*27,'finite47_roles')
    require(len({r['sample_id'] for r in rows})==47,'unique47_ROIs')
    fields={'role','sample_id','row_ordinal','image_path','image_sha256','decoded_pixel_sha256','width','height'}
    for ordinal,(row,t) in enumerate(zip(rows,cohort['rows'])):
        require(set(row)==fields and row['row_ordinal']==ordinal and row['sample_id']==t['sample_id']
            and row['role']==t['role'] and row['image_path']==spec.cwd+'/image-'+t['image_sha256']+'.png'
            and pins.get(row['image_path'])==row['image_sha256']==t['image_sha256']
            and row['decoded_pixel_sha256']==t['decoded_RGB_sha256']
            and [row['width'],row['height']]==[512,512],'exact_label_free_oracle_ROI')
    if monitor is not None and (Path(spec.cwd)/'image-feature-result.json').exists():
        result=json.loads(read(Path(spec.cwd)/'image-feature-result.json'))
        require(result['job_id']==spec.job_id and result['cohort_sha256']==COHORT_SHA
            and result['source_pre_post_verified'] is True and result['no_more_GPU_launches'] is True,'closed_result_binding')
    return a
def claim_chunk(spec,approval,*,guard,identity_reader=None):
    validate_approval(spec,guard=guard);own=(identity_reader or guard.read_identity)(os.getpid())
    return write(Path(spec.cwd)/'image-feature-claim.json',{'job_id':spec.job_id,'guardian':{k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')},'approval_sha256':spec.command.training_approval_pin[1]})
def require_claim(spec,*,guard):
    validate_approval(spec,guard=guard);c=json.loads(read(Path(spec.cwd)/'image-feature-claim.json'));own=guard.read_identity(c['guardian']['pid'])
    require(c['job_id']==spec.job_id and c['approval_sha256']==spec.command.training_approval_pin[1]
        and c['guardian']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')}
        and own.uid==1015 and own.cwd==spec.cwd,'live_guardian_claim');return c
def decoded_RGB_digest(pixels):
    # The frozen ROI materializer records SHA256(resized.tobytes()), no prefix.
    require(len(pixels)==512*512*3,'decoded_ROI512_RGB_byte_count')
    return digest(pixels)

def verified_ROI_pixels(row,Image):
    p=Path(row['image_path']);before=p.lstat()
    require(p.is_file() and not p.is_symlink() and before.st_uid==1015 and before.st_nlink==1
        and before.st_mode&0o777==0o600 and 0<before.st_size<=16*1024**2,'private_wholePNG')
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb') as fd:
        require(key(before)==key(os.fstat(fd.fileno())),'wholePNG_FD')
        raw=fd.read(16*1024**2+1)
        require(key(before)==key(os.fstat(fd.fileno()))==key(p.lstat()) and digest(raw)==row['image_sha256'],'wholePNG_SHA_identity')
    with Image.open(io.BytesIO(raw)) as im:
        require(im.mode=='RGB' and im.size==(512,512),'wholePNG_RGB_geometry')
        pixels=im.tobytes()
    require(decoded_RGB_digest(pixels)==row['decoded_pixel_sha256'],'wholePNG_RGB_SHA')
    return pixels

def run_entrypoint(spec,*,guard,torch,protocol):
    entered=time.monotonic();validate_approval(spec,guard=guard);out=Path(spec.cwd);pins=dict(spec.command.readonly_file_pins)
    request=json.loads(read(out/'image-feature-request.json',pins[str(out/'image-feature-request.json')]))
    rows=json.loads(read(out/'label-free-inputs.json',request['inputs_sha256']))['samples']
    binding=json.loads(read(out/'quiescence-binding.json'));protocol.binding(binding)
    own=guard.read_identity(os.getpid());guardian=guard.read_identity(binding['guardian_key'][0])
    require(own.pid==own.pgid and own.uid==guardian.uid==1015 and own.cwd==guardian.cwd==spec.cwd
        and own.cgroup==guardian.cgroup and list(guardian.key)==binding['guardian_key']
        and binding['worker']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')}
        and binding['job_id']==spec.job_id and binding['gpu_uuid']==spec.gpu_uuid==GPU
        and binding['policy_sha256']==spec.policy.fingerprint,'worker_guardian_binding')
    cgroup=Path('/sys/fs/cgroup')/own.cgroup.lstrip('/')
    require((cgroup/'memory.max').read_text().strip()==(cgroup/'memory.high').read_text().strip()==str(48*1024**3),'private_memory_48GiB_high_max')
    def quiet_write(name,value):return guard._quiescence_write_once(spec,name,value,producer='worker')
    def optional(name):
        try:return json.loads(read(out/name))
        except FileNotFoundError:return None
    pacer=protocol.WorkerPacer(binding,write_once=quiet_write,read_optional=optional,synchronize=torch.cuda.synchronize)
    def boundary(stage='training',force=False):
        require(not (out/'STOP').exists(),'STOP')
        require(os.statvfs(out).f_bavail*os.statvfs(out).f_frsize>=64*1024**3,'disk_reserve')
        pacer.boundary(stage,force=force)
    base={'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'state':'failed','cohort_sha256':COHORT_SHA,
        'feature_recipe':FEATURE_RECIPE,'images':[],'role_attempts':{'TRAIN':0,'CAL':0,'DEV':0},
        'role_model_forwards_completed':{'TRAIN':0,'CAL':0,'DEV':0},'role_features_completed':{'TRAIN':0,'CAL':0,'DEV':0},
        'new_optimizer_updates':0,'backbone_optimizer_updates':0,'reference_bank_recomputed':False,'evaluation_scope':'GT_ROI_oracle_conditional_only','labels_loaded':False,'CLS_exported':False,
        'source_pre_post_verified':False,'no_more_GPU_launches':False,
        'worker':{k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')}}
    model=None;cached=None;last=None
    try:
        boundary('initializing',True)
        loader=module(out/'fixed-offline-loader.py',LOADER_SHA,'_oracleROI47_loader')
        identity=module(out/'asset-identity.py',IDENTITY_SHA,'_oracleROI47_identity')
        proof=json.loads(read(out/'asset-identity.json',request['asset_identity_sha256']))
        import numpy as np,transformers,safetensors,PIL
        from PIL import Image
        site=Path(spec.command.runtime_registration.root)/'site'
        for mod,version in ((torch,'2.9.1+cu128'),(transformers,'4.56.0'),(safetensors,'0.8.0')):
            require(Path(mod.__file__).resolve().is_relative_to(site) and mod.__version__==version,'runtime_origin')
        require(Path(np.__file__).resolve().is_relative_to(site) and Path(PIL.__file__).resolve().is_relative_to(site),'numpy_PIL_origin')
        require(os.sched_getaffinity(0)=={8,9,10,11},'exact_CPU_affinity_8_11')
        torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False;torch.backends.cudnn.benchmark=False
        # Verify the existing47 encoded PNGs and their declared rawRGB digests
        # before retaining/loading any7Bweights. At most36MiB verifiedRGB bytes
        # are retained and used directly by the unchanged feature computation.
        verified_pixels=[]
        for row in rows:
            boundary('cpu_maintenance')
            verified_pixels.append(verified_ROI_pixels(row,Image))
        base['ROI_identity_preflight']={'rows':len(verified_pixels),'pixel_bytes':sum(map(len,verified_pixels)),
            'decoded_RGB_digest_domain':'SHA256_raw_RGB_bytes_no_prefix',
            'encoded_PNG_SHA_and_private_FD_verified':True,'completed_before_7B_load':True}
        with identity.retain_previous(loader,proof['asset_dir'],proof,monitor=lambda:boundary('cpu_maintenance')) as lease:
            model,load=loader.load_7B(torch,transformers,safetensors,proof['asset_dir'],lease=lease,monitor=lambda:boundary('initializing'))
            model.to('cuda').eval().requires_grad_(False);versions=[p._version for p in model.parameters()];base['official_loader_evidence']=load
            mean=torch.tensor([.485,.456,.406],device='cuda').reshape(1,3,1,1);std=torch.tensor([.229,.224,.225],device='cuda').reshape(1,3,1,1)
            for row,pixels in zip(rows,verified_pixels):
                boundary()
                pixelsha=digest(b'RGB:512x512:'+pixels)
                value=torch.frombuffer(bytearray(pixels),dtype=torch.uint8).reshape(512,512,3).permute(2,0,1).unsqueeze(0).to('cuda',dtype=torch.float32)
                value=((value/255-mean)/std).to(dtype=torch.bfloat16)
                role=row['role'];base['role_attempts'][role]+=1;require(sum(base['role_attempts'].values())<=47,'finite47')
                with torch.inference_mode():
                    output=model(pixel_values=value).last_hidden_state;torch.cuda.synchronize()
                    require(tuple(output.shape)==(1,1029,4096) and torch.isfinite(output).all().item(),'native1024_patch_shape')
                    features=torch.nn.functional.normalize(output[0,5:,:].float(),p=2,dim=-1,eps=1e-12)
                    require(torch.isfinite(features).all().item() and (features.norm(dim=-1)>0).all().item(),'unit_finite_features')
                    mean_raw=features.mean(dim=0)
                    require(torch.isfinite(mean_raw).all().item() and mean_raw.norm().item()>0,'finite_nonzero_mean')
                    mean_vector=torch.nn.functional.normalize(mean_raw,p=2,dim=0,eps=1e-12)
                    selected=mean_vector.cpu().contiguous().numpy().astype('<f4',copy=False).tobytes()
                base['role_model_forwards_completed'][role]+=1
                evidence=dict(row);evidence['tile_decoded_pixel_sha256']=pixelsha
                evidence['feature']=write_raw(out/('mean-ROI-%03d.f32'%row['row_ordinal']),selected)
                base['images'].append(evidence);base['role_features_completed'][role]+=1
                del pixels,value,output,features,mean_raw,mean_vector,selected;boundary()
            require(base['role_features_completed']==base['role_model_forwards_completed']==base['role_attempts']=={'TRAIN':20,'CAL':0,'DEV':27},'complete47')
            require([p._version for p in model.parameters()]==versions and all(not p.requires_grad and p.grad is None for p in model.parameters()),'backbone_unchanged')
            model=None;torch.cuda.empty_cache();boundary('cpu_maintenance',True)
            base['asset_FD_proof']=identity.verify_after(loader,lease,monitor=lambda:boundary('cpu_maintenance'))
            base.update(state='complete',source_pre_post_verified=True)
    except Exception as error:base.update(error_type=type(error).__name__,error=str(error)[:512])
    finally:
        model=None
        if cached is not None:cached.close()
        if torch.cuda.is_initialized():torch.cuda.empty_cache()
        if torch.cuda.is_initialized():
            base['cuda_peak_allocated_bytes']=torch.cuda.max_memory_allocated()
            base['cuda_peak_reserved_bytes']=torch.cuda.max_memory_reserved()
        try:
            base['own_cgroup_memory_peak_bytes']=int((cgroup/'memory.peak').read_text().strip())
            base['own_cgroup_memory_current_bytes']=int((cgroup/'memory.current').read_text().strip())
        except (OSError,ValueError) as error:base['own_memory_readback_error_type']=type(error).__name__
        try:boundary('training',True)
        except Exception as error:base.update(state='failed',completion_handshake_error_type=type(error).__name__)
        base['pacing']=pacer.evidence();base['elapsed_seconds']=time.monotonic()-entered;base['no_more_GPU_launches']=True
        quiet_write('quiescence-compute-finished.json',{'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':binding,'last_release':base['pacing']['last_release'],'no_more_gpu_launches':True})
        write(out/'image-feature-result.json',base)
    return 0 if base['state']=='complete' else 1
