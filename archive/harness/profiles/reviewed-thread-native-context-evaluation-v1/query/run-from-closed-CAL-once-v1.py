"""One fixed native47 closed200 + genuine CAL576 -> query -> owned original27GT.
Only closed artifact data is composed. No code generation, training, or retry.
"""
from pathlib import Path
from types import ModuleType
import datetime,hashlib,json,math,os,sys,time
ROOT=Path(__file__).resolve().parents[3];QA=Path(__file__).resolve().parent;TOP=QA.parent;CAL=TOP/'cal';SCORE=TOP/'score'
TRAIN=ROOT/'qa-output/thread7b-native-TRAIN-context-CPU200-v1'
TERMINAL='complete_prepare_execute_native47_Thread32_source_cleanup_closed_originalGT_pending'
SUCCESS='complete_Thread_native47_context_native32_predictions_and_bounded_types_unscored'
STATIC_SHA='310fd717d69a86cc44fe3ce9a6475dd9ad968189f654d554149ea13c8d5f84dc'
SCIENCE_SHA='405069de15b818f41e0a726b8c3392086a2fdb35919b2ed214b8467a31fe5c49'

def need(v,c):
 if v is not True:raise ValueError('native47_eval_'+c)

def pin(p,limit=16*1024**2):
 p=Path(p).resolve();a=p.lstat();need(p.is_file()and not p.is_symlink()and 0<a.st_size<=limit,'bounded_regular_artifact');b=p.read_bytes();z=p.lstat();need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,len(b),z.st_mtime_ns,z.st_ctime_ns),'stable_artifact');return dict(path=str(p),sha256=hashlib.sha256(b).hexdigest(),bytes=len(b))

def checked(r):
 need(type(r)is dict and set(r)=={'path','sha256','bytes'}and pin(r['path'])==r,'actual_three_pin');return json.loads(Path(r['path']).read_bytes(),parse_constant=lambda _:(_ for _ in()).throw(ValueError('nonfiniteJSON')))

def source_module(p,ref=None):
 if ref is not None:need(pin(p)==ref,'exact_source_module')
 m=ModuleType('_native47_'+Path(p).stem);m.__file__=str(p);sys.modules[m.__name__]=m;exec(compile(Path(p).read_bytes(),str(p),'exec'),m.__dict__);return m

def save(p,d):
 with Path(p).open('x',encoding='utf8')as f:json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 return pin(p)

def qualify_pair(head_binding,cal_binding):
 """Fixed native47 metadata only; never calls the CAL qualifier's writing entry."""
 need(Path(head_binding['path']).resolve()==TRAIN/'head-binding-v1.json'and Path(cal_binding['path']).resolve()==CAL/'cal-binding-v1.json','fixed_closed_binding_locations')
 h=checked(head_binding);cal=checked(cal_binding);b=checked(cal['head_binding'])
 need(Path(cal['head_binding']['path']).resolve()==CAL/'head-binding-v1.json'and b['original_CPU_head_binding']==head_binding and cal['original_CPU_head_binding']==head_binding,'same_original_CPU_and_normalized_CAL_head')
 refs=[head_binding,cal_binding,cal['head_binding']]
 r=checked(h['closed_training_result']);c=checked(h['closed_training_completion']);tf=checked(h['training_freeze']);inp=checked(h['inputs']);planref=pin(TRAIN/'training-plan-v1.json');plan=checked(planref)
 need(pin(TRAIN/'science-plan-v1.json')['sha256']==SCIENCE_SHA and tf['Root_static_authorization']['sha256']==STATIC_SHA and pin(tf['Root_static_authorization']['path'])==tf['Root_static_authorization'],'fixed_science_and_Root_training_authority')
 need(h['actual_feature_binding']['feature_prepared']['path'].replace('\\','/').endswith('/runtime/thread7b-native-TRAIN-positive-feature47-v1/prepared.json')and checked(h['actual_feature_binding']['feature_prepared'])['job_id']=='00000000-0000-4000-8000-3a8cf3086061','genuine_exact_feature47')
 need(b['original_inputs']==h['inputs']and b['local_training_result']==h['closed_training_result']and b['local_CPU_completion']==h['closed_training_completion']and b['local_CPU_source_freeze']==h['training_freeze'],'same_training_normalized_binding')
 source_module(CAL/'binding_v1.py').qualify_local(b,r,c,plan,inp,tf)
 chainref=pin(TRAIN/'feature-to-training-completion-v1.json');chain=checked(chainref)
 need(chain['Root_static_authorization']==tf['Root_static_authorization']and chain['feature_job_id']=='00000000-0000-4000-8000-3a8cf3086061'and chain['head_optimizer_updates']==200 and chain['CPU_training_launch_attempts']==1 and chain['head_binding']==head_binding and chain['owned_training_completion']==h['closed_training_completion']and chain['source_post_verified']is chain['owned_CPU_cleanup_verified']is True,'single_owned_native200_closed')
 need(cal['state']=='complete_closed_original_CAL64_MAX_strict_cut_for_native_context_head200'and cal['checkpoint']==b['checkpoint']and cal['head_state_SHA']==h['head_state_SHA']and cal['fixed_statistics_SHA']==h['fixed_statistics_SHA']and cal['official_head_calls']==576 and cal['profile_reference_head_calls']==0 and cal['Torch_threads']==4 and cal['normal_photo_count']==64 and cal['new_backbone_forwards']==cal['new_optimizer_updates']==0 and cal['DEV_used_for_cut']is False and cal['two_runtime_cleanup_verified']is cal['source_post_verified']is cal['ssh_connection_closed']is True,'closed_CAL64_rule_and_scope')
 need(type(cal['image_cut'])in(int,float)and math.isfinite(cal['image_cut'])and cal['rule']=='max64_normal_CAL_image_max_logit_strict_greater_ties_normal','finite_same_CAL_cut')
 cr=checked(cal['closed_parent']);cw=checked(cal['closed_worker_result']);cf=checked(cal['source_freeze'])
 need(Path(cal['closed_parent']['path']).resolve().parent==CAL and cr['state']=='complete_CAL576_calibrated_closed'and cr['exit_code']==0 and cr['cleanup_verified']is cr['source_post_verified']is cr['ssh_connection_closed']is True and len(cr['audits'])==2 and cr['freeze']=={k:cal['source_freeze'][k]for k in('path','sha256')}and cr['closed_worker_result']==cal['closed_worker_result'],'natural_CAL_parent')
 for a in cr['audits']:
  need(a['unit_inactive']is a['proc_scan_complete']is a['source_pins_unchanged']is True and a['owned_cwd_processes']==[]and a['cgroup_members']in(None,[])and a['receipt']['worker_cleanup_verified']is a['receipt']['training_runtime_postexit_verified']is True and a['receipt']['remaining_owned_gpu_processes']==0,'two_empty_CAL_runtime_audits')
 need(cw['state']=='complete'and cw['source_pre_post_verified']is cw['no_more_GPU_launches']is True and cw['actual_head_calls']==576 and cw['official_Torch_threads']==4 and cw['role_head_evaluation_tiles']=={'CAL':576,'DEV':0}and cw['head_checkpoint_sha256']==b['checkpoint']['sha256'] and cw['head_state_SHA']==cw['head_state_SHA_before']==h['head_state_SHA'] and cw['fixed_statistics_SHA']==h['fixed_statistics_SHA'] and cw['CAL_threshold']['image_cut']==cal['image_cut']and cw['CAL_threshold']['DEV_used_for_cut']is False and cf['review_state']=='Root_reviewed_frozen','actual_CAL576_worker')
 data={'schema_version':1,'purpose':'native47_closed200_and_original_CAL64_binding_v1','training_static_SHA':STATIC_SHA,'science_plan_SHA':SCIENCE_SHA,'checkpoint':b['checkpoint'],'head_state_SHA':h['head_state_SHA'],'fixed_statistics_SHA':h['fixed_statistics_SHA'],'image_cut':cal['image_cut'],'updates':200,'positive_rows':7801,'negative_rows':34560,'GT':76,'optimizer_rowviews':8472200,'feature_job_id':'00000000-0000-4000-8000-3a8cf3086061','CAL_photos':64,'CAL_head_calls':576,'CAL_Torch_threads':4,'CAL_reference_head_calls':0,'CAL_DEV_used':False,'CAL_rule':cal['rule'],'head_binding_SHA':head_binding['sha256'],'CAL_binding_SHA':cal_binding['sha256'],'training_inputs_sha256':h['inputs']['sha256'],'training_plan_sha256':planref['sha256'],'row_weights_SHA':r['row_weights_SHA']}
 source_module(QA/'query-contract-v1.py').bind_model_data(data)
 refs.extend([h[k]for k in('closed_training_result','closed_training_completion','training_freeze','inputs','row_weights')]);refs.extend([planref,chainref,pin(TRAIN/'science-plan-v1.json'),tf['Root_static_authorization'],*h['actual_feature_binding'].values(),cal['closed_parent'],cal['closed_worker_result'],cal['source_freeze']])
 # Only actual metadata/CP refs are returned; source bytes are authorized by the caller's complete Root graph.
 for ref in refs:checked(ref)
 return data,refs

def run_from_closed_CAL(*,head_binding,cal_binding,static_authorization,stop):
 need(callable(stop),'external_STOP_port');stop();auth=checked(static_authorization)
 need(auth['review_state']=='Root_reviewed_frozen'and auth['native_context_CAL_query_sameGT_once_reviewed']is auth['native_context_query_and_ownedGT_reviewed']is True,'Root_single_static_authority')
 refs={str(Path(r['path']).resolve()):r for r in auth['source_pins']};need(len(refs)==len(auth['source_pins']),'unique_Root_graph')
 def check():
  for r in refs.values():need(pin(r['path'])==r,'Root_source_or_registered_data_changed')
 check()
 for p in [Path(__file__),QA/'query-contract-v1.py',QA/'query-worker-v1.py',QA/'query-guard-v1.py',QA/'run-owned-query-v1.py',CAL/'binding_v1.py',SCORE/'wait-closed-query-and-score-once-v1.py']:
  need(str(p.resolve())in refs,'required_fixed_source')
 need(refs.get(str(Path(head_binding['path']).resolve()))==head_binding,'Root_actual_head_data_preapproved')
 data,datarefs=qualify_pair(head_binding,cal_binding);cal=checked(cal_binding);calfreeze=checked(cal['source_freeze']);need(calfreeze['Root_static_authorization']==static_authorization,'same_Root_CAL_to_query_authority')
 need(Path(sys.executable).resolve()==(ROOT/'.venv/Scripts/python.exe').resolve(),'exact_existing_base_venv')
 stop();save(QA/'closed-CAL-to-query-GT-once-claim-v1.json',dict(Root_static_authorization=static_authorization,head_binding=head_binding,cal_binding=cal_binding,automatic_retry=False,PID=os.getpid()))
 start=time.monotonic();record=dict(state='failed_native47_closedCAL_to_query_GT_preserved_no_retry',Root_static_authorization=static_authorization,head_binding=head_binding,cal_binding=cal_binding,ML_dispatch_calls=0,GT_calls=0,automatic_retry=False,full_autonomous_development_cycle=False);GTstarted=False
 try:
  modelref=save(QA/'closed-model-data-v1.json',data);dynamic=dict(refs)
  for r in [static_authorization,modelref,*datarefs,data['checkpoint']]:need(pin(r['path'])==r,'actual_closed_data_pin');dynamic[str(Path(r['path']).resolve())]=r
  model_freeze=save(QA/'Root-bound-model-freeze-v1.json',dict(schema_version=1,review_state='Root_reviewed_frozen',purpose='Thread_native47_context_head_original7B_native9_then_prediction_context25_type_v1',native47_query_single_trial_reviewed=True,execution_gpu_uuid=auth['execution_gpu_uuid'],Root_static_authorization=static_authorization,closed_head_binding=head_binding,closed_CAL_binding=cal_binding,closed_model_data=modelref,source_pins=list(dynamic.values()),no_source_code_generation=True,automatic_retry=False))
  parent=source_module(QA/'run-owned-query-v1.py',refs[str((QA/'run-owned-query-v1.py').resolve())]);parent.GPU=auth['execution_gpu_uuid'];parent.EXTERNAL_STOP=stop;steps=[]
  for phase,call in [('prepare',parent.prepare),('execute',parent.execute)]:
   stop();check();record['ML_dispatch_calls']+=int(phase=='execute');out=call(model_freeze['path']);okay=out['state']==('prepared_no_compute'if phase=='prepare'else SUCCESS);steps.append(dict(phase=phase,exit_code=0 if okay else 1,result=out));need(okay,'query_phase_failed_no_retry')
  prepared=pin(ROOT/'runtime/thread7b-native-context-head-evaluation-v1/query/prepared.json');terminal=save(QA/'Root-prepare-execute-completion-v1.json',dict(state=TERMINAL,Root_freeze=model_freeze,steps=steps,actual_prepared=prepared,cleanup_verified=True,source_post_verified=True,automatic_product_replacement=False))
  scoreauth=dict(auth,model_execution_freeze=model_freeze,prepared=None,job_id=None,terminal_path=str((QA/'Root-prepare-execute-completion-v1.json').resolve()),terminal_success_state=TERMINAL,native47_postclose_ownedGT_reviewed=True)
  dynamic[str(Path(model_freeze['path']).resolve())]=model_freeze;scoreauth['source_pins']=list(dynamic.values());scoreref=save(SCORE/'Root-bound-static-score-authorization-v1.json',scoreauth)
  def GTstop():
   try:stop()
   except BaseException:
    if not(SCORE/'STOP').exists():
     with(SCORE/'STOP').open('x',encoding='utf8')as f:f.write('own native47 GT STOP from reviewed caller\n')
    raise
  GTstarted=True;callback=source_module(SCORE/'wait-closed-query-and-score-once-v1.py',refs[str((SCORE/'wait-closed-query-and-score-once-v1.py').resolve())]);completion=callback.run_from_closed_parent(model_freeze=model_freeze,prepared=prepared,terminal=terminal,static_score_authorization=scoreref,stop=GTstop)
  record.update(state='complete_native47_actual_CAL_to_query_to_owned_originalGT',GT_calls=1,owned_GT_completion=completion,model_freeze=model_freeze,query_terminal=terminal,source_post_verified=True,cleanup_verified=True);check();return completion
 except BaseException as error:
  if GTstarted and not(SCORE/'STOP').exists():
   with(SCORE/'STOP').open('x',encoding='utf8')as f:f.write('own native47 GT caller failure\n')
  record['error_type']=type(error).__name__
  if isinstance(error,ValueError)and str(error).startswith('native47_eval_'):record['error_code']=str(error)[:240]
  raise
 finally:
  record['elapsed_seconds']=time.monotonic()-start;save(QA/'closed-CAL-query-GT-completion-v1.json',record)
