"""Fixed two-image FP32 feature probe. Only the private reviewed parent starts it."""
from __future__ import annotations
import hashlib
import json
import os
import re
from pathlib import Path,PurePosixPath
import stat
import sys
import time

_PHASE='startup'
_RUNTIME_PATH=None


def phase(value):
    global _PHASE
    _PHASE=value


def sha(path):
    result=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024**2),b''):result.update(block)
    return result.hexdigest()


def write(path,value):
    raw=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    temporary=path.with_suffix('.tmp');temporary.write_bytes(raw);temporary.replace(path)


PACKAGES={'filelock':'4.1.1','fsspec':'2026.9.0','jinja2':'3.1.6','markupsafe':'3.0.4','mpmath':'1.3.0',
    'networkx':'3.7','numpy':'2.4.3','pillow':'12.3.0','scipy':'1.18.1','setuptools':'84.0.0','sympy':'1.14.0',
    'torch':'2.9.1+cu128','torchvision':'0.24.1+cu128','typing-extensions':'4.16.0'}


def verify_runtime(path,expected,environment):
    """Actual sequential bytes, before imports and after computation."""
    global _RUNTIME_PATH
    path=Path(path);environment=Path(environment).resolve()
    if path.stat().st_size>32*1024**2:raise ValueError('patchcore_probe_runtime_manifest_too_large')
    raw=path.read_bytes()
    if len(raw)>32*1024**2 or hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('patchcore_probe_runtime_manifest_changed')
    value=json.loads(raw)
    fields={'schema_version','environment','packages','files','installer_generated_record_paths','wheel_proofs','files_fingerprint_sha256'}
    if (type(value) is not dict or set(value)!=fields or type(value['schema_version']) is not int or value['schema_version']!=1
            or Path(value['environment']).resolve()!=environment or value['packages']!=PACKAGES
            or type(value['files']) is not list or not 1<=len(value['files'])<=100000):
        raise ValueError('patchcore_probe_exact_runtime_required')
    rows=value['files'];wire=json.dumps(rows,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    if hashlib.sha256(wire).hexdigest()!=value['files_fingerprint_sha256']:
        raise ValueError('patchcore_probe_runtime_inventory_changed')
    seen=set();total=0
    for row in rows:
        if type(row) is not dict or set(row)!={'path','bytes','sha256','verification_kind'}:
            raise ValueError('patchcore_probe_runtime_row_changed')
        relative=PurePosixPath(row['path'])
        if (relative.is_absolute() or any(part in ('..','.') for part in relative.parts) or str(relative)!=row['path']
                or '\\' in row['path'] or ':' in row['path'] or row['path'] in seen or type(row['bytes']) is not int or row['bytes']<0
                or row['verification_kind'] not in ('installed_record_sha256','exact_pinned_wheel_member_sha256','installer_generated_record_anchored_after_install')):
            raise ValueError('patchcore_probe_runtime_path_changed')
        seen.add(row['path']);target=environment/Path(relative)
        _RUNTIME_PATH=row['path'][:200]
        if not target.resolve().is_relative_to(environment):raise ValueError('patchcore_probe_runtime_path_escaped')
        if any(p.is_symlink() or p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400 for p in (target,*target.parents)):
            raise ValueError('patchcore_probe_runtime_link_changed')
        before=target.stat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=row['bytes']:
            raise ValueError('patchcore_probe_runtime_file_identity_changed')
        observed=hashlib.sha256();count=0
        with target.open('rb') as stream:
            opened=os.fstat(stream.fileno())
            if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(opened.st_dev,opened.st_ino,opened.st_size,opened.st_mtime_ns):
                raise ValueError('patchcore_probe_runtime_open_identity_changed')
            for block in iter(lambda:stream.read(1024**2),b''):observed.update(block);count+=len(block)
            after=os.fstat(stream.fileno())
        final=target.stat();key=lambda info:(info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns)
        if key(before)!=key(after) or key(before)!=key(final) or count!=row['bytes'] or observed.hexdigest()!=row['sha256']:
            raise ValueError('patchcore_probe_runtime_actual_payload_changed')
        total+=count
    if sha(path)!=expected:raise ValueError('patchcore_probe_runtime_manifest_changed_after')
    _RUNTIME_PATH=None
    return {'manifest_sha256':expected,'file_count':len(rows),'bytes':total,'actual_all_file_sha256_verified':True}


def run(request_path,manifest_path,output):
    phase('input_verification')
    cwd=Path.cwd().resolve();request_path=Path(request_path);manifest_path=Path(manifest_path);output=Path(output)
    if (not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode
            or request_path.parent!=cwd or manifest_path.parent!=cwd or output!=cwd/'result.json'):
        raise ValueError('patchcore_probe_private_no_site_startup_required')
    manifest=json.loads(manifest_path.read_bytes());request=json.loads(request_path.read_bytes())
    if sha(request_path)!=manifest['request_sha256'] or manifest['gpu_uuid']!='GPU-00000000-0000-4000-8000-755f55d0b2f8':
        raise ValueError('patchcore_probe_fixed_input_changed')
    for relative,expected in manifest['source_pins'].items():
        path=cwd/relative
        if not path.resolve().is_relative_to(cwd) or sha(path)!=expected:raise ValueError('patchcore_probe_source_changed')
    if sha(sys.executable)!=manifest['python_sha256']:raise ValueError('patchcore_probe_python_changed')
    if os.environ.get('CUDA_VISIBLE_DEVICES')!=manifest['gpu_uuid'] or os.environ.get('CUBLAS_WORKSPACE_CONFIG')!=':4096:8':
        raise ValueError('patchcore_probe_gpu_binding_changed')
    phase('runtime_preverification')
    runtime_before=verify_runtime(manifest['runtime_manifest'],manifest['runtime_manifest_sha256'],Path(manifest['site']).parent.parent)
    # Ignore installed pre-existing bytecode; -B also prevents new writes.
    sys.pycache_prefix=str(cwd/'cache'/'python-bytecode')
    site=Path(manifest['site']);sys.path.insert(0,str(site));sys.path.insert(0,str(cwd/'code'))
    phase('package_import')
    import torch
    import torchvision
    from mnc_harness.adapters.patchcore_tiled_worker import TiledFeatures
    from mnc_harness.patchcore_tiled import TiledRecipe,MatrixBank,image_raw,native_tiles,memory_plan
    from mnc_harness.patchcore import PatchcoreRecipe,validate_request
    validate_request(request)
    if (torch.__version__!='2.9.1+cu128' or torchvision.__version__!='0.24.1+cu128'
            or not Path(torch.__file__).resolve().is_relative_to(site.resolve())
            or not Path(torchvision.__file__).resolve().is_relative_to(site.resolve())
            or torch.cuda.device_count()!=1 or len(request['samples'])!=2):
        raise ValueError('patchcore_probe_runtime_changed')
    phase('gpu_initialization')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    torch.backends.cudnn.benchmark=False;torch.backends.cudnn.deterministic=True
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    torch.cuda.set_per_process_memory_fraction(.30,0)
    observed_uuid=str(torch.cuda.get_device_properties(0).uuid).lower().removeprefix('gpu-')
    if observed_uuid!=manifest['gpu_uuid'].lower().removeprefix('gpu-'):
        raise ValueError('patchcore_probe_actual_gpu_changed')
    torch.cuda.reset_peak_memory_stats(0)
    features=None;wrapped=None;timed_bank=None;bank=None;profiles=[];started=time.monotonic()
    def monitor():
        if torch.cuda.mem_get_info(0)[0]<4096*1024**2:raise ValueError('patchcore_probe_gpu_reserve_low')
    def stats(values):
        values=sorted(values)
        return {'count':len(values),'total_seconds':sum(values),'minimum_seconds':values[0],
                'median_seconds':values[(len(values)-1)//2],'p90_seconds':values[(len(values)*9+9)//10-1],
                'maximum_seconds':values[-1]}
    def feature_sha(value):
        if tuple(value.shape)!=(1600,1024) or value.dtype!=torch.float32 or not bool(torch.isfinite(value).all().item()):
            raise ValueError('patchcore_probe_nonfinite_or_shape_changed')
        return hashlib.sha256(value.detach().cpu().contiguous().numpy().astype('<f4',copy=False).tobytes()).hexdigest()
    try:
        monitor();phase('timing_support_bank_load')
        metadata_path=Path(manifest['timing_bank_manifest'])
        if sha(metadata_path)!=manifest['timing_bank_manifest_sha256']:
            raise ValueError('patchcore_probe_timing_bank_metadata_changed')
        metadata=json.loads(metadata_path.read_bytes())
        if (metadata['bank_rows']!=7984 or metadata['dimension']!=1024
                or metadata['bank_sha256']!=manifest['timing_bank_sha256']):
            raise ValueError('patchcore_probe_full8k_timing_support_required')
        bank=MatrixBank(manifest['timing_bank_path'],metadata['selected_indices'],torch=torch,device='cuda:0',
            expected_sha256=manifest['timing_bank_sha256'],monitor=monitor)
        for tile_size in (1024,512):
            phase('native_%d_feature_matrix_fusion'%tile_size);recipe=TiledRecipe(tile_size=tile_size)
            features=TiledFeatures(torch,torchvision,manifest['weights'],'cuda:0',recipe=recipe)
            bank.diagnostic={'negative_before_clamp_count':0,'minimum_before_clamp':0.,'matrix_calls':0,'maximum_matrix_elements':0}
            samples=[]
            for row in request['samples']:
                feature_times=[];matrix_times=[];first_hash=[]
                class TimedFeatures:
                    def __init__(self,inner):self.inner=inner;self.recipe=inner.recipe
                    def tiles(self,current):
                        iterator=self.inner.tiles(current)
                        for _ in range(self.recipe.tiles_per_photo):
                            monitor();torch.cuda.synchronize();begin=time.monotonic()
                            tile,value=next(iterator);torch.cuda.synchronize();feature_times.append(time.monotonic()-begin)
                            if not first_hash:first_hash.append(feature_sha(value))
                            yield tile,value
                        try:next(iterator)
                        except StopIteration:return
                        raise ValueError('patchcore_probe_extra_native_tile')
                class TimedBank:
                    def nearest(self,value,*,excluded_image=None):
                        monitor();torch.cuda.synchronize();begin=time.monotonic()
                        result=bank.nearest(value,excluded_image=excluded_image);torch.cuda.synchronize()
                        matrix_times.append(time.monotonic()-begin);return result
                wrapped=TimedFeatures(features);timed_bank=TimedBank()
                begin=time.monotonic();raw=image_raw(wrapped,row,timed_bank,torch=torch,monitor=monitor)
                torch.cuda.synchronize();elapsed=time.monotonic()-begin
                import numpy as np
                grid=np.asarray(raw['score_grid'],dtype='<f4')
                if (tuple(grid.shape)!=(256,306) or not bool(np.isfinite(grid).all())
                        or len(raw['tile_scores'])!=recipe.tiles_per_photo):
                    raise ValueError('patchcore_probe_native_original_fusion_changed')
                if len(samples)==0:
                    first=native_tiles(row['width'],row['height'],recipe)[0]
                    repeated=features._features(features._tensor(features._photo(row),first))
                    if feature_sha(repeated)!=first_hash[0]:raise ValueError('patchcore_probe_repeat_changed')
                    del repeated
                samples.append({'sample_id':row['sample_id'],'image_sha256':row['image_sha256'],
                    'feature_shape':[1600,1024],'dtype':'float32','all_tile_features_finite':True,
                    'first_tile_feature_sha256':first_hash[0],'tile_count':recipe.tiles_per_photo,
                    'feature_timing':stats(feature_times),'matrix_timing':stats(matrix_times),
                    'whole_image_pipeline_seconds':elapsed,
                    'fusion_and_cpu_overhead_seconds':max(0.,elapsed-sum(feature_times)-sum(matrix_times)),
                    'original_grid_shape':[256,306],'original_grid_finite':True,
                    'original_grid_sha256':hashlib.sha256(grid.tobytes()).hexdigest()})
            torch.cuda.synchronize()
            profiles.append({'tile_size':tile_size,'recipe_sha256':recipe.fingerprint,'tile_count':recipe.tiles_per_photo,
                'samples':samples,'first_sample_first_tile_repeat_identical':True,
                'distance_diagnostics':dict(bank.diagnostic),
                'global_peak_allocated_bytes':int(torch.cuda.max_memory_allocated(0)),
                'global_peak_reserved_bytes':int(torch.cuda.max_memory_reserved(0))})
            features.close();features=None;wrapped=None;timed_bank=None;torch.cuda.empty_cache()
        bank=None;torch.cuda.empty_cache();torch.cuda.synchronize()
        result={'schema_version':1,'state':'tiled_feature_matrix_fusion_timing_verified',
            'request_sha256':manifest['request_sha256'],'gpu_uuid':manifest['gpu_uuid'],'profiles':profiles,
            'precision':'FP32_no_autocast_no_TF32','distance_precision_profile':'FP32_norm_gemm_squared_l2_clamp_zero_no_autocast_no_TF32_v1',
            'allocator_fraction':.30,'peak_allocated_bytes':int(torch.cuda.max_memory_allocated(0)),
            'peak_reserved_bytes':int(torch.cuda.max_memory_reserved(0)),'elapsed_compute_seconds':time.monotonic()-started,
            'timing_support_bank_sha256':manifest['timing_bank_sha256'],
            'timing_support_scope':'qualified_whole320_bank_for_kernel_timing_only_not_highres_candidate_bank',
            'candidate_bank_fitted':False,'threshold_applied':False,'raw_scores_emitted':False,
            'model_loaded':True,'gpu_used':True,'detection_evaluated':False,'performance_qualified':False,
            'memory_plan':memory_plan(),'confidence':None}
        for relative,expected in manifest['source_pins'].items():
            if sha(cwd/relative)!=expected:raise ValueError('patchcore_probe_source_changed_after')
        if sha(metadata_path)!=manifest['timing_bank_manifest_sha256'] or sha(manifest['timing_bank_path'])!=manifest['timing_bank_sha256']:
            raise ValueError('patchcore_probe_timing_support_changed_after')
        phase('runtime_postverification')
        runtime_after=verify_runtime(manifest['runtime_manifest'],manifest['runtime_manifest_sha256'],Path(manifest['site']).parent.parent)
        if runtime_before!=runtime_after:raise ValueError('patchcore_probe_runtime_prepost_changed')
        result['runtime_prepost']={'before':runtime_before,'after':runtime_after}
        write(output,result)
    finally:
        if features is not None:features.close()


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request',type=Path,required=True);parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    try:run(args.request.resolve(),args.manifest.resolve(),args.output.resolve())
    except BaseException as error:
        # Finite type/category/relative source frames only; no tensor/locals/env.
        category='other'
        lowered=str(error).lower()
        if 'out of memory' in lowered:category='out_of_memory'
        elif 'deterministic' in lowered:category='deterministic_operation_unavailable'
        elif 'finite' in lowered:category='nonfinite'
        elif 'changed' in lowered:category='binding_or_shape_changed'
        frames=[];trace=error.__traceback__
        while trace is not None:
            code=trace.tb_frame.f_code;path=Path(code.co_filename)
            if path.name in ('patchcore-local-tiled-probe.py','patchcore_tiled_worker.py','patchcore_tiled.py','patchcore_worker.py','patchcore.py'):
                frames.append({'file':path.name,'function':code.co_name[:80],'line':trace.tb_lineno})
            elif 'site-packages' in path.parts:
                relative=path.parts[path.parts.index('site-packages')+1:]
                if relative and relative[0] in ('torch','torchvision','PIL','numpy','scipy'):
                    frames.append({'file':'/'.join(relative)[:160],'function':code.co_name[:80],'line':trace.tb_lineno})
            trace=trace.tb_next
        known=str(error) if re.fullmatch(r'patchcore_(?:probe_)?[a-z_]{1,120}',str(error)) else None
        write(Path.cwd()/'failure.json',{'state':'feature_smoke_failed','error_type':type(error).__name__,
            'category':category,'phase':_PHASE,'error_code':known,'runtime_relative_path':_RUNTIME_PATH,
            'frames':frames[-16:],'detection_evaluated':False,'performance_qualified':False})
        raise SystemExit(1)


if __name__=='__main__':main()
