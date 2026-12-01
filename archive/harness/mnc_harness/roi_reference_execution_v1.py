"""Confirmation gate and immutable reference link around an owned ROI backend.

The existing model backend still proves actual crop inference and OS cleanup.
This adapter only adds the operator-confirmed reference/photo/ROI binding and
checks it again after computation before the existing journal can commit.
"""
from copy import deepcopy
from pathlib import Path
from uuid import uuid4
import json
from dataclasses import replace
from .manual_roi import ROIError,canonical,digest
from .roi_inspection_provider import OwnedROIBackend,VerifiedROIExecution,ROLE
from .dino7b_roi_api_v3 import ROOT,write,doc,require

class ReferenceConfirmedBackend(OwnedROIBackend):
    def __init__(self,backend,review_store,receipt_root):
        if not isinstance(backend,OwnedROIBackend):raise ROIError('roi_reference_owned_backend_required')
        self.backend=backend;self.review=review_store;self.root=Path(receipt_root).resolve();self.last=None
        self.test_fixture=backend.test_fixture

    def admission(self):return self.backend.admission()
    def admission_for_request(self,request):return self.backend.admission_for_request(request)

    def current_binding(self,request):
        state=self.review.get(request['inspection_id'])
        expected={'expected_revision':request['inspection_revision'],'expected_roi_version':request['roi_version'],
            'expected_review_revision':state['review']['review_revision']}
        binding=self.review.execution_binding(request['inspection_id'],model=self.admission().model_binding,**expected)
        require(binding['request']=={k:v for k,v in request.items() if k not in
            ('provider_registration_sha256','inspection_snapshot_sha256')},'reference_and_actual_model_request')
        return binding,expected

    def execute(self,request,image_path):
        self.last=None
        try:binding,expected=self.current_binding(request)
        except BaseException:
            p=write(self.root/str(uuid4())/'reference-rejection.json',{'state':'rejected_before_compute',
                'request_sha256':digest(request),'registration_sha256':request['provider_registration_sha256'],
                'compute_started':False})
            self.last={'preflight':p};raise
        self.last={'delegated':True}
        actual=self.backend.execute(request,image_path)
        proof=self.backend.verify(actual,request)
        self.last={'delegated':True,'verified_proof':proof}
        self.review.validate_current_binding(request['inspection_id'],binding,model=self.admission().model_binding,**expected)
        return write(self.root/str(uuid4())/'reference-execution.json',{'schema_version':1,
            'role':'CONFIRMED_REFERENCE_AND_ACTUAL_OWNED_ROI_EXECUTION','request_sha256':digest(request),
            'reference_binding':binding,'actual_execution':actual})

    def reference_record(self,receipt_pin,request):
        path=Path(receipt_pin['path']).resolve()
        require(path.parent.parent==self.root and path.name=='reference-execution.json','owned_reference_receipt_path')
        record=doc(path,receipt_pin['sha256']);binding=record['reference_binding'];confirmation=binding['confirmation']
        require(record['schema_version']==1 and record['role']=='CONFIRMED_REFERENCE_AND_ACTUAL_OWNED_ROI_EXECUTION'
            and record['request_sha256']==digest(request)
            and binding['request']=={k:v for k,v in request.items() if k not in
                ('provider_registration_sha256','inspection_snapshot_sha256')}
            and binding['request_sha256']==digest(binding['request'])
            and binding['confirmation_sha256']==digest(confirmation),'confirmed_reference_request_link')
        selected=confirmation['reference'];reference=self.review.reference(selected['reference_id'],selected['version'])
        require(reference['document_sha256']==selected['document_sha256']
            and confirmation['inspection_id']==request['inspection_id'] and confirmation['image']==request['image']
            and confirmation['roi_version']==request['roi_version'] and confirmation['roi_sha256']==request['roi_sha256']
            and confirmation['regions']==request['regions'] and confirmation['view']==request['view'],
            'immutable_reference_photo_ROI_confirmation')
        # Replay the confirmation from retained server history. Caller metadata
        # cannot invent an approval or substitute a new operator/reference.
        history=self.review.history(request['inspection_id'])
        require(any(v.get('confirmation')==confirmation for v in history),'retained_operator_confirmation_required')
        return record

    def verify(self,receipt_pin,request):
        if Path(receipt_pin['path']).name=='operator-execution.json':
            return self.backend.verify(receipt_pin,request)  # Preserved pre-reference reports only.
        record=self.reference_record(receipt_pin,request)
        return replace(self.backend.verify(record['actual_execution'],request),receipt_pin=deepcopy(receipt_pin))

    def verify_failure(self,request):
        if self.last is None:return None
        if 'preflight' in self.last:
            p=self.last['preflight'];d=doc(p['path'],p['sha256'])
            require(d['request_sha256']==digest(request) and d['compute_started'] is False,'reference_preflight_binding')
            return VerifiedROIExecution(digest(request),request['provider_registration_sha256'],{},p,True,0)
        proof=self.last.get('verified_proof')
        if (type(proof) is VerifiedROIExecution and proof.request_sha256==digest(request)
                and proof.registration_sha256==request['provider_registration_sha256']
                and proof.execution_role==ROLE and proof.cleanup_verified is True
                and type(proof.remaining_processes) is int and proof.remaining_processes==0):
            return proof
        return self.backend.verify_failure(request)

    def details(self,engine,receipt_pin,request):
        self.verify(receipt_pin,request)
        if Path(receipt_pin['path']).name=='operator-execution.json':
            return {**engine.details(receipt_pin,request),'reference_review_applied':False}
        record=self.reference_record(receipt_pin,request);binding=record['reference_binding']
        return {**engine.details(record['actual_execution'],request),'reference_review_applied':True,
            'ROI_reference':binding['confirmation']['reference'],'ROI_confirmation':binding['confirmation'],
            'ROI_confirmation_sha256':binding['confirmation_sha256']}
