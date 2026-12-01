"""Summarize only the newly completed TRAIN objective diagnostic metadata.

No ML imports, checkpoint loads, GT rescoring, DEV inputs or threshold adoption.
"""
from __future__ import annotations
import argparse
from collections import Counter
import datetime
import hashlib
import json
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
COHORT_SHA = 'a08ecacf756d89763b1ee71813632cb10dadb6def785227c05527523831be99c'
GROUPS = ('full_anchor', 'native_grid', 'hard_normal', 'uniform_normal')


def require(ok, message):
    if not ok:
        raise ValueError('R18_objective_metadata_' + message)


def read(path, pin=None):
    path = Path(path).resolve(strict=True); before = path.stat()
    require(path.is_relative_to(ROOT) and path.is_file() and not path.is_symlink()
            and 0 < before.st_size < 8*1024**2, 'bounded_project_metadata_required')
    raw = path.read_bytes(); after = path.stat(); actual = hashlib.sha256(raw).hexdigest()
    require((before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
            and (pin is None or actual == pin), 'metadata_changed')
    return json.loads(raw.decode('utf-8-sig')), {'path': str(path), 'sha256': actual, 'bytes': len(raw)}


def distribution(values):
    values = [float(v) for v in values if v is not None]
    require(all(math.isfinite(v) for v in values), 'finite_observations_required')
    return {'n': len(values), 'min': min(values), 'median': statistics.median(values),
            'mean': statistics.fmean(values), 'max': max(values)} if values else {'n': 0, 'not_observed': True}


def loss_branch(key):
    return 'DN' if '_dn_' in key else 'encoder' if '_enc_' in key else 'decoder_aux' if '_aux_' in key else 'main'


def summarize(probes):
    result = {'tiles': len(probes), 'distinct_photos': len({p['sample_id'] for p in probes}),
              'positive_tiles': sum(bool(p['GT']) for p in probes), 'original_GT_intersections': sum(len(p['GT']) for p in probes)}
    result['retained_fraction'] = distribution(g['retained_fraction'] for p in probes for g in p['GT'])
    result['clipped_width_pixels'] = distribution(g['box_pixels'][2]-g['box_pixels'][0] for p in probes for g in p['GT'])
    result['clipped_height_pixels'] = distribution(g['box_pixels'][3]-g['box_pixels'][1] for p in probes for g in p['GT'])
    for mode in ('eval', 'train'):
        targets = [x for p in probes for x in p[mode]['matched_original_GT']]
        result[mode] = {
            'maximum_class1_score': distribution(p[mode]['maximum_class1_score'] for p in probes),
            'maximum_all_class_score': distribution(p[mode]['maximum_all_class_score'] for p in probes),
            'maximum_unmatched_class1_score': distribution(p[mode]['maximum_unmatched_class1_score'] for p in probes),
            'top1_class_counts': dict(Counter(p[mode]['top1_class'] for p in probes)),
            'best_IoU': distribution(x['best_IoU'] for x in targets),
            'best_IoU_query_class1_score': distribution(x['best_IoU_query_class1_score'] for x in targets),
            'Hungarian_query_IoU': distribution(x['Hungarian_query_IoU'] for x in targets),
            'Hungarian_query_class1_score': distribution(x['Hungarian_query_class1_score'] for x in targets),
            'recorded_query_best_IoU_atleast_point5': sum(x['best_IoU'] >= .5 for x in targets),
            'recorded_query_Hungarian_IoU_atleast_point5': sum(x['Hungarian_query_IoU'] >= .5 for x in targets),
            'GT_with_Hungarian_IoU_atleast_point5_and_existing_region_cut': sum(
                x['Hungarian_query_IoU'] >= .5 and x['Hungarian_query_class1_score'] >= .14477089047431946 for x in targets),
            'GT_with_Hungarian_IoU_atleast_point5_and_existing_image_cut': sum(
                x['Hungarian_query_IoU'] >= .5 and x['Hungarian_query_class1_score'] >= .3202420175075531 for x in targets)}
    result['loss'] = {key: distribution(p['loss'][key] for p in probes)
                      for key in ('total', 'VFL', 'weighted_L1_GIoU')}
    result['loss_by_branch'] = {}
    for branch in ('main', 'decoder_aux', 'encoder', 'DN'):
        result['loss_by_branch'][branch] = {
            family: distribution(sum(v for k, v in p['loss']['components'].items()
                                     if loss_branch(k) == branch and (family == 'total' or k.startswith(family))) for p in probes)
            for family in ('total', 'loss_vfl', 'loss_bbox', 'loss_giou')}
    gradient_probes = [p for p in probes if 'gradients' in p]
    result['gradient_sample_tiles'] = len(gradient_probes)
    result['gradients'] = {}
    for module in ('all', 'encoder', 'decoder', 'last_backbone_stage'):
        result['gradients'][module] = {key: distribution(p['gradients'][module][key] for p in gradient_probes)
                                      for key in ('VFL_gradient_norm', 'location_gradient_norm', 'gradient_cosine',
                                                  'total_gradient_norm', 'would_clip_scale_at10')}
        result['gradients'][module]['negative_VFL_location_cosine_observations'] = sum(
            p['gradients'][module]['gradient_cosine'] is not None and p['gradients'][module]['gradient_cosine'] < 0 for p in gradient_probes)
    result['observed_total_gradient_norm_over10_count'] = sum(p['gradients']['all']['total_gradient_norm'] > 10 for p in gradient_probes)
    result['gradient_scope'] = 'Only fixed diagnostic probes; not historical fitting clipping frequency, convergence, or cause.'
    return result


def paired(before, after):
    require([p['probe_id'] for p in before] == [p['probe_id'] for p in after], 'paired_probe_order_changed')
    output = {'tiles': len(before), 'eval_class1_score_delta': distribution(
        b['eval']['maximum_class1_score']-a['eval']['maximum_class1_score'] for a, b in zip(before, after)),
        'loss_delta': {key: distribution(b['loss'][key]-a['loss'][key] for a, b in zip(before, after))
                       for key in ('total', 'VFL', 'weighted_L1_GIoU')}}
    for mode in ('eval', 'train'):
        changes = []
        for a, b in zip(before, after):
            aa, bb = a[mode]['matched_original_GT'], b[mode]['matched_original_GT']
            require(a['GT'] == b['GT'] and len(aa) == len(bb) == len(a['GT']), 'paired_original_GT_changed')
            changes.extend((x, y) for x, y in zip(aa, bb))
        output[mode+'_GT_deltas'] = {key: distribution(y[key]-x[key] for x, y in changes)
                                    for key in ('best_IoU', 'best_IoU_query_class1_score', 'Hungarian_query_IoU', 'Hungarian_query_class1_score')}
    return output


def analyze(report_path):
    report, report_pin = read(report_path)
    raw_pin = report.get('result.json')
    require(isinstance(raw_pin, dict), 'terminal_result_reference_required')
    raw, raw_pin = read(raw_pin['path'], raw_pin['sha256'])
    answer = {'schema_version': 1, 'created_at_UTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'scope': 'New TRAIN-only native-query objective metadata; no prediction/GT rescoring or new inference.',
              'report': report_pin, 'result': raw_pin, 'elapsed_parent_wall_seconds': report.get('elapsed_wall_seconds'),
              'new_work_counts': {'ML_forwards': 0, 'autograd_passes': 0, 'optimizer_updates': 0, 'checkpoint_loads': 0,
                                  'GT_rescores': 0, 'DEV_threshold_tuning': 0, 'old_validation_replays': 0},
              'product_model_replacement': False, 'new_learning_started_or_authorized_by_analysis': False,
              'independent_FINAL_or_factory_qualification': False}
    qualified = (report.get('state') == 'complete_TRAIN_objective_diagnostic'
                 and report.get('diagnostic_qualified') is True and report.get('exit_code') == 0
                 and report.get('cleanup_verified') is True and report.get('remaining_processes') == 0
                 and report.get('gpu_cleanup_verified') is True and report.get('source_pins_after_unchanged') is True
                 and raw.get('complete') is True and raw.get('state') == 'complete_TRAIN_diagnostic')
    if not qualified:
        answer.update(state='incomplete_attempt_preserved_not_model_performance',
                      completed_forwards=raw.get('completed_forwards'), autograd_passes=raw.get('autograd_passes'),
                      observed_snapshot_probe_counts=[{'updates': s.get('completed_updates'), 'observed_probes': len(s.get('probes', []))}
                                                      for s in raw.get('snapshots', [])],
                      reason='Terminal qualification missing or failed; absent measurements are not zeros or model failure.')
        return answer
    require(raw['run_id'] == report['run_id'] and raw['worker_sha256'] == report['worker']['sha256']
            and raw['cohort_sha256'] == COHORT_SHA and raw['source_pre_post_verified'] is True
            and raw['completed_forwards'] == 128 and raw['autograd_passes'] == 32
            and raw['optimizer_updates'] == raw['new_mining_forwards'] == 0
            and [s['completed_updates'] for s in raw['snapshots']] == [1000, 3000], 'bound_new_diagnostic_required')
    first, second = [s['probes'] for s in raw['snapshots']]
    require(len(first) == len(second) == 32 and len({p['probe_id'] for p in first}) == 32
            and all(Counter(p['group'] for p in row) == {g: 8 for g in GROUPS} for row in (first, second)), 'exact32_strata_required')
    snapshots = {}
    for updates, probes in ((1000, first), (3000, second)):
        summary = {'all': summarize(probes), 'groups': {g: summarize([p for p in probes if p['group'] == g]) for g in GROUPS}}
        grid = [p for p in probes if p['group'] == 'native_grid']
        summary['native_grid_any_partial_GT'] = summarize([p for p in grid if any(not g['full'] for g in p['GT'])])
        summary['native_grid_all_GT_full'] = summarize([p for p in grid if all(g['full'] for g in p['GT'])])
        snapshots[str(updates)] = summary
    answer.update(state='complete_new_TRAIN_objective_metadata_analysis', cohort_sha256=COHORT_SHA,
                  actual_new_diagnostic={'forwards': 128, 'autograd_passes': 32, 'optimizer_updates': 0,
                                         'worker_elapsed_seconds': raw.get('elapsed_seconds'),
                                         'cuda_peak_allocated_bytes': raw.get('cuda_peak_allocated_bytes')},
                  snapshots=snapshots,
                  paired_deltas_3000_minus1000={'all': paired(first, second), 'groups': {
                      g: paired([p for p in first if p['group'] == g], [p for p in second if p['group'] == g]) for g in GROUPS}},
                  interpretation_limits=[
                      'These32 TRAIN crops are repeated fitting supports, not held-out accuracy, false-positive rate, or architecture capacity evidence.',
                      'Matched/best query IoU and scores reuse diagnostic observations; counts at fixed existing cuts do not select or change a threshold.',
                      'Eight fixed gradient probes per model describe those examples; they do not reconstruct clipping frequency or historical gradient competition.',
                      'Opposing gradients and IoU/score deltas are observations, not proof that VFL, partial targets, loss weights, frozen stages or another single mechanism caused DEV regression.',
                      'No next fit, remine, ratio reversal, model switch, checkpoint rollback, or operational promotion follows automatically.'])
    return answer


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--report', required=True)
    parser.add_argument('--output', default=str(ROOT/'qa-output/r18-focus1000-vs3000-TRAIN-objective-diagnostic-v1/analysis.json'))
    args = parser.parse_args(argv); result = analyze(args.report); output = Path(args.output).resolve()
    require(output.is_relative_to(ROOT/'qa-output') and not output.exists(), 'new_QA_output_required')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False); stream.write('\n')
    print(json.dumps({'state': result['state'], 'path': str(output), 'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'bytes': output.stat().st_size}, ensure_ascii=True))
    return 0 if result['state'] == 'complete_new_TRAIN_objective_metadata_analysis' else 2


if __name__ == '__main__':
    raise SystemExit(main())
