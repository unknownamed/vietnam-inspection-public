"""Relocatable R18 development ROI bridge; a fresh local crop pilot arms admission.

Native512 tiling/selected policy are unchanged. Internal right/bottom black
padding changes crop context: whole-photo accuracy and factory coverage do not
qualify this role. Scores remain internal, uncalibrated ranking values.
"""
from __future__ import annotations
import hashlib,io,json,math,tempfile
from pathlib import Path
from uuid import UUID,uuid4
from . import process_runner as runner
from .adapters import rtdetr_portable_cpu_v1 as rtdetr
from .manual_roi import ModelBinding,canonical,digest
from .roi_inspection_provider import (OwnedROICropEngine,VerifiedROIAdmission,
    VerifiedROIExecution,ROIProviderUnavailable,ROLE)

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/'configs/models/rtdetr_r18_focus1000_portable_v1.json'
BUNDLE=ROOT/'BUNDLE.json'
GEOMETRY='native512_stride410_no_resize_right_bottom_black_padding_then_clip_original_ROI_v1'

def require(ok,code):
    if not ok:raise ROIProviderUnavailable('r18_roi_'+code)
def read(path,expected=None,limit=4*1024**2):
    p=Path(path);s=p.lstat()
    require(p.is_file() and not p.is_symlink() and not getattr(s,'st_file_attributes',0)&0x400 and s.st_nlink==1 and 0<s.st_size<=limit,'plain_bounded_file')
    raw=p.read_bytes();a=p.lstat()
    require((s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns),'file_changed')
    require(expected is None or hashlib.sha256(raw).hexdigest()==expected,'pin_changed');return raw
def pin(path):return {'path':str(Path(path).resolve()),'sha256':hashlib.sha256(read(path)).hexdigest()}
def document(p):return json.loads(read(p['path'],p['sha256']))
def write(path,value):
    with Path(path).open('xb') as f:f.write(canonical(value).encode())
    return pin(path)

def worker_wire_sha256(value,*,request=False):
    """Rebuild only the reviewed adapter/worker's exact JSON insertion order.

    Retained records are canonical, but native Job receipts hash original wire
    bytes. Exact field sets prevent this replay from discarding extra fields.
    """
    keys=(('schema_version','image_path','image_sha256','image_width','image_height','device') if request else
        ('schema_version','model_id','model_version','image_sha256','image_width','image_height','device','detections','fixed_tile_count'))
    require(type(value) is dict and set(value)==set(keys),'exact_worker_wire_fields')
    ordered={k:value[k] for k in keys}
    if not request:
        require(type(value['detections']) is list and len(value['detections'])<=100,'exact_worker_rows')
        rows=value['detections'];rk=('bbox','score','model_class')
        require(all(type(r) is dict and set(r)==set(rk) for r in rows),'exact_worker_row_fields')
        ordered['detections']=[{k:r[k] for k in rk} for r in rows]
    raw=runner._json_bytes(ordered) if request else json.dumps(ordered,ensure_ascii=False,allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()

def crop_boxes(detections,width,height):
    """Normalized padded XYXY -> clipped original ROI pixels, without resizing."""
    require(type(width) is int and type(height) is int and min(width,height)>0,'crop_size')
    pw,ph=max(512,width),max(512,height);result=[];censored=[]
    for row in detections:
        b=row['bbox'];require(len(b)==4 and all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in b) and b[2]>b[0] and b[3]>b[1],'box_geometry')
        raw=[b[0]*pw,b[1]*ph,b[2]*pw,b[3]*ph]
        clipped=[min(width,max(0,raw[0])),min(height,max(0,raw[1])),min(width,max(0,raw[2])),min(height,max(0,raw[3]))]
        if clipped[2]>clipped[0] and clipped[3]>clipped[1]:
            result.append({'xyxy':clipped,'defect_type':'surface_defect_suspected'});censored.append(clipped!=raw)
    return result,censored

class R18OwnedROICropEngine(OwnedROICropEngine):
    def __init__(self,runtime_root,*,python_executable,pilot_receipt=None,factory_source=None):
        self.root=Path(runtime_root).resolve();self.pilot_receipt=pilot_receipt;self.last_failure=None
        self.python=Path(python_executable).resolve(strict=True)
        require(self.python.is_file() and self.root.is_relative_to(ROOT/'var'),'portable_runtime_binding')
        self.manifest=rtdetr.load_manifest();rtdetr.validate_manifest(self.manifest)
        bundle=json.loads(read(BUNDLE));require(bundle.get('profile')=='r18-portable-development-v1'
            and bundle.get('factory_qualified') is False and bundle.get('self_contained_python') is False,'bundle_scope')
        self.bundle_pin=pin(BUNDLE);self.manifest_pin=pin(MANIFEST)
        inventory=bundle['files'];selected=[]
        for relative,spec in inventory.items():
            p=Path(relative)
            require(not p.is_absolute() and '..' not in p.parts and (ROOT/p).resolve().is_relative_to(ROOT),'bundle_path')
            if (relative.startswith('mnc_harness/') or relative=='tools/run-r18-portable-development-v1.py'):
                require((ROOT/p).stat().st_size==spec['bytes'],'source_size')
                read(ROOT/p,spec['sha256']);selected.append(pin(ROOT/p))
        required=('mnc_harness/rtdetr_roi_portable_v1.py','mnc_harness/adapters/rtdetr_portable_cpu_v1.py',
            'mnc_harness/process_runner.py','mnc_harness/catalog.py','tools/run-r18-portable-development-v1.py')
        require(all(k in inventory for k in required) and (factory_source is None or
            Path(factory_source).resolve()==ROOT/required[-1]),'bundle_source_membership')
        self.sources=selected
        self.config={'profile':'r18-portable-development-v1','bundle':self.bundle_pin,'manifest':self.manifest_pin,
            'sources':self.sources,'python':str(self.python),'geometry':GEOMETRY,'CPU_threads':4,'memory_MiB':8192,
            'per_crop_timeout_seconds':180,'development_only':True,'factory_qualified':False,
            'self_contained_python':False,'whole_photo_accuracy_applies_to_crop':False}
        self.registration=digest(self.config)
        self.binding=ModelBinding(model_id=self.manifest['model_id'],model_sha256=self.manifest['artifacts']['checkpoint']['sha256'],
            policy_sha256=self.manifest['artifacts']['selected_policy']['sha256'],catalog_sha256=inventory['mnc_harness/catalog.py']['sha256'])
        self.executor=runner.CpuWorkerExecutor(self.root/'workers',python_executable=self.python,execution_enabled=True,
            timeout_seconds=180,memory_limit_mb=8192,worker_module='mnc_harness.adapters.rtdetr_portable_cpu_v1',module_search_paths=(ROOT,),max_cpu_threads=4)

    def _binding(self,request=None):
        for p in self.sources:read(p['path'],p['sha256'])
        read(BUNDLE,self.bundle_pin['sha256']);read(MANIFEST,self.manifest_pin['sha256'])
        require(type(self.executor) is runner.CpuWorkerExecutor and self.executor.python_executable==self.python
            and self.executor.runtime_root==self.root/'workers' and self.executor.worker_module=='mnc_harness.adapters.rtdetr_portable_cpu_v1'
            and self.executor.module_search_paths==(ROOT,) and self.executor.memory_limit_mb==8192
            and self.executor.timeout_seconds==180 and self.executor.max_cpu_threads==4,'executor_binding')
        if request is not None:
            require(request['role']==ROLE and request['model_binding']==self.binding.model_dump()
                and request['provider_registration_sha256']==self.registration and request['confidence'] is None
                and request['inspection_ROIs_are_defect_GT'] is False and request['product_family']=='unspecified'
                and request['view']=='front','request_binding')

    def admission(self):
        self._binding();require(self.pilot_receipt is not None,'real_crop_pilot_required')
        pilot=document(self.pilot_receipt)
        require(pilot['role']=='PUBLIC_CROP_FUNCTIONAL_PILOT_NOT_ACCURACY' and pilot['registration_sha256']==self.registration,'pilot_binding')
        proof=self.verify(pilot['execution'],pilot['request']);sizes=pilot['crop_sizes']
        require(len(sizes)>=2 and any(min(w,h)<512 for w,h in sizes) and any(w!=h for w,h in sizes)
            and sizes==[[r['input_width'],r['input_height']] for r in proof.predictions['crops']],'pilot_crop_coverage')
        return VerifiedROIAdmission(self.registration,self.binding,('unspecified',),('front',),
            ('surface_defect_suspected',),dict(self.pilot_receipt),use_scope='development_review')

    def _job(self,p,request,result,*,successful=True):
        path=Path(p['path']);require(path.name=='receipt.json' and path.parent.parent==self.executor.runtime_root
            and str(UUID(path.parent.name))==path.parent.name,'job_owned_path')
        r=document(p);expected={'schema_version':1,'run_id':path.parent.name,'cwd':str(path.parent),'device':'cpu',
            'python_executable':str(self.executor.python_executable),'worker_module':self.executor.worker_module,
            'request_sha256':worker_wire_sha256(request,request=True),
            'manifest_sha256':hashlib.sha256(runner._json_bytes(self.manifest)).hexdigest(),
            'max_cpu_threads':4,'memory_limit_mb':8192,'timeout_seconds':180.0,'process_group':'private_windows_job',
            'breakaway_allowed':False,'job_assigned_before_resume':True,'stdout_stderr':'discarded',
            'cleanup_verified':True,'payload_cleanup_verified':True,'remaining_processes':0}
        require(all(type(r.get(k)) is type(v) and r[k]==v for k,v in expected.items())
            and all(type(r.get(k)) is int and r[k]>0 for k in ('pid','process_created_filetime'))
            and isinstance(r.get('owner_sid'),str) and r['owner_sid'].startswith('S-')
            and {p.name for p in path.parent.iterdir()}=={'receipt.json'},'job_ownership_cleanup')
        if successful:require(r.get('state')=='succeeded' and type(r.get('exit_code')) is int and r['exit_code']==0 and r.get('output_sha256')==
            worker_wire_sha256(result),'job_result_binding')

    def _predictions(self,record):
        rows=[]
        for c in record['crops']:
            q,raw=c['worker_request'],c['raw'];w,h=c['width'],c['height'];pw,ph=max(512,w),max(512,h)
            require(c['region'] in record['request']['regions'] and c['region']['id']==c['roi_id']
                and c['region']['width']==w and c['region']['height']==h,'crop_region_binding')
            require(q['image_width']==pw and q['image_height']==ph and q['device']=='cpu'
                and raw['image_sha256']==q['image_sha256'] and raw['image_width']==pw and raw['image_height']==ph
                and raw['model_id']==self.manifest['model_id'] and raw['model_version']==self.manifest['model_version']
                and raw['device']=='cpu' and raw['fixed_tile_count']==len(rtdetr.fixed_tiles(pw,ph)),'raw_geometry_identity')
            self._job(c['job'],q,raw)
            _,_,_,visible=rtdetr.project_review_regions(raw['detections'],self.manifest['policy'])
            boxes,censored=crop_boxes(visible,w,h)
            require(c['boundary_censored']==censored,'boundary_censor_record')
            rows.append({'roi_id':c['roi_id'],'region':c['region'],'crop_pixel_sha256':c['crop_pixel_sha256'],
                'input_width':w,'input_height':h,'resize_policy':'affine_resize_without_padding_clip_to_ROI_v1','detections':boxes})
        require(0<len(rows)<=32 and len({r['roi_id'] for r in rows})==len(rows)
            and {r['roi_id'] for r in rows}=={r['id'] for r in record['request']['regions']},'unique_crop_records')
        return {'role':'OPERATOR_ROI_CROP_PREDICTIONS','request_sha256':digest(record['request']),'crops':rows}

    def _execute(self,request,crops):
        from PIL import Image
        self._binding(request);self.root.mkdir(parents=True,exist_ok=True);self.last_failure=None
        require(0<len(crops)<=32 and sum(c.width*c.height for c in crops)<=20_000_000,'bounded_crops')
        require(len(crops)==len(request['regions']) and {c.roi_id for c in crops}=={r['id'] for r in request['regions']}
            and len({c.roi_id for c in crops})==len(crops),'input_crop_membership')
        for c in crops:
            require(json.loads(c.region_json) in request['regions'] and json.loads(c.region_json)['id']==c.roi_id
                and json.loads(c.region_json)['width']==c.width and json.loads(c.region_json)['height']==c.height,'input_crop_geometry')
            rtdetr.fixed_tiles(max(512,c.width),max(512,c.height))  # Reject padded budget overflow before any worker.
        record={'request':request,'registration_sha256':self.registration,'config':self.config,'geometry':GEOMETRY,'crops':[]}
        with tempfile.TemporaryDirectory(prefix='crops-',dir=self.root) as scratch:
            for c in crops:
                require(hashlib.sha256(c.encoded_png).hexdigest()==c.encoded_sha256,'input_crop_bytes')
                with Image.open(io.BytesIO(c.encoded_png)) as image:
                    require(image.mode=='RGB' and image.size==(c.width,c.height) and image.format=='PNG','native_crop')
                    image.load();require(hashlib.sha256(('RGB:%dx%d:'%image.size).encode()+image.tobytes()).hexdigest()==c.pixel_sha256,'input_crop_pixels')
                    padded=Image.new('RGB',(max(512,c.width),max(512,c.height)),(0,0,0));padded.paste(image,(0,0))
                    path=Path(scratch)/(str(uuid4())+'.png');padded.save(path,format='PNG')
                captured={};prior_receipt=self.executor.last_receipt_path
                def call(q,manifest):
                    captured['worker_request']=q
                    try:captured['raw']=self.executor(q,manifest);return captured['raw']
                    finally:
                        if self.executor.last_receipt_path is not None and self.executor.last_receipt_path!=prior_receipt:captured['job']=pin(self.executor.last_receipt_path)
                try:prediction=rtdetr.RtdetrAdapter(self.manifest,executor=call).predict(path)
                except BaseException:
                    if captured.get('job'):
                        self._job(captured['job'],captured['worker_request'],None,successful=False)
                        self.last_failure=write(self.root/(str(uuid4())+'.failure.json'),{'request':request,'registration_sha256':self.registration,
                            'jobs':[{'job':r['job'],'worker_request':r['worker_request']} for r in record['crops']]+[{'job':captured['job'],'worker_request':captured['worker_request']}]})
                    raise
                _,censored=crop_boxes(prediction['findings'],c.width,c.height)
                record['crops'].append({**captured,'roi_id':c.roi_id,'region':json.loads(c.region_json),
                    'crop_pixel_sha256':c.pixel_sha256,'width':c.width,'height':c.height,'boundary_censored':censored})
        record['predictions']=self._predictions(record);self._binding(request)
        return write(self.root/(str(uuid4())+'.execution.json'),record)

    def execute(self,request,crops):
        self.admission();return self._execute(request,crops)
    def verify_failure(self,request):
        if self.last_failure is None:return None
        self._binding(request);r=document(self.last_failure)
        require(Path(self.last_failure['path']).resolve().parent==self.root and r['request']==request
            and r['registration_sha256']==self.registration and 0<len(r['jobs'])<=32,'failure_binding')
        for row in r['jobs']:self._job(row['job'],row['worker_request'],None,successful=False)
        return VerifiedROIExecution(digest(request),self.registration,{},dict(self.last_failure),True,0)
    def verify(self,receipt_pin,request):
        self._binding(request);require(Path(receipt_pin['path']).resolve().parent==self.root,'execution_owned_path')
        r=document(receipt_pin);require(r['request']==request and r['config']==self.config and r['geometry']==GEOMETRY
            and r['registration_sha256']==self.registration,'execution_binding')
        predictions=self._predictions(r);require(predictions==r['predictions'],'projection_changed')
        return VerifiedROIExecution(digest(request),self.registration,predictions,dict(receipt_pin),True,0)
    def run_trusted_pilot(self,request,crops):
        """CLI-only real input path; not HTTP admission or an accuracy benchmark."""
        execution=self._execute(request,crops);proof=self.verify(execution,request)
        return write(self.root/(str(uuid4())+'.pilot.json'),{'role':'PUBLIC_CROP_FUNCTIONAL_PILOT_NOT_ACCURACY',
            'registration_sha256':self.registration,'request':request,'execution':execution,
            'crop_sizes':[[r['input_width'],r['input_height']] for r in proof.predictions['crops']],
            'factory_qualified':False,'accuracy_qualified':False,'probability_calibration':None})
