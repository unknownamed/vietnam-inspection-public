"""Single high-resolution PatchCore candidate, no eager numerical/ML imports.

Reviewed native1024/12 or native512/63 tiles ->320; normal-photo seed-fixed1600 pre-coreset patches;
full tile queries; FP32 norm/GEMM squared-L2. This is a new precision and
sampling profile, not bit-identical to direct-subtract whole320 inference.
"""
from __future__ import annotations
from dataclasses import asdict,dataclass,field
import hashlib
import json
import math
from pathlib import Path
import random
import re

from .dfine_training import canonical,digest
from .patchcore import (PatchcoreRecipe as WholeRecipe,SCORE_KIND,DATASET_SHA256,
                       number,read_pin,validate_request,connected_regions)
from .patchcore_local_development_v2 import quantile,quantile_f32

QUERY_ROWS=256
SUPPORT_ROWS=1024
MEMORY_PROFILE='fp32_norm_gemm_squared_l2_query256_support1024_tiled_v1'
THRESHOLD_SOURCE='TRAIN499_native_tiled320_same_image_support_excluded_quantiles_v1'
RUNTIME_SECONDS=14400
DISK_RESERVE=16*1024**3


@dataclass(frozen=True)
class TiledRecipe(WholeRecipe):
    version:str='patchcore_wr50_native_tiled320_sample1600_matrix_fp32_v1'
    preprocessing:str='native_tile_stride_half_all_tiles_PIL_RGB_bilinear320_ImageNet_mean_std'
    map_stitch:str='per_tile_bilinear320_sigma4_bilinear_native_tile_original_pixel_max_then_cell8_mean'
    runtime_precision:str='FP32_norm_gemm_squared_l2_clamp_zero_no_autocast_no_TF32_v1'
    image_score:str='maximum_unsmoothed_patch_score_over_all_native_tiles'
    tile_size:int=1024
    stride:int=field(init=False,default=512)
    tiles_per_photo:int=field(init=False,default=12)
    strata_side:int=field(init=False,default=10)
    patches_per_normal_photo:int=1600
    precoreset_sampling:str='seed22_opaque_photo_tile_spatial_strata_fixed1600_without_replacement_v1'
    distance_profile:str=MEMORY_PROFILE
    direct_subtract_bit_identity_claimed:bool=False
    def __post_init__(self):
        if type(self.tile_size) is not int or self.tile_size not in (512,1024):
            raise ValueError('patchcore_tiled_reviewed_tile_enum_required')
        for name,definition in self.__dataclass_fields__.items():
            if definition.init and name!='tile_size' and (type(getattr(self,name)) is not type(definition.default) or getattr(self,name)!=definition.default):
                raise ValueError('patchcore_tiled_new_recipe_requires_review')
        object.__setattr__(self,'stride',self.tile_size//2)
        object.__setattr__(self,'tiles_per_photo',12 if self.tile_size==1024 else 63)
        object.__setattr__(self,'strata_side',10 if self.tile_size==1024 else 5)


PatchcoreRecipe=TiledRecipe


@dataclass(frozen=True)
class Tile:
    index:int
    x:int
    y:int
    width:int=1024
    height:int=1024
    def __post_init__(self):
        size=self.width
        xs=sorted(set(list(range(0,2448-size+1,size//2))+[2448-size])) if size in (512,1024) else []
        ys=sorted(set(list(range(0,2048-size+1,size//2))+[2048-size])) if size in (512,1024) else []
        if (any(type(v) is not int for v in (self.index,self.x,self.y,self.width,self.height))
                or not xs or not 0<=self.index<len(xs)*len(ys) or self.height!=self.width
                or self.x!=xs[self.index%len(xs)] or self.y!=ys[self.index//len(xs)]):
            raise ValueError('patchcore_tiled_exact_native_tile_required')


def native_tiles(width,height,recipe=TiledRecipe()):
    if type(width) is not int or type(height) is not int or (width,height)!=(2448,2048):
        raise ValueError('patchcore_tiled_fixed_original_geometry_required')
    origins=lambda length:sorted(set(list(range(0,length-recipe.tile_size+1,recipe.stride))+[length-recipe.tile_size]))
    return tuple(Tile(i,x,y,recipe.tile_size,recipe.tile_size) for i,(x,y) in enumerate((x,y) for y in origins(height) for x in origins(width)))


def tile_box_to_original(tile,box,*,width=2448,height=2048):
    """Normalized tile xywh -> normalized unchanged original coordinates."""
    if tile not in native_tiles(width,height,TiledRecipe(tile_size=tile.width)) or len(box)!=4:
        raise ValueError('patchcore_tiled_registered_tile_required')
    x,y,w,h=(number(v,nonnegative=True) for v in box)
    if not w or not h or x+w>1 or y+h>1:raise ValueError('patchcore_tiled_box_outside_tile')
    return ((tile.x+x*tile.width)/width,(tile.y+y*tile.height)/height,w*tile.width/width,h*tile.height/height)


def patch_selection(sample_id,tile_index,recipe=TiledRecipe()):
    """1600/photo across every tile. Every4x4 or8x8 patch stratum is sampled."""
    if (type(sample_id) is not str or not re.fullmatch('[0-9a-f]{64}',sample_id)
            or type(tile_index) is not int or not 0<=tile_index<recipe.tiles_per_photo):
        raise ValueError('patchcore_tiled_opaque_photo_and_tile_required')
    base,extra=divmod(1600,recipe.tiles_per_photo)
    extra_tiles=set(random.Random(22).sample(range(recipe.tiles_per_photo),extra))
    count=base+int(tile_index in extra_tiles)
    seed=int(hashlib.sha256(f'22:{sample_id}:{tile_index}'.encode()).hexdigest(),16)
    strata=recipe.strata_side;span=40//strata
    rng=random.Random(seed);extra=set(rng.sample(range(strata*strata),count-strata*strata));selected=[]
    for stratum in range(strata*strata):
        sy,sx=divmod(stratum,strata)
        choices=[(sy*span+y)*40+sx*span+x for y in range(span) for x in range(span)]
        selected.extend(rng.sample(choices,1+int(stratum in extra)))
    return tuple(sorted(selected))


def sampling_line(row,recipe=TiledRecipe()):
    return (canonical({'sample_id':row['sample_id'],'patch_indices_per_tile':
        [list(patch_selection(row['sample_id'],i,recipe)) for i in range(recipe.tiles_per_photo)]})+'\n').encode()


def verify_sampling_plan(path,rows,expected_sha256,recipe=TiledRecipe()):
    value=hashlib.sha256();count=0
    with Path(path).open('rb') as stream:
        for row in rows:
            raw=stream.readline(32769)
            if len(raw)>32768 or raw!=sampling_line(row,recipe):
                raise ValueError('patchcore_tiled_fixed_sampling_plan_changed')
            value.update(raw);count+=1
        if stream.read(1):raise ValueError('patchcore_tiled_extra_sampling_rows')
    if count!=499 or value.hexdigest()!=expected_sha256:
        raise ValueError('patchcore_tiled_sampling_plan_sha_changed')


def memory_plan():
    return {'query_rows':256,'support_rows':1024,'dimension':1024,
        'distance_matrix_bytes':256*1024*4,'query_tensor_bytes':256*1024*4,
        'support_tensor_bytes':1024*1024*4,'full_bank_gpu_bytes':7984*1024*4,
        'projected_gpu_bytes':798400*128*4,'sampled_feature_pool_disk_bytes':798400*1024*4,
        'original_pixel_fusion_cpu_bytes':2448*2048*4,'all12_full_features_retained':False,
        'new_peak_verified':False,'distance_tensor_has_dimension1024_axis':False}


def squared_l2_matrix_reference(query,support):
    """Small float64 algebra oracle for the new GEMM execution contract."""
    if not query or not support or not query[0] or any(len(v)!=len(query[0]) for v in query+support):
        raise ValueError('patchcore_tiled_matrix_shape_invalid')
    for row in query+support:
        for value in row:number(value)
    return [[max(0.,math.fsum(v*v for v in q)+math.fsum(v*v for v in s)
                 -2*math.fsum(a*b for a,b in zip(q,s))) for s in support] for q in query]


def scalar_block_nearest(query,support,*,query_rows=256,support_rows=1024,excluded=()):
    """Tiny scalar block oracle; used only in pure tests, never large inference."""
    if not query or not support or type(query_rows) is not int or type(support_rows) is not int or min(query_rows,support_rows)<1:
        raise ValueError('patchcore_tiled_positive_blocks_required')
    output=[float('inf')]*len(query);excluded=set(excluded)
    for start in range(0,len(support),support_rows):
        selected=[s for i,s in enumerate(support[start:start+support_rows],start) if i not in excluded]
        if not selected:continue
        for offset in range(0,len(query),query_rows):
            matrix=squared_l2_matrix_reference(query[offset:offset+query_rows],selected)
            for i,values in enumerate(matrix,offset):output[i]=min(output[i],min(values))
    if any(not math.isfinite(v) for v in output):raise ValueError('patchcore_tiled_no_external_support')
    return output


def matrix_distances(query,support,*,torch,diagnostic):
    """Actual FP32 norm/GEMM kernel; no q×support×dimension broadcast."""
    distances=query@support.T
    distances.mul_(-2.)
    distances.add_(query.square().sum(dim=1)[:,None])
    distances.add_(support.square().sum(dim=1)[None,:])
    if not bool(torch.isfinite(distances).all().item()):
        raise ValueError('patchcore_tiled_matrix_distance_nonfinite')
    negatives=distances<0
    count=int(negatives.sum().item())
    diagnostic['negative_before_clamp_count']+=count
    if count:diagnostic['minimum_before_clamp']=min(diagnostic['minimum_before_clamp'],float(distances.min().item()))
    diagnostic['matrix_calls']+=1
    diagnostic['maximum_matrix_elements']=max(diagnostic['maximum_matrix_elements'],distances.numel())
    return distances.clamp_min_(0.)


class MatrixBank:
    """One32.7MB immutable GPU bank; block views avoid repeated disk scans."""
    def __init__(self,path,selected_indices,*,torch,device,expected_sha256,monitor):
        from .dfine_training import file_hash,plain
        import numpy as np
        path=plain(path);monitor()
        if (len(selected_indices)!=7984 or path.stat().st_size!=7984*1024*4
                or file_hash(path)!=expected_sha256):raise ValueError('patchcore_tiled_new_bank_required')
        with path.open('rb') as stream:raw=stream.read(7984*1024*4+1)
        if len(raw)!=7984*1024*4:raise ValueError('patchcore_tiled_bank_size_changed')
        cpu=np.frombuffer(raw,dtype='<f4').reshape(7984,1024)
        self.values=torch.tensor(cpu,dtype=torch.float32,device=device)
        if not bool(torch.isfinite(self.values).all().item()):raise ValueError('patchcore_tiled_bank_nonfinite')
        self.selected=tuple(selected_indices);self.torch=torch;self.device=device;self.monitor=monitor
        self.diagnostic={'negative_before_clamp_count':0,'minimum_before_clamp':0.,'matrix_calls':0,'maximum_matrix_elements':0}

    def nearest(self,query,*,excluded_image=None):
        t=self.torch;nearest=t.full((len(query),),float('inf'),dtype=t.float32,device=self.device)
        if tuple(query.shape)!=(1600,1024) or query.dtype!=t.float32:
            raise ValueError('patchcore_tiled_full1600_fp32_query_required')
        for start in range(0,len(self.selected),SUPPORT_ROWS):
            self.monitor();support=self.values[start:start+SUPPORT_ROWS]
            if excluded_image is not None:
                keep=[i for i,index in enumerate(self.selected[start:start+SUPPORT_ROWS]) if index//1600!=excluded_image]
                if not keep:continue
                support=support[keep]
            for offset in range(0,len(query),QUERY_ROWS):
                self.monitor();q=query[offset:offset+QUERY_ROWS]
                distances=matrix_distances(q,support,torch=t,diagnostic=self.diagnostic)
                nearest[offset:offset+len(q)]=t.minimum(nearest[offset:offset+len(q)],distances.min(dim=1).values)
        if not bool(t.isfinite(nearest).all().item()):raise ValueError('patchcore_tiled_finite_complete_nn_required')
        return nearest


def image_raw(features,row,bank,*,torch,excluded_image=None,monitor=lambda:None):
    """Every native-tile query, original pixel max fusion, then8×8 original cell means."""
    import numpy as np
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    canvas=np.full((row['height'],row['width']),-np.inf,dtype=np.float32);scores=[];seen=[]
    for tile,value in features.tiles(row):
        monitor();nearest=bank.nearest(value,excluded_image=excluded_image)
        scores.append(number(float(nearest.max().item()),nonnegative=True));seen.append(tile)
        score=torch.nn.functional.interpolate(nearest.reshape(1,1,40,40),size=(320,320),mode='bilinear',align_corners=False)
        smoothed=gaussian_filter(score[0,0].cpu().numpy(),sigma=4)
        restored=np.asarray(Image.fromarray(smoothed.astype(np.float32),mode='F').resize((tile.width,tile.height),Image.Resampling.BILINEAR))
        fuse_tile(canvas,tile,restored,np=np)
    if tuple(seen)!=native_tiles(row['width'],row['height'],features.recipe) or not bool(np.isfinite(canvas).all()):
        raise ValueError('patchcore_tiled_complete_original_coverage_required')
    grid=canvas.reshape(row['height']//8,8,row['width']//8,8).mean(axis=(1,3),dtype=np.float32)
    return {'image_sha256':row['image_sha256'],'image_score':max(scores),'tile_scores':scores,'score_grid':grid.tolist()}


def fuse_tile(canvas,tile,restored,*,np):
    """Actual overlap rule with an injectable array backend for pure fixtures."""
    if (tuple(canvas.shape)!=(2048,2448) or tuple(restored.shape)!=(tile.height,tile.width)
            or tile not in native_tiles(2448,2048,TiledRecipe(tile_size=tile.width))):
        raise ValueError('patchcore_tiled_original_fusion_geometry_changed')
    target=canvas[tile.y:tile.y+tile.height,tile.x:tile.x+tile.width]
    np.maximum(target,restored,out=target)


@dataclass(frozen=True)
class ThresholdRule:
    version:str=THRESHOLD_SOURCE
    image_quantile_numerator:int=99
    image_quantile_denominator:int=100
    region_quantile_numerator:int=995
    region_quantile_denominator:int=1000
    estimator:str='nearest_rank_ceil_n_times_q'
    region_distribution:str='all499_normal_all_native_tiles_original_pixel_max_cell8_grid'
    coreset_fit_scope:str='all499_normal_images_seedfixed1600_precoreset_patches_including_query_photo'
    tile_size:int=1024
    independent_leave_one_image_out_refits:bool=False
    score_normalization:str='none'
    calibration_qualified:bool=False
    test_used:bool=False
    dev_used_for_selection:bool=False
    def __post_init__(self):
        if type(self.tile_size) is not int or self.tile_size not in (512,1024) or any(type(getattr(self,k)) is not type(v.default) or getattr(self,k)!=v.default for k,v in self.__dataclass_fields__.items() if k!='tile_size'):
            raise ValueError('patchcore_tiled_new_threshold_requires_review')
    @property
    def fingerprint(self):return digest(asdict(self))


def validate_request_set(value):
    from .adapters.patchcore_worker import _validate_fit_request
    if (type(value) is not dict or set(value)!={'schema_version','fit','dev','normal_membership_sha256','dev_membership_sha256','threshold_rule'}
            or type(value['schema_version']) is not int or value['schema_version']!=1):
        raise ValueError('patchcore_tiled_exact_request_schema_required')
    _validate_fit_request(value['fit']);fit=value['fit']['samples'];batches=value['dev']
    if type(batches) is not list or len(batches)!=25:raise ValueError('patchcore_tiled_all25_dev_batches_required')
    for batch in batches:validate_request(batch)
    dev=[row for batch in batches for row in batch['samples']]
    fields=lambda rows:[{k:r[k] for k in ('sample_id','image_sha256','decoded_pixel_sha256','width','height')} for r in rows]
    rule=ThresholdRule(tile_size=value['threshold_rule'].get('tile_size'))
    if (len(dev)!=175 or len({r['sample_id'] for r in dev})!=175 or {r['sample_id'] for r in fit}&{r['sample_id'] for r in dev}
            or any([r['sample_id'] for r in rows]!=sorted(r['sample_id'] for r in rows) for rows in (fit,dev))
            or digest(fields(fit))!=value['normal_membership_sha256'] or digest(fields(dev))!=value['dev_membership_sha256']
            or value['threshold_rule']!=asdict(rule)):
        raise ValueError('patchcore_tiled_original_memberships_required')
    for row in fit+dev:native_tiles(row['width'],row['height'],TiledRecipe(tile_size=rule.tile_size))
    return value


def fit_threshold(features,bank,fit,output,*,torch,monitor,progress):
    import struct
    from .dfine_training import file_hash
    output=Path(output);rule=ThresholdRule(tile_size=features.recipe.tile_size);scores=[];count=0;spool=output/'normal-score-grid.f32'
    with spool.open('xb') as out,torch.inference_mode():
        for index,row in enumerate(fit['samples']):
            monitor();raw=image_raw(features,row,bank,torch=torch,excluded_image=index,monitor=monitor)
            flat=[v for line in raw['score_grid'] for v in line]
            out.write(struct.pack('<%df'%len(flat),*flat));count+=len(flat)
            scores.append({'sample_id':row['sample_id'],'image_score':raw['image_score'],
                'excluded_bank_rows':sum(v//1600==index for v in bank.selected)})
            progress('threshold_normal_all_native_tiles',index+1,499)
    return {'schema_version':1,'source':THRESHOLD_SOURCE,'rule':asdict(rule),'rule_sha256':rule.fingerprint,
        'recipe_sha256':features.recipe.fingerprint,'score_kind':SCORE_KIND,'normalization':'none',
        'bank_sha256':file_hash(output/'bank.f32'),'dataset_manifest_sha256':DATASET_SHA256,
        'normal_membership_sha256':digest([{k:r[k] for k in ('sample_id','image_sha256','decoded_pixel_sha256','width','height')} for r in fit['samples']]),
        'image_threshold':quantile([r['image_score'] for r in scores],99,100),
        'region_threshold':quantile_f32(spool,995,1000,expected_count=count,monitor=monitor),
        'image_scores':scores,'image_score_count':499,'region_score_count':count,'same_image_support_excluded':True,
        'all499_images_influenced_coreset_selection':True,'independent_leave_one_image_out_refits':False,
        'dev_labels_used':False,'test_used':False,'calibration_qualified':False,'separate_calibration_used':False,
        'final_qualified':False,'confidence':None,'normal_grid_spool_sha256':file_hash(spool)}


@dataclass(frozen=True)
class TrainThresholdPolicy:
    selection_evidence:object
    image_threshold:float
    region_threshold:float
    source:str=THRESHOLD_SOURCE
    def verify(self):
        v=read_pin(self.selection_evidence,limit=1024**2)
        rule=ThresholdRule(tile_size=v.get('rule',{}).get('tile_size'))
        if (self.source!=THRESHOLD_SOURCE or v.get('source')!=self.source or v.get('rule')!=asdict(rule)
                or v.get('rule_sha256')!=rule.fingerprint or v.get('recipe_sha256')!=TiledRecipe(tile_size=rule.tile_size).fingerprint
                or v.get('dataset_manifest_sha256')!=DATASET_SHA256 or v.get('score_kind')!=SCORE_KIND or v.get('normalization')!='none'
                or v.get('image_threshold')!=number(self.image_threshold,nonnegative=True)
                or v.get('region_threshold')!=number(self.region_threshold,nonnegative=True)
                or v.get('image_score_count')!=499 or len(v.get('image_scores',[]))!=499
                or any(v.get(k) is not True for k in ('same_image_support_excluded','all499_images_influenced_coreset_selection'))
                or any(v.get(k) is not False for k in ('independent_leave_one_image_out_refits','dev_labels_used','test_used','calibration_qualified','separate_calibration_used','final_qualified'))
                or v.get('confidence','missing') is not None
                or quantile([r['image_score'] for r in v['image_scores']],99,100)!=self.image_threshold):
            raise ValueError('patchcore_tiled_frozen_train_threshold_required')
        return v


def predictions_from_result(result,request,policy,*,bank_sha256,common_top5=False):
    from .evaluation import EvaluationPrediction
    threshold=policy.verify();validate_request(request)
    recipe=TiledRecipe(tile_size=threshold['rule']['tile_size'])
    fields={'schema_version','recipe_sha256','bank_sha256','source_labels_supplied_to_model','score_kind','normalization','samples'}
    if (type(result) is not dict or set(result)!=fields or type(result['schema_version']) is not int or result['schema_version']!=1
            or result['recipe_sha256']!=recipe.fingerprint or result['bank_sha256']!=bank_sha256 or threshold['bank_sha256']!=bank_sha256
            or result['source_labels_supplied_to_model'] is not False or result['score_kind']!=SCORE_KIND or result['normalization']!='none'
            or type(common_top5) is not bool):raise ValueError('patchcore_tiled_exact_raw_result_required')
    expected={r['sample_id']:r for r in request['samples']}
    if type(result['samples']) is not dict or set(result['samples'])!=set(expected):raise ValueError('patchcore_tiled_complete_batch_required')
    output={}
    for identity,row in result['samples'].items():
        source=expected[identity]
        if (type(row) is not dict or set(row)!={'image_sha256','image_score','tile_scores','score_grid'}
                or row['image_sha256']!=source['image_sha256'] or type(row['tile_scores']) is not list or len(row['tile_scores'])!=recipe.tiles_per_photo
                or number(row['image_score'],nonnegative=True)!=max(number(v,nonnegative=True) for v in row['tile_scores'])):
            raise ValueError('patchcore_tiled_all12_native_scores_required')
        regions=connected_regions(row['score_grid'],source['width'],source['height'],policy.region_threshold)
        positive=row['image_score']>=policy.image_threshold
        output[identity]=EvaluationPrediction(image_defective=positive,
            boxes=tuple(r['box'] for r in (regions[:5] if common_top5 else regions)) if positive else ())
    return output
