"""Score composed full-bank surface coverage after one closed tail-only completion.

CAL64 alone sets the strict image/patch cut. Prediction components are retained
before independent native200/common5 caps and original class0 bbox matching.
There are no supplier semantic masks or semantic pixel accuracy metrics here. The prior
failed v2 and partial v3 attempts retain their actual state, cost and exposure.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import datetime
import hashlib
import importlib.util
import os
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / 'qa-output/dino-L-surface-fullbank-tail-v1'
COHORT_QA = ROOT / 'qa-output/dino-L-surface-normal-reference-v1'
COHORT_SHA = '6e6f16f5fbbab2f4db59a722d708a4d15c683db683490a4d8decb2fda3a1d232'
INPUTS_SHA = '9f1336ea2494b752629dfa610af13cb4ead6e2215c96b4c8fc00908c061cd301'
PLAN_SHA = 'd31e7f778d31d02783585b5719edfbb0ba0c3ed693a8560f1d777a59a7018e24'
V3_PLAN_SHA = '6c1d4ccea7dd1c1153d82622311b54623adf3f5724a942c851d35bfb678879f5'
WORKER_SHA = '3223be35b7538ae61a6ec79182f083206433212a9555ef48482a0de334ec9ea8'
FIXED_CUT = 0.5448619723320007
TAIL_TILES = {'REF': 0, 'CAL': 0, 'DEV': 84}
RECORDS_SHA = '00492fb2bb9308dc045f54cbae68e93cc5478e939104b1f381421d15c9b2dc95'
SCREEN_SHA = 'e9446e985626e17d003b1920ce0179c1fb5fefd43aef44fd2472729c162d4a6e'
MEMBERSHIP_SHA = '341d464d9b8c6b4bcf59410dc986be522ec44b872bded8cee051854bd57f7bb2'
COUNTS = {'REF': 32, 'CAL': 64, 'DEV': 32}
TILES = {'REF': 288, 'CAL': 576, 'DEV': 288}
PIXEL_KIND = 'RGB_colon2448x2048_colon_prefixed_SHA256'
CHILD_FIELDS = {'role', 'sample_id', 'image_path', 'image_sha256', 'decoded_pixel_sha256', 'width', 'height'}


def require(ok, code):
    if not ok:
        raise ValueError('surface_DINO_L_score_' + code)


def identity(stat):
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def read_artifact(path, expected=None, limit=16*1024**2, *, as_json=True):
    """Hash closed metadata once; the previously hashed raw bank uses identity reuse."""
    path = Path(path).resolve(strict=True)
    require(path.is_file() and not path.is_symlink(), 'plain_file_required')
    before = path.stat()
    require(0 < before.st_size <= limit, 'bounded_closed_artifact_required')
    digest, blocks = hashlib.sha256(), []
    with path.open('rb') as handle:
        fd_before = identity(handle_stat := __import__('os').fstat(handle.fileno()))
        for block in iter(lambda: handle.read(4*1024**2), b''):
            digest.update(block)
            if as_json:
                blocks.append(block)
        require(identity(__import__('os').fstat(handle.fileno())) == fd_before, 'closed_FD_changed')
    require(identity(path.stat()) == identity(before), 'closed_artifact_changed')
    pin = {'path': str(path), 'sha256': digest.hexdigest(), 'bytes': before.st_size}
    if expected is not None:
        require(pin == {key: expected[key] for key in ('path', 'sha256', 'bytes')}, 'artifact_pin_changed')
    if not as_json:
        return pin, pin
    document = json.loads(b''.join(blocks), parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_JSON')))
    return document, pin


def pinned(pin, limit=16*1024**2, *, as_json=True):
    return read_artifact(pin['path'], pin, limit, as_json=as_json)[0]


def is_sha(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def finite_distance(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 2


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False, ensure_ascii=False) + '\n').encode('utf-8')
    with path.open('xb') as stream:
        stream.write(raw)
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def score(report_path, output_path):
    report_path, output_path = Path(report_path).resolve(strict=True), Path(output_path).resolve()
    components_path = output_path.parent / 'raw-components-tail-v1.json'
    require(report_path.is_relative_to(QA) and output_path.parent == QA
            and not output_path.exists() and not components_path.exists(), 'new_owned_QA_outputs_required')
    report, report_pin = read_artifact(report_path)
    require(report['state'] == 'worker_ended_pending_result_qualification' and report['exit_code'] == 0
            and report['cleanup_verified'] is True and report['remaining_processes'] == 0
            and report['gpu_cleanup_verified'] is True and report['source_pins_after_unchanged'] is True,
            'closed_owned_job_cleanup_and_source_postcheck_required_before_GT')
    freeze = pinned(report['source_freeze'])
    require(report['plan'] == freeze['plan'] and report['worker'] == freeze['worker']
            and report['assets'] == freeze['assets']
            and freeze['plan']['sha256'] == PLAN_SHA and freeze['worker']['sha256'] == WORKER_SHA,
            'same_predeclared_frozen_run_required')
    source_pins = dict(freeze['source_pins'])
    for path, digest in freeze['postprocess_source_pins'].items():
        require(path not in source_pins or source_pins[path] == digest, 'source_pin_collision')
        source_pins[path] = digest
    math_sources = [Path(__file__).resolve(), ROOT/'mnc_harness/dino_surface_geometry_v1.py',
                    ROOT/'mnc_harness/development_data.py', ROOT/'mnc_harness/evaluation.py',
                    ROOT/'mnc_harness/contracts.py']
    math_pins = []
    for path in math_sources:
        require(str(path) in source_pins, 'scorer_math_GT_sources_must_be_frozen_before_outputs')
        _, pin = read_artifact(path, as_json=False)
        require(pin['sha256'] == source_pins[str(path)], 'frozen_postprocessor_source_changed')
        math_pins.append(pin)
    plan = pinned(freeze['plan'])
    local = plan['localization']
    require(plan['plan_id'] == 'surface-fullbank-tail-v1' and plan['new_optimizer_updates'] == 0
            and plan['maximum_worker_wall_seconds'] is None and plan['maximum_tail_model_forwards'] == 84
            and freeze['execution']['wall_seconds'] is None
            and plan['comparison_and_stopping']['role_tile_counts'] == TILES
            and plan['DINO_L']['maximum_model_forwards'] == 1152
            and plan['data']['pixel_digest_kind'] == PIXEL_KIND
            and local['IoU'] == .5 and local['native_scoring_cap'] == 200 and local['common_scoring_cap'] == 5
            and local['all_raw_components_retained'] is True and local['GT_or_policy_changed_by_outputs'] is False
            and local['morphology_smoothing_min_area_or_NMS'] is False
            and plan['calibration']['evaluation_labels_or_error_examples_used_to_fit_cutoff'] is False,
            'predeclared_tail_geometry_cut_and_bbox_policy_required')
    cohort, inputs, raw = pinned(freeze['cohort']), pinned(freeze['inputs']), pinned(report['result.json'])
    require(Path(freeze['cohort']['path']).resolve() == COHORT_QA/'cohort.json'
            and Path(freeze['inputs']['path']).resolve() == COHORT_QA/'label-free-inputs-v1.json'
            and freeze['cohort']['sha256'] == COHORT_SHA and freeze['inputs']['sha256'] == INPUTS_SHA,
            'exact_v1_registered_role_documents_reused')
    require(raw['state'] == 'complete' and raw['source_pre_post_verified'] is True and raw['performance_qualified'] is True
            and raw['new_optimizer_updates'] == 0 and raw['model_class'] == 'DINOv3ViTModel'
            and raw['all_parameters_frozen'] is True and raw['prior_detection_head_loaded'] is False
            and raw['tail_only'] is True and raw['prior_v3_state_rewritten'] is False
            and raw['coverage_role_photos_completed'] == COUNTS and raw['coverage_role_tiles'] == TILES
            and raw['role_tile_attempts'] == raw['role_model_forwards_completed'] == raw['role_features_completed'] == TAIL_TILES
            and raw['role_photo_attempts'] == raw['role_photos_completed'] == {'REF': 0, 'CAL': 0, 'DEV': 10}
            and raw['maximum_tail_model_forwards'] == 84
            and raw['active_photo'] is None and raw['input_pixel_digest_kind'] == PIXEL_KIND
            and raw['bank_mapping_closed'] is True and not raw.get('bank_cleanup_errors'),
            'complete_tail84_and_composed_128photo_1152tile_coverage_required')
    require(raw['run_id'] == report['run_id'] and raw['plan_sha256'] == freeze['plan']['sha256']
            and raw['worker_sha256'] == freeze['worker']['sha256']
            and raw['inputs_sha256'] == freeze['inputs']['sha256']
            and raw['cohort_sha256'] == inputs['cohort_sha256'] == freeze['cohort']['sha256'], 'same_closed_result_source_identity')
    # The helper imports only frozen stdlib-top source, never Torch or a model.
    worker_path = Path(freeze['worker']['path']).resolve(strict=True)
    require(worker_path == ROOT/'tools/dinov3-L-surface-fullbank-tail-worker-v1.py', 'fixed_tail_worker_path')
    pinned(freeze['worker'], as_json=False)
    loader = importlib.util.spec_from_file_location('qualified_tail_metadata', worker_path)
    helper = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(helper)
    reuse = helper.load_reuse(plan, freeze['inputs'], freeze['cohort']['sha256'], verify_maps=False)
    v3_report, v3_raw, oldcwd = reuse['report'], reuse['prior'], reuse['oldcwd']
    require(reuse['missing'] == 84 and len(reuse['maps']) == 780 and reuse['cutoff'] == FIXED_CUT
            and report['assets'] == v3_report['assets']
            and v3_raw['role_model_forwards_completed'] == {'REF': 288, 'CAL': 576, 'DEV': 205}
            and v3_raw['role_features_completed'] == {'REF': 288, 'CAL': 576, 'DEV': 205}
            and v3_report['plan']['sha256'] == V3_PLAN_SHA
            and len(v3_raw['scored_images']) == 86 and v3_raw['active_photo']['tiles_completed'] == 6,
            'fixed_closed_v3_1069forwards_204savedDEVmaps_required')
    expected_prior_v3 = {'report': plan['reuse_v3_report'], 'result': plan['reuse_v3_result'], 'state': v3_raw['state'],
        'elapsed_seconds': v3_raw['elapsed_seconds'], 'role_photo_attempts': v3_raw['role_photo_attempts'],
        'role_tile_attempts': v3_raw['role_tile_attempts'], 'role_model_forwards_completed': v3_raw['role_model_forwards_completed'],
        'role_features_completed': v3_raw['role_features_completed']}
    require(raw['prior_v3'] == expected_prior_v3 and raw['bank'] == plan['reuse_bank'] == v3_raw['bank']
            and raw['raw_bank_storage'] == v3_raw['raw_bank_storage']
            and raw['reference_images'] == v3_raw['reference_images']
            and raw['reference_selection'] == v3_raw['reference_selection']
            and raw['reused_reference_tiles'] == 288 and raw['bank_reused'] is True
            and raw['reused_reference_images_only'] is True
            and raw['reused_role_tile_maps'] == {'REF': 0, 'CAL': 576, 'DEV': 204}
            and raw['repeated_due_to_prior_unmapped_forward_count'] == 1
            and raw['v3_and_tail_actual_model_forwards'] == 1153
            and raw['v3_and_tail_worker_elapsed_seconds'] == v3_raw['elapsed_seconds']+raw['elapsed_seconds'],
            'original_v3_state_cost_bank_and_coverage_preserved')
    prior_pin = freeze['prior_failed_attempt']
    require(type(prior_pin) is dict and plan['prior_failed_attempt'] == prior_pin and raw['prior_failed_attempt'] == prior_pin
            and report['prior_failed_attempt'] == prior_pin, 'preserved_v2_failed_attempt_receipt_required')
    prior_report = pinned(prior_pin)
    require(Path(prior_pin['path']).resolve().is_relative_to(ROOT/'qa-output/dino-L-surface-normal-reference-v2')
            and prior_report['exit_code'] != 0 and prior_report['cleanup_verified'] is True
            and prior_report['gpu_cleanup_verified'] is True and prior_report['remaining_processes'] == 0
            and prior_report['source_pins_after_unchanged'] is True, 'closed_v2_execution_failure_preserved')
    prior_raw = pinned(prior_report['result.json'])
    require(prior_raw['run_id'] == prior_report['run_id'] and prior_raw['state'] != 'complete'
            and prior_raw['new_optimizer_updates'] == 0
            and sum(prior_raw['role_model_forwards_completed'].values()) == 289, 'actual_failed_attempt_not_zero_score')
    prior = {'report': prior_pin, 'raw_result': prior_report['result.json'],
             'classification': 'execution_failure_not_a_performance_score', 'state': prior_raw['state'],
             'error_type': prior_raw.get('error_type'), 'error': prior_raw.get('error'),
             'wall_seconds': prior_report['elapsed_wall_seconds'],
             'role_photo_attempts': prior_raw['role_photo_attempts'], 'role_photos_completed': prior_raw['role_photos_completed'],
             'role_tile_attempts': prior_raw['role_tile_attempts'], 'role_model_forwards_completed': prior_raw['role_model_forwards_completed'],
             'role_features_completed': prior_raw['role_features_completed'], 'bank_metadata_as_reported': prior_raw.get('bank'),
             'corrupt_prior_bank_reloaded_or_requalified': False, 'performance_counts_assigned': False}
    roles = cohort['members_by_role']
    require(set(roles) == set(COUNTS) and {role: len(roles[role]) for role in COUNTS} == COUNTS,
            'exact_common_role_counts')
    require(set(inputs) == {'schema_version', 'cohort_sha256', 'samples'} and inputs['schema_version'] == 1,
            'exact_label_free_document_contract')
    registry = {row['sample_id']: (role, row) for role in COUNTS for row in roles[role]}
    input_rows = inputs['samples']
    require(len(registry) == len(input_rows) == 128 and Counter(row['role'] for row in input_rows) == COUNTS
            and len({row['sample_id'] for row in input_rows}) == 128
            and len({row['decoded_pixel_sha256'] for row in input_rows}) == 128, 'disjoint_128photo_input_contract')
    by_input = {row['sample_id']: row for row in input_rows}
    for sid, (role, row) in registry.items():
        model_input = by_input[sid]
        require(set(model_input) == CHILD_FIELDS and model_input['role'] == role
                and all(model_input[key] == row[key] for key in CHILD_FIELDS)
                and (model_input['width'], model_input['height']) == (2448, 2048), 'same_native_cached_input_identity')
        if role != 'DEV':
            require(row['image_defective'] is False and row['historical_effective_role'] == 'TRAIN'
                    and row['original_boxes'] == [], 'normal_only_TRAIN_reference_and_CAL')
    references, observed = raw['reference_images'], raw['scored_images']
    require(len(references) == 32 and len(observed) == 96
            and len({row['sample_id'] for row in references+observed}) == 128
            and {row['sample_id'] for row in references+observed} == set(registry), 'each_role_photo_observed_once')
    for row in references+observed:
        expected = by_input[row['sample_id']]
        require(all(row[key] == expected[key] for key in ('role', 'image_sha256', 'decoded_pixel_sha256')),
                'actual_feature_source_identity_changed')
    require(all(row['role'] == 'REF' for row in references)
            and Counter(row['role'] for row in observed) == {'CAL': 64, 'DEV': 32}, 'observed_role_coverage')
    cwd = Path(report['cwd']).resolve(strict=True)
    require(cwd.parent == ROOT/'runtime/dinov3-L-surface-fullbank-tail-v1'
            and raw['tail_map_sources'] == [str(oldcwd), str(cwd)], 'exact_old_v3_and_new_tail_runtime_required')
    bank = raw['bank']
    require(bank['shape'] == [1179648, 1024] and bank['bytes'] == 4831838208
            and bank['format'] == 'raw_FP32_little_endian_row_major' and bank['dtype'] == 'float32'
            and bank['byte_order'] == 'little'
            and bank['row_order'] == 'REF_input_order_then_row_major_tile_then_patch'
            and Path(bank['path']).name == 'bank.f32' and Path(bank['path']).resolve().parent == oldcwd,
            'closed_exact_byte_count_native_FP32_full_reference_bank')
    # Reuse the prior full SHA only while both six-field path identity and the
    # newly retained descriptor remain stable; do not hash 4.5GiB again.
    bank_path = Path(bank['path']).resolve(strict=True)
    expected_bank_identity = bank['path_identity']
    def identity6(stat):
        return [stat.st_dev, stat.st_ino, stat.st_nlink, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns]
    require(not bank_path.is_symlink() and identity6(bank_path.stat()) == expected_bank_identity, 'unchanged_qualified_bank_path')
    with bank_path.open('rb') as handle:
        descriptor = identity6(os.fstat(handle.fileno()))
        require(descriptor[:5] == expected_bank_identity[:5]
                and identity6(os.fstat(handle.fileno())) == descriptor
                and identity6(bank_path.stat()) == expected_bank_identity, 'unchanged_qualified_bank_descriptor')
    require(Path(raw['reference_selection']['path']).resolve().parent == oldcwd, 'owned_v3_selection_metadata')
    selection = pinned(raw['reference_selection'], 512*1024)
    sys.path.insert(0, str(ROOT))
    from mnc_harness.dino_surface_geometry_v1 import tile_grid, components_from_maps
    from mnc_harness.development_data import SourceBox
    from mnc_harness.evaluation import NormalizedBox, match_boxes
    crops = [list(crop) for crop in tile_grid()]
    indices = list(range(36864))
    require(selection['plan_sha256'] == V3_PLAN_SHA and selection['cohort_sha256'] == freeze['cohort']['sha256']
            and selection['crop_xyxy'] == crops and selection['indices'] == indices
            and selection['bank_shape'] == [1179648, 1024] and selection['feature_values_used_for_selection'] is False
            and selection['per_photo_full_shape'] == [36864, 1024]
            and selection['per_photo_selected_shape'] == [36864, 1024]
            and selection['per_tile_counts'] == [sum(index//4096 == tile for index in indices) for tile in range(9)],
            'fixed_value_independent_all_nine_tile_reference_selection')
    for row in references:
        require(len(row['tiles']) == 9 and row['reference_selection'] == raw['reference_selection']
                and is_sha(row['selected_normalized_features_sha256']), 'complete_selected_REF_features')
        for index, tile in enumerate(row['tiles']):
            require(tile['tile_index'] == index and tile['crop_xyxy'] == crops[index]
                    and is_sha(tile['tile_decoded_RGB_sha256']) and is_sha(tile['normalized_features_sha256']),
                    'ordered_native_reference_tile_evidence')
    maps = {}
    map_count = 0
    reused_map_count = new_map_count = 0
    for row in observed:
        require(len(row['tile_maps']) == 9 and finite_distance(row['image_score']), 'nine_scored_tile_maps_per_photo')
        grids = []
        for index, tile in enumerate(row['tile_maps']):
            require(tile['tile_index'] == index and tile['crop_xyxy'] == crops[index]
                    and Path(tile['patch_map']['path']).resolve().parent in (oldcwd, cwd), 'owned_ordered_native_tile_map')
            old_tile = reuse['maps'].get((row['sample_id'], index))
            if old_tile is not None:
                require(tile == old_tile and Path(tile['patch_map']['path']).resolve().parent == oldcwd,
                        'same_verified_prior_tile_reused_without_replacement')
                reused_map_count += 1
            else:
                require(row['role'] == 'DEV' and Path(tile['patch_map']['path']).resolve().parent == cwd,
                        'only_missing_DEV_tile_may_be_new')
                new_map_count += 1
            patch = pinned(tile['patch_map'], 512*1024)
            require(patch['patch_map_shape'] == [64, 64]
                    and all(patch[key] == row[key] for key in ('role', 'sample_id', 'image_sha256', 'decoded_pixel_sha256'))
                    and all(patch[key] == tile[key] for key in ('tile_index', 'crop_xyxy', 'tile_decoded_RGB_sha256', 'normalized_features_sha256', 'image_score'))
                    and is_sha(tile['tile_decoded_RGB_sha256']) and is_sha(tile['normalized_features_sha256']),
                    'same_pinned_feature_score_map')
            grid = patch['patch_map']
            require(len(grid) == 64 and all(len(line) == 64 for line in grid), 'exact64x64_raw_patch_map')
            values = [value for line in grid for value in line]
            require(all(finite_distance(value) for value in values) and max(values) == tile['image_score'],
                    'finite_tile_maximum_cosine_distance')
            grids.append(grid)
            map_count += 1
        require(max(tile['image_score'] for tile in row['tile_maps']) == row['image_score'], 'photo_score_is_nine_tile_MAX')
        maps[row['sample_id']] = grids
    require(map_count == 864 and reused_map_count == 780 and new_map_count == 84, 'all_CAL_DEV_maps_qualified')
    calibration = [row for row in observed if row['role'] == 'CAL']
    dev = [row for row in observed if row['role'] == 'DEV']
    cut = max(row['image_score'] for row in calibration)
    require(raw['cutoff'] == cut == FIXED_CUT and raw['cutoff_rule'] == 'CAL64_photo9tile_maximum_strict_greater_ties_normal'
            and all(row['is_defect'] is None for row in calibration)
            and plan['calibration']['cutoff'] == 'maximum_of64_calibration_normal_image_scores'
            and plan['calibration']['positive_rule'] == 'image_score_strictly_greater_than_cutoff'
            and plan['calibration']['tie_rule'] == 'normal', 'CAL64_only_max_cut_strict_positive_ties_normal')
    # This branch is reached only after closed run, every raw map and CAL-only cut qualification.
    screen, screen_pin = read_artifact(ROOT/'configs/comparison/dinov3-screen32-v1.json')
    records, records_pin = read_artifact(ROOT/'configs/data/solidair-surface-v1.records.json')
    require(screen_pin['sha256'] == SCREEN_SHA and records_pin['sha256'] == RECORDS_SHA
            and screen['membership_sha256'] == MEMBERSHIP_SHA
            and [row['sample_id'] for row in roles['DEV']] == screen['sample_ids']
            and {row['sample_id'] for row in dev} == set(screen['sample_ids']), 'immutable_original_screen32_membership')
    original = {row['sample_id']: row for row in records}
    require(len(original) == 717, 'pinned_original_GT_records')
    @dataclass(frozen=True)
    class OriginalTarget:
        box: NormalizedBox
        source_class: int
        source_index: int
    counts = {'tp': 0, 'fn': 0, 'fp': 0, 'tn': 0}
    totals = {name: {'matched': 0, 'predicted': 0, 'truncated': 0} for name in ('native200', 'common5')}
    per_image, all_components = [], []
    gt_total = 0
    for observation in dev:
        sid = observation['sample_id']
        truth = registry[sid][1]
        source = original[truth['original_source_record_id']]
        require(source['effective_role'] == truth['historical_effective_role'] == 'DEV'
                and source['source_sample_id'] == truth['original_source_sample_id']
                and source['is_defect'] is truth['image_defective']
                and source['image_sha256'] == truth['original_image_sha256'] == truth['image_sha256']
                and source['decoded_pixel_sha256'] == truth['decoded_pixel_sha256']
                and source['boxes'] == truth['original_boxes'] and source['annotation'] == truth['original_annotation'],
                'original_image_GT_bbox_and_annotation_pins_unchanged')
        targets = tuple(OriginalTarget(SourceBox.model_validate(box).normalized_box(), box['source_class'], index)
                        for index, box in enumerate(source['boxes']))
        require(all(target.source_class == 0 for target in targets)
                and bool(targets) is truth['image_defective'], 'original_class0_instance_GT_not_remapped')
        gt_total += len(targets)
        positive = observation['image_score'] > cut
        require(observation['is_defect'] is positive, 'worker_image_cut_decision_changed')
        counts[('tp' if positive else 'fn') if truth['image_defective'] else ('fp' if positive else 'tn')] += 1
        components = components_from_maps(maps[sid], cut)
        require(bool(components) is positive, 'raw_components_and_strict_image_MAX_disagree')
        all_components.append({'sample_id': sid, 'image_score': observation['image_score'],
                               'component_count': len(components), 'components': components})
        row = {'sample_id': sid, 'GT_defective': truth['image_defective'], 'image_defective': positive,
               'image_score': observation['image_score'], 'original_GT_bbox_count': len(targets),
               'raw_component_count': len(components), 'tile_maps': observation['tile_maps']}
        for name, cap in (('native200', 200), ('common5', 5)):
            chosen = components[:cap]
            predicted = tuple(NormalizedBox(x=item['bbox'][0]/2448, y=item['bbox'][1]/2048,
                              width=(item['bbox'][2]-item['bbox'][0])/2448,
                              height=(item['bbox'][3]-item['bbox'][1])/2048) for item in chosen)
            matches = match_boxes(predicted, targets, .5)
            truncated = len(components)-len(chosen)
            row[name] = {'predicted': len(chosen), 'matched': len(matches), 'truncated': truncated,
                         'matches_prediction_index_to_original_GT_index': [list(pair) for pair in matches]}
            totals[name]['matched'] += len(matches)
            totals[name]['predicted'] += len(chosen)
            totals[name]['truncated'] += truncated
        per_image.append(row)
    require(gt_total == 20 and counts['tp']+counts['fn'] == 12 and counts['fp']+counts['tn'] == 20,
            'fixed12positive20normal20_original_bbox_denominators')
    for values in totals.values():
        values.update(GT_instances=20, unmatched_GT=20-values['matched'], unmatched_predictions=values['predicted']-values['matched'],
                      GT_location_recall=values['matched']/20,
                      native_box_precision=values['matched']/values['predicted'] if values['predicted'] else None)
    for pin in math_pins:
        pinned(pin, as_json=False)
    require(identity6(bank_path.stat()) == expected_bank_identity, 'qualified_bank_identity_changed_during_scoring')
    raw_count = sum(row['component_count'] for row in all_components)
    components_pin = write_new(components_path, {'schema_version': 1, 'state': 'all_raw_components_after_closed_map_qualification',
        'report': report_pin, 'raw_result': report['result.json'], 'source_freeze': report['source_freeze'],
        'cohort': freeze['cohort'], 'image_cut': cut, 'prediction_only': True, 'GT_used_to_form_components': False,
        'native_size': [2448, 2048], 'coordinate_system': 'native_half_open_xyxy',
        'sort': local['sort'], 'threshold': 'patch_distance_strictly_greater_than_CAL64_photo_MAX_cut',
        'raw_component_total': raw_count, 'before_native200_or_common5_truncation': True, 'per_image': all_components})
    output = {'schema_version': 1, 'state': 'qualified_scored_after_owned_cleanup',
        'scorer': next(pin for pin in math_pins if pin['path'] == str(Path(__file__).resolve())), 'postprocess_source_pins': math_pins,
        'role': 'TRAIN_normal_REF32_CAL64_adaptation_and_previously_exposed_DEV_not_unused_FINAL',
        'preserved_prior_failed_attempt': prior,
        'preserved_partial_v3_attempt': {'report': plan['reuse_v3_report'], 'raw_result': plan['reuse_v3_result'],
            'state': v3_raw['state'], 'classification': 'partial_execution_not_a_standalone_performance_score',
            'performance_counts_assigned': False, 'original_state_rewritten': False},
        'execution_repair_accounting': {'scope': 'failed_v2_plus_partial_v3_plus_tail_completion_of_one_fullbank_trial',
            'prior_v2_forwards': 289, 'prior_v3_forwards': 1069, 'new_tail_forwards': 84,
            'v3_and_tail_actual_forwards': 1153, 'unique_complete_coverage_tile_maps_including_REF': 1152,
            'prior_v3_forward_with_no_completed_map': 1, 'combined_actual_forwards_with_v2': 1442,
            'v3_and_tail_worker_elapsed_seconds': v3_raw['elapsed_seconds']+raw['elapsed_seconds'],
            'combined_wall_seconds_with_v2': report['elapsed_wall_seconds']+v3_report['elapsed_wall_seconds']+prior_report['elapsed_wall_seconds'],
            'v3_original_stop_state_rewritten': False, 'original_v1_experiment_history_replaced': False},
        'report': report_pin, 'raw_result': report['result.json'], 'source_freeze': report['source_freeze'],
        'plan': freeze['plan'], 'cohort': freeze['cohort'], 'inputs': freeze['inputs'], 'original_screen32_cohort': screen_pin,
        'original_GT_records': records_pin, 'bank': bank, 'reference_selection': raw['reference_selection'],
        'raw_components': components_pin, 'raw_component_total': raw_count,
        'image_counts': counts, 'positive_denominator': 12, 'normal_denominator': 20,
        'image_recall': counts['tp']/12, 'normal_image_FPR': counts['fp']/20, 'image_cut': cut,
        'cut_rule': raw['cutoff_rule'], 'DEV_GT_used_for_cut': False,
        'location': {'representation': 'prediction_only_8connected_MAX_union_of_strict_positive_native16x16_patch_rectangles',
                     'native_size': [2448, 2048], 'GT': 'original20_class0_instance_bboxes_unchanged',
                     'scoring': 'maximum_cardinality_one_to_one_class_agnostic_IoU0.5',
                     'native200': totals['native200'], 'common5': totals['common5'],
                     'no_semantic_pixel_GT_or_metrics': True, 'raw_components_retained_before_each_independent_cap': True},
        'REF_normal_photos': 32, 'CAL_normal_photos': 64, 'DEV_photos': 32,
        'model_forwards': 84, 'model_forwards_scope': 'new_tail_only',
        'complete_coverage_role_photos': raw['coverage_role_photos_completed'],
        'complete_coverage_role_tiles': raw['coverage_role_tiles'],
        'role_photo_counts': raw['role_photos_completed'], 'role_model_forwards': raw['role_model_forwards_completed'],
        'new_optimizer_updates': 0, 'worker_elapsed_seconds': raw['elapsed_seconds'],
        'wall_seconds': report['elapsed_wall_seconds'], 'cuda_peak_allocated_bytes': raw['cuda_peak_allocated_bytes'],
        'cuda_peak_reserved_bytes': raw['cuda_peak_reserved_bytes'],
        'original95recall2FPR_image_target_counts_met': counts['tp'] == 12 and counts['fp'] == 0,
        'target_miss': {'missed_positive_images': counts['fn'], 'false_positive_normal_images': counts['fp'],
                        'recall95_met_on_this_DEV32': counts['tp']/12 >= .95, 'FPR2_met_on_this_DEV32': counts['fp']/20 <= .02},
        'population_FPR_certified_by_CAL64_or_DEV20': False, 'scores_are_probabilities': False,
        'factory_or_allproducts_qualified': False, 'physical_or_session_independence_verified': False,
        'no_threshold_retuning_or_sweep': True, 'existing_R18_DFINE_results_recomputed_or_merged': False,
        'prior_DINO_L483_detection_head_resumed_or_overwritten': False, 'per_image': per_image,
        'scored_UTC': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    output_pin = write_new(output_path, output)
    return {'score': output_pin, 'raw_components': components_pin, 'image_counts': counts, 'image_cut': cut,
            'native_location_matched': totals['native200']['matched'], 'native_predicted_boxes': totals['native200']['predicted'],
            'common5_location_matched': totals['common5']['matched'], 'raw_component_total': raw_count}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(score(args.report, args.output), allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
