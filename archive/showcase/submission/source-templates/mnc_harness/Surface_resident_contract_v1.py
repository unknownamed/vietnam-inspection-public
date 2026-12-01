# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""Surface-only original7B resident product data contract. No import I/O or execution."""
import hashlib,json,math,re
from uuid import UUID
SCOPE='Surface_original7B_native9_explicit_resident_product_v1'
GPU='GPU-<HOST_EXECUTION_ID>';CPU=[8,9,10,11]
GRID=[[x,y,x+1024,y+1024] for y in (0,820,1024) for x in (0,820,1424)]
HEAD_SHA='af9a810eb301b9e3d9bce44fa2372979180b24646fa3fbda4ce72cdd5f856776'
HEAD_STATE='1f1523348d375a1e43bdf40494ebeba9c0a7a5cba78486286f3cffda7fcae404'
STATS='9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3';CUT=8.82055950164795

def require(ok,code):
    if ok is not True:raise ValueError('Surface_resident_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def uuid(v):require(type(v)is str and str(UUID(v))==v,'canonical_UUID');return v
def issha(v):return type(v)is str and re.fullmatch('[0-9a-f]{64}',v)is not None
def ref(v):
    require(type(v)is dict and set(v)=={'path','sha256','bytes'} and type(v['path'])is str and issha(v['sha256']) and type(v['bytes'])is int and v['bytes']>0,'exact_3pin');return v

def validate_session(v):
    require(type(v)is dict and set(v)=={'schema_version','purpose','session_id','Root_static_authorization'} and v['schema_version']==1 and v['purpose']==SCOPE,'session_descriptor')
    uuid(v['session_id']);ref(v['Root_static_authorization']);return v

def validate_request(v,session,*,cwd=None):
    require(type(v)is dict and set(v)=={'schema_version','purpose','session_id','sequence','request_id','broker','request_sha256','input'} and v['schema_version']==1 and v['purpose']==SCOPE,'request_fields')
    require(v['session_id']==session['session_id'] and type(v['sequence'])is int and v['sequence']>=1,'request_exact_owner_sequence');uuid(v['request_id']);ref(v['broker']);require(issha(v['request_sha256']),'original_request_SHA')
    row=v['input'];require(type(row)is dict and set(row)=={'role','sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'} and row['role']=='QUERY' and row['sample_id']==v['request_sha256'] and all(issha(row[k]) for k in ('sample_id','image_sha256','decoded_pixel_sha256')) and (row['width'],row['height'])==(2448,2048),'fixed_native_original_QUERY')
    require(type(row['image_path'])is str,'image_locator')
    if cwd is not None:require(row['image_path']==cwd+'/request-%06d-image.png'%v['sequence'],'dynamic_image_exact_namespace')
    return v

def validate_result(v,session,request):
    validate_request(request,session)
    require(v['purpose']==SCOPE and v['session_id']==session['session_id'] and v['sequence']==request['sequence'] and v['request_id']==request['request_id'] and v['broker']==request['broker'] and v['request_sha256']==request['request_sha256'] and v['input']==request['input'],'result_owner_request_binding')
    require(v['backbone_load_count']==1 and v['encoder_attempts']==v['encoder_completed']==v['head_calls']==9 and v['optimizer_updates']==v['REF_CAL_forwards']==0 and v['source_pre_post_verified']is True,'exact_query9_cost_and_sources')
    require(v['head_checkpoint_sha256']==HEAD_SHA and v['head_state_SHA']==HEAD_STATE and v['fixed_statistics_SHA']==STATS and v['cutoff']==CUT and v['resource_cleanup_verified']is False and v['runtime_postexit_verified']is None and v['no_more_GPU_launches']is False,'unchanged_head_and_live_not_terminal')
    require(type(v['image_score'])is float and math.isfinite(v['image_score']) and type(v['is_defect'])is bool and v['is_defect']==(v['image_score']>CUT),'raw_strict_cut')
    require(len(v['images'])==9,'nine_maps')
    for i,row in enumerate(v['images']):
        require(row['tile_index']==i and row['crop_xyxy']==GRID[i] and type(row['image_score'])is float and math.isfinite(row['image_score']) and issha(row['tile_decoded_pixel_sha256']) and issha(row['patch_normalized_features_sha256']),'original_tile_geometry');ref(row['patch_map'])
    require(v['image_score']==max(x['image_score'] for x in v['images']),'photo_MAX');return v
