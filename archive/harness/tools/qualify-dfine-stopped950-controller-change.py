"""Recover retained CPU950 evidence after the recorded controller source edit.

Metadata replay only. No native queries, checkpoint/runtime rehash, Torch,
worker execution, owner writes, or changes to the original failed records.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,sys,time
from copy import deepcopy
from pathlib import Path
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_training_contract_v9 as c

JOB='00000000-0000-4000-8000-180df40e1952'
DIR='qa-output/dfine-windows-v9-stopped-checkpoint-audit-v1'
OLD_SHA='59c5e4cad7e7c82c03af9b018c5d15bb7e313cc71a99229d07f476693b808fdf'
CHANGED_SHA='fc673890c2aef373e0a191b64b2fa7e531b08d19e8a0dd52d9f6abc19cabac88'
ENTRY='tools/run-dfine-windows-v9-stopped-checkpoint-audit.py'
CAPTURE={'path':DIR+'/source-captures/'+OLD_SHA+'.py','sha256':OLD_SHA}
CHANGED={'path':DIR+'/source-captures/'+CHANGED_SHA+'.py','sha256':CHANGED_SHA}
CPU={'path':'qa-output/dfine-windows-training-v9/'+JOB+'.json','sha256':'e5f5ec77301a8cbe96b534032cc7a03b9b9d1a81a6aaeb4426e0757b555409dc'}
OUTER={'path':DIR+'/'+JOB+'.json','sha256':'57dff60337329031274ee2419b1e3577b2b690c202ab4150730956e6a4f6fb1e'}
LAUNCH={'path':DIR+'/root-controller-launch.json','sha256':'42af7522605d8f2aaf1d9a87ffd04bcfd6734cf9fc67b671c7e94a2821b388c6'}
REGISTRY={'path':DIR+'/source-captures/registry28-retained.json','sha256':'93b5dae7153a9f31fd061370fe8547aeeee40c69fe6f7c620e504a30aaa24528'}
SIGNATURE='bc8b545dab71f5842787599eaab03284c4950dc1d225254c284ac3715dae2bee'
CLAIM={'path':'runtime/dfine-windows-v9-stopped-checkpoint-audit-v1/'+SIGNATURE+'.claim.json','sha256':'614aea66a0972f054d51a0d87baae92f155f4c7e8b73a94705aad5e7c647d8fd'}


def read(pin):
    metadata=c.load(PROJECT/c.MIGRATION['contract'][0],c.MIGRATION['contract'][1],'_stopped950_metadata_reader')
    return metadata.bounded_raw(PROJECT/pin['path'],pin['sha256'],16*1024**2)


def original_module(raw):
    value=ModuleType('_retained_59c_CPU950_verifier');value.__file__=str(PROJECT/ENTRY);sys.modules[value.__name__]=value
    exec(compile(raw,value.__file__,'exec'),value.__dict__);return value


def controller_delta(before_raw,after_raw):
    """Only the three recorded audit_source provenance additions are allowed."""
    before=ast.parse(before_raw);after=ast.parse(after_raw);counts={'prepare_return':0,'report_dict':0,'validation':0,'diagnostic':0}
    for function in (n for n in after.body if isinstance(n,ast.FunctionDef)):
        if function.name=='prepare':
            node=next(n for n in function.body if isinstance(n,ast.Return));value=node.value
            for i,key in reversed(list(enumerate(value.keys))):
                if isinstance(key,ast.Constant) and key.value=='audit_source':
                    expected=ast.parse("{'entry':{'path':Path(__file__).resolve().relative_to(PROJECT).as_posix(),"
                        "'sha256':base['source_pins'][str(Path(__file__).resolve())]},"
                        "'frozen_native_execution_parent':{'path':PARENT[0],'sha256':PARENT[1]}}",mode='eval').body
                    c.require(ast.dump(value.values[i],include_attributes=False)==ast.dump(expected,include_attributes=False),
                        'changed_return_provenance_shape')
                    del value.keys[i];del value.values[i];counts['prepare_return']+=1
        elif function.name=='execute':
            for node in ast.walk(function):
                if isinstance(node,ast.Dict):
                    for i,key in reversed(list(enumerate(node.keys))):
                        if isinstance(key,ast.Constant) and key.value=='audit_source':
                            c.require(ast.unparse(node.values[i])=="context['audit_source']",'changed_report_provenance_shape')
                            del node.keys[i];del node.values[i];counts['report_dict']+=1
        elif function.name=='validate_success':
            call=next(n.value for n in function.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
                and ast.unparse(n.value.func)=='c.require')
            for i,node in reversed(list(enumerate(call.args[0].values))):
                if ast.unparse(node)=="report.get('audit_source') == context['audit_source']":
                    del call.args[0].values[i];counts['validation']+=1
            c.require(call.args[-1].value=='original_failure_cost_and_actual_wrapper_source_required','changed_diagnostic_shape')
            call.args[-1]=ast.Constant('original_failure_and_cost_history_required');counts['diagnostic']+=1
    c.require(all(v==1 for v in counts.values()) and ast.dump(before,include_attributes=False)==ast.dump(after,include_attributes=False),
        'controller_change_exceeds_three_provenance_hunks')
    return {'AST_only_three_audit_source_provenance_hunks':True,'worker_owner_resource_or_execution_body_changed':False}


def source_authority(registry,claim,launch,source_pins,CPU_stage):
    signature=c.fingerprint({'purpose':'single_stopped950_CPU_audit','source_pins':source_pins})
    c.require(signature==SIGNATURE and claim.get('signature')==signature and claim.get('job_id')==JOB
        and launch.get('entry_sha256')==OLD_SHA and launch.get('model_or_GPU_or_TRAIN_rerun') is False,
        'actual_59c_launch_and_original_claim_required')
    c.require(registry.get('revision')==28 and registry.get('selected_backend')=='windows_cuda'
        and registry.get('active')=={'attempt_id':JOB,'backend':'windows_cuda','parent_source_sha256':OLD_SHA,'registration_sha256':SIGNATURE}
        and registry.get('latest',{}).get('updates')==800 and registry['latest'].get('payload_sha256')==c.ORIGIN_PAYLOAD,
        'exact_retained_59c_active_CPU_owner_required')
    parent=CPU_stage.get('parent_guard',{}).get('header',{}).get('parent',{})
    c.require(type(launch.get('pid')) is int and launch['pid']==parent.get('pid')
        and type(launch.get('process_created_filetime')) is int
        and launch['process_created_filetime']==parent.get('process_created_filetime'),
        'CPU_stage_must_belong_to_exact_launched_controller')


def qualify():
    started=time.monotonic();before_raw=read(CAPTURE);after_raw=read(CHANGED)
    c.require(c.digest(before_raw)==OLD_SHA and c.digest(after_raw)==CHANGED_SHA,'exact_source_captures_required')
    delta=controller_delta(before_raw,after_raw);c.require(c.digest(PROJECT.joinpath(ENTRY).read_bytes())==CHANGED_SHA,
        'current_controller_must_match_recorded_change')
    old=original_module(before_raw);parent=c.load(PROJECT/old.PARENT[0],old.PARENT[1],'_fixed_actual_V9_parent_for_950_replay')
    base=parent.prepare();parent.unchanged(base)
    records={name:base['mc'].parse(read(pin)) for name,pin in
        (('gpu',old.FAILED_GPU),('attempt',old.FAILED_ATTEMPT),('ledger',old.LEDGER),('cleanup',old.ROOT_CLEANUP),
         ('pointer',old.POINTER),('CPU',CPU),('outer',OUTER),('registry',REGISTRY),('claim',CLAIM),('launch',LAUNCH))}
    gpu=records['gpu'];c.native(gpu,gpu=True);c.validate_stage_parent_guard(gpu,gpu['failure.json']['value'],base['registration'])
    c.validate_stage_publication(gpu,base['registration'])
    c.require(gpu.get('job_id')==old.GPU_JOB and gpu.get('exit_code')==1 and gpu.get('result.json') is None
        and records['attempt'].get('state')=='not_qualified' and records['ledger'].get('state')=='blocked'
        and records['ledger']['attempts'][-1]['report']['sha256']==old.FAILED_ATTEMPT['sha256'],
        'unchanged_original_GPU_failure_and_history_required')
    pointer=records['pointer'];commit_path=old.SELECTED/pointer['commit']['path']
    commit=base['mc'].parse(base['mc'].bounded_raw(commit_path,pointer['commit']['sha256'],65536))
    receipt_path=old.SELECTED/commit['receipt']['path'];receipt=base['mc'].parse(base['mc'].bounded_raw(receipt_path,commit['receipt']['sha256'],65536))
    c.require(all(receipt.get(k)==v and (commit.get(k)==v or k in ('sha256','bytes')) for k,v in old.EXPECTED.items())
        and commit['payload']['sha256']==old.EXPECTED['sha256'] and commit['payload']['bytes']==old.EXPECTED['bytes']
        and receipt.get('binding')==base['binding'] and commit.get('publication_source_sha256')==c.IO_SHA,
        'same_actual950_publication_metadata_required')
    pins=deepcopy(base['source_pins'])
    for pin in (old.FAILED_GPU,old.FAILED_ATTEMPT,old.LEDGER,old.ROOT_CLEANUP,old.POINTER):pins[str(PROJECT/pin['path'])]=pin['sha256']
    pins.update({str(commit_path):pointer['commit']['sha256'],str(receipt_path):commit['receipt']['sha256'],
        str(PROJECT/ENTRY):OLD_SHA,str(PROJECT/old.EVALUATION[0]):old.EVALUATION[1]})
    c.require(len(pins)==104,'original104_source_closure_required')
    for path,pin in pins.items():
        if Path(path)==PROJECT/ENTRY:
            c.require(pin==OLD_SHA,'only_recorded_controller_is_exception')
        else:base['mc'].bounded_raw(path,pin,16*1024**2)
    source_authority(records['registry'],records['claim'],records['launch'],pins,records['CPU'])
    outer=records['outer'];c.require(outer.get('state')=='CPU_audit_not_qualified' and outer.get('error_type')=='ValueError'
        and outer.get('job_id')==JOB and outer.get('cleanup_verified') is None
        and outer.get('CPU_report')=={'path':str(PROJECT/CPU['path']),'sha256':CPU['sha256']}
        and outer.get('original_failure_rewritten') is False and outer.get('new_GPU_or_TRAIN_execution') is False,
        'original_failed_outer_record_and_cost_retained')
    context={'base':base,'io':base['io'],'evaluation':c.load(PROJECT/old.EVALUATION[0],old.EVALUATION[1],'_frozen_native_CPU_stage_validator'),
        'source_commit':commit,'source_receipt':receipt,'gpu_commit_sha256':pointer['commit']['sha256']}
    durable=old.validate_cpu(records['CPU'],context=context)
    c.require(records['CPU']['job_id']==JOB and c.finite(outer.get('elapsed_wall_seconds'))
        and outer['elapsed_wall_seconds']>=records['CPU']['elapsed_wall_seconds']>0,'actual_reserved_CPU_and_inclusive_cost_required')
    return {'schema_version':1,'state':'stopped950_CPU_artifact_recovered_after_controller_source_change',
        'durable_checkpoint':durable,'cleanup_verified':True,'CPU_report':CPU,'original_failed_outer_report':OUTER,
        'original_GPU_failure':old.FAILED_GPU,'original_TRAIN_attempt':old.FAILED_ATTEMPT,'original_TRAIN_ledger':old.LEDGER,
        'original_claim':CLAIM,'original_owner_snapshot':REGISTRY,'original_launch':LAUNCH,
        'source_captures':{'executed':CAPTURE,'changed':CHANGED},'recorded_source_edit_at':'2026-10-16T14:55:14.343915+00:00',
        'controller_source_changed_during_execution':True,'original_source_pins_unchanged_claimed':False,
        'unchanged_except_recorded_controller':{'verified_pins':103,'original_pin_count':104,**delta},
        'actual_CPU_stage_elapsed_seconds':records['CPU']['elapsed_wall_seconds'],
        'original_outer_elapsed_seconds_including_CPU_stage':outer['elapsed_wall_seconds'],
        'CPU_cost_must_not_be_added_again_to_inclusive_outer_cost':True,
        'metadata_replay_elapsed_seconds':time.monotonic()-started,'new_GPU_TRAIN_CPUworker_or_runtime_rehash':False,
        'original_reports_claim_ledger_or_owner_written':False,'original_failures_rewritten':False,
        'training_resume_authorized':False,'new_profile_and_backend_publication_required':True,'performance_qualified':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write-report',action='store_true');args=parser.parse_args(argv)
    if not args.write_report:print(json.dumps({'state':'not_executed','model_or_CPUworker_used':False}));return 0
    try:
        value=qualify();path=PROJECT/DIR/(JOB+'-controller-change-qualified.json');raw=c.canonical(value)
        with path.open('xb') as stream:stream.write(raw)
    except BaseException as error:print(json.dumps({'state':'metadata_recovery_held','error_type':type(error).__name__}));return 1
    print(json.dumps({'state':value['state'],'report':{'path':str(path),'sha256':c.digest(raw)},'updates':950,
        'metadata_replay_seconds':value['metadata_replay_elapsed_seconds'],'new_CPU_or_GPU_execution':False}));return 0


if __name__=='__main__':raise SystemExit(main())
