"""Fixed public-development Surface profile; native fullframe only, no inference."""
from copy import deepcopy
from pathlib import Path
from types import FunctionType
import hashlib
import json
import math

from . import dino_surface_geometry_v1 as geometry
from .manual_roi import ModelBinding, ROIError, canonical, digest

ROOT = Path(__file__).resolve().parents[1]
BEST = 'configs/comparison/surface7b-location-best-v1.json'
MODEL = 'facebook/dinov3-vit7b16-pretrain-lvd1689m+Surface-GTweight200'
HEAD_SHA = 'af9a810eb301b9e3d9bce44fa2372979180b24646fa3fbda4ce72cdd5f856776'
BACKBONE_SHA = '4508c20eb6aa1bafe317f25aed47569d9f1ae30f0b03434931644d9219d33c45'
HEAD_STATE_SHA = '1f1523348d375a1e43bdf40494ebeba9c0a7a5cba78486286f3cffda7fcae404'
STATS_SHA = '9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3'
CUT = 8.82055950164795
PRODUCT = 'SURFACE2448-DEV'
SCOPE = 'Surface_public_development_native2448x2048_fullframe_native9'


def require(value, code):
    if value is not True:
        raise ROIError('surface_location_' + code)


def read_pin(path, expected=None, limit=8*1024**2):
    path = Path(path)
    path = path if path.is_absolute() else ROOT/path
    before = path.lstat()
    require(path.is_file() and not path.is_symlink() and before.st_nlink == 1
            and not getattr(before, 'st_file_attributes', 0) & 0x400 and 0 < before.st_size <= limit,
            'plain_bounded_source')
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            and (expected is None or hashlib.sha256(raw).hexdigest() == expected), 'source_changed')
    return raw


def profile(catalog_sha256):
    best = json.loads(read_pin(BEST))
    require(best['role'] == 'measured_experimental_Surface_location_best_not_product_registration'
            and best['checkpoint']['sha256'] == HEAD_SHA and best['checkpoint']['bytes'] == 1670558
            and best['score']['cutoff'] == CUT and best['score']['type'] is None
            and (best['score']['TP'], best['score']['FN'], best['score']['FP'], best['score']['TN']) == (3, 9, 0, 20)
            and best['score']['matched_instances'] == 2 and best['score']['predicted_boxes'] == 3,
            'fixed_measured_best_profile')
    policy = {'scope': SCOPE, 'native_size': [2448, 2048], 'fullframe_ROI_count': 1,
              'tile_grid': [list(v) for v in geometry.tile_grid()], 'patch_grid': [64, 64],
              'backbone_weight_bundle_sha256': BACKBONE_SHA, 'head_checkpoint_sha256': HEAD_SHA,
              'head_state_sha256': HEAD_STATE_SHA, 'statistics_sha256': STATS_SHA,
              'cutoff': CUT, 'rule': 'strict_greater_ties_normal',
              'location': 'original_signed_logit_8connected_native_patch_envelopes_no_NMS',
              'defect_type': None, 'confidence': None, 'factory_qualified': False}
    binding = ModelBinding(model_id=MODEL, model_sha256=digest({
        'backbone_weight_bundle_sha256': BACKBONE_SHA, 'head_checkpoint_sha256': HEAD_SHA}),
        policy_sha256=digest(policy), catalog_sha256=catalog_sha256)
    return binding, policy, deepcopy(best)


def require_native_request(request, binding):
    regions = request['regions']
    require(request['model_binding'] == binding.model_dump()
            and request['schema_version'] == 1 and request['role'] == 'OPERATOR_MANUAL_ROI_INPUTS_ONLY'
            and request['product_key'] == PRODUCT and request['product_family'] == 'other'
            and request['view'] == 'front' and request['inspection_ROIs_are_defect_GT'] is False
            and request['confidence'] is None
            and request['image']['width'] == 2448 and request['image']['height'] == 2048
            and len(regions) == 1 and all(type(regions[0][k]) is int and regions[0][k] == v
                for k, v in {'x': 0, 'y': 0, 'width': 2448, 'height': 2048}.items()),
            'confirmed_native2448x2048_fullframe_only')


def signed_components(tile_maps):
    """Clone the original geometry functions with only their scalar domain changed.

    This is the same private-namespace signed-logit adaptation as the original
    Surface score. The imported geometry module and its distance API stay intact.
    """
    def finite_logit(value):
        require(type(value) in (int, float) and math.isfinite(value), 'finite_signed_logit')
        return float(value)
    namespace = dict(vars(geometry), _distance=finite_logit)
    union = FunctionType(geometry.union_components.__code__, namespace, 'union_components')
    namespace['union_components'] = union
    components = FunctionType(geometry.components_from_maps.__code__, namespace, 'components_from_maps')
    value = components(tile_maps, CUT)
    require(len(value) <= 200, 'native_ROI_report_component_limit_no_truncation')
    return value
