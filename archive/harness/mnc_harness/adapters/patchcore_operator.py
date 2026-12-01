"""One native operator-photo projection; raw anomaly distances stay internal."""
from __future__ import annotations
from types import FunctionType
from pathlib import Path
import hashlib

from ..local_operator_wire import validate_request
from ..contracts import Box,Finding
from ..model_port import AnalysisOutput,ModelRegistration

CORE_SHA='3e476f877bb26fc67e47e4929d0f0a102f5630de5eabcff6b7f3c628ac2914c3'
NO_REGIONS={'ko':'의심 영역 미검출 · 검토 대기','vi':'Chưa phát hiện vùng nghi vấn · Chờ xem xét'}
SCOPE={'ko':'공개 알루미늄 다이캐스팅 표면 범위 · 작업자 검토 대기',
       'vi':'Phạm vi bề mặt nhôm đúc áp lực công khai · Chờ người vận hành xem xét'}

def project(result,request,policy,*,bank_sha256,model):
    from .. import patchcore_tiled as core
    if hashlib.sha256(Path(core.__file__).read_bytes()).hexdigest()!=CORE_SHA:
        raise ValueError('local_operator_frozen_projection_changed')
    validate_request(request)
    c=request['operator_context']
    if (type(model) is not ModelRegistration or model.role!='candidate'
            or (model.model_id,model.model_version)!=(c['model_id'],c['model_version'])):
        raise ValueError('local_operator_model_projection_changed')
    original=core.predictions_from_result
    # Only the role validator is rebound. Original native100 mathematics and
    # source coordinates are identical; neither request nor raw result mutates.
    namespace={**original.__globals__,'validate_request':validate_request}
    projected=FunctionType(original.__code__,namespace,original.__name__,original.__defaults__,original.__closure__)
    projected.__kwdefaults__=original.__kwdefaults__
    values=projected(result,request,policy,bank_sha256=bank_sha256,common_top5=False)
    boxes=values[request['samples'][0]['sample_id']].boxes
    return AnalysisOutput(model_id=model.model_id,model_version=model.model_version,findings=[
        Finding(id='surface-region-%03d'%(i+1),box=Box(**b.model_dump()),defect_type='other',origin='model',confidence=None)
        for i,b in enumerate(boxes)])
