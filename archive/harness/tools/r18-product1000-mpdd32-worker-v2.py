"""One CPU load,32 native1024 photos,288 native512 tile forwards; no GT or TRAIN."""
from __future__ import annotations
import argparse, ctypes, hashlib, importlib.metadata, json, os, sys, time
from ctypes import wintypes
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MODEL=ROOT/'configs/models/rtdetr_r18_focus1000_development_v1.json'
MODEL_SHA='5ad8471bccda4659347a4a4a6f38bf784c4ff8e634ef7f02ee35bd9857a89d96'
CP_SHA='35bdcda122e0d332d4cf641239d3c3c43e13c48fc01a413734238f3fdc444f42'


def require(ok,code):
    if not ok:raise ValueError('product1000_MPDD_batch_'+code)


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def identity(path):
    s=Path(path).stat();return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def write(path,value):
    p=Path(path);t=p.with_suffix(p.suffix+'.tmp')
    with t.open('wb') as f:f.write(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode());f.flush();os.fsync(f.fileno())
    os.replace(t,p)


def owner(expected):
    from mnc_harness.process_runner import _WindowsApi
    api=_WindowsApi();handle=api.kernel.GetCurrentProcess();inside=wintypes.BOOL()
    api.checked(api.kernel.IsProcessInJob(handle,None,ctypes.byref(inside)))
    created,exited,kernel,user=(wintypes.FILETIME() for _ in range(4))
    api.checked(api.kernel.GetProcessTimes(handle,ctypes.byref(created),ctypes.byref(exited),ctypes.byref(kernel),ctypes.byref(user)))
    actual={'pid':os.getpid(),'owner_sid':api.owner_sid(handle),'process_created_filetime':(created.dwHighDateTime<<32)|created.dwLowDateTime}
    require(inside.value and all(expected.get(k)==v for k,v in actual.items()) and expected['process_group']=='private_windows_job'
            and expected['job_assigned_before_resume'] is True and expected['breakaway_allowed'] is False,'private_Job_owner')
    return actual


class Stop(Exception):pass


def run(path):
    request=json.loads(Path(path).read_bytes());out=Path(request['output_dir']).resolve(strict=True);began=time.monotonic()
    require(out==Path.cwd().resolve() and out.is_relative_to(ROOT/'runtime/r18-product1000-mpdd32-v2')
            and sys.dont_write_bytecode and sys.flags.isolated and sys.flags.no_site and os.environ.get('CUDA_VISIBLE_DEVICES')=='-1','owned_CPU_CWD')
    require(sha(__file__)==request['worker_sha256'] and request['maximum_photos']==32 and request['maximum_forwards']==288,'fixed_batch')
    base={'schema_version':1,'run_id':request['run_id'],'state':'failed','complete':False,'worker_sha256':request['worker_sha256'],
        'plan_sha256':request['plan_sha256'],'checkpoint_sha256':CP_SHA,'prior_failed_attempt':request['prior_failed_attempt'],'model_load_count':0,'new_optimizer_updates':0,
        'source_labels_supplied_to_model':False,'device':'cpu','precision':'FP32_no_autocast','photo_attempts':0,
        'photos_completed':0,'tile_attempts':0,'forwards_completed':0,'samples':[],'source_pre_post_verified':False}
    model=torch=None
    try:
        sys.path.insert(0,str(ROOT));base['owner']=owner(request['owner'])
        site=Path(request['site_packages']).resolve(strict=True)
        require(site==ROOT/'runtime/environments/rtdetr-cpu/Lib/site-packages','fixed_existing_CPU_site')
        sys.path.insert(0,str(site))
        require(Path(request['model']['path']).resolve()==MODEL and request['model']['sha256']==MODEL_SHA and sha(MODEL)==MODEL_SHA,'product_manifest')
        manifest=json.loads(MODEL.read_bytes());rows=request['samples']
        require(len(rows)==len({r['sample_id'] for r in rows})==32 and all(set(r)=={'sample_id','image_path','image_sha256','image_width','image_height'}
                and r['image_width']==r['image_height']==1024 for r in rows),'label_free_native32')
        sources=request['source_pins']
        require(all(sha(p)==digest for p,digest in sources.items()),'pinned_helpers_changed')
        from mnc_harness.adapters import rtdetr_focus1000_cpu_v1 as profile
        worker=profile.worker;worker.require_cpu_environment();profile.validate_manifest(manifest)
        require(manifest['artifacts']['checkpoint']['sha256']==CP_SHA and manifest['runtime']['cpu_threads']==4,'same_product_recipe')
        verified=profile.verify_assets(manifest)  # One existing qualification path, not32 repeated loads.
        tracked={p:identity(p) for p in verified['tracked']};small={p:identity(p) for p in sources}
        assets={str(p):identity(p) for p in verified['artifacts'].values()}
        worker.install_readonly_guard(Path(manifest['source_project_root']))
        def control():
            if (out/'STOP').exists():raise Stop('parent_STOP')
            require(all(identity(p)==v for p,v in small.items()) and all(identity(p)==v for p,v in assets.items()),'active_source_asset_changed')
        def progress():write(out/'progress.json',{k:v for k,v in base.items() if k!='samples'}|{'elapsed_seconds':time.monotonic()-began})
        control();source_root=worker.stage_upstream(manifest,verified,out/'upstream-source')
        import torch
        import numpy
        import PIL
        import torchvision
        from PIL import Image
        from torchvision.transforms.functional import pil_to_tensor
        base['runtime_versions']={}
        for key,module in (('torch',torch),('torchvision',torchvision),('numpy',numpy),('pillow',PIL)):
            actual=importlib.metadata.version(key);require(actual.split('+')[0]==manifest['runtime']['package_versions'][key],'critical_runtime_version')
            origin=Path(module.__file__).resolve(strict=True);require(origin.is_relative_to(site),'critical_module_must_come_from_fixed_CPU_site')
            base['runtime_versions'][key]={'version':actual,'origin':str(origin)}
        torch.set_num_threads(4);torch.set_num_interop_threads(1)
        loaded=torch.load(verified['artifacts']['checkpoint'],map_location='cpu',weights_only=True)
        state=profile.validate_checkpoint_payload(loaded,verified['metadata'])
        model=worker.make_model(torch,source_root,state);del loaded,state
        model.requires_grad_(False);versions=tuple(p._version for p in model.parameters());base['model_load_count']=1
        require(all(p.dtype==torch.float32 for p in model.parameters()) and not model.training,'CPU_FP32_eval')
        for row in rows:
            control();base['photo_attempts']+=1;progress()
            neutral={'schema_version':1,'image_path':row['image_path'],'image_sha256':row['image_sha256'],'image_width':1024,'image_height':1024,'device':'cpu'}
            image_path=worker.validate_request(neutral);image_id=identity(image_path);detections=[];started=time.monotonic()
            tiles=worker.fixed_tiles(1024,1024);require(len(tiles)==9,'fixed9_tiles')
            with Image.open(image_path) as photo:
                require(photo.mode=='RGB' and photo.size==(1024,1024) and photo.getexif().get(274,1)==1 and getattr(photo,'n_frames',1)==1,'static_native_RGB')
                photo.load()
                with torch.inference_mode():
                    for tile_index,tile in enumerate(tiles):
                        control();base['tile_attempts']+=1;require(base['tile_attempts']<=288,'finite288')
                        with photo.crop(tile) as crop:image=pil_to_tensor(crop).float().div_(255).unsqueeze(0).to('cpu')
                        require(tuple(image.shape)==(1,3,512,512),'unchanged_native512_preprocess')
                        outputs=model(image);base['forwards_completed']+=1
                        for detection in worker.decode_tile(torch,outputs):
                            x1,y1,x2,y2=detection['pixels'];bbox=worker.xyxy([(x1+tile[0])/1024,(y1+tile[1])/1024,(x2+tile[0])/1024,(y2+tile[1])/1024])
                            detections.append({'bbox':bbox,'score':detection['score'],'model_class':detection['model_class'],'tile_index':tile_index})
                        del image,outputs;progress()
            require(identity(image_path)==image_id,'image_changed_during_batch')
            base['samples'].append({'sample_id':row['sample_id'],'image_sha256':row['image_sha256'],'image_width':1024,'image_height':1024,
                'detections':worker.global_nms(detections),'fixed_tile_count':9,'error':None,'elapsed_seconds':time.monotonic()-started})
            base['photos_completed']+=1;progress()
        control();require(all(identity(p)==v for p,v in tracked.items()),'source_asset_post_identity')
        require(tuple(p._version for p in model.parameters())==versions and not torch.cuda.is_initialized(),'no_TRAIN_or_GPU')
        require(base['photos_completed']==32 and base['forwards_completed']==base['tile_attempts']==288,'complete_finite_batch')
        base.update(state='complete',complete=True,source_pre_post_verified=True,CUDA_initialized=False)
    except Stop as error:base.update(state='controlled_stop',error_type=type(error).__name__,error=str(error))
    except BaseException as error:base.update(state='failed',error_type=type(error).__name__,error=str(error)[:400])
    finally:
        model=None;base['elapsed_seconds']=time.monotonic()-began;write(out/'result.json',base)
    return 0 if base['state']=='complete' else 1


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--request',required=True);raise SystemExit(run(p.parse_args().request))
