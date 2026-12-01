"""Closed local fresh200 + remote cached864 only; preserved original GT/math.

No model/checkpoint deserialization, feature payload read, SSH or cutoff search.
Failed local training, partial evaluation or unverified cleanup produces no score.
"""
from pathlib import Path
from types import ModuleType
import argparse,datetime,hashlib,json,math,sys,uuid
ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa-output/surface7b-residual32-GTweight-nativeAug-eval864-v1'
BASE=('qa-output/surface7b-hardnegative-head-v1/score-v1.py','a2e421ae83b750f23f95ebc8c14fe91b5bd3c0d341d1a3bafde967bef71ae658')
SCOPE='surface7B_residual_MLP32_GT_equalweight_nativeAug_cached_eval864_CPU_v1'
PURPOSE='surface7B_residual_MLP32_GT_equalweight_nativeAug_cached_eval864_v1'
INPUTS=('qa-output/surface7b-hardnegative-eval864-v1/inputs-v1.json','92de4009aa867ecc19d2c5728094a0dcd9709355b716e4589e5400a537ee1c23')
PLAN=('configs/comparison/surface7b-residual32-GTweight-nativeAug-eval864-v1.plan.json', '861f151c652cb984e349aefce08a29160b533a3dbc43cbb2762661b0ea471609')
REQUEST=('qa-output/surface7b-hardnegative-local-head-v1/training-request-v2.json','b3dc1dda2ddb4771915c30bef7507fb43ab69569b80be2b31878f3b0282c02c8')
WORKER='tools/lab-surface7b-residual32-GTweight-nativeAug-eval864-v1.py'
PARENT='tools/run-lab-surface7b-residual32-GTweight-nativeAug-eval864-v1.py'
GUARD='mnc_harness/surface7b_residual32_GTweight_nativeAug_eval864_guard_v1.py'
IO='mnc_harness/surface7b_eval864_io_v2.py'
FIXED_STATS_SHA='9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3'
TRIAL_HELPER=('mnc_harness/surface7b_residual32_GTweight_nativeAug_binding_v1.py', 'e8f29d3e319abd8fa7bae7418fd8efd2b1d10c2b32f271799b01788eae15c825')
HEAD_DEFINITION=('mnc_harness/surface7b_residual32_cpu_v1.py', '6e81de6ba3b0991cf81fc78d3508411c40824fbb6cf64c56b504fdc37d7a1603')
BASE_QA=QA
def require(v,c):
 if v is not True:raise ValueError('Surface_local_eval_score_'+c)
def module(raw,path,name):
 m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m
def base_module():
 p=ROOT/BASE[0];raw=p.read_bytes();require(hashlib.sha256(raw).hexdigest()==BASE[1],'preserved_base_scorer');return module(raw,p,'_local_eval_base_qualification')

def qualify_local(binding,local,completion,training_plan,inputs,freeze):
 p=ROOT/TRIAL_HELPER[0];raw=p.read_bytes();require(hashlib.sha256(raw).hexdigest()==TRIAL_HELPER[1],'fixed_residual32_qualifier')
 helper=module(raw,p,'_residual32_actual_training_qualification')
 return helper.qualify_local(binding,local,completion,training_plan,inputs,freeze)

def score(report_path,output_path,overlay_path,overlay_SHA):
 global QA
 trial_name='residual_MLP32_GT_equalweight_nativeAug';QA=BASE_QA
 base=base_module();artifact=base.artifact;pinned=base.pinned
 report_path=Path(report_path).resolve(strict=True);output_path=Path(output_path).resolve();components_path=output_path.with_name(output_path.stem+'-raw-components.json')
 require(report_path.parent==output_path.parent==QA and not output_path.exists() and not components_path.exists(),'new_task_QA_outputs')
 report,reportpin=artifact(report_path);job=report['job_id'];cwd='/tmp/mnc-harness-1015/'+job
 require(str(uuid.UUID(job))==job and report_path==QA/(job+'.json') and report['purpose']==PURPOSE,'exact_eval_job_scope')
 spec=report['spec'];execution,executionpin=artifact(report['freeze']['path'],report['freeze']);overlay,overlaypin=artifact(overlay_path,{'sha256':overlay_SHA})
 require(execution['review_state']==overlay['review_state']=='Root_reviewed_frozen' and overlay['schema_version']==1
  and overlay['purpose']=='surface7b_residual32_GTweight_nativeAug_eval864_score_v1_overlay' and overlay['job_id']==job and overlay['new_model_or_SSH_operations']==0,'Root_remote_and_CPU_freezes')
 require(overlay['model_execution_freeze']==executionpin,'exact_remote_execution_freeze')
 sources,cpu_sources=base.merge_sources(execution['source_pins'],overlay['source_pins']);snapshots={}
 def source(path,as_json=True):
  p=Path(path);p=p if p.is_absolute() else ROOT/p;p=p.resolve();ref=sources.get(str(p));require(ref is not None,'source_frozen_'+str(p))
  value,pin=artifact(p,{'sha256':ref['sha256'],'bytes':ref['bytes']},as_json=as_json);snapshots[str(p)]=pin;return value,pin
 binding,bindingpin=source(report['head_binding']['path']);require(bindingpin['sha256']==report['head_binding']['sha256'] and binding['trial']==trial_name==report['trial'],'head_binding_source')
 helperraw,helperpin=source(TRIAL_HELPER[0],False);require(helperpin['sha256']==TRIAL_HELPER[1],'trial_helper_frozen');helper=module(helperraw,helperpin['path'],'_uniform_trial_score_binding');contract=helper.validate_binding(binding)
 localfreeze,localfreezepin=artifact(binding['local_CPU_source_freeze']['path'],binding['local_CPU_source_freeze'])
 require(localfreeze['review_state']=='Root_reviewed_frozen' and overlay['local_training_freeze']==localfreezepin,'Root_exact_local_training_freeze')
 sources,_=base.merge_sources(list(sources.values()),localfreeze['source_pins'])
 required=[Path(__file__).resolve(),ROOT/BASE[0],Path(executionpin['path']),Path(localfreezepin['path'])]
 require(all(str(p.resolve()) in cpu_sources for p in required),'overlay_self_preserved_base_both_freeze_JSONs')
 scorerpin=source(Path(__file__).resolve(),False)[1];source(BASE[0],False)
 legacyraw,legacypin=source(base.LEGACY[0],False);require(legacypin['sha256']==base.LEGACY[1],'old_signed_logit_GT_math')
 legacy=module(legacyraw,legacypin['path'],'_local_eval_original_GT_math')
 for p in [ROOT/legacy.CLOSED_CHECK[0],ROOT/legacy.OLD_COHORT[0],ROOT/legacy.COHORT[0],ROOT/legacy.TARGETS[0],ROOT/legacy.ALIAS[0],ROOT/'configs/data/solidair-surface-v1.records.json',ROOT/'configs/comparison/dinov3-screen32-v1.json',ROOT/'mnc_harness/__init__.py',*(ROOT/p for p in legacy.OLD_MATH)]:
  require(str(p.resolve()) in cpu_sources,'overlay_original_GT_math_dependency');source(p,False)
 for p in (WORKER,PARENT,GUARD,IO,contract['trainer'],HEAD_DEFINITION[0],'mnc_harness/surface7b_hardnegative_cpu_v1.py',base.OLD_HELPER[0]):source(p,False)
 require(spec['own_uid']==1015 and spec['cwd']==cwd and spec['guardian_sha256']==source(GUARD,False)[1]['sha256'] and spec['command']['entrypoint_sha256']==source(WORKER,False)[1]['sha256'],'exact_remote_owned_sources')
 mathpins=[]
 for path,expected in legacy.OLD_MATH.items():
  ref=source(path,False)[1];require(ref['sha256']==expected,'original_math_unchanged');mathpins.append(ref)
 checkerraw,checkerpin=source(legacy.CLOSED_CHECK[0],False);require(checkerpin['sha256']==legacy.CLOSED_CHECK[1],'original_cleanup_checker')
 old="            and report['closed_bank_identity_verified_without_bulk_read'] is True,"
 text=checkerraw.decode('utf8');require(text.count(old)==1,'one_optional_bank_gate_site')
 checker=module(text.replace(old,"            and report['new_backbone_model_loads'] == report['new_backbone_forwards'] == report['new_head_optimizer_updates'] == 0,",1).encode(),checkerpin['path'],'_local_eval_two_owned_cleanup')
 checker.JOB=job;checker.SCOPE=SCOPE;checker.GPU=spec['gpu_uuid'];checker.qualify_cleanup(report,spec)
 manifest,manifestpin=source(base.MANIFEST[0]);require(manifestpin['sha256']==base.MANIFEST[1],'same_original864_manifest')
 originalplan,originalplanpin=source(base.PLAN);base.qualify_plan(originalplan)
 inputs,inputpin=source(INPUTS[0]);plan,planpin=source(PLAN[0]);request,requestpin=artifact(binding['training_plan']['path'],binding['training_plan']);require(inputpin['sha256']==INPUTS[1] and planpin['sha256']==PLAN[1] and requestpin['sha256']==binding['training_plan']['sha256'],'fixed_local_eval_recipe')
 require(inputs['rows']==manifest['CAL_DEV_existing_feature_rows'] and plan['budget']['head_eval_tiles']==864 and plan['budget']['new_optimizer_updates']==0 and plan['head_or_DEV_tuning'] is False,'no_changed_CAL_DEV_or_eval_training')
 cohort,cohortpin=source(legacy.COHORT[0]);targets,targetspin=source(legacy.TARGETS[0]);alias,aliaspin=source(legacy.ALIAS[0]);oldcohort,oldpin=source(legacy.OLD_COHORT[0])
 require(all(p['sha256']==s for p,s in ((cohortpin,legacy.COHORT[1]),(targetspin,legacy.TARGETS[1]),(aliaspin,legacy.ALIAS[1]),(oldpin,legacy.OLD_COHORT[1]))),'original_GT_roles')
 baseline,baselinepin=source(base.BASELINE[0]);require(baselinepin['sha256']==base.BASELINE[1] and baseline['image_counts']=={'tp':1,'fn':11,'fp':0,'tn':20},'preserved_original_baseline')
 completion=pinned(binding['local_CPU_completion']);local=pinned(binding['local_training_result'])
 inputs_training=source(binding['original_inputs']['path'])[0]
 require(binding['local_training_result']['sha256']==completion['closed_result']['sha256']==report['local_training_result']['sha256'] and artifact(completion['source_freeze']['path'],completion['source_freeze'])[1]==localfreezepin,'actual_closed_residual32_training_result_and_freeze')
 qualify_local(binding,local,completion,request,inputs_training,localfreeze)
 require(binding['checkpoint']['sha256']==report['head_checkpoint']['sha256']==local['head_checkpoint']['sha256'],'same_actual_final200_checkpoint');pinned(binding['checkpoint'],4*1024**2,as_json=False)
 for checkpoint in local['checkpoints']:pinned(checkpoint,4*1024**2,as_json=False)
 definitionpin=source(HEAD_DEFINITION[0],False)[1];require(definitionpin['sha256']==HEAD_DEFINITION[1],'exact_frozen_architecture_definition')
 control,controlpin=source(plan['matched_control']['path']);require(controlpin['sha256']==plan['matched_control']['sha256'] and control['trial']=='residual_MLP32_GT_equalweight' and control['state']=='qualified_scored_GTweight_original_failed_plus_missing_tail','completed_matched_residual_CPU200_control_reused_not_retrained')
 prepared,preparedpin=artifact(QA/(job+'-preparation.json'));require(prepared['state']=='prepared_no_compute' and prepared['spec']==spec and prepared['freeze']==report['freeze'] and prepared['input_sha256']==INPUTS[1],'exact_prepared_eval_input')
 raw=pinned(report['closed_worker_result'],12*1024**2)
 require(raw['job_id']==job and raw['purpose']==SCOPE and raw['state']=='complete' and raw['input_manifest_sha256']==INPUTS[1] and raw['plan_sha256']==PLAN[1]
  and raw['new_backbone_forwards']==raw['official7B_new_feature_forwards']==raw['official7B_model_loads']==raw['selection_head_chunks']==raw['selection_head_rows']==raw['new_head_optimizer_updates']==0
  and raw['feature_cache_loads']==864 and raw['feature_payload_read_bytes']==57982058496 and raw['head_definition_sha256']==HEAD_DEFINITION[1] and raw['head_evaluation_tiles']==864 and raw['role_head_evaluation_tiles']=={'CAL':576,'DEV':288} and raw['CPU_only_no_CUDA_context'] is True and raw['CUDA_context_initialized'] is False
  and raw['source_pre_post_verified'] is raw['no_more_GPU_launches'] is True and raw['old_results_or_features_modified'] is False and raw['feature_payload_transferred_bytes']==0,'actual_closed864_only')
 proof=pinned(report['closed_thread_profile_proof'],256*1024);require(proof['job_id']==job and proof['first_official_index']==0 and proof['both_finite'] is proof['passed'] is proof['diagnostic_excluded_from_CALcut_and_GT'] is True and proof['shape']==[4096] and proof['predeclared_max']==1e-5 and 0<=proof['max_absolute_difference']<=1e-5 and raw['actual_head_calls']==865 and raw['profile_reference_head_calls']==1 and raw['official_Torch_threads']==3 and raw['assigned_CPU_affinity']==[8,9,10,11],'fixed_nativeAug_864official_plus1diag_CPUprofile')
 require(raw['head_binding_sha256']==bindingpin['sha256'] and raw['head_checkpoint_sha256']==binding['checkpoint']['sha256']
  and raw['head_state_SHA_before']==raw['head_state_SHA']==binding['head_state_SHA']==report['head_state_SHA']
  and raw['fixed_statistics_SHA']==report['fixed_statistics_SHA']==FIXED_STATS_SHA and raw['local_training_result_sha256']==binding['local_training_result']['sha256']
  and raw['prior_local_optimizer_updates']==200,'same_local200_head_no_remote_mutation')
 require(all(raw['worker'][k]==report['audits'][-1]['receipt']['worker'][k] for k in ('pid','uid','start_ticks','pgid','cwd','cgroup')),'actual_remote_worker_identity')
 geometry=legacy.logit_geometry(source('mnc_harness/dino_surface_geometry_v1.py',False)[0]);crops=[list(x) for x in geometry.tile_grid()];require(crops==cohort['native_geometry']['eval_nine_crop_xyxy'],'same_native_geometry')
 expected=inputs['rows'];images=raw['images'];closed={x['remote_path']:x for x in report['closed_maps']};require(len(expected)==len(images)==len(closed)==len(report['closed_maps'])==864,'closed_unique864')
 maps={};tile_refs={};consumed=set()
 for index,(row,want) in enumerate(zip(images,expected)):
  require(all(row[k]==want[k] for k in want),'all_original_tile_metadata')
  remote=row['patch_map'];name=cwd+'/logit-map-'+f'{55+index:04d}'+'.json';require(remote['path']==name and name in closed,'owned_new_map_name');reference=closed[name]
  require(remote['sha256']==reference['sha256'] and remote['bytes']==reference['bytes'] and Path(reference['path']).resolve().parent==QA/job,'closed_map_exact_pin')
  value=pinned(reference,256*1024);grid=value['patch_map']
  if index==0:
   import struct
   require(hashlib.sha256(struct.pack('<4096f',*(v for r in grid for v in r))).hexdigest()==proof['official_SHA'],'first_CAL_official_map_matches_thread_diagnostic')
  require(value['purpose']=='Surface_native64grid_supervised_patch_logits_v1' and value['job_id']==job and value['role']==row['role'] and value['sample_id']==row['source_sample_id'] and value['tile_sample_id']==row['sample_id']
   and value['tile_index']==row['tile_index'] and value['crop_xyxy']==row['crop_xyxy']==crops[row['tile_index']] and value['feature_sha256']==row['full_feature']['sha256']
   and value['tile_decoded_pixel_sha256']==row['tile_decoded_pixel_sha256'] and value['patch_normalized_features_sha256']==row['patch_normalized_features_sha256']
   and value['patch_shape']==row['patch_shape']==[4096,4096] and row['full_feature']['bytes']==67108864 and value['confidence'] is value['defect_type'] is None
   and len(grid)==64 and all(len(g)==64 and all(type(x) in (int,float) and math.isfinite(x) for x in g) for g in grid)
   and value['image_score']==max(max(g) for g in grid)==row['image_score'],'finite_original64grid_signed_logits')
  sid=row['source_sample_id'];maps.setdefault(sid,[]).append(grid);tile_refs.setdefault(sid,[]).append(reference);consumed.add(name)
 require(consumed==set(closed) and len(maps)==96 and all(len(x)==9 for x in maps.values()),'all864_before_original_GT')
 observed=raw['scored_images'];roles=oldcohort['members_by_role'];registry={r['sample_id']:(role,r) for role,rows in roles.items() for r in rows}
 require([(x['role'],x['sample_id']) for x in observed]==[(role,x['sample_id']) for role in ('CAL','DEV') for x in roles[role]],'same_CAL64_DEV32_order')
 for photo in observed:
  sid=photo['sample_id'];require(photo['image_score']==max(max(max(r) for r in g) for g in maps[sid]) and [x['tile_index'] for x in photo['tiles']]==list(range(9)),'native_nine_tile_MAX');photo['tile_maps']=tile_refs[sid]
 cut=max(x['image_score'] for x in observed[:64]);require(raw['CAL_threshold']=={'image_cut':cut,'normal_photo_count':64,'DEV_used_for_cut':False,'rule':'max64_normal_CAL_image_max_logit_strict_greater_ties_normal'}
  and all(x['is_defect'] is (x['image_score']>cut) for x in observed),'CAL64_strict_MAX_no_retuning')
 sys.path.insert(0,str(ROOT));from mnc_harness.development_data import SourceBox
 from mnc_harness.evaluation import NormalizedBox,match_boxes
 dev=observed[64:];counts,totals,per_image,components,screenpin,recordspin=legacy.score_same_original_GT(dev,roles,registry,maps,cut,geometry.components_from_maps,SourceBox,NormalizedBox,match_boxes)
 positives=[x['image_score'] for x in dev if registry[x['sample_id']][1]['image_defective']];normals=[x['image_score'] for x in dev if not registry[x['sample_id']][1]['image_defective']]
 auc=sum((a>b)+.5*(a==b) for a in positives for b in normals)/(12*20);native=totals['native200'];precision=native['native_box_precision']
 for path,ref in snapshots.items():artifact(path,ref,as_json=False)
 artifact(overlaypin['path'],overlaypin,as_json=False)
 componentdoc={'schema_version':1,'state':'all_raw_components_after_closed_map_qualification','report':reportpin,'source_freeze':executionpin,'scoring_source_freeze':overlaypin,'image_cut':cut,'prediction_only':True,'GT_used_to_form_components':False,'native_size':[2448,2048],'coordinate_system':'native_half_open_xyxy','sort':'score_desc_then_bbox_xyxy','threshold':'signed_head_logit_strictly_greater_than_CAL64_photoMAX_cut','before_native200_or_common5_truncation':True,'per_image':components}
 result={'schema_version':1,'state':'qualified_scored_after_local_training_and_remote_owned_cleanup','scorer':scorerpin,'legacy_math_source':legacypin,'postprocess_source_pins':mathpins,
  'report':reportpin,'raw_result':report['closed_worker_result'],'source_freeze':executionpin,'local_training_source_freeze':localfreezepin,'scoring_source_freeze':overlaypin,'preparation':preparedpin,'eval_plan':planpin,'original_plan':originalplanpin,'input_manifest':inputpin,'original_manifest':manifestpin,'local_training_plan':requestpin,
  'cohort':cohortpin,'targets':targetspin,'original_normal_alias':aliaspin,'original_REF_CAL_DEV_cohort':oldpin,'original_screen32_cohort':screenpin,'original_GT_records':recordspin,
  'baseline':baselinepin,'baseline_preserved':True,'baseline_image_counts':baseline['image_counts'],'baseline_location':baseline['location'],
  'image_counts':counts,'positive_denominator':12,'normal_denominator':20,'image_recall':counts['tp']/12,'normal_image_FPR':counts['fp']/20,'image_AUROC':auc,'image_cut':cut,'cut_rule':'same_CAL64_normal_photos_new_final200_head_logit_MAX_strict_greater_ties_normal','DEV_GT_used_for_cut':False,
  'location':{'representation':'prediction_only_8connected_MAX_union_of_strict_positive_native16x16_patch_rectangles','native_size':[2448,2048],'GT':'original20_class0_instance_bboxes_unchanged','scoring':'maximum_cardinality_one_to_one_class_agnostic_IoU0.5','native200':native,'common5':totals['common5'],'no_semantic_pixel_GT_or_metrics':True,'raw_components_retained_before_each_independent_cap':True},
  'per_image':per_image,'raw_component_total':sum(x['component_count'] for x in components),'local_training_result':binding['local_training_result'],'local_CPU_completion':binding['local_CPU_completion'],'head_training':binding['local_training_result'],'head_checkpoint':binding['checkpoint'],'head_state_SHA':binding['head_state_SHA'],'old_TRAIN_statistics_reused_SHA':FIXED_STATS_SHA,
  'original_fullpool_inputs':binding['original_inputs'],'trial':trial_name,'positive_sampler':contract['sampler'],'positive_GT_group_count':contract['GT_boxes'],'row_weights_SHA':binding['row_weights_SHA'],'positive_class_denominator':4553,'negative_class_denominator':30464,'class_balance':[.5,.5],
  'original_lab_failed_optimizer_history_preserved':True,'actual_new_local_head_optimizer_updates':200,'new_feature_loads':864,'new_head_evaluation_tiles':864,'actual_remote_head_evaluation_tiles':864,'actual_remote_head_calls':865,'diagnostic_reference_head_calls':1,'diagnostic_excluded_from_CALcut_GT':True,'official_Torch_threads':3,'assigned_CPU_affinity':[8,9,10,11],'new_7B_loads':0,'new_backbone_forwards':0,'remote_optimizer_updates':0,'selection_recomputed':False,'this_GT_scorer_model_or_optimizer_operations':0,
  'head_definition':definitionpin,'matched_residual_CPU200_control':controlpin,'matched_residual_CPU200_control_image_counts':control['image_counts'],'matched_residual_CPU200_control_location':control['location'],'matched_residual_CPU200_control_retrained':False,'forward_row_exposures':7003400,'additional_positive_rowviews_vs_control':351600,'forward_row_exposures_scope':'optimization views; TRAIN-only initialization diagnostic views recorded separately in local training result','only_cached_native_context_positive_append_vs_matched_GTweighted_CPU200_control':True,'appended_native_positive_rows':1758,'original_positive_rows_preserved':2795,'original_positive_and_negative_rows_preserved':True,'fresh_optimizer_RNG_not_resume':True,'only_final200_evaluated':True,'DEV_checkpoint_selection':False,'checkpoint_deserialization_by_scorer':False,'feature_cache_payload_read_or_download_by_scorer':False,'TRAIN_original_positive_photos':contract['positive_photos'],'TRAIN_original_bbox_count':contract['GT_boxes'],'TRAIN_selected_patch_rows':contract['TRAIN_rows'],'normal_REF_alias_rows':16384,
  'original95recall2FPR_image_target_counts_met':counts['tp']==12 and counts['fp']==0,'new_product_bbox90recall90precision_targets_met':native['GT_location_recall']>=.9 and precision is not None and precision>=.9,
  'predeclared_adopt_gate':plan['adopt_gate'],'trial_experiment_adopt_gate_met':counts['tp']>=3 and counts['fp']==0 and native['matched']>=3 and precision is not None and precision>=(2/3),'extra_optimizer_budget':0,
  'type':None,'confidence':None,'weak_bbox_TRAIN_supervision_not_semantic_GT':True,'new_head_signed_logits_not_distances_or_probabilities':True,'no_threshold_retuning_or_sweep':True,'factory_or_allproducts_qualified':False,'population_FPR_certified':False,'physical_or_session_independence_verified':False,'original_baseline_results_reports_or_prior_UI_policy_replaced':False,'scored_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 result['raw_components']=legacy.write_new(components_path,componentdoc)
 return {'score':legacy.write_new(output_path,result),'image_counts':counts,'image_cut':cut,'native_location_matched':native['matched'],'native_predicted_boxes':native['predicted'],'scoring_only_no_model_forward':True}
def main():
 p=argparse.ArgumentParser();p.add_argument('--report',required=True);p.add_argument('--output',required=True);p.add_argument('--scoring-freeze',required=True);p.add_argument('--scoring-freeze-sha256',required=True);a=p.parse_args()
 print(json.dumps(score(a.report,a.output,a.scoring_freeze,a.scoring_freeze_sha256),ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
