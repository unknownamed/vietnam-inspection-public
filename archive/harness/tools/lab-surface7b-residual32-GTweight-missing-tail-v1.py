"""One fixed residual32 head, exact missing original feature/head complement only."""
from pathlib import Path
from types import ModuleType
from collections import Counter
import hashlib,json,os,stat,sys,time

SCOPE='surface7B_residual32_GTweight_exact_missing_tail_CPU_v1'
GPU='GPU-00000000-0000-4000-8000-10eaa1d94080'
INPUT_SHA='92de4009aa867ecc19d2c5728094a0dcd9709355b716e4589e5400a537ee1c23'
PLAN_SHA='52e3ce4d6d51e276b054825ef778c976a87b50f981b6852439a1683d59d23e48'
HELPER_SHA='89eceaaf45742d153d451bcafd44b23df5781aaed22cf7ab72e030638264e3c6'
OLD_HELPER_SHA='86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4'
OLD_STATS_CHECKPOINT_SHA='ea4007053bf1599eac7ece7c68026056bf57a177d22cb98c343a81a16899500f'
TRIAL_HELPER_SHA='a87749b87676faea32edf298d26e6476fceb9ceeb322d78a10c589b353dbd1ba'
HEAD_DEFINITION_SHA='6e81de6ba3b0991cf81fc78d3508411c40824fbb6cf64c56b504fdc37d7a1603'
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
def validate_tail_manifest(m,original):
 require(m['schema_version']==1 and m['purpose']=='surface7B_GTweight_missing_tail_manifest_v1' and m['original_job_id']=='00000000-0000-4000-8000-e626368b526c' and m['head_tag']=='GTW' and m['trial']=='residual_MLP32_GT_equalweight' and m['input_manifest_sha256']==INPUT_SHA,'exact_original_tail_scope')
 require(m['original_failed_report']['sha256']=='83ebdf39eb142c17a95f20f081316953400312d7e0ba381597e0948718d33f96' and m['original_failed_report']['bytes']==104777 and len(original['rows'])==864,'original_failed_preserved')
 reused=m['reused_map_records'];ids=[r['index'] for r in reused]
 require(ids==sorted(set(ids)) and all(type(i)is int and 0<=i<864 for i in ids) and 0<len(ids)<864,'finite_unique_reused_original_map_ids')
 for r in reused:
  ref=r['map'];require(type(ref['sha256'])is str and len(ref['sha256'])==64 and 0<ref['bytes']<=256*1024,'prior_qualified_map_pin')
 indices=[r['original_index'] for r in m['rows']];require(indices==sorted(set(range(864))-set(ids)),'exact_missing_complement_no_repeated_head')
 roles={'CAL':0,'DEV':0}
 for row in m['rows']:
  i=row['original_index'];require(type(i)is int and row['original_row']==original['rows'][i],'same_original_missing_feature_row');roles[row['original_row']['role']]+=1
 require(len(reused)==95 and ids==list(range(95)) and len(indices)==769 and m['missing_role_counts']=={'CAL':481,'DEV':288} and m['profile']['assigned_CPU_affinity']==[8,9,10,11] and m['profile']['official_Torch_threads']==3 and m['profile']['reference_Torch_threads']==4 and m['profile']['profile_difference_maxabs']==1e-5 and m['profile']['actual_head_calls']==770,'fixed769_profile_before_results')
 count=len(indices);require(m['unique_feature_loads']==m['missing_head_tiles']==count and m['application_feature_read_bytes']==count*67108864,'manifest_exact_budget')
 return {'feature_loads':count,'head_tiles':count,'feature_bytes':count*67108864,'role_head_tiles':roles}

def validate_profile(spec,*,guard):
 p=json.loads(read(*spec.command.quiescence_profile_pin));pins=dict(spec.command.readonly_file_pins)
 m=json.loads(read(spec.cwd+'/tail-manifest.json',p['tail_manifest_sha256']));original=json.loads(read(spec.cwd+'/eval864-inputs.json',INPUT_SHA));budget=validate_tail_manifest(m,original)
 require(pins.get(spec.cwd+'/tail-manifest.json')==p['tail_manifest_sha256'],'frozen_tail_manifest')
 require(p['schema_version']==1 and p['purpose']==SCOPE and p['gpu_uuid']==spec.gpu_uuid==GPU and p['policy_sha256']==spec.policy.fingerprint
  and p['worker_sha256']==spec.command.entrypoint_sha256 and p['protocol_sha256']==guard.QUIESCENCE_PROTOCOL_SHA256
  and p['maximum_backbone_forwards']==p['official7B_model_loads']==p['new_head_optimizer_updates']==p['selection_head_chunks']==0
  and p['evaluation_tiles']==budget['head_tiles'] and p['feature_cache_loads']==budget['feature_loads'] and p['total_wall_limit_seconds'] is None and p['input_manifest_sha256']==INPUT_SHA and p['plan_sha256']==PLAN_SHA
  and p['CPU_helper_sha256']==HELPER_SHA and p['original_CPU_helper_sha256']==OLD_HELPER_SHA
  and p['CPU_threads']==3 and p['reserved_CPU_cores']==4 and p['assigned_CPU_affinity']==[8,9,10,11] and p['profile_diagnostic_head_calls']==1 and p['actual_head_call_budget']==770 and p['private_memory_high_bytes']==p['private_memory_max_bytes']==12*1024**3
  and pins.get(spec.cwd+'/eval864-inputs.json')==INPUT_SHA and pins.get(spec.cwd+'/eval864-io.py')==HELPER_SHA
  and pins.get(spec.cwd+'/original-patch-head-cpu.py')==OLD_HELPER_SHA and pins.get(spec.cwd+'/residual-head.py')==HEAD_DEFINITION_SHA
  and pins.get(spec.cwd+'/head-binding.json')==p['head_binding_sha256'],'exact_CPU_eval864_profile')
 binding=json.loads(read(spec.cwd+'/head-binding.json',p['head_binding_sha256']))
 trial=module(spec.cwd+'/trial-binding.py',TRIAL_HELPER_SHA,'_uniform_trial_binding')
 trial.validate_binding(binding)
 require(pins.get(spec.cwd+'/trial-binding.py')==TRIAL_HELPER_SHA
  and pins.get(spec.cwd+'/final-head200.pt')==binding['checkpoint']['sha256'],'exact_trial_final200_binding')
 return p
def validate_approval(spec,*,guard,monitor=None):
 p=validate_profile(spec,guard=guard);pins=dict(spec.command.readonly_file_pins);a=json.loads(read(*spec.command.training_approval_pin))
 require(a=={'schema_version':1,'purpose':SCOPE,'training_run_id':spec.job_id,'chunk_index':0,'request_sha256':pins.get(spec.cwd+'/image-feature-request.json')},'owned_eval_approval')
 request=json.loads(read(spec.cwd+'/image-feature-request.json',a['request_sha256']))
 require(request=={'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'profile_sha256':spec.command.quiescence_profile_pin[1],
  'inputs_sha256':INPUT_SHA,'IO_helper_sha256':HELPER_SHA,'head_binding_sha256':p['head_binding_sha256'],'tail_manifest_sha256':p['tail_manifest_sha256']},'exact_eval_request')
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
  'feature_cache_loads':0,'feature_payload_read_bytes':0,'head_definition_sha256':HEAD_DEFINITION_SHA,'head_evaluation_tiles':0,'role_head_evaluation_tiles':{'CAL':0,'DEV':0},'old_results_or_features_modified':False,'feature_payload_transferred_bytes':0,
  'images':[],'metadata_files':[],'scored_images':[],'official_Torch_threads':3,'assigned_CPU_affinity':[8,9,10,11],'reused95_Torch_threads':4,'mixed_thread_profile_explicit':True,'profile_reference_head_calls':0,'actual_head_calls':0,'source_pre_post_verified':False,'no_more_GPU_launches':False}
 gate=None
 try:
  pacer.boundary('initializing',force=True);pacer.boundary('cpu_maintenance',force=True)
  require(sorted(os.sched_getaffinity(0))==[8,9,10,11],'own_assigned4core_affinity');torch.set_num_threads(3);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False;torch.use_deterministic_algorithms(True)
  helper=module(out/'eval864-io.py',HELPER_SHA,'_Surface_eval864_IO');old=module(out/'original-patch-head-cpu.py',OLD_HELPER_SHA,'_Surface_eval864_oldmath')
  profile=validate_profile(spec,guard=guard);head_binding=json.loads(read(out/'head-binding.json',profile['head_binding_sha256']))
  import io,struct
  cp=torch.load(io.BytesIO(read(out/'final-head200.pt',head_binding['checkpoint']['sha256'],limit=4*1024**2)),map_location='cpu',weights_only=True)
  trial=module(out/'trial-binding.py',TRIAL_HELPER_SHA,'_uniform_trial_checkpoint_binding');trial.qualify_checkpoint_metadata(cp,head_binding)
  with torch.random.fork_rng(devices=[]):model=module(out/'residual-head.py',HEAD_DEFINITION_SHA,'_residual32_definition').make_model(torch)
  model.load_state_dict(cp['model_state'],strict=True);model.eval().requires_grad_(False)
  require(sum(parameter.numel() for parameter in model.parameters())==135233,'exact_residual32_parameter_count')
  mean=cp['TRAIN_mean'];std=cp['TRAIN_population_std_floor1e6']
  require(tuple(mean.shape)==tuple(std.shape)==(4096,) and mean.device.type==std.device.type=='cpu'
   and mean.dtype==std.dtype==torch.float32 and bool(torch.isfinite(mean).all()) and bool(torch.isfinite(std).all()) and bool((std>=1e-6).all()),'fixed_CPU_statistics')
  stats=sha(struct.pack('<8192f',*mean.tolist(),*std.tolist()))
  require(stats==head_binding['fixed_statistics_SHA'] and old.fingerprint(model)==head_binding['head_state_SHA'],'fixed_local_head_and_statistics')
  base.update(trial=head_binding['trial'],TRAIN_positive_rows=head_binding['TRAIN_positive_rows'],TRAIN_positive_photos=head_binding['TRAIN_positive_photos'],TRAIN_original_GT_boxes=head_binding['TRAIN_original_GT_boxes'],positive_sampler=head_binding['positive_sampler'],head_binding_sha256=profile['head_binding_sha256'],head_checkpoint_sha256=head_binding['checkpoint']['sha256'],
   head_state_SHA_before=old.fingerprint(model),fixed_statistics_SHA=stats,local_training_result_sha256=head_binding['local_training_result']['sha256'],prior_local_optimizer_updates=200)
  manifest=json.loads(read(out/'tail-manifest.json',profile['tail_manifest_sha256']));budget=validate_tail_manifest(manifest,d)
  base.update(original_partial_job=manifest['original_job_id'],tail_manifest_sha256=profile['tail_manifest_sha256'],exact_missing_budget=budget,original_attempted_calls_unknown_preserved=True)
  gate=helper.EvalReadGate(cgroup,boundary=boundary);allowed={item['original_row']['full_feature']['path']:item['original_row']['full_feature'] for item in manifest['rows']};stage='only_exact_missing_original_indices'
  for item in manifest['rows']:
   index=item['original_index'];r=item['original_row']
   boundary()
   started=time.monotonic();blob=helper.read_feature(r['full_feature'],allowed=allowed,gate=gate);base['feature_cache_loads']+=1;base['feature_payload_read_bytes']+=len(blob)
   values=torch.frombuffer(bytearray(blob),dtype=torch.float32).clone().reshape(4096,4096);blob=None
   require(bool(torch.isfinite(values).all()),'finite_existing_features')
   require(torch.get_num_threads()==3 and sorted(os.sched_getaffinity(0))==[8,9,10,11],'official3threads_same4cores')
   reference=None
   if index==manifest['rows'][0]['original_index']:
    require(index==95 and base['profile_reference_head_calls']==0,'firstmissing_only_diagnostic')
    torch.set_num_threads(4);require(torch.get_num_threads()==4,'reference4threads');reference=old.score(torch,values,model,mean,std);base['profile_reference_head_calls']+=1;base['actual_head_calls']+=1
    torch.set_num_threads(3);require(torch.get_num_threads()==3,'restore_official3threads')
   logits=old.score(torch,values,model,mean,std);base['actual_head_calls']+=1
   if reference is not None:
    require(tuple(reference.shape)==tuple(logits.shape)==(4096,) and bool(torch.isfinite(reference).all()) and bool(torch.isfinite(logits).all()),'finite4096_profile_pair')
    diff=float((reference-logits).abs().max());proof={'schema_version':1,'purpose':'firstmissing_Torch4_reference_vs_Torch3_official_operational_profile_v1','job_id':spec.job_id,'original_index':index,'feature_sha256':r['full_feature']['sha256'],'checkpoint_sha256':head_binding['checkpoint']['sha256'],'head_state_SHA':old.fingerprint(model),'reference_Torch_threads':4,'official_Torch_threads':3,'assigned_CPU_affinity':sorted(os.sched_getaffinity(0)),'shape':[4096],'both_finite':True,'reference_FP32_le_SHA':sha(struct.pack('<4096f',*reference.tolist())),'official_FP32_le_SHA':sha(struct.pack('<4096f',*logits.tolist())),'max_absolute_difference':diff,'predeclared_max_absolute_difference':1e-5,'passed':diff<=1e-5,'feature_reads':1,'diagnostic_reference_head_calls':1,'official_head_calls_this_feature':1,'reference_excluded_from_official_maps_and_CALcut':True}
    base['thread_profile_proof']=write(out/'thread-profile-first-missing-v1.json',proof);reference=None
    require(proof['passed'],'predeclared_profile_difference_no_sweep');require(proof['head_state_SHA']==head_binding['head_state_SHA'],'profile_no_weight_mutation')
   score=float(logits.max())
   map_pin=write(out/f'logit-map-{55+index:04d}.json',{'schema_version':1,'purpose':'Surface_native64grid_supervised_patch_logits_v1','job_id':spec.job_id,'role':r['role'],
    'sample_id':r['source_sample_id'],'tile_sample_id':r['sample_id'],'tile_index':r['tile_index'],'crop_xyxy':r['crop_xyxy'],'image_score':score,
    'patch_map':logits.reshape(64,64).tolist(),'feature_sha256':r['full_feature']['sha256'],'patch_normalized_features_sha256':r['patch_normalized_features_sha256'],
    'patch_shape':r['patch_shape'],'tile_decoded_pixel_sha256':r['tile_decoded_pixel_sha256'],'confidence':None,'defect_type':None})
   row={**r,'patch_map':map_pin,'image_score':score};base['images'].append(row);base['head_evaluation_tiles']+=1;base['role_head_evaluation_tiles'][r['role']]+=1
   base['metadata_files'].append(write(out/f'evaluation-metadata-{55+index:04d}.json',row));base['last_head_tile_seconds']=time.monotonic()-started;values=logits=None
  require(base['feature_cache_loads']==budget['feature_loads'] and base['feature_payload_read_bytes']==budget['feature_bytes'] and base['head_evaluation_tiles']==budget['head_tiles'] and base['role_head_evaluation_tiles']==budget['role_head_tiles'] and len(base['images'])==len(base['metadata_files'])==budget['head_tiles'],'exact_missing_reads_head_calls_and_metadata')
  require(base['profile_reference_head_calls']==1 and base['actual_head_calls']==770 and torch.get_num_threads()==3,'exact769official_plus1diagnostic');base.update(head_state_SHA=old.fingerprint(model),cached_feature_SHA_preserved=True)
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
