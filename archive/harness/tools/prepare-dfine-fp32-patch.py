"""Prepare a separate five-file full-FP32 worker bundle; copy no photos."""
from pathlib import Path
import hashlib
import json

PROJECT = Path(__file__).resolve().parent.parent
ROOT = '/tmp/mnc-harness-1015/assets/dfine-fp32-v5'
ORIGINAL = '/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2'
DESTINATION = PROJECT / 'runtime/dfine-development/fp32-v5'
WORKER_SHA = '1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    worker = PROJECT / 'mnc_harness/adapters/dfine_worker_v4.py'
    geometry = PROJECT / 'mnc_harness/dfine_training.py'
    if WORKER_SHA is None or sha(worker) != WORKER_SHA:
        raise ValueError('dfine_fp32_worker_not_frozen_or_changed')
    if sha(geometry) != '410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2':
        raise ValueError('dfine_fp32_geometry_changed')
    assets = json.loads((PROJECT / 'runtime/dfine-development/lab-stage-v2/assets.v2.json').read_bytes())
    if assets['source_root'] != ORIGINAL + '/source' or assets['weights_path'] != ORIGINAL + '/weights/dfine_x_coco.pth':
        raise ValueError('dfine_fp32_original_assets_changed')
    assets['runtime_pins'] = [
        {'path': ROOT + '/code/mnc_harness/adapters/dfine_worker.py', 'sha256': WORKER_SHA},
        {'path': ROOT + '/code/mnc_harness/dfine_training.py', 'sha256': sha(geometry)}]
    DESTINATION.mkdir(parents=True, exist_ok=True)
    asset_path = DESTINATION / 'assets.v5.json'
    publish(asset_path, canonical(assets))
    members = [('code/mnc_harness/__init__.py', PROJECT / 'mnc_harness/__init__.py'),
        ('code/mnc_harness/adapters/__init__.py', PROJECT / 'mnc_harness/adapters/__init__.py'),
        ('code/mnc_harness/adapters/dfine_worker.py', worker),
        ('code/mnc_harness/dfine_training.py', geometry), ('assets.v5.json', asset_path)]
    plan = {'schema_version': 1, 'purpose': 'full_fp32_model_loss_backward_v5', 'owner_uid': 1015,
        'root': ROOT, 'original_asset_root': ORIGINAL, 'original_transfer_plan_sha256':
        'f36b5081b38bb1d7a57585194f9a2c06ef6302a0d67503816f7b85ea1ca7c219',
        'historical_worker_sha256': '6f86ba1a43ef5f06f7558c8a1b4002b1297fc54eaf24ca1e1ab1caae285a1045',
        'worker_sha256': WORKER_SHA, 'preserves_original_labels_splits_images': True,
        'model_imported': False, 'gpu_used': False,
        'files': [{'relative_path': name, 'local_path': str(path), 'input_name': f'patch-{index}.bin',
            'bytes': path.stat().st_size, 'sha256': sha(path), 'mode': 0o600}
            for index, (name, path) in enumerate(members)]}
    path = DESTINATION / 'patch-plan.json'
    publish(path, canonical(plan))
    print(json.dumps({'state': 'five_file_fp32_patch_prepared', 'files': len(plan['files']),
        'bytes': sum(row['bytes'] for row in plan['files']), 'plan_sha256': sha(path),
        'worker_sha256': WORKER_SHA, 'original_images_copied': 0, 'gpu_used': False}))


def publish(path, raw):
    if path.exists():
        if path.read_bytes() != raw:raise ValueError('dfine_fp32_existing_local_artifact_preserved')
    else:
        with path.open('xb') as stream:stream.write(raw)


if __name__ == '__main__':
    prepare()
