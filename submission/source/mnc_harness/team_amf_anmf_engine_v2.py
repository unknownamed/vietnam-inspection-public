"""Explicit AMF/ANMF supplied-head image/semantic engine; original three engines stay intact."""
from copy import deepcopy
from pathlib import Path
from threading import Event,Lock
from uuid import uuid4
import json,math,os
from .manual_roi import digest
from .team_amf_anmf_contract_v2 import ROOT,ROLE,CALIBRATION,Registration,Recipe,path,read,pin,save,require
from .team_amf_anmf_runner_v2 import run

class TeamImageEngine:
    def __init__(self,reviews,registration,catalog_sha256):
        self.registration=Registration(registration);self.source_pin=registration;self.recipe=Recipe(self.registration,catalog_sha256)
        self.review=reviews;self.lock=Lock();self.last=None;self.stop=Event()
    def verify_sources(self):self.registration.verify()
    def assess(self,request,image_path):
        require(self.lock.acquire(False),'one_local_owned_model_at_a_time');self.last=None
        try:
            require(os.environ.get('CUDA_VISIBLE_DEVICES')=='','API_has_no_GPU_context')
            from uuid import UUID
            require(str(UUID(self.owner_session_id))==self.owner_session_id,'exact_service_owner_UUID')
            self.verify_sources();product=self.registration.product(request,image_path);require(not self.stop.is_set(),'cancel_before_engine_entry')
            request=deepcopy(request)
            current=self.review.get(request['inspection_id'])
            bound=self.review.execution_binding(request['inspection_id'],model=self.recipe.binding,expected_revision=request['inspection_revision'],expected_roi_version=request['roi_version'],expected_review_revision=current['review']['review_revision'])
            require(bound['request']==request,'exact_current_reference_request')
            session=str(uuid4());directory=ROOT/'runtime/team-AMF-ANMF-manual-queries-v2'/self.owner_session_id/session
            directory.mkdir(parents=True,exist_ok=False)
            image=pin(image_path);require(image['sha256']==request['image']['image_sha256'],'original_image')
            manifest={'project_root':str(ROOT),'registration':self.source_pin,'product':product,'image':image,
                'decoded_pixel_sha256':request['image']['decoded_pixel_sha256'],'raw_RGB_sha256':self.registration.image_identity(image_path)[0], 'owner_session_id':self.owner_session_id,'size':[request['image']['width'],request['image']['height']],
                'operator_request':save(directory/'operator-request.json',request),'role':'confirmed_original_product_fullframe_QUERY_ONLY'}
            ref=save(directory/'manifest.json',manifest)
            self.last={'session_id':session,'directory':str(directory),'manifest':ref,'state':'running'}
            closed,completion=run(self.registration,ref,self.stop);self.last.update(state=closed['state'],completion=completion,resource_closure_verified=closed['resource_closure_verified'])
            require(closed['state']=='complete_owned_team_query_resources_closed' and closed['resource_closure_verified'],'closed_success_not_cancel_or_partial')
            worker=json.loads(read(closed['closed_worker_result']));require(worker['manifest_sha256']==ref['sha256'] and worker['product']==product,'worker_manifest_product')
            score=worker['raw_image_score'];cut=CALIBRATION[product][1]
            require(type(score) is float and math.isfinite(score) and 0<=score<=1 and worker['cutoff']==cut and worker['is_defect']==(score>cut),'raw_original_decision')
            value={'schema_version':1,'role':ROLE,'request_sha256':digest(request),'model_binding':self.recipe.binding.model_dump(),
                'product':product,'image':request['image'],'roi_version':request['roi_version'],'roi_sha256':request['roi_sha256'],'reference_binding':bound,
                'image_assessment':{'is_defect':worker['is_defect'],'raw_score':score,'cutoff':cut,'positive_rule':'strict_greater_ties_normal','score_is_probability':False,'confidence':None,'defect_type':None,'instance_boxes':None},
                'semantic_map':closed['semantic_map'],'semantic_positive_pixels':worker['semantic_positive_pixels'],
                'actual_backbone_forwards':1,'new_optimizer_updates':0,'REF_CAL_forwards':0,'type_model_calls':0,
                'cleanup_verified':True,'remaining_processes':0,'source_post_verified':True,'owned_completion':completion,'closed_worker_result':closed['closed_worker_result'],
                'manifest':ref,'source_registration':self.source_pin,'query_session_id':session,'owner_session_id':self.owner_session_id,'factory_qualified':False,'operator_review_decision_changed':False,
                'ROI_role':'confirmed_scope_only_fullframe_not_ROI_local_prediction','local_only':True,'input_role':'operator_supplied_manual_service','SSH':False}
            kept=save(directory/'image-assessment.json',value)
            return {**value,'retained_assessment':kept}
        finally:self.lock.release()
    def verify_result(self,result,request,image_path):
        self.verify_sources();self.registration.product(request,image_path)
        kept=result['retained_assessment'];stored=json.loads(read(kept));require(stored=={k:v for k,v in result.items() if k!='retained_assessment'},'retained_bytes')
        directory=ROOT/'runtime/team-AMF-ANMF-manual-queries-v2'/stored['owner_session_id']/stored['query_session_id']
        require(path(kept['path'])==directory/'image-assessment.json' and stored['source_registration']==self.source_pin and stored['model_binding']==self.recipe.binding.model_dump() and stored['request_sha256']==digest(request),'retained_scope_source_request')
        manifest=json.loads(read(stored['manifest']));require(path(manifest['image']['path'])==path(image_path) and manifest['image']['sha256']==request['image']['image_sha256'] and manifest['owner_session_id']==stored['owner_session_id'],'retained_photo_and_owner')
        closed=json.loads(read(stored['owned_completion']));worker=json.loads(read(stored['closed_worker_result']))
        require(closed['state']=='complete_owned_team_query_resources_closed' and closed['resource_closure_verified'] and closed['cleanup_verified'] and closed['source_post_verified'] and closed['actual_backbone_forwards']==1,'strict_normal_owned_closure')
        require(closed['closed_worker_result']==stored['closed_worker_result'] and closed['semantic_map']==stored['semantic_map'] and worker['manifest_sha256']==stored['manifest']['sha256'],'same_closed_producer')
        read(stored['semantic_map'],8*1024**2)
        require(stored['semantic_map']['sha256']==worker['semantic_map_sha256'] and worker['semantic_positive_pixels']==stored['semantic_positive_pixels'],'same_semantic_payload')
        require(worker['product']==stored['product'] and worker['raw_image_score']==stored['image_assessment']['raw_score'] and worker['cutoff']==CALIBRATION[stored['product']][1] and worker['is_defect'] is stored['image_assessment']['is_defect'],'saved_raw_not_rounded')
        return deepcopy(result)
    def public_result(self,result):
        value=deepcopy(result)
        for k in ('retained_assessment','owned_completion','closed_worker_result','manifest','source_registration','semantic_map'):value.pop(k,None)
        value['image_assessment']={k:v for k,v in value['image_assessment'].items() if k not in ('raw_score','cutoff')}
        return value
