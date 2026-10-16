"""One-image operator wire contract. Syntax is not execution/qualification proof.

Pure standard library. OPERATOR_INPUTS_ONLY remains the role throughout the
request, execution receipt and Store commit. No DEV/GT translation is allowed.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import PurePosixPath
import re
from uuid import UUID

ROLE='OPERATOR_INPUTS_ONLY'
ROOT='/tmp/mnc-harness-1015'
SOURCE_FAMILY='public_aluminum_hpdc_surface_proxy'
OPERATOR_FAMILY='public_aluminum_hpdc_validation'
BACKEND='dfine_cuda_operator_one_image_v1'
CONTEXT_FIELDS=frozenset({'job_id','inspection_id','expected_revision','store_binding_sha256','catalog_sha256',
    'source_product_family','operator_product_family','model_id','model_version','checkpoint_sha256',
    'inference_policy_sha256','request_nonce'})
SAMPLE_FIELDS=frozenset({'sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'})
SHA=re.compile(r'[0-9a-f]{64}\Z')


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def sha(value):
    return type(value) is str and SHA.fullmatch(value) is not None


def uuid(value):
    try:return type(value) is str and str(UUID(value))==value
    except (ValueError,AttributeError,TypeError):return False


def integer(value,minimum=0,maximum=2**63-1):
    return type(value) is int and minimum<=value<=maximum


def validate_operator_context(value):
    if type(value) is not dict or set(value)!=CONTEXT_FIELDS:
        raise ValueError('dfine_operator_context_schema_invalid')
    if (not all(uuid(value[k]) for k in ('job_id','inspection_id','request_nonce'))
            or not integer(value['expected_revision'],1)
            or not all(sha(value[k]) for k in ('store_binding_sha256','catalog_sha256','checkpoint_sha256','inference_policy_sha256'))
            or value['source_product_family']!=SOURCE_FAMILY or value['operator_product_family']!=OPERATOR_FAMILY
            or any(type(value[k]) is not str or not value[k].strip() or len(value[k])>120 for k in ('model_id','model_version'))):
        raise ValueError('dfine_operator_context_binding_invalid')
    return value


def validate_operator_request(value):
    if (type(value) is not dict or set(value)!={'schema_version','role','samples','operator_context'}
            or type(value['schema_version']) is not int or value['schema_version']!=1 or value['role']!=ROLE
            or type(value['samples']) is not list or len(value['samples'])!=1):
        raise ValueError('dfine_operator_request_schema_invalid')
    context=validate_operator_context(value['operator_context']);sample=value['samples'][0]
    if (type(sample) is not dict or set(sample)!=SAMPLE_FIELDS
            or not all(sha(sample[k]) for k in ('sample_id','image_sha256','decoded_pixel_sha256'))
            or not integer(sample['width'],1,8192) or not integer(sample['height'],1,8192)
            or sample['width']*sample['height']>20_000_000
            or type(sample['image_path']) is not str):
        raise ValueError('dfine_operator_sample_schema_invalid')
    expected=ROOT+'/'+context['job_id']+'/input/'+sample['sample_id']+'.image'
    if sample['image_path']!=expected or str(PurePosixPath(sample['image_path']))!=expected:
        raise ValueError('dfine_operator_owned_opaque_image_required')
    return value


def validate_operator_receipt(value,request):
    """Strict receipt syntax; caller still MUST verify actual guard evidence."""
    validate_operator_request(request)
    fields={'schema_version','purpose','backend','role','job_id','request_sha256','registration_sha256',
        'result_sha256','operator_context','image','model_sha256','runtime_sha256','inference_policy_sha256',
        'source_profile_sha256','evidence','state','cleanup_verified','confidence','calibration','factory_qualified'}
    if (type(value) is not dict or set(value)!=fields or type(value['schema_version']) is not int or value['schema_version']!=1
            or value['purpose']!='dfine_operator_execution_receipt_v1' or value['backend']!=BACKEND or value['role']!=ROLE
            or value['job_id']!=request['operator_context']['job_id'] or canonical(value['operator_context'])!=canonical(request['operator_context'])
            or value['request_sha256']!=digest(request) or value['model_sha256']!=request['operator_context']['checkpoint_sha256']
            or value['inference_policy_sha256']!=request['operator_context']['inference_policy_sha256']
            or canonical(value['image'])!=canonical({k:v for k,v in request['samples'][0].items() if k not in ('image_path','sample_id')})
            or not all(sha(value[k]) for k in ('request_sha256','registration_sha256','result_sha256','model_sha256',
                'runtime_sha256','inference_policy_sha256','source_profile_sha256'))
            or value['state'] not in ('succeeded_and_cleanup_verified','failed_and_cleanup_verified','cleanup_unverified')
            or value['cleanup_verified'] not in (True,False,None) or type(value['cleanup_verified']) not in (bool,type(None))
            or value['confidence'] is not None or value['calibration'] is not None or value['factory_qualified'] is not False):
        raise ValueError('dfine_operator_receipt_binding_invalid')
    if type(value['evidence']) is not dict or set(value['evidence'])!={'guard_receipt','post_exit_audit','runtime_postexit'}:
        raise ValueError('dfine_operator_receipt_evidence_missing')
    for pin in value['evidence'].values():
        if (type(pin) is not dict or set(pin)!={'path','sha256'} or type(pin['path']) is not str
                or not PurePosixPath(pin['path']).is_absolute() or not sha(pin['sha256'])
                or not pin['path'].startswith(ROOT+'/'+value['job_id']+'/')
                or str(PurePosixPath(pin['path']))!=pin['path'] or '\\' in pin['path'] or '\x00' in pin['path']
                or any(part in ('','.','..') for part in pin['path'][1:].split('/'))):
            raise ValueError('dfine_operator_receipt_evidence_path_invalid')
    if value['state'].endswith('_and_cleanup_verified') and value['cleanup_verified'] is not True:
        raise ValueError('dfine_operator_receipt_cleanup_contradiction')
    if value['state']=='cleanup_unverified' and value['cleanup_verified'] is True:
        raise ValueError('dfine_operator_receipt_cleanup_contradiction')
    return value
