"""Export the pinned saved1000 model tensors once into a fresh relative bundle.

Does not build a model, run inference, install packages or copy a virtualenv.
Run explicitly with the existing reviewed CPU Python, not the CUDA environment.
"""
from __future__ import annotations

from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mnc_harness.adapters import rtdetr_portable_cpu_v1 as profile

SOURCE_MANIFEST = ROOT / 'configs/models/rtdetr_r18_focus1000_development_v1.json'
SOURCE_MANIFEST_SHA = '5ad8471bccda4659347a4a4a6f38bf784c4ff8e634ef7f02ee35bd9857a89d96'
SOURCE_HEADERS = {'state': 'intermediate', 'completed_updates': 1000, 'next_cursor': 1000,
    'phase_cursor': 400, 'run_id': '00000000-0000-4000-8000-2729a13e9cc3',
    'worker_sha256': 'a822c4bfba20ce42c60f701bce07b828bbe9adc706baba75bcf65262bb88f19e',
    'plan_sha256': 'c0d9b0feeeaeaa970f926028c308da1dacb01240759294d77407a4a5ac7d3591',
    'training_trajectory_id': profile.TRAJECTORY,
    'initial_checkpoint_sha256': '32f9c5f649dd30d1030403193b2ff394e19174d5cd06caa334b67d92428af290',
    'inherited_GPU_updates': 600, 'inherited_CPU_updates': 3600}


def spec(path):
    return {'sha256': profile.baseline.file_sha256(path), 'bytes': path.stat().st_size}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    return spec(path)


def source_model(loaded):
    if (type(loaded) is not dict or any(type(loaded.get(k)) is not type(v) or loaded[k] != v for k, v in SOURCE_HEADERS.items())
            or not isinstance(loaded.get('model'), dict) or not loaded['model']):
        raise ValueError('The exact qualified saved1000 fullstate is required')
    return loaded['model']


def export(source, output):
    if SOURCE_MANIFEST.stat().st_size > 256 * 1024 or spec(SOURCE_MANIFEST)['sha256'] != SOURCE_MANIFEST_SHA:
        raise ValueError('Reviewed source profile changed')
    original = json.loads(SOURCE_MANIFEST.read_text(encoding='utf-8'))
    source = Path(source).resolve(strict=True)
    if source.is_symlink() or spec(source) != {'sha256': profile.SOURCE_CP_SHA, 'bytes': profile.SOURCE_CP_BYTES}:
        raise ValueError('The exact saved1000 checkpoint is required')
    output = Path(output).resolve()
    if output.exists() or output == ROOT or source.is_relative_to(output):
        raise ValueError('A fresh output bundle directory is required')
    import torch
    if torch.__version__.split('+')[0] != '2.9.1' or torch.version.cuda is not None:
        raise ValueError('The reviewed CPU-only Torch2.9.1 runtime is required')
    loaded = torch.load(source, map_location='cpu', weights_only=True)
    state = source_model(loaded)
    if any(type(k) is not str or not isinstance(v, torch.Tensor) or v.device.type != 'cpu' for k, v in state.items()):
        raise ValueError('Only named CPU model tensors may be exported')
    tensor_count, numel = len(state), sum(v.numel() for v in state.values())
    output.mkdir(parents=True, exist_ok=False)
    model_path = output / 'assets/model/checkpoint.pt'
    model_path.parent.mkdir(parents=True, exist_ok=False)
    payload = {**profile.PAYLOAD_HEADER, 'model': state}
    with model_path.open('xb') as stream:
        torch.save(payload, stream)
    model_spec = spec(model_path)
    # Tensor objects are transferred directly, without model construction,
    # casts, optimizer state, RNG state or any retained data exposure rows.
    metadata = {**profile.PAYLOAD_HEADER, 'checkpoint': model_spec,
        'model_tensor_count': tensor_count, 'model_numel': numel,
        'tensor_transfer': 'same_loaded_CPU_tensor_objects_without_cast_or_model_construction',
        'optimizer_included': False, 'RNG_included': False, 'training_exposures_included': False,
        'confidence_is_factory_probability': False, 'factory_accuracy_verified': False,
        'portable_functional_pilot': 'PENDING_NEW_RELOCATED_EXECUTION'}
    metadata_spec = write_json(output / 'assets/model/checkpoint-metadata.json', metadata)
    selected = {'schema_version': 1, 'role': 'unchanged_review_policy_for_model_only_saved1000',
        'checkpoint': model_spec, 'source_checkpoint_sha256': profile.SOURCE_CP_SHA,
        'source_policy_sha256': profile.SOURCE_POLICY_SHA, 'policy': profile.POLICY,
        'confidence_is_factory_probability': False, 'regions_require_human_review': True,
        'threshold_retuned_for_export': False, 'factory_qualified': False}
    policy_spec = write_json(output / 'assets/model/review-policy.json', selected)
    manifest = deepcopy(original)
    manifest.update(model_id='rtdetrv2-r18-focused1000-portable-development',
        model_version='savedGPU1000-model-only-' + model_spec['sha256'][:12],
        display_name='RT-DETRv2 R18 · saved1000 development ROI',
        source_project_root='assets', source_root='assets/upstream/source')
    manifest['artifacts'] = {
        'checkpoint': {'path': 'assets/model/checkpoint.pt', **model_spec},
        'checkpoint_metadata': {'path': 'assets/model/checkpoint-metadata.json', **metadata_spec},
        'selected_policy': {'path': 'assets/model/review-policy.json', **policy_spec},
        'upstream_manifest': {**original['artifacts']['upstream_manifest'], 'path': 'assets/upstream/source-file-manifest.json'},
        'upstream_archive': {**original['artifacts']['upstream_archive'], 'path': 'assets/upstream/official-source.zip'}}
    original_impl = [{'basename': Path(r['path']).name, 'sha256': r['sha256'], 'bytes': r['bytes']}
        for r in original['provenance']['source_implementation']]
    bridge_files = ('mnc_harness/adapters/rtdetr.py', 'mnc_harness/adapters/rtdetr_worker.py',
        'mnc_harness/adapters/rtdetr_portable_cpu_v1.py')
    manifest['provenance'] = {k: original['provenance'][k] for k in ('upstream_repository', 'upstream_commit',
        'upstream_license', 'training_dataset', 'dataset_license')}
    manifest['provenance'].update(status='model_only_development_export_not_operational',
        confidence_is_factory_probability=False, supports_factory_defect_subtypes=False, factory_accuracy_verified=False,
        source_checkpoint_sha256=profile.SOURCE_CP_SHA, source_checkpoint_bytes=profile.SOURCE_CP_BYTES,
        source_policy_sha256=profile.SOURCE_POLICY_SHA,
        source_implementation=[{'path': name, **spec(ROOT / name)} for name in bridge_files],
        original_implementation_reference_only=original_impl,
        development_metrics_reference_only={'exposed_DEV_images': 157, 'TP': 35, 'FN': 0, 'FP': 23, 'TN': 99,
            'location_matched_GT': 41, 'location_GT_count': 59,
            'factory_accuracy_verified': False, 'CPU_GPU_equivalence_measured': False,
            'source_score_sha256': '2041fe52fda5d5565f6b26339c3b3a5feb3c7808bdbe24eef8cd36251665ee27'})
    manifest_spec = write_json(output / 'configs/models/rtdetr_r18_focus1000_portable_v1.json', manifest)
    receipt = {'schema_version': 1, 'state': 'MODEL_ONLY_EXPORT_COMPLETE_NOT_PORTABLE_QUALIFIED',
        'source_checkpoint': {'sha256': profile.SOURCE_CP_SHA, 'bytes': profile.SOURCE_CP_BYTES},
        'model_only_checkpoint': model_spec, 'manifest': manifest_spec, 'model_tensor_count': tensor_count,
        'model_numel': numel, 'model_loads': 1, 'inference_forwards': 0,
        'optimizer_exported': False, 'RNG_exported': False, 'training_exposures_exported': False,
        'source_checkpoint_rewritten': False, 'portable_pilot': 'PENDING'}
    write_json(output / 'model-export-receipt.json', receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    receipt = export(args.source, args.output)
    print(json.dumps(receipt, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
