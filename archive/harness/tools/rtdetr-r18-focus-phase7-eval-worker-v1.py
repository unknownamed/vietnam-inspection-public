"""One selected R18 phase7 checkpoint, unchanged policy, label-free clean157.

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


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def positive_support_state(value, plan, phase):
    """Check only new200 supports against the already qualified, pinned175 pool."""
    pool = value['positive_support_pool']; expected = plan['sampling']['positive']
    pool_sha = canonical_sha(pool)
    prior = plan['initialization']['prior_qualified_fullstate_proof']['state_proof']
    require(type(pool) is list and len(pool) == 175
            and value['positive_support_pool_sha256'] == expected['support_pool_sha256']
            == prior['positive_support_pool_sha256'] == pool_sha
            and value['positive_support_pool_passes'] is None
            and value['positive_support_pool_phase_ordinal_starts_at'] == 550
            and Counter(x['support_kind'] for x in pool) == {'grid_positive': 119, 'full_anchor': 56}
            and len({x['support_id'] for x in pool}) == 175, 'qualified175_support_pool_required')
    counts = Counter()
    for step, row in enumerate(phase):
        cycle, slot = divmod(step, 4)
        kind = ('positive', 'hard_negative', 'positive', 'uniform_normal')[slot]
        require(row['step'] == 3401+step and row['phase_step'] == step+1
                and row['kind'] == kind, 'phase7_exposure_cursor_invalid')
        if kind == 'positive':
            ordinal = 550+2*cycle+(slot == 2); support = pool[ordinal % 175]
            counts[support['support_kind']] += 1
            require(row['positive_support_ordinal'] == ordinal
                    and row['positive_support_pool_index'] == ordinal % 175
                    and row['absolute_positive_ordinal'] == row['sampling_ordinal'] == 850+ordinal
                    and row['positive_support_id'] == support['support_id']
                    and row['positive_support_kind'] == support['support_kind']
                    and all(row[k] == support[k] for k in ('sample_id', 'crop', 'target_id', 'source_GT_retained_area_fractions'))
                    and row['all_source_box_indices'] == [r['source_box_index'] for r in support['source_GT_retained_area_fractions']]
                    and row['selected_target_retained_fraction'] == (1. if support['support_kind'] == 'full_anchor' else None)
                    and row['hard_pool_generation_ordinal'] is None, 'continuous_support550_to749_required')
        else:
            require(all(row[k] is None for k in ('positive_support_ordinal', 'positive_support_pool_index',
                    'absolute_positive_ordinal', 'positive_support_id', 'positive_support_kind', 'target_id'))
                    and row['all_source_box_indices'] == row['source_GT_retained_area_fractions'] == []
                    and row['sampling_ordinal'] == (1100+cycle if kind == 'hard_negative' else 900+cycle)
                    and row['hard_pool_generation_ordinal'] == (425+cycle if kind == 'hard_negative' else None),
                    'phase7_normal_cursors_invalid')
    require(sum(counts.values()) == 200 and len({x['positive_support_id'] for x in phase
            if x['kind'] == 'positive'}) == 175, 'exact200_continuous_positive_visits_required')
    return {'positive_support_pool_count': 175,
            'positive_support_pool_counts': {'grid_positive': 119, 'full_anchor': 56},
            'positive_support_pool_sha256': pool_sha, 'positive_support_pool_passes': None,
            'positive_support_pool_phase_ordinal_starts_at': 550,
            'phase_positive_support_counts': dict(counts),
            'original_GT_reference_bounds_verified': prior['original_GT_reference_bounds_verified'],
            'original_GT_reference_bounds_proof_reused': True}


def uniform_background_state(value, plan, prior, phase):
    """Match the pre-result100 pairs; no mining, TRAIN pixels or oldCP loading."""
    spec = plan['sampling']['uniform_normal']['predeclared_cohort']
    path = Path(spec['path']).resolve(strict=True)
    require(path.is_relative_to(PROJECT/'qa-output') and path.is_file() and not path.is_symlink()
            and 0 < path.stat().st_size == spec['bytes'] <= 1024**2, 'bounded_uniform_cohort_required')
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == spec['sha256'], 'predeclared_uniform_cohort_changed')
    document = json.loads(raw); selected = document['selected_pairs']
    prior_seen = {(x['sample_id'], tuple(x['crop'])) for x in prior
                  if x['kind'] in ('hard_negative', 'uniform_normal')}
    canonical = [{'sample_id': identity, 'crop': list(crop)} for identity, crop in sorted(prior_seen)]
    require(len(prior_seen) == document['source_reconstructed_prior_seen']['distinct_normal_photo_crop_pairs']
            and canonical_sha(canonical) == document['source_reconstructed_prior_seen']['canonical_pairs_sha256']
            and len(selected) == 100 and canonical_sha(selected) == document['selected_pairs_canonical_sha256'],
            'qualified3400_seen_pairs_and_fixed100_required')
    grid = [(x, y, x+512, y+512) for y in (0, 410, 820, 1230, 1536)
            for x in (0, 410, 820, 1230, 1640, 1936)]
    uniforms = [x for x in phase if x['kind'] == 'uniform_normal']
    require(len(uniforms) == 100 and len({x['sample_id'] for x in selected}) == 100
            and value['uniform_background_cohort'] == spec
            and value['uniform_background_cohort_verified_before_updates'] is True
            and value['uniform_crop_selection'] == 'first_cyclic_native_grid_not_previously_gradient_seen_v1',
            'predeclared_gradient_new_uniform_stream_required')
    require(all((x['sample_id'], tuple(x['crop'])) in prior_seen
                for x in phase if x['kind'] == 'hard_negative'),
            'reused_hard100_pairs_must_already_be_gradient_seen')
    normal_ids = {identity for identity, _ in prior_seen}
    new_seen = set()
    for index, (entry, row) in enumerate(zip(selected, uniforms)):
        require(set(entry) == {'sample_id', 'crop', 'tile_index', 'absolute_uniform_ordinal'}
                and entry['absolute_uniform_ordinal'] == row['sampling_ordinal'] == 900+index
                and type(entry['tile_index']) is int and 0 <= entry['tile_index'] < 30
                and tuple(entry['crop']) == grid[entry['tile_index']]
                and row['sample_id'] == entry['sample_id'] and row['crop'] == entry['crop']
                and entry['sample_id'] in normal_ids
                and row['uniform_grid_tile_index'] == entry['tile_index']
                and row['uniform_crop_selection'] == value['uniform_crop_selection']
                and row['uniform_was_previously_gradient_seen'] is False, 'exact_predeclared_U100_required')
        pair = (entry['sample_id'], tuple(entry['crop']))
        require(pair not in prior_seen and pair not in new_seen, 'uniform_pair_already_gradient_seen')
        new_seen.add(pair)
    return {'uniform_background_cohort_sha256': spec['sha256'],
            'uniform_background_selected_pairs_sha256': document['selected_pairs_canonical_sha256'],
            'prior_normal_gradient_unique_pairs': len(prior_seen),
            'phase_uniform_gradient_new_pairs': len(new_seen),
            'uniform_cohort_matches_actual_exposure': True,
            'prior_seen_derived_from_loaded3400_exposure_slice': True,
            'mining_exposure_is_not_gradient_new_data_claim': True}


def checkpoint_history(value, result, plan):
    """Validate only new400 and reuse the qualified3400 proof, oneCP load total."""
    inherited = plan['initialization']; qualified = inherited['prior_qualified_fullstate_proof']
    proof = qualified['state_proof']
    require(qualified['checkpoint_sha256'] == inherited['checkpoint']['sha256']
            and proof['completed_updates'] == proof['exposures'] == 3400
            and proof['RNG_load_verified'] is True and proof['optimizer_RNG_inherited'] is True
            and proof['native_anchor_cache_verified'] is True, 'qualified_prior3400_proof_required')
    require(value.get('state') == 'complete'
            and value.get('completed_updates') == value.get('next_cursor') == 3800
            and value.get('phase_cursor') == 400 and value.get('run_id') == result['run_id']
            and value.get('plan_sha256') == result['plan_sha256']
            and value.get('worker_sha256') == result['worker_sha256']
            and value.get('phase_id') == 'r18-focus-surface-phase7-v1'
            and value.get('seed') == 42 and value.get('optimizer_RNG_inherited') is True
            and value.get('inherited_GPU_updates') == 3400
            and value.get('optimizer_RNG_restore_verified_before_mining') is True
            and value.get('optimizer_RNG_restore_verified_before_updates') is True,
            'complete3800_training_state_required')
    history = value['prior_phase_history']
    require(value['prior_checkpoint']['sha256'] == value['initial_checkpoint_sha256'] == inherited['checkpoint']['sha256']
            and value['prior_phase_metadata']['worker_sha256'] == inherited['prior_worker']['sha256']
            and value['prior_phase_metadata']['plan_sha256'] == inherited['prior_plan']['sha256']
            and value['prior_phase_metadata']['run_id'] == Path(inherited['checkpoint']['path']).parent.name
            and value['training_trajectory_id'] == inherited['training_trajectory_id'] == '00000000-0000-4000-8000-413a95ef7bb8'
            and history['phase_id'] == 'r18-focus-surface-phase6-v1'
            and isinstance(history['prior_phase_history'], dict)
            and value['historical_cost_preserved'] == plan['historical_cost_preserved'],
            'retained3400_training_lineage_changed')
    exposures, phase = value['exposures'], value['phase_exposures']; prior = exposures[:3400]
    require(len(exposures) == 3800 and len(prior) == 3400 and len(phase) == 400
            and phase == exposures[3400:] and prior[0]['step'] == 1 and prior[-1]['step'] == 3400
            and Counter(x['kind'] for x in prior) == value['prior_kind_counts']
            == {'positive': 1400, 'hard_negative': 1100, 'uniform_normal': 900}
            and Counter(x['kind'] for x in phase) == {'positive': 200, 'hard_negative': 100, 'uniform_normal': 100}
            and value['new_mining_forwards'] == 0 and value['reused_mining_forwards'] == 14970
            and len(value['mining']) == len(value['prior_mining']) == 14970
            and len(value['ancestral_mining']) == 499
            and value['mining_model_checkpoint_sha256'] == inherited['mining_backbone_checkpoint_sha256']
            and value['prior_mining_model_checkpoint_sha256'] == inherited['prior_mining_backbone_checkpoint_sha256'],
            'new400_and_preserved_mining_counts_required')
    support = positive_support_state(value, plan, phase)
    background = uniform_background_state(value, plan, prior, phase)
    transition = value['learning_rate_transition']; expected = plan['learning_rate_transition']
    require(transition == result['learning_rate_transition']
            and all(transition.get(k) == expected[k] for k in ('factor', 'after_optimizer_restore',
                'preserve_moments_steps_RNG', 'inherited_head_learning_rate', 'inherited_backbone_learning_rate'))
            and transition['factor'] == .1 and transition['after_optimizer_restore'] is True
            and transition['preserve_moments_steps_RNG'] is True
            and transition['inherited_head_learning_rate'] == 2e-5
            and transition['inherited_backbone_learning_rate'] == 4e-6
            and all(transition.get(k) is True for k in ('applied_exactly_once_from_inherited_learning_rates',
                'optimizer_state_object_identity_preserved', 'optimizer_step_and_moment_object_identity_preserved',
                'parameters_and_non_lr_group_fields_preserved')),
            'declared_LR_only_transition_report_required')
    return {'completed_updates': 3800, 'exposures': 3800, 'phase_exposures': 400, 'prior_exposures': 3400,
            'mining': 14970, 'prior_mining': 14970, 'ancestral_mining': 499, 'unique_positive_targets': 56,
            'optimizer_RNG_inherited': True, 'optimizer_RNG_restore_verified_before_mining': True,
            'optimizer_RNG_restore_verified_before_updates': True,
            'prior3400_preserved_by_training_lineage': True, 'prior3400_independent_byte_equality_measured': False,
            'prior3400_fullstate_qualification_reused': True,
            'learning_rate_transition': transition, 'learning_rate_transition_report_verified': True,
            'mining_generated_by1700': proof['mining_generated_by1700'],
            'prior_mining_generated_by600': proof['prior_mining_generated_by600'], **support, **background}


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
            key = (4e-7 if name.startswith('backbone.') else 2e-6,
                   0. if name.endswith('.bias') or id(parameter) in norm else 1e-4)
            groups.setdefault(key, []).append(parameter)
    optimizer = torch.optim.AdamW([{'params': p, 'lr': lr, 'weight_decay': decay}
                                  for (lr, decay), p in groups.items()], betas=(.9, .999), eps=1e-8)
    optimizer.load_state_dict(value['optimizer'])
    distribution = Counter()
    transition = proof['learning_rate_transition']
    require(len(transition['groups']) == len(optimizer.param_groups) == len(groups)
            and transition['optimizer_state_entries'] == len(optimizer.state), 'LR_transition_group_count_changed')
    for index, (group, ((lr, decay), parameters)) in enumerate(zip(optimizer.param_groups, groups.items())):
        require(group['lr'] == lr and group['weight_decay'] == decay and group['betas'] == (.9, .999)
                and group['eps'] == 1e-8 and len(group['params']) == len(parameters), 'optimizer_recipe_changed')
        logged = transition['groups'][index]
        previous_lr = 4e-6 if lr == 4e-7 else 2e-5
        require(logged == {'group_index': index, 'learning_rate_before': previous_lr,
                          'learning_rate_after': lr, 'weight_decay': decay}
                and math.isclose(lr, previous_lr*.1, rel_tol=1e-12, abs_tol=0.),
                'actual_group_LR_does_not_match_declared_transition')
        for parameter in parameters:
            state = optimizer.state[parameter]
            require(set(state) == {'step', 'exp_avg', 'exp_avg_sq'}, 'AdamW_state_incomplete')
            step = float(state['step'].item())
            require(math.isfinite(step) and step.is_integer() and 3400 <= step <= 3800, 'AdamW_step_invalid')
            distribution[int(step)] += 1
            for name in ('exp_avg', 'exp_avg_sq'):
                tensor = state[name]
                require(tensor.dtype == parameter.dtype == torch.float32 and tensor.shape == parameter.shape
                        and torch.isfinite(tensor).all().item(), 'AdamW_tensor_invalid')
    require(distribution and max(distribution) == 3800, 'completed_optimizer_boundary_missing')
    random.Random().setstate(value['python_rng'])
    n = value['numpy_rng']
    np.random.RandomState(0).set_state((n[0], n[1].numpy().astype('uint32'), n[2], n[3], n[4]))
    torch.Generator(device='cpu').set_state(value['torch_rng'])
    require(type(value['cuda_rng']) is list and len(value['cuda_rng']) == 1, 'selected_CUDA_RNG_required')
    torch.Generator(device='cuda').set_state(value['cuda_rng'][0])
    del optimizer
    return {**proof, 'AdamW_step_distribution': dict(sorted(distribution.items())), 'RNG_load_verified': True,
            'native_anchor_cache_verified': True, 'optimizer_updates_during_evaluation': 0,
            'actual_reduced_learning_rates_verified': True, 'AdamW_steps_not_reset_below3400': True}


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
            and result.get('state') == 'complete' and result.get('completed_updates') == 3800 and result.get('additional_completed_updates') == 400
            and result.get('mining_completed') == 14970 and result.get('prior_mining_completed') == 14970 and result.get('ancestral_mining_completed') == 499 and result.get('source_pre_post_verified') is True
            and result['checkpoint'] == {k: v for k, v in request['checkpoint'].items() if k != 'completed_updates'}
            | {'completed_updates': 3800, 'next_cursor': 3800, 'phase_cursor': 400}, 'clean_final_TRAIN_receipt_required')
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
