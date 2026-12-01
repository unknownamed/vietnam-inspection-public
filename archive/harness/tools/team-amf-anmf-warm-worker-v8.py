"""One owned S14/head, same-forward original392 component types; no caller code."""
from pathlib import Path
from uuid import UUID
import argparse,hashlib,io,json,math,os,sys,time
SOURCE_ROOT=Path(__file__).resolve().parents[1]
LOAD_COUNTS={'backbone_load_count':0,'head_load_count':0,'model_bundle_load_count':0}
WORKER_STAGE='bootstrap'
LAST_LEASE_OBSERVATION=None

def require(ok,code):
    if not ok:raise ValueError('team_warm_worker_'+code)
def identity(p):
    s=Path(p).stat();return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink,getattr(s,'st_file_attributes',0)]
def load(ref,limit=128*1024**2):
    p=Path(ref['path']);require(p.resolve().is_relative_to(SOURCE_ROOT),'fixed_project_source_or_payload');before=identity(p)
    require(p.is_file() and not p.is_symlink() and not p.is_junction() and before[5]==1 and 0<ref['bytes']==before[2]<=limit,'bounded_regular_pin')
    raw=p.read_bytes();require(identity(p)==before and hashlib.sha256(raw).hexdigest()==ref['sha256'],'FD_SHA')
    return raw
def save(p,value):
    p=Path(p);temporary=p.with_name('.'+p.name+'.'+str(os.getpid())+'.tmp')
    with temporary.open('x',encoding='utf-8') as f:json.dump(value,f,sort_keys=True,allow_nan=False);f.flush();os.fsync(f.fileno())
    os.rename(temporary,p)
def pin(p):
    p=Path(p);b=p.read_bytes();return {'path':str(p.resolve()),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}

def validate_typed_runtime(registration,root):
    """Only this bundled base executable may be read outside the project root."""
    from pathlib import Path
    import hashlib,os,sys
    root=Path(root).resolve();environment=root/'runtime/environments/patchcore-cuda-cp312-v1'
    runtime=registration.get('typed_runtime')
    require(type(runtime) is dict and set(runtime)=={'kind','base_python','pyvenv_cfg','site_packages','flags'},'typed_runtime_exact_fields')
    require(runtime['kind']=='fixed_bundled_base_python_registered_GPUvenv_site_v1' and runtime['flags']==['-I','-B','-S'],'typed_runtime_fixed_kind_flags')
    def exact_path(value,expected):
        p=Path(value)
        require(p.is_absolute() and '..' not in p.parts and p==p.absolute() and p.resolve()==expected.resolve(),'typed_runtime_exact_path')
        for item in (p,*p.parents):require(not item.is_symlink() and not item.is_junction(),'typed_runtime_no_path_alias')
        return p
    def checked(ref,expected,limit):
        require(type(ref) is dict and set(ref)=={'path','sha256','bytes'} and type(ref['bytes']) is int,'typed_runtime_exact_3pin')
        p=exact_path(ref['path'],expected);before=p.stat()
        require(p.is_file() and before.st_nlink==1 and 0<before.st_size==ref['bytes']<=limit,'typed_runtime_bounded_regular_file')
        with p.open('rb') as handle:
            first=os.fstat(handle.fileno());raw=handle.read(limit+1);last=os.fstat(handle.fileno())
        after=p.stat()
        def signature(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink,getattr(s,'st_file_attributes',0))
        require(signature(before)==signature(after) and signature(first)==signature(last)
            and signature(before)[:4]+signature(before)[5:]==signature(first)[:4]+signature(first)[5:]
            and len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],'typed_runtime_FD_SHA_unchanged')
        return p,raw
    cfg,cfgraw=checked(runtime['pyvenv_cfg'],environment/'pyvenv.cfg',16384)
    require(any(row==runtime['pyvenv_cfg'] for row in registration['source_pins']),'typed_cfg_registered_source_pin')
    fields={}
    for line in cfgraw.decode('utf-8-sig').splitlines():
        if '=' in line:
            key,value=line.split('=',1);key=key.strip();require(key not in fields,'typed_cfg_unique_keys');fields[key]=value.strip()
    require(fields['include-system-site-packages']=='false','typed_no_system_site_packages')
    actual_base=Path(sys._base_executable).resolve();home=Path(fields['home'])
    require(home.is_absolute() and (home/'python.exe').resolve()==actual_base,'typed_cfg_home_equals_current_bundled_base')
    base,_=checked(runtime['base_python'],actual_base,1024*1024)
    checked(registration['python_executable'],environment/'Scripts/python.exe',1024*1024)
    site=exact_path(runtime['site_packages'],environment/'Lib/site-packages')
    require(site.is_dir(),'typed_fixed_GPU_site_exists')
    return {'base_python':base,'site_packages':site,'flags':['-I','-B','-S']}

def read_mutable_lease(lease):
    """Only this tiny mutable frame may wait for a short Windows sharing conflict."""
    global WORKER_STAGE
    deadline=time.monotonic()+.100
    while True:
        WORKER_STAGE='lease_wait_STOP_check'
        require(not (Path.cwd()/'STOP').exists(),'owned_STOP_requested')
        WORKER_STAGE='lease_read'
        try:
            require(lease.stat().st_size<=2048,'bounded_same_host_lease')
            with lease.open('rb') as handle:raw=handle.read(2049)
            require(0<len(raw)<=2048,'bounded_same_host_lease')
            return raw
        except PermissionError:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise
            WORKER_STAGE='lease_read_wait'
            time.sleep(min(.005,remaining))

def qualify_parent_lease(value,owner,worker_id,lease_token):
    global LAST_LEASE_OBSERVATION
    now=time.monotonic();frame=value.get('monotonic')
    frame_valid=type(frame)in(int,float)and math.isfinite(frame)
    age=now-frame if frame_valid else None
    owner_matches=value.get('owner_session_id')==owner
    worker_matches=value.get('warm_worker_id')==worker_id
    token_matches=value.get('lease_token')==lease_token
    LAST_LEASE_OBSERVATION={'sampled_now_monotonic':now,'frame_monotonic':frame if frame_valid else None,
        'frame_age_seconds':age if age is not None and math.isfinite(age)else None,
        'owner_matches':owner_matches,'worker_matches':worker_matches,'token_matches':token_matches}
    require(owner_matches and worker_matches and token_matches and frame_valid and 0<=age<=2.0,'fresh_exact_parent_lease')

class ResidentModel:
    def __init__(self,registration,root,check_stop):
        global WORKER_STAGE
        self.registration=registration
        require(registration['backbone']['sha256']=='35d24f7c98bc6e6b9c1fa21c2623e803aeeb32ab5343e76fffceff597e8707f3','fixed_original_backbone')
        for product,cut in (('AMF',.9953696990013122),('ANMF',.9996154808998108)):
            require(registration['parts'][product]['head']['sha256']=='93322d0184d910290746559fd1c551552d1846eeccfa99cec271328e9e2b7e8f','fixed_original_head')
            require(json.loads(load(registration['parts'][product]['calibration']))['head_thr']==cut,'fixed_original_raw_cut')
        self.assets=[registration['backbone']]+[registration['parts'][p][k] for p in ('AMF','ANMF') for k in ('head','calibration')]
        data={r['path']:load(r) for r in self.assets};self.asset_identity={r['path']:identity(r['path']) for r in self.assets}
        require(registration['parts']['AMF']['head']['sha256']==registration['parts']['ANMF']['head']['sha256'],'one_exact_shared_original_head')
        os.environ.update(XFORMERS_DISABLED='1',HF_HUB_OFFLINE='1',TORCH_HOME=str(Path.cwd()/'unused-offline-cache'))
        sys.path.insert(0,str(root/'runtime/team-reference-s2b-v1/official-dinov2'))
        import numpy as np
        import torch
        from PIL import Image
        from dinov2.hub.backbones import dinov2_vits14
        self.torch=torch;self.np=np;self.Image=Image
        require(registration.get('Root_reviewed_component_type_producer_v1')is True,'explicit_component_type_authority')
        helper_path=root/'mnc_harness/team_component_type_feature_v1.py'
        helper_rows=[r for r in registration['source_pins']if Path(r['path']).resolve()==helper_path]
        require(len(helper_rows)==1,'one_exact_registered_component_helper')
        helper_raw=load(helper_rows[0],1024**2)
        from types import ModuleType
        helper=ModuleType('_fixed_team_component_type_feature_v1');helper.__file__=str(helper_path)
        exec(compile(helper_raw,str(helper_path),'exec'),helper.__dict__)
        require(helper.ROOT==root,'same_component_helper_project')
        previous_stage=WORKER_STAGE;WORKER_STAGE='component_type_preload_source_numeric_geometry'
        self.component_type_producer=helper.ComponentTypeProducer(registration,
            validate_typed_runtime(registration,root)['site_packages'],torch,np,check_stop)
        check_stop();WORKER_STAGE=previous_stage
        torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        require(torch.cuda.is_available() and torch.cuda.device_count()==1,'one_explicit_CUDA_device')
        require(torch.cuda.mem_get_info()[0]>3*1024**3,'fresh_GPU_3GiB_headroom')
        backbone=data[registration['backbone']['path']];headraw=data[registration['parts']['AMF']['head']['path']]
        model=dinov2_vits14(pretrained=False)
        model.load_state_dict(torch.load(io.BytesIO(backbone),map_location='cpu',weights_only=True),strict=True)
        LOAD_COUNTS['backbone_load_count']+=1
        model=model.to(device='cuda',dtype=torch.float16).eval().requires_grad_(False)
        head=torch.nn.Sequential(torch.nn.Linear(384,256),torch.nn.GELU(),torch.nn.Dropout(.2),torch.nn.Linear(256,1))
        head.load_state_dict(torch.load(io.BytesIO(headraw),map_location='cpu',weights_only=True),strict=True)
        LOAD_COUNTS['head_load_count']+=1
        head=head.to('cuda').eval().requires_grad_(False)
        self.model=model;self.head=head
        self.mean=torch.tensor([.485,.456,.406],device='cuda').view(1,3,1,1);self.std=torch.tensor([.229,.224,.225],device='cuda').view(1,3,1,1)
        self.cal={p:json.loads(data[registration['parts'][p]['calibration']['path']]) for p in ('AMF','ANMF')}
        self.forward_attempts=0;self.forward_completed=0
        torch.cuda.synchronize();self.verify();LOAD_COUNTS['model_bundle_load_count']+=1
    def verify(self):
        validate_typed_runtime(self.registration,SOURCE_ROOT)
        for p,sig in self.asset_identity.items():require(identity(p)==sig,'preloaded_asset_identity_unchanged')
        for ref in self.registration['source_pins']:load(ref,8*1024**2)
        require(not self.model.training and not self.head.training and all(not p.requires_grad for p in self.model.parameters()) and all(not p.requires_grad for p in self.head.parameters()),'frozen_eval_parameters')
        self.component_type_producer.verify()
    def status(self):
        torch=self.torch
        return {'model_loaded':True,**LOAD_COUNTS,
            'forward_attempts':self.forward_attempts,'forward_completed':self.forward_completed,
            'GPU_allocated_bytes':torch.cuda.memory_allocated(),'GPU_reserved_bytes':torch.cuda.memory_reserved(),
            'GPU_peak_allocated_bytes':torch.cuda.max_memory_allocated(),**self.component_type_producer.status()}
    def query(self,m,expected,directory,check_stop,worker_id,sequence):
        global WORKER_STAGE
        self.verify();check_stop()
        torch=self.torch;np=self.np;Image=self.Image;model=self.model;head=self.head;mean=self.mean;std=self.std
        product=m['product'];require(product in ('AMF','ANMF'),'explicit_product')
        assets=self.registration['parts'][product];cal=self.cal[product];cut=float(cal['head_thr'])
        require(cal['mode']=='head' and cal['use_fg'] is True,'original_head_policy')
        raw=load(m['image'],64*1024**2)
        require(m['raw_RGB_sha256'] not in self.registration['denied_private_raw_RGB_SHA256'],'known_private_functional_pixels_excluded')
        with Image.open(io.BytesIO(raw)) as im:
            require(im.size==tuple(m['size']) and im.format=='PNG','same_original_native_PNG')
            rgb=im.convert('RGB');pixels=rgb.tobytes();require(hashlib.sha256(pixels).hexdigest()==m['raw_RGB_sha256'] and hashlib.sha256(('RGB:%dx%d:'%rgb.size).encode('ascii')+pixels).hexdigest()==m['decoded_pixel_sha256'],'original_raw_RGB_and_canonical_ROI_RGB')
            w,h=im.size;s=min(1.,800/max(w,h));iw=max(14,int(w*s)//14*14);ih=max(14,int(h*s)//14*14)
            g=np.asarray(im.convert('L').resize((iw,ih),Image.Resampling.BILINEAR),np.float32)/255
        check_stop();before=self.status();self.forward_attempts+=1
        save(directory/'forward-attempt-v1.json',{'attempted':True,'completed':None,'original_product':product,'warm_worker_id':worker_id,'sequence':sequence});start=time.monotonic()
        with torch.inference_mode():
            gray=torch.from_numpy(g.copy()).to('cuda')[None,None]
            x=((gray.repeat(1,3,1,1)-mean)/std).half()
            features=torch.nn.functional.normalize(model.forward_features(x)['x_norm_patchtokens'][0].float(),dim=-1)
            scores=torch.sigmoid(head(features).squeeze(-1))
            fg=torch.nn.functional.avg_pool2d(gray,14).flatten()>.03
            scores[~fg]=0
            grid=scores.reshape(ih//14,iw//14).cpu().numpy()
        torch.cuda.synchronize();check_stop();score=float(grid.max())
        require(np.isfinite(grid).all() and np.all(grid>=0) and np.all(grid<=1),'finite_raw_grid_not_probability')
        previous_stage=WORKER_STAGE;WORKER_STAGE='component_type_same_forward_geometry_numeric'
        component_type_assessment=self.component_type_producer.produce(features,grid,g,cut,[w,h],Image,
            {'manifest_sha256':expected,'image_sha256':m['image']['sha256'],
             'decoded_pixel_sha256':m['decoded_pixel_sha256'],'product':product,
             'owner_session_id':m['owner_session_id'],'warm_worker_id':worker_id,'warm_sequence':sequence},check_stop)
        WORKER_STAGE=previous_stage
        component_type_assessment_sha256=hashlib.sha256(json.dumps(component_type_assessment,
            sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('utf-8')).hexdigest()
        # The original FP32 GPU features are consumed in this one request only.
        del features
        torch.cuda.synchronize();check_stop()
        mask=np.asarray(Image.fromarray((grid>cut).astype(np.uint8)*255).resize((w,h),Image.Resampling.NEAREST))>0
        rgba=np.zeros((h,w,4),dtype=np.uint8);rgba[mask]=[210,42,30,110]
        Image.fromarray(rgba,'RGBA').save(directory/'semantic-map.png',format='PNG')
        self.forward_completed+=1;self.verify();load(m['image'],64*1024**2);check_stop()
        after=self.status()
        result={'state':'complete_original_team_image_semantic_query','product':product,'manifest_sha256':expected,
          'raw_image_score':score,'cutoff':cut,'is_defect':score>cut,'positive_rule':'strict_greater_ties_normal',
          'rounded_report_score':round(score,4),'rounded_decision_disagrees':(round(score,4)>cut)!=(score>cut),
          'grid_size':[iw//14,ih//14],'native_size':[w,h],'semantic_positive_pixels':int(mask.sum()),
          'semantic_map_sha256':hashlib.sha256((directory/'semantic-map.png').read_bytes()).hexdigest(),
          'actual_backbone_forwards':1,'new_optimizer_updates':0,'REF_CAL_forwards':0,
          'type_model_calls':component_type_assessment['actual_type_model_calls'],
          'component_type_assessment':component_type_assessment,
          'component_type_assessment_sha256':component_type_assessment_sha256,
          'type_head_load_count':self.component_type_producer.head_load_count,
          'backbone_SHA':self.registration['backbone']['sha256'],'head_SHA':assets['head']['sha256'],
          'calibration_SHA':assets['calibration']['sha256'],'image_sha256':m['image']['sha256'],'decoded_pixel_sha256':m['decoded_pixel_sha256'],
          'precision':'FP16_backbone_FP32_normalized_features_FP32_head','elapsed_seconds':time.monotonic()-start,
          'semantic_is_instance_boxes':False,'confidence':None,'defect_type':None,'cause':None,'GT_loaded':False,'source_post_verified':True,
          'warm_worker_id':worker_id,'warm_sequence':sequence,'load_counts_before':{k:before[k] for k in ('backbone_load_count','head_load_count','model_bundle_load_count')},
          'load_counts_after':{k:after[k] for k in ('backbone_load_count','head_load_count','model_bundle_load_count')},'resident_status_after':after}
        save(directory/'result.json',result)
        # Fresh immutable quiescent evidence is written only after the request and result
        # are closed. Normal-query success never asserts GPU-process absence.
        save(directory/'warm-quiescent.json',{'state':'complete_request_worker_quiescent_retained','warm_worker_id':worker_id,'worker_PID':os.getpid(),'sequence':sequence,'manifest_sha256':expected,'result':pin(directory/'result.json'),'status':after,'source_post_verified':True,'request_forward_delta':1,'model_load_delta':0,
            'component_type_assessment_sha256':component_type_assessment_sha256,
            'type_model_calls':component_type_assessment['actual_type_model_calls'],'type_head_load_count':1})

def main(manifest,expected):
    global WORKER_STAGE
    WORKER_STAGE='startup_read'
    ref={'path':str(Path(manifest).resolve()),'sha256':expected,'bytes':Path(manifest).stat().st_size};startup=json.loads(load(ref,65536))
    cwd=Path.cwd();root=Path(startup['project_root']);owner=startup['owner_session_id'];worker_id=startup['warm_worker_id']
    require(root==SOURCE_ROOT and str(UUID(owner))==owner and str(UUID(worker_id))==worker_id and cwd==root/'runtime/team-AMF-ANMF-warm-workers-v3'/owner,'exact_warm_owner_directory')
    WORKER_STAGE='registration_read';registration=json.loads(load(startup['registration'],8*1024**2))
    require(registration['review_state']=='Root_reviewed_team_AMF_ANMF_warm_service_v3' and registration['purpose']=='warm_team_AMF_ANMF_registered_capture_service_v3','authority')
    require(registration['warm_service_policy']['worker_count']==1 and registration['warm_service_policy']['backbone_loads_per_session']==registration['warm_service_policy']['head_loads_per_session']==1 and registration['warm_service_policy']['automatic_restart'] is False,'fixed_resident_policy')
    require(any(Path(r['path']).resolve()==Path(__file__).resolve() for r in registration['source_pins']),'worker_registered')
    WORKER_STAGE='typed_runtime';runtime=validate_typed_runtime(registration,SOURCE_ROOT)
    require(Path(sys.executable).resolve()==runtime['base_python'].resolve() and sys.flags.isolated==1 and sys.flags.no_site==1 and sys.dont_write_bytecode is True and 'site' not in sys.modules,'direct_base_isolated_no_site_no_pth')
    sys.path.insert(0,str(runtime['site_packages']))
    sequence=1
    def check_stop():
        global WORKER_STAGE,LAST_LEASE_OBSERVATION
        LAST_LEASE_OBSERVATION=None;previous_stage=WORKER_STAGE;WORKER_STAGE='STOP_check'
        require(not (cwd/'STOP').exists(),'owned_STOP_requested')
        lease=cwd/'lease.json';value=json.loads(read_mutable_lease(lease));WORKER_STAGE='lease_identity_freshness'
        qualify_parent_lease(value,owner,worker_id,startup['lease_token'])
        WORKER_STAGE=previous_stage
    check_stop();started=time.monotonic();WORKER_STAGE='model_load';model=ResidentModel(registration,root,check_stop);check_stop()
    WORKER_STAGE='ready_publish';ready={'state':'warm_model_and_head_loaded_quiescent','owner_session_id':owner,'warm_worker_id':worker_id,'worker_PID':os.getpid(),'startup':ref,'registration':startup['registration'],'source_post_verified':True,'load_elapsed_seconds':time.monotonic()-started,**model.status()}
    require(ready['GPU_allocated_bytes']>0 and ready['forward_attempts']==ready['forward_completed']==0,'actual_loaded_not_HTTP_or_PID_ready');save(cwd/'ready.json',ready)
    while True:
        WORKER_STAGE='idle';check_stop();WORKER_STAGE='request_slot_probe';slot=cwd/'requests'/('%08d.json'%sequence)
        if not slot.exists():time.sleep(.05);continue
        WORKER_STAGE='immutable_request_slot_read';require(slot.stat().st_size<=8192,'bounded_request_slot');request=json.loads(slot.read_bytes())
        require(request['sequence']==sequence and request['warm_worker_id']==worker_id and request['owner_session_id']==owner,'exact_sequential_slot_no_replay')
        mref=request['manifest'];directory=Path(mref['path']).parent
        require(directory.parent==root/'runtime/team-AMF-ANMF-warm-queries-v3'/owner and str(UUID(directory.name))==directory.name and Path(mref['path']).name=='manifest.json','exact_same_owner_query_namespace')
        WORKER_STAGE='request_manifest_read';m=json.loads(load(mref,65536));require(m['registration']==startup['registration'] and m['owner_session_id']==owner and m['warm_worker_id']==worker_id,'same_Root_source_and_worker')
        WORKER_STAGE='query';model.query(m,mref['sha256'],directory,check_stop,worker_id,sequence);sequence+=1

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--startup',required=True);p.add_argument('--startup-sha256',required=True);a=p.parse_args()
    try:main(a.startup,a.startup_sha256)
    except BaseException as e:
        save('worker-terminal.json',{'state':'resident_worker_exited_not_automatic_restart','error_type':type(e).__name__,'error_stage':WORKER_STAGE,'winerror':getattr(e,'winerror',None),'errno':getattr(e,'errno',None),'load_counts':dict(LOAD_COUNTS),'lease_predicate_observation':LAST_LEASE_OBSERVATION,'forward_counts_require_last_immutable_receipts':True})
        raise
