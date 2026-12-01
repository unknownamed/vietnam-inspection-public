"""One D10-only data-expanded positive-GT-weighted residual32 CPU trial; Root launches frozen source only."""
from pathlib import Path
from types import ModuleType
import argparse,hashlib,json,os,sys,time
ROOT=Path(__file__).resolve().parents[1];QA=ROOT/'qa-output/surface7b-residual32-GTweight-D10-local-head-v1'
INPUT=QA/'original-plus-D10-inputs-v1.json'
PLAN=ROOT/'configs/training/surface7b-residual32-GTweight-D10-head200-v1.plan.json'
OUT=ROOT/'runtime/surface7b-residual32-GTweight-D10-local-head-v1'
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
 check();require(str(INPUT.resolve()) in pins and pins[str(INPUT.resolve())]['sha256']=='532aad8927666b3670b271bb36ff2b2090c3702032d26ebbf0361de737f4db43','original_inputs');inp=json.loads(read(INPUT,pins[str(INPUT.resolve())]['sha256']));plan=json.loads(read(PLAN,pins[str(PLAN.resolve())]['sha256']))
 require(plan['purpose']=='surface7B_original_plus_D10_TRAIN_residual32_GT_equalweight_fresh200_v1' and plan['updates']==200 and plan['seed']==20261017 and plan['forward_row_exposures']==7261000 and plan['parameters']==135233,'finite_plan')

 for key in ('original_input_manifest','D_only_received_positive_pool','D_only_closed_input_binding','D_only_execution_cohort'):
  ref=inp[key];require(str(Path(ref['path']).resolve()) in pins and pins[str(Path(ref['path']).resolve())]['sha256']==ref['sha256'] and pins[str(Path(ref['path']).resolve())]['bytes']==ref['bytes'],'frozen_TRAIN_input_provenance_'+key)
 require(not OUT.exists(),'fresh_output');OUT.mkdir();started=time.monotonic();CPU=time.process_time();torch=None
 result={'schema_version':1,'purpose':plan['purpose'],'state':'failed_preserved_not_performance_zero','source_freeze_sha256':a.freeze_sha256,'plan_sha256':pins[str(PLAN.resolve())]['sha256'],'inputs_sha256':pins[str(INPUT.resolve())]['sha256'],'new_7B_loads':0,'backbone_forwards':0,'CAL_DEV_fit_or_scores':False,'feature_application_read_bytes':0,'optimizer_updates_completed':0,'normal_wall_limit':None,'single_change':'D10_only_TRAIN_positive_expansion_same_GT_equalweight_formula','control_retrained':False,'diagnostic_forward_rowviews':{}}
 helperpath=ROOT/'tools/score-surface7b-TRAIN-margin-local-v1.py';helper=module(helperpath,pins[str(helperpath.resolve())]['sha256'])
 def boundary():
  require(not (QA/'STOP').exists() and not (OUT/'STOP').exists(),'STOP_ours');require(helper.available()>=2*1024**3,'RAM_floor2GiB')
  if torch is not None:require(not torch.cuda.is_initialized(),'no_CUDA')
 try:
  weightpath=ROOT/'mnc_harness/surface7b_residual32_GTweight_D10_cpu_v1.py';weighthelper=module(weightpath,pins[str(weightpath.resolve())]['sha256']);original=json.loads(read(inp['original_input_manifest']['path'],inp['original_input_manifest']['sha256']));received=json.loads(read(inp['D_only_received_positive_pool']['path'],inp['D_only_received_positive_pool']['sha256']));cohort=json.loads(read(inp['D_only_execution_cohort']['path'],inp['D_only_execution_cohort']['sha256']));closed=json.loads(read(inp['D_only_closed_input_binding']['path'],inp['D_only_closed_input_binding']['sha256']));preprocessor=weighthelper.qualify_inputs(inp,original,received,cohort,closed);weightvalues,weightmeta=weighthelper.build_weights(inp);result['fixed_TRAIN_preprocessor']=preprocessor
  weightmanifest=ROOT/plan['row_weights']['path'];require(sha(read(weightmanifest,plan['row_weights']['sha256']))==plan['row_weights']['sha256'] and json.loads(read(weightmanifest))==weightmeta,'frozen_weight_manifest_from_original_metadata')
  boundary();site=ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages';sys.path.insert(0,str(site));dll=os.add_dll_directory(str(site/'torch/lib'));import torch as t;torch=t;require(Path(torch.__file__).resolve()==site/'torch/__init__.py','runtime_origin');torch.set_num_threads(4);torch.use_deterministic_algorithms(True)
  oldpath=ROOT/'mnc_harness/surface7b_patch_head_cpu_v1.py';fixedpath=ROOT/'mnc_harness/surface7b_hardnegative_cpu_v1.py';old=module(oldpath,pins[str(oldpath.resolve())]['sha256']);fixed=module(fixedpath,pins[str(fixedpath.resolve())]['sha256'])
  baseline,mean,std=fixed.load_old_head(torch,read(inp['head']['path'],inp['head']['sha256']),inp['head_state_SHA'],old);baseline=None;require(fixed.statistics_sha(mean,std)==plan['statistics_sha256']==inp['fixed_statistics_SHA'],'same_original_stats')
  data=torch.empty((36305,4096),device='cpu',dtype=torch.float32);positive={};negative={};offset=0;proofs=[];labels=[]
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
  require(offset==36305 and sum(labels)==5841 and len(labels)-sum(labels)==30464 and len(positive)==76 and len(negative)==75 and len({k[0] for k in positive})==53 and sum(k[0]=='REF' for k in negative)==32 and sum(k[0]=='TRAIN' for k in negative)==43 and result['feature_application_read_bytes']==594821120,'exact_original_bag_coverage')
  bag_manifest={'positive':[{'source_sample_id':k[0],'original_GT_index':k[1],'rows':v} for k,v in sorted(positive.items())],'negative':[{'original_role':k[0],'source_sample_id':k[1],'rows':v} for k,v in sorted(negative.items())]};save(OUT/'bags-v1.json',bag_manifest);bag_sha=sha((OUT/'bags-v1.json').read_bytes())
  pb=[torch.tensor(v,dtype=torch.int64) for k,v in sorted(positive.items())];nb=[torch.tensor(v,dtype=torch.int64) for k,v in sorted(negative.items())]

  archpath=ROOT/'mnc_harness/surface7b_residual32_cpu_v1.py';arch=module(archpath,pins[str(archpath.resolve())]['sha256'])
  controlpath=ROOT/'runtime/surface7b-residual32-GTweight-local-head-v1/local-training-result-v1.json';controlpin=pins[str(controlpath.resolve())];require(controlpin['sha256']=='27cb4de21811fbee419bd95af0e598c9a48167038cd0e67aad33be9726561fa2','preserved_residual_CPU200');control=json.loads(read(controlpath,controlpin['sha256']));cb=control;require(control['state']=='complete_residual32_GT_equalweight_fresh200_unscored' and control['source_post_verified'] is True and cb['base_initializer_state_SHA']==arch.BASE_INIT_SHA and cb['fixed_statistics_SHA']==plan['statistics_sha256'] and cb['optimizer_row_forward_exposures']==6651800 and cb['row_weights_SHA']=='34f42ac786b12b340907d70b157de0f9d68bbd4934c6fd914470b3a0637a1339' and all(v==200 for v in cb['optimizer_actual_parameter_steps'].values()) and len(cb['optimizer_actual_parameter_steps'])==5,'matched_preserved_residual_CPU200_metadata')
  weights=torch.tensor(weightvalues,dtype=torch.float32,device='cpu');weights_sha=sha(weights.numpy().tobytes());require(weights_sha==weightmeta['row_weights_FP32_little_endian_SHA256']==plan['row_weights_FP32_SHA'],'actual_tensor_weight_SHA')
  result.update(row_weights_SHA=weights_sha,row_weights_manifest=plan['row_weights'],positive_GT_counts=weightmeta['positive_GT'],positive_weight_sum_FP32_values=weightmeta['actual_FP32_positive_weight_sum'],positive_class_denominator=5841,negative_class_denominator=30464,class_balance=[.5,.5])

  data.sub_(mean).div_(std);require(bool(torch.isfinite(data).all()),'same_fixed_standardization');positive_mask=torch.tensor(labels,dtype=torch.bool);ledger=[];checkpoints=[];losses={};midpoint=None
  with torch.inference_mode(False),torch.enable_grad(),torch.random.fork_rng(devices=[]):
   torch.random.default_generator.manual_seed(20261017);model=arch.make_model(torch);baseinit=old.fingerprint(model.linear);require(baseinit==arch.BASE_INIT_SHA==plan['base_initializer_state_SHA'],'base_initializer_original_names');before=old.fingerprint(model);require(before==cb['head_state_SHA_before'],'same_whole_initializer_as_preserved_residual_CPU200');initial={name:p.detach().clone() for name,p in model.named_parameters()};grad_events={name:0 for name,p in model.named_parameters()};require(bool((model.residual_output.weight==0).all()),'zero_initial_residual_output')
   with torch.inference_mode():
    checkrows=data[16384:16448];sum_logits=model(checkrows).flatten();base_logits=model.linear(checkrows).flatten();require(bool(torch.isfinite(sum_logits).all()) and torch.equal(sum_logits.view(torch.int32),base_logits.view(torch.int32)),'bitwise_same_initial_function64_original_TRAINrows')
   initcheck={'global_row_start':16384,'rows':64,'original_role':'TRAIN','bitwise_equal_to_own_initial_base_branch':True,'base_initializer_state_SHA':baseinit,'residual_output_exact_zeros':True};result['diagnostic_forward_rowviews']={'initial_residual_model':64,'initial_own_linear_branch_comparison':64,'final_expanded_TRAIN_REF_pool':0}
   optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.01,betas=(.9,.999),eps=1e-8,amsgrad=False)
   for step in range(1,201):
    boundary();optimizer.zero_grad(set_to_none=True);logits=model(data).flatten();require(bool(torch.isfinite(logits).all()),'finite_fullpool_logits');positive_each=torch.nn.functional.binary_cross_entropy_with_logits(logits[positive_mask],torch.ones_like(logits[positive_mask]),reduction='none');pl=(positive_each*weights[positive_mask]).sum()/5841;nl=torch.nn.functional.binary_cross_entropy_with_logits(logits[~positive_mask],torch.zeros_like(logits[~positive_mask]),reduction='mean');loss=.5*(pl+nl);require(bool(torch.isfinite(loss)),'finite_patch_BCE');loss.backward();gradnorm={}
    for name,p in model.named_parameters():
     require(p.grad is not None and bool(torch.isfinite(p.grad).all()),'finite_real_gradients_'+name);gradnorm[name]=float(torch.linalg.vector_norm(p.grad).item());grad_events[name]+=int(bool((p.grad!=0).any()))
    optimizer.step();steps={name:int(optimizer.state[p]['step'].item()) for name,p in model.named_parameters()};require(all(n==step for n in steps.values()) and len(steps)==5,'five_actual_optimizer_steps');result['optimizer_updates_completed']=step
    ledger.append({'step':step,'actual_optimizer_steps':steps,'GT_weighted_positive_patch_BCE':float(pl.detach()),'unweighted_positive_patch_BCE':float(positive_each.mean().detach()),'row_weights_SHA':weights_sha,'negative_patch_BCE':float(nl.detach()),'loss':float(loss.detach()),'gradient_L2':gradnorm,'cumulative_nonzero_data_gradient_events':dict(grad_events),'positive_row_forward_exposures':5841,'negative_row_forward_exposures':30464,'cumulative_optimizer_row_forward_exposures':step*36305})
    if step==100:
     delta={name:float(torch.linalg.vector_norm(p.detach()-initial[name]).item()) for name,p in model.named_parameters()};midpoint={'step':100,'finite_loss_logits_gradients':True,'parameter_L2_delta_from_initializer':delta,'nonzero_data_gradient_events':dict(grad_events),'actual_optimizer_steps':steps};require(all(grad_events[name]>0 and delta[name]>0 for name in ('hidden.weight','residual_output.weight')),'step100_branch_data_gradient_and_parameter_change_not_decay_only');midpoint['passed']=True
    save(OUT/'training-progress-v1.json',{'optimizer_updates_completed':step,'ledger':ledger,'initial_function_check':initcheck,'midpoint':midpoint,'state_SHA':old.fingerprint(model),'not_performance_score':True,'row_weights_SHA':weights_sha},replace=True)
    if step in (50,100,200):
     require(sha(weights.numpy().tobytes())==weights_sha,'unchanged_weights_at_checkpoint');losses[str(step)]=float(loss.detach());cp={'schema_version':1,'purpose':plan['purpose'],'trial':'residual_MLP32_GT_equalweight_D10','architecture':arch.ARCHITECTURE,'parameter_count':arch.PARAMETERS,'step':step,'seed':20261017,'row_weights_SHA':weights_sha,'row_weights_manifest':plan['row_weights'],'positive_GT_group_count':76,'positive_class_denominator':5841,'negative_class_denominator':30464,'class_balance':[.5,.5],'model_state':model.state_dict(),'optimizer_state':optimizer.state_dict(),'CPU_RNG':torch.random.default_generator.get_state(),'sampling_RNG':None,'sampling_note':'Full original33259 plus D-only3046 pool every update; no sampling RNG draws.','TRAIN_mean':mean,'TRAIN_population_std_floor1e6':std,'inputs_sha256':result['inputs_sha256'],'plan_sha256':result['plan_sha256'],'architecture_source_sha256':pins[str(archpath.resolve())]['sha256'],'base_initializer_state_SHA':baseinit,'whole_model_initializer_state_SHA':before,'initial_function_check':initcheck,'midpoint':midpoint,'nonzero_data_gradient_events':dict(grad_events),'positive_rows':5841,'negative_rows':30464,'patch_draws':{'positive':5841*step,'negative':30464*step},'optimizer_row_forward_exposures':36305*step,'diagnostic_forward_rowviews':dict(result['diagnostic_forward_rowviews']),'original_TRAIN_positive_photos':53,'original_bbox_GT':76,'weak_bbox_supervision_not_semantic_GT':True,'original_prefix_positive_rows':2795,'original_prefix_GT':56,'original_prefix_positive_photos':43,'D_only_added_positive_rows':3046,'D_added_GT':20,'D_added_photos':10,'L_replacement_rows':0}
     path=OUT/f'patch-head{step}.pt';tmp=path.with_suffix('.pt.part')
     with tmp.open('xb') as f:torch.save(cp,f);f.flush();os.fsync(f.fileno())
     os.replace(tmp,path);checkpoints.append({'path':str(path),'sha256':sha(path.read_bytes()),'bytes':path.stat().st_size,'step':step})
   after=old.fingerprint(model);require(after!=before and fixed.statistics_sha(mean,std)==plan['statistics_sha256'] and midpoint['passed'] is True,'changed_head_same_stats_midpoint_pass');optimizer.zero_grad(set_to_none=True);model.eval().requires_grad_(False)
   with torch.inference_mode():
    final_logits=model(data).flatten();pl=torch.nn.functional.binary_cross_entropy_with_logits(final_logits[positive_mask],torch.ones_like(final_logits[positive_mask]),reduction='mean');nl=torch.nn.functional.binary_cross_entropy_with_logits(final_logits[~positive_mask],torch.zeros_like(final_logits[~positive_mask]),reduction='mean');fit={'purpose':'final200_original_plus_D10_weak_label_fitting_only_not_CALDEV','class_balanced_patch_BCE':float(.5*(pl+nl)),'positive_patch_BCE':float(pl),'negative_patch_BCE':float(nl),'positive_above_logit0':int((final_logits[positive_mask]>0).sum()),'negative_above_logit0':int((final_logits[~positive_mask]>0).sum()),'negative_max':float(final_logits[~positive_mask].max()),'positive_min':float(final_logits[positive_mask].min()),'positive_max':float(final_logits[positive_mask].max()),'rows':36305,'GT_weighted_class_balanced_BCE':float(.5*((torch.nn.functional.binary_cross_entropy_with_logits(final_logits[positive_mask],torch.ones_like(final_logits[positive_mask]),reduction='none')*weights[positive_mask]).sum()/5841+nl))};require(all(__import__('math').isfinite(v) for v in fit.values() if type(v)is float),'finite_final_TRAIN_diagnostic');result['diagnostic_forward_rowviews']['final_expanded_TRAIN_REF_pool']=36305
  result.update(state='complete_residual32_GT_equalweight_D10_fresh200_unscored',trial='residual_MLP32_GT_equalweight_D10',architecture=arch.ARCHITECTURE,parameter_count=arch.PARAMETERS,architecture_source_sha256=pins[str(archpath.resolve())]['sha256'],head_state_SHA_before=before,head_state_SHA=after,base_initializer_state_SHA=baseinit,initial_function_check=initcheck,fixed_statistics_SHA=plan['statistics_sha256'],head_checkpoint=checkpoints[-1],checkpoints=checkpoints,losses=losses,optimizer_actual_parameter_steps=steps,optimizer_and_exposure_ledger_200=ledger,nonzero_data_gradient_events=grad_events,midpoint=midpoint,TRAIN_fit_diagnostic=fit,positive_rows=5841,negative_rows=30464,original_TRAIN_positive_photos=53,original_bbox_GT=76,optimizer_row_forward_exposures=7261000,positive_forward_row_exposures=1168200,negative_forward_row_exposures=6092800,feature_read_proofs=proofs,control_residual200_training_result={'path':str(controlpath),'sha256':controlpin['sha256'],'bytes':controlpin['bytes']},control_residual200_final_state_SHA=cb['head_state_SHA'],control_residual200_step200_preupdate_loss=cb['losses']['200'],CUDA_context_initialized=torch.cuda.is_initialized(),additional_positive_rowviews_vs_control=609200,original_prefix_positive_rows=2795,original_prefix_GT=56,D_added_positive_rows=3046,D_added_GT=20,L_replacement_rows=0,physical_device_IO_bytes=None)
 except BaseException as e:result.update(error_type=type(e).__name__,error=str(e)[:500])
 finally:
  result.update(wall_seconds=time.monotonic()-started,CPU_process_seconds=time.process_time()-CPU)
  try:check();result['source_post_verified']=True
  except Exception as e:result.update(source_post_verified=False,source_error_type=type(e).__name__)
  save(OUT/'local-training-result-v1.json',result)
 return 0 if result['state']=='complete_residual32_GT_equalweight_D10_fresh200_unscored' and result['source_post_verified'] else 1
if __name__=='__main__':raise SystemExit(main())
