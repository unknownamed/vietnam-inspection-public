"""Stage the fixed exposed DEV175 as label-free, opaque inference inputs.

The default is inert. No SSH connection, model import or checkpoint loading.
Ground truth remains in the trusted parent dataset and is never transferred.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
from mnc_harness.development_data import DevelopmentDataPolicy, load_development_dataset
from mnc_harness.dfine_evaluation import stage_dfine_development_inputs
from mnc_harness.dfine_training import canonical, file_hash, validate_inference_request

DESTINATION = PROJECT / 'runtime/dfine-development/dev175-v1'
REMOTE = '/tmp/mnc-harness-1015/assets/dfine-dev175-v1'
MANIFEST = PROJECT / 'configs/data/solidair-surface-v1.manifest.json'
MANIFEST_SHA = '79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
EVALUATOR_SHA = 'c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'


def summary(value):
    return {key: value[key] for key in ('state', 'file_count', 'total_bytes', 'samples', 'batches',
        'batch_size', 'model_imported', 'gpu_used', 'qualified_for_final')}


def stage():
    if file_hash(MANIFEST) != MANIFEST_SHA or file_hash(PROJECT / 'mnc_harness/dfine_evaluation.py') != EVALUATOR_SHA:
        raise ValueError('dfine_dev_fixed_source_changed')
    existing = DESTINATION / 'transfer-plan.json'
    if DESTINATION.exists():
        metadata = json.loads((DESTINATION / 'preparation.json').read_bytes())
        if file_hash(existing) != metadata['transfer_plan_sha256']:
            raise ValueError('dfine_dev_saved_plan_changed')
        plan = json.loads(existing.read_bytes())
        for row in plan['files']:
            path = Path(row['local_path'])
            if not path.is_relative_to(DESTINATION) or path.is_symlink() or path.stat().st_size != row['bytes'] or file_hash(path) != row['sha256']:
                raise ValueError('dfine_dev_saved_input_changed')
        return dict(summary(metadata), reused=True)
    dataset = load_development_dataset(MANIFEST, policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    DESTINATION.mkdir(parents=True, exist_ok=False)
    request = stage_dfine_development_inputs(dataset, DESTINATION / 'inputs')
    for row in request['samples']:
        row['image_path'] = REMOTE + '/inputs/' + row['sample_id'] + '.image'
    validate_inference_request(request)
    payloads = {'dev-inputs.json': request}
    for index, start in enumerate(range(0, len(request['samples']), 25)):
        payloads[f'batches/batch-{index:02d}.json'] = validate_inference_request({
            'schema_version': 1, 'role': 'DEV_INPUTS_ONLY', 'samples': request['samples'][start:start + 25]})
    policy = {'schema_version': 1, 'policy_version': 'dfine_native1024_stride512_global100_v1',
        'tile_size': 1024, 'stride': 512, 'score_floor': .005, 'global_nms_iou': .5, 'global_top_k': 100,
        'common_top_k': 5, 'source_class': 0, 'comparison': 'score_greater_than_or_equal',
        'scores_are_calibrated_probabilities': False, 'image_threshold': .3, 'region_threshold': .1}
    payloads['inference-policy.json'] = policy
    for relative, value in payloads.items():
        path = DESTINATION / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('x', encoding='utf-8') as stream:
            stream.write(canonical(value))
    files = []
    for path in sorted(DESTINATION.rglob('*')):
        if path.is_file():
            relative = path.relative_to(DESTINATION).as_posix()
            files.append({'relative_path': relative, 'local_path': str(path), 'remote_path': REMOTE + '/' + relative,
                'bytes': path.stat().st_size, 'sha256': file_hash(path), 'mode': 0o600})
    plan = {'schema_version': 1, 'purpose': 'reviewed_dfine_label_free_exposed_dev175_v1',
        'remote_root': REMOTE, 'owner_uid': 1015, 'directory_mode': 0o700, 'samples': 175,
        'batches': 7, 'batch_size': 25, 'file_count': len(files), 'total_bytes': sum(row['bytes'] for row in files),
        'files': files, 'files_fingerprint': hashlib.sha256(canonical(files).encode()).hexdigest(),
        'source_manifest_sha256': MANIFEST_SHA, 'transfer_bytes_per_second': 8 * 1024 ** 2,
        'required_free_reserve_bytes': 16 * 1024 ** 3, 'ground_truth_transferred': False,
        'qualified_for_final': False, 'physical_identity_verified': False,
        'model_imported': False, 'gpu_used': False}
    existing.write_text(canonical(plan), encoding='utf-8')
    metadata = {key: value for key, value in plan.items() if key != 'files'}
    metadata.update(state='exposed_dev_inputs_staged_no_inference', transfer_plan_sha256=file_hash(existing),
        inference_policy_sha256=file_hash(DESTINATION / 'inference-policy.json'),
        evaluation_source_sha256=EVALUATOR_SHA,
        policy_status='fixed_before_first_dfine_dev_predictions_raw_scores_not_probabilities')
    (DESTINATION / 'preparation.json').write_text(canonical(metadata), encoding='utf-8')
    return summary(metadata)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', action='store_true')
    args = parser.parse_args()
    if not args.stage:
        print(json.dumps({'state': 'not_executed', 'model_imported': False, 'gpu_used': False}))
        return 0
    print(json.dumps(stage()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
