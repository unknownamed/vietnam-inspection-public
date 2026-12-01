"""One saved R18 intermediate1000 checkpoint, unchanged policy, label-free clean157.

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
CHECKPOINT_SHA = '35bdcda122e0d332d4cf641239d3c3c43e13c48fc01a413734238f3fdc444f42'
SIDECAR_SHA = '9010e3219f2a2ad54c2d21ec350488c3588a650f603088db3547eb81ead5fc14'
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


def checkpoint_state(torch, np, value, result, plan, model):
    require(value.get('state') == 'intermediate' and value.get('completed_updates') == value.get('next_cursor') == 1000 and value.get('phase_cursor') == 400
            and value.get('run_id') == result['run_id'] and value.get('plan_sha256') == result['plan_sha256']
            and value.get('worker_sha256') == result['worker_sha256'] and value.get('seed') == 42
            and value.get('optimizer_RNG_inherited') is True and value.get('inherited_GPU_updates') == 600
            and value.get('optimizer_RNG_restore_verified_before_mining') is True, 'saved_intermediate1000_training_state_required')
    inherited = plan['initialization']
    require(value['prior_checkpoint']['sha256'] == inherited['checkpoint']['sha256']
            and value['prior_phase_metadata']['worker_sha256'] == inherited['prior_worker']['sha256']
            and value['prior_phase_metadata']['plan_sha256'] == inherited['prior_plan']['sha256']
            and value['prior_phase_metadata']['run_id'] == value['training_trajectory_id'],
            'retained600_training_lineage_changed')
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
            require(math.isfinite(step) and step.is_integer() and 0 < step <= 1000, 'AdamW_step_invalid')
            distribution[int(step)] += 1
            for name in ('exp_avg', 'exp_avg_sq'):
                tensor = state[name]
                require(tensor.dtype == parameter.dtype == torch.float32 and tensor.shape == parameter.shape
                        and torch.isfinite(tensor).all().item(), 'AdamW_tensor_invalid')
    require(distribution and max(distribution) == 1000, 'completed_optimizer_boundary_missing')
    random.Random().setstate(value['python_rng'])
    n = value['numpy_rng']
    np.random.RandomState(0).set_state((n[0], n[1].numpy().astype('uint32'), n[2], n[3], n[4]))
    torch.Generator(device='cpu').set_state(value['torch_rng'])
    require(type(value['cuda_rng']) is list and len(value['cuda_rng']) == 1, 'selected_CUDA_RNG_required')
    torch.Generator(device='cuda').set_state(value['cuda_rng'][0])
    exposures, mining = value['exposures'], value['mining']
    phase = value['phase_exposures']
    require(len(exposures) == 1000 and len(phase) == 400 and phase == exposures[600:]
            and len(value['prior_mining']) == 499 and len(mining) == 14970
            and len({x['sample_id'] for x in mining}) == 499
            and set(Counter(x['sample_id'] for x in mining).values()) == {30}
            and len({(x['sample_id'], tuple(x['crop'])) for x in mining}) == 14970
            and all(math.isfinite(x['score']) and 0 <= x['score'] <= 1 for x in mining), 'TRAIN_exposure_counts_invalid')
    for index, row in enumerate(exposures):
        expected_kind = (('positive', 'hard_negative', 'uniform_normal')[index % 3] if index < 600
                         else ('positive', 'hard_negative', 'uniform_normal', 'hard_negative')[(index-600) % 4])
        require(row['step'] == index+1 and row['kind'] == expected_kind
                and len(row['sample_id']) == 64 and len(row['crop']) == 4, 'TRAIN_exposure_cursor_invalid')
        if index >= 600:
            require(row.get('phase_step') == index-599, 'phase2_exposure_cursor_invalid')
        require((row['target_id'] is not None) == (expected_kind == 'positive'), 'TRAIN_target_exposure_invalid')
    require(len({x['target_id'] for x in phase if x['target_id']}) == 56
            and Counter(x['kind'] for x in phase) == {'positive': 100, 'hard_negative': 200, 'uniform_normal': 100},
            'phase2_positive_and_negative_coverage_invalid')
    del optimizer
    return {'completed_updates': 1000, 'exposures': 1000, 'phase_exposures': 400, 'prior_exposures': 600,
            'mining': 14970, 'prior_mining': 499, 'unique_positive_targets': 56,
            'optimizer_RNG_inherited': True, 'optimizer_RNG_restore_verified_before_mining': True,
            'prior600_preserved_by_training_lineage': True, 'prior600_independent_byte_equality_measured': False,
            'AdamW_step_distribution': dict(sorted(distribution.items())), 'RNG_load_verified': True,
            'native_anchor_cache_verified': True, 'optimizer_updates_during_evaluation': 0, 'snapshot_state': 'intermediate',
            'final_TRAIN_tip_preserved': 1400}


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
            and result.get('state') == 'complete' and result.get('completed_updates') == 1400 and result.get('additional_completed_updates') == 800
            and result.get('mining_completed') == 14970 and result.get('prior_mining_completed') == 499 and result.get('source_pre_post_verified') is True
            and result['checkpoint']['completed_updates'] == result['checkpoint']['next_cursor'] == 1400
            and result['checkpoint']['phase_cursor'] == 800
            and Path(result['checkpoint']['path']).name == 'checkpoint-step001400.pt'
            and Path(result['checkpoint']['path']).parent == Path(request['checkpoint']['path']).parent
            and Path(request['checkpoint']['path']).parent.name == result['run_id']
            and Path(request['checkpoint']['path']).name == 'checkpoint-step001000.pt'
            and request['checkpoint']['sha256'] == CHECKPOINT_SHA and request['checkpoint']['bytes'] == 221135059
            and request['checkpoint']['completed_updates'] == 1000 and request['checkpoint']['phase_cursor'] == 400,
            'clean_final_TRAIN_receipt_and_saved1000_required')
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
    side = basis.read_json(basis.pinned({'path': str(cp_path.with_suffix('.json')), 'sha256': SIDECAR_SHA}))
    require(all(side.get(k) == v for k, v in cp.items()) and side.get('next_cursor') == 1000
            and side.get('state') == 'intermediate' and side.get('run_id') == result['run_id']
            and side.get('training_exposures') == 1000 and side.get('phase_training_exposures') == 400
            and side.get('optimizer_RNG_saved') is True, 'saved1000_sidecar_changed')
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
