"""Exact postprocessing reuse and operator-role preservation; no ML."""
from copy import deepcopy
import hashlib
import pytest

from mnc_harness import dfine_operator_projection as projection
from mnc_harness.dfine_training import TRAIN_CONTRACT_SHA256,global_nms,fixed_tiles
from mnc_harness.model_port import ModelRegistration
from test_dfine_operator_contract import requested
from test_dfine_evaluation import policy


def result(request):
    sample=request['samples'][0]
    raw=[{'bbox':[.1,.2,.5,.6],'score':.8,'source_class':0,'tile_index':0,'query_index':0}]
    return {'schema_version':1,'checkpoint_sha256':request['operator_context']['checkpoint_sha256'],
        'contract_sha256':TRAIN_CONTRACT_SHA256,'score_floor':.005,'global_nms_iou':.5,'global_top_k':100,
        'coordinate_system':'normalized_original_xyxy','scores_are_calibrated_probabilities':False,
        'samples':{sample['sample_id']:{'raw_detections':raw,'detections':global_nms(raw),
            'tile_count':len(fixed_tiles(sample['width'],sample['height'])),'image_sha256':sample['image_sha256']}},
        **projection.PRECISION}


def model():return ModelRegistration(model_id='dfine-x',model_version='f'*64,display_name='operator fixture')


def test_exact_c1_function_code_is_reused_with_only_strict_role_validator_namespace():
    original,operator=projection.native_projector()
    assert original.__code__ is operator.__code__
    assert original.__globals__ is not operator.__globals__
    changes={key for key in original.__globals__ if original.__globals__[key] is not operator.__globals__[key]}
    assert changes=={'validate_inference_request'}
    assert hashlib.sha256(projection.SCORER.read_bytes()).hexdigest()==projection.SCORER_SHA


def test_operator_role_and_native100_policy_preserved_without_confidence(requested):
    request_before=deepcopy(requested);raw=result(requested);raw_before=deepcopy(raw)
    output=projection.project_operator_result(raw,requested,policy(),model())
    assert requested==request_before and raw==raw_before and requested['role']=='OPERATOR_INPUTS_ONLY'
    assert output.findings[0].box.x==.1 and output.findings[0].box.width==.4
    assert output.findings[0].confidence is None and output.findings[0].defect_type=='other'


@pytest.mark.parametrize('mutation',['dev','confidence_bool','nan','class','nms','coords','policy','checkpoint','gt'])
def test_operator_rejects_role_precision_and_native_policy_tampering(requested,mutation):
    raw=result(requested);sample=raw['samples'][requested['samples'][0]['sample_id']];p=policy()
    if mutation=='dev':requested['role']='DEV_INPUTS_ONLY'
    if mutation=='confidence_bool':raw['effective_grad_scaler_scale']=True
    if mutation=='nan':sample['raw_detections'][0]['score']=float('nan')
    if mutation=='class':sample['raw_detections'][0]['source_class']=1
    if mutation=='nms':sample['detections']=[]
    if mutation=='coords':sample['raw_detections'][0]['bbox'][0]=-1
    if mutation=='policy':p['global_top_k']=5
    if mutation=='checkpoint':raw['checkpoint_sha256']='0'*64
    if mutation=='gt':requested['samples'][0]['boxes']=[]
    with pytest.raises(ValueError):projection.project_operator_result(raw,requested,p,model())


def test_empty_regions_remain_pending_interpretation_not_normal_probability(requested):
    raw=result(requested);s=raw['samples'][requested['samples'][0]['sample_id']];s.update(raw_detections=[],detections=[])
    output=projection.project_operator_result(raw,requested,policy(),model())
    assert output.findings==[] and 'confidence' not in output.model_dump()
