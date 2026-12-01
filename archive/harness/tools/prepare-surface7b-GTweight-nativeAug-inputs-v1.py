"""One necessary local native-pool read; materialize only1758 new-context rows, no ML."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import os
import stat
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / 'qa-output/surface7b-residual32-GTweight-nativeAug-local-head-v1'
OUT = ROOT / 'runtime/surface7b-residual32-GTweight-nativeAug-inputs-v1'
ORIGINAL = 'qa-output/surface7b-TRAIN-margin-summary-v1/inputs-v1.json'
NATIVE = 'qa-output/surface7b-native-grid-execution-v1/00000000-0000-4000-8000-9acb0b0af0a5/received-positive-pool.json'
COHORT = 'qa-output/surface7b-native-grid-TRAIN-v1/cohort-v1.json'
HELPER = 'mnc_harness/surface7b_residual32_GTweight_nativeAug_cpu_v1.py'
EXPECTED = {ORIGINAL: '309e4a5ab3698a8ffbb71af4b7e88fde3f34072b4bf88089ce341256409a55b2',
            NATIVE: '2b6f89c8be67a2d8b834fdd0f5cdd4bd283d643236ef0ca736868e5209d0fd2a',
            COHORT: 'c262981de45ca1b39ce28c3180cbd4195b03c75a793fd49b57ce17467fa8dab3'}


def need(value, code):
    if value is not True:
        raise ValueError('nativeAug_materialize_' + code)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf8')


def small(path, limit=16 * 1024**2):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and 0 < before.st_size <= limit, 'bounded_regular_metadata')
    raw = path.read_bytes()
    need(identity(before) == identity(path.lstat()), 'metadata_unchanged')
    return raw


def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, getattr(s, 'st_file_attributes', 0)]


def pin(path):
    path = Path(path)
    raw = small(path)
    return {'path': str(path.resolve()), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def save(path, value):
    with path.open('xb') as stream:
        stream.write(encoded(value))
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--source-freeze')
    parser.add_argument('--source-freeze-sha256')
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({'state': 'inert_source_only', 'ML': 0}))
        return
    need(bool(args.source_freeze) and bool(args.source_freeze_sha256), 'Root_freeze_required')
    freeze_raw = small(args.source_freeze)
    need(hashlib.sha256(freeze_raw).hexdigest() == args.source_freeze_sha256, 'Root_freeze_SHA')
    freeze = json.loads(freeze_raw)
    need(freeze['review_state'] == 'Root_reviewed_frozen', 'Root_review')
    pins = {str((ROOT / r['path']).resolve()): r for r in freeze['source_pins']}
    need(len(pins) == len(freeze['source_pins']), 'unique_source_pins')
    def check():
        for path, expected in pins.items():
            raw = small(path)
            need(len(raw) == expected['bytes'] and hashlib.sha256(raw).hexdigest() == expected['sha256'], 'frozen_source_changed')
    check()
    for name in (ORIGINAL, NATIVE, COHORT, HELPER, 'mnc_harness/surface7b_residual32_GTweight_cpu_v1.py',
                 'mnc_harness/__init__.py', 'configs/training/surface7b-residual32-GTweight-nativeAug-head200-v1.plan.json',
                 Path(__file__).resolve()):
        need(str((ROOT / name).resolve()) in pins, 'required_source_frozen')
    docs = {}
    for name, digest in EXPECTED.items():
        raw = small(ROOT / name)
        need(hashlib.sha256(raw).hexdigest() == digest, 'exact_original_metadata')
        docs[name] = json.loads(raw)
    original, native, cohort = docs[ORIGINAL], docs[NATIVE], docs[COHORT]
    reportref = native['extraction_report']
    report_raw = small(reportref['path'])
    need(len(report_raw) == reportref['bytes'] and hashlib.sha256(report_raw).hexdigest() == reportref['sha256'], 'closed_native_report_pin')
    report = json.loads(report_raw)
    need(report['state'] == 'complete_extraction_untrained' and report['exit_code'] == 0
         and report['cleanup_verified'] is report['source_post_verified'] is report['ssh_connection_closed'] is True
         and len(report['audits']) == 2 and report['new_model_forwards'] == 45, 'closed_native_extraction')
    sys.path.insert(0, str(ROOT))
    from mnc_harness.surface7b_residual32_GTweight_nativeAug_cpu_v1 import select_native_rows, build_weights
    selected = select_native_rows(original, native, cohort)
    need(not OUT.exists() and not (QA / 'input-materialization-v1.json').exists(), 'single_fresh_materialization')
    OUT.mkdir(parents=True)
    QA.mkdir(parents=True, exist_ok=True)
    save(QA / 'input-materialization-once-claim-v1.json', {'source_freeze_sha256': args.source_freeze_sha256, 'retry': False})
    started = time.monotonic()
    result = {'state': 'failed_materialization_preserved_no_retry', 'source_freeze': pin(args.source_freeze),
              'native_manifest': pin(ROOT / NATIVE), 'original_input': pin(ROOT / ORIGINAL),
              'native_pool_application_read_bytes': 0, 'new_ML_or_network': 0}
    try:
        sys.path.insert(0, str(ROOT / 'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages'))
        import numpy as np
        source = Path(native['feature']['path'])
        before = source.lstat()
        need(stat.S_ISREG(before.st_mode) and not source.is_symlink() and before.st_nlink == 1
             and not getattr(before, 'st_file_attributes', 0) & 0x400 and before.st_size == 30113792, 'native_pool_regular_size')
        output = OUT / 'additional-native-positive.f32'
        source_hash, output_hash, written = hashlib.sha256(), hashlib.sha256(), 0
        with source.open('rb') as stream, output.open('xb') as dest:
            need(identity(before) == identity(os.fstat(stream.fileno())), 'native_FD_before')
            for tile in native['tiles']:
                need(not (QA / 'STOP').exists() and not (OUT / 'STOP').exists(), 'our_STOP')
                raw = stream.read(tile['row_count'] * 16384)
                need(len(raw) == tile['row_count'] * 16384, 'complete_native_tile')
                source_hash.update(raw)
                result['native_pool_application_read_bytes'] += len(raw)
                values = np.frombuffer(raw, dtype='<f4').reshape(tile['row_count'], 4096)
                need(bool(np.isfinite(values).all()) and bool((np.abs(np.linalg.norm(values, axis=1) - 1) <= 1e-4).all()), 'finite_unit_normalized_FP32')
                if tile['origin'] == 'new_forward':
                    dest.write(raw)
                    output_hash.update(raw)
                    written += len(raw)
            need(not stream.read(1) and identity(before) == identity(os.fstat(stream.fileno())) == identity(source.lstat()), 'native_FD_after_exact_end')
            dest.flush()
            os.fsync(dest.fileno())
        need(source_hash.hexdigest() == native['feature']['sha256'] and result['native_pool_application_read_bytes'] == 30113792
             and written == 28803072, 'one_pass_native_pool_SHA')
        feature = {'path': str(output.resolve()), 'sha256': output_hash.hexdigest(), 'bytes': written}
        expanded = copy.deepcopy(original)
        expanded.pop('original_CAL_normal_maxima', None)
        expanded.pop('fixed_CAL_cut', None)
        expanded.update(purpose='original33259_preserved_append1758_cached_native_context_positive_rows_v1',
                        positive_rows=4553, negative_rows=30464, logical_selected_bytes=573718528,
                        raw_source_bytes_one_pass=573718528, original_prefix_raw_source_bytes_one_pass=544915456,
                        original_first56_rows_unchanged=True, original_inputs_sha256=EXPECTED[ORIGINAL],
                        native_positive_manifest_sha256=EXPECTED[NATIVE], appended_native_positive_rows=1758,
                        excluded_exact_old_reuse_rows=80, appended_native_row_identities=selected,
                        IO_scope={'materialization_native_pool_read_bytes': 30113792, 'materialization_output_bytes': 28803072,
                                  'training_one_pass_feature_application_bytes': 573718528, 'physical_device_IO_bytes': None})
        expanded['rows'].append({'feature': feature, 'local_identity': identity(output.lstat()), 'original_role': 'TRAIN',
                                 'labels': [True] * 1758, 'source_sample_ids': [r['source_sample_id'] for r in selected],
                                 'original_GT_indices': [r['original_GT_index'] for r in selected]})
        _, weights = build_weights(expanded)
        save(QA / 'inputs-v1.json', expanded)
        save(QA / 'row-weights-v1.json', weights)
        result.update(state='complete_local_nativeAug_inputs_no_ML', inputs=pin(QA / 'inputs-v1.json'),
                      row_weights=pin(QA / 'row-weights-v1.json'), feature=feature,
                      row_weights_FP32_SHA=weights['row_weights_FP32_little_endian_SHA256'], original_rows_preserved=33259,
                      appended_native_positive_rows=1758, excluded_exact_old_reuse_rows=80, finite_unitnorm_verified=True,
                      native_pool_SHA=source_hash.hexdigest(), training_one_pass_feature_application_bytes=573718528)
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error)[:240])
    finally:
        try:
            check()
            result['source_post_verified'] = True
        except Exception as error:
            result.update(source_post_verified=False, source_error_type=type(error).__name__)
        result['elapsed_seconds'] = time.monotonic() - started
        save(QA / 'input-materialization-v1.json', result)
    need(result['state'] == 'complete_local_nativeAug_inputs_no_ML' and result['source_post_verified'] is True, 'successful_materialization_and_sourcepost')
    print(json.dumps({'state': result['state'], 'inputs': result['inputs'], 'row_weights': result['row_weights'],
                      'feature': result['feature'], 'new_ML_or_network': 0}))


if __name__ == '__main__':
    main()
