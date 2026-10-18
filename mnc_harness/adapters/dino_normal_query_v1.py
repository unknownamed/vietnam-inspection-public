"""Native512 normal-bank query boundary; importing this file loads no model.

The caller supplies an explicitly owned executor. This adapter checks input and
output identity only: it grants no admission, cleanup, probability, taxonomy or
accuracy qualification. The first route uses a server-pinned Casting512 recipe;
other native geometries are deliberately unsupported in this version.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import io
import math
from pathlib import Path
import stat

from PIL import Image

from ..dino_normal_product_v1 import DinoNormalProductRecipe, PROFILE_512


RESULT_FIELDS = frozenset({
    'schema_version', 'state', 'model_id', 'policy_sha256', 'image_sha256',
    'decoded_pixel_sha256', 'native_dimensions', 'cutoff', 'image_score',
    'is_defect', 'patch_map_shape', 'patch_map', 'model_forwards',
    'confidence', 'scores_are_probabilities', 'defect_type',
})


def _require(condition, code):
    if not condition:
        raise ValueError('dino_normal_query_' + code)


def _sha(value):
    return (type(value) is str and len(value) == 64
            and all(character in '0123456789abcdef' for character in value))


def _distance(value):
    return type(value) in (int, float) and 0 <= value <= 2 and math.isfinite(value)


def _snapshot(path):
    details = path.lstat()
    _require(stat.S_ISREG(details.st_mode) and details.st_nlink == 1
             and 0 < details.st_size <= 64 * 1024**2, 'plain_bounded_image_required')
    return (details.st_dev, details.st_ino, details.st_size,
            details.st_mtime_ns, details.st_ctime_ns)


def _canonical_input(image_path, identity):
    _require(type(identity) is dict and set(identity) == {
        'image_sha256', 'decoded_pixel_sha256', 'width', 'height'}, 'image_identity_required')
    _require(_sha(identity['image_sha256']) and _sha(identity['decoded_pixel_sha256'])
             and type(identity['width']) is type(identity['height']) is int
             and (identity['width'], identity['height']) == (512, 512), 'native512_image_identity_required')
    path = Path(image_path).absolute()
    for item in (path, *path.parents):
        _require(not item.is_symlink()
                 and not (item.exists() and getattr(item.lstat(), 'st_file_attributes', 0) & 0x400),
                 'image_path_alias')
    before = _snapshot(path)
    encoded = path.read_bytes()
    _require(_snapshot(path) == before
             and hashlib.sha256(encoded).hexdigest() == identity['image_sha256'], 'encoded_image_changed')
    with Image.open(io.BytesIO(encoded)) as image:
        _require(image.format == 'PNG' and image.mode == 'RGB' and image.size == (512, 512)
                 and getattr(image, 'n_frames', 1) == 1 and image.getexif().get(274) in (None, 1),
                 'canonical_RGB_PNG_required')
        image.load()
        pixels = image.tobytes()
    prefixed = hashlib.sha256(b'RGB:512x512:' + pixels).hexdigest()
    _require(prefixed == identity['decoded_pixel_sha256'], 'request_pixel_identity_changed')
    return path, encoded, before, hashlib.sha256(pixels).hexdigest()


class DinoNormalQueryAdapter:
    """Return checked patch distances and an image gate, never ROI findings.

    ``executor(worker_input, child_recipe)`` must itself verify actual owned
    execution and cleanup. A callback-shaped result is not such proof here.
    """

    def __init__(self, recipe, executor):
        _require(type(recipe) is DinoNormalProductRecipe, 'typed_product_recipe_required')
        _require(callable(executor), 'explicit_owned_executor_required')
        _require(recipe.geometry.input_profile == PROFILE_512
                 and recipe.geometry.native_size == (512, 512), 'native512_casting_query_only')
        self.recipe = recipe
        self.executor = executor

    def predict(self, request, image_path):
        request = deepcopy(request)
        self.recipe.require_request(request)
        path, encoded, before, raw_pixel_sha = _canonical_input(image_path, request['image'])
        worker_input = {
            'schema_version': 1,
            'role': 'QUERY',
            'sample_id': request['image']['image_sha256'],
            'image_path': str(path),
            'image_sha256': request['image']['image_sha256'],
            # Qualified Casting records use raw RGB SHA; the request above uses
            # the operator store's prefixed RGB identity. Both are checked.
            'decoded_pixel_sha256': raw_pixel_sha,
            'width': 512,
            'height': 512,
        }
        child = self.recipe.child_view().model_dump(mode='json')
        raw = deepcopy(self.executor(deepcopy(worker_input), deepcopy(child)))
        _require(_snapshot(path) == before and path.read_bytes() == encoded, 'image_changed_during_query')
        _require(type(raw) is dict and set(raw) == RESULT_FIELDS, 'exact_result_fields_required')
        _require(type(raw['schema_version']) is int and raw['schema_version'] == 1
                 and raw['state'] == 'complete' and raw['model_id'] == self.recipe.model_id
                 and raw['policy_sha256'] == self.recipe.policy_sha256, 'result_recipe_binding_changed')
        _require(raw['image_sha256'] == worker_input['image_sha256']
                 and raw['decoded_pixel_sha256'] == raw_pixel_sha
                 and type(raw['native_dimensions']) is list
                 and all(type(value) is int for value in raw['native_dimensions'])
                 and raw['native_dimensions'] == [512, 512], 'result_image_binding_changed')
        _require(_distance(raw['cutoff']) and raw['cutoff'] == self.recipe.cutoff.value
                 and _distance(raw['image_score']), 'result_cutoff_or_score_invalid')
        grid = raw['patch_map']
        _require(type(raw['patch_map_shape']) is list
                 and all(type(value) is int for value in raw['patch_map_shape'])
                 and raw['patch_map_shape'] == [32, 32]
                 and type(grid) is list and len(grid) == 32
                 and all(type(row) is list and len(row) == 32
                         and all(_distance(value) for value in row) for row in grid), 'exact_patch_map_required')
        _require(raw['image_score'] == max(max(row) for row in grid)
                 and type(raw['is_defect']) is bool
                 and raw['is_defect'] is (raw['image_score'] > raw['cutoff']), 'result_image_gate_changed')
        _require(type(raw['model_forwards']) is int and raw['model_forwards'] == 1,
                 'one_query_forward_required')
        _require(raw['confidence'] is None and raw['scores_are_probabilities'] is False
                 and raw['defect_type'] is None, 'unqualified_result_semantics_required')
        return raw
