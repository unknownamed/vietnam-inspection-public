"""Actual bounded preparation from the new score; no model/features or ML repeat.

Optional planning reuses the existing read-only CodexCliTransport and durable
CodexPlanningProvider. A returned proposal remains data and is never executed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mnc_harness.surface7b_continued400_transition_v1 import HERE,checked,pin,require,save,source_check,now


def analyze(score):
    rows=score['per_image'];require(len(rows)==32,'DEV32_analysis')
    facts=[];no_prediction=0;unmatched_with_prediction=0;counts={'tp':0,'fn':0,'fp':0,'tn':0}
    for row in rows:
        key=('tp' if row['image_defective'] else 'fn') if row['GT_defective'] else ('fp' if row['image_defective'] else 'tn')
        counts[key]+=1;native=row['native200'];missing=row['original_GT_bbox_count']-native['matched']
        require(missing>=0,'original_GT_matches')
        if native['predicted']==0:no_prediction+=missing
        else:unmatched_with_prediction+=missing
        if missing or key in ('fn','fp'):
            facts.append({'sample_id':row['sample_id'],'image_error':key,
                'signed_image_margin_to_unchanged_CAL_cut':row['image_score']-score['image_cut'],
                'original_GT_boxes':row['original_GT_bbox_count'],'predicted_native_boxes':native['predicted'],
                'original_GT_matched':native['matched'],'unmatched_original_GT':missing})
    require(counts==score['image_counts'] and no_prediction+unmatched_with_prediction==score['location']['native200']['unmatched_GT'],'analysis_reconciles_score')
    cause='no_above_cut_prediction_support' if no_prediction>=unmatched_with_prediction else 'predicted_component_extent_or_alignment'
    return {'image_counts':counts,'unmatched_original_GT_without_any_prediction':no_prediction,
        'unmatched_original_GT_with_prediction':unmatched_with_prediction,'error_rows':facts,
        'priority_observation':cause,'causal_status':'error_partition_observation_only_not_proven_TRAIN_cause',
        'original_GT_unchanged':True,'CAL_cut_retuned':False,'feature_model_or_optimizer_operations':0}


def rectangle_area(rect):
    return max(0.,rect[2]-rect[0])*max(0.,rect[3]-rect[1])


def intersection(a,b):
    return [max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])]


def union_area(rectangles):
    rectangles=[r for r in rectangles if rectangle_area(r)>0]
    xs=sorted({x for r in rectangles for x in (r[0],r[2])});area=0.
    for left,right in zip(xs,xs[1:]):
        intervals=sorted((r[1],r[3]) for r in rectangles if r[0]<right and r[2]>left)
        length=0.;end=None
        for low,high in intervals:
            if end is None or low>end:length+=high-low;end=high
            elif high>end:length+=high-end;end=high
        area+=(right-left)*length
    return area


def geometry_diagnostics(score):
    """Inspect saved grids/boxes only; GT never alters predictions or the cut."""
    component_doc=checked(score['raw_components']);require(component_doc['GT_used_to_form_components'] is False,'prediction_only_components')
    cohort=checked(score['original_REF_CAL_DEV_cohort']);records=checked(score['original_GT_records'])
    original={r['sample_id']:r for r in records};truth={r['sample_id']:r for r in cohort['members_by_role']['DEV']}
    components={r['sample_id']:r['components'] for r in component_doc['per_image']}
    output=[];map_reads=0;map_bytes=0;no_support=0;supported_low_IoU=0
    for image in score['per_image']:
        t=truth[image['sample_id']];source=original[t['original_source_record_id']]
        require(source['effective_role']=='DEV' and source['boxes']==t['original_boxes'] and source['image_sha256']==t['image_sha256'],'original_exposed_GT_identity')
        boxes=source['boxes']
        if not boxes:continue
        positive_rectangles=[]
        for reference in image['tile_maps']:
            actual=pin(reference['path'],256*1024);require(actual['sha256']==reference['sha256'] and actual['bytes']==reference['bytes'],'saved_map_pin')
            grid=checked(actual);crop=grid['crop_xyxy'];map_reads+=1;map_bytes+=actual['bytes']
            require(len(grid['patch_map'])==64 and all(len(row)==64 for row in grid['patch_map']),'original64grid')
            for y,row in enumerate(grid['patch_map']):
                for x,value in enumerate(row):
                    if value>score['image_cut']:positive_rectangles.append([crop[0]+16*x,crop[1]+16*y,crop[0]+16*(x+1),crop[1]+16*(y+1)])
        predicted=components[image['sample_id']]
        for index,box in enumerate(boxes):
            require(box['source_class']==0,'original_class0')
            cx,cy,width,height=box['yolo_center_xywh'];gt=[(cx-width/2)*2448,(cy-height/2)*2048,(cx+width/2)*2448,(cy+height/2)*2048]
            area=rectangle_area(gt);support=union_area([intersection(r,gt) for r in positive_rectangles])/area
            candidates=[]
            for component in predicted:
                bbox=component['bbox'];overlap=rectangle_area(intersection(gt,bbox));denom=area+rectangle_area(bbox)-overlap
                candidates.append({'IoU':overlap/denom if denom else 0.,'bbox':bbox,
                    'prediction_area_over_GT_area':rectangle_area(bbox)/area,'source_patch_count':component['source_patch_count']})
            best=max(candidates,key=lambda r:r['IoU']) if candidates else None
            best_iou=best['IoU'] if best else 0.;no_support+=int(support==0);supported_low_IoU+=int(support>0 and best_iou<.5)
            output.append({'sample_id':image['sample_id'],'original_GT_index':index,'original_GT_native_float_xyxy':gt,
                'GT_width_height':[width*2448,height*2048],'GT_area':area,'original_GT_grid16_edge_offsets':[v%16 for v in gt],
                'above_unchanged_cut_patch_union_GT_area_fraction':support,'best_existing_raw_component':best,
                'diagnostic_category':'no_positive_response_inside_GT' if support==0 else 'positive_response_present_but_best_component_IoU_below05' if best_iou<.5 else 'raw_component_can_match_IoU05'})
    require(len(output)==20 and map_reads<=108,'bounded_original20_GT_and_positive12photos')
    return {'GT_instances':20,'saved_grid_metadata_reads':map_reads,'saved_grid_metadata_bytes':map_bytes,
        'feature_payload_reads':0,'cut_or_prediction_changes':0,'original_GT_without_above_cut_patch_response':no_support,
        'original_GT_with_response_but_component_IoU_below05':supported_low_IoU,'per_original_GT':output,
        'scope':'exposedDEV originalGT diagnostic; not unusedFINAL or modelfamily upperbound',
        'raw_component_best_IoU_is_diagnostic_not_new_matching_metric':True}


def optional_planning(binding,analysis,score_ref):
    config=binding.get('planning_transport')
    if not config or config.get('execution_enabled') is not True:
        return {'state':'not_needed_for_deterministic_saved_score_preparation',
                'existing_path':'mnc_harness.planning.CodexPlanningProvider + codex_transport.CodexCliTransport',
                'coding_path':'mnc_harness.coding.CodexCandidateBuilder; not invoked without approved new recipe/seed/isolation',
                'provider_calls':0,'tokens':0}
    # Root freezes this existing approved public configuration; no auth-file read.
    from mnc_harness.codex_transport import CodexCliTransport
    from mnc_harness.planning import PlanningScope,PlanningReference,CodexPlanningProvider
    native=checked(config['native_configuration'])['native']
    executable=Path(native['path']);require(pin(executable,128*1024**2)['sha256']==native['sha256'],'existing_native_executable_pin')
    transport=CodexCliTransport(HERE/'planning-transport',executable,auth_home=Path(native['auth_home']),
        model='gpt-6.1-sol',reasoning_effort='high',execution_enabled=True,timeout_seconds=300,memory_limit_mb=4096)
    scope=PlanningScope(data_fingerprint=binding['head_binding_sha256'],
        evaluation_contract_fingerprint=binding['evaluation_source_freeze']['sha256'],
        implementation_fingerprint=pin(__file__)['sha256'],transport_fingerprint=transport.fingerprint,
        evidence=(PlanningReference(id='actual400_score',summary=json.dumps({'pin':score_ref,'errors':analysis},allow_nan=False)),),
        new_inputs=(PlanningReference(id='originalTRAIN_only',summary='Original56 TRAIN GT/43photos/33259fixedselectedrows; existing7B/stats. Draft one bounded diagnostic or one change only, no cut/morphology/seed/width sweep. No additional optimizer extension. Preserve all original roles and failures; no executable commands or code. Budget must be predeclared; execution needs separate validation/isolation.'),))
    provider=CodexPlanningProvider(HERE/'planning',scope,transport,execution_enabled=True)
    candidate=provider({'state':'running','phase':'planning','reason':'actual400_error_preparation',
        'experiment_count':1,'completed_count':1,'tokens_used':0,'prior_experiments':[],'events':[],'best_metrics':{}})
    proposal=provider.resolve(candidate)
    ref=save(HERE/'one-cause-agent-recipe-proposal-v1.json',proposal.model_dump(mode='json'))
    return {'state':'existing_readonly_planning_called_proposal_not_executable','proposal':ref,
            'provider_status':provider.status(),'coding_or_generated_code_execution':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true')
    for key in ('binding','binding-sha256','score','score-sha256'):p.add_argument('--'+key)
    a=p.parse_args()
    if not a.execute:return 0
    require(all((a.binding,a.binding_sha256,a.score,a.score_sha256)),'explicit_preparation_binding')
    bp=pin(a.binding);require(bp['sha256']==a.binding_sha256,'binding_SHA');binding=checked(bp);source_check(binding)
    score_ref=pin(a.score);require(score_ref['sha256']==a.score_sha256,'actual400_score_SHA');score=checked(score_ref)
    require(score['state']=='qualified_scored_after_local_training_and_remote_owned_cleanup' and score['trial']=='residual_MLP32_continued400' and score['only_final400_evaluated'] is True,'new400_score_only')
    save(HERE/'next-preparation-start-v1.json',{'UTC':now(),'binding':bp,'score':score_ref,'task':'actual_saved_output_error_analysis_and_one_bounded_diagnostic_preparation','new_optimizer_updates':0})
    started=time.monotonic();result={'state':'failed_next_preparation_preserved','score':score_ref,'new_optimizer_updates':0,'new_backbone_forwards':0,'feature_payload_reads':0}
    try:
        require(not (HERE/'STOP').exists(),'STOP');analysis=analyze(score)
        analysis['saved_output_geometry_diagnostic']=geometry_diagnostics(score)
        ap=save(HERE/'actual400-error-analysis-v1.json',analysis)
        adopted=score['trial_experiment_adopt_gate_met']
        decision=save(HERE/'adopt-or-retain-record-v1.json',{'score':score_ref,'fixed_gate_pass':adopted,
            'action':'retain400_as_development_candidate_no_product_overwrite' if adopted else 'retain_preserved200_best_no_further_extension',
            'best_artifact_overwritten':False,'automatic_extra_optimizer_budget':0,'factory_qualified':False})
        recipe={'state':'bounded_next_diagnostic_draft_not_approved_new_ML','evidence':ap,
            'one_observation':analysis['priority_observation'],'hypothesis':'Original weak box patch supervision may leave insufficient above-cut support or inaccurate extent; observation does not prove cause.',
            'next_required_work':'Audit original TRAIN GT56 selected-patch support/extent and compare preserved200 vs new400 TRAIN fitting summaries before choosing any architecture or objective change.',
            'roles':'OriginalTRAIN/REF only for diagnostic; CAL64 unchanged and DEV32 remains exposed evaluation, never fit.',
            'fixed_diagnostic_budget':{'TRAIN_original_GT_boxes_max':56,'TRAIN_positive_photos_max':43,'metadata_only':True,'new_optimizer_updates':0,'new_7B_forwards':0,'feature_cache_reads':0,'CPU_threads_max':2},
            'stop_rule':'If available saved metadata cannot resolve support vs extent, record exact missing artifact; do not repeat completed ML or extend optimizer budget.',
            'future_ML':'Requires separately approved one-change recipe, fixed budget, validated sources and owned/isolation path; no generated code execution here.'}
        rp=save(HERE/'one-cause-bounded-next-preparation-v1.json',recipe)
        result.update(analysis=ap,adopt_or_retain=decision,next_recipe_draft=rp,planning=optional_planning(binding,analysis,score_ref))
        source_check(binding);require(not (HERE/'STOP').exists(),'STOP');result.update(state='complete_actual_error_analysis_and_bounded_next_preparation',source_post_verified=True)
    except BaseException as error:result.update(error_type=type(error).__name__,error=str(error)[:400])
    finally:
        result.update(ended_UTC=now(),elapsed_seconds=time.monotonic()-started)
        save(HERE/'next-preparation-completion-v1.json',result)
    return 0 if result['state']=='complete_actual_error_analysis_and_bounded_next_preparation' else 1


if __name__=='__main__':raise SystemExit(main())
