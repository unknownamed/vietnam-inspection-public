"""Saved nativeAug/control score diagnosis only; no maps, matching, cut or model work."""
from pathlib import Path
import argparse
import hashlib
import json
import math

ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / 'qa-output/surface7b-residual32-GTweight-nativeAug-eval864-v1'
QA = ROOT / 'qa-output/surface7b-nativeAug-postscore-diagnosis-v1'
JOB = '00000000-0000-4000-8000-4748d51a1510'
TRIAL = 'residual_MLP32_GT_equalweight_nativeAug'
EVAL_FREEZE_SHA = 'e4e272d83eb877052f98adebb5a7d216eb350792b1b303491e5caeb16f9845a5'
CONTROL = 'qa-output/surface7b-residual32-GTweight-aggregate-v1/Root-GTW-score-v1.json'
CONTROL_SHA = 'ac05f5f8ac0b633980b5fc8ce7b290b70b720b81e001824f17da019bd34719a5'
INPUTS = 'qa-output/surface7b-hardnegative-eval864-v1/inputs-v1.json'
INPUT_SHA = '92de4009aa867ecc19d2c5728094a0dcd9709355b716e4589e5400a537ee1c23'
TAIL = 'qa-output/surface7b-residual32-GTweight-missing-tail-v1/tail-manifest-v1.json'
TRAIN_NATIVE = 'runtime/surface7b-residual32-GTweight-nativeAug-local-head-v1/local-training-result-v1.json'
TRAIN_CONTROL = 'runtime/surface7b-residual32-GTweight-local-head-v1/local-training-result-v1.json'
RECEIPTS = ('eval-score-chain-completion-v1.json', 'owned-CPU-score-completion-v1.json', 'Root-score-v1.json')
CLOSED_SHA = ('ec0005f27408a8ec8419b6247a964d8ce6ba747a6b0c8b296513b5cf21229eaf',
              '9407f8b1a25e52b12a0433d2c5c6bd4a804f9d6f0a2c28eca048c4e514df6dcf',
              '0dc367b6d73b8406c98f671cc17f3d51bccf609c5ffb3e72cdc3d745e6e29835')


def require(value, code):
    if value is not True:
        raise ValueError('nativeAug_postscore_' + code)


def pin(path):
    path = Path(path)
    before = path.lstat()
    require(path.is_file() and not path.is_symlink() and 0 < before.st_size <= 16 * 1024**2, 'bounded_regular_metadata')
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns), 'stable_metadata')
    return {'path': str(path.resolve()), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def document(ref):
    require(pin(ref['path']) == ref, 'exact_metadata_pin')
    value = json.loads(Path(ref['path']).read_bytes(), parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_JSON')))
    require(pin(ref['path']) == ref, 'metadata_pin_after_parse')
    return value


def same_pin(a, b):
    return Path(a['path']).resolve() == Path(b['path']).resolve() and a['sha256'] == b['sha256'] and a['bytes'] == b['bytes']


def stopped():
    return any(p.exists() for p in (QA / 'STOP', UP / 'STOP', ROOT / 'runtime/surface7b-residual32-GTweight-nativeAug-eval864-v1/STOP'))


def sources(freeze):
    require(freeze['review_state'] == 'Root_reviewed_frozen'
            and freeze['purpose'] == 'nativeAug_saved_score_postclose_diagnosis_v1'
            and freeze['job_id'] == JOB, 'Root_fixed_postscore_scope')
    pins = {}
    for ref in freeze['source_pins']:
        path = (ROOT / ref['path']).resolve()
        require(path.suffix in ('.py', '.json') and path.is_relative_to(ROOT), 'metadata_source_only_no_feature_CP')
        actual = pin(path)
        require(actual['sha256'] == ref['sha256'] and actual['bytes'] == ref['bytes'] and str(path) not in pins, 'unique_frozen_source')
        pins[str(path)] = actual
    required = (Path(__file__), ROOT / 'tools/run-nativeAug-closed-score-diagnosis-once-v1.py',
                ROOT / 'mnc_harness/reviewed_phase_handoff_v1.py', ROOT / 'mnc_harness/process_runner.py',
                ROOT / 'mnc_harness/__init__.py', ROOT / 'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py',
                ROOT / 'tools/run-surface7b-GTweight-nativeAug-eval-score-once-v1.py', UP / 'Root-source-freeze-v1.json',
                ROOT / CONTROL, ROOT / INPUTS, ROOT / TAIL, ROOT / TRAIN_NATIVE, ROOT / TRAIN_CONTROL,
                *(UP / name for name in RECEIPTS))
    require(set(pins) == {str(p.resolve()) for p in required}, 'exact_minimum_source_and_metadata_allowlist')
    require(pins[str((ROOT / CONTROL).resolve())]['sha256'] == CONTROL_SHA
            and pins[str((ROOT / INPUTS).resolve())]['sha256'] == INPUT_SHA
            and pins[str((UP / 'Root-source-freeze-v1.json').resolve())]['sha256'] == EVAL_FREEZE_SHA, 'fixed_control_inputs_active_execution')
    for name, digest in {
        TAIL: '22c20f3f3f5a34fc91bd95197b5bcf7d25ad5028ed84d798a211065520a95df7',
        TRAIN_NATIVE: 'd86104d8655341a9d6b766934bf329b882d323a27010c907316492fff798dff5',
        TRAIN_CONTROL: '27cb4de21811fbee419bd95af0e598c9a48167038cd0e67aad33be9726561fa2',
        'tools/run-surface7b-GTweight-nativeAug-eval-score-once-v1.py': 'ab836053bc1c8ec9d41487306debdcd0b9803ab6cb75f55273424e518c91cd3a',
    }.items():
        require(pins[str((ROOT / name).resolve())]['sha256'] == digest, 'exact_current_chain_and_saved_metadata')
    require(all(pins[str((UP / name).resolve())]['sha256'] == digest for name, digest in zip(RECEIPTS, CLOSED_SHA)),
            'actual_already_closed_three_receipts_frozen')
    return pins


def qualify_closed(refs):
    require(len(refs) == 3 and [Path(r['path']).resolve() for r in refs] == [(UP / n).resolve() for n in RECEIPTS], 'exact_three_closed_receipts')
    require([r['sha256'] for r in refs] == list(CLOSED_SHA), 'exact_actual_closed_receipt_SHA')
    chain, owned, score = [document(r) for r in refs]
    require(chain['state'] == 'complete_one_eval_to_owned_cleanup_to_originalGT_score'
            and chain['ML_evaluation_calls'] == chain['GT_score_calls'] == 1
            and chain['source_freeze']['sha256'] == EVAL_FREEZE_SHA
            and Path(chain['source_freeze']['path']).resolve() == (UP / 'Root-source-freeze-v1.json').resolve(), 'closed_exact_original_chain')
    report = chain['evaluation']['receipt']
    require(chain['evaluation']['state'] == 'complete_unscored' and chain['evaluation']['cleanup_verified'] is True
            and Path(report['path']).resolve() == (UP / (JOB + '.json')).resolve()
            and report['sha256'] == '0477a99a28821eadf0fd08a2f83c73ef06344257eb74f389eee0d89209d74131'
            and same_pin(report, score['report']) and same_pin(report, owned['report']), 'same_exact_owned_eval_job')
    require(score['state'] == 'qualified_scored_after_local_training_and_remote_owned_cleanup'
            and score['trial'] == TRIAL and score['source_freeze']['sha256'] == EVAL_FREEZE_SHA
            and same_pin(score['source_freeze'], chain['source_freeze'])
            and score['DEV_GT_used_for_cut'] is False and score['new_7B_loads'] == score['new_backbone_forwards'] == 0,
            'original_scored_nativeAug_contract')
    require(owned['exit_code'] == 0 and owned['cleanup_verified'] is owned['source_post_verified'] is True
            and owned['cleanup'] == {'cleanup_verified': True, 'remaining_processes': 0}
            and same_pin(owned['score'], refs[2]) and same_pin(owned['source_freeze'], score['scoring_source_freeze']), 'closed_owned_score_and_cleanup')
    require(same_pin(chain['scoring']['score'], refs[2]) and chain['scoring']['cleanup_verified'] is True,
            'same_chain_returned_closed_score')
    job = owned['private_job']
    require(job['job_assigned_before_resume'] is True and job['breakaway_allowed'] is False
            and job['CPU_logical_processors'] == job['CPU_threads_maximum'] == 2
            and job['private_job_memory_MiB'] == 8192 and job['CUDA_VISIBLE_DEVICES'] == '', 'owned_score_CPU2_private_Job')
    return chain, owned, score


def image_table(score, expected_ids):
    rows = score['per_image']
    require(len(rows) == 32 and [r['sample_id'] for r in rows] == expected_ids, 'same_original_DEV32_order')
    counts = {'tp': 0, 'fn': 0, 'fp': 0, 'tn': 0}
    require(sum(r['GT_defective'] is True for r in rows) == 12 and sum(r['original_GT_bbox_count'] for r in rows) == 20, 'same12positive20normal20GT')
    for row in rows:
        require(type(row['GT_defective']) is type(row['image_defective']) is bool, 'saved_image_labels')
        key = ('tp' if row['image_defective'] else 'fn') if row['GT_defective'] else ('fp' if row['image_defective'] else 'tn')
        counts[key] += 1
    require(counts == score['image_counts'] and sum(r['native200']['matched'] for r in rows) == score['location']['native200']['matched']
            and sum(r['native200']['predicted'] for r in rows) == score['location']['native200']['predicted'], 'reconcile_saved_counts_no_rescore')
    return {r['sample_id']: r for r in rows}


def diagnose(score, control, inputs, native_training, control_training):
    ids = list(dict.fromkeys(r['source_sample_id'] for r in inputs['rows'][576:]))
    require(len(inputs['rows']) == 864 and [r['role'] for r in inputs['rows']] == ['CAL'] * 576 + ['DEV'] * 288
            and len(list(dict.fromkeys(r['source_sample_id'] for r in inputs['rows'][:576]))) == 64 and len(ids) == 32, 'original_CAL64_DEV32_membership')
    current, baseline = image_table(score, ids), image_table(control, ids)
    changes = {name: [] for name in ('gained_TP', 'lost_TP', 'unchanged_TP', 'unchanged_FN', 'gained_FP', 'lost_FP', 'unchanged_FP', 'unchanged_TN')}
    per_image = []
    for sid in ids:
        a, b = baseline[sid], current[sid]
        require(a['GT_defective'] is b['GT_defective'] and a['original_GT_bbox_count'] == b['original_GT_bbox_count'], 'saved_original_GT_identity_unchanged')
        before, after = a['image_defective'], b['image_defective']
        suffix = 'TP' if b['GT_defective'] else 'FP'
        category = ('gained_' + suffix if after else 'lost_' + suffix) if before != after else ('unchanged_' + suffix if after else ('unchanged_FN' if b['GT_defective'] else 'unchanged_TN'))
        changes[category].append(sid)
        old_gt = {v[1] for v in a['native200']['matches_prediction_index_to_original_GT_index']}
        new_gt = {v[1] for v in b['native200']['matches_prediction_index_to_original_GT_index']}
        require(len(old_gt) == a['native200']['matched'] and len(new_gt) == b['native200']['matched'], 'saved_unique_1to1_matching_records')
        require(old_gt <= set(range(a['original_GT_bbox_count'])) and new_gt <= set(range(b['original_GT_bbox_count'])),
                'saved_photo_local_GT_index_bounds')
        per_image.append({'sample_id': sid, 'GT_defective': b['GT_defective'], 'original_GT_bbox_count': b['original_GT_bbox_count'],
                          'image_transition': category, 'control_image_defective': before, 'nativeAug_image_defective': after,
                          'control_native200': a['native200'], 'nativeAug_native200': b['native200'],
                          'matched_count_delta': b['native200']['matched'] - a['native200']['matched'],
                          'predicted_count_delta': b['native200']['predicted'] - a['native200']['predicted'],
                          'gained_saved_original_GT_indices': sorted(new_gt - old_gt), 'lost_saved_original_GT_indices': sorted(old_gt - new_gt)})
    require(native_training['state'] == 'complete_residual32_GT_equalweight_nativeAug_fresh200_unscored'
            and control_training['state'] == 'complete_residual32_GT_equalweight_fresh200_unscored'
            and native_training['source_post_verified'] is control_training['source_post_verified'] is True,
            'closed_training_fit_metadata')
    return {'state': 'complete_saved_nativeAug_control_metadata_diagnosis', 'image_transitions': changes, 'per_image': per_image,
            'control_image_counts': control['image_counts'], 'nativeAug_image_counts': score['image_counts'],
            'control_native200': control['location']['native200'], 'nativeAug_native200': score['location']['native200'],
            'native_matched_delta': score['location']['native200']['matched'] - control['location']['native200']['matched'],
            'native_predicted_delta': score['location']['native200']['predicted'] - control['location']['native200']['predicted'],
            'control_AUROC': control['image_AUROC'], 'nativeAug_AUROC': score['image_AUROC'],
            'AUROC_delta': score['image_AUROC'] - control['image_AUROC'],
            'saved_CAL_cuts': {'control': control['image_cut'], 'nativeAug': score['image_cut'],
                               'same_original_CAL64_MAX_strict_rule': True, 'recalibrated_here': False},
            'control_TRAIN_fit_diagnostic': control_training['TRAIN_fit_diagnostic'],
            'nativeAug_TRAIN_fit_diagnostic': native_training['TRAIN_fit_diagnostic'],
            'training_fit_denominators': {'control_positive': 2795, 'nativeAug_positive': 4553, 'negative_each': 30464,
                                          'control_rows': 33259, 'nativeAug_rows': 35017},
            'limitations': ['Previously exposed DEV32 is development evidence, not unused final or factory qualification.',
                            'Saved matching records are compared; no GT matching or component construction is rerun.',
                            'TRAIN fitting pools differ; global losses/logit0 counts are not paired per-row or per-GT comparisons and are not CAL support.',
                            'Additional351600positive rowviews and native context are coupled in this fixed augmentation trial.',
                            'The retained control mixes previously qualified Torch4/Torch3 maps; nativeAug uses Torch3 plus its first-tile4vs3 diagnostic. Per-tile numerical identity across all maps was not measured here.',
                            'Observed changes do not prove one TRAIN cause; no cut or GT policy is changed.'],
            'operations': {'feature_reads': 0, 'raw_map_reads': 0, 'GT_rescoring': 0, 'cut_recalibration': 0,
                           'model_loads_or_calls': 0, 'optimizer_updates': 0, 'AI_calls': 0, 'SSH': 0}}


def save(path, value):
    with path.open('x', encoding='utf8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    return pin(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--bundle-sha256', required=True)
    args = parser.parse_args()
    freeze_ref = pin(QA / 'Root-source-freeze-v1.json')
    require(freeze_ref['sha256'] == args.freeze_sha256 and not stopped(), 'Root_exact_freeze_and_STOP')
    freeze = document(freeze_ref)
    pins = sources(freeze)
    bundle_ref = pin(QA / 'closed-upstream-v1.json')
    require(bundle_ref['sha256'] == args.bundle_sha256, 'exact_closed_bundle')
    bundle = document(bundle_ref)
    chain, owned, score = qualify_closed(bundle['receipts'])
    control = document(pins[str((ROOT / CONTROL).resolve())])
    tail = document(pins[str((ROOT / TAIL).resolve())])
    require(control['trial'] == 'residual_MLP32_GT_equalweight' and control['DEV_GT_used_for_cut'] is False
            and tail['input_manifest_sha256'] == INPUT_SHA and same_pin(control['tail_manifest'], pins[str((ROOT / TAIL).resolve())])
            and score['input_manifest']['sha256'] == INPUT_SHA, 'same_original_CAL_DEV_input_contract')
    require(control['cut_rule'] == 'same_CAL64_normal_photoMAX_strict_greater_ties_normal'
            and score['cut_rule'] == 'same_CAL64_normal_photos_new_final200_head_logit_MAX_strict_greater_ties_normal',
            'same_saved_CAL_only_MAX_strict_policy')
    require(same_pin(score['local_training_result'], pins[str((ROOT / TRAIN_NATIVE).resolve())])
            and same_pin(control['local_training_result'], pins[str((ROOT / TRAIN_CONTROL).resolve())]), 'exact_saved_training_fit_sources')
    diagnosis = diagnose(score, control, document(pins[str((ROOT / INPUTS).resolve())]),
                         document(pins[str((ROOT / TRAIN_NATIVE).resolve())]), document(pins[str((ROOT / TRAIN_CONTROL).resolve())]))
    require(not stopped(), 'STOP_before_output')
    diagnosis.update(receipts=bundle['receipts'], control=pins[str((ROOT / CONTROL).resolve())], source_freeze=freeze_ref)
    diagnosis_ref = save(QA / 'saved-change-diagnosis-v1.json', diagnosis)
    next_ref = save(QA / 'next-preparation-prerequisites-v1.json', {
        'state': 'recorded_next_prerequisites_no_ready_ML_or_code_dispatch', 'diagnosis': diagnosis_ref,
        'gate_met': score['trial_experiment_adopt_gate_met'],
        'decision': 'eligible_for_Root_adoption_review' if score['trial_experiment_adopt_gate_met'] else 'retain_current_GTweighted200_noextension',
        'next_execution_ready': False, 'automatic_retry': False, 'extra_optimizer_budget': 0,
        'prerequisites': ['Root must review this saved-image/GT transition table and select one supported cause before another recipe.',
                          'If aggregate fitting cannot distinguish the cause, a separately reviewed zero-update original-TRAIN paired per-row/per-GT diagnostic and its exact inputs/runner are required; none is dispatched here.',
                          'Any next candidate requires a predeclared single change, finite budget, same CAL/DEV contract, validation/isolation and owned-resource admission.'],
        'new_code_or_model_dispatched': False, 'full_independent_development_cycle_claimed': False})
    sources(freeze)
    for ref in bundle['receipts']:
        document(ref)
    save(QA / 'diagnosis-result-v1.json', {'state': 'complete_saved_metadata_diagnosis_and_next_prerequisites',
         'source_post_verified': True, 'diagnosis': diagnosis_ref, 'next_preparation': next_ref,
         'closed_bundle': bundle_ref, 'new_ML_AI_SSH_GT_feature_operations': 0,
         'upstream_completed_before_this_connector_source_handoff': True,
         'full_independent_development_cycle_claimed': False})


if __name__ == '__main__':
    main()
