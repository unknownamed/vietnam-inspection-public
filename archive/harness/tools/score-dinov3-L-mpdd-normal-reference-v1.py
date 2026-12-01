"""Score one closed native1024 DINO-L MPDD run; no model/runtime execution.

CAL alone sets the image and patch cut. Native supplier semantic masks are read
only after owned cleanup and full pinned result qualification. No instance GT.
"""
from __future__ import annotations
import argparse
from collections import Counter
import datetime
import hashlib
import io
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL=ROOT/'qa-output/cross-product-transfer-2026-10-17/mpdd-bracket-white32-v1.cohort.json'
ORIGINAL_SHA='50adde4f5235168b334eb7a332caacd83a87df525d92e0ae5d9df2ffda56d713'
MEMBERSHIP_SHA='555ebc7fcb16fb94853c2138c3d815398df135fe01bbfd1d8e1dd9f7aba5bfa7'
COUNTS={'REF':32,'CAL':64,'DEV':32}
RULE='raw_patch_distance_strictly_above_same_CAL64_image_cut_then_nearest_binary_to_native1024'


def require(ok,code):
    if not ok:raise ValueError('MPDD_DINO_L_score_'+code)


def reference(path,limit=16*1024**2):
    path=Path(path).resolve(strict=True)
    require(path.is_file() and not path.is_symlink(),'plain_file_required')
    with path.open('rb') as handle:
        before=path.stat();require(0<before.st_size<=limit,'bounded_artifact_required')
        h=hashlib.sha256()
        for block in iter(lambda:handle.read(4*1024**2),b''):h.update(block)
        after=path.stat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'artifact_changed')
    return {'path':str(path),'sha256':h.hexdigest(),'bytes':before.st_size}


def pinned(pin,limit=16*1024**2,*,as_json=True):
    actual=reference(pin['path'],limit)
    require(actual=={key:pin[key] for key in ('path','sha256','bytes')},'artifact_pin_changed')
    raw=Path(actual['path']).read_bytes() if as_json else None
    if as_json:
        require(hashlib.sha256(raw).hexdigest()==actual['sha256'],'JSON_changed_after_pin_check')
        return json.loads(raw,parse_constant=lambda value:(_ for _ in ()).throw(ValueError('nonfinite_JSON')))
    return actual


def score(report_path,output_path):
    report_pin=reference(report_path);report=pinned(report_pin)
    require(report['state']=='worker_ended_pending_result_qualification' and report['exit_code']==0
            and report['cleanup_verified'] is True and report['remaining_processes']==0
            and report['gpu_cleanup_verified'] is True and report['source_pins_after_unchanged'] is True,
            'verified_owned_CPU_GPU_cleanup_and_source_postcheck_required_before_GT')
    freeze=pinned(report['source_freeze']);plan=pinned(freeze['plan'])
    semantic=plan['semantic_localization']
    require(plan['plan_id']=='mpdd-normal-reference-v1' and plan['new_optimizer_updates']==0
            and semantic['rule']==RULE and semantic['raw_grid']==[64,64] and semantic['native_grid']==[1024,1024]
            and semantic['DEV_masks_or_labels_used_for_threshold'] is False
            and semantic['gaussian_morphology_components_instance_GT_or_bbox_relabel'] is False,
            'predeclared_native_semantic_rule_required')
    require(report['plan']==freeze['plan'] and report['worker']==freeze['worker'],'same_closed_frozen_run_required')
    cohort=pinned(freeze['cohort']);inputs=pinned(freeze['inputs']);raw=pinned(report['result.json'])
    require(raw['state']=='complete' and raw['source_pre_post_verified'] is True and raw['performance_qualified'] is True
            and raw['new_optimizer_updates']==0 and raw['model_class']=='DINOv3ViTModel'
            and raw['all_parameters_frozen'] is True and raw['prior_detection_head_loaded'] is False
            and raw['role_attempts']==raw['role_model_forwards_completed']==raw['role_features_completed']==COUNTS,
            'complete_frozen_ref32_cal64_dev32_coverage_required')
    require(raw['run_id']==report['run_id'] and raw['plan_sha256']==freeze['plan']['sha256']
            and raw['worker_sha256']==freeze['worker']['sha256'] and raw['inputs_sha256']==freeze['inputs']['sha256']
            and raw['cohort_sha256']==inputs['cohort_sha256']==freeze['cohort']['sha256'],
            'same_inputs_and_frozen_model_receipt_required')
    role_rows=cohort['members_by_role'];require({key:len(role_rows[key]) for key in COUNTS}==COUNTS,'common_role_counts')
    registry={row['sample_id']:(role,row) for role,rows in role_rows.items() for row in rows}
    input_rows=inputs['samples'];require(inputs['schema_version']==1 and len(input_rows)==len(registry)==128
            and Counter(row['role'] for row in input_rows)==COUNTS
            and len({row['sample_id'] for row in input_rows})==128
            and len({row['decoded_pixel_sha256'] for row in input_rows})==128,'exact_disjoint_label_free_inputs')
    by_input={row['sample_id']:row for row in input_rows}
    for identity,(role,row) in registry.items():
        model_input=by_input[identity]
        require(model_input['role']==role and model_input['image_path']==row['image_path']
                and model_input['image_sha256']==row['image_sha256']
                and model_input['decoded_pixel_sha256']==row['decoded_RGB_pixel_sha256']
                and model_input['width']==model_input['height']==1024,'same_native1024_source_inputs')
        if role in ('REF','CAL'):require(row['image_defective'] is False,'normal_only_reference_and_calibration')
    all_results=raw['reference_images']+raw['scored_images']
    require(len(all_results)==len({row['sample_id'] for row in all_results})==128
            and {row['sample_id'] for row in all_results}==set(registry),'each_input_observed_once')
    for row in all_results:
        model_input=by_input[row['sample_id']]
        require(all(row[key]==model_input[key] for key in ('role','image_sha256','decoded_pixel_sha256')),
                'observed_feature_source_changed')
    bank=raw['bank'];require(bank['shape']==[131072,1024],'complete_REF32_native4096_patch_bank')
    pinned(bank,600*1024**2,as_json=False)
    cwd=Path(report['cwd']).resolve(strict=True)
    require(Path(bank['path']).resolve().is_relative_to(cwd),'bank_belongs_to_closed_run')
    maps={}
    for row in raw['scored_images']:
        require(row['role'] in ('CAL','DEV') and Path(row['patch_map']['path']).resolve().is_relative_to(cwd),'owned_scored_role_map')
        patch=pinned(row['patch_map'],512*1024)
        require(patch['patch_map_shape']==[64,64] and all(patch[key]==row[key]
                for key in ('role','sample_id','image_sha256','decoded_pixel_sha256','normalized_features_sha256','image_score')),
                'same_pinned_feature_score_map')
        grid=patch['patch_map'];require(len(grid)==64 and all(len(line)==64 for line in grid),'exact64_patch_grid')
        values=[value for line in grid for value in line]
        require(all(type(value) in (float,int) and math.isfinite(value) and 0<=value<=2.00001 for value in values)
                and max(values)==row['image_score'],'finite_maximum_cosine_patch_distance')
        maps[row['sample_id']]=grid
    cal=[row for row in raw['scored_images'] if row['role']=='CAL']
    dev=[row for row in raw['scored_images'] if row['role']=='DEV']
    require(len(cal)==64 and len(dev)==32,'complete_CAL_and_DEV_maps')
    cut=max(row['image_score'] for row in cal)
    require(raw['cutoff']==cut and plan['calibration']['cutoff']=='maximum_of64_calibration_normal_image_scores'
            and plan['calibration']['positive_rule']=='image_score_strictly_greater_than_cutoff'
            and plan['calibration']['tie_rule']=='normal','CAL_only_cutoff_and_ties_normal')
    original_pin=reference(ORIGINAL);require(original_pin['sha256']==ORIGINAL_SHA,'original_DEV32_cohort_changed')
    original=pinned(original_pin);GT={row['sample_id']:row for row in original['members']}
    require(original['membership_and_label_sha256']==MEMBERSHIP_SHA and len(GT)==32
            and {row['sample_id'] for row in dev}==set(GT) and sum(row['image_defective'] for row in GT.values())==16,
            'same_original16positive16normal_membership_and_GT')
    for identity,truth in GT.items():
        row=registry[identity][1]
        require(row['image_defective'] is truth['image_defective'] and row['original_image_path']==truth['image_path']
                and row['original_image_sha256']==truth['image_sha256']
                and row['semantic_mask_path']==truth['semantic_mask_path']
                and row['semantic_mask_sha256']==truth['semantic_mask_sha256'],'original_native_GT_binding_changed')
    from PIL import Image,ImageChops
    area=lambda image:image.convert('L').histogram()[255]
    counts={'tp':0,'fn':0,'fp':0,'tn':0};pixel={'tp':0,'fp':0,'fn':0};per=[]
    mask_pins=[];normal_positive_area=0
    for observed in dev:
        truth=GT[observed['sample_id']];positive=observed['image_score']>cut
        require(observed['is_defect'] is positive,'worker_image_cut_decision_changed')
        counts[('tp' if positive else 'fn') if truth['image_defective'] else ('fp' if positive else 'tn')]+=1
        if truth['semantic_mask_path'] is not None:
            mask_pin=reference(truth['semantic_mask_path'],4*1024**2)
            require(mask_pin['sha256']==truth['semantic_mask_sha256'],'native_supplier_mask_changed')
            mask_pins.append(mask_pin)
            mask_bytes=Path(mask_pin['path']).read_bytes()
            require(hashlib.sha256(mask_bytes).hexdigest()==mask_pin['sha256'],'mask_changed_before_decode')
            with Image.open(io.BytesIO(mask_bytes)) as image:
                require(image.size==(1024,1024) and image.mode in ('1','L','I','I;16'),'native_single_channel_supplier_mask_required')
                ground=image.convert('L').point(lambda value:255 if value else 0).convert('1')
        else:ground=Image.new('1',(1024,1024),0)
        require((area(ground)>0) is truth['image_defective'],'original_image_GT_and_nonzero_semantic_mask_disagree')
        small=Image.new('L',(64,64));small.putdata([255 if value>cut else 0 for line in maps[observed['sample_id']] for value in line])
        predicted=small.resize((1024,1024),Image.Resampling.NEAREST).convert('1');small.close()
        intersection=area(ImageChops.logical_and(ground,predicted));G=area(ground);P=area(predicted);union=G+P-intersection
        pixel['tp']+=intersection;pixel['fp']+=P-intersection;pixel['fn']+=G-intersection
        if not truth['image_defective']:normal_positive_area+=P
        per.append({'sample_id':observed['sample_id'],'defect_type_GT':truth['defect_type'],'GT_defective':truth['image_defective'],
            'image_defective':positive,'image_score':observed['image_score'],'patch_map':observed['patch_map'],
            'GT_pixels':G,'predicted_pixels':P,'intersection_pixels':intersection,
            'semantic_mask_IoU':intersection/union if union else None,'GT_pixel_recall':intersection/G if G else None})
        ground.close();predicted.close()
    positive_rows=[row for row in per if row['GT_defective']]
    require(counts['tp']+counts['fn']==counts['fp']+counts['tn']==len(positive_rows)==16,'exact_image_denominators')
    require(pixel['tp']+pixel['fn']>0,'nonempty_positive_semantic_GT')
    output={'schema_version':1,'state':'qualified_scored_after_owned_cleanup','scorer':reference(__file__),
        'role':'normal_reference_and_CAL_adapted_previously_exposed_DEV_not_unused_FINAL',
        'report':report_pin,'raw_result':report['result.json'],'source_freeze':report['source_freeze'],
        'plan':freeze['plan'],'cohort':freeze['cohort'],'original_DEV32_cohort':original_pin,'bank':bank,
        'mask_pins':mask_pins,'image_counts':counts,'positive_denominator':16,'normal_denominator':16,
        'image_recall':counts['tp']/16,'normal_image_FPR':counts['fp']/16,'image_cut':cut,
        'cut_rule':'CAL64_maximum_positive_strictly_greater_ties_normal','DEV_GT_used_for_cut':False,
        'semantic_localization':{'representation':'thresholded_raw_DINO_distance_patch_map_nearest_binary_to_native_supplier_mask',
            'rule':RULE,'raw_grid':[64,64],'native_grid':[1024,1024],'native_pixels_per_patch':[16,16],
            'GT_rule':'supplier_nonzero_pixels;normal_empty_mask','positive_images':16,
            'mean_positive_mask_IoU':sum(row['semantic_mask_IoU'] for row in positive_rows)/16,
            'pixel_counts':pixel,'pixel_precision':pixel['tp']/(pixel['tp']+pixel['fp']) if pixel['tp']+pixel['fp'] else None,
            'GT_pixel_recall':pixel['tp']/(pixel['tp']+pixel['fn']),'normal_positive_pixels':normal_positive_area,
            'normal_pixel_area':16*1024*1024,'normal_positive_pixel_fraction':normal_positive_area/(16*1024*1024),
            'bbox_instance_GT_or_connected_component_metrics_claimed':False},
        'REF_normal_photos':32,'CAL_normal_photos':64,'DEV_photos':32,'model_forwards':128,'new_optimizer_updates':0,
        'original95recall2FPR_image_target_counts_met':counts['tp']==16 and counts['fp']==0,
        'semantic_goal_or_factory_qualification_claimed':False,'calibration_sample_does_not_certify_population_FPR':True,
        'scores_are_probabilities':False,'factory_or_allproducts_qualified':False,'per_image':per,
        'existing_R18_DFINE_results_recomputed_or_merged':False,'wall_seconds':report['elapsed_wall_seconds'],
        'scored_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    output_path=Path(output_path).resolve()
    require(output_path.is_relative_to(ROOT/'qa-output') and not output_path.exists(),'new_owned_QA_output_required')
    output_path.parent.mkdir(parents=True,exist_ok=True)
    with output_path.open('xb') as stream:stream.write(json.dumps(output,sort_keys=True,indent=2,allow_nan=False).encode('utf-8'))
    return {'score':reference(output_path),'image_counts':counts,'image_cut':cut,
        'mean_positive_mask_IoU':output['semantic_localization']['mean_positive_mask_IoU']}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--report',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv);print(json.dumps(score(args.report,args.output),allow_nan=False));return 0


if __name__=='__main__':raise SystemExit(main())
