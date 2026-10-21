"""Manual inspection ROIs, distinct from defect annotations and evaluation GT.

Native canonical-image pixels are authoritative. This module starts no model or
process; a compatible, qualified ROI execution provider is still unregistered.
"""
from __future__ import annotations
import hashlib
import json
import math
from typing import Literal
from uuid import UUID,uuid4

from pydantic import BaseModel,ConfigDict,Field,StrictInt,model_validator
from .contracts import Inspection,Finding,Box
from .operator_store import image_identity
from .storage import Store,RevisionConflict,_now


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(v):return hashlib.sha256(canonical(v).encode()).hexdigest()


class ROIError(ValueError):pass


class Contract(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False,str_strip_whitespace=True)


class Region(Contract):
    id:str
    label:str=Field(default='',max_length=64)
    x:StrictInt=Field(ge=0)
    y:StrictInt=Field(ge=0)
    width:StrictInt=Field(gt=0)
    height:StrictInt=Field(gt=0)

    @model_validator(mode='after')
    def identity(self):
        if str(UUID(self.id))!=self.id:raise ValueError('roi_canonical_uuid_required')
        return self


class ROIUpdate(Contract):
    expected_revision:StrictInt=Field(ge=1)
    expected_roi_version:StrictInt=Field(ge=0)
    view:str=Field(min_length=1,max_length=80)
    regions:list[Region]=Field(max_length=32)
    part_number:str|None=Field(default=None,max_length=120)


class PartNumberUpdate(Contract):
    expected_revision:StrictInt=Field(ge=1)
    expected_roi_version:StrictInt=Field(ge=0)
    part_number:str=Field(max_length=120)


class PresetSave(Contract):
    expected_revision:StrictInt=Field(ge=1)
    expected_roi_version:StrictInt=Field(ge=1)
    expected_preset_version:StrictInt=Field(ge=0)


class BoundVersion(Contract):
    expected_revision:StrictInt=Field(ge=1)
    expected_roi_version:StrictInt=Field(ge=1)


class PresetApply(Contract):
    expected_revision:StrictInt=Field(ge=1)
    expected_roi_version:StrictInt=Field(ge=0)
    preset_key:str=Field(pattern='^[0-9a-f]{64}$')
    preset_version:StrictInt=Field(ge=1)


class Observation(Contract):
    id:str
    roi_id:str
    box:Region
    defect_type:Literal['scratch','dent','burr','contamination','crack','missing','deformation','other']='other'
    observation:str=Field(default='',max_length=4000)

    @model_validator(mode='after')
    def identity(self):
        if str(UUID(self.id))!=self.id or self.box.id!=self.id:raise ValueError('roi_observation_identity_required')
        return self


class ObservationUpdate(Contract):
    expected_revision:StrictInt=Field(ge=1)
    expected_roi_version:StrictInt=Field(ge=1)
    reviewer:str=Field(min_length=1,max_length=100)
    observations:list[Observation]=Field(max_length=200)


class ModelBinding(Contract):
    """Binding data only: this type grants no model/ROI execution authority."""
    model_id:str=Field(min_length=1,max_length=160)
    model_sha256:str=Field(pattern='^[0-9a-f]{64}$')
    policy_sha256:str=Field(pattern='^[0-9a-f]{64}$')
    catalog_sha256:str=Field(pattern='^[0-9a-f]{64}$')


def contained(inner,outer):
    return (outer['x']<=inner['x'] and outer['y']<=inner['y']
        and inner['x']+inner['width']<=outer['x']+outer['width']
        and inner['y']+inner['height']<=outer['y']+outer['height'])


def validate_regions(regions,width,height):
    values=[Region.model_validate(r).model_dump() for r in regions]
    if len(values)>32 or len({r['id'] for r in values})!=len(values):raise ROIError('roi_unique_max32_required')
    if any(not contained(r,{'x':0,'y':0,'width':width,'height':height}) for r in values):raise ROIError('roi_outside_native_image')
    return values


def crop_box_to_native(region,xyxy,*,input_width,input_height):
    """Explicit crop/resize inverse; clip to ROI then original native geometry.

    No crop is executed here. Letterbox padding would require another explicit
    policy and is not silently assumed by this affine no-padding contract.
    """
    region=Region.model_validate(region).model_dump()
    if (type(xyxy) not in (list,tuple) or len(xyxy)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in xyxy)
            or type(input_width) is not int or type(input_height) is not int or min(input_width,input_height)<=0):
        raise ROIError('roi_finite_crop_coordinates_required')
    x1,y1,x2,y2=xyxy
    if x2<=x1 or y2<=y1:raise ROIError('roi_degenerate_crop_box')
    x1=max(0,min(input_width,x1));x2=max(0,min(input_width,x2));y1=max(0,min(input_height,y1));y2=max(0,min(input_height,y2))
    if x2<=x1 or y2<=y1:raise ROIError('roi_crop_box_outside')
    return {'x':region['x']+x1/input_width*region['width'],'y':region['y']+y1/input_height*region['height'],
        'width':(x2-x1)/input_width*region['width'],'height':(y2-y1)/input_height*region['height']}


def request_for(inspection,state,image,model):
    if type(model) is not ModelBinding:raise ROIError('roi_typed_server_model_binding_required')
    if not state['regions'] or state['image']!=image:raise ROIError('roi_saved_current_regions_required')
    return {'schema_version':1,'role':'OPERATOR_MANUAL_ROI_INPUTS_ONLY','inspection_id':inspection.id,
        'inspection_revision':inspection.revision,'store_binding_sha256':state['store_binding_sha256'],
        'image':image,'product_key':state['product_key'],'product_family':state['product_family'],'view':state['view'],
        'roi_version':state['roi_version'],'roi_sha256':state['roi_sha256'],'regions':state['regions'],
        'preset':state['preset'],'coordinates':'canonical_original_pixels_xywh','crop_policy':'affine_resize_without_padding_clip_to_ROI_v1',
        'model_binding':model.model_dump(),'inspection_ROIs_are_defect_GT':False,'confidence':None}


def validate_result(value,request):
    """Schema/binding only; never a substitute for actual provider receipts."""
    fields={'schema_version','role','request_sha256','inspection_revision','store_binding_sha256','roi_version','roi_sha256','image','model_binding','findings','confidence'}
    if (type(value) is not dict or set(value)!=fields or type(value['schema_version']) is not int or value['schema_version']!=1
            or value['role']!='OPERATOR_MANUAL_ROI_RESULT' or value['request_sha256']!=digest(request) or value['confidence'] is not None
            or any(canonical(value[k])!=canonical(request[k]) for k in ('inspection_revision','store_binding_sha256','roi_version','roi_sha256','image','model_binding'))
            or type(value['findings']) is not list or len(value['findings'])>200):raise ROIError('roi_result_binding_changed')
    regions={r['id']:r for r in request['regions']};ids=set()
    for finding in value['findings']:
        if (type(finding) is not dict or set(finding)!={'id','roi_id','box','defect_type','confidence'}
                or type(finding['id']) is not str or not 1<=len(finding['id'])<=160 or type(finding['roi_id']) is not str
                or finding['roi_id'] not in regions or finding['id'] in ids or finding['confidence'] is not None
                or finding['defect_type'] not in ('surface_defect_suspected','scratch','dent','burr','contamination','crack','missing','deformation','other')):
            raise ROIError('roi_result_finding_invalid')
        box=finding['box']
        if (type(box) is not dict or set(box)!={'x','y','width','height'}
                or any(type(v) not in (int,float) or not math.isfinite(v) for v in box.values())
                or box['width']<=0 or box['height']<=0 or not contained(box,regions[finding['roi_id']])):raise ROIError('roi_result_outside_inspection_region')
        ids.add(finding['id'])
    return value


class ManualROIStore:
    def __init__(self,store):
        if type(store) is not Store:raise ROIError('roi_typed_store_required')
        self.store=store
        with store._connection() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS manual_roi_identity(id INTEGER PRIMARY KEY CHECK(id=1),document TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS manual_roi_state(inspection_id TEXT PRIMARY KEY,version INTEGER NOT NULL,document TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS manual_roi_history(inspection_id TEXT NOT NULL,version INTEGER NOT NULL,document TEXT NOT NULL,PRIMARY KEY(inspection_id,version));
                CREATE TABLE IF NOT EXISTS manual_roi_presets(preset_key TEXT NOT NULL,version INTEGER NOT NULL,document TEXT NOT NULL,PRIMARY KEY(preset_key,version));''')
            c.execute('BEGIN IMMEDIATE');row=c.execute('SELECT document FROM manual_roi_identity WHERE id=1').fetchone()
            if row:
                binding=json.loads(row[0])
                if binding['root']!=str(store.root) or binding['database']!=str(store.db_path):raise ROIError('roi_store_identity_changed')
            else:
                binding={'schema_version':1,'store_uuid':str(uuid4()),'root':str(store.root),'database':str(store.db_path)}
                c.execute('INSERT INTO manual_roi_identity VALUES(1,?)',(canonical(binding),))
            self.binding_sha256=digest(binding);c.commit()

    def _state(self,c,current,image):
        row=c.execute('SELECT document FROM manual_roi_state WHERE inspection_id=?',(current.id,)).fetchone()
        if row:
            value=json.loads(row['document'])
            if value['store_binding_sha256']!=self.binding_sha256:raise ROIError('roi_store_identity_changed')
            if value['image']!=image:raise ROIError('roi_image_identity_changed')
            if value['product_family']!=current.product_family or value['product_key']!=(current.part_number or current.product_family):raise ROIError('roi_product_identity_changed')
            return value
        return {'schema_version':1,'inspection_id':current.id,'store_binding_sha256':self.binding_sha256,'roi_version':0,'image':image,
            'product_key':current.part_number or current.product_family,'product_family':current.product_family,
            'view':'front','regions':[],'roi_sha256':digest([]),'preset':None,'observations_revision':None,'observations':[],'updated_at':None}

    def get(self,inspection_id):
        with self.store._connection() as c:
            c.execute('BEGIN')
            current=Inspection.model_validate_json(self.store._row(c,inspection_id)['document']);_,image=image_identity(self.store,current)
            state=self._state(c,current,image)
        return {'inspection':current.model_dump(mode='json'),'roi':state,'execution':{'ready':False,'state':'awaiting_roi_model_registration',
            'confidence':None,'auto_ROI_required':False},'findings_current':state['observations_revision']==current.revision}

    def _current(self,c,inspection_id,revision,roi_version):
        current=Inspection.model_validate_json(self.store._row(c,inspection_id)['document'])
        if current.revision!=revision:raise RevisionConflict(revision,current.revision)
        _,image=image_identity(self.store,current);state=self._state(c,current,image)
        if state['roi_version']!=roi_version:raise ROIError('roi_version_conflict')
        return current,image,state

    def _publish(self,c,current,state,event,**changes):
        document=current.model_dump(mode='json');document.update(changes,revision=current.revision+1,updated_at=_now())
        updated=Inspection.model_validate(document)
        c.execute('UPDATE inspections SET revision=?,document=? WHERE id=? AND revision=?',
            (updated.revision,updated.model_dump_json(),current.id,current.revision))
        self.store._history_entry(c,updated,event)
        c.execute('INSERT OR REPLACE INTO manual_roi_state VALUES(?,?,?)',(current.id,state['roi_version'],canonical(state)))
        return updated

    def _save(self,c,current,image,previous,view,regions,preset=None,part_number=None):
        regions=validate_regions(regions,image['width'],image['height'])
        number=current.part_number if part_number is None else part_number
        product_key=number or current.product_family
        state={**previous,'product_key':product_key,'roi_version':previous['roi_version']+1,'view':view,'regions':regions,
            'roi_sha256':digest({'image':image,'product_key':product_key,'product_family':current.product_family,'view':view,'regions':regions}),
            'preset':preset,'observations_revision':None,'observations':[],
            'updated_at':_now().isoformat()}
        self._publish(c,current,state,'manual_roi_changed',status='registered',review_decision='pending',reviewer=None,review_note=None,
            model_id=None,model_version=None,findings=[],part_number=number)
        c.execute('INSERT INTO manual_roi_history VALUES(?,?,?)',(current.id,state['roi_version'],canonical(state)))

    def save(self,inspection_id,payload):
        payload=ROIUpdate.model_validate(payload)
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE');current,image,state=self._current(c,inspection_id,payload.expected_revision,payload.expected_roi_version)
            self._save(c,current,image,state,payload.view,[r.model_dump() for r in payload.regions],part_number=payload.part_number);c.commit()
        return self.get(inspection_id)

    def part_number(self,inspection_id,payload):
        """Metadata-only rebind: keep geometry/manual observations, invalidate model results."""
        payload=PartNumberUpdate.model_validate(payload)
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE');current,image,state=self._current(c,inspection_id,payload.expected_revision,payload.expected_roi_version)
            if payload.part_number!=current.part_number:
                keep_manual=(state['observations_revision']==current.revision and all(f.origin=='operator' and f.confidence is None for f in current.findings))
                key=payload.part_number or current.product_family
                state={**state,'product_key':key,'roi_version':state['roi_version']+1,'preset':None,
                    'roi_sha256':digest({'image':image,'product_key':key,'product_family':current.product_family,'view':state['view'],'regions':state['regions']}),
                    'observations_revision':current.revision+1 if keep_manual else None,
                    'observations':state['observations'] if keep_manual else [],'updated_at':_now().isoformat()}
                self._publish(c,current,state,'manual_roi_product_updated',part_number=payload.part_number,
                    findings=[f.model_dump(mode='json') for f in current.findings] if keep_manual else [],status='registered',
                    review_decision='pending',model_id=None,model_version=None,review_note=None)
                c.execute('INSERT INTO manual_roi_history VALUES(?,?,?)',(current.id,state['roi_version'],canonical(state)))
            c.commit()
        return self.get(inspection_id)

    def presets(self,product_key,view,product_family='unspecified'):
        key=digest({'product_key':product_key,'product_family':product_family,'view':view})
        with self.store._connection() as c:
            row=c.execute('SELECT document FROM manual_roi_presets WHERE preset_key=? ORDER BY version DESC LIMIT 1',(key,)).fetchone()
        return [] if not row else [json.loads(row['document'])]

    def save_preset(self,inspection_id,payload):
        payload=PresetSave.model_validate(payload)
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE');current,image,state=self._current(c,inspection_id,payload.expected_revision,payload.expected_roi_version)
            if not current.part_number:raise ROIError('roi_preset_product_key_required')
            if not state['regions']:raise ROIError('roi_nonempty_preset_required')
            key=digest({'product_key':state['product_key'],'product_family':state['product_family'],'view':state['view']})
            row=c.execute('SELECT MAX(version) FROM manual_roi_presets WHERE preset_key=?',(key,)).fetchone();version=row[0] or 0
            if version!=payload.expected_preset_version:raise ROIError('roi_preset_version_conflict')
            value={'preset_key':key,'preset_version':version+1,'product_key':state['product_key'],'product_family':state['product_family'],'view':state['view'],
                'width':image['width'],'height':image['height'],'regions':state['regions'],'source_image_sha256':image['image_sha256'],
                'source_roi_sha256':state['roi_sha256'],'created_at':_now().isoformat()}
            c.execute('INSERT INTO manual_roi_presets VALUES(?,?,?)',(key,version+1,canonical(value)));c.commit()
        return value

    def apply_preset(self,inspection_id,payload):
        payload=PresetApply.model_validate(payload)
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE');current,image,state=self._current(c,inspection_id,payload.expected_revision,payload.expected_roi_version)
            if not current.part_number:raise ROIError('roi_preset_product_key_required')
            row=c.execute('SELECT document FROM manual_roi_presets WHERE preset_key=? AND version=?',(payload.preset_key,payload.preset_version)).fetchone()
            if row is None:raise ROIError('roi_preset_not_found')
            latest=c.execute('SELECT MAX(version) FROM manual_roi_presets WHERE preset_key=?',(payload.preset_key,)).fetchone()[0]
            if latest!=payload.preset_version:raise ROIError('roi_preset_version_conflict')
            preset=json.loads(row['document'])
            if (preset['product_key']!=state['product_key'] or preset['product_family']!=state['product_family']
                    or (preset['width'],preset['height'])!=(image['width'],image['height'])):
                raise ROIError('roi_preset_product_or_native_geometry_changed')
            self._save(c,current,image,state,preset['view'],preset['regions'],
                {'key':preset['preset_key'],'version':preset['preset_version'],'sha256':digest(preset)});c.commit()
        return self.get(inspection_id)

    def observations(self,inspection_id,payload):
        payload=ObservationUpdate.model_validate(payload)
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE');current,image,state=self._current(c,inspection_id,payload.expected_revision,payload.expected_roi_version)
            regions={r['id']:r for r in state['regions']};findings=[];ids=set()
            for row in payload.observations:
                if row.id in ids or row.roi_id not in regions or not contained(row.box.model_dump(),regions[row.roi_id]):raise ROIError('roi_observation_outside_or_duplicate')
                ids.add(row.id);b=row.box
                findings.append(Finding(id=row.id,origin='operator',defect_type=row.defect_type,observation=row.observation or None,
                    box=Box(x=b.x/image['width'],y=b.y/image['height'],width=b.width/image['width'],height=b.height/image['height']),confidence=None))
            state={**state,'observations_revision':current.revision+1,'observations':[r.model_dump() for r in payload.observations]}
            self._publish(c,current,state,'manual_roi_observations_saved',findings=[f.model_dump(mode='json') for f in findings],
                status='registered',review_decision='pending',reviewer=payload.reviewer,model_id=None,model_version=None);c.commit()
        return self.get(inspection_id)

    def validate_current_result(self,inspection_id,request,result):
        """Fail closed before accepting any result; no provider is registered here."""
        with self.store._connection() as c:
            c.execute('BEGIN IMMEDIATE')
            current,image,state=self._current(c,inspection_id,request['inspection_revision'],request['roi_version'])
            require=request_for(current,state,image,ModelBinding.model_validate(request['model_binding']))
            if canonical(require)!=canonical(request):raise ROIError('roi_request_snapshot_changed')
            validate_result(result,request)
            raise ROIError('roi_execution_receipt_verifier_not_registered')
