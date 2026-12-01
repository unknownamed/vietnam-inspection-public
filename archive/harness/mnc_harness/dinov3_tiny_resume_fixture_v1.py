"""Opt-in CPU-only synthetic proof of the fixed DINO head resume path.

Stage this as src/algorithm.py together with the pinned mnc_harness package,
head, and typed-byte utility in the existing verified WSL fit boundary. Import
is inert. This fixture has no pretrained weights, real images, or L/7B claim.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import importlib
import json
import os
from pathlib import Path
import random

PURPOSE = 'reviewed_DINO_FPN_FCOS_tiny_CPU_resume_fixture_v1'
FIXTURE_ID = 'fixture_only_not_L_or_7B_resume_v1'
HEAD_PIN = ('dinov3_detection_candidate.py', '8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62')
TYPED_PIN = ('dfine_checkpoint_migration.py', 'dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de')
PACKAGE_PIN = ('__init__.py', '77372cdb1edaaf7e62ef46d5878ae7679b3c2362545fb6309cb6abc71c9ce520')
SENTINEL = b'explicit_tiny_CPU_fixture_not_a_real_photo'


def require(ok, code):
    if ok is not True:
        raise ValueError('dinov3_tiny_resume_' + code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def synthetic_phases():
    """Twelve declared synthetic epochs; two completed accumulations each."""
    positive = hashlib.sha256(b'resume_fixture_positive_not_real_sample').hexdigest()
    normal = hashlib.sha256(b'resume_fixture_normal_not_real_sample').hexdigest()
    return [[{'sample_id': positive if index % 2 == 0 else normal,
              'targets': [[16., 16., 48., 48.]] if index % 2 == 0 else [],
              'synthetic_epoch': epoch, 'synthetic_visit': index}
             for index in range(16)] for epoch in range(12)]


def _verified_head():
    package = importlib.import_module('mnc_harness')
    folder = Path(package.__file__).resolve().parent
    for name, expected in (PACKAGE_PIN, HEAD_PIN, TYPED_PIN):
        path = folder / name
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, 'staged_source_changed')
    head = importlib.import_module('mnc_harness.dinov3_detection_candidate')
    require(Path(head.__file__).resolve() == folder / HEAD_PIN[0], 'head_import_changed')
    # Its exact relative import and typed-byte implementation are exercised.
    return head


def _backbone_fingerprint(encoder, head, torch):
    h = hashlib.sha256()
    count, size = 0, 0
    for name, tensor in sorted(encoder.state_dict().items()):
        require(tensor.device.type == 'cpu', 'CPU_backbone_required')
        header = head.canonical({'name': name, 'shape': list(tensor.shape), 'dtype': str(tensor.dtype)})
        raw = tensor.detach().contiguous().view(torch.uint8).numpy().tobytes()
        h.update(str(len(header)).encode() + b':' + header)
        h.update(str(len(raw)).encode() + b':' + raw)
        count += 1; size += len(raw)
    return {'sha256': h.hexdigest(), 'tensor_count': count, 'tensor_bytes': size,
            'algorithm': 'named_typed_generated_tiny_backbone_bytes_v1'}


def _capture(torch, head, model, optimizer, evidence, positive_ids, cursor, schedule):
    state = {'schema_version': 1, 'purpose': 'DINOv3_supervised_head_training_resume_v1',
             'candidate_id': FIXTURE_ID, 'proposal_recipe_sha256': head.RECIPE_SHA,
             'backbone_sha256': model._dinov3_backbone_sha256, 'schedule_sha256': schedule,
             'held_out_fold': None, 'next_cursor': deepcopy(cursor),
             'head': head._cpu_tree(head.head_state(model), torch),
             'optimizer': head._cpu_tree(optimizer.state_dict(), torch),
             'python_rng': random.getstate(), 'torch_rng': torch.get_rng_state().clone(),
             'cuda_rng': [], 'evidence': deepcopy(evidence), 'positive_images': sorted(positive_ids),
             'gradients_pending': False}
    state['state_fingerprint'] = head._resume_fingerprint(state, torch, lambda: None)
    return state


def _update(torch, head, model, optimizer, evidence, positive_ids, visits, image):
    """Actual AdamW update over eight synthetic positive/normal microbatches."""
    params = [p for p in model.parameters() if p.requires_grad]
    optimizer.zero_grad(set_to_none=True)
    lr = head.learning_rate(evidence['optimizer_steps'], total=24, warmup=2)
    for group in optimizer.param_groups:
        group['lr'] = lr
    observations = []
    regression_seen = False
    model.train()
    for visit in visits:
        # Both saved RNGs affect this update; restoring only the head is insufficient.
        py_value = random.random()
        torch_value = float(torch.rand((), dtype=torch.float32))
        actual_image = (image * (.9 + .05 * py_value) + .01 * torch_value).clamp(0., 1.)
        boxes = torch.tensor(visit['targets'], dtype=torch.float32).reshape(-1, 4)
        target = {'boxes': boxes, 'labels': torch.zeros((len(visit['targets']),), dtype=torch.int64)}
        losses = model([actual_image], [target])
        require(type(losses) is dict and set(losses) == {'classification', 'bbox_regression', 'bbox_ctrness'}
                and all(v.dtype == torch.float32 and bool(torch.isfinite(v).all()) for v in losses.values()),
                'finite_FP32_actual_losses_required')
        regression = float(losses['bbox_regression'].detach())
        if visit['targets']:
            require(regression > 0 and float(losses['bbox_ctrness'].detach()) > 0, 'positive_actual_regression_required')
        (sum(losses.values()) / len(visits)).backward()
        evidence['tile_forwards'] += 1
        if visit['targets']:
            positive_ids.add(visit['sample_id'])
            evidence['positive_target_forwards'] += 1
            evidence['positive_bbox_rows'] += len(visit['targets'])
            evidence['positive_nonzero_regression_backward_microbatches'] += 1
            regression_seen = True
        observations.append({'positive': bool(visit['targets']), 'python_draw': py_value, 'torch_draw': torch_value,
                             'losses': {k: float(v.detach()) for k, v in losses.items()}})
    require(all(p.grad is None or p.grad.dtype == torch.float32 and bool(torch.isfinite(p.grad).all()) for p in params),
            'finite_FP32_actual_gradients_required')
    norm = float(torch.nn.utils.clip_grad_norm_(params, 1., error_if_nonfinite=True))
    require(norm > 0, 'positive_head_gradient_norm_required')
    optimizer.step(); optimizer.zero_grad(set_to_none=True)
    evidence['optimizer_steps'] += 1
    if regression_seen:
        evidence['optimizer_steps_with_positive_nonzero_regression'] += 1
    return {'microbatches': observations, 'gradient_norm_before_clip': norm, 'learning_rate': lr}


def fit(samples, output_dir, config):
    """Existing CPU fit interface. The caller alone qualifies OS containment."""
    require(config == {'purpose': PURPOSE, '_readonly_assets': {}}, 'explicit_fixture_config_required')
    sentinel = hashlib.sha256(SENTINEL).hexdigest()
    require(len(samples) == 1 and samples[0].get('sample_id') == sentinel
            and samples[0].get('image_sha256') == sentinel and samples[0].get('width') == 1
            and samples[0].get('height') == 1 and samples[0].get('boxes') == []
            and samples[0].get('is_defect') is False, 'synthetic_sentinel_only_required')
    head = _verified_head()
    import torch
    import torchvision
    import transformers
    require(torch.__version__ == '2.9.1+cpu' and torchvision.__version__ == '0.24.1+cpu'
            and transformers.__version__ == '4.56.0' and not torch.cuda.is_initialized(), 'pinned_CPU_runtime_required')
    output = Path(output_dir).absolute()
    require(output.is_dir(), 'owned_output_directory_required')
    os.chdir(output)
    torch.set_num_threads(2)
    torch.manual_seed(head.SEED + 11); random.seed(head.SEED + 17)
    cfg = transformers.DINOv3ViTConfig(hidden_size=32, intermediate_size=64, num_hidden_layers=4,
                                      num_attention_heads=4, image_size=64, patch_size=16, num_register_tokens=2)
    encoder = transformers.DINOv3ViTModel(cfg)
    initial_encoder = {k: v.detach().cpu().clone() for k, v in encoder.state_dict().items()}
    spec = {'width': 32, 'layers': (0, 1, 2, 3), 'model_id': 'untrained_tiny_fixture', 'revision': 'fixture'}
    model = head._build_model(torch, torchvision, encoder, spec, input_side=64, device='cpu', seed=head.SEED)
    backbone = _backbone_fingerprint(encoder, head, torch)
    model._dinov3_candidate_id = FIXTURE_ID; model._dinov3_backbone_sha256 = backbone['sha256']
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=.0003, weight_decay=.01)
    phases = synthetic_phases(); schedule = head.digest(phases)
    evidence = {'candidate_id': FIXTURE_ID, 'held_out_fold': None, 'proposal_recipe_sha256': head.RECIPE_SHA,
                'optimizer_steps': 0, 'tile_forwards': 0, 'epochs_completed': 0,
                'positive_target_forwards': 0, 'positive_bbox_rows': 0,
                'positive_nonzero_regression_backward_microbatches': 0,
                'optimizer_steps_with_positive_nonzero_regression': 0}
    positive_ids = set(); image = torch.linspace(0., 1., 3 * 64 * 64, dtype=torch.float32).reshape(3, 64, 64)
    initial_head = head.state_fingerprint(head.head_state(model))
    first_update = _update(torch, head, model, optimizer, evidence, positive_ids, phases[0][:8], image)
    resume = _capture(torch, head, model, optimizer, evidence, positive_ids, {'epoch': 0, 'visit_index': 8}, schedule)
    checkpoint = output / 'tiny-resume.pth'
    require(not checkpoint.exists(), 'fresh_checkpoint_required')
    with checkpoint.open('xb') as stream:
        torch.save(resume, stream); stream.flush(); os.fsync(stream.fileno())
    checkpoint_sha = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    reference_update = _update(torch, head, model, optimizer, evidence, positive_ids, phases[0][8:16], image)
    evidence['epochs_completed'] = 1
    reference = _capture(torch, head, model, optimizer, evidence, positive_ids, {'epoch': 1, 'visit_index': 0}, schedule)
    require(head._resume_fingerprint({k: v for k, v in resume.items() if k != 'state_fingerprint'}, torch, lambda: None)
            == resume['state_fingerprint'], 'saved_state_alias_changed_after_next_update')

    # New head/optimizer; frozen backbone is explicitly copied byte for byte.
    restored_encoder = transformers.DINOv3ViTModel(cfg)
    restored_encoder.load_state_dict(initial_encoder, strict=True)
    restored = head._build_model(torch, torchvision, restored_encoder, spec, input_side=64, device='cpu', seed=head.SEED)
    require(_backbone_fingerprint(restored_encoder, head, torch) == backbone, 'copied_backbone_bytes_changed')
    restored._dinov3_candidate_id = FIXTURE_ID; restored._dinov3_backbone_sha256 = backbone['sha256']
    restored_optimizer = torch.optim.AdamW([p for p in restored.parameters() if p.requires_grad], lr=.0003, weight_decay=.01)
    torch.serialization.clear_safe_globals()
    require(torch.serialization.get_safe_globals() == [], 'empty_safe_globals_required')
    with head._checkpoint_reader(checkpoint, checkpoint_sha) as stream:
        loaded = torch.load(stream, map_location='cpu', weights_only=True)
    cursor, restored_evidence, restored_positive_ids = head._restore_resume(
        torch, restored, restored_optimizer, loaded, schedule=schedule, phases=phases,
        fold=None, monitor=lambda: None, device='cpu')
    restored_before_update = _capture(torch, head, restored, restored_optimizer, restored_evidence,
                                      restored_positive_ids, cursor, schedule)
    require(restored_before_update['state_fingerprint'] == resume['state_fingerprint'], 'restored_full_state_bytes_changed')
    actual_update = _update(torch, head, restored, restored_optimizer, restored_evidence, restored_positive_ids,
                            phases[cursor['epoch']][cursor['visit_index']:cursor['visit_index'] + 8], image)
    restored_evidence['epochs_completed'] = 1
    after = _capture(torch, head, restored, restored_optimizer, restored_evidence, restored_positive_ids,
                     {'epoch': 1, 'visit_index': 0}, schedule)
    require(after['state_fingerprint'] == reference['state_fingerprint'] and actual_update == reference_update,
            'restored_next_optimizer_update_or_RNG_diverged')
    require(head.state_fingerprint(head.head_state(restored)) != initial_head
            and _backbone_fingerprint(encoder, head, torch) == backbone
            and _backbone_fingerprint(restored_encoder, head, torch) == backbone
            and all(p.grad is None and not p.requires_grad for p in encoder.parameters())
            and all(p.grad is None and not p.requires_grad for p in restored_encoder.parameters())
            and not torch.cuda.is_initialized(), 'frozen_backbone_or_CPU_scope_changed')
    metrics = {'schema_version': 1, 'purpose': 'actual_synthetic_tiny_CPU_resume_next_update_equivalence_v1',
               'fixture_id': FIXTURE_ID, 'fixed_head_sha256': HEAD_PIN[1], 'typed_utility_sha256': TYPED_PIN[1],
               'schedule_sha256': schedule, 'checkpoint_sha256': checkpoint_sha,
               'resume_cursor': resume['next_cursor'], 'next_cursor': after['next_cursor'],
               'captured_state_fingerprint': resume['state_fingerprint'],
               'restored_state_fingerprint': restored_before_update['state_fingerprint'],
               'uninterrupted_next_state_fingerprint': reference['state_fingerprint'],
               'restored_next_state_fingerprint': after['state_fingerprint'],
               'generated_backbone_fingerprint': backbone, 'head_initial': initial_head,
               'head_after': head.state_fingerprint(head.head_state(restored)),
               'first_update': first_update, 'next_update': actual_update,
               'actual_optimizer_calls': 3, 'actual_forward_backward_microbatches': 24,
               'saved_and_weights_only_reloaded': True, 'actual_fixed_restore_called': True,
               'head_optimizer_Python_Torch_RNG_and_cursor_exact': True, 'next_update_exact': True,
               'backbone_gradients_absent': True, 'CPU_only': True, 'CUDA_initialized': False,
               'pretrained_weights_used': False, 'real_TRAIN_or_DEV_images': 0,
               'L_7B_runtime_memory_or_accuracy_qualified': False, 'OS_cleanup_qualified_by_this_function': False}
    metrics_path = output / 'tiny-resume-metrics.json'
    with metrics_path.open('xb') as stream:
        stream.write(canonical(metrics))
    return {'checkpoint': checkpoint.name, 'fit_metrics': metrics_path.name}
