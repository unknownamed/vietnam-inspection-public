"""Materialize only already local, disjoint REF rows; no model, SSH or DEV selection."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import os
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / 'qa-output/surface7b-residual32-GTweight-REFappend-local-head-v1'
OUT = ROOT / 'runtime/surface7b-residual32-GTweight-REFappend-inputs-v1'
PINS = {
 'qa-output/surface7b-TRAIN-margin-summary-v1/inputs-v1.json': '309e4a5ab3698a8ffbb71af4b7e88fde3f34072b4bf88089ce341256409a55b2',
 'runtime/surface7b-hardnegative-local-head-v1/inputs/selection.json': '033510fd6356e88b8f42d9bb497cb5a1332e5c3c740f4e93a65aaea1fa0c35f6',
 'qa-output/surface7b-bbox-patch-head-v1/normal-bank-adaptation-v1.json': '37974b9c9b7ff09d5b7795e9eb92f1d45959fbee386f587b8d35e5139785c5e2',
}


def need(value, message):
    if not value:
        raise ValueError('REFappend_prepare_' + message)


def pin(p):
    b = p.read_bytes()
    return {'path': str(p.resolve()), 'sha256': hashlib.sha256(b).hexdigest(), 'bytes': len(b)}


def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({'state': 'inert', 'ML': 0}))
        return
    started = time.monotonic()
    docs = {}
    for name, expected in PINS.items():
        data = (ROOT / name).read_bytes()
        need(hashlib.sha256(data).hexdigest() == expected, 'metadata_SHA')
        docs[name] = json.loads(data)
    inputs, selection, alias = docs.values()
    rows = selection['rows']
    need(len(rows) == len(alias['rows']) == 32, 'REF32')
    offsets, samples, metadata = [], [], []
    for photo, (selected, old) in enumerate(zip(rows, alias['rows'])):
        need(selected['sample_id'] == old['sample_id'], 'same_REF_order')
        indices = selected['row_indices']
        need(len(indices) == len(set(indices)) == 512 and indices == sorted(indices), 'physical_sorted_order')
        need(sorted(selected['ranked_global_rows']) == indices, 'ranked_identity')
        known = set(old['row_indices'])
        need(inputs['rows'][0]['source_sample_ids'][photo*512:(photo+1)*512] == [old['sample_id']]*512, 'old_uniform_prefix')
        for position, index in enumerate(indices):
            if index not in known:
                offsets.append(photo*512+position)
                samples.append(old['sample_id'])
                metadata.append({'sample_id': old['sample_id'], 'bank_row_index': index,
                                 'source_physical_row': photo*512+position})
    need(len(offsets) == 14375 and hashlib.sha256(json.dumps(offsets, separators=(',', ':')).encode()).hexdigest() ==
         '40d051674d9239601529ff3b82dc56cafa364a33ba28fcf6a4e8a3ccd5499236', 'unique_offsets')
    need(not OUT.exists(), 'fresh_destination')
    OUT.mkdir(parents=True)
    QA.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / 'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages'))
    import numpy as np
    source = ROOT / 'runtime/surface7b-hardnegative-local-head-v1/inputs/selected-normal.f32'
    before = source.stat()
    need(not source.is_symlink() and source.is_file() and before.st_size == 268435456, 'source_size')
    digest, written = hashlib.sha256(), 0
    dest = OUT / 'additional-unique-REF-normal.f32'
    with source.open('rb') as stream, dest.open('xb') as output:
        for photo in range(32):
            need(not (QA / 'STOP').exists(), 'owned_STOP')
            chunk = stream.read(512*4096*4)
            need(len(chunk) == 512*4096*4, 'source_photo_rows')
            digest.update(chunk)
            values = np.frombuffer(chunk, dtype='<f4').reshape(512, 4096)
            need(bool(np.isfinite(values).all()) and
                 bool((np.abs(np.linalg.norm(values, axis=1)-1) <= 1e-4).all()), 'finite_unit_bank_rows')
            wanted = [offset-photo*512 for offset in offsets if photo*512 <= offset < (photo+1)*512]
            payload = values[wanted].tobytes()
            output.write(payload)
            written += len(payload)
        need(not stream.read(1), 'source_exact_end')
        output.flush()
        os.fsync(output.fileno())
    after = source.stat()
    need((before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns), 'source_changed')
    need(digest.hexdigest() == 'f2035d723acdd2a5de7bb84bf5436b77e7c5d7f202d53c41af8ae29201ef3ce2'
         and written == 235520000, 'one_read_source_SHA_and_logical_bytes')
    sys.path.insert(0, str(ROOT))
    from mnc_harness.surface7b_residual32_GTweight_REFappend_cpu_v1 import build_weights
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location('row_identity', ROOT / 'tools/score-surface7b-TRAIN-margin-local-v1.py')
    helper = module_from_spec(spec)
    spec.loader.exec_module(helper)
    expanded = copy.deepcopy(inputs)
    expanded['purpose'] = 'original33259_preserved_append14375_unique_old_linear_REF_negatives'
    expanded['rows'].append({'feature': pin(dest), 'local_identity': helper.identity(dest.stat()),
                             'labels': [False]*14375, 'source_sample_ids': samples,
                             'original_role': 'REF', 'original_GT_indices': [None]*14375})
    expanded['negative_rows'] = 44839
    expanded['original_first56_rows_unchanged'] = True
    expanded['old_linear_selection_not_new_residual_mining'] = True
    expanded['logical_selected_bytes'] = 780435456
    expanded['append_row_identity_manifest'] = metadata
    save(QA / 'inputs-v1.json', expanded)
    _, weights = build_weights(expanded)
    save(QA / 'row-weights-v1.json', weights)
    receipt = {'state': 'complete_local_unique_REF_append_inputs_no_ML',
               'sources': [{'path': n, 'sha256': sha} for n, sha in PINS.items()],
               'source_payload_SHA': digest.hexdigest(), 'source_payload_read_bytes': 268435456,
               'new_unique_rows': 14375, 'duplicate_rows_excluded': 2009, 'additional_logical_bytes': written,
               'inputs': pin(QA / 'inputs-v1.json'), 'row_weights': pin(QA / 'row-weights-v1.json'),
               'feature': pin(dest), 'row_weights_FP32_SHA': weights['row_weights_FP32_little_endian_SHA256'],
               'elapsed_seconds': time.monotonic()-started, 'new_ML_or_network': 0,
               'preserved_v4_provenance_limit': 'current_owned_FD_SHA_after_lost_original_stream_receipt_not_original_worker_SHA'}
    save(QA / 'input-materialization-v1.json', receipt)
    print(json.dumps({k: receipt[k] for k in ('state', 'new_unique_rows', 'elapsed_seconds', 'new_ML_or_network')}))


if __name__ == '__main__':
    main()
