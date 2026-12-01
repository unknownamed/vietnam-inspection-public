"""Strict local one-photo operator wire, independent of ML and product APIs."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
from uuid import UUID

ROLE='OPERATOR_INPUTS_ONLY'
SOURCE_FAMILY='public_aluminum_hpdc_surface_proxy'
OPERATOR_FAMILY='public_aluminum_hpdc_validation'
BACKEND='reviewed_local_patchcore_native512_one_photo_v1'
SHA=re.compile('[0-9a-f]{64}\\Z')
CONTEXT={'job_id','inspection_id','expected_revision','inspection_snapshot_sha256','store_binding_sha256',
    'catalog_sha256','registration_sha256','model_id','model_version','inference_policy_sha256','nonce'}
SAMPLE={'sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'}

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()

def digest(value):return hashlib.sha256(canonical(value)).hexdigest()

def sha(value):return type(value) is str and SHA.fullmatch(value) is not None

def uuid(value):
    try:return type(value) is str and str(UUID(value))==value
    except (ValueError,TypeError,AttributeError):return False

def validate_request(value, *, cwd=None):
    if (type(value) is not dict or set(value)!={'schema_version','role','operator_context','samples'}
            or type(value['schema_version']) is not int or value['schema_version']!=1 or value['role']!=ROLE
            or type(value['samples']) is not list or len(value['samples'])!=1):
        raise ValueError('local_operator_one_photo_role_required')
    c=value['operator_context'];s=value['samples'][0]
    if (type(c) is not dict or set(c)!=CONTEXT or any(not uuid(c[k]) for k in ('job_id','inspection_id','nonce'))
            or type(c['expected_revision']) is not int or c['expected_revision']<1
            or any(not sha(c[k]) for k in ('inspection_snapshot_sha256','store_binding_sha256','catalog_sha256',
                'registration_sha256','model_version','inference_policy_sha256'))
            or type(c['model_id']) is not str or not 0<len(c['model_id'])<=120):
        raise ValueError('local_operator_context_binding_invalid')
    if (type(s) is not dict or set(s)!=SAMPLE or any(not sha(s[k]) for k in ('sample_id','image_sha256','decoded_pixel_sha256'))
            or type(s['width']) is not int or type(s['height']) is not int or (s['width'],s['height'])!=(2448,2048)
            or type(s['image_path']) is not str):
        raise ValueError('local_operator_native_photo_scope_required')
    expected=digest({'context':c,'image':{k:s[k] for k in ('image_sha256','decoded_pixel_sha256','width','height')}})
    if s['sample_id']!=expected:raise ValueError('local_operator_opaque_photo_binding_changed')
    path=Path(s['image_path'])
    if not path.is_absolute() or path.name!=s['sample_id']+'.image' or path.parent.name!='input' or path.parent.parent.name!=c['job_id']:
        raise ValueError('local_operator_owned_photo_path_required')
    if cwd is not None and path!=Path(cwd)/'input'/(s['sample_id']+'.image'):
        raise ValueError('local_operator_owned_photo_path_changed')
    return value
