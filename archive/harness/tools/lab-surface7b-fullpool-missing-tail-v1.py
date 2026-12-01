"""Exact missing feature/head complement only; original final200 heads unchanged."""
from pathlib import Path
from types import ModuleType
import hashlib,json,os,stat,sys,time

SCOPE='surface7B_FULLPOOL_exact_missing_head_tail_CPU_v1'
GPU='GPU-00000000-0000-4000-8000-10eaa1d94080'
INPUT_SHA='92de4009aa867ecc19d2c5728094a0dcd9709355b716e4589e5400a537ee1c23'
PLAN_SHA='eb3739ef8de4624379fcfcf02d53295ec7473af9f9ad2b7e76b58969e01102f9'
HELPER_SHA='89eceaaf45742d153d451bcafd44b23df5781aaed22cf7ab72e030638264e3c6'
OLD_HELPER_SHA='86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4'
TRIAL_HELPERS={'B': ('surface7b_fullpool_pair_binding_v1.py', '6fdd770bb1f794dc4ad492874231048a2635634f1da20d1ec862b305a4a8fc09'), 'G': ('surface7b_fullpool_pair_binding_v1.py', '6fdd770bb1f794dc4ad492874231048a2635634f1da20d1ec862b305a4a8fc09')}
TRIAL_NAMES={'B': 'FULLPOOL_patchBCE', 'G': 'FULLPOOL_groupMAXBCE'}

def require(v,c):
 if v is not True:raise ValueError('paired_FULLPOOL_eval864_'+c)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def read(p,pin=None,limit=8*1024**2):
 p=Path(p);a=p.lstat();require(stat.S_ISREG(a.st_mode) and not p.is_symlink() and a.st_uid==1015 and a.st_nlink==1 and stat.S_IMODE(a.st_mode)==0o600 and 0<a.st_size<=limit,'private_bounded_input')
 b=p.read_bytes();require(key(a)==key(p.lstat()) and (pin is None or sha(b)==pin),'input_changed');return b
def write(p,v):
 p=Path(p);b=canonical(v)
 with p.open('xb') as f:os.chmod(p,0o600);f.write(b);f.flush();os.fsync(f.fileno())
 return {'path':str(p),'sha256':sha(b),'bytes':len(b)}
def module(p,pin,name):
 m=ModuleType(name);m.__file__=str(p);sys.modules[name]=m;exec(compile(read(p,pin),str(p),'exec'),m.__dict__);return m
def configure_quiet_timing(protocol):
 require((protocol.QUIET_SECONDS,protocol.SAMPLE_GAP_SECONDS,protocol.BURST_SECONDS)==(2.1,.5,4.),'original_quiet_protocol');protocol.SETTLE_SECONDS=2.6;protocol.RELEASE_WAIT_SECONDS=7.
def validate_tail_manifest(m,original):
 require(m['schema_version']==1 and m['purpose']=='surface7B_fullpool_pair_missing_tail_manifest_v1' and m['original_job_id']=='00000000-0000-4000-8000-3054ba1e709b' and m['input_manifest_sha256']==INPUT_SHA,'exact_original_tail_scope')
 require(m['original_failed_report']['sha256']=='096e86397d0afc3e5283658ce86d5ab69c570493add69d8253d1e8be2168effd' and m['original_failed_report']['bytes']==104984,'preserved_failed_parent')
 require(len(original['rows'])==864 and set(m['reused_map_records'])=={'B','G'},'same_original864_and_two_heads')
 reused={};missing={tag:set() for tag in ('B','G')};roles={tag:{'CAL':0,'DEV':0} for tag in ('B','G')}
 for tag in ('B','G'):
  rows=m['reused_map_records'][tag];ids=[r['index'] for r in rows]
  require(ids==sorted(set(ids)) and all(type(i)is int and 0<=i<864 for i in ids),'unique_qualified_prior_map_ids_'+tag)
  for record in rows:
   ref=record['map'];require(type(ref['sha256'])is str and len(ref['sha256'])==64 and 0<ref['bytes']<=256*1024,'qualified_prior_map_pin_'+tag)
  reused[tag]=set(ids)
 indices=[r['original_index'] for r in m['rows']]
 require(indices==sorted(set(indices)) and 0<len(indices)<=864,'finite_unique_missing_feature_indices')
 for row in m['rows']:
  index=row['original_index'];require(type(index)is int and 0<=index<864 and row['original_row']==original['rows'][index],'exact_missing_original_feature_row')
  tags=row['missing_tags'];require(tags and tags==[tag for tag in ('B','G') if tag in tags] and len(tags)==len(set(tags)),'ordered_unique_missing_heads')
  for tag in tags:missing[tag].add(index);roles[tag][original['rows'][index]['role']]+=1
 for tag in ('B','G'):require(missing[tag]==set(range(864))-reused[tag] and not missing[tag]&reused[tag],'exact_missing_complement_no_repeated_head_'+tag)
 count=sum(map(len,missing.values()));require(0<count<1728,'some_preserved_work_no_full_restart')
 return {'feature_loads':len(indices),'head_tiles':count,'feature_bytes':len(indices)*67108864,'per_head':{tag:len(missing[tag]) for tag in ('B','G')},'per_head_roles':roles,'role_head_tiles':{role:sum(roles[tag][role] for tag in ('B','G')) for role in ('CAL','DEV')}}

def validate_profile(spec,*,guard):
 p=json.loads(read(*spec.command.quiescence_profile_pin));pins=dict(spec.command.readonly_file_pins)
 manifest=json.loads(read(spec.cwd+'/tail-manifest.json',p['tail_manifest_sha256']));original=json.loads(read(spec.cwd+'/eval864-inputs.json',INPUT_SHA));budget=validate_tail_manifest(manifest,original)
 require(pins.get(spec.cwd+'/tail-manifest.json')==p['tail_manifest_sha256'],'frozen_tail_manifest')
 require(p['schema_version']==1 and p['purpose']==SCOPE and p['gpu_uuid']==spec.gpu_uuid==GPU and p['policy_sha256']==spec.policy.fingerprint and p['worker_sha256']==spec.command.entrypoint_sha256 and p['protocol_sha256']==guard.QUIESCENCE_PROTOCOL_SHA256,'exact_profile_scope')
 require(p['maximum_backbone_forwards']==p['official7B_model_loads']==p['new_head_optimizer_updates']==p['selection_head_chunks']==0 and p['feature_cache_loads']==budget['feature_loads'] and p['evaluation_tiles']==budget['head_tiles'] and p['total_wall_limit_seconds'] is None and p['input_manifest_sha256']==INPUT_SHA and p['CPU_helper_sha256']==HELPER_SHA and p['original_CPU_helper_sha256']==OLD_HELPER_SHA and p['CPU_threads']==4 and p['private_memory_high_bytes']==p['private_memory_max_bytes']==12*1024**3,'exact_finite_paired_budget')
 require(pins.get(spec.cwd+'/eval864-inputs.json')==INPUT_SHA and pins.get(spec.cwd+'/eval864-io.py')==HELPER_SHA and pins.get(spec.cwd+'/original-patch-head-cpu.py')==OLD_HELPER_SHA and p['plan_sha256']==PLAN_SHA,'original_IO_inputs_math')
 for tag in ('B','G'):
  helper=module(spec.cwd+'/'+tag+'-trial-binding.py',TRIAL_HELPERS[tag][1],'_paired_'+tag+'_qualification')
  binding=json.loads(read(spec.cwd+'/'+tag+'-head-binding.json',p['head_binding_sha256'][tag]));helper.validate_binding(binding)
  require(binding['trial']==TRIAL_NAMES[tag] and pins.get(spec.cwd+'/'+tag+'-trial-binding.py')==TRIAL_HELPERS[tag][1] and pins.get(spec.cwd+'/'+tag+'-head-binding.json')==p['head_binding_sha256'][tag] and pins.get(spec.cwd+'/'+tag+'-head200.pt')==binding['checkpoint']['sha256'],'independent_qualified_final200_'+tag)
 return p
def validate_approval(spec,*,guard,monitor=None):
 p=validate_profile(spec,guard=guard);pins=dict(spec.command.readonly_file_pins);a=json.loads(read(*spec.command.training_approval_pin))
 require(a=={'schema_version':1,'purpose':SCOPE,'training_run_id':spec.job_id,'chunk_index':0,'request_sha256':pins.get(spec.cwd+'/image-feature-request.json')},'owned_paired_approval')
 request=json.loads(read(spec.cwd+'/image-feature-request.json',a['request_sha256']))
 require(request=={'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'profile_sha256':spec.command.quiescence_profile_pin[1],'inputs_sha256':INPUT_SHA,'IO_helper_sha256':HELPER_SHA,'head_binding_sha256':p['head_binding_sha256'],'tail_manifest_sha256':p['tail_manifest_sha256']},'exact_pair_request')
 d=json.loads(read(spec.cwd+'/eval864-inputs.json',INPUT_SHA));require(len(d['rows'])==864 and [r['role'] for r in d['rows']]==['CAL']*576+['DEV']*288,'same_original864_roles');return a
def claim_chunk(spec,approval,*,guard,identity_reader=None):
 validate_approval(spec,guard=guard);g=(identity_reader or guard.read_identity)(os.getpid());return write(Path(spec.cwd)/'image-feature-claim.json',{'job_id':spec.job_id,'guardian':{k:getattr(g,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')},'approval_sha256':spec.command.training_approval_pin[1]})
def require_claim(spec,*,guard):
 validate_approval(spec,guard=guard);c=json.loads(read(Path(spec.cwd)/'image-feature-claim.json'));g=guard.read_identity(c['guardian']['pid']);require(c['job_id']==spec.job_id and c['approval_sha256']==spec.command.training_approval_pin[1] and c['guardian']=={k:getattr(g,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')} and g.cwd==spec.cwd and g.uid==1015,'exact_live_guardian');return c

def run_entrypoint(spec,*,guard,torch,protocol):
 out=Path(spec.cwd);entered=time.monotonic();validate_approval(spec,guard=guard);d=json.loads(read(out/'eval864-inputs.json',INPUT_SHA));own=guard.read_identity(os.getpid());binding=json.loads(read(out/'quiescence-binding.json'));protocol.binding(binding);g=guard.read_identity(binding['guardian_key'][0])
 require(own.uid==g.uid==1015 and own.cwd==g.cwd==spec.cwd and own.pid==own.pgid and own.cgroup==g.cgroup and list(g.key)==binding['guardian_key'] and binding['worker']=={k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid')},'exact_owned_CPU_worker')
 require(os.environ.get('CUDA_VISIBLE_DEVICES')=='' and torch.cuda.is_initialized() is False,'CPU_hidden_no_CUDA_context')
 def no_cuda():require(torch.cuda.is_initialized() is False,'CPU_no_CUDA')
 def quiet_write(name,v):return guard._quiescence_write_once(spec,name,v,producer='worker')
 def optional(name):
  try:return json.loads(read(out/name))
  except FileNotFoundError:return None
 pacer=protocol.WorkerPacer(binding,write_once=quiet_write,read_optional=optional,synchronize=no_cuda)
 trace=[];last=None;stage='initializing';cgroup=Path('/sys/fs/cgroup')/own.cgroup.lstrip('/')
 def boundary():
  nonlocal last
  require(not (out/'STOP').exists(),'owned_STOP');require(os.statvfs(out).f_bavail*os.statvfs(out).f_frsize>=64*1024**3,'disk_reserve');no_cuda();now=time.monotonic()
  if len(trace)<128 and (last is None or now-last>=1):
   last=now;values={}
   for name in ('memory.current','memory.peak','memory.high','memory.max','memory.events','memory.pressure'):
    try:values[name]=(cgroup/name).read_text()[:16384]
    except FileNotFoundError:values[name]=None
   if not trace:require(values['memory.high'].strip()==values['memory.max'].strip()==str(12*1024**3),'actual12GiB_high_max')
   trace.append({'stage':stage,'elapsed_seconds':now-entered,'values':values})
  pacer.boundary('cpu_maintenance')
 base={'schema_version':1,'purpose':SCOPE,'job_id':spec.job_id,'state':'failed','worker':{k:getattr(own,k) for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')},'input_manifest_sha256':INPUT_SHA,'plan_sha256':PLAN_SHA,'new_backbone_forwards':0,'official7B_new_feature_forwards':0,'official7B_model_loads':0,'CPU_only_no_CUDA_context':True,'CUDA_context_initialized':False,'selection_head_chunks':0,'selection_head_rows':0,'new_head_optimizer_updates':0,'feature_cache_loads':0,'feature_payload_read_bytes':0,'head_evaluation_tiles':0,'role_head_evaluation_tiles':{'CAL':0,'DEV':0},'old_results_or_features_modified':False,'feature_payload_transferred_bytes':0,'heads':{},'source_pre_post_verified':False,'no_more_GPU_launches':False}
 gate=None
 try:
  pacer.boundary('initializing',force=True);pacer.boundary('cpu_maintenance',force=True);torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False;torch.use_deterministic_algorithms(True)
  helper=module(out/'eval864-io.py',HELPER_SHA,'_pair_IO');old=module(out/'original-patch-head-cpu.py',OLD_HELPER_SHA,'_pair_original_math');profile=validate_profile(spec,guard=guard)
  import io,struct
  models={};stats_by_tag={};photos={'B':{},'G':{}}
  for tag in ('B','G'):
   hb=json.loads(read(out/(tag+'-head-binding.json'),profile['head_binding_sha256'][tag]));qualifier=module(out/(tag+'-trial-binding.py'),TRIAL_HELPERS[tag][1],'_pair_'+tag+'_checkpoint')
   cp=torch.load(io.BytesIO(read(out/(tag+'-head200.pt'),hb['checkpoint']['sha256'],limit=4*1024**2)),map_location='cpu',weights_only=True);qualifier.qualify_checkpoint_metadata(cp,hb)
   with torch.random.fork_rng(devices=[]):model=torch.nn.Linear(4096,1,bias=True,device='cpu',dtype=torch.float32)
   model.load_state_dict(cp['model_state'],strict=True);model.eval().requires_grad_(False);mean=cp['TRAIN_mean'];std=cp['TRAIN_population_std_floor1e6']
   require(tuple(mean.shape)==tuple(std.shape)==(4096,) and mean.device.type==std.device.type=='cpu' and mean.dtype==std.dtype==torch.float32 and bool(torch.isfinite(mean).all()) and bool(torch.isfinite(std).all()) and bool((std>=1e-6).all()),'CPU_stats_'+tag)
   stats=sha(struct.pack('<8192f',*mean.tolist(),*std.tolist()));require(stats==hb['fixed_statistics_SHA'] and old.fingerprint(model)==hb['head_state_SHA'],'exact_finalhead_stats_'+tag)
   models[tag]=model;stats_by_tag[tag]=(mean,std)
   base['heads'][tag]={'trial':TRIAL_NAMES[tag],'head_binding_sha256':profile['head_binding_sha256'][tag],'head_checkpoint_sha256':hb['checkpoint']['sha256'],'head_state_SHA_before':old.fingerprint(model),'fixed_statistics_SHA':stats,'local_training_result_sha256':hb['local_training_result']['sha256'],'prior_local_optimizer_updates':200,'positive_sampler':hb['positive_sampler'],'TRAIN_positive_rows':hb['TRAIN_positive_rows'],'TRAIN_positive_photos':hb['TRAIN_positive_photos'],'TRAIN_original_GT_boxes':hb['TRAIN_original_GT_boxes'],'forward_row_exposures':hb['row_forward_exposures'],'training_objective':hb['trial'],'positive_bags':hb['positive_bags'],'negative_bags':hb['negative_bags'],'head_evaluation_tiles':0,'role_head_evaluation_tiles':{'CAL':0,'DEV':0},'images':[],'scored_images':[]}
  require(torch.equal(stats_by_tag['B'][0],stats_by_tag['G'][0]) and torch.equal(stats_by_tag['B'][1],stats_by_tag['G'][1]),'same_original_stats_both_heads')
  manifest=json.loads(read(out/'tail-manifest.json',profile['tail_manifest_sha256']));budget=validate_tail_manifest(manifest,d)
  base.update(original_partial_job=manifest['original_job_id'],tail_manifest_sha256=profile['tail_manifest_sha256'],exact_missing_budget=budget,original_attempted_calls_unknown_preserved=True)
  for tag in ('B','G'):base['heads'][tag]['metadata_files']=[]
  gate=helper.EvalReadGate(cgroup,boundary=boundary);allowed={row['original_row']['full_feature']['path']:row['original_row']['full_feature'] for row in manifest['rows']};stage='only_exact_missing_heads'
  for item in manifest['rows']:
   index=item['original_index'];r=item['original_row'];boundary()
   blob=helper.read_feature(r['full_feature'],allowed=allowed,gate=gate);base['feature_cache_loads']+=1;base['feature_payload_read_bytes']+=len(blob);values=torch.frombuffer(bytearray(blob),dtype=torch.float32).clone().reshape(4096,4096);blob=None;require(bool(torch.isfinite(values).all()),'finite_existing_features')
   for tag in item['missing_tags']:
    mean,std=stats_by_tag[tag];logits=old.score(torch,values,models[tag],mean,std);score=float(logits.max());head=base['heads'][tag]
    mp=write(out/f'{tag}-logit-map-{55+index:04d}.json',{'schema_version':1,'purpose':'Surface_native64grid_supervised_patch_logits_v1','job_id':spec.job_id,'role':r['role'],'sample_id':r['source_sample_id'],'tile_sample_id':r['sample_id'],'tile_index':r['tile_index'],'crop_xyxy':r['crop_xyxy'],'image_score':score,'patch_map':logits.reshape(64,64).tolist(),'feature_sha256':r['full_feature']['sha256'],'patch_normalized_features_sha256':r['patch_normalized_features_sha256'],'patch_shape':r['patch_shape'],'tile_decoded_pixel_sha256':r['tile_decoded_pixel_sha256'],'confidence':None,'defect_type':None})
    row={**r,'patch_map':mp,'image_score':score};head['images'].append(row);head['head_evaluation_tiles']+=1;head['role_head_evaluation_tiles'][r['role']]+=1;base['head_evaluation_tiles']+=1;base['role_head_evaluation_tiles'][r['role']]+=1
    photo=photos[tag].setdefault(r['source_sample_id'],{'sample_id':r['source_sample_id'],'role':r['role'],'image_score':score,'tiles':[]});photo['image_score']=max(photo['image_score'],score);photo['tiles'].append({'tile_index':r['tile_index'],'crop_xyxy':r['crop_xyxy'],'patch_map':mp,'feature_sha256':r['full_feature']['sha256']});head['metadata_files'].append(write(out/f'{tag}-evaluation-metadata-{55+index:04d}.json',row));logits=None
   values=None
  require(base['feature_cache_loads']==budget['feature_loads'] and base['feature_payload_read_bytes']==budget['feature_bytes'] and base['head_evaluation_tiles']==budget['head_tiles'] and base['role_head_evaluation_tiles']==budget['role_head_tiles'],'exact_missing_reads_and_scores')
  for tag in ('B','G'):
   head=base['heads'][tag];require(head['head_evaluation_tiles']==budget['per_head'][tag] and head['role_head_evaluation_tiles']==budget['per_head_roles'][tag] and len(head['metadata_files'])==len(head['images'])==budget['per_head'][tag],'only_missing_head_rows_'+tag)
   head.update(head_state_SHA=old.fingerprint(models[tag]),cached_feature_SHA_preserved=True);require(head['head_state_SHA']==head['head_state_SHA_before'],'no_head_mutation_'+tag)
  no_cuda();validate_approval(spec,guard=guard);base.update(state='complete',source_pre_post_verified=True)
 except Exception as error:base.update(error_type=type(error).__name__,error=str(error)[:512])
 finally:
  if gate is not None:base['IO_backpressure']=gate.evidence()
  base['bounded_memory_progress']=write(out/'memory-progress-v1.json',{'job_id':spec.job_id,'samples':trace,'maximum_samples':128,'source_scope':SCOPE})
  try:pacer.boundary('training',force=True)
  except Exception as error:base.update(state='failed',completion_handshake_error_type=type(error).__name__)
  base.update(elapsed_seconds=time.monotonic()-entered,no_more_GPU_launches=True,CUDA_context_initialized=torch.cuda.is_initialized(),pacing=pacer.evidence());quiet_write('quiescence-compute-finished.json',{'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':binding,'last_release':base['pacing']['last_release'],'no_more_gpu_launches':True});write(out/'image-feature-result.json',base)
 return 0 if base['state']=='complete' else 1
