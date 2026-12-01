"""Reviewed label-free TRAIN43 research feature export, one frozen512 model load.

No role conversion to DEV, training, automatic downloads or confidence output.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import time

PHASE='startup'
SUPPORT_SHA='ddae0230c2d309928b6f09e0c48b4cb9a6fc59fe19b2ade3f3a345edd8aeaeab'

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def write(path,value):
    path=Path(path);temp=path.with_suffix('.tmp');temp.write_bytes(canonical(value));temp.replace(path)
def sha(path):
    path=Path(path)
    if any(p.is_symlink() or p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400 for p in (path,*path.parents)):
        raise ValueError('patchcore_cache_file_alias')
    before=path.stat();key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:raise ValueError('patchcore_cache_regular_file_required')
    value=hashlib.sha256()
    with path.open('rb') as stream:
        if key(before)!=key(os.fstat(stream.fileno())):raise ValueError('patchcore_cache_open_identity_changed')
        for block in iter(lambda:stream.read(1024**2),b''):value.update(block)
        if key(before)!=key(os.fstat(stream.fileno())):raise ValueError('patchcore_cache_read_identity_changed')
    if key(before)!=key(path.stat()):raise ValueError('patchcore_cache_path_identity_changed')
    return value.hexdigest()

def run(request_path,manifest_path,output):
    global PHASE
    cwd=Path.cwd().resolve()
    if (not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode
            or request_path!=cwd/'request.json' or manifest_path!=cwd/'manifest.json' or output!=cwd/'result.json'):
        raise ValueError('patchcore_cache_private_startup_required')
    manifest=json.loads(manifest_path.read_bytes());request=json.loads(request_path.read_bytes())
    if (sha(request_path)!=manifest['request_sha256'] or sha(sys.executable)!=manifest['python_sha256']
            or os.environ.get('CUDA_VISIBLE_DEVICES')!=manifest['gpu_uuid']
            or os.environ.get('CUBLAS_WORKSPACE_CONFIG')!=':4096:8'):
        raise ValueError('patchcore_cache_start_binding_changed')
    def sources():
        for relative,expected in manifest['source_pins'].items():
            path=cwd/relative
            if not path.resolve().is_relative_to(cwd) or sha(path)!=expected:raise ValueError('patchcore_cache_source_changed')
    def inputs():
        for pin in manifest['readonly_inputs']:
            if sha(pin['path'])!=pin['sha256']:raise ValueError('patchcore_cache_readonly_input_changed')
    sources();inputs()
    support_path=cwd/'patchcore-local-feature-probe.py';raw=support_path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SUPPORT_SHA:raise ValueError('patchcore_cache_runtime_verifier_changed')
    support={'__name__':'reviewed_runtime_support','__file__':str(support_path)}
    exec(compile(raw,str(support_path),'exec'),support)
    PHASE='runtime_preverification'
    before=support['verify_runtime'](manifest['runtime_manifest'],manifest['runtime_manifest_sha256'],Path(manifest['site']).parent.parent)
    sys.pycache_prefix=str(cwd/'cache/python-bytecode');site=Path(manifest['site']).resolve()
    sys.path[:0]=[str(cwd/'code'),str(site)]
    from mnc_harness.patchcore_cache_export import validate_export_request,digest,PURPOSE,ROLE
    from mnc_harness.patchcore import SCORE_KIND
    from mnc_harness.patchcore_tiled import TiledRecipe,MatrixBank,image_raw
    from mnc_harness.adapters.patchcore_tiled_worker import TiledFeatures
    validate_export_request(request)
    if any(Path(r['image_path'])!=cwd/'input'/(r['sample_id']+'.image') for r in request['samples']):
        raise ValueError('patchcore_cache_owned_photo_path_changed')
    if digest(request)!=manifest['request_sha256']:raise ValueError('patchcore_cache_UTF8_codec_changed')
    recipe=TiledRecipe(tile_size=512)
    if (request['model_binding']['bank_sha256']!=manifest['bank_payload']['sha256']
            or request['model_binding']['recipe_sha256']!=recipe.fingerprint):
        raise ValueError('patchcore_cache_actual_model_binding_changed')
    bank=json.loads(Path(manifest['bank_manifest']['path']).read_bytes())
    if (bank['bank_sha256']!=manifest['bank_payload']['sha256'] or bank['recipe_sha256']!=recipe.fingerprint
            or bank['bank_rows']!=7984 or bank['feature_rows']!=798400 or bank['dimension']!=1024
            or len(bank['selected_indices'])!=7984 or len(set(bank['selected_indices']))!=7984
            or any(type(i) is not int or not 0<=i<798400 for i in bank['selected_indices'])
            or digest(bank['selected_indices'])!=bank['selected_indices_sha256']):
        raise ValueError('patchcore_cache_fixed_bank_changed')
    PHASE='package_import'
    import torch
    import torchvision
    if (torch.__version__!='2.9.1+cu128' or torchvision.__version__!='0.24.1+cu128'
            or not Path(torch.__file__).resolve().is_relative_to(site) or not Path(torchvision.__file__).resolve().is_relative_to(site)):
        raise ValueError('patchcore_cache_package_origin_changed')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    torch.backends.cudnn.benchmark=False;torch.backends.cudnn.deterministic=True
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    torch.cuda.set_per_process_memory_fraction(.30,0)
    if (torch.cuda.device_count()!=1 or str(torch.cuda.get_device_properties(0).uuid).lower().removeprefix('gpu-')
            !=manifest['gpu_uuid'].lower().removeprefix('gpu-')):
        raise ValueError('patchcore_cache_actual_GPU_changed')
    torch.cuda.reset_peak_memory_stats(0);started=time.monotonic();features=None;matrix=None
    def monitor():
        if (cwd/'cancel.request').exists():raise ValueError('patchcore_cache_cancelled')
        if torch.cuda.mem_get_info(0)[0]<4096*1024**2:raise ValueError('patchcore_cache_GPU_reserve_low')
    try:
        PHASE='backbone_load';monitor()
        features=TiledFeatures(torch,torchvision,manifest['weights'],'cuda:0',recipe=recipe)
        matrix=MatrixBank(manifest['bank_payload']['path'],bank['selected_indices'],torch=torch,device='cuda:0',
            expected_sha256=manifest['bank_payload']['sha256'],monitor=monitor)
        PHASE='TRAIN43_all63_tiles';batch_dir=cwd/'raw';batch_dir.mkdir();batches=[];seen=0
        with torch.inference_mode():
            for index in range(7):
                rows=request['samples'][index*7:(index+1)*7];samples={}
                for row in rows:
                    monitor();samples[row['sample_id']]=image_raw(features,row,matrix,torch=torch,monitor=monitor);seen+=1
                    write(cwd/'progress.json',{'schema_version':1,'phase':PHASE,'completed':seen,'total':43,
                        'elapsed_compute_seconds':time.monotonic()-started,'request_sha256':manifest['request_sha256']})
                raw={'schema_version':1,'recipe_sha256':recipe.fingerprint,'bank_sha256':manifest['bank_payload']['sha256'],
                    'source_labels_supplied_to_model':False,'score_kind':SCORE_KIND,'normalization':'none','samples':samples}
                path=batch_dir/('batch-%02d.json'%index);write(path,raw)
                batches.append({'path':str(path),'sha256':sha(path),'sample_ids':[r['sample_id'] for r in rows]})
        if seen!=43:raise ValueError('patchcore_cache_incomplete_TRAIN43_export')
        torch.cuda.synchronize()
        result={'schema_version':1,'purpose':PURPOSE,'role':ROLE,
            'request_sha256':manifest['request_sha256'],'model_binding':request['model_binding'],'count':43,'batches':batches,
            'precision':'FP32_no_autocast_no_TF32','allocator_fraction':.30,
            'peak_allocated_bytes':int(torch.cuda.max_memory_allocated(0)),'peak_reserved_bytes':int(torch.cuda.max_memory_reserved(0)),
            'elapsed_compute_seconds':time.monotonic()-started,
            'confidence':None,'factory_qualified':False}
        features.close();features=None;matrix=None;torch.cuda.empty_cache();torch.cuda.synchronize()
        PHASE='runtime_postverification';sources();inputs()
        after=support['verify_runtime'](manifest['runtime_manifest'],manifest['runtime_manifest_sha256'],Path(manifest['site']).parent.parent)
        if before!=after:raise ValueError('patchcore_cache_runtime_changed')
        result['runtime_prepost']={'before':before,'after':after};write(output,result)
    finally:
        if features is not None:features.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('request','manifest','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    try:run(args.request.resolve(),args.manifest.resolve(),args.output.resolve())
    except BaseException as error:
        code=str(error) if re.fullmatch('patchcore_cache_[A-Za-z_]{1,100}',str(error)) else None
        frames=[];trace=error.__traceback__
        while trace is not None:
            file=Path(trace.tb_frame.f_code.co_filename).name
            if file in ('patchcore-local-train-cache-worker.py','patchcore_tiled.py','patchcore_tiled_worker.py','patchcore_worker.py'):
                frames.append({'file':file,'function':trace.tb_frame.f_code.co_name[:80],'line':trace.tb_lineno})
            trace=trace.tb_next
        lowered=str(error).lower();category='out_of_memory' if 'out of memory' in lowered else 'nonfinite' if 'finite' in lowered else 'other'
        write(Path.cwd()/'failure.json',{'schema_version':1,'phase':PHASE,'error_type':type(error).__name__,
            'error_code':code,'category':category,'frames':frames[-12:],'confidence':None})
        raise SystemExit(1)

if __name__=='__main__':main()
