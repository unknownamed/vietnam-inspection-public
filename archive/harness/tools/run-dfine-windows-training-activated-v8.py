"""Reviewed fixed activation for Windows same-run TRAIN. Default closed.

Only the immutable local source registration supplies the closed core's
registration SHA. Original A5, I/O, Job, locks, source checks and ledger code
remain compiled from the exact reviewed bytes. No override CLI is provided.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from types import ModuleType
from uuid import UUID

PROJECT=Path(__file__).resolve().parents[1]
CORE_PARENT=PROJECT/'tools/run-dfine-windows-training-v8.py'
CORE_PARENT_SHA='470026c071f455a07e39eeedfc1284251d1774cd7a30ee90eb3bd3684d5c3f75'
CONTRACT=PROJECT/'mnc_harness/dfine_windows_training_contract_v8.py'
CONTRACT_SHA='e5feda9ee38b90988e7443507e70ab5030198c1bf8d1c67e15c15634d4488c82'
CORE_REGISTRATION=PROJECT/'configs/dfine-windows-training-v8.json'
REGISTRATION=PROJECT/'configs/dfine-windows-training-activation-v8.json'
REGISTRATION_SHA='81a255b2a947b10e2e3b5e45974494fc7a1f64cac7c85f421510251787c2687e'


def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(value,code):
    if value is not True:raise ValueError('dfine_windows_train_activation_'+code)


def source_module(path,pin,name):
    raw=path.read_bytes()
    require(len(raw)<=512*1024 and digest(raw)==pin,'source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def core_parent():
    require(type(REGISTRATION_SHA) is str and re.fullmatch('[0-9a-f]{64}',REGISTRATION_SHA) is not None,
        'registration_pending')
    contract=source_module(CONTRACT,CONTRACT_SHA,'_fixed_activated_windows_training_contract')
    registration=contract.load(PROJECT/contract.MIGRATION['contract'][0],contract.MIGRATION['contract'][1],
        '_fixed_activated_windows_training_metadata')
    value=registration.parse(registration.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536))
    require(type(value) is dict and set(value)=={'schema_version','purpose','review_ref','core_parent','core_registration'}
        and type(value.get('schema_version')) is int and value['schema_version']==1
        and value.get('purpose')=='reviewed_fixed_windows_same_run_training_activation_v1'
        and type(value.get('review_ref')) is str and value['review_ref'].startswith('repository:')
        and value.get('core_parent')=={'path':'tools/run-dfine-windows-training-v8.py','sha256':CORE_PARENT_SHA}
        and type(value.get('core_registration')) is dict and set(value['core_registration'])=={'path','sha256'}
        and value['core_registration']['path']=='configs/dfine-windows-training-v8.json'
        and contract.sha(value['core_registration']['sha256']),'fixed_registration_required')
    registration.bounded_raw(CORE_REGISTRATION,value['core_registration']['sha256'],65536)
    parent=source_module(CORE_PARENT,CORE_PARENT_SHA,'_fixed_activated_windows_training_parent')
    registration.bounded_raw(Path(parent.c.__file__),CONTRACT_SHA,512*1024)
    require(parent.REGISTRATION==CORE_REGISTRATION and parent.REGISTRATION_SHA is None,'closed_core_parent_changed')
    parent.REGISTRATION_SHA=value['core_registration']['sha256']
    return parent


def activation_provenance(parent):
    parent.c.load(PROJECT/parent.c.MIGRATION['contract'][0],parent.c.MIGRATION['contract'][1],
        '_fixed_training_activation_metadata').bounded_raw(REGISTRATION,REGISTRATION_SHA,65536)
    path=Path(__file__).resolve()
    raw=path.read_bytes();require(len(raw)<=512*1024,'bounded_entrypoint_required')
    return {'purpose':'reviewed_fixed_windows_same_run_training_activation_v1','entrypoint':str(path),
        'entrypoint_sha256':digest(raw),'core_parent':{'path':str(CORE_PARENT),'sha256':CORE_PARENT_SHA},
        'contract':{'path':str(CONTRACT),'sha256':CONTRACT_SHA},
        'activation_registration':{'path':str(REGISTRATION),'sha256':REGISTRATION_SHA},
        'core_registration':{'path':str(CORE_REGISTRATION),'sha256':parent.REGISTRATION_SHA},
        'closed_core_parent_bytes_modified':False,'activation_changes_registered_core_limits_or_math':False,
        'resource_observation_only_successor':False,'local_measurement_pilot_policy_successor':False,
        'normal_continuation_successor':True,'suspended_setup_baseline_ordering_successor':True,
        'retained_V7_startup_gap_failure':parent.c.STARTUP_GAP_RECOVERY,'normal_policy':parent.c.NORMAL_POLICY,
        'separate_stopped_checkpoint_cpu_recovery_required':True,
        'local_resource_profile_trial':{'job_memory_max_bytes':12*1024**3,'prior_job_memory_max_bytes':8*1024**3,
            'prior_cap_reached_or_oom_cause_proven':False,'model_math_or_rng_changed':False}}


def prepare():
    parent=core_parent();context=parent.prepare()
    context['training_activation_provenance']=activation_provenance(parent)
    return context


def validate_success(report,*,context):
    """Read-only replay of the exact retained attempt and its two own stages."""
    parent=core_parent();expected=activation_provenance(parent)
    require(context.get('training_activation_provenance')==expected
        and report.get('training_activation_provenance')==expected,'actual_activation_provenance_required')
    parent.unchanged(context);c=parent.c;mc=context['mc']
    attempt=report.get('attempt_id')
    require(type(attempt) is str and str(UUID(attempt))==attempt,'canonical_attempt_required')
    path=parent.QA/(attempt+'-attempt.json');raw=mc.bounded_raw(path)
    require(mc.parse(raw)==report,'original_attempt_bytes_changed')
    # ledger() replays the complete original-history anchor and every retained
    # resume/cost/proof link. It never initializes, reserves or writes a file.
    ledger=parent.ledger(context)
    pin={'path':str(path),'sha256':digest(raw)}
    require(any(row.get('report')==pin for row in ledger['attempts']),'retained_attempt_required')
    proof=c.classify(report,registration_value=context['registration'],initial_resume=report['initial_resume'],io=context['io'])
    require(report.get('qualification')==proof and report.get('state')==proof['state'],'actual_core_qualification_required')
    for name in ('gpu','audit'):
        stage=report[name+'_stage'];stage_pin=report[name+'_report']
        require(stage_pin['path']==str(parent.QA/(stage['job_id']+'.json')),'exact_owned_stage_report_required')
        observed=mc.parse(mc.bounded_raw(stage_pin['path'],stage_pin['sha256']))
        require(c.canonical(observed)==c.canonical({**stage,'training_activation_provenance':expected}),
            'original_stage_provenance_changed')
    return {**proof,'activation_provenance':expected,'original_attempt_report':pin,
        'training_run_id':c.RUN,'retained_ledger_sha256':digest(mc.bounded_raw(parent.ROOT/'run.json')),
        'original_lab_history':context['original_history']}


def execute(continuous=False):
    parent=core_parent();activation=activation_provenance(parent);original_write=parent.write
    original_prepare=parent.prepare
    def with_provenance():
        context=original_prepare();context['training_activation_provenance']=activation;return context
    def retained_write(path,value,**kwargs):
        if Path(path).parent==parent.QA and type(value) is dict and ('job_id' in value or 'attempt_id' in value):
            require(activation_provenance(parent)==activation,'activation_source_changed_during_operation')
            value={**value,'training_activation_provenance':activation}
        return original_write(path,value,**kwargs)
    parent.write=retained_write
    parent.prepare=with_provenance
    return parent.execute(continuous)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--continue-until-complete',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:value=execute(args.continue_until_complete)
    except BaseException as error:
        diagnostic=None
        try:diagnostic=source_module(CORE_PARENT,CORE_PARENT_SHA,'_fixed_training_error_diagnostic').parent_error_diagnostic(error)
        except Exception:pass
        print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_train_[a-z0-9_]+',str(error)) else None,
            'parent_error_diagnostic':diagnostic}));return 2
    print(json.dumps(value));return 0 if value['state'] in ('paused','completed','already_completed','waiting_resources','pilot_already_finished') else 2


if __name__=='__main__':raise SystemExit(main())
