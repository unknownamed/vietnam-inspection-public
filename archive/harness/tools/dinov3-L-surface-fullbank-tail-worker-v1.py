"""Complete only missing DEV tile maps from one closed full-bank v3 attempt.

Prior failure, forwards and costs remain separate. No REF/CAL inference or bank
creation occurs. The parent must prove the prior Job's cleanup before starting.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import random
import sys
import time

PROJECT = Path(__file__).resolve().parents[1]
COUNTS = {'REF': 32, 'CAL': 64, 'DEV': 32}
TILES = {'REF': 288, 'CAL': 576, 'DEV': 288}
BANK_ROWS, BANK_BYTES, CHUNK = 1179648, 4831838208, 8192


def require(ok, code):
    if not ok: raise ValueError(code)


def identity(stat):
    return [stat.st_dev, stat.st_ino, stat.st_nlink, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns]


def pinned_json(spec):
    path = Path(spec['path']).resolve(strict=True)
    before = identity(path.stat())
    require(path.is_file() and not path.is_symlink() and 0 < before[3] <= 8*1024**2, 'bounded_closed_metadata_required')
    raw = path.read_bytes()
    require(before == identity(path.stat()) and len(raw) == spec['bytes']
            and hashlib.sha256(raw).hexdigest() == spec['sha256'], 'closed_metadata_pin_changed')
    return json.loads(raw)


def import_pinned(spec, name):
    path = Path(spec['path']).resolve(strict=True)
    require(hashlib.sha256(path.read_bytes()).hexdigest() == spec['sha256'], 'utility_source_pin_changed')
    loader = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    return module


def load_reuse(plan, inputs_spec, cohort_sha, *, verify_maps):
    """Pure metadata qualification; verify_maps opens only closed JSON maps."""
    require(plan['plan_id'] == 'surface-fullbank-tail-v1' and plan['new_optimizer_updates'] == 0
            and plan['maximum_worker_wall_seconds'] is None, 'fixed_tail_completion_plan_required')
    report = pinned_json(plan['reuse_v3_report'])
    prior = pinned_json(plan['reuse_v3_result'])
    require(report['execution_attempted'] is True and report['cleanup_verified'] is True
            and report['gpu_cleanup_verified'] is True and report['remaining_processes'] == 0
            and report['source_pins_after_unchanged'] is True and report['exit_code'] == 1
            and report['state'] in ('worker_failed_retained', 'failed_retained')
            and report['result.json'] == plan['reuse_v3_result']
            and prior['state'] == 'controlled_stop' and prior['error_type'] == 'ControlledStop'
            and prior['performance_qualified'] is False and prior['bank_mapping_closed'] is True
            and not prior.get('bank_cleanup_errors'), 'prior_v3_terminal_controlled_stop_and_cleanup_required')
    require(Path(report['worker']['path']).resolve() == PROJECT/'tools/dinov3-L-surface-normal-bank-worker-v3.py',
            'fixed_prior_v3_worker_required')
    profile = import_pinned(report['worker'], 'closed_v3_surface_profile')
    previous_plan = pinned_json(report['plan'])
    profile.validate_plan(previous_plan)
    document = pinned_json(inputs_spec)
    rows = profile.validate_inputs(document, cohort_sha)
    require(report['inputs'] == inputs_spec and report['cohort']['sha256'] == cohort_sha
            and prior['inputs_sha256'] == inputs_spec['sha256'] and prior['cohort_sha256'] == cohort_sha
            and report['prior_failed_attempt'] == prior['prior_failed_attempt'] == plan['prior_failed_attempt'],
            'same_v3_inputs_cohort_and_failure_lineage_required')
    oldcwd = Path(report['cwd']).resolve(strict=True)
    require(oldcwd.is_relative_to(PROJECT/'runtime/dinov3-L-surface-normal-reference-v3')
            and Path(plan['reuse_v3_result']['path']).resolve().parent == oldcwd, 'owned_prior_v3_output_required')
    bank = prior['bank']
    require(plan['reuse_bank'] == bank and bank['shape'] == [BANK_ROWS, 1024] and bank['bytes'] == BANK_BYTES
            and bank['format'] == 'raw_FP32_little_endian_row_major' and bank['dtype'] == 'float32'
            and bank['byte_order'] == 'little' and bank['query_chunk_rows'] == CHUNK
            and bank['whole_bank_uploaded_to_GPU'] is False
            and Path(bank['path']).resolve().parent == oldcwd
            and identity(Path(bank['path']).stat()) == bank['path_identity'], 'complete_unchanged_v3_raw_bank_required')
    storage = prior['raw_bank_storage']
    require(storage['complete'] is True and storage['payload_closed_verified'] is True
            and storage['bytes_written'] == BANK_BYTES and storage['reference_rows'] == BANK_ROWS
            and storage['completed_reference_photos'] == 32 and storage['sha256'] == bank['sha256'],
            'qualified_closed_full_REF_bank_required')
    grouped = {role: [row for row in rows if row['role'] == role] for role in COUNTS}

    def same_image(item, row):
        require(all(item[key] == row[key] for key in ('role', 'sample_id', 'image_sha256', 'decoded_pixel_sha256')),
                'prior_photo_identity_changed')

    references = prior['reference_images']
    require(len(references) == 32 and prior['role_photos_completed']['REF'] == 32
            and prior['role_photos_completed']['CAL'] == 64, 'all_prior_REF_and_CAL_photos_required')
    for item, row in zip(references, grouped['REF']):
        same_image(item, row)
        require([tile['tile_index'] for tile in item['tiles']] == list(range(9))
                and all(tile['crop_xyxy'] == list(profile.CROPS[index]) for index, tile in enumerate(item['tiles'])),
                'complete_ordered_prior_reference_tiles_required')
    maps, map_pins = {}, []

    def add_tiles(item, row, tiles):
        same_image(item, row)
        require([tile['tile_index'] for tile in tiles] == list(range(len(tiles))) and len(tiles) <= 9,
                'ordered_prior_tile_prefix_required')
        for tile in tiles:
            index, spec = tile['tile_index'], tile['patch_map']
            require(tile['crop_xyxy'] == list(profile.CROPS[index]) and Path(spec['path']).resolve().parent == oldcwd,
                    'owned_prior_native_tile_map_required')
            key = (row['sample_id'], index)
            require(key not in maps, 'duplicate_prior_tile_map')
            if verify_maps:
                raw = pinned_json(spec)
                same_image(raw, row)
                require(all(raw[field] == tile[field] for field in
                        ('tile_index', 'crop_xyxy', 'tile_decoded_RGB_sha256', 'normalized_features_sha256', 'image_score'))
                        and raw['patch_map_shape'] == [64, 64] and len(raw['patch_map']) == 64
                        and all(len(line) == 64 for line in raw['patch_map']), 'prior_tile_map_binding_changed')
                values = [value for line in raw['patch_map'] for value in line]
                require(all(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 2 for value in values)
                        and max(values) == tile['image_score'], 'prior_raw_map_score_changed')
            maps[key] = tile
            map_pins.append(spec)

    scored = prior['scored_images']
    cal = [item for item in scored if item['role'] == 'CAL']
    dev = [item for item in scored if item['role'] == 'DEV']
    require(len(scored) == len(cal)+len(dev) and len(cal) == 64 and len(dev) < 32
            and prior['role_photos_completed']['DEV'] == len(dev), 'complete_CAL_and_partial_DEV_required')
    for role, complete in (('CAL', cal), ('DEV', dev)):
        for item, row in zip(complete, grouped[role]):
            require(len(item['tile_maps']) == 9, 'completed_photo_requires_nine_maps')
            add_tiles(item, row, item['tile_maps'])
            require(item['image_score'] == max(tile['image_score'] for tile in item['tile_maps']), 'prior_photo_max_changed')
    cut = max(item['image_score'] for item in cal)
    require(cut == prior['cutoff'] and prior['cutoff_rule'] == 'CAL64_photo9tile_maximum_strict_greater_ties_normal',
            'fixed_complete_prior_CAL_cut_required')
    require(all(item['is_defect'] is None for item in cal)
            and all(item['is_defect'] is (item['image_score'] > cut) for item in dev), 'prior_fixed_image_gate_changed')
    active = prior['active_photo']
    if active is not None:
        row = grouped['DEV'][len(dev)]
        require(active['tiles_completed'] == len(active['tiles']), 'active_prior_tile_count_changed')
        add_tiles(active, row, active['tiles'])
    covered_dev = sum(role_row['role'] == 'DEV' for role_row in grouped['DEV'] for index in range(9)
                      if (role_row['sample_id'], index) in maps)
    missing = 288-covered_dev
    require(0 < missing <= 288 and plan['maximum_tail_model_forwards'] == missing,
            'predeclared_exact_missing_DEV_forward_budget_required')
    require(prior['role_model_forwards_completed']['REF'] == prior['role_features_completed']['REF'] == 288
            and prior['role_model_forwards_completed']['CAL'] == prior['role_features_completed']['CAL'] == 576
            and covered_dev <= prior['role_model_forwards_completed']['DEV'] <= 288,
            'prior_forward_cost_and_saved_map_coverage_inconsistent')
    return {'profile': profile, 'report': report, 'prior': prior, 'rows': rows, 'DEV': grouped['DEV'],
            'CAL': cal, 'maps': maps, 'map_pins': map_pins, 'cutoff': cut, 'missing': missing, 'oldcwd': oldcwd}


class ControlledStop(Exception): pass


def run(request_path):
    began = time.monotonic()
    request = json.loads(Path(request_path).read_text('utf-8'))
    require(set(request) == {'schema_version','run_id','worker_sha256','basis','plan','inputs','cohort_sha256',
            'source_pins','site_packages','output_dir','owner','assets','wall_seconds','prior_failed_attempt'}
            and request['schema_version'] == 1 and request['wall_seconds'] is None, 'fixed_tail_request_required')
    out = Path(request['output_dir']).resolve(strict=True)
    require(out == Path.cwd().resolve() and out.is_relative_to(PROJECT/'runtime/dinov3-L-surface-fullbank-tail-v1')
            and sys.dont_write_bytecode and sys.flags.no_site and sys.flags.isolated
            and os.environ.get('CUDA_VISIBLE_DEVICES') == '0', 'owned_tail_GPU_CWD_required')
    basis = import_pinned(request['basis'], 'tail_owner_basis')
    require(Path(request['basis']['path']).resolve() == PROJECT/'tools/rtdetr-r18-focus-phase7-worker-v1.py'
            and not (out/'result.json').exists(), 'fixed_owner_basis_fresh_output_required')
    base = {'schema_version':1,'run_id':request['run_id'],'state':'failed','worker_sha256':request['worker_sha256'],
        'plan_sha256':request['plan']['sha256'],'inputs_sha256':request['inputs']['sha256'],
        'cohort_sha256':request['cohort_sha256'],'prior_failed_attempt':request['prior_failed_attempt'],
        'new_optimizer_updates':0,'tail_only':True,'prior_v3_state_rewritten':False,'confidence':None,
        'role_photo_attempts':dict.fromkeys(COUNTS,0),'role_photos_completed':dict.fromkeys(COUNTS,0),
        'role_tile_attempts':dict.fromkeys(COUNTS,0),'role_model_forwards_completed':dict.fromkeys(COUNTS,0),
        'role_features_completed':dict.fromkeys(COUNTS,0),'scored_images':[],'reference_images':[],
        'active_photo':None,'source_pre_post_verified':False,'performance_qualified':False,'bank_mapping_closed':False}
    handles=[]; torch=model=bank=bank_reader=photo=None
    try:
        sys.path.insert(0,str(PROJECT)); base['owner']=basis.owner_check(request['owner'])
        plan=pinned_json(request['plan']); reuse=load_reuse(plan,request['inputs'],request['cohort_sha256'],verify_maps=True)
        profile,prior=reuse['profile'],reuse['prior']
        require(request['prior_failed_attempt']==plan['prior_failed_attempt'], 'original_v2_failure_lineage_required')
        base['prior_v3']={'report':plan['reuse_v3_report'],'result':plan['reuse_v3_result'],'state':prior['state'],
            'elapsed_seconds':prior['elapsed_seconds'],'role_photo_attempts':prior['role_photo_attempts'],
            'role_tile_attempts':prior['role_tile_attempts'],'role_model_forwards_completed':prior['role_model_forwards_completed'],
            'role_features_completed':prior['role_features_completed']}
        site=Path(request['site_packages']).resolve(strict=True)
        require(site==profile.SITE.resolve(strict=True),'same_existing_CUDA_HF_site_required')
        pins={str(Path(path).resolve(strict=True)):sha for path,sha in request['source_pins'].items()}
        pins.update({str(Path(__file__).resolve()):request['worker_sha256'],str(Path(request['plan']['path']).resolve()):request['plan']['sha256'],
            str(Path(request['inputs']['path']).resolve()):request['inputs']['sha256'],
            str(Path(plan['reuse_v3_report']['path']).resolve()):plan['reuse_v3_report']['sha256'],
            str(Path(plan['reuse_v3_result']['path']).resolve()):plan['reuse_v3_result']['sha256'],
            str(Path(reuse['report']['worker']['path']).resolve()):reuse['report']['worker']['sha256']})
        def sources():
            require(all(basis.digest(path)==sha for path,sha in pins.items()),'tail_source_or_closed_reuse_pin_changed')
        sources(); watched={path:identity(Path(path).stat()) for path in pins}
        reused_map_identities={spec['path']:identity(Path(spec['path']).stat()) for spec in reuse['map_pins']}
        asset_root=Path(request['assets']['root']).resolve(strict=True)
        require(asset_root==profile.ASSET_ROOT.resolve(strict=True) and len(request['assets']['files'])==3,'same_official_L_assets_required')
        require({Path(spec['path']).name for spec in request['assets']['files']}==set(profile.ASSETS),'exact_official_asset_membership_required')
        for spec in request['assets']['files']:
            path=Path(spec['path']); h=path.open('rb'); fd=identity(os.fstat(h.fileno())); handles.append((path,h,spec['identity'],fd))
            require(path.resolve().parent==asset_root and not path.is_symlink()
                and (spec['sha256'],spec['bytes'])==profile.ASSETS[path.name]
                and fd[:5]==spec['identity'][:5] and identity(path.stat())==spec['identity'],'official_asset_identity_changed')
        bank_spec=plan['reuse_bank']; bank_path=Path(bank_spec['path']); bank_reader=bank_path.open('rb')
        bank_fd=identity(os.fstat(bank_reader.fileno())); bank_path_id=identity(bank_path.stat())
        require(bank_path_id==bank_spec['path_identity'] and bank_fd[:5]==bank_path_id[:5],'reused_raw_bank_identity_changed')
        def control():
            require(all(identity(Path(path).stat())==value for path,value in watched.items()),'active_tail_or_reused_input_changed')
            require(all(identity(os.fstat(h.fileno()))==fd and identity(path.stat())==expected for path,h,expected,fd in handles)
                and identity(os.fstat(bank_reader.fileno()))==bank_fd and identity(bank_path.stat())==bank_path_id,'active_asset_or_bank_changed')
            if (out/'STOP').exists(): raise ControlledStop('tail_external_STOP')
        from mnc_harness.adapters.rtdetr_worker import install_readonly_guard
        install_readonly_guard(asset_root); install_readonly_guard(reuse['oldcwd'])
        sys.path[:]=[path for path in sys.path if Path(path).resolve()!=PROJECT]; sys.path.insert(0,str(site))
        os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',HF_HOME=str(out/'cache/hf'),TORCH_HOME=str(out/'cache/torch'))
        import numpy as np
        import torch
        import transformers
        import safetensors
        import PIL
        from PIL import Image
        from transformers import AutoModel
        from transformers.models.dinov3_vit import configuration_dinov3_vit,modeling_dinov3_vit
        def origins():
            result={}
            for name,module,version in [('torch',torch,'2.9.1+cu128'),('transformers',transformers,'4.56.0'),('safetensors',safetensors,'0.8.0'),('numpy',np,'2.2.6'),('PIL',PIL,'12.3.0')]:
                path=Path(module.__file__).resolve(); require(path.is_relative_to(site) and module.__version__==version,'fixed_CUDA_dependency_origin_changed')
                result[name]={'path':str(path),'version':version}
            for module in (configuration_dinov3_vit,modeling_dinov3_vit):
                require(str(Path(module.__file__).resolve()) in pins,'fixed_DINO_source_pins_required')
            for name,module in tuple(sys.modules.items()):
                if name=='mnc_harness' or name.startswith('mnc_harness.'):
                    path=Path(module.__file__).resolve(); require(path.is_relative_to(PROJECT/'mnc_harness') and str(path) in pins,'loaded_mnc_source_pin_missing')
                    result[name]={'path':str(path),'sha256':pins[str(path)]}
            return result
        base['dependency_origins']=origins(); require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(),'BF16_CUDA_required')
        torch.set_num_threads(4); torch.set_num_interop_threads(1); torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False; torch.backends.cudnn.benchmark=False
        random.seed(42); np.random.seed(42); torch.manual_seed(42); torch.cuda.manual_seed_all(42)
        control()
        model,loading=AutoModel.from_pretrained(str(asset_root),local_files_only=True,trust_remote_code=False,torch_dtype=torch.bfloat16,output_loading_info=True,attn_implementation='sdpa',use_safetensors=True)
        require(all(not loading.get(key) for key in ('missing_keys','unexpected_keys','mismatched_keys','error_msgs')),'strict_official_weight_loading_required')
        model.to('cuda').eval().requires_grad_(False)
        require(model.config._attn_implementation=='sdpa' and all(not p.requires_grad and p.dtype==torch.bfloat16 for p in model.parameters())
            and all(not module.training for module in model.modules()),'same_frozen_BF16_model_required')
        base.update(model_class=type(model).__name__,all_parameters_frozen=True,prior_detection_head_loaded=False)
        versions=[p._version for p in model.parameters()]
        preprocessor=json.loads((asset_root/'preprocessor_config.json').read_text('utf-8'))
        require(preprocessor['image_mean']==[.485,.456,.406] and preprocessor['image_std']==[.229,.224,.225]
            and preprocessor['rescale_factor']==1/255,'same_ImageNet_normalization_required')
        mean=torch.tensor(preprocessor['image_mean'],device='cuda').reshape(1,3,1,1); std=torch.tensor(preprocessor['image_std'],device='cuda').reshape(1,3,1,1)
        require(sys.byteorder=='little' and np.dtype(np.float32).str=='<f4','little_endian_FP32_required')
        bank=np.memmap(bank_reader,dtype='<f4',mode='r',shape=(BANK_ROWS,1024),order='C')
        maps=dict(reuse['maps']); cal=reuse['CAL']; dev=reuse['DEV']; cutoff=reuse['cutoff']
        base.update(bank=bank_spec,raw_bank_storage=prior['raw_bank_storage'],reference_selection=prior['reference_selection'],
            reference_images=prior['reference_images'],cutoff=cutoff,cutoff_rule=prior['cutoff_rule'],scored_images=list(cal),
            input_pixel_digest_kind=prior['input_pixel_digest_kind'],input_profile=prior['input_profile'],bank_recipe=prior['bank_recipe'],
            bank_reused=True,reused_reference_images_only=True,reused_reference_tiles=288,
            reused_role_tile_maps={'REF':0,'CAL':576,'DEV':288-reuse['missing']},
            repeated_due_to_prior_unmapped_forward_count=prior['role_model_forwards_completed']['DEV']-(288-reuse['missing']),
            maximum_tail_model_forwards=reuse['missing'],tail_map_sources=[str(reuse['oldcwd']),str(out)])
        def progress():
            basis.atomic_json(out/'progress.json',{key:value for key,value in base.items() if key not in ('scored_images','reference_images','dependency_origins','active_photo')}
                | {'elapsed_seconds':time.monotonic()-began})
        with torch.inference_mode():
            for ordinal,row in enumerate(dev):
                missing=[index for index in range(9) if (row['sample_id'],index) not in maps]
                evidence={key:row[key] for key in ('role','sample_id','image_sha256','decoded_pixel_sha256')}
                if missing:
                    control(); base['role_photo_attempts']['DEV']+=1
                    base['active_photo']=evidence | {'reused_tile_indices':[i for i in range(9) if i not in missing],'new_tiles':[]}
                    with Path(row['image_path']).open('rb') as h:
                        before=identity(os.fstat(h.fileno())); encoded=h.read(); require(before==identity(os.fstat(h.fileno())),'active_DEV_photo_changed')
                    require(hashlib.sha256(encoded).hexdigest()==row['image_sha256'],'same_DEV_encoded_photo_required')
                    with Image.open(io.BytesIO(encoded)) as image:
                        require(image.size==(2448,2048),'same_native_surface_dimensions_required'); photo=image.convert('RGB')
                    require(hashlib.sha256(b'RGB:2448x2048:'+photo.tobytes()).hexdigest()==row['decoded_pixel_sha256'],'same_DEV_RGB_pixels_required')
                    del encoded
                    for index in missing:
                        control(); crop=profile.CROPS[index]
                        with photo.crop(crop) as tile: pixels=tile.tobytes()
                        tile_sha=hashlib.sha256(pixels).hexdigest()
                        value=torch.frombuffer(bytearray(pixels),dtype=torch.uint8).reshape(1024,1024,3).permute(2,0,1).unsqueeze(0).to(device='cuda',dtype=torch.float32)
                        value=((value*(1/255)-mean)/std).to(dtype=torch.bfloat16); del pixels
                        base['role_tile_attempts']['DEV']+=1; require(base['role_tile_attempts']['DEV']<=reuse['missing'],'tail_forward_budget_exceeded'); progress()
                        output=model(pixel_values=value).last_hidden_state; torch.cuda.synchronize(); base['role_model_forwards_completed']['DEV']+=1
                        require(tuple(output.shape)==(1,4101,1024) and torch.isfinite(output).all().item(),'same_native_L_features_required')
                        features=output[0,5:,:].float(); require((features.norm(dim=-1)>0).all().item(),'nonzero_native_features_required')
                        features=torch.nn.functional.normalize(features,p=2,dim=-1,eps=1e-12); cpu=features.cpu().contiguous()
                        feature_sha=hashlib.sha256(cpu.numpy().tobytes()).hexdigest(); base['role_features_completed']['DEV']+=1
                        nearest=torch.full((4096,),-math.inf,device='cuda',dtype=torch.float32)
                        for start in range(0,len(bank),CHUNK):
                            control(); cpu_chunk=np.array(bank[start:start+CHUNK],dtype=np.float32,copy=True,order='C')
                            bank_chunk=torch.from_numpy(cpu_chunk).to(device='cuda',dtype=torch.float32); del cpu_chunk
                            similarity=features@bank_chunk.T; nearest=torch.maximum(nearest,similarity.max(dim=1).values); del similarity,bank_chunk
                        distances=(1-nearest).clamp_min(0); require(torch.isfinite(distances).all().item(),'finite_tail_distances_required')
                        score=float(distances.max().item()); tile_evidence={'tile_index':index,'crop_xyxy':list(crop),'tile_decoded_RGB_sha256':tile_sha,'normalized_features_sha256':feature_sha}
                        raw=evidence | tile_evidence | {'image_score':score,'patch_map_shape':[64,64],'patch_map':distances.reshape(64,64).cpu().tolist()}
                        path=out/f'tail-map-DEV{ordinal:02d}-tile{index:02d}.json'; basis.atomic_json(path,raw)
                        tile_evidence |= {'image_score':score,'patch_map':{'path':str(path),'sha256':basis.digest(path),'bytes':path.stat().st_size}}
                        maps[row['sample_id'],index]=tile_evidence; base['active_photo']['new_tiles'].append(tile_evidence)
                        del value,output,features,cpu,nearest,distances; progress()
                    photo.close(); photo=None; base['role_photos_completed']['DEV']+=1; base['active_photo']=None
                tiles=[maps[row['sample_id'],index] for index in range(9)]; score=max(tile['image_score'] for tile in tiles)
                base['scored_images'].append(evidence | {'image_score':score,'tile_maps':tiles,'is_defect':score>cutoff})
        require(base['role_tile_attempts']['DEV']==base['role_model_forwards_completed']['DEV']==base['role_features_completed']['DEV']==reuse['missing']
            and len(base['scored_images'])==96 and all(len(item['tile_maps'])==9 for item in base['scored_images']),'complete_composed_fixed_coverage_required')
        control(); sources(); base['dependency_origins_after']=origins()
        require(all(identity(Path(path).stat())==value for path,value in reused_map_identities.items()),'reused_map_changed_during_tail')
        require([p._version for p in model.parameters()]==versions and all(not p.requires_grad for p in model.parameters())
            and all(not module.training for module in model.modules()),'frozen_tail_model_changed')
        base.update(state='complete',source_pre_post_verified=True,performance_qualified=True,
            coverage_role_photos_completed=COUNTS,coverage_role_tiles=TILES,active_photo=None)
    except ControlledStop as error: base.update(state='controlled_stop',error_type=type(error).__name__,error=str(error))
    except Exception as error: base.update(state='failed',error_type=type(error).__name__,error=str(error)[:512])
    finally:
        model=None; cleanup_errors=[]
        if photo is not None:
            try: photo.close()
            except Exception as error: cleanup_errors.append(type(error).__name__)
        if bank is not None:
            try: bank._mmap.close(); bank=None
            except Exception as error: cleanup_errors.append(type(error).__name__)
        base['bank_mapping_closed']=bank is None
        if bank_reader is not None:
            try: bank_reader.close()
            except Exception as error: cleanup_errors.append(type(error).__name__)
        if torch is not None and torch.cuda.is_initialized():
            try:
                base['cuda_peak_allocated_bytes']=torch.cuda.max_memory_allocated(); base['cuda_peak_reserved_bytes']=torch.cuda.max_memory_reserved(); torch.cuda.empty_cache()
            except Exception as error: cleanup_errors.append(type(error).__name__)
        for _,h,_,_ in handles:
            try: h.close()
            except Exception as error: cleanup_errors.append(type(error).__name__)
        if cleanup_errors: base.update(state='failed',performance_qualified=False,bank_cleanup_errors=cleanup_errors)
        base['elapsed_seconds']=time.monotonic()-began
        if 'prior_v3' in base:
            base['v3_and_tail_worker_elapsed_seconds']=base['prior_v3']['elapsed_seconds']+base['elapsed_seconds']
            base['v3_and_tail_actual_model_forwards']=sum(base['prior_v3']['role_model_forwards_completed'].values())+sum(base['role_model_forwards_completed'].values())
        basis.atomic_json(out/'result.json',base)
    return 0 if base['state']=='complete' else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--request',required=True)
    raise SystemExit(run(parser.parse_args().request))
