"""One CPU-only audit of the stopped V9 immutable950; never rerun GPU/TRAIN.

The original failed attempt, one-row journal and cost remain unchanged. Frozen
V9 postexit worker/native guards audit the full payload, runtime and inputs.
"""
from __future__ import annotations
import argparse,json,os,sys,time
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_training_contract_v9 as c

PARENT=('tools/run-dfine-windows-training-v9.py','2b7e12a55d5f19b22d9d313d0a1bec817188cebee4c9c5c0d420af22c4d9a56b')
EVALUATION=('mnc_harness/dfine_windows_evaluation_v2.py','bc3f6d41308f8144d54cf5a2121aca7ca47b1d91a02170d660b3cf46bb97cc9e')
FAILED_GPU={'path':'qa-output/dfine-windows-training-v9/00000000-0000-4000-8000-92490ceb2959.json','sha256':'8051efb66e0f8547a14e0216199c1e4fba9384214e603c8ecd55af7b6ac73bd9'}
FAILED_ATTEMPT={'path':'qa-output/dfine-windows-training-v9/00000000-0000-4000-8000-97575907ed76-attempt.json','sha256':'44d3b53e4106ac31a04fc8a6af8f94cb530360c4faa5674ffd8121396f98de0e'}
LEDGER={'path':'runtime/dfine-windows-lab-return-training-v1/run.json','sha256':'2441cfac4c7e50638251944a77c0b5f346b08d13621bfa44278ea7feaa88d50a'}
ROOT_CLEANUP={'path':'qa-output/dfine-windows-training-v9/552732ff-root-frozen-failure-cleanup.json','sha256':'e646a31b98319dc6ed3a62f5559fae85da6e79df86f10f5779b6d907c01cbff8'}
GPU_JOB='00000000-0000-4000-8000-92490ceb2959'
SELECTED=PROJECT/c.STAGE_ROOT/GPU_JOB/'training'
POINTER={'path':str((SELECTED/'latest.checkpoint.json').relative_to(PROJECT)),'sha256':'acac4ed654299a38a3ecebdf6803464fab36001c0919f61f071a24ee179b31d0'}
EXPECTED={'updates':950,'committed_exposures':15050,'cursor':{'epoch':15,'index':80},
    'sha256':'e4c56ec4bc8163bd8b8c7e61985d366009917751c09cb3e86bc24cbbb8ad2ad3','bytes':751602840}
ROOT=PROJECT/'runtime/dfine-windows-v9-stopped-checkpoint-audit-v1'
QA=PROJECT/'qa-output/dfine-windows-v9-stopped-checkpoint-audit-v1'


def raw(context,pin):return context['mc'].bounded_raw(PROJECT/pin['path'],pin['sha256'],16*1024**2)


def prepare():
    parent=c.load(PROJECT/PARENT[0],PARENT[1],'_stopped950_native_V9_parent');base=parent.prepare()
    records={name:base['mc'].parse(raw(base,pin)) for name,pin in
        (('gpu',FAILED_GPU),('attempt',FAILED_ATTEMPT),('ledger',LEDGER),('cleanup',ROOT_CLEANUP),('pointer',POINTER))}
    gpu=records['gpu'];c.native(gpu,gpu=True)
    c.validate_stage_parent_guard(gpu,gpu['failure.json']['value'],base['registration'])
    c.validate_stage_publication(gpu,base['registration'])
    c.require(gpu['job_id']==GPU_JOB and gpu['exit_code']==1 and gpu.get('result.json') is None
        and records['attempt'].get('state')=='not_qualified' and records['ledger'].get('state')=='blocked'
        and records['ledger']['attempts'][-1]['report']['sha256']==FAILED_ATTEMPT['sha256'],
        'exact_failed_history_and_native_cleanup_required')
    io=base['io'];pointer=records['pointer'];commit_pin=pointer['commit'];commit_path=SELECTED/commit_pin['path']
    commit_raw=base['mc'].bounded_raw(commit_path,commit_pin['sha256'],65536);commit=base['mc'].parse(commit_raw)
    receipt_path=SELECTED/commit['receipt']['path'];receipt_raw=base['mc'].bounded_raw(receipt_path,commit['receipt']['sha256'],65536)
    receipt=base['mc'].parse(receipt_raw)
    c.require(all(receipt.get(k)==v and (commit.get(k)==v or k in ('sha256','bytes')) for k,v in EXPECTED.items())
        and commit['payload']['sha256']==EXPECTED['sha256'] and commit['payload']['bytes']==EXPECTED['bytes']
        and receipt.get('binding')==base['binding'] and commit.get('publication_source_sha256')==c.IO_SHA,
        'latest950_metadata_not_other_generation_required')
    for pin in (FAILED_GPU,FAILED_ATTEMPT,LEDGER,ROOT_CLEANUP,POINTER):base['source_pins'][str(PROJECT/pin['path'])]=pin['sha256']
    base['source_pins'].update({str(commit_path):commit_pin['sha256'],str(receipt_path):commit['receipt']['sha256'],
        str(Path(__file__).resolve()):c.digest(Path(__file__).read_bytes()),str(PROJECT/EVALUATION[0]):EVALUATION[1]})
    parent.unchanged(base)
    return {'parent':parent,'base':base,'gpu':gpu,'io':io,'evaluation':c.load(PROJECT/EVALUATION[0],EVALUATION[1],'_stopped950_typed_native_audit'),
        'source_commit':commit,'source_receipt':receipt,'gpu_commit_sha256':commit_pin['sha256'],
        'audit_source':{'entry':{'path':Path(__file__).resolve().relative_to(PROJECT).as_posix(),
            'sha256':base['source_pins'][str(Path(__file__).resolve())]},
            'frozen_native_execution_parent':{'path':PARENT[0],'sha256':PARENT[1]}}}


def validate_cpu(stage,*,context):
    base=context['base'];c.native(stage,gpu=False);ev=context['evaluation'];ev.native_stage(stage,gpu=False)
    ev.validate_stage_kernel_memory(stage);body=stage.get('result.json',{}).get('value')
    c.require(type(body) is dict and c.fingerprint(body)==stage['result.json']['sha256']
        and Path(stage['result.json']['path'])==PROJECT/c.STAGE_ROOT/stage['job_id']/'result.json'
        and base['mc'].parse(base['mc'].bounded_raw(stage['result.json']['path'],stage['result.json']['sha256']))==body,
        'actual_postexit_CPU_result_raw_required')
    c.require(stage.get('role')=='post_exit_cpu_audit' and stage.get('gpu_used') is False and stage.get('gpu_queried') is False
        and stage.get('source_registration_sha256')==c.fingerprint(base['registration'])
        and body.get('state')=='post_gpu_exit_runtime_inputs_checkpoint_verified' and body.get('gpu_stage_job_id')==GPU_JOB
        and body.get('selected_payload_bytes_reverified') is True and body.get('source_pins_unchanged') is True
        and body.get('gpu_used') is False and body.get('gpu_queried') is False,'actual_CPU_only_full_payload_audit_required')
    c.validate_stage_parent_guard(stage,body,base['registration']);c.validate_stage_publication(stage,base['registration'])
    manifest_path=PROJECT/c.STAGE_ROOT/stage['job_id']/'manifest.json'
    manifest=base['mc'].parse(base['mc'].bounded_raw(manifest_path,limit=256*1024))
    c.require(c.fingerprint(manifest)==stage.get('invocation',{}).get('manifest_sha256')
        and manifest.get('role')=='post_exit_cpu_audit' and manifest.get('resume')==base['initial_resume']
        and manifest.get('selected_output')==str(SELECTED) and manifest.get('gpu_stage_job_id')==GPU_JOB
        and manifest.get('gpu_stage_externally_cleaned') is True and manifest.get('source_registration')==base['registration']
        and manifest.get('source_registration_sha256')==c.fingerprint(base['registration'])
        and manifest.get('parent_guard')==stage['parent_guard']['header'],'actual_exact_selected950_CPU_manifest_required')
    before=body.get('native_before') or {};after=body.get('native_after') or {}
    c.require(before==after and all(before.get(k)==stage.get(k) for k in ('pid','owner_sid','process_created_filetime'))
        and before.get('gpu_uuid','missing') is None and before.get('cpu_count')==4
        and before.get('job_memory_max_bytes')==c.LIMITS['job_memory_max_bytes'], 'same_native_CPU_identity_required')
    runtime=body.get('runtime') or {};inputs=body.get('inputs') or {};binding=base['binding']
    c.require(runtime.get('manifest_sha256')==c.RUNTIME_SHA and runtime.get('actual_all_file_sha256_verified') is True
        and runtime.get('pth_executed') is False,'whole_runtime_inventory_required')
    for name in ('environment','base_python'):
        entry=runtime.get(name) or {};c.require(type(entry.get('file_count')) is int and entry['file_count']>0
            and type(entry.get('bytes')) is int and entry['bytes']>0 and c.sha(entry.get('inventory_sha256')),'whole_runtime_tree_required')
    c.require(inputs.get('source_tree_fingerprint')==binding['source_tree_fingerprint']
        and inputs.get('weights_sha256')==binding['coco_initial_sha256']
        and inputs.get('train_member_fingerprint')==binding['train_member_fingerprint']
        and inputs.get('settings_sha256')==binding['settings_sha256'] and type(inputs.get('image_count')) is int
        and inputs['image_count']==542,'original_TRAIN542_inputs_required')
    cp=body.get('durable_checkpoint') or {};context['io'].counts(cp)
    c.require(all(cp.get(k)==v for k,v in EXPECTED.items()) and cp.get('binding')==binding
        and body.get('publication_source_sha256')==c.IO_SHA and cp.get('purpose')=='training' and cp.get('gradients_pending') is False
        and cp.get('pointer',{}).get('sha256')==POINTER['sha256']
        and cp.get('commit',{}).get('sha256')==context['gpu_commit_sha256']
        and cp.get('receipt',{}).get('sha256')==context['source_commit']['receipt']['sha256'],
        'same_latest950_immutable_payload_and_lineage_required')
    c.require(cp.get('path')==str(SELECTED/context['source_commit']['payload']['path'])
        and cp.get('pointer',{}).get('path')==str(SELECTED/'latest.checkpoint.json'),'exact_stopped_output_payload_paths_required')
    for key in ('precision_policy','runtime_precision_override','settings_amp_declaration','settings_amp_controls_runtime',
                'scaler_enabled','autocast_enabled','tf32_allowed','effective_grad_scaler_scale'):
        expected=context['source_receipt'][key];c.require(type(cp.get(key)) is type(expected) and cp[key]==expected,
            'same_full_FP32_checkpoint_policy_required')
    return cp


def validate_success(report,*,context):
    parent=context['parent'];base=context['base'];parent.unchanged(base)
    c.require(report.get('original_failed_GPU')==FAILED_GPU and report.get('original_failed_attempt')==FAILED_ATTEMPT
        and report.get('original_failed_ledger')==LEDGER and report.get('original_failure_rewritten') is False
        and report.get('source_pins_unchanged') is True and report.get('audit_source')==context['audit_source'],
        'original_failure_cost_and_actual_wrapper_source_required')
    pin=report['CPU_report'];c.require(pin.get('path')==str(PROJECT/'qa-output/dfine-windows-training-v9'/(report['job_id']+'.json')),
        'actual_reserved_CPU_report_path_required')
    stage=base['mc'].parse(base['mc'].bounded_raw(pin['path'],pin['sha256'],8*1024**2))
    c.require(stage.get('job_id')==report['job_id'],'actual_reserved_CPU_job_required')
    cp=validate_cpu(stage,context=context)
    return {'state':'stopped_V9_latest950_CPU_audited_and_cleanup_verified','durable_checkpoint':cp,
        'original_failed_GPU':FAILED_GPU,'original_failed_attempt':FAILED_ATTEMPT,'original_failed_ledger':LEDGER,
        'GPU_cleanup_root_receipt':ROOT_CLEANUP,'CPU_report':pin,'cleanup_verified':True,'original_failure_rewritten':False,
        'old_run_and_costs_preserved':True,'new_GPU_or_TRAIN_execution':False,'training_resume_authorized':False,
        'new_profile_and_backend_publication_required':True,'performance_qualified':False}


def execute():
    started=time.monotonic();context=prepare();parent=context['parent'];base=context['base']
    c.require(os.name=='nt','windows_required')
    with base['migration'].same_lab_run_lock(),base['support'].execution_lock():
        parent.unchanged(base);access=parent.backend_access(base);owner=base['backend_owner'];before,pin=owner.require_latest(PROJECT,
            expected_source_report_sha256=c.ORIGIN['sha256'],expected_payload_sha256=c.ORIGIN_PAYLOAD,
            progress=c.SOURCE_PROGRESS,requested_backend='windows_cuda',**access)
        c.require(before['active'] is None,'another_actual_owner_holds')
        ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        signature=c.fingerprint({'purpose':'single_stopped950_CPU_audit','source_pins':base['source_pins']})
        job=str(uuid4());claim=ROOT/(signature+'.claim.json')
        with claim.open('x',encoding='utf-8') as stream:json.dump({'job_id':job,'created_at':time.time(),'signature':signature},stream)
        active=deepcopy(before);active.update(revision=before['revision']+1,previous_sha256=pin,active={'backend':'windows_cuda',
            'attempt_id':job,'parent_source_sha256':base['source_pins'][str(Path(__file__).resolve())],
            'registration_sha256':signature})
        active,active_pin=owner.compare_exchange(PROJECT,pin,active,locks_held=True,**access)
        path=QA/(job+'.json');report={'schema_version':1,'job_id':job,'state':'reserved_CPU_only_audit',
            'original_failed_GPU':FAILED_GPU,'original_failed_attempt':FAILED_ATTEMPT,'original_failed_ledger':LEDGER,
            'original_failure_rewritten':False,'new_GPU_or_TRAIN_execution':False,'cleanup_verified':None,
            'audit_source':context['audit_source']}
        parent.write(path,report)
        try:
            stage,stage_pin=parent.own_stage(base,{'role':'post_exit_cpu_audit','mode':'continue_training','resume':base['initial_resume'],
                'selected_output':str(SELECTED),'gpu_stage_externally_cleaned':True,'gpu_stage_job_id':GPU_JOB},gpu=False,job_id=job)
            report['CPU_report']=stage_pin;parent.unchanged(base);report['source_pins_unchanged']=True
            proof=validate_success(report,context=context);report.update(state=proof['state'],qualification=proof,cleanup_verified=True)
            latest,latest_pin=owner.read(PROJECT,**access);c.require(latest==active and latest_pin==active_pin,'owner_changed_during_CPU_audit')
            after=deepcopy(latest);after.update(revision=latest['revision']+1,previous_sha256=latest_pin,active=None)
            owner.compare_exchange(PROJECT,latest_pin,after,locks_held=True,cleanup_verified=True,**access)
        except BaseException as error:
            report.update(state='CPU_audit_not_qualified',error_type=type(error).__name__)
        finally:
            report['elapsed_wall_seconds']=time.monotonic()-started;parent.write(path,report)
        return {'state':report['state'],'report':{'path':str(path),'sha256':c.digest(base['mc'].bounded_raw(path))},
            'new_GPU_or_TRAIN_execution':False,'cleanup_verified':report.get('cleanup_verified')}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','GPU_or_TRAIN_used':False}));return 0
    try:result=execute()
    except BaseException as error:print(json.dumps({'state':'CPU_audit_held','error_type':type(error).__name__}));return 1
    print(json.dumps(result));return 0 if result['cleanup_verified'] is True else 1


if __name__=='__main__':raise SystemExit(main())
