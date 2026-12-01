"""Fixed native-context200 science; actual head/state SHA are closed metadata, not code."""
import re
ARCH='Linear4096to1_plus_Linear32to1_no_bias_GELU_exact_Linear4096to32_v1'
PURPOSE='Thread_native_TRAIN_context_positive_replacement_GTweighted_residual32_fresh200_v1'
TRIAL='residual_MLP32_GT_equalweight_Thread_native5006_replace_crop3046_normal8_retained'
STATS='9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3'
INIT='05f70502aea01118bf9c894a81d0c1526db1eb8ed0362c34ed80203ed266fe66'
def require(v,c):
 if v is not True:raise ValueError('native_context_CAL576_binding_'+c)
def validate_binding(b):
 require(b['purpose']=='closed_native_context_final200_for_original_CAL576_only_v1'and b['trial']==TRIAL and b['architecture']==ARCH and b['parameter_count']==135233,'fixed_single_trial')
 require(type(b['checkpoint'])is dict and set(b['checkpoint'])=={'path','sha256','bytes'}and type(b['checkpoint']['bytes'])is int and 0<b['checkpoint']['bytes']<=4*1024**2 and re.fullmatch('[0-9a-f]{64}',b['checkpoint']['sha256'])is not None and b['checkpoint']['path'].replace('\\','/').endswith('/runtime/thread7b-native-TRAIN-context-CPU200-v1/patch-head200.pt')and re.fullmatch('[0-9a-f]{64}',b['head_state_SHA'])is not None,'only_fixed_native_final200_checkpoint')
 require(b['fixed_statistics_SHA']==STATS and b['initializer_state_SHA']==INIT and b['optimizer_updates_completed']==200 and b['positive_rows']==7801 and b['negative_rows']==34560 and b['original_GT']==76 and b['optimizer_rowviews']==8472200 and b['new_CAL_cut']is None and b['CAL_DEV_evaluation_complete']is False,'closed_scientific_counts')
 return b
def qualify_local(b,r,c,plan,inputs,freeze):
 validate_binding(b)
 require(r['purpose']==PURPOSE and r['trial']==TRIAL and r['state']=='complete_residual32_GT_equalweight_Thread_native5006_normal8_fresh200_unscored'and r['source_post_verified']is True and all(r['head_checkpoint'][k]==b['checkpoint'][k]for k in('path','sha256','bytes'))and r['head_state_SHA']==b['head_state_SHA']and r['fixed_statistics_SHA']==STATS and r['head_state_SHA_before']==INIT and r['optimizer_updates_completed']==200 and r['optimizer_row_forward_exposures']==8472200 and r['feature_application_read_bytes']==694042624 and r['positive_rows']==7801 and r['negative_rows']==34560 and r['original_bbox_GT']==76 and len(r['optimizer_actual_parameter_steps'])==5 and all(v==200 for v in r['optimizer_actual_parameter_steps'].values())and [x['step']for x in r['checkpoints']]==[50,100,200]and r['Thread_old_crop_rows_used']==0 and r['logical_feature_chunks']==74,'actual_closed200_no_resume')
 require(c['exit_code']==0 and c['cleanup_verified']is c['source_post_verified']is True and c['cleanup']=={'cleanup_verified':True,'remaining_processes':0}and c['closed_result']==b['local_training_result']and c['source_freeze']==b['local_CPU_source_freeze']and c['private_job']['CPU_logical_processors']==4 and c['private_job']['private_job_memory_MiB']==8192,'ownedCPU4_Job0')
 require(plan['purpose']==PURPOSE and plan['updates']==200 and plan['seed']==20261017 and plan['statistics_sha256']==STATS and plan['positive_rows']==7801 and plan['negative_rows']==34560 and plan['forward_row_exposures']==8472200 and inputs['positive_rows']==7801 and inputs['negative_rows']==34560 and len(inputs['rows'])==74 and r['inputs_sha256']==b['original_inputs']['sha256']and r['plan_sha256']==b['training_plan']['sha256']and r['source_freeze_sha256']==b['local_CPU_source_freeze']['sha256']and freeze['review_state']=='Root_reviewed_frozen','closed_input_plan_freeze')
 return True
def qualify_checkpoint_metadata(cp,b):
 validate_binding(b)
 require(cp['step']==200 and cp['purpose']==PURPOSE and cp['trial']==TRIAL and cp['architecture']==ARCH and cp['parameter_count']==135233 and cp['seed']==20261017 and cp['positive_rows']==7801 and cp['negative_rows']==34560 and cp['positive_GT_group_count']==76 and cp['positive_class_denominator']==7801 and cp['negative_class_denominator']==34560 and cp['class_balance']==[.5,.5]and cp['optimizer_row_forward_exposures']==8472200 and cp['inputs_sha256']==b['original_inputs']['sha256']and cp['plan_sha256']==b['training_plan']['sha256']and cp['whole_model_initializer_state_SHA']==INIT and cp['row_weights_SHA']==b['row_weights_FP32_SHA'],'known_closedSHA_weights_only_CP_metadata')
 return True
