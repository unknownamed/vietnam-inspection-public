"""Bounded diagnostics around two unchanged A5 calls; inert, stdlib only.

Diagnostic failures cannot replace an exception from the original function.
The returned state contains scalar metadata only, never a tensor or exception.
"""
from __future__ import annotations

from copy import deepcopy
import math
from pathlib import Path
import re


_TYPES = frozenset({'MemoryError', 'OutOfMemoryError', 'RuntimeError', 'ValueError',
    'TypeError', 'AttributeError', 'KeyError', 'OSError', 'PermissionError',
    'FileNotFoundError', 'KeyboardInterrupt', 'SystemExit', 'AssertionError'})
_SOURCES = frozenset({'dfine_windows_training_diagnostics.py', 'dfine_worker.py',
    'dfine_worker_v5.py', 'dfine_windows_training_worker_v4.py',
    'dfine_windows_training_io.py', 'migrate-dfine-windows-checkpoint-v5.py',
    'dfine_windows_runtime.py', 'dfine_windows_parent_guard.py'})
_MEMORY = ('process_private_commit_bytes', 'process_peak_commit_bytes',
    'process_working_set_bytes', 'job_peak_process_commit_bytes',
    'job_peak_total_commit_bytes', 'job_memory_limit_bytes', 'cuda_allocated_bytes',
    'cuda_reserved_bytes', 'cuda_peak_allocated_bytes', 'cuda_peak_reserved_bytes')
_IO_INTS = ('expected_file_bytes', 'offset', 'requested_bytes', 'returned_bytes', 'index')
_IO_TIMES = ('started_monotonic', 'finished_monotonic', 'duration_seconds')


def _type(error):
    name = type(error).__name__
    return name if name in _TYPES else 'OtherException'


def exception_record(error):
    name = _type(error)
    category = ('memory_allocation_failure_device_unspecified' if name in ('MemoryError', 'OutOfMemoryError') else
                'control_interruption' if isinstance(error, (KeyboardInterrupt, SystemExit)) else
                'os_error' if isinstance(error, OSError) else 'other_exception')
    args = error.args
    code = args[0] if (type(error) is ValueError and len(args) == 1 and type(args[0]) is str
        and len(args[0]) <= 160 and re.fullmatch(r'dfine_[a-z0-9_]+', args[0])) else None
    frames, omitted, trace = [], 0, error.__traceback__
    while trace is not None:
        frame = trace.tb_frame.f_code
        source = Path(frame.co_filename).name
        if source in _SOURCES and re.fullmatch(r'[A-Za-z_<>][A-Za-z0-9_.<>]{0,79}', frame.co_name):
            frames.append({'source': source, 'function': frame.co_name, 'line': trace.tb_lineno})
        else:
            omitted += 1
        trace = trace.tb_next
    omitted += max(0, len(frames) - 12)
    number = lambda key: getattr(error, key, None) if type(getattr(error, key, None)) is int and 0 <= getattr(error, key) <= 65535 else None
    return {'error_type': name, 'category': category, 'error_code': code,
        'errno': number('errno'), 'winerror': number('winerror'), 'frames': frames[-12:],
        'omitted_frame_count': omitted, 'raw_message_saved': False,
        'locals_environment_or_exception_object_saved': False,
        'cause_of_allocation_failure_proven': False}


def _memory(value):
    if type(value) is not dict:
        return {'state': 'unknown'}
    result = {key: value[key] for key in _MEMORY
              if type(value.get(key)) is int and 0 <= value[key] <= 2**63 - 1}
    for key in ('pid', 'process_created_filetime'):
        if type(value.get(key)) is int and 0 < value[key] <= 2**63 - 1:
            result[key] = value[key]
    if type(value.get('owner_sid')) is str and re.fullmatch(r'S-1-[0-9-]{1,180}', value['owner_sid']):
        result['owner_sid'] = value['owner_sid']
    required = set(_MEMORY[:8]) | {'pid', 'process_created_filetime', 'owner_sid'}
    result['state'] = 'measured_fields_present' if required.issubset(result) else 'unknown_or_partial'
    result['independent_ownership_authority'] = False
    return result


def _io(value):
    if type(value) is not dict:
        return {'state': 'unknown'}
    source = value.get('last_operation')
    source = source if type(source) is dict else {}
    result = {key: source[key] for key in _IO_INTS
              if type(source.get(key)) is int and 0 <= source[key] <= 2**63 - 1}
    for key in _IO_TIMES:
        item = source.get(key)
        if type(item) in (int, float) and math.isfinite(item) and item >= 0:
            result[key] = item
    if source.get('operation') == 'read':
        result['operation'] = 'read'
    if source.get('domain') in ('checkpoint', 'environment', 'base_python'):
        result['reader_reported_domain'] = source['domain']
    relative = source.get('relative')
    if type(relative) is str and re.fullmatch(r'[A-Za-z0-9_.-]{1,160}', relative):
        result['basename'] = relative
    maximum = value.get('maximum_read_call_seconds')
    if type(maximum) in (int, float) and math.isfinite(maximum) and maximum >= 0:
        result['maximum_read_call_seconds'] = maximum
    return {'state': 'reader_metadata_only', 'last_operation': result,
        'domain_classification_independently_verified': False, 'cause_determined': False}


def install_failure_boundaries(a5, *, snapshot, publish, io_evidence):
    """Delegate identical objects/arguments, preserving original return/rethrow.

    ``publish`` receives a bounded metadata copy. Ordinary diagnostic errors
    remain unknown; control interrupts outside an original failure propagate.
    Wrappers expose ``__wrapped__`` for identity/code checks by the owner.
    """
    forward, assets = a5._forward_loss, a5._verify_assets
    if not all(callable(item) for item in (forward, assets, snapshot, publish, io_evidence)):
        raise ValueError('dfine_windows_train_diagnostic_callables_required')
    forward_code, assets_code = forward.__code__, assets.__code__
    state = {'schema_version': 1, 'purpose': 'original_forward_and_assets_failure_boundaries_v1',
        'forward_entries': 0, 'forward_completions': 0, 'forward_failures': 0,
        'assets_entries': 0, 'assets_completions': 0, 'assets_failures': 0,
        'first_forward_snapshots': [], 'primary_forward_exception': None,
        'source_audit_exception': None, 'diagnostic_error_count': 0, 'diagnostic_errors': [],
        'original_forward_code_unchanged': True, 'original_assets_code_unchanged': True,
        'arguments_or_return_objects_transformed': False, 'model_math_or_rng_changed': False,
        'raw_messages_locals_tensors_or_exception_objects_saved': False}

    def diagnostic_error(operation, error):
        state['diagnostic_error_count'] += 1
        if len(state['diagnostic_errors']) < 3:
            state['diagnostic_errors'].append({'operation': operation, 'error_type': _type(error)})

    def capture(operation, callback, sanitize, *, preserving_original):
        try:
            return sanitize(callback())
        except BaseException as error:
            if not preserving_original and isinstance(error, (KeyboardInterrupt, SystemExit)):
                raise
            diagnostic_error(operation, error)
            return {'state': 'unknown', 'error_type': _type(error)}

    def emit(*, preserving_original):
        try:
            publish(deepcopy(state))
        except BaseException as error:
            if not preserving_original and isinstance(error, (KeyboardInterrupt, SystemExit)):
                raise
            diagnostic_error('publish', error)

    def forward_wrapper(*args, **kwargs):
        state['forward_entries'] += 1
        first = state['forward_entries'] == 1
        state['original_forward_code_unchanged'] = forward.__code__ is forward_code
        if first:
            state['first_forward_snapshots'].append({'stage': 'before_original_forward',
                'memory': capture('pre_forward_snapshot', snapshot, _memory, preserving_original=False)})
            emit(preserving_original=False)
        try:
            result = forward(*args, **kwargs)
        except BaseException as error:
            try:
                state['forward_failures'] += 1
                if state['primary_forward_exception'] is None:
                    state['primary_forward_exception'] = {'exception': exception_record(error),
                        'memory': capture('forward_failure_snapshot', snapshot, _memory, preserving_original=True),
                        'io': capture('forward_failure_io', io_evidence, _io, preserving_original=True)}
                emit(preserving_original=True)
            except BaseException as diagnostic_failure:
                try:
                    diagnostic_error('forward_failure_record', diagnostic_failure)
                except BaseException:
                    pass
            raise
        state['forward_completions'] += 1
        if first:
            state['first_forward_snapshots'].append({'stage': 'after_original_forward',
                'memory': capture('post_forward_snapshot', snapshot, _memory, preserving_original=False)})
            emit(preserving_original=False)
        return result

    def assets_wrapper(*args, **kwargs):
        state['assets_entries'] += 1
        state['original_assets_code_unchanged'] = assets.__code__ is assets_code
        try:
            result = assets(*args, **kwargs)
        except BaseException as error:
            try:
                state['assets_failures'] += 1
                if state['source_audit_exception'] is None:
                    state['source_audit_exception'] = {'exception': exception_record(error),
                        'after_forward_entry': state['forward_entries'] > 0,
                        'memory': capture('assets_failure_snapshot', snapshot, _memory, preserving_original=True),
                        'io': capture('assets_failure_io', io_evidence, _io, preserving_original=True)}
                emit(preserving_original=True)
            except BaseException as diagnostic_failure:
                try:
                    diagnostic_error('assets_failure_record', diagnostic_failure)
                except BaseException:
                    pass
            raise
        state['assets_completions'] += 1
        return result

    forward_wrapper.__wrapped__ = forward
    assets_wrapper.__wrapped__ = assets
    a5._forward_loss, a5._verify_assets = forward_wrapper, assets_wrapper
    return state
