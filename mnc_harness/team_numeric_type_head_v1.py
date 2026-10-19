"""Source-only fixed numeric region-type head; no worker, image or model loader.

Explicit load binds one private JSON exported from a reviewed frozen artifact.
Input is an already-produced original FP32 region vector, never an image or a
replacement CPU feature mean. Results are internal unqualified coarse types;
no calibrated probability or physical cause is exposed to a user.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import stat

ROOT=Path(__file__).resolve().parents[1]
NUMERIC_PATH='qa-output/team-type-numeric-export-v1/type-numeric-v1.json'
NUMERIC_SHA='0b71f75e82119acdc706b2bdac69bf81c0e826255392ce78d7829cb8064e9cea'
NUMERIC_BYTES=59086
BLOB_SHA='e1f47e5e80bd80d7b4afe397f44e3b5ee66b178ec67a7f94858365a39da8173e'
PROFILE_SHA='c7e2271777e9fb5289e6073b34da82bcd3619199678a43ac1031cdcefb565163'
DIMENSIONS=392
CLASSES=(1,2,3)
UNKNOWN_GATE=0.5
TOP_KEYS={'schema_version','state','source','fixed_profile_sha256','feature_contract','numeric_storage','parameters','limitations','activity','created_UTC'}
PARAMETER_KEYS={'mean','scale','classes','coef','intercept','observed_n_iter'}


def require(value,code):
    if value is not True:raise ValueError('team_numeric_type_'+code)


def _unique(pairs):
    result={}
    for key,value in pairs:
        require(key not in result,'duplicate_JSON_key');result[key]=value
    return result


def _fixed_raw():
    file=ROOT/NUMERIC_PATH
    require(file.resolve()==file.absolute(),'fixed_canonical_path')
    def stable(s):
        return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,getattr(s,'st_file_attributes',0))
    before=file.stat()
    with file.open('rb') as f:
        first=os.fstat(f.fileno());raw=f.read(NUMERIC_BYTES+1);last=os.fstat(f.fileno())
    after=file.stat()
    require(stat.S_ISREG(first.st_mode) and stat.S_ISREG(before.st_mode)
        and not(getattr(first,'st_file_attributes',0)&0x400) and not(getattr(before,'st_file_attributes',0)&0x400)
        and stable(before)==stable(after) and stable(first)==stable(last)
        and (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(first.st_dev,first.st_ino,first.st_size,first.st_mtime_ns)
        and len(raw)==NUMERIC_BYTES and hashlib.sha256(raw).hexdigest()==NUMERIC_SHA,'numeric_pin_FD_identity')
    return raw


def _vector(value,length,positive=False):
    require(type(value) is list and len(value)==length,'parameter_dimensions')
    require(all(type(v) in (int,float) and math.isfinite(v) and (not positive or v>0) for v in value),'parameter_finite_scale')


def decode_registered(raw):
    """Exact pin plus closed schema. Does not deserialize an estimator."""
    require(type(raw) is bytes and len(raw)==NUMERIC_BYTES and hashlib.sha256(raw).hexdigest()==NUMERIC_SHA,'exact_numeric_export')
    value=json.loads(raw,object_pairs_hook=_unique,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_JSON')))
    require(type(value) is dict and set(value)==TOP_KEYS and type(value['schema_version']) is int and value['schema_version']==1
        and value['state']=='NUMERIC_EXPORT_ONLY_NOT_PRODUCT_OR_PREDICTION_QUALIFIED','export_schema')
    require(value['source']==dict(sha256=BLOB_SHA,bytes=20209,provenance='existing_pinned_Drive_download_not_provider_checksum_or_exact_producing_run')
        and value['fixed_profile_sha256']==PROFILE_SHA,'source_provenance')
    require(value['feature_contract']==dict(dimensions=392,order='mean_L2_patch384_then_shape8',source_region_vector_dtype='float32',preprocessing_equivalence='not_yet_executed; preserve float32 in-place scaler rounding before float64 linear math')
        and value['numeric_storage']==dict(dtype='JSON_finite_numbers_from_fixed_LE_float64_int64_spans',coef_order='C_row_major'),'feature_order')
    p=value['parameters'];require(type(p) is dict and set(p)==PARAMETER_KEYS,'parameter_keys')
    _vector(p['mean'],392);_vector(p['scale'],392,True);_vector(p['intercept'],3)
    require(type(p['coef']) is list and len(p['coef'])==3,'coefficient_rows')
    for row in p['coef']:_vector(row,392)
    require(p['classes']==[1,2,3] and all(type(x) is int for x in p['classes'])
        and type(p['observed_n_iter']) is int and 1<=p['observed_n_iter']<=1_000_000,'class_order')
    require(value['limitations']==dict(provider_checksum=None,exact_producing_run=None,automatic_predicted_component_type_qualification=None,calibrated_probability=None,physical_cause=None,raw_code3='coarse_group_includes_discoloration_and_ink_not_proof_of_contamination',TRAIN_val_eval_exposure='preserved_source_metadata_roles; not_independent_FINAL'),'qualification_limits')
    require(value['activity']==dict(pickle_joblib_deserialization=0,training=0,model_predictions=0,CAL_GT_scores=0,service_or_model_changes=0,differing_blob_rejected=True),'export_activity')
    return p


def _arrays(parameters):
    # Lazy numerical dependency only. Module import performs no model/data IO.
    import numpy as np
    result={name:np.array(parameters[name],dtype=np.float64,copy=True,order='C') for name in ('mean','scale','coef','intercept')}
    require(result['mean'].shape==result['scale'].shape==(392,) and result['coef'].shape==(3,392) and result['intercept'].shape==(3,)
        and all(bool(np.isfinite(v).all()) for v in result.values()) and bool((result['scale']>0).all()),'array_contract')
    for value in result.values():value.setflags(write=False)
    return result


def _scores(vector,parameters):
    """Pure numeric kernel. Private fixture hook is not a model-input API."""
    import numpy as np
    require(type(vector) is np.ndarray and vector.dtype==np.dtype('float32') and vector.shape==(392,) and bool(np.isfinite(vector).all()),'original_FP32_vector392')
    # Keep sklearn's original two float32 in-place rounding boundaries, then
    # its 1x392 float32 @ 392x3 float64 decision/softmax path. Never fit/cast a
    # source feature vector or calculate the first384-feature mean here.
    x=np.array(vector.reshape(1,392),dtype=np.float32,copy=True,order='C')
    with np.errstate(over='raise',invalid='raise',divide='raise'):
        x-=parameters['mean']
        x/=parameters['scale']
        require(bool(np.isfinite(x).all()),'scaled_finite')
        decision=x@parameters['coef'].T+parameters['intercept']
        require(bool(np.isfinite(decision).all()),'decision_finite')
        probability=decision.copy()
        probability-=np.max(probability,axis=1).reshape(-1,1)
        # Underflow of a losing class to zero is ordinary stable softmax.
        with np.errstate(under='ignore'):np.exp(probability,out=probability)
        probability/=np.sum(probability,axis=1).reshape(-1,1)
    require(bool(np.isfinite(probability).all()),'softmax_finite')
    return x[0],decision[0],probability[0]


def _decision(probability):
    import numpy as np
    require(type(probability) is np.ndarray and probability.dtype==np.dtype('float64') and probability.shape==(3,)
        and bool(np.isfinite(probability).all()) and bool((probability>=0).all()) and bool((probability<=1).all()),'internal_probability_contract')
    j=int(probability.argmax());peak=float(probability[j])
    return dict(internal_class_order=list(CLASSES),internal_argmax_class=CLASSES[j],internal_type_prob=peak,
        internal_type_probabilities=[float(v) for v in probability],internal_code=CLASSES[j] if peak>=UNKNOWN_GATE else 0,
        code3_scope='coarse_group_includes_discoloration_and_ink_not_physical_contamination_or_cause',
        user_probability=None,type_qualification=None,confirmed_physical_cause=None,
        state='INTERNAL_NUMERIC_TYPE_CANDIDATE_NOT_PRODUCT_QUALIFIED')


class RegisteredNumericTypeHead:
    """Explicit fixed-asset load. No path, threshold or arbitrary model knobs."""
    def __init__(self):
        self._parameters=_arrays(decode_registered(_fixed_raw()))

    def predict_internal(self,original_FP32_region_vector):
        _,_,probability=_scores(original_FP32_region_vector,self._parameters)
        return _decision(probability)
