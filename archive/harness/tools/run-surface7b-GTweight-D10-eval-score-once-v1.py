"""One frozen GTweight eval -> owned cleanup -> same-GT score; never retry ML."""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / 'qa-output/surface7b-residual32-GTweight-D10-eval864-v1'
PARENT = ROOT / 'tools/run-lab-surface7b-residual32-GTweight-D10-eval864-v1.py'
PREPARE_SCORE = ROOT / 'tools/prepare-surface7b-residual32-GTweight-D10-GT-score-v1.py'
OWNED_SCORE = ROOT / 'tools/run-owned-surface7b-residual32-GTweight-D10-GT-score-v1.py'
SCORER_SHA = 'd2e90370df74093a7f81aff8b5d2a1725cb787fde31860c9145fbb1e61f00087'


def pin(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def save(name, value):
    with (QA / name).open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)


def call(argv):
    result = subprocess.run([sys.executable, '-B', *map(str, argv)], cwd=ROOT,
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8'),
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    if result.returncode or len(result.stdout) > 65536:
        raise ValueError('closed_child_failure_preserve_child_receipts_no_retry')
    return json.loads(result.stdout.decode('utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--freeze')
    parser.add_argument('--freeze-sha256')
    parser.add_argument('--head-binding')
    args = parser.parse_args()
    if not args.execute:
        return 0
    freeze = pin(args.freeze)
    if freeze['sha256'] != args.freeze_sha256:
        raise ValueError('Root_exact_execution_freeze')
    contract = json.loads(Path(args.freeze).read_text(encoding='utf-8'))
    pins = {str(Path(r['path']).resolve()): r for r in contract['source_pins']}
    if contract['review_state'] != 'Root_reviewed_frozen':
        raise ValueError('Root_review')
    for path in (Path(__file__), PARENT, PREPARE_SCORE, OWNED_SCORE):
        if pin(path) != pins[str(path.resolve())]:
            raise ValueError('frozen_exact_chain_source')
    record = {'state': 'failed_chain_preserved_no_retry', 'UTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'source_freeze': freeze, 'ML_evaluation_calls': 0, 'GT_score_calls': 0,
        'normal_wall_seconds': None, 'automatic_retry': False}
    save('eval-score-chain-once-claim-v1.json', record)
    try:
        record['ML_evaluation_calls'] = 1
        actual = call([PARENT, '--execute', '--freeze', args.freeze, '--head-binding', args.head_binding])
        record['evaluation'] = actual
        if actual['state'] != 'complete_unscored' or actual['cleanup_verified'] is not True:
            raise ValueError('closed_successful_evaluation_required_before_score')
        report = actual['receipt']
        if pin(report['path']) != report:
            raise ValueError('exact_closed_evaluation_report')
        overlay = call([PREPARE_SCORE, '--report', report['path'], '--report-sha256', report['sha256'],
            '--Root-approved-scorer-sha256', SCORER_SHA])['overlay']
        record['score_overlay'] = overlay
        record['GT_score_calls'] = 1
        record['scoring'] = call([OWNED_SCORE, '--execute', '--report', report['path'], '--freeze-sha256', overlay['sha256']])
        record['state'] = 'complete_one_eval_to_owned_cleanup_to_originalGT_score'
    except Exception as error:
        record['error_type'] = type(error).__name__
        record['error_code'] = str(error)[:160] if isinstance(error, ValueError) else None
    finally:
        record['ended_UTC'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        save('eval-score-chain-completion-v1.json', record)
    print(json.dumps({'state': record['state'], 'completion': pin(QA / 'eval-score-chain-completion-v1.json')}))
    return 0 if record['state'] == 'complete_one_eval_to_owned_cleanup_to_originalGT_score' else 1


if __name__ == '__main__':
    raise SystemExit(main())
