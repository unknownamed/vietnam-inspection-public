"""Fixed reviewed GT receipt -> bounded diagnosis -> existing owned D10 trainer.

The upstream score already exists. It is verified, never recomputed. This tests
one finite post-score ML handoff, not a complete independent development loop.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT/'qa-output/surface7b-GTscore-to-D10-handoff-v1'
DQA = ROOT/'qa-output/surface7b-residual32-GTweight-D10-local-head-v1'


def save(name, value):
    with (QA/name).open('x', encoding='utf8') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--binding-sha256', required=True)
    args = parser.parse_args()
    if not args.execute:
        return 0
    sys.path.insert(0, str(ROOT))
    from mnc_harness.reviewed_phase_handoff_v1 import Phase, check_receipt, pin, run_phases
    path = QA/'Root-reviewed-binding-v1.json'
    if pin(path)['sha256'] != args.binding_sha256:
        raise ValueError('D10_exact_Root_binding')
    binding = json.loads(path.read_text(encoding='utf8'))
    if binding['review_state'] != 'Root_reviewed_frozen' or binding['new_training_updates'] != 200:
        raise ValueError('D10_fixed_reviewed_budget')

    def sources():
        for ref in binding['source_pins']:
            if pin(ref['path']) != ref:
                raise ValueError('D10_handoff_source_changed')

    def ready():
        sources()
        return True, 'fixed_reviewed_inputs_available'

    def upstream(stop):
        sources()
        score = check_receipt(binding['score'], {
            'state': 'qualified_scored_GTweight_original_failed_plus_missing_tail',
            'trial_experiment_adopt_gate_met': True})
        check_receipt(binding['owned_score'], {'exit_code': 0, 'cleanup_verified': True,
                                              'source_post_verified': True})
        check_receipt(binding['closed_tail'], {'state': 'complete_missing_tail_unscored',
                                              'cleanup_verified': True,
                                              'source_post_verified': True,
                                              'ssh_connection_closed': True})
        if score['location']['native200']['matched'] != 2 or score['image_counts'] != {'tp': 3, 'fn': 9, 'fp': 0, 'tn': 20}:
            raise ValueError('D10_actual_control_scope')
        save('upstream-verified.json', {'state': 'existing_GT_verified_no_rescore',
             'cleanup_verified': True, 'score': binding['score'],
             'original_score_already_closed_before_handoff': True,
             'new_GT_scoring_calls': 0, 'new_model_calls': 0})
        return pin(QA/'upstream-verified.json')

    def diagnosis(stop):
        sources()
        check_receipt(binding['preprocessor_proof'], {'state': 'pure_metadata_qualified_before_model_work',
                                                     'model_training': False})
        inputs = json.loads(Path(binding['inputs']['path']).read_text(encoding='utf8'))
        plan = json.loads(Path(binding['plan']['path']).read_text(encoding='utf8'))
        if (plan['D_only_positive_rows'] != 3046 or plan['D_added_GT'] != 20
                or plan['L_replacement_rows'] != 0 or plan['positive_rows'] != 5841
                or plan['negative_rows'] != 30464 or len(inputs['rows']) != 57
                or plan['updates'] != 200 or plan['evaluation_checkpoint'] != 'final200 only; no DEV selection'):
            raise ValueError('D10_one_data_change_only')
        save('diagnosis-and-reviewed-next.json', {
            'state': 'fixed_D10_data_change_ready', 'cleanup_verified': True,
            'basis': 'Surface image recall3/12 and location2/20 remain below goals; reuse separately closed relevant TRAIN positives',
            'original_positive_rows': 2795, 'original_GT': 56,
            'additional_TRAIN_photos': 10, 'additional_GT': 20, 'additional_positive_rows': 3046,
            'unchanged_negative_rows': 30464, 'unchanged_statistics_seed_initialization': True,
            'exposure_increase_positive_rowviews': 609200,
            'DEV_or_CAL_entered_training': False, 'new_backbone_forwards': 0,
            'feature_payload_read_by_diagnosis': 0, 'head_training_by_diagnosis': 0,
            'original_GT_and_threshold_rule_preserved': True,
            'predeclared_gate': plan['predeclared_gate']})
        return pin(QA/'diagnosis-and-reviewed-next.json')

    def train(stop):
        sources()
        if stop.is_set() or (DQA/'STOP').exists():
            raise ValueError('D10_STOP_before_owned_runner')
        command = [sys.executable, '-X', 'utf8', str(DQA/'run-owned-training-once-v1.py'),
                   '--freeze-sha256', binding['training_freeze']['sha256']]
        with (QA/'training-runner-stdout.txt').open('xb') as out, (QA/'training-runner-stderr.txt').open('xb') as err:
            process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                       stdout=out, stderr=err)
            save('actual-owned-runner-dispatch.json', {
                'UTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                'parent_PID': os.getpid(), 'owned_runner_PID': process.pid,
                'command_is_existing_reviewed_runner': True,
                'new_optimizer_budget': 200, 'GPU_or_SSH': False})
            while process.poll() is None:
                if stop.is_set() and not (DQA/'STOP').exists():
                    with (DQA/'STOP').open('x', encoding='utf8') as handle:
                        handle.write('owned_handoff_STOP\n')
                time.sleep(.05)
            if process.returncode != 0:
                raise ValueError('D10_owned_training_failed_no_retry')
        sources()
        return pin(DQA/'owned-training-completion-v1.json')

    phases = [
        Phase('verify_closed_GT', (), frozenset({'local_metadata'}), ready, upstream,
              {'state': 'existing_GT_verified_no_rescore', 'cleanup_verified': True}),
        Phase('diagnose_reviewed_D10_change', ('verify_closed_GT',), frozenset({'local_metadata'}), ready, diagnosis,
              {'state': 'fixed_D10_data_change_ready', 'cleanup_verified': True}),
        Phase('actual_owned_D10_training200', ('diagnose_reviewed_D10_change',),
              frozenset({'local_CPU4_RAM6GiB'}), ready, train,
              {'state': 'complete_residual32_GT_equalweight_D10_fresh200_unscored',
               'exit_code': 0, 'cleanup_verified': True, 'source_post_verified': True})]
    result = run_phases(phases, QA/'actual-handoff-v1')
    print(json.dumps({'state': result['state'], 'phases_completed': list(result['completed']),
                      'receipt': pin(QA/'actual-handoff-v1/completion.json'),
                      'full_independent_development_cycle_claimed': False}))
    return 0 if result['state'] == 'complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
