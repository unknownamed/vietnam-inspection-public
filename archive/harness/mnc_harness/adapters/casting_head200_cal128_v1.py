"""소유 확인된 QUERY1 mean 특징을 이미지 판정으로 투영하는 준비 adapter.

새 GPU 실행기나 API를 등록하지 않는다. bbox 전용 OwnedROIBackend와 호환되지
않으며 정상 거리 지도를 이 이미지 head의 위치 근거로 사용하지 않는다.
"""
from __future__ import annotations
from abc import ABC,abstractmethod
from array import array
from copy import deepcopy
from dataclasses import dataclass
import io,math,os,struct,sys
from pathlib import Path
from threading import RLock
from ..manual_roi import digest
from ..roi_reference_review_v1 import ROIReferenceReviewStore
from ..casting_head200_cal128_profile_v1 import (ROOT,MODEL,SCOPE,FEATURE_RECIPE,BACKBONE,REVISION,WEIGHTS,CHECKPOINT,HEAD_STATE,TRAIN_STATS,TRAIN_MEMBERSHIP,CUT,CastingHeadCAL128Recipe,require,sha,is_sha,read)
from .dino_normal_query_v1 import _canonical_input,_snapshot

_CPU_HEAD_LOCK=RLock()
_CPU_THREAD_PROFILE_INITIALIZED=False

@dataclass(frozen=True)
class VerifiedCastingMeanQuery:
    """신뢰된 서버 검증기가 실제 closed receipt를 재검증한 뒤 발급한다."""
    request_sha256:str
    image_sha256:str
    raw_RGB_sha256:str
    mean_feature_bytes:bytes
    mean_feature_sha256:str
    receipt_pin:dict
    source_freeze_pin:dict
    scope:str=SCOPE
    feature_recipe:str=FEATURE_RECIPE
    backbone_model_id:str=BACKBONE
    backbone_revision:str=REVISION
    backbone_weights_sha256:str=WEIGHTS
    model_forwards:int=1
    new_optimizer_updates:int=0
    REF_CAL_forwards:int=0
    cleanup_verified:bool=True
    source_post_verified:bool=True
    ssh_connection_closed:bool=True
    remaining_processes:int=0

class OwnedCastingMeanQueryVerifier(ABC):
    """HTTP metadata 대신 서버가 등록하는 실제 QUERY 실행/종료 검증기."""
    test_fixture=False
    @abstractmethod
    def verify(self,receipt_pin,feature_request)->VerifiedCastingMeanQuery:...

@dataclass(frozen=True)
class FixedHeadLogit:
    logit:float
    head_state_sha256:str=HEAD_STATE
    TRAIN_statistics_sha256:str=TRAIN_STATS
    checkpoint_sha256:str=CHECKPOINT[1]
    new_optimizer_updates:int=0
    CUDA_initialized:bool=False

class FixedCastingCPUHead:
    """명시적으로 CUDA-hidden CPU 문맥에서만 고정 checkpoint를 읽는다."""
    test_fixture=False
    def score(self,feature_bytes):
        with _CPU_HEAD_LOCK:return self._score_locked(feature_bytes)
    def _score_locked(self,feature_bytes):
        global _CPU_THREAD_PROFILE_INITIALIZED
        require(os.environ.get('CUDA_VISIBLE_DEVICES')=='','explicit_CUDA_hidden_CPU_context_required')
        require(type(feature_bytes) is bytes and len(feature_bytes)==16384 and sys.byteorder=='little','one_mean4096_FP32_required')
        site=ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages';dll_handle=None
        require(sha((site/'torch/__init__.py').read_bytes())=='caf7fcd2ebc3d065f21b31be63c938da08034477933f87cd24e62f3122e894eb','qualified_official_CPU_torch')
        try:
            if os.name=='nt':dll_handle=os.add_dll_directory(str(site/'torch/lib'))
            sys.path.insert(0,str(site));import torch
            require(Path(torch.__file__).resolve()==(site/'torch/__init__.py').resolve() and torch.__version__=='2.9.1+cu128' and torch.nn.Linear.__module__=='torch.nn.modules.linear'
                and torch.cuda.is_initialized() is False,'fixed_CPU_runtime_required')
            if not _CPU_THREAD_PROFILE_INITIALIZED:
                torch.set_num_threads(2)
                if torch.get_num_interop_threads()!=1:torch.set_num_interop_threads(1)
                torch.use_deterministic_algorithms(True)
                _CPU_THREAD_PROFILE_INITIALIZED=True
            require(torch.get_num_threads()==2 and torch.get_num_interop_threads()==1 and torch.are_deterministic_algorithms_enabled(),'CPU_thread_profile_changed')
            checkpoint=torch.load(io.BytesIO(read(*CHECKPOINT)),map_location='cpu',weights_only=True)
            require(checkpoint['step']==200 and checkpoint['TRAIN_count']==256 and checkpoint['TRAIN256_membership_sha256']==TRAIN_MEMBERSHIP,'fixed_TRAIN256_head200')
            mean=checkpoint['TRAIN_mean'];std=checkpoint['TRAIN_population_std_floor1e6'];state=checkpoint['model_state']
            require(set(state)=={'weight','bias'} and tuple(state['weight'].shape)==(1,4096) and tuple(state['bias'].shape)==(1,)
                and tuple(mean.shape)==tuple(std.shape)==(4096,),'head_dimensions')
            for t in (*state.values(),mean,std):require(t.device.type=='cpu' and t.dtype==torch.float32 and bool(torch.isfinite(t).all()),'CPU_FP32_finite_head')
            require(bool((std>=1e-6).all()) and sha(struct.pack('<8192f',*mean.tolist(),*std.tolist()))==TRAIN_STATS,'fixed_TRAIN256_standardizer')
            model=torch.nn.Linear(4096,1,bias=True,device='cpu',dtype=torch.float32);model.load_state_dict(state,strict=True);model.eval().requires_grad_(False)
            def fingerprint():
                h=__import__('hashlib').sha256()
                for name,t in sorted(model.state_dict().items()):
                    values=t.detach().flatten().tolist();h.update(__import__('json').dumps({'name':name,'shape':list(t.shape),'dtype':'float32'},sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode());h.update(b'\0');h.update(struct.pack('<'+str(len(values))+'f',*values))
                return h.hexdigest()
            require(fingerprint()==HEAD_STATE,'fixed_head_state')
            x=torch.frombuffer(bytearray(feature_bytes),dtype=torch.float32).clone().reshape(1,4096)
            standardized=(x-mean)/std;require(bool(torch.isfinite(standardized).all()),'finite_standardized_query')
            with torch.inference_mode():value=float(model(standardized).item())
            require(math.isfinite(value) and fingerprint()==HEAD_STATE and torch.cuda.is_initialized() is False,'fixed_finite_CPU_logit')
            return FixedHeadLogit(value)
        finally:
            if dll_handle is not None:dll_handle.close()

class CastingHeadAssessmentAdapter:
    """확정된 fullframe과 실제 feature 증명을 받는다. 저널 commit/API 등록은 하지 않는다."""
    def __init__(self,recipe,review_store,feature_verifier,*,cpu_head=None,allow_test_fixtures=False):
        require(type(recipe) is CastingHeadCAL128Recipe and type(review_store) is ROIReferenceReviewStore,'typed_server_recipe_reference_store')
        require(isinstance(feature_verifier,OwnedCastingMeanQueryVerifier),'owned_feature_verifier_required')
        self.cpu_head=cpu_head if cpu_head is not None else FixedCastingCPUHead()
        require(isinstance(self.cpu_head,FixedCastingCPUHead),'fixed_CPU_head_required')
        require(allow_test_fixtures or not (feature_verifier.test_fixture or self.cpu_head.test_fixture),'test_fixture_not_product_registration')
        self.recipe=recipe;self.review=review_store;self.verifier=feature_verifier;self.last_verified_feature=None

    def _binding(self,request):
        require(request['role']=='OPERATOR_MANUAL_ROI_INPUTS_ONLY' and request['model_binding']==self.recipe.binding.model_dump()
            and request['product_key']=='CASTING512-DEV' and request['product_family']=='other' and request['view']=='front'
            and request['inspection_ROIs_are_defect_GT'] is False and request['confidence'] is None,'exact_Casting_native512_image_scope')
        r=request['regions'];require(type(r) is list and len(r)==1 and all(type(r[0][k]) is int and r[0][k]==v for k,v in {'x':0,'y':0,'width':512,'height':512}.items())
            and request['image']['width']==request['image']['height']==512,'confirmed_native512_fullframe_only')
        state=self.review.get(request['inspection_id']);expected={'expected_revision':request['inspection_revision'],'expected_roi_version':request['roi_version'],'expected_review_revision':state['review']['review_revision']}
        binding=self.review.execution_binding(request['inspection_id'],model=self.recipe.binding,**expected)
        require(binding['request']=={k:v for k,v in request.items() if k not in ('provider_registration_sha256','inspection_snapshot_sha256')},'actual_reference_confirmation_request')
        return binding,expected

    def feature_request(self,request,image_path):
        self._binding(request);path,_encoded,_before,pixel=_canonical_input(image_path,request['image'])
        return {'schema_version':1,'role':'QUERY','scope':SCOPE,'operator_request_sha256':digest(request),'sample_id':digest({'request':digest(request),'roi':request['regions'][0]['id']}),
            'image_path':str(path),'image_sha256':request['image']['image_sha256'],'decoded_pixel_sha256':pixel,'width':512,'height':512,
            'region':deepcopy(request['regions'][0]),'feature_recipe':FEATURE_RECIPE,'backbone_model_id':BACKBONE,'backbone_revision':REVISION,'backbone_weights_sha256':WEIGHTS}

    def assess(self,request,image_path,receipt_pin):
        self.last_verified_feature=None;request=deepcopy(request);binding,expected=self._binding(request)
        qualification=self.recipe.verify_qualification();path,encoded,before,pixel=_canonical_input(image_path,request['image'])
        feature_request=self.feature_request(request,path);proof=self.verifier.verify(deepcopy(receipt_pin),deepcopy(feature_request))
        require(type(proof) is VerifiedCastingMeanQuery and proof.request_sha256==digest(feature_request) and proof.receipt_pin==receipt_pin
            and proof.image_sha256==request['image']['image_sha256'] and proof.raw_RGB_sha256==pixel,'verified_mean_query_input_binding')
        require(proof.scope==SCOPE and proof.feature_recipe==FEATURE_RECIPE and proof.backbone_model_id==BACKBONE and proof.backbone_revision==REVISION and proof.backbone_weights_sha256==WEIGHTS,'same_fixed_backbone_and_mean_math')
        require(proof.cleanup_verified is proof.source_post_verified is proof.ssh_connection_closed is True and type(proof.remaining_processes) is int and proof.remaining_processes==0
            and type(proof.model_forwards) is int and proof.model_forwards==1 and type(proof.new_optimizer_updates) is type(proof.REF_CAL_forwards) is int
            and proof.new_optimizer_updates==proof.REF_CAL_forwards==0,'owned_one_query_closed_required')
        for p in (proof.receipt_pin,proof.source_freeze_pin):
            require(type(p) is dict and set(p)=={'path','sha256'} and is_sha(p['sha256']),'actual_receipt_and_source_freeze_pins')
            read(p['path'],p['sha256'])
        raw=proof.mean_feature_bytes;require(type(raw) is bytes and len(raw)==16384 and sha(raw)==proof.mean_feature_sha256,'mean4096_exact_bytes_SHA')
        values=array('f');values.frombytes(raw)
        if sys.byteorder!='little':values.byteswap()
        require(all(math.isfinite(v) for v in values) and abs(math.sqrt(math.fsum(v*v for v in values))-1)<=1e-4,'finite_L2_mean4096')
        self.last_verified_feature=proof
        self.review.validate_current_binding(request['inspection_id'],binding,model=self.recipe.binding,**expected)
        scored=self.cpu_head.score(raw)
        require(type(scored) is FixedHeadLogit and type(scored.logit) is float and math.isfinite(scored.logit)
            and scored.head_state_sha256==HEAD_STATE and scored.TRAIN_statistics_sha256==TRAIN_STATS and scored.checkpoint_sha256==CHECKPOINT[1]
            and type(scored.new_optimizer_updates) is int and scored.new_optimizer_updates==0 and scored.CUDA_initialized is False,'fixed_CPU_head_score_required')
        require(_snapshot(path)==before and path.read_bytes()==encoded,'photo_changed_during_assessment')
        self.review.validate_current_binding(request['inspection_id'],binding,model=self.recipe.binding,**expected)
        return {'schema_version':1,'role':'CASTING_NATIVE512_IMAGE_ASSESSMENT','request_sha256':digest(request),'model_binding':self.recipe.binding.model_dump(),
            'image':deepcopy(request['image']),'roi_version':request['roi_version'],'roi_sha256':request['roi_sha256'],'reference_binding':binding,'qualification':qualification,
            'image_assessment':{'is_defect':scored.logit>CUT,'logit':scored.logit,'cutoff':CUT,'positive_rule':'strict_greater_ties_normal','normal_CAL_count':128,
                'score_is_probability':False,'confidence':None,'localization':None,'defect_type':None,'head_checkpoint_sha256':CHECKPOINT[1],
                'TRAIN_statistics_sha256':TRAIN_STATS,'policy_sha256':self.recipe.binding.policy_sha256,'execution_receipt':deepcopy(receipt_pin)},
            'mean_feature_sha256':proof.mean_feature_sha256,'actual_backbone_forwards':1,'new_optimizer_updates':0,'REF_CAL_forwards':0,
            'cleanup_verified':True,'remaining_processes':0,'factory_qualified':False,'operator_review_decision_changed':False,'actual_API_UI_connection_qualified':False}

def assessment_presentation(result,lang):
    """새 화면/보고서는 같은 문서·같은 판정 문구를 사용한다. 확률/위치로 변환하지 않는다."""
    require(lang in ('ko','vi') and result['role']=='CASTING_NATIVE512_IMAGE_ASSESSMENT','supported_image_assessment_document')
    a=result['image_assessment'];require(type(a['is_defect']) is bool and a['is_defect']==(a['logit']>CUT) and a['cutoff']==CUT
        and math.isfinite(a['logit']) and a['confidence'] is a['localization'] is a['defect_type'] is None and a['score_is_probability'] is False,'unchanged_image_decision_semantics')
    ko=lang=='ko'
    return {'title':'이미지 판정' if ko else 'Đánh giá ảnh','decision':('불량 의심' if a['is_defect'] else '정상 기준 범위') if ko else ('Nghi ngờ lỗi' if a['is_defect'] else 'Trong ngưỡng bình thường'),
        'logit':a['logit'],'cutoff':a['cutoff'],'localization':None,'defect_type':None,'confidence':None,'render_suspect_boxes':False,'render_type_or_cause_sections':False,
        'scope':'Casting 공개 개발 · 원본512×512 전체화면. 위치·유형·불량 확률은 산출하지 않았습니다. 작업자 최종 판정과 구분합니다.' if ko else 'Casting công khai để phát triển · ảnh gốc512×512 toàn ảnh. Không tạo vị trí, loại lỗi hoặc xác suất lỗi. Tách biệt với quyết định cuối của người vận hành.',
        'execution_receipt':deepcopy(a['execution_receipt'])}
