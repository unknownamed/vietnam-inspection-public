"""Selected R18: TRAIN-only GPU fine tuning in an already owned Windows Job.

This is a new experiment initialized from the completed CPU3600 model, not an
optimizer/RNG continuation. The parent owns admission, wall time and cleanup.
"""
from __future__ import annotations
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import sys
import time
import uuid

PROJECT = Path(__file__).resolve().parents[1]
SEED, UPDATES, WALL_SECONDS = 42, 600, 2700
DATASET = 'solidair_surface_original_train_v1'
INITIAL_SHA = '2ac0e9de22d30e11227c3608a50473896522262f1063505ee439892b64ef8811'
INITIAL_BYTES = 218966613
SOURCE_MANIFEST = '79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'


def require(ok, code):
    if not ok:
        raise ValueError(code)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(4 * 1024**2), b''):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text('utf-8'))


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('x', encoding='utf-8', newline='\n') as handle:
            json.dump(value, handle, sort_keys=True, ensure_ascii=False, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def salt(role, token):
    return hashlib.sha256(f'r18-focus-surface-v1|seed=42|{role}|{token}'.encode()).hexdigest()


def opaque(row):
    # This existing TRAIN manifest already contains the canonical opaque ID.
    value = row['sample_id']
    require(type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value),
            'existing_canonical_TRAIN_id_required')
    return value


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def pinned(spec):
    path = Path(spec['path']).resolve(strict=True)
    require(digest(path) == spec['sha256'], 'input_pin_changed')
    return path


def validate_plan(plan):
    parameters = plan.get('model_and_optimizer', {})
    require(plan.get('schema_version') == 1 and plan.get('plan_id') == 'r18-focus-surface-v1'
            and plan.get('new_run') is True and plan.get('selected_family') == 'RT-DETR-R18'
            and plan['initialization']['fresh_optimizer'] is True
            and plan['initialization']['fresh_Python_NumPy_Torch_CPU_and_CUDA_RNG_seed'] == SEED
            and plan['initialization']['exact_original_CPU_run_continuation_claimed'] is False
            and parameters.get('head_encoder_decoder_learning_rate') == 2e-5
            and parameters.get('backbone_learning_rate') == 4e-6
            and parameters.get('weight_decay') == 1e-4
            and parameters.get('bias_and_LayerNorm_weight_decay') == 0.
            and parameters.get('betas') == [.9, .999] and parameters.get('eps') == 1e-8
            and parameters.get('gradient_norm_clip') == 10.
            and parameters.get('batch_size') == parameters.get('gradient_accumulation') == 1
            and plan['sampling']['kind_by_step_mod3'] == ['positive', 'hard_negative', 'uniform_normal']
            and plan['sampling']['hard_negative']['pool_size'] == 125
            and plan['budget_and_stopping']['maximum_optimizer_updates'] == UPDATES
            and plan['budget_and_stopping']['maximum_worker_wall_seconds'] == WALL_SECONDS,
            'predeclared_focus_recipe_changed')


def loaded_origins(original, pins):
    origins = {}
    for name, module in tuple(sys.modules.items()):
        if name == 'mc_inspection' or name.startswith('mc_inspection.'):
            allowed = original/'mc_inspection'
        elif name == 'src' or name.startswith('src.'):
            allowed = original/'runtime-models/rtdetr-v2-r18-candidate-2026-10-14/official-source/rtdetrv2_pytorch/src'
        elif name == 'mnc_harness' or name.startswith('mnc_harness.'):
            allowed = PROJECT/'mnc_harness'
        else:
            continue
        filename = getattr(module, '__file__', None)
        require(type(filename) is str, 'loaded_source_origin_unknown')
        path = Path(filename).resolve(strict=True)
        require(path.is_relative_to(allowed) and str(path) in pins and digest(path) == pins[str(path)],
                'loaded_source_origin_or_pin_changed')
        origins[name] = {'path': str(path), 'sha256': pins[str(path)]}
    return origins


def owner_check(expected):
    from mnc_harness.process_runner import _WindowsApi
    api = _WindowsApi()
    handle = api.kernel.GetCurrentProcess()
    inside = wintypes.BOOL()
    api.checked(api.kernel.IsProcessInJob(handle, None, ctypes.byref(inside)))
    created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
    api.checked(api.kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                                           ctypes.byref(kernel), ctypes.byref(user)))
    actual = {'pid': os.getpid(), 'owner_sid': api.owner_sid(handle),
              'process_created_filetime': (created.dwHighDateTime << 32) | created.dwLowDateTime}
    require(inside.value and all(expected.get(k) == v for k, v in actual.items())
            and expected.get('process_group') == 'private_windows_job'
            and expected.get('job_assigned_before_resume') is True
            and expected.get('breakaway_allowed') is False, 'private_job_owner_changed')
    return actual


def validate_rows(document):
    require(document.get('role') == 'TRAIN' and document.get('dataset_id') == DATASET
            and document.get('source_manifest_sha256') == SOURCE_MANIFEST
            and document.get('expected_counts') == {'boxes': 56, 'negative': 499, 'positive': 43, 'samples': 542},
            'official_surface_TRAIN_only_required')
    rows = document['samples']
    require(type(rows) is list and len(rows) == 542 and len({r['sample_id'] for r in rows}) == 542,
            'TRAIN_membership_changed')
    for row in rows:
        require(row['original_split'] == 'train' and row['effective_role'] == 'TRAIN'
                and type(row['is_defect']) is bool and row['is_defect'] == bool(row['boxes'])
                and (row['width'], row['height']) == (2448, 2048)
                and Path(row['image_path']).is_file(), 'TRAIN_record_changed')
        for box in row['boxes']:
            x1, y1, x2, y2 = box['xyxy']
            require(box['source_class'] == 0 and all(math.isfinite(x) for x in box['xyxy'])
                    and 0 <= x1 < x2 <= row['width'] and 0 <= y1 < y2 <= row['height']
                    and x2-x1 <= 512 and y2-y1 <= 512, 'original_surface_box_contract')
    require(sum(r['is_defect'] for r in rows) == 43 and sum(len(r['boxes']) for r in rows) == 56,
            'TRAIN_label_counts_changed')
    return rows


def source_boxes(row):
    return [{'source_native_class_id': 0, 'source_native_class_name': 'surface defect',
             'bbox_normalized_xyxy': [b['xyxy'][0]/row['width'], b['xyxy'][1]/row['height'],
                                      b['xyxy'][2]/row['width'], b['xyxy'][3]/row['height']]}
            for b in row['boxes']]


def photo(row):
    from PIL import Image
    path = Path(row['image_path'])
    with path.open('rb') as handle:
        before = os.fstat(handle.fileno())
        raw = handle.read()
        require(hashlib.sha256(raw).hexdigest() == row['image_sha256'], 'TRAIN_photo_bytes_changed')
        after = os.fstat(handle.fileno())
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                'TRAIN_photo_FD_changed')
    with Image.open(io.BytesIO(raw)) as encoded:
        image = encoded.convert('RGB')
    token = f'RGB:{row["width"]}x{row["height"]}:'.encode() + image.tobytes()
    if image.size != (row['width'], row['height']) or hashlib.sha256(token).hexdigest() != row['decoded_pixel_sha256']:
        image.close()
        raise ValueError('TRAIN_decoded_pixels_changed')
    return image


def augment(image, labels, step, geometry):
    from PIL import Image, ImageEnhance
    rng = random.Random(SEED + 1_000_003 * (step + 1))
    spec = {'quarter_turn_ccw': rng.randrange(4), 'horizontal_flip_after_rotation': bool(rng.randrange(2)),
            'brightness_factor': (.9, .95, 1., 1.05, 1.1)[rng.randrange(5)]}
    labels = [{**row, 'box_pixels': geometry.transformed_box(row['box_pixels'], spec)} for row in labels]
    turn = spec['quarter_turn_ccw']
    out = image.transpose({1: Image.Transpose.ROTATE_90, 2: Image.Transpose.ROTATE_180,
                           3: Image.Transpose.ROTATE_270}[turn]) if turn else image.copy()
    if spec['horizontal_flip_after_rotation']:
        old, out = out, out.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        old.close()
    if spec['brightness_factor'] != 1:
        old, out = out, ImageEnhance.Brightness(out).enhance(spec['brightness_factor'])
        old.close()
    return out, labels, spec


def run(manifest_path):
    began = time.monotonic()
    request = read_json(manifest_path)
    require(set(request) == {'schema_version', 'run_id', 'plan', 'worker_sha256', 'train_manifest',
                             'initial_checkpoint', 'original_project_root', 'output_dir', 'owner', 'source_pins'}
            and request['schema_version'] == 1, 'focus_request_schema')
    out = Path(request['output_dir']).resolve(strict=True)
    require(out == Path.cwd().resolve() and out.is_relative_to(PROJECT/'runtime')
            and sys.dont_write_bytecode and os.environ.get('CUDA_VISIBLE_DEVICES') == '0', 'owned_GPU_CWD_required')
    sys.path.insert(0, str(PROJECT))
    owner = owner_check(request['owner'])
    require(digest(__file__) == request['worker_sha256'], 'worker_source_changed')
    plan_path, train_path = pinned(request['plan']), pinned(request['train_manifest'])
    plan = read_json(plan_path)
    validate_plan(plan)
    rows = validate_rows(read_json(train_path))
    source_pins = {str(Path(k).resolve(strict=True)): v for k, v in request['source_pins'].items()}
    require(source_pins, 'source_pins_required')
    def sources():
        require(all(digest(p) == sha for p, sha in source_pins.items()), 'source_closure_changed')
        require(digest(__file__) == request['worker_sha256'] and digest(plan_path) == request['plan']['sha256']
                and digest(train_path) == request['train_manifest']['sha256'], 'recipe_or_membership_changed')
    sources()
    def identity(path):
        value = Path(path).stat(follow_symlinks=False)
        return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns
    input_identities = {path: identity(path) for path in (Path(__file__).resolve(), plan_path, train_path)}
    atomic_json(out/'progress.json', {'schema_version': 1, 'run_id': request['run_id'],
                'phase': 'owned_metadata_checked', 'completed_updates': 0, 'mining_completed': 0,
                'elapsed_seconds': time.monotonic()-began})
    original = Path(request['original_project_root']).resolve(strict=True)
    require(not out.is_relative_to(original), 'original_project_is_readonly')
    from mnc_harness.adapters.rtdetr_worker import install_readonly_guard
    install_readonly_guard(original)
    sys.path.insert(0, str(original))
    from mc_inspection import rtdetr_r18_model as backend
    from mc_inspection import native_v3_geometry as geometry
    from mc_inspection import native_detector_v2_worker as original_geometry
    import numpy as np
    import torch
    import torchvision
    from torchvision.transforms.functional import pil_to_tensor
    require(torch.__version__ == '2.9.1+cu128' and torchvision.__version__ == '0.24.1+cu128'
            and torch.cuda.is_available(), 'existing_CUDA_runtime_required')
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED); torch.cuda.manual_seed_all(SEED)
    spec = request['initial_checkpoint']
    checkpoint = Path(spec['path']).resolve(strict=True)
    require(spec['sha256'] == INITIAL_SHA and spec['bytes'] == INITIAL_BYTES
            and checkpoint.is_relative_to(original), 'fixed_CPU3600_initializer_required')
    with checkpoint.open('rb') as handle:
        before = os.fstat(handle.fileno())
        h = hashlib.sha256()
        for block in iter(lambda: handle.read(4*1024**2), b''): h.update(block)
        require(before.st_size == INITIAL_BYTES and h.hexdigest() == INITIAL_SHA, 'CPU3600_checkpoint_changed')
        handle.seek(0)
        loaded = torch.load(handle, map_location='cpu', weights_only=True)
        after = os.fstat(handle.fileno())
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                'CPU3600_checkpoint_FD_changed')
    require(type(loaded) is dict and loaded.get('completed_steps') == 3600
            and loaded.get('training_device') == 'cpu' and isinstance(loaded.get('model'), dict),
            'CPU3600_checkpoint_content_changed')
    model, criterion, _ = backend.make_model(torch, official_initializer=False, state=loaded['model'])
    del loaded
    origins = loaded_origins(original, source_pins)
    model.to('cuda'); criterion.to('cuda')
    norm = {id(p) for module in model.modules() if isinstance(module, torch.nn.LayerNorm)
            for p in module.parameters(recurse=False)}
    groups, trainable = {}, []
    for name, parameter in model.named_parameters():
        enabled = name.startswith(('encoder.', 'decoder.', 'backbone.res_layers.3.'))
        parameter.requires_grad_(enabled)
        if enabled:
            key = (4e-6 if name.startswith('backbone.') else 2e-5,
                   0. if name.endswith('.bias') or id(parameter) in norm else 1e-4)
            groups.setdefault(key, []).append(parameter); trainable.append(parameter)
    require(sum(p.numel() for p in trainable) == 17258876
            and not any(isinstance(module, torch.nn.BatchNorm2d) for module in model.modules()), 'fixed_R18_FrozenBN_structure')
    optimizer = torch.optim.AdamW([{'params': ps, 'lr': lr, 'weight_decay': decay}
                                  for (lr, decay), ps in groups.items()], betas=(.9, .999), eps=1e-8)
    frozen = {k: v.detach().cpu().clone() for k, v in model.named_buffers()
              if 'running_mean' in k or 'running_var' in k}
    normal = sorted((r for r in rows if not r['is_defect']), key=lambda r: (salt('uniform_order', opaque(r)), opaque(r)))
    targets = [(r, index) for r in rows for index in range(len(r['boxes']))]
    targets.sort(key=lambda item: (salt('positive_order', opaque(item[0])+':gt:'+str(item[1])),
                                   opaque(item[0])+':gt:'+str(item[1])))
    grid = original_geometry.fixed_tiles(2448, 2048)
    require(len(grid) == 30, 'native512_stride410_grid_changed')
    positive_ids = [opaque(row)+':gt:'+str(index) for row, index in targets]
    crop_manifest = lambda role: [{'sample_id': opaque(row),
                                   'crop_xyxy': grid[int(salt(role, opaque(row)), 16) % len(grid)]}
                                  for row in sorted(normal, key=opaque)]
    require(canonical_sha(positive_ids) == plan['sampling']['positive']['positive_target_order_sha256']
            and canonical_sha([opaque(row) for row in normal]) == plan['sampling']['uniform_normal']['order_sha256']
            and canonical_sha(crop_manifest('mining')) == plan['sampling']['hard_negative']['mining_crop_manifest_sha256']
            and canonical_sha(crop_manifest('uniform_crop')) == plan['sampling']['uniform_normal']['crop_manifest_sha256'],
            'predeclared_target_or_normal_crop_order_changed')
    def control():
        # Full hashes remain pre/post; loaded inputs need only stable identity here.
        require(all(identity(path) == value for path, value in input_identities.items()),
                'active_source_or_inputs_changed')
        # The 2700s worker wall includes a 30s terminal checkpoint margin.
        return (out/'STOP').exists() or time.monotonic()-began >= WALL_SECONDS-30
    def tensor(row, crop):
        image = photo(row)
        try:
            return image.crop(crop)
        finally:
            image.close()
    mining, exposures, done, last_checkpoint = [], [], 0, None
    attempts, completed_forwards, last_attempt = 0, 0, None
    final_origins = None
    base = {'schema_version': 1, 'run_id': request['run_id'], 'plan_sha256': request['plan']['sha256'],
            'worker_sha256': request['worker_sha256'], 'train_manifest_sha256': request['train_manifest']['sha256'],
            'initial_checkpoint_sha256': INITIAL_SHA, 'inherited_CPU_updates': 3600,
            'initialization_mode': 'CPU3600_model_only_new_GPU_optimizer_and_RNG', 'optimizer_RNG_inherited': False,
            'seed': SEED, 'owner': owner, 'precision': 'FP32_no_autocast_no_TF32', 'factory_qualified': False,
            'loaded_source_origins_before': origins}
    atomic_json(out/'started.json', {**base, 'planned_updates': UPDATES, 'training_device': 'cuda',
                'positive_target_order': positive_ids})
    def save(state):
        nonlocal last_checkpoint
        if done == 0: return None
        if last_checkpoint and last_checkpoint['completed_updates'] == done: return last_checkpoint
        path = out/f'checkpoint-step{done:06d}.pt'
        require(not path.exists(), 'immutable_focus_checkpoint_required')
        require(all(torch.equal(dict(model.named_buffers())[k].detach().cpu(), v) for k, v in frozen.items()), 'FrozenBN_buffer_changed')
        n = np.random.get_state()
        value = {**base, 'state': state, 'model': model.state_dict(), 'optimizer': optimizer.state_dict(),
                 'torch_rng': torch.get_rng_state(), 'cuda_rng': torch.cuda.get_rng_state_all(),
                 'python_rng': random.getstate(), 'numpy_rng': [n[0], torch.tensor(n[1].astype('int64')), n[2], n[3], n[4]],
                 'completed_updates': done, 'next_cursor': done, 'exposures': exposures, 'mining': mining}
        temporary = path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
        try:
            with temporary.open('xb') as handle:
                torch.save(value, handle); handle.flush(); os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally: temporary.unlink(missing_ok=True)
        last_checkpoint = {'path': str(path), 'sha256': digest(path), 'bytes': path.stat().st_size,
                           'completed_updates': done, 'next_cursor': done}
        atomic_json(path.with_suffix('.json'), {**base, **last_checkpoint, 'state': state,
                    'optimizer_RNG_saved': True, 'mining_completed': len(mining), 'training_exposures': len(exposures)})
        return last_checkpoint
    state, error = 'stopped_before_updates', None
    try:
        model.eval()
        with torch.inference_mode():
            for row in sorted(normal, key=lambda r: opaque(r)):
                if control(): break
                crop = grid[int(salt('mining', opaque(row)), 16) % len(grid)]
                attempts += 1
                last_attempt = {'phase': 'TRAIN_normal_mining', 'sample_id': opaque(row),
                                'crop': list(crop), 'forward_returned': False}
                atomic_json(out/'progress.json', {**base, 'phase': 'TRAIN_normal_mining',
                            'mining_completed': len(mining), 'completed_updates': done,
                            'forward_attempts': attempts, 'completed_forwards': completed_forwards,
                            'last_attempt': last_attempt, 'elapsed_seconds': time.monotonic()-began})
                with tensor(row, crop) as image:
                    outputs = model(pil_to_tensor(image).float().div_(255).unsqueeze(0).to('cuda'))
                completed_forwards += 1; last_attempt['forward_returned'] = True
                require(torch.isfinite(outputs['pred_logits']).all().item() and torch.isfinite(outputs['pred_boxes']).all().item(), 'nonfinite_mining_output')
                mining.append({'sample_id': opaque(row), 'crop': list(crop),
                               'score': float(outputs['pred_logits'].sigmoid().max().detach().cpu())})
                atomic_json(out/'progress.json', {**base, 'phase': 'TRAIN_normal_mining', 'mining_completed': len(mining),
                            'completed_updates': done, 'forward_attempts': attempts,
                            'completed_forwards': completed_forwards, 'last_attempt': last_attempt,
                            'elapsed_seconds': time.monotonic()-began})
        if len(mining) == 499:
            hard = sorted(mining, key=lambda item: (-item['score'], item['sample_id'], item['crop']))[:125]
            atomic_json(out/'mining.json', {**base, 'normal_training_only': True, 'rows': mining, 'top125': hard})
            by_id = {opaque(r): r for r in rows}
            model.train(); criterion.train()
            for step in range(UPDATES):
                if control(): break
                kind = ('positive', 'hard_negative', 'uniform_normal')[step % 3]
                ordinal = step//3; target_id, retained = None, None
                if kind == 'positive':
                    row, index = targets[ordinal % 56]
                    boxes = source_boxes(row)
                    crop, full, retained = geometry.target_crop(row['width'], row['height'], boxes[index], (ordinal//56) % 5)
                    require(full, 'predeclared_full_target_required')
                    target_id = opaque(row)+':gt:'+str(index)
                elif kind == 'hard_negative':
                    selected = hard[ordinal % 125]; row = by_id[selected['sample_id']]; crop = tuple(selected['crop'])
                else:
                    row = normal[ordinal % 499]
                    crop = grid[int(salt('uniform_crop', opaque(row)), 16) % len(grid)]
                labels = geometry.clip_boxes(source_boxes(row), 'surface', row['width'], row['height'], crop)
                require(kind == 'positive' or not labels, 'normal_cannot_contain_training_box')
                with tensor(row, crop) as image:
                    augmented, clipped, spec = augment(image, labels, step, geometry)
                try: image_tensor = pil_to_tensor(augmented).float().div_(255).unsqueeze(0).to('cuda')
                finally: augmented.close()
                target = backend.normalized_targets(torch, clipped, 'cuda')
                optimizer.zero_grad(set_to_none=True)
                attempts += 1
                last_attempt = {'phase': 'GPU_TRAIN', 'step': step+1, 'kind': kind, 'sample_id': opaque(row),
                                'crop': list(crop), 'target_id': target_id, 'forward_returned': False,
                                'optimizer_step_attempted': False, 'optimizer_step_returned': False}
                atomic_json(out/'progress.json', {**base, 'phase': 'GPU_TRAIN', 'completed_updates': done,
                            'mining_completed': len(mining), 'forward_attempts': attempts,
                            'completed_forwards': completed_forwards, 'last_attempt': last_attempt,
                            'elapsed_seconds': time.monotonic()-began})
                outputs = model(image_tensor, [target]); losses = criterion(outputs, [target]); loss = sum(losses.values())
                completed_forwards += 1; last_attempt['forward_returned'] = True
                require(torch.isfinite(loss).item() and all(torch.isfinite(x).all().item() for x in losses.values()), 'nonfinite_training_loss')
                loss.backward(); gradient = torch.nn.utils.clip_grad_norm_(trainable, 10., error_if_nonfinite=True)
                last_attempt['optimizer_step_attempted'] = True
                optimizer.step(); last_attempt['optimizer_step_returned'] = True
                require(torch.stack([torch.isfinite(p).all() for p in trainable]).all().item(), 'nonfinite_updated_parameter')
                done = step+1
                exposures.append({'step': done, 'kind': kind, 'sample_id': opaque(row), 'crop': list(crop),
                                  'target_id': target_id, 'selected_target_retained_fraction': retained,
                                  'all_source_box_indices': [x['source_box_index'] for x in clipped], 'augmentation': spec})
                atomic_json(out/'progress.json', {**base, 'phase': 'GPU_TRAIN', 'completed_updates': done,
                            'mining_completed': len(mining), 'loss': float(loss.detach().cpu()),
                            'loss_components': {k: float(v.detach().cpu()) for k, v in losses.items()},
                            'gradient_norm_before_clip': float(gradient.detach().cpu()), 'kind': kind,
                            'forward_attempts': attempts, 'completed_forwards': completed_forwards,
                            'last_attempt': last_attempt,
                            'elapsed_seconds': time.monotonic()-began,
                            'cuda_peak_allocated_bytes': torch.cuda.max_memory_allocated(),
                            'cuda_peak_reserved_bytes': torch.cuda.max_memory_reserved()})
                if done in (200, 400, 600): save('complete' if done == 600 else 'intermediate')
            state = 'complete' if done == UPDATES else 'controlled_stop'
        save(state)
        sources()
        final_origins = loaded_origins(original, source_pins)
        require(all(final_origins.get(k) == v for k, v in origins.items()), 'loaded_source_set_changed')
    except BaseException as exc:
        state, error = 'failed', type(exc).__name__
        try: save('failed_unqualified')
        except BaseException: pass
        raise
    finally:
        atomic_json(out/'result.json', {**base, 'state': state, 'error_type': error, 'completed_updates': done,
                    'mining_completed': len(mining), 'checkpoint': last_checkpoint,
                    'forward_attempts': attempts, 'completed_forwards': completed_forwards,
                    'last_attempt': last_attempt, 'loaded_source_origins_after': final_origins,
                    'kind_counts': {kind: sum(x['kind'] == kind for x in exposures)
                                    for kind in ('positive', 'hard_negative', 'uniform_normal')},
                    'unique_positive_targets': len({x['target_id'] for x in exposures if x['target_id']}),
                    'cuda_peak_allocated_bytes': torch.cuda.max_memory_allocated(),
                    'cuda_peak_reserved_bytes': torch.cuda.max_memory_reserved(),
                    'elapsed_seconds': time.monotonic()-began, 'source_pre_post_verified': error is None})
    return state


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', required=True)
    arguments = parser.parse_args()
    sys.exit(0 if run(Path(arguments.manifest).resolve(strict=True)) == 'complete' else 2)
