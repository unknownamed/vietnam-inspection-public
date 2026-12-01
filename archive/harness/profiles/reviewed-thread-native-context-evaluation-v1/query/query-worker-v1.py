"""Fixed original7B+existingD10 head transfer:32 native9 frames, prediction-only context25 types. No GT/fit."""
from __future__ import annotations
import hashlib,io,json,os,sys,time
from pathlib import Path
from types import ModuleType

SCOPE='Thread_native47_context_head_original7B_native9_then_prediction_context25_type_v1'
LOADER_SHA='2f5ce23511552718505b9e44c423a9fdd1d507914ff0b4cf3724966e4a1756d2'
IDENTITY_SHA='bdb100503549d282eff8ef82ed8283b7d54e46cbf595191e37a3f3e82a969148'
CONTRACT_SHA='4b9a26d3282a83e4bcd00acd5089eef994793450b975c23f0b98d3d3f678db23'
ARCH_SHA='6e81de6ba3b0991cf81fc78d3508411c40824fbb6cf64c56b504fdc37d7a1603'
OLD_HEAD_SHA='86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4'
PLAN_SHA='a7aa89901908dc4b747ce1006abd6906ad1a6fa0936f7a81a4e8f7b7de18bc93'
FEATURE_RECIPE='FP32_L2_final4096_patch4096vector_original_preprocess'

def require(ok,code):
    if ok is not True:raise ValueError('surface_native_grid45_'+code)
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
def write(path,v):
    raw=canonical(v)
    if Path(path).name=='image-feature-result.json':require(len(raw)<=12*1024**2,'final_metadata12MiB_bound')
    return write_raw(path,raw)
def configure_quiet_timing(protocol):
    require(protocol.PURPOSE=='selected_gpu_cuda_drained_quiet_window_v2' and (protocol.QUIET_SECONDS,protocol.SAMPLE_GAP_SECONDS,protocol.BURST_SECONDS)==(2.1,.5,4.),'quiet_protocol')
    protocol.SETTLE_SECONDS=2.6;protocol.RELEASE_WAIT_SECONDS=7.
TYPE_CORE_SHA='d7640ed288300e67369cfdf0acca307766203ceb556e13f4428a7813a2e8f9fd'
GEOMETRY_SHA='25129b1d3b69a694c7838b62c572ddd7749094d0ea833e330ed37a0f7a7e9334'
LEGACY_SHA='bb78e764cfdf99b578c943f41301f566bc263bf24637f061c3a705e631cb7b65'
INPUT_SHA='cb3e740abdb650ce9cc068ade323111aee277f37a9bf9bf3d5879386815ee45b'
def validate_profile(spec,*,guard):
    p=json.loads(read(*spec.command.quiescence_profile_pin));pins=dict(spec.command.readonly_file_pins)
    require(p['purpose']==SCOPE and p['gpu_uuid']==spec.gpu_uuid and p['policy_sha256']==spec.policy.fingerprint and p['worker_sha256']==spec.command.entrypoint_sha256 and p['protocol_sha256']==guard.QUIESCENCE_PROTOCOL_SHA256,'exact_profile')
    require(p['maximum_model_forwards']==448 and p['detector_forwards']==288 and p['maximum_type_forwards']==160 and p['total_wall_limit_seconds'] is None and p['head_optimizer_updates']==p['backbone_optimizer_updates']==0 and p['reference_bank_recomputed'] is False,'finite288_plus_max160_no_fitting')
    require(p['private_memory_max_bytes']==p['private_memory_high_bytes']==40*1024**3 and p['assigned_CPU_affinity']==[0,1,2,3] and p['Torch_threads']==4 and p['private_disk_reserve_bytes']==32*1024**3,'same_owned_resource_profile')
    contract=module(spec.cwd+'/t6-contract.py',CONTRACT_SHA,'_native47_profile_contract');data=json.loads(read(spec.cwd+'/closed-native-head-CAL.json',pins.get(spec.cwd+'/closed-native-head-CAL.json')));bound=contract.bind_model_data(data)
    require(p['closed_model_data_sha256']==pins.get(spec.cwd+'/closed-native-head-CAL.json') and p['head_checkpoint_sha256']==bound.HEAD_SHA and p['head_state_SHA']==bound.HEAD_STATE_SHA and p['cutoff']==bound.CUT,'closed_head_data_profile')
    for name,digest_ in [('fixed-offline-loader.py',LOADER_SHA),('asset-identity.py',IDENTITY_SHA),('t6-contract.py',CONTRACT_SHA),('final-head200.pt',bound.HEAD_SHA),('residual-head.py',ARCH_SHA),('original-head-math.py',OLD_HEAD_SHA),('type-core.py',TYPE_CORE_SHA),('signed-geometry-binding.py',LEGACY_SHA),('native-geometry.py',GEOMETRY_SHA)]:require(pins.get(spec.cwd+'/'+name)==digest_,'fixed_model_math_source')
    require(p['plan_sha256']==PLAN_SHA and p['original_inputs_sha256']==INPUT_SHA,'fixed_before_outputs')
    return p
def validate_approval(spec,*,guard,monitor=None):
    p=validate_profile(spec,guard=guard);pins=dict(spec.command.readonly_file_pins);a=json.loads(read(*spec.command.training_approval_pin,limit=65536))
    require(a=={'schema_version':1,'purpose':SCOPE,'training_run_id':spec.job_id,'chunk_index':0,'request_sha256':pins.get(spec.cwd+'/image-feature-request.json')},'approval')
    r=json.loads(read(spec.cwd+'/image-feature-request.json',a['request_sha256']))
    require(r['purpose']==SCOPE and r['job_id']==spec.job_id and r['profile_sha256']==spec.command.quiescence_profile_pin[1] and r['input_source_sha256']==INPUT_SHA and r['inputs_sha256']==pins.get(spec.cwd+'/label-free-inputs.json') and r['asset_identity_sha256']==pins.get(spec.cwd+'/asset-identity.json'),'request')
    source=json.loads(read(spec.cwd+'/original-feature-inputs.json',INPUT_SHA));contract=module(spec.cwd+'/t6-contract.py',CONTRACT_SHA,'_T6_contract');expected=contract.validate_inputs(source);rows=json.loads(read(spec.cwd+'/label-free-inputs.json',r['inputs_sha256']))['samples'];require(len(rows)==32,'exact32')
    for row,want in zip(rows,expected):
        require(all(row[k]==v for k,v in want.items() if k!='image') and all(row['image'][k]==v for k,v in want['image'].items()) and set(row['image'])==set(want['image'])|{'image_path'} and row['image']['image_path']=='/tmp/mnc-harness-1015/00000000-0000-4000-8000-9869436c4996/image-'+row['image']['image_sha256']+'.png' and pins.get(row['image']['image_path'])==row['image']['image_sha256'],'neutral32_original_RGB_only')
    require(not any('local-only' in path or 'annotation' in path or 'GT27' in path for path in pins),'no_worker_GT_documents')
    if monitor is not None and (Path(spec.cwd)/'image-feature-result.json').exists():
        result=json.loads(read(Path(spec.cwd)/'image-feature-result.json',limit=12*1024**2));require(result['job_id']==spec.job_id and result['source_pre_post_verified'] is result['no_more_GPU_launches'] is True,'closed_result')
    return a
def claim_chunk(spec,approval,*,guard,identity_reader=None):
    validate_approval(spec,guard=guard);own=(identity_reader or guard.read_identity)(os.getpid())
    return write(Path(spec.cwd)/'image-feature-claim.json',{'job_id':spec.job_id,'guardian':{k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')},'approval_sha256':spec.command.training_approval_pin[1]})
def require_claim(spec,*,guard):
    validate_approval(spec,guard=guard);c=json.loads(read(Path(spec.cwd)/'image-feature-claim.json'));own=guard.read_identity(c['guardian']['pid'])
    require(c['job_id']==spec.job_id and c['approval_sha256']==spec.command.training_approval_pin[1]
        and c['guardian']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')}
        and own.uid==1015 and own.cwd==spec.cwd,'live_guardian_claim');return c
def run_entrypoint(spec,*,guard,torch,protocol):
    entered=time.monotonic();validate_approval(spec,guard=guard);out=Path(spec.cwd);pins=dict(spec.command.readonly_file_pins)
    profile=validate_profile(spec,guard=guard);request=json.loads(read(out/'image-feature-request.json',pins[str(out/'image-feature-request.json')]))
    rows=json.loads(read(out/'label-free-inputs.json',request['inputs_sha256']))['samples']
    binding=json.loads(read(out/'quiescence-binding.json'));protocol.binding(binding)
    own=guard.read_identity(os.getpid());guardian=guard.read_identity(binding['guardian_key'][0])
    require(own.pid==own.pgid and own.uid==guardian.uid==1015 and own.cwd==guardian.cwd==spec.cwd
        and own.cgroup==guardian.cgroup and list(guardian.key)==binding['guardian_key']
        and binding['worker']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')}
        and binding['job_id']==spec.job_id and binding['gpu_uuid']==spec.gpu_uuid
        and binding['policy_sha256']==spec.policy.fingerprint,'worker_guardian_binding')
    def quiet_write(name,value):return guard._quiescence_write_once(spec,name,value,producer='worker')
    def optional(name):
        try:return json.loads(read(out/name))
        except FileNotFoundError:return None
    pacer=protocol.WorkerPacer(binding,write_once=quiet_write,read_optional=optional,synchronize=torch.cuda.synchronize)
    def boundary(stage='training',force=False):
        require(not (out/'STOP').exists(),'STOP')
        require(os.statvfs(out).f_bavail*os.statvfs(out).f_frsize>=32*1024**3,'disk_reserve')
        pacer.boundary(stage,force=force)
    base={'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'cohort_sha256':profile['cohort_sha256'],'state':'failed','images':[],'photos':[],'type_features':[],'role_attempts':{'DETECT':0,'TYPE':0},'role_model_forwards_completed':{'DETECT':0,'TYPE':0},'detector_headcalls':0,'type_headcalls':0,'total_model_forwards':0,'new_optimizer_updates':0,'backbone_optimizer_updates':0,'labels_loaded':False,'GT_used_for_predictions':False,'local_only_GT_uploaded':False,'source_pre_post_verified':False,'no_more_GPU_launches':False,'worker':{k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')},'query_photos':32,'Torch_threads':4,'assigned_CPU_affinity':[0,1,2,3],'feature_payload_export_bytes':0,'map_output_bytes':0}
    model=None;cached=None;source_fd=None
    try:
        boundary('initializing',True)
        loader=module(out/'fixed-offline-loader.py',LOADER_SHA,'_native_grid_loader')
        identity=module(out/'asset-identity.py',IDENTITY_SHA,'_native_grid_identity')
        proof=json.loads(read(out/'asset-identity.json',request['asset_identity_sha256']))
        import numpy as np,transformers,safetensors,PIL
        from PIL import Image
        site=Path(spec.command.runtime_registration.root)/'site'
        for mod,version in ((torch,'2.9.1+cu128'),(transformers,'4.56.0'),(safetensors,'0.8.0')):
            require(Path(mod.__file__).resolve().is_relative_to(site) and mod.__version__==version,'runtime_origin')
        require(Path(np.__file__).resolve().is_relative_to(site) and Path(PIL.__file__).resolve().is_relative_to(site),'numpy_PIL_origin')
        require(sorted(os.sched_getaffinity(0))==[0,1,2,3],'assigned_CPU_affinity');torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False;torch.backends.cudnn.benchmark=False
        with identity.retain_previous(loader,proof['asset_dir'],proof,monitor=lambda:boundary('cpu_maintenance')) as lease:
            model,load=loader.load_7B(torch,transformers,safetensors,proof['asset_dir'],lease=lease,monitor=lambda:boundary('initializing'))
            model.to('cuda').eval().requires_grad_(False);versions=[p._version for p in model.parameters()];base['official_loader_evidence']=load
            mean=torch.tensor([.485,.456,.406],device='cuda').reshape(1,3,1,1);std=torch.tensor([.229,.224,.225],device='cuda').reshape(1,3,1,1)
            data=json.loads(read(out/'closed-native-head-CAL.json',pins[str(out/'closed-native-head-CAL.json')]));contract=module(out/'t6-contract.py',CONTRACT_SHA,'_SurfaceQuery9_runtime_contract').bind_model_data(data)
            old=module(out/'original-head-math.py',OLD_HEAD_SHA,'_SurfaceQuery9_head_math')
            cp=torch.load(io.BytesIO(read(out/'final-head200.pt',contract.HEAD_SHA,limit=4*1024**2)),map_location='cpu',weights_only=True)
            require(cp['step']==200 and cp['architecture_source_sha256']==ARCH_SHA and cp['parameter_count']==135233,'frozen_final200_checkpoint')
            require(cp['trial']=='residual_MLP32_GT_equalweight_Thread_native5006_replace_crop3046_normal8_retained' and cp['positive_rows']==7801 and cp['negative_rows']==34560 and cp['positive_GT_group_count']==76 and cp['optimizer_row_forward_exposures']==8472200 and cp['inputs_sha256']==data['training_inputs_sha256'] and cp['plan_sha256']==data['training_plan_sha256'] and cp['row_weights_SHA']==data['row_weights_SHA'],'native47_checkpoint_training_provenance')
            with torch.random.fork_rng(devices=[]):head=module(out/'residual-head.py',ARCH_SHA,'_SurfaceQuery9_residual').make_model(torch)
            head.load_state_dict(cp['model_state'],strict=True);head.eval().requires_grad_(False)
            trainmean=cp['TRAIN_mean'];trainstd=cp['TRAIN_population_std_floor1e6']
            import struct
            require(tuple(trainmean.shape)==tuple(trainstd.shape)==(4096,) and trainmean.dtype==trainstd.dtype==torch.float32
                and bool(torch.isfinite(trainmean).all()) and bool(torch.isfinite(trainstd).all()) and bool((trainstd>=1e-6).all())
                and digest(struct.pack('<8192f',*trainmean.tolist(),*trainstd.tolist()))==contract.STATS_SHA
                and old.fingerprint(head)==contract.HEAD_STATE_SHA,'same_frozen_head_statistics')
            typecore=module(out/'type-core.py',TYPE_CORE_SHA,'_T6_type_state_math');typecp=torch.load(io.BytesIO(read(out/'type-head200.pt',contract.TYPE_SHA,limit=1024**2)),map_location='cpu',weights_only=True)
            require(typecp['step']==200 and typecp['TRAIN_only'] is True and typecp['source_type_codes']==contract.TYPES and typecp['feature_recipe']==typecore.RECIPE and typecore._state_sha(torch,typecp['head'])==contract.TYPE_STATE_SHA,'fixed_T2_type_checkpoint')
            typestate=typecp['head'];del typecp
            legacy=module(out/'signed-geometry-binding.py',LEGACY_SHA,'_T6_signed_geometry');geometry=legacy.logit_geometry(read(out/'native-geometry.py',GEOMETRY_SHA))
            base.update(head_checkpoint_sha256=contract.HEAD_SHA,head_state_SHA=contract.HEAD_STATE_SHA,fixed_statistics_SHA=contract.STATS_SHA,cutoff=contract.CUT,type_checkpoint_sha256=contract.TYPE_SHA,type_head_state_SHA=contract.TYPE_STATE_SHA,type_codes=contract.TYPES,original_body_unadapted=True)
            for row in rows:
                boundary();ordinal=row['ordinal'];p=Path(row['image']['image_path']);before=p.lstat();require(p.is_file() and not p.is_symlink() and before.st_uid==1015 and before.st_nlink==1 and before.st_mode&0o777==0o600 and 0<before.st_size<=16*1024**2,'private_neutral_original_PNG')
                source_fd=os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb')
                def photo_FD():require(key(os.fstat(source_fd.fileno()))==key(before)==key(p.lstat()),'retained_photo_FD')
                photo_FD();raw=source_fd.read(16*1024**2+1);photo_FD();require(digest(raw)==row['image']['image_sha256'],'original_encoded_SHA')
                with Image.open(io.BytesIO(raw)) as im:
                    require(im.format=='PNG' and im.mode=='RGB' and im.size==(2448,2048) and getattr(im,'n_frames',1)==1 and im.getexif().get(274) in (None,1),'canonical_original_RGB');cached=im.copy()
                require(digest(b'RGB:2448x2048:'+cached.tobytes())==row['image']['decoded_pixel_sha256'],'original_RGB_SHA');del raw
                grids=[];tile_maps=[]
                for ti,tile in enumerate(contract.GRID):
                    boundary();photo_FD()
                    with cached.crop(tuple(tile)) as crop:pixels=crop.tobytes()
                    pixelsha=digest(b'RGB:1024x1024:'+pixels);value=torch.frombuffer(bytearray(pixels),dtype=torch.uint8).reshape(1024,1024,3).permute(2,0,1).unsqueeze(0).to('cuda',dtype=torch.float32);value=((value/255-mean)/std).to(torch.bfloat16)
                    base['role_attempts']['DETECT']+=1;require(base['role_attempts']['DETECT']<=288,'finite_detector288')
                    with torch.inference_mode():
                        output=model(pixel_values=value).last_hidden_state;torch.cuda.synchronize();require(tuple(output.shape)==(1,4101,4096) and bool(torch.isfinite(output).all()),'detector4096patches');features=torch.nn.functional.normalize(output[0,5:,:].float(),p=2,dim=-1,eps=1e-12);require(bool(torch.isfinite(features).all()) and bool((features.norm(dim=-1)>0).all()),'detector_unit_features');cpu=features.cpu().contiguous();feature_sha=digest(cpu.numpy().astype('<f4',copy=False).tobytes());logits=old.score(torch,cpu,head,trainmean,trainstd)
                    photo_FD();base['role_model_forwards_completed']['DETECT']+=1;base['detector_headcalls']+=1;grid=logits.reshape(64,64).tolist();grids.append(grid)
                    evidence={'schema_version':1,'purpose':'Surface_native64grid_supervised_patch_logits_v1','job_id':spec.job_id,'role':'QUERY','sample_id':row['sample_id'],'photo_ordinal':ordinal,'tile_index':ti,'crop_xyxy':tile,'image_score':float(logits.max()),'patch_map':grid,'patch_shape':[64,64],'tile_decoded_pixel_sha256':pixelsha,'patch_normalized_features_sha256':feature_sha,'confidence':None,'defect_type':None,'head_checkpoint_sha256':contract.HEAD_SHA}
                    mr=write(out/('T6-map-%02d-%02d.json'%(ordinal,ti)),evidence);base['map_output_bytes']+=mr['bytes'];require(base['map_output_bytes']<=33554432,'map_output_bound')
                    saved={k:v for k,v in evidence.items() if k!='patch_map'};saved.update(patch_map=mr,remote_FD_identity=key(Path(mr['path']).lstat()));base['images'].append(saved);tile_maps.append(dict(tile_index=ti,patch_map=mr,image_score=evidence['image_score'],tile_decoded_pixel_sha256=pixelsha));del pixels,value,output,features,cpu,logits;boundary()
                components=geometry.components_from_maps(grids,contract.CUT);native=[dict(c,prediction_index=j,type_code=None,source_type_id=None,typing_status='not_selected_common5',probability=None,confidence=None,raw_logits=None) for j,c in enumerate(components[:200])];selected=list(range(min(5,len(native))))
                for j in selected:
                    boundary();photo_FD();box=contract.context_box([2448,2048],native[j]['bbox'])
                    with cached.crop(tuple(box)) as crop:
                        nativecropSHA=digest(crop.tobytes())
                        with crop.resize((512,512),Image.Resampling.BICUBIC) as resized:pixels=resized.tobytes()
                    require(PIL.__version__=='12.3.0','same_Pillow_BICUBIC');pixelsha=digest(pixels);value=torch.frombuffer(bytearray(pixels),dtype=torch.uint8).reshape(512,512,3).permute(2,0,1).unsqueeze(0).to('cuda',dtype=torch.float32);value=((value/255-mean)/std).to(torch.bfloat16)
                    base['role_attempts']['TYPE']+=1;require(base['role_attempts']['TYPE']<=160,'finite_type160')
                    with torch.inference_mode():
                        output=model(pixel_values=value).last_hidden_state;torch.cuda.synchronize();require(tuple(output.shape)==(1,1029,4096) and bool(torch.isfinite(output).all()),'type1024patches');features=torch.nn.functional.normalize(output[0,5:,:].float(),p=2,dim=-1,eps=1e-12);require(bool(torch.isfinite(features).all()) and bool((features.norm(dim=-1)>0).all()),'type_unit_patches');mean_raw=features.mean(dim=0);require(bool(torch.isfinite(mean_raw).all()) and mean_raw.norm().item()>0,'nonzero_type_mean');vector=torch.nn.functional.normalize(mean_raw,p=2,dim=0,eps=1e-12).cpu().contiguous();feature=vector.numpy().astype('<f4',copy=False).tobytes();scores=torch.nn.functional.linear(vector.reshape(1,4096),typestate['weight'],typestate['bias'])[0].tolist()
                    require(len(scores)==2 and all(__import__('math').isfinite(v) for v in scores),'finite_CPU_type_logits');photo_FD();base['role_model_forwards_completed']['TYPE']+=1;base['type_headcalls']+=1;klass=0 if scores[0]>=scores[1] else 1
                    fr=write_raw(out/('T6-type-%02d-%d.f32'%(ordinal,j)),feature);tf={'photo_ordinal':ordinal,'sample_id':row['sample_id'],'prediction_index':j,'context_xyxy':box,'feature':fr,'remote_FD_identity':key(Path(fr['path']).lstat()),'type_code':contract.TYPES[klass],'source_type_id':klass,'raw_logits':scores,'resized_raw_RGB_sha256':pixelsha,'native_crop_raw_RGB_sha256':nativecropSHA};base['type_features'].append(tf);base['feature_payload_export_bytes']+=len(feature);native[j].update(typing_status='typed',type_code=contract.TYPES[klass],source_type_id=klass,raw_logits=scores,context_xyxy=box,type_feature=fr,resized_raw_RGB_sha256=pixelsha)
                    del pixels,value,output,features,mean_raw,vector,feature;boundary()
                score=max(x['image_score'] for x in tile_maps);require(bool(components) is (score>contract.CUT),'same_strict_MAX_components')
                photo={'ordinal':ordinal,'sample_id':row['sample_id'],'image_sha256':row['image']['image_sha256'],'decoded_pixel_sha256':row['image']['decoded_pixel_sha256'],'native_size':[2448,2048],'cutoff':contract.CUT,'image_score':score,'is_defect':score>contract.CUT,'raw_component_count':len(components),'raw_components':components,'native_predictions':native,'common5_prediction_indices':selected,'native_truncated':max(0,len(components)-200),'typing_truncated':max(0,len(native)-5),'tile_maps':tile_maps,'source_image_FD_identity':key(before),'GT_used_for_predictions':False};base['photos'].append(photo);write(out/('T6-photo-%02d-complete.json'%ordinal),photo);photo_FD();source_fd.close();source_fd=None;cached.close();cached=None;del grids;boundary()
            n=base['role_model_forwards_completed']['TYPE'];require(base['role_attempts']==base['role_model_forwards_completed']=={'DETECT':288,'TYPE':n} and 0<=n<=160 and base['detector_headcalls']==288 and base['type_headcalls']==len(base['type_features'])==n and len(base['photos'])==32 and len(base['images'])==288 and base['feature_payload_export_bytes']==n*16384,'closed32_prediction_stage')
            require(old.fingerprint(head)==contract.HEAD_STATE_SHA and typecore._state_sha(torch,typestate)==contract.TYPE_STATE_SHA and all(not p.requires_grad and p.grad is None for p in head.parameters()) and [p._version for p in model.parameters()]==versions and all(not p.requires_grad and p.grad is None for p in model.parameters()),'frozen_original_backbone_and_both_heads')
            base['total_model_forwards']=288+n;model=None;torch.cuda.empty_cache();boundary('cpu_maintenance',True);base['asset_FD_proof']=identity.verify_after(loader,lease,monitor=lambda:boundary('cpu_maintenance'));base.update(state='complete',source_pre_post_verified=True)
    except Exception as error:base.update(error_type=type(error).__name__,error=str(error)[:512])
    finally:
        model=None
        if source_fd is not None:source_fd.close()
        if cached is not None:cached.close()
        if torch.cuda.is_initialized():torch.cuda.empty_cache();base['cuda_peak_allocated_bytes']=torch.cuda.max_memory_allocated();base['cuda_peak_reserved_bytes']=torch.cuda.max_memory_reserved()
        try:boundary('training',True)
        except Exception as error:base.update(state='failed',completion_handshake_error_type=type(error).__name__)
        base['total_model_forwards']=sum(base['role_model_forwards_completed'].values());base['pacing']=pacer.evidence();base['elapsed_seconds']=time.monotonic()-entered;base['no_more_GPU_launches']=True
        quiet_write('quiescence-compute-finished.json',{'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':binding,'last_release':base['pacing']['last_release'],'no_more_gpu_launches':True});write(out/'image-feature-result.json',base)
    return 0 if base['state']=='complete' else 1
