"""Read-only advisory observation of the reviewed TRAIN V5/audited profile.

No lease renewal, checkpoint adoption, process control or model execution.
The old observer stays immutable. Transactional checkpoint metadata is not
qualified by this observer; progress events remain observations only.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
from types import ModuleType
import sys

PROJECT = Path(__file__).resolve().parent.parent
OBSERVER = PROJECT/'tools/check-lab-dfine-training-status.py'
AUDITED = PROJECT/'tools/run-lab-dfine-train-audited.py'
AUDITED_SHA = 'e4adce22e8fa4f65962bddee3a5fb6e7e0d2567c364ea56884511664a670aa57'
PROFILE_SHA = '36d85ceaa89ce003096063ff3421855443e890304387f692a9f08cf91e354632'


def load_pin(path, expected, name):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('training_status_reviewed_source_changed')
    value = ModuleType(name);value.__file__ = str(path);sys.modules[name] = value
    exec(compile(raw, str(path), 'exec'), value.__dict__)
    return value


def prepare():
    audited = load_pin(AUDITED, AUDITED_SHA, '_status_v2_audited_parent')
    train, auditor, profile = audited.prepare(audited.DEFAULT_PROFILE, PROFILE_SHA)
    guard = train.guard_module()
    observer = load_pin(OBSERVER, OBSERVER_SHA, '_status_v2_frozen_observer')
    observer.TRAIN_SOURCE = audited.CORE
    observer.TRAIN_SHA = audited.CORE_SHA
    observer.GUARD_SHA = train.GUARD_SHA
    observer.QA = PROJECT/'qa-output/dfine-lab-training-status-v2'
    # Metadata crossed a JSON boundary. Preserve every value and source pin;
    # compare tuples/lists in their actual serialized form, as the parent does.
    raw = auditor.read_pin(OBSERVER, OBSERVER_SHA).decode('utf-8')
    node = next(n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name == 'active_job')
    source = ast.get_source_segment(raw, node)
    old = "registration!=asdict(spec.command.runtime_registration)"
    new = "train.canonical_bytes(registration)!=train.canonical_bytes(asdict(spec.command.runtime_registration))"
    if source.count(old) != 1:
        raise ValueError('training_status_active_binding_shape_changed')
    source = source.replace(old, new)
    previous = "identity=train.training_identity({'binding':binding,'registration':registration})"
    if source.count(previous) != 1:
        raise ValueError('training_status_migration_identity_shape_changed')
    def migrated_identity(binding, registration):
        evidence = train.parent_evidence()['fit_evidence']
        if (train.canonical_bytes(evidence['binding']) != train.canonical_bytes(binding)
                or train.canonical_bytes(evidence['registration']) != train.canonical_bytes(registration)):
            raise ValueError('training_status_migration_binding_changed')
        return train.training_identity(evidence)
    observer.migrated_identity = migrated_identity
    source = source.replace(previous, 'identity=migrated_identity(binding,registration)')
    exec(compile(source, str(OBSERVER), 'exec'), observer.__dict__)
    constants_node = next(n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name == 'constants')
    constants_source = ast.get_source_segment(raw, constants_node)
    old_assets = "assets=train.fit.FP32_ROOT+'/assets.v5.json'"
    if constants_source.count(old_assets) != 1:
        raise ValueError('training_status_assets_shape_changed')
    constants_source = constants_source.replace(old_assets,
        "assets='/tmp/mnc-harness-1015/assets/dfine-transaction-v6/assets.v6.json'")
    exec(compile(constants_source, str(OBSERVER), 'exec'), observer.__dict__)
    return observer, train, guard, auditor, profile, audited


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observe', action='store_true')
    parser.add_argument('--job', required=False)
    args = parser.parse_args(argv)
    if not args.observe:
        print(json.dumps({'state':'not_executed','ssh_connected':False,'advisory_status_only':True}));return 0
    try:
        own_before = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        observer, train, guard, auditor, profile, audited = prepare()
        context = observer.active_job(args.job, train, guard)
        expected = auditor.report_profile(profile, audited.DEFAULT_PROFILE, PROFILE_SHA)
        auditor.validate_report_profile(context['report'], expected)
        value = observer.observe(args.job, train, guard)
        auditor.validate_profile(PROJECT, audited.DEFAULT_PROFILE, PROFILE_SHA)
        auditor.read_pin(OBSERVER, OBSERVER_SHA)
        if own_before != hashlib.sha256(Path(__file__).read_bytes()).hexdigest():
            raise ValueError('training_status_wrapper_changed')
        observation = value.get('observation') or {}
        folder = observer.QA/args.job/value['observation_id']
        provenance = {'schema_version':1,'observer_source_sha256':OBSERVER_SHA,
            'wrapper_sha256':own_before,'audit_reader_profile':expected,
            'observation_sha256':hashlib.sha256((folder/'observation.json').read_bytes()).hexdigest(),
            'advisory_status_only':True,'qualification_granted':False}
        observer.write_once(folder/'reviewed-profile.json',train.canonical_bytes(provenance))
        print(json.dumps({'state':value['state'],'job_id':args.job,'observation_path':str(folder/'observation.json'),
            'advisory_status_only':True,'qualification_granted':False,'ssh_closed':value['ssh_closed'],
            'unit':observation.get('unit'),'gpu':observation.get('gpu'),'host':observation.get('host'),
            'progress_tail':observation.get('progress_tail'),'error_codes':observation.get('error_codes'),
            'error_code':value.get('error_code'),'exception_type':value.get('exception_type')},ensure_ascii=False))
        return 0 if value['state']=='advisory_observation_recorded' and value['ssh_closed'] is True else 2
    except Exception as error:
        print(json.dumps({'state':'observation_not_verified','advisory_status_only':True,
            'exception_type':type(error).__name__,'error_code':str(error) if isinstance(error,ValueError) and str(error).startswith('training_status_') else None}));return 2


# Filled from the retained, reviewed observer bytes; this is not a latest-file
# resolver and is checked before any credential access or SSH connection.
OBSERVER_SHA = 'c4277ac205f72c3d51be1fca6020cf8451a3b6d0732ebf63250ed0e7195c8e03'

if __name__ == '__main__':
    raise SystemExit(main())
