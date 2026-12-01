"""Pure planning arithmetic for the fixed tiled PatchCore workload.

Two timing photos are not a statistical latency bound. This module neither
starts work nor authorizes an execution or a model qualification.
"""
from __future__ import annotations

import hashlib
import json
import math

PROBE_SHA256 = 'cdd58d96643487a64c1027f20f7e7bf70a614aa063525f7a318ffe2adb104c4b'
HISTORY_SHA256 = 'be3e0050363e4f7e93d64af7c985524efaf8f1289026730ab5944ea5422d8187'
TRAIN_NORMALS = 499
DEV_IMAGES = 175
DEADLINE_SECONDS = 14400
UNMEASURED = (
    'candidate_798400_row_projection_and_7984_step_coreset',
    'bank_fit_photo_decode_sampling_copies_and_sampling_journal',
    'sample_pool_3270246400_byte_write_hash_and_selected_row_reads',
    'normal_score_spool_exact_quantiles_and_threshold_metadata',
    '674_photo_staging_and_input_source_full_runtime_hashes',
    'full_DEV175_and_clean157_parent_scoring',
    'long_run_host_disk_and_shared_desktop_GPU_contention',
)


def _number(value, *, positive=False):
    if type(value) not in (float, int) or not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError('patchcore_time_nonnegative_finite_number_required')
    return float(value)


def _timing(value, count):
    keys = {'count', 'total_seconds', 'minimum_seconds', 'median_seconds', 'p90_seconds', 'maximum_seconds'}
    if type(value) is not dict or set(value) != keys or type(value['count']) is not int or value['count'] != count:
        raise ValueError('patchcore_time_complete_tile_timing_required')
    total = _number(value['total_seconds'], positive=True)
    values = [_number(value[k]) for k in ('minimum_seconds', 'median_seconds', 'p90_seconds', 'maximum_seconds')]
    if values != sorted(values) or not count*values[0]-1e-6 <= total <= count*values[-1]+1e-6:
        raise ValueError('patchcore_time_timing_summary_inconsistent')
    return total


def estimate_components(profile, *, historical_bank_elapsed_seconds, probe_noncompute_seconds,
                        additional_allowance_seconds=None):
    """Project fixed work; allowances and slowdown scenarios remain assumptions.

    The full historical bank phase is added without subtracting its whole-image
    feature work. It therefore double counts some work and is not an isolated
    measurement or an upper bound for the new coreset/IO phase.
    """
    if type(profile) is not dict or type(profile.get('tile_size')) is not int or profile['tile_size'] not in (512, 1024):
        raise ValueError('patchcore_time_fixed_tile_profile_required')
    tiles = 63 if profile['tile_size'] == 512 else 12
    if type(profile.get('tile_count')) is not int or profile['tile_count'] != tiles:
        raise ValueError('patchcore_time_tile_count_changed')
    samples = profile.get('samples')
    if type(samples) is not list or len(samples) != 2:
        raise ValueError('patchcore_time_exact_two_photo_probe_required')
    feature = []; matrix = []; overhead = []
    feature_p90 = []; matrix_p90 = []
    for sample in samples:
        if (type(sample) is not dict or sample.get('all_tile_features_finite') is not True
                or sample.get('original_grid_finite') is not True
                or type(sample.get('tile_count')) is not int or sample['tile_count'] != tiles):
            raise ValueError('patchcore_time_complete_finite_photo_required')
        f = _timing(sample.get('feature_timing'), tiles)
        n = _timing(sample.get('matrix_timing'), tiles)
        o = _number(sample.get('fusion_and_cpu_overhead_seconds'))
        whole = _number(sample.get('whole_image_pipeline_seconds'), positive=True)
        if not math.isclose(f+n+o, whole, rel_tol=1e-7, abs_tol=1e-6):
            raise ValueError('patchcore_time_photo_component_sum_changed')
        feature.append(f/tiles); matrix.append(n/tiles); overhead.append(o)
        feature_p90.append(_number(sample['feature_timing']['p90_seconds']))
        matrix_p90.append(_number(sample['matrix_timing']['p90_seconds']))
    bank = _number(historical_bank_elapsed_seconds, positive=True)
    startup = _number(probe_noncompute_seconds)
    extra = None if additional_allowance_seconds is None else _number(additional_allowance_seconds)
    forward_tiles = (2*TRAIN_NORMALS+DEV_IMAGES)*tiles
    nearest_tiles = (TRAIN_NORMALS+DEV_IMAGES)*tiles
    fusion_photos = TRAIN_NORMALS+DEV_IMAGES
    mean_f = math.fsum(feature)/2; mean_n = math.fsum(matrix)/2; mean_o = math.fsum(overhead)/2
    pieces = {'bank_fit_feature_seconds':TRAIN_NORMALS*tiles*mean_f,
        'threshold_and_DEV_feature_seconds':nearest_tiles*mean_f,
        'threshold_and_DEV_matrix_seconds':nearest_tiles*mean_n,
        'threshold_and_DEV_fusion_CPU_seconds':fusion_photos*mean_o}
    measured = math.fsum(pieces.values())
    p90_scenario = (forward_tiles*max(feature_p90)+nearest_tiles*max(matrix_p90)
                    +fusion_photos*max(overhead))
    # These are declared multipliers, not confidence intervals or measured bounds.
    base = measured+bank+startup
    scenarios = [{'measured_component_multiplier':multiplier,
        'historical_bank_aggregate_allowance_seconds':bank,
        'probe_noncompute_allowance_seconds':startup,
        'additional_unmeasured_allowance_seconds':extra,
        'total_seconds':None if extra is None else multiplier*measured+bank+startup+extra,
        'unallocated_seconds_inside_4h_before_extra':DEADLINE_SECONDS-(multiplier*measured+bank+startup)}
        for multiplier in (1., 1.5, 2.)]
    return {'schema_version':1,'purpose':'time_planning_only_two_photo_nonstatistical_extrapolation',
        'tile_size':profile['tile_size'],'tile_count':tiles,
        'workload':{'bank_fit_photos':TRAIN_NORMALS,'threshold_photos':TRAIN_NORMALS,'DEV_photos':DEV_IMAGES,
            'feature_forward_tiles':forward_tiles,'nearest_query_tiles':nearest_tiles,
            'original_fusion_photos':fusion_photos,'feature_passes_per_TRAIN_photo':2},
        'per_tile_feature_mean_seconds':mean_f,'per_tile_matrix_mean_seconds':mean_n,
        'per_photo_fusion_CPU_mean_seconds':mean_o,'measured_components_seconds':pieces,
        'measured_component_total_seconds':measured,
        'tile_p90_max_photo_overhead_scenario_seconds':p90_scenario,
        'base_plus_historical_and_probe_allowances_seconds':base,
        'historical_bank_allowance_is_isolated_coreset_measurement':False,
        'historical_bank_allowance_double_counts_some_feature_work':True,
        'unmeasured_costs':list(UNMEASURED),'scenarios':scenarios,
        'statistical_upper_bound_seconds':None,'four_hour_completion_guaranteed':False,
        'resource_admission_authorized':False,'candidate_performance_qualified':False,
        'confidence':None}


def estimate_retained(probe_raw, historical_raw, *, tile_size=512, additional_allowance_seconds=None):
    """Read only exact retained small JSON evidence; never reads model artifacts."""
    for raw, expected in ((probe_raw, PROBE_SHA256), (historical_raw, HISTORY_SHA256)):
        if type(raw) is not bytes or len(raw)>4*1024**2 or hashlib.sha256(raw).hexdigest()!=expected:
            raise ValueError('patchcore_time_retained_evidence_bytes_changed')
    def parse(raw):
        def unique(rows):
            result={}
            for key,value in rows:
                if key in result:raise ValueError('patchcore_time_duplicate_JSON_key')
                result[key]=value
            return result
        return json.loads(raw,object_pairs_hook=unique,
            parse_constant=lambda _:(_ for _ in ()).throw(ValueError('patchcore_time_nonfinite_JSON')))
    probe=parse(probe_raw);historical=parse(historical_raw)
    if (probe.get('job_id')!='00000000-0000-4000-8000-e709d28044f1'
            or probe.get('overall_verified') is not True or probe.get('cleanup_verified') is not True
            or probe.get('gpu_cleanup_verified') is not True or type(probe.get('remaining_processes')) is not int
            or probe['remaining_processes']!=0 or type(probe.get('exit_code')) is not int or probe['exit_code']!=0):
        raise ValueError('patchcore_time_actual_complete_clean_probe_required')
    result=probe['result']['value']
    if (result.get('candidate_bank_fitted') is not False or result.get('detection_evaluated') is not False
            or result.get('performance_qualified') is not False or result.get('threshold_applied') is not False):
        raise ValueError('patchcore_time_probe_scope_changed')
    profiles=[p for p in result['profiles'] if p.get('tile_size')==tile_size]
    if len(profiles)!=1:raise ValueError('patchcore_time_unique_selected_profile_required')
    progress=historical.get('last_progress', historical.get('progress'))
    if type(progress) is not dict or progress.get('phase')!='bank_completed' or progress.get('completed')!=7984:
        raise ValueError('patchcore_time_actual_historical_bank_completion_required')
    compute=_number(result['elapsed_compute_seconds'],positive=True)
    wall=_number(probe['elapsed_wall_seconds'],positive=True)
    if wall<compute:raise ValueError('patchcore_time_probe_wall_compute_inconsistent')
    output=estimate_components(profiles[0],historical_bank_elapsed_seconds=progress['elapsed_compute_seconds'],
        probe_noncompute_seconds=wall-compute,additional_allowance_seconds=additional_allowance_seconds)
    output['evidence_sha256']={'probe_report':PROBE_SHA256,'historical_whole_bank_report':HISTORY_SHA256}
    return output
