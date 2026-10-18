"""Surface-only resident adapter. Original cold replay remains a separate verifier."""
from copy import deepcopy
from pathlib import Path
from threading import Lock
from uuid import uuid4
from . import Surface_resident_contract_v1 as c
from .Surface_resident_parent_v5 import ROOT,QA,LOCAL,checked,pin,save,path,SurfaceResidentSession
from .Surface_resident_verifier_v2 import verify_query
from .dino7b_surface_location_contract_v1 import require_native_request
from .roi_inspection_provider import prepare_roi_crops
from .manual_roi import digest
OLD_RUNTIME=ROOT/'runtime/surface7b-location-query9-v1'

class SurfaceResidentEngine:
    def __init__(self,cold_engine,*,authority,owner):
        self.cold=cold_engine;self.recipe=cold_engine.recipe;self.reviews=cold_engine.reviews
        self.source_pin=pin(authority);self.static=checked(self.source_pin)
        c.require(self.static.get('review_state')=='Root_reviewed_frozen' and self.static.get('Surface_original7B_resident_product_reviewed')is True
            and self.static['cold_product_registration']==cold_engine.source_pin,'same_original_cold_recipe_plus_explicit_warm_authority')
        self.session=SurfaceResidentSession(authority,owner);self.lock=Lock();self.last=None;self.cancelled=lambda:True
    def verify_sources(self):
        self.cold.verify_sources();c.require(pin(self.source_pin['path'])==self.source_pin,'warm_authority_unchanged')
        for r in self.static['source_pins']:c.require(pin(r['path'])==dict(r,path=str(path(r['path']))),'warm_source_unchanged')
    def assess(self,request,image_path):
        c.require(self.lock.acquire(False),'one_warm_Surface_query');self.last=None
        try:
            self.verify_sources();require_native_request(request,self.recipe.binding)
            current=self.reviews.get(request['inspection_id']);expected={'expected_revision':request['inspection_revision'],'expected_roi_version':request['roi_version'],'expected_review_revision':current['review']['review_revision']}
            bound=self.reviews.execution_binding(request['inspection_id'],model=self.recipe.binding,**expected)
            c.require(bound['request']==request,'current_confirmed_original_request')
            crops=prepare_roi_crops(request,image_path)
            c.require(len(crops)==1 and crops[0].width==2448 and crops[0].height==2048 and crops[0].pixel_sha256==request['image']['decoded_pixel_sha256'],'exact_original_fullframe')
            # Same original once ledger: no rerun of an already-used confirmed binding.
            qid=str(uuid4());save(OLD_RUNTIME/'once'/(digest(bound)+'.json'),{'session_id':qid,'confirmed_binding_sha256':digest(bound),'source_registration':self.source_pin,'automatic_retry':False})
            local=OLD_RUNTIME/qid;local.mkdir(exist_ok=False);qa=QA/self.session.owner/'brokers'/qid;qa.mkdir(parents=True,exist_ok=False)
            original=Path(image_path).read_bytes();c.require(c.sha(original)==request['image']['image_sha256'],'actual_original_image_SHA')
            originalpin=save(local/'original.png',None,raw=original);requestpin=save(local/'operator-request.json',request)
            cohort=save(local/'cohort.json',{'schema_version':1,'role':'SURFACE_FULLFRAME_NATIVE9_INPUT','request':requestpin,'request_sha256':digest(request),'image':request['image'],'region':request['regions'][0],'tile_grid':c.GRID})
            inputs=save(local/'inputs.json',{'schema_version':1,'cohort_sha256':cohort['sha256'],'samples':[{'role':'QUERY','sample_id':digest(request),'image_path':originalpin['path'],**request['image']}]})
            broker=save(local/'binding.json',{'schema_version':1,'purpose':'server_owned_Surface_location_native9_QUERY_v1','session_id':qid,'request':requestpin,'request_sha256':digest(request),'inputs':inputs,'cohort':cohort,'model_binding':request['model_binding']})
            freeze=save(qa/'query-source-freeze.json',{'schema_version':1,'review_state':'Root_reviewed_frozen','static_registration':self.source_pin,'query_broker':broker,'dynamic_data':'same_original_confirmed_fullframe_broker_only','source_pins':self.static['source_pins']+[originalpin,requestpin,cohort,inputs,broker]})
            self.last={'session_id':qid,'broker':broker,'freeze':freeze,'state':'running','owner_session_id':self.session.owner}
            # No fixed True: controller supplies its exact active-token cancellation state.
            receipt=self.session.submit(broker,freeze,self.cancelled);proof=verify_query(receipt,authority=self.source_pin,broker=broker,request=request,image_path=image_path)
            self.reviews.validate_current_binding(request['inspection_id'],bound,model=self.recipe.binding,**expected)
            c.require(not self.cancelled(),'cancelled_result_never_promoted')
            result={'role':'SURFACE_NATIVE9_LOCATION_ASSESSMENT','resident_query':True,'request_sha256':digest(request),'image':deepcopy(request['image']),
                'roi_version':request['roi_version'],'roi_sha256':request['roi_sha256'],'model_binding':self.recipe.binding.model_dump(),
                'image_assessment':{'is_defect':proof['image_score']>c.CUT,'logit':proof['image_score'],'cutoff':c.CUT,'score_is_probability':False,'confidence':None,'defect_type':None},
                'locations':[{**row,'defect_type':None,'confidence':None}for row in proof['locations']],
                'execution_receipt_sha256':receipt['sha256'],'warm_query_receipt':receipt,'owner_session_id':self.session.owner,'sequence':proof['sequence'],'query_session_id':qid,
                'broker':broker,'source_registration':self.source_pin,'reference_binding':bound,
                'cleanup_verified':False,'resource_cleanup_verified':False,'runtime_postexit_verified':None,'remaining_processes':1,
                'actual_backbone_forwards':9,'head_inference_tiles':9,'new_optimizer_updates':0,'REF_CAL_forwards':0,
                'request_quiescent_verified':True,'session_resident_at_request_completion':True,
                'operator_review_decision_changed':False,'factory_qualified':False}
            result['retained_assessment']=save(qa/'surface-assessment.json',result)
            self.last.update(state='complete_warm_query_not_terminal',receipt=receipt)
            return self.verify_result(result,request,image_path)
        finally:self.lock.release()
    def verify_result(self,result,request,image_path):
        if result.get('resident_query')is not True:return self.cold.verify_result(result,request,image_path)
        self.verify_sources();require_native_request(request,self.recipe.binding)
        stored=checked(result['retained_assessment'])
        c.require(stored=={k:v for k,v in result.items()if k!='retained_assessment'} and result['source_registration']==self.source_pin,'retained_warm_source_bytes')
        c.require(path(result['retained_assessment']['path'])==QA/result['owner_session_id']/'brokers'/result['query_session_id']/'surface-assessment.json','exact_warm_retained_namespace')
        proof=verify_query(result['warm_query_receipt'],authority=self.source_pin,broker=result['broker'],request=request,image_path=image_path)
        c.require(result['image_assessment']['logit']==proof['image_score'] and result['image_assessment']['cutoff']==c.CUT and result['image_assessment']['is_defect']==(proof['image_score']>c.CUT)
            and result['locations']==[{**row,'defect_type':None,'confidence':None}for row in proof['locations']]
            and result['actual_backbone_forwards']==result['head_inference_tiles']==9 and result['new_optimizer_updates']==result['REF_CAL_forwards']==0
            and result['cleanup_verified']is False and result['resource_cleanup_verified']is False and result['runtime_postexit_verified']is None,'same_original_math_and_live_scope')
        return deepcopy(result)
    def public_result(self,result):
        if result.get('resident_query')is not True:return self.cold.public_result(result)
        value=deepcopy(result)
        for k in ('broker','retained_assessment','source_registration','reference_binding','warm_query_receipt','owner_session_id','query_session_id'):value.pop(k,None)
        return value
