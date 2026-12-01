"""로컬 고정 head200의 원 CAL/DEV864 CPU 평가만 수행. 새 backbone/선택/optimizer0."""
from pathlib import Path
from types import ModuleType
from collections import Counter
import hashlib,json,os,stat,sys,time

SCOPE='surface7B_local_fresh200_head_cached_eval_tail426_CPU_v4'
GPU='GPU-00000000-0000-4000-8000-10eaa1d94080'
INPUT_SHA='92de4009aa867ecc19d2c5728094a0dcd9709355b716e4589e5400a537ee1c23'
PLAN_SHA='56ea66b57eac303508bac9bb4295fc6d7189f105ad76d1699165aebcff53ee8c'
PREFIX_SHA='b50621dd1f0ac7f65e2aa0d67d7e44a699062d7076eb23023059d424e420b319'
PRIOR_REPORT_SHA='8ae6a6dc523673872c1c37fbcb5a7ca60ec2797b4d473e593283fd244021169a'
ORIGINAL_JOB='00000000-0000-4000-8000-f745fbca0ea0'
HELPER_SHA='8530b485e704ab638a0bea60263687f6b5f1d4de76b15c903578ecbd03b4a103'
OLD_HELPER_SHA='86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4'
OLD_STATS_CHECKPOINT_SHA='ea4007053bf1599eac7ece7c68026056bf57a177d22cb98c343a81a16899500f'
DISK_RESERVE=64*1024**3
def require(v,c):
 if v is not True:raise ValueError('surface_hardnegative_'+c)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def read(p,pin=None,limit=8*1024**2):
 p=Path(p);a=p.lstat();require(stat.S_ISREG(a.st_mode) and not p.is_symlink() and a.st_uid==1015 and a.st_nlink==1 and stat.S_IMODE(a.st_mode)==0o600 and 0<a.st_size<=limit,'private_bounded_input')
 b=p.read_bytes();require(key(a)==key(p.lstat()) and (pin is None or sha(b)==pin),'input_changed');return b
def write(p,v=None,raw=None):
 p=Path(p);b=raw if raw is not None else canonical(v)
 with p.open('xb') as f:os.chmod(p,0o600);f.write(b);f.flush();os.fsync(f.fileno())
 return {'path':str(p),'sha256':sha(b),'bytes':len(b)}
def module(p,pin,name):
 m=ModuleType(name);m.__file__=str(p);sys.modules[name]=m;exec(compile(read(p,pin),str(p),'exec'),m.__dict__);return m
def configure_quiet_timing(protocol):
 require((protocol.QUIET_SECONDS,protocol.SAMPLE_GAP_SECONDS,protocol.BURST_SECONDS)==(2.1,.5,4.),'original_quiet_protocol')
 protocol.SETTLE_SECONDS=2.6;protocol.RELEASE_WAIT_SECONDS=7.
def validate_profile(spec,*,guard):
 p=json.loads(read(*spec.command.quiescence_profile_pin));pins=dict(spec.command.readonly_file_pins)
 require(p['schema_version']==1 and p['purpose']==SCOPE and p['gpu_uuid']==spec.gpu_uuid==GPU and p['policy_sha256']==spec.policy.fingerprint
  and p['worker_sha256']==spec.command.entrypoint_sha256 and p['protocol_sha256']==guard.QUIESCENCE_PROTOCOL_SHA256
  and p['maximum_backbone_forwards']==p['official7B_model_loads']==p['new_head_optimizer_updates']==p['selection_head_chunks']==0
  and p['evaluation_tiles']==426 and p['reused_head_evaluation_tiles']==438 and p['covered_head_evaluation_tiles']==864
  and p['CPU_maintenance_phase_deadline_seconds'] is None and p['total_wall_limit_seconds'] is None and p['input_manifest_sha256']==INPUT_SHA
  and p['CPU_helper_sha256']==HELPER_SHA and p['original_CPU_helper_sha256']==OLD_HELPER_SHA
  and p['CPU_threads']==4 and p['private_memory_high_bytes']==p['private_memory_max_bytes']==12*1024**3
  and pins.get(spec.cwd+'/eval864-inputs.json')==INPUT_SHA and pins.get(spec.cwd+'/eval864-io.py')==HELPER_SHA
  and pins.get(spec.cwd+'/original-patch-head-cpu.py')==OLD_HELPER_SHA
  and pins.get(spec.cwd+'/head-binding.json')==p['head_binding_sha256']
  and pins.get(spec.cwd+'/preserved-prefix438.json')==PREFIX_SHA and pins.get(spec.cwd+'/prior-eval-failed-report.json')==PRIOR_REPORT_SHA,'exact_CPU_eval864_profile')
 binding=json.loads(read(spec.cwd+'/head-binding.json',p['head_binding_sha256']))
 require(binding['schema_version']==1 and binding['purpose']=='surface7B_local_final200_head_for_cached_eval864_v1'
  and binding['optimizer_updates_completed']==200 and binding['seed']==20261017
  and binding['patch_draws']=={'positive':51200,'negative':51200}
  and binding['original_fixed_statistics_checkpoint_sha256']==OLD_STATS_CHECKPOINT_SHA
  and binding['CAL_DEV_used_for_training'] is False and binding['local_CPU_cleanup_verified'] is True
  and pins.get(spec.cwd+'/final-head200.pt')==binding['checkpoint']['sha256'],'qualified_local_final200_head')
 return p
def validate_approval(spec,*,guard,monitor=None):
 p=validate_profile(spec,guard=guard);pins=dict(spec.command.readonly_file_pins);a=json.loads(read(*spec.command.training_approval_pin))
 require(a=={'schema_version':1,'purpose':SCOPE,'training_run_id':spec.job_id,'chunk_index':0,'request_sha256':pins.get(spec.cwd+'/image-feature-request.json')},'owned_eval_approval')
 request=json.loads(read(spec.cwd+'/image-feature-request.json',a['request_sha256']))
 require(request=={'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'profile_sha256':spec.command.quiescence_profile_pin[1],
  'inputs_sha256':INPUT_SHA,'IO_helper_sha256':HELPER_SHA,'head_binding_sha256':p['head_binding_sha256']},'exact_eval_request')
 d=json.loads(read(spec.cwd+'/eval864-inputs.json',INPUT_SHA))
 require(len(d['rows'])==864 and [r['role'] for r in d['rows']]==['CAL']*576+['DEV']*288,'same_CAL_DEV_geometry')
 return a
def claim_chunk(spec,approval,*,guard,identity_reader=None):
 validate_approval(spec,guard=guard);g=(identity_reader or guard.read_identity)(os.getpid())
 return write(Path(spec.cwd)/'image-feature-claim.json',{'job_id':spec.job_id,'guardian':{k:getattr(g,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')},'approval_sha256':spec.command.training_approval_pin[1]})
def require_claim(spec,*,guard):
 validate_approval(spec,guard=guard);c=json.loads(read(Path(spec.cwd)/'image-feature-claim.json'));g=guard.read_identity(c['guardian']['pid'])
 require(c['job_id']==spec.job_id and c['approval_sha256']==spec.command.training_approval_pin[1] and c['guardian']=={k:getattr(g,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')} and g.cwd==spec.cwd and g.uid==1015,'exact_live_guardian_claim');return c

def run_entrypoint(spec,*,guard,torch,protocol):
 out=Path(spec.cwd);entered=time.monotonic();validate_approval(spec,guard=guard);d=json.loads(read(out/'eval864-inputs.json',INPUT_SHA));own=guard.read_identity(os.getpid())
 binding=json.loads(read(out/'quiescence-binding.json'));protocol.binding(binding);g=guard.read_identity(binding['guardian_key'][0])
 require(own.uid==g.uid==1015 and own.cwd==g.cwd==spec.cwd and own.pid==own.pgid and own.cgroup==g.cgroup
  and list(g.key)==binding['guardian_key'] and binding['worker']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')},'exact_owned_CPU_worker')
 require(os.environ.get('CUDA_VISIBLE_DEVICES')=='' and torch.cuda.is_initialized() is False,'CPU_hidden_no_CUDA_context')
 def no_cuda():require(torch.cuda.is_initialized() is False,'CPU_phase_must_not_initialize_CUDA')
 def quiet_write(name,v):return guard._quiescence_write_once(spec,name,v,producer='worker')
 def optional(name):
  try:return json.loads(read(out/name))
  except FileNotFoundError:return None
 pacer=protocol.WorkerPacer(binding,write_once=quiet_write,read_optional=optional,synchronize=no_cuda)
 trace=[];last=None;stage='initializing';cgroup=Path('/sys/fs/cgroup')/own.cgroup.lstrip('/')
 def boundary():
  nonlocal last
  require(not (out/'STOP').exists(),'owned_STOP');require(os.statvfs(out).f_bavail*os.statvfs(out).f_frsize>=DISK_RESERVE,'private_disk_reserve64GiB');no_cuda()
  now=time.monotonic()
  if len(trace)<128 and (last is None or now-last>=1):
   last=now;values={}
   for name in ('memory.current','memory.peak','memory.high','memory.max','memory.events','memory.pressure'):
    try:values[name]=(cgroup/name).read_text()[:16384]
    except FileNotFoundError:values[name]=None
   if not trace:require(values['memory.high'].strip()==values['memory.max'].strip()==str(12*1024**3),'actual12GiB_high_max')
   trace.append({'stage':stage,'elapsed_seconds':now-entered,'values':values})
  pacer.boundary('cpu_maintenance')
 base={'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'state':'failed','worker':{k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')},
  'input_manifest_sha256':INPUT_SHA,'plan_sha256':PLAN_SHA,'new_backbone_forwards':0,'official7B_new_feature_forwards':0,'official7B_model_loads':0,
  'CPU_only_no_CUDA_context':True,'CUDA_context_initialized':False,'selection_head_chunks':0,'selection_head_rows':0,'new_head_optimizer_updates':0,
  'head_evaluation_tiles':0,'role_head_evaluation_tiles':{'CAL':0,'DEV':0},'new_head_evaluation_tiles':0,
  'reused_head_evaluation_tiles':0,'covered_head_evaluation_tiles':0,'covered_role_head_evaluation_tiles':{'CAL':0,'DEV':0},
  'reused_role_head_evaluation_tiles':{'CAL':438,'DEV':0},'original_job_id':ORIGINAL_JOB,'preserved_prefix_sha256':PREFIX_SHA,
  'original_failed_report_sha256':PRIOR_REPORT_SHA,'original_unique_saved_map_lower_bound':438,
  'original_actual_head_evaluations_exact':None,'original_unsaved_or_inflight_evaluations_unknown':True,'cumulative_actual_head_evaluations_exact':None,'old_results_or_features_modified':False,'feature_payload_transferred_bytes':0,
  'images':[],'scored_images':[],'source_pre_post_verified':False,'no_more_GPU_launches':False}
 gate=None
 try:
  pacer.boundary('initializing',force=True);pacer.boundary('cpu_maintenance',force=True)
  torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False;torch.use_deterministic_algorithms(True)
  helper=module(out/'eval864-io.py',HELPER_SHA,'_Surface_eval864_IO');old=module(out/'original-patch-head-cpu.py',OLD_HELPER_SHA,'_Surface_eval864_oldmath')
  profile=validate_profile(spec,guard=guard);head_binding=json.loads(read(out/'head-binding.json',profile['head_binding_sha256']))
  import io,struct
  cp=torch.load(io.BytesIO(read(out/'final-head200.pt',head_binding['checkpoint']['sha256'],limit=4*1024**2)),map_location='cpu',weights_only=True)
  require(cp['step']==200 and cp['seed']==20261017 and cp['patch_draws']=={'positive':51200,'negative':51200}
   and cp['normal_alias_sha256']==head_binding['selection_commit_SHA'],'local_final200_metadata')
  with torch.random.fork_rng(devices=[]):model=torch.nn.Linear(4096,1,bias=True,device='cpu',dtype=torch.float32)
  model.load_state_dict(cp['model_state'],strict=True);model.eval().requires_grad_(False)
  mean=cp['TRAIN_mean'];std=cp['TRAIN_population_std_floor1e6']
  require(tuple(mean.shape)==tuple(std.shape)==(4096,) and mean.device.type==std.device.type=='cpu'
   and mean.dtype==std.dtype==torch.float32 and bool(torch.isfinite(mean).all()) and bool(torch.isfinite(std).all()) and bool((std>=1e-6).all()),'fixed_CPU_statistics')
  stats=sha(struct.pack('<8192f',*mean.tolist(),*std.tolist()))
  require(stats==head_binding['fixed_statistics_SHA'] and old.fingerprint(model)==head_binding['head_state_SHA'],'fixed_local_head_and_statistics')
  base.update(head_binding_sha256=profile['head_binding_sha256'],head_checkpoint_sha256=head_binding['checkpoint']['sha256'],
   head_state_SHA_before=old.fingerprint(model),fixed_statistics_SHA=stats,local_training_result_sha256=head_binding['local_training_result']['sha256'],prior_local_optimizer_updates=200)
  gate=helper.EvalReadGate(cgroup,boundary=boundary);allowed={r['full_feature']['path']:r['full_feature'] for r in d['rows']};photos={};cut=None;stage='cached_head_CAL_then_DEV'
  prefix=json.loads(read(out/'preserved-prefix438.json',PREFIX_SHA));prior=json.loads(read(out/'prior-eval-failed-report.json',PRIOR_REPORT_SHA))
  require(prefix['original_job_id']==ORIGINAL_JOB and len(prefix['rows'])==438 and prefix['remaining_original_indices']==[438,864]
   and prefix['original_input_manifest_sha256']==INPUT_SHA and prefix['original_closed_parent_report_sha256']==PRIOR_REPORT_SHA
   and prefix['Root_checked_exact_original_input_rows'] is True and prefix['SSH_connection_closed'] is True,'original_closed_prefix438')
  require(prior['state']=='failed' and prior['cleanup_verified'] is True and prior['source_post_verified'] is True and prior['ssh_connection_closed'] is True
   and prior['head_binding']['sha256']==profile['head_binding_sha256'] and prior['head_checkpoint']['sha256']==head_binding['checkpoint']['sha256']
   and prior['head_state_SHA']==head_binding['head_state_SHA'],'same_head_original_failure_preserved')
  retained={x['row']['patch_map']['path']:x['row']['patch_map'] for x in prefix['rows']};base['retained_map_payload_bytes_read']=0
  for index,item in enumerate(prefix['rows']):
   r=item['row'];original=d['rows'][index];require(item['original_index']==index and r['role']=='CAL'
    and {k:v for k,v in r.items() if k not in ('patch_map','image_score')}==original,'prefix_original_geometry')
   require(Path(r['patch_map']['path']).parent.as_posix()=='/tmp/mnc-harness-1015/'+ORIGINAL_JOB
    and Path(r['patch_map']['path']).name==f'logit-map-{55+index:04d}.json','original_map_exact_path')
   if base['retained_map_payload_bytes_read']%(16*1024**2)<256*1024:gate.before_read()
   raw=helper.read_retained_map(r['patch_map'],item['map_stat_key'],allowed=retained,boundary=boundary);v=json.loads(raw)
   require(v['job_id']==ORIGINAL_JOB and v['role']==r['role'] and v['sample_id']==r['source_sample_id'] and v['tile_sample_id']==r['sample_id']
    and v['tile_index']==r['tile_index'] and v['crop_xyxy']==r['crop_xyxy'] and v['feature_sha256']==r['full_feature']['sha256']
    and v['patch_normalized_features_sha256']==r['patch_normalized_features_sha256'] and v['patch_shape']==r['patch_shape']
    and v['tile_decoded_pixel_sha256']==r['tile_decoded_pixel_sha256'],'retained_map_binding')
   require(len(v['patch_map'])==64 and all(len(line)==64 for line in v['patch_map'])
    and all(type(x) in (int,float) and __import__('math').isfinite(x) for line in v['patch_map'] for x in line)
    and max(x for line in v['patch_map'] for x in line)==v['image_score']==r['image_score'],'retained_map_finite_exact_MAX')
   base['retained_map_payload_bytes_read']+=len(raw);base['images'].append(r);base['reused_head_evaluation_tiles']+=1
   base['covered_head_evaluation_tiles']+=1;base['covered_role_head_evaluation_tiles']['CAL']+=1
   photo=photos.setdefault(r['source_sample_id'],{'sample_id':r['source_sample_id'],'role':r['role'],'image_score':r['image_score'],'tiles':[]});photo['image_score']=max(photo['image_score'],r['image_score'])
   photo['tiles'].append({'tile_index':r['tile_index'],'crop_xyxy':r['crop_xyxy'],'patch_map':r['patch_map'],'feature_sha256':r['full_feature']['sha256']})
  require(base['reused_head_evaluation_tiles']==438,'all438_raw_maps_qualified_without_feature_or_head_recompute')
  for index,r in enumerate(d['rows'][438:],438):
   boundary()
   if index==576:
    require(len(photos)==64 and all(x['role']=='CAL' and len(x['tiles'])==9 for x in photos.values()),'complete_CAL64_before_DEV')
    cut=max(x['image_score'] for x in photos.values());base['CAL_threshold']={'image_cut':cut,'normal_photo_count':64,'DEV_used_for_cut':False,'rule':'max64_normal_CAL_image_max_logit_strict_greater_ties_normal'}
   started=time.monotonic();blob=helper.read_feature(r['full_feature'],allowed=allowed,gate=gate)
   values=torch.frombuffer(bytearray(blob),dtype=torch.float32).clone().reshape(4096,4096);blob=None
   require(bool(torch.isfinite(values).all()),'finite_existing_features');logits=old.score(torch,values,model,mean,std);score=float(logits.max())
   map_pin=write(out/f'logit-map-{55+index:04d}.json',{'schema_version':1,'purpose':'Surface_native64grid_supervised_patch_logits_v1','job_id':spec.job_id,'role':r['role'],
    'sample_id':r['source_sample_id'],'tile_sample_id':r['sample_id'],'tile_index':r['tile_index'],'crop_xyxy':r['crop_xyxy'],'image_score':score,
    'patch_map':logits.reshape(64,64).tolist(),'feature_sha256':r['full_feature']['sha256'],'patch_normalized_features_sha256':r['patch_normalized_features_sha256'],
    'patch_shape':r['patch_shape'],'tile_decoded_pixel_sha256':r['tile_decoded_pixel_sha256'],'confidence':None,'defect_type':None})
   row={**r,'patch_map':map_pin,'image_score':score};base['images'].append(row);base['head_evaluation_tiles']+=1;base['new_head_evaluation_tiles']+=1;base['role_head_evaluation_tiles'][r['role']]+=1
   base['covered_head_evaluation_tiles']+=1;base['covered_role_head_evaluation_tiles'][r['role']]+=1
   photo=photos.setdefault(r['source_sample_id'],{'sample_id':r['source_sample_id'],'role':r['role'],'image_score':score,'tiles':[]});photo['image_score']=max(photo['image_score'],score)
   photo['tiles'].append({'tile_index':r['tile_index'],'crop_xyxy':r['crop_xyxy'],'patch_map':map_pin,'feature_sha256':r['full_feature']['sha256']})
   write(out/f'evaluation-metadata-{55+index:04d}.json',row);base['last_head_tile_seconds']=time.monotonic()-started;values=logits=None
  require(base['role_head_evaluation_tiles']=={'CAL':138,'DEV':288} and base['new_head_evaluation_tiles']==426
   and base['reused_head_evaluation_tiles']==438 and base['covered_head_evaluation_tiles']==864
   and base['covered_role_head_evaluation_tiles']=={'CAL':576,'DEV':288} and len(photos)==96 and cut is not None,'exact864_cached_head_evaluations')
  for photo in photos.values():require(len(photo['tiles'])==9,'native_nine_tiles');photo['is_defect']=photo['image_score']>cut
  base.update(scored_images=list(photos.values()),head_state_SHA=old.fingerprint(model),cached_feature_SHA_preserved=True)
  require(base['head_state_SHA']==base['head_state_SHA_before'],'no_optimizer_or_head_mutation')
  no_cuda();validate_approval(spec,guard=guard);base.update(state='complete',source_pre_post_verified=True)
 except Exception as error:base.update(error_type=type(error).__name__,error=str(error)[:512])
 finally:
  if gate is not None:base['IO_backpressure']=gate.evidence()
  base['bounded_memory_progress']=write(out/'memory-progress-v1.json',{'job_id':spec.job_id,'samples':trace,'maximum_samples':128,'source_scope':SCOPE})
  try:pacer.boundary('training',force=True)
  except Exception as error:base.update(state='failed',completion_handshake_error_type=type(error).__name__)
  base.update(elapsed_seconds=time.monotonic()-entered,no_more_GPU_launches=True,CUDA_context_initialized=torch.cuda.is_initialized(),pacing=pacer.evidence())
  quiet_write('quiescence-compute-finished.json',{'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':binding,'last_release':base['pacing']['last_release'],'no_more_gpu_launches':True})
  write(out/'image-feature-result.json',base)
 return 0 if base['state']=='complete' else 1
