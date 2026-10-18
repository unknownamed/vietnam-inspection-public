"""Two explicitly selected, supplied team heads; no automatic product classification."""
from pathlib import Path
import hashlib,json,math,os,io
from .manual_roi import ModelBinding,canonical,digest,ROIError

ROOT=Path(__file__).resolve().parents[1]
ROLE='TEAM_AMF_ANMF_RAW_IMAGE_SEMANTIC_ASSESSMENT'
PURPOSE='warm_team_AMF_ANMF_registered_capture_service_v3'
SERVICE_POLICY={'trigger':'explicit_confirmed_operator_query_only','maximum_concurrent_queries':1,
 'maximum_backbone_forwards_per_request':1,'automatic_queries':False,'automatic_retry':False,
 'input_policy':'operator_supplied_registered_native_capture_fullframe',
 'private_functional_v1_inputs_and_outputs_imported':False,'private_history_imported':False,
 'dataset_or_model_distribution_authorized':False}
WARM_POLICY={'worker_count':1,'backbone_loads_per_session':1,'head_loads_per_session':1,
 'request_forwards_maximum':1,'retain_at_normal_query_end':True,'automatic_restart':False,
 'active_cancel_retires_worker_and_discards_result':True,'session_retirement_requires_two_own_GPU_absence_observations':True,
 'IPC':'fixed_source_registered_sequential_manifest_files_only','lease_maximum_age_seconds':2.0}
CAPTURE_METADATA_SHA='74042ba834a5f629fddaaff00e35fcf0f127057a691614dab1ac9240b7419378'
PRIVATE_RGB=frozenset(('38ff060d59244bd9576b8d07858a6610cb1e611ef1aeff549451d0b909913d75','fe9451b198f8d88fbc28a633fc4acf9af41687bbf2a3312cad04112f980b27ff'))
PRIVATE_ENCODED=frozenset(('397cc5cd543fdbb89742de247665bd7c0678836a5472422fc87cd888a6df2f12','08e6b9aa073454b982a7602a46b70afefc3a1871b31f906ca415f07de5364222'))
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
        require(d.get('review_state')=='Root_reviewed_team_AMF_ANMF_warm_service_v3' and d.get('purpose')==PURPOSE,'Root_functional_authority')
        require(d.get('policy')==POLICY and d.get('manual_service_policy')==SERVICE_POLICY and d.get('no_automatic_retry') is True,'fixed_manual_service_policy')
        require(d.get('warm_service_policy')==WARM_POLICY,'fixed_single_worker_warm_policy')
        require(d.get('maximum_backbone_forwards_per_request')==1,'per_request_one_forward_only')
        require('functional_budget' not in d and 'allowed_query_images' not in d and 'max_new_query_attempts' not in d and 'max_new_backbone_forwards' not in d,'finite_functional_authority_not_reset_or_reused')
        require(d.get('runtime_device')=='local_cuda' and type(d.get('local_gpu_uuid')) is str and d['local_gpu_uuid'].startswith('GPU-'),'explicit_local_GPU')
        require(d['backbone']['sha256']==BACKBONE_SHA and d['backbone']['bytes']==88277314,'original_backbone')
        for name in CALIBRATION:
            require(d['parts'][name]['head']['sha256']==HEAD_SHA and d['parts'][name]['head']['bytes']==397567,'original_part_head')
            require(d['parts'][name]['calibration']['sha256']==CALIBRATION[name][0],'original_calibration')
        capture=d['capture_profile_metadata'];require(capture['sha256']==CAPTURE_METADATA_SHA and json.loads(read(capture))['capture_profiles']==d['capture_profiles'],'exact_original_native_capture_profiles')
        require(d.get('original_comparison') is not None and d.get('private_functional_registration_provenance') is not None,'original_and_finite_provenance_only')
        require(d.get('private_functional_inputs_or_results_imported') is False and d.get('dataset_distribution_authorized') is False,'private_photos_maps_reports_no_distribution_grant')
        require(d.get('denied_private_raw_RGB_SHA256')==sorted(PRIVATE_RGB) and d.get('denied_private_encoded_SHA256')==sorted(PRIVATE_ENCODED),'known_private_input_exclusion')
        require(d.get('allowed_historical_source_registrations')==[],'new_store_no_private_history')
        require(d['private_functional_registration_provenance']['sha256']=='bafad8367eb2630470c173c641844438c717761510e7fa27dffbbfe9dc05d344','original_finite_registration_unchanged_provenance')
        self.source_raw={r['path']:read(r) for r in d['source_pins']}
        require(len(self.source_raw)==len(d['source_pins']),'unique_sources')
        self.verify()
    def verify(self,*,assets=False):
        require(read(self.ref)==self.raw,'registration_unchanged')
        for r in self.data['source_pins']:require(read(r)==self.source_raw[r['path']],'source_changed')
        read(self.data['original_comparison']);read(self.data['private_functional_registration_provenance'])
        require(json.loads(read(self.data['capture_profile_metadata']))['capture_profiles']==self.data['capture_profiles'],'registered_capture_metadata_unchanged')
        for name,(sha,cut) in CALIBRATION.items():
            cal=json.loads(read(self.data['parts'][name]['calibration']))
            require(cal['mode']=='head' and cal['use_fg'] is True and cal['head_thr']==cut,'supplied_raw_threshold')
            if assets:read(self.data['parts'][name]['head'])
        if assets:read(self.data['backbone'],128*1024**2)
    def image_identity(self,image_path):
        from PIL import Image
        raw=read(pin(image_path),64*1024**2)
        return self.check_user_image(raw)
    def check_user_image(self,raw,product=None,expected_size=None):
        """Before persistent upload and again at execution; no private functional imports."""
        from PIL import Image
        require(type(raw) is bytes and len(raw)<=64*1024**2 and hashlib.sha256(raw).hexdigest() not in PRIVATE_ENCODED,'private_functional_encoded_photo_excluded')
        with Image.open(io.BytesIO(raw)) as im:
            require(im.format=='PNG' and im.mode=='RGB','canonical_operator_RGB_PNG')
            w,h=im.size
            require(expected_size is None or (w,h)==expected_size,'same_registered_photo_dimensions')
            profiles=self.data['capture_profiles']
            require(14<=w<=1024 and 14<=h<=1024 and [w,h] in (profiles[product] if product in CALIBRATION else profiles['AMF']+profiles['ANMF']),'registered_native_capture_geometry')
            pixels=im.tobytes()
        raw_rgb=hashlib.sha256(pixels).hexdigest()
        require(raw_rgb not in PRIVATE_RGB,'private_functional_raw_RGB_photo_excluded')
        return raw_rgb,hashlib.sha256(('RGB:%dx%d:'%(w,h)).encode('ascii')+pixels).hexdigest()
    def product(self,request,image_path):
        name=request['product_key'];require(name in CALIBRATION and request['view']=='front','explicit_named_product_front_capture')
        image=request['image'];w,h=image['width'],image['height']
        require([w,h] in self.data['capture_profiles'][name] and 14<=w<=1024 and 14<=h<=1024,'registered_native_capture_geometry')
        regions=request['regions'];require(len(regions)==1 and all(type(regions[0][k]) is int and regions[0][k]==v for k,v in {'x':0,'y':0,'width':w,'height':h}.items()),'confirmed_fullframe_only_not_ROI_local_prediction')
        raw=read(pin(image_path),64*1024**2);require(hashlib.sha256(raw).hexdigest()==image['image_sha256'],'exact_canonical_encoded_photo')
        raw_rgb,canonical_pixel=self.check_user_image(raw,name,(w,h))
        require(canonical_pixel==image['decoded_pixel_sha256'],'canonical_ROI_pixel_identity')
        return name

class Recipe:
    def __init__(self,registration,catalog_sha256):
        self.binding=ModelBinding(model_id='team-supplied-DINOv2-S14-AMF-ANMF-heads',
            model_sha256=digest({'backbone':BACKBONE_SHA,'AMF_head':HEAD_SHA,'ANMF_head':HEAD_SHA}),
            policy_sha256=digest(POLICY),catalog_sha256=catalog_sha256)
