"""Native internal validation for one already loaded fresh-COCO R18 snapshot.

Only images reach model.forward. Original TRAIN labels are scored afterwards.
This helper neither loads/saves models nor updates an optimizer or threshold.
"""
from __future__ import annotations
from pathlib import Path
import math
import random
import time
from types import SimpleNamespace

from mnc_harness.adapters.rtdetr import fixed_tiles, xyxy, project_review_regions
from mnc_harness.adapters.rtdetr_worker import decode_tile, global_nms
from mnc_harness.comparison import evaluate_development_predictions
from mnc_harness.evaluation import EvaluationPrediction, NormalizedBox


PROJECT = Path(__file__).resolve().parents[1]
POLICY = {'policy_version': 'rtdetr-r18-image-gated-review-regions-v1',
          'image_threshold': .3202420175075531, 'region_threshold': .14477089047431946,
          'geometric_nms_iou': .5, 'visible_cap': 5,
          'region_role': 'suspected_review_region_not_confirmed_defect'}


def require(ok, code):
    if not ok:
        raise ValueError('R18_fresh_internal_VAL_' + code)


def project_box(row, tile, pixels):
    x1, y1, x2, y2 = pixels
    return [max(0, min(1, (x1+tile[0])/row['width'])), max(0, min(1, (y1+tile[1])/row['height'])),
            max(0, min(1, (x2+tile[0])/row['width'])), max(0, min(1, (y2+tile[1])/row['height']))]


def _score_after_prediction(rows, predictions, split_sha256):
    """Reuse shared scoring with unchanged original source0 GT and pixel units."""
    by_id = {row['sample_id']: row for row in rows}
    labels, parsed, scores = [], {}, {}
    for prediction in predictions:
        row = by_id[prediction['sample_id']]
        score, positive, _, visible = project_review_regions(prediction['detections'], POLICY)
        scores[row['sample_id']] = score
        parsed[row['sample_id']] = EvaluationPrediction(image_defective=positive, boxes=tuple(
            NormalizedBox(x=item['bbox'][0], y=item['bbox'][1],
                          width=item['bbox'][2]-item['bbox'][0], height=item['bbox'][3]-item['bbox'][1])
            for item in visible))
        boxes = []
        for original in row['boxes']:
            require(original['source_class'] == 0 and len(original['xyxy']) == 4,
                    'original_surface_source0_required')
            left, top, right, bottom = original['xyxy']
            require(all(type(v) in (int, float) and math.isfinite(v) for v in original['xyxy'])
                    and 0 <= left < right <= row['width'] and 0 <= top < bottom <= row['height'],
                    'original_GT_bounds_invalid')
            x, y = left/row['width'], top/row['height']
            box = NormalizedBox(x=x, y=y, width=right/row['width']-x, height=bottom/row['height']-y)
            boxes.append(SimpleNamespace(source_class=original['source_class'], normalized_box=lambda box=box: box))
        require(type(row['is_defect']) is bool and row['is_defect'] == bool(boxes),
                'original_GT_image_role_required')
        labels.append(SimpleNamespace(sample_id=row['sample_id'], is_defect=row['is_defect'],
            group_id=row['decoded_pixel_sha256'], boxes=tuple(boxes)))
    view = SimpleNamespace(manifest=SimpleNamespace(dataset_id='SoliDAIR_surface_TRAIN_internal_split_v1',
        physical_identity_verified=False), manifest_sha256=split_sha256,
        trusted_labels=lambda role: tuple(labels) if role == 'DEV' else ())
    scored = evaluate_development_predictions(view, parsed, iou_threshold=.5)
    scored.update(role='TRAIN_INTERNAL_VAL', exposure='held_out_from_this_fresh_run_only_historically_exposed_TRAIN',
                  source_dataset_role='TRAIN', model_target_class_mapping={'0': 1},
                  ground_truth_source_class_unchanged=True,
                  qualified_for_final=False, independent_final_test=False,
                  physical_independence_verified=False, thresholds_fitted=False,
                  model_received_source_labels=False)
    positive_scores = [scores[row['sample_id']] for row in rows if row['is_defect']]
    negative_scores = [scores[row['sample_id']] for row in rows if not row['is_defect']]
    require(positive_scores and negative_scores, 'both_image_roles_required_for_internal_AUROC')
    # Exact pairwise AUROC, half credit for ties; internal ranking, not probability.
    numerator_twice = sum(2 if p > n else 1 if p == n else 0
                          for p in positive_scores for n in negative_scores)
    denominator_twice = 2*len(positive_scores)*len(negative_scores)
    auc = numerator_twice/denominator_twice
    scored['image_score_AUROC'] = {'value': auc, 'pair_wins_numerator_twice': numerator_twice,
        'pair_count_denominator_twice': denominator_twice, 'score': 'maximum_native_raw_detection_score',
        'probability_calibrated': False}
    return scored, auc


def internal_selection_key(evaluation, completed_updates):
    require(completed_updates in (200, 600) and evaluation['complete'] is True,
            'complete_predeclared_snapshot_for_selection_required')
    return [evaluation['image_score_AUROC']['value'], evaluation['metrics']['location_recall'],
            -evaluation['counts']['fp'], completed_updates]


def evaluate_internal(torch, model, rows, out, completed_updates, control, photo, atomic_json,
                      *, numpy_module, split_sha256, checkpoint):
    """Validate200/600 once, preserving all RNG and module training flags.

    ``photo`` and ``atomic_json`` are the reviewed training worker's existing
    verified-image reader and atomic writer. ``checkpoint`` is the just-saved
    immutable full-state reference, recorded without a second load or rehash.
    """
    require(completed_updates in (200, 600) and type(rows) is list and len(rows) == 107
            and len({row['sample_id'] for row in rows}) == 107
            and sum(row['is_defect'] for row in rows) == 8
            and all(row['effective_role'] == 'TRAIN' and (row['width'], row['height']) == (2448, 2048)
                    for row in rows), 'fixed_original_TRAIN_internal107_required')
    require(type(split_sha256) is str and len(split_sha256) == 64
            and all(c in '0123456789abcdef' for c in split_sha256)
            and checkpoint['completed_updates'] == completed_updates
            and checkpoint['next_cursor'] == completed_updates, 'saved_snapshot_and_split_binding_required')
    base = Path(out).resolve(strict=True)
    require(base.is_relative_to(PROJECT/'runtime'), 'owned_runtime_output_required')
    target = base/f'internal-val-step{completed_updates:06d}'
    target.mkdir(exist_ok=False)
    cache = target/'raw-cache'; cache.mkdir()
    began = time.monotonic()
    py_state = random.getstate()
    np_state_raw = numpy_module.random.get_state()
    np_state = (np_state_raw[0], np_state_raw[1].copy(), *np_state_raw[2:])
    cpu_state = torch.get_rng_state().clone()
    cuda_states = [state.clone() for state in torch.cuda.get_rng_state_all()]
    training_modes = [(module, module.training) for module in model.modules()]
    predictions, attempts, forwards = [], 0, 0
    error, stopped = None, False
    try:
        from torchvision.transforms.functional import pil_to_tensor
        model.eval()
        with torch.inference_mode():
            for row in rows:
                if control():
                    stopped = True; break
                image_began = time.monotonic(); detected_rows = []; image_forwards = 0
                with photo(row) as image:
                    grid = fixed_tiles(*image.size)
                    require(len(grid) == 30, 'unchanged_native30_tiles_required')
                    for index, tile in enumerate(grid):
                        if control():
                            stopped = True; break
                        with image.crop(tile) as crop:
                            tensor = pil_to_tensor(crop).float().div_(255).unsqueeze(0).to('cuda')
                        attempts += 1
                        outputs = model(tensor)
                        forwards += 1; image_forwards += 1
                        for detected in decode_tile(torch, outputs):
                            box = xyxy(project_box(row, tile, detected['pixels']))
                            detected_rows.append({'bbox': box, 'score': detected['score'],
                                'model_class': detected['model_class'], 'tile_index': index})
                if image_forwards != 30:
                    break
                predicted = {k: row[k] for k in ('sample_id', 'image_sha256', 'width', 'height')}
                predicted.update(detections=global_nms(detected_rows), tile_count=30, error=None,
                                 elapsed_seconds=time.monotonic()-image_began)
                predictions.append(predicted)
                atomic_json(cache/(row['sample_id']+'.json'), {'checkpoint_sha256': checkpoint['sha256'],
                    'split_sha256': split_sha256, 'policy': POLICY, 'prediction': predicted})
    except BaseException as failure:
        error = failure
    finally:
        random.setstate(py_state); numpy_module.random.set_state(np_state)
        torch.set_rng_state(cpu_state); torch.cuda.set_rng_state_all(cuda_states)
        for module, training in training_modes:
            module.training = training
    after_np = numpy_module.random.get_state()
    after_cuda = torch.cuda.get_rng_state_all()
    require(random.getstate() == py_state and after_np[0] == np_state[0]
            and numpy_module.array_equal(after_np[1], np_state[1]) and after_np[2:] == np_state[2:]
            and torch.equal(torch.get_rng_state(), cpu_state)
            and len(after_cuda) == len(cuda_states)
            and all(torch.equal(current, saved) for current, saved
                    in zip(after_cuda, cuda_states))
            and all(module.training == training for module, training in training_modes),
            'RNG_or_training_flags_not_restored')
    complete = len(predictions) == 107 and forwards == attempts == 3210 and error is None
    raw_path = target/'raw-result.json'
    raw = {'schema_version': 1, 'role': 'TRAIN_INTERNAL_VAL', 'completed_updates': completed_updates,
           'checkpoint': checkpoint, 'split_sha256': split_sha256, 'policy': POLICY,
           'samples': predictions, 'complete': complete, 'forwards': forwards, 'forward_attempts': attempts,
           'source_labels_supplied_to_model': False, 'RNG_preserved': True,
           'model_training_flags_restored': True, 'controlled_stop': stopped,
           'elapsed_seconds': time.monotonic()-began}
    atomic_json(raw_path, raw)
    answer = {k: raw[k] for k in ('complete', 'completed_updates', 'forwards', 'forward_attempts',
        'RNG_preserved', 'model_training_flags_restored', 'controlled_stop', 'elapsed_seconds')}
    answer.update(checkpoint=checkpoint, raw_result=str(raw_path), score_result=None,
                  evaluation=None, image_auroc=None, selection_key=None)
    if complete:
        scored, auc = _score_after_prediction(rows, predictions, split_sha256)
        require(scored['complete'] and scored['counts']['completed_samples'] == 107, 'complete_shared_score_required')
        answer.update(evaluation=scored, image_auroc=auc,
                      selection_key=internal_selection_key(scored, completed_updates))
        score_path = target/'score.json'
        atomic_json(score_path, {'schema_version': 1, 'checkpoint': checkpoint, 'split_sha256': split_sha256,
            'policy': POLICY, 'evaluation': scored, 'selection_key': answer['selection_key'],
            'selected_by': 'internal_AUROC_then_location_recall_then_lower_FP_then_later_step',
            'independent_final_test': False, 'factory_qualified': False})
        answer['score_result'] = str(score_path)
    atomic_json(target/'receipt.json', answer)
    if error is not None:
        atomic_json(target/'failure.json', {'error_type': type(error).__name__, 'forwards': forwards,
                    'forward_attempts': attempts, 'completed_images': len(predictions),
                    'RNG_preserved': True, 'model_training_flags_restored': True})
        raise error
    return answer
