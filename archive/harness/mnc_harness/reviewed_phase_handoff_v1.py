"""Finite handoff between already reviewed runners; no recipe/code approval.

This is an application binding, not a new learning runtime. Each action must
call an existing owned runner (including its resource admission and cleanup).
Independent branches may proceed while another branch awaits its inputs.
There is no retry, source editing, shell command registration or model loading.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from typing import Callable
import hashlib
import json
import os
import time


def pin(path):
    original = Path(path)
    p = original.resolve(strict=True)
    if original.is_symlink() or not p.is_file():
        raise ValueError('handoff_regular_file_required')
    before = p.stat()
    if not 0 < before.st_size <= 16 * 1024**2:
        raise ValueError('handoff_bounded_receipt_required')
    raw = p.read_bytes()
    after = p.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('handoff_unstable_receipt')
    return {'path': str(p), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def check_receipt(ref, expected):
    if pin(ref['path']) != ref:
        raise ValueError('handoff_receipt_changed')
    value = json.loads(Path(ref['path']).read_bytes())
    if not all(value.get(k) == v for k, v in expected.items()):
        raise ValueError('handoff_receipt_not_qualified')
    return value


@dataclass(frozen=True)
class Phase:
    id: str
    after: tuple[str, ...]
    resources: frozenset[str]
    # A readiness callback does not load models or dispatch a process.
    readiness: Callable[[], tuple[bool, str]]
    # The runner observes stop and owns all resource-specific cleanup.
    execute: Callable[[Event], dict]
    expected_receipt: dict


def run_phases(phases, directory, *, stop=None, poll_seconds=.25):
    """Run a fixed, reviewed <=8-phase binding without another chat turn.

    Output claims are permanent. After a crash, do not relaunch an uncertain
    phase: examine its actual owned runner and preserve its claim first.
    Completion requires a pinned receipt, not only exit zero or an index.
    """
    phases = tuple(phases)
    ids = [p.id for p in phases]
    if not 1 <= len(phases) <= 8 or len(set(ids)) != len(ids):
        raise ValueError('handoff_fixed_unique_phases_required')
    seen = set()
    for phase in phases:
        if not phase.id.replace('_', '').replace('-', '').isalnum():
            raise ValueError('handoff_phase_id')
        if not set(phase.after) <= seen:
            raise ValueError('handoff_topological_dependencies_required')
        if not phase.resources or phase.expected_receipt.get('cleanup_verified') is not True:
            raise ValueError('handoff_resources_and_receipt_contract_required')
        seen.add(phase.id)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    # O_EXCL prevents two owners. Never delete this evidence to retry a run.
    with (directory / 'owner.json').open('x', encoding='utf8') as handle:
        json.dump({'pid': os.getpid(), 'UTC': datetime.now(timezone.utc).isoformat(),
                   'phase_ids': ids, 'automatic_retry': False}, handle)
    stop = stop if stop is not None else Event()
    completed, failed, running, waiting = {}, {}, {}, {}
    events = directory / 'events.jsonl'

    def event(phase, state, **fields):
        row = {'UTC': datetime.now(timezone.utc).isoformat(),
               'phase': phase, 'state': state, **fields}
        with events.open('a', encoding='utf8') as handle:
            handle.write(json.dumps(row, allow_nan=False) + '\n')
            handle.flush()
            os.fsync(handle.fileno())

    def write(name, value):
        with (directory / name).open('x', encoding='utf8') as handle:
            json.dump(value, handle, allow_nan=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())

    pool = ThreadPoolExecutor(max_workers=min(4, len(phases)))
    try:
        while len(completed) + len(failed) < len(phases):
            if (directory / 'STOP').exists():
                stop.set()
            for name, (phase, future) in list(running.items()):
                if not future.done():
                    continue
                del running[name]
                try:
                    ref = future.result()
                    check_receipt(ref, phase.expected_receipt)
                    completed[name] = ref
                    write(name + '-completion.json', {'receipt': ref})
                    event(name, 'completed', receipt=ref)
                except BaseException as error:
                    failed[name] = type(error).__name__
                    event(name, 'failed_no_retry', error_type=type(error).__name__)
                    # An exception is not proof of cleanup. Stop only this
                    # binding's owned runners; never release resources blindly.
                    # A scientifically rejected trial is a clean completed
                    # receipt, not an exception or a request to retry.
                    stop.set()
            occupied = set().union(*(p.resources for p, _ in running.values())) if running else set()
            for phase in phases:
                if phase.id in completed or phase.id in failed or phase.id in running:
                    continue
                if stop.is_set() or any(name in failed for name in phase.after):
                    failed[phase.id] = 'dependency_failed' if any(name in failed for name in phase.after) else 'stopped'
                    event(phase.id, failed[phase.id])
                    continue
                if not set(phase.after) <= completed.keys():
                    continue
                if phase.resources & occupied:
                    continue
                # Check prior authoritative receipts again before dispatch.
                try:
                    for name in phase.after:
                        upstream = next(p for p in phases if p.id == name)
                        check_receipt(completed[name], upstream.expected_receipt)
                    ready, reason = phase.readiness()
                    if type(ready) is not bool or not isinstance(reason, str):
                        raise ValueError('handoff_readiness_contract')
                    if not ready:
                        if waiting.get(phase.id) != reason:
                            event(phase.id, 'waiting', reason=reason)
                            waiting[phase.id] = reason
                        continue
                    write(phase.id + '-claim.json', {'id': phase.id, 'owner_pid': os.getpid(),
                          'dependencies': {name: completed[name] for name in phase.after}})
                    event(phase.id, 'started')
                    running[phase.id] = (phase, pool.submit(phase.execute, stop))
                    occupied.update(phase.resources)
                except Exception as error:
                    failed[phase.id] = type(error).__name__
                    event(phase.id, 'dispatch_failed_no_retry', error_type=type(error).__name__)
            if len(completed) + len(failed) < len(phases):
                time.sleep(poll_seconds)
    except BaseException:
        stop.set()
        raise
    finally:
        # Callbacks must propagate stop to their existing owned runner and
        # return only after resource-specific cleanup. We never kill a PID.
        pool.shutdown(wait=True)
    result = {'state': 'complete' if not failed else 'failed_or_stopped_preserved',
              'completed': completed, 'failed': failed, 'automatic_retry': False,
              'new_scientific_recipe_approval': False,
              'full_independent_development_cycle_claimed': False}
    write('completion.json', result)
    return result
