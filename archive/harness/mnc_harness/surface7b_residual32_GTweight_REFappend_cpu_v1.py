"""Original GT weights, with only disjoint previously selected REF negatives added."""
from mnc_harness import surface7b_residual32_GTweight_cpu_v1 as original
import hashlib
import struct


def build_weights(inputs):
    original.require(len(inputs['rows']) == 57, 'REFappend57groups')
    prefix = dict(inputs, rows=inputs['rows'][:56])
    weights, metadata = original.build_weights(prefix)
    extra = inputs['rows'][56]
    original.require(extra['original_role'] == 'REF' and len(extra['labels']) == 14375
                     and extra['feature']['bytes'] == 235520000, 'REFappend_count_role')
    allowed = set(prefix['rows'][0]['source_sample_ids'])
    original.require(set(extra['source_sample_ids']) == allowed and
                     len(extra['original_GT_indices']) == 14375 and
                     all(x is False for x in extra['labels']) and
                     all(x is None for x in extra['original_GT_indices']), 'REFappend_labels')
    weights += [1.0] * 14375
    metadata.update(purpose='original_GT_weights_plus_unique_old_linear_REF_negatives_v1',
                    rows=47634, negative_rows=44839, negative_class_denominator=44839,
                    negative_weight_sum=44839, row_weights_bytes=47634 * 4,
                    original_prefix_rows=33259, appended_REF_negative_rows=14375,
                    objective='.5*((positive_BCE*wpos).sum()/2795 + ALL44839negative_BCE.mean())')
    metadata['row_weights_FP32_little_endian_SHA256'] = hashlib.sha256(
        struct.pack('<47634f', *weights)).hexdigest()
    return weights, metadata
