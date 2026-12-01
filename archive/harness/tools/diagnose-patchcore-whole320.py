"""Fixed READ-ONLY exposed-DEV score/localization diagnosis; no model or policy.

--execute writes aggregate diagnostics to one NEW QA directory. It does not
rescore/publish qualification, alter a threshold, or emit predictions / grids.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
SOURCES={
 'mnc_harness/patchcore.py':'c55d4086f936103e869cfdc2559a62664b1f6e4f94839c4c8f006c754789bc2e',
 'mnc_harness/patchcore_serialization_recovery.py':'f7d84e223a9a421acda44674b5c1e37f4fc8117e0edd1e1280a64813dca11158',
 'mnc_harness/comparison.py':'5fb7bae153c52ac46eca4993603ebbd2ceb9e5bc91d00846d782a1c5ad5d74d1',
 'mnc_harness/development_data.py':'24fcf286fe59d92dfce812dc9dd8edefdb938eaf0706228e7661e2ee38eefc5f',
 'mnc_harness/evaluation.py':'8064057238fa238f9f7de7e8e48cb1da786192c055448d997536dcb89b9da6bf'}
QA=PROJECT/'qa-output/patchcore-serialization-recovery-v1/00000000-0000-4000-8000-8f006fdccfc8'
PROOF_SHA='f2e422fecee3e006ce6efdc474dd8d52c42c91d0fcf04853dce2999849784a47'
METRICS_SHA='14a34f471a14cec6829da21e855204dd695612546f0dbe0da143c5a9903a6f56'
OUTPUT=PROJECT/'qa-output/patchcore-whole320-posthoc-v1'


def execute():
    for relative,sha in SOURCES.items():
        if hashlib.sha256((PROJECT/relative).read_bytes()).hexdigest()!=sha:
            raise ValueError('patchcore_diagnostic_source_changed')
    if 'torch' in sys.modules or 'torchvision' in sys.modules:
        raise ValueError('patchcore_diagnostic_no_ml_runtime_allowed')
    from mnc_harness import patchcore_serialization_recovery as recovery
    from mnc_harness import patchcore as core
    from mnc_harness.patchcore_posthoc_diagnostic import finite,quantiles,roc_diagnostic
    from mnc_harness.evaluation import FilePin,match_boxes,box_iou
    own_cpu=recovery.configure_own_cpu()
    parent,_,_,_=recovery.frozen_parent();support=parent.smoke();budget=recovery.ReadBudget(deadline_seconds=300)
    read=lambda path,sha=None,limit=32*1024**2:support.parse(support.raw(path,limit,sha))
    proof=read(QA/'serialization-recovery-proof.json',PROOF_SHA)
    metrics=read(QA/'development-metrics.json',METRICS_SHA)
    request=read(proof['request']['path'],proof['request']['sha256'])
    result=read(proof['raw_result']['path'],proof['raw_result']['sha256'])
    if metrics['scoring_proof_sha256']!=PROOF_SHA or proof['original_failed_report']['sha256']!=recovery.ORIGINAL_SHA:
        raise ValueError('patchcore_diagnostic_actual_recovery_proof_required')
    threshold=read(proof['threshold_evidence']['path'],proof['threshold_evidence']['sha256'])
    labels=core.PinnedDevLabels(FilePin(path=PROJECT/'configs/data/solidair-surface-v1.manifest.json',sha256=core.DATASET_SHA256))
    expected={row.sample_id:row for row in labels.trusted_labels('DEV')}
    clean=read(PROJECT/'configs/comparison/common-clean-dev.json',core.CLEAN_SHA256)
    clean_ids=set(clean['sample_ids'])
    if len(expected)!=175 or len(clean_ids)!=157 or not clean_ids.issubset(expected):
        raise ValueError('patchcore_diagnostic_fixed_complete_cohort_required')
    records=[];seen=set();box_sides=[];source_sides=[]
    views={name:{'images':0,'positive_images':0,'ground_truth_instances':0,'fixed_image_gate_passed':0,
        'regions_before_image_gate':0,'regions_after_image_gate':0,'matched_instances_before_image_gate':0,
        'matched_instances_after_image_gate':0,'positive_images_with_iou_match_before_image_gate':0,
        'normal_images_with_regions_before_image_gate':0,'best_gt_region_iou':[],
        'gt_overlap_cell_max_raw_score':[],'gt_boxes_with_overlap_cell_above_region_threshold':0}
        for name in ('full175','clean157')}
    for batch,pin in zip(request['dev'],result['batches']):
        budget.check();raw=read(pin['path'],pin['sha256'])
        if set(raw['samples'])!={row['sample_id'] for row in batch['samples']}:
            raise ValueError('patchcore_diagnostic_batch_members_changed')
        for row in batch['samples']:
            identity=row['sample_id'];label=expected[identity];value=raw['samples'][identity]
            if identity in seen or row['image_sha256']!=value['image_sha256']:
                raise ValueError('patchcore_diagnostic_duplicate_or_changed_input')
            seen.add(identity);score=finite(value['image_score']);grid=value['score_grid']
            regions=core.connected_regions(grid,row['width'],row['height'],threshold['region_threshold'])
            boxes=tuple(region['box'] for region in regions)
            targets=tuple(SimpleNamespace(box=box.normalized_box()) for box in label.boxes)
            matches=match_boxes(boxes,targets,.5)
            gated=score>=threshold['image_threshold'];records.append((identity,score,label.is_defect))
            ious=[max((box_iou(target.box,box) for box in boxes),default=0.) for target in targets]
            gt_scores=[]
            for target in targets:
                b=target.box;x0=max(0,math.floor(b.x*row['width']/8));y0=max(0,math.floor(b.y*row['height']/8))
                x1=min(len(grid[0]),math.ceil((b.x+b.width)*row['width']/8))
                y1=min(len(grid),math.ceil((b.y+b.height)*row['height']/8))
                cells=[grid[y][x] for y in range(y0,y1) for x in range(x0,x1)]
                if not cells:raise ValueError('patchcore_diagnostic_empty_gt_overlap_cells')
                gt_scores.append(max(cells))
                box_sides.append(min(b.width*40,b.height*40))
                source_sides.append(min(b.width*320,b.height*320))
            for name in ('full175',)+(('clean157',) if identity in clean_ids else ()):
                out=views[name];out['images']+=1;out['positive_images']+=int(label.is_defect)
                out['ground_truth_instances']+=len(targets);out['fixed_image_gate_passed']+=int(gated)
                out['regions_before_image_gate']+=len(boxes);out['regions_after_image_gate']+=len(boxes) if gated else 0
                out['matched_instances_before_image_gate']+=len(matches);out['matched_instances_after_image_gate']+=len(matches) if gated else 0
                out['positive_images_with_iou_match_before_image_gate']+=int(label.is_defect and bool(matches))
                out['normal_images_with_regions_before_image_gate']+=int(not label.is_defect and bool(boxes))
                out['best_gt_region_iou'].extend(ious);out['gt_overlap_cell_max_raw_score'].extend(gt_scores)
                out['gt_boxes_with_overlap_cell_above_region_threshold']+=sum(s>=threshold['region_threshold'] for s in gt_scores)
    if seen!=set(expected) or len(result['batches'])!=25 or len(request['dev'])!=25:
        raise ValueError('patchcore_diagnostic_incomplete175_blocked')
    roc={'full175':roc_diagnostic([(s,p) for _,s,p in records],fixed_threshold=threshold['image_threshold']),
         'clean157':roc_diagnostic([(s,p) for identity,s,p in records if identity in clean_ids],fixed_threshold=threshold['image_threshold'])}
    for name,old in (('full175',metrics['native_policy']),('clean157',metrics['common_clean_dev']['native_policy'])):
        out=views[name]
        if (roc[name]['fixed_policy']['counts']!={k:old['counts'][k] for k in ('tp','fn','fp','tn')}
                or out['regions_after_image_gate']!=old['counts']['predicted_boxes']
                or out['matched_instances_after_image_gate']!=old['counts']['matched_instances']):
            raise ValueError('patchcore_diagnostic_fixed_original_counts_changed')
        out['best_gt_region_iou_quantiles']=quantiles(out.pop('best_gt_region_iou'))
        out['gt_overlap_cell_max_raw_score_quantiles']=quantiles(out.pop('gt_overlap_cell_max_raw_score'))
    for path,sha in ((QA/'serialization-recovery-proof.json',PROOF_SHA),(QA/'development-metrics.json',METRICS_SHA)):
        support.raw(path,32*1024**2,sha)
    budget.check()
    source_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    output={'schema_version':1,'kind':'exposed_DEV_posthoc_score_and_region_diagnostic',
        'source_sha256':source_sha,'math_source_sha256':hashlib.sha256((PROJECT/'mnc_harness/patchcore_posthoc_diagnostic.py').read_bytes()).hexdigest(),
        'original_failed_report_sha256':recovery.ORIGINAL_SHA,'recovery_proof_sha256':PROOF_SHA,'metrics_sha256':METRICS_SHA,
        'original_fixed_counts_reproduced':True,'source_pins':SOURCES,'cpu_controls':own_cpu,
        'roc':roc,'fixed_region_threshold':threshold['region_threshold'],'localization':views,
        'whole320_gt_short_side_in_40x40_feature_cells':quantiles(box_sides),
        'whole320_gt_short_side_in_model_pixels':quantiles(source_sides),
        'gt_instances_with_short_side_below_one_feature_cell':sum(s<1 for s in box_sides),
        'gt_instances_with_short_side_below_two_feature_cells':sum(s<2 for s in box_sides),
        'train499_same_image_support_excluded_scores':quantiles([row['image_score'] for row in threshold['image_scores']]),
        'dev_nn_support':'all499_normal_bank_no_query_image_membership',
        'train43_positive_raw_cache_available':False,'train_normal_threshold_scores_are_not_self_inclusive_dev_comparable_calibration':True,
        'policy_modified':False,'model_called':False,'gpu_context_created':False,'raw_prediction_or_grid_emitted':False,
        'threshold_from_diagnostic_qualified':False,'confidence':None,'calibration_qualified':False,'factory_qualified':False}
    OUTPUT.mkdir(parents=True,exist_ok=False);path=OUTPUT/'diagnostic.json'
    with path.open('x',encoding='utf-8') as stream:json.dump(output,stream,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    return {'path':str(path),'sha256':support.sha(path),'original_fixed_counts_reproduced':True,
            'roc':roc,'localization':views,'confidence':None,'factory_qualified':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args()
    if not args.execute:parser.print_help();return
    print(json.dumps(execute(),ensure_ascii=False,allow_nan=False))


if __name__=='__main__':main()
