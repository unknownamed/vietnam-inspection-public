"""Failure metadata around the frozen snapshot/observe/monitor sequence.

No resource query, admission rule, retry or process control is implemented here.
The supplied frozen functions receive their original objects in original order.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import time


PURPOSE = 'frozen_local_resource_observation_failure_boundary_v1'
SAFE_CODES = frozenset({
    'local_smoke_gpu_telemetry_incomplete', 'local_smoke_gpu_memory_unknown',
    'local_smoke_fixed_gpu_missing', 'local_smoke_gpu_process_telemetry_incomplete',
    'local_smoke_gpu_process_identity_unknown', 'local_smoke_gpu_inventory_or_device_memory_unknown',
    'local_smoke_verified_native_job_members_required', 'local_smoke_ours_yielded_for_resource_pressure',
    'local_smoke_ours_yielded_for_new_gpu_client', 'local_smoke_nvidia_smi_missing',
    'local_smoke_gpu_telemetry_unavailable'})
_TYPES = frozenset({'ValueError', 'TypeError', 'AttributeError', 'RuntimeError', 'MemoryError',
    'OSError', 'PermissionError', 'FileNotFoundError', 'TimeoutExpired', 'UnicodeDecodeError',
    'KeyboardInterrupt', 'SystemExit', 'OwnedJobObservationRace'})
_SOURCES = frozenset({'dfine_windows_resource_observation.py', 'run-dfine-windows-training-v5.py',
    'run-dfine-windows-training-v4.py', 'run-patchcore-local-feature-smoke-v3.py',
    'local_gpu_job.py', 'process_runner.py'})


def _pids(value):
    if (type(value) is not list or len(value) > 4096 or
        any(type(pid) is not int or not 0 < pid <= 2**32 - 1 for pid in value) or
        value != sorted(set(value))):
        return {'state': 'unknown_or_invalid'}
    raw = json.dumps(value, separators=(',', ':')).encode('ascii')
    return {'state': 'recorded_pid_inventory_only', 'count': len(value),
        'sha256': hashlib.sha256(raw).hexdigest(), 'first_pids': value[:64],
        'truncated': len(value) > 64, 'start_identity_or_process_type_claimed': False}


def _snapshot(value):
    if type(value) is not dict:
        return {'state': 'returned_value_not_snapshot_dict'}
    result = {'state': 'selected_fields_only'}
    uuid = value.get('gpu_uuid')
    if type(uuid) is str and re.fullmatch(r'GPU-[0-9a-fA-F-]{36}', uuid):
        result['gpu_uuid'] = uuid
    for key in ('total_mib', 'free_mib', 'initial_free_mib', 'admitted_free_mib'):
        if type(value.get(key)) is int and 0 <= value[key] <= 2**63 - 1:
            result[key] = value[key]
    for key in ('process_inventory_complete', 'device_memory_complete',
                'per_process_memory_complete', 'process_type_known'):
        if type(value.get(key)) is bool:
            result[key] = value[key]
    if 'per_process_memory_bytes' in value and value['per_process_memory_bytes'] is None:
        result['per_process_memory_bytes'] = None
    observed = value.get('observed_monotonic')
    if type(observed) in (int, float) and math.isfinite(observed) and observed >= 0:
        result['observed_monotonic'] = observed
    result['pid_inventory'] = _pids(value.get('process_ids'))
    return result


def _resource_attribute(error):
    value = getattr(error, 'resource_observation', None)
    if type(value) is not dict:
        return {'present': value is not None, 'state': 'absent_or_unknown'}
    result = {'present': True, 'state': 'selected_original_exception_fields_only'}
    for key in ('new_gpu_pids', 'current_verified_owned_pids'):
        if key in value:
            result[key] = _pids(value[key])
    pin = value.get('baseline_inventory_sha256')
    if type(pin) is str and re.fullmatch('[0-9a-f]{64}', pin):
        result['baseline_inventory_sha256'] = pin
    return result


def _owned_pids(members):
    if type(members) is not tuple:
        return None
    try:
        pids = [getattr(member, 'pid', None) for member in members]
        if any(type(pid) is not int for pid in pids):
            return {'state': 'unknown_or_invalid'}
        return _pids(sorted(pids))
    except Exception:
        return {'state': 'unknown_or_invalid'}


def _exception(error):
    name = type(error).__name__
    args = error.args
    code = args[0] if (type(error) is ValueError and len(args) == 1 and
        type(args[0]) is str and len(args[0]) <= 160 and args[0] in SAFE_CODES) else None
    frames, omitted, tb = [], 0, error.__traceback__
    while tb is not None:
        code_object = tb.tb_frame.f_code
        source = Path(code_object.co_filename).name
        if source in _SOURCES and re.fullmatch(r'[A-Za-z_<>][A-Za-z0-9_.<>]{0,79}', code_object.co_name):
            frames.append({'source': source, 'function': code_object.co_name, 'line': tb.tb_lineno})
        else:
            omitted += 1
        tb = tb.tb_next
    omitted += max(0, len(frames) - 12)
    return {'error_type': name if name in _TYPES else 'OtherException', 'error_code': code,
        'frames': frames[-12:], 'omitted_frame_count': omitted,
        'raw_messages_paths_locals_or_environment_saved': False}


def observe_resources(support, *, baseline, observe, record):
    """Return the original monitor result or rethrow the original exception.

    ``record`` is called once on failure only. It receives diagnostic metadata,
    never an exception or process handle. It may persist this into the owning
    stage; its failure cannot replace the original safety/control exception.
    """
    phase = 'snapshot_call'
    current, members = None, None
    snapshot_returned = members_returned = False
    try:
        current = support.snapshot()
        snapshot_returned = True
        phase = 'owned_member_observation'
        members = observe()
        members_returned = True
        phase = 'resource_policy_check'
        return support.monitor_resources(current, baseline, members)
    except BaseException as error:
        try:
            record({'schema_version': 1, 'purpose': PURPOSE, 'phase': phase,
                'exception': _exception(error), 'snapshot_call_returned': snapshot_returned,
                'failed_snapshot': _snapshot(current) if snapshot_returned else None,
                'owned_member_observation_returned': members_returned,
                'owned_member_container_is_tuple': type(members) is tuple,
                'current_owned_pid_inventory': _owned_pids(members),
                'baseline': _snapshot(baseline), 'original_exception_resource_observation': _resource_attribute(error),
                'recorded_monotonic': time.monotonic(), 'snapshot_requeried': False,
                'resource_policy_changed': False, 'diagnostic_is_independent_resource_authority': False})
        except BaseException:
            # Includes allocation errors or control interruptions during diagnostics.
            pass
        raise
