"""Replay existing CPU raw predictions on the predeclared DINO screen32.

Metadata and shared arithmetic only. No model, weights, image read, inference,
training, server, or process is launched. Each historical native policy stays
unchanged; DINO's diagnostic threshold is not imposed on other model families.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
COHORT = ('configs/comparison/dinov3-screen32-v1.json', 'e9446e985626e17d003b1920ce0179c1fb5fefd43aef44fd2472729c162d4a6e')
MEMBERSHIP = '341d464d9b8c6b4bcf59410dc986be522ec44b872bded8cee051854bd57f7bb2'
DATASET = ('configs/data/solidair-surface-v1.manifest.json', '79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6')
SOURCES = {'mnc_harness/comparison.py': '5fb7bae153c52ac46eca4993603ebbd2ceb9e5bc91d00846d782a1c5ad5d74d1',
           'mnc_harness/development_data.py': '24fcf286fe59d92dfce812dc9dd8edefdb938eaf0706228e7661e2ee38eefc5f',
           'mnc_harness/evaluation.py': '8064057238fa238f9f7de7e8e48cb1da786192c055448d997536dcb89b9da6bf',
           'mnc_harness/adapters/rtdetr.py': '9f2c58ccdbbb60f54495fa2bc1f330abe1a2750cf08f3b92a0f0397e40b6f8dc'}
CACHES = {
    'RT-DETR-R18': {'config': ('configs/comparison/rtdetr-r18.json', 'f08477e19c04555bfb33ac17ee2ca9ccce56b2eb7835e9e932cd8aed9c52d2c2'),
                   'root': 'runtime/model-comparison/rtdetr-r18-00000000-0000-4000-8000-95281923dbc6',
                   'result_sha256': 'afafe5ca9b9d39ccf628efdf8618b45e0570d3601e6ba7c8978147b7006095d6'},
    'Faster-R-CNN': {'config': ('configs/comparison/fasterrcnn-r50-fpn-v2.json', 'c819f8ad8c6d2effc9a0a8543e8898130398f5e7c85d31d27279b51a175b34ff'),
                    'root': 'runtime/model-comparison/fasterrcnn-r50-fpn-v2-00000000-0000-4000-8000-f01bfee2527d',
                    'result_sha256': '5fe2e6cdd01bdea001835c69ee17f31ba6779b97daaeb0f395c9148365574c18'}}


def require(ok, code):
    if ok is not True: raise ValueError('screen32_historical_' + code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, expected=None, limit=8 * 1024**2):
    path = Path(path)
    require(path.is_file() and 0 < path.stat().st_size <= limit, 'bounded_metadata_required')
    raw = path.read_bytes()
    require(expected is None or sha(raw) == expected, 'pinned_metadata_changed')
    return json.loads(raw), {'path': str(path), 'sha256': sha(raw), 'bytes': len(raw)}


def replay_cache(cache, dataset):
    from mnc_harness.comparison import canonical_sha, predictions_from_result
    candidate, config_pin = read(ROOT / cache['config'][0], cache['config'][1])
    run = (ROOT / cache['root']).resolve()
    prior, prior_pin = read(run / 'result.json', cache['result_sha256'])
    require(prior['candidate_id'] == candidate['candidate_id'] and prior['candidate_sha256'] == canonical_sha(candidate)
            and prior['native_policy']['complete'] is True and len(prior['receipts']) == 7, 'original_complete175_result_required')
    descriptors = {row.sample_id: row for row in dataset.model_inputs('DEV')}
    native, common, proofs = {}, {}, []
    for retained in prior['receipts']:
        path = Path(retained['artifact']).resolve()
        require(path.parent == run / 'results' and path.name.startswith('batch-'), 'fixed_cached_batch_required')
        artifact, artifact_pin = read(path, retained['sha256'])
        require(artifact['candidate'] == candidate, 'original_candidate_policy_changed')
        result = artifact['result']; requested = []
        for row in result['samples']:
            identity = row['sample_id']; descriptor = descriptors.get(identity)
            require(descriptor is not None and identity not in native
                    and row['image_sha256'] == descriptor.image_sha256
                    and row['image_width'] == descriptor.width and row['image_height'] == descriptor.height,
                    'same_DEV_identity_image_hash_and_dimensions_required')
            requested.append({'sample_id': identity, 'image_path': str(run / 'inputs' / (identity + '.png')),
                              'image_sha256': descriptor.image_sha256, 'image_width': descriptor.width, 'image_height': descriptor.height})
        request = {'schema_version': 1, 'device': 'cpu', 'samples': requested}
        receipt_path = Path(artifact['receipt_path']).resolve()
        require(receipt_path == Path(retained['receipt']).resolve() and receipt_path.name == 'receipt.json'
                and receipt_path.parent.parent == run / 'workers', 'same_owned_receipt_path_required')
        receipt, receipt_pin = read(receipt_path)
        require(receipt == artifact['receipt'] and receipt['state'] == 'succeeded'
                and receipt['cleanup_verified'] is True and receipt['payload_cleanup_verified'] is True
                and type(receipt['remaining_processes']) is int and receipt['remaining_processes'] == 0
                and receipt['request_sha256'] == artifact['request_sha256'] == canonical_sha(request)
                and receipt['manifest_sha256'] == canonical_sha(candidate)
                and receipt['worker_module'] == 'mnc_harness.adapters.comparison_worker'
                and receipt['process_group'] == 'private_windows_job' and receipt['max_cpu_threads'] == 4,
                'original_owned_success_and_cleanup_required')
        native.update(predictions_from_result(result, candidate, request))
        common.update(predictions_from_result(result, candidate, request, common_cap=5))
        proofs.append({'batch': artifact_pin, 'original_owned_receipt': receipt_pin,
                       'exact_neutral_request_reconstructed': True})
    require(set(native) == set(common) == set(descriptors) and len(native) == 175, 'full_cached175_coverage_required')
    return candidate, native, common, {'candidate_config': config_pin, 'original_full175_result': prior_pin, 'batches': proofs}


def score():
    for path, expected in SOURCES.items():
        require(sha((ROOT / path).read_bytes()) == expected, 'shared_scoring_source_changed')
    from mnc_harness.comparison import evaluate_development_predictions
    from mnc_harness.development_data import DevelopmentDataPolicy, load_development_dataset
    cohort, cohort_pin = read(ROOT / COHORT[0], COHORT[1])
    read(ROOT / DATASET[0], DATASET[1])
    require(len(cohort['sample_ids']) == len(set(cohort['sample_ids'])) == 32
            and cohort['membership_sha256'] == sha(canonical(sorted(cohort['sample_ids']))) == MEMBERSHIP,
            'predeclared32_membership_required')
    dataset = load_development_dataset(ROOT / DATASET[0], policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    selected = set(cohort['sample_ids']); labels = tuple(row for row in dataset.trusted_labels('DEV') if row.sample_id in selected)
    require((len(labels), sum(row.is_defect for row in labels), sum(not row.is_defect for row in labels), sum(len(row.boxes) for row in labels))
            == (32, 12, 20, 20), 'same32_original_GT_required')
    view = SimpleNamespace(manifest=dataset.manifest, manifest_sha256=dataset.manifest_sha256,
                           trusted_labels=lambda role: labels if role == 'DEV' else ())
    models = {}
    for name, cache in CACHES.items():
        candidate, native, common, provenance = replay_cache(cache, dataset)
        reports = {key: evaluate_development_predictions(view, {identity: predictions[identity] for identity in selected}, iou_threshold=.5)
                   for key, predictions in (('native_policy', native), ('common_top5', common))}
        require(all(value['complete'] for value in reports.values()), 'complete_screen32_required')
        models[name] = {'candidate_id': candidate['candidate_id'], 'unchanged_original_policy': candidate['policy'],
                        'DINO_diagnostic_cutoff_applied': False, 'screen32': reports, 'historical_execution_provenance': provenance}
    require(all(name not in sys.modules for name in ('torch', 'torchvision', 'transformers')), 'no_ML_runtime_import_required')
    return {'schema_version': 1, 'purpose': 'predeclared_screen32_historical_raw_replay_v1',
            'source_sha256': sha(Path(__file__).read_bytes()), 'cohort': cohort_pin, 'membership_sha256': MEMBERSHIP,
            'counts': {'images': 32, 'positive': 12, 'normal': 20, 'ground_truth_instances': 20},
            'shared_scoring_source_pins': SOURCES, 'models': models, 'new_model_inference_performed': False,
            'checkpoint_or_image_bytes_read': False, 'original_files_modified': False,
            'cohort_selected_before_new_DINO_predictions': True, 'role': 'previously_exposed_development_screening',
            'independent_final_test': False, 'factory_qualified': False, 'final_model_selected': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--score', action='store_true')
    parser.add_argument('--output', default='qa-output/dinov3-screen32-historical-v1.json'); args = parser.parse_args(argv)
    if not args.score:
        print(json.dumps({'state': 'inert_no_inference_or_scoring'})); return 0
    result = score(); target = (ROOT / args.output).resolve(); raw = canonical(result)
    require(target.is_relative_to((ROOT / 'qa-output').resolve()), 'owned_QA_output_required')
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists(): require(target.read_bytes() == raw, 'preserve_existing_result')
    else:
        with target.open('xb') as stream: stream.write(raw)
    print(json.dumps({'state': 'historical_raw_screen32_scored_no_new_inference', 'path': str(target), 'sha256': sha(raw),
                      'models': {name: value['screen32']['native_policy']['counts'] for name, value in result['models'].items()}}))
    return 0


if __name__ == '__main__': raise SystemExit(main())
