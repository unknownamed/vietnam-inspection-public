"""Fixed local TRAIN measurement profile. No native query or ML on import.

This is a LOCAL workstation policy successor. LAB protection is unchanged.
The 9512 MiB admission is provisional measurement admission, not a proven
whole-job requirement or permission to reduce the 4096 MiB live floor.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import signal
import time

PURPOSE = 'local_first_normal_train_memory_measurement_v1'
GPU = 'GPU-00000000-0000-4000-8000-755f55d0b2f8'
REFERENCE = {'path': 'qa-output/dfine-windows-training-v4/00000000-0000-4000-8000-20157f326c25.json',
    'sha256': '5163125ee3f2a5c11658052eccb4687b47bedc227e277cd12462c9f79ddbeeee',
    'train_peak_reserved_bytes': 4605345792, 'train_peak_reserved_mib': 4392,
    'peak_scope': 'after_original_A5_resume_peak_reset_not_startup_or_whole_device'}
POLICY = {'schema_version': 1, 'purpose': PURPOSE, 'gpu_uuid': GPU,
    'reference_train_peak_mib': 4392, 'provisional_outside_allocator_and_transient_mib': 1024,
    'admission_free_mib': 9512, 'live_free_floor_mib': 4096, 'allocator_max_bytes': 6*1024**3,
    'job_memory_max_bytes': 16*1024**3, 'host_admission_min_bytes': 24*1024**3,
    'host_live_min_bytes': 4*1024**3, 'cpu_count': 4, 'monitor_max_gap_seconds': 5,
    'initial_updates': 950, 'target_published_updates': 1000,
    'gpu_soft_deadline_seconds': 900, 'gpu_hard_deadline_seconds': 1080,
    'new_pid_alone_is_pressure': False, 'other_processes_changed': False,
    'whole_device_usage_attributed_to_ours': False, 'display_stability_claimed': False,
    'per_process_memory_required': False, 'final_reserve_reduction_qualified': False}
STOP_REASON = 'pilot_published_target_1000'
SAFE_CODES=frozenset('dfine_windows_train_pilot_'+code for code in (
    'pid_inventory_unknown','selected_gpu_changed','device_capacity_changed','admission_headroom_low',
    'sample_clock_unknown','sample_clock_regressed','pid_inventory_limit','verified_native_job_members_required',
    'baseline_policy_changed','gpu_observation_gap','live_gpu_floor_low','peak_reset_installed_twice',
    'startup_allocator_peak_unknown_or_over_cap','fixed_target_required','published_beyond_fixed_target',
    'target_published_twice','target_publication_counts_changed','target_payload_pin_missing',
    'owned_stop_handler_required','event_metadata_changed','new_driver_event_stop_ours')) | frozenset({
    'local_smoke_gpu_telemetry_incomplete','local_smoke_gpu_memory_unknown','local_smoke_fixed_gpu_missing',
    'local_smoke_gpu_process_telemetry_incomplete','local_smoke_gpu_process_identity_unknown',
    'local_smoke_gpu_inventory_or_device_memory_unknown','local_smoke_nvidia_smi_missing',
    'local_smoke_gpu_telemetry_unavailable'})


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def require(value, code):
    if value is not True:
        raise ValueError('dfine_windows_train_pilot_' + code)


def _pids(value):
    require(type(value) is list and len(value) <= 4096 and value == sorted(set(value))
        and all(type(pid) is int and 0 < pid <= 2**32-1 for pid in value), 'pid_inventory_unknown')
    return {'count': len(value), 'sha256': hashlib.sha256(canonical(value)).hexdigest(),
        'first_pids': value[:64], 'truncated': len(value) > 64,
        'process_start_identity_or_type_claimed': False}


def checked(support, value):
    result = support.checked_snapshot(value)
    require(result.get('gpu_uuid') == GPU, 'selected_gpu_changed')
    _pids(result['process_ids'])
    return result


def admit_baseline(support, first, second):
    first, second = checked(support, first), checked(support, second)
    require(first['total_mib'] == second['total_mib'], 'device_capacity_changed')
    require(min(first['free_mib'], second['free_mib']) >= POLICY['admission_free_mib'], 'admission_headroom_low')
    # Desktop clients may arrive between the two fresh observations. A PID list
    # is not a start identity or evidence of contention. Fresh memory is required.
    pids = sorted(set(first['process_ids']) | set(second['process_ids']))
    return {'policy': PURPOSE, 'policy_sha256': hashlib.sha256(canonical(POLICY)).hexdigest(),
        'gpu_uuid': GPU, 'process_ids': pids, 'inventory_sha256': hashlib.sha256(canonical(pids)).hexdigest(),
        'total_mib': second['total_mib'], 'initial_free_mib': first['free_mib'],
        'admitted_free_mib': second['free_mib'], 'process_inventory_complete': True,
        'device_memory_complete': True, 'per_process_memory_complete': False,
        'per_process_memory_bytes': None, 'process_type_known': False,
        'pid_inventory_changed_during_admission': first['process_ids'] != second['process_ids'],
        'other_gpu_idle_claimed': False, 'whole_job_requirement_proven': False,
        'baseline_identity_scope': 'PID_inventory_only_not_process_start_identity'}


class Telemetry:
    """Bounded aggregates of actual snapshots, including startup and teardown.

    The maximum used value is a sampled whole-device lower bound and includes
    other applications. Gaps are retained; no interpolation or attribution.
    """
    def __init__(self):
        self.count = 0
        self.first = self.last = None
        self.minimum_free = self.maximum_used = None
        self.total = None
        self.max_gap = 0.
        self.new_pids = set()
        self.chain = '0'*64

    def record(self, current, baseline, own_pids):
        now = current['observed_monotonic']
        require(type(now) in (int, float) and math.isfinite(now), 'sample_clock_unknown')
        if self.last is not None:
            require(now >= self.last, 'sample_clock_regressed')
            self.max_gap = max(self.max_gap, now-self.last)
        if self.total is not None:
            require(current['total_mib'] == self.total, 'device_capacity_changed')
        else:
            self.total = current['total_mib']
            self.first = now
        self.last = now
        self.count += 1
        free = current['free_mib']
        self.minimum_free = free if self.minimum_free is None else min(self.minimum_free, free)
        used = self.total-free
        self.maximum_used = used if self.maximum_used is None else max(self.maximum_used, used)
        self.new_pids.update(set(current['process_ids'])-set(baseline['process_ids'])-set(own_pids))
        require(len(self.new_pids) <= 4096, 'pid_inventory_limit')
        self.chain = hashlib.sha256(self.chain.encode('ascii')+canonical(current)).hexdigest()

    def evidence(self):
        return {'schema_version': 1, 'purpose': PURPOSE, 'actual_snapshot_count': self.count,
            'first_observed_monotonic': self.first, 'last_observed_monotonic': self.last,
            'maximum_observed_gap_seconds': self.max_gap, 'device_total_mib': self.total,
            'minimum_sampled_free_mib': self.minimum_free, 'maximum_sampled_whole_device_used_mib': self.maximum_used,
            'snapshot_sequence_sha256': self.chain, 'new_unowned_pid_inventory': _pids(sorted(self.new_pids)),
            'per_process_memory_bytes': None, 'per_process_memory_complete': False,
            'unsampled_peak_known': False, 'other_application_memory_attributed_to_ours': False,
            'new_pid_alone_caused_stop': False, 'display_stability_verified': False}


def monitor_resources(support, current, baseline, own_members, *, telemetry):
    from mnc_harness.local_gpu_job import OwnedJobMember
    current = checked(support, current)
    require(type(own_members) is tuple and all(type(member) is OwnedJobMember for member in own_members),
        'verified_native_job_members_required')
    require(baseline.get('policy') == PURPOSE and baseline.get('policy_sha256') == hashlib.sha256(canonical(POLICY)).hexdigest(),
        'baseline_policy_changed')
    own = sorted({member.pid for member in own_members})
    telemetry.record(current, baseline, own)
    require(telemetry.max_gap <= POLICY['monitor_max_gap_seconds'], 'gpu_observation_gap')
    require(current['free_mib'] >= POLICY['live_free_floor_mib'], 'live_gpu_floor_low')
    return True


def _safe_error(error):
    code = error.args[0] if type(error) is ValueError and len(error.args) == 1 and type(error.args[0]) is str else None
    if not (code and len(code) <= 160 and code in SAFE_CODES):
        code = None
    frames, tb = [], error.__traceback__
    allowed = {'dfine_windows_local_pilot.py', 'run-dfine-windows-training-v6.py',
        'run-patchcore-local-feature-smoke-v3.py', 'local_gpu_job.py'}
    while tb:
        source, name = Path(tb.tb_frame.f_code.co_filename).name, tb.tb_frame.f_code.co_name
        if source in allowed and re.fullmatch(r'[A-Za-z_<>][A-Za-z0-9_.<>]{0,79}', name):
            frames.append({'source': source, 'function': name, 'line': tb.tb_lineno})
        tb = tb.tb_next
    return {'error_type': type(error).__name__ if type(error).__name__ in {
        'ValueError', 'RuntimeError', 'TypeError', 'MemoryError', 'OSError', 'PermissionError',
        'TimeoutExpired', 'KeyboardInterrupt', 'SystemExit', 'OwnedJobObservationRace'} else 'OtherException',
        'error_code': code, 'frames': frames[-12:], 'raw_messages_paths_locals_or_environment_saved': False}


def observe_resources(support, *, baseline, observe, record, telemetry):
    phase, current, members = 'snapshot_call', None, None
    try:
        current = support.snapshot()
        phase = 'owned_member_observation'
        members = observe()
        phase = 'resource_policy_check'
        return monitor_resources(support, current, baseline, members, telemetry=telemetry)
    except BaseException as error:
        try:
            safe = None
            if type(current) is dict:
                safe = {key: current.get(key) for key in ('gpu_uuid', 'total_mib', 'free_mib',
                    'observed_monotonic', 'device_memory_complete', 'process_inventory_complete')}
                safe['pid_inventory'] = _pids(current.get('process_ids'))
            record({'schema_version': 1, 'purpose': PURPOSE, 'phase': phase, 'exception': _safe_error(error),
                'failed_snapshot': safe, 'snapshot_requeried': False, 'resource_policy_changed': True,
                'policy_change': 'local_new_pid_alone_nonfatal_and_provisional_measured_admission',
                'live_free_floor_mib': POLICY['live_free_floor_mib']})
        except BaseException:
            pass
        raise


def install_peak_reset(torch, state):
    """Capture pre-reset peaks; delegate the original A5 reset exactly once."""
    original = torch.cuda.reset_peak_memory_stats
    require(state.get('peak_reset_hook_installed') is not True, 'peak_reset_installed_twice')
    state['peak_reset_hook_installed'] = True
    def reset(*args, **kwargs):
        allocated, reserved = torch.cuda.max_memory_allocated(), torch.cuda.max_memory_reserved()
        require(type(allocated) is int and type(reserved) is int and 0 <= allocated <= reserved <= POLICY['allocator_max_bytes'],
            'startup_allocator_peak_unknown_or_over_cap')
        state['startup_peak_before_original_reset'] = {'allocated_bytes': allocated, 'reserved_bytes': reserved,
            'scope': 'startup_through_resume_before_original_A5_reset', 'whole_device_peak': False}
        # Restore first, including when the original reset raises. Subsequent
        # calls remain the original function rather than creating extra resets.
        torch.cuda.reset_peak_memory_stats = original
        state['original_peak_reset_calls'] += 1
        result = original(*args, **kwargs)
        state['original_peak_reset_completed'] = True
        return result
    reset.__wrapped__ = original
    torch.cuda.reset_peak_memory_stats = reset


def install_worker_pilot(worker, *, io_state, publication, output, target_updates=1000, get_handler=signal.getsignal):
    """Stop only after the unchanged original publisher committed update700.

    This wraps I/O25's save wrapper, not A5.train/forward/loss/optimizer/RNG.
    The existing A5 own stop handler is invoked synchronously before next crop.
    """
    require(type(target_updates) is int and target_updates == POLICY['target_published_updates'], 'fixed_target_required')
    original = worker._save_checkpoint
    state = {'schema_version': 1, 'purpose': PURPOSE, 'target_updates': target_updates,
        'original_peak_reset_calls': 0, 'original_peak_reset_completed': False,
        'peak_reset_hook_installed': False, 'startup_peak_before_original_reset': None,
        'target_save_completed': False, 'target_publication': None, 'owned_stop_handler_called': False,
        'original_save_calls': 0, 'model_math_or_rng_changed': False,
        'save_arguments_or_return_objects_transformed': False}
    def save(*args, **kwargs):
        result = original(*args, **kwargs)
        state['original_save_calls'] += 1
        updates = kwargs.get('updates')
        require(type(updates) is int and updates <= target_updates, 'published_beyond_fixed_target')
        if updates == target_updates:
            require(state['target_save_completed'] is False, 'target_published_twice')
            selected = publication.resolve(Path(output)/'latest.checkpoint.json', verify_payload=False)
            receipt = selected['receipt']
            require(receipt.get('updates') == updates and receipt.get('cursor') == kwargs.get('cursor')
                and receipt.get('committed_exposures') == kwargs.get('exposures')
                and receipt.get('binding') == kwargs.get('binding') and receipt.get('gradients_pending') is False,
                'target_publication_counts_changed')
            require(type(selected.get('sha256')) is str and re.fullmatch('[0-9a-f]{64}', selected['sha256']) is not None,
                'target_payload_pin_missing')
            state['target_save_completed'] = True
            state['target_publication'] = {key: selected[key] for key in ('path', 'sha256', 'bytes', 'receipt_sha256', 'pointer_sha256')}
            prior = io_state.get('stop_requested')
            if prior is None:
                handler = get_handler(signal.SIGINT)
                require(callable(handler) and getattr(handler, '__name__', None) == 'request_stop'
                    and getattr(handler, '__module__', None) == worker.__name__, 'owned_stop_handler_required')
                handler(signal.SIGINT, None)
                io_state['stop_requested'] = STOP_REASON
                state['owned_stop_handler_called'] = True
            # A prior deadline/cancel reason is never erased by this helper.
        return result
    save.__wrapped__ = original
    worker._save_checkpoint = save
    return state


def query_display_health():
    """Bounded get-only Windows observations, with no GUI stability inference.

    Reads at most 16 recent System Display/nvlddmkm records. Native call latency
    is measured, not assumed bounded; a slow optional read is marked unknown.
    The existing independent parent freshness guard remains authoritative.
    No rendered message, user data, event XML or environment is retained.
    """
    import os
    if os.name != 'nt':
        return {'state':'unavailable_platform','dwm_composition_enabled':None,'driver_events':None,
            'display_stability_verified':False}
    import ctypes
    from ctypes import wintypes
    import xml.etree.ElementTree as ET
    started=time.monotonic();query=None;events=[];api=None
    result={'state':'unknown','dwm_composition_enabled':None,'driver_events':None,
        'driver_event_messages_saved':False,'display_stability_verified':False,
        'ui_responsiveness_measured':False,'event_scope':'last18minutes_System_Display4101_or_nvlddmkm_max16'}
    try:
        dwm=ctypes.WinDLL('dwmapi',use_last_error=True);enabled=wintypes.BOOL()
        fn=dwm.DwmIsCompositionEnabled;fn.argtypes=[ctypes.POINTER(wintypes.BOOL)];fn.restype=ctypes.c_long
        if fn(ctypes.byref(enabled))==0:result['dwm_composition_enabled']=bool(enabled.value)
        api=ctypes.WinDLL('wevtapi',use_last_error=True)
        api.EvtQuery.argtypes=[wintypes.HANDLE,wintypes.LPCWSTR,wintypes.LPCWSTR,wintypes.DWORD];api.EvtQuery.restype=wintypes.HANDLE
        api.EvtNext.argtypes=[wintypes.HANDLE,wintypes.DWORD,ctypes.POINTER(wintypes.HANDLE),wintypes.DWORD,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)];api.EvtNext.restype=wintypes.BOOL
        api.EvtRender.argtypes=[wintypes.HANDLE,wintypes.HANDLE,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,ctypes.POINTER(wintypes.DWORD),ctypes.POINTER(wintypes.DWORD)];api.EvtRender.restype=wintypes.BOOL
        api.EvtClose.argtypes=[wintypes.HANDLE];api.EvtClose.restype=wintypes.BOOL
        expression="*[System[((Provider[@Name='Display'] and EventID=4101) or Provider[@Name='nvlddmkm']) and TimeCreated[timediff(@SystemTime) <= 1080000]]]"
        query=api.EvtQuery(None,'System',expression,0x201)
        if not query:raise OSError()
        rows=[];exhausted=False
        for _ in range(16):
            handle=wintypes.HANDLE();returned=wintypes.DWORD()
            if not api.EvtNext(query,1,ctypes.byref(handle),0,0,ctypes.byref(returned)):
                if ctypes.get_last_error()==259:exhausted=True;break
                raise OSError()
            if returned.value!=1 or not handle:raise OSError()
            events.append(handle);used=wintypes.DWORD();count=wintypes.DWORD()
            api.EvtRender(None,handle,1,0,None,ctypes.byref(used),ctypes.byref(count))
            if ctypes.get_last_error()!=122 or not 0<used.value<=32768:raise OSError()
            buffer=ctypes.create_unicode_buffer((used.value+1)//2)
            if not api.EvtRender(None,handle,1,ctypes.sizeof(buffer),buffer,ctypes.byref(used),ctypes.byref(count)):raise OSError()
            node=ET.fromstring(buffer.value);ns={'e':'http://schemas.microsoft.com/win/2004/08/events/event'}
            system=node.find('e:System',ns)
            provider=system.find('e:Provider',ns).get('Name')
            event_id=int(system.find('e:EventID',ns).text);record_id=int(system.find('e:EventRecordID',ns).text)
            require(provider in ('Display','nvlddmkm') and (provider!='Display' or event_id==4101)
                and 0<=event_id<=65535 and record_id>0,'event_metadata_changed')
            rows.append({'provider':provider,'event_id':event_id,'record_id':record_id})
        result.update(state='observed' if exhausted else 'bounded_tail_truncated',driver_events=rows,
            complete_filtered_tail=exhausted)
    except (OSError,ValueError,AttributeError,TypeError,ET.ParseError):
        result['state']='unknown'
    finally:
        if api is not None:
            for event in events:api.EvtClose(event)
            if query:api.EvtClose(query)
        result['elapsed_seconds']=time.monotonic()-started
        result['observed_monotonic']=time.monotonic()
    if result['elapsed_seconds']>.5:result['state']='unknown_slow_optional_read'
    return result


def check_display_health(baseline,current):
    """New driver records stop OURS; absence is never a display-stability proof."""
    known=lambda v:type(v) is dict and v.get('state')=='observed' and v.get('complete_filtered_tail') is True and type(v.get('driver_events')) is list
    if not known(baseline) or not known(current):return {'state':'unknown','display_stability_verified':False}
    key=lambda r:(r['provider'],r['event_id'],r['record_id'])
    new=sorted({key(r) for r in current['driver_events']}-{key(r) for r in baseline['driver_events']})
    require(not new,'new_driver_event_stop_ours')
    return {'state':'no_new_filtered_driver_event_observed','display_stability_verified':False,
        'ui_responsiveness_measured':False,'driver_fault_cause_proven':False}
