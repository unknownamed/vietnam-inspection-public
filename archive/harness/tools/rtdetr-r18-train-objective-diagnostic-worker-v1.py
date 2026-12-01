"""Fixed TRAIN-only objective probes; no optimizer, mining, DEV, or weight save.

The parent owns admission and Windows Job cleanup. Each qualified checkpoint is
loaded once; old full-state audits are reused rather than replayed here.
"""
from __future__ import annotations
import argparse
from collections import Counter
import gc
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time

PROJECT = Path(__file__).resolve().parents[1]
COHORT_SHA = 'a08ecacf756d89763b1ee71813632cb10dadb6def785227c05527523831be99c'
CP_SHA = {1000: '35bdcda122e0d332d4cf641239d3c3c43e13c48fc01a413734238f3fdc444f42',
          3000: 'c558764f037dd0369370ef9813022d05949338a0a27b5f93a725afb253d8ae8d'}
TRAJECTORY = '00000000-0000-4000-8000-413a95ef7bb8'


def require(ok, code):
    if not ok:
        raise ValueError('R18_TRAIN_objective_' + code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode()


def load_basis(spec):
    path = Path(spec['path']).resolve(strict=True)
    require(path == PROJECT/'tools/rtdetr-r18-focus-phase5-worker-v1.py'
            and hashlib.sha256(path.read_bytes()).hexdigest() == spec['sha256'], 'fixed_basis_changed')
    definition = importlib.util.spec_from_file_location('r18_objective_reviewed_basis', path)
    module = importlib.util.module_from_spec(definition)
    definition.loader.exec_module(module)
    return module


def query_summary(torch, outputs, target, matcher, box_iou, to_xyxy):
    """Raw 300-query TRAIN geometry, explicitly separate from image scoring."""
    logits, boxes = outputs['pred_logits'][0], outputs['pred_boxes'][0]
    require(tuple(logits.shape) == (300, 3) and tuple(boxes.shape) == (300, 4)
            and torch.isfinite(logits).all().item() and torch.isfinite(boxes).all().item(), 'native_outputs_invalid')
    scores = logits.sigmoid()
    matched = matcher({'pred_logits': outputs['pred_logits'], 'pred_boxes': outputs['pred_boxes']}, [target])['indices'][0]
    query_indices, gt_indices = matched
    assignment = dict(zip(gt_indices.tolist(), query_indices.tolist()))
    used = torch.zeros(300, dtype=torch.bool, device=boxes.device)
    used[query_indices] = True
    flat = int(scores.argmax().item())
    value = {'maximum_class1_score': float(scores[:, 0].max().item()),
             'maximum_all_class_score': float(scores.max().item()), 'top1_class': flat % 3 + 1,
             'maximum_unmatched_class1_score': float(scores[~used, 0].max().item()) if (~used).any().item() else None,
             'matched_original_GT': []}
    if len(target['labels']):
        overlaps = box_iou(to_xyxy(boxes), to_xyxy(target['boxes']))[0]
        require(torch.isfinite(overlaps).all().item(), 'query_IoU_nonfinite')
        for gt in range(len(target['labels'])):
            best = int(overlaps[:, gt].argmax().item()); chosen = assignment[gt]
            value['matched_original_GT'].append({
                'target_index': gt, 'best_IoU': float(overlaps[best, gt].item()),
                'best_IoU_query_class1_score': float(scores[best, 0].item()),
                'Hungarian_query_IoU': float(overlaps[chosen, gt].item()),
                'Hungarian_query_class1_score': float(scores[chosen, 0].item()),
                'Hungarian_query_index': chosen, 'best_IoU_query_index': best})
    return value


def gradient_summary(torch, classification, location, parameters, names):
    """Two autograd traversals; derive total norm and cosine without an update."""
    first = torch.autograd.grad(classification, parameters, retain_graph=True, allow_unused=True)
    second = torch.autograd.grad(location, parameters, allow_unused=True)
    accum = {name: [0., 0., 0.] for name in ('all', 'encoder', 'decoder', 'last_backbone_stage')}
    for name, a, b in zip(names, first, second):
        group = 'last_backbone_stage' if name.startswith('backbone.') else name.split('.')[0]
        for gradient in (a, b):
            require(gradient is None or torch.isfinite(gradient).all().item(), 'gradient_nonfinite')
        aa = float(a.double().square().sum().item()) if a is not None else 0.
        bb = float(b.double().square().sum().item()) if b is not None else 0.
        ab = float((a.double()*b.double()).sum().item()) if a is not None and b is not None else 0.
        for key in ('all', group):
            accum[key][0] += aa; accum[key][1] += bb; accum[key][2] += ab
    result = {}
    for group, (aa, bb, ab) in accum.items():
        norm = math.sqrt(max(0., aa+bb+2*ab))
        result[group] = {'VFL_gradient_norm': math.sqrt(aa), 'location_gradient_norm': math.sqrt(bb),
                         'gradient_dot': ab, 'gradient_cosine': ab/math.sqrt(aa*bb) if aa and bb else None,
                         'total_gradient_norm': norm,
                         'would_clip_scale_at10': min(1., 10./norm) if norm else 1.}
    return result


def run(path):
    began = time.monotonic(); request = json.loads(Path(path).read_text('utf-8'))
    basis = load_basis(request['basis'])
    require(request['schema_version'] == 1 and request['wall_seconds'] == 180, 'fixed_request_required')
    out = Path(request['output_dir']).resolve(strict=True)
    require(out == Path.cwd().resolve() and out.is_relative_to(PROJECT/'runtime')
            and sys.flags.no_site and sys.flags.isolated and sys.dont_write_bytecode
            and os.environ.get('CUDA_VISIBLE_DEVICES') == '0', 'owned_isolated_CWD_required')
    sys.path.insert(0, str(PROJECT)); owner = basis.owner_check(request['owner'])
    site = Path(request['site_packages']).resolve(strict=True)
    original = Path(request['original_project_root']).resolve(strict=True)
    require(site == original/'.venv-rtdetr-r18/Lib/site-packages', 'existing_CUDA_site_required')
    sys.path.insert(0, str(site))
    pins = {str(Path(k).resolve(strict=True)): v for k, v in request['source_pins'].items()}
    def sources():
        require(all(basis.digest(p) == pin for p, pin in pins.items())
                and basis.digest(__file__) == request['worker_sha256'], 'source_closure_changed')
    sources()
    proposal = json.loads(basis.pinned(request['proposal']).read_text('utf-8'))
    cohort = proposal['new_diagnostic']['cohort']
    require(hashlib.sha256(canonical(cohort)).hexdigest() == COHORT_SHA
            and len(cohort) == 32 and len({(e['sample_id'], tuple(e['crop'])) for e in cohort}) == 32
            and Counter(e['group'] for e in cohort) == {'full_anchor': 8, 'native_grid': 8, 'hard_normal': 8, 'uniform_normal': 8}
            and sum(e['gradient_probe'] for e in cohort) == 8, 'predeclared32_required')
    data = json.loads(basis.pinned(request['train_manifest']).read_text('utf-8'))
    rows = basis.validate_rows(data); by_id = {r['sample_id']: r for r in rows}
    from mnc_harness.adapters.rtdetr_worker import install_readonly_guard
    install_readonly_guard(original)
    sys.path[:] = [p for p in sys.path if Path(p).resolve() != PROJECT]
    sys.path.insert(0, str(original))
    from mc_inspection import rtdetr_r18_model as backend, native_v3_geometry as geometry
    import torch
    import torchvision
    from torchvision.transforms.functional import pil_to_tensor
    require(torch.__version__ == '2.9.1+cu128' and torchvision.__version__ == '0.24.1+cu128'
            and torch.cuda.is_available(), 'qualified_CUDA_runtime_changed')
    torch.set_num_threads(4); torch.set_num_interop_threads(1)
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.allow_tf32 = False; torch.backends.cudnn.allow_tf32 = False
    result = {'schema_version': 1, 'run_id': request['run_id'], 'worker_sha256': request['worker_sha256'],
              'owner': owner, 'role': 'TRAIN_only_objective_diagnostic', 'cohort_sha256': COHORT_SHA,
              'checkpoint_models_loaded': 0, 'forward_attempts': 0, 'completed_forwards': 0,
              'autograd_passes': 0, 'optimizer_updates': 0, 'new_mining_forwards': 0,
              'DEV_inputs_or_labels_loaded': False, 'full_old_state_audit_repeated': False,
              'source_pre_post_verified': False, 'complete': False, 'snapshots': [],
              'runtime_versions': {'torch': str(torch.__version__), 'torchvision': str(torchvision.__version__)},
              'diagnostic_seeding': 'torch.fork_rng restores outer state; seed42 resets before every TRAIN probe for both snapshots; not trajectory continuation'}
    def controlled_stop():
        if (out/'STOP').exists() or time.monotonic()-began >= 170:
            raise InterruptedError('diagnostic_controlled_stop')
    def progress():
        basis.atomic_json(out/'progress.json', {k: result[k] for k in ('run_id', 'checkpoint_models_loaded', 'completed_forwards', 'autograd_passes')}
                          | {'elapsed_seconds': time.monotonic()-began})
    error = None
    try:
        for spec in request['checkpoints']:
            controlled_stop(); updates = spec['completed_updates']
            require(updates in CP_SHA and spec['sha256'] == CP_SHA[updates], 'exact_checkpoint_pair_required')
            cp = Path(spec['path']).resolve(strict=True)
            require(cp.is_relative_to(PROJECT/'runtime') and cp.is_file() and not cp.is_symlink()
                    and cp.stat().st_size == spec['bytes'] and basis.digest(cp) == spec['sha256'], 'checkpoint_input_changed')
            with cp.open('rb') as handle:
                before = os.fstat(handle.fileno()); loaded = torch.load(handle, map_location='cpu', weights_only=True)
                after = os.fstat(handle.fileno())
            require((before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
                    and isinstance(loaded, dict) and isinstance(loaded.get('model'), dict)
                    and loaded.get('completed_updates') == loaded.get('next_cursor') == updates
                    and loaded.get('training_trajectory_id') == TRAJECTORY
                    and all(type(loaded.get(k)) is type(v) and loaded[k] == v for k, v in spec['expected_header'].items()),
                    'qualified_checkpoint_header_changed')
            model, criterion, _ = backend.make_model(torch, official_initializer=False, state=loaded['model'])
            from src.zoo.rtdetr.box_ops import box_iou, box_cxcywh_to_xyxy
            del loaded; gc.collect(); model.to('cuda'); criterion.to('cuda')
            require(not any(isinstance(m, torch.nn.BatchNorm2d) for m in model.modules()), 'FrozenBN_required')
            names, parameters = [], []
            for name, parameter in model.named_parameters():
                enabled = name.startswith(('encoder.', 'decoder.', 'backbone.res_layers.3.'))
                parameter.requires_grad_(enabled)
                if enabled: names.append(name); parameters.append(parameter)
            require(sum(p.numel() for p in parameters) == 17258876, 'fixed_trainable_scope_required')
            buffers = {name: value.detach().cpu().clone() for name, value in model.named_buffers()}
            result['checkpoint_models_loaded'] += 1
            snapshot = {'completed_updates': updates, 'checkpoint_sha256': spec['sha256'],
                        'model_loaded_once': True, 'optimizer_or_RNG_restored': False, 'probes': []}
            result['snapshots'].append(snapshot)
            for probe in cohort:
                controlled_stop(); row = by_id[probe['sample_id']]; crop = tuple(probe['crop'])
                clipped = geometry.clip_boxes(basis.source_boxes(row), 'surface', row['width'], row['height'], crop)
                require(len(clipped) == len(probe['GT']) and all(
                    x['source_box_index'] == y['source_box_index'] and all(abs(a-b) <= 1e-7 for a, b in zip(x['box_pixels'], y['box_pixels']))
                    and abs(x['source_retained_area_fraction']-y['retained_fraction']) <= 1e-10
                    for x, y in zip(clipped, probe['GT'])), 'predeclared_original_GT_intersections_changed')
                with basis.photo(row) as image:
                    with image.crop(crop) as tile:
                        image_tensor = pil_to_tensor(tile).float().div_(255).unsqueeze(0).to('cuda')
                target = backend.normalized_targets(torch, clipped, 'cuda')
                observed = {'probe_id': probe['probe_id'], 'group': probe['group'], 'sample_id': probe['sample_id'],
                            'crop': probe['crop'], 'GT': probe['GT'], 'gradient_probe': probe['gradient_probe']}
                model.eval(); criterion.eval()
                with torch.no_grad():
                    result['forward_attempts'] += 1; outputs = model(image_tensor)
                    result['completed_forwards'] += 1
                    observed['eval'] = query_summary(torch, outputs, target, criterion.matcher, box_iou, box_cxcywh_to_xyxy)
                del outputs
                model.train(); criterion.train()
                with torch.random.fork_rng(devices=[0]), torch.set_grad_enabled(probe['gradient_probe']):
                    torch.manual_seed(42)
                    result['forward_attempts'] += 1; outputs = model(image_tensor, [target])
                    result['completed_forwards'] += 1
                    losses = criterion(outputs, [target]); total = sum(losses.values())
                    require(torch.isfinite(total).item() and all(torch.isfinite(v).item() for v in losses.values()), 'nonfinite_loss')
                    classification = sum(v for key, v in losses.items() if key.startswith('loss_vfl'))
                    location = sum(v for key, v in losses.items() if key.startswith(('loss_bbox', 'loss_giou')))
                    require(torch.isclose(total, classification+location, rtol=1e-6, atol=1e-7).item(), 'loss_partition_changed')
                    if not clipped: require(float(location.detach().cpu()) == 0., 'normal_location_loss_nonzero')
                    with torch.no_grad():
                        observed['train'] = query_summary(torch, outputs, target, criterion.matcher, box_iou, box_cxcywh_to_xyxy)
                    observed['loss'] = {'total': float(total.detach().cpu()), 'VFL': float(classification.detach().cpu()),
                                        'weighted_L1_GIoU': float(location.detach().cpu()),
                                        'components': {k: float(v.detach().cpu()) for k, v in losses.items()}}
                    if probe['gradient_probe']:
                        observed['gradients'] = gradient_summary(torch, classification, location, parameters, names)
                        result['autograd_passes'] += 2
                snapshot['probes'].append(observed)
                del outputs, losses, total, classification, location, image_tensor, target
                require(result['completed_forwards'] <= 128 and result['autograd_passes'] <= 32, 'compute_budget_exceeded')
                progress()
            require(all(torch.equal(value, dict(model.named_buffers())[name].detach().cpu()) for name, value in buffers.items()), 'frozen_buffers_changed')
            snapshot['all_model_buffers_unchanged'] = True
            del model, criterion, parameters, buffers; gc.collect(); torch.cuda.empty_cache()
        require([x['completed_updates'] for x in result['snapshots']] == [1000, 3000]
                and all(len(x['probes']) == 32 for x in result['snapshots'])
                and result['completed_forwards'] == 128 and result['autograd_passes'] == 32, 'exact_diagnostic_coverage_required')
        result['complete'] = True
    except BaseException as caught:
        error = caught; result['error_type'] = type(caught).__name__
        result['error_code'] = str(caught)[:200] if isinstance(caught, (ValueError, InterruptedError)) else None
    finally:
        try:
            sources(); result['loaded_source_origins'] = basis.loaded_origins(original, pins)
            result['source_pre_post_verified'] = True
        except BaseException as changed:
            result['source_error_type'] = type(changed).__name__; error = error or changed; result['complete'] = False
        result['elapsed_seconds'] = time.monotonic()-began
        result['cuda_peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
        result['cuda_peak_reserved_bytes'] = torch.cuda.max_memory_reserved()
        result['state'] = 'complete_TRAIN_diagnostic' if result['complete'] and error is None else 'partial_or_failed_TRAIN_diagnostic_retained'
        basis.atomic_json(out/'result.json', result)
    if error is not None: raise error
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--manifest', required=True)
    args = parser.parse_args(argv); result = run(args.manifest)
    print(json.dumps({k: result[k] for k in ('state', 'complete', 'completed_forwards', 'autograd_passes', 'optimizer_updates')}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
