"""One bounded, streamed full-bank native2448x2048 nine-crop surface DINOv3-L normal-reference experiment in an owned GPU Job.

This is an exact cosine patch-bank package, not a PatchCore reproduction or a
continuation of the prior detection head. The parent owns admission and cleanup.
Only label-free REF/CAL/DEV role records enter this process.
"""
from __future__ import annotations

import argparse
from collections import Counter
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
SITE = PROJECT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages'
ASSET_ROOT = PROJECT/'runtime/dinov3-assets-v1/L-ea8dc2863c51be0a264bab82070e3e8836b02d51'
ASSETS = {
    'config.json': ('135ecd23e34a70b6fbed8b083fdecb319b7e3a54e3d849258bbe4ddcf1783bb5', 745),
    'preprocessor_config.json': ('960c41d1f3a7778b936365769a2d90550b318a6c0a53a0296957adacfe5e0dd7', 585),
    'model.safetensors': ('dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179', 1212559808),
}
COUNTS = {'REF': 32, 'CAL': 64, 'DEV': 32}
WALL_SECONDS, SEED, BANK_CHUNK = 1200, 42, 8192
TILE_COUNTS = {role: count*9 for role, count in COUNTS.items()}
CROPS = tuple((x, y, x+1024, y+1024) for y in (0, 820, 1024) for x in (0, 820, 1424))
PIXEL_DIGEST_KIND = 'RGB_colon2448x2048_colon_prefixed_SHA256'
SELECTION_INDICES = list(range(36864))
BANK_ROWS, BANK_BYTES, WRITE_CHUNK = 1179648, 4831838208, 32*1024**2


def require(ok, code):
    if not ok:
        raise ValueError(code)


def identity(stat):
    return [stat.st_dev, stat.st_ino, stat.st_nlink, stat.st_size,
            stat.st_mtime_ns, stat.st_ctime_ns]


def read_json(path):
    return json.loads(Path(path).read_text('utf-8'))


def validate_plan(plan):
    dino, data, calibration = plan['DINO_L'], plan['data'], plan['calibration']
    require(plan['schema_version'] == 1 and plan['plan_id'] == 'surface-normal-reference-fullbank-v3'
            and plan['new_optimizer_updates'] == 0 and plan['candidate_families_added'] == []
            and plan['not_a_resume_or_replacement_of_prior_DINO_L483_detection_head'] is True
            and (data['reference_normal_images'], data['calibration_normal_images'],
                 data['evaluation_images']) == (32, 64, 32)
            and data['image_dimensions'] == [2448, 2048]
            and data['pixel_digest_kind'] == PIXEL_DIGEST_KIND
            and data['REF_CAL_exclude_exact_decoded_RGB_groups_in_DEV_and_each_other'] is True
            and dino['weights_sha256'] == ASSETS['model.safetensors'][0]
            and dino['weights_bytes'] == ASSETS['model.safetensors'][1]
            and dino['official_model_id'] == 'facebook/dinov3-vitl16-pretrain-lvd1689m'
            and dino['revision'] == 'ea8dc2863c51be0a264bab82070e3e8836b02d51'
            and dino['model_mode'] == 'eval_all_parameters_frozen_no_detection_head'
            and dino['precision'] == 'BF16_backbone_FP32_L2_normalized_patch_features_and_similarity'
            and dino['input'] == 'native2448x2048_RGB_9_native1024_crops_rescale1over255_ImageNet_mean_std_no_resize_or_augmentation'
            and dino['features'] == 'last_hidden_state_final4096patch_tokens_per_native1024_tile_excluding_CLS_and4register_tokens'
            and dino['reference_bank'] == '32photos_x36864_all9x4096_native_patch_vectors_dimension1024_FP32'
            and dino['maximum_model_forwards'] == 1152
            and dino['maximum_worker_wall_seconds'] == WALL_SECONDS
            and dino['query_chunk_bank_tokens'] == BANK_CHUNK
            and dino['coreset_dimension_reduction_reweighting_or_head_training'] is False
            and dino['image_score'] == 'maximum_patch_distance'
            and dino['distance'] == 'exact_cosine_1NN_distance_1_minus_max_normalized_dot_product_clamped_min0'
            and calibration['normal_only'] is True and calibration['alpha'] == .02
            and calibration['rank'] == 'ceil((64+1)*(1-0.02))=64_one_based'
            and calibration['cutoff'] == 'maximum_of64_calibration_normal_image_scores'
            and calibration['positive_rule'] == 'image_score_strictly_greater_than_cutoff'
            and calibration['tie_rule'] == 'normal'
            and calibration['evaluation_labels_or_error_examples_used_to_fit_cutoff'] is False,
            'fixed_normal_reference_recipe_changed')
    geometry, selection = plan['geometry'], plan['reference_selection']
    require(geometry['native_size'] == [2448, 2048]
            and geometry['x_starts'] == [0, 820, 1424] and geometry['y_starts'] == [0, 820, 1024]
            and geometry['tile_size'] == 1024 and geometry['tiles_per_photo'] == 9
            and geometry['model_patch_grid'] == [64, 64] and geometry['native_pixels_per_patch'] == 16
            and geometry['tile_order'] == 'row_major_y_then_x'
            and geometry['resize_padding_augmentation'] is False
            and selection['full_tokens_per_reference_photo'] == 36864
            and selection['retained_tokens_per_reference_photo'] == 36864
            and selection['total_reference_vectors'] == 1179648
            and selection['feature_dimension'] == 1024 and selection['dtype'] == 'FP32'
            and selection['indices'] == 'list(range(36864))'
            and selection['selection_before_feature_values'] is True
            and selection['all_CAL_DEV4096tokens_per_tile_queried'] is True
            and selection['no_feature_based_coreset_PCA_projection_or_new_training'] is True
            and plan['comparison_and_stopping']['role_tile_counts'] == TILE_COUNTS
            and calibration['image_score'] == 'maximum_patch_distance_across_all9tiles',
            'fixed_surface_geometry_and_value_independent_selection_required')
    storage = plan['bank_storage']
    require(storage['format'] == 'raw_FP32_little_endian_row_major' and storage['dtype'] == 'float32'
            and storage['byte_order'] == 'little' and storage['shape'] == [BANK_ROWS, 1024]
            and storage['exact_payload_bytes'] == BANK_BYTES and storage['write_maximum_chunk_bytes'] == WRITE_CHUNK
            and storage['query_bank_chunk_rows'] == BANK_CHUNK and storage['read_only_numpy_memmap'] is True
            and storage['exclusive_file'] is True and storage['pickle_or_giant_torch_ZIP'] is False
            and storage['whole_bank_on_GPU'] is False
            and storage['row_order'] == 'REF_input_order_then_row_major_tile_then_patch',
            'fixed_raw_streaming_bank_recipe_required')


def validate_inputs(document, cohort_sha):
    require(set(document) == {'schema_version', 'cohort_sha256', 'samples'}
            and document['schema_version'] == 1 and document['cohort_sha256'] == cohort_sha,
            'label_free_role_manifest_required')
    rows = document['samples']
    fields = {'role', 'sample_id', 'image_path', 'image_sha256',
              'decoded_pixel_sha256', 'width', 'height'}
    require(type(rows) is list and len(rows) == 128
            and Counter(row['role'] for row in rows) == COUNTS
            and len({row['sample_id'] for row in rows}) == 128
            and len({row['decoded_pixel_sha256'] for row in rows}) == 128,
            'fixed_disjoint_REF32_CAL64_DEV32_required')
    for row in rows:
        require(set(row) == fields and (row['width'], row['height']) == (2448, 2048)
                and type(row['sample_id']) is str and bool(row['sample_id'])
                and all(type(row[key]) is str and len(row[key]) == 64
                        and all(c in '0123456789abcdef' for c in row[key])
                        for key in ('image_sha256', 'decoded_pixel_sha256')),
                'native2448x2048_label_free_record_required')
        require(Path(row['image_path']).is_absolute() and Path(row['image_path']).is_file(),
                'existing_absolute_image_required')
    return [row for role in COUNTS for row in rows if row['role'] == role]


class ControlledStop(Exception):
    pass


def run(request_path):
    began = time.monotonic()
    request = read_json(request_path)
    require(set(request) == {'schema_version', 'run_id', 'worker_sha256', 'basis', 'plan',
                             'inputs', 'cohort_sha256', 'source_pins', 'site_packages',
                             'output_dir', 'owner', 'assets', 'wall_seconds', 'prior_failed_attempt'}
            and request['schema_version'] == 1 and request['wall_seconds'] == WALL_SECONDS
            and type(request['prior_failed_attempt']) is dict
            and set(request['prior_failed_attempt']) == {'path', 'sha256', 'bytes'},
            'fixed_GPU_bank_request_required')
    out = Path(request['output_dir']).resolve(strict=True)
    require(out == Path.cwd().resolve() and out.is_relative_to(PROJECT/'runtime')
            and sys.dont_write_bytecode and sys.flags.no_site and sys.flags.isolated
            and os.environ.get('CUDA_VISIBLE_DEVICES') == '0', 'owned_isolated_GPU_CWD_required')
    # No ML package is imported by this utility module or by the owner check.
    basis_path = Path(request['basis']['path']).resolve(strict=True)
    require(basis_path == PROJECT/'tools/rtdetr-r18-focus-phase7-worker-v1.py', 'fixed_owner_basis_required')
    require(hashlib.sha256(basis_path.read_bytes()).hexdigest() == request['basis']['sha256'],
            'owner_basis_pin_changed_before_import')
    basis_spec = importlib.util.spec_from_file_location('normal_bank_owner_basis', basis_path)
    basis = importlib.util.module_from_spec(basis_spec)
    basis_spec.loader.exec_module(basis)
    require(basis.digest(basis_path) == request['basis']['sha256'], 'owner_basis_pin_changed')
    require(not (out/'result.json').exists(), 'fresh_output_required')
    base = {'schema_version': 1, 'run_id': request['run_id'], 'state': 'failed',
            'plan_sha256': request['plan']['sha256'], 'worker_sha256': request['worker_sha256'],
            'inputs_sha256': request['inputs']['sha256'], 'cohort_sha256': request['cohort_sha256'],
            'official_assets': request['assets'],
            'prior_failed_attempt': request['prior_failed_attempt'], 'effective_wall_seconds': request['wall_seconds'], 'new_optimizer_updates': 0, 'seed': SEED, 'RNG_inherited': False,
            'prior_detection_head_loaded': False, 'scores_are_probabilities': False,
            'role_photo_attempts': dict.fromkeys(COUNTS, 0), 'role_photos_completed': dict.fromkeys(COUNTS, 0),
            'role_tile_attempts': dict.fromkeys(COUNTS, 0), 'role_model_forwards_completed': dict.fromkeys(COUNTS, 0),
            'role_features_completed': dict.fromkeys(COUNTS, 0), 'scored_images': [],
            'reference_images': [], 'source_pre_post_verified': False,
            'performance_qualified': False, 'cutoff': None, 'bank': None, 'active_photo': None,
            'input_pixel_digest_kind': PIXEL_DIGEST_KIND}
    handles = []
    torch = model = bank = photo = None
    bank_writer = bank_reader = None
    bank_path = out/'bank.f32'
    bank_path_identity = bank_fd_identity = None
    source_pins = {}
    try:
        sys.path.insert(0, str(PROJECT))
        base['owner'] = basis.owner_check(request['owner'])
        site = Path(request['site_packages']).resolve(strict=True)
        require(site == SITE.resolve(strict=True), 'fixed_existing_DFINE_CUDA_site_required')
        source_pins = {str(Path(path).resolve(strict=True)): sha
                       for path, sha in request['source_pins'].items()}
        require(bool(source_pins), 'small_source_closure_pins_required')
        plan_path, inputs_path = basis.pinned(request['plan']), basis.pinned(request['inputs'])
        plan = read_json(plan_path)
        validate_plan(plan)
        require(request['prior_failed_attempt'] == plan['prior_failed_attempt'], 'fixed_prior_failure_pin_required')
        rows = validate_inputs(read_json(inputs_path), request['cohort_sha256'])
        prior = request['prior_failed_attempt']
        prior_path = basis.pinned(prior)
        require(prior_path.parent == PROJECT/'qa-output/dino-L-surface-normal-reference-v2'
                and prior_path.stat().st_size == prior['bytes'] and 0 < prior['bytes'] <= 2*1024**2,
                'pinned_prior_v2_failure_report_required')
        require(type(request['cohort_sha256']) is str and len(request['cohort_sha256']) == 64
                and all(c in '0123456789abcdef' for c in request['cohort_sha256']), 'cohort_SHA_required')
        small_pins = {**source_pins, str(Path(__file__).resolve()): request['worker_sha256'],
                      str(basis_path): request['basis']['sha256'],
                      str(plan_path): request['plan']['sha256'], str(inputs_path): request['inputs']['sha256'],
                      str(prior_path): prior['sha256']}

        def sources():
            require(all(basis.digest(path) == sha for path, sha in small_pins.items()),
                    'small_source_or_role_manifest_pin_changed')

        sources()
        small_identities = {path: identity(Path(path).stat()) for path in small_pins}
        asset_root = Path(request['assets']['root']).resolve(strict=True)
        require(asset_root == ASSET_ROOT.resolve(strict=True) and not out.is_relative_to(asset_root),
                'fixed_local_L_asset_root_required')
        specs = request['assets']['files']
        require(len(specs) == 3 and {Path(spec['path']).name for spec in specs} == set(ASSETS),
                'exact_three_official_assets_required')
        for spec in specs:
            path = Path(spec['path'])
            require(path.is_absolute() and not path.is_symlink() and path.resolve(strict=True).parent == asset_root
                    and (spec['sha256'], spec['bytes']) == ASSETS[path.name]
                    and len(spec['identity']) == 6, 'parent_pinned_official_asset_required')
            handle = path.open('rb')
            fd_identity = identity(os.fstat(handle.fileno()))
            handles.append((path, handle, spec['identity'], fd_identity))
            # Windows Path.stat and fstat expose different ctime semantics.
            # Keep both complete identities; compare stable common fields once.
            require(fd_identity[:5] == spec['identity'][:5]
                    and identity(path.stat(follow_symlinks=False)) == spec['identity'],
                    'parent_hashed_asset_identity_changed')

        def control():
            require(all(identity(Path(path).stat()) == value for path, value in small_identities.items()),
                    'active_source_or_role_manifest_changed')
            require(all(identity(os.fstat(handle.fileno())) == fd_value
                        and identity(path.stat(follow_symlinks=False)) == path_value
                        for path, handle, path_value, fd_value in handles), 'active_official_asset_identity_changed')
            if bank_reader is not None:
                require(identity(os.fstat(bank_reader.fileno())) == bank_fd_identity
                        and identity(bank_path.stat(follow_symlinks=False)) == bank_path_identity,
                        'active_raw_bank_identity_changed')
            if (out/'STOP').exists() or time.monotonic()-began >= request['wall_seconds']-30:
                raise ControlledStop('parent_STOP_or_bounded_cleanup_margin')

        from mnc_harness.adapters.rtdetr_worker import install_readonly_guard
        install_readonly_guard(asset_root)
        # Do not expose unrelated project egg-info to Transformers metadata.
        sys.path[:] = [path for path in sys.path if Path(path).resolve() != PROJECT]
        sys.path.insert(0, str(site))
        for key, value in {'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
                           'HF_DATASETS_OFFLINE': '1', 'HF_HUB_DISABLE_TELEMETRY': '1',
                           'HF_HOME': str(out/'cache/hf'), 'TORCH_HOME': str(out/'cache/torch')}.items():
            os.environ[key] = value
        import numpy as np
        import torch
        import transformers
        import safetensors
        import PIL
        from PIL import Image
        from transformers import AutoModel
        from transformers.models.dinov3_vit import configuration_dinov3_vit, modeling_dinov3_vit

        critical = {'torch': (torch, '2.9.1+cu128'), 'transformers': (transformers, '4.56.0'),
                    'safetensors': (safetensors, '0.8.0'), 'numpy': (np, '2.2.6'), 'PIL': (PIL, '12.3.0')}

        def origins():
            result = {}
            for name, (module, version) in critical.items():
                path = Path(module.__file__).resolve(strict=True)
                require(path.is_relative_to(site) and module.__version__ == version,
                        'critical_dependency_origin_or_version_changed')
                result[name] = {'path': str(path), 'version': version}
            for module in (configuration_dinov3_vit, modeling_dinov3_vit):
                path = Path(module.__file__).resolve(strict=True)
                require(path.is_relative_to(site) and str(path) in source_pins,
                        'DINO_configuration_and_model_source_pins_required')
            for name, module in tuple(sys.modules.items()):
                if name == 'mnc_harness' or name.startswith('mnc_harness.'):
                    path = Path(module.__file__).resolve(strict=True)
                    require(path.is_relative_to(PROJECT/'mnc_harness') and str(path) in source_pins
                            and basis.digest(path) == source_pins[str(path)], 'loaded_mnc_source_origin_or_pin_changed')
                    result[name] = {'path': str(path), 'sha256': source_pins[str(path)]}
            return result

        base['dependency_origins'] = origins()
        require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(), 'BF16_CUDA_required')
        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cudnn.benchmark = False
        random.seed(SEED)
        np.random.seed(SEED)
        torch.manual_seed(SEED)
        torch.cuda.manual_seed_all(SEED)
        config, preproc = read_json(asset_root/'config.json'), read_json(asset_root/'preprocessor_config.json')
        require(config.get('model_type') == 'dinov3_vit' and config.get('hidden_size') == 1024
                and config.get('patch_size') == 16 and config.get('num_hidden_layers') == 24
                and config.get('num_register_tokens') == 4 and not config.get('auto_map')
                and preproc['image_mean'] == [.485, .456, .406]
                and preproc['image_std'] == [.229, .224, .225]
                and preproc['rescale_factor'] == 1/255 and preproc['do_rescale'] is True
                and preproc['do_normalize'] is True, 'official_L_feature_and_normalization_contract')
        control()
        model, loading = AutoModel.from_pretrained(str(asset_root), local_files_only=True,
                    trust_remote_code=False, torch_dtype=torch.bfloat16, output_loading_info=True,
                    attn_implementation='sdpa', use_safetensors=True)
        require(all(not loading.get(key) for key in ('missing_keys', 'unexpected_keys', 'mismatched_keys', 'error_msgs')),
                'strict_official_weight_loading_required')
        model.to('cuda').eval()
        model.requires_grad_(False)
        require(model.config._attn_implementation == 'sdpa'
                and all(not parameter.requires_grad for parameter in model.parameters())
                and all(parameter.dtype == torch.bfloat16 for parameter in model.parameters())
                and all(not module.training for module in model.modules()), 'frozen_eval_SDPA_required')
        parameter_versions = [parameter._version for parameter in model.parameters()]
        base.update(model_class=type(model).__name__, loading_info=loading,
                    asset_verification='parent_SHA256_once_and_worker_retained_descriptor_identity_pre_during_post',
                    input_profile=plan['DINO_L']['input'],
                    bank_recipe=plan['DINO_L']['reference_bank'],
                    attn_implementation='sdpa', all_parameters_frozen=True)
        mean = torch.tensor(preproc['image_mean'], device='cuda').reshape(1, 3, 1, 1)
        std = torch.tensor(preproc['image_std'], device='cuda').reshape(1, 3, 1, 1)
        require(sys.byteorder == 'little' and np.dtype(np.float32).str == '<f4', 'little_endian_FP32_required')
        bank_writer = bank_path.open('xb', buffering=0)
        base['raw_bank_storage'] = {'path': str(bank_path), 'format': 'raw_FP32_little_endian_row_major', 'dtype': 'float32',
            'endianness': 'little', 'byte_order': 'little', 'row_order': 'REF_input_order_then_row_major_tile_then_patch',
            'expected_bytes': BANK_BYTES, 'bytes_written': 0, 'reference_rows': 0,
            'completed_reference_photos': 0, 'complete': False}
        base['bank_mapping_closed'] = False
        selection = {'schema_version': 1, 'plan_sha256': request['plan']['sha256'],
            'cohort_sha256': request['cohort_sha256'], 'formula': 'list(range(36864))',
            'flatten_order': 'row_major_tiles_then_row_major_patch_tokens', 'crop_xyxy': [list(crop) for crop in CROPS],
            'indices': SELECTION_INDICES,
            'per_photo_full_shape': [36864, 1024], 'per_photo_selected_shape': [36864, 1024],
            'bank_shape': [1179648, 1024], 'feature_values_used_for_selection': False}
        selection['per_tile_counts'] = [sum(index//4096 == tile for index in SELECTION_INDICES) for tile in range(9)]
        require(len(set(SELECTION_INDICES)) == 36864 and SELECTION_INDICES[0] == 0
                and SELECTION_INDICES[-1] == 36863 and selection['per_tile_counts'] == [4096]*9,
                'all_native_reference_tokens_in_original_tile_and_patch_order_required')
        selection_path = out/'reference-selection.json'
        basis.atomic_json(selection_path, selection)
        base['reference_selection'] = {'path': str(selection_path), 'sha256': basis.digest(selection_path),
                                       'bytes': selection_path.stat().st_size}

        def progress():
            snapshot = {key: value for key, value in base.items() if key not in
                        ('scored_images', 'reference_images', 'dependency_origins', 'loading_info', 'active_photo')}
            active = base['active_photo']
            snapshot['active_photo'] = None if active is None else {
                key: active[key] for key in ('role', 'sample_id', 'tiles_completed')}
            basis.atomic_json(out/'progress.json', snapshot | {'elapsed_seconds': time.monotonic()-began})

        with torch.inference_mode():
            for row in rows:
                control()
                role = row['role']
                base['phase'] = role
                if role == 'DEV':
                    require(base['cutoff'] is not None, 'normal_only_CAL_completed_before_DEV_required')
                base['role_photo_attempts'][role] += 1
                require(sum(base['role_photo_attempts'].values()) <= 128, 'photo_budget_exceeded')
                evidence = {key: row[key] for key in ('role', 'sample_id', 'image_sha256', 'decoded_pixel_sha256')}
                base['active_photo'] = evidence | {'tiles_completed': 0, 'tiles': []}
                progress()
                with Path(row['image_path']).open('rb') as handle:
                    before = identity(os.fstat(handle.fileno()))
                    encoded = handle.read()
                    require(before == identity(os.fstat(handle.fileno())), 'active_image_changed')
                require(hashlib.sha256(encoded).hexdigest() == row['image_sha256'], 'image_bytes_pin_changed')
                with Image.open(io.BytesIO(encoded)) as image:
                    require(image.size == (2448, 2048), 'native2448x2048_required')
                    photo = image.convert('RGB')
                pixels = photo.tobytes()
                require(hashlib.sha256(b'RGB:2448x2048:'+pixels).hexdigest() == row['decoded_pixel_sha256'],
                        'prefixed_decoded_RGB_pin_changed')
                del encoded, pixels
                photo_features = torch.empty((36864, 1024), dtype=torch.float32) if role == 'REF' else None
                for tile_index, crop_xyxy in enumerate(CROPS):
                    control()
                    with photo.crop(crop_xyxy) as tile:
                        tile_pixels = tile.tobytes()
                    tile_pixel_sha = hashlib.sha256(tile_pixels).hexdigest()
                    value = torch.frombuffer(bytearray(tile_pixels), dtype=torch.uint8).reshape(1024, 1024, 3)
                    value = value.permute(2, 0, 1).unsqueeze(0).to(device='cuda', dtype=torch.float32)
                    value = ((value*(1/255)-mean)/std).to(dtype=torch.bfloat16)
                    del tile_pixels
                    base['role_tile_attempts'][role] += 1
                    require(sum(base['role_tile_attempts'].values()) <= 1152, 'forward_budget_exceeded')
                    progress()
                    output = model(pixel_values=value).last_hidden_state
                    torch.cuda.synchronize()
                    base['role_model_forwards_completed'][role] += 1
                    require(tuple(output.shape) == (1, 4101, 1024) and torch.isfinite(output).all().item(),
                            'official_L_native_patch_features_required')
                    features = output[0, 5:, :].float()
                    require((features.norm(dim=-1) > 0).all().item(), 'nonzero_patch_features_required')
                    features = torch.nn.functional.normalize(features, p=2, dim=-1, eps=1e-12)
                    cpu_features = features.cpu().contiguous()
                    feature_sha = hashlib.sha256(cpu_features.numpy().tobytes()).hexdigest()
                    base['role_features_completed'][role] += 1
                    tile_evidence = {'tile_index': tile_index, 'crop_xyxy': list(crop_xyxy),
                        'tile_decoded_RGB_sha256': tile_pixel_sha, 'normalized_features_sha256': feature_sha}
                    if role == 'REF':
                        photo_features[tile_index*4096:(tile_index+1)*4096].copy_(cpu_features)
                    else:
                        require(bank is not None, 'complete_REF_bank_before_CAL_and_DEV_required')
                        nearest = torch.full((4096,), -math.inf, device='cuda', dtype=torch.float32)
                        for start in range(0, len(bank), BANK_CHUNK):
                            control()
                            cpu_bank_chunk = np.array(bank[start:start+BANK_CHUNK], dtype=np.float32, copy=True, order='C')
                            bank_chunk = torch.from_numpy(cpu_bank_chunk).to(device='cuda', dtype=torch.float32)
                            del cpu_bank_chunk
                            similarity = features @ bank_chunk.T
                            nearest = torch.maximum(nearest, similarity.max(dim=1).values)
                            del similarity, bank_chunk
                        distances = (1-nearest).clamp_min(0)
                        require(torch.isfinite(distances).all().item(), 'finite_cosine_distances_required')
                        score = float(distances.max().item())
                        raw_map = evidence | tile_evidence | {'image_score': score,
                            'patch_map_shape': [64, 64], 'patch_map': distances.reshape(64, 64).cpu().tolist()}
                        map_path = out/f"patch-map-{len(base['scored_images']):03d}-tile{tile_index:02d}.json"
                        basis.atomic_json(map_path, raw_map)
                        tile_evidence |= {'image_score': score, 'patch_map': {'path': str(map_path),
                            'sha256': basis.digest(map_path), 'bytes': map_path.stat().st_size}}
                        del nearest, distances
                    base['active_photo']['tiles'].append(tile_evidence)
                    base['active_photo']['tiles_completed'] += 1
                    del value, output, features, cpu_features
                    progress()
                photo.close()
                photo = None
                tiles = base['active_photo']['tiles']
                if role == 'REF':
                    selected = photo_features.contiguous()
                    selected_array = selected.numpy()
                    selected_sha = hashlib.sha256(memoryview(selected_array).cast('B')).hexdigest()
                    raw_features = memoryview(selected_array).cast('B')
                    for offset in range(0, len(raw_features), WRITE_CHUNK):
                        control()
                        block = raw_features[offset:offset+WRITE_CHUNK]
                        written = bank_writer.write(block)
                        base['raw_bank_storage']['bytes_written'] += written
                        base['raw_bank_storage']['reference_rows'] = base['raw_bank_storage']['bytes_written']//4096
                        require(written == len(block), 'raw_bank_short_write')
                        block.release()
                    raw_features.release()
                    base['reference_images'].append(evidence | {'tiles': tiles,
                        'selected_normalized_features_sha256': selected_sha,
                        'reference_selection': base['reference_selection']})
                    base['raw_bank_storage']['completed_reference_photos'] += 1
                    del photo_features, selected, selected_array
                    if len(base['reference_images']) == 32:
                        bank_writer.flush()
                        os.fsync(bank_writer.fileno())
                        require(os.fstat(bank_writer.fileno()).st_size == BANK_BYTES
                                and base['raw_bank_storage']['bytes_written'] == BANK_BYTES, 'exact_raw_bank_size_required')
                        bank_writer.close()
                        bank_writer = None
                        bank_sha = basis.digest(bank_path)
                        base['raw_bank_storage'].update(sha256=bank_sha, payload_closed_verified=True)
                        bank_reader = bank_path.open('rb')
                        bank_fd_identity = identity(os.fstat(bank_reader.fileno()))
                        bank_path_identity = identity(bank_path.stat(follow_symlinks=False))
                        require(bank_fd_identity[:5] == bank_path_identity[:5]
                                and bank_path_identity[3] == BANK_BYTES, 'closed_raw_bank_identity_required')
                        bank = np.memmap(bank_reader, dtype='<f4', mode='r', shape=(BANK_ROWS, 1024), order='C')
                        base['bank'] = {'path': str(bank_path), 'sha256': bank_sha, 'bytes': BANK_BYTES,
                            'shape': [BANK_ROWS, 1024], 'format': 'raw_FP32_little_endian_row_major', 'dtype': 'float32',
                            'endianness': 'little', 'byte_order': 'little', 'raw_byte_count': BANK_BYTES, 'memory_map_mode': 'r',
                            'row_order': base['raw_bank_storage']['row_order'], 'path_identity': bank_path_identity,
                            'retained_descriptor_identity': bank_fd_identity, 'query_chunk_rows': BANK_CHUNK,
                            'whole_bank_uploaded_to_GPU': False}
                        base['raw_bank_storage']['complete'] = True
                else:
                    score = max(tile['image_score'] for tile in tiles)
                    base['scored_images'].append(evidence | {'image_score': score, 'tile_maps': tiles,
                        'is_defect': score > base['cutoff'] if role == 'DEV' else None})
                    if role == 'CAL' and sum(item['role'] == 'CAL' for item in base['scored_images']) == 64:
                        base['cutoff'] = max(item['image_score'] for item in base['scored_images'] if item['role'] == 'CAL')
                        base['cutoff_rule'] = 'CAL64_photo9tile_maximum_strict_greater_ties_normal'
                base['role_photos_completed'][role] += 1
                base['active_photo'] = None
                progress()
        require(base['role_photo_attempts'] == base['role_photos_completed'] == COUNTS
                and base['role_tile_attempts'] == base['role_model_forwards_completed'] == base['role_features_completed'] == TILE_COUNTS
                and len(base['reference_images']) == 32 and len(base['scored_images']) == 96
                and all(len(item['tile_maps']) == 9 for item in base['scored_images'])
                and base['bank'] is not None and base['cutoff'] is not None,
                'complete_bounded_photo_and_tile_coverage_required')
        control()
        require(all(not parameter.requires_grad for parameter in model.parameters())
                and all(not module.training for module in model.modules())
                and [parameter._version for parameter in model.parameters()] == parameter_versions,
                'frozen_model_changed')
        sources()
        base['dependency_origins_after'] = origins()
        base.update(state='complete', source_pre_post_verified=True, performance_qualified=True)
    except ControlledStop as error:
        base.update(state='controlled_stop', error_type=type(error).__name__, error=str(error))
    except Exception as error:
        base.update(state='failed', error_type=type(error).__name__, error=str(error)[:512])
    finally:
        # The parent additionally verifies Windows Job termination and GPU residue.
        model = None
        cleanup_errors = []
        if bank is not None:
            try:
                bank._mmap.close()
                bank = None
            except Exception as error:
                cleanup_errors.append(type(error).__name__)
        base['bank_mapping_closed'] = bank is None
        for bank_handle in (bank_writer, bank_reader):
            if bank_handle is not None:
                try:
                    if bank_handle is bank_writer:
                        bank_handle.flush()
                        os.fsync(bank_handle.fileno())
                        base['raw_bank_storage']['actual_bytes_at_close'] = os.fstat(bank_handle.fileno()).st_size
                except Exception as error:
                    cleanup_errors.append(type(error).__name__)
                finally:
                    try:
                        bank_handle.close()
                    except Exception as error:
                        cleanup_errors.append(type(error).__name__)
        if cleanup_errors:
            base.update(state='failed', performance_qualified=False, bank_cleanup_errors=cleanup_errors)
        if photo is not None:
            photo.close()
        if torch is not None and torch.cuda.is_initialized():
            base['cuda_peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
            base['cuda_peak_reserved_bytes'] = torch.cuda.max_memory_reserved()
            torch.cuda.empty_cache()
        for _, handle, _, _ in handles:
            handle.close()
        base['elapsed_seconds'] = time.monotonic()-began
        basis.atomic_json(out/'result.json', base)
    return 0 if base['state'] == 'complete' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--request', required=True)
    raise SystemExit(run(parser.parse_args().request))
