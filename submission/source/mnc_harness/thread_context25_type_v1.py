"""Development-only Thread conditional type core. Import performs no ML or I/O.

No server, new 7B query, normal detector, automatic localization or owned-query
verifier is implemented. Cached qualification is one preserved crop, not a new
operator-ROI measurement. Frozen Casting/API13/R18 contracts are not changed.
"""
from pathlib import Path
import argparse
import hashlib
import html
import io
import json
import math
import struct

PROFILE = 'configs/product/thread-context25-type-v1.json'
RECIPE = 'FP32_L2_each_final1024_patch_then_mean_then_L2_4096'
TYPES = ('thread_defect_extending_onto_surface', 'thread_defect_only')
HEAD_SHA = 'e9a7bea3f40de2e109500ab17ff159c29328ea3256a8e602b536d122d16bd282'
STATE_SHA = '8331b4fa13302a73b4257b570cb27441b1e3cc9a400529432a5efa0e91d91772'
RESULT_SHA = '6837610aa9da2632ff3499a642266ae553a5eecc145d0bc0e5195babe50ef4bd'
LABELS = {
    'ko': ('표면까지 이어진 나사산 결함', '나사산에만 있는 결함'),
    'vi': ('Lỗi ren lan lên bề mặt', 'Lỗi chỉ ở ren'),
}


def require(value, code):
    if value is not True:
        raise ValueError('thread_context25_' + code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(',', ':'), allow_nan=False).encode()


def read_pin(root, ref):
    root = Path(root).resolve(strict=True)
    rel = Path(ref['path'])
    require(not rel.is_absolute() and '..' not in rel.parts, 'relative_pin')
    path = root / rel
    require(not path.is_symlink() and all(not q.is_symlink() for q in path.parents
                                        if q.is_relative_to(root)), 'no_pin_links')
    path = path.resolve(strict=True)
    require(path.is_relative_to(root), 'workspace_pin')
    before = path.stat()
    require(path.is_file() and before.st_nlink == 1 and
            not getattr(before, 'st_file_attributes', 0) & 0x400 and
            0 < before.st_size == ref['bytes'] <= 1024**2, 'bounded_regular_pin')
    with path.open('rb') as stream:
        raw = stream.read(1024**2 + 1)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) and
            len(raw) == ref['bytes'] and sha(raw) == ref['sha256'], 'pin_changed')
    return raw


def load_profile(root, expected_sha256):
    path = Path(root) / PROFILE
    raw = read_pin(root, {'path': PROFILE, 'sha256': expected_sha256,
                         'bytes': path.stat().st_size})
    value = json.loads(raw)
    require(value['purpose'] == 'Thread_context25_fixed_CPU_type_core_v1' and
            value['checkpoint']['sha256'] == HEAD_SHA and
            value['head_state_sha256'] == STATE_SHA and
            value['training_result']['sha256'] == RESULT_SHA and
            value['type_codes'] == list(TYPES) and value['feature_recipe'] == RECIPE,
            'fixed_profile')
    for ref in value['source_pins']:
        read_pin(root, ref)
    return value


def context_box(image_size, roi_xyxy):
    require(type(image_size) in (list, tuple) and len(image_size) == 2 and
            all(type(v) is int and v > 0 for v in image_size), 'image_size')
    require(type(roi_xyxy) in (list, tuple) and len(roi_xyxy) == 4 and
            all(type(v) in (int, float) and math.isfinite(v) for v in roi_xyxy), 'finite_ROI')
    width, height = image_size
    x0, y0, x1, y1 = roi_xyxy
    require(0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height, 'contained_ROI')
    dx, dy = (x1-x0)*.25, (y1-y0)*.25
    return [max(0, math.floor(x0-dx)), max(0, math.floor(y0-dy)),
            min(width, math.ceil(x1+dx)), min(height, math.ceil(y1+dy))]


def prepare_confirmed_crop(image_bytes, confirmation):
    """Caller owns live CAS validation; this binds supplied confirmed pixels only.

    The confirmation is a server-owned snapshot, never HTTP execution authority.
    Original image size is retained; sizes other than 2448x2048 remain unmeasured.
    """
    from PIL import Image, __version__ as pillow_version
    require(pillow_version == '12.3.0', 'fixed_Pillow')
    required = {'inspection_id', 'image_sha256', 'decoded_RGB_sha256', 'image_size',
                'roi_id', 'inspection_revision', 'roi_revision', 'roi_xyxy',
                'confirmed_by', 'confirmation_sha256', 'suspected_defect_roi_confirmed'}
    require(type(confirmation) is dict and set(confirmation) == required, 'confirmation_shape')
    require(confirmation['suspected_defect_roi_confirmed'] is True and
            all(type(confirmation[k]) is str and bool(confirmation[k].strip())
                for k in ('inspection_id', 'roi_id', 'confirmed_by')) and
            all(type(confirmation[k]) is int and confirmation[k] >= 1
                for k in ('inspection_revision', 'roi_revision')), 'confirmed_suspect_ROI')
    unsigned = {k:v for k,v in confirmation.items() if k != 'confirmation_sha256'}
    require(sha(canonical(unsigned)) == confirmation['confirmation_sha256'], 'confirmation_digest')
    require(type(image_bytes) is bytes and 0 < len(image_bytes) <= 64*1024**2 and
            sha(image_bytes) == confirmation['image_sha256'], 'original_image_SHA')
    with Image.open(io.BytesIO(image_bytes)) as image:
        require(image.mode == 'RGB' and getattr(image, 'n_frames', 1) == 1 and
                list(image.size) == confirmation['image_size'] and
                image.width*image.height <= 20_000_000, 'original_RGB_size')
        image.load()
        require(sha(image.tobytes()) == confirmation['decoded_RGB_sha256'], 'original_RGB_SHA')
        box = context_box(image.size, confirmation['roi_xyxy'])
        crop = image.crop(box)
        resized = crop.resize((512, 512), Image.Resampling.BICUBIC)
        output = io.BytesIO()
        resized.save(output, format='PNG')
        encoded = output.getvalue()
        binding = {'role': 'CONFIRMED_SUSPECT_ROI_CONTEXT25_CORE_INPUT_NOT_QUERY_RECEIPT',
                   'confirmation': json.loads(canonical(confirmation)), 'context_xyxy': box,
                   'native_crop_size': list(crop.size), 'resize': [512, 512],
                   'crop_native_RGB_sha256': sha(crop.tobytes()),
                   'resized_RGB_sha256': sha(resized.tobytes()), 'PNG_sha256': sha(encoded),
                   'feature_recipe': RECIPE, 'Pillow_version': pillow_version,
                   'operator_ROI_performance_qualified': False,
                   'original_size_matches_measured_cohort': list(image.size) == [2448, 2048]}
    return encoded, {**binding, 'binding_sha256': sha(canonical(binding))}


def verify_crop_binding(binding):
    require(type(binding) is dict and binding.get('feature_recipe') == RECIPE and
            binding.get('role') == 'CONFIRMED_SUSPECT_ROI_CONTEXT25_CORE_INPUT_NOT_QUERY_RECEIPT',
            'crop_binding_role')
    unsigned = {k:v for k,v in binding.items() if k != 'binding_sha256'}
    require(binding.get('binding_sha256') == sha(canonical(unsigned)), 'crop_binding_digest')
    c = binding['confirmation']
    require(c['suspected_defect_roi_confirmed'] is True and
            sha(canonical({k:v for k,v in c.items() if k != 'confirmation_sha256'})) ==
            c['confirmation_sha256'] and
            binding['context_xyxy'] == context_box(c['image_size'], c['roi_xyxy']) and
            binding['resize'] == [512, 512], 'crop_recipe_binding')


def _state_sha(torch, state):
    require(set(state) == {'weight', 'bias'}, 'head_keys')
    h = hashlib.sha256()
    for name, shape in (('weight', (2, 4096)), ('bias', (2,))):
        tensor = state[name]
        require(type(tensor) is torch.Tensor and tuple(tensor.shape) == shape and
                tensor.device.type == 'cpu' and tensor.dtype == torch.float32 and
                bool(torch.isfinite(tensor).all()), 'CPU_FP32_head')
        values = tensor.detach().contiguous().flatten().tolist()
        h.update(name.encode() + b'\0' + struct.pack('<%df' % len(values), *values))
    return h.hexdigest()


def score_feature(feature_bytes, *, torch, head_state):
    """Actual fixed CPU linear evaluation; no backbone, fit, standardization or RNG.

    Injected tensors must match the saved final state hash. Callers must supply
    a separately admitted CPU runtime. This core cannot certify query ownership.
    """
    require(torch.__version__ == '2.9.1+cu128' and not torch.cuda.is_initialized(), 'CPU_runtime')
    require(_state_sha(torch, head_state) == STATE_SHA, 'fixed_head_state_SHA')
    require(type(feature_bytes) is bytes and len(feature_bytes) == 16384, 'feature_bytes')
    values = struct.unpack('<4096f', feature_bytes)
    require(all(math.isfinite(v) for v in values) and
            abs(math.sqrt(math.fsum(v*v for v in values))-1) < 1e-4, 'finite_unit_feature')
    vector = torch.tensor(values, dtype=torch.float32, device='cpu').reshape(1, 4096)
    with torch.inference_mode():
        output = torch.nn.functional.linear(vector, head_state['weight'], head_state['bias'])
    logits = output[0].tolist()
    require(len(logits) == 2 and all(math.isfinite(v) for v in logits), 'finite_logits')
    index = 0 if logits[0] >= logits[1] else 1
    return {'role': 'THREAD_CONDITIONAL_TYPE_CORE_SCORE_NOT_OWNED_QUERY',
            'type_code': TYPES[index], 'source_type_id': index,
            'raw_logits_internal_not_probabilities': logits, 'feature_sha256': sha(feature_bytes),
            'head_state_sha256': STATE_SHA, 'checkpoint_sha256': HEAD_SHA,
            'probability': None, 'confidence': None, 'normal': None,
            'automatic_localization': None, 'end_to_end_type_performance': None,
            'new_backbone_queries': 0, 'new_optimizer_updates': 0,
            'operator_ROI_performance_qualified': False, 'owned_query_verified': False}


def load_checkpoint(root, profile, *, torch):
    """Only exact preserved bytes, safe weights-only load; no pickle fallback."""
    require(profile['checkpoint']['sha256'] == HEAD_SHA and
            profile['training_result']['sha256'] == RESULT_SHA, 'checkpoint_profile')
    runtime = profile['runtime']['torch_init']
    read_pin(root, runtime)
    require(Path(torch.__file__).resolve() == (Path(root)/runtime['path']).resolve(),
            'fixed_torch_origin')
    result = json.loads(read_pin(root, profile['training_result']))
    require(result['state'] == 'complete_final200_oracle_conditional_scored' and
            result['head_final_state_SHA'] == STATE_SHA and
            result['head_checkpoint']['sha256'] == HEAD_SHA and
            result['probability_calibrated'] is False, 'closed_T7_result')
    raw = read_pin(root, profile['checkpoint'])
    require(sha(raw) == HEAD_SHA and torch.__version__ == '2.9.1+cu128' and
            not torch.cuda.is_initialized(), 'exact_CPU_checkpoint')
    checkpoint = torch.load(io.BytesIO(raw), map_location='cpu', weights_only=True)
    require(checkpoint['step'] == 200 and checkpoint['TRAIN_only'] is True and
            checkpoint['source_type_codes'] == list(TYPES) and
            checkpoint['feature_recipe'] == RECIPE and
            _state_sha(torch, checkpoint['head']) == STATE_SHA, 'checkpoint_state_contract')
    return checkpoint['head']


def conditional_interpretation(score, crop_binding, *, language, evidence):
    """Core interpretation only when pinned type definitions and pixels exist.

    No existing Finding/normal/cause/probability fields are populated. Ownership
    is explicitly unverified until a new server/query verifier is implemented.
    """
    require(language in LABELS, 'KO_VI_only')
    if not evidence:
        return None
    verify_crop_binding(crop_binding)
    require(type(score['source_type_id']) is int and score['source_type_id'] in (0, 1), 'type_index')
    require(score['role'] == 'THREAD_CONDITIONAL_TYPE_CORE_SCORE_NOT_OWNED_QUERY' and
            score['checkpoint_sha256'] == HEAD_SHA and score['head_state_sha256'] == STATE_SHA and
            score['type_code'] == TYPES[score['source_type_id']] and
            score['owned_query_verified'] is False and
            all(score[k] is None for k in ('probability', 'confidence', 'normal',
                                          'automatic_localization', 'end_to_end_type_performance')) and
            evidence == {'training_result_sha256': RESULT_SHA,
                         'feature_sha256': score['feature_sha256'],
                         'crop_binding_sha256': crop_binding['binding_sha256']}, 'interpretation_evidence')
    label = LABELS[language][score['source_type_id']]
    scope = ('검토자 확정 의심 ROI의 조건부 유형 · 개발용' if language == 'ko'
             else 'Loại lỗi có điều kiện trong ROI đã duyệt · Dùng cho phát triển')
    return {'type_code': score['type_code'], 'label': label, 'scope': scope,
            'evidence': evidence, 'owned_query_verified': False,
            'feature_crop_relation_verified_by_query': False,
            'html': '<section lang="%s"><p>%s</p><strong>%s</strong></section>' %
                    (language, html.escape(scope), html.escape(label))}


def qualify_cached_one(root, profile_sha256, *, torch):
    """One stored mean feature + saved head only; never repeat DEV27 or query7B."""
    profile = load_profile(root, profile_sha256)
    row = profile['cached_one_regression']
    manifest = json.loads(read_pin(root, row['feature_manifest']))
    sample = manifest['samples'][row['row_ordinal']]
    require(manifest['feature_recipe'] == RECIPE and
            sample['sample_id'] == row['sample_id'] and sample['role'] == 'DEV' and
            sample['feature']['sha256'] == row['feature']['sha256'] and
            sample['image_sha256'] == row['PNG']['sha256'] and
            sample['decoded_pixel_sha256'] == row['resized_RGB_sha256'], 'cached_feature_ledger')
    from PIL import Image, __version__ as pillow_version
    require(pillow_version == '12.3.0', 'fixed_Pillow')
    with Image.open(io.BytesIO(read_pin(root, row['PNG']))) as image:
        require(image.mode == 'RGB' and image.size == (512, 512) and
                sha(image.tobytes()) == row['resized_RGB_sha256'], 'cached_crop_RGB')
    state = load_checkpoint(root, profile, torch=torch)
    scored = score_feature(read_pin(root, row['feature']), torch=torch, head_state=state)
    require(scored['type_code'] == row['expected_type_code'] and
            max(abs(a-b) for a,b in zip(scored['raw_logits_internal_not_probabilities'],
                                     row['expected_logits'])) <= 2e-6, 'single_cached_regression')
    return {'state': 'one_cached_context25_feature_fixed_CPU_head_passed_not_new_query',
            'sample_id': row['sample_id'], 'feature_sha256': row['feature']['sha256'],
            'type_code': scored['type_code'], 'checkpoint_sha256': HEAD_SHA,
            'new_backbone_forwards': 0, 'new_optimizer_updates': 0,
            'cached_head_forwards': 1, 'DEV27_repeated': False,
            'operator_ROI_or_end_to_end_qualification': False,
            'server_API_new_query_implemented': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualify-cached-one', action='store_true')
    parser.add_argument('--root')
    parser.add_argument('--source-sha256')
    parser.add_argument('--profile-sha256')
    args = parser.parse_args()
    if not args.qualify_cached_one:
        print(json.dumps({'state': 'inert', 'ML': False, 'query': False}))
        return
    require(bool(args.root) and sha(Path(__file__).read_bytes()) == args.source_sha256
            and bool(args.profile_sha256), 'Root_exact_review_pins')
    import os
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'dedicated_CPU_hidden_context')
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    print(json.dumps(qualify_cached_one(args.root, args.profile_sha256, torch=torch)))


if __name__ == '__main__':
    main()
