"""D10 existing head-change fixed cross-product transfer and prediction-only crop contract; no GT."""
import math
SCOPE='Thread_native47_context_head_original7B_native9_then_prediction_context25_type_v1'
STATS_SHA='9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3'
TYPE_SHA='e9a7bea3f40de2e109500ab17ff159c29328ea3256a8e602b536d122d16bd282'
TYPE_STATE_SHA='8331b4fa13302a73b4257b570cb27441b1e3cc9a400529432a5efa0e91d91772'
TYPES=['thread_defect_extending_onto_surface','thread_defect_only']
GRID=[[x,y,x+1024,y+1024] for y in (0,820,1024) for x in (0,820,1424)]
def require(v,c):
 if v is not True:raise ValueError('Thread_T6_'+c)
def context_box(image_size,roi_xyxy):
 require(image_size==[2448,2048] and len(roi_xyxy)==4 and all(type(x)in(int,float) and math.isfinite(x) for x in roi_xyxy),'finite_native_box')
 x0,y0,x1,y1=roi_xyxy;require(0<=x0<x1<=2448 and 0<=y0<y1<=2048,'contained_box')
 dx=(x1-x0)*.25;dy=(y1-y0)*.25
 return [max(0,math.floor(x0-dx)),max(0,math.floor(y0-dy)),min(2448,math.ceil(x1+dx)),min(2048,math.ceil(y1+dy))]
def validate_inputs(d):
 require(d['schema_version']==1 and d['purpose']==SCOPE and d['labels_or_GT_bboxes_in_worker_inputs'] is False and len(d['samples'])==32,'neutral32')
 ids=set()
 for i,r in enumerate(d['samples']):
  require(set(r)=={'ordinal','role','sample_id','image','tile_grid'} and r['ordinal']==i and r['role']=='QUERY' and len(r['sample_id'])==64 and r['sample_id'] not in ids and r['tile_grid']==GRID,'neutral_exact_input_row');ids.add(r['sample_id'])
  require(set(r['image'])=={'image_sha256','decoded_pixel_sha256','width','height'} and r['image']['width']==2448 and r['image']['height']==2048 and all(type(r['image'][k])is str and len(r['image'][k])==64 for k in ('image_sha256','decoded_pixel_sha256')),'RGB_native_identity')
 return d['samples']

def bind_model_data(d):
 from types import SimpleNamespace
 def hexsha(x):return type(x)is str and len(x)==64 and all(c in '0123456789abcdef'for c in x)
 require(d['schema_version']==1 and d['purpose']=='native47_closed200_and_original_CAL64_binding_v1','native47_only_data')
 require(d['training_static_SHA']=='310fd717d69a86cc44fe3ce9a6475dd9ad968189f654d554149ea13c8d5f84dc' and d['science_plan_SHA']=='405069de15b818f41e0a726b8c3392086a2fdb35919b2ed214b8467a31fe5c49','fixed_reviewed_science')
 cp=d['checkpoint'];require(set(cp)=={'path','sha256','bytes'}and cp['path'].replace('\\','/').endswith('/runtime/thread7b-native-TRAIN-context-CPU200-v1/patch-head200.pt')and hexsha(cp['sha256'])and 0<cp['bytes']<4*1024**2,'only_native47_checkpoint')
 require(hexsha(d['head_state_SHA'])and d['fixed_statistics_SHA']==STATS_SHA and type(d['image_cut'])in(int,float)and math.isfinite(d['image_cut']),'finite_closed_head_cut')
 require(d['updates']==200 and d['positive_rows']==7801 and d['negative_rows']==34560 and d['GT']==76 and d['optimizer_rowviews']==8472200 and d['feature_job_id']=='00000000-0000-4000-8000-3a8cf3086061','exact_native47_training')
 require(d['CAL_photos']==64 and d['CAL_head_calls']==576 and d['CAL_Torch_threads']==4 and d['CAL_reference_head_calls']==0 and d['CAL_DEV_used']is False and d['CAL_rule']=='max64_normal_CAL_image_max_logit_strict_greater_ties_normal','actual_same_CAL_only')
 require(all(hexsha(d[k])for k in('head_binding_SHA','CAL_binding_SHA','training_inputs_sha256','training_plan_sha256','row_weights_SHA')),'closed_artifact_digests')
 return SimpleNamespace(HEAD_SHA=cp['sha256'],HEAD_STATE_SHA=d['head_state_SHA'],CUT=d['image_cut'],STATS_SHA=STATS_SHA,TYPE_SHA=TYPE_SHA,TYPE_STATE_SHA=TYPE_STATE_SHA,TYPES=TYPES,GRID=GRID,context_box=context_box,validate_inputs=validate_inputs)
