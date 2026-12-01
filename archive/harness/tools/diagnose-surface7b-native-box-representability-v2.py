"""Geometry-only optimistic rectangle bound; no predictions, fitting or cut change."""
from pathlib import Path
import argparse
import bisect
import datetime
import hashlib
import itertools
import json
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'qa-output/surface7b-native-box-representability-v2/result-v2.json'


def read(name, expected=None):
    raw = (ROOT / name).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected is not None and digest != expected:
        raise ValueError('native_box_diagnostic_source_changed')
    return json.loads(raw), {'path': name, 'sha256': digest, 'bytes': len(raw)}


def neighbours(boundaries, value):
    index = bisect.bisect_left(boundaries, value)
    return {boundaries[j] for j in (index-1, index) if 0 <= j < len(boundaries)}


def iou(a, b):
    iw = max(0, min(a[2], b[2])-max(a[0], b[0]))
    ih = max(0, min(a[3], b[3])-max(a[1], b[1]))
    intersection = iw*ih
    return intersection / ((a[2]-a[0])*(a[3]-a[1]) +
                           (b[2]-b[0])*(b[3]-b[1]) - intersection)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    if not parser.parse_args().execute:
        return
    if OUT.exists():
        raise ValueError('native_box_diagnostic_already_complete_no_repeat')
    start = time.monotonic()
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    data, dp = read('qa-output/surface7b-hardnegative-eval864-v1/inputs-v1.json',
                    '92de4009aa867ecc19d2c5728094a0dcd9709355b716e4589e5400a537ee1c23')
    geometry, gp = read('qa-output/surface7b-patch-head-tail380-v1/cached-map-geometry-diagnostic-v1.json')
    score, sp = read('qa-output/surface7b-residual32-GTweight-aggregate-v1/Root-GTW-score-v1.json',
                    'ac05f5f8ac0b633980b5fc8ce7b290b70b720b81e001824f17da019bd34719a5')
    truth = geometry['GT20_center_inside_patch_diagnostic']
    assert len(truth) == 20 and geometry['score_pin']['sha256'] == 'ec36c4c86c4ed0286da4898bd7147cdfe7fcb2eceb1ddbc9e76322498bdb31cc'
    expected = {r['sample_id']: r['original_GT_bbox_count'] for r in score['per_image'] if r['GT_defective']}
    observed = {sid: sum(r['sample_id'] == sid for r in truth) for sid in expected}
    assert expected == observed and len(observed) == 12
    results = []
    for item in truth:
        sid = item['sample_id']
        tiles = [r for r in data['rows'] if r['role'] == 'DEV' and r['source_sample_id'] == sid]
        assert len(tiles) == 9 and all(r['patch_shape'] == [4096,4096] for r in tiles)
        assert all(r['crop_xyxy'][2]-r['crop_xyxy'][0] == r['crop_xyxy'][3]-r['crop_xyxy'][1] == 1024 for r in tiles)
        xs = sorted({r['crop_xyxy'][0] + 16*k for r in tiles for k in range(65)})
        ys = sorted({r['crop_xyxy'][1] + 16*k for r in tiles for k in range(65)})
        assert xs[0] == ys[0] == 0 and xs[-1] == 2448 and ys[-1] == 2048
        box = item['original_bbox_xyxy']
        candidates = itertools.product(neighbours(xs,box[0]), neighbours(ys,box[1]),
                                       neighbours(xs,box[2]), neighbours(ys,box[3]))
        maximum = max(iou(box, candidate) for candidate in candidates
                      if candidate[2] > candidate[0] and candidate[3] > candidate[1])
        results.append({'sample_id': sid, 'original_GT_index': item['original_GT_index'],
                        'optimistic_bbox_IoU_upper_bound': maximum,
                        'upper_bound_at_least_original_IoU0_5': maximum >= .5})
    result = {'state': 'complete_geometry_only_optimistic_bound_not_detector_score',
              'started_UTC': started, 'completed_UTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'source_pins': [dp,gp,sp], 'original_GT_count': 20,
              'upper_bound_can_reach_IoU0_5_count': sum(r['upper_bound_at_least_original_IoU0_5'] for r in results),
              'per_original_GT': results,
              'bound_method': 'independent rectangle edges from union of actual native16patch boundaries; nearest inside/outside GT edges maximize rectangle IoU',
              'optimistic_relaxation': 'arbitrary edge combinations may not be realizable by a connected predicted component',
              'not_model_family_upper_bound': True, 'actual_recall_or_precision_measured': False,
              'new_model_optimizer_or_GT_scoring_operations': 0, 'GT_modified': False,
              'threshold_search': False, 'new_boxes_exported_as_predictions_or_GT': False,
              'elapsed_seconds': time.monotonic()-start}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({k: result[k] for k in ('state','original_GT_count','upper_bound_can_reach_IoU0_5_count','elapsed_seconds')}))


if __name__ == '__main__':
    main()
