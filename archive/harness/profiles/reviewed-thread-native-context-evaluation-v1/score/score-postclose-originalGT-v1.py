"""D10 closed predictions/maps -> paired T6/original27 GT. No ML or SSH.
All native200 predictions remain present, including null types and normal/outGT boxes.
"""
from pathlib import Path
from types import ModuleType,SimpleNamespace
import argparse,datetime,hashlib,json,math,sys,uuid
ROOT=Path(__file__).resolve().parents[3];QA=Path(__file__).resolve().parent
BASE=ROOT/'qa-output/thread7b-T6-endtoend-native32-v1'
EVAL=ROOT/'qa-output/thread7b-native-context-head-evaluation-v1/query'
SCOPE='Thread_native47_context_head_original7B_native9_then_prediction_context25_type_v1'
TYPES=('thread_defect_extending_onto_surface','thread_defect_only')
HEAD=None
STATE=None
STATS='9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3'
TYPE_HEAD='e9a7bea3f40de2e109500ab17ff159c29328ea3256a8e602b536d122d16bd282'
TYPE_STATE='8331b4fa13302a73b4257b570cb27441b1e3cc9a400529432a5efa0e91d91772'
CUT=None
TARGET_SHA='b830b021a15447a73557380aee536478836e0fa053783efbdeb904972d7dbd13'
MEMBERSHIP_SHA='1230dd74c1dbd4eee6fbc5e0a0facdfd21bf12d7f611413cff067a3c4984c186'
def need(v,c):
 if v is not True:raise ValueError('ThreadD10_GT_'+c)
def artifact(p,expected=None,*,js=True,limit=16*1024**2):
 p=Path(p);p=p if p.is_absolute() else ROOT/p;s=p.lstat();need(p.is_file() and not p.is_symlink() and 0<s.st_size<=limit,'bounded_artifact');raw=p.read_bytes();a=p.lstat();need((s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns),'stable_artifact');ref={'path':str(p.resolve()),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
 if expected is not None:need(ref['sha256']==expected['sha256'] and ref['bytes']==expected['bytes'] and Path(expected['path']).resolve()==p.resolve(),'exact_three_pin')
 return (json.loads(raw,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfiniteJSON'))) if js else raw),ref
def module(p,ref):
 raw,r=artifact(p,ref,js=False);m=ModuleType('_D10_GT_'+Path(p).stem);m.__file__=r['path'];sys.modules[m.__name__]=m;exec(compile(raw,r['path'],'exec'),m.__dict__);return m
def save(p,x):
 with Path(p).open('x',encoding='utf8') as f:json.dump(x,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')
 return artifact(p)[1]
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def box(v):
 need(type(v)is list and len(v)==4 and all(finite(x) for x in v) and 0<=v[0]<v[2]<=2448 and 0<=v[1]<v[3]<=2048,'native_contained_box');return v
def ratio(a,b):return a/b if b else None
def f1(c):return ratio(2*c['tp'],2*c['tp']+c['fp']+c['fn'])
def metrics(photos,targets,NormalizedBox,match_boxes):
 image={'tp':0,'fn':0,'fp':0,'tn':0};loc={name:{'matched':0,'predicted':0,'truncated':0} for name in ('native200','common5')};typed={i:{'tp':0,'fp':0,'fn':0,'GT_support':(10,17)[i]} for i in range(2)};confusion=[[0,0],[0,0]];paired_support=[0,0];per_image=[];null_reasons=set();total_typed=0;typed_outGT=0;normal_typed=0;untyped_outGT=0;untyped_matched=0;GTtotal=0;rawtotal=0
 for ordinal,(p,g) in enumerate(zip(photos,targets)):
  need(p['ordinal']==g['ordinal']==ordinal and p['sample_id']==g['sample_id'] and p['image_sha256']==g['original_image_sha256'] and p['cutoff']==CUT and finite(p['image_score']) and type(p['is_defect'])is bool and p['is_defect']==(p['image_score']>CUT),'same32_detector_photo_GT_join_after_prediction')
  gt=g['original_boxes'];need(g['is_defect']==bool(gt),'original_image_truth');GTtotal+=len(gt);raw=p['raw_components'];pred=p['native_predictions'];count=p['raw_component_count'];rawtotal+=count
  need(type(count)is int and count>=0 and count==len(raw) and len(pred)==min(count,200) and bool(count)==p['is_defect'] and p['common5_prediction_indices']==list(range(min(count,5))) and p['native_truncated']==max(0,count-200) and p['typing_truncated']==max(0,len(pred)-5),'all_native200_preserved_and_prediction_only_common5')
  need(raw==sorted(raw,key=lambda x:(-x['score'],*x['bbox'])),'original_component_rank')
  for i,r in enumerate(raw):box(r['bbox']);need(finite(r['score']) and r['score']>CUT and type(r['source_patch_count'])is int and r['source_patch_count']>0,'raw_component_no_GT_selection')
  for i,v in enumerate(pred):
   need(v['prediction_index']==i and all(v[k]==raw[i][k] for k in ('bbox','score','source_patch_count')) and v.get('confidence')is None and v.get('probability')is None,'preserve_prediction_native_geometry_score_no_probability')
   if v['typing_status']=='typed':
    need(i<5 and v['type_code'] in TYPES and type(v['source_type_id'])is int and v['source_type_id']==TYPES.index(v['type_code']),'supported_provider_mapping')
    logits=v['raw_logits'];need(type(logits)is list and len(logits)==2 and all(finite(x) for x in logits) and v['source_type_id']==(0 if logits[0]>=logits[1] else 1),'raw_argmax_tie_source0')
   else:
    need(v['typing_status'] in ('not_selected_common5','failed_crop','budget_exhausted','unsupported_type') and v['type_code']is None and v['source_type_id']is None,'untyped_null_preserved');null_reasons.add(v['typing_status'])
  if count>5:null_reasons.add('common5_truncation_any_image')
  # Every unmatched/mistyped GT remains in supported-type FN totals.
  def norm(b):b=box(b);return NormalizedBox(x=b[0]/2448,y=b[1]/2048,width=(b[2]-b[0])/2448,height=(b[3]-b[1])/2048)
  goals=tuple(SimpleNamespace(box=norm(t['xyxy_pixels'])) for t in gt)
  pairs=match_boxes(tuple(norm(v['bbox']) for v in pred),goals,.5);small=match_boxes(tuple(norm(v['bbox']) for v in pred[:5]),goals,.5)
  image[('tp' if p['is_defect'] else 'fn') if g['is_defect'] else ('fp' if p['is_defect'] else 'tn')]+=1
  loc['native200']['matched']+=len(pairs);loc['native200']['predicted']+=len(pred);loc['native200']['truncated']+=max(0,count-200);loc['common5']['matched']+=len(small);loc['common5']['predicted']+=min(count,5);loc['common5']['truncated']+=max(0,count-5)
  for t in gt:need(t['provider_class_id'] in (0,1) and t['type_code']==TYPES[t['provider_class_id']],'original_supported_GT_mapping');typed[t['provider_class_id']]['fn']+=1
  owner={i:j for i,j in pairs};row_outGT=row_normal=row_untyped=row_untyped_GT=0
  for i,v in enumerate(pred):
   if v['typing_status']=='typed':
    k=v['source_type_id'];total_typed+=1
    if i in owner:
     actual=gt[owner[i]]['provider_class_id'];confusion[actual][k]+=1;paired_support[actual]+=1
     if actual==k:typed[k]['tp']+=1;typed[k]['fn']-=1
     else:typed[k]['fp']+=1
    else:typed[k]['fp']+=1;typed_outGT+=1;row_outGT+=1
    if not g['is_defect']:normal_typed+=1;row_normal+=1
   else:
    row_untyped+=1
    if i in owner:untyped_matched+=1;row_untyped_GT+=1
    else:untyped_outGT+=1
  per_image.append({'ordinal':ordinal,'sample_id':p['sample_id'],'original_source_sample_id':g['original_source_sample_id'],'GT_defective':g['is_defect'],'detector_is_defect':p['is_defect'],'image_score':p['image_score'],'GT_instances':len(gt),'raw_component_count':count,'native200_predictions':pred,'common5_prediction_indices':p['common5_prediction_indices'],'native200_matches_prediction_to_original_GT':[list(v) for v in pairs],'common5_matches_prediction_to_original_GT':[list(v) for v in small],'typed_out_of_GT_predictions':row_outGT,'normal_photo_typed_predictions':row_normal,'untyped_predictions':row_untyped,'untyped_geometry_matched_GT':row_untyped_GT,'typing_truncated':p['typing_truncated'],'native_truncated':p['native_truncated']})
 need(GTtotal==27 and image['tp']+image['fn']==14 and image['fp']+image['tn']==18,'same_original_27_14_18_denominators')
 if total_typed==0:null_reasons.add('type_head_not_invoked_no_typed_predictions')
 complete=not null_reasons
 e2e=[];conditional=[]
 for k in range(2):
  c=typed[k];c.update(precision=ratio(c['tp'],c['tp']+c['fp']) if complete else None,recall=c['tp']/c['GT_support'] if complete else None,F1=f1(c) if complete else None,counts_are_partial_if_macro_null=not complete);e2e.append(c)
  q={'tp':confusion[k][k],'fp':sum(confusion[j][k] for j in range(2) if j!=k),'fn':sum(confusion[k][j] for j in range(2) if j!=k),'matched_typed_GT_support':paired_support[k]};q.update(F1=f1(q));conditional.append(q)
 cmacro=sum(x['F1'] for x in conditional)/2 if sum(paired_support)>0 and all(x['F1']is not None for x in conditional) else None
 for v in loc.values():v.update(GT_instances=27,unmatched_GT=27-v['matched'],unmatched_predictions=v['predicted']-v['matched'],location_recall=v['matched']/27,box_precision=ratio(v['matched'],v['predicted']))
 return {'image_counts':image,'image_recall':image['tp']/14,'normal_image_FPR':image['fp']/18,'location':loc,'raw_component_count':rawtotal,'type_confusion_true_rows_predicted_columns':confusion,'original_type_GT_support':[10,17],'supported_type_e2e':{'classes':list(TYPES),'per_class_counts':e2e,'macro_F1':sum(f1(typed[k]) for k in range(2))/2 if complete else None,'eligible_complete_typing':complete,'null_reasons':sorted(null_reasons),'typed_predictions':total_typed,'typed_out_of_GT_predictions':typed_outGT,'normal_photo_typed_predictions':normal_typed,'untyped_out_of_GT_predictions':untyped_outGT,'untyped_geometry_matched_GT':untyped_matched,'geometry_unmatched_GT':27-loc['native200']['matched']},'conditional_type_only_on_geometry_matched_typed_pairs':{'classes':list(TYPES),'per_class_counts':conditional,'matched_typed_GT_support':paired_support,'macro_F1':cmacro,'detector_misses_and_outGT_not_in_this_conditional_denominator':True},'per_image':per_image}

def paired_comparison(measured,baseline,baseline_ref):
 need(baseline_ref['sha256']=='5fb711ed9475c6451b2af15a35130f7c4b5cbc5f78a722c39cf8027b69c2d543','actual_normal8_primary_control')
 need(baseline['image_counts']=={'tp':11,'fn':3,'fp':0,'tn':18}and baseline['location']['native200']['matched']==4 and baseline['location']['native200']['predicted']==34,'preserved_normal8_measured_control')
 paired=[]
 for new,old in zip(measured['per_image'],baseline['per_image']):
  need(all(new[k]==old[k]for k in('ordinal','sample_id','original_source_sample_id','GT_defective','GT_instances')),'same_original32_GT_paired')
  paired.append({'ordinal':new['ordinal'],'sample_id':new['sample_id'],'GT_defective':new['GT_defective'],'normal8_is_defect':old['detector_is_defect'],'native_context_is_defect':new['detector_is_defect'],'normal8_matches':len(old['native200_matches_prediction_to_original_GT']),'native_context_matches':len(new['native200_matches_prediction_to_original_GT']),'normal8_predictions':len(old['native200_predictions']),'native_context_predictions':len(new['native200_predictions'])})
 need(len(paired)==32,'all32_no_output_filter')
 loc=measured['location']['native200'];image=measured['image_counts'];gates={'image_TP_at_least14':image['tp']>=14,'normal_FP_at_most11':image['fp']<=11,'original27_bbox_matched_at_least6':loc['matched']>=6,'native_box_precision_at_least6of533':loc['box_precision']is not None and loc['box_precision']>=6/533}
 return {'primary_normal8_actual_score':baseline_ref,'primary_normal8_image_counts':baseline['image_counts'],'primary_normal8_native200':baseline['location']['native200'],'normal8_e2e_macroF1':baseline['supported_type_e2e']['macro_F1'],'paired_images':paired,'image_count_delta_native_minus_normal8':{k:image[k]-baseline['image_counts'][k]for k in image},'GT_match_delta_native_minus_normal8':loc['matched']-4,'native_box_precision_delta':None if loc['box_precision']is None else loc['box_precision']-4/34,'e2e_macroF1_delta':None if measured['supported_type_e2e']['macro_F1']is None else measured['supported_type_e2e']['macro_F1']-baseline['supported_type_e2e']['macro_F1'],'TRAIN_change_not_compute_matched':{'positive_rows':[5841,7801],'negative_rows':[34560,34560],'GT':[76,76],'rowviews':[8080200,8472200],'replaced_Thread_crop3046_with_native5006':True,'new_GT':0,'Surface2795_and_normal8negatives_preserved':True},'limited_scientific_gates':gates,'limited_scientific_gate_pass':all(gates.values()),'automatic_global_best_or_product_replacement':False,'product_targets_unchanged':{'image_recall':.95,'normalFPR_max':.02,'original_GT_location':.9,'box_precision':.9,'supported_type_macroF1':.9}}

def score(report_path,output,freeze_path,freeze_sha):
 global HEAD,STATE,CUT
 f,fr=artifact(freeze_path);need(fr['sha256']==freeze_sha and f['review_state']=='Root_reviewed_frozen' and f['purpose']=='Thread_native47_originalGT_postclose_score_overlay_v1','Root_exact_scoring_overlay')
 refs={str((ROOT/Path(x['path'])).resolve()):x for x in f['source_pins']}
 def source(p,js=True):
  p=Path(p);p=p if p.is_absolute() else ROOT/p;need(str(p.resolve())in refs,'missing_frozen_source_'+p.name);return artifact(p,refs[str(p.resolve())],js=js)
 def check():
  for x in refs.values():artifact(x['path'],x,js=False)
 check();execution_data,execution_data_ref=source(EVAL/'closed-model-data-v1.json');contract_raw_ref=source(EVAL/'query-contract-v1.py',False)[1];dynamic_contract=module(EVAL/'query-contract-v1.py',contract_raw_ref).bind_model_data(execution_data);HEAD,STATE,CUT=dynamic_contract.HEAD_SHA,dynamic_contract.HEAD_STATE_SHA,dynamic_contract.CUT
 report,rr=artifact(report_path,f['closed_report']);need(Path(rr['path']).parent==EVAL and Path(output).resolve().parent==QA and not Path(output).exists(),'new_output_namespace')
 job=report['job_id'];need(str(uuid.UUID(job))==job and Path(rr['path']).name==job+'.json' and report['purpose']==SCOPE,'actual_D10_job')
 execution,er=artifact(f['model_execution_freeze']['path'],f['model_execution_freeze']);need(execution['closed_model_data']==execution_data_ref and execution['review_state']=='Root_reviewed_frozen' and report['freeze']=={k:er[k] for k in ('path','sha256')},'report_two_pin_Root_three_pin')
 need(report['state']=='complete_Thread_native47_context_native32_predictions_and_bounded_types_unscored' and report['exit_code']==0 and report['cleanup_verified'] is report['source_post_verified'] is report['ssh_connection_closed'] is True and len(report['audits'])==2,'natural_closed_D10_before_GT')
 for a in report['audits']:need(a['unit_inactive'] is a['source_pins_unchanged'] is a['proc_scan_complete'] is True and a['cgroup_members']in(None,[]) and a['owned_cwd_processes']==[] and a['receipt']['worker_cleanup_verified'] is a['receipt']['training_runtime_postexit_verified'] is True and a['receipt']['remaining_owned_gpu_processes']==0,'two_empty_owned_runtime_cleanup')
 raw,rawref=artifact(report['closed_worker_result']['path'],report['closed_worker_result']);prediction,predref=artifact(report['closed_prediction_result']['path'],report['closed_prediction_result'])
 need(raw['state']=='complete' and raw['purpose']==SCOPE and raw['job_id']==job and raw['source_pre_post_verified'] is raw['no_more_GPU_launches'] is True and raw['labels_loaded'] is raw['GT_used_for_predictions'] is raw['local_only_GT_uploaded'] is False,'actual_prediction_only_closed_worker')
 n=raw['type_headcalls'];need(type(n)is int and 0<=n<=160 and raw['detector_headcalls']==288 and raw['role_attempts']==raw['role_model_forwards_completed']=={'DETECT':288,'TYPE':n} and raw['total_model_forwards']==288+n and raw['new_optimizer_updates']==raw['backbone_optimizer_updates']==0 and len(raw['photos'])==32 and len(raw['images'])==288 and len(raw['type_features'])==len(report['closed_type_features'])==n and raw['Torch_threads']==4 and raw['assigned_CPU_affinity']==[0,1,2,3] and raw['feature_payload_export_bytes']==n*16384,'finite288_plus_actual_type_calls')
 need(raw['head_checkpoint_sha256']==HEAD and raw['head_state_SHA']==STATE and raw['fixed_statistics_SHA']==STATS and raw['cutoff']==CUT and raw['type_checkpoint_sha256']==TYPE_HEAD and raw['type_head_state_SHA']==TYPE_STATE and raw['type_codes']==list(TYPES) and raw['original_body_unadapted']is True,'frozen_original_detector_and_T2_type_only')
 need(prediction['photos']==raw['photos'] and prediction['job_id']==job and prediction['purpose']==SCOPE and prediction['closed_worker_result']==rawref and prediction['labels_loaded'] is prediction['GT_used_for_predictions'] is False and prediction['head_checkpoint_sha256']==HEAD and prediction['head_state_SHA']==STATE and prediction['fixed_statistics_SHA']==STATS and prediction['cutoff']==CUT and prediction['type_checkpoint_sha256']==TYPE_HEAD and prediction['type_head_state_SHA']==TYPE_STATE,'closed_prediction_photos_same_source')
 for name in ('pid','uid','start_ticks','pgid','cwd','cgroup'):need(raw['worker'][name]==report['audits'][-1]['receipt']['worker'][name],'same_owned_worker')
 ap=raw['asset_FD_proof'];need(ap['same_open_FDs_retained']is True and ap['before']==ap['after'] and ap['model_asset_modified']is ap['new_full_weight_SHA_performed']is False,'same_original_nine_asset_lease')
 targets,tr=source(BASE/'local-only-original-DEV32-GT27-v1.json');need(tr['sha256']==TARGET_SHA and targets['photos']==32 and targets['positive_images']==14 and targets['normal_images']==18 and targets['original_GT']==27 and targets['worker_upload_allowed']is False,'exact_local_only_GT')
 mapping,mappingref=source(targets['provider_class_mapping_contract']['path']);need(mappingref==targets['provider_class_mapping_contract'] and mappingref['sha256']=='929addaf382c8788160b7038a7d6d55c387960f5a9b862b334a886f51f0352d0' and mapping['source_type_mapping']==targets['provider_mapping']=={'thread:0':TYPES[0],'thread:1':TYPES[1]},'separate_verified_provider_mapping_preserves_original_membership_semantic_flag')
 members,mr=source(targets['membership']['path']);need(mr['sha256']==MEMBERSHIP_SHA and mr==targets['membership'],'exact_original_membership');original=[x for x in members if x['role']=='DEV'];goals=targets['rows'];need(len(original)==len(goals)==32,'no_GT_cohort_filter')
 supports=[0,0]
 for i,(g,o) in enumerate(zip(goals,original)):
  need(g['ordinal']==i and g['original_source_sample_id']==o['sample_id'] and g['original_image_sha256']==o['original_image_sha256'] and g['decoded_pixel_sha256']==o['decoded_pixel_sha256'] and g['original_split']==o['original_split'] and g['group_id']==o['group_id'] and g['prior_exposure']==o['prior_exposure'] and len(g['original_boxes'])==len(o['original_boxes']),'exact_original_GT_photo_roles')
  for j,(b,old) in enumerate(zip(g['original_boxes'],o['original_boxes'])):need(b['original_GT_index']==j and all(b[k]==old[k] for k in ('provider_class_id','xyxy_pixels','xywh_normalized')) and b['type_code']==TYPES[b['provider_class_id']],'original_GT_not_remapped');supports[b['provider_class_id']]+=1
 need(supports==[10,17],'original_class_support10_17')
 inputs,ir=source(EVAL/'label-free-DEV32-inputs-v1.json');plan,planref=source(EVAL/'plan-v1.json');metric,metricref=source(QA/'metric-contract-v1.json')
 need(inputs['labels_or_GT_bboxes_in_worker_inputs']is False and len(inputs['samples'])==32,'preregistered_neutral_inputs')
 original_inputs,oir=source(BASE/'label-free-DEV32-inputs-v1.json');need(oir['sha256']=='b8ace57282269e5bfc98f038242b35a5d9f55cd4f0bd3d3030361cf94961edd5' and inputs['samples']==original_inputs['samples'],'same_original_T6_neutral_samples')
 contractref=source(EVAL/'query-contract-v1.py',False)[1];contract=module(EVAL/'query-contract-v1.py',contractref);contract.validate_inputs(inputs)
 forbidden={TARGET_SHA,MEMBERSHIP_SHA,*[g['annotation_sha256'] for g in goals if g['annotation_sha256'] is not None]};need(not any(digest in forbidden for _,digest in report['spec']['command']['readonly_file_pins']),'no_DEV_GT_manifest_or_annotation_uploaded')
 for path,digest in ((EVAL/'query-worker-v1.py',report['spec']['command']['entrypoint_sha256']),(EVAL/'query-guard-v1.py',report['spec']['guardian_sha256'])):need(source(path,False)[1]['sha256']==digest,'same_frozen_execution_sources')
 # This verifies the immutable prediction algorithm in a local namespace; no GT is passed to it.
 legacy_path=ROOT/'qa-output/surface7b-bbox-patch-head-v1/score-v2.py';lb,lr=source(legacy_path,False);need(lr['sha256']=='bb78e764cfdf99b578c943f41301f566bc263bf24637f061c3a705e631cb7b65','same_signed_geometry_binding');legacy=module(legacy_path,lr)
 gb,gr=source(ROOT/'mnc_harness/dino_surface_geometry_v1.py',False);geometry=legacy.logit_geometry(gb);grid=geometry.tile_grid();closed=report['closed_maps'];rows=raw['images'];need(len(closed)==len(rows)==288,'all288_closed_maps')
 for i,(photo,g,want) in enumerate(zip(raw['photos'],goals,inputs['samples'])):
  need(photo['ordinal']==i and photo['sample_id']==g['sample_id']==want['sample_id'] and photo['image_sha256']==g['original_image_sha256']==want['image']['image_sha256'] and photo['decoded_pixel_sha256']==g['decoded_pixel_sha256']==want['image']['decoded_pixel_sha256'] and photo['GT_used_for_predictions']is False and photo['native_size']==[2448,2048] and len(photo['tile_maps'])==9,'same_neutral_photo_identity')
  maps=[]
  for ti in range(9):
   row=rows[i*9+ti];saved=closed[i*9+ti];ref=saved['patch_map'];remote=row['patch_map'];transfer=saved['transfer'];wantmap=photo['tile_maps'][ti]
   need(row['photo_ordinal']==saved['photo_ordinal']==i and row['tile_index']==saved['tile_index']==wantmap['tile_index']==ti and row['sample_id']==want['sample_id'] and row['crop_xyxy']==list(grid[ti]) and saved['remote_patch_map']==remote==wantmap['patch_map'] and ref['sha256']==remote['sha256']==transfer['sha256'] and ref['bytes']==remote['bytes']==transfer['read_bytes']==transfer['written_bytes'] and transfer['source_FD_before']==transfer['source_FD_after']==row['remote_FD_identity']==saved['remote_FD_identity'] and transfer['source_ownership_verified']is True and Path(ref['path']).resolve().parent==EVAL/job,'closed_native_map_origin_and_transfer')
   value,mapref=artifact(ref['path'],ref,limit=131072);patch=value['patch_map']
   need(value['job_id']==job and value['role']=='QUERY' and value['photo_ordinal']==i and value['sample_id']==want['sample_id'] and value['tile_index']==ti and value['crop_xyxy']==list(grid[ti]) and value['patch_shape']==[64,64] and len(patch)==64 and all(len(r)==64 and all(finite(x) for x in r) for r in patch) and value['head_checkpoint_sha256']==HEAD and value['confidence']is value['defect_type']is None and value['image_score']==row['image_score']==wantmap['image_score']==max(max(r) for r in patch) and value['tile_decoded_pixel_sha256']==row['tile_decoded_pixel_sha256']==wantmap['tile_decoded_pixel_sha256'],'typed_signed_map_same_fixed_detector')
   maps.append(patch)
  need(photo['image_score']==max(x['image_score'] for x in photo['tile_maps']) and photo['raw_components']==geometry.components_from_maps(maps,CUT),'prediction_components_recomputed_without_GT')
 typed_predictions=sum(v['typing_status']=='typed' for p in raw['photos'] for v in p['native_predictions']);need(typed_predictions==n,'actual_typehead_calls_equal_typed_predictions')
 # Type feature payloads are not opened. Their prior protected FD/SHA receipts retain provenance.
 for source_feature,saved in zip(raw['type_features'],report['closed_type_features']):
  need(source_feature['feature']['bytes']==16384 and saved['remote_feature']==source_feature['feature'] and saved['feature']['sha256']==source_feature['feature']['sha256'] and saved['feature']['bytes']==16384 and saved['transfer']['source_FD_before']==saved['transfer']['source_FD_after']==source_feature['remote_FD_identity']==saved['remote_FD_identity'] and saved['transfer']['source_ownership_verified']is True and saved['transfer']['sha256']==saved['feature']['sha256'] and saved['transfer']['read_bytes']==saved['transfer']['written_bytes']==16384,'protected_typefeature_metadata_only')
  pi=source_feature['photo_ordinal'];idx=source_feature['prediction_index'];pred=raw['photos'][pi]['native_predictions'][idx]
  need(pred['typing_status']=='typed' and pred['type_code']==source_feature['type_code'] and pred['source_type_id']==source_feature['source_type_id'] and pred['raw_logits']==source_feature['raw_logits'] and pred['context_xyxy']==source_feature['context_xyxy']==contract.context_box([2448,2048],pred['bbox']) and pred['type_feature']==source_feature['feature'] and pred['resized_raw_RGB_sha256']==source_feature['resized_raw_RGB_sha256'] and source_feature['sample_id']==raw['photos'][pi]['sample_id'] and Path(saved['feature']['path']).resolve().parent==EVAL/job,'typed_feature_prediction_index_join')
 sys.path.insert(0,str(ROOT));from mnc_harness.evaluation import NormalizedBox,match_boxes
 measured=metrics(raw['photos'],goals,NormalizedBox,match_boxes)
 baseline,baseline_ref=source(ROOT/'qa-output/thread7b-D10-normal8-query-score-v1/Root-score-v1.json');comparison=paired_comparison(measured,baseline,baseline_ref)
 auxiliary,auxref=source(ROOT/'qa-output/thread7b-D10-headchange-score-v1/Root-score-v1.json');need(auxref['sha256']=='28851c93b97e6cf6241e195e54ecf38a9c755523d32104d03aaa42830ff8dff3','saved_D10_auxiliary')
 comparison['historical_D10_auxiliary']={'score':auxref,'image_counts':auxiliary['image_counts'],'native200':auxiliary['location']['native200'],'not_primary_control':True}
 oracle,oracle_ref=source(ROOT/'qa-output/type-context47-CPU-v1/actual-T7-CPU200-v1/head200/result-v1.json');need(oracle['head_checkpoint']['sha256']==TYPE_HEAD and oracle['head_final_state_SHA']==TYPE_STATE and oracle['oracle_conditional_type_macro_F1']==0.961038961038961 and oracle['end_to_end_supported_type_macro_F1'] is None and oracle['oracle_conditional_type_metrics']['confusion_matrix_rows_GT_columns_prediction']==[[10,0],[1,16]],'original_oracleROI_result_separate_unchanged');comparison['existing_original_oracleROI_type_result_separate']={'source':oracle_ref,'conditional_only_not_e2e':True};check()
 result={'schema_version':1,'paired_native_context_comparison':comparison,'state':'qualified_Thread_native47_actual_prediction_only_end_to_end_originalGT_scored','report':rr,'closed_worker_result':rawref,'closed_prediction_result':predref,'source_freeze':er,'scoring_source_freeze':fr,'metric_contract':metricref,'target27':tr,'membership':mr,'preregistered_plan':planref,'detector_checkpoint_SHA':HEAD,'detector_head_state_SHA':STATE,'detector_statistics_SHA':STATS,'fixed_cutoff':CUT,'type_checkpoint_SHA':TYPE_HEAD,'type_head_state_SHA':TYPE_STATE,**measured,'type_head_invoked':n>0,'actual_detector_backbone_forwards':288,'actual_type_backbone_forwards':n,'actual_total_backbone_forwards':288+n,'actual_optimizer_updates':0,'GT_joined_only_after_closed_predictions':True,'same_class_agnostic_IoU0_5_matching':True,'no_GTselected_crops_or_postoutput_photo_exclusions':True,'no_new_type_support_or_probability':True,'performance_scope':'exposed_original_Thread_DEV32_cross_product_transfer; no factory/product/FINAL generalization claim','existing_T2_conditional26of27_not_repeated_or_substituted':True,'automatic_product_or_best_replacement':False,'full_development_cycle_claimed':False,'this_scorer_model_checkpoint_deserialization_Torch_feature_or_SSH_operations':0,'scored_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 return {'score':save(output,result),'image_counts':measured['image_counts'],'native200':measured['location']['native200'],'supported_type_e2e_macroF1':measured['supported_type_e2e']['macro_F1'],'conditional_type_macroF1':measured['conditional_type_only_on_geometry_matched_typed_pairs']['macro_F1'],'new_ML_or_SSH':0}
def main():
 a=argparse.ArgumentParser();a.add_argument('--report',required=True);a.add_argument('--output',required=True);a.add_argument('--scoring-freeze',required=True);a.add_argument('--scoring-freeze-sha256',required=True);v=a.parse_args();print(json.dumps(score(v.report,v.output,v.scoring_freeze,v.scoring_freeze_sha256),ensure_ascii=True))
if __name__=='__main__':
 try:main()
 except Exception as error:
  import traceback,re
  d={'error_type':type(error).__name__,'frames':[{'module':Path(x.filename).name,'function':x.name,'line':x.lineno} for x in traceback.extract_tb(error.__traceback__)[-8:]],'new_ML_SSH':0}
  if re.fullmatch(r'ThreadD10_GT_[A-Za-z0-9_]{1,160}',str(error)):d['error_code']=str(error)
  save(QA/'score-failure-diagnostic-v1.json',d);raise SystemExit(1)
