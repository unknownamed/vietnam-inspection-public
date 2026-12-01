"""Read-only advisory observation of the reviewed TRAIN V5/runtime-v6 profile.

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
AUDITED = PROJECT/'tools/run-lab-dfine-train-audited-v2.py'
AUDITED_SHA = '951e6bde6c6e5c74de7459f8a4812e30a0e850a3727c1c7bed597916c3740146'
PROFILE_SHA = '7c1b08c38453200510997c5cbb452320b6b68f14892207120e86744ef573df3e'
CONFIG = PROJECT/'configs/dfine-training-observer-v3.json'
CONFIG_SHA = 'a9976a0a59b3b2c109b9cdc799fd84fdc9f262c453569fa40331b7663305118a'
GUARD_SOURCE = PROJECT/'profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py'
GUARD_SHA = '4b26f7fc21e610f4bf254ff7f8fdd6ae01fedaea04eaba50436bfa8610afac14'
CONTINUATION_SHA = 'd091d1fa85eefe11e9f502d8f91b214309e24cc69264cdcf9f400c3bb2dc8454'
RUN = '00000000-0000-4000-8000-9b15371571e9'


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def profile_value():
    return {'schema_version':1,'purpose':'fixed_read_only_training_runtime_v6_observer_v3',
        'training_wrapper':{'path':'tools/run-lab-dfine-train-audited-v2.py','sha256':AUDITED_SHA},
        'training_profile':{'path':'configs/dfine-training-runtime-v6.json','sha256':PROFILE_SHA},
        'training_continuation':{'path':'mnc_harness/dfine_deadline_continuation.py','sha256':CONTINUATION_SHA},
        'guardian':{'path':'profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py','sha256':GUARD_SHA},
        'frozen_observer':{'path':'tools/check-lab-dfine-training-status.py','sha256':OBSERVER_SHA},
        'training_run_id':RUN,'job_selection':'exact_active_uuid_from_existing_training_ledger',
        'advisory_status_only':True,'checkpoint_payload_read':False,'checkpoint_qualification_granted':False,
        'lease_access':False,'process_control':False,'model_or_gpu_execution':False,
        'remote_observer_modified':False,'maximum_terminal_summary_bytes':16384}


def validate_profile():
    raw=CONFIG.read_bytes()
    if (type(CONFIG_SHA) is not str or hashlib.sha256(raw).hexdigest()!=CONFIG_SHA
            or raw!=canonical(profile_value())):
        raise ValueError('training_status_observer_profile_changed')
    return profile_value()


def load_pin(path, expected, name):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('training_status_reviewed_source_changed')
    value = ModuleType(name);value.__file__ = str(path);sys.modules[name] = value
    exec(compile(raw, str(path), 'exec'), value.__dict__)
    return value


def prepare():
    validate_profile()
    audited = load_pin(AUDITED, AUDITED_SHA, '_status_v3_audited_parent')
    train, auditor, profile, recovery = audited.prepare(audited.DEFAULT_PROFILE, PROFILE_SHA)
    guard = train.guard_module()
    if train.GUARD_SOURCE!=GUARD_SOURCE or train.GUARD_SHA!=GUARD_SHA or auditor.digest((PROJECT/auditor.SELF).read_bytes())!=CONTINUATION_SHA:
        raise ValueError('training_status_runtime_v6_source_profile_changed')
    observer = load_pin(OBSERVER, OBSERVER_SHA, '_status_v3_frozen_observer')
    observer.TRAIN_SOURCE = PROJECT/auditor.CORE
    observer.TRAIN_SHA = auditor.CORE_SHA
    observer.GUARD_SHA = train.GUARD_SHA
    observer.QA = PROJECT/'qa-output/dfine-lab-training-status-v3'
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
    original_active=observer.active_job
    def active_job(job,train,guard):
        validate_profile()
        context=original_active(job,train,guard)
        expected=auditor.report_profile(profile,audited.DEFAULT_PROFILE,PROFILE_SHA)
        report=context['report']
        if (canonical(report.get('audit_reader_profile'))!=canonical(expected)
                or context['training_run_id']!=RUN
                or any(report.get('source_pins',{}).get(str(path))!=pin for path,pin in
                    ((AUDITED,AUDITED_SHA),(PROJECT/auditor.SELF,CONTINUATION_SHA),(audited.DEFAULT_PROFILE,PROFILE_SHA)))):
            raise ValueError('training_status_exact_runtime_v6_report_required')
        return context
    observer.active_job=active_job
    return observer, train, guard, auditor, profile, audited


def selected_job(requested,observer,train):
    """Read the existing ledger only. No lock, reservation or training audit."""
    identity=train.training_identity(train.parent_evidence()['fit_evidence'])
    _,ledger=observer.read_local(train.QA/'runs'/identity/'run.json',2*1024**2)
    job=ledger.get('active_job_id')
    if (ledger.get('identity_sha256')!=identity or ledger.get('state')!='active'
            or ledger.get('training_run_id')!=RUN or type(job) is not str
            or requested is not None and requested!=job):
        raise ValueError('training_status_exact_active_ledger_required')
    return job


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
        job = selected_job(args.job,observer,train)
        context = observer.active_job(job, train, guard)
        expected = auditor.report_profile(profile, audited.DEFAULT_PROFILE, PROFILE_SHA)
        if canonical(context['report'].get('audit_reader_profile'))!=canonical(expected):
            raise ValueError('training_status_exact_runtime_v6_report_required')
        value = observer.observe(job, train, guard)
        auditor.validate_profile(PROJECT, audited.DEFAULT_PROFILE, PROFILE_SHA)
        validate_profile()
        auditor.read_pin(OBSERVER, OBSERVER_SHA)
        if own_before != hashlib.sha256(Path(__file__).read_bytes()).hexdigest():
            raise ValueError('training_status_wrapper_changed')
        observation = value.get('observation') or {}
        folder = observer.QA/job/value['observation_id']
        provenance = {'schema_version':1,'observer_source_sha256':OBSERVER_SHA,
            'wrapper_sha256':own_before,'audit_reader_profile':expected,
            'observer_profile':{'path':str(CONFIG),'sha256':CONFIG_SHA},
            'observation_sha256':hashlib.sha256((folder/'observation.json').read_bytes()).hexdigest(),
            'advisory_status_only':True,'qualification_granted':False}
        observer.write_once(folder/'reviewed-profile.json',train.canonical_bytes(provenance))
        summary={'state':value['state'],'job_id':job,'observation_path':str(folder/'observation.json'),
            'advisory_status_only':True,'qualification_granted':False,'ssh_closed':value['ssh_closed'],
            'unit':observation.get('unit'),'gpu':observation.get('gpu'),'host':observation.get('host'),
            'progress_tail':observation.get('progress_tail'),'error_codes':observation.get('error_codes'),
            'error_code':value.get('error_code'),'exception_type':value.get('exception_type')}
        wire=canonical(summary)
        if len(wire)>16384:raise ValueError('training_status_terminal_summary_bound_exceeded')
        print(wire.decode())
        return 0 if value['state']=='advisory_observation_recorded' and value['ssh_closed'] is True else 2
    except Exception as error:
        print(json.dumps({'state':'observation_not_verified','advisory_status_only':True,
            'exception_type':type(error).__name__,'error_code':str(error) if isinstance(error,ValueError) and str(error).startswith('training_status_') else None}));return 2


# Filled from the retained, reviewed observer bytes; this is not a latest-file
# resolver and is checked before any credential access or SSH connection.
OBSERVER_SHA = 'c4277ac205f72c3d51be1fca6020cf8451a3b6d0732ebf63250ed0e7195c8e03'

if __name__ == '__main__':
    raise SystemExit(main())
