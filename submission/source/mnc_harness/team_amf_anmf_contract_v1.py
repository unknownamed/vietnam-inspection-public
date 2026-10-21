"""Two explicitly selected, supplied team heads; no automatic product classification."""
from pathlib import Path
import hashlib,json,math,os,io
from .manual_roi import ModelBinding,canonical,digest,ROIError

ROOT=Path(__file__).resolve().parents[1]
ROLE='TEAM_AMF_ANMF_RAW_IMAGE_SEMANTIC_ASSESSMENT'
PURPOSE='finite_team_AMF_ANMF_product_functional_acceptance_v1'
BACKBONE_SHA='35d24f7c98bc6e6b9c1fa21c2623e803aeeb32ab5343e76fffceff597e8707f3'
HEAD_SHA='93322d0184d910290746559fd1c551552d1846eeccfa99cec271328e9e2b7e8f'
CALIBRATION={'AMF':('48027f484fdc7861f210c9d18e82c330af6f60d962dcae688bcbfae0600bbfa2',.9953696990013122),
             'ANMF':('883ca1464034aa8986d3ff8a743109eb3cd0358e45fc54a79eb1844411567ea9',.9996154808998108)}
POLICY={'products':['AMF','ANMF'],'automatic_product_classification':False,'fullframe_only':True,
 'preprocessing':'PIL_L_BILINEAR_maxside800_no_upscale_floor_multiple14_gray3_ImageNet',
 'backbone':'supplied_DINOv2_ViT_S14_FP16','features':'FP32_L2_384','head':'384_256_GELU_Dropout0p2_1_FP32_eval',
 'foreground':'avgpool14_gray_gt_0p03','decision':'raw_sigmoid_patch_MAX_strict_greater_supplied_head_thr',
 'semantic':'grid_gt_rawcut_NEAREST_to_original','instance_boxes':False,'types':False,'probability':False,
 'training_CAL_GT':False,'rounded_reporting_not_operating_decision':True}

def require(ok,code):
    if ok is not True:raise ROIError('team_product_'+code)

def path(value):
    p=Path(value);p=p if p.is_absolute() else ROOT/p
    p=p.absolute();require('..' not in p.parts and p.resolve().is_relative_to(ROOT),'registered_project_path')
    for x in (p,*p.parents):
        if x==ROOT.parent:break
        require(not x.is_symlink() and not x.is_junction(),'no_path_alias')
    return p

def fd(stat):return [stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns,stat.st_nlink,getattr(stat,'st_file_attributes',0)]

def read(ref,limit=8*1024**2):
    require(type(ref) is dict and set(ref)=={'path','sha256','bytes'} and type(ref['bytes']) is int and 0<ref['bytes']<=limit,'exact_bounded_3pin')
    p=path(ref['path']);path_before=p.stat()
    with p.open('rb') as f:
        before=os.fstat(f.fileno());require(before.st_nlink==1 and before.st_size==ref['bytes'],'file_identity_size')
        raw=f.read(limit+1);after=os.fstat(f.fileno())
    path_after=p.stat()
    # Windows path.stat ctime is creation time; CRT fstat ctime can be metadata-change time.
    # Preserve each API's ctime before/after, and join the APIs by inode/dev/size/mtime/link/attrs.
    require(fd(before)==fd(after) and fd(path_before)==fd(path_after)
        and fd(before)[:4]+fd(before)[5:]==fd(path_before)[:4]+fd(path_before)[5:]
        and len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],'file_FD_SHA')
    return raw

def pin(p):
    p=path(p);raw=p.read_bytes();return {'path':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}

def save(p,value=None,raw=None):
    p=path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(raw if raw is not None else (canonical(value)+'\n').encode());f.flush();os.fsync(f.fileno())
    return pin(p)

class Registration:
    def __init__(self,reference):
        self.ref=reference;self.raw=read(reference);self.data=json.loads(self.raw);d=self.data
        require(d.get('review_state')=='Root_reviewed_team_AMF_ANMF_product_v1' and d.get('purpose')==PURPOSE,'Root_functional_authority')
        require(d.get('policy')==POLICY and d.get('max_new_query_attempts')==d.get('max_new_backbone_forwards')==3 and d.get('no_automatic_retry') is True,'fixed_policy_budget3')
        require(d.get('runtime_device')=='local_cuda' and type(d.get('local_gpu_uuid')) is str and d['local_gpu_uuid'].startswith('GPU-'),'explicit_local_GPU')
        require(d['backbone']['sha256']==BACKBONE_SHA and d['backbone']['bytes']==88277314,'original_backbone')
        for name in CALIBRATION:
            require(d['parts'][name]['head']['sha256']==HEAD_SHA and d['parts'][name]['head']['bytes']==397567,'original_part_head')
            require(d['parts'][name]['calibration']['sha256']==CALIBRATION[name][0],'original_calibration')
        require(bool(d['capture_profiles']['AMF']) and bool(d['capture_profiles']['ANMF']),'registered_original_capture_shapes')
        require(d.get('functional_budget') is not None and d.get('original_comparison') is not None,'budget_and_original_evidence')
        require(d.get('private_functional_only') is True and d.get('public_image_or_derived_output_distribution_authorized') is False,'private_photos_maps_reports_no_distribution_grant')
        self.source_raw={r['path']:read(r) for r in d['source_pins']}
        require(len(self.source_raw)==len(d['source_pins']),'unique_sources')
        self.verify()
    def verify(self,*,assets=False):
        require(read(self.ref)==self.raw,'registration_unchanged')
        for r in self.data['source_pins']:require(read(r)==self.source_raw[r['path']],'source_changed')
        budget=json.loads(read(self.data['functional_budget']));read(self.data['original_comparison'])
        require(budget.get('purpose')==PURPOSE and budget.get('max_new_query_attempts')==budget.get('max_new_backbone_forwards')==3 and budget.get('no_automatic_retry') is True,'exact_finite_private_budget')
        for name,(sha,cut) in CALIBRATION.items():
            cal=json.loads(read(self.data['parts'][name]['calibration']))
            require(cal['mode']=='head' and cal['use_fg'] is True and cal['head_thr']==cut,'supplied_raw_threshold')
            if assets:read(self.data['parts'][name]['head'])
        if assets:read(self.data['backbone'],128*1024**2)
    def product(self,request,image_path):
        name=request['product_key'];require(name in CALIBRATION and request['view']=='front','explicit_named_product_front_capture')
        image=request['image'];w,h=image['width'],image['height']
        require([w,h] in self.data['capture_profiles'][name] and 14<=w<=1024 and 14<=h<=1024,'registered_native_capture_geometry')
        regions=request['regions'];require(len(regions)==1 and all(type(regions[0][k]) is int and regions[0][k]==v for k,v in {'x':0,'y':0,'width':w,'height':h}.items()),'confirmed_fullframe_only_not_ROI_local_prediction')
        from PIL import Image
        raw=read(pin(image_path),64*1024**2);require(hashlib.sha256(raw).hexdigest()==image['image_sha256'],'exact_canonical_encoded_photo')
        with Image.open(io.BytesIO(raw)) as im:
            require(im.format=='PNG' and im.mode=='RGB' and im.size==(w,h),'original_canonical_RGB_geometry');pixels=im.tobytes()
        raw_rgb=hashlib.sha256(pixels).hexdigest();canonical_pixel=hashlib.sha256(('RGB:%dx%d:'%(w,h)).encode('ascii')+pixels).hexdigest()
        require(canonical_pixel==image['decoded_pixel_sha256'],'canonical_ROI_pixel_identity')
        allowed=self.data['allowed_query_images']
        require(type(allowed) is list and len(allowed)==2 and {r['product'] for r in allowed}=={'AMF','ANMF'} and any(r['product']==name and r['decoded_pixel_sha256']==raw_rgb and r['width']==w and r['height']==h for r in allowed),'exact_two_registered_private_photo_raw_RGB')
        return name

class Recipe:
    def __init__(self,registration,catalog_sha256):
        self.binding=ModelBinding(model_id='team-supplied-DINOv2-S14-AMF-ANMF-heads',
            model_sha256=digest({'backbone':BACKBONE_SHA,'AMF_head':HEAD_SHA,'ANMF_head':HEAD_SHA}),
            policy_sha256=digest(POLICY),catalog_sha256=catalog_sha256)
