"""Root-owned CUDA head-only continuation200->400; no standalone execution."""
from pathlib import Path
from types import ModuleType
import argparse,hashlib,json,os,sys,time,math
ROOT=Path(__file__).resolve().parents[1];QA=ROOT/'qa-output/surface7b-residual32-resume400-CUDA-v1';OUT=ROOT/'runtime/surface7b-residual32-resume400-CUDA-v1'
INPUT=ROOT/'qa-output/surface7b-TRAIN-margin-summary-v1/inputs-v1.json';PLAN=ROOT/'configs/training/surface7b-residual32-resume400-CUDA-v1.plan.json'
CP_SHA='b480a119a0c1c729f493fe7d7118a8162516648e4af275b6c14fa6d97149c581';INPUT_SHA='309e4a5ab3698a8ffbb71af4b7e88fde3f34072b4bf88089ce341256409a55b2';PARAMS={'linear.weight','linear.bias','hidden.weight','hidden.bias','residual_output.weight'}
def require(v,c):
 if v is not True:raise ValueError('residual32_resume400_'+c)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,digest=None):
 b=Path(p).read_bytes();require(len(b)<16*1024**2 and (digest is None or sha(b)==digest),'bounded_static_SHA');return b
def module(p,digest):
 m=ModuleType('_resume_'+p.stem);m.__file__=str(p);exec(compile(read(p,digest),str(p),'exec'),m.__dict__);return m
def save(p,d,replace=False):
 q=p.with_suffix(p.suffix+'.part') if replace else p
 with q.open('x',encoding='utf8') as f:json.dump(d,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 if replace:os.replace(q,p)
def model_sha(model,old):
 class CPUState:
  def state_dict(self):return {n:v.detach().cpu() for n,v in model.state_dict().items()}
 return old.fingerprint(CPUState())
def optimizer_sha(torch,state):
 h=hashlib.sha256();h.update(json.dumps(state['param_groups'],sort_keys=True,separators=(',',':')).encode())
 for key,row in sorted(state['state'].items()):
  h.update(str(key).encode()+b'\0')
  for name,value in sorted(row.items()):
   h.update(name.encode()+b'\0')
   if torch.is_tensor(value):
    h.update(str(value.dtype).encode()+str(list(value.shape)).encode());h.update(value.detach().cpu().contiguous().numpy().tobytes())
   else:h.update(json.dumps(value,sort_keys=True).encode())
 return h.hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--freeze-sha256',required=True);a=p.parse_args();require(os.name=='nt' and os.environ.get('CUDA_VISIBLE_DEVICES')=='GPU-00000000-0000-4000-8000-755f55d0b2f8' and os.environ.get('CUBLAS_WORKSPACE_CONFIG')==':4096:8','owned_fixed_CUDA_environment')
 fr=QA/'Root-source-freeze-v1.json';freeze=json.loads(read(fr,a.freeze_sha256));require(freeze['review_state']=='Root_reviewed_frozen','Root_review');pins={str((ROOT/q['path']).resolve()):q for q in freeze['source_pins']}
 def check():
  for path,q in pins.items():require(len(read(path,q['sha256']))==q['bytes'],'immutable_source')
 check();inp=json.loads(read(INPUT,INPUT_SHA));plan=json.loads(read(PLAN,pins[str(PLAN.resolve())]['sha256']));require(plan['start_step']==200 and plan['final_step']==400 and plan['new_optimizer_updates']==200 and plan['new_row_forward_exposures']==6651800 and plan['checkpoint_steps']==[250,300,400],'finite_continuation_plan')
 startdoc=json.loads(read(QA/'owned-training-start-v1.json'));require(startdoc['private_job']['pid']==os.getpid() and startdoc['resume_checkpoint']['sha256']==CP_SHA and startdoc['source_freeze']['sha256']==a.freeze_sha256,'exact_owned_suspended_job_claim')
 require(not OUT.exists(),'fresh_output');OUT.mkdir();started=time.monotonic();CPU=time.process_time();torch=None;dll=None
 result={'schema_version':1,'purpose':plan['purpose'],'trial':plan['trial'],'state':'failed_preserved_not_performance_zero','source_freeze_sha256':a.freeze_sha256,'plan_sha256':pins[str(PLAN.resolve())]['sha256'],'inputs_sha256':INPUT_SHA,'new_7B_loads':0,'backbone_forwards':0,'CAL_DEV_fit_or_scores':False,'feature_application_read_bytes':0,'new_optimizer_updates_completed':0,'total_optimizer_step_before':200,'normal_wall_limit':None,'device_change':plan['device_change'],'diagnostic_forward_rowviews':{'final_original_pool':0}}
 helperpath=ROOT/'tools/score-surface7b-TRAIN-margin-local-v1.py';helper=module(helperpath,pins[str(helperpath.resolve())]['sha256']);gpu_samples=[]
 def boundary():
  require(not (QA/'STOP').exists() and not (OUT/'STOP').exists(),'STOP_ours');require(helper.available()>=2*1024**3,'host_RAM_floor2GiB')
  if torch is not None and torch.cuda.is_initialized():
   free,total=torch.cuda.mem_get_info();allocated=torch.cuda.memory_allocated();reserved=torch.cuda.memory_reserved();require(free>=3*1024**3 and reserved<=4*1024**3,'local_display_reserve_and_allocator_budget');gpu_samples.append({'free_bytes':free,'allocated_bytes':allocated,'reserved_bytes':reserved})
 try:
  boundary();site=ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages';sys.path.insert(0,str(site));dll=os.add_dll_directory(str(site/'torch/lib'));import torch as t;torch=t;require(Path(torch.__file__).resolve()==site/'torch/__init__.py' and torch.__version__=='2.9.1+cu128','fixed_torch_origin_version');torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False;torch.backends.cudnn.benchmark=False;torch.set_float32_matmul_precision('highest')
  binding=json.loads(read(ROOT/plan['closed200_binding']['path'],plan['closed200_binding']['sha256']));qpath=ROOT/'mnc_harness/surface7b_residual32_binding_v1.py';qual=module(qpath,pins[str(qpath.resolve())]['sha256']);qual.validate_binding(binding)
  docs={name:json.loads(read(binding[name]['path'],binding[name]['sha256'])) for name in ('local_training_result','local_CPU_completion','training_plan','original_inputs','local_CPU_source_freeze')};qual.qualify_local(binding,docs['local_training_result'],docs['local_CPU_completion'],docs['training_plan'],docs['original_inputs'],docs['local_CPU_source_freeze'])
  trigger=json.loads(read(ROOT/plan['trigger_actual_score']['path'],plan['trigger_actual_score']['sha256']));require(trigger['image_counts']=={'tp':3,'fn':9,'fp':0,'tn':20} and trigger['location']['native200']['matched']==1 and trigger['trial_experiment_adopt_gate_met'] is True,'actual200_gate_pass_trigger')
  # The only deserialized input is our closed200 checkpoint, weights_only, ownedJob.
  import io
  cpraw=read(ROOT/plan['resume_checkpoint']['path'],CP_SHA);cp=torch.load(io.BytesIO(cpraw),map_location='cpu',weights_only=True);qual.qualify_checkpoint_metadata(cp,binding);require(set(cp['model_state'])==PARAMS and len(cp['optimizer_state']['state'])==5,'complete_CP200_model_optimizer')
  oldpath=ROOT/'mnc_harness/surface7b_patch_head_cpu_v1.py';fixedpath=ROOT/'mnc_harness/surface7b_hardnegative_cpu_v1.py';old=module(oldpath,pins[str(oldpath.resolve())]['sha256']);fixed=module(fixedpath,pins[str(fixedpath.resolve())]['sha256']);mean=cp['TRAIN_mean'];std=cp['TRAIN_population_std_floor1e6'];require(fixed.statistics_sha(mean,std)==plan['statistics_SHA']==inp['fixed_statistics_SHA'],'same_original_stats')
  data=torch.empty((33259,4096),device='cpu',dtype=torch.float32);positive={};negative={};offset=0;proofs=[];labels=[]
  for ordinal,r in enumerate(inp['rows']):
   boundary();ref=r['feature'];path=Path(ref['path']);require(helper.identity(path.lstat())==r['local_identity'],'current_original_identity');n=len(r['labels']);require(n==len(r['source_sample_ids'])==len(r['original_GT_indices']) and n*16384==ref['bytes'],'row_sizes')
   h=hashlib.sha256();count=0
   with path.open('rb') as f:
    require(helper.identity(os.fstat(f.fileno()))==r['local_identity'],'FD_before')
    while True:
     blob=f.read(1024*16384)
     if not blob:break
     boundary();h.update(blob);count+=len(blob);result['feature_application_read_bytes']+=len(blob);require(len(blob)%16384==0 and count<=ref['bytes'],'bounded_read');v=torch.frombuffer(bytearray(blob),dtype=torch.float32).reshape(-1,4096);require(bool(torch.isfinite(v).all()) and bool((torch.abs(torch.linalg.vector_norm(v,dim=1)-1)<=1e-4).all()),'finite_unit_vectors');data[offset+(count-len(blob))//16384:offset+count//16384].copy_(v)
    require(count==ref['bytes'] and h.hexdigest()==ref['sha256'] and helper.identity(os.fstat(f.fileno()))==helper.identity(path.lstat())==r['local_identity'],'one_necessary_read_SHA_FD')
   for j,(label,sid,gid) in enumerate(zip(r['labels'],r['source_sample_ids'],r['original_GT_indices'])):
    require(type(label)is bool and r['original_role'] in ('TRAIN','REF'),'original_roles_labels');labels.append(label)
    if label:
     require(r['original_role']=='TRAIN' and type(gid)is int,'original_positive_GT');positive.setdefault((sid,gid),[]).append(offset+j)
    else:
     require(gid is None,'negative_not_GT');negative.setdefault((r['original_role'],sid),[]).append(offset+j)
   proofs.append({'ordinal':ordinal,'sha256':h.hexdigest(),'bytes':count,'FD_identity_verified':True});offset+=n
  require(offset==33259 and sum(labels)==2795 and len(labels)-sum(labels)==30464 and len(positive)==56 and len(negative)==75 and len({k[0] for k in positive})==43 and sum(k[0]=='REF' for k in negative)==32 and sum(k[0]=='TRAIN' for k in negative)==43 and result['feature_application_read_bytes']==544915456,'exact_original_bag_coverage')
  data.sub_(mean).div_(std);require(bool(torch.isfinite(data).all()),'same_CPU_fixed_standardization')
  archpath=ROOT/plan['architecture_source'];arch=module(archpath,plan['architecture_source_sha256']);model=arch.make_model(torch);model.load_state_dict(cp['model_state'],strict=True);before=model_sha(model,old);require(before==binding['head_state_SHA'],'exact_checkpoint200_weights_before_devicechange')
  group=cp['optimizer_state']['param_groups'];require(len(group)==1 and all(group[0][k]==v for k,v in {'lr':.001,'weight_decay':.01,'betas':(.9,.999),'eps':1e-8,'amsgrad':False,'maximize':False,'capturable':False,'differentiable':False}.items()),'unchanged_AdamW_settings')
  for state in cp['optimizer_state']['state'].values():
   require(set(state)=={'step','exp_avg','exp_avg_sq'} and int(state['step'].item())==200 and state['step'].device.type=='cpu' and all(bool(torch.isfinite(v).all()) for v in state.values()),'full_finite_optimizer_moments_and_CPUsteps200')
  # Constructor draws are discarded by restoring the exact saved CPU generator.
  torch.random.default_generator.set_state(cp['CPU_RNG']);CPU_rng_before=sha(cp['CPU_RNG'].numpy().tobytes());require(torch.equal(torch.random.default_generator.get_state(),cp['CPU_RNG']),'CPU_RNG200_exact_restored')
  torch.cuda.init();torch.cuda.set_per_process_memory_fraction(4*1024**3/torch.cuda.get_device_properties(0).total_memory,0);torch.cuda.manual_seed_all(20261017);CUDA_rng_before=sha(torch.cuda.get_rng_state(0).cpu().numpy().tobytes());torch.cuda.reset_peak_memory_stats();boundary()
  device=torch.cuda.get_device_properties(0);require('4070 Ti' in device.name and torch.cuda.device_count()==1,'fixed_local_device_visible_once')
  model=model.to('cuda');data=data.to('cuda');positive_mask=torch.tensor(labels,dtype=torch.bool,device='cuda');optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.01,betas=(.9,.999),eps=1e-8,amsgrad=False,foreach=False,fused=False);optimizer.load_state_dict(cp['optimizer_state'])
  # load_state_dict preserves scalar steps onCPU for noncapturableAdamW, moves
  # moment tensors to each GPU parameter. Prove all restored before any update.
  restored=optimizer_sha(torch,optimizer.state_dict());expected=optimizer_sha(torch,cp['optimizer_state']);require(restored==expected and model_sha(model,old)==before,'exact_optimizer_and_model200_after_device_transfer')
  for state in optimizer.state.values():require(state['step'].device.type=='cpu' and int(state['step'].item())==200 and state['exp_avg'].device.type==state['exp_avg_sq'].device.type=='cuda','CPUscalar_GPUmoments200')
  for group in optimizer.param_groups:group['foreach']=False;group['fused']=False
  require(torch.equal(torch.random.default_generator.get_state(),cp['CPU_RNG']),'CPU_RNG_still200');boundary();pre_update_peak={'allocated_bytes':torch.cuda.max_memory_allocated(),'reserved_bytes':torch.cuda.max_memory_reserved(),'free_bytes':torch.cuda.mem_get_info()[0]};require(pre_update_peak['reserved_bytes']<=4*1024**3,'actual_preupdate_memory_admission')
  result.update(resume_checkpoint=plan['resume_checkpoint'],resume_model_state_SHA=before,resume_optimizer_state_SHA=expected,restored_optimizer_state_SHA=restored,CPU_RNG200_SHA=CPU_rng_before,new_CUDA_RNG_seed=20261017,new_CUDA_RNG_SHA=CUDA_rng_before,prior_CUDA_RNG_present=False,sampling_RNG=cp['sampling_RNG'],pre_update_measured_GPU=pre_update_peak,device={'name':device.name,'UUID':plan['resource_profile']['GPU_UUID'],'total_memory_bytes':device.total_memory},feature_host_to_GPU_bytes=data.numel()*data.element_size())
  initial={name:p.detach().clone() for name,p in model.named_parameters()};grad_events={name:0 for name,p in model.named_parameters()};ledger=[];checkpoints=[]
  for step in range(201,401):
   boundary();model.train();optimizer.zero_grad(set_to_none=True);logits=model(data).flatten();require(bool(torch.isfinite(logits).all()),'finite_fullpool_logits');pl=torch.nn.functional.binary_cross_entropy_with_logits(logits[positive_mask],torch.ones_like(logits[positive_mask]),reduction='mean');nl=torch.nn.functional.binary_cross_entropy_with_logits(logits[~positive_mask],torch.zeros_like(logits[~positive_mask]),reduction='mean');loss=.5*(pl+nl);require(bool(torch.isfinite(loss)),'finite_same_BCE');loss.backward();norms={}
   for name,param in model.named_parameters():
    require(param.grad is not None and bool(torch.isfinite(param.grad).all()),'finite_gradient');norms[name]=float(torch.linalg.vector_norm(param.grad));grad_events[name]+=int(bool((param.grad!=0).any()))
   optimizer.step();torch.cuda.synchronize();steps={name:int(optimizer.state[param]['step'].item()) for name,param in model.named_parameters()};require(set(steps)==PARAMS and all(v==step for v in steps.values()) and all(optimizer.state[param]['step'].device.type=='cpu' for param in model.parameters()),'actual_CPUscalar_steps201to400');result['new_optimizer_updates_completed']=step-200;result['total_optimizer_step_after']=step
   ledger.append({'total_step':step,'new_step':step-200,'actual_optimizer_steps':steps,'loss':float(loss.detach()),'positive_patch_BCE':float(pl.detach()),'negative_patch_BCE':float(nl.detach()),'gradient_L2':norms,'new_nonzero_data_gradient_events':dict(grad_events),'new_cumulative_row_forward_exposures':(step-200)*33259,'total_cumulative_row_forward_exposures':step*33259})
   if step==300:require(all(grad_events[n]>0 and float(torch.linalg.vector_norm(param.detach()-initial[n]))>0 for n,param in model.named_parameters()),'all_layers_continued_real_data_gradient_and_change')
   save(OUT/'training-progress-v1.json',{'total_step':step,'new_updates':step-200,'ledger':ledger,'head_state_SHA':model_sha(model,old),'not_performance_score':True},replace=True)
   if step in (250,300,400):
    cpout={'schema_version':1,'purpose':plan['purpose'],'trial':plan['trial'],'architecture':arch.ARCHITECTURE,'parameter_count':arch.PARAMETERS,'step':step,'new_updates':step-200,'model_state':{n:v.detach().cpu() for n,v in model.state_dict().items()},'optimizer_state':optimizer.state_dict(),'CPU_RNG':torch.random.default_generator.get_state(),'CUDA_RNG':torch.cuda.get_rng_state_all(),'sampling_RNG':None,'resume_checkpoint':plan['resume_checkpoint'],'resume_optimizer_state_SHA':expected,'TRAIN_mean':mean,'TRAIN_population_std_floor1e6':std,'statistics_SHA':plan['statistics_SHA'],'inputs_sha256':INPUT_SHA,'plan_sha256':result['plan_sha256'],'architecture_source_sha256':plan['architecture_source_sha256'],'positive_rows':2795,'negative_rows':30464,'optimizer_row_forward_exposures':step*33259,'new_optimizer_row_forward_exposures':(step-200)*33259,'patch_draws':{'positive':2795*step,'negative':30464*step},'device_change':plan['device_change'],'diagnostic_forward_rowviews':dict(result['diagnostic_forward_rowviews'])}
    path=OUT/f'patch-head{step}.pt'
    with path.open('xb') as f:torch.save(cpout,f);f.flush();os.fsync(f.fileno())
    checkpoints.append({'path':str(path),'sha256':sha(path.read_bytes()),'bytes':path.stat().st_size,'step':step})
  optimizer.zero_grad(set_to_none=True);model.eval();after=model_sha(model,old);require(after!=before and set(steps)==PARAMS and all(v==400 for v in steps.values()) and result['new_optimizer_updates_completed']==200,'actual200_new_updates_no_reset')
  with torch.inference_mode():
   z=model(data).flatten();fit={'rows':33259,'positive_above0':int((z[positive_mask]>0).sum()),'negative_above0':int((z[~positive_mask]>0).sum()),'negative_max':float(z[~positive_mask].max()),'positive_min':float(z[positive_mask].min()),'not_CALDEV':True};result['diagnostic_forward_rowviews']['final_original_pool']=33259
  boundary();require(torch.equal(torch.random.default_generator.get_state(),cp['CPU_RNG']),'fullpool_no_CPU_sampling_RNG_draws');result.update(state='complete_residual32_resumed400_CUDA_unscored',architecture=arch.ARCHITECTURE,parameter_count=arch.PARAMETERS,architecture_source_sha256=plan['architecture_source_sha256'],head_state_SHA_before=before,head_state_SHA=after,fixed_statistics_SHA=plan['statistics_SHA'],head_checkpoint=checkpoints[-1],checkpoints=checkpoints,optimizer_actual_parameter_steps=steps,new_optimizer_and_exposure_ledger_200=ledger,new_nonzero_data_gradient_events=grad_events,new_row_forward_exposures=6651800,cumulative_row_forward_exposures=13303600,new_positive_row_exposures=559000,new_negative_row_exposures=6092800,positive_rows=2795,negative_rows=30464,original_TRAIN_positive_photos=43,original_bbox_GT=56,feature_read_proofs=proofs,TRAIN_fit_diagnostic=fit,CUDA_peak_allocated_bytes=torch.cuda.max_memory_allocated(),CUDA_peak_reserved_bytes=torch.cuda.max_memory_reserved(),CUDA_free_min_bytes=min(r['free_bytes'] for r in gpu_samples),GPU_boundary_samples=len(gpu_samples),CPU_RNG_after_SHA=sha(torch.random.default_generator.get_state().numpy().tobytes()),CUDA_RNG_after_SHA=sha(torch.cuda.get_rng_state(0).cpu().numpy().tobytes()),checkpoint400_written_before_final_TRAIN_diagnostic=True,only_final400_allowed_for_CALDEV=True)
 except BaseException as error:result.update(error_type=type(error).__name__,error=str(error)[:600])
 finally:
  result.update(wall_seconds=time.monotonic()-started,CPU_process_seconds=time.process_time()-CPU,CUDA_context_initialized=False if torch is None else torch.cuda.is_initialized())
  try:check();result['source_post_verified']=True
  except Exception as error:result.update(source_post_verified=False,source_error_type=type(error).__name__)
  save(OUT/'local-training-result-v1.json',result)
  if dll is not None:dll.close()
 return 0 if result['state']=='complete_residual32_resumed400_CUDA_unscored' and result['source_post_verified'] else 1
if __name__=='__main__':raise SystemExit(main())
