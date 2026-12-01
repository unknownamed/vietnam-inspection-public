"""Stdlib input contract for one owned D-FINE operator ROI job.

This parses crop requests only. It does not read files, qualify a model, grant
execution access, validate OS receipts, or reinterpret operator input as DEV.
The parent owns the ROI-to-opaque-sample map and verifies bytes/pixels separately.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
from uuid import UUID

PROJECT = Path(__file__).resolve().parents[1]
INPUT_ROOT = PROJECT / 'runtime/dfine-roi-operator-v1'
ROLE = 'OPERATOR_ROI_CROP_INPUTS_ONLY'
MAX_SAMPLES = 32
MAX_DIMENSION = 8192
MAX_TOTAL_PIXELS = 20_000_000
ROI_POLICY = {
    'schema_version': 1,
    'purpose': 'dfine_roi_development_review_native100_v1',
    'image_score_threshold': .3,
    'region_score_threshold': .1,
    'score_floor': .005,
    'nms_iou': .5,
    'max_detections': 100,
    'scores_are_calibrated_probabilities': False,
}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def require(value, code):
    if value is not True:
        raise ValueError('dfine_roi_' + code)


ROI_POLICY_SHA256 = digest(canonical(ROI_POLICY))


def _owned_root(value):
    try:
        raw = os.fspath(value)
    except TypeError:
        raise ValueError('dfine_roi_fixed_input_root_required') from None
    require(type(raw) is str and 0 < len(raw) <= 1024,
            'fixed_input_root_required')
    path = PureWindowsPath(raw)
    require(path.is_absolute() and re.fullmatch(r'[A-Za-z]:', path.drive) is not None
            and str(path) == raw and raw.isprintable()
            and all(part not in ('.', '..') and not part.endswith(('.', ' '))
                    for part in path.parts[1:]), 'fixed_input_root_required')
    return path


def validate_request(value, *, input_root=None):
    """Return the same validated dict; perform no filesystem or model calls.

    Paths use the parent's canonical native Windows spelling. input_root is
    trusted application configuration, never a field in the operator request.
    Formatted model pins alone carry no registration/qualification authority.
    """
    fields = {'schema_version', 'role', 'job_id', 'operator_request_sha256',
              'model_binding', 'samples'}
    require(type(value) is dict and set(value) == fields
            and type(value['schema_version']) is int and value['schema_version'] == 1
            and value['role'] == ROLE, 'operator_crop_role_required')
    job = value['job_id']
    try:
        valid_job = type(job) is str and str(UUID(job)) == job
    except (ValueError, AttributeError):
        valid_job = False
    require(valid_job and sha(value['operator_request_sha256']),
            'canonical_job_and_request_pin_required')
    model = value['model_binding']
    require(type(model) is dict and set(model) == {
        'model_id', 'model_sha256', 'policy_sha256', 'catalog_sha256'},
        'exact_model_binding_required')
    name = model['model_id']
    require(type(name) is str and 0 < len(name) <= 200 and name == name.strip()
            and name.isprintable()
            and all(sha(model[k]) for k in ('model_sha256', 'policy_sha256', 'catalog_sha256'))
            and model['policy_sha256'] == ROI_POLICY_SHA256,
            'model_and_reviewed_ROI_policy_pins_required')
    rows = value['samples']
    require(type(rows) is list and 1 <= len(rows) <= MAX_SAMPLES,
            'bounded_crop_samples_required')
    root = _owned_root(INPUT_ROOT if input_root is None else input_root)
    seen = set()
    pixels = 0
    for row in rows:
        require(type(row) is dict and set(row) == {
            'sample_id', 'image_path', 'image_sha256', 'decoded_pixel_sha256',
            'width', 'height'}, 'exact_opaque_crop_sample_required')
        identity = row['sample_id']
        require(sha(identity) and identity not in seen
                and sha(row['image_sha256']) and sha(row['decoded_pixel_sha256']),
                'unique_crop_and_image_pixel_pins_required')
        require(all(type(row[k]) is int and 1 <= row[k] <= MAX_DIMENSION
                    for k in ('width', 'height')), 'native_crop_dimensions_required')
        expected = str(root / job / 'input' / (identity + '.image'))
        require(type(row['image_path']) is str and row['image_path'] == expected,
                'exact_owned_opaque_crop_path_required')
        seen.add(identity)
        pixels += row['width'] * row['height']
        require(pixels <= MAX_TOTAL_PIXELS, 'total_native_crop_pixels_exceeded')
    return value
