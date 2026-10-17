"""Immutable DINO-L product metadata; no files, images, models or jobs are read.

This document binds a candidate recipe, not an accuracy/normal-image/ownership
qualification. A trusted engine must verify the pinned artifacts and actual
execution separately. The child view deliberately omits server-only cohort and
normal-source manifests, which can contain evaluation labels or source paths.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import PurePosixPath, PureWindowsPath
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StringConstraints, model_validator

from .manual_roi import ModelBinding, Region

SHA = Annotated[str, StringConstraints(strict=True, pattern=r'^[0-9a-f]{64}$')]
Name = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=160)]
MODEL_ID = 'dinov3-l-normal-reference-v1'
OFFICIAL_ID = 'facebook/dinov3-vitl16-pretrain-lvd1689m'
REVISION = 'ea8dc2863c51be0a264bab82070e3e8836b02d51'
WEIGHTS_SHA = 'dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179'
OFFICIAL_PINS = {
    'config': ('config.json', '135ecd23e34a70b6fbed8b083fdecb319b7e3a54e3d849258bbe4ddcf1783bb5', 745),
    'preprocessor': ('preprocessor_config.json', '960c41d1f3a7778b936365769a2d90550b318a6c0a53a0296957adacfe5e0dd7', 585),
    'weights': ('model.safetensors', WEIGHTS_SHA, 1212559808),
}
PROFILE_512 = 'native512_RGB_rescale1over255_ImageNet_mean_std_no_resize_or_augmentation'
PROFILE_1024 = 'native1024_RGB_rescale1over255_ImageNet_mean_std_no_resize_or_augmentation'
PROFILE_SURFACE = 'native2448x2048_RGB_9_native1024_crops_rescale1over255_ImageNet_mean_std_no_resize_or_augmentation'
SURFACE_TILES = tuple((x, y, x+1024, y+1024) for y in (0, 820, 1024) for x in (0, 820, 1424))


class Frozen(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, allow_inf_nan=False, str_strip_whitespace=True)


def _local_path(value):
    path = PureWindowsPath(value) if ('\\' in value or PureWindowsPath(value).drive) else PurePosixPath(value)
    if not path.is_absolute() or '..' in path.parts or value.startswith(('\\\\', '//')) or '\x00' in value:
        raise ValueError('absolute_local_artifact_path_required')
    return path


class ArtifactPin(Frozen):
    path: Annotated[str, StringConstraints(strict=True, min_length=1, max_length=2048)]
    sha256: SHA
    bytes: StrictInt = Field(gt=0)

    @model_validator(mode='after')
    def local(self):
        _local_path(self.path)
        return self


class OfficialLAssets(Frozen):
    model_id: Literal['facebook/dinov3-vitl16-pretrain-lvd1689m'] = OFFICIAL_ID
    revision: Literal['ea8dc2863c51be0a264bab82070e3e8836b02d51'] = REVISION
    config: ArtifactPin
    preprocessor: ArtifactPin
    weights: ArtifactPin

    @model_validator(mode='after')
    def official(self):
        parents = set()
        for key, (name, sha, size) in OFFICIAL_PINS.items():
            pin = getattr(self, key)
            path = _local_path(pin.path)
            if path.name != name or (pin.sha256, pin.bytes) != (sha, size):
                raise ValueError('fixed_official_DINO_L_assets_required')
            parents.add(str(path.parent))
        if len(parents) != 1:
            raise ValueError('one_official_asset_directory_required')
        return self


class BankAsset(Frozen):
    pin: ArtifactPin
    shape: tuple[StrictInt, StrictInt]
    dtype: Literal['float32'] = 'float32'
    storage_format: Literal['torch_save', 'raw_FP32_little_endian_row_major'] = 'torch_save'
    byte_order: Literal['little'] = 'little'
    row_order: Literal['REF_manifest_order_then_selected_native_patch_order'] = 'REF_manifest_order_then_selected_native_patch_order'
    feature_kind: Literal['L2_normalized_final_patch_features'] = 'L2_normalized_final_patch_features'

    @model_validator(mode='after')
    def payload_bound(self):
        if self.shape[0] <= 0 or self.shape[1] != 1024 or self.pin.bytes < self.shape[0]*1024*4:
            raise ValueError('FP32_1024_dimension_bank_payload_required')
        if self.storage_format == 'raw_FP32_little_endian_row_major' and self.pin.bytes != self.shape[0]*1024*4:
            raise ValueError('raw_FP32_bank_has_exact_shape_bytes')
        return self


class NormalGeometry(Frozen):
    input_profile: Literal[
        'native512_RGB_rescale1over255_ImageNet_mean_std_no_resize_or_augmentation',
        'native1024_RGB_rescale1over255_ImageNet_mean_std_no_resize_or_augmentation',
        'native2448x2048_RGB_9_native1024_crops_rescale1over255_ImageNet_mean_std_no_resize_or_augmentation',
    ]
    native_size: tuple[StrictInt, StrictInt]
    tiles_xyxy: tuple[tuple[StrictInt, StrictInt, StrictInt, StrictInt], ...]
    reference_tokens_per_photo: Literal[1024, 4096, 36864]
    reference_selection: Literal['all_tokens', 'uniform4096_of36864'] = 'all_tokens'

    @model_validator(mode='after')
    def fixed_profile(self):
        profiles = {PROFILE_512: ((512, 512), ((0, 0, 512, 512),), 1024),
                    PROFILE_1024: ((1024, 1024), ((0, 0, 1024, 1024),), 4096),
                    PROFILE_SURFACE: ((2448, 2048), SURFACE_TILES, None)}
        size, tiles, tokens = profiles[self.input_profile]
        if self.native_size != size or self.tiles_xyxy != tiles:
            raise ValueError('tested_native_full_frame_geometry_required')
        if tokens is not None:
            valid = self.reference_tokens_per_photo == tokens and self.reference_selection == 'all_tokens'
        else:
            valid = (self.reference_tokens_per_photo, self.reference_selection) in (
                (4096, 'uniform4096_of36864'), (36864, 'all_tokens'))
        if not valid:
            raise ValueError('fixed_reference_selection_and_geometry_required')
        return self


class FullFramePreset(Frozen):
    key: SHA
    version: StrictInt = Field(ge=1)
    sha256: SHA
    roi_xywh: tuple[StrictInt, StrictInt, StrictInt, StrictInt]


class NormalProvenance(Frozen):
    role: Literal['REF', 'CAL']
    manifest: ArtifactPin
    sample_count: Literal[32, 64]
    normal_only: StrictBool = True

    @model_validator(mode='after')
    def fixed_normal_role(self):
        if self.normal_only is not True or self.sample_count != {'REF': 32, 'CAL': 64}[self.role]:
            raise ValueError('REF32_or_CAL64_declared_normal_only_required')
        return self


class NormalCutoff(Frozen):
    value: StrictFloat = Field(ge=0, le=2)
    rule: Literal['maximum_of64_normal_photo_max_scores'] = 'maximum_of64_normal_photo_max_scores'
    positive_rule: Literal['strictly_greater'] = 'strictly_greater'
    tie_rule: Literal['normal'] = 'normal'
    calibrated_probability: StrictBool = False

    @model_validator(mode='after')
    def not_probability(self):
        if self.calibrated_probability is not False:
            raise ValueError('normal_cutoff_is_not_probability_calibration')
        return self


class FixedNormalMethod(Frozen):
    numeric_profile: Literal['BF16_backbone_FP32_L2_features_and_similarity_no_TF32'] = 'BF16_backbone_FP32_L2_features_and_similarity_no_TF32'
    distance: Literal['exact_cosine_1NN_distance_1_minus_max_normalized_dot_product_clamped_min0'] = 'exact_cosine_1NN_distance_1_minus_max_normalized_dot_product_clamped_min0'
    image_score: Literal['maximum_patch_distance_across_all_tiles'] = 'maximum_patch_distance_across_all_tiles'
    bank_chunk_tokens: Literal[8192] = 8192


def _geometry_bank_preset(geometry, bank, preset):
    width, height = geometry.native_size
    if preset.roi_xywh != (0, 0, width, height):
        raise ValueError('initial_recipe_supports_full_frame_ROI_only')
    if bank.shape != (32*geometry.reference_tokens_per_photo, 1024):
        raise ValueError('bank_shape_must_match_REF32_and_geometry')


class DinoNormalChildRecipe(Frozen):
    """Prediction inputs only; provenance and any source labels stay server-side."""
    schema_version: Literal[1] = 1
    model_id: Literal['dinov3-l-normal-reference-v1'] = MODEL_ID
    model_sha256: SHA
    policy_sha256: SHA
    catalog_sha256: SHA
    assets: OfficialLAssets
    bank: BankAsset
    geometry: NormalGeometry
    roi_preset: FullFramePreset
    cutoff: NormalCutoff
    method: FixedNormalMethod = Field(default_factory=FixedNormalMethod)
    scope: Literal['development_review'] = 'development_review'
    confidence: None = None
    factory_qualified: StrictBool = False
    target_qualified: StrictBool = False
    scores_are_probabilities: StrictBool = False

    @model_validator(mode='after')
    def bound_unqualified_inputs(self):
        _geometry_bank_preset(self.geometry, self.bank, self.roi_preset)
        if self.model_sha256 != WEIGHTS_SHA or any((self.factory_qualified, self.target_qualified, self.scores_are_probabilities)):
            raise ValueError('official_backbone_unqualified_child_recipe_required')
        return self


class DinoNormalProductRecipe(Frozen):
    schema_version: Literal[1] = 1
    recipe_id: Name
    model_id: Literal['dinov3-l-normal-reference-v1'] = MODEL_ID
    product_key: Annotated[str, StringConstraints(strict=True, min_length=1, max_length=120)]
    product_family: Annotated[str, StringConstraints(strict=True, min_length=1, max_length=80)] = 'unspecified'
    view: Annotated[str, StringConstraints(strict=True, min_length=1, max_length=80)]
    catalog_sha256: SHA
    assets: OfficialLAssets
    bank: BankAsset
    geometry: NormalGeometry
    roi_preset: FullFramePreset
    source_cohort: ArtifactPin
    reference_provenance: NormalProvenance
    calibration_provenance: NormalProvenance
    cutoff: NormalCutoff
    method: FixedNormalMethod = Field(default_factory=FixedNormalMethod)
    scope: Literal['development_review'] = 'development_review'
    confidence: None = None
    factory_qualified: StrictBool = False
    target_qualified: StrictBool = False
    defect_taxonomy_qualified: StrictBool = False
    scores_are_probabilities: StrictBool = False

    @model_validator(mode='after')
    def consistent_candidate(self):
        _geometry_bank_preset(self.geometry, self.bank, self.roi_preset)
        if self.reference_provenance.role != 'REF' or self.calibration_provenance.role != 'CAL':
            raise ValueError('distinct_REF_and_CAL_roles_required')
        if (self.reference_provenance.manifest.sha256 == self.calibration_provenance.manifest.sha256
                or _local_path(self.reference_provenance.manifest.path) == _local_path(self.calibration_provenance.manifest.path)):
            raise ValueError('distinct_normal_reference_and_calibration_manifests_required')
        if any((self.factory_qualified, self.target_qualified, self.defect_taxonomy_qualified, self.scores_are_probabilities)):
            raise ValueError('development_recipe_grants_no_performance_probability_or_taxonomy_qualification')
        return self

    @property
    def policy_sha256(self):
        raw = json.dumps(self.model_dump(mode='json'), sort_keys=True, ensure_ascii=False,
                         separators=(',', ':'), allow_nan=False).encode('utf-8')
        return hashlib.sha256(raw).hexdigest()

    def model_binding(self):
        # Return a fresh exact legacy type; mutating it cannot mutate this recipe.
        return ModelBinding(model_id=self.model_id, model_sha256=self.assets.weights.sha256,
                            policy_sha256=self.policy_sha256, catalog_sha256=self.catalog_sha256)

    def child_view(self):
        return DinoNormalChildRecipe(**self.model_binding().model_dump(), assets=self.assets,
                                     bank=self.bank, geometry=self.geometry, roi_preset=self.roi_preset,
                                     cutoff=self.cutoff, method=self.method)

    def require_request(self, request):
        """Metadata compatibility only; pixel/OS proof remains the engine's job."""
        try:
            image, regions, preset = request['image'], request['regions'], request['preset']
            region = Region.model_validate(regions[0]) if len(regions) == 1 else None
            actual_binding = ModelBinding.model_validate(request['model_binding'])
            matches = (request['role'] == 'OPERATOR_MANUAL_ROI_INPUTS_ONLY'
                and request['product_key'] == self.product_key and request['product_family'] == self.product_family
                and request['view'] == self.view
                and type(image['width']) is type(image['height']) is int
                and (image['width'], image['height']) == self.geometry.native_size
                and region is not None and (region.x, region.y, region.width, region.height) == self.roi_preset.roi_xywh
                and type(preset) is dict and set(preset) == {'key', 'version', 'sha256'}
                and type(preset['version']) is int
                and preset == {'key': self.roi_preset.key, 'version': self.roi_preset.version, 'sha256': self.roi_preset.sha256}
                and actual_binding == self.model_binding()
                and request['coordinates'] == 'canonical_original_pixels_xywh'
                and request['crop_policy'] == 'affine_resize_without_padding_clip_to_ROI_v1'
                and request['inspection_ROIs_are_defect_GT'] is False and request['confidence'] is None)
        except (KeyError, TypeError, IndexError, ValueError):
            matches = False
        if not matches:
            raise ValueError('product_view_full_frame_preset_or_recipe_binding_mismatch')
