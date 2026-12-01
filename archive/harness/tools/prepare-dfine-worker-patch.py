"""Prepare five new correction assets; retain every original TRAIN asset."""
from pathlib import Path
import hashlib
import json

PROJECT = Path(__file__).resolve().parent.parent
ROOT = '/tmp/mnc-harness-1015/assets/dfine-pixel-contract-v3'
ORIGINAL = '/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2'
DESTINATION = PROJECT / 'runtime/dfine-development/pixel-contract-v3'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


worker = PROJECT / 'mnc_harness/adapters/dfine_worker_v2.py'
geometry = PROJECT / 'mnc_harness/dfine_training.py'
assert sha(worker) == '83ad4bfff67231ac0e851d4d389aa733622bec7efa8eb68a06ece0ce3654d3a7'
assert sha(geometry) == '410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
assets = json.loads((PROJECT / 'runtime/dfine-development/lab-stage-v2/assets.v2.json').read_bytes())
assert assets['source_root'] == ORIGINAL + '/source'
assert assets['weights_path'] == ORIGINAL + '/weights/dfine_x_coco.pth'
assets['runtime_pins'] = [{'path': ROOT + '/code/mnc_harness/adapters/dfine_worker.py', 'sha256': sha(worker)},
    {'path': ROOT + '/code/mnc_harness/dfine_training.py', 'sha256': sha(geometry)}]
DESTINATION.mkdir(parents=True, exist_ok=True)
asset_path = DESTINATION / 'assets.v3.json'
if asset_path.exists():
    assert asset_path.read_bytes() == canonical(assets)
else:
    with asset_path.open('xb') as stream:
        stream.write(canonical(assets))
members = [('code/mnc_harness/__init__.py', PROJECT / 'mnc_harness/__init__.py'),
    ('code/mnc_harness/adapters/__init__.py', PROJECT / 'mnc_harness/adapters/__init__.py'),
    ('code/mnc_harness/adapters/dfine_worker.py', worker),
    ('code/mnc_harness/dfine_training.py', geometry), ('assets.v3.json', asset_path)]
plan = {'schema_version': 1, 'purpose': 'source_rgb_digest_correction_only_v3', 'owner_uid': 1015,
    'root': ROOT, 'original_asset_root': ORIGINAL, 'original_transfer_plan_sha256':
    'f36b5081b38bb1d7a57585194f9a2c06ef6302a0d67503816f7b85ea1ca7c219',
    'historical_worker_sha256': 'be1ac33a10495ff0c23024b39e40faef7811f223a136178c9eafd0cc78f60948',
    'worker_sha256': sha(worker), 'preserves_original_labels_splits_images': True,
    'model_imported': False, 'gpu_used': False,
    'files': [{'relative_path': name, 'local_path': str(path), 'input_name': f'patch-{index}.bin',
        'bytes': path.stat().st_size, 'sha256': sha(path), 'mode': 0o600}
        for index, (name, path) in enumerate(members)]}
path = DESTINATION / 'patch-plan.json'
if path.exists():
    assert path.read_bytes() == canonical(plan)
else:
    with path.open('xb') as stream:
        stream.write(canonical(plan))
print(json.dumps({'state': 'five_file_patch_prepared', 'files': len(plan['files']),
    'bytes': sum(row['bytes'] for row in plan['files']), 'plan_sha256': sha(path),
    'worker_sha256': sha(worker), 'original_images_copied': 0, 'gpu_used': False}))
