"""Independent fixed V3 receipt replay; never reads checkpoint payload bytes."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

PROJECT = Path(__file__).resolve().parents[1]
REPORT = 'qa-output/dfine-checkpoint-transfer-450-v3/00000000-0000-4000-8000-bb665f175960.json'
REPORT_SHA = 'f4ea2768dadec6f5cea7aa98e32dab4f8cd037bfa5e069d00dca166b19ef7490'
ROOT_PROOF = REPORT.removesuffix('.json') + '-root-validation.json'
ROOT_PROOF_SHA = 'bbb84ae42915a7eb96d5362e7c8a440ed9eec4d831fd2e75fb39f5ae299a150c'
FREEZE = 'qa-output/dfine-checkpoint-transfer-v3-source-freeze.json'
FREEZE_SHA = '8138ad96649fe73e271fa373ba1ec1dc9b8487ac3108bf1567dfe4eb35235914'
PARENT = 'tools/run-dfine-checkpoint-transfer-v3.py'
PARENT_SHA = '9a662e30f06c246fa6acde363026a42adfbe0d4b479a4c5dde3515b9d47e9173'
OUTPUT = PROJECT/'qa-output/dfine-checkpoint-transfer-450-v3/independent-9d499-completion-replay.json'


def read(relative, expected, limit=4*1024**2):
    path = PROJECT/relative
    if path.is_symlink() or not 0 < path.stat().st_size <= limit:
        raise ValueError('independent_transfer_bounded_regular_input_required')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('independent_transfer_input_pin_changed')
    return raw


def verify():
    original = read(REPORT, REPORT_SHA)
    report = json.loads(original)
    freeze = json.loads(read(FREEZE, FREEZE_SHA))
    root = json.loads(read(ROOT_PROOF, ROOT_PROOF_SHA))
    retained = {path: read(path, pin) for path, pin in freeze['source_pins'].items()}
    parent = ModuleType('_independent_frozen_transfer_v3')
    parent.__file__ = str(PROJECT/PARENT)
    sys.modules[parent.__name__] = parent
    if hashlib.sha256(retained[PARENT]).hexdigest() != PARENT_SHA:
        raise ValueError('independent_transfer_parent_pin_changed')
    exec(compile(retained[PARENT], parent.__file__, 'exec'), parent.__dict__)
    # This frozen function replays native/stream/SSH evidence and final lstat.
    # It explicitly does not read the 751,602,840-byte payload contents.
    published = parent.validate_actual_transfer_report(report, expected_parent_sha256=PARENT_SHA)
    artifact = report['transfer-result.json']
    leaf_raw = read(Path(artifact['path']), artifact['sha256'], 256*1024)
    leaf = json.loads(leaf_raw)
    if leaf != artifact['value'] or root['published'] != published or root['report_sha256'] != REPORT_SHA:
        raise ValueError('independent_transfer_original_leaf_or_root_proof_changed')
    if read(REPORT, REPORT_SHA) != original or any(read(path, freeze['source_pins'][path]) != raw for path, raw in retained.items()):
        raise ValueError('independent_transfer_retained_input_changed')
    return {
        'schema_version': 1, 'purpose': 'independent_frozen_transfer_v3_receipt_replay',
        'state': 'checkpoint_transfer_receipt_and_cleanup_verified',
        'report': {'path': REPORT, 'sha256': REPORT_SHA},
        'root_validation': {'path': ROOT_PROOF, 'sha256': ROOT_PROOF_SHA},
        'source_freeze': {'path': FREEZE, 'sha256': FREEZE_SHA},
        'validator': {'path': PARENT, 'sha256': PARENT_SHA},
        'verifier_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'job_id': report['job_id'], 'elapsed_wall_seconds': report['elapsed_wall_seconds'],
        'payload': {'bytes': published['bytes'], 'sha256': published['sha256'],
                    'current_stat_identity_matches': True},
        'original_transfer_leaf_raw_sha256': artifact['sha256'],
        'frozen_validator_passed': True, 'ssh_connection_closed': leaf['ssh_connection_closed'],
        'cleanup_verified': report['cleanup_verified'], 'remaining_processes': report['remaining_processes'],
        'observed_owned_members': len(report['observed_owned_members']),
        'source_pins_unchanged': report['source_pins_unchanged'],
        'stream_source_before_after_and_full_byte_sha_verified_by_original_receipt': True,
        'stream_elapsed_seconds': leaf['stream']['elapsed_seconds'],
        'source_check_max_gap_seconds': leaf['stream']['observed_max_source_check_gap_seconds'],
        'prior_v2_ssh_close_remains_unknown': report['prior_timeout_lineage']['prior_ssh_close_confirmed'] is None,
        'original_reports_sources_and_payload_unchanged': True,
        'payload_rehashed_by_this_replay': False, 'checkpoint_deserialized': False,
        'model_imported': False, 'GPU_queried': False, 'network_accessed': False,
        'migration_or_training_authorized': False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-proof', action='store_true')
    args = parser.parse_args(argv)
    proof = verify()
    raw = json.dumps(proof, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    if args.write_proof:
        with OUTPUT.open('xb') as stream:
            stream.write(raw)
    print(json.dumps({'state': proof['state'], 'proof_sha256': hashlib.sha256(raw).hexdigest(),
                      'proof_written': args.write_proof, 'payload_bytes': proof['payload']['bytes'],
                      'cleanup_verified': proof['cleanup_verified'], 'ssh_connection_closed': proof['ssh_connection_closed']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
