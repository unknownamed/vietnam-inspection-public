"""Operator-role projection using the exact frozen native100 postprocessor.

The c1 function's code/AST is unmodified. Only its request validator is bound
to the stricter one-image operator schema in a separate globals dictionary.
Neither the actual request role nor raw result is rewritten into DEV evidence.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
import sys
from types import FunctionType,ModuleType

from .contracts import Box,Finding
from .dfine_operator_contract import validate_operator_request
from .model_port import AnalysisOutput,ModelRegistration

PROJECT=Path(__file__).resolve().parent.parent
SCORER=PROJECT/'mnc_harness/dfine_evaluation.py'
SCORER_SHA='c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'
GEOMETRY=PROJECT/'mnc_harness/dfine_training.py'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
PRECISION={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
    'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
    'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.}


def precision(value):
    for key,expected in PRECISION.items():
        actual=value.get(key)
        if type(expected) is float:
            valid=type(actual) in (int,float) and math.isfinite(actual) and actual==expected
        else:valid=type(actual) is type(expected) and actual==expected
        if not valid:raise ValueError('dfine_operator_precision_changed')


def native_projector():
    """Verified-raw module compilation, no import/load of a model or runtime."""
    raw=SCORER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SCORER_SHA or hashlib.sha256(GEOMETRY.read_bytes()).hexdigest()!=GEOMETRY_SHA:
        raise ValueError('dfine_operator_frozen_postprocessing_changed')
    name='mnc_harness._verified_operator_native100';module=ModuleType(name)
    module.__file__=str(SCORER);module.__package__='mnc_harness';sys.modules[name]=module
    exec(compile(raw,str(SCORER),'exec'),module.__dict__)
    original=module.predictions_from_dfine_result
    namespace={**module.__dict__,'validate_inference_request':validate_operator_request}
    projected=FunctionType(original.__code__,namespace,original.__name__,original.__defaults__,original.__closure__)
    projected.__kwdefaults__=original.__kwdefaults__
    return original,projected


def project_operator_result(result,request,policy,model):
    validate_operator_request(request)
    if (type(model) is not ModelRegistration or model.role!='candidate'
            or model.model_id!=request['operator_context']['model_id']
            or model.model_version!=request['operator_context']['checkpoint_sha256']
            or result.get('checkpoint_sha256')!=model.model_version):
        raise ValueError('dfine_operator_result_model_changed')
    precision(result)
    raw={key:value for key,value in result.items() if key not in PRECISION}
    original,projected=native_projector();values=projected(raw,request,policy,common_top5=False)
    selected=values[request['samples'][0]['sample_id']]
    findings=[Finding(id='dfine-region-%03d'%(index+1),box=Box(**box.model_dump()),defect_type='other',
        origin='model',confidence=None) for index,box in enumerate(selected.boxes)]
    return AnalysisOutput(model_id=model.model_id,model_version=model.model_version,findings=findings)
