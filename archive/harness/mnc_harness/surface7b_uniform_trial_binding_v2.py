"""Two explicit fixed200 TRAIN trials; pure metadata qualification, no model IO."""
import math

PURPOSE='surface7B_fixed200_uniform_positive_trial_for_cached_eval864_v1'
FIXED_STATS_SHA='9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3'
OLD_STATS_CHECKPOINT_SHA='ea4007053bf1599eac7ece7c68026056bf57a177d22cb98c343a81a16899500f'
NORMAL_SHA='38f58f2bdf252cc1619f14b6c97f7cbe2321705cad7e10be2523c6fa8eecfd1b'
NORMAL_ALIAS_SHA='37974b9c9b7ff09d5b7795e9eb92f1d45959fbee386f587b8d35e5139785c5e2'
NEGATIVE_SEQUENCE_SHA='7f260a62700081358d0929a4e7392a88f6b754c72630dc5c9bef1b73ed72c2bf'
TRIALS={
 'L_native_grid':{'positive_rows':1838,'positive_photos':43,'GT_boxes':56,'TRAIN_rows':32302,'sampler':'uniform_native_grid_positive_row','local_purpose':'surface7B_native_grid_positive_context_fresh200_v1','single_change':'original_TRAIN_positive_crop_context','cohort_sha256':'c262981de45ca1b39ce28c3180cbd4195b03c75a793fd49b57ce17467fa8dab3','trainer':'tools/train-surface7b-native-grid-local-v1.py','trainer_helper':'mnc_harness/surface7b_native_grid_cpu_v1.py'},
 'D_thread_expansion':{'positive_rows':5841,'positive_photos':53,'GT_boxes':76,'TRAIN_rows':36305,'sampler':'uniform_expanded_positive_row','local_purpose':'surface7B_thread_expansion_positive_data_fresh200_v1','single_change':'append_related_original_TRAIN_positive_bbox_rows','cohort_sha256':'1567be190786e91bfe1f779f57eff9177871f4ded690e1522234569b1939fc29','trainer':'tools/train-surface7b-thread-expansion-local-v1.py','trainer_helper':'mnc_harness/surface7b_thread_expansion_cpu_v1.py'},
}

def require(value,code):
 if value is not True:raise ValueError('uniform_trial_binding_'+code)

def validate_binding(binding):
 require(binding['schema_version']==1 and binding['purpose']==PURPOSE and binding['trial']=='D_thread_expansion','D_addon_trial_only')
 contract=TRIALS[binding['trial']]
 require(binding['optimizer_updates_completed']==200 and binding['seed']==20261017 and binding['patch_draws']=={'positive':51200,'negative':51200},'fixed200_budget')
 require(binding['TRAIN_positive_rows']==contract['positive_rows'] and binding['TRAIN_positive_photos']==contract['positive_photos'] and binding['TRAIN_original_GT_boxes']==contract['GT_boxes'] and binding['negative_rows']==30464 and binding['positive_sampler']==contract['sampler'],'exact_trial_scope')
 require(binding['fixed_statistics_SHA']==FIXED_STATS_SHA and binding['original_fixed_statistics_checkpoint_sha256']==OLD_STATS_CHECKPOINT_SHA and binding['original_normal_alias_sha256']==NORMAL_ALIAS_SHA and binding['uniform_normal_sha256']==NORMAL_SHA and binding['original_negative_sequence_sha256']==NEGATIVE_SEQUENCE_SHA,'original_statistics_and_negative_pool')
 require(binding['CAL_DEV_used_for_training'] is False and binding['local_CPU_cleanup_verified'] is True,'no_eval_training_closed_CPU')
 for name in ('checkpoint','local_training_result','local_CPU_completion','local_CPU_source_freeze','training_request','received_inputs'):
  p=binding[name];require(type(p) is dict and set(p)=={'path','sha256','bytes'} and type(p['bytes']) is int and p['bytes']>0 and type(p['sha256']) is str and len(p['sha256'])==64,'exact_proof_pin_'+name)
 return contract

def qualify_local(binding,local,completion,request,received,training,*,original_request,original_received,added_cohort):
 contract=validate_binding(binding)
 require(local['purpose']==contract['local_purpose'] and local['single_change']==contract['single_change'] and local['state']=='complete_trained_final200_unscored' and local['new_head_optimizer_updates']==200 and local['new_local_fresh_run_not_resume'] is True and local['new_7B_loads']==local['new_backbone_forwards']==0 and local['CAL_DEV_evaluated'] is False and local['CUDA_context_initialized'] is False and local['source_post_verified'] is True,'actual_fresh_TRAIN_only_final200')
 require(local['head_checkpoint']==binding['checkpoint']==training['checkpoint'] and local['head_state_SHA']==binding['head_state_SHA']==training['state_SHA_after'] and local['fixed_statistics_SHA']==binding['fixed_statistics_SHA'] and local['source_freeze_sha256']==binding['local_CPU_source_freeze']['sha256'],'same_closed_model_statistics_source')
 require(completion['state']=='complete_trained_final200_unscored' and completion['exit_code']==0 and completion['cleanup_verified'] is True and completion['cleanup']['cleanup_verified'] is True and completion['cleanup']['remaining_processes']==0 and completion['source_post_verified'] is True and completion['closed_training_result']==binding['local_training_result'] and completion['head_checkpoint']==binding['checkpoint'] and completion['source_freeze']==binding['local_CPU_source_freeze'],'actual_CPU_completion_owned_cleanup')
 require(local['request_sha256']==binding['training_request']['sha256'] and local['received_sha256']==binding['received_inputs']['sha256'] and request['purpose']==contract['local_purpose'] and request['steps']==200 and request['seed']==20261017 and request['extra_optimizer_budget']==0,'exact_request_received_budget')
 require(request['fixed_statistics_SHA']==FIXED_STATS_SHA and request['uniform_normal']['sha256']==NORMAL_SHA and request['uniform_normal']['bytes']==268435456,'original_request_normal_stats')
 require(request['cohort']['sha256']==training['cohort_sha256']==training['targets_sha256'] and (contract['cohort_sha256'] is None or request['cohort']['sha256']==contract['cohort_sha256']),'exact_positive_input_cohort')
 require(received['cohort_sha256']==request['cohort']['sha256'] and all(received[k] is True for k in ('remote_parent_complete','two_cleanup_audits_verified','source_post_verified','SSH_connection_closed')),'closed_positive_feature_input')
 require(received['positive_pool']['rows']==3046 and received['positive_pool']['columns']==4096 and received['positive_pool']['dtype']=='float32' and received['positive_pool']['byte_order']=='little' and received['positive_pool']['feature']['bytes']==49905664,'actual_closed3046_addon_not_fabricated_combined_pool')
 qualify_D_original_positive_reuse(request,received,training,original_request,original_received,added_cohort)
 require(training['state']=='complete_trained_final200' and training['optimizer_updates_completed']==200 and training['optimizer_actual_parameter_steps']=={'weight':200,'bias':200} and training['state_changed'] is True and training['state_SHA_before']!=training['state_SHA_after'] and training['TRAIN_patch_rows']==contract['TRAIN_rows'] and training['positive_rows']==contract['positive_rows'] and training['negative_rows']==30464 and training['normal_alias_sha256']==NORMAL_ALIAS_SHA and training['TRAIN_statistics_only'] is True and training['CAL_DEV_used_by_optimizer'] is False and training['CAL_fit_or_DEV_score_produced_in_trainer'] is False and training['positive_sampler']==contract['sampler'] and training['single_change']==contract['single_change'],'actual_trial_training_receipt')
 require(training['original_negative_global_row_sequence_sha256']==NEGATIVE_SEQUENCE_SHA and local['original_negative_sequence_sha256']==NEGATIVE_SEQUENCE_SHA,'exact_original_negative_RNG_replay')
 require({k:v for k,v in local['head_training'].items() if k!='training_receipt'}==training,'complete_original_training_receipt')
 ledger=training['optimizer_and_exposure_ledger_200'];require(len(ledger)==200,'full200_exposure')
 for step,row in enumerate(ledger,1):
  require(row['step']==row['actual_weight_optimizer_step']==row['actual_bias_optimizer_step']==step and row['positive_draws']==row['negative_draws']==256 and row['cumulative_positive_draws']==row['cumulative_negative_draws']==256*step and math.isfinite(row['TRAIN_loss']),'monotonic_actual_updates')
 require(training['patch_draws']=={'positive':51200,'negative':51200} and sum(training['original_GT_draws'].values())==51200 and 0<len(training['original_GT_draws'])<=contract['GT_boxes'] and sum(training['source_photo_draws'].values())==102400 and [x['step'] for x in training['intermediate_checkpoints_not_selected_by_DEV']]==[50,100],'actual_original_GT_photo_exposure')
 return contract

def qualify_checkpoint_metadata(checkpoint,binding):
 contract=validate_binding(binding)
 require(checkpoint['step']==200 and checkpoint['seed']==20261017 and checkpoint['patch_draws']=={'positive':51200,'negative':51200} and checkpoint['normal_alias_sha256']==NORMAL_ALIAS_SHA and checkpoint['positive_sampler']==contract['sampler'] and checkpoint['single_change']==contract['single_change'] and checkpoint['original_negative_global_row_sequence_sha256']==NEGATIVE_SEQUENCE_SHA,'exact_final200_uniform_checkpoint_metadata')
 return contract


ORIGINAL_REQUEST=('qa-output/surface7b-hardnegative-local-head-v1/training-request-v2.json','b3dc1dda2ddb4771915c30bef7507fb43ab69569b80be2b31878f3b0282c02c8')
ORIGINAL_RECEIVED=('qa-output/surface7b-hardnegative-local-head-v1/received-inputs-v4.json','47febeea93ccd29bde8d49d64de852106d5aee0c04533b0ac3312c61f26002cf')

def qualify_D_original_positive_reuse(request,received,training,original_request,original_received,added_cohort):
 require(original_received['request_sha256']==ORIGINAL_REQUEST[1] and original_received['SSH_connection_closed'] is True,'closed_original55_feature_cache')
 originals=original_request['TRAIN_crops'];require(len(originals)==55,'exact_original55_crops')
 files={r['input_id']:r for r in original_received['files']};want={r['input_id']:r for r in original_request['download_entries']}
 rows=training['feature_source_rows'];require(len(rows)==112,'original_normal55negative55positive_plus_Daddon_chunks')
 require(rows[0]['sample_id']=='ORIGINAL_REF32_NORMAL' and rows[0]['rows']==16384 and rows[0]['positive']==0 and rows[0]['feature']==request['uniform_normal'] and rows[0]['feature']['sha256']==NORMAL_SHA,'same_original_normal16384')
 original_positive_pairs=[];positive_count=0;negative_count=16384
 for i,source in enumerate(originals):
  ref=files[f'TRAIN-{i:02d}.f32'];registered=want[f'TRAIN-{i:02d}.f32']
  require(ref['sha256']==registered['expected_sha256']==source['feature']['sha256'] and ref['bytes']==registered['bytes']==source['feature']['bytes'] and ref['path']==registered['local_path'] and ref['source_fd_identity_verified'] is ref['source_fd_SHA_verified'] is True,'same_original55_closed_feature_pin')
  by_patch=dict(zip(source['positive_patch_indices'],source['positive_patch_GT_indices']))
  negative=[j for j,x in enumerate(source['export_patch_indices']) if x not in by_patch]
  positive=[j for j,x in enumerate(source['export_patch_indices']) if x in by_patch]
  require(positive and len(negative)==256,'same_original_crop_positive_negative_rule')
  expected_negative=dict(ref,selected_export_rows=negative);expected_positive=dict(ref,selected_export_rows=positive)
  n=rows[1+i];p=rows[56+i]
  require(n['sample_id']==source['sample_id'] and n['rows']==len(negative) and n['positive']==0 and n['feature']==expected_negative,'unchanged_original_negative_chunk_and_order')
  require(p['sample_id']==source['sample_id']+':original-positive' and p['rows']==p['positive']==len(positive) and p['feature']==expected_positive,'original_positive_reuse_exact55_pins_selected_rows')
  positive_count+=len(positive);negative_count+=len(negative)
  original_positive_pairs.extend((source['source_sample_id'],by_patch[source['export_patch_indices'][j]]) for j in positive)
 require(positive_count==2795 and negative_count==30464 and len(set(original_positive_pairs))==56 and len({x[0] for x in original_positive_pairs})==43,'preserved_original2795_43photos56GT')
 addon=rows[-1];require(addon['sample_id']=='RELATED_THREAD_ORIGINAL_TRAIN10' and addon['rows']==addon['positive']==3046 and addon['feature']==received['positive_pool']['feature'],'same_closed3046_addon_feature_pin')
 tiles=received['positive_pool']['tiles'];expected=added_cohort['selected_TRAIN_tiles'];require(len(tiles)==len(expected)==20,'same_closed20_addon_tiles')
 offset=0;added_pairs=[]
 for i,(tile,t) in enumerate(zip(tiles,expected)):
  require(tile['tile_ordinal']==i and tile['source_sample_id']==t['source_sample_id'] and tile['original_source_sample_id']==t['original_source_sample_id'] and tile['crop_xyxy']==t['crop_xyxy'] and tile['original_crop_xyxy']==t['original_crop_xyxy'] and tile['positive_patch_indices']==t['export_patch_indices'] and tile['positive_patch_GT_indices']==t['positive_patch_GT_indices'] and tile['row_start']==offset and tile['row_count']==len(t['export_patch_indices']),'exact_original_GT_positive_addon_row_provenance')
  offset+=tile['row_count'];added_pairs.extend((t['source_sample_id'],g) for g in t['positive_patch_GT_indices'])
 require(offset==3046 and len(set(added_pairs))==20 and len({x[0] for x in added_pairs})==10 and not ({x[0] for x in added_pairs}&{x[0] for x in original_positive_pairs}),'new3046_10photos20GT_disjoint_original43')
 require(len(set(original_positive_pairs+added_pairs))==76 and len({x[0] for x in original_positive_pairs+added_pairs})==53,'combined53photos76GT_without_combined_payload_copy')
