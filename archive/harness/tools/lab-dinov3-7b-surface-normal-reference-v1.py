"""Finite1152 native1024 tile forwards from128 native2448x2048 photos; only a bound owned guardian may call it.

The official offline7B loader and nine retained-FD identity proof are reused.
The2GiB FP32 reference bank stays on CPU; only8192 rows move to CUDA at once.
No labels, optimizer, detection head, resize, threshold search or network access.
"""
from __future__ import annotations
from collections import Counter
import hashlib,io,json,math,os,re,sys,time
from pathlib import Path
from types import ModuleType

SCOPE='dinov3_7B_SoliDAIR_native2448x2048_9tile_normal_reference_v1'
GPU='GPU-00000000-0000-4000-8000-10eaa1d94080'
LOADER_SHA='2f5ce23511552718505b9e44c423a9fdd1d507914ff0b4cf3724966e4a1756d2'
IDENTITY_SHA='bdb100503549d282eff8ef82ed8283b7d54e46cbf595191e37a3f3e82a969148'
COHORT_SHA='6e6f16f5fbbab2f4db59a722d708a4d15c683db683490a4d8decb2fda3a1d232'
COUNTS={'REF':32,'CAL':64,'DEV':32}
TILE_COUNTS={role:count*9 for role,count in COUNTS.items()}
CROPS=tuple((x,y,x+1024,y+1024) for y in (0,820,1024) for x in (0,820,1424))
SELECTION_INDICES=tuple(i*36863//4095 for i in range(4096))
BANK_SHAPE=(131072,4096);BANK_BYTES=2147483648;CHUNK=8192

def require(value,code):
    if value is not True:raise ValueError('DINO_7B_SURFACE_'+code)
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(value):return hashlib.sha256(value).hexdigest()
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def read(path,pin=None,limit=4*1024**2):
    p=Path(path);before=p.lstat()
    require(p.is_file() and not p.is_symlink() and before.st_uid==1015 and before.st_nlink==1
            and before.st_mode&0o777==0o600 and 0<before.st_size<=limit,'private_bounded_metadata')
    raw=p.read_bytes();require(key(before)==key(p.lstat()) and (pin is None or digest(raw)==pin),'metadata_changed');return raw
def module(path,pin,name):
    raw=read(path,pin);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m
def write(path,value):
    p=Path(path);raw=canonical(value)
    with p.open('xb') as handle:os.chmod(p,0o600);handle.write(raw);handle.flush();os.fsync(handle.fileno())
    return {'path':str(p),'sha256':digest(raw),'bytes':len(raw)}

def write_bytes(path,raw):
    p=Path(path);temp=p.with_name(p.name+'.part')
    require(not p.exists(),'fresh_reference_chunk_required')
    with temp.open('xb') as handle:os.chmod(temp,0o600);handle.write(raw);handle.flush();os.fsync(handle.fileno())
    os.replace(temp,p)
    return {'path':str(p),'sha256':digest(raw),'bytes':len(raw)}

def atomic_progress(path,value):
    p=Path(path);temp=p.with_name(p.name+'.tmp')
    with temp.open('xb') as handle:
        os.chmod(temp,0o600);handle.write(canonical(value));handle.flush();os.fsync(handle.fileno())
    os.replace(temp,p)

def configure_quiet_timing(protocol):
    require(protocol.PURPOSE=='selected_gpu_cuda_drained_quiet_window_v2'
            and (protocol.QUIET_SECONDS,protocol.SAMPLE_GAP_SECONDS,protocol.BURST_SECONDS)==(2.1,.5,4.),'frozen_quiet_protocol')
    protocol.SETTLE_SECONDS=2.6;protocol.RELEASE_WAIT_SECONDS=7.

def validate_profile(spec,*,guard):
    path,pin=spec.command.quiescence_profile_pin
    p=json.loads(read(path,pin));pins=dict(spec.command.readonly_file_pins)
    require(p['schema_version']==1 and p['purpose']==SCOPE and p['gpu_uuid']==spec.gpu_uuid==GPU
            and p['policy_sha256']==spec.policy.fingerprint and p['worker_sha256']==spec.command.entrypoint_sha256
            and p['protocol_sha256']==guard.QUIESCENCE_PROTOCOL_SHA256 and p['maximum_model_forwards']==1152
            and p['total_wall_limit_seconds'] is None and p['bank_shape']==list(BANK_SHAPE)
            and p['bank_chunk_tokens']==CHUNK and p['cohort_sha256']==COHORT_SHA
            and pins.get(spec.cwd+'/fixed-offline-loader.py')==LOADER_SHA
            and pins.get(spec.cwd+'/asset-identity.py')==IDENTITY_SHA,'fixed_normal_reference_profile')
    return p

def validate_approval(spec,*,guard,monitor=None):
    p=validate_profile(spec,guard=guard);pins=dict(spec.command.readonly_file_pins)
    approval=json.loads(read(*spec.command.training_approval_pin,limit=65536))
    require(approval=={'schema_version':1,'purpose':SCOPE,'training_run_id':spec.job_id,'chunk_index':0,
                      'request_sha256':pins.get(spec.cwd+'/normal-reference-request.json')},'fixed_approval')
    request=json.loads(read(spec.cwd+'/normal-reference-request.json',approval['request_sha256']))
    require(request['schema_version']==1 and request['purpose']==SCOPE and request['job_id']==spec.job_id
            and request['profile_sha256']==spec.command.quiescence_profile_pin[1]
            and request['cohort_sha256']==COHORT_SHA and request['input_source_sha256']==p['original_inputs_sha256']
            and request['inputs_sha256']==pins.get(spec.cwd+'/label-free-inputs.json')
            and request['asset_identity_sha256']==pins.get(spec.cwd+'/asset-identity.json'),'request_binding')
    document=json.loads(read(spec.cwd+'/label-free-inputs.json',request['inputs_sha256']))
    rows=document['samples'];fields={'role','sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'}
    require(set(document)=={'schema_version','cohort_sha256','samples'} and document['schema_version']==1
            and document['cohort_sha256']==COHORT_SHA and len(rows)==128
            and Counter(r['role'] for r in rows)==COUNTS and len({r['sample_id'] for r in rows})==128
            and len({r['decoded_pixel_sha256'] for r in rows})==128,'exact_disjoint_role_coverage')
    for r in rows:
        require(set(r)==fields and (r['width'],r['height'])==(2448,2048)
                and r['image_path']==spec.cwd+'/image-'+r['sample_id']+'.png'
                and pins.get(r['image_path'])==r['image_sha256'],'same_transferred_native_photo')
    require([r['role'] for r in rows]==['REF']*32+['CAL']*64+['DEV']*32,'roles_before_scores')
    if monitor is not None and (Path(spec.cwd)/'normal-reference-result.json').exists():
        result=json.loads(read(Path(spec.cwd)/'normal-reference-result.json'))
        require(result['job_id']==spec.job_id and result['source_pre_post_verified'] is True
                and result['no_more_GPU_launches'] is True,'closed_result_binding')
    return approval

def claim_chunk(spec,approval,*,guard,identity_reader=None):
    validate_approval(spec,guard=guard);owner=(identity_reader or guard.read_identity)(os.getpid())
    return write(Path(spec.cwd)/'normal-reference-claim.json',{'job_id':spec.job_id,
        'guardian':{k:getattr(owner,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')},
        'approval_sha256':spec.command.training_approval_pin[1]})

def require_claim(spec,*,guard):
    validate_approval(spec,guard=guard);claim=json.loads(read(Path(spec.cwd)/'normal-reference-claim.json'))
    actual=guard.read_identity(claim['guardian']['pid'])
    require(claim['job_id']==spec.job_id and claim['approval_sha256']==spec.command.training_approval_pin[1]
            and claim['guardian']=={k:getattr(actual,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')}
            and actual.uid==1015 and actual.cwd==spec.cwd,'exact_live_guardian_claim');return claim

def run_entrypoint(spec,*,guard,torch,protocol):
    entered=time.monotonic();validate_approval(spec,guard=guard);out=Path(spec.cwd);pins=dict(spec.command.readonly_file_pins)
    profile=validate_profile(spec,guard=guard);request=json.loads(read(out/'normal-reference-request.json',pins[str(out/'normal-reference-request.json')]))
    rows=json.loads(read(out/'label-free-inputs.json',request['inputs_sha256']))['samples']
    binding=json.loads(read(out/'quiescence-binding.json'));protocol.binding(binding)
    own=guard.read_identity(os.getpid());guardian=guard.read_identity(binding['guardian_key'][0])
    require(own.pid==own.pgid and own.uid==guardian.uid==1015 and own.cwd==guardian.cwd==spec.cwd
            and own.cgroup==guardian.cgroup and list(guardian.key)==binding['guardian_key']
            and binding['worker']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')}
            and binding['job_id']==spec.job_id and binding['gpu_uuid']==spec.gpu_uuid
            and binding['policy_sha256']==spec.policy.fingerprint,'exact_worker_guardian_binding')
    def quiet_write(name,value):return guard._quiescence_write_once(spec,name,value,producer='worker')
    def optional(name):
        try:return json.loads(read(out/name))
        except FileNotFoundError:return None
    pacer=protocol.WorkerPacer(binding,write_once=quiet_write,read_optional=optional,synchronize=torch.cuda.synchronize)
    def boundary(stage='training',force=False):
        if (out/'STOP').exists():raise ValueError('DINO_7B_SURFACE_owned_STOP')
        pacer.boundary(stage,force=force)
    base={'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'state':'failed','cohort_sha256':COHORT_SHA,
          'request_sha256':pins[str(out/'normal-reference-request.json')],'profile_sha256':request['profile_sha256'],
          'role_attempts':dict.fromkeys(COUNTS,0),'role_model_forwards_completed':dict.fromkeys(COUNTS,0),
          'role_features_completed':dict.fromkeys(COUNTS,0),'role_photos_completed':dict.fromkeys(COUNTS,0),
          'active_photo':None,'reference_tile_chunks':[],'reference_images':[],'scored_images':[],
          'input_pixel_digest_kind':'SHA256_RGB_colon2448x2048_colon_pixels',
          'reference_sampling':'i*36863//4095;i0..4095;row_major_tile_then_token',
          'bank':None,'cutoff':None,'new_optimizer_updates':0,'prior_detection_head_loaded':False,
          'scores_are_probabilities':False,'source_pre_post_verified':False,'no_more_GPU_launches':False,
          'worker':{k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')}}
    model=bank=photo=None;lease_after=None
    try:
        boundary('initializing',True);boundary('cpu_maintenance',True)
        loader=module(out/'fixed-offline-loader.py',LOADER_SHA,'_Surface7B_loader')
        identity=module(out/'asset-identity.py',IDENTITY_SHA,'_Surface7B_asset_identity')
        proof=json.loads(read(out/'asset-identity.json',request['asset_identity_sha256']))
        import numpy as np,transformers,safetensors,PIL
        from PIL import Image
        site=Path(spec.command.runtime_registration.root)/'site'
        for mod,version in ((torch,'2.9.1+cu128'),(transformers,'4.56.0'),(safetensors,'0.8.0')):
            require(Path(mod.__file__).resolve().is_relative_to(site) and mod.__version__==version,'pinned_loaded_runtime_origin')
        require(Path(np.__file__).resolve().is_relative_to(site) and Path(PIL.__file__).resolve().is_relative_to(site),'numpy_PIL_origin')
        torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        torch.backends.cudnn.benchmark=False
        with identity.retain_previous(loader,proof['asset_dir'],proof,monitor=lambda:boundary('cpu_maintenance')) as lease:
            boundary('initializing',True)
            model,load=loader.load_7B(torch,transformers,safetensors,proof['asset_dir'],lease=lease,monitor=lambda:boundary('initializing'))
            model.to('cuda').eval().requires_grad_(False)
            parameter_versions=[p._version for p in model.parameters()]
            base['official_loader_evidence']=load
            mean=torch.tensor([.485,.456,.406],device='cuda').reshape(1,3,1,1)
            std=torch.tensor([.229,.224,.225],device='cuda').reshape(1,3,1,1)
            bankpath=out/'bank.f32';bank_hash=hashlib.sha256();bank_handle=None
            try:
                bank_handle=bankpath.open('xb');os.chmod(bankpath,0o600)
                boundary('training',True)
                with torch.inference_mode():
                    for row_index,row in enumerate(rows):
                        boundary();role=row['role'];started=time.monotonic()
                        before=Path(row['image_path']).lstat();encoded=Path(row['image_path']).read_bytes()
                        require(key(before)==key(Path(row['image_path']).lstat()) and digest(encoded)==row['image_sha256'],'image_identity')
                        with Image.open(io.BytesIO(encoded)) as im:
                            require(im.mode=='RGB' and im.size==(2448,2048),'native_RGB2448x2048');photo=im.copy()
                        require(digest(b'RGB:2448x2048:'+photo.tobytes())==row['decoded_pixel_sha256'],'native_prefixed_pixel_identity')
                        del encoded
                        evidence={k:row[k] for k in ('role','sample_id','image_sha256','decoded_pixel_sha256')}
                        base['active_photo']=evidence|{'tiles_completed':0,'tiles':[]}
                        if role=='DEV':require(base['cutoff'] is not None,'complete_CAL_before_DEV')
                        for tile_index,crop_xyxy in enumerate(CROPS):
                            boundary()
                            with photo.crop(crop_xyxy) as tile:pixels=tile.tobytes()
                            tile_pixel_sha=digest(pixels)
                            value=torch.frombuffer(bytearray(pixels),dtype=torch.uint8).reshape(1024,1024,3).permute(2,0,1).unsqueeze(0).to('cuda',dtype=torch.float32)
                            value=((value/255-mean)/std).to(dtype=torch.bfloat16)
                            del pixels
                            base['role_attempts'][role]+=1;require(sum(base['role_attempts'].values())<=1152,'finite_forward_budget')
                            output=model(pixel_values=value).last_hidden_state;torch.cuda.synchronize()
                            base['role_model_forwards_completed'][role]+=1
                            require(tuple(output.shape)==(1,4101,4096) and torch.isfinite(output).all().item(),'official_last_patch4096features')
                            features=torch.nn.functional.normalize(output[0,5:,:].float(),p=2,dim=-1,eps=1e-12)
                            require(torch.isfinite(features).all().item() and (features.norm(dim=-1)>0).all().item(),'finite_nonzero_features')
                            cpu=features.cpu().contiguous();data=cpu.numpy().astype('<f4',copy=False).tobytes()
                            tile_evidence={'tile_index':tile_index,'crop_xyxy':list(crop_xyxy),
                                'tile_decoded_RGB_sha256':tile_pixel_sha,'normalized_features_sha256':digest(data)}
                            boundary()
                            if role=='REF':
                                indices=[index-tile_index*4096 for index in SELECTION_INDICES if index//4096==tile_index]
                                selected=cpu.index_select(0,torch.tensor(indices,dtype=torch.long)).contiguous()
                                selected_data=selected.numpy().astype('<f4',copy=False).tobytes()
                                cache=out/f'ref-{row_index:03d}-tile{tile_index:02d}.f32'
                                cache_pin=write_bytes(cache,selected_data)
                                tile_evidence['selected_reference_chunk']=cache_pin|{'shape':[len(indices),4096],
                                    'dtype':'float32','byte_order':'little','format':'raw_FP32_little_endian_row_major'}
                                base['reference_tile_chunks'].append(evidence|tile_evidence)
                                bank_handle.write(selected_data);bank_hash.update(selected_data)
                                del selected,selected_data
                            else:
                                require(bank is not None,'complete_reference_before_CAL')
                                boundary();nearest=torch.full((4096,),-math.inf,device='cuda')
                                for start in range(0,BANK_SHAPE[0],CHUNK):
                                    boundary();chunk=torch.from_numpy(np.array(bank[start:start+CHUNK],copy=True)).to('cuda')
                                    similarities=features@chunk.T;nearest=torch.maximum(nearest,similarities.max(dim=1).values)
                                    del similarities,chunk
                                distances=(1-nearest).clamp_min(0);score=float(distances.max().item())
                                require(math.isfinite(score) and torch.isfinite(distances).all().item(),'finite_patch_distances')
                                boundary()
                                row_result=evidence|tile_evidence|{'image_score':score,'patch_map_shape':[64,64],
                                    'patch_map':distances.reshape(64,64).cpu().tolist()}
                                map_pin=write(out/f'patch-map-{len(base["scored_images"]):03d}-tile{tile_index:02d}.json',row_result)
                                tile_evidence.update(image_score=score,patch_map=map_pin)
                                del distances,nearest
                            base['active_photo']['tiles'].append(tile_evidence)
                            base['active_photo']['tiles_completed']+=1
                            base['role_features_completed'][role]+=1
                            atomic_progress(out/'progress.json',{'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,
                                'cohort_sha256':COHORT_SHA,'profile_sha256':request['profile_sha256'],
                                'role_model_forwards_completed':base['role_model_forwards_completed'],
                                'role_photos_completed':base['role_photos_completed'],
                                'active_photo':{k:base['active_photo'][k] for k in ('role','sample_id','tiles_completed')},
                                'completed_REF_tile_chunks':len(base['reference_tile_chunks']),
                                'completed_scored_photos':len(base['scored_images'])})
                            del value,output,features,cpu,data
                        photo.close();photo=None
                        tiles=base['active_photo']['tiles']
                        aggregate=digest(canonical([tile['normalized_features_sha256'] for tile in tiles]))
                        if role=='REF':
                            base['reference_images'].append(evidence|{'tiles':tiles,'normalized_features_sha256':aggregate,
                                'feature_digest_kind':'SHA256_canonical_nine_tile_feature_SHA_list'})
                            if len(base['reference_images'])==32:
                                bank_handle.flush();os.fsync(bank_handle.fileno());bank_handle.close();bank_handle=None
                                require(bankpath.stat().st_size==BANK_BYTES,'exact2GiB_selected_reference_bank')
                                base['bank']={'path':str(bankpath),'sha256':bank_hash.hexdigest(),'bytes':BANK_BYTES,
                                    'shape':list(BANK_SHAPE),'format':'raw_FP32_little_endian_row_major','dtype':'float32',
                                    'byte_order':'little','stat_key':key(bankpath.lstat())}
                                bank=np.memmap(bankpath,dtype='<f4',mode='r',shape=BANK_SHAPE)
                        else:
                            score=max(tile['image_score'] for tile in tiles)
                            base['scored_images'].append(evidence|{'normalized_features_sha256':aggregate,
                                'feature_digest_kind':'SHA256_canonical_nine_tile_feature_SHA_list',
                                'image_score':score,'is_defect':score>base['cutoff'] if role=='DEV' else None,'tiles':tiles})
                            if role=='CAL' and len(base['scored_images'])==64:
                                base['cutoff']=max(v['image_score'] for v in base['scored_images'])
                        base['role_photos_completed'][role]+=1;base['active_photo']=None
                        base['last_photo_seconds']=time.monotonic()-started
                require(base['role_attempts']==base['role_model_forwards_completed']==base['role_features_completed']==TILE_COUNTS
                        and base['role_photos_completed']==COUNTS,'all128photos_1152tiles_complete')
            finally:
                if bank_handle is not None:bank_handle.close()
                if bank is not None:bank._mmap.close();bank=None
            require(key(bankpath.lstat())==base['bank']['stat_key'],'closed_reference_bank_identity')
            require([p._version for p in model.parameters()]==parameter_versions and all(not p.requires_grad and p.grad is None for p in model.parameters()),'frozen_model')
            base['cuda_peak_allocated_bytes']=torch.cuda.max_memory_allocated();base['cuda_peak_reserved_bytes']=torch.cuda.max_memory_reserved()
            del model;model=None;torch.cuda.empty_cache();boundary('cpu_maintenance',True)
            lease_after=identity.verify_after(loader,lease,monitor=lambda:boundary('cpu_maintenance'))
            base.update(state='complete',source_pre_post_verified=True,asset_FD_proof=lease_after)
    except Exception as error:
        base.update(error_type=type(error).__name__,error=str(error)[:512])
    finally:
        if photo is not None:photo.close()
        model=None;bank=None
        if torch.cuda.is_initialized():
            base['cuda_peak_allocated_bytes']=torch.cuda.max_memory_allocated();base['cuda_peak_reserved_bytes']=torch.cuda.max_memory_reserved();torch.cuda.empty_cache()
        try:boundary('training',True)
        except Exception as error:
            base.update(state='failed',completion_handshake_error_type=type(error).__name__,completion_handshake_error=str(error)[:256])
        base['pacing']=pacer.evidence();base['elapsed_seconds']=time.monotonic()-entered
        base['no_more_GPU_launches']=True
        quiet_write('quiescence-compute-finished.json',{'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1',
                    'binding':binding,'last_release':base['pacing']['last_release'],'no_more_gpu_launches':True})
        write(out/'normal-reference-result.json',base)
    return 0 if base['state']=='complete' else 1
