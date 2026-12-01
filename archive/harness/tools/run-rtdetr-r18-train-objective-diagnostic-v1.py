"""Inert unless requested: one owned local TRAIN-only objective diagnosis."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from uuid import uuid4

PROJECT = Path(__file__).resolve().parents[1]
STAGE = PROJECT/'runtime/rtdetr-r18-train-objective-diagnostic-v1'
QA = PROJECT/'qa-output/rtdetr-r18-train-objective-diagnostic-v1'
FREEZE = QA/'source-freeze.json'
WORKER = PROJECT/'tools/rtdetr-r18-train-objective-diagnostic-worker-v1.py'
GUARD = PROJECT/'tools/run-rtdetr-r18-focus-phase5-v1.py'
BASIS = PROJECT/'tools/rtdetr-r18-focus-phase5-worker-v1.py'
PROPOSAL_SHA = 'ddfcb419a938912b04dacecbceb4d4ef3da276ffb536207a6c2a77bedddfbd2d'
CP_SHA = {1000: '35bdcda122e0d332d4cf641239d3c3c43e13c48fc01a413734238f3fdc444f42',
          3000: 'c558764f037dd0369370ef9813022d05949338a0a27b5f93a725afb253d8ae8d'}
HEADER = ('state', 'completed_updates', 'next_cursor', 'phase_cursor', 'run_id', 'worker_sha256',
          'plan_sha256', 'training_trajectory_id', 'inherited_GPU_updates', 'inherited_CPU_updates')


def require(ok, code):
    if not ok: raise ValueError('R18_objective_parent_' + code)


def read(path, pin=None, limit=2*1024**2):
    p = Path(path); before = p.stat()
    require(p.is_file() and not p.is_symlink() and 0 < before.st_size <= limit, 'bounded_metadata_required')
    raw = p.read_bytes(); after = p.stat()
    require((before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
            and (pin is None or hashlib.sha256(raw).hexdigest() == pin), 'metadata_changed')
    return raw


def prepare():
    frozen = json.loads(read(FREEZE)); require(frozen['schema_version'] == 1, 'Root_freeze_required')
    for key, path in (('parent', Path(__file__).resolve()), ('worker', WORKER), ('guard_parent', GUARD), ('basis', BASIS)):
        require(Path(frozen[key]['path']).resolve() == path, 'reviewed_source_path_required')
        read(path, frozen[key]['sha256'])
    require(frozen['proposal']['sha256'] == PROPOSAL_SHA, 'predeclared_proposal_required')
    proposal = json.loads(read(frozen['proposal']['path'], PROPOSAL_SHA))
    require(proposal['new_diagnostic']['forward_budget']['maximum_total_forwards'] == 128
            and proposal['new_diagnostic']['forward_budget']['maximum_optimizer_updates'] == 0, 'fixed_compute_required')
    definition = importlib.util.spec_from_file_location('r18_objective_owned_guard', GUARD)
    guard = importlib.util.module_from_spec(definition); definition.loader.exec_module(guard)
    execution = frozen['execution']
    require(Path(execution['python_executable']).is_file()
            and Path(execution['python_site_packages']).resolve() == Path(execution['original_project_root']).resolve()/'.venv-rtdetr-r18/Lib/site-packages', 'fixed_existing_runtime_required')
    train = execution['train_manifest']; read(train['path'], train['sha256'])
    require(train['sha256'] == '8e358b6912ce4d195839f2e8c62f177e1318a80d5eba662c8e69d39603c3c4de', 'existing_TRAIN_only_required')
    pins = {str(Path(p).resolve()): v for p, v in frozen['source_pins'].items()}; guard.sources(pins)
    checkpoints = []
    for spec in frozen['checkpoints']:
        metadata = spec['metadata']; side = json.loads(read(metadata['path'], metadata['sha256']))
        updates = side['completed_updates']; cp = Path(spec['path']).resolve(strict=True)
        require(updates in CP_SHA and spec['sha256'] == CP_SHA[updates]
                and cp.is_relative_to(PROJECT/'runtime') and cp.is_file() and not cp.is_symlink()
                and cp.stat().st_size == spec['bytes'] == side['bytes'] and side['sha256'] == spec['sha256']
                and side['next_cursor'] == updates and side['training_trajectory_id'] == '00000000-0000-4000-8000-413a95ef7bb8'
                and side['state'] == ('intermediate' if updates == 1000 else 'complete')
                and side['phase_cursor'] == (400 if updates == 1000 else 700), 'qualified_model_pair_required')
        checkpoints.append({**{k: spec[k] for k in ('path', 'sha256', 'bytes')}, 'completed_updates': updates,
                            'expected_header': {k: side[k] for k in HEADER}})
    require([c['completed_updates'] for c in checkpoints] == [1000, 3000], 'exact_ordered_snapshot_pair_required')
    return frozen, execution, pins, guard, checkpoints


def execute():
    require(os.name == 'nt', 'Windows_required')
    frozen, execution, pins, guard, checkpoints = prepare()
    import msvcrt
    sys.path.insert(0, str(PROJECT))
    from mnc_harness.process_runner import _WindowsJob, CpuWorkerExecutor
    from mnc_harness.local_gpu_job import observe_job_members, remember_members, absence_for_all_observed
    STAGE.mkdir(parents=True, exist_ok=True); QA.mkdir(parents=True, exist_ok=True)
    with (STAGE/'run.lock').open('a+b') as lock:
        if lock.tell() == 0: lock.write(b'0'); lock.flush()
        lock.seek(0); msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if (STAGE/'run.json').exists():
            return {'state': 'existing_attempt_preserved_no_duplicate', 'new_execution': False}
        run = str(uuid4()); cwd = STAGE/run; cwd.mkdir(); began = time.monotonic(); deadline = began+180
        child = None; resumed = False; history = {}
        report = {'schema_version': 1, 'run_id': run, 'cwd': str(cwd), 'state': 'reserved',
                  'source_freeze': guard.reference(FREEZE), 'parent': frozen['parent'], 'worker': frozen['worker'],
                  'proposal': frozen['proposal'], 'checkpoints': checkpoints, 'wall_seconds': 180,
                  'memory_limit_mb': 16384, 'CPU_threads': 4, 'maximum_forwards': 128,
                  'maximum_autograd_passes': 32, 'optimizer_updates': 0, 'new_mining_forwards': 0,
                  'execution_attempted': False, 'cleanup_verified': False, 'gpu_cleanup_verified': False,
                  'performance_qualified': False, 'factory_qualified': False}
        save = lambda: (guard.write(QA/(run+'.json'), report), guard.write(STAGE/'run.json', report))
        save()
        try:
            report['host_before'] = guard.host(); require(min(report['host_before'].values()) >= 4*1024**3, 'host_reserve_low')
            report['GPU_before'] = guard.snapshot(); require(report['GPU_before']['free_MiB'] >= 4096, 'GPU_admission_low')
            env = CpuWorkerExecutor(cwd/'unused', max_cpu_threads=4)._environment(cwd)
            env.update(CUDA_VISIBLE_DEVICES='0', CUBLAS_WORKSPACE_CONFIG=':4096:8',
                       CUDA_CACHE_PATH=str(cwd/'cache/cuda'), TORCH_EXTENSIONS_DIR=str(cwd/'cache/extensions'),
                       TORCHINDUCTOR_CACHE_DIR=str(cwd/'cache/inductor'), TRITON_CACHE_DIR=str(cwd/'cache/triton'))
            child = _WindowsJob()
            child.start([execution['python_executable'], '-I', '-B', '-S', str(WORKER), '--manifest', str(cwd/'request.json')], env, cwd, 16384)
            report.update(child.evidence); report['controls'] = guard.controls(child)
            remember_members(history, observe_job_members(child)); require(bool(history), 'owned_leader_required')
            request = {'schema_version': 1, 'run_id': run, 'worker_sha256': frozen['worker']['sha256'],
                       'basis': frozen['basis'], 'proposal': frozen['proposal'], 'train_manifest': execution['train_manifest'],
                       'checkpoints': checkpoints, 'output_dir': str(cwd), 'owner': child.evidence, 'source_pins': pins,
                       'original_project_root': execution['original_project_root'], 'site_packages': execution['python_site_packages'], 'wall_seconds': 180}
            guard.write(cwd/'request.json', request); report.update(request=guard.reference(cwd/'request.json'), request_owner=child.evidence, execution_attempted=True)
            child.resume(); resumed = True; report['state'] = 'running'; save()
            last = time.monotonic(); maximum_gap = 0.; stop_until = None
            while True:
                code = child.poll()
                if code is not None: break
                now = time.monotonic(); maximum_gap = max(maximum_gap, now-last); last = now
                remember_members(history, observe_job_members(child)); host, gpu = guard.host(), guard.snapshot()
                report.update(last_host=host, last_GPU=gpu)
                reason = ('host_reserve_low' if min(host.values()) < 4*1024**3 else 'GPU_reserve_low' if gpu['free_MiB'] < 1024
                          else 'resource_observation_gap' if maximum_gap > 15 else 'wall_budget' if now >= deadline-10 else None)
                if reason and stop_until is None:
                    guard.write(cwd/'STOP', {'reason': reason}); stop_until = deadline
                    report.update(stop_reason=reason, state='controlled_stop_requested'); save()
                if stop_until is not None and time.monotonic() >= stop_until: raise TimeoutError('controlled_stop_grace_ended')
                time.sleep(2)
            report.update(exit_code=code, maximum_resource_gap_seconds=maximum_gap,
                          state='worker_ended_pending_diagnostic_qualification' if code == 0 else 'worker_failed_retained')
        except BaseException as error:
            report.update(state='failed_retained', error_type=type(error).__name__)
        finally:
            try:
                if child is not None:
                    try: remember_members(history, observe_job_members(child))
                    except BaseException as observed: report['final_member_observation_error_type'] = type(observed).__name__
                    report.update(child.cleanup())
                else: report.update(cleanup_verified=True, remaining_processes=0)
            except BaseException as cleanup: report.update(cleanup_verified=False, cleanup_error_type=type(cleanup).__name__)
            report['observed_owned_members'] = [m.value() for _, m in sorted(history.items())]
            try:
                final = guard.snapshot(); report.update(GPU_after=final,
                    gpu_cleanup_verified=absence_for_all_observed(final['process_ids'], history) if history else not resumed)
            except BaseException as gpu: report['GPU_cleanup_error_type'] = type(gpu).__name__
            try:
                read(FREEZE, report['source_freeze']['sha256']); guard.sources(pins)
                for key in ('parent', 'worker', 'basis', 'guard_parent', 'proposal'):
                    read(frozen[key]['path'], frozen[key]['sha256'])
                report['source_pins_after_unchanged'] = True
            except BaseException as changed: report.update(source_pins_after_unchanged=False, source_error_type=type(changed).__name__)
            for name in ('result.json', 'progress.json'):
                if (cwd/name).exists(): report[name] = guard.reference(cwd/name, 8*1024**2)
            report['elapsed_wall_seconds'] = time.monotonic()-began; save()
        try:
            require(report.get('exit_code') == 0 and report.get('cleanup_verified') is True
                    and report.get('remaining_processes') == 0 and report.get('gpu_cleanup_verified') is True
                    and report.get('source_pins_after_unchanged') is True, 'clean_owned_exit_required')
            result = json.loads(read(report['result.json']['path'], report['result.json']['sha256'], 8*1024**2))
            require(result['complete'] is True and result['state'] == 'complete_TRAIN_diagnostic'
                    and result['run_id'] == run and result['worker_sha256'] == frozen['worker']['sha256']
                    and result['owner'] == {k: report['request_owner'][k] for k in ('pid', 'owner_sid', 'process_created_filetime')}
                    and result['source_pre_post_verified'] is True and result['completed_forwards'] == 128
                    and result['autograd_passes'] == 32 and result['optimizer_updates'] == result['new_mining_forwards'] == 0
                    and [s['completed_updates'] for s in result['snapshots']] == [1000, 3000]
                    and all(len(s['probes']) == 32 and s['all_model_buffers_unchanged'] for s in result['snapshots']), 'complete_bound_diagnostic_required')
            report.update(state='complete_TRAIN_objective_diagnostic', diagnostic_qualified=True)
        except BaseException as qualification:
            report['diagnostic_qualification_error_type'] = type(qualification).__name__
        save()
        return {k: report.get(k) for k in ('state', 'run_id', 'exit_code', 'cleanup_verified', 'gpu_cleanup_verified', 'diagnostic_qualified', 'elapsed_wall_seconds')}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--execute', action='store_true')
    args = parser.parse_args(argv); result = execute() if args.execute else {'state': 'inert', 'new_execution': False}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['state'] in ('inert', 'existing_attempt_preserved_no_duplicate', 'complete_TRAIN_objective_diagnostic') else 2


if __name__ == '__main__':
    raise SystemExit(main())
