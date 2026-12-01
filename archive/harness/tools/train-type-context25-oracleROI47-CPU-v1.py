"""Root-opt-in CPU2 Job: one fresh 200-update two-type GT-ROI oracle probe.

Import and --help are inert. Actual work requires a closed47-feature report,
Root's exact SHA binding, and --execute. No CUDA/network/deserialization input.
"""
from pathlib import Path
import argparse
import collections
import ctypes
import datetime
import hashlib
import json
import math
import os
import stat
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / 'qa-output/type-context47-CPU-v1'
ORIGIN = ROOT / 'qa-output/type-context25-2026-10-18'
PLAN = ORIGIN / 'pre-result-fixed-context25-contract-v1.json'
PLAN_SHA = '929addaf382c8788160b7038a7d6d55c387960f5a9b862b334a886f51f0352d0'
INPUT = ORIGIN / 'label-free-ROI47-inputs-v1.json'
INPUT_SHA = '0c7e4bc6002426a54429eecef01587143c3fac2c0b1fb28b3b29362e06725fda'
LABELS = ORIGIN / 'local-only-original-type-labels-and-context-geometry-v1.json'
LABELS_SHA = 'c9bf0226557f201d53a84b4c40df78946e6d3efface7873553eb3078c009fc84'
CHANGE = ORIGIN / 'canonical512-RGB-change-and-reuse-receipt-v1.json'
CHANGE_SHA = 'a813dbdd9dd2780bb46dc1ea986b9a7b81cd3cc830761f965db0b4474a552293'
BASELINE = ROOT / 'qa-output/type-oracleROI47-CPU-v5/actual-CPU200-v1/head200/result-v1.json'
BASELINE_SHA = '504c4246bb8fc4ab9e0decc5202b398b37a41c88d7063a8942df6f65611735ec'
SITE = ROOT / 'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages'
TYPE_CODES = ['thread_defect_extending_onto_surface', 'thread_defect_only']

def require(ok, code):
    if ok is not True:
        raise ValueError('T47_CPU_' + code)

def identity(s):
    return (s.st_dev, s.st_ino, stat.S_IFMT(s.st_mode), s.st_nlink, s.st_size, s.st_mtime_ns, getattr(s, 'st_file_attributes', 0))

def read(path, expected=None, expected_bytes=None, limit=16 * 1024**2):
    p = Path(path).resolve()
    before = p.lstat()
    require(stat.S_ISREG(before.st_mode) and not p.is_symlink() and before.st_nlink == 1
            and not getattr(before, 'st_file_attributes', 0) & 0x400
            and 0 < before.st_size <= limit, 'bounded_regular_input')
    with p.open('rb') as f:
        require(identity(before) == identity(os.fstat(f.fileno())), 'open_FD_identity')
        raw = f.read(limit + 1)
        require(identity(before) == identity(os.fstat(f.fileno())) == identity(p.lstat()), 'stable_input_FD')
    digest = hashlib.sha256(raw).hexdigest()
    require(len(raw) == before.st_size and (expected_bytes is None or len(raw) == expected_bytes)
            and (expected is None or digest == expected), 'exact_size_SHA')
    return raw, {'path': str(p), 'bytes': len(raw), 'sha256': digest}

def load_json(path, digest=None):
    raw, pin = read(path, digest)
    return json.loads(raw), pin

def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with Path(path).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return read(path)[1]

def check_pin(ref):
    return read(ref['path'], ref['sha256'], ref['bytes'])[1]

def metrics(truth, prediction):
    require(len(truth) == len(prediction) and len(truth) > 0
            and all(type(v) is int and v in (0, 1) for v in truth + prediction), 'finite_class01_metrics')
    confusion = [[0, 0], [0, 0]]
    for y, p in zip(truth, prediction):
        confusion[y][p] += 1
    classes = []
    for c, code in enumerate(TYPE_CODES):
        tp, fn, fp = confusion[c][c], confusion[c][1-c], confusion[1-c][c]
        denom = 2 * tp + fp + fn
        classes.append({'source_type_id': c, 'common_type_code': code, 'GT_ROIs': tp + fn,
            'predicted_ROIs': tp + fp, 'TP': tp, 'FN': fn, 'FP': fp,
            'precision': tp / (tp + fp) if tp + fp else None,
            'recall': tp / (tp + fn) if tp + fn else None,
            'F1': 2 * tp / denom if denom else None})
    f1 = [r['F1'] for r in classes]
    return {'confusion_matrix_rows_GT_columns_prediction': confusion, 'per_type': classes,
            'macro_F1': sum(f1) / 2 if all(v is not None for v in f1) else None,
            'ROI_accuracy': sum(confusion[c][c] for c in (0, 1)) / len(truth)}

def verify_binding(path, digest):
    binding, bp = load_json(path, digest)
    require(binding['review_state'] == 'Root_reviewed_frozen'
            and binding['purpose'] == 'thread_context25_oracleROI47_CPU200_binding_v1', 'Root_reviewed_binding')
    pins = {str(Path(r['path']).resolve()): r for r in binding['source_pins']}
    require(len(pins) == len(binding['source_pins']), 'unique_frozen_sources')
    for r in pins.values():
        check_pin(r)
    required = [Path(__file__).resolve(), ROOT / 'mnc_harness/process_runner.py',
                ROOT / 'mnc_harness/__init__.py', PLAN, INPUT, LABELS, CHANGE, BASELINE]
    required += [SITE / p for p in ('torch/__init__.py', 'torch/version.py', 'numpy/__init__.py')]
    for p in required:
        require(str(p.resolve()) in pins, 'required_source_runtime_pin')
    for p, digest in ((PLAN, PLAN_SHA), (INPUT, INPUT_SHA), (LABELS, LABELS_SHA), (CHANGE, CHANGE_SHA), (BASELINE, BASELINE_SHA)):
        require(pins[str(p.resolve())]['sha256'] == digest, 'fixed_original_contract_pin')
    change, _ = load_json(CHANGE, CHANGE_SHA)
    require(change['changed_count']==47 and change['identical_count']==0 and change['all47_actual_originalGT_mapping_preserved'] is True, 'exact47_changed_context_inputs')
    prior, _ = load_json(BASELINE, BASELINE_SHA)
    require(prior['oracle_conditional_type_metrics']['confusion_matrix_rows_GT_columns_prediction']==[[10,0],[2,15]] and prior['oracle_conditional_type_macro_F1']==0.9232954545454546, 'preserved_zero_context_control')
    plan, _ = load_json(PLAN, PLAN_SHA)
    require(plan['head_training_contract']['seed'] == 314159
            and plan['head_training_contract']['CPU_threads'] == 1
            and plan['head_training_contract']['optimizer_updates_exact'] == 200, 'exact_plan')
    ref = binding['received_feature_manifest']
    require(str(Path(ref['path']).resolve()) in pins and pins[str(Path(ref['path']).resolve())] == ref,
            'received_manifest_frozen')
    manifest, mp = load_json(ref['path'], ref['sha256'])
    require(mp['bytes'] == ref['bytes'] and manifest['schema_version'] == 1
            and manifest['purpose'] == 'thread_oracleROI47_context25_native512_meanfeature_v4'
            and manifest['evaluation_scope'] == 'GT_ROI_oracle_conditional_only'
            and manifest['rows'] == 47 and manifest['columns'] == 4096
            and manifest['dtype'] == 'float32' and manifest['byte_order'] == 'little'
            and manifest['cohort_sha256'] == INPUT_SHA
            and manifest['input_manifest_sha256'] == binding['feature_input_manifest_sha256']
            and manifest['feature_recipe'] == 'FP32_L2_each_final1024_patch_then_mean_then_L2_4096'
            and manifest['new_optimizer_updates'] == 0 and manifest['type_labels_loaded_by_worker'] is False,
            'exact47_feature_contract')
    report_ref = binding['closed_feature_report']
    require(manifest['extraction_report'] == report_ref
            and manifest['extraction_report_sha256'] == report_ref['sha256']
            and str(Path(report_ref['path']).resolve()) in pins, 'report_binding')
    report, rp = load_json(report_ref['path'], report_ref['sha256'])
    require(rp['bytes'] == report_ref['bytes'] and report['job_id'] == binding['feature_job_id']
            and report['state'] == 'complete_oracle_feature_export_untrained_unscored'
            and report['new_optimizer_updates'] == 0 and report['new_model_forwards'] == 47
            and report['exit_code'] == 0 and all(report[k] is True for k in
                ('cleanup_verified', 'source_post_verified', 'ssh_connection_closed')), 'closed47_export')
    require(len(report['audits']) == 2 and all(a['unit_inactive'] is True
        and a['guardian_identity_absent'] is True and a['proc_scan_complete'] is True
        and a['source_pins_unchanged'] is True and a['cgroup_members'] == a['owned_cwd_processes'] == []
        and a['receipt']['state'] == 'worker_succeeded' and a['receipt']['worker_exit_code'] == 0
        and a['receipt']['remaining_worker_processes'] == a['receipt']['remaining_owned_gpu_processes'] == 0
        for a in report['audits']), 'two_owned_exit_audits')
    gpu_freeze = binding['GPU_source_freeze']
    check_pin(gpu_freeze)
    require(str(Path(gpu_freeze['path']).resolve()) in pins
            and report['freeze']['sha256'] == gpu_freeze['sha256'], 'exact_GPU_sourcefreeze')
    return binding, bp, manifest, pins

def feature_rows(manifest):
    inputs, _ = load_json(INPUT, INPUT_SHA)
    labels, _ = load_json(LABELS, LABELS_SHA)
    lab = {r['sample_id']: r for r in labels}
    samples = manifest['samples']
    require(len(samples) == len(inputs['rows']) == len(lab) == 47, 'ROI47_join')
    joined = []
    aggregated, _ = read(manifest['feature']['path'], manifest['feature']['sha256'], 770048)
    for i, (r, original) in enumerate(zip(samples, inputs['rows'])):
        require(r['row_ordinal'] == r['row_start'] == i and r['sample_id'] == original['sample_id']
                and r['role'] == original['role'] and r['image_sha256'] == original['image_sha256']
                and r['decoded_pixel_sha256'] == original['decoded_RGB_sha256'], 'exact_input_order_identity')
        require(lab[r['sample_id']]['role'] == r['role'], 'local_GT_role')
        raw, _ = read(r['feature']['path'], r['feature']['sha256'], 16384)
        require(raw == aggregated[i * 16384:(i + 1) * 16384], 'pooled_rows_match_aggregate')
        values = struct.unpack('<4096f', raw)
        require(all(math.isfinite(v) for v in values)
                and abs(math.sqrt(sum(v*v for v in values)) - 1) < 1e-4, 'finite_pooled_L2_feature')
        joined.append((r, lab[r['sample_id']], values))
    for role, expected in (('TRAIN', {0: 10, 1: 10}), ('DEV', {0: 10, 1: 17})):
        require(dict(collections.Counter(g['source_type_id'] for r, g, _ in joined if r['role'] == role)) == expected,
                'fixed_GT_class_denominators')
    return joined

def child(a):
    output = Path(a.output).resolve()
    require(output.parent.parent == QA and output.name == 'head200' and not output.exists(), 'fresh_private_child_output')
    output.mkdir()
    result = {'schema_version': 1, 'state': 'failed_preserved_not_performance_zero',
        'new_backbone_forwards': 0, 'new_optimizer_updates': 0, 'oracle_conditional_type_macro_F1': None,
        'end_to_end_supported_type_macro_F1': None, 'typed_location_F1': None}
    started = time.monotonic()
    CPU_started = time.process_time()
    torch = None
    dll = None
    try:
        require(os.name == 'nt' and os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'Windows_CPU_hidden')
        binding, bp, manifest, pins = verify_binding(a.binding, a.binding_sha256)
        rows = feature_rows(manifest)
        def boundary():
            require(not (QA/'STOP').exists() and not (output.parent/'STOP').exists(), 'STOP')
            require(torch is None or torch.cuda.is_initialized() is False, 'CPU_no_CUDA_context')
        boundary()
        sys.path.insert(0, str(SITE))
        dll = os.add_dll_directory(str(SITE/'torch/lib'))
        import torch as t
        torch = t
        require(Path(torch.__file__).resolve() == SITE/'torch/__init__.py', 'fixed_torch_origin')
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.manual_seed(314159)
        train = [(r, g, v) for r, g, v in rows if r['role'] == 'TRAIN']
        dev = [(r, g, v) for r, g, v in rows if r['role'] == 'DEV']
        x = torch.tensor([v for _, _, v in train], dtype=torch.float32, device='cpu')
        y = torch.tensor([g['source_type_id'] for _, g, _ in train], dtype=torch.long, device='cpu')
        head = torch.nn.Linear(4096, 2, bias=True, device='cpu', dtype=torch.float32)
        # Bind the declared normal initializer directly to the declared seed,
        # independent of Linear's discarded default initializer.
        torch.manual_seed(314159)
        with torch.no_grad():
            head.weight.normal_(0, .001)
            head.bias.zero_()
        def state_hash():
            h = hashlib.sha256()
            for name, p in head.named_parameters():
                h.update(name.encode() + b'\0' + p.detach().contiguous().numpy().astype('<f4', copy=False).tobytes())
            return h.hexdigest()
        before = state_hash()
        optimizer = torch.optim.AdamW(head.parameters(), lr=.001, betas=(.9, .999), eps=1e-8, weight_decay=.0001)
        with (output/'TRAIN-only-actual-update-ledger-v1.jsonl').open('x', encoding='utf-8') as ledger:
            for step in range(1, 201):
                boundary()
                head.train()
                optimizer.zero_grad(set_to_none=True)
                loss = torch.nn.functional.cross_entropy(head(x), y, reduction='mean')
                require(bool(torch.isfinite(loss).item()), 'finite_TRAIN_loss')
                loss.backward()
                require(all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in head.parameters()), 'finite_TRAIN_gradients')
                optimizer.step()
                result['new_optimizer_updates'] = step
                ledger.write(json.dumps({'step': step, 'TRAIN_ROIs': 20, 'TRAIN_type0_exposures': 10,
                    'TRAIN_type1_exposures': 10, 'TRAIN_cross_entropy': float(loss.detach()),
                    'DEV_optimizer_exposures': 0}, allow_nan=False) + '\n')
                ledger.flush()
                if step in (50, 100, 200):
                    # All outputs are newly generated; no torch.load/pickle/joblib input.
                    checkpoint = {'head': head.state_dict(), 'optimizer': optimizer.state_dict(),
                        'CPU_RNG': torch.get_rng_state(), 'step': step, 'seed': 314159,
                        'binding_sha256': bp['sha256'], 'source_type_codes': TYPE_CODES,
                        'feature_recipe': manifest['feature_recipe'], 'TRAIN_only': True}
                    with (output/f'type-head-step{step:03d}.pt').open('xb') as f:
                        torch.save(checkpoint, f)
        steps = {name: int(optimizer.state[p]['step'].item()) for name, p in head.named_parameters()}
        require(steps == {'weight': 200, 'bias': 200} and state_hash() != before, 'actual200_parameter_updates')
        boundary()
        # DEV features enter the model only after the final optimizer update.
        head.eval()
        with torch.no_grad():
            logits = head(torch.tensor([v for _, _, v in dev], dtype=torch.float32, device='cpu'))
        require(bool(torch.isfinite(logits).all()), 'finite_final200_DEV_logits')
        truth = [g['source_type_id'] for _, g, _ in dev]
        predicted = logits.argmax(dim=1).tolist()
        scored = metrics(truth, predicted)
        train_counts = collections.Counter(g['source_type_id'] for _, g, _ in train)
        baseline_class = min(train_counts, key=lambda c: (-train_counts[c], c))
        baseline = metrics(truth, [baseline_class] * len(truth))
        require(baseline_class == 0 and abs(baseline['macro_F1'] - 10/37) < 1e-12, 'TRAIN_prior_baseline')
        gate = (sum(truth[i]==predicted[i] for i in range(27))>=26
                and scored['macro_F1']>0.9232954545454546
                and all(r['recall']>=.90 for r in scored['per_type']))
        predictions = [{'sample_id': r['sample_id'], 'original_source_sample_id': g['original_source_sample_id'],
            'original_GT_box_index': g['original_GT_box_index'], 'baseline_zero_context_sample_id':g['baseline_zero_context_sample_id'], 'GT_source_type_id': g['source_type_id'],
            'predicted_source_type_id': p, 'predicted_common_type_code': TYPE_CODES[p],
            'raw_logits_not_probabilities': z} for (r, g, _), p, z in zip(dev, predicted, logits.tolist())]
        pp = save(output/'DEV27-final200-oracle-predictions-v1.json', predictions)
        verify_binding(a.binding, a.binding_sha256)
        result.update(state='complete_final200_oracle_conditional_scored', binding=bp,
            selected_inspection_backbone='frozen_selected_official_DINOv3_7B', torch_version=torch.__version__,
            head_init_state_SHA=before, head_final_state_SHA=state_hash(), optimizer_actual_parameter_steps=steps,
            head_checkpoint=read(output/'type-head-step200.pt')[1], predictions=pp,
            oracle_conditional_type_macro_F1=scored['macro_F1'], oracle_conditional_type_metrics=scored,
            TRAIN_only_prior_baseline=baseline,
            single_change='fixed_original_float_GT_bbox_symmetric25percent_context_each_side',
            zero_context_baseline={'path':str(BASELINE),'sha256':BASELINE_SHA},
            zero_context_macro_F1=0.9232954545454546,
            predeclared_context_gate='correct>=26of27 AND macroF1>0.9232954545454546 AND both_type_recalls>=0.90; else stop fixedcontextrecipe',
            no_margin_seed_loss_sweep=True,
            TRAIN_ROI_optimizer_exposures=4000,
            final_DEV_forward_ROIs=27, prior_class_chosen_from_TRAIN_only=baseline_class,
            additional_budget_gate_met=bool(gate), target_conditional_macro_F1_09_observed=scored['macro_F1'] >= .9,
            automatic_extra_updates=0, final200_only_DEV_evaluated=True,
            TRAIN_type0_exposures=2000, TRAIN_type1_exposures=2000, DEV_optimizer_exposures=0,
            normal18_ROIs_invented=0, source_post_verified=True, probability_calibrated=False,
            type_macro_F1_end_to_end_target_qualified=False, factory_or_FINAL_qualified=False,
            limits=['oracleGTROI27 conditional classification; not predicted-location or end-to-end type score',
                    'two original source types can coexist on the same source image',
                    'exposed DEV with small physically dependent GTROIs; no population or factory qualification'])
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error)[:600])
    finally:
        result.update(elapsed_seconds=time.monotonic()-started,
                      CPU_process_seconds=time.process_time()-CPU_started,
                      torch_CUDA_initialized=False if torch is None else torch.cuda.is_initialized())
        if dll is not None:
            dll.close()
        save(output/'result-v1.json', result)
    return 0 if result['state'] == 'complete_final200_oracle_conditional_scored' else 1

def affinity_two(job):
    k = job.api.kernel
    k.GetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
    k.GetProcessAffinityMask.restype = ctypes.c_int
    k.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    k.SetProcessAffinityMask.restype = ctypes.c_int
    current, system = ctypes.c_size_t(), ctypes.c_size_t()
    require(bool(k.GetProcessAffinityMask(job.process, ctypes.byref(current), ctypes.byref(system))), 'own_affinity_read')
    bits = [1 << i for i in range(ctypes.sizeof(current)*8) if current.value & (1 << i)]
    require(len(bits) >= 2, 'two_allowed_CPUs')
    mask = sum(bits[:2])
    require(bool(k.SetProcessAffinityMask(job.process, mask)), 'own_affinity_set')
    require(bool(k.GetProcessAffinityMask(job.process, ctypes.byref(current), ctypes.byref(system)))
            and current.value == mask, 'own_affinity_readback')
    job.evidence.update(CPU_affinity_mask=mask, CPU_logical_processors=2, torch_compute_threads=1,
                        private_job_memory_MiB=8192, CUDA_VISIBLE_DEVICES='')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--child', action='store_true')
    for field in ('binding', 'binding-sha256', 'output'):
        parser.add_argument('--' + field)
    a = parser.parse_args()
    if not a.execute:
        return 0
    require(all((a.binding, a.binding_sha256, a.output)), 'explicit_arguments')
    if a.child:
        return child(a)
    require(os.name == 'nt', 'Windows_parent')
    binding, bp, manifest, pins = verify_binding(a.binding, a.binding_sha256)
    output = Path(a.output).resolve()
    require(output.parent == QA and not output.exists(), 'fresh_private_parent_output')
    require(not (QA/'STOP').exists(), 'STOP_before_child')
    output.mkdir()
    state = {'schema_version': 1, 'state': 'starting_owned_CPU200', 'binding': bp,
        'planned_optimizer_updates': 200, 'actual_optimizer_updates_before_child': 0,
        'new_backbone_forwards': 0, 'created_UTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'end_to_end_supported_type_macro_F1': None, 'typed_location_F1': None}
    save(output/'once.claim.json', state)
    job = None
    started = time.monotonic()
    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT))
        from mnc_harness.process_runner import _WindowsJob
        base = Path(getattr(sys, '_base_executable', sys.executable)).resolve()
        require(base.is_file() and base.name.lower() == 'python.exe', 'base_python')
        base_pin = read(base)[1]  # Validate metadata before creating our suspended child.
        env = dict(os.environ, CUDA_VISIBLE_DEVICES='', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1',
                   OPENBLAS_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
        command = [str(base), '-I', '-S', '-B', str(Path(__file__).resolve()), '--child', '--execute',
                   '--binding', str(Path(a.binding).resolve()), '--binding-sha256', a.binding_sha256,
                   '--output', str(output/'head200')]
        job = _WindowsJob()
        job.start(command, env, ROOT, 8192)
        affinity_two(job)
        state.update(owned_child_identity=dict(job.evidence), owned_child_command=command, base_python=base_pin)
        save(output/'owned-child-before-resume-v1.json', state)
        job.resume()
        while job.poll() is None:
            require(not (QA/'STOP').exists() and not (output/'STOP').exists(), 'STOP_own_child_only')
            time.sleep(.1)
        state['child_exit_code'] = job.poll()
        state['CPU_cleanup'] = job.cleanup()
        job = None
        require(state['CPU_cleanup'] == {'cleanup_verified': True, 'remaining_processes': 0}, 'private_job_cleanup')
        result, rp = load_json(output/'head200/result-v1.json')
        state['result'] = rp
        state['actual_optimizer_updates'] = result['new_optimizer_updates']
        require(state['child_exit_code'] == 0 and result['state'] == 'complete_final200_oracle_conditional_scored'
            and result['new_optimizer_updates'] == 200 and result['optimizer_actual_parameter_steps'] == {'weight': 200, 'bias': 200}
            and result['source_post_verified'] is True and result['torch_CUDA_initialized'] is False, 'actual_complete_result')
        verify_binding(a.binding, a.binding_sha256)
        state.update(state='complete_owned_CPU200_oracle_scored', source_post_verified=True,
            oracle_conditional_type_macro_F1=result['oracle_conditional_type_macro_F1'],
            additional_budget_gate_met=result['additional_budget_gate_met'])
    except BaseException as error:
        state.update(state='failed_preserved_no_retry_not_performance_zero', error_type=type(error).__name__, error=str(error)[:600])
    finally:
        if job is not None:
            try:
                state['CPU_cleanup'] = job.cleanup()
            except BaseException as error:
                state['cleanup_error_type'] = type(error).__name__
        try:
            verify_binding(a.binding, a.binding_sha256)
            state['source_post_verified'] = True
        except BaseException as error:
            state.update(state='failed_source_post_preserved_not_performance_zero',
                         source_post_verified=False, source_post_error_type=type(error).__name__)
        state.update(elapsed_seconds=time.monotonic()-started, ended_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat())
        receipt = save(output/'completion-v1.json', state)
    print(json.dumps({'state': state['state'], 'completion': receipt,
                      'CPU_cleanup': state.get('CPU_cleanup')}, allow_nan=False))
    return 0 if state['state'] == 'complete_owned_CPU200_oracle_scored' and state['source_post_verified'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
