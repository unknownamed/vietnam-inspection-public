"""One internally selected fresh-COCO R18 checkpoint, unchanged policy, label-free clean157.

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


def checkpoint_history(value, result, plan, split, fresh, backend):
    """Qualify this fresh selected200/600 only; old trajectories are not loaded."""
    done = value['completed_updates']
    require(done in (200, 600) and value['next_cursor'] == value['phase_cursor'] == done
            and value['state'] == ('selection_snapshot' if done == 200 else 'complete')
            and value['snapshot_purpose'] == 'internal_selection_candidate'
            and value['run_id'] == value['training_trajectory_id'] == result['run_id']
            and value['plan_sha256'] == result['plan_sha256']
            and value['worker_sha256'] == result['worker_sha256']
            and value['train_manifest_sha256'] == result['train_manifest_sha256'],
            'selected_fresh200_or600_state_required')
    require(value['new_run_not_resume'] is True and value['optimizer_RNG_inherited'] is False
            and value['fresh_optimizer'] is True and value['fresh_RNG'] is True
            and value['seed'] == 42 and value['seed_set_before_model_construction'] is True
            and value['initialization_mode'] == 'official_COCO_EMA_nonhead_transfer_fresh_three_class_heads_new_AdamW_RNG'
            and value['previous_learned_model_weights_loaded'] is False and value['inherited_GPU_updates'] == 0
            and value['COCO_class_mapping_not_reused'] is True
            and value['official_initializer'] == plan['initialization']['official_initializer'] == result['official_initializer']
            and value['split'] == plan['split'] == result['split']
            and value['historical_cost_preserved'] == plan['historical_cost_preserved'],
            'separate_fresh_COCO_trajectory_required')
    transfer = value['transfer']
    require(transfer == result['transfer'] and transfer['source'] == 'official_COCO_EMA'
            and transfer['weights_only'] is True
            and transfer['initializer_sha256'] == backend.INITIALIZER_SHA
            == plan['initialization']['official_initializer']['sha256']
            and set(transfer['reset_head_keys']) == backend.HEAD_KEYS and len(transfer['reset_head_keys']) == 9
            and set(transfer['regenerated_spatial_cache_keys']) == backend.CACHE_KEYS
            and transfer['copied_tensor_count'] == len(value['model'])-len(backend.HEAD_KEYS)-len(backend.CACHE_KEYS)
            and transfer['non_head_tensors_equal_after_transfer'] is True
            and transfer['whole_model_BN_conversion_before_load'] is True,
            'strict_COCO_nonhead_transfer_report_required')
    require(value['FIT_counts'] == split['counts']['FIT']
            == {'samples': 435, 'positive': 35, 'normal': 400, 'original_GT_boxes': 46}
            and value['INTERNAL_VAL_counts'] == split['counts']['INTERNAL_VAL']
            == {'samples': 107, 'positive': 8, 'normal': 99, 'original_GT_boxes': 10}
            and value['split_exposure_limits'] == split['exposure_limits'], 'original_TRAIN_internal_roles_changed')
    fit, val = set(split['fit_sample_ids']), set(split['internal_val_sample_ids'])
    require(len(fit) == 435 and len(val) == 107 and fit.isdisjoint(val), 'disjoint_FIT_internal_VAL_required')
    exposures = value['exposures']
    require(len(exposures) == value['micro_exposure_count'] == 2*done
            and value['sampling_next_pair_ordinal'] == done
            and Counter(row['kind'] for row in exposures) == {'positive': done, 'uniform_normal': done},
            'paired_FIT_gradient_exposure_count_invalid')
    grid = [tuple(crop) for crop in split['native_grid']['crops_xyxy']]
    for index in range(done):
        _, expected_pair = fresh.training_pair(index, split['fit_positive_target_order'], split['fit_normal_photo_order'], grid)
        for micro, expected in enumerate(expected_pair):
            row = exposures[2*index+micro]
            require(row['step'] == index+1 and row['loss_weight'] == .5
                    and all(row.get(key) == item for key, item in expected.items())
                    and row['sample_id'] in fit and row['sample_id'] not in val,
                    'exact_predeclared_FIT_pair_ledger_required')
            crop = row['crop']; refs = row['source_GT_retained_area_fractions']
            require(type(crop) is list and len(crop) == 4 and all(type(c) is int for c in crop)
                    and 0 <= crop[0] < crop[2] <= 2448 and 0 <= crop[1] < crop[3] <= 2048
                    and crop[2]-crop[0] == crop[3]-crop[1] == 512
                    and row['all_source_box_indices'] == [ref['source_box_index'] for ref in refs],
                    'native_crop_and_saved_original_GT_references_required')
            if micro == 0:
                require(refs and any(ref['source_box_index'] == expected['anchor_source_box_index']
                        and ref['full_original_box_retained'] is True and math.isclose(ref['fraction'], 1., abs_tol=1e-12)
                        for ref in refs)
                        and all(type(ref['source_box_index']) is int and ref['source_box_index'] >= 0
                            and math.isfinite(ref['fraction']) and 0 < ref['fraction'] <= 1+1e-9 for ref in refs),
                        'full_original_anchor_retention_reference_required')
            else:
                require(refs == row['all_source_box_indices'] == [], 'normal_pair_must_have_no_GT')
    return {'completed_updates': done, 'exposures': 2*done, 'optimizer_updates': done,
            'FIT_positive_exposures': done, 'FIT_normal_exposures': done,
            'selected_only_by_internal200_and600': True, 'new_run_not_resume': True,
            'optimizer_RNG_inherited': False, 'fresh_optimizer': True, 'fresh_RNG': True,
            'seed_set_before_model_construction': True, 'previous_learned_model_weights_loaded': False,
            'official_initializer_sha256': transfer['initializer_sha256'], 'COCO_reset_head_count': 9,
            'COCO_class_mapping_not_reused': True, 'COCO_non_head_transfer_proof_reused_from_TRAIN': True,
            'split_sha256': plan['split']['sha256'], 'INTERNAL_VAL_has_no_gradient_exposure': True,
            'snapshot_purpose': value['snapshot_purpose'], 'old_trajectory_checkpoint_loads': 0,
            'fresh_training_trajectory_id': result['run_id']}


def checkpoint_state(torch, np, value, result, plan, model, split, fresh, backend):
    proof = checkpoint_history(value, result, plan, split, fresh, backend)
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
    groups = {}; rates = fresh.learning_rates(proof['completed_updates']-1)
    for name, parameter in model.named_parameters():
        if name.startswith(('encoder.', 'decoder.', 'backbone.res_layers.3.')):
            key = (rates['backbone_learning_rate'] if name.startswith('backbone.') else rates['head_learning_rate'],
                   0. if name.endswith('.bias') or id(parameter) in norm else 1e-4)
            groups.setdefault(key, []).append(parameter)
    optimizer = torch.optim.AdamW([{'params': p, 'lr': lr, 'weight_decay': decay}
                                  for (lr, decay), p in groups.items()], betas=(.9, .999), eps=1e-8)
    optimizer.load_state_dict(value['optimizer'])
    distribution = Counter()
    require(len(optimizer.param_groups) == len(groups), 'fresh_optimizer_group_count_changed')
    for group, ((lr, decay), parameters) in zip(optimizer.param_groups, groups.items()):
        require(group['lr'] == lr and group['weight_decay'] == decay and group['betas'] == (.9, .999)
                and group['eps'] == 1e-8 and len(group['params']) == len(parameters), 'fresh_optimizer_recipe_changed')
        for parameter in parameters:
            state = optimizer.state[parameter]
            require(set(state) == {'step', 'exp_avg', 'exp_avg_sq'}, 'AdamW_state_incomplete')
            step = float(state['step'].item())
            require(math.isfinite(step) and step.is_integer() and 0 < step <= proof['completed_updates'], 'AdamW_step_invalid')
            distribution[int(step)] += 1
            for name in ('exp_avg', 'exp_avg_sq'):
                tensor = state[name]
                require(tensor.dtype == parameter.dtype == torch.float32 and tensor.shape == parameter.shape
                        and torch.isfinite(tensor).all().item(), 'AdamW_tensor_invalid')
    require(distribution and max(distribution) == proof['completed_updates'], 'completed_optimizer_boundary_missing')
    random.Random().setstate(value['python_rng'])
    n = value['numpy_rng']
    np.random.RandomState(0).set_state((n[0], n[1].numpy().astype('uint32'), n[2], n[3], n[4]))
    torch.Generator(device='cpu').set_state(value['torch_rng'])
    require(type(value['cuda_rng']) is list and len(value['cuda_rng']) == 1, 'selected_CUDA_RNG_required')
    torch.Generator(device='cuda').set_state(value['cuda_rng'][0])
    del optimizer
    return {**proof, 'AdamW_step_distribution': dict(sorted(distribution.items())), 'RNG_load_verified': True,
            'native_anchor_cache_verified': True, 'optimizer_updates_during_evaluation': 0,
            'current_fresh_learning_rate_schedule_verified': True, 'current_learning_rates': rates}


def run(path):
    began = time.monotonic()
    request = json.loads(Path(path).read_text('utf-8'))
    basis = load_basis(request['basis'])
    require(set(request) == {'schema_version', 'run_id', 'worker_sha256', 'basis', 'plan', 'training_report',
            'training_result', 'training_qualification', 'fresh_training_worker', 'split', 'checkpoint', 'inputs', 'cohort', 'policy', 'original_project_root',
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
    plan = basis.read_json(basis.pinned(request['plan']))
    fresh = load_basis(request['fresh_training_worker'])
    split = basis.read_json(basis.pinned(request['split']))
    require(plan['plan_id'] == 'r18-fresh-coco-v1' and plan['new_run'] is True
            and request['split'] == plan['split'], 'reviewed_fresh_recipe_and_split_required')
    report = basis.read_json(basis.pinned(request['training_report']))
    result = basis.read_json(basis.pinned(request['training_result']))
    qualification = None
    if request['training_qualification'] is not None:
        qualification = basis.read_json(basis.pinned(request['training_qualification']))
        require(qualification.get('schema_version') == 1
                and qualification.get('state') == 'complete_training_scoped_source_closure_recovered'
                and qualification.get('source_pre_post_verified') is True
                and qualification.get('extra_source_pins_verified') is True
                and qualification['raw_training_report'] == request['training_report']
                and qualification['raw_training_result'] == request['training_result'],
                'bound_Root_scoped_source_closure_qualification_required')
        extra = qualification['extra_source_pins']
        required = {str((PROJECT/path).resolve()) for path in ('mnc_harness/comparison.py',
                    'mnc_harness/development_data.py', 'mnc_harness/evaluation.py', 'mnc_harness/contracts.py')}
        require(set(extra) == required and all(request['source_pins'].get(path) == pin for path, pin in extra.items()),
                'retained_four_source_pins_required_in_evaluation')
        failure = qualification['bootstrap_failure']
        require(failure == report.get('bootstrap-failure.json')
                and Path(failure['path']).resolve() == Path(report['cwd'])/'bootstrap-failure.json',
                'original_bootstrap_failure_required')
        boot = basis.read_json(basis.pinned(failure))
        require(boot.get('error_type') == 'ValueError'
                and boot.get('error_message') == 'loaded_source_origin_or_pin_changed',
                'only_exact_source_closure_failure_recoverable')
    terminal_ok = (report.get('exit_code') == 0 if qualification is None
                   else report.get('exit_code') == 1 and report.get('state') == 'worker_failed_retained')
    completion_ok = (result.get('state') == 'complete' and result.get('error_type') is None
                     and result.get('source_pre_post_verified') is True
                     and result.get('selection_after_both_complete') is True if qualification is None
                     else result.get('state') == 'failed' and result.get('error_type') == 'ValueError'
                     and result.get('source_pre_post_verified') is False
                     and result.get('selected_checkpoint') is None
                     and result.get('selection_after_both_complete') is False)
    selected = result['selected_checkpoint'] if qualification is None else qualification['selected_checkpoint']
    expected_checkpoint = {**request['checkpoint'], 'next_cursor': request['checkpoint']['completed_updates']}
    validations = result['internal_validations']
    require(type(validations) is list and [entry['completed_updates'] for entry in validations] == [200, 600]
            and all(entry['complete'] is True and entry['forwards'] == entry['forward_attempts'] == 3210
                    and entry['RNG_preserved'] is True and entry['model_training_flags_restored'] is True
                    for entry in validations)
            and selected == max(validations, key=lambda entry: entry['selection_key'])['checkpoint'],
            'both_complete_internal_validations_and_fixed_selection_required')
    require(terminal_ok and completion_ok and report.get('cleanup_verified') is True
            and report.get('remaining_processes') == 0 and report.get('gpu_cleanup_verified') is True
            and report.get('source_pins_after_unchanged') is True and report['run_id'] == result['run_id']
            and report['result.json']['sha256'] == request['training_result']['sha256']
            and result['plan_sha256'] == request['plan']['sha256']
            and result['worker_sha256'] == request['fresh_training_worker']['sha256']
            and result.get('completed_updates') == 600
            and result.get('training_exposures') == result.get('completed_forwards') == result.get('forward_attempts') == 1200
            and result.get('internal_validation_completed_forwards') == result.get('internal_validation_forward_attempts') == 6420
            and selected == expected_checkpoint, 'clean_final_FIT_and_selected_snapshot_required')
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
        if request['training_qualification'] is not None:
            require(basis.digest(request['training_qualification']['path']) == request['training_qualification']['sha256'],
                    'scoped_training_qualification_changed')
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
    state_proof = checkpoint_state(torch, np, value, result, plan, model, split, fresh, backend)
    state_proof['training_qualification'] = request['training_qualification']
    state_proof['raw_training_failure_preserved'] = qualification is not None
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
