"""Explicit AMF/ANMF supplied-head image/semantic engine; original three engines stay intact."""
from copy import deepcopy
from pathlib import Path
from threading import Event,Lock
from uuid import uuid4
import json,math,os
from .manual_roi import digest
from .team_amf_anmf_contract_v4 import ROOT,ROLE,CALIBRATION,Registration,Recipe,path,read,pin,save,require,validate_component_seal,public_components
from .team_amf_anmf_runner_v15 import WarmWorker

class TeamImageEngine:
    def __init__(self,reviews,registration,catalog_sha256):
        self.registration=Registration(registration);self.source_pin=registration;self.recipe=Recipe(self.registration,catalog_sha256)
        self.review=reviews;self.lock=Lock();self.last=None;self.stop=Event()
        self.warm=None
    def attach_owner(self,owner):
        require(self.warm is None,'one_fixed_owner_manager');self.owner_session_id=owner;self.warm=WarmWorker(self.registration,owner)
    def close_failed_request(self):
        ref=self.warm.retire('accepted_cancel_or_failed_request_no_retry');closed=json.loads(read(ref))
        self.last={'state':closed['state'],'warm_retirement':ref,'resource_closure_verified':closed['resource_closure_verified'] is True,'source_post_verified':closed['source_post_verified'] is True}
        return self.last
    def verify_sources(self):self.registration.verify()
    def assess(self,request,image_path):
        require(self.lock.acquire(False),'one_local_owned_model_at_a_time');self.last=None
        try:
            require(os.environ.get('CUDA_VISIBLE_DEVICES')=='','API_has_no_GPU_context')
            from uuid import UUID
            require(str(UUID(self.owner_session_id))==self.owner_session_id,'exact_service_owner_UUID')
            self.verify_sources();self.warm.require_ready();product=self.registration.product(request,image_path);require(not self.stop.is_set(),'cancel_before_engine_entry')
            request=deepcopy(request)
            current=self.review.get(request['inspection_id'])
            bound=self.review.execution_binding(request['inspection_id'],model=self.recipe.binding,expected_revision=request['inspection_revision'],expected_roi_version=request['roi_version'],expected_review_revision=current['review']['review_revision'])
            require(bound['request']==request,'exact_current_reference_request')
            session=str(uuid4());directory=ROOT/'runtime/team-AMF-ANMF-warm-queries-v3'/self.owner_session_id/session
            directory.mkdir(parents=True,exist_ok=False)
            image=pin(image_path);require(image['sha256']==request['image']['image_sha256'],'original_image')
            manifest={'project_root':str(ROOT),'registration':self.source_pin,'product':product,'image':image,
                'decoded_pixel_sha256':request['image']['decoded_pixel_sha256'],'raw_RGB_sha256':self.registration.image_identity(image_path)[0], 'owner_session_id':self.owner_session_id,'size':[request['image']['width'],request['image']['height']],
                'operator_request':save(directory/'operator-request.json',request),'role':'confirmed_original_product_fullframe_QUERY_ONLY','warm_worker_id':self.warm.worker_id}
            ref=save(directory/'manifest.json',manifest)
            self.last={'session_id':session,'directory':str(directory),'manifest':ref,'state':'running'}
            closed,completion=self.warm.run(ref,self.stop);self.last.update(state=closed['state'],completion=completion,resource_closure_verified=closed['resource_closure_verified'],query_completion_verified=closed['query_completion_verified'])
            require(closed['state']=='complete_owned_team_warm_query_quiescent_worker_retained' and closed['query_completion_verified'] and closed['warm_worker_retained'],'closed_request_worker_retained_not_cancel_or_partial')
            worker=json.loads(read(closed['closed_worker_result']));require(worker['manifest_sha256']==ref['sha256'] and worker['product']==product,'worker_manifest_product')
            component=validate_component_seal(worker.get('component_type_assessment'),registration=self.registration,manifest_ref=ref,manifest=manifest,worker=worker,sequence=closed['sequence'],sealed=json.loads(read(closed['quiescent'])),completion=closed)
            require(closed.get('component_type_assessment_sha256')==worker['component_type_assessment_sha256'] and closed.get('type_model_calls')==component['actual_type_model_calls'] and closed.get('type_head_load_count')==1,'component_same_owned_completion')
            score=worker['raw_image_score'];cut=CALIBRATION[product][1]
            require(type(score) is float and math.isfinite(score) and 0<=score<=1 and worker['cutoff']==cut and worker['is_defect']==(score>cut),'raw_original_decision')
            value={'schema_version':1,'role':ROLE,'request_sha256':digest(request),'model_binding':self.recipe.binding.model_dump(),
                'product':product,'image':request['image'],'roi_version':request['roi_version'],'roi_sha256':request['roi_sha256'],'reference_binding':bound,
                'image_assessment':{'is_defect':worker['is_defect'],'raw_score':score,'cutoff':cut,'positive_rule':'strict_greater_ties_normal','score_is_probability':False,'confidence':None,'defect_type':None,'instance_boxes':None},
                'semantic_map':closed['semantic_map'],'semantic_positive_pixels':worker['semantic_positive_pixels'],
                'actual_backbone_forwards':1,'new_optimizer_updates':0,'REF_CAL_forwards':0,'type_model_calls':component['actual_type_model_calls'],
                'component_type_assessment':component,'component_type_assessment_sha256':worker['component_type_assessment_sha256'],
                'component_type_binding':self.registration.component_binding(),
                'cleanup_verified':False,'remaining_processes':1,'source_post_verified':True,'query_completion_verified':True,'warm_worker_retained':True,'resource_closure_verified':False,'owned_completion':completion,'closed_worker_result':closed['closed_worker_result'],'warm_quiescent':closed['quiescent'],'model_load_delta':0,
                'manifest':ref,'source_registration':self.source_pin,'query_session_id':session,'owner_session_id':self.owner_session_id,'factory_qualified':False,'operator_review_decision_changed':False,
                'ROI_role':'confirmed_scope_only_fullframe_not_ROI_local_prediction','local_only':True,'input_role':'operator_supplied_manual_service','SSH':False}
            kept=save(directory/'image-assessment.json',value)
            return {**value,'retained_assessment':kept}
        finally:self.lock.release()
    def verify_result(self,result,request,image_path):
        self.verify_sources();self.registration.product(request,image_path)
        kept=result['retained_assessment'];stored=json.loads(read(kept));require(stored=={k:v for k,v in result.items() if k!='retained_assessment'},'retained_bytes')
        directory=ROOT/'runtime/team-AMF-ANMF-warm-queries-v3'/stored['owner_session_id']/stored['query_session_id']
        require(path(kept['path'])==directory/'image-assessment.json' and stored['source_registration']==self.source_pin and stored['model_binding']==self.recipe.binding.model_dump() and stored['request_sha256']==digest(request),'retained_scope_source_request')
        manifest=json.loads(read(stored['manifest']));require(path(manifest['image']['path'])==path(image_path) and manifest['image']['sha256']==request['image']['image_sha256'] and manifest['owner_session_id']==stored['owner_session_id'],'retained_photo_and_owner')
        require(manifest['registration']==self.source_pin and manifest['product']==stored['product']
            and manifest['decoded_pixel_sha256']==request['image']['decoded_pixel_sha256']
            and path(manifest['operator_request']['path'])==directory/'operator-request.json'
            and json.loads(read(manifest['operator_request']))==request,'retained_component_operator_request_manifest')
        closed=json.loads(read(stored['owned_completion']));worker=json.loads(read(stored['closed_worker_result']))
        require(closed['state']=='complete_owned_team_warm_query_quiescent_worker_retained' and closed['query_completion_verified'] is True and closed['source_post_verified'] is True and closed['warm_worker_retained'] is True and closed['resource_closure_verified'] is False and closed['actual_backbone_forwards']==1,'strict_normal_request_quiescent_not_GPU_absence')
        quiescent=json.loads(read(stored['warm_quiescent']))
        require(closed['quiescent']==stored['warm_quiescent'] and quiescent['result']==closed['closed_worker_result'] and quiescent['manifest_sha256']==stored['manifest']['sha256'] and quiescent['warm_worker_id']==worker['warm_worker_id']==closed['warm_worker_id'] and quiescent['source_post_verified'] is True and quiescent['request_forward_delta']==1 and quiescent['model_load_delta']==0 and worker['load_counts_before']==worker['load_counts_after']=={'backbone_load_count':1,'head_load_count':1,'model_bundle_load_count':1},'saved_same_worker_no_model_reload')
        require(closed['closed_worker_result']==stored['closed_worker_result'] and closed['semantic_map']==stored['semantic_map'] and worker['manifest_sha256']==stored['manifest']['sha256'],'same_closed_producer')
        read(stored['semantic_map'],8*1024**2)
        require(stored['semantic_map']['sha256']==worker['semantic_map_sha256'] and worker['semantic_positive_pixels']==stored['semantic_positive_pixels'],'same_semantic_payload')
        require(worker['product']==stored['product'] and worker['raw_image_score']==stored['image_assessment']['raw_score'] and worker['cutoff']==CALIBRATION[stored['product']][1] and worker['is_defect'] is stored['image_assessment']['is_defect'],'saved_raw_not_rounded')
        component=validate_component_seal(stored.get('component_type_assessment'),registration=self.registration,manifest_ref=stored['manifest'],manifest=manifest,worker=worker,sequence=closed['sequence'],sealed=quiescent,completion=closed)
        require(manifest['warm_worker_id']==worker['warm_worker_id'],'retained_component_manifest_same_worker')
        require(stored['component_type_binding']==self.registration.component_binding()
            and stored['component_type_assessment']==worker['component_type_assessment']
            and stored['component_type_assessment_sha256']==worker['component_type_assessment_sha256']==closed.get('component_type_assessment_sha256')==quiescent.get('component_type_assessment_sha256')
            and type(stored['type_model_calls'])is int and stored['type_model_calls']==closed.get('type_model_calls')==quiescent.get('type_model_calls')==component['actual_type_model_calls']
            and closed.get('type_head_load_count')==quiescent.get('type_head_load_count')==1,'retained_component_result_and_actual_quiescent_join')
        return deepcopy(result)
    def public_result(self,result):
        value=deepcopy(result)
        value['component_type_assessment']=public_components(value['component_type_assessment'])
        value.pop('component_type_assessment_sha256',None);value.pop('component_type_binding',None)
        for k in ('retained_assessment','owned_completion','closed_worker_result','manifest','source_registration','semantic_map','warm_quiescent','owner_session_id'):value.pop(k,None)
        value['image_assessment']={k:v for k,v in value['image_assessment'].items() if k not in ('raw_score','cutoff')}
        return value
