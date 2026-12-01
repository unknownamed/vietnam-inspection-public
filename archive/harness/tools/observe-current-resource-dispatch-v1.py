"""Read-only resource observation and independent dispatch decisions; never launches jobs."""
from pathlib import Path
import argparse
import ast
import datetime
import hashlib
import importlib.util
import json
import logging
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
GIB = 1024 ** 3
CONNECTOR_SHA = 'b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1'


def decide(samples, policy):
    """Keep CPU evaluation independent from the separate GPU cold-load budget."""
    required = ('RAM_available', 'memory_PSI_full_avg10', 'load1', 'logical_cpus', 'disk_available_bytes')
    reasons = []
    if len(samples) < 2:
        reasons.append('two_fresh_samples_required')
    for sample in samples:
        if any(type(sample.get(k)) not in (int, float) for k in required):
            reasons.append('incomplete_resource_observation')
            continue
        if sample['RAM_available'] < policy['admission_RAM_available_GiB'] * GIB:
            reasons.append('CPU_RAM_below_existing_policy')
        if sample['memory_PSI_full_avg10'] > policy['memory_PSI_full_avg10_stop']:
            reasons.append('memory_pressure')
        if sample['logical_cpus'] <= 0 or sample['load1'] / sample['logical_cpus'] > .5:
            reasons.append('CPU_load')
        if sample['disk_available_bytes'] < 65 * GIB:
            reasons.append('disk_reserve')
        psi = sample.get('io_cpu_PSI_avg10') or {}
        for key, limit in policy['io_cpu_PSI_avg10_stop'].items():
            value = psi.get(key)
            if type(value) not in (int, float) or value < 0 or value > limit:
                reasons.append('missing_or_high_' + key)
    gpu_ram_pass = len(samples) >= 2 and all(
        type(s.get('RAM_available')) in (int, float) and s['RAM_available'] >= 80 * GIB
        for s in samples)
    return {
        'CPU679_resource_gate_pass': not reasons,
        'CPU679_reasons': sorted(set(reasons)),
        'CPU679_next': 'verify_current_owner_and_frozen_inputs_then_main_launch_once' if not reasons else 'wait_or_use_prepared_local_CPU_path',
        'T48GiB_full_budget_RAM_gate_pass': gpu_ram_pass,
        'T_next': 'fresh_GPU_ownership_and_all_other_gates_still_required' if gpu_ram_pass else 'review_measured_incremental_loader_peak_and_existing_local_options;do_not_lower_protection_blindly',
        'GPU_job_blocks_CPU_eval': False,
        'publication_or_UI_blocks_compute': False,
        'resource_gate_is_not_launch_authorization_or_full_ownership_check': True,
    }


def observe():
    logging.disable(logging.CRITICAL)
    base = ROOT / 'tools/run-lab-cuda-smoke.py'
    if hashlib.sha256(base.read_bytes()).hexdigest() != CONNECTOR_SHA:
        raise ValueError('connector_source_changed')
    parent = ROOT / 'tools/run-lab-surface7b-residual32-missing-tail-v2.py'
    tree = ast.parse(parent.read_text(encoding='utf-8'))
    code = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == 'RESOURCES' for t in n.targets))
    spec = importlib.util.spec_from_file_location('dispatch_readonly_connector', base)
    connector = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = connector
    spec.loader.exec_module(connector)
    client = connector.connect()
    samples = []
    try:
        for index in range(2):
            if index:
                time.sleep(3)
            raw = connector.remote_json(client, code, {'gpu': 'GPU-00000000-0000-4000-8000-10eaa1d94080'}, timeout=10, limit=32768)
            samples.append({k: raw.get(k) for k in (
                'observed_UTC', 'RAM_available', 'memory_PSI_full_avg10',
                'io_cpu_PSI_avg10', 'load1', 'logical_cpus', 'disk_available_bytes')})
    finally:
        client.close()
    command = "$o=Get-CimInstance Win32_OperatingSystem; @{RAM_total_bytes=[long]$o.TotalVisibleMemorySize*1024;RAM_available_bytes=[long]$o.FreePhysicalMemory*1024;disk_free_bytes=[long](Get-PSDrive C).Free}|ConvertTo-Json -Compress"
    local = json.loads(subprocess.run(['powershell', '-NoProfile', '-Command', command], capture_output=True, text=True, check=True, timeout=15).stdout)
    gpu = subprocess.run(['nvidia-smi', '--query-gpu=memory.used,memory.total,utilization.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, check=True, timeout=10)
    local['GPU_used_MiB_total_MiB_util_percent'] = gpu.stdout.strip()
    local['CPU_work_may_use_local_if_exact_inputs_environment_and_single_owner_ready'] = True
    local['full_7B_GPU_fit_or_local_evaluation_ready_claimed'] = False
    policy = json.loads((ROOT / 'configs/comparison/surface7b-eval864-resource-policy-v1.json').read_bytes())
    return {'schema_version': 1, 'observed_UTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'samples': samples, 'local': local, 'decision': decide(samples, policy),
            'new_ML_jobs': 0, 'SSH_closed': True, 'resource_thresholds_modified': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        report = observe()
    except Exception as error:
        print(json.dumps({'state': 'observation_failed_no_dispatch', 'error_type': type(error).__name__}))
        raise SystemExit(1)
    folder = ROOT / 'qa-output/resource-dispatch-current-v1'
    folder.mkdir(exist_ok=True)
    output = folder / (str(uuid.uuid4()) + '.json')
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(output.relative_to(ROOT)), 'decision': report['decision'], 'local': report['local'], 'new_ML_jobs': 0}))
