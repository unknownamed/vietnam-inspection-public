"""Consume the already closed nativeAug chain; own one bounded CPU metadata diagnosis."""
from pathlib import Path
from types import ModuleType
import argparse
import datetime
import hashlib
import json
import os
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / 'qa-output/surface7b-nativeAug-postscore-diagnosis-v1'
CHILD = ROOT / 'tools/analyze-nativeAug-closed-score-metadata-v1.py'


def entry_pin(path):
    path = Path(path)
    before = path.lstat()
    if not path.is_file() or path.is_symlink() or not 0 < before.st_size <= 16 * 1024**2:
        raise ValueError('nativeAug_postscore_bounded_entry_source')
    raw = path.read_bytes()
    after = path.lstat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('nativeAug_postscore_entry_source_changed')
    return {'path': str(path.resolve()), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def save(name, value):
    with (QA / name).open('x', encoding='utf8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--freeze-sha256')
    args = parser.parse_args()
    if not args.execute:
        return 0
    freeze_ref = entry_pin(QA / 'Root-source-freeze-v1.json')
    if freeze_ref['sha256'] != args.freeze_sha256:
        raise ValueError('nativeAug_postscore_Root_freeze_SHA')
    freeze = json.loads(Path(freeze_ref['path']).read_bytes())
    source_refs = {str((ROOT / r['path']).resolve()): r for r in freeze['source_pins']}
    for path in (Path(__file__), CHILD, ROOT / 'mnc_harness/reviewed_phase_handoff_v1.py',
                 ROOT / 'mnc_harness/__init__.py', ROOT / 'mnc_harness/process_runner.py',
                 ROOT / 'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py'):
        actual = entry_pin(path)
        expected = source_refs[str(path.resolve())]
        if actual['sha256'] != expected['sha256'] or actual['bytes'] != expected['bytes']:
            raise ValueError('nativeAug_postscore_frozen_entry_sources')
    sys.path.insert(0, str(ROOT))
    from mnc_harness.reviewed_phase_handoff_v1 import Phase, pin, run_phases
    child = ModuleType('_nativeAug_postscore_readonly_metadata')
    child.__file__ = str(CHILD)
    exec(compile(CHILD.read_bytes(), str(CHILD), 'exec'), child.__dict__)
    child.sources(freeze)
    connector_started = datetime.datetime.now(datetime.timezone.utc)
    stable, stable_time, stable_chain, chain_time = None, None, None, None

    def pending_pin(path):
        try:
            size = path.stat().st_size
            if size == 0:
                return None
            if size > 16 * 1024**2:
                raise ValueError('nativeAug_postscore_oversized_upstream_receipt')
            return pin(path)
        except FileNotFoundError:
            return None
        except ValueError as error:
            if str(error) == 'handoff_unstable_receipt':
                return None
            raise

    def ready():
        nonlocal stable, stable_time, stable_chain, chain_time
        child.sources(freeze)
        child.require(not child.stopped(), 'STOP_while_observing')
        chain_path = child.UP / child.RECEIPTS[0]
        now = time.monotonic()
        if chain_path.exists():
            ref = pending_pin(chain_path)
            if ref is None:
                return False, 'upstream_chain_receipt_still_being_written'
            if ref != stable_chain:
                stable_chain, chain_time = ref, now
            elif now - chain_time >= .25:
                chain = child.document(ref)
                child.require(chain['state'] == 'complete_one_eval_to_owned_cleanup_to_originalGT_score', 'upstream_failure_no_retry_no_analysis')
        paths = [child.UP / name for name in child.RECEIPTS]
        if not all(p.exists() for p in paths):
            return False, 'waiting_only_exact_existing_nativeAug_chain_natural_score_closure'
        refs = [pending_pin(p) for p in paths]
        if any(ref is None for ref in refs):
            return False, 'upstream_three_receipts_still_being_written'
        if refs != stable:
            stable, stable_time = refs, now
            return False, 'waiting_second_stable_closed_three_receipt_snapshot'
        if now - stable_time < .25:
            return False, 'waiting_second_stable_closed_three_receipt_snapshot'
        child.qualify_closed(refs)
        return True, 'three_stable_exact_nativeAug_receipts_qualified'

    def readiness():
        try:
            return ready()
        except Exception as error:
            save('upstream-observation-failure-v1.json', {'state': 'failed_or_stopped_preserved_no_retry',
                 'error_type': type(error).__name__, 'error_code': str(error)[:180] if isinstance(error, ValueError) else None,
                 'new_ML_AI_SSH_GT_feature_operations': 0, 'upstream_control_or_restart': False})
            raise

    def execute(stop):
        from mnc_harness.process_runner import _WindowsJob
        child.sources(freeze)
        child.require(not stop.is_set() and not child.stopped(), 'STOP_before_own_diagnosis')
        refs = [pin(child.UP / name) for name in child.RECEIPTS]
        chain, _, _ = child.qualify_closed(refs)
        child.require(datetime.datetime.fromisoformat(chain['ended_UTC']) <= connector_started,
                      'upstream_must_already_be_closed_before_this_connector')
        save('closed-upstream-v1.json', {'state': 'three_exact_closed_nativeAug_receipts', 'receipts': refs,
                                        'upstream_restart_or_control': False,
                                        'upstream_already_closed_before_connector_start': True,
                                        'upstream_chain_ended_UTC': chain['ended_UTC'],
                                        'connector_started_UTC': connector_started.isoformat()})
        bundle = pin(QA / 'closed-upstream-v1.json')
        helperpath = ROOT / 'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py'
        helper = ModuleType('_nativeAug_postscore_existing_CPU2_affinity')
        helper.__file__ = str(helperpath)
        exec(compile(helperpath.read_bytes(), str(helperpath), 'exec'), helper.__dict__)
        job, started = _WindowsJob(), time.monotonic()
        record = {'state': 'failed_owned_metadata_diagnosis_preserved', 'source_freeze': freeze_ref,
                  'closed_bundle': bundle, 'UTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'new_ML_AI_SSH_GT_feature_operations': 0, 'automatic_retry': False,
                  'full_independent_development_cycle_claimed': False}
        try:
            env = dict(os.environ, CUDA_VISIBLE_DEVICES='', PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8',
                       OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2')
            command = [sys.executable, '-B', '-X', 'utf8', str(CHILD), '--freeze-sha256', args.freeze_sha256,
                       '--bundle-sha256', bundle['sha256']]
            job.start(command, env, ROOT, 8192)
            helper.bind_owned_CPU_two_processors(job)
            record['private_job'] = dict(job.evidence)
            save('owned-diagnosis-start-v1.json', record)
            job.resume()
            while job.poll() is None:
                child.require(not stop.is_set() and not child.stopped(), 'our_STOP_cleanup_only_our_Job')
                time.sleep(.1)
            record['exit_code'] = job.poll()
        finally:
            record['cleanup'] = job.cleanup()
            record['cleanup_verified'] = record['cleanup'] == {'cleanup_verified': True, 'remaining_processes': 0}
            try:
                child.sources(freeze)
                child.qualify_closed(refs)
                record['source_post_verified'] = True
            except Exception as error:
                record.update(source_post_verified=False, source_error_type=type(error).__name__)
            record['elapsed_seconds'] = time.monotonic() - started
            resultpath = QA / 'diagnosis-result-v1.json'
            if resultpath.exists():
                record['closed_result'] = pin(resultpath)
                result = child.document(record['closed_result'])
                if (result.get('state') == 'complete_saved_metadata_diagnosis_and_next_prerequisites'
                        and result.get('source_post_verified') is True and record.get('exit_code') == 0
                        and record['cleanup_verified'] is record['source_post_verified'] is True):
                    record['state'] = 'complete_owned_nativeAug_saved_metadata_diagnosis'
            save('owned-diagnosis-completion-v1.json', record)
        child.require(record.get('exit_code') == 0 and record['cleanup_verified'] is record['source_post_verified'] is True
                      and record['state'] == 'complete_owned_nativeAug_saved_metadata_diagnosis', 'closed_own_diagnosis_required')
        return pin(QA / 'owned-diagnosis-completion-v1.json')

    phase = Phase('observe_closed_nativeAug_then_owned_metadata_diagnosis', (), frozenset({'local_CPU2_metadata'}), readiness, execute,
                  {'state': 'complete_owned_nativeAug_saved_metadata_diagnosis', 'exit_code': 0,
                   'cleanup_verified': True, 'source_post_verified': True})
    result = run_phases((phase,), QA / 'handoff-v1')
    print(json.dumps({'state': result['state'], 'completion': pin(QA / 'handoff-v1/completion.json'),
                      'full_independent_development_cycle_claimed': False}))
    return 0 if result['state'] == 'complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
