"""Pure metadata contract for original rows plus cached native-context positives."""
import hashlib
import math
import struct

from mnc_harness import surface7b_residual32_GTweight_cpu_v1 as original

ORIGINAL_INPUT_SHA = '309e4a5ab3698a8ffbb71af4b7e88fde3f34072b4bf88089ce341256409a55b2'
NATIVE_MANIFEST_SHA = '2b6f89c8be67a2d8b834fdd0f5cdd4bd283d643236ef0ca736868e5209d0fd2a'
NATIVE_COHORT_SHA = 'c262981de45ca1b39ce28c3180cbd4195b03c75a793fd49b57ce17467fa8dab3'
NATIVE_POOL_SHA = 'e33eebb41e7a4b54c6d48bf9610e971f1a97e451de0c86697b718d3401216280'


def require(value, code):
    if value is not True:
        raise ValueError('nativeAug_' + code)


def select_native_rows(inputs, native, cohort):
    _, original_meta = original.build_weights(inputs)
    keys = {(r['source_sample_id'], r['original_GT_index']) for r in original_meta['positive_GT']}
    require(native['cohort_sha256'] == NATIVE_COHORT_SHA and native['rows'] == 1838
            and native['columns'] == 4096 and native['dtype'] == 'float32'
            and native['byte_order'] == 'little' and native['feature']['bytes'] == 30113792
            and native['feature']['sha256'] == NATIVE_POOL_SHA, 'closed_native_pool')
    require(len(native['tiles']) == len(cohort['selected_TRAIN_tiles']) == 47, 'native47tiles')
    selected, nextrow, reused = [], 0, 0
    for ordinal, (tile, expected) in enumerate(zip(native['tiles'], cohort['selected_TRAIN_tiles'])):
        require(tile['tile_ordinal'] == ordinal and tile['row_start'] == nextrow
                and tile['row_count'] == len(tile['positive_patch_indices'])
                == len(tile['positive_patch_GT_indices']), 'contiguous_aligned_native_rows')
        require(all(tile[name] == expected[name] for name in
                    ('source_sample_id', 'tile_index', 'crop_xyxy', 'positive_patch_indices', 'positive_patch_GT_indices')),
                'exact_original_TRAIN_native_GT_mapping')
        require(tile['exact_old_positive_feature_reuse'] == expected['exact_old_positive_feature_reuse'],
                'exact_old_reuse_mapping')
        for position, (patch, gt) in enumerate(zip(tile['positive_patch_indices'], tile['positive_patch_GT_indices'])):
            require((tile['source_sample_id'], gt) in keys, 'no_new_photo_or_GT')
            if tile['origin'] == 'new_forward':
                require(tile['exact_old_positive_feature_reuse'] is None, 'new_context_only')
                selected.append({'source_sample_id': tile['source_sample_id'], 'original_GT_index': gt,
                                 'native_pool_row': nextrow + position, 'tile_ordinal': ordinal,
                                 'tile_index': tile['tile_index'], 'patch_index': patch})
            else:
                require(tile['origin'] == 'exact_old_feature_reuse'
                        and tile['exact_old_positive_feature_reuse'] is not None, 'exclude_exact_reused80')
                reused += 1
        nextrow += tile['row_count']
    require(nextrow == 1838 and reused == 80 and len(selected) == 1758
            and sum(t['origin'] == 'new_forward' for t in native['tiles']) == 45,
            'exact1758_only_no_reused80')
    return selected


def build_weights(inputs):
    require(len(inputs['rows']) == 57, 'original56_plus_one_native_group')
    prefix = dict(inputs, rows=inputs['rows'][:56])
    _, old = original.build_weights(prefix)
    oldkeys = {(r['source_sample_id'], r['original_GT_index']) for r in old['positive_GT']}
    extra = inputs['rows'][56]
    require(extra['original_role'] == 'TRAIN' and len(extra['labels']) == 1758
            and extra['feature']['bytes'] == 28803072
            and all(v is True for v in extra['labels']), 'only_native_positive_append')
    groups, labels, offset = {}, [], 0
    for row in inputs['rows']:
        n = len(row['labels'])
        require(n == len(row['source_sample_ids']) == len(row['original_GT_indices'])
                and row['feature']['bytes'] == n * 16384, 'aligned_row_metadata')
        for index, (label, sid, gt) in enumerate(zip(row['labels'], row['source_sample_ids'], row['original_GT_indices'])):
            require(type(label) is bool and ((sid, gt) in oldkeys if label else gt is None), 'original_photo_local_GT_keys')
            labels.append(label)
            if label:
                groups.setdefault((sid, gt), []).append(offset + index)
        offset += n
    require(offset == 35017 and sum(labels) == 4553 and set(groups) == oldkeys
            and len(groups) == 56 and len({sid for sid, gt in groups}) == 43, 'preserve43photos56GT')
    weights, metadata = [1.0] * 35017, []
    for (sid, gt), indices in sorted(groups.items()):
        weight = struct.unpack('<f', struct.pack('<f', (4553.0 / 56.0) / len(indices)))[0]
        require(math.isfinite(weight) and weight > 0, 'finite_GT_weight')
        for index in indices:
            weights[index] = weight
        metadata.append({'source_sample_id': sid, 'original_GT_index': gt, 'positive_rows': len(indices),
                         'positive_global_rows': indices, 'positive_row_weight_FP32': weight,
                         'formula': '(4553/56)/n_GT', 'theoretical_GT_weight_sum': 4553.0 / 56.0,
                         'actual_FP32_GT_weight_sum': math.fsum(weights[i] for i in indices)})
    raw = struct.pack('<35017f', *weights)
    positive_sum = math.fsum(w for w, label in zip(weights, labels) if label)
    negative_sum = math.fsum(w for w, label in zip(weights, labels) if not label)
    require(abs(positive_sum - 4553) < .001 and negative_sum == 30464, 'same50_50_class_mass')
    return weights, {'purpose': 'original_rows_plus1758_native_context_positive_GT_equal_weights_v1',
                     'positive_GT': metadata, 'rows': 35017, 'positive_rows': 4553, 'negative_rows': 30464,
                     'original_prefix_rows': 33259, 'original_positive_rows_preserved': 2795,
                     'appended_native_positive_rows': 1758, 'excluded_exact_old_reuse_rows': 80,
                     'row_weights_FP32_little_endian_SHA256': hashlib.sha256(raw).hexdigest(),
                     'row_weights_bytes': len(raw), 'theoretical_positive_weight_sum': 4553,
                     'actual_FP32_positive_weight_sum': positive_sum, 'negative_weight_sum': negative_sum,
                     'negative_row_weight': 1, 'objective': '.5*((positive_BCE*wpos).sum()/4553 + negative_BCE.mean())',
                     'positive_class_denominator': 4553, 'negative_class_denominator': 30464,
                     'class_balance': [.5, .5], 'no_sampling_or_RNG': True, 'photo_local_GT_pair_identity': True}
