"""Additional closed component-type authority over the unchanged v3 image contract.

The image policy still has types=False. This is a distinct registration/model
binding, not permission to relabel an old image assessment or copy user-ROI scores.
No estimator, geometry runtime or numeric module is imported here.
"""
from copy import deepcopy
import hashlib
import json
import math
from .team_amf_anmf_contract_v3 import (
    ROOT, ROLE, PURPOSE, POLICY, SERVICE_POLICY, WARM_POLICY, CALIBRATION,
    BACKBONE_SHA, HEAD_SHA, Registration as ImageRegistration,
    path, read, pin, save, require, fd,
)
from .manual_roi import ModelBinding, canonical, digest

SELF='mnc_harness/team_amf_anmf_contract_v4.py'
NUMERIC_SOURCE={'path':str(ROOT/'mnc_harness/team_numeric_type_head_v1.py'),
    'sha256':'83e752bda904802beba381de7df4de46e690727cd114f6f3338e1f620caf6bb6','bytes':8057}
NUMERIC_ASSET={'path':str(ROOT/'qa-output/team-type-numeric-export-v1/type-numeric-v1.json'),
    'sha256':'0b71f75e82119acdc706b2bdac69bf81c0e826255392ce78d7829cb8064e9cea','bytes':59086}
TYPE_ARTIFACT={'path':str(ROOT/'runtime/team-reference-fallback-v1/assets/A_surface/models/type_clf.joblib'),
    'sha256':'e1f47e5e80bd80d7b4afe397f44e3b5ee66b178ec67a7f94858365a39da8173e','bytes':20209}
FEATURE='mnc_harness/team_component_type_feature_v1.py'
FEATURE_PIN={'path':str(ROOT/FEATURE),
    'sha256':'c90001b6a852181bc4cef78a2135d1d6b16d0b8b24051aee5a79dec73c2c9e59','bytes':19292}
WORKER_PIN={'path':str(ROOT/'tools/team-amf-anmf-warm-worker-v8.py'),
    'sha256':'f23bc3dc5226249f6b64bc3fc7ffbe12b94ab5a79d207b3bd505199cfa85b157','bytes':21407}
GEOMETRY_PROVENANCE={'path':str(ROOT/'runtime/team-type-geometry-runtime-v1/provenance.json'),
    'sha256':'eee7f8923d1f7fe769c69b910176e182dd67caa02d81f7303c1be8c116a9b374','bytes':18485}
GEOMETRY_MANIFEST={'path':str(ROOT/'runtime/team-type-geometry-runtime-v1/site-file-manifest.json'),
    'sha256':'07ba8913359baaf990e32ee5e5593de0660c3f14cd5244ee915010c1ce8d386a','bytes':144823}
COMPONENT_POLICY={'kind':'original06_same_forward_component392_numeric_v1','component_connectivity':8,
    'maximum_components':5,'selection':'original_component_label_stable_descending_unrounded_peak',
    'feature_order':'GPU_FP32_selected_normalized_patch_mean384_then_original_shape8',
    'shape':'original06_cell2_shape_feats_scipy_skimage_no_approximation',
    'numeric_source_sha256':NUMERIC_SOURCE['sha256'],'numeric_asset_sha256':NUMERIC_ASSET['sha256'],
    'extra_backbone_forwards':0,'GT_input':False,'public_probability':False,'cause_inference':False,
    'type_qualification':None}
DEPENDENCIES={'kind':'fixed_official_geometry_overlay_v1',
    'overlay_site':str(ROOT/'runtime/team-type-geometry-runtime-v1/site'),
    'provenance':GEOMETRY_PROVENANCE,'site_manifest':GEOMETRY_MANIFEST,'Root_reviewed':True}
CAPABILITY={'kind':'same_forward_original_detected_component_type_candidate_v1',
    'scope':'original_detected_components_not_operator_ROI_independent_prediction',
    'feature_dimensions':392,'feature_dtype':'float32','classes':[1,2,3],
    'unknown_gate':0.5,'acceptance_rule':'maximum_internal_probability_greater_equal',
    'unknown_code':0,'calibrated_probability_display':False,'physical_cause_inference':False,
    'operator_type_qualification':None,'maximum_extra_backbone_forwards':0}
REQUIRED={SELF,'mnc_harness/team_amf_anmf_contract_v3.py',
    'mnc_harness/team_amf_anmf_runner_v12.py','mnc_harness/team_amf_anmf_held_source_v1.py',
    'mnc_harness/team_amf_anmf_runner_v15.py','mnc_harness/team_amf_anmf_engine_v15.py',
    'mnc_harness/team_amf_anmf_api_v15.py','tools/run-team-amf-anmf-product-v15.py',
    'tools/team-amf-anmf-warm-worker-v8.py',FEATURE}


def same(value,expected,code):
    # JSON equality must distinguish bool/int and other numeric schema changes.
    require(canonical(value)==canonical(expected),code)


def source_row(data,name):
    rows=[r for r in data['source_pins']if path(r['path'])==ROOT/name]
    require(len(rows)==1,'component_one_registered_source');return rows[0]


class Registration(ImageRegistration):
    # v3.__init__ calls self.verify only after ref/raw/data/source_raw exist.
    # Therefore both its first dynamic verification and all later checks include
    # the new closed policy; no partially initialized authority is accepted.
    def verify(self,*,assets=False):
        super().verify(assets=assets)
        d=self.data
        require({key for key in d if key.startswith('component_type_')}=={
            'component_type_review_state','component_type_policy','component_type_capability',
            'component_type_dependencies','component_type_numeric_asset','component_type_source_artifact'},
            'closed_component_registration_fields')
        require(d.get('component_type_review_state')=='Root_reviewed_original06_component_type_service_v1'
            and d.get('Root_reviewed_component_type_producer_v1')is True,'explicit_component_Root_authority')
        same(d.get('component_type_policy'),COMPONENT_POLICY,'fixed_component_policy')
        same(d.get('component_type_capability'),CAPABILITY,'fixed_separate_component_capability')
        same(d.get('component_type_dependencies'),DEPENDENCIES,'fixed_component_dependencies')
        require(d.get('component_type_numeric_asset')==NUMERIC_ASSET
            and d.get('component_type_source_artifact')==TYPE_ARTIFACT,'fixed_component_numeric_and_original_provenance')
        names={str(path(r['path']))for r in d['source_pins']}
        require({str(ROOT/name)for name in REQUIRED}<=names,'component_fixed_service_graph')
        for expected in(NUMERIC_SOURCE,NUMERIC_ASSET,TYPE_ARTIFACT,FEATURE_PIN,WORKER_PIN,
                        GEOMETRY_PROVENANCE,GEOMETRY_MANIFEST):
            require(expected in d['source_pins'],'component_asset_in_held_source_union');read(expected)
        # Exact SHA already binds closed numeric bytes. No pickle/estimator load.
        numeric=json.loads(read(NUMERIC_ASSET))
        require(numeric['source']['sha256']==TYPE_ARTIFACT['sha256']
            and numeric['feature_contract']['dimensions']==392
            and numeric['parameters']['classes']==[1,2,3],'component_numeric_provenance_dimensions_classes')
    def component_binding(self):
        return {'capability':deepcopy(CAPABILITY),'policy':deepcopy(COMPONENT_POLICY),
            'numeric_source':dict(NUMERIC_SOURCE),'numeric_asset':dict(NUMERIC_ASSET),
            'source_artifact':dict(TYPE_ARTIFACT),'producer_source':deepcopy(source_row(self.data,FEATURE)),
            'dependencies':deepcopy(DEPENDENCIES)}


class Recipe:
    def __init__(self,registration,catalog_sha256):
        registration.verify()
        component=registration.component_binding()
        self.binding=ModelBinding(model_id='team-supplied-DINOv2-S14-AMF-ANMF-heads-component392-v1',
            model_sha256=digest({'backbone':BACKBONE_SHA,'AMF_head':HEAD_SHA,'ANMF_head':HEAD_SHA,
                'component_numeric':NUMERIC_ASSET,'component_source_artifact':TYPE_ARTIFACT}),
            policy_sha256=digest({'image_policy':POLICY,'separate_component_binding':component}),
            catalog_sha256=catalog_sha256)


def _integer(value,minimum,maximum,code):
    require(type(value)is int and minimum<=value<=maximum,code);return value


def _sha(value,code):
    require(type(value)is str and len(value)==64 and all(c in'0123456789abcdef'for c in value),code)


def component_digest(value):
    # Worker seal is deliberately distinct from manual_roi's Unicode canonical.
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),
        ensure_ascii=True,allow_nan=False).encode('utf-8')).hexdigest()


def validate_component_assessment(value,*,registration,manifest_ref,manifest,worker,sequence):
    """Validate sealed producer data, not rerun a classifier or infer from user ROI."""
    registration.verify()
    fields={'schema_version','state','binding','feature_contract','producer_source','numeric_source',
        'numeric_asset','dependency_manifest','scaled_size','grid_size','native_size',
        'positive_grid_component_count','selected_component_count','unprocessed_component_count',
        'components','actual_type_model_calls','type_head_load_count','counts_before','counts_after',
        'extra_backbone_forwards','GT_loaded','calibrated_probability','user_probability',
        'type_qualification','confirmed_physical_cause','code_scope'}
    require(type(value)is dict and set(value)==fields,'component_closed_result_fields')
    require(type(value['schema_version'])is int and value['schema_version']==1
        and value['state']=='complete_same_forward_internal_component_type_candidates','component_complete_candidate_state')
    expected_binding={'manifest_sha256':manifest_ref['sha256'],'image_sha256':manifest['image']['sha256'],
        'decoded_pixel_sha256':manifest['decoded_pixel_sha256'],'product':manifest['product'],
        'owner_session_id':manifest['owner_session_id'],'warm_worker_id':worker['warm_worker_id'],
        'warm_sequence':sequence}
    same(value['binding'],expected_binding,'component_exact_request_photo_owner_worker_sequence')
    require(worker['manifest_sha256']==manifest_ref['sha256'] and worker['product']==manifest['product']
        and worker['image_sha256']==manifest['image']['sha256']
        and worker['decoded_pixel_sha256']==manifest['decoded_pixel_sha256']
        and worker['warm_sequence']==sequence and worker['source_post_verified']is True,
        'component_same_original_worker_photo_and_source')
    same(value['feature_contract'],COMPONENT_POLICY,'component_same_feature_policy')
    require(value['producer_source']==source_row(registration.data,FEATURE)
        and value['numeric_source']==NUMERIC_SOURCE and value['numeric_asset']==NUMERIC_ASSET
        and value['dependency_manifest']==GEOMETRY_MANIFEST,'component_exact_producer_numeric_sources')
    require(value['extra_backbone_forwards']==0 and type(value['extra_backbone_forwards'])is int
        and value['GT_loaded']is False and value['type_head_load_count']==1
        and type(value['type_head_load_count'])is int,'component_no_extra_forward_GT_or_reload')
    require(all(value[k]is None for k in('calibrated_probability','user_probability','type_qualification','confirmed_physical_cause')),'component_unqualified_no_probability_or_cause')
    same(value['code_scope'],{'0':'unknown','1':'scratch_abrasion_not_verified_crack',
        '2':'dent_shape_group_not_confirmed_depth_or_dent','3':'discoloration_ink_not_confirmed_physical_contamination'},'component_fixed_code_scope')
    grid=value['grid_size'];scaled=value['scaled_size'];native=value['native_size']
    require(type(grid)is list and len(grid)==2 and all(type(n)is int and 1<=n<=57 for n in grid),'component_grid_geometry')
    gw,gh=grid
    same(scaled,[gw*14,gh*14],'component_scaled_geometry');same(native,manifest['size'],'component_native_geometry')
    w,h=native;_integer(w,14,1024,'component_native_width');_integer(h,14,1024,'component_native_height')
    same(grid,worker['grid_size'],'component_same_original_worker_grid')
    same(native,worker['native_size'],'component_same_original_worker_native_size')
    resize=min(1.,800/max(w,h))
    same(grid,[max(14,int(w*resize)//14*14)//14,max(14,int(h*resize)//14*14)//14],
        'component_original_preprocessing_grid')
    total=_integer(value['positive_grid_component_count'],0,gw*gh,'component_total_count')
    count=_integer(value['selected_component_count'],0,5,'component_selected_count')
    require(count==min(5,total) and type(value['components'])is list and len(value['components'])==count
        and type(value['unprocessed_component_count'])is int and value['unprocessed_component_count']==total-count
        and type(value['actual_type_model_calls'])is int and value['actual_type_model_calls']==count,'component_exact_actual_call_coverage')
    require(type(worker['is_defect'])is bool and worker['is_defect']==(total>0)
        and type(worker['semantic_positive_pixels'])is int and worker['semantic_positive_pixels']>=0
        and (total>0 or worker['semantic_positive_pixels']==0),'component_original_semantic_decision_scope')
    count_keys={'type_head_load_count','type_component_attempts','type_component_completed','type_requests_completed'}
    before,after=value['counts_before'],value['counts_after']
    require(type(before)is dict and type(after)is dict and set(before)==set(after)==count_keys,'component_closed_counters')
    for frame in(before,after):
        for key in count_keys:_integer(frame[key],0,10**9,'component_counter_integer')
        require(frame['type_head_load_count']==1 and frame['type_component_attempts']==frame['type_component_completed'],'component_one_head_completed_counters')
    require(after['type_component_attempts']-before['type_component_attempts']==count
        and after['type_component_completed']-before['type_component_completed']==count
        and after['type_requests_completed']-before['type_requests_completed']==1,'component_same_request_counters')
    keys={'component_index','original_grid_component_label','grid_bbox','bbox','bbox_role','native_mask_bbox',
        'grid_positive_cells','scaled_component_pixels','native_component_pixels','original_projected_area_px',
        'grid_mask_rle','grid_mask_sha256','native_mask_sha256','raw_component_peak','feature_sha256',
        'feature_dtype_order','internal_type_code','calibrated_probability','user_probability',
        'type_qualification','confirmed_physical_cause'}
    labels=set();occupied=set();previous_peak=float('inf');previous_label=0;selected_native_pixels=0
    for index,item in enumerate(value['components'],1):
        require(type(item)is dict and set(item)==keys,'component_closed_item_fields')
        require(type(item['component_index'])is int and item['component_index']==index,'component_rank')
        label=_integer(item['original_grid_component_label'],1,total,'component_original_label')
        require(label not in labels,'component_unique_label');labels.add(label)
        peak=item['raw_component_peak'];require(type(peak)is float and math.isfinite(peak)
            and CALIBRATION[manifest['product']][1]<peak<=1 and peak<=previous_peak
            and peak<=worker['raw_image_score'] and (index!=1 or peak==worker['raw_image_score'])
            and (peak!=previous_peak or label>previous_label),'component_unrounded_peak_order')
        previous_peak=peak;previous_label=label
        for key in('grid_mask_sha256','native_mask_sha256','feature_sha256'):_sha(item[key],'component_internal_digest')
        require(item['feature_dtype_order']=='LE_float32_392_mean384_then_shape8'
            and type(item['internal_type_code'])is int and item['internal_type_code']in(0,1,2,3)
            and all(item[k]is None for k in('calibrated_probability','user_probability','type_qualification','confirmed_physical_cause')),'component_internal_unqualified_code')
        rle=item['grid_mask_rle'];require(type(rle)is list and 1<=len(rle)<=gw*gh,'component_bounded_RLE')
        cells=set();last=(-1,-1)
        for run in rle:
            require(type(run)is list and len(run)==3 and all(type(n)is int for n in run),'component_RLE_integer')
            y,x0,x1=run
            require(0<=y<gh and 0<=x0<x1<=gw and (y>last[0] or y==last[0] and x0>last[1]),'component_RLE_sorted_disjoint')
            cells.update((y,x)for x in range(x0,x1));last=(y,x1)
        require(not occupied.intersection(cells),'component_disjoint_detected_masks');occupied.update(cells)
        reached={next(iter(cells))};pending=list(reached)
        while pending:
            y,x=pending.pop()
            for dy in(-1,0,1):
                for dx in(-1,0,1):
                    point=(y+dy,x+dx)
                    if point in cells and point not in reached:reached.add(point);pending.append(point)
        require(reached==cells,'component_original_eight_connected_mask')
        raw=bytearray(gw*gh)
        for y,x in cells:raw[y*gw+x]=1
        require(hashlib.sha256(raw).hexdigest()==item['grid_mask_sha256'],'component_grid_mask_SHA')
        xs=[x for y,x in cells];ys=[y for y,x in cells]
        box=[min(xs),min(ys),max(xs)+1,max(ys)+1];same(item['grid_bbox'],box,'component_grid_bbox')
        same(item['bbox'],[int(box[0]*14*(w/(gw*14))),int(box[1]*14*(h/(gh*14))),
            int(box[2]*14*(w/(gw*14))),int(box[3]*14*(h/(gh*14)))],'component_original_projected_bbox')
        require(item['bbox_role']=='original06_grid_cell_projection_not_metrology'
            and type(item['grid_positive_cells'])is int and item['grid_positive_cells']==len(cells)
            and type(item['scaled_component_pixels'])is int and item['scaled_component_pixels']==len(cells)*196
            and type(item['original_projected_area_px'])is int
            and item['original_projected_area_px']==int(len(cells)*196*(w/(gw*14))*(h/(gh*14))),'component_original_area')
        from PIL import Image
        mask=Image.frombytes('L',(gw,gh),bytes(raw)).resize((w,h),Image.Resampling.NEAREST)
        pixels=mask.tobytes();require(hashlib.sha256(pixels).hexdigest()==item['native_mask_sha256'],'component_native_mask_SHA')
        native_pixels=pixels.count(1);native_box=mask.getbbox()
        require(native_box is not None and native_pixels>0 and type(item['native_component_pixels'])is int
            and item['native_component_pixels']==native_pixels,'component_native_pixels')
        selected_native_pixels+=native_pixels
        same(item['native_mask_bbox'],list(native_box),'component_native_mask_bbox')
    require(selected_native_pixels<=worker['semantic_positive_pixels']
        and (total>5 or selected_native_pixels==worker['semantic_positive_pixels']),
        'component_selected_native_coverage_not_unprocessed_normal')
    require(worker.get('component_type_assessment_sha256')==component_digest(value)
        and type(worker.get('type_model_calls'))is int and worker['type_model_calls']==count,'component_worker_digest_and_calls')
    return deepcopy(value)


def public_components(value):
    """No raw code/score, private identifiers, source pins, hashes or paths."""
    return {'scope':'original_detected_components_same_forward',
        'state':'internal_candidates_pending_operator_type_qualification',
        'selected_component_count':value['selected_component_count'],
        'unprocessed_component_count':value['unprocessed_component_count'],
        'components':[{'component_number':item['component_index'],'bbox':list(item['bbox']),
            'bbox_role':'original_component_projection','type':None,'probability':None,
            'confirmed_physical_cause':None}for item in value['components']],
        'operator_type_qualification':None,'independent_operator_ROI_prediction':False}


def validate_component_seal(value,*,registration,manifest_ref,manifest,worker,sequence,sealed,completion=None):
    """Join the new block to the original retained worker's quiescent closure."""
    component=validate_component_assessment(value,registration=registration,manifest_ref=manifest_ref,
        manifest=manifest,worker=worker,sequence=sequence)
    require(type(worker.get('type_head_load_count'))is int and worker['type_head_load_count']==1,
        'component_actual_worker_type_head_once')
    require(sealed['manifest_sha256']==manifest_ref['sha256']
        and sealed['warm_worker_id']==worker['warm_worker_id']
        and type(sealed['sequence'])is int and sealed['sequence']==sequence,
        'component_sealed_manifest_worker_sequence')
    frames=[sealed]if completion is None else[sealed,completion]
    for frame in frames:
        require(frame.get('component_type_assessment_sha256')==worker['component_type_assessment_sha256']
            and type(frame.get('type_model_calls'))is int
            and frame['type_model_calls']==component['actual_type_model_calls']
            and type(frame.get('type_head_load_count'))is int and frame['type_head_load_count']==1,
            'component_same_quiescent_and_completion_seal')
    for name,expected in component['counts_after'].items():
        require(type(worker['resident_status_after'][name])is int
            and worker['resident_status_after'][name]==expected
            and type(sealed['status'][name])is int and sealed['status'][name]==expected,
            'component_actual_worker_and_quiescent_counters')
    return component
