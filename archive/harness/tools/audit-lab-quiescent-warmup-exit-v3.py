"""Read-only post-exit evidence for the one frozen failed warmup.

Never signals a process, starts a service, imports a model, or creates CUDA.
External cleanup observations do not rewrite the failed guardian receipt.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import time

PROJECT = Path(__file__).resolve().parents[1]
PARENT = PROJECT / 'tools/run-lab-quiescent-cuda-smoke-v3.py'
PARENT_SHA = 'd1616ff7ddcfd31817c6374861d185f719be9d1b6fa76ee13eab8c070ca2614b'
REPORT = PROJECT / 'qa-output/lab-quiescent-cuda-smoke-v3/00000000-0000-4000-8000-e2e4340fa91b.json'
REPORT_SHA = '161e073b8ba0650aea319e35a0dafdaf182cffbc7a7ec7a070b8ad2c9269b98e'
OUTPUT = REPORT.with_name(REPORT.stem + '-external-exit-audit.json')


def require(value, code):
    if value is not True:
        raise ValueError('lab_quiescent_exit_audit_' + code)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_observed_cleanup(audit, spec):
    require(audit.get('unit_inactive') is True and audit.get('cgroup_members') == []
        and audit.get('guardian_identity_absent') is True and audit.get('owned_cwd_processes') == []
        and audit.get('proc_scan_complete') is True and audit.get('source_pins_unchanged') is True,
        'fresh_process_or_source_cleanup_unknown')
    snapshot = audit['snapshot']
    receipt = audit['receipt']
    require(receipt['job_id'] == spec.job_id and receipt['guardian_sha256'] == spec.guardian_sha256
        and receipt['gpu_uuid'] == spec.gpu_uuid and snapshot['gpu_telemetry_complete'] is True
        and 0 <= audit['observed_monotonic'] - snapshot['observed_monotonic'] <= 2.,
        'fresh_owned_gpu_inventory_required')
    keys = {tuple(v) for v in receipt['owned_identity_keys']}
    require(not any((p['pid'], p['uid'], p['start_ticks']) in keys for p in snapshot['gpu_processes']),
        'owned_gpu_context_remains')
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args(argv)
    if not args.execute:
        return 0
    require(sha(PARENT) == PARENT_SHA and sha(REPORT) == REPORT_SHA
            and not OUTPUT.exists(), 'frozen_parent_report_or_fresh_output_required')
    parent = runpy.run_path(str(PARENT))
    t = parent['tools']()
    base = t['base']
    raw = json.loads(REPORT.read_bytes())
    spec = parent['reconstruct_spec'](t, raw['spec'])
    require(spec.job_id == '00000000-0000-4000-8000-e2e4340fa91b'
        and spec.own_uid == 1015 and spec.cwd == '/tmp/mnc-harness-1015/' + spec.job_id
        and raw['ssh_connection_closed'] is True and raw['state'] == 'not_verified'
        and raw['post_exit_audit']['receipt']['worker_cleanup_verified'] is False,
        'exact_failed_owned_warmup_required')
    evidence = {'schema_version': 1, 'purpose': 'separate_readonly_post_exit_cleanup_evidence_v1',
        'source_sha256': sha(__file__), 'original_report_sha256': REPORT_SHA,
        'parent_sha256': PARENT_SHA, 'job_id': spec.job_id,
        'original_guardian_cleanup_status': False, 'original_failure_rewritten': False,
        'model_or_GPU_execution': False, 'signals_or_shared_setting_changes': False,
        'warmup_operational_qualification': False, 'started_at': time.time(),
        'audits': [], 'ssh_closed': None, 'external_cleanup_verified': False}
    client = None
    try:
        client = base.connect()
        for index in range(2):
            audit = base.remote_json(client, base.POST_AUDIT, base.audit_constants(spec), timeout=15, limit=2*1024**2)
            evidence['audits'].append(audit)
            verify_observed_cleanup(audit, spec)
            if index == 0:
                time.sleep(.3)
        evidence['external_cleanup_verified'] = True
    except BaseException as error:
        evidence['error_type'] = type(error).__name__
    finally:
        if client is not None:
            try:
                client.close()
                evidence['ssh_closed'] = True
            except BaseException:
                evidence['ssh_closed'] = False
        evidence['original_report_unchanged'] = sha(REPORT) == REPORT_SHA
        evidence['elapsed_wall_seconds'] = time.time() - evidence['started_at']
        with OUTPUT.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(evidence, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    print(json.dumps({'path': str(OUTPUT), 'sha256': sha(OUTPUT),
        'external_cleanup_verified': evidence['external_cleanup_verified'], 'ssh_closed': evidence['ssh_closed'],
        'warmup_operational_qualification': False}, ensure_ascii=True))
    return 0 if evidence['external_cleanup_verified'] and evidence['ssh_closed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
