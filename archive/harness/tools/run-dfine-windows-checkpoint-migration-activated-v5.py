"""Fixed reviewed activation of the closed Windows migration V5. Default inert.

Only a source-pinned local registration can open execution; no override CLI.
The closed core parent bytes remain unchanged. Activation provenance is added
to each retained parent report without altering its plan, state or history.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
from types import ModuleType
import sys

PROJECT=Path(__file__).resolve().parents[1]
CONTRACT=PROJECT/'mnc_harness/dfine_windows_checkpoint_migration_v5.py'
CONTRACT_SHA='66cd12f27bd75b8962a938d47beaad3494f4521eccab6f5f2d8a5512f3a6afc1'
CORE_PARENT=PROJECT/'tools/run-dfine-windows-checkpoint-migration-v5.py'
CORE_PARENT_SHA='546e582655439d86ddc4d528aeb288de7f401bc64919515d98d2ecab31d6dc2d'
REGISTRATION=PROJECT/'configs/dfine-windows-checkpoint-migration-v5.json'
REGISTRATION_SHA='e88e97176d52eb5bafe4f0faa32f77fcf2bd1b5af21a03b7024b55a2c101987b'
TRANSFER_ROOT_PROOF=PROJECT/'qa-output/dfine-checkpoint-transfer-450-v3/00000000-0000-4000-8000-bb665f175960-root-validation.json'
TRANSFER_ROOT_PROOF_SHA='bbb84ae42915a7eb96d5362e7c8a440ed9eec4d831fd2e75fb39f5ae299a150c'
PREVIOUS_REPORT=PROJECT/'qa-output/dfine-windows-checkpoint-migration-v2/00000000-0000-4000-8000-4290c641209c.json'
PREVIOUS_REPORT_SHA='24b1a59fcbf6c6cac436554207154823da4aeee349c7b487982803d9000b168a'
PREVIOUS_SOURCES={
    'mnc_harness/dfine_windows_checkpoint_migration_v2.py':'dac68b9eaea5d2e389871954aa2510501478ad58b7e8ebbdbcba305551d5df27',
    'tools/migrate-dfine-windows-checkpoint-v2.py':'fbcad101f3e1f89589199a0dba7c41c1904ce0ec09bcbe0f7ee3dd7673f6c8fa',
    'tools/run-dfine-windows-checkpoint-migration-v2.py':'ca381609ef6a17903c28a81184cb5973cddd8b3b54c49169f43ae37bc77474ce',
    'tools/run-dfine-windows-checkpoint-migration-activated.py':'994ed45300d9892cf1a9e436cba8835f1f9926c6ce5526a3eec1e4faf588fb1f',
    'configs/dfine-windows-checkpoint-migration-v2.json':'a06f44fc4876bbee6f11e7676ae871efb81da6366cc0db7dbd4493542d913c46'}
MONITOR_FAILURE_REPORT=PROJECT/'qa-output/dfine-windows-checkpoint-migration-v3/00000000-0000-4000-8000-3c5fa2b60825.json'
MONITOR_FAILURE_SHA='462042b959c0c4bcdb4cf4111167bcc15d3c66f17725b8d77845c2a48c2bce75'
MONITOR_FAILURE_SOURCES={
    'mnc_harness/dfine_windows_checkpoint_migration_v3.py':'d85738aea144267902f0958be5bc5d895586c4b017ecd72fd24905c66d6800fd',
    'tools/migrate-dfine-windows-checkpoint-v3.py':'9ba19655adc461d640c222704ad9215e6f26d5c67bd1695d0f79a3a32e6ae249',
    'tools/run-dfine-windows-checkpoint-migration-v3.py':'fe19b8eb6abd2528ac63417be80eb8cd158846fe3659f99b94d273ee19fb0a6f',
    'tools/run-dfine-windows-checkpoint-migration-activated-v3.py':'782f84411441a7b26c4bec41d9e27fef9b4d819cb3f20428cbe47dcbf558ea4d',
    'configs/dfine-windows-checkpoint-migration-v3.json':'51164f869c1cdb8886a947e6b79a2dd23419b4ac11c7a5fdbd41b0a644df1248'}
CONTROL_FAILURE_REPORT=PROJECT/'qa-output/dfine-windows-checkpoint-migration-v4/00000000-0000-4000-8000-686f3c00cd7b.json'
CONTROL_FAILURE_SHA='d0cbd664c6b214c3d5b0b20f78f7344e8e2088a19742267957f079b1946b4574'
NATIVE_PROBE=PROJECT/'qa-output/dfine-windows-heartbeat-native-probe/00000000-0000-4000-8000-94928c228acc.json'
NATIVE_PROBE_SHA='4469cf91f9222b581d0d1264b0ce614e8303648def5a69e540c63e38d58afe35'
FIXED_PROBE=PROJECT/'qa-output/dfine-windows-heartbeat-fixed-probe/00000000-0000-4000-8000-296cdfded2cf.json'
FIXED_PROBE_SHA='c4842acd76326071637903542c72281654507fd8ea899c7b96b967a38dc2b1d8'
CONTROL_PREDECESSOR_SOURCES={
    'mnc_harness/dfine_windows_checkpoint_migration_v4.py':'6e7439d7f3f4da75b001159ac1bd1b9d0a74fc3a5f4af95418dc3acfb60be505',
    'tools/migrate-dfine-windows-checkpoint-v4.py':'005126a2ac37cddaaee88f3b091b51d93297442ffea003742c5c14fd987737fe',
    'tools/run-dfine-windows-checkpoint-migration-v4.py':'626db754ae6926aa43890697f898078d93398119e32f4134bc0ff4e3a9240276',
    'tools/run-dfine-windows-checkpoint-migration-activated-v4.py':'233ab9cbeec2b3f6e8aef50576a6cc7d6c00901ee6f9711294c44de038160461',
    'configs/dfine-windows-checkpoint-migration-v4.json':'fc74906bd6c6d54e7e3756a868a894a6fbfea8a01ef7b0f352e83c3a082d2d37',
    'tests/test_dfine_windows_heartbeat_native_probe.py':'b0e6722380bea8668aa1c3724b202a13b041a3d218be445d3d6119dacd975e8a',
    'tests/test_dfine_windows_heartbeat_fixed_probe.py':'48a9e51f64e72283a0049f8b5f874d29d922f20b192108edcf02f03d56f95cd4'}


def digest(raw):return hashlib.sha256(raw).hexdigest()
def source_module(path,pin,name):
    if pin is None:raise ValueError('dfine_windows_migration_activation_source_not_registered')
    raw=path.read_bytes()
    if len(raw)>512*1024 or digest(raw)!=pin:raise ValueError('dfine_windows_migration_activation_source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def prior_failure_provenance(contract):
    """Retain the actual failed attempt/cost; never reuse or reset its claim."""
    for relative,pin in PREVIOUS_SOURCES.items():contract.bounded_raw(PROJECT/relative,pin,512*1024)
    report=contract.parse(contract.bounded_raw(PREVIOUS_REPORT,PREVIOUS_REPORT_SHA))
    leaf=report.get('migration-failure.json',{}).get('value',{})
    elapsed=report.get('elapsed_wall_seconds')
    contract.require(report.get('job_id')=='00000000-0000-4000-8000-4290c641209c'
        and report.get('state')=='windows_migration_not_qualified' and report.get('overall_verified') is False
        and report.get('cleanup_verified') is True and type(report.get('remaining_processes')) is int
        and report['remaining_processes']==0 and report.get('source_pins_unchanged') is True
        and report.get('parent_source_sha256')==PREVIOUS_SOURCES['tools/run-dfine-windows-checkpoint-migration-v2.py']
        and report.get('registration_sha256')==PREVIOUS_SOURCES['configs/dfine-windows-checkpoint-migration-v2.json']
        and type(elapsed) in (int,float) and math.isfinite(elapsed) and elapsed>0
        and leaf.get('error_code')=='dfine_windows_migration_payload_limit'
        and leaf.get('diagnostic',{}).get('phase')=='whole_runtime_before'
        and all(report.get(flag) is False for flag in ('gpu_used','gpu_queried','training_started','run_ledger_modified')),
        'actual_previous_empty_runtime_failure_required')
    return {'purpose':'retained_failed_windows_migration_attempt_v1','report':{'path':str(PREVIOUS_REPORT),'sha256':PREVIOUS_REPORT_SHA},
        'job_id':report['job_id'],'original_state':report['state'],'original_overall_verified':False,
        'elapsed_wall_seconds':elapsed,'cleanup_verified':True,'remaining_processes':0,
        'failure_phase':leaf['diagnostic']['phase'],'failure_code':leaf['error_code'],'prior_sources':PREVIOUS_SOURCES,
        'original_report_modified':False,'original_claim_reused_or_reset':False}


def prior_monitor_failure_provenance(contract):
    for relative,pin in MONITOR_FAILURE_SOURCES.items():contract.bounded_raw(PROJECT/relative,pin,512*1024)
    report=contract.parse(contract.bounded_raw(MONITOR_FAILURE_REPORT,MONITOR_FAILURE_SHA))
    failure=report.get('migration-failure.json',{}).get('value',{});elapsed=report.get('elapsed_wall_seconds')
    contract.require(report.get('job_id')=='00000000-0000-4000-8000-3c5fa2b60825'
        and report.get('overall_verified') is False and report.get('cleanup_verified') is True
        and type(report.get('remaining_processes')) is int and report['remaining_processes']==0
        and report.get('source_pins_unchanged') is True and type(elapsed) in (int,float) and math.isfinite(elapsed) and elapsed>0
        and report.get('parent_source_sha256')==MONITOR_FAILURE_SOURCES['tools/run-dfine-windows-checkpoint-migration-v3.py']
        and failure.get('error_code')=='dfine_windows_migration_monitor_stall'
        and failure.get('diagnostic',{}).get('phase')=='whole_runtime_before','actual_previous_monitor_failure_required')
    return {'report':{'path':str(MONITOR_FAILURE_REPORT),'sha256':MONITOR_FAILURE_SHA},'job_id':report['job_id'],
        'elapsed_wall_seconds':elapsed,'original_overall_verified':False,'cleanup_verified':True,'remaining_processes':0,
        'failure_code':failure['error_code'],'prior_sources':MONITOR_FAILURE_SOURCES,'underlying_io_cause_proven':False,
        'original_report_modified':False,'original_claim_reused_or_reset':False}


def control_probe_provenance(contract):
    for relative,pin in CONTROL_PREDECESSOR_SOURCES.items():contract.bounded_raw(PROJECT/relative,pin,512*1024)
    failed=contract.parse(contract.bounded_raw(CONTROL_FAILURE_REPORT,CONTROL_FAILURE_SHA))
    observed=contract.parse(contract.bounded_raw(NATIVE_PROBE,NATIVE_PROBE_SHA))
    fixed=contract.parse(contract.bounded_raw(FIXED_PROBE,FIXED_PROBE_SHA));elapsed=failed.get('elapsed_wall_seconds')
    contract.require(failed.get('overall_verified') is False and failed.get('parent_error_type')=='PermissionError'
        and failed.get('cleanup_verified') is True and type(failed.get('remaining_processes')) is int and failed['remaining_processes']==0
        and failed.get('source_pins_unchanged') is True and type(elapsed) in (int,float) and math.isfinite(elapsed) and elapsed>0,
        'actual_previous_control_failure_required')
    contract.require(observed.get('permission_error_observed') is True and observed.get('post_close_publish_succeeded') is True
        and observed.get('all_own_threads_joined') is True and any(e.get('winerror')==5 and e.get('writer_phase')=='atomic_replace'
            for e in observed.get('errors',[])) and fixed.get('all_own_threads_joined') is True and fixed.get('unexpected_errors')==[]
        and fixed.get('original_probe_report_sha256')==NATIVE_PROBE_SHA
        and fixed.get('control_publisher_sha256')==contract.FROZEN_SOURCES['mnc_harness/dfine_windows_control_publish.py']
        and fixed.get('source_sha256')==CONTROL_PREDECESSOR_SOURCES['tests/test_dfine_windows_heartbeat_fixed_probe.py'],
        'actual_fixed_native_control_probe_required')
    cases=fixed.get('cases');contract.require(type(cases) is list and len(cases)==2,'actual_native_cases_required')
    released,held=cases;publication=released.get('publication',{})
    contract.require(released.get('success') is True and publication.get('atomic_publish_succeeded') is True
        and type(publication.get('elapsed_seconds')) in (int,float) and 0<=publication['elapsed_seconds']<=.5
        and publication.get('retries',0)>=1 and set(publication.get('retry_winerrors',[]))=={5}
        and released.get('published_bytes_sha256')==released.get('prepared_bytes_sha256')
        and held.get('success') is False and held.get('error_code')=='dfine_windows_migration_control_publish_budget_exhausted'
        and held.get('published_sequence')==released.get('published_sequence')==2,'actual_release_and_budget_boundary_required')
    return {'prior_failure':{'path':str(CONTROL_FAILURE_REPORT),'sha256':CONTROL_FAILURE_SHA,'elapsed_wall_seconds':elapsed,
            'original_overall_verified':False,'cleanup_verified':True,'remaining_processes':0,'original_claim_reused_or_reset':False},
        'native_observation':{'path':str(NATIVE_PROBE),'sha256':NATIVE_PROBE_SHA},
        'fixed_native_probe':{'path':str(FIXED_PROBE),'sha256':FIXED_PROBE_SHA},
        'prior_sources':CONTROL_PREDECESSOR_SOURCES,'probe_is_native_job_or_admission_proof':False,
        'original_v4_failure_cause_proven_by_this_probe':False}


def core_parent(*,registered=True):
    if registered and REGISTRATION_SHA is None:raise ValueError('dfine_windows_migration_activation_registration_pending')
    contract=source_module(CONTRACT,CONTRACT_SHA,'_fixed_activated_windows_migration_contract')
    if registered:
        prior_failure_provenance(contract)
        prior_monitor_failure_provenance(contract)
        control_probe_provenance(contract)
        registration=contract.parse(contract.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536))
        proof=contract.parse(contract.bounded_raw(TRANSFER_ROOT_PROOF,TRANSFER_ROOT_PROOF_SHA,65536))
        contract.require(proof.get('purpose')=='root_frozen_transfer_v3_validation' and proof.get('frozen_validator_passed') is True
            and proof.get('report_sha256')==registration.get('transfer_report',{}).get('sha256')
            and proof.get('validator_parent_sha256')==registration.get('sources',{}).get('transfer_parent',{}).get('sha256')
            and proof.get('source_pins_unchanged') is True and proof.get('ssh_connection_closed') is True
            and proof.get('cleanup_verified') is True and type(proof.get('remaining_processes')) is int and proof['remaining_processes']==0
            and proof.get('checkpoint_deserialized') is False and proof.get('gpu_used') is False
            and proof.get('migration_authorized_by_this_proof') is False,'actual_root_transfer_qualification_required')
    parent=source_module(CORE_PARENT,CORE_PARENT_SHA,'_fixed_activated_windows_migration_parent')
    contract.bounded_raw(Path(parent.c.__file__),CONTRACT_SHA,512*1024)
    if parent.REGISTRATION!=REGISTRATION or parent.REGISTRATION_SHA is not None:
        raise ValueError('dfine_windows_migration_activation_closed_parent_changed')
    parent.REGISTRATION_SHA=REGISTRATION_SHA
    return parent


def activation_provenance(parent):
    parent.c.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536)
    return {'purpose':'reviewed_fixed_windows_migration_v5_activation_v1','entrypoint':str(Path(__file__).resolve()),
        'entrypoint_sha256':digest(parent.c.bounded_raw(__file__,limit=512*1024)),
        'core_parent':{'path':str(CORE_PARENT),'sha256':CORE_PARENT_SHA},'contract':{'path':str(CONTRACT),'sha256':CONTRACT_SHA},
        'registration':{'path':str(REGISTRATION),'sha256':REGISTRATION_SHA},
        'transfer_root_qualification':{'path':str(TRANSFER_ROOT_PROOF),'sha256':TRANSFER_ROOT_PROOF_SHA},
        'prior_failed_attempt':prior_failure_provenance(parent.c),
        'prior_monitor_failure':prior_monitor_failure_provenance(parent.c),
        'control_publication_prerequisites':control_probe_provenance(parent.c),
        'closed_core_parent_bytes_modified':False,'plan_or_model_or_rng_or_limits_changed':False}


def prepare():
    parent=core_parent();context=parent.prepare();context['activation_provenance']=activation_provenance(parent);return context


def validate_success(report, *, context):
    parent=core_parent();expected=activation_provenance(parent)
    parent.c.require(context.get('activation_provenance')==expected and report.get('activation_provenance')==expected,
        'actual_activation_provenance_required')
    return parent.validate_success(report,context=context)


def execute():
    parent=core_parent();activation=activation_provenance(parent);original_write=parent.write
    def retained_write(path,value):
        if Path(path).parent==parent.QA and type(value) is dict and 'job_id' in value:
            parent.c.require(activation_provenance(parent)==activation,'activation_source_changed_during_operation')
            value={**value,'activation_provenance':activation}
        return original_write(path,value)
    parent.write=retained_write
    return parent.execute()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group()
    group.add_argument('--execute',action='store_true');group.add_argument('--inspect-plan',action='store_true');args=parser.parse_args(argv)
    if not args.execute and not args.inspect_plan:print(json.dumps({'state':'not_executed','torch_imported':False,'gpu_used':False,'network_used':False}));return 0
    try:result=execute() if args.execute else core_parent(registered=False).inspect_plan()
    except BaseException as error:
        diagnostic=None
        try:diagnostic=source_module(CORE_PARENT,CORE_PARENT_SHA,'_fixed_control_error_diagnostic').parent_error_diagnostic(error)
        except Exception:pass
        print(json.dumps({'state':'not_started_or_interrupted','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_migration_[a-z0-9_]+',str(error)) else None,
            'diagnostic':diagnostic}));return 2
    print(json.dumps(result,ensure_ascii=False));return 0 if not args.execute or result['overall_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
