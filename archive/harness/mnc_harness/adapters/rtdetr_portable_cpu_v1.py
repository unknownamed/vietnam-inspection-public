"""Relative bundle binding for the reviewed R18 saved1000 inference math.

Import performs no model load, inference, installation or process creation.
The model-only export omits optimizer, RNG and training examples. Decoder
scores remain uncalibrated internal ranking values for operator review.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from types import FunctionType

from . import rtdetr as baseline, rtdetr_worker as worker

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / 'configs/models/rtdetr_r18_focus1000_portable_v1.json'
SOURCE_CP_SHA = '35bdcda122e0d332d4cf641239d3c3c43e13c48fc01a413734238f3fdc444f42'
SOURCE_CP_BYTES = 221135059
TRAJECTORY = '00000000-0000-4000-8000-413a95ef7bb8'
SOURCE_POLICY_SHA = 'a850df269151d37ce7c23f1bf160b2568f24a4a916fc9aa8eb07ed131efa89e5'
UPSTREAM_COMMIT = 'df2a96c8c3a098567a1149bf0248da6efe6d495d'
PAYLOAD_HEADER = {'schema_version': 1, 'role': 'r18_focus1000_model_only_inference',
    'source_checkpoint_sha256': SOURCE_CP_SHA, 'source_checkpoint_bytes': SOURCE_CP_BYTES,
    'completed_GPU_updates': 1000, 'training_trajectory_id': TRAJECTORY}
POLICY = {'policy_version': 'rtdetr-r18-image-gated-review-regions-v1',
    'image_threshold': 0.3202420175075531, 'region_threshold': 0.14477089047431946,
    'geometric_nms_iou': 0.5, 'visible_cap': 5,
    'region_role': 'suspected_review_region_not_confirmed_defect'}
BRIDGE_PINS = {'rtdetr.py': '9f2c58ccdbbb60f54495fa2bc1f330abe1a2750cf08f3b92a0f0397e40b6f8dc',
    'rtdetr_worker.py': 'fee97c91ee47c22ad57440b5efb623550a0041e3c5fa4c09be5ed971c927e058'}


def bundle_path(relative, *, root=None):
    """Resolve a plain relative bundle member; never accept an old PC path."""
    root = Path(root or ROOT).resolve(strict=True)
    if type(relative) is not str or '\\' in relative or ':' in relative:
        raise ValueError('A portable POSIX bundle member is required')
    part = Path(relative)
    if not relative or part.is_absolute() or '..' in part.parts or '.' in part.parts:
        raise ValueError('A plain relative bundle member is required')
    path = root / part
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise ValueError('Bundle member escaped its root')
    return path


def load_manifest(path=MANIFEST):
    path = Path(path).resolve(strict=True)
    if path != MANIFEST:
        raise ValueError('The fixed bundle model manifest is required')
    if path.stat().st_size > 256 * 1024:
        raise ValueError('A bounded model manifest is required')
    manifest = json.loads(path.read_text(encoding='utf-8'))
    for name in ('source_project_root', 'source_root'):
        manifest[name] = str(bundle_path(manifest[name]))
    for spec in manifest['artifacts'].values():
        spec['path'] = str(bundle_path(spec['path']))
    for spec in manifest['provenance']['source_implementation']:
        spec['path'] = str(bundle_path(spec['path']))
    validate_manifest(manifest)
    return manifest


def validate_manifest(manifest):
    baseline.validate_manifest(manifest)
    if (manifest['model_id'] != 'rtdetrv2-r18-focused1000-portable-development'
            or manifest['policy'] != POLICY
            or Path(manifest['source_project_root']) != ROOT / 'assets'
            or Path(manifest['source_root']) != ROOT / 'assets/upstream/source'
            or manifest['source_file_count'] != 124
            or manifest['provenance'].get('upstream_commit') != UPSTREAM_COMMIT
            or manifest['provenance'].get('source_checkpoint_sha256') != SOURCE_CP_SHA
            or manifest['provenance'].get('source_policy_sha256') != SOURCE_POLICY_SHA):
        raise ValueError('The exact portable saved1000 native policy is required')
    for spec in manifest['artifacts'].values():
        path = Path(spec['path'])
        if not path.is_absolute() or not path.resolve().is_relative_to(ROOT / 'assets'):
            raise ValueError('Portable model assets must remain inside the bundle')
    for spec in manifest['provenance']['source_implementation']:
        path = Path(spec['path'])
        if not path.is_absolute() or not path.resolve().is_relative_to(ROOT / 'mnc_harness'):
            raise ValueError('Portable bridge sources must remain inside the bundle')
    return manifest


def validate_checkpoint_payload(loaded, metadata):
    if (type(loaded) is not dict or set(loaded) != set(PAYLOAD_HEADER) | {'model'}
            or any(type(loaded.get(k)) is not type(v) or loaded[k] != v for k, v in PAYLOAD_HEADER.items())
            or not isinstance(loaded['model'], dict) or not loaded['model']
            or any(type(metadata.get(k)) is not type(v) or metadata[k] != v for k, v in PAYLOAD_HEADER.items())
            or metadata.get('optimizer_included') is not False
            or metadata.get('RNG_included') is not False
            or metadata.get('training_exposures_included') is not False):
        raise ValueError('An exact inference-only saved1000 payload is required')
    return loaded['model']


def verify_assets(manifest):
    """Validate portable local pins only; no QA receipts or original projects."""
    validate_manifest(manifest)
    for name, expected in BRIDGE_PINS.items():
        if baseline.file_sha256(Path(__file__).with_name(name)) != expected:
            raise ValueError('Reviewed native CPU inference source changed')
    artifacts = {name: baseline.artifact_path(spec) for name, spec in manifest['artifacts'].items()}
    metadata = json.loads(artifacts['checkpoint_metadata'].read_text(encoding='utf-8'))
    selected = json.loads(artifacts['selected_policy'].read_text(encoding='utf-8'))
    if (metadata.get('checkpoint') != {k: manifest['artifacts']['checkpoint'][k] for k in ('sha256', 'bytes')}
            or any(type(metadata.get(k)) is not type(v) or metadata[k] != v for k, v in PAYLOAD_HEADER.items())
            or any(metadata.get(k) is not False for k in ('optimizer_included', 'RNG_included', 'training_exposures_included', 'factory_accuracy_verified'))
            or selected.get('policy') != POLICY or selected.get('checkpoint') != metadata['checkpoint']
            or selected.get('source_checkpoint_sha256') != SOURCE_CP_SHA
            or selected.get('source_policy_sha256') != SOURCE_POLICY_SHA
            or selected.get('confidence_is_factory_probability') is not False
            or selected.get('regions_require_human_review') is not True):
        raise ValueError('Portable model-only metadata and unchanged policy differ')
    upstream = json.loads(artifacts['upstream_manifest'].read_text(encoding='utf-8'))
    entries = upstream.get('files')
    if (type(entries) is not list or len(entries) != 124 or upstream.get('commit') != UPSTREAM_COMMIT
            or upstream.get('source_archive', {}).get('sha256') != manifest['artifacts']['upstream_archive']['sha256']):
        raise ValueError('Exact complete upstream source inventory is required')
    tracked = {str(p): manifest['artifacts'][name]['sha256'] for name, p in artifacts.items()}
    for spec in manifest['provenance']['source_implementation']:
        path = baseline.artifact_path(spec)
        tracked[str(path)] = spec['sha256']
    names = set()
    source = Path(manifest['source_root'])
    for row in entries:
        if type(row) is not dict or set(row) != {'path', 'bytes', 'sha256'} or row['path'] in names:
            raise ValueError('Unique exact upstream source inventory is required')
        path = bundle_path(row['path'], root=source)
        names.add(row['path'])
        path = baseline.artifact_path({**row, 'path': str(path)})
        tracked[str(path)] = row['sha256']
    return {'artifacts': artifacts, 'upstream': upstream, 'tracked': tracked, 'metadata': metadata}


# These private-global clones preserve the reviewed model, input processing,
# tile decode, NMS, request/result ordering and worker lifetime bytecode.
run = FunctionType(worker.run.__code__, {**vars(worker), 'verify_assets': verify_assets,
    'validate_checkpoint_payload': validate_checkpoint_payload}, 'run')
main = FunctionType(worker.main.__code__, {**vars(worker), 'run': run}, 'main')


class RtdetrAdapter(baseline.RtdetrAdapter):
    def __init__(self, manifest=None, *, executor):
        self._manifest = load_manifest() if manifest is None else deepcopy(manifest)
        validate_manifest(self._manifest)
        if not callable(executor):
            raise ValueError('An explicit owned CPU inference executor is required')
        self.executor = executor
        for name in ('model_id', 'model_version', 'display_name'):
            setattr(self, name, self._manifest[name])

    predict = FunctionType(baseline.RtdetrAdapter.predict.__code__,
        {**vars(baseline), 'verify_assets': verify_assets}, 'predict', baseline.RtdetrAdapter.predict.__defaults__)
    predict.__kwdefaults__ = dict(baseline.RtdetrAdapter.predict.__kwdefaults__)


fixed_tiles = baseline.fixed_tiles
project_review_regions = baseline.project_review_regions
if __name__ == '__main__':
    raise SystemExit(main())
