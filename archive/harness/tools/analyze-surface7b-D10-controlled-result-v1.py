"""Consume the closed D10 comparison once; never load a model or change a cut.

The original frozen scorer and report remain intact. One inherited descriptive
denominator is corrected in an explicit supplement, independently of metrics.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'qa-output/surface7b-D10-controlled-decision-v1'
SCORE = 'qa-output/surface7b-residual32-GTweight-D10-eval864-v1/Root-score-v1.json'
CONTROL = 'qa-output/surface7b-residual32-GTweight-aggregate-v1/Root-GTW-score-v1.json'
CHAIN = 'qa-output/surface7b-residual32-GTweight-D10-eval864-v1/eval-score-chain-completion-v1.json'
TRAIN = 'runtime/surface7b-residual32-GTweight-D10-local-head-v1/local-training-result-v1.json'
PINS = {
    SCORE: 'ece0952e43efac638ec84bb9fdc1f8306f36ca099263bc7d24e357c2f8dffb17',
    CONTROL: 'ac05f5f8ac0b633980b5fc8ce7b290b70b720b81e001824f17da019bd34719a5',
    CHAIN: 'b1534769dc61f630b11eadd19acc97885f549aab897d79eaf6eefb3e12d8b60c',
    TRAIN: '677278aa646f7e4474d4e88b4d0cdbfbc323d79a772e3009d0f7d2974b24e5de',
}


def need(value, message):
    if not value:
        raise ValueError('D10_decision_' + message)


def read(name, expected=None):
    path = (ROOT / name).resolve(strict=True)
    need(path.is_relative_to(ROOT) and not path.is_symlink(), 'workspace_file')
    data = path.read_bytes()
    need(0 < len(data) <= 4 * 1024**2, 'bounded_json')
    sha = hashlib.sha256(data).hexdigest()
    need(expected is None or sha == expected, 'exact_source')
    return json.loads(data), {'path': path.relative_to(ROOT).as_posix(),
                              'sha256': sha, 'bytes': len(data)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({'state': 'inert', 'model_operations': 0}))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    need(not (OUT / 'decision-v1.json').exists(), 'already_consumed_no_repeat')
    start = datetime.datetime.now(datetime.timezone.utc).isoformat()
    docs, refs = {}, {}
    for name, sha in PINS.items():
        docs[name], refs[name] = read(name, sha)
    score, control, chain = docs[SCORE], docs[CONTROL], docs[CHAIN]
    need(chain['state'] == 'complete_one_eval_to_owned_cleanup_to_originalGT_score', 'closed_chain')
    need(chain['evaluation']['cleanup_verified'] is True and
         chain['scoring']['cleanup_verified'] is True, 'owned_cleanup')
    need(chain['scoring']['score']['sha256'] == PINS[SCORE], 'score_bound_to_chain')
    raw, rawref = read(score['raw_result']['path'], score['raw_result']['sha256'])
    need(raw['TRAIN_positive_rows'] == 5841 and score['TRAIN_selected_patch_rows'] == 36305
         and score['negative_class_denominator'] == 30464 and
         score['TRAIN_original_bbox_count'] == 76, 'true_D10_contract')
    need(score['positive_class_denominator'] == 2795, 'known_metadata_only_defect')
    # Use original-GT score labels. The label-free worker's placeholder labels
    # are deliberately excluded from all positive/normal grouping.
    gt = {row['sample_id']: row['GT_defective'] for row in score['per_image']}
    control_gt = {row['sample_id']: row['GT_defective'] for row in control['per_image']}
    need(gt == control_gt and len(gt) == 32 and sum(gt.values()) == 12, 'same_original_DEV')
    cal = [r for r in raw['scored_images'] if r['role'] == 'CAL']
    dev = [r for r in raw['scored_images'] if r['role'] == 'DEV']
    need(len(cal) == 64 and len(dev) == 32 and {r['sample_id'] for r in dev} == set(gt), 'fixed_roles')
    positives = [r['image_score'] for r in dev if gt[r['sample_id']]]
    normals = [r['image_score'] for r in dev if not gt[r['sample_id']]]
    need(len(positives) == 12 and len(normals) == 20, 'original_denominators')
    cut = max(r['image_score'] for r in cal)
    need(cut == score['image_cut'] == raw['CAL_threshold']['image_cut'], 'CAL_only_MAX')
    loc = score['location']['native200']
    gate = score['predeclared_adopt_gate']
    passed = (score['image_counts']['tp'] >= gate['TP_min'] and
              score['image_counts']['fp'] <= gate['FP_max'] and
              loc['matched'] >= gate['original_location_matches_min'] and
              loc['native_box_precision'] is not None and
              loc['native_box_precision'] >= gate['native_precision_min'])
    need(passed is score['trial_experiment_adopt_gate_met'] and not passed, 'predeclared_gate_failed')
    supplement = {
        'state': 'metadata_only_corrigendum_original_preserved',
        'original_score': refs[SCORE], 'authoritative_worker_result': rawref,
        'original_training': refs[TRAIN],
        'field': 'positive_class_denominator', 'original_value': 2795,
        'correct_value': 5841,
        'cause': 'inherited literal in descriptive score dictionary; training/binding/worker use 5841',
        'original_bytes_changed': False, 'new_inference_or_optimizer_or_GT_score': 0,
        'performance_metrics_changed': False,
    }
    decision = {
        'state': 'closed_D10_rejected_current_GTweighted200_retained',
        'started_UTC': start, 'completed_UTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'sources': list(refs.values()) + [rawref],
        'single_change': 'append_D10_original_TRAIN20GT_3046_positive_rows_only',
        'positive_rows': 5841, 'negative_rows_unchanged': 30464, 'original_GT_groups': 76,
        'D10_image_counts': score['image_counts'], 'D10_location': loc,
        'D10_AUROC': score['image_AUROC'], 'CAL_only_cut': cut,
        'matched_control_image_counts': control['image_counts'],
        'matched_control_location': control['location']['native200'],
        'matched_control_AUROC': control['image_AUROC'],
        'adopt_gate_passed': passed, 'adopted': False, 'product_changed': False,
        'saved_scalar_diagnostic': {
            'CAL_photos': 64, 'DEV_positive_photos': 12, 'DEV_normal_photos': 20,
            'CAL_scores_above_max_DEV_positive': sum(r['image_score'] > max(positives) for r in cal),
            'DEV_positive_max': max(positives), 'DEV_normal_max': max(normals),
            'CAL_MAX_minus_DEV_positive_max': cut - max(positives),
            'interpretation': 'CAL normal peak exceeds every DEV positive; no threshold change or causal inference',
            'DEV_GT_used_to_recalibrate': False, 'threshold_sweep': False,
        },
        'rowview_confound_disclosed': {'D10': 7261000, 'control': 6651800, 'additional_positive': 609200},
        'new_model_loads': 0, 'new_optimizer_updates': 0, 'new_GT_scoring': 0,
        'next_ready_ML': None,
        'next_required': 'one grounded Surface-specific support/representation change with reviewed inputs, budget and gate; no failed D10 extension',
        'no_resource_failure_in_this_comparison': True,
        'full_independent_development_cycle_complete': False,
        'quantization': 'deferred_until_development_complete',
    }
    for name, sha in PINS.items():
        read(name, sha)
    for name, value in [('score-metadata-corrigendum-v1.json', supplement), ('decision-v1.json', decision)]:
        with (OUT / name).open('x', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    print(json.dumps({'state': decision['state'], 'diagnosis': decision['saved_scalar_diagnostic'],
                      'new_ML': 0, 'original_score_modified': False}))


if __name__ == '__main__':
    main()
