"""Read a bounded QA report without emitting its embedded artifacts or payloads.

This is a diagnostic view, not a replacement for a frozen receipt validator.
It imports no project module and starts no worker, network connection or model.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
from uuid import UUID

PROJECT = Path(__file__).resolve().parent.parent
QA = PROJECT / 'qa-output'
MAX_REPORT_BYTES = 8 * 1024**2
_SHA = re.compile(r'[0-9a-f]{64}\Z')
_CODE = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,159}\Z')


def _pairs(rows):
    value = {}
    for key, item in rows:
        if key in value:
            raise ValueError('lab_summary_duplicate_json_key')
        value[key] = item
    return value


def read_report(path, *, qa=QA):
    path = Path(os.path.abspath(path))
    qa = Path(os.path.abspath(qa))
    if not path.is_relative_to(qa) or path.suffix != '.json':
        raise ValueError('lab_summary_qa_json_required')
    for parent in (path, *path.parents):
        info = parent.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('lab_summary_path_alias')
        if parent == qa:
            break
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 < before.st_size <= MAX_REPORT_BYTES:
        raise ValueError('lab_summary_bounded_regular_file_required')
    # Windows path stat and descriptor stat expose different ctime semantics.
    # Compare their common identity fields across APIs, and ctime within one API.
    key = lambda item: (item.st_dev, item.st_ino, item.st_nlink, item.st_size, item.st_mtime_ns)
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(MAX_REPORT_BYTES + 1)
        after = os.fstat(stream.fileno())
    final = path.lstat()
    if (len(raw) > MAX_REPORT_BYTES or any(key(item) != key(before) for item in (opened, after, final))
            or opened.st_ctime_ns != after.st_ctime_ns or before.st_ctime_ns != final.st_ctime_ns
            or os.name != 'nt' and opened.st_ctime_ns != before.st_ctime_ns):
        raise ValueError('lab_summary_report_changed')
    report = json.loads(raw, object_pairs_hook=_pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('lab_summary_nonfinite_json')))
    if type(report) is not dict:
        raise ValueError('lab_summary_report_object_required')
    return report, hashlib.sha256(raw).hexdigest()


def _object(value):
    return value if type(value) is dict else {}


def _number(value):
    return value if type(value) in (int, float) and math.isfinite(value) else None


def _code(value):
    return value if type(value) is str and _CODE.fullmatch(value) else None


def summary(report, raw_sha256):
    """Explicit scalar allowlist. Never recursively print a report subtree."""
    if type(raw_sha256) is not str or not _SHA.fullmatch(raw_sha256):
        raise ValueError('lab_summary_raw_digest_required')
    audit = _object(report.get('post_exit_audit'))
    inspection = _object(audit.get('checkpoint_inspection_receipt'))
    migration = _object(audit.get('checkpoint_migration_receipt'))
    checkpoint = _object(report.get('durable_checkpoint')) or _object(migration.get('durable_checkpoint'))
    if not checkpoint:
        checkpoint = _object(_object(inspection.get('checkpoint')).get('internal'))
    if not checkpoint:
        checkpoint = _object(_object(audit.get('checkpoint_receipt')).get('value'))
    result = {'summary_is_not_qualification': True, 'report_sha256': raw_sha256,
        'state': _code(report.get('state'))}
    job = report.get('job_id')
    try:
        result['job_id'] = job if type(job) is str and str(UUID(job)) == job else None
    except ValueError:
        result['job_id'] = None
    for name in ('execution_attempted', 'cleanup_verified', 'ssh_connection_closed', 'model_loaded', 'gpu_used'):
        value = report.get(name)
        result[name] = value if type(value) is bool else None
    result['elapsed_wall_seconds'] = _number(report.get('elapsed_wall_seconds'))
    result['exit_code'] = report.get('exit_code') if type(report.get('exit_code')) is int else None
    result['errors'] = {name: _code(report.get(name)) for name in ('error_type', 'error_code', 'audit_error_type')}
    progress = {}
    for name in ('updates', 'committed_exposures'):
        value = checkpoint.get(name)
        if type(value) is int and 0 <= value <= 10**12:
            progress[name] = value
    cursor = checkpoint.get('cursor')
    if (type(cursor) is dict and set(cursor) == {'epoch', 'index'}
            and all(type(value) is int and 0 <= value <= 10**12 for value in cursor.values())):
        progress['cursor'] = cursor
    result['reported_progress'] = progress or None
    fit = _object(_object(audit.get('fit_receipt')).get('value'))
    result['fit_peak_bytes'] = {name: _number(fit.get(name))
        for name in ('peak_allocated_bytes', 'peak_reserved_bytes')}
    phases = {}
    for name in ('inspection_helper_phase', 'migration_helper_phase', 'generation_helper_phase'):
        phase = _code(_object(_object(audit.get(name)).get('value')).get('phase'))
        if phase is not None:
            phases[name] = phase
    result['helper_phases'] = phases
    diagnostics = {}
    for name in ('inspection_helper_failure', 'migration_helper_failure', 'generation_helper_failure'):
        row = _object(audit.get(name))
        row = _object(row.get('value')) if 'value' in row else row
        if row:
            diagnostics[name] = {key: _code(row.get(key))
                for key in ('phase', 'exception_type', 'error_code', 'source_function')}
            line = row.get('source_line')
            if type(line) is int and 0 < line <= 10**6:
                diagnostics[name]['source_line'] = line
    result['helper_failures'] = diagnostics
    runtime = _object(audit.get('guardian_runtime_postexit'))
    if runtime:
        result['reported_runtime_postexit'] = {
            'state': _code(runtime.get('state')), 'failure_code': _code(runtime.get('failure_code')),
            'runtime_audit_phase': _code(runtime.get('runtime_audit_phase')),
            'monitor_checks': _number(runtime.get('monitor_checks')),
            'max_monitor_gap_seconds': _number(runtime.get('observed_max_monitor_gap_seconds'))}
    failure = _object(report.get('failure_details'))
    if failure:
        result['reported_worker_failure'] = {key: _code(failure.get(key))
            for key in ('phase', 'category', 'error_type', 'error_code')}
    worker = _object(_object(report.get('result')).get('value'))
    if worker:
        result['reported_worker_peak_bytes'] = {key: _number(worker.get(key))
            for key in ('peak_allocated_bytes', 'peak_reserved_bytes')}
    metrics = _object(_object(report.get('metrics')).get('value'))
    clean = _object(metrics.get('common_clean_dev'))
    views = {'full_native': metrics.get('native_policy'),
        'clean_native': clean.get('native_policy'),
        'full_common5': _object(metrics.get('common_top5')).get('full175'),
        'clean_common5': clean.get('common_top5')}
    projected = {}
    for name, view in views.items():
        if type(view) is not dict:
            continue
        counts = _object(view.get('counts'))
        projected[name] = {'complete': view.get('complete') if type(view.get('complete')) is bool else None,
            'counts': {key: value if type(value) is int and 0 <= value <= 10**12 else None
                for key in ('tp','fn','fp','tn','matched_instances','predicted_boxes','positive_images',
                            'negative_images','ground_truth_instances','completed_samples','expected_samples')
                for value in (counts.get(key),)}}
    if projected:
        result['reported_development_views'] = projected
    if len(json.dumps(result, ensure_ascii=True, allow_nan=False).encode()) > 4096:
        raise ValueError('lab_summary_output_limit')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    args = parser.parse_args(argv)
    report, sha256 = read_report(args.report)
    print(json.dumps(summary(report, sha256), ensure_ascii=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
