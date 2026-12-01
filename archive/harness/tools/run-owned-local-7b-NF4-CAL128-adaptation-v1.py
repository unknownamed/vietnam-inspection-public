"""Root-opt-in normal CAL128 NF4 MAX adaptation; 128 new CAL forwards, no retry."""
from pathlib import Path
import argparse
import gc
import hashlib
import json
import os
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mnc_harness.local_7b_nf4_CAL128_owned_v1 import (
    QA, OUT, FREEZE, GPU, require, utc, pin, read, save, load_contract,
    available_RAM, GPU_snapshot, own_GPU_absent, affinity_four, own_process_memory,
    configure_memory_notification,job_memory_info,BoundedStderrCapture,attach_parent_stderr)


def child(freeze_sha):
    require(os.name == 'nt' and os.environ.get('CUDA_VISIBLE_DEVICES') == GPU
        and os.environ.get('CUBLAS_WORKSPACE_CONFIG') == ':4096:8'
        and os.environ.get('BNB_CUDA_VERSION') == '128', 'fixed_child_environment')
    freeze_ref, plan, registration, check = load_contract(freeze_sha)
    start = json.loads((QA/'owned-probe-start-v1.json').read_text(encoding='utf-8'))
    require(start['private_job']['pid'] == os.getpid() and start['source_freeze'] == freeze_ref,
        'exact_started_owned_child')
    from mnc_harness.process_runner import _WindowsApi
    import ctypes
    from ctypes import wintypes
    api = _WindowsApi()
    require(api.owner_sid(api.kernel.GetCurrentProcess()) == start['private_job']['owner_sid'], 'own_child_SID')
    in_job = wintypes.BOOL()
    require(bool(api.kernel.IsProcessInJob(api.kernel.GetCurrentProcess(), None, ctypes.byref(in_job)))
        and in_job.value != 0, 'actual_child_Job_membership')
    from mnc_harness.surface7b_continued400_transition_v1 import process_identity
    self_identity = process_identity(os.getpid())
    require(self_identity['process_created_filetime'] == start['private_job']['process_created_filetime'], 'own_child_start')
    require(process_identity(start['parent_identity']['pid']) == start['parent_identity'], 'exact_parent_before_stderr')
    attach_parent_stderr(start['parent_identity']['pid'],start['stderr_parent_write_handle'])
    import faulthandler
    faulthandler.enable(file=sys.stderr,all_threads=True)
    counters = {'last_phase':'pre_backend_import','forward_boundaries_completed':0,
        'forward_attempt_boundary_count':0, 'model_load_completed_boundary':False}
    def observe(phase):
        check()
        heartbeat = json.loads((OUT/'owner-observer-heartbeat-v1.json').read_text(encoding='utf-8'))
        require(heartbeat['child_pid'] == os.getpid() and heartbeat['source_freeze_SHA'] == freeze_sha
            and time.monotonic()-heartbeat['monotonic'] <= 10
            and process_identity(start['parent_identity']['pid']) == start['parent_identity'], 'live_exact_owner_observer')
        counters['last_phase'] = phase
        if phase.startswith('after_forward_'):
            counters['forward_boundaries_completed'] = int(phase.rsplit('_',1)[1])+1
        if phase.startswith('before_forward_'):
            counters['forward_attempt_boundary_count'] = int(phase.rsplit('_',1)[1])+1
        if phase == 'loaded':
            counters['model_load_completed_boundary'] = True
        save(OUT/'qualification-progress-v1.json',dict(counters,UTC=utc()),replace=True)
        with (OUT/'load-phase-events-v1.jsonl').open('a',encoding='utf-8') as handle:
            handle.write(json.dumps(dict(counters,UTC=utc()),allow_nan=False)+'\n')
            handle.flush();os.fsync(handle.fileno())
    started, CPU = time.monotonic(), time.process_time()
    result = {'state':'failed_NF4_probe_preserved_no_automatic_retry', 'source_freeze':freeze_ref,
        'normal_wall_limit':None,'training':False,'model_inference':True,'optimizer_updates':0,
        'backend_native_import_attempted':False,'actual_forward_count_if_unclosed':None}
    dlls = []; torch = None
    try:
        observe('pre_backend_import')
        base = Path(registration['base_site'])
        target = Path(plan['runtime']['target_site'])
        dlls.append(os.add_dll_directory(str(base/'torch/lib')))
        dlls.append(os.add_dll_directory(str(target/'bitsandbytes')))
        sys.path[:0] = [str(target), str(base)]
        result['backend_native_import_attempted'] = True
        import torch, transformers, bitsandbytes, safetensors, accelerate
        from PIL import Image
        # Six original checkpoint shard progress updates go through the bounded
        # redacted stderr pipe; no parameter values or credential environment.
        transformers.utils.logging.enable_progress_bar()
        require(safetensors.__version__ == '0.8.0' and accelerate.__version__ == '1.15.0'
            and Path(safetensors.__file__).resolve().is_relative_to(base)
            and Path(accelerate.__file__).resolve().is_relative_to(base), 'fixed_companion_runtime')
        from mnc_harness.local_7b_nf4_CAL128_v1 import run_calibration
        observe('native_import_complete')
        evidence = dict(start['private_job'], continuous_observer_running=True)
        result.update(run_calibration(torch, transformers, bitsandbytes, Image, plan,owner=evidence,observe=observe,output_dir=OUT))
        result['actual_forward_count_if_unclosed'] = 128
    except BaseException as error:
        result.update(error_type=type(error).__name__,error=str(error)[:700])
    finally:
        result['last_observed_progress'] = dict(counters)
        result['attempted_calls_unknown_on_failure'] = result['state'] != 'complete_NF4_normal_CAL128_adaptation_reused_DEV160_scored_not_deployment'
        # No model is retained by the returned summary. Process exit + owner Job0
        # and two GPU-PID absence audits are the final release evidence.
        gc.collect()
        if torch is not None:
            try:
                result['GPU_peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
                result['GPU_peak_reserved_bytes'] = torch.cuda.max_memory_reserved()
                torch.cuda.empty_cache()
            except BaseException as error:
                result['GPU_final_metadata_error_type'] = type(error).__name__
        try:
            check(); result['source_and_identity_post_verified'] = True
        except BaseException as error:
            result.update(source_and_identity_post_verified=False,source_error_type=type(error).__name__)
        result.update(wall_seconds=time.monotonic()-started,CPU_process_seconds=time.process_time()-CPU,ended_UTC=utc())
        save(OUT/'CAL-adaptation-result-v1.json',result)
        for handle in reversed(dlls):
            handle.close()
    return 0 if result['state'] == 'complete_NF4_normal_CAL128_adaptation_reused_DEV160_scored_not_deployment' and result['source_and_identity_post_verified'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--child',action='store_true')
    parser.add_argument('--freeze-sha256')
    args = parser.parse_args()
    if not args.execute:
        return 0
    require(os.name == 'nt' and isinstance(args.freeze_sha256,str), 'explicit_Windows_Root_optin')
    if args.child:
        return child(args.freeze_sha256)
    freeze_ref, plan, registration, check = load_contract(args.freeze_sha256)
    require(not OUT.exists() and not (QA/'probe-once-claim-v1.json').exists()
        and not (QA/'owned-probe-start-v1.json').exists(), 'unconsumed_one_probe')
    ram, gpu = available_RAM(), GPU_snapshot()
    require(ram >= 32*1024**3, 'RAM_admission32GiB')
    require(gpu['free_MiB'] >= 10240, 'GPU_admission_8allocator_half_nonallocator_1half_display_GiB')
    from mnc_harness.surface7b_continued400_transition_v1 import process_identity
    parent_identity = process_identity(os.getpid())
    require(parent_identity is not None, 'parent_identity')
    save(QA/'probe-once-claim-v1.json',{'UTC':utc(),'source_freeze':freeze_ref,
        'one_profile':'bnb_NF4_BF16_no_double_quant_no_offload','budget':{'model_load':1,'new_CAL_forwards':128,'reused_DEV_scalar_predictions':160,'new_DEV_forwards':0},
        'on_failure':'preserve_claim_and_cost_no_automatic_retry_or_backend_sweep'})
    OUT.mkdir()
    from mnc_harness.process_runner import _WindowsJob
    job = _WindowsJob(); started = time.monotonic(); capture = None
    record = {'schema_version':1,'purpose':plan['purpose'],'state':'failed_owned_NF4_probe_preserved',
        'source_freeze':freeze_ref,'parent_identity':parent_identity,'created_UTC':utc(),
        'normal_wall_limit':None,'CPU_threads_max':4,'private_job_memory_MiB':24576,
        'GPU_before':gpu,'RAM_before_bytes':ram,'minimum_GPU_free_MiB':gpu['free_MiB'],
        'minimum_RAM_available_bytes':ram,'resource_sample_count':0,'resource_samples':[],
        'new_optimizer_updates':0,'training':False,'model_inference':True,'SSH':False}
    try:
        # No credentials or arbitrary backend overrides in the child environment.
        allowed = {'SYSTEMROOT','WINDIR','PATH','PATHEXT','TEMP','TMP','USERPROFILE','LOCALAPPDATA',
            'APPDATA','PROGRAMFILES','PROGRAMFILES(X86)','PROGRAMDATA','COMSPEC','NUMBER_OF_PROCESSORS',
            'PROCESSOR_ARCHITECTURE','PROCESSOR_IDENTIFIER'}
        clean_environment = {k:v for k,v in os.environ.items() if k.upper() in allowed}
        env = dict(clean_environment, CUDA_VISIBLE_DEVICES=GPU, CUBLAS_WORKSPACE_CONFIG=':4096:8',
            BNB_CUDA_VERSION='128',PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',
            HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_DATASETS_OFFLINE='1',
            HF_HOME=str(OUT/'offline-HF'),OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4')
        command = [registration['python_executable']['path'],'-I','-B','-S',str(Path(__file__).resolve()),
            '--execute','--child','--freeze-sha256',args.freeze_sha256]
        job.start(command,env,ROOT,24576); affinity_four(job)
        record['private_job'] = dict(job.evidence)
        readback = job_memory_info(job)
        require(readback['process_commit_cap_bytes'] == readback['Job_commit_cap_bytes'] == 24*1024**3,
            'actual24GiB_Job_process_cap_readback')
        record['initial_Job_memory_limits'] = readback
        record['soft_memory_notification'] = configure_memory_notification(job)
        capture = BoundedStderrCapture(OUT/'stderr-redacted-v1.log')
        record['stderr_parent_write_handle'] = capture.write_handle
        save(QA/'owned-probe-start-v1.json',record)
        def sample():
            check()
            ram_now, gpu_now = available_RAM(), GPU_snapshot()
            require(ram_now >= 8*1024**3, 'host_RAM_floor8GiB')
            require(gpu_now['free_MiB'] >= 1536, 'local_display_reserve1536MiB')
            require(capture.thread.is_alive() and 'reader_error_type' not in capture.stats,'bounded_stderr_reader_live')
            row = {'UTC':utc(),'elapsed_seconds':time.monotonic()-started,
                'RAM_available_bytes':ram_now,'GPU':gpu_now,'own_process_memory':own_process_memory(job),
                'Job_memory_limits_and_notification':job_memory_info(job),
                'owned_GPU_context_present':not own_GPU_absent(job.evidence['pid'])}
            record['resource_sample_count'] += 1
            record['minimum_GPU_free_MiB'] = min(record['minimum_GPU_free_MiB'],gpu_now['free_MiB'])
            record['minimum_RAM_available_bytes'] = min(record['minimum_RAM_available_bytes'],ram_now)
            if len(record['resource_samples']) < 2048:
                record['resource_samples'].append(row)
            save(OUT/'owner-observer-heartbeat-v1.json',{'UTC':utc(),'monotonic':time.monotonic(),
                'child_pid':job.evidence['pid'],'source_freeze_SHA':args.freeze_sha256,
                'sample_count':record['resource_sample_count']},replace=True)
        sample(); job.resume(); last = time.monotonic()
        while job.poll() is None:
            require(not (QA/'STOP').exists(), 'STOP_owned_job')
            require(available_RAM() >= 8*1024**3, 'host_RAM_floor8GiB')
            if time.monotonic()-last >= .5:
                sample(); last = time.monotonic()
            time.sleep(.1)
        record['exit_code'] = job.poll()
        record['own_process_final_memory'] = own_process_memory(job)
    except BaseException as error:
        record.update(error_type=type(error).__name__,error=str(error)[:700])
    finally:
        try:
            if job.job is not None:
                record['final_Job_memory_limits_and_notification'] = job_memory_info(job)
        except BaseException as error:
            record['final_Job_memory_diagnostic_error_type'] = type(error).__name__
        try:
            record['cleanup'] = job.cleanup()
            record['cleanup_verified'] = record['cleanup'] == {'cleanup_verified':True,'remaining_processes':0}
        except BaseException as error:
            record.update(cleanup_verified=False,cleanup_error_type=type(error).__name__)
        if capture is not None:
            record['stderr_capture'] = capture.finish()
            if capture.path.exists():
                record['bounded_redacted_stderr'] = pin(capture.path)
        own = record.get('private_job',{}); pid = own.get('pid')
        record['owned_GPU_cleanup_audits'] = []
        for _ in range(2):
            try:
                current = None if pid is None else process_identity(pid)
                absent = pid is not None and (current is None or current['process_created_filetime'] != own['process_created_filetime'])
                record['owned_GPU_cleanup_audits'].append({'UTC':utc(),'owned_PID':pid,
                    'original_PID_absent':absent,'owned_GPU_PID_absent':pid is not None and own_GPU_absent(pid),'GPU':GPU_snapshot()})
            except BaseException as error:
                record['owned_GPU_cleanup_audits'].append({'error_type':type(error).__name__})
            time.sleep(.1)
        record['owned_GPU_cleanup_verified'] = all(x.get('owned_GPU_PID_absent') is True
            and x.get('original_PID_absent') is True for x in record['owned_GPU_cleanup_audits'])
        try:
            check(); record['source_post_verified'] = True
        except BaseException as error:
            record.update(source_post_verified=False,source_error_type=type(error).__name__)
        result = OUT/'CAL-adaptation-result-v1.json'
        if result.exists():
            record['closed_result'] = pin(result)
            data = read(record['closed_result'])
            if (record.get('exit_code') == 0 and record['cleanup_verified'] and record['owned_GPU_cleanup_verified']
                    and record['source_post_verified'] and data['state'] == 'complete_NF4_normal_CAL128_adaptation_reused_DEV160_scored_not_deployment'):
                record['state'] = 'complete_owned_NF4_CAL128_adaptation_not_deployment'
            record['post_CAL_TP80_FP0_no_regression_gate'] = data.get('post_CAL_TP80_FP0_no_regression_gate')
        record.update(ended_UTC=utc(),elapsed_seconds=time.monotonic()-started)
        save(QA/'owned-probe-completion-v1.json',record)
    print(json.dumps({'state':record['state'],'completion':pin(QA/'owned-probe-completion-v1.json'),
        'cleanup_verified':record['cleanup_verified'],'owned_GPU_cleanup_verified':record['owned_GPU_cleanup_verified']}))
    return 0 if record['state'] == 'complete_owned_NF4_CAL128_adaptation_not_deployment' else 1


if __name__ == '__main__':
    raise SystemExit(main())
