"""Independent read-only quiescence proof; never repair a worker success flag."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from types import ModuleType

PROJECT = Path(__file__).resolve().parent.parent
JOB = '00000000-0000-4000-8000-1feb1dc9c141'
REPORT_SHA = '5b78eea9bb5f552ca5e2f151c0e52e07fc6d851936f7d73faf7b6e4055c24dab'
CLIENT_SHA = '01fae4cba85493aa7eefed9dddbb497034b33ba5d68981b0ee67906e14c6b06d'


def evaluate(audits, spec, keys, module):
    if len(audits) != 2:return False
    for audit in audits:
        snapshot = module.cuda.typed_snapshot(audit['snapshot'])
        if (audit.get('unit_inactive') is not True or audit.get('cgroup_members') != []
                or audit.get('guardian_identity_absent') is not True or audit.get('proc_scan_complete') is not True
                or audit.get('owned_cwd_processes') != [] or audit.get('source_pins_unchanged') is not True
                or snapshot.gpu_telemetry_complete is not True or audit.get('recorded_identities_retired') is not True
                or audit.get('recorded_identity_keys') != [list(key) for key in keys]
                or not 0 <= audit['observed_monotonic'] - snapshot.observed_monotonic <= spec.policy.max_snapshot_age_seconds
                or any((row.pid, row.uid, row.start_ticks) in keys for row in snapshot.gpu_processes)):
            return False
    return audits[0]['snapshot']['boot_id'] == audits[1]['snapshot']['boot_id']


def main():
    parser = argparse.ArgumentParser(description=__doc__);parser.add_argument('--audit', action='store_true')
    args = parser.parse_args()
    if not args.audit:
        print(json.dumps({'state': 'not_executed', 'gpu_used': False, 'processes_signalled': False}));return 0
    path = PROJECT / 'qa-output/dfine-lab-fit-diagnostic' / (JOB + '.json')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != REPORT_SHA:raise ValueError('Original diagnostic report changed')
    original = json.loads(raw)
    source = PROJECT / 'tools/run-lab-dfine-fit-diagnostic.py';code = source.read_bytes()
    if hashlib.sha256(code).hexdigest() != CLIENT_SHA:raise ValueError('Reviewed diagnostic client changed')
    module = ModuleType('_fixed_quiescence_diagnostic_client');module.__file__ = str(source)
    sys.modules[module.__name__] = module;exec(compile(code, str(source), 'exec'), module.__dict__)
    spec = module.reconstruct_spec(original['spec'])
    receipt = original['post_exit_audit']['receipt']
    keys = tuple(tuple(row) for row in receipt['owned_identity_keys'])
    expected = tuple((receipt[name]['pid'], receipt[name]['uid'], receipt[name]['start_ticks']) for name in ('worker', 'guardian'))
    if (spec.job_id != JOB or set(keys) != set(expected) or any(key[1] != 1015 for key in keys)
            or receipt['worker']['pid'] != receipt['worker']['pgid']
            or any(receipt[name]['cwd'] != spec.cwd or not receipt[name]['cgroup'].endswith('/' + spec.unit)
                   for name in ('worker', 'guardian'))):
        raise ValueError('Original owned identities unverified')
    client = None;audits = []
    result = {'schema_version': 1, 'job_id': JOB, 'original_report_sha256': REPORT_SHA,
        'auditor_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'original_worker_self_cleanup_verified': receipt.get('worker_cleanup_verified'),
        'external_quiescence_verified': None, 'audits': audits, 'processes_signalled': False,
        'model_called': False, 'gpu_context_created': False, 'fit_promotion_allowed': False,
        'original_report_modified': False, 'bulk_asset_integrity_reverified': False,
        'proof_scope': 'actual_unit_cgroup_recorded_identities_proc_scan_and_complete_nvml_after_exit'}
    try:
        client = module.cuda.connect()
        constants = module.post_constants(spec, module.fixed_plan());constants['recorded_keys'] = [list(key) for key in keys]
        identity_probe = module.cuda.COMMON + r'''
module=load_guard();retired=True
for key in c['recorded_keys']:
    try:current=module.read_process_key(key[0])
    except (FileNotFoundError,ProcessLookupError):continue
    if current==tuple(key):retired=False
print(json.dumps({'recorded_identity_keys':c['recorded_keys'],'recorded_identities_retired':retired}))
'''
        for index in range(2):
            if index:time.sleep(.3)
            identities = module.cuda.remote_json(client, identity_probe, constants)
            audit = module.cuda.remote_json(client, module.cuda.POST_AUDIT, constants)
            audit.update(identities);audits.append(audit)
        result['external_quiescence_verified'] = evaluate(audits, spec, keys, module)
    except BaseException as error:
        result['audit_error_type'] = type(error).__name__
    finally:
        if client is not None:client.close()
        result['ssh_connection_closed'] = client is None or client.get_transport() is None or not client.get_transport().is_active()
    if path.read_bytes() != raw:raise ValueError('Original diagnostic report unexpectedly changed')
    folder = PROJECT / 'qa-output/lab-cleanup';folder.mkdir(parents=True, exist_ok=True)
    output = folder / (JOB + '-external-quiescence.json')
    if output.exists():raise ValueError('Prior quiescence evidence preserved')
    with output.open('x', encoding='utf-8') as stream:stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result.get(key) for key in ('job_id', 'external_quiescence_verified',
        'original_worker_self_cleanup_verified', 'ssh_connection_closed', 'audit_error_type')}))
    return 0 if result['external_quiescence_verified'] is True and result['ssh_connection_closed'] is True else 2


if __name__ == '__main__':raise SystemExit(main())
