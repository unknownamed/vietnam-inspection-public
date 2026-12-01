"""Matched full-pool patch-BCE versus grouped-MAX CPU200 pair; Root launches only."""
from pathlib import Path
from types import ModuleType
import argparse,hashlib,json,os,sys,time
ROOT=Path(__file__).resolve().parents[1];QA=ROOT/'qa-output/surface7b-fullpool-paired-local-head-v1'
INPUT=ROOT/'qa-output/surface7b-TRAIN-margin-summary-v1/inputs-v1.json'
PLAN=ROOT/'configs/training/surface7b-fullpool-paired-head200-v1.plan.json'
OUT=ROOT/'runtime/surface7b-fullpool-paired-local-head-v1'
def require(v,c):
 if v is not True:raise ValueError('grouped_MAX_'+c)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,digest=None):
 b=Path(p).read_bytes();require(len(b)<16*1024**2 and (digest is None or sha(b)==digest),'bounded_static_SHA');return b
def module(p,digest):
 m=ModuleType('_grouped_'+p.stem);m.__file__=str(p);exec(compile(read(p,digest),str(p),'exec'),m.__dict__);return m
def save(p,d,replace=False):
 q=p.with_suffix(p.suffix+'.part') if replace else p
 with q.open('x',encoding='utf-8') as f:json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 if replace:os.replace(q,p)
def main():
 p=argparse.ArgumentParser();p.add_argument('--freeze-sha256',required=True);a=p.parse_args();require(os.name=='nt' and os.environ.get('CUDA_VISIBLE_DEVICES')=='','Windows_CPU')
 fr=QA/'Root-source-freeze-v1.json';freeze=json.loads(read(fr,a.freeze_sha256));require(freeze['review_state']=='Root_reviewed_frozen','Root_review');pins={str((ROOT/q['path']).resolve()):q for q in freeze['source_pins']}
 def check():
  for path,q in pins.items():require(len(read(path,q['sha256']))==q['bytes'],'source_pin')
 check();require(str(INPUT.resolve()) in pins and pins[str(INPUT.resolve())]['sha256']=='309e4a5ab3698a8ffbb71af4b7e88fde3f34072b4bf88089ce341256409a55b2','original_inputs');inp=json.loads(read(INPUT,pins[str(INPUT.resolve())]['sha256']));plan=json.loads(read(PLAN,pins[str(PLAN.resolve())]['sha256']))
 require(plan['purpose']=='surface7B_original_TRAIN_matched_fullpool_pair_fresh200_v1' and plan['updates']==200 and plan['seed']==20261017 and plan['forward_row_exposures_per_head']==6651800 and plan['total_forward_row_exposures']==13303600,'finite_plan')
 require(not OUT.exists(),'fresh_output');OUT.mkdir();started=time.monotonic();CPU=time.process_time();torch=None
 result={'schema_version':1,'purpose':plan['purpose'],'state':'failed_preserved_not_performance_zero','source_freeze_sha256':a.freeze_sha256,'plan_sha256':pins[str(PLAN.resolve())]['sha256'],'inputs_sha256':pins[str(INPUT.resolve())]['sha256'],'new_7B_loads':0,'backbone_forwards':0,'CAL_DEV_fit_or_scores':False,'feature_application_read_bytes':0,'optimizer_updates_completed':0,'normal_wall_limit':None,'matched_fullpool_exposure_between_two_new_heads':True,'historical_minibatch_comparison_has_exposure_confound':True,'prior_sampled_forward_exposure_each_class':51200}
 helperpath=ROOT/'tools/score-surface7b-TRAIN-margin-local-v1.py';helper=module(helperpath,pins[str(helperpath.resolve())]['sha256'])
 def boundary():
  require(not (QA/'STOP').exists() and not (OUT/'STOP').exists(),'STOP_ours');require(helper.available()>=2*1024**3,'RAM_floor2GiB')
  if torch is not None:require(not torch.cuda.is_initialized(),'no_CUDA')
 try:
  boundary();site=ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages';sys.path.insert(0,str(site));dll=os.add_dll_directory(str(site/'torch/lib'));import torch as t;torch=t;require(Path(torch.__file__).resolve()==site/'torch/__init__.py','runtime_origin');torch.set_num_threads(4);torch.use_deterministic_algorithms(True)
  oldpath=ROOT/'mnc_harness/surface7b_patch_head_cpu_v1.py';fixedpath=ROOT/'mnc_harness/surface7b_hardnegative_cpu_v1.py';old=module(oldpath,pins[str(oldpath.resolve())]['sha256']);fixed=module(fixedpath,pins[str(fixedpath.resolve())]['sha256'])
  baseline,mean,std=fixed.load_old_head(torch,read(inp['head']['path'],inp['head']['sha256']),inp['head_state_SHA'],old);baseline=None;require(fixed.statistics_sha(mean,std)==plan['statistics_sha256']==inp['fixed_statistics_SHA'],'same_original_stats')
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
  bag_manifest={'positive':[{'source_sample_id':k[0],'original_GT_index':k[1],'rows':v} for k,v in sorted(positive.items())],'negative':[{'original_role':k[0],'source_sample_id':k[1],'rows':v} for k,v in sorted(negative.items())]};save(OUT/'bags-v1.json',bag_manifest);bag_sha=sha((OUT/'bags-v1.json').read_bytes())
  pb=[torch.tensor(v,dtype=torch.int64) for k,v in sorted(positive.items())];nb=[torch.tensor(v,dtype=torch.int64) for k,v in sorted(negative.items())]
  data.sub_(mean).div_(std);require(bool(torch.isfinite(data).all()),'same_fixed_standardization');ledger=[];checkpoints=[];losses={}
  positive_mask=torch.tensor(labels,dtype=torch.bool);headresults={};result['heads']=headresults;result['optimizer_updates_completed']={}
  for trial in ('FULLPOOL_patchBCE','FULLPOOL_groupMAXBCE'):
   trialout=OUT/trial;trialout.mkdir();ledger=[];checkpoints=[];losses={};result['optimizer_updates_completed'][trial]=0
   with torch.inference_mode(False),torch.enable_grad(),torch.random.fork_rng(devices=[]):
    torch.random.default_generator.manual_seed(20261017);model=torch.nn.Linear(4096,1,bias=True,device='cpu',dtype=torch.float32);before=old.fingerprint(model);require(before==plan['fresh_initializer_state_SHA'],'same_fresh_initializer');optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.01,betas=(.9,.999),eps=1e-8,amsgrad=False)
    for step in range(1,201):
     boundary();optimizer.zero_grad(set_to_none=True);logits=model(data).flatten();pos=logits[positive_mask] if trial=='FULLPOOL_patchBCE' else torch.stack([torch.max(logits[ids],dim=0).values for ids in pb]);neg=logits[~positive_mask] if trial=='FULLPOOL_patchBCE' else torch.stack([torch.max(logits[ids],dim=0).values for ids in nb]);pl=torch.nn.functional.binary_cross_entropy_with_logits(pos,torch.ones_like(pos),reduction='mean');nl=torch.nn.functional.binary_cross_entropy_with_logits(neg,torch.zeros_like(neg),reduction='mean');loss=.5*(pl+nl);require(bool(torch.isfinite(loss)),'finite_grouped_loss');loss.backward();require(all(q.grad is not None and bool(torch.isfinite(q.grad).all()) for q in model.parameters()),'finite_gradients');optimizer.step();steps={name:int(optimizer.state[q]['step'].item()) for name,q in model.named_parameters()};require(steps=={'weight':step,'bias':step},'actual_optimizer_steps');result['optimizer_updates_completed'][trial]=step
     ledger.append({'step':step,'weight_optimizer_step':steps['weight'],'bias_optimizer_step':steps['bias'],'positive_learning_unit_BCE':float(pl.detach()),'negative_learning_unit_BCE':float(nl.detach()),'loss':float(loss.detach()),'positive_row_forward_exposures':2795,'negative_row_forward_exposures':30464,'cumulative_row_forward_exposures':step*33259})
     save(trialout/'training-progress-v1.json',{'optimizer_updates_completed':step,'ledger':ledger,'state_SHA':old.fingerprint(model),'not_performance_score':True},replace=True)
     if step in (50,100,200):
      losses[str(step)]=float(loss.detach());cp={'schema_version':1,'purpose':plan['purpose'],'trial':trial,'learning_unit':trial,'step':step,'seed':20261017,'model_state':model.state_dict(),'optimizer_state':optimizer.state_dict(),'CPU_RNG':torch.random.default_generator.get_state(),'sampling_RNG':None,'sampling_note':'Deterministic full pool every update; no sampled-row RNG draws.','TRAIN_mean':mean,'TRAIN_population_std_floor1e6':std,'inputs_sha256':result['inputs_sha256'],'plan_sha256':result['plan_sha256'],'bag_manifest_sha256':bag_sha,'positive_bags':56,'negative_bags':75,'positive_rows':2795,'negative_rows':30464,'patch_draws':{'positive':2795*step,'negative':30464*step},'row_forward_exposures':33259*step,'original_TRAIN_positive_photos':43,'original_bbox_GT':56,'weak_bbox_supervision_not_semantic_GT':True}
      pth=trialout/f'patch-head{step}.pt';tmp=pth.with_suffix('.pt.part')
      with tmp.open('xb') as f:torch.save(cp,f);f.flush();os.fsync(f.fileno())
      os.replace(tmp,pth);checkpoints.append({'path':str(pth),'sha256':sha(pth.read_bytes()),'bytes':pth.stat().st_size,'step':step})
    after=old.fingerprint(model);require(after!=before and fixed.statistics_sha(mean,std)==plan['statistics_sha256'],'changed_head_unchanged_stats');optimizer.zero_grad(set_to_none=True);model.eval().requires_grad_(False)
   headresults[trial]=dict(state='complete_fresh200_unscored',trial=trial,head_state_SHA_before=before,head_state_SHA=after,fixed_statistics_SHA=plan['statistics_sha256'],head_checkpoint=checkpoints[-1],checkpoints=checkpoints,losses=losses,optimizer_actual_parameter_steps=steps,optimizer_and_exposure_ledger_200=ledger,positive_rows=2795,negative_rows=30464,positive_bags=56,negative_bags=75,forward_row_exposures=6651800,positive_forward_row_exposures=559000,negative_forward_row_exposures=6092800,feature_read_proofs=proofs,bag_manifest_sha256=bag_sha,CUDA_context_initialized=torch.cuda.is_initialized(),physical_device_IO_bytes=None)
  result.update(state='complete_matched_fullpool_pair_fresh200_unscored',heads=headresults,total_optimizer_updates=400,total_forward_row_exposures=13303600,shared_feature_matrix=True,shared_one_pass_read_bytes=544915456,CUDA_context_initialized=torch.cuda.is_initialized())
 except BaseException as e:result.update(error_type=type(e).__name__,error=str(e)[:500])
 finally:
  result.update(wall_seconds=time.monotonic()-started,CPU_process_seconds=time.process_time()-CPU)
  try:check();result['source_post_verified']=True
  except Exception as e:result.update(source_post_verified=False,source_error_type=type(e).__name__)
  save(OUT/'local-training-result-v1.json',result)
 return 0 if result['state']=='complete_matched_fullpool_pair_fresh200_unscored' and result['source_post_verified'] else 1
if __name__=='__main__':raise SystemExit(main())
