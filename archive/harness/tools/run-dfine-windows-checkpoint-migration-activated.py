"""Fixed reviewed activation of the closed Windows migration V2. Default inert.

Only a source-pinned local registration can open execution; no override CLI.
The closed core parent bytes remain unchanged. Activation provenance is added
to each retained parent report without altering its plan, state or history.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
from types import ModuleType
import sys

PROJECT=Path(__file__).resolve().parents[1]
CONTRACT=PROJECT/'mnc_harness/dfine_windows_checkpoint_migration_v2.py'
CONTRACT_SHA='dac68b9eaea5d2e389871954aa2510501478ad58b7e8ebbdbcba305551d5df27'
CORE_PARENT=PROJECT/'tools/run-dfine-windows-checkpoint-migration-v2.py'
CORE_PARENT_SHA='ca381609ef6a17903c28a81184cb5973cddd8b3b54c49169f43ae37bc77474ce'
REGISTRATION=PROJECT/'configs/dfine-windows-checkpoint-migration-v2.json'
REGISTRATION_SHA='a06f44fc4876bbee6f11e7676ae871efb81da6366cc0db7dbd4493542d913c46'
TRANSFER_ROOT_PROOF=PROJECT/'qa-output/dfine-checkpoint-transfer-450-v3/00000000-0000-4000-8000-bb665f175960-root-validation.json'
TRANSFER_ROOT_PROOF_SHA='bbb84ae42915a7eb96d5362e7c8a440ed9eec4d831fd2e75fb39f5ae299a150c'


def digest(raw):return hashlib.sha256(raw).hexdigest()
def source_module(path,pin,name):
    if pin is None:raise ValueError('dfine_windows_migration_activation_source_not_registered')
    raw=path.read_bytes()
    if len(raw)>512*1024 or digest(raw)!=pin:raise ValueError('dfine_windows_migration_activation_source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def core_parent(*,registered=True):
    if registered and REGISTRATION_SHA is None:raise ValueError('dfine_windows_migration_activation_registration_pending')
    contract=source_module(CONTRACT,CONTRACT_SHA,'_fixed_activated_windows_migration_contract')
    if registered:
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
    return {'purpose':'reviewed_fixed_windows_migration_v2_activation_v1','entrypoint':str(Path(__file__).resolve()),
        'entrypoint_sha256':digest(parent.c.bounded_raw(__file__,limit=512*1024)),
        'core_parent':{'path':str(CORE_PARENT),'sha256':CORE_PARENT_SHA},'contract':{'path':str(CONTRACT),'sha256':CONTRACT_SHA},
        'registration':{'path':str(REGISTRATION),'sha256':REGISTRATION_SHA},
        'transfer_root_qualification':{'path':str(TRANSFER_ROOT_PROOF),'sha256':TRANSFER_ROOT_PROOF_SHA},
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
        print(json.dumps({'state':'not_started_or_interrupted','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_migration_[a-z0-9_]+',str(error)) else None}));return 2
    print(json.dumps(result,ensure_ascii=False));return 0 if not args.execute or result['overall_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
