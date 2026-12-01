"""Fixed metadata-only TRAIN56 weakbbox geometry + saved200/400 fit audit."""
from pathlib import Path
import argparse,collections,hashlib,json,math,os,stat,time
ROOT=Path(__file__).resolve().parents[1];QA=ROOT/'qa-output/surface7b-TRAIN56-metadata-audit-v1';PLAN=ROOT/'configs/training/surface7b-TRAIN56-metadata-audit-v1.plan.json';READ_BYTES=0

def require(v,c):
 if v is not True:raise ValueError('TRAIN56_metadata_'+c)
def identity(s):return(s.st_dev,s.st_ino,stat.S_IFMT(s.st_mode),s.st_nlink,s.st_size,s.st_mtime_ns)
def read(path,ref=None):
 global READ_BYTES
 p=Path(path);p=p if p.is_absolute() else ROOT/p;p=p.resolve();before=p.lstat();require(stat.S_ISREG(before.st_mode) and not p.is_symlink() and before.st_nlink==1 and 0<before.st_size<=8*1024**2,'bounded_regular_metadata_or_source')
 with p.open('rb') as f:
  require(identity(before)==identity(os.fstat(f.fileno())),'FD_open');raw=f.read(8*1024**2+1);require(identity(before)==identity(os.fstat(f.fileno()))==identity(p.lstat()),'FD_stable')
 pin={'path':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)};require(len(raw)==before.st_size and (ref is None or pin['sha256']==ref['sha256'] and pin['bytes']==ref['bytes']),'exact_metadata_SHA');READ_BYTES+=len(raw);return raw,pin
def doc(ref):
 require(Path(ref['path']).suffix=='.json','JSON_only_audit_input');raw,pin=read(ref['path'],ref);return json.loads(raw),pin
def save(path,value):
 with path.open('x',encoding='utf8') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def area(r):return max(0.,r[2]-r[0])*max(0.,r[3]-r[1])
def intersection(a,b):return[max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])]
def union_area(rects):
 rects=[r for r in rects if area(r)>0];xs=sorted({x for r in rects for x in (r[0],r[2])});total=0.
 for left,right in zip(xs,xs[1:]):
  ys=sorted((r[1],r[3]) for r in rects if r[0]<right and r[2]>left);length=0.;end=None
  for low,high in ys:
   if end is None or low>end:length+=high-low;end=high
   elif high>end:length+=high-end;end=high
  total+=(right-left)*length
 return total
def native(box):
 cx,cy,w,h=box['yolo_center_xywh'];return[(cx-w/2)*2448,(cy-h/2)*2048,(cx+w/2)*2448,(cy+h/2)*2048]
def patch_rect(crop,index):
 x=index%64;y=index//64;return[crop[0]+16*x,crop[1]+16*y,crop[0]+16*(x+1),crop[1]+16*(y+1)]
def inside_center(rect,box):
 x=(rect[0]+rect[2])/2;y=(rect[1]+rect[3])/2;return box[0]<=x<box[2] and box[1]<=y<box[3]
def summary(values):
 v=sorted(values);require(bool(v),'nonempty_summary');return {'count':len(v),'minimum':v[0],'median':v[len(v)//2] if len(v)%2 else .5*(v[len(v)//2-1]+v[len(v)//2]),'maximum':v[-1],'sum':sum(v)}
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--freeze-sha256',required=True);a=parser.parse_args();require(os.name=='nt' and os.environ.get('CUDA_VISIBLE_DEVICES')=='','CPU_owned_environment');started=time.monotonic();CPU=time.process_time();fr,pf=read(QA/'Root-source-freeze-v1.json');require(pf['sha256']==a.freeze_sha256,'Root_freezeSHA');freeze=json.loads(fr);require(freeze['review_state']=='Root_reviewed_frozen','Root_review');pins={str((ROOT/r['path']).resolve()):r for r in freeze['source_pins']}
 def source_check():
  for path,ref in pins.items():read(path,ref)
 def boundary():require(not (QA/'STOP').exists(),'STOP_owned_audit')
 source_check();planref=pins[str(PLAN.resolve())];plan,planpin=doc(planref);require(plan['purpose']=='original_TRAIN56_selected_patch_geometry_and_saved_fit200400_metadata_audit_v1' and plan['budget']['new_model_forwards']==plan['budget']['feature_payload_reads']==0,'fixed_metadata_plan')
 result={'schema_version':1,'purpose':plan['purpose'],'state':'failed_metadata_audit_preserved','source_freeze':pf,'plan':planpin,'feature_payload_reads':0,'checkpoint_deserialization':0,'new_model_forwards':0,'new_optimizer_updates':0,'GPU_or_SSH_operations':0,'roles_GT_labels_unchanged':True}
 try:
  inputs={};refs={}
  for key,ref in plan['inputs'].items():
   boundary();require(str((ROOT/ref['path']).resolve()) in pins,'every_input_frozen');inputs[key],refs[key]=doc(ref)
  inp=inputs['inputs'];cohort=inputs['cohort'];targets=inputs['targets'];records={r['sample_id']:r for r in inputs['records']};r200=inputs['result200'];r400=inputs['result400'];b200=inputs['binding200'];b400=inputs['binding400'];s200=inputs['score200'];s400=inputs['score400']
  require(inp['positive_rows']==2795 and inp['negative_rows']==30464 and len(inp['rows'])==56 and inp['logical_selected_bytes']==544915456 and r200['state']=='complete_residual32_fresh200_unscored' and r400['state']=='complete_residual32_resumed400_CUDA_unscored','fixed_pool_and_closed_fit_inputs')
  require(b200['local_training_result']['sha256']==refs['result200']['sha256'] and b400['local_training_result']['sha256']==refs['result400']['sha256'] and b400['original_inputs']['sha256']==b200['original_inputs']['sha256']==refs['inputs']['sha256'] and b200['fixed_statistics_SHA']==b400['fixed_statistics_SHA']==inp['fixed_statistics_SHA'],'same_original_pool_stats')
  require(targets['cohort_sha256']==refs['cohort']['sha256'] and len(targets['samples'])==len(cohort['members_by_role']['TRAIN'])==55,'exact55crop_targets')
  require(cohort['native_geometry']['original']==[2448,2048] and cohort['native_geometry']['TRAIN_crop']==[1024,1024] and cohort['native_geometry']['patch']==16 and cohort['native_geometry']['resize_or_rotation'] is False,'available_native_geometry')
  photos={p['sample_id']:p for p in cohort['original_TRAIN_positive_photos']};require(len(photos)==43,'original43positive_photos');GT={};photo_counts={sid:{'selected_positive_rows':0,'selected_negative_rows':0,'crop_views':0} for sid in photos}
  for sid,p in photos.items():
   boundary();record=records[p['original_record_id']];require(record['effective_role']=='TRAIN' and record['original_split']==p['original_split']=='train' and record['image_sha256']==p['image_sha256'] and record['boxes']==p['original_GT_boxes'],'original_TRAIN_record_GT_identity')
   for gid,box in enumerate(p['original_GT_boxes']):
    require(box['source_class']==0,'original_source_class0');gt=native(box);require(area(gt)>0 and all(math.isfinite(v) for v in gt),'positive_original_bbox_area');GT[(sid,gid)]={'source_sample_id':sid,'original_source_sample_id':p['original_source_sample_id'],'original_GT_index':gid,'source_class':0,'original_role':'TRAIN','original_split':'train','original_float_xyxy':gt,'bbox_width':gt[2]-gt[0],'bbox_height':gt[3]-gt[1],'bbox_area':area(gt),'selected_assigned_positive_rows':0,'eligible_positive_center_rows_in_GT':0,'crop_contexts':[],'_rectangles':[]}
  require(len(GT)==56,'original56GT')
  refrow=inp['rows'][0];require(refrow['original_role']=='REF' and len(refrow['labels'])==16384 and not any(refrow['labels']) and all(x is None for x in refrow['original_GT_indices']),'original_REF_alias_negative_role');refcounts=collections.Counter(refrow['source_sample_ids']);require(len(refcounts)==32 and set(refcounts.values())=={512} and not set(refcounts)&set(photos),'originalREF32normalphotos512rows_each')
  for ordinal,(crop,t,row) in enumerate(zip(cohort['members_by_role']['TRAIN'],targets['samples'],inp['rows'][1:])):
   boundary();sid=t['source_sample_id'];require(sid in photos and crop['source_sample_id']==sid and crop['sample_id']==t['sample_id'] and row['original_role']==crop['original_role']=='TRAIN' and t['original_GT_boxes']==photos[sid]['original_GT_boxes'] and row['source_sample_ids']==[sid]*len(row['labels']),'crop_feature_row_identity');origin=t['original_crop_xyxy'];require(origin==crop['original_crop_xyxy'] and origin[2]-origin[0]==origin[3]-origin[1]==1024,'native1024_no_resize_crop')
   exports=t['export_patch_indices'];pos=t['positive_patch_indices'];neg=t['negative_patch_indices'];mapping=dict(zip(pos,t['positive_patch_GT_indices']));require(exports==crop['export_patch_indices']==sorted(set(pos)|set(neg)) and len(mapping)==len(pos)==crop['positive_patch_count'] and len(neg)==crop['negative_patch_count']==256 and not set(pos)&set(neg),'exact_selected_patch_indices');require(row['labels']==[i in mapping for i in exports] and row['original_GT_indices']==[mapping.get(i) for i in exports] and row['feature']['bytes']==len(exports)*16384,'exact_original_weak_labels_row_order')
   boxes=[GT[(sid,gid)]['original_float_xyxy'] for gid in range(len(photos[sid]['original_GT_boxes']))];assigned=collections.Counter(mapping.values());photo_counts[sid]['crop_views']+=1;photo_counts[sid]['selected_positive_rows']+=len(pos);photo_counts[sid]['selected_negative_rows']+=len(neg)
   for i in pos:
    rect=patch_rect(origin,i);eligible=[gid for gid,gt in enumerate(boxes) if inside_center(rect,gt)];require(bool(eligible) and mapping[i]==min(eligible,key=lambda gid:(area(boxes[gid]),gid)),'center_inside_weakGT_overlap_assignment');GT[(sid,mapping[i])]['selected_assigned_positive_rows']+=1;GT[(sid,mapping[i])]['_rectangles'].append(rect)
   for i in neg:require(all(area(intersection(patch_rect(origin,i),gt))==0 for gt in boxes),'selectednegative_rectangles_outside_all_originalGT')
   for gid,gt in enumerate(boxes):
    item=GT[(sid,gid)];eligible=sum(inside_center(patch_rect(origin,i),gt) for i in pos);item['eligible_positive_center_rows_in_GT']+=eligible
    if area(intersection(origin,gt))>0:
     item['crop_contexts'].append({'crop_ordinal':ordinal,'crop_sample_id':crop['sample_id'],'native_crop_xyxy':origin,'native_grid_shape':[64,64],'native_patch_pixels':16,'grid_origin_mod16':[origin[0]%16,origin[1]%16],'center_anchor_for_this_GT':gid in crop['centered_original_GT_indices'],'GT_bbox_visible_fraction':area(intersection(origin,gt))/area(gt),'GT_bbox_fraction_of_crop_area':area(intersection(origin,gt))/(1024*1024),'crop_area_over_this_GT_bbox_area':1024*1024/area(gt),'assigned_positive_rows':assigned[gid],'eligible_positive_centers_in_this_GT':eligible,'selected_negative_rows_for_crop':256,'outside_this_GT_bbox_is_not_claimed_normal':True})
  require(sum(g['selected_assigned_positive_rows'] for g in GT.values())==2795 and sum(p['selected_negative_rows'] for p in photo_counts.values())==14080 and all(g['selected_assigned_positive_rows']>0 for g in GT.values()),'allGT_have_original_assigned_positive_labels')
  perGT=[]
  for key,g in sorted(GT.items()):
   boundary();rects=g.pop('_rectangles');gt=g['original_float_xyxy'];union=union_area(rects);covered=union_area([intersection(r,gt) for r in rects]);g.update(unique_native_assigned_patch_rectangles=len({tuple(r) for r in rects}),assigned_patch_union_area=union,assigned_patch_union_intersection_this_GT_area=covered,GT_bbox_area_covered_by_assigned_patch_rectangles_fraction=covered/area(gt),assigned_patch_union_outside_this_GT_bbox_fraction=(union-covered)/union if union else None,geometry_is_not_defect_semantic_mask=True,exposure={'fullpool200_assigned_positive_rowviews':g['selected_assigned_positive_rows']*200,'additional201to400_rowviews':g['selected_assigned_positive_rows']*200,'cumulative400_rowviews':g['selected_assigned_positive_rows']*400},size_category='one_side_below16px' if min(g['bbox_width'],g['bbox_height'])<16 else 'one_side_below32px' if min(g['bbox_width'],g['bbox_height'])<32 else 'both_sides_at_least32px');perGT.append(g)
  perphoto=[{'source_sample_id':sid,'original_GT_count':len(photos[sid]['original_GT_boxes']),**counts,'positive_rowviews200':counts['selected_positive_rows']*200,'positive_rowviews400':counts['selected_positive_rows']*400} for sid,counts in sorted(photo_counts.items())]
  f200=r200['TRAIN_fit_diagnostic'];f400=r400['TRAIN_fit_diagnostic'];last200=r200['optimizer_and_exposure_ledger_200'][-1];last400=r400['new_optimizer_and_exposure_ledger_200'][-1]
  require(f200['rows']==f400['rows']==33259 and r200['optimizer_row_forward_exposures']==6651800 and r400['new_row_forward_exposures']==6651800 and r400['cumulative_row_forward_exposures']==13303600,'samefullpool_exposure_and_globalfit')
  fit={'postupdate200':f200,'postupdate400':f400,'direct_logit0_comparison':{'positive_above0':[f200['positive_above_logit0'],f400['positive_above0']],'negative_above0':[f200['negative_above_logit0'],f400['negative_above0']],'negative_max':[f200['negative_max'],f400['negative_max']],'positive_min':[f200['positive_min'],f400['positive_min']]},'last_preupdate_objective':{'step200':last200['loss'],'step400':last400['loss'],'not_postupdate400_BCE':True},'known_device_change':'CPU200 ->additional200 CUDA_FP32 deterministic; do notclaimpureCPUonly budgetcausality','logit0_is_not_CAL_cut_or_probability':True,'negative_rows_mix_REFnormal_and_positiveTRAIN_outsideGT_not_population_FPR':True,'frozen_CAL_cuts_metadata_only':{'200':s200['image_cut'],'400':s400['image_cut'],'retuned':False}}
  result.update(state='complete_original_TRAIN56_selected_patch_metadata_audit',input_pins=refs,original_pool_counts={'GT':56,'TRAIN_positive_photos':43,'TRAIN_crop_views':55,'selected_rows':33259,'positive_rows':2795,'negative_rows':30464,'REF_normal_photos':32,'REF_negative_rows':16384,'TRAIN_outside_GT_negative_rows':14080,'source_class_counts':{'0':56}},label_rule_preserved=cohort['TRAIN_target_rule'],native_geometry_available=cohort['native_geometry'],per_GT56=perGT,per_photo43=perphoto,category_counts=dict(collections.Counter(g['size_category'] for g in perGT)),area_and_selected_patch_statistics={'GT_bbox_area':summary([g['bbox_area'] for g in perGT]),'assigned_positive_rows_perGT':summary([g['selected_assigned_positive_rows'] for g in perGT]),'unique_native_assigned_patch_rectangles_perGT':summary([g['unique_native_assigned_patch_rectangles'] for g in perGT]),'GT_bbox_geometric_area_coverage':summary([g['GT_bbox_area_covered_by_assigned_patch_rectangles_fraction'] for g in perGT])},exposure200400={'new200_rows':6651800,'cumulative400_rows':13303600,'positive_rowviews200':559000,'positive_rowviews400':1118000,'duplicate_crop_views_remain_distinct_training_exposures':True},saved_TRAIN_fit_comparison=fit,missing_artifacts={'per_selected_row_per_GT_per_role_signed_logits_residual200_and400':'Not supplied by boundclosedtrainingresults; only globalfitcounts/extrema available. Need exact33259 rowaligned signedlogits perhead tocompute TRAINaboveitsfixedCALcut/GT response; not inferredfromlabel geometry or global extrema.','postupdate400_class_balanced_patch_BCE':'Not stored; laststep400 ledgerloss is preupdate andkeptseparate.','original_uniform_saved_logits':'Different head, cannot substitute for residual200/400 response.','native_crop_geometry':'Available andchecked; no geometryinvented.'},causal_limits=['All56GT assignedpositive labels doesnotprove semanticdefectpixels or currentheadresponse.','Positivepatchunionoutsidebbox is geometricweaklabel context only; not inventedbackground/defectmask.','18of20DEV_GT_noresponse is preservedindependent400saveddiagnosis, not a TRAIN label or fittinginput.','No newcut/GT/morphology/seed/architecture proposedorchanged bythisaudit.'],next_planning_inputs={'audit':str(QA/'audit-result-v1.json'),'prior_saved_DEV_diagnostic':refs['diagnostic400'],'no_automatic_optimizer_extension':True})
 except BaseException as error:result.update(error_type=type(error).__name__,error=str(error)[:600])
 finally:
  try:source_check();result['source_post_verified']=True
  except Exception as error:result.update(source_post_verified=False,source_error_type=type(error).__name__)
  result.update(wall_seconds=time.monotonic()-started,CPU_process_seconds=time.process_time()-CPU,metadata_and_static_source_application_bytes_read=READ_BYTES,physical_device_IO_bytes=None)
  save(QA/'audit-result-v1.json',result)
 return 0 if result['state']=='complete_original_TRAIN56_selected_patch_metadata_audit' and result['source_post_verified'] else 1
if __name__=='__main__':raise SystemExit(main())
