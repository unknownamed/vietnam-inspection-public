"""Exact final200 residual32 capacity trial; pure metadata, no tensors/model IO."""
import math
PURPOSE='surface7B_residual32_GT_equalweight_D10_for_cached_eval864_v1'
LOCAL_PURPOSE='surface7B_original_plus_D10_TRAIN_residual32_GT_equalweight_fresh200_v1'
TRIAL='residual_MLP32_GT_equalweight_D10'
ARCH='Linear4096to1_plus_Linear32to1_no_bias_GELU_exact_Linear4096to32_v1'
ARCH_SHA='6e81de6ba3b0991cf81fc78d3508411c40824fbb6cf64c56b504fdc37d7a1603'
TRAINER='tools/train-surface7b-residual32-GTweight-D10-local-v1.py'
TRAINER_SHA='4bcc4c3b6a9646735a8e5474a2a030413acab182e2c0342132dff8e777be2541'
PLAN_SHA='a7f86a91873015c7ecf55e6a5ca64d0c4e458257fc4f9b8465792e6f4f276fac'
INPUT_SHA='532aad8927666b3670b271bb36ff2b2090c3702032d26ebbf0361de737f4db43'
STATS_SHA='9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3'
BASE_INIT_SHA='1b9f733243ccff359c60353e63241c9ada593b04eeabd3b4444514f77b4fd23a'
WEIGHTS_SHA='b37359b2fcfa2c4e4603cc692d791f33b9262d2c7f41c04bba8e6ca7ad260d00'
WEIGHT_MANIFEST_SHA='43da941cd3aa7e87f03353d168148670640c736bf19994a3d3745b3ac678bdb6'
WEIGHT_HELPER_SHA='f02f741267ee30aa745c755842ac0ae731c8a14d872dc2c2312a2ea11b27a0cc'
WHOLE_INIT_SHA='05f70502aea01118bf9c894a81d0c1526db1eb8ed0362c34ed80203ed266fe66'
PARAMS={'linear.weight','linear.bias','hidden.weight','hidden.bias','residual_output.weight'}
def require(v,c):
 if v is not True:raise ValueError('residual32_binding_'+c)
def same_pin(a,b):return a['sha256']==b['sha256'] and a['bytes']==b['bytes'] and a['path'].replace('\\','/')==b['path'].replace('\\','/')
def validate_binding(b):
 require(b['schema_version']==1 and b['purpose']==PURPOSE and b['trial']==TRIAL and b['architecture']==ARCH and b['parameter_count']==135233,'one_residual32_trial')
 require(b['optimizer_updates_completed']==200 and b['seed']==20261017 and b['row_forward_exposures']==7261000 and b['TRAIN_positive_rows']==5841 and b['negative_rows']==30464 and b['TRAIN_positive_photos']==53 and b['TRAIN_original_GT_boxes']==76 and b['positive_sampler']=='fullpool_positive_GT_equalweighted_classbalanced_BCE','original_fullpool200')
 require(b['fixed_statistics_SHA']==STATS_SHA and b['base_initializer_state_SHA']==BASE_INIT_SHA and b['initializer_state_SHA']!=BASE_INIT_SHA and b['CAL_DEV_used_for_training'] is False and b['local_CPU_cleanup_verified'] is True,'same_stats_initial_base_roles_cleanup')
 require(b['initializer_state_SHA']==WHOLE_INIT_SHA and b['row_weights_SHA']==WEIGHTS_SHA and b['row_weights_manifest']['sha256']==WEIGHT_MANIFEST_SHA and b['positive_class_denominator']==5841 and b['negative_class_denominator']==30464 and b['class_balance']==[.5,.5],'same_initializer_only_positive_GT_weights')
 for name in ('checkpoint','local_training_result','local_CPU_completion','local_CPU_source_freeze','training_plan','original_inputs','architecture_source','row_weights_manifest'):
  p=b[name];require(type(p)is dict and set(p)=={'path','sha256','bytes'} and type(p['path'])is str and type(p['bytes'])is int and p['bytes']>0 and type(p['sha256'])is str and len(p['sha256'])==64 and all(x in '0123456789abcdef' for x in p['sha256']),'exact_pin_'+name)
 require(b['architecture_source']['sha256']==ARCH_SHA and b['training_plan']['sha256']==PLAN_SHA and b['original_inputs']['sha256']==INPUT_SHA,'exact_fixed_sources')
 return {'trainer':TRAINER,'trainer_helper':'mnc_harness/surface7b_residual32_cpu_v1.py','architecture_module':'mnc_harness/surface7b_residual32_cpu_v1.py','architecture_source_sha256':ARCH_SHA,'sampler':'fullpool_positive_GT_equalweighted_classbalanced_BCE','GT_boxes':76,'positive_photos':53,'TRAIN_rows':36305,'positive_rows':5841,'negative_rows':30464,'parameter_count':135233,'local_purpose':LOCAL_PURPOSE}
def initial_function(check):
 require(check=={'global_row_start':16384,'rows':64,'original_role':'TRAIN','bitwise_equal_to_own_initial_base_branch':True,'base_initializer_state_SHA':BASE_INIT_SHA,'residual_output_exact_zeros':True},'exact_initial_function_check')
def midpoint(check):
 require(check['step']==100 and check['passed'] is True and check['finite_loss_logits_gradients'] is True and set(check['actual_optimizer_steps'])==PARAMS and all(v==100 for v in check['actual_optimizer_steps'].values()),'finite_actual100')
 for name in ('hidden.weight','residual_output.weight'):require(0<check['nonzero_data_gradient_events'][name]<=100 and math.isfinite(check['parameter_L2_delta_from_initializer'][name]) and check['parameter_L2_delta_from_initializer'][name]>0,'branch_learned_not_decay_only_'+name)
def qualify_local(binding,local,completion,plan,inputs,freeze):
 contract=validate_binding(binding)
 require(local['purpose']==LOCAL_PURPOSE and local['state']=='complete_residual32_GT_equalweight_D10_fresh200_unscored' and local['trial']==TRIAL and local['architecture']==ARCH and local['parameter_count']==135233 and local['architecture_source_sha256']==ARCH_SHA,'actual_residual32')
 require(local['new_7B_loads']==local['backbone_forwards']==0 and local['CAL_DEV_fit_or_scores'] is False and local['CUDA_context_initialized'] is False and local['source_post_verified'] is True and local['control_retrained'] is False,'TRAIN_only_no_control_repeat')
 require(local['inputs_sha256']==INPUT_SHA and local['plan_sha256']==PLAN_SHA and local['source_freeze_sha256']==binding['local_CPU_source_freeze']['sha256'] and local['fixed_statistics_SHA']==STATS_SHA and local['base_initializer_state_SHA']==BASE_INIT_SHA,'same_source_stats_pool')
 require(local['head_state_SHA_before']==binding['initializer_state_SHA'] and local['head_state_SHA']==binding['head_state_SHA'] and local['head_state_SHA_before']!=local['head_state_SHA'] and same_pin(local['head_checkpoint'],binding['checkpoint']),'same_changed_final_head')
 initial_function(local['initial_function_check']);midpoint(local['midpoint'])
 require(local['optimizer_updates_completed']==200 and set(local['optimizer_actual_parameter_steps'])==PARAMS and all(v==200 for v in local['optimizer_actual_parameter_steps'].values()) and local['optimizer_row_forward_exposures']==7261000 and local['positive_forward_row_exposures']==1168200 and local['negative_forward_row_exposures']==6092800 and local['feature_application_read_bytes']==594821120,'actual200_five_parameters_and_exposures')
 require(local['positive_rows']==5841 and local['negative_rows']==30464 and local['original_TRAIN_positive_photos']==53 and local['original_bbox_GT']==76 and local['diagnostic_forward_rowviews']=={'initial_residual_model':64,'initial_own_linear_branch_comparison':64,'final_expanded_TRAIN_REF_pool':36305},'unchanged_original_scope_separate_diagnostics')
 require(local['control_residual200_training_result']['sha256']=='27cb4de21811fbee419bd95af0e598c9a48167038cd0e67aad33be9726561fa2' and local['control_residual200_final_state_SHA']=='1f1523348d375a1e43bdf40494ebeba9c0a7a5cba78486286f3cffda7fcae404','completed_matched_residualCPU200_reused')
 require(local['row_weights_SHA']==WEIGHTS_SHA and same_pin(local['row_weights_manifest'],binding['row_weights_manifest']) and local['positive_class_denominator']==5841 and local['negative_class_denominator']==30464 and local['class_balance']==[.5,.5] and len(local['positive_GT_counts'])==76,'actual_fixed_GT_weights_same_class_balance')
 require(completion['state']==local['state'] and completion['exit_code']==0 and completion['cleanup_verified'] is completion['source_post_verified'] is True and completion['cleanup']=={'cleanup_verified':True,'remaining_processes':0} and same_pin(completion['closed_result'],binding['local_training_result']) and same_pin(completion['source_freeze'],binding['local_CPU_source_freeze']),'actual_owned_CPU_completion')
 job=completion['private_job'];require(job['job_assigned_before_resume'] is True and job['breakaway_allowed'] is False and job['CPU_logical_processors']==job['CPU_threads_maximum']==4 and job['private_job_memory_MiB']==6144 and job['CUDA_VISIBLE_DEVICES']=='','CPU4_4GiB_Job')
 require(freeze['review_state']=='Root_reviewed_frozen','reviewed_local_sources');pins=normalized_pins(freeze);require(pins[TRAINER]['sha256']==TRAINER_SHA and pins['mnc_harness/surface7b_residual32_cpu_v1.py']['sha256']==ARCH_SHA and any(p['sha256']==PLAN_SHA for p in pins.values()) and any(p['sha256']==INPUT_SHA for p in pins.values()),'exact_reviewed_training_sources')
 require(pins['mnc_harness/surface7b_residual32_GTweight_D10_cpu_v1.py']['sha256']==WEIGHT_HELPER_SHA and any(p['sha256']==WEIGHT_MANIFEST_SHA for p in pins.values()),'frozen_GTweight_helper_manifest')
 require(plan['purpose']==LOCAL_PURPOSE and plan['updates']==200 and plan['seed']==20261017 and plan['parameters']==135233 and plan['forward_row_exposures']==7261000 and plan['base_initializer_state_SHA']==BASE_INIT_SHA and plan['statistics_sha256']==STATS_SHA,'exact_predeclared_recipe')
 require(plan['row_weights_FP32_SHA']==WEIGHTS_SHA and plan['row_weights']['sha256']==WEIGHT_MANIFEST_SHA and plan['loss']=='.5*((positive_BCE*wpos).sum()/5841 + negative_BCE.mean()); wpos=(5841/76)/n_GT, negativeweight1','predeclared_only_GT_weight_loss')
 require(inputs['positive_rows']==5841 and inputs['negative_rows']==30464 and inputs['fixed_statistics_SHA']==STATS_SHA and inputs['raw_source_bytes_one_pass']==594821120 and len(inputs['rows'])==57,'exact_original_input_pool')
 labels=[v for r in inputs['rows'] for v in r['labels']];require(len(labels)==36305 and all(type(v)is bool for v in labels) and sum(labels)==5841 and all(r['original_role'] in ('TRAIN','REF') and len(r['labels'])==len(r['source_sample_ids'])==len(r['original_GT_indices']) for r in inputs['rows']) and inputs['rows'][0]['original_role']=='REF' and len(inputs['rows'][0]['labels'])==16384 and inputs['rows'][1]['original_role']=='TRAIN','exact_manifest_row_labels_roles')
 require([c['step'] for c in local['checkpoints']]==[50,100,200] and same_pin(local['head_checkpoint'],local['checkpoints'][-1]),'final200_only')
 ledger=local['optimizer_and_exposure_ledger_200'];require(len(ledger)==200,'full200_ledger')
 for i,row in enumerate(ledger,1):
  require(row['step']==i and set(row['actual_optimizer_steps'])==PARAMS and all(v==i for v in row['actual_optimizer_steps'].values()) and row['positive_row_forward_exposures']==5841 and row['negative_row_forward_exposures']==30464 and row['cumulative_optimizer_row_forward_exposures']==i*36305 and all(math.isfinite(row[k]) for k in ('loss','GT_weighted_positive_patch_BCE','unweighted_positive_patch_BCE','negative_patch_BCE')) and set(row['gradient_L2'])==PARAMS and all(math.isfinite(v) and v>=0 for v in row['gradient_L2'].values()),'finite_actual_ledger_'+str(i))
  require(row['row_weights_SHA']==WEIGHTS_SHA,'unchanged_perstep_weights_'+str(i))
 require(local['nonzero_data_gradient_events']==ledger[-1]['cumulative_nonzero_data_gradient_events'] and all(0<=v<=200 for v in local['nonzero_data_gradient_events'].values()) and local['TRAIN_fit_diagnostic']['rows']==36305,'closed_branch_and_fit_diagnostics')
 return contract
def qualify_checkpoint_metadata(cp,binding):
 contract=validate_binding(binding)
 require(cp['purpose']==LOCAL_PURPOSE and cp['trial']==TRIAL and cp['architecture']==ARCH and cp['parameter_count']==135233 and cp['architecture_source_sha256']==ARCH_SHA and cp['step']==200 and cp['seed']==20261017,'exact_architecture_final200')
 require(cp['row_weights_SHA']==WEIGHTS_SHA and cp['row_weights_manifest']['sha256']==WEIGHT_MANIFEST_SHA and cp['positive_GT_group_count']==76 and cp['positive_class_denominator']==5841 and cp['negative_class_denominator']==30464 and cp['class_balance']==[.5,.5],'checkpoint_GT_weights_class_balance')
 require(set(cp['model_state'])==PARAMS and cp['base_initializer_state_SHA']==BASE_INIT_SHA and cp['whole_model_initializer_state_SHA']==binding['initializer_state_SHA'] and cp['inputs_sha256']==INPUT_SHA and cp['plan_sha256']==PLAN_SHA and cp['positive_rows']==5841 and cp['negative_rows']==30464 and cp['patch_draws']=={'positive':1168200,'negative':6092800} and cp['optimizer_row_forward_exposures']==7261000,'checkpoint_original_pool_exposure')
 initial_function(cp['initial_function_check']);midpoint(cp['midpoint'])
 require(cp['diagnostic_forward_rowviews']=={'initial_residual_model':64,'initial_own_linear_branch_comparison':64,'final_expanded_TRAIN_REF_pool':0} and cp['sampling_RNG'] is None and 'CPU_RNG' in cp and len(cp['optimizer_state']['state'])==5 and cp['original_TRAIN_positive_photos']==53 and cp['original_bbox_GT']==76 and cp['weak_bbox_supervision_not_semantic_GT'] is True,'checkpoint_pre_final_TRAIN_diagnostic_timing')
 for state in cp['optimizer_state']['state'].values():require(int(state['step'].item())==200,'five_checkpoint_optimizer_steps200')
 return contract

def normalized_pins(freeze):
 result={}
 for row in freeze['source_pins']:
  name=row['path'].replace('\\','/')
  for prefix in ('mnc_harness/','tools/','configs/','qa-output/','runtime/'):
   if name.startswith(prefix):break
   if '/'+prefix in name:name=prefix+name.rsplit('/'+prefix,1)[1];break
  require(name not in result,'unique_normalized_training_pin');result[name]=row
 return result
