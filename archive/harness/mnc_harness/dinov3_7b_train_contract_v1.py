"""Fixed L TRAIN accounting with a zero-step completed-head finalization role.

Pure metadata only: no Torch, server, process, model, or checkpoint loading.
The protected caller persists each returned value under its candidate lock and
pins the previous ledger bytes; this module never replaces a ledger on disk.
Ownership dictionaries are evidence references, not OS ownership qualification.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import importlib
import json
import math
from pathlib import Path
import re
from uuid import UUID

CANDIDATE_ID = 'dinov3-7b-lvd-boxhead-v1'
ASSET_BUNDLE_SHA256 = '4508c20eb6aa1bafe317f25aed47569d9f1ae30f0b03434931644d9219d33c45'
HEAD_SHA256 = '8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62'
MANIFEST_SHA256 = '5447c0f48f01ac66397cb06fb89107bfeb71ab364e56f2051e15522dac79990c'
RECORDS_SHA256 = '00492fb2bb9308dc045f54cbae68e93cc5478e939104b1f381421d15c9b2dc95'
GROUPS_SHA256 = 'bc4ba0e84bb5f22cd186e0a73ca22a476acf651bde81ced785dd39f245ed4da6'
RECIPE_SHA256 = '67ba014f034ce170c8ccf755456a6b6ada936832141dc54879e9d6d251d504e4'
MEMBER_SHA256 = '604fe06deec0fca8348b8083b480cd3e7d2973691da0eb9e6875a4314eb0ce18'
SOURCE_SHA256 = '79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
PHASES = ('final', 'fold0', 'fold1', 'fold2')
EXECUTION = {'publication_interval_updates': 25, 'max_chunk_seconds': 3600,
             'max_updates_per_chunk': 500}
SOURCE_PINS = {'head_sha256': HEAD_SHA256, 'manifest_sha256': MANIFEST_SHA256,
               'records_sha256': RECORDS_SHA256, 'groups_sha256': GROUPS_SHA256,
               'train_member_fingerprint': MEMBER_SHA256, 'train_source_manifest_sha256': SOURCE_SHA256}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def require(condition, code):
    if condition is not True:
        raise ValueError('dinov3_7b_train_' + code)


def _sha(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _uuid(value):
    try:
        return type(value) is str and str(UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


def _head():
    source = Path(__file__).with_name('dinov3_detection_candidate.py')
    require(hashlib.sha256(source.read_bytes()).hexdigest() == HEAD_SHA256, 'head_source_changed')
    head = importlib.import_module('mnc_harness.dinov3_detection_candidate')
    require(Path(head.__file__).resolve() == source.resolve()
            and hashlib.sha256(source.read_bytes()).hexdigest() == HEAD_SHA256, 'head_import_changed')
    return head


def load_training_inputs(root):
    """Read pinned metadata, mapping ONLY original TRAIN records to groups."""
    root = Path(root)
    m = (root / 'runtime/dfine-development/lab-stage-v2/train-manifest.json').read_bytes()
    r = (root / 'configs/data/solidair-surface-v1.records.json').read_bytes()
    require(hashlib.sha256(m).hexdigest() == MANIFEST_SHA256
            and hashlib.sha256(r).hexdigest() == RECORDS_SHA256, 'input_source_bytes_changed')
    manifest, records = json.loads(m), json.loads(r)
    rows = [row for row in records if row['effective_role'] == 'TRAIN']
    require(len(rows) == 542 and all(row['original_split'] == 'train' for row in rows), 'original_TRAIN_required')
    groups = {hashlib.sha256(('solidair-surface-provisional-development-v1\0' + row['sample_id']).encode()).hexdigest(): row['group_id']
              for row in rows}
    _validate_inputs(manifest, groups)
    return manifest, groups


def _validate_inputs(manifest, groups):
    require(digest(manifest) == MANIFEST_SHA256 and digest(groups) == GROUPS_SHA256, 'fixed_TRAIN_manifest_or_groups_changed')
    head = _head()
    require(manifest['member_fingerprint'] == MEMBER_SHA256
            and manifest['source_manifest_sha256'] == SOURCE_SHA256
            and manifest['expected_counts'] == {'samples': 542, 'negative': 499, 'positive': 43, 'boxes': 56},
            'fixed_TRAIN_counts_changed')
    head.fold_assignments(manifest['samples'], groups)
    return head


def phase_plan(samples, groups, phase):
    """Compute each fixed schedule once; retain hashes/counts, never image rows."""
    require(phase in PHASES, 'phase_required')
    head = _head()
    head.validate_training_samples(samples)
    require(len(samples) == 542 and sum(s['is_defect'] for s in samples) == 43
            and sum(len(s['boxes']) for s in samples) == 56
            and digest(groups) == GROUPS_SHA256, 'fixed_TRAIN_counts_or_groups_changed')
    folds = head.fold_assignments(samples, groups)
    held = None if phase == 'final' else int(phase[-1])
    schedules = [head.epoch_visits(samples, epoch, folds=folds if held is not None else None,
                                  held_out_fold=held) for epoch in range(12)]
    n = len(schedules[0])
    require(n > 8 and all(len(rows) == n for rows in schedules), 'constant_nonempty_epoch_required')
    selected = [s for s in samples if held is None or folds[s['sample_id']] != held]
    positives = sorted(s['sample_id'] for s in selected if s['is_defect'])
    plan = {'schema_version': 1, 'candidate_id': CANDIDATE_ID, 'phase': phase,
            'held_out_fold': held, 'proposal_recipe_sha256': RECIPE_SHA256,
            'schedule_sha256': head.digest(schedules), 'epoch_schedule_sha256': [head.digest(v) for v in schedules],
            'folds_sha256': head.digest(folds), 'per_epoch_visits': n,
            'per_epoch_updates': math.ceil(n / 8), 'total_optimizer_steps': 12 * math.ceil(n / 8),
            'total_tile_forwards': 12 * n, 'selected_TRAIN_images': len(selected),
            'selected_positive_ids': positives, 'selected_positive_image_set_sha256': head.digest(positives)}
    plan['phase_plan_sha256'] = digest(plan)
    return plan


def _validate_plan(plan):
    fields = {'schema_version', 'candidate_id', 'phase', 'held_out_fold', 'proposal_recipe_sha256',
              'schedule_sha256', 'epoch_schedule_sha256', 'folds_sha256', 'per_epoch_visits',
              'per_epoch_updates', 'total_optimizer_steps', 'total_tile_forwards', 'selected_TRAIN_images',
              'selected_positive_ids', 'selected_positive_image_set_sha256', 'phase_plan_sha256'}
    require(type(plan) is dict and set(plan) == fields, 'phase_plan_fields_changed')
    phase = plan['phase']
    require(phase in PHASES and type(plan['schema_version']) is int and plan['schema_version'] == 1
            and plan['candidate_id'] == CANDIDATE_ID and plan['proposal_recipe_sha256'] == RECIPE_SHA256
            and (plan['held_out_fold'] is None if phase == 'final' else
                 type(plan['held_out_fold']) is int and plan['held_out_fold'] == int(phase[-1])), 'phase_plan_binding_changed')
    require(plan['phase_plan_sha256'] == digest({k: v for k, v in plan.items() if k != 'phase_plan_sha256'}), 'phase_plan_fingerprint_changed')
    n = plan['per_epoch_visits']
    require(type(n) is int and 8 < n <= 4257 and all(type(plan[k]) is int for k in
            ('per_epoch_updates', 'total_optimizer_steps', 'total_tile_forwards', 'selected_TRAIN_images'))
            and plan['per_epoch_updates'] == math.ceil(n / 8)
            and plan['total_optimizer_steps'] == 12 * math.ceil(n / 8)
            and plan['total_tile_forwards'] == 12 * n and 0 < plan['selected_TRAIN_images'] <= 542,
            'phase_plan_counts_changed')
    positive = plan['selected_positive_ids']
    require(type(positive) is list and positive == sorted(set(positive)) and all(_sha(v) for v in positive)
            and 0 < len(positive) <= 43 and digest(positive) == plan['selected_positive_image_set_sha256']
            and all(_sha(plan[k]) for k in ('schedule_sha256', 'folds_sha256'))
            and type(plan['epoch_schedule_sha256']) is list and len(plan['epoch_schedule_sha256']) == 12
            and all(_sha(v) for v in plan['epoch_schedule_sha256']), 'phase_plan_schedule_changed')
    return plan


def create_registration(manifest, groups, *, run_id, asset_bundle_sha256, overall_wall_seconds, max_chunks):
    head = _validate_inputs(manifest, groups)
    require(_uuid(run_id) and asset_bundle_sha256==ASSET_BUNDLE_SHA256, 'independent_run_and_asset_pin_required')
    require(type(overall_wall_seconds) is int and 1 <= overall_wall_seconds <= 7 * 86400
            and type(max_chunks) is int and 1 <= max_chunks <= 1000, 'explicit_finite_cumulative_budget_required')
    value = {'schema_version': 1, 'purpose': 'DINOv3_7B_original_TRAIN_registration_v1',
             'candidate_id': CANDIDATE_ID, 'run_id': run_id, 'asset_bundle_sha256': asset_bundle_sha256,
             'proposal_recipe_sha256': RECIPE_SHA256, 'source_pins': deepcopy(SOURCE_PINS),
             'settings': deepcopy(head.SETTINGS), 'execution': deepcopy(EXECUTION),
             'budget': {'overall_wall_seconds': overall_wall_seconds, 'max_chunks': max_chunks},
             'phases': {phase: phase_plan(manifest['samples'], groups, phase) for phase in PHASES},
             'DEV_used_in_training': False, 'actual_performance_qualified': False}
    value['registration_sha256'] = digest(value)
    return value


def validate_registration(registration):
    fields = {'schema_version', 'purpose', 'candidate_id', 'run_id', 'asset_bundle_sha256', 'proposal_recipe_sha256',
              'source_pins', 'settings', 'execution', 'budget', 'phases', 'DEV_used_in_training',
              'actual_performance_qualified', 'registration_sha256'}
    r = registration
    require(type(r) is dict and set(r) == fields and type(r['schema_version']) is int and r['schema_version'] == 1
            and r['purpose'] == 'DINOv3_7B_original_TRAIN_registration_v1' and r['candidate_id'] == CANDIDATE_ID
            and _uuid(r['run_id']) and r['asset_bundle_sha256']==ASSET_BUNDLE_SHA256 and r['proposal_recipe_sha256'] == RECIPE_SHA256
            and canonical(r['source_pins']) == canonical(SOURCE_PINS) and canonical(r['execution']) == canonical(EXECUTION)
            and canonical(r['settings']) == canonical(_head().SETTINGS) and r['DEV_used_in_training'] is False
            and r['actual_performance_qualified'] is False, 'registration_binding_changed')
    require(r['registration_sha256'] == digest({k: v for k, v in r.items() if k != 'registration_sha256'}), 'registration_fingerprint_changed')
    b = r['budget']
    require(type(b) is dict and set(b) == {'overall_wall_seconds', 'max_chunks'}
            and type(b['overall_wall_seconds']) is int and 1 <= b['overall_wall_seconds'] <= 7 * 86400
            and type(b['max_chunks']) is int and 1 <= b['max_chunks'] <= 1000, 'registration_budget_changed')
    require(type(r['phases']) is dict and set(r['phases']) == set(PHASES), 'registration_phases_changed')
    for phase, plan in r['phases'].items():
        _validate_plan(plan)
        require(plan['phase'] == phase, 'phase_map_changed')
    return r


def validate_progress(meta, plan):
    """Normalize the fixed head callback/capture cursor; derive exact exposures.

    Callback-only metadata has no exposure counter. When capture evidence or a
    direct tile_forwards counter is supplied it must match the schedule cursor.
    A completed {epoch:12,index:0} is valid evidence, never a resumable head input.
    """
    _validate_plan(plan)
    require(type(meta) is dict and meta.get('candidate_id') == CANDIDATE_ID
            and meta.get('gradients_pending') is False, 'completed_accumulation_metadata_required')
    cursor = meta.get('next_cursor')
    require(type(cursor) is dict and set(cursor) in ({'epoch', 'visit_index'}, {'epoch', 'index'}), 'cursor_fields_required')
    epoch = cursor['epoch']
    index = cursor.get('visit_index', cursor.get('index'))
    n = plan['per_epoch_visits']
    require(type(epoch) is int and type(index) is int and (0 <= epoch < 12 and 0 <= index < n and index % 8 == 0
            or epoch == 12 and index == 0), 'canonical_accumulation_cursor_required')
    steps = epoch * plan['per_epoch_updates'] + index // 8
    forwards = epoch * n + index
    evidence = meta.get('evidence', {})
    require(type(evidence) is dict, 'plain_evidence_required')
    for values in (meta, evidence):
        if 'optimizer_steps' in values:
            require(type(values['optimizer_steps']) is int and values['optimizer_steps'] == steps, 'optimizer_count_changed')
        if 'tile_forwards' in values:
            require(type(values['tile_forwards']) is int and values['tile_forwards'] == forwards, 'tile_forward_count_changed')
        if 'epochs_completed' in values:
            require(type(values['epochs_completed']) is int and values['epochs_completed'] == epoch, 'epoch_count_changed')
        if 'held_out_fold' in values:
            require(canonical(values['held_out_fold']) == canonical(plan['held_out_fold']), 'progress_fold_changed')
        if 'candidate_id' in values:
            require(values['candidate_id'] == CANDIDATE_ID, 'progress_candidate_changed')
        if 'proposal_recipe_sha256' in values:
            require(values['proposal_recipe_sha256'] == RECIPE_SHA256, 'progress_recipe_changed')
        if 'schedule_sha256' in values:
            require(values['schedule_sha256'] == plan['schedule_sha256'], 'progress_schedule_changed')
    require('optimizer_steps' in meta or 'optimizer_steps' in evidence, 'observed_optimizer_count_required')
    if epoch == 12 and 'positive_images_used' in evidence:
        require(evidence['positive_images_used'] == len(plan['selected_positive_ids'])
                and evidence.get('positive_image_set_sha256') == plan['selected_positive_image_set_sha256'], 'complete_positive_supervision_changed')
    return {'optimizer_steps': steps, 'tile_forwards': forwards, 'next_cursor': {'epoch': epoch, 'index': index}, 'complete': epoch == 12}


def _zero():
    return {'optimizer_steps': 0, 'tile_forwards': 0, 'next_cursor': {'epoch': 0, 'index': 0}, 'complete': False}


def _normalized(progress, plan):
    require(type(progress) is dict and set(progress) == {'optimizer_steps', 'tile_forwards', 'next_cursor', 'complete'}, 'normalized_progress_required')
    actual = validate_progress({'candidate_id': CANDIDATE_ID, 'gradients_pending': False,
                               'optimizer_steps': progress['optimizer_steps'], 'tile_forwards': progress['tile_forwards'],
                               'next_cursor': progress['next_cursor']}, plan)
    require(progress == actual and type(progress['complete']) is bool, 'normalized_progress_changed')
    return actual


def _seal(ledger):
    ledger['ledger_sha256'] = digest({k: v for k, v in ledger.items() if k != 'ledger_sha256'})
    return ledger


def new_ledger(registration):
    """Caller may persist this ONLY if that candidate ledger has never existed."""
    r = validate_registration(registration)
    return _seal({'schema_version': 1, 'purpose': 'DINOv3_7B_finite_cumulative_TRAIN_ledger_v1',
                  'run_id': r['run_id'], 'registration_sha256': r['registration_sha256'],
                  'attempts': [], 'chunks_reserved': 0, 'elapsed_wall_seconds': 0,
                  'active': None, 'tips': {phase: None for phase in PHASES}})


def validate_ledger(ledger, registration):
    r = validate_registration(registration)
    fields = {'schema_version', 'purpose', 'run_id', 'registration_sha256', 'attempts', 'chunks_reserved',
              'elapsed_wall_seconds', 'active', 'tips', 'ledger_sha256'}
    l = ledger
    require(type(l) is dict and set(l) == fields and type(l['schema_version']) is int and l['schema_version'] == 1
            and l['purpose'] == 'DINOv3_7B_finite_cumulative_TRAIN_ledger_v1' and l['run_id'] == r['run_id']
            and l['registration_sha256'] == r['registration_sha256']
            and l['ledger_sha256'] == digest({k: v for k, v in l.items() if k != 'ledger_sha256'}), 'ledger_binding_or_fingerprint_changed')
    require(type(l['attempts']) is list and type(l['chunks_reserved']) is int
            and l['chunks_reserved'] == len(l['attempts']) and len(l['attempts']) <= r['budget']['max_chunks'], 'ledger_chunk_accounting_changed')
    tips, elapsed, active, seen = {phase: None for phase in PHASES}, 0, None, set()
    for row in l['attempts']:
        required = {'attempt_id', 'phase', 'owner', 'owner_sha256', 'requested_wall_seconds', 'max_updates',
                    'predecessor_sha256', 'predecessor_progress', 'status', 'outcome', 'cleanup_verified',
                    'elapsed_wall_seconds', 'report_sha256', 'progress', 'checkpoint_sha256', 'operation'}
        require(type(row) is dict and set(row) == required and _uuid(row['attempt_id'])
                and row['attempt_id'] not in seen and row['phase'] in PHASES and active is None, 'unique_serial_attempt_required')
        phase = row['phase']; tip = tips[phase]; plan = r['phases'][phase]
        prior = _zero() if tip is None else tip['progress']
        require(row['predecessor_sha256'] == (None if tip is None else tip['checkpoint_sha256'])
                and row['predecessor_progress'] == prior and row['operation'] in ('fit', 'finalize')
                and prior['complete'] == (row['operation'] == 'finalize'), 'latest_predecessor_required')
        require(type(row['owner']) is dict and bool(row['owner']) and len(canonical(row['owner'])) <= 65536
                and row['owner_sha256'] == digest(row['owner']), 'owner_evidence_reference_required')
        require(type(row['requested_wall_seconds']) is int and 1 <= row['requested_wall_seconds'] <= 3600
                and elapsed + row['requested_wall_seconds'] <= r['budget']['overall_wall_seconds']
                and type(row['max_updates']) is int and (row['max_updates'] == 0 if row['operation'] == 'finalize' else
                    1 <= row['max_updates'] <= min(500, plan['total_optimizer_steps'] - prior['optimizer_steps'])), 'attempt_budget_changed')
        seen.add(row['attempt_id'])
        if row['status'] == 'reserved':
            require(all(row[k] is None for k in ('outcome', 'cleanup_verified', 'elapsed_wall_seconds', 'report_sha256', 'progress', 'checkpoint_sha256')), 'unfinished_attempt_changed')
            active = {'attempt_id': row['attempt_id'], 'phase': phase, 'owner_sha256': row['owner_sha256']}
            continue
        require(row['status'] in ('finished', 'cleanup_unknown') and type(row['cleanup_verified']) is bool
                and (row['status'] == 'finished') == row['cleanup_verified']
                and row['outcome'] in ('paused', 'complete', 'failed', 'stopped', 'timeout', 'admission_denied')
                and _number(row['elapsed_wall_seconds']) and row['elapsed_wall_seconds'] >= 0 and _sha(row['report_sha256']), 'terminal_attempt_receipt_required')
        elapsed += row['elapsed_wall_seconds']
        if row['progress'] is not None:
            progress = _normalized(row['progress'], plan)
            delta = progress['optimizer_steps'] - prior['optimizer_steps']
            require(_sha(row['checkpoint_sha256']) and (delta == 0 and progress == prior
                    and row['checkpoint_sha256'] == row['predecessor_sha256'] if row['operation'] == 'finalize' else
                    0 < delta <= row['max_updates']), 'new_bounded_durable_progress_required')
            if row['cleanup_verified']:
                tips[phase] = {'checkpoint_sha256': row['checkpoint_sha256'], 'progress': progress,
                               'report_sha256': row['report_sha256'], 'attempt_id': row['attempt_id']}
        else:
            require(row['checkpoint_sha256'] is None, 'checkpoint_without_progress_forbidden')
        if row['outcome'] == 'admission_denied':
            require(row['progress'] is None, 'admission_denied_progress_forbidden')
        if row['outcome'] in ('paused', 'complete'):
            require(row['cleanup_verified'] and row['progress'] is not None
                    and row['progress']['complete'] == (row['outcome'] == 'complete'), 'qualified_progress_outcome_required')
        if not row['cleanup_verified']:
            active = {'attempt_id': row['attempt_id'], 'phase': phase, 'owner_sha256': row['owner_sha256']}
    require(l['active'] == active and l['tips'] == tips and _number(l['elapsed_wall_seconds'])
            and l['elapsed_wall_seconds'] == elapsed, 'ledger_cost_tip_or_owner_changed')
    return l


def reserve_attempt(ledger, registration, *, attempt_id, phase, owner, requested_wall_seconds,
                    predecessor_sha256, max_updates=500, operation='fit'):
    l = deepcopy(validate_ledger(ledger, registration)); r = registration
    require(l['active'] is None and phase in PHASES and _uuid(attempt_id), 'inactive_candidate_and_unique_attempt_required')
    require(l['chunks_reserved'] < r['budget']['max_chunks'], 'cumulative_chunk_budget_exhausted')
    prior = l['tips'][phase]
    progress = _zero() if prior is None else prior['progress']
    require(predecessor_sha256 == (None if prior is None else prior['checkpoint_sha256']), 'latest_checkpoint_required')
    require(operation in ('fit', 'finalize') and progress['complete'] == (operation == 'finalize'), 'explicit_fit_or_complete_finalize_required')
    require(type(max_updates) is int and (max_updates == 0 if operation == 'finalize' else 1 <= max_updates <= 500), 'bounded_chunk_update_limit_required')
    cap = 0 if operation == 'finalize' else min(max_updates, r['phases'][phase]['total_optimizer_steps'] - progress['optimizer_steps'])
    row = {'attempt_id': attempt_id, 'phase': phase, 'owner': deepcopy(owner), 'owner_sha256': digest(owner),
           'requested_wall_seconds': requested_wall_seconds, 'max_updates': cap,
           'predecessor_sha256': predecessor_sha256, 'predecessor_progress': deepcopy(progress),
           'operation': operation, 'status': 'reserved', 'outcome': None, 'cleanup_verified': None, 'elapsed_wall_seconds': None,
           'report_sha256': None, 'progress': None, 'checkpoint_sha256': None}
    l['attempts'].append(row); l['chunks_reserved'] += 1
    l['active'] = {'attempt_id': attempt_id, 'phase': phase, 'owner_sha256': row['owner_sha256']}
    _seal(l); validate_ledger(l, r)
    return l


def finish_attempt(ledger, registration, *, attempt_id, elapsed_wall_seconds, outcome,
                   cleanup_verified, report_sha256, progress=None, checkpoint_sha256=None):
    l = deepcopy(validate_ledger(ledger, registration))
    require(l['active'] is not None and l['active']['attempt_id'] == attempt_id
            and l['attempts'][-1]['status'] == 'reserved', 'one_reserved_attempt_receipt_required')
    row = l['attempts'][-1]
    require(type(cleanup_verified) is bool and _number(elapsed_wall_seconds) and elapsed_wall_seconds >= 0,
            'actual_cost_and_explicit_cleanup_required')
    row.update(status='finished' if cleanup_verified else 'cleanup_unknown', outcome=outcome,
               cleanup_verified=cleanup_verified, elapsed_wall_seconds=elapsed_wall_seconds,
               report_sha256=report_sha256, progress=deepcopy(progress), checkpoint_sha256=checkpoint_sha256)
    l['elapsed_wall_seconds'] += elapsed_wall_seconds
    if cleanup_verified:
        l['active'] = None
        if progress is not None:
            l['tips'][row['phase']] = {'checkpoint_sha256': checkpoint_sha256, 'progress': deepcopy(progress),
                                     'report_sha256': report_sha256, 'attempt_id': attempt_id}
    _seal(l); validate_ledger(l, registration)
    return l
