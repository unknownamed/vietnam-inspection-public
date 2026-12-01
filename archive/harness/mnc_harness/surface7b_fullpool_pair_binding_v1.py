"""Exact finite matched full-pool pair; metadata only, no tensors/files/model loading."""
import math
PURPOSE='surface7B_matched_fullpool_pair_final200_for_cached_eval864_v1'
LOCAL_PURPOSE='surface7B_original_TRAIN_matched_fullpool_pair_fresh200_v1'
TRIALS=('FULLPOOL_patchBCE','FULLPOOL_groupMAXBCE')
FIXED_STATS_SHA='9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3'
INPUT_SHA='309e4a5ab3698a8ffbb71af4b7e88fde3f34072b4bf88089ce341256409a55b2'
PLAN_SHA='fee110dc0126cc526763e93e2781eec2b39715e72d0b170ce14a62555e0d4b51'
INIT_SHA='1b9f733243ccff359c60353e63241c9ada593b04eeabd3b4444514f77b4fd23a'
TRAINER='tools/train-surface7b-fullpool-paired-local-v1.py'
TRAINER_SHA='ebe686de8d8fa230e00128cce91a6760d4e5de13ccc2783bb2b276478a1fbd6f'
HELPER='tools/score-surface7b-TRAIN-margin-local-v1.py'
HELPER_SHA='da5385570df4fa1db0acf646a256a18bb41333490bdba45b051ee2ab6b9e5f24'
def require(v,c):
 if v is not True:raise ValueError('fullpool_pair_binding_'+c)
def same_pin(a,b):
 return a['sha256']==b['sha256'] and a['bytes']==b['bytes'] and a['path'].replace('\\','/')==b['path'].replace('\\','/')
def validate_binding(b):
 require(b['schema_version']==1 and b['purpose']==PURPOSE and b['trial'] in TRIALS,'finite_two_trials')
 require(b['optimizer_updates_completed']==200 and b['seed']==20261017 and b['row_forward_exposures']==6651800,'fixed_fullpool200_exposure')
 require(b['TRAIN_positive_rows']==2795 and b['negative_rows']==30464 and b['TRAIN_positive_photos']==43 and b['TRAIN_original_GT_boxes']==56 and b['positive_bags']==56 and b['negative_bags']==75 and b['positive_sampler']==b['trial'],'original_scope')
 require(b['fixed_statistics_SHA']==FIXED_STATS_SHA and b['CAL_DEV_used_for_training'] is False and b['local_CPU_cleanup_verified'] is True,'stats_roles_cleanup')
 for name in ('checkpoint','local_training_result','local_CPU_completion','local_CPU_source_freeze','training_plan','original_inputs','bag_manifest'):
  p=b[name];require(type(p)is dict and set(p)=={'path','sha256','bytes'} and type(p['path'])is str and type(p['bytes'])is int and p['bytes']>0 and type(p['sha256'])is str and len(p['sha256'])==64 and all(c in '0123456789abcdef' for c in p['sha256']),'pin_'+name)
 require(b['original_inputs']['sha256']==INPUT_SHA and b['training_plan']['sha256']==PLAN_SHA,'fixed_inputs_plan')
 return {'trainer':TRAINER,'trainer_helper':HELPER,'sampler':b['trial'],'GT_boxes':56,'positive_photos':43,'TRAIN_rows':33259,'positive_rows':2795,'negative_rows':30464,'positive_bags':56,'negative_bags':75,'local_purpose':LOCAL_PURPOSE}
def qualify_local(binding,local,completion,plan,inputs,bags,freeze):
 contract=validate_binding(binding);trial=binding['trial']
 require(local['purpose']==LOCAL_PURPOSE and local['state']=='complete_matched_fullpool_pair_fresh200_unscored' and set(local['heads'])==set(TRIALS),'closed_pair')
 require(local['new_7B_loads']==local['backbone_forwards']==0 and local['CAL_DEV_fit_or_scores'] is False and local['CUDA_context_initialized'] is False and local['source_post_verified'] is True,'TRAIN_only_CPU')
 require(local['total_optimizer_updates']==400 and local['total_forward_row_exposures']==13303600 and local['shared_feature_matrix'] is True and local['shared_one_pass_read_bytes']==local['feature_application_read_bytes']==544915456 and local['optimizer_updates_completed']=={t:200 for t in TRIALS},'matched_exposure_actual_read')
 require(local['plan_sha256']==PLAN_SHA and local['inputs_sha256']==INPUT_SHA and local['source_freeze_sha256']==binding['local_CPU_source_freeze']['sha256'],'exact_source_inputs')
 require(completion['state']==local['state'] and completion['exit_code']==0 and completion['cleanup_verified'] is True and completion['cleanup']=={'cleanup_verified':True,'remaining_processes':0} and completion['source_post_verified'] is True and same_pin(completion['closed_result'],binding['local_training_result']) and same_pin(completion['source_freeze'],binding['local_CPU_source_freeze']),'closed_owned_job')
 job=completion['private_job'];require(job['job_assigned_before_resume'] is True and job['breakaway_allowed'] is False and job['CPU_logical_processors']==job['CPU_threads_maximum']==4 and job['private_job_memory_MiB']==4096 and job['CUDA_VISIBLE_DEVICES']=='','owned_CPU4_job')
 require(freeze['review_state']=='Root_reviewed_frozen','reviewed_freeze');sp={p['path'].replace('\\','/'):p for p in freeze['source_pins']}
 require(sp[TRAINER]['sha256']==TRAINER_SHA and sp[HELPER]['sha256']==HELPER_SHA and any(p['sha256']==INPUT_SHA for p in sp.values()) and any(p['sha256']==PLAN_SHA for p in sp.values()),'exact_reviewed_sources')
 require(plan['purpose']==LOCAL_PURPOSE and plan['trials']==list(TRIALS) and plan['seed']==20261017 and plan['updates_per_head']==200 and plan['forward_row_exposures_per_head']==6651800 and plan['total_forward_row_exposures']==13303600 and plan['fresh_initializer_state_SHA']==INIT_SHA and plan['statistics_sha256']==FIXED_STATS_SHA,'matched_plan')
 require(inputs['purpose']=='original_uniform_final200_complete_TRAIN_REF_logit_summary_only' and inputs['negative_rows']==30464 and inputs['positive_rows']==2795 and inputs['head']['sha256']=='ea4007053bf1599eac7ece7c68026056bf57a177d22cb98c343a81a16899500f' and inputs['fixed_statistics_SHA']==FIXED_STATS_SHA and len(inputs['rows'])==56 and inputs['raw_source_bytes_one_pass']==544915456,'same_original_pool')
 positive={};negative={};offset=0
 for row in inputs['rows']:
  n=len(row['labels']);require(n==len(row['source_sample_ids'])==len(row['original_GT_indices']) and row['feature']['bytes']==n*16384 and row['original_role'] in ('TRAIN','REF'),'original_rows')
  for j,(label,sid,gid) in enumerate(zip(row['labels'],row['source_sample_ids'],row['original_GT_indices'])):
   require(type(label)is bool,'original_bool_label')
   if label:
    require(row['original_role']=='TRAIN' and type(gid)is int,'positive_original_GT');positive.setdefault((sid,gid),[]).append(offset+j)
   else:
    require(gid is None,'negative_original_patch_label');negative.setdefault((row['original_role'],sid),[]).append(offset+j)
  offset+=n
 expected={'positive':[{'source_sample_id':k[0],'original_GT_index':k[1],'rows':v} for k,v in sorted(positive.items())],'negative':[{'original_role':k[0],'source_sample_id':k[1],'rows':v} for k,v in sorted(negative.items())]}
 require(bags==expected and offset==33259 and len(positive)==56 and len(negative)==75 and sum(map(len,positive.values()))==2795 and sum(map(len,negative.values()))==30464 and sum(k[0]=='REF' for k in negative)==32 and sum(k[0]=='TRAIN' for k in negative)==43,'exact_same_bag_membership_not75normal_photos')
 for tag,h in local['heads'].items():
  require(h['trial']==tag and h['state']=='complete_fresh200_unscored' and h['head_state_SHA_before']==INIT_SHA and h['head_state_SHA']!=INIT_SHA and h['fixed_statistics_SHA']==FIXED_STATS_SHA and h['optimizer_actual_parameter_steps']=={'weight':200,'bias':200},'actual_fresh200_'+tag)
  require(h['positive_rows']==2795 and h['negative_rows']==30464 and h['positive_bags']==56 and h['negative_bags']==75 and h['forward_row_exposures']==6651800 and h['positive_forward_row_exposures']==559000 and h['negative_forward_row_exposures']==6092800 and h['bag_manifest_sha256']==binding['bag_manifest']['sha256'],'same_fullpool_'+tag)
  ledger=h['optimizer_and_exposure_ledger_200'];require(len(ledger)==200,'ledger200_'+tag)
  for step,row in enumerate(ledger,1):
   require(row['step']==row['weight_optimizer_step']==row['bias_optimizer_step']==step and row['positive_row_forward_exposures']==2795 and row['negative_row_forward_exposures']==30464 and row['cumulative_row_forward_exposures']==step*33259 and all(math.isfinite(row[k]) for k in ('loss','positive_learning_unit_BCE','negative_learning_unit_BCE')),'fullpool_ledger_'+tag)
  require([p['step'] for p in h['checkpoints']]==[50,100,200] and same_pin(h['head_checkpoint'],h['checkpoints'][-1]) and h['CUDA_context_initialized'] is False,'final200_not_intermediate_'+tag)
 h=local['heads'][trial];require(same_pin(h['head_checkpoint'],binding['checkpoint']) and h['head_state_SHA']==binding['head_state_SHA'],'same_bound_final_head')
 return contract
def qualify_checkpoint_metadata(cp,binding):
 contract=validate_binding(binding)
 require(cp['purpose']==LOCAL_PURPOSE and cp['trial']==binding['trial']==cp['learning_unit'] and cp['step']==200 and cp['seed']==20261017 and cp['patch_draws']=={'positive':559000,'negative':6092800} and cp['row_forward_exposures']==6651800,'final_fullpool200')
 require(cp['positive_rows']==2795 and cp['negative_rows']==30464 and cp['positive_bags']==56 and cp['negative_bags']==75 and cp['original_TRAIN_positive_photos']==43 and cp['original_bbox_GT']==56 and cp['weak_bbox_supervision_not_semantic_GT'] is True,'original_scope_checkpoint')
 require(cp['inputs_sha256']==INPUT_SHA and cp['plan_sha256']==PLAN_SHA and cp['bag_manifest_sha256']==binding['bag_manifest']['sha256'] and cp['sampling_RNG'] is None and 'CPU_RNG' in cp and set(cp['optimizer_state']['state'])=={0,1},'checkpoint_provenance_RNG_optimizer')
 return contract
