"""One local supplied-head query. Original direct2039 math; no Detector/joblib/hub download."""
from pathlib import Path
import argparse,hashlib,io,json,os,sys,time,traceback

def require(ok,code):
    if not ok:raise ValueError('team_worker_'+code)
def load(ref,limit=128*1024**2):
    p=Path(ref['path']);before=p.stat();require(p.is_file() and not p.is_symlink() and before.st_nlink==1 and 0<before.st_size==ref['bytes']<=limit,'bounded_pin')
    raw=p.read_bytes();after=p.stat();require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns) and hashlib.sha256(raw).hexdigest()==ref['sha256'],'FD_SHA')
    return raw
def save(name,value):
    with Path(name).open('x',encoding='utf-8') as f:json.dump(value,f,sort_keys=True,allow_nan=False);f.flush();os.fsync(f.fileno())
def stop():require(not Path('STOP').exists(),'owned_STOP_requested')
def main(manifest,expected):
    require(Path(manifest).resolve().parent==Path.cwd() and hashlib.sha256(Path(manifest).read_bytes()).hexdigest()==expected,'private_manifest')
    m=json.loads(Path(manifest).read_bytes());registration=json.loads(load(m['registration'],8*1024**2));root=Path(m['project_root'])
    require(registration['review_state']=='Root_reviewed_team_AMF_ANMF_manual_service_v2' and registration['purpose']=='manual_team_AMF_ANMF_registered_capture_service_v2','authority')
    require(registration.get('maximum_backbone_forwards_per_request')==1 and registration.get('no_automatic_retry') is True and registration.get('private_functional_inputs_or_results_imported') is False,'manual_single_query_policy')
    require('functional_budget' not in registration and 'allowed_query_images' not in registration,'not_private_functional_budget')
    denied={'38ff060d59244bd9576b8d07858a6610cb1e611ef1aeff549451d0b909913d75','fe9451b198f8d88fbc28a633fc4acf9af41687bbf2a3312cad04112f980b27ff'}
    require(set(registration['denied_private_raw_RGB_SHA256'])==denied and m['raw_RGB_sha256'] not in denied,'known_private_functional_pixels_excluded')
    from uuid import UUID
    require(str(UUID(m['owner_session_id']))==m['owner_session_id'] and Path.cwd().parent==root/'runtime/team-AMF-ANMF-manual-queries-v2'/m['owner_session_id'],'same_service_owner_query_namespace')
    for ref in registration['source_pins']:load(ref,8*1024**2)
    require(any(Path(r['path']).resolve()==Path(__file__).resolve() for r in registration['source_pins']),'worker_registered')
    stop();product=m['product'];require(product in ('AMF','ANMF'),'explicit_product')
    assets=registration['parts'][product];cal=json.loads(load(assets['calibration']));cut=float(cal['head_thr'])
    require(cal['mode']=='head' and cal['use_fg'] is True,'original_head_policy')
    backbone=load(registration['backbone']);headraw=load(assets['head']);raw=load(m['image'],64*1024**2)
    os.environ.update(XFORMERS_DISABLED='1',HF_HUB_OFFLINE='1',TORCH_HOME=str(Path.cwd()/'unused-offline-cache'))
    sys.path.insert(0,str(root/'runtime/team-reference-s2b-v1/official-dinov2'))
    import numpy as np
    import torch
    from PIL import Image
    from dinov2.hub.backbones import dinov2_vits14
    torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    require(torch.cuda.is_available() and torch.cuda.device_count()==1,'one_explicit_CUDA_device')
    require(torch.cuda.mem_get_info()[0]>3*1024**3,'fresh_GPU_3GiB_headroom')
    with Image.open(io.BytesIO(raw)) as im:
        require(im.size==tuple(m['size']) and im.format=='PNG','same_original_native_PNG')
        rgb=im.convert('RGB');pixels=rgb.tobytes();require(hashlib.sha256(pixels).hexdigest()==m['raw_RGB_sha256'] and hashlib.sha256(('RGB:%dx%d:'%rgb.size).encode('ascii')+pixels).hexdigest()==m['decoded_pixel_sha256'],'original_raw_RGB_and_canonical_ROI_RGB')
        w,h=im.size;s=min(1.,800/max(w,h));iw=max(14,int(w*s)//14*14);ih=max(14,int(h*s)//14*14)
        g=np.asarray(im.convert('L').resize((iw,ih),Image.Resampling.BILINEAR),np.float32)/255
    stop();model=dinov2_vits14(pretrained=False)
    model.load_state_dict(torch.load(io.BytesIO(backbone),map_location='cpu',weights_only=True),strict=True)
    model=model.to(device='cuda',dtype=torch.float16).eval().requires_grad_(False)
    head=torch.nn.Sequential(torch.nn.Linear(384,256),torch.nn.GELU(),torch.nn.Dropout(.2),torch.nn.Linear(256,1))
    head.load_state_dict(torch.load(io.BytesIO(headraw),map_location='cpu',weights_only=True),strict=True)
    head=head.to('cuda').eval().requires_grad_(False)
    mean=torch.tensor([.485,.456,.406],device='cuda').view(1,3,1,1);std=torch.tensor([.229,.224,.225],device='cuda').view(1,3,1,1)
    stop();save('forward-attempt-v1.json',{'attempted':True,'completed':None,'original_product':product});start=time.monotonic()
    with torch.inference_mode():
        gray=torch.from_numpy(g.copy()).to('cuda')[None,None]
        x=((gray.repeat(1,3,1,1)-mean)/std).half()
        features=torch.nn.functional.normalize(model.forward_features(x)['x_norm_patchtokens'][0].float(),dim=-1)
        scores=torch.sigmoid(head(features).squeeze(-1))
        fg=torch.nn.functional.avg_pool2d(gray,14).flatten()>.03
        scores[~fg]=0
        grid=scores.reshape(ih//14,iw//14).cpu().numpy()
    torch.cuda.synchronize();stop();score=float(grid.max())
    require(np.isfinite(grid).all() and np.all(grid>=0) and np.all(grid<=1),'finite_raw_grid_not_probability')
    mask=np.asarray(Image.fromarray((grid>cut).astype(np.uint8)*255).resize((w,h),Image.Resampling.NEAREST))>0
    rgba=np.zeros((h,w,4),dtype=np.uint8);rgba[mask]=[210,42,30,110]
    Image.fromarray(rgba,'RGBA').save('semantic-map.png',format='PNG')
    # No GT, bank, type classifier, instance grouping or fitted threshold is loaded.
    result={'state':'complete_original_team_image_semantic_query','product':product,'manifest_sha256':expected,
      'raw_image_score':score,'cutoff':cut,'is_defect':score>cut,'positive_rule':'strict_greater_ties_normal',
      'rounded_report_score':round(score,4),'rounded_decision_disagrees':(round(score,4)>cut)!=(score>cut),
      'grid_size':[iw//14,ih//14],'native_size':[w,h],'semantic_positive_pixels':int(mask.sum()),
      'semantic_map_sha256':hashlib.sha256(Path('semantic-map.png').read_bytes()).hexdigest(),
      'actual_backbone_forwards':1,'new_optimizer_updates':0,'REF_CAL_forwards':0,'type_model_calls':0,
      'backbone_SHA':registration['backbone']['sha256'],'head_SHA':assets['head']['sha256'],
      'calibration_SHA':assets['calibration']['sha256'],'image_sha256':m['image']['sha256'],'decoded_pixel_sha256':m['decoded_pixel_sha256'],
      'precision':'FP16_backbone_FP32_normalized_features_FP32_head','elapsed_seconds':time.monotonic()-start,
      'GPU_peak_allocated_bytes':torch.cuda.max_memory_allocated(),'semantic_is_instance_boxes':False,
      'confidence':None,'defect_type':None,'cause':None,'GT_loaded':False,'source_post_verified':False}
    for ref in registration['source_pins']:load(ref,8*1024**2)
    load(registration['backbone']);load(assets['head']);load(assets['calibration']);load(m['image'],64*1024**2)
    result['source_post_verified']=True;stop();save('result.json',result)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--manifest',required=True);p.add_argument('--manifest-sha256',required=True);a=p.parse_args()
    try:main(a.manifest,a.manifest_sha256)
    except BaseException as e:
        save('failure.json',{'state':'failed_preserved_not_performance_zero','error_type':type(e).__name__,'forward_attempted':Path('forward-attempt-v1.json').exists(),'completed_forwards':None})
        raise
