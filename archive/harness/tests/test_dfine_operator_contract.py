"""One-image role/binding syntax only; no executor or receipt trust claim."""
from copy import deepcopy
from uuid import uuid4
import pytest
from mnc_harness import dfine_operator_contract as contract


@pytest.fixture
def requested():
    job=str(uuid4());sample={'sample_id':'a'*64,'image_path':contract.ROOT+'/'+job+'/input/'+'a'*64+'.image',
        'image_sha256':'b'*64,'decoded_pixel_sha256':'c'*64,'width':1024,'height':768}
    context={'job_id':job,'inspection_id':str(uuid4()),'expected_revision':1,'store_binding_sha256':'d'*64,
        'catalog_sha256':'e'*64,'source_product_family':contract.SOURCE_FAMILY,'operator_product_family':contract.OPERATOR_FAMILY,
        'model_id':'dfine-x','model_version':'f'*64,'checkpoint_sha256':'f'*64,'inference_policy_sha256':'1'*64,'request_nonce':str(uuid4())}
    return {'schema_version':1,'role':contract.ROLE,'samples':[sample],'operator_context':context}


def receipt(request):
    c=request['operator_context'];job=c['job_id']
    return {'schema_version':1,'purpose':'dfine_operator_execution_receipt_v1','backend':contract.BACKEND,'role':contract.ROLE,
        'job_id':job,'request_sha256':contract.digest(request),'registration_sha256':'2'*64,'result_sha256':'3'*64,
        'operator_context':deepcopy(c),'image':{k:v for k,v in request['samples'][0].items() if k not in ('image_path','sample_id')},
        'model_sha256':c['checkpoint_sha256'],'runtime_sha256':'4'*64,'inference_policy_sha256':c['inference_policy_sha256'],
        'source_profile_sha256':'5'*64,'evidence':{k:{'path':contract.ROOT+'/'+job+'/'+k+'.json','sha256':'6'*64}
            for k in ('guard_receipt','post_exit_audit','runtime_postexit')},'state':'succeeded_and_cleanup_verified',
        'cleanup_verified':True,'confidence':None,'calibration':None,'factory_qualified':False}


def test_operator_role_stays_operator_and_no_gt_fields_exist(requested):
    before=deepcopy(requested)
    assert contract.validate_operator_request(requested) is requested
    value=receipt(requested);assert contract.validate_operator_receipt(value,requested) is value
    assert requested==before and value['role']==contract.ROLE and 'DEV' not in contract.canonical(requested).decode()


@pytest.mark.parametrize('mutation',['dev','train','gt','two','revision_bool','foreign_job','path','dimensions','pixels','catalog','family','missing','image_label'])
def test_request_rejects_relabel_scope_and_binding_errors(requested,mutation):
    if mutation=='dev':requested['role']='DEV_INPUTS_ONLY'
    if mutation=='train':requested['role']='TRAIN'
    if mutation=='gt':requested['ground_truth']=[]
    if mutation=='two':requested['samples']*=2
    if mutation=='revision_bool':requested['operator_context']['expected_revision']=True
    if mutation=='foreign_job':requested['operator_context']['job_id']=str(uuid4())
    if mutation=='path':requested['samples'][0]['image_path']='/tmp/foreign.image'
    if mutation=='dimensions':requested['samples'][0]['width']=True
    if mutation=='pixels':requested['samples'][0].update(width=8192,height=8192)
    if mutation=='catalog':requested['operator_context']['catalog_sha256']='missing'
    if mutation=='family':requested['operator_context']['operator_product_family']='bracket'
    if mutation=='missing':requested['operator_context'].pop('store_binding_sha256')
    if mutation=='image_label':requested['samples'][0]['is_defect']=False
    with pytest.raises(ValueError):contract.validate_operator_request(requested)


@pytest.mark.parametrize('mutation',['role','revision_bool','image_bool','result_sha','probability','factory','foreign_evidence','missing_evidence','contradiction','model'])
def test_receipt_is_strict_and_does_not_grant_factory_or_calibration(requested,mutation):
    value=receipt(requested)
    if mutation=='role':value['role']='DEV_INPUTS_ONLY'
    if mutation=='revision_bool':value['operator_context']['expected_revision']=True
    if mutation=='image_bool':value['image']['width']=True
    if mutation=='result_sha':value['result_sha256']='unknown'
    if mutation=='probability':value['confidence']=0.
    if mutation=='factory':value['factory_qualified']=True
    if mutation=='foreign_evidence':value['evidence']['guard_receipt']['path']='/tmp/foreign/receipt.json'
    if mutation=='missing_evidence':value['evidence'].pop('runtime_postexit')
    if mutation=='contradiction':value['cleanup_verified']=None
    if mutation=='model':value['model_sha256']='0'*64
    with pytest.raises(ValueError):contract.validate_operator_receipt(value,requested)


@pytest.mark.parametrize('suffix',['../foreign/receipt.json','sub/../receipt.json','./receipt.json','sub//receipt.json',
    'sub\\receipt.json','receipt.json\x00','sub/./receipt.json'])
def test_receipt_paths_reject_lexical_aliases_even_inside_prefix(requested,suffix):
    value=receipt(requested);value['evidence']['guard_receipt']['path']=contract.ROOT+'/'+value['job_id']+'/'+suffix
    with pytest.raises(ValueError,match='evidence_path_invalid'):contract.validate_operator_receipt(value,requested)
