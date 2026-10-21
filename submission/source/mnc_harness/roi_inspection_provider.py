"""Swappable, trusted ROI execution port and atomic operator workflow.

No backend is registered here. A backend must independently verify actual
owned execution/cleanup and ROI qualification; JSON metadata grants no access.
The existing whole-image LocalModelProvider is deliberately incompatible.
"""
from abc import ABC,abstractmethod
from copy import deepcopy
from dataclasses import dataclass
from threading import Lock
from uuid import uuid4
import hashlib
import io
import json
import math
import time

from pydantic import Field,StrictInt
from .contracts import Inspection,Finding,Box,Evidence
from .manual_roi import (Contract,ManualROIStore,ModelBinding,ROIError,request_for,
    validate_result,crop_box_to_native,canonical,digest,contained)
from .storage import Store,RevisionConflict

ROLE='OPERATOR_MANUAL_ROI_INPUTS_ONLY'


class ROIProviderUnavailable(ROIError):pass


@dataclass(frozen=True)
class VerifiedROIAdmission:
    """Returned by trusted code after its real qualification verifier runs."""
    registration_sha256:str
    model_binding:ModelBinding
    product_families:tuple[str,...]
    views:tuple[str,...]
    defect_types:tuple[str,...]
    qualification_receipt:dict
    use_scope:str='development_review'


@dataclass(frozen=True)
class VerifiedROIExecution:
    """Verifier output from retained request/results and actual OS receipts."""
    request_sha256:str
    registration_sha256:str
    predictions:dict
    receipt_pin:dict
    cleanup_verified:bool
    remaining_processes:int
    execution_role:str=ROLE


class OwnedROIBackend(ABC):
    """Application-owned implementation, never supplied through an HTTP body.

    admission() replays ROI-specific qualification, model/catalog/policy pins.
    execute() owns resources/cancellation and returns a retained receipt pin.
    verify() replays that receipt, every immutable ROI input and raw output;
    it must reject whole-image relabelling, foreign jobs and unknown cleanup.
    verify_failure() may prove cleanup after an unsuccessful execution only.
    No implementation of this abstract port starts a model by default.
    """
    test_fixture=False
    @abstractmethod
    def admission(self)->VerifiedROIAdmission:...
    def admission_for_request(self,request)->VerifiedROIAdmission:return self.admission()
    @abstractmethod
    def execute(self,request,image_path)->dict:...
    @abstractmethod
    def verify(self,receipt_pin,request)->VerifiedROIExecution:...
    def verify_failure(self,request)->VerifiedROIExecution|None:return None


@dataclass(frozen=True)
class ImmutableROICrop:
    roi_id:str
    region_json:str
    encoded_png:bytes
    encoded_sha256:str
    pixel_sha256:str
    width:int
    height:int


def prepare_roi_crops(request,image_path):
    """Actual native RGB crops; no padding, model resize or inference occurs."""
    from PIL import Image
    from pathlib import Path
    path=Path(image_path)
    if path.is_symlink() or getattr(path.lstat(),'st_file_attributes',0)&0x400 or path.stat().st_nlink!=1:
        raise ROIError('roi_source_image_alias')
    if not 0<path.stat().st_size<=64*1024**2:raise ROIError('roi_source_image_bounds')
    raw=path.read_bytes();image=request['image']
    if sum(r['width']*r['height'] for r in request['regions'])>20_000_000:raise ROIError('roi_total_crop_pixels_exceeded')
    if hashlib.sha256(raw).hexdigest()!=image['image_sha256']:raise ROIError('roi_source_image_changed')
    with Image.open(io.BytesIO(raw)) as photo:
        if photo.format!='PNG' or photo.mode!='RGB' or photo.size!=(image['width'],image['height']) or getattr(photo,'n_frames',1)!=1:
            raise ROIError('roi_canonical_source_image_required')
        photo.load();pixel=hashlib.sha256(('RGB:%dx%d:'%photo.size).encode()+photo.tobytes()).hexdigest()
        if pixel!=image['decoded_pixel_sha256']:raise ROIError('roi_source_pixels_changed')
        crops=[];encoded_bytes=0
        for r in request['regions']:
            if not contained(r,{'x':0,'y':0,'width':photo.width,'height':photo.height}):raise ROIError('roi_crop_outside_image')
            cropped=photo.crop((r['x'],r['y'],r['x']+r['width'],r['y']+r['height']))
            output=io.BytesIO();cropped.save(output,format='PNG');encoded=output.getvalue()
            encoded_bytes+=len(encoded)
            if encoded_bytes>64*1024**2:raise ROIError('roi_total_crop_bytes_exceeded')
            crops.append(ImmutableROICrop(r['id'],canonical(r),encoded,hashlib.sha256(encoded).hexdigest(),
                hashlib.sha256(('RGB:%dx%d:'%cropped.size).encode()+cropped.tobytes()).hexdigest(),cropped.width,cropped.height))
    if path.read_bytes()!=raw:raise ROIError('roi_source_image_changed_during_crop')
    return tuple(crops)


class OwnedROICropEngine(ABC):
    """Implement per-model own runtime/receipt checks; input is crop bytes only.

    A real registration must qualify this ROI role, crop geometry and policy.
    The existing fixed-size whole-photo executor does not meet this contract.
    """
    test_fixture=False
    @abstractmethod
    def admission(self)->VerifiedROIAdmission:...
    def admission_for_request(self,request)->VerifiedROIAdmission:return self.admission()
    @abstractmethod
    def execute(self,request,crops:tuple[ImmutableROICrop,...])->dict:...
    @abstractmethod
    def verify(self,receipt_pin,request)->VerifiedROIExecution:...
    def verify_failure(self,request)->VerifiedROIExecution|None:return None


class RegisteredROICropAdapter(OwnedROIBackend):
    """Concrete model-neutral bridge; no engine is selected or enabled here."""
    def __init__(self,engine,image_resolver):
        if not isinstance(engine,OwnedROICropEngine) or not callable(image_resolver):
            raise ROIProviderUnavailable('roi_typed_owned_crop_engine_required')
        self.engine=engine;self.image_resolver=image_resolver;self.test_fixture=engine.test_fixture
    def admission(self):return self.engine.admission()
    def admission_for_request(self,request):return self.engine.admission_for_request(deepcopy(request))
    def execute(self,request,image_path):
        if str(image_path)!=str(self.image_resolver(request['inspection_id'])):raise ROIError('roi_store_image_path_changed')
        return self.engine.execute(deepcopy(request),prepare_roi_crops(request,image_path))
    def verify(self,receipt_pin,request):
        proof=self.engine.verify(receipt_pin,deepcopy(request))
        if type(proof) is not VerifiedROIExecution:raise ROIError('roi_actual_owned_execution_receipt_required')
        crops={r.roi_id:r for r in prepare_roi_crops(request,self.image_resolver(request['inspection_id']))}
        rows=proof.predictions.get('crops')
        if type(rows) is not list or len(rows)!=len(crops):raise ROIError('roi_actual_crop_pixels_required')
        for row in rows:
            expected=crops.get(row.get('roi_id')) if type(row) is dict else None
            if expected is None or row.get('crop_pixel_sha256')!=expected.pixel_sha256 or canonical(row.get('region'))!=expected.region_json:
                raise ROIError('roi_actual_crop_pixels_required')
        return proof
    def verify_failure(self,request):return self.engine.verify_failure(deepcopy(request))


def sha(value):return type(value) is str and len(value)==64 and all(c in '0123456789abcdef' for c in value)
def pin(value):return type(value) is dict and set(value)=={'path','sha256'} and type(value['path']) is str and bool(value['path']) and sha(value['sha256'])


def checked_admission(backend,*,request=None):
    value=backend.admission() if request is None else backend.admission_for_request(deepcopy(request))
    if (type(value) is not VerifiedROIAdmission or type(value.model_binding) is not ModelBinding
            or not sha(value.registration_sha256) or not pin(value.qualification_receipt)
            or value.use_scope not in ('development_review','validated_pilot')
            or any(type(v) is not tuple or not v or len(v)!=len(set(v)) or any(type(k) is not str or not k for k in v)
                for v in (value.product_families,value.views,value.defect_types))
            or not set(value.defect_types)<= {'surface_defect_suspected','scratch','dent','burr','contamination','crack','missing','deformation'}):
        raise ROIProviderUnavailable('roi_verified_backend_admission_required')
    return value


def admission_document(value):
    return {'registration_sha256':value.registration_sha256,'model_binding':value.model_binding.model_dump(),
        'product_families':list(value.product_families),'views':list(value.views),'defect_types':list(value.defect_types),
        'qualification_receipt':deepcopy(value.qualification_receipt),'use_scope':value.use_scope}


def project_execution(proof,request,admission):
    """Map actual per-ROI resized coordinates, preserving native ROI bounds."""
    if (type(proof) is not VerifiedROIExecution or proof.request_sha256!=digest(request)
            or proof.registration_sha256!=admission.registration_sha256 or proof.execution_role!=ROLE
            or proof.cleanup_verified is not True or type(proof.remaining_processes) is not int or proof.remaining_processes!=0
            or not pin(proof.receipt_pin)):
        raise ROIError('roi_actual_owned_execution_receipt_required')
    raw=proof.predictions
    if (type(raw) is not dict or set(raw)!={'role','request_sha256','crops'} or raw['role']!='OPERATOR_ROI_CROP_PREDICTIONS'
            or raw['request_sha256']!=digest(request) or type(raw['crops']) is not list):
        raise ROIError('roi_crop_execution_required')
    regions={r['id']:r for r in request['regions']};seen=set();findings=[]
    for crop in raw['crops']:
        if (type(crop) is not dict or set(crop)!={'roi_id','region','crop_pixel_sha256','input_width','input_height','resize_policy','detections'}
                or crop['roi_id'] not in regions or crop['roi_id'] in seen or crop['region']!=regions[crop['roi_id']]
                or not sha(crop['crop_pixel_sha256']) or type(crop['input_width']) is not int or type(crop['input_height']) is not int
                or not 0<crop['input_width']<=8192 or not 0<crop['input_height']<=8192
                or crop['resize_policy']!='affine_resize_without_padding_clip_to_ROI_v1'
                or type(crop['detections']) is not list or len(crop['detections'])>200):
            raise ROIError('roi_exact_crop_mapping_required')
        seen.add(crop['roi_id'])
        for index,d in enumerate(crop['detections']):
            if (type(d) is not dict or set(d)!={'xyxy','defect_type'} or d['defect_type'] not in admission.defect_types):
                raise ROIError('roi_supported_defect_type_required')
            box=crop_box_to_native(crop['region'],d['xyxy'],input_width=crop['input_width'],input_height=crop['input_height'])
            findings.append({'id':digest({'request':digest(request),'roi':crop['roi_id'],'index':index}),
                'roi_id':crop['roi_id'],'box':box,'defect_type':d['defect_type'],'confidence':None})
    if seen!=set(regions) or len(findings)>200:raise ROIError('roi_all_saved_regions_required')
    result={'schema_version':1,'role':'OPERATOR_MANUAL_ROI_RESULT','request_sha256':digest(request),
        **{k:deepcopy(request[k]) for k in ('inspection_revision','store_binding_sha256','roi_version','roi_sha256','image','model_binding')},
        'findings':findings,'confidence':None}
    return validate_result(result,request)


class ROIReview(Contract):
    expected_revision:StrictInt=Field(ge=1)
    expected_roi_version:StrictInt=Field(ge=1)
    reviewer:str=Field(min_length=1,max_length=100)
    decision:str=Field(pattern='^(ok|ng|hold)$')
    accepted_finding_ids:list[str]=Field(max_length=200)
    note:str|None=Field(default=None,max_length=4000)


def finding_documents(result,image,roi_version,receipt_pin):
    findings=[]
    for row in result['findings']:
        b=row['box'];generic=row['defect_type']=='surface_defect_suspected'
        findings.append(Finding(id=row['id'],origin='model',defect_type='other' if generic else row['defect_type'],
            box=Box(x=b['x']/image['width'],y=b['y']/image['height'],width=b['width']/image['width'],height=b['height']/image['height']),
            confidence=None,evidence=[Evidence(id='roi-execution',title='실행 출처 · ROI 모델 결과',
                title_translations={'ko':'실행 출처 · ROI 모델 결과','vi':'Nguồn thực thi · Kết quả mô hình ROI'},
                excerpt=f'ROI v{roi_version} · 실행 기록 {receipt_pin["sha256"][:12]}',
                excerpt_translations={'ko':f'ROI v{roi_version} · 실행 기록 {receipt_pin["sha256"][:12]}',
                    'vi':f'ROI v{roi_version} · Hồ sơ thực thi {receipt_pin["sha256"][:12]}'})]))
    return [f.model_dump(mode='json') for f in findings]


class ROIInspectionJournal:
    def __init__(self,journal,backend=None,*,allow_test_fixtures=False):
        if type(journal) is not ManualROIStore:raise ROIError('roi_typed_manual_journal_required')
        if backend is not None and (not isinstance(backend,OwnedROIBackend) or backend.test_fixture and not allow_test_fixtures):
            raise ROIProviderUnavailable('roi_trusted_owned_backend_required')
        self.manual=journal;self.store=journal.store;self.backend=backend;self.lock=Lock()
        with self.store._connection() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS roi_provider_attempts(token TEXT PRIMARY KEY,inspection_id TEXT NOT NULL,state TEXT NOT NULL,document TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS roi_provider_results(inspection_id TEXT NOT NULL,revision INTEGER NOT NULL,document TEXT NOT NULL,PRIMARY KEY(inspection_id,revision));
                CREATE TABLE IF NOT EXISTS roi_provider_owner(id INTEGER PRIMARY KEY CHECK(id=1),token TEXT);
                INSERT OR IGNORE INTO roi_provider_owner VALUES(1,NULL);''')

    def admission(self,request=None):
        if self.backend is None:raise ROIProviderUnavailable('roi_executor_not_registered')
        return checked_admission(self.backend,request=request)

    def readiness(self):
        try:
            with self.store._connection() as c:
                if c.execute('SELECT token FROM roi_provider_owner WHERE id=1').fetchone()[0] is not None:
                    return {'ready':False,'state':'roi_execution_active_or_cleanup_unknown','confidence':None}
            admission=self.admission()
            return {'ready':True,'state':'registered_roi_provider','model_id':admission.model_binding.model_id,
                'use_scope':admission.use_scope,'confidence':None,'factory_qualified':False}
        except Exception:return {'ready':False,'state':'awaiting_roi_model_registration','confidence':None}

    def get(self,inspection_id):
        value=self.manual.get(inspection_id);value['execution']=self.readiness()
        with self.store._connection() as c:
            row=c.execute('SELECT document FROM roi_provider_results WHERE inspection_id=? AND revision=?',
                (inspection_id,value['inspection']['revision'])).fetchone()
        record=None if row is None else json.loads(row[0])
        current_ids={r['id'] for r in value['inspection']['findings']}
        value['model_result']=None if record is None else {'findings':[r for r in record['result']['findings'] if r['id'] in current_ids],
            'all_findings':record['result']['findings'],'accepted_finding_ids':sorted(current_ids & {r['id'] for r in record['result']['findings']}),
            'review_persisted':value['inspection']['reviewer'] is not None,
            'use_scope':record['admission']['use_scope'],'model_id':record['request']['model_binding']['model_id'],
            'roi_version':record['request']['roi_version'],'receipt_sha256':record['execution_receipt']['sha256'],
            'request_sha256':digest(record['request']),
            'confidence':None,'factory_qualified':False,'final_model_selected':False}
        return value

    def analyze(self,inspection_id,revision,roi_version):
        if not self.lock.acquire(False):raise ROIError('roi_execution_in_progress')
        token=None;request=None;proof=None;dispatch_started=False
        try:
            admission=self.admission();registered=admission_document(admission)
            with self.store._connection() as c:
                c.execute('BEGIN IMMEDIATE')
                if c.execute('SELECT token FROM roi_provider_owner WHERE id=1').fetchone()[0] is not None:
                    raise ROIError('roi_prior_execution_cleanup_unknown')
                current,image,state=self.manual._current(c,inspection_id,revision,roi_version)
                if current.product_family not in admission.product_families or state['view'] not in admission.views:
                    raise ROIProviderUnavailable('roi_provider_product_or_view_not_qualified')
                request=request_for(current,state,image,admission.model_binding)
                request['provider_registration_sha256']=admission.registration_sha256
                request['inspection_snapshot_sha256']=digest(current.model_dump(mode='json'))
                token=str(uuid4());document={'request':request,'admission':registered,'started_at':time.time(),'cleanup_verified':None}
                c.execute('INSERT INTO roi_provider_attempts VALUES(?,?,?,?)',(token,inspection_id,'dispatched',canonical(document)))
                c.execute('UPDATE roi_provider_owner SET token=? WHERE id=1',(token,));c.commit()
            # Revalidate server-owned source/qualification before any resources.
            if admission_document(self.admission())!=registered:raise ROIError('roi_provider_registration_changed')
            dispatch_started=True;retained=self.backend.execute(deepcopy(request),self.store.image_path(inspection_id))
            proof=self.backend.verify(retained,deepcopy(request));result=project_execution(proof,request,admission)
            if admission_document(self.admission())!=registered:raise ROIError('roi_provider_registration_changed')
            with self.store._connection() as c:
                c.execute('BEGIN IMMEDIATE');current,image,state=self.manual._current(c,inspection_id,revision,roi_version)
                actual=request_for(current,state,image,admission.model_binding)
                actual.update(provider_registration_sha256=admission.registration_sha256,inspection_snapshot_sha256=digest(current.model_dump(mode='json')))
                if canonical(actual)!=canonical(request):raise ROIError('roi_request_snapshot_changed')
                if c.execute('SELECT token FROM roi_provider_owner WHERE id=1').fetchone()[0]!=token:raise ROIError('roi_execution_owner_changed')
                findings=finding_documents(result,image,roi_version,proof.receipt_pin)
                state={**state,'observations_revision':None,'observations':[]}
                updated=self.manual._publish(c,current,state,'roi_owned_analysis_committed',findings=findings,
                    model_id=admission.model_binding.model_id,model_version=admission.model_binding.model_sha256,
                    status='analyzed',review_decision='pending',reviewer=None,review_note=None)
                record={'request':request,'result':result,'admission':registered,'execution_receipt':proof.receipt_pin,
                    'committed_revision':updated.revision,'snapshot_sha256':digest(updated.model_dump(mode='json')),'confidence':None,
                    'factory_qualified':False,'final_model_selected':False}
                c.execute('INSERT INTO roi_provider_results VALUES(?,?,?)',(inspection_id,updated.revision,canonical(record)))
                c.execute('UPDATE roi_provider_attempts SET state=?,document=? WHERE token=?',('succeeded',canonical({**document,'receipt':proof.receipt_pin,'cleanup_verified':True,'ended_at':time.time()}),token))
                c.execute('UPDATE roi_provider_owner SET token=NULL WHERE id=1');c.commit()
            return self.get(inspection_id)
        except BaseException as error:
            if token is not None:
                clean=not dispatch_started;receipt=None
                try:
                    if dispatch_started:
                        observed=proof if type(proof) is VerifiedROIExecution else self.backend.verify_failure(deepcopy(request))
                        clean=(type(observed) is VerifiedROIExecution and observed.request_sha256==digest(request)
                            and observed.execution_role==ROLE and observed.cleanup_verified is True
                            and type(observed.remaining_processes) is int and observed.remaining_processes==0
                            and observed.registration_sha256==request['provider_registration_sha256'] and pin(observed.receipt_pin))
                        if clean:receipt=observed.receipt_pin
                except Exception:pass
                with self.store._connection() as c:
                    c.execute('BEGIN IMMEDIATE')
                    c.execute('UPDATE roi_provider_attempts SET state=?,document=? WHERE token=?',
                        ('failed_cleanup_verified' if clean else 'cleanup_unknown',canonical({**document,'cleanup_verified':clean,
                            'receipt':receipt,'error_type':type(error).__name__,'ended_at':time.time()}),token))
                    if clean:c.execute('UPDATE roi_provider_owner SET token=NULL WHERE id=1 AND token=?',(token,))
                    c.commit()
            raise
        finally:self.lock.release()

    def current_record(self,c,current,image,state):
        row=c.execute('SELECT document FROM roi_provider_results WHERE inspection_id=? AND revision=?',(current.id,current.revision)).fetchone()
        if row is None:raise ROIError('roi_current_model_receipt_required')
        value=json.loads(row[0]);request=value['request']
        if (value['snapshot_sha256']!=digest(current.model_dump(mode='json')) or request['image']!=image
                or request['roi_version']!=state['roi_version'] or request['roi_sha256']!=state['roi_sha256']
                or request['store_binding_sha256']!=self.manual.binding_sha256):raise ROIError('roi_current_model_receipt_changed')
        admission=self.admission(request)
        if admission_document(admission)!=value['admission']:raise ROIError('roi_provider_registration_changed')
        proof=self.backend.verify(value['execution_receipt'],request)
        if canonical(project_execution(proof,request,admission))!=canonical(value['result']):raise ROIError('roi_retained_result_changed')
        return value

    def review(self,inspection_id,payload):
        payload=ROIReview.model_validate(payload)
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE');current,image,state=self.manual._current(c,inspection_id,payload.expected_revision,payload.expected_roi_version)
            record=self.current_record(c,current,image,state);ids=payload.accepted_finding_ids
            if len(ids)!=len(set(ids)) or not set(ids)<= {f['id'] for f in record['result']['findings']}:raise ROIError('roi_review_current_finding_ids_required')
            findings=[f for f in finding_documents(record['result'],image,state['roi_version'],record['execution_receipt']) if f['id'] in ids]
            updated=self.manual._publish(c,current,state,'roi_operator_review',findings=findings,review_decision=payload.decision,
                reviewer=payload.reviewer,review_note=payload.note,status='reviewed' if payload.decision in ('ok','ng') else 'analyzed')
            record={**record,'committed_revision':updated.revision,'snapshot_sha256':digest(updated.model_dump(mode='json'))}
            c.execute('INSERT INTO roi_provider_results VALUES(?,?,?)',(inspection_id,updated.revision,canonical(record)));c.commit()
        return self.get(inspection_id)

    def report_context(self,inspection_id,revision=None):
        with self.store._connection() as c:
            c.execute('BEGIN');current=Inspection.model_validate_json(self.store._row(c,inspection_id)['document'])
            if revision is not None and revision!=current.revision:raise RevisionConflict(revision,current.revision)
            from .operator_store import image_identity
            path,image=image_identity(self.store,current);state=self.manual._state(c,current,image)
            record=self.current_record(c,current,image,state)
            image_bytes=path.read_bytes()
            import hashlib
            if hashlib.sha256(image_bytes).hexdigest()!=image['image_sha256']:raise ROIError('roi_report_image_changed')
            return current,image_bytes,state,record
