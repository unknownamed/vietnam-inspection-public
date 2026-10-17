"""서버 확정 fullframe QUERY1을 새 이미지 head에 잇는 명시적 개발 경로.

import/생성/재열람은 모델을 실행하지 않는다. assess만 Root가 허가한
새 GPU QUERY1과 고정 CPU head를 호출한다. 기존 검사 제품은 교체하지 않는다.
"""
from __future__ import annotations
from copy import deepcopy
import io,json,os
from pathlib import Path
from threading import Lock
from types import ModuleType
from uuid import uuid4
from PIL import Image
from .manual_roi import canonical,digest
from .roi_inspection_provider import prepare_roi_crops
from .casting_head512_cal128_profile_v1 import ROOT,MODEL,CUT,RECIPE,CastingHeadCAL128Recipe,require,read,doc,sha
from .adapters.casting_head512_cal128_v1 import CastingHeadAssessmentAdapter,assessment_presentation
from .casting_A512_mean_query1_verifier_v1 import ClosedCastingMeanQueryVerifier,pin,SOURCE_PINS

PARENT='tools/run-lab-dinov3-7b-casting-A512-mean-query1-v1.py'
RUNTIME='runtime/dino-7B-casting-A512-mean-query1-v1'
QA='qa-output/dino-7B-casting-A512-mean-query1-v1'

def save(path,value=None,raw=None):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw if raw is not None else (canonical(value)+'\n').encode());f.flush();os.fsync(f.fileno())
    return pin(path)

def closed_report_pin(metadata):
    """원 parent.save의 3키 metadata는 보존하고 검증 경계에는 exact2핀만 준다."""
    require(type(metadata) is dict and set(metadata)=={'path','sha256','bytes'}
        and type(metadata['path']) is str and type(metadata['bytes']) is int and metadata['bytes']>0,'parent_receipt_metadata_shape')
    raw=read(metadata['path'],metadata['sha256'])
    require(len(raw)==metadata['bytes'],'parent_receipt_metadata_size')
    return {key:metadata[key] for key in ('path','sha256')}

class CastingHeadImageEngine:
    def __init__(self,review_store,source_freeze,*,catalog_sha256):
        self.verifier=ClosedCastingMeanQueryVerifier(source_freeze);self.static=self.verifier.static;self.source_pin=self.verifier.static_pin
        sources=self.static['source_pins'];catalog=[p for p in sources if str(p['path']).replace('\\','/').endswith('mnc_harness/catalog.py')]
        require(len(catalog)==1 and catalog[0]['sha256']==catalog_sha256,'server_catalog_pin')
        required={'mnc_harness/casting_head512_image_engine_v2.py','mnc_harness/casting_A512_mean_query1_verifier_v1.py','mnc_harness/adapters/casting_head512_cal128_v1.py','mnc_harness/casting_head512_cal128_profile_v1.py',RECIPE[0]}
        named={str(p['path']).replace('\\','/') for p in sources};require(all(any(p==name or p.endswith('/'+name) for p in named) for name in required),'image_adapter_source_registration')
        self.recipe=CastingHeadCAL128Recipe(catalog_sha256=catalog_sha256);self.adapter=CastingHeadAssessmentAdapter(self.recipe,review_store,self.verifier)
        self.review=review_store;self.lock=Lock();self.last=None

    def verify_sources(self):
        self.verifier._sources();return self.recipe.verify_qualification()

    def _parent(self):
        raw=read(PARENT,SOURCE_PINS[PARENT]);module=ModuleType('_Casting_mean_QUERY1_parent_'+uuid4().hex);module.__file__=str(ROOT/PARENT)
        exec(compile(raw,module.__file__,'exec'),module.__dict__);return module

    def assess(self,request,image_path):
        require(self.lock.acquire(False),'one_owned_image_assessment_at_a_time');self.last=None
        self.adapter.last_verified_feature=None
        try:
            require(os.environ.get('CUDA_VISIBLE_DEVICES')=='','dedicated_CPU_hidden_API_context_required')
            self.verifier._sources();self.recipe.verify_qualification();request=deepcopy(request)
            # 이 gate가 실패하면 파일 물질화/전송/모델 실행을 시작하지 않는다.
            binding,expected=self.adapter._binding(request)
            feature_request=self.adapter.feature_request(request,image_path);crops=prepare_roi_crops(request,image_path)
            require(len(crops)==1 and crops[0].width==crops[0].height==512,'one_native_fullframe_crop')
            crop=crops[0];region=request['regions'][0]
            require(crop.roi_id==region['id'] and crop.pixel_sha256==request['image']['decoded_pixel_sha256'],'same_confirmed_fullframe_pixels')
            with Image.open(io.BytesIO(crop.encoded_png)) as im:im.load();pixel=sha(im.tobytes())
            session=str(uuid4());local=ROOT/RUNTIME/session;qa=ROOT/QA/session
            local.mkdir(parents=True,exist_ok=False);qa.mkdir(parents=True,exist_ok=False)
            save(local/'crop.png',raw=crop.encoded_png);request_pin=save(local/'operator-request.json',request)
            cohort={'schema_version':1,'role':'OPERATOR_ROI_CROP_INPUT_V2','request_sha256':digest(request),'request':request_pin,
                'roi_id':region['id'],'region':region,'crop_pixel_sha256':crop.pixel_sha256,'raw_RGB_sha256':pixel,'encoded_crop_sha256':crop.encoded_sha256,'width':512,'height':512}
            cohort_pin=save(local/'cohort.json',cohort)
            inputs={'schema_version':1,'cohort_sha256':cohort_pin['sha256'],'samples':[{'role':'QUERY','sample_id':feature_request['sample_id'],
                'image_path':str(local/'crop.png'),'image_sha256':crop.encoded_sha256,'decoded_pixel_sha256':pixel,'width':512,'height':512}]}
            input_pin=save(local/'inputs.json',inputs)
            broker_pin=save(local/'binding.json',{'schema_version':1,'purpose':'server_owned_native512_crop_query_v2','session_id':session,'inputs':input_pin,'cohort':cohort_pin})
            sources=deepcopy(self.static['source_pins'])
            for name in ('crop.png','operator-request.json','cohort.json','inputs.json','binding.json'):
                p=local/name;sources.append({**pin(p),'bytes':p.stat().st_size})
            freeze=save(qa/'source-freeze.json',{'schema_version':1,'review_state':'Root_reviewed_frozen','static_registration':self.source_pin,
                'dynamic_data':'server_owned_confirmed_native512_fullframe_QUERY1_only','source_pins':sources})
            self.last={'session_id':session,'state':'preparing','binding':binding,'feature_request':feature_request,'freeze':freeze,'request_sha256':digest(request)}
            parent=self._parent();parent.configure(broker_pin['path']);prepared=parent.prepare(freeze['path']);self.last['prepared']=prepared
            require(prepared['state']=='prepared_no_compute','QUERY_admission_or_preparation_unavailable')
            self.review.validate_current_binding(request['inspection_id'],binding,model=self.recipe.binding,**expected)
            self.last['state']='executing';execution=parent.execute(freeze['path']);self.last['execution']=execution
            require(execution['state']=='complete_unscored','actual_QUERY_not_complete')
            report_metadata=deepcopy(execution['receipt']);report_pin=closed_report_pin(report_metadata);closed=doc(report_pin['path'],report_pin['sha256'])
            self.last['query_report_metadata']=report_metadata
            self.last.update(state='QUERY_closed',cleanup_verified=closed.get('cleanup_verified'),source_post_verified=closed.get('source_post_verified'),ssh_connection_closed=closed.get('ssh_connection_closed'))
            value=self.adapter.assess(request,image_path,report_pin)
            value.update(query_session_id=session,query_job_id=closed['job_id'],closed_query_report=report_pin,query_report_metadata=report_metadata,feature_request=feature_request,source_registration=self.source_pin,
                recipe_id=self.recipe.policy()['recipe_id'])
            result_pin=save(qa/'image-assessment.json',value);result={**value,'retained_assessment':result_pin}
            self.last.update(state='complete_image_assessment',retained_assessment=result_pin)
            return result
        except BaseException as error:
            if self.last is not None:
                self.last.update(state='failed_preserved_not_performance_zero',error_type=type(error).__name__)
                if self.adapter.last_verified_feature is not None:self.last['cleanup_verified']=self.adapter.last_verified_feature.cleanup_verified
                save(ROOT/QA/self.last['session_id']/'image-assessment-failure.json',self.last)
            raise
        finally:self.lock.release()

    def verify_result(self,result,request,image_path):
        """저장 결과를 원 확인 이력으로 재열람한다. 현재 ROI로 바꿔치기하지 않는다."""
        self.verifier._sources();self.recipe.verify_qualification();request=deepcopy(request)
        retained=result['retained_assessment'];stored=doc(retained['path'],retained['sha256'])
        require({k:v for k,v in result.items() if k!='retained_assessment'}==stored and Path(retained['path']).resolve()==ROOT/QA/stored['query_session_id']/'image-assessment.json','retained_image_assessment_changed')
        require(stored['request_sha256']==digest(request) and stored['model_binding']==self.recipe.binding.model_dump() and stored['source_registration']==self.source_pin,'stored_image_policy_request')
        binding=stored['reference_binding'];confirmation=binding['confirmation'];base={k:v for k,v in request.items() if k not in ('provider_registration_sha256','inspection_snapshot_sha256')}
        require(binding['request']==base and binding['request_sha256']==digest(base) and binding['confirmation_sha256']==digest(confirmation),'stored_confirmation_request_binding')
        for key in ('inspection_id','image','roi_version','roi_sha256','regions','view'):require(confirmation[key]==request[key],'original_photo_ROI_confirmation')
        ref=confirmation['reference'];require(self.review.reference(ref['reference_id'],ref['version'])['document_sha256']==ref['document_sha256']
            and any(r.get('confirmation')==confirmation for r in self.review.history(request['inspection_id'])),'retained_original_confirmation_history')
        f=deepcopy(stored['feature_request']);require(f['operator_request_sha256']==digest(request) and Path(f['image_path']).resolve()==Path(image_path).resolve(),'retained_mean_source_photo')
        require(closed_report_pin(stored['query_report_metadata'])==stored['closed_query_report'],'original_parent_receipt_metadata_changed')
        verified=self.verifier.verify(stored['closed_query_report'],f)
        require(verified.mean_feature_sha256==stored['mean_feature_sha256'] and verified.receipt_pin==stored['image_assessment']['execution_receipt'],'same_closed_mean_and_image_head_receipt')
        assessment_presentation(stored,'ko');assessment_presentation(stored,'vi')
        return deepcopy(result)

    def public_result(self,result):
        """모델·특징·서버 경로 없이 화면과 보고서가 공통으로 쓰는 투영."""
        a=result['image_assessment'];ref=result['reference_binding']['confirmation']['reference']
        return {'schema_version':1,'role':'CASTING_NATIVE512_IMAGE_ASSESSMENT','recipe_id':result['recipe_id'],'policy_sha256':result['model_binding']['policy_sha256'],'model_binding':deepcopy(result['model_binding']),
            'request_sha256':result['request_sha256'],'image':deepcopy(result['image']),'roi_version':result['roi_version'],'roi_sha256':result['roi_sha256'],'ROI_reference':deepcopy(ref),
            'analysis_regions':deepcopy(result['reference_binding']['confirmation']['regions']),
            'image_assessment':{k:deepcopy(a[k]) for k in ('is_defect','logit','cutoff','positive_rule','normal_CAL_count','score_is_probability','confidence','localization','defect_type')},
            'execution':{'session_id':result['query_session_id'],'job_id':result['query_job_id'],'receipt_sha256':result['closed_query_report']['sha256']},
            'execution_id':result['query_job_id'],'execution_receipt_sha256':result['closed_query_report']['sha256'],
            'presentation':{lang:{k:v for k,v in assessment_presentation(result,lang).items() if k!='execution_receipt'} for lang in ('ko','vi')},
            'factory_qualified':False,'operator_review_decision_changed':False}
