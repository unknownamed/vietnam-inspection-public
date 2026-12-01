"""Fixed protected native1024 tile320 bank -> TRAIN thresholds -> label-free DEV worker.

The reviewed parent alone supplies the exact request/manifest. No generic CLI,
network, auto-download, probability output or DEV labels. -I -S -B required.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

PHASE='startup'
SUPPORT_SHA='ddae0230c2d309928b6f09e0c48b4cb9a6fc59fe19b2ade3f3a345edd8aeaeab'


def sha(path):
    result=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024**2),b''):result.update(block)
    return result.hexdigest()


def write(path,value):
    path=Path(path);temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False),encoding='utf-8')
    temporary.replace(path)


def allocator_evidence(torch):
    """Read own initialized allocator only. Never reset the total-run peak."""
    if not torch.cuda.is_initialized():return None
    return {'allocated_bytes':int(torch.cuda.memory_allocated(0)),
        'reserved_bytes':int(torch.cuda.memory_reserved(0)),
        'peak_allocated_bytes':int(torch.cuda.max_memory_allocated(0)),
        'peak_reserved_bytes':int(torch.cuda.max_memory_reserved(0))}


def run(request_path,manifest_path,output):
    global PHASE
    cwd=Path.cwd().resolve()
    if (not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode
            or request_path!=cwd/'request.json' or manifest_path!=cwd/'manifest.json' or output!=cwd/'result.json'):
        raise ValueError('patchcore_pipeline_private_no_site_startup_required')
    manifest=json.loads(manifest_path.read_bytes());request=json.loads(request_path.read_bytes())
    if (sha(request_path)!=manifest['request_sha256'] or sha(sys.executable)!=manifest['python_sha256']
            or os.environ.get('CUDA_VISIBLE_DEVICES')!=manifest['gpu_uuid']
            or os.environ.get('CUBLAS_WORKSPACE_CONFIG')!=':4096:8'):
        raise ValueError('patchcore_pipeline_input_or_gpu_binding_changed')
    def sources():
        for relative,expected in manifest['source_pins'].items():
            path=cwd/relative
            if not path.resolve().is_relative_to(cwd) or sha(path)!=expected:
                raise ValueError('patchcore_pipeline_source_changed')
    sources();support_path=cwd/'patchcore-local-feature-probe.py';support_raw=support_path.read_bytes()
    if hashlib.sha256(support_raw).hexdigest()!=SUPPORT_SHA:raise ValueError('patchcore_pipeline_reviewed_runtime_verifier_required')
    support={'__name__':'reviewed_runtime_support','__file__':str(support_path)}
    exec(compile(support_raw,str(support_path),'exec'),support)
    PHASE='runtime_preverification'
    runtime_before=support['verify_runtime'](manifest['runtime_manifest'],manifest['runtime_manifest_sha256'],Path(manifest['site']).parent.parent)
    sys.pycache_prefix=str(cwd/'cache'/'python-bytecode')
    site=Path(manifest['site']).resolve();sys.path[:0]=[str(cwd/'code'),str(site)]
    from mnc_harness.patchcore import SCORE_KIND
    from mnc_harness.patchcore_tiled import PatchcoreRecipe
    from mnc_harness.patchcore_tiled import (validate_request_set,fit_threshold,MatrixBank,image_raw,sampling_line,
        memory_plan,DISK_RESERVE,QUERY_ROWS,SUPPORT_ROWS,MEMORY_PROFILE)
    from mnc_harness.adapters.patchcore_worker import fit_bank
    from mnc_harness.adapters.patchcore_tiled_worker import TiledFeatures
    validate_request_set(request)
    recipe=PatchcoreRecipe(tile_size=request['threshold_rule']['tile_size'])
    PHASE='package_import'
    import torch
    import torchvision
    if (torch.__version__!='2.9.1+cu128' or torchvision.__version__!='0.24.1+cu128'
            or not Path(torch.__file__).resolve().is_relative_to(site) or not Path(torchvision.__file__).resolve().is_relative_to(site)):
        raise ValueError('patchcore_pipeline_runtime_changed')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    torch.backends.cudnn.benchmark=False;torch.backends.cudnn.deterministic=True
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    torch.cuda.set_per_process_memory_fraction(.30,0)
    if (torch.cuda.device_count()!=1 or str(torch.cuda.get_device_properties(0).uuid).lower().removeprefix('gpu-')
            !=manifest['gpu_uuid'].lower().removeprefix('gpu-')):
        raise ValueError('patchcore_pipeline_actual_gpu_changed')
    torch.cuda.reset_peak_memory_stats(0)
    started=time.monotonic();last_monitor=0.;features=None
    def monitor():
        nonlocal last_monitor
        now=time.monotonic()
        if now-last_monitor<.25:return
        last_monitor=now
        if (cwd/'cancel.request').exists():raise ValueError('patchcore_pipeline_cancelled')
        import shutil
        if shutil.disk_usage(cwd).free<DISK_RESERVE:raise ValueError('patchcore_pipeline_disk_reserve_low')
        if torch.cuda.mem_get_info(0)[0]<4096*1024**2:raise ValueError('patchcore_pipeline_gpu_reserve_low')
    def progress(phase,completed,total):
        global PHASE
        PHASE=phase
        write(cwd/'progress.json',{'schema_version':1,'phase':phase,'completed':completed,'total':total,
            'elapsed_compute_seconds':time.monotonic()-started,'request_sha256':manifest['request_sha256']})
    try:
        PHASE='backbone_load';monitor()
        features=TiledFeatures(torch,torchvision,manifest['weights'],'cuda:0',recipe=recipe)
        completed=0;bank_monitor_calls=0;last_bank_progress=0.
        plan_path=cwd/'sampling-plan.jsonl'
        with plan_path.open('xb') as plan_stream:
            def fit_features(row):
                nonlocal completed
                monitor();plan_stream.write(sampling_line(row,recipe))
                value=features(row);completed+=1;progress('fit_all_native_tiles_sample1600',completed,499);return value
            def fit_monitor():
                nonlocal bank_monitor_calls,last_bank_progress
                monitor()
                if completed==499:
                    bank_monitor_calls+=1
                    if time.monotonic()-last_bank_progress>=10:
                        last_bank_progress=time.monotonic();progress('coreset_and_bank_write',bank_monitor_calls,15978)
            PHASE='fit_bank'
            bank_dir=cwd/'bank'
            bank=fit_bank(fit_features,request['fit'],bank_dir,recipe=recipe,
                expected_membership_sha256=request['normal_membership_sha256'],
                torch=torch,device='cuda:0',monitor=fit_monitor)
        bank['sampling_plan_sha256']=sha(plan_path)
        bank['sampling_plan_path']=str(plan_path)
        bank['precoreset_sampling']='fixed1600_per_original_normal_photo_all_native_tiles_v1'
        write(bank_dir/'bank-manifest.json',bank)
        progress('bank_completed',7984,7984);torch.cuda.synchronize()
        phase_memory={'after_bank_before_cache_release':allocator_evidence(torch)}
        torch.cuda.empty_cache()
        phase_memory['after_bank_cache_release']=allocator_evidence(torch)
        write(cwd/'memory-phases.json',{'schema_version':1,'memory_profile':MEMORY_PROFILE,'phases':phase_memory})
        PHASE='matrix_bank_load'
        matrix_bank=MatrixBank(bank_dir/'bank.f32',bank['selected_indices'],torch=torch,device='cuda:0',
                               expected_sha256=bank['bank_sha256'],monitor=monitor)
        PHASE='train_support_exclusion_thresholds'
        threshold=fit_threshold(features,matrix_bank,request['fit'],bank_dir,torch=torch,monitor=monitor,progress=progress)
        write(bank_dir/'threshold-evidence.json',threshold)
        batch_dir=cwd/'dev';batch_dir.mkdir();batches=[];seen=0
        with torch.inference_mode():
            for index,batch in enumerate(request['dev']):
                raw_samples={}
                for row in batch['samples']:
                    monitor();raw_samples[row['sample_id']]=image_raw(features,row,matrix_bank,torch=torch,monitor=monitor)
                    seen+=1;progress('dev_raw_all_native_tiles',seen,175)
                result={'schema_version':1,'recipe_sha256':recipe.fingerprint,'bank_sha256':bank['bank_sha256'],
                    'source_labels_supplied_to_model':False,'score_kind':SCORE_KIND,'normalization':'none','samples':raw_samples}
                path=batch_dir/f'batch-{index:02d}.json';write(path,result)
                # One explicit codec for ALL request/master/batch bindings.
                batch_bytes=json.dumps(batch,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
                batches.append({'path':str(path),'sha256':sha(path),'request_sha256':hashlib.sha256(batch_bytes).hexdigest()})
        if seen!=175:raise ValueError('patchcore_pipeline_incomplete_dev')
        torch.cuda.synchronize()
        result={'schema_version':1,'state':'native_tiled_raw_development_completed','request_sha256':manifest['request_sha256'],
            'recipe_sha256':recipe.fingerprint,'gpu_uuid':manifest['gpu_uuid'],'fit_count':499,'dev_count':175,
            'bank_manifest':{'path':str(bank_dir/'bank-manifest.json'),'sha256':sha(bank_dir/'bank-manifest.json')},
            'threshold_evidence':{'path':str(bank_dir/'threshold-evidence.json'),'sha256':sha(bank_dir/'threshold-evidence.json')},
            'sampling_plan':{'path':str(plan_path),'sha256':sha(plan_path)},
            'batches':batches,'precision':'FP32_no_autocast_no_TF32','allocator_fraction':.30,
            'memory_profile':MEMORY_PROFILE,'distance_block_shape':[QUERY_ROWS,SUPPORT_ROWS],'phase_memory':phase_memory,
            'distance_diagnostics':dict(matrix_bank.diagnostic),'memory_plan':memory_plan(),
            'peak_allocated_bytes':int(torch.cuda.max_memory_allocated(0)),'peak_reserved_bytes':int(torch.cuda.max_memory_reserved(0)),
            'elapsed_compute_seconds':time.monotonic()-started,'source_labels_supplied_to_model':False,
            'calibration_qualified':False,'factory_qualified':False,'confidence':None}
        del matrix_bank
        features.close();features=None
        # close() releases hooks/maps but not the backbone; release the object
        # before posthash. CUDA context itself ends at private Job exit.
        torch.cuda.empty_cache();sources();PHASE='runtime_postverification'
        runtime_after=support['verify_runtime'](manifest['runtime_manifest'],manifest['runtime_manifest_sha256'],Path(manifest['site']).parent.parent)
        if runtime_before!=runtime_after:raise ValueError('patchcore_pipeline_runtime_prepost_changed')
        result['runtime_prepost']={'before':runtime_before,'after':runtime_after}
        write(output,result);progress('completed',175,175)
    finally:
        if features is not None:features.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request',type=Path,required=True);parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    try:run(args.request.resolve(),args.manifest.resolve(),args.output.resolve())
    except BaseException as error:
        frames=[];trace=error.__traceback__
        while trace is not None:
            path=Path(trace.tb_frame.f_code.co_filename)
            if path.name in ('patchcore-local-tiled-worker.py','patchcore_tiled_worker.py','patchcore_worker.py','patchcore.py','patchcore_tiled.py'):
                frames.append({'file':path.name,'function':trace.tb_frame.f_code.co_name[:80],'line':trace.tb_lineno})
            elif 'site-packages' in path.parts:
                relative=path.parts[path.parts.index('site-packages')+1:]
                if relative and relative[0] in ('torch','torchvision','PIL','numpy','scipy'):
                    frames.append({'file':'/'.join(relative)[:160],'function':trace.tb_frame.f_code.co_name[:80],'line':trace.tb_lineno})
            trace=trace.tb_next
        known=str(error) if re.fullmatch('patchcore_[a-z_]{1,140}',str(error)) else None
        category='out_of_memory' if 'out of memory' in str(error).lower() else 'nonfinite' if 'finite' in str(error).lower() else 'other'
        failure={'state':'native_tiled_failed','phase':PHASE,'error_type':type(error).__name__,
            'error_code':known,'category':category,'frames':frames[-16:],'confidence':None,'factory_qualified':False}
        write(Path.cwd()/'failure.json',failure)  # Core failure survives optional diagnostics failure.
        torch=sys.modules.get('torch')
        if torch is not None:
            try:failure['own_allocator_at_failure']=allocator_evidence(torch)
            except BaseException as extra:failure['allocator_evidence_error_type']=type(extra).__name__
        write(Path.cwd()/'failure.json',failure)
        raise SystemExit(1)


if __name__=='__main__':main()
