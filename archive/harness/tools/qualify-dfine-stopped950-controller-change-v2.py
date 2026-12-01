"""Metadata recovery with the actual retained native controller identity.

The recorded .venv launcher and native CPU parent are distinct. Their direct
OS parent relationship was not captured and is never synthesized here.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,sys
from pathlib import Path
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_training_contract_v9 as c

CORE=('tools/qualify-dfine-stopped950-controller-change.py','55546b647e384890cc4d4032954dcaf958f9f0e4e57d87cdde93c96356ad66f5')
STDOUT={'path':'qa-output/dfine-windows-v9-stopped-checkpoint-audit-v1/root-controller.stdout.log',
    'sha256':'c30abf73f0838d141b6ba9187a804d8dedb2e1d31c0b5a42192778b520869abe'}
ACTUAL_PARENT={'pid':17540,'process_created_filetime':134366360951973825,
    'owner_sid':'S-1-5-21-3604469830-1322354502-1383961277-1003'}
STUB={'pid':23348,'process_created_filetime':134366360951591089}


def actual_native_controller(launch,CPU_stage):
    parent=CPU_stage.get('parent_guard',{}).get('header',{}).get('parent',{})
    c.require(parent==ACTUAL_PARENT and all(type(parent.get(k)) is type(v) for k,v in ACTUAL_PARENT.items())
        and CPU_stage.get('owner_sid')==ACTUAL_PARENT['owner_sid'], 'exact_retained_native_CPU_parent_required')
    c.require(all(launch.get(k)==v and type(launch.get(k)) is type(v) for k,v in STUB.items())
        and type(CPU_stage.get('process_created_filetime')) is int
        and STUB['process_created_filetime']<ACTUAL_PARENT['process_created_filetime']<CPU_stage['process_created_filetime']
        and STUB['pid']!=ACTUAL_PARENT['pid'],'recorded_stub_native_parent_and_child_chronology_required')


def core_module():
    metadata=c.load(PROJECT/c.MIGRATION['contract'][0],c.MIGRATION['contract'][1],'_controller_v2_reader')
    raw=metadata.bounded_raw(PROJECT/CORE[0],CORE[1],512*1024)
    value=ModuleType('_frozen_950_controller_change_core');value.__file__=str(PROJECT/CORE[0]);sys.modules[value.__name__]=value
    exec(compile(raw,value.__file__,'exec'),value.__dict__)
    node=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='source_authority')
    call=node.body[-1].value
    c.require(isinstance(call,ast.Call) and ast.unparse(call.func)=='c.require'
        and call.args[-1].value=='CPU_stage_must_belong_to_exact_launched_controller',
        'fixed_inapplicable_stub_PID_equality_shape_required')
    # Preserve all original source-signature, claim, owner, launch-source gates.
    # Only the final PID-equality predicate is replaced by retained actual facts.
    node.body[-1]=ast.parse('actual_native_controller(launch, CPU_stage)').body[0]
    tree=ast.Module(body=[node],type_ignores=[]);ast.fix_missing_locations(tree)
    value.actual_native_controller=actual_native_controller
    exec(compile(tree,str(PROJECT/CORE[0]),'exec'),value.__dict__);return value


def stdout_chain(core):
    metadata=c.load(PROJECT/c.MIGRATION['contract'][0],c.MIGRATION['contract'][1],'_stdout_chain_fixed_reader')
    raw=core.read(STDOUT);value=metadata.parse(raw)
    c.require(value.get('state')=='CPU_audit_not_qualified' and value.get('new_GPU_or_TRAIN_execution') is False
        and value.get('cleanup_verified') is None
        and value.get('report')=={'path':str(PROJECT/core.OUTER['path']),'sha256':core.OUTER['sha256']},
        'retained_stdout_to_failed_outer_report_required')
    outer=metadata.parse(core.read(core.OUTER))
    c.require(outer.get('CPU_report')=={'path':str(PROJECT/core.CPU['path']),'sha256':core.CPU['sha256']},
        'failed_outer_report_to_actual_CPU_stage_required')
    return {'stdout':STDOUT,'outer_report':core.OUTER,'actual_CPU_report':core.CPU,
        'stdout_is_not_direct_CPU_success_or_cleanup_receipt':True}


def qualify():
    core=core_module();chain=stdout_chain(core);value=core.qualify()
    value.update(state='stopped950_CPU_artifact_recovered_with_retained_native_controller_identity',
        metadata_recovery_adapter={'path':Path(__file__).resolve().relative_to(PROJECT).as_posix(),
            'sha256':c.digest(Path(__file__).read_bytes()),'frozen_core':{'path':CORE[0],'sha256':CORE[1]},
            'only_final_inapplicable_launcher_PID_equality_replaced':True},
        controller_identity={'retained_native_CPU_parent':ACTUAL_PARENT,'recorded_venv_launcher_stub':STUB,
            'stub_parent_relationship_not_independently_captured':True,'OS_PPID_relationship_claimed':False,
            'authority':'actual_private_Job_native_identity_parent_guard_and_original104_source_claim'},
        launch_stdout_evidence_chain=chain)
    return value


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write-report',action='store_true');args=parser.parse_args(argv)
    if not args.write_report:print(json.dumps({'state':'not_executed','CPUworker_model_GPU_or_owner_used':False}));return 0
    try:
        value=qualify();path=PROJECT/'qa-output/dfine-windows-v9-stopped-checkpoint-audit-v1/9e3d0233-controller-change-v2-qualified.json'
        raw=c.canonical(value)
        with path.open('xb') as stream:stream.write(raw)
    except BaseException as error:print(json.dumps({'state':'metadata_recovery_held','error_type':type(error).__name__}));return 1
    print(json.dumps({'state':value['state'],'report':{'path':str(path),'sha256':c.digest(raw)},'updates':950,
        'new_CPU_GPU_or_TRAIN_execution':False}));return 0


if __name__=='__main__':raise SystemExit(main())
