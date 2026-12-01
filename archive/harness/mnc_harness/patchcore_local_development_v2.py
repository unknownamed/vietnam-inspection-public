"""Whole320 single-bank development contract and bounded distance helpers.

No package/model import at module load. This is exposed DEV engineering, not
probability calibration, independent validation or an operator release.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
from pathlib import Path
import struct

from .dfine_training import canonical, digest
from .patchcore import (DATASET_SHA256, SCORE_KIND, PatchcoreRecipe, number,
                        read_pin, validate_request)


THRESHOLD_SOURCE = 'TRAIN499_same_image_support_excluded_raw_quantiles_v1'
FEATURES_PER_IMAGE = 1600
RUNTIME_SECONDS = 14400
DISK_RESERVE = 16 * 1024**3
QUERY_ROWS = 8
SUPPORT_ROWS = 256
MEMORY_PROFILE = 'direct_fp32_squared_l2_query8_support256_v2'


@dataclass(frozen=True)
class ThresholdRule:
    version: str = THRESHOLD_SOURCE
    image_quantile_numerator: int = 99
    image_quantile_denominator: int = 100
    region_quantile_numerator: int = 995
    region_quantile_denominator: int = 1000
    estimator: str = 'nearest_rank_ceil_n_times_q'
    region_distribution: str = 'all499_normal_same_image_support_excluded_restored_cell8_grid'
    coreset_fit_scope: str = 'all499_normal_images_including_each_query_image'
    independent_leave_one_image_out_refits: bool = False
    score_normalization: str = 'none'
    calibration_qualified: bool = False
    test_used: bool = False
    dev_used_for_selection: bool = False

    def __post_init__(self):
        if any(type(getattr(self,k)) is not type(v.default) or getattr(self,k)!=v.default
               for k,v in self.__dataclass_fields__.items()):
            raise ValueError('patchcore_pipeline_new_threshold_rule_requires_review')

    @property
    def fingerprint(self):return digest(asdict(self))


def rank(count, numerator, denominator):
    if (type(count) is not int or count<1 or type(numerator) is not int
            or type(denominator) is not int or not 0<numerator<=denominator):
        raise ValueError('patchcore_pipeline_quantile_rank_invalid')
    return (count*numerator+denominator-1)//denominator


def quantile(values,numerator,denominator):
    ordered=sorted(number(v,nonnegative=True) for v in values)
    return ordered[rank(len(ordered),numerator,denominator)-1]


def quantile_f32(path,numerator,denominator,*,expected_count,monitor=lambda:None):
    """Exact nearest rank of nonnegative finite FP32 values, bounded 1MiB.

    Positive IEEE754 bit order equals numeric order. Four radix passes retain
    only 256 counters; no memmap full copy, sort-sized RAM or approximation.
    """
    path=Path(path)
    if type(expected_count) is not int or expected_count<1 or path.stat().st_size!=expected_count*4:
        raise ValueError('patchcore_pipeline_threshold_spool_size_changed')
    selected=0;prefix=0;mask=0;target=rank(expected_count,numerator,denominator)
    for shift in (24,16,8,0):
        counts=[0]*256;observed=0
        with path.open('rb') as stream:
            while raw:=stream.read(1024**2):
                monitor()
                if len(raw)%4:raise ValueError('patchcore_pipeline_partial_float')
                for (bits,) in struct.iter_unpack('<I',raw):
                    if bits&0x80000000 or bits&0x7f800000==0x7f800000:
                        raise ValueError('patchcore_pipeline_threshold_nonfinite_or_negative')
                    observed+=1
                    if bits&mask==prefix:counts[(bits>>shift)&255]+=1
        if observed!=expected_count:raise ValueError('patchcore_pipeline_threshold_spool_count_changed')
        for bucket,count in enumerate(counts):
            if target<=count:selected=bucket;break
            target-=count
        else:raise ValueError('patchcore_pipeline_quantile_missing')
        prefix|=selected<<shift;mask|=255<<shift
    return struct.unpack('<f',struct.pack('<I',prefix))[0]


def support_excluded_reference(query,bank,selected_indices,image_index,*,per_image=FEATURES_PER_IMAGE):
    """Small scalar oracle. Exclusion covers ALL selected patches of image."""
    from .patchcore import nearest_squared
    if len(bank)!=len(selected_indices):raise ValueError('patchcore_pipeline_bank_index_count_changed')
    selected=[row for row,index in zip(bank,selected_indices) if index//per_image!=image_index]
    if not selected:raise ValueError('patchcore_pipeline_no_external_image_support')
    return [distance for distance,_ in nearest_squared(query,lambda:[selected])]


def validate_request_set(value):
    if type(value) is not dict or set(value)!={'schema_version','fit','dev','normal_membership_sha256','dev_membership_sha256','threshold_rule'} or type(value['schema_version']) is not int or value['schema_version']!=1:
        raise ValueError('patchcore_pipeline_request_schema_changed')
    from .adapters.patchcore_worker import _validate_fit_request
    _validate_fit_request(value['fit'])
    fit=value['fit']['samples'];dev=value['dev']
    if type(dev) is not list or len(dev)!=25:raise ValueError('patchcore_pipeline_exact25_dev_batches_required')
    for batch in dev:validate_request(batch)
    flat=[r for batch in dev for r in batch['samples']]
    fields=lambda rows:[{k:r[k] for k in ('sample_id','image_sha256','decoded_pixel_sha256','width','height')} for r in rows]
    if (len(flat)!=175 or len({r['sample_id'] for r in flat})!=175 or {r['sample_id'] for r in fit}&{r['sample_id'] for r in flat}
            or [r['sample_id'] for r in fit]!=sorted(r['sample_id'] for r in fit)
            or [r['sample_id'] for r in flat]!=sorted(r['sample_id'] for r in flat)
            or digest(fields(fit))!=value['normal_membership_sha256'] or digest(fields(flat))!=value['dev_membership_sha256']
            or value['threshold_rule']!=asdict(ThresholdRule())):
        raise ValueError('patchcore_pipeline_frozen_memberships_or_rule_changed')
    return value


def nearest_from_bank(query,bank_path,selected_indices,*,torch,device,monitor,excluded_image=None):
    """The frozen worker's exact squared-L2 math; bounded support256/query8 blocks.

    Optional TRAIN-only support exclusion does not refit the coreset. NumPy
    frombuffer avoids Python tuples for each 1MiB bank block.
    """
    import numpy as np
    nearest=torch.full((len(query),),float('inf'),device=device)
    with Path(bank_path).open('rb') as stream:
        start=0
        while raw:=stream.read(SUPPORT_ROWS*1024*4):
            monitor()
            if len(raw)%(1024*4):raise ValueError('patchcore_pipeline_bank_partial_row')
            cpu=np.frombuffer(raw,dtype='<f4').reshape(-1,1024)
            if excluded_image is not None:
                keep=[i for i,index in enumerate(selected_indices[start:start+len(cpu)]) if index//1600!=excluded_image]
                cpu=cpu[keep]
            start+=len(raw)//4096
            if not len(cpu):continue
            support=torch.tensor(cpu,dtype=torch.float32,device=device)
            for offset in range(0,len(query),QUERY_ROWS):
                monitor();q=query[offset:offset+QUERY_ROWS]
                distances=((q[:,None,:]-support[None,:,:])**2).sum(dim=-1)
                nearest[offset:offset+len(q)]=torch.minimum(nearest[offset:offset+len(q)],distances.min(dim=1).values)
    if start!=len(selected_indices) or not bool(torch.isfinite(nearest).all().item()):
        raise ValueError('patchcore_pipeline_complete_finite_bank_distances_required')
    return nearest


def restored_grid(nearest,row,*,torch):
    """Same interpolation/Gaussian/restoration/cell means as frozen predict_raw."""
    import numpy as np
    from scipy.ndimage import gaussian_filter
    from PIL import Image
    score=nearest.reshape(1,1,40,40)
    score=torch.nn.functional.interpolate(score,size=(320,320),mode='bilinear',align_corners=False)
    score=gaussian_filter(score[0,0].cpu().numpy(),sigma=4)
    restored=np.asarray(Image.fromarray(score.astype(np.float32),mode='F').resize(
        (row['width'],row['height']),Image.Resampling.BILINEAR))
    return np.asarray([[float(restored[y:min(y+8,row['height']),x:min(x+8,row['width'])].mean())
        for x in range(0,row['width'],8)] for y in range(0,row['height'],8)],dtype='<f4')


def fit_threshold(features_path,bank,fit,output,*,torch,device,monitor,progress):
    """TRAIN only: all499 bank fit, then same-image selected support excluded."""
    import numpy as np
    rule=ThresholdRule();rows=fit['samples'];output=Path(output)
    image_scores=[];count=0;spool=output/'normal-score-grid.f32'
    with Path(features_path).open('rb') as source,spool.open('xb') as out,torch.inference_mode():
        for index,row in enumerate(rows):
            monitor();raw=source.read(1600*1024*4)
            if len(raw)!=1600*1024*4:raise ValueError('patchcore_pipeline_feature_pool_truncated')
            query=torch.tensor(np.frombuffer(raw,dtype='<f4').reshape(1600,1024),device=device)
            nearest=nearest_from_bank(query,output/'bank.f32',bank['selected_indices'],torch=torch,device=device,monitor=monitor,excluded_image=index)
            score=number(float(nearest.max().item()),nonnegative=True);grid=restored_grid(nearest,row,torch=torch)
            out.write(grid.tobytes());count+=grid.size
            image_scores.append({'sample_id':row['sample_id'],'image_score':score,'excluded_bank_rows':sum(i//1600==index for i in bank['selected_indices'])})
            progress('threshold_normal',index+1,499)
        if source.read(1):raise ValueError('patchcore_pipeline_feature_pool_extra_rows')
    evidence={'schema_version':1,'source':THRESHOLD_SOURCE,'rule':asdict(rule),'rule_sha256':rule.fingerprint,
        'score_kind':SCORE_KIND,'normalization':'none','bank_sha256':bank['bank_sha256'],
        'dataset_manifest_sha256':DATASET_SHA256,'normal_membership_sha256':bank['normal_membership_sha256'],
        'image_threshold':quantile([r['image_score'] for r in image_scores],99,100),
        'region_threshold':quantile_f32(spool,995,1000,expected_count=count,monitor=monitor),
        'image_scores':image_scores,'image_score_count':499,'region_score_count':count,
        'same_image_support_excluded':True,'all499_images_influenced_coreset_selection':True,
        'independent_leave_one_image_out_refits':False,'dev_labels_used':False,'test_used':False,
        'calibration_qualified':False,'separate_calibration_used':False,'final_qualified':False,'confidence':None}
    return evidence


@dataclass(frozen=True)
class TrainThresholdPolicy:
    selection_evidence: object
    image_threshold: float
    region_threshold: float
    source: str = THRESHOLD_SOURCE

    def verify(self):
        value=read_pin(self.selection_evidence,limit=1024**2)
        if (self.source!=THRESHOLD_SOURCE or value.get('source')!=self.source or value.get('rule')!=asdict(ThresholdRule())
                or value.get('rule_sha256')!=ThresholdRule().fingerprint or value.get('dataset_manifest_sha256')!=DATASET_SHA256
                or value.get('score_kind')!=SCORE_KIND or value.get('normalization')!='none'
                or value.get('image_threshold')!=number(self.image_threshold,nonnegative=True)
                or value.get('region_threshold')!=number(self.region_threshold,nonnegative=True)
                or value.get('image_score_count')!=499 or len(value.get('image_scores',[]))!=499
                or value.get('same_image_support_excluded') is not True or value.get('all499_images_influenced_coreset_selection') is not True
                or any(value.get(k) is not False for k in ('independent_leave_one_image_out_refits','dev_labels_used','test_used','calibration_qualified','separate_calibration_used','final_qualified'))
                or value.get('confidence','missing') is not None):
            raise ValueError('patchcore_pipeline_train_threshold_evidence_changed')
        if quantile([r['image_score'] for r in value['image_scores']],99,100)!=self.image_threshold:
            raise ValueError('patchcore_pipeline_image_quantile_changed')
        return value
