"""One selected R18 phase5 checkpoint, unchanged policy, label-free clean157.

The parent owns the private Windows Job and scores only after verified cleanup.
No optimizer update, threshold selection or original-project mutation occurs.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import random
import sys
import time

PROJECT = Path(__file__).resolve().parents[1]
POLICY = {'policy_version': 'rtdetr-r18-image-gated-review-regions-v1',
          'image_threshold': .3202420175075531, 'region_threshold': .14477089047431946,
          'geometric_nms_iou': .5, 'visible_cap': 5,
          'region_role': 'suspected_review_region_not_confirmed_defect'}
COHORT_SHA = '401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'


def require(ok, code):
    if not ok: raise ValueError('R18_focus_eval_' + code)


def load_basis(spec):
    import hashlib
    path = Path(spec['path']).resolve(strict=True)
    require(path.parent == PROJECT/'tools' and hashlib.sha256(path.read_bytes()).hexdigest() == spec['sha256'],
            'reviewed_training_basis_changed')
    definition = importlib.util.spec_from_file_location('r18_focus_eval_training_basis', path)
    module = importlib.util.module_from_spec(definition)
    definition.loader.exec_module(module)
    return module


def project_box(row, tile, pixels):
    x1, y1, x2, y2 = pixels
    return [max(0, min(1, (x1+tile[0])/row['width'])), max(0, min(1, (y1+tile[1])/row['height'])),
            max(0, min(1, (x2+tile[0])/row['width'])), max(0, min(1, (y2+tile[1])/row['height']))]


def positive_support_state(value, plan, phase):
    """Check saved support metadata only; never rebuild it from TRAIN labels."""
    pool = value['positive_support_pool']; expected = plan['sampling']['positive']
    pool_sha = hashlib.sha256(json.dumps(pool, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    require(type(pool) is list and len(pool) == 175 and value['positive_support_pool_sha256'] == expected['support_pool_sha256'] == pool_sha
            and value['positive_support_pool_passes'] == 2
            and Counter(x['support_kind'] for x in pool) == {'grid_positive': 119, 'full_anchor': 56}, 'fixed175_support_pool_required')
    anchors = {(x['sample_id'], x['anchor_source_box_index']) for x in pool if x['support_kind'] == 'full_anchor'}
    require(len(anchors) == 56 and len({identity for identity, _ in anchors}) == 43
            and len({x['support_id'] for x in pool}) == 175, 'original56_GT_references_required')
    def salt(identity): return hashlib.sha256(('r18-focus-surface-v1|seed=42|positive_support_order|'+identity).encode()).hexdigest()
    require(pool == sorted(pool, key=lambda x: (salt(x['support_id']), x['support_id'])), 'support_order_changed')
    grid = [(x, y, x+512, y+512) for y in (0, 410, 820, 1230, 1536) for x in (0, 410, 820, 1230, 1640, 1936)]
    for support in pool:
        identity = support['sample_id']; crop = support['crop']; refs = support['source_GT_retained_area_fractions']
        require(type(identity) is str and len(identity) == 64 and all(c in '0123456789abcdef' for c in identity)
                and type(crop) is list and len(crop) == 4 and all(type(c) is int for c in crop)
                and 0 <= crop[0] < crop[2] <= 2448 and 0 <= crop[1] < crop[3] <= 2048
                and crop[2]-crop[0] == crop[3]-crop[1] == 512 and refs, 'support_crop_bounds_invalid')
        require(len({r['source_box_index'] for r in refs}) == len(refs), 'duplicate_source_GT_reference')
        for ref in refs:
            index = ref['source_box_index']; fraction = ref['fraction']; full = ref['full_original_box_retained']
            require(type(index) is int and index >= 0 and (identity, index) in anchors
                    and type(fraction) in (int, float) and math.isfinite(fraction) and 0 < fraction <= 1+1e-9
                    and type(full) is bool and (not full or abs(fraction-1.) <= 1e-9), 'saved_original_GT_reference_bounds_invalid')
        if support['support_kind'] == 'grid_positive':
            tile = support['tile_index']
            require(type(tile) is int and 0 <= tile < 30 and tuple(crop) == grid[tile]
                    and support['support_id'] == identity+':grid:'+str(tile) and support['target_id'] is None
                    and support['anchor_variant'] is None and support['anchor_source_box_index'] is None, 'truthful_grid_support_required')
        else:
            index = support['anchor_source_box_index']; target = identity+':gt:'+str(index)
            require(support['target_id'] == target and support['support_id'] == target+':full_anchor:v0'
                    and support['anchor_variant'] == 0 and support['tile_index'] is None
                    and any(r['source_box_index'] == index and r['full_original_box_retained'] is True for r in refs), 'full_anchor_reference_required')
    counts = Counter()
    for step, row in enumerate(phase):
        cycle, slot = divmod(step, 4); kind = ('positive', 'hard_negative', 'positive', 'uniform_normal')[slot]
        if kind == 'positive':
            ordinal = 2*cycle+(slot == 2); support = pool[ordinal % 175]; counts[support['support_kind']] += 1
            require(row['positive_support_ordinal'] == ordinal and row['positive_support_pool_index'] == ordinal % 175
                    and row['absolute_positive_ordinal'] == row['sampling_ordinal'] == 850+ordinal
                    and row['positive_support_id'] == support['support_id'] and row['positive_support_kind'] == support['support_kind']
                    and all(row[k] == support[k] for k in ('sample_id', 'crop', 'target_id', 'source_GT_retained_area_fractions'))
                    and row['all_source_box_indices'] == [r['source_box_index'] for r in support['source_GT_retained_area_fractions']]
                    and row['selected_target_retained_fraction'] == (1. if support['support_kind'] == 'full_anchor' else None), 'exact_two_pass_support_exposure_required')
        else:
            require(all(row[k] is None for k in ('positive_support_ordinal', 'positive_support_pool_index', 'absolute_positive_ordinal', 'positive_support_id', 'positive_support_kind', 'target_id'))
                    and row['all_source_box_indices'] == row['source_GT_retained_area_fractions'] == []
                    and row['sampling_ordinal'] == (825+cycle if kind == 'hard_negative' else 625+cycle)
                    and row['hard_pool_generation_ordinal'] == (150+cycle if kind == 'hard_negative' else None), 'normal_support_ledger_invalid')
    require(counts == {'grid_positive': 238, 'full_anchor': 112}, 'support_two_pass_counts_invalid')
    return {'positive_support_pool_count': 175, 'positive_support_pool_counts': {'grid_positive': 119, 'full_anchor': 56},
            'positive_support_pool_sha256': pool_sha, 'positive_support_pool_passes': 2,
            'phase_positive_support_counts': dict(counts), 'original_GT_reference_bounds_verified': True}


def checkpoint_history(value, result, plan):
    """Validate final3000 lineage/exposures from this one combined state only."""
    require(value.get('state') == 'complete' and value.get('completed_updates') == value.get('next_cursor') == 3000
            and value.get('phase_cursor') == 700 and value.get('run_id') == result['run_id']
            and value.get('plan_sha256') == result['plan_sha256'] and value.get('worker_sha256') == result['worker_sha256']
            and value.get('seed') == 42 and value.get('optimizer_RNG_inherited') is True
            and value.get('inherited_GPU_updates') == 2300
            and value.get('optimizer_RNG_restore_verified_before_mining') is True, 'complete_training_state_required')
    inherited = plan['initialization']; history = value['prior_phase_history']
    require(value['prior_checkpoint']['sha256'] == inherited['checkpoint']['sha256']
            and value['prior_phase_metadata']['worker_sha256'] == inherited['prior_worker']['sha256']
            and value['prior_phase_metadata']['plan_sha256'] == inherited['prior_plan']['sha256']
            and value['prior_phase_metadata']['run_id'] == Path(inherited['checkpoint']['path']).parent.name
            and value['training_trajectory_id'] == inherited['training_trajectory_id'] == '00000000-0000-4000-8000-413a95ef7bb8',
            'retained2300_training_lineage_changed')
    current_sha = '47e612778945cd13bc6bd7d1b475e51b96d4631b1f4c41896d8d85d8b805f2b6'
    previous_sha = '32f9c5f649dd30d1030403193b2ff394e19174d5cd06caa334b67d92428af290'
    older = history['prior_phase_history']; oldest = older['prior_phase_history']
    require(value['mining_model_checkpoint_sha256'] == inherited['mining_backbone_checkpoint_sha256'] == current_sha
            and value['initial_checkpoint_sha256'] == inherited['checkpoint']['sha256'] != current_sha
            and value['prior_mining_model_checkpoint_sha256'] == inherited['prior_mining_backbone_checkpoint_sha256'] == previous_sha
            and value['new_mining_forwards'] == 0 and value['reused_mining_forwards'] == 14970
            and history['phase_id'] == 'r18-focus-surface-phase4-v1'
            and history['prior_source_lineage']['mining_backbone_checkpoint_sha256'] == current_sha
            and older['phase_id'] == 'r18-focus-surface-phase3-v1'
            and older['prior_source_lineage']['mining_backbone_checkpoint_sha256'] == previous_sha
            and oldest['phase_id'] == 'r18-focus-surface-phase2-v1'
            and oldest['prior_checkpoint']['sha256'] == previous_sha
            and oldest['prior_phase_metadata']['run_id'] == value['training_trajectory_id'],
            'retained1700_and600_mining_generations_required')
    exposures, mining, phase = value['exposures'], value['mining'], value['phase_exposures']
    require(len(exposures) == 3000 and len(phase) == 700 and phase == exposures[2300:]
            and history['phase_exposures'] == exposures[1700:2300]
            and older['phase_exposures'] == exposures[1400:1700] and oldest['phase_exposures'] == exposures[600:1400]
            and len(value['prior_mining']) == len(mining) == 14970
            and len(value['ancestral_mining']) == 499 and len({x['sample_id'] for x in mining}) == 499
            and set(Counter(x['sample_id'] for x in mining).values()) == {30}
            and len({(x['sample_id'], tuple(x['crop'])) for x in mining}) == 14970
            and all(math.isfinite(x['score']) and 0 <= x['score'] <= 1 for x in mining), 'TRAIN_exposure_counts_invalid')
    for index, row in enumerate(exposures):
        if index < 600: expected_kind = ('positive', 'hard_negative', 'uniform_normal')[index % 3]
        elif index < 1400: expected_kind = ('positive', 'hard_negative', 'uniform_normal', 'hard_negative')[(index-600) % 4]
        else:
            start = 2300 if index >= 2300 else 1700 if index >= 1700 else 1400
            expected_kind = ('positive', 'hard_negative', 'positive', 'uniform_normal')[(index-start) % 4]
        require(row['step'] == index+1 and row['kind'] == expected_kind
                and len(row['sample_id']) == 64 and len(row['crop']) == 4, 'TRAIN_exposure_cursor_invalid')
        if index >= 600:
            start = 2300 if index >= 2300 else 1700 if index >= 1700 else 1400 if index >= 1400 else 600
            require(row.get('phase_step') == index-start+1, 'phase_exposure_cursor_invalid')
        if index < 2300:
            require((row['target_id'] is not None) == (expected_kind == 'positive'), 'legacy_TRAIN_target_exposure_invalid')
    require(Counter(x['kind'] for x in phase) == {'positive': 350, 'hard_negative': 175, 'uniform_normal': 175}, 'phase5_kind_counts_invalid')
    support = positive_support_state(value, plan, phase)
    return {'completed_updates': 3000, 'exposures': 3000, 'phase_exposures': 700, 'prior_exposures': 2300,
            'ancestral_phase_exposures': {'phase1': 600, 'phase2': 800, 'phase3': 300, 'phase4': 600},
            'mining': 14970, 'prior_mining': 14970, 'ancestral_mining': 499, 'unique_positive_targets': 56,
            'optimizer_RNG_inherited': True, 'optimizer_RNG_restore_verified_before_mining': True,
            'prior2300_preserved_by_training_lineage': True, 'prior2300_independent_byte_equality_measured': False,
            'mining_generated_by1700': True, 'prior_mining_generated_by600': True, **support}


def checkpoint_state(torch, np, value, result, plan, model):
    proof = checkpoint_history(value, result, plan)
    for name, tensor in value['model'].items():
        require(torch.is_tensor(tensor), 'model_tensor_required')
        if name not in ('decoder.anchors', 'decoder.valid_mask'):
            require(torch.isfinite(tensor).all().item(), 'nonfinite_model_state')
    # Official RT-DETR deliberately fills masked anchors with +inf.
    anchors, valid = model.decoder._generate_anchors()
    require(torch.equal(anchors, value['model']['decoder.anchors'])
            and torch.equal(valid, value['model']['decoder.valid_mask']), 'native512_anchor_cache_changed')
    norm = {id(p) for module in model.modules() if isinstance(module, torch.nn.LayerNorm)
            for p in module.parameters(recurse=False)}
    groups = {}
    for name, parameter in model.named_parameters():
        if name.startswith(('encoder.', 'decoder.', 'backbone.res_layers.3.')):
            key = (4e-6 if name.startswith('backbone.') else 2e-5,
                   0. if name.endswith('.bias') or id(parameter) in norm else 1e-4)
            groups.setdefault(key, []).append(parameter)
    optimizer = torch.optim.AdamW([{'params': p, 'lr': lr, 'weight_decay': decay}
                                  for (lr, decay), p in groups.items()], betas=(.9, .999), eps=1e-8)
    optimizer.load_state_dict(value['optimizer'])
    distribution = Counter()
    for group, ((lr, decay), parameters) in zip(optimizer.param_groups, groups.items()):
        require(group['lr'] == lr and group['weight_decay'] == decay and group['betas'] == (.9, .999)
                and group['eps'] == 1e-8 and len(group['params']) == len(parameters), 'optimizer_recipe_changed')
        for parameter in parameters:
            state = optimizer.state[parameter]
            require(set(state) == {'step', 'exp_avg', 'exp_avg_sq'}, 'AdamW_state_incomplete')
            step = float(state['step'].item())
            require(math.isfinite(step) and step.is_integer() and 0 < step <= 3000, 'AdamW_step_invalid')
            distribution[int(step)] += 1
            for name in ('exp_avg', 'exp_avg_sq'):
                tensor = state[name]
                require(tensor.dtype == parameter.dtype == torch.float32 and tensor.shape == parameter.shape
                        and torch.isfinite(tensor).all().item(), 'AdamW_tensor_invalid')
    require(distribution and max(distribution) == 3000, 'completed_optimizer_boundary_missing')
    random.Random().setstate(value['python_rng'])
    n = value['numpy_rng']
    np.random.RandomState(0).set_state((n[0], n[1].numpy().astype('uint32'), n[2], n[3], n[4]))
    torch.Generator(device='cpu').set_state(value['torch_rng'])
    require(type(value['cuda_rng']) is list and len(value['cuda_rng']) == 1, 'selected_CUDA_RNG_required')
    torch.Generator(device='cuda').set_state(value['cuda_rng'][0])
    del optimizer
    return {**proof, 'AdamW_step_distribution': dict(sorted(distribution.items())), 'RNG_load_verified': True,
            'native_anchor_cache_verified': True, 'optimizer_updates_during_evaluation': 0}


def run(path):
    began = time.monotonic()
    request = json.loads(Path(path).read_text('utf-8'))
    basis = load_basis(request['basis'])
    require(set(request) == {'schema_version', 'run_id', 'worker_sha256', 'basis', 'plan', 'training_report',
            'training_result', 'checkpoint', 'inputs', 'cohort', 'policy', 'original_project_root',
            'output_dir', 'owner', 'source_pins', 'wall_seconds', 'site_packages'}
            and request['schema_version'] == 1 and request['policy'] == POLICY and request['wall_seconds'] == 900,
            'exact_GPU_evaluation_request_required')
    out = Path(request['output_dir']).resolve(strict=True)
    require(out == Path.cwd().resolve() and out.is_relative_to(PROJECT/'runtime')
            and sys.dont_write_bytecode and sys.flags.no_site and os.environ.get('CUDA_VISIBLE_DEVICES') == '0',
            'owned_basePython_GPU_CWD_required')
    sys.path.insert(0, str(PROJECT))
    owner = basis.owner_check(request['owner'])
    require(basis.digest(__file__) == request['worker_sha256'], 'worker_source_changed')
    original = Path(request['original_project_root']).resolve(strict=True)
    site = Path(request['site_packages']).resolve(strict=True)
    require(site == original/'.venv-rtdetr-r18/Lib/site-packages', 'fixed_CUDA_site_required')
    sys.path.insert(0, str(site))
    plan = basis.read_json(basis.pinned(request['plan'])); basis.validate_plan(plan)
    report = basis.read_json(basis.pinned(request['training_report']))
    result = basis.read_json(basis.pinned(request['training_result']))
    require(report.get('exit_code') == 0 and report.get('cleanup_verified') is True
            and report.get('remaining_processes') == 0 and report.get('gpu_cleanup_verified') is True
            and report.get('source_pins_after_unchanged') is True and report['run_id'] == result['run_id']
            and report['result.json']['sha256'] == request['training_result']['sha256']
            and result.get('state') == 'complete' and result.get('completed_updates') == 3000 and result.get('additional_completed_updates') == 700
            and result.get('mining_completed') == 14970 and result.get('prior_mining_completed') == 14970 and result.get('ancestral_mining_completed') == 499 and result.get('source_pre_post_verified') is True
            and result['checkpoint'] == {k: v for k, v in request['checkpoint'].items() if k != 'completed_updates'}
            | {'completed_updates': 3000, 'next_cursor': 3000, 'phase_cursor': 700}, 'clean_final_TRAIN_receipt_required')
    require(request['cohort']['sha256'] == COHORT_SHA, 'fixed_clean157_required')
    cohort = basis.read_json(basis.pinned(request['cohort']))
    inputs = basis.read_json(basis.pinned(request['inputs']))
    require(set(inputs) == {'schema_version', 'role', 'samples'} and inputs['schema_version'] == 1
            and inputs['role'] == 'DEV_INPUTS_ONLY' and len(inputs['samples']) == 157
            and sorted(x['sample_id'] for x in inputs['samples']) == cohort['sample_ids'], 'label_free_clean157_only')
    for row in inputs['samples']:
        require(set(row) == {'sample_id', 'image_path', 'image_sha256', 'decoded_pixel_sha256', 'width', 'height'}
                and Path(row['image_path']).name == row['sample_id']+'.png'
                and (row['width'], row['height']) == (2448, 2048), 'neutral_native_image_required')
    pins = {str(Path(k).resolve(strict=True)): v for k, v in request['source_pins'].items()}
    def sources():
        require(all(basis.digest(k) == v for k, v in pins.items())
                and basis.digest(__file__) == request['worker_sha256'], 'evaluation_source_changed')
    sources()
    from mnc_harness.adapters.rtdetr_worker import install_readonly_guard, decode_tile, global_nms
    from mnc_harness.adapters.rtdetr import fixed_tiles, xyxy
    install_readonly_guard(original)
    # The own project exposes an unrelated egg-info distribution. Its already
    # imported packages keep __path__; metadata discovery must see only CUDA25.
    sys.path[:] = [entry for entry in sys.path if entry != str(PROJECT)]
    sys.path.insert(0, str(original))
    import numpy as np
    import torch, torchvision
    from torchvision.transforms.functional import pil_to_tensor
    from mc_inspection import rtdetr_r18_model as backend
    require(torch.__version__ == '2.9.1+cu128' and torchvision.__version__ == '0.24.1+cu128'
            and torch.cuda.is_available(), 'same_CUDA_runtime_required')
    torch.set_num_threads(4); torch.set_num_interop_threads(1)
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.allow_tf32 = torch.backends.cudnn.allow_tf32 = False
    cp = request['checkpoint']; cp_path = Path(cp['path']).resolve(strict=True)
    with cp_path.open('rb') as handle:
        before = os.fstat(handle.fileno())
        checksum = hashlib.sha256()
        for block in iter(lambda: handle.read(4*1024**2), b''): checksum.update(block)
        require(before.st_size == cp['bytes'] and checksum.hexdigest() == cp['sha256'], 'new_checkpoint_bytes_changed')
        handle.seek(0)
        value = torch.load(handle, map_location='cpu', weights_only=True)
        after = os.fstat(handle.fileno())
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), 'new_checkpoint_FD_changed')
    model, criterion, _ = backend.make_model(torch, official_initializer=False, state=value['model'])
    state_proof = checkpoint_state(torch, np, value, result, plan, model)
    del value, criterion
    origins = basis.loaded_origins(original, pins)
    for parameter in model.parameters(): parameter.requires_grad_(False)
    model.to('cuda').eval()
    cache = out/'raw-cache'; cache.mkdir(exist_ok=False)
    rows, forwards = [], 0
    for row in inputs['samples']:
        if (out/'STOP').exists() or time.monotonic()-began >= 870: break
        image_began = time.monotonic(); raw = []
        with basis.photo(row) as image:
            grid = fixed_tiles(*image.size); require(len(grid) == 30, 'native_grid_changed')
            with torch.inference_mode():
                for index, tile in enumerate(grid):
                    with image.crop(tile) as crop:
                        tensor = pil_to_tensor(crop).float().div_(255).unsqueeze(0).to('cuda')
                    for detected in decode_tile(torch, model(tensor)):
                        box = xyxy(project_box(row, tile, detected['pixels']))
                        raw.append({'bbox': box, 'score': detected['score'], 'model_class': detected['model_class'], 'tile_index': index})
                    forwards += 1
        predicted = {k: row[k] for k in ('sample_id', 'image_sha256', 'width', 'height')}
        predicted.update(detections=global_nms(raw), tile_count=30, error=None, elapsed_seconds=time.monotonic()-image_began)
        basis.atomic_json(cache/(row['sample_id']+'.json'), {'checkpoint_sha256': cp['sha256'],
                          'cohort_sha256': COHORT_SHA, 'policy': POLICY, 'prediction': predicted})
        rows.append(predicted)
        basis.atomic_json(out/'progress.json', {'completed_images': len(rows), 'expected_images': 157,
                          'forwards': forwards, 'elapsed_seconds': time.monotonic()-began})
    sources()
    final_origins = basis.loaded_origins(original, pins)
    require(all(final_origins.get(k) == v for k, v in origins.items()), 'loaded_origin_changed')
    complete = len(rows) == 157 and forwards == 4710
    answer = {'schema_version': 1, 'run_id': request['run_id'], 'worker_sha256': request['worker_sha256'],
              'checkpoint_sha256': cp['sha256'], 'cohort_sha256': COHORT_SHA, 'policy': POLICY,
              'checkpoint_state_verified': state_proof, 'device': 'cuda', 'source_labels_supplied_to_model': False,
              'runtime_versions': {'torch': torch.__version__, 'torchvision': torchvision.__version__},
              'samples': rows, 'complete': complete, 'forwards': forwards, 'source_pre_post_verified': True,
              'loaded_source_origins': final_origins, 'owner': owner,
              'CPU_GPU_hardware_equivalence_measured': False, 'elapsed_seconds': time.monotonic()-began,
              'cuda_peak_allocated_bytes': torch.cuda.max_memory_allocated(),
              'cuda_peak_reserved_bytes': torch.cuda.max_memory_reserved()}
    basis.atomic_json(out/'result.json', answer)
    return complete


if __name__ == '__main__':
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--manifest', required=True)
    args = parser.parse_args()
    try: sys.exit(0 if run(Path(args.manifest).resolve(strict=True)) else 2)
    except Exception as error:
        # No logs/stdout are needed to diagnose a pre-model bootstrap failure.
        import hashlib
        target = Path.cwd()/'failure.json'
        if Path.cwd().is_relative_to(PROJECT/'runtime'):
            target.write_text(json.dumps({'error_type': type(error).__name__, 'message': str(error)[:512],
                              'elapsed_seconds': time.monotonic()-started}, ensure_ascii=False), encoding='utf-8')
        sys.exit(1)
