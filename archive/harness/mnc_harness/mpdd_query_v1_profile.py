"""One immutable MPDD bracket_white native1024 frozen7B query profile.

This binds an opt-in development recipe, not factory or accuracy qualification.
It neither reads assets nor grants execution; the owned engine verifies receipts.
"""
from dataclasses import dataclass,asdict
from typing import Literal

MODEL='facebook/dinov3-vit7b16-pretrain-lvd1689m'
REVISION='b80367753773648a6793235ab9c65cdbb029506f'
WEIGHTS='4508c20eb6aa1bafe317f25aed47569d9f1ae30f0b03434931644d9219d33c45'
SCORE_SHA='4a20a027f2df93dcb73281964de3bd898b2d67e4233f06945d1751c69f1118d0'
BANK_METADATA=('qa-output/mpdd_query_v1/reference-bank-v1.json','68cdaca1e61691f3f51337a91a9a2a72b4910d78408a5f5f17de35787800254e')
BANK_SHA='f816e726a32f9febd9d0d301bf913a9ad7fb76b7692ca4c14f616b2f1ae583c5'
BANK_PATH='/tmp/mnc-harness-1015/00000000-0000-4000-8000-b313bf743a3e/bank.f32'
SCOPE='dinov3_7B_MPDDwhite_native1024_operator_query_v1'
GPU_UUID='GPU-00000000-0000-4000-8000-0e268598bb1e'
CUT=0.3078162670135498

@dataclass(frozen=True,kw_only=True)
class MPDDQueryProfile:
    profile_id:Literal['MPDD-WHITE1024-DEV']='MPDD-WHITE1024-DEV'
    product_family:Literal['other']='other'
    view:Literal['front']='front'
    native_size:tuple[int,int]=(1024,1024)
    patch_grid:tuple[int,int]=(64,64)
    patch_pixels:int=16
    feature_dimension:int=4096
    bank_shape:tuple[int,int]=(131072,4096)
    bank_bytes:int=2147483648
    bank_sha256:str=BANK_SHA
    cutoff:float=CUT
    maximum_model_forwards:int=1
    confidence:None=None
    defect_type:None=None
    def __post_init__(self):
        fixed={'profile_id':'MPDD-WHITE1024-DEV','product_family':'other','view':'front',
            'native_size':(1024,1024),'patch_grid':(64,64),'patch_pixels':16,
            'feature_dimension':4096,'bank_shape':(131072,4096),'bank_bytes':2147483648,
            'bank_sha256':BANK_SHA,'cutoff':CUT,'maximum_model_forwards':1,'confidence':None,'defect_type':None}
        if any(type(getattr(self,k)) is not int for k in ('patch_pixels','feature_dimension','bank_bytes','maximum_model_forwards')):
            raise ValueError('strict_integer_profile_required')
        if any(type(getattr(self,k)) is not tuple or any(type(v) is not int for v in getattr(self,k)) for k in ('native_size','patch_grid','bank_shape')):
            raise ValueError('strict_integer_geometry_required')
        if type(self.cutoff) is not float:raise ValueError('strict_float_cutoff_required')
        if asdict(self)!=fixed:raise ValueError('fixed_MPDDwhite_native1024_profile_required')
    def policy(self):
        return {'model_id':MODEL,'model_revision':REVISION,'weight_bundle_sha256':WEIGHTS,
            'profile':asdict(self),'normal_bank_metadata_sha256':BANK_METADATA[1],
            'gate':'strict_greater_ties_normal','features':'frozen_BF16_backbone_FP32_L2_final4096_patch_tokens',
            'distance':'1_minus_MAX_exact_cosine_clamp_min0','TF32':False,'REF_CAL_recompute':0,
            'input_scope':'MPDDwhite_public_development;front;one_native1024_fullframeROI',
            'geometry_transform':'identity_RGB_native1024;no_resize_or_rotation',
            'designated_GPU_UUID':GPU_UUID,
            'operator_ROI_reference_versions':'proposal_and_confirmation_only;normal_bank_and_CAL_cut_unchanged',
            'patch_presentation':'4connected_positive_patch_envelopes_native16pixels_max200_no_silent_truncation',
            'primary_retained_localization':'raw64x64_thresholded_semantic_mask_not_instanceGT',
            'confidence':None,'defect_type':None,'factory_qualified':False}
