"""Read-only fixed-head DINO OOF/DEV worker; a bound protected parent is required.

No optimizer, training restore, threshold selection, labels or network access.
The existing guardian owns resource admission, runtime verification and cleanup.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib,importlib.util,json,os,re,stat,sys,time
from pathlib import Path,PurePosixPath
from types import ModuleType
from uuid import UUID

SCOPE='dinov3_completed_heads_readonly_OOF_then_DEV_prediction_v1'
HEAD_SHA='8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62'
INIT_SHA='77372cdb1edaaf7e62ef46d5878ae7679b3c2362545fb6309cb6abc71c9ce520'
IDENTITY_SHA='b386195784ae7fd8a45c8ed51c80bcb3b4e1f6f21c64d3ac7e07ed96cc4d033e'
RECIPE_SHA='67ba014f034ce170c8ccf755456a6b6ada936832141dc54879e9d6d251d504e4'
ROOT=Path('/tmp/mnc-harness-1015');UID=1015;MAX_RAW=2*1024**2
CANDIDATES={
 'dinov3-l-lvd-same-boxhead-control-v1':{'loader':'265aaab2dc1dacb3f1071d8f6e0546265ee5dda7b17516264ceda77ef2065c31',
  'backbone':'dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179','compute':1050,'held_root':'dinov3-L-train-v1'},
 'dinov3-7b-lvd-boxhead-v1':{'loader':'2f5ce23511552718505b9e44c423a9fdd1d507914ff0b4cf3724966e4a1756d2',
  'backbone':'4508c20eb6aa1bafe317f25aed47569d9f1ae30f0b03434931644d9219d33c45','compute':3000,'held_root':'dinov3-7b-train-v1'}}

def require(ok,code):
    if ok is not True:raise ValueError('DINO_comparison_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin(v):return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None
def key(s):return s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns
def private(path,*,directory=False):
    path=Path(path)
    for p in (path,*path.parents):require(not p.is_symlink(),'alias_forbidden')
    s=path.lstat();require(s.st_uid==UID and stat.S_IMODE(s.st_mode)==(0o700 if directory else 0o600)
        and (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink==1),'owned_private_file_required');return s
def read(path,limit,expected=None):
    path=Path(path);before=private(path);require(0<before.st_size<=limit,'bounded_file_required')
    with path.open('rb') as f:require(key(os.fstat(f.fileno()))==key(before),'open_FD_changed');raw=f.read(limit+1);after=os.fstat(f.fileno())
    require(key(before)==key(after)==key(path.lstat()) and len(raw)==before.st_size and (expected is None or sha(raw)==expected),'file_bytes_changed');return raw
def immutable(path,value):
    raw=canonical(value);path=Path(path);temporary=path.with_name('.'+path.name+'.'+str(os.getpid())+'.pending')
    require(not path.exists() and not path.is_symlink(),'immutable_output_exists')
    fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    require(not path.exists(),'immutable_output_raced');os.rename(temporary,path);return {'path':str(path),'sha256':sha(raw),'bytes':len(raw)}
def module(path,expected,name):
    raw=read(path,512*1024,expected);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m

def validate_request(request,registration):
    fields={'schema_version','purpose','job_id','evaluation_run_id','candidate_id','phase','batch_index','registration_sha256','model_bundle_sha256','samples'}
    require(type(request) is dict and set(request)==fields and request['schema_version']==1 and request['purpose']==SCOPE,'fixed_request_fields_required')
    for name in ('job_id','evaluation_run_id'):require(str(UUID(request[name]))==request[name],'UUID_required')
    cid=request['candidate_id'];phase=request['phase'];require(cid in CANDIDATES and cid==registration['candidate_id'] and phase in ('fold0','fold1','fold2','final'),'candidate_phase_changed')
    require(type(request['batch_index']) is int and request['batch_index']>=0 and request['evaluation_run_id']==registration['evaluation_run_id']
        and request['model_bundle_sha256']==registration['heads'][phase]['bundle_sha256'] and pin(request['registration_sha256']),'registered_bundle_required')
    rows=request['samples'];require(type(rows) is list and 1<=len(rows)<=64 and len({v.get('sample_id') for v in rows})==len(rows),'bounded_unique_image_batch_required')
    allowed={'sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'}
    for s in rows:
        require(type(s) is dict and set(s)==allowed and all(pin(s[x]) for x in ('sample_id','image_sha256','decoded_pixel_sha256'))
            and type(s['width']) is int and type(s['height']) is int and (s['width'],s['height'])==(2448,2048),'label_free_fixed_geometry_required')
        prefix=ROOT/'assets'/('dfine-dev175-v1' if phase=='final' else 'dfine-train-seed42-v2/train')/'inputs'
        require(PurePosixPath(s['image_path'])==PurePosixPath(prefix.as_posix())/(s['sample_id']+'.image')
            and s==registration['inputs'][phase].get(s['sample_id']),'exact_registered_image_required')
    return request

def validate_approval(spec,*,guard,monitor=None):
    expected=guard.EVALUATION_REGISTRATION_SHA256
    require(pin(expected),'four_completed_phase_registration_pending')
    cwd=Path(spec.cwd);pins=dict(spec.command.readonly_file_pins)
    require(pins.get(str(cwd/'evaluation-registration.json'))==expected and spec.command.training_scope==SCOPE
        and getattr(spec.policy,'reviewed_candidate_scope',SCOPE)==SCOPE,'explicit_readonly_comparison_scope_required')
    registration=json.loads(read(cwd/'evaluation-registration.json',1024**2,expected))
    require(registration['candidate_id']==guard.EVALUATION_CANDIDATE_ID and registration['four_actual_completed_phase_heads_qualified'] is True
        and registration['DEV_used_in_training'] is False,'completed_four_phase_registration_required')
    approval=json.loads(read(cwd/'training-approval.json',65536,spec.command.training_approval_pin[1]))
    require(set(approval)=={'schema_version','purpose','training_run_id','chunk_index','request_sha256'} and approval['schema_version']==1
        and approval['purpose']==SCOPE and approval['training_run_id']==registration['evaluation_run_id'],'comparison_approval_changed')
    request=json.loads(read(cwd/'prediction-request.json',128*1024,approval['request_sha256']));validate_request(request,registration)
    require(request['job_id']==spec.job_id and request['batch_index']==approval['chunk_index'] and request['registration_sha256']==expected,'same_job_request_required')
    h=registration['heads'][request['phase']];require(pin(h['sha256']) and h['backbone_sha256']==CANDIDATES[request['candidate_id']]['backbone']
        and PurePosixPath(h['path']).parent.parent==PurePosixPath(ROOT.as_posix()) and PurePosixPath(h['path']).name=='TRAIN-final-head.pth',
        'exact_qualified_final_head_pin_required')
    if monitor is not None and (cwd/'prediction-index.json').exists():postexit(spec,request,registration,guard,monitor)
    return approval

def claim_chunk(spec,approval,*,guard,identity_reader=None):
    validate_approval(spec,guard=guard);owner=(identity_reader or guard.read_identity)(os.getpid())
    area=ROOT/'dinov3-comparison-v1';run=area/approval['training_run_id']
    for folder in (area,run,run/'claims'):
        if not folder.exists():folder.mkdir(mode=0o700)
        private(folder,directory=True)
    value={'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'evaluation_run_id':approval['training_run_id'],
        'batch_index':approval['chunk_index'],'approval_sha256':spec.command.training_approval_pin[1],
        'guardian':{k:getattr(owner,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')}}
    return immutable(run/'claims'/(str(approval['chunk_index'])+'.json'),value)
def require_claim(spec,*,guard):
    a=validate_approval(spec,guard=guard);path=ROOT/'dinov3-comparison-v1'/a['training_run_id']/'claims'/(str(a['chunk_index'])+'.json')
    claim=json.loads(read(path,32768));require(claim['job_id']==spec.job_id and claim['approval_sha256']==spec.command.training_approval_pin[1]
        and claim['guardian']['cwd']==spec.cwd and claim['guardian']['uid']==UID,'existing_same_job_claim_required')
    observed=guard.read_identity(claim['guardian']['pid'])
    require(claim['guardian']=={k:getattr(observed,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')},'same_live_guardian_claim_required');return claim

def postexit(spec,request,registration,guard,monitor):
    cwd=Path(spec.cwd);raw=read(cwd/'prediction-index.json',128*1024);index=json.loads(raw)
    require(index['job_id']==spec.job_id and index['request_sha256']==sha(canonical(request)) and index['no_more_GPU_launches'] is True,'same_finished_prediction_index_required')
    try:guard.read_identity(index['worker']['pid'])
    except FileNotFoundError:pass
    else:require(False,'original_worker_absence_required')
    rows={s['sample_id']:s for s in request['samples']};require(bool(index['outputs']) and len(index['outputs'])<=len(rows),'nonempty_image_progress_required')
    h=registration['heads'][request['phase']];hp=Path(h['path']);hs=guard._runtime_stat(hp,UID);monitor()
    require(0<hs.st_size<=256*1024**2 and guard._runtime_hash(hp,UID,hs,monitor=monitor)==h['sha256'],'postexit_qualified_head_changed')
    for identity,output in index['outputs'].items():
        require(identity in rows and output['path']==str(cwd/('prediction-'+identity+'.json')) and 0<output['bytes']<=MAX_RAW,'exact_prediction_output_path_required')
        p=Path(output['path']);before=guard._runtime_stat(p,UID);monitor()
        require(before.st_size==output['bytes'] and guard._runtime_hash(p,UID,before,monitor=monitor)==output['sha256'],'postexit_raw_prediction_bytes_changed')
    result={'schema_version':1,'purpose':'DINO_readonly_prediction_postexit_full_SHA_v1','job_id':spec.job_id,'request_sha256':sha(canonical(request)),
        'index_sha256':sha(raw),'outputs':index['outputs'],'head_sha256':h['sha256'],'original_worker_absent':True,'GPU_used':False,'model_loaded':False,**monitor.evidence()}
    target=cwd/'DINO-eval-postexit.json';require(not target.exists(),'postexit_output_exists');immutable(target,result)

def run_entrypoint(spec,*,guard,torch,protocol):
    entered=time.monotonic();approval=validate_approval(spec,guard=guard);cwd=Path(spec.cwd);pins=dict(spec.command.readonly_file_pins)
    registration=json.loads(read(cwd/'evaluation-registration.json',1024**2,guard.EVALUATION_REGISTRATION_SHA256))
    request=json.loads(read(cwd/'prediction-request.json',128*1024,approval['request_sha256']));cfg=CANDIDATES[request['candidate_id']]
    binding=json.loads(read(cwd/'quiescence-binding.json',65536));protocol.binding(binding);own=guard.read_identity(os.getpid());guardian=guard.read_identity(binding['guardian_key'][0])
    require(own.pid==own.pgid and own.uid==UID and own.cwd==spec.cwd and own.cgroup==guardian.cgroup and guardian.cwd==spec.cwd
        and binding['job_id']==spec.job_id and binding['gpu_uuid']==spec.gpu_uuid and binding['worker']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')}
        and list(guardian.key)==binding['guardian_key'] and binding['policy_sha256']==spec.policy.fingerprint
        and binding['profile_sha256']==spec.command.quiescence_profile_pin[1],'actual_worker_guardian_binding_required')
    def write_once(name,value):
        require(re.fullmatch(r'quiescence-(?:compute-finished|ack-[0-9]{6})\.json',name) is not None,'quiet_output_name');immutable(cwd/name,value)
    def optional(name):
        require(re.fullmatch(r'quiescence-release-[0-9]{6}\.json',name) is not None,'quiet_release_name')
        try:return json.loads(read(cwd/name,65536))
        except FileNotFoundError:return None
    pacer=protocol.WorkerPacer(binding,write_once=write_once,read_optional=optional,synchronize=torch.cuda.synchronize)
    pacer.boundary('initializing',force=True);pacer.boundary('cpu_maintenance',force=True)
    package=cwd/'fixed-source';nested=package/'mnc_harness'
    for folder in (package,nested):folder.mkdir(mode=0o700);private(folder,directory=True)
    for source,name,expected in (('package-init.py','__init__.py',INIT_SHA),('fixed-head.py','dinov3_detection_candidate.py',HEAD_SHA)):
        require(pins.get(str(cwd/source))==expected,'fixed_package_source_required')
        with (nested/name).open('xb') as f:os.chmod(nested/name,0o600);f.write(read(cwd/source,256*1024,expected))
    require('mnc_harness' not in sys.modules,'fresh_package_required');sys.path.insert(0,str(package))
    from mnc_harness import dinov3_detection_candidate as head
    require(sha(Path(head.__file__).read_bytes())==HEAD_SHA,'fixed_head_import_required')
    loader=module(cwd/'fixed-offline-loader.py',cfg['loader'],'_DINO_comparison_loader')
    import torchvision,transformers,safetensors
    from PIL import Image
    asset_proof=registration['asset_identity'];asset_dir=registration['asset_dir'];helper=None
    if request['candidate_id'].startswith('dinov3-7b'):
        helper=module(cwd/'asset-identity.py',IDENTITY_SHA,'_DINO_comparison_asset_identity')
        retained=helper.retain_previous(loader,asset_dir,asset_proof,monitor=lambda:pacer.boundary('cpu_maintenance'))
    else:retained=loader.retain_assets(asset_dir,lambda:pacer.boundary('cpu_maintenance'))
    outputs={};times=[];forwards={'started':0,'completed':0}
    with retained as lease:
        pacer.boundary('initializing',force=True)
        load=loader.load_7B if helper else loader.load_L
        encoder,backbone=load(torch,transformers,safetensors,asset_dir,lease=lease,monitor=lambda:pacer.boundary('initializing'))
        model=head.build_model(torch,torchvision,encoder,request['candidate_id'],backbone_sha256=cfg['backbone'],device='cuda')
        h=registration['heads'][request['phase']];loaded=head.load_head(torch,model,h['path'],backbone_sha256=cfg['backbone'],expected_sha256=h['sha256'])
        require(loaded['head_fingerprint']==h['head_fingerprint'] and loaded['training_evidence']['fit_complete'] is True
            and loaded['training_evidence']['held_out_fold']==(None if request['phase']=='final' else int(request['phase'][-1])),'qualified_phase_head_changed')
        def before_forward(module,args):forwards['started']+=1
        def after_forward(module,args,result):forwards['completed']+=1
        pre=model.register_forward_pre_hook(before_forward);post=model.register_forward_hook(after_forward)
        for sample in request['samples']:
            # Stop only between complete images. No published image is inferred again.
            if outputs and time.monotonic()-entered+max(times)*1.25>=cfg['compute']:break
            started=time.monotonic();pacer.boundary('training',force=True)
            raw=head.predict(torch,Image,model,[sample],model_bundle_sha256=request['model_bundle_sha256'],monitor=lambda:pacer.boundary('training'),device='cuda')
            head.validate_raw(raw,[sample],expected_bundle_sha256=request['model_bundle_sha256'],candidate_id=request['candidate_id'])
            pacer.boundary('cpu_maintenance',force=True);encoded=canonical(raw);require(len(encoded)<=MAX_RAW,'single_image_output_limit')
            outputs[sample['sample_id']]=immutable(cwd/('prediction-'+sample['sample_id']+'.json'),raw);times.append(time.monotonic()-started)
        pre.remove();post.remove()
        require(bool(outputs) and forwards['started']==forwards['completed']==63*len(outputs)
            and all(v.grad is None for v in model.parameters()) and all(not v.requires_grad for v in encoder.parameters()),'readonly_forward_progress_required')
        peak={'allocated':torch.cuda.max_memory_allocated(0),'reserved':torch.cuda.max_memory_reserved(0)}
        del model,encoder,loaded;torch.cuda.empty_cache();pacer.boundary('cpu_maintenance',force=True)
        after=helper.verify_after(loader,lease,monitor=lambda:pacer.boundary('cpu_maintenance')) if helper else loader.verify_retained_after(lease,lambda:pacer.boundary('cpu_maintenance'))
        pacer.boundary('training',force=True);pacing=pacer.evidence()
        write_once('quiescence-compute-finished.json',{'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':binding,
            'last_release':pacing['last_release'],'no_more_gpu_launches':True})
        # No Torch/CUDA calls after this marker.
        immutable(cwd/'prediction-index.json',{'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'request_sha256':sha(canonical(request)),
            'worker':{k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')},'outputs':outputs,'pacing':pacing,'peak_bytes':peak,
            'asset_FD_proof':after,'observed_forwards':forwards,'inference_tile_forwards':63*len(outputs),'image_seconds':times,'worker_wall_seconds':time.monotonic()-entered,
            'optimizer_steps':0,'label_fields_in_worker_inputs':False,'label_files_read':False,'no_more_GPU_launches':True})
    return 0
