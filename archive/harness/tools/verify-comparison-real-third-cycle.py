"""Read-only third-cycle failure audit; never assemble, fit, predict or retry.

The successful OS receipt proves cleanup, not successful candidate semantics.
No generated source is imported and no checkpoint tensor is deserialized.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys
import time
from types import ModuleType,SimpleNamespace

PROJECT=Path(__file__).resolve().parents[1]
SECOND=PROJECT/'tools/verify-comparison-real-second-cycle.py'
SECOND_SHA='c7c6533b3e4021718518b7cb6350741ac3c13dc01e2eec3aabb470a78a97fad6'
SECOND_PROOF=PROJECT/'qa-output/comparison-autonomy-actual-v1/independent-second-cycle-replay.json'
SECOND_PROOF_SHA='d6b8cac003a3e21a545cff82f205ac1f3b7ba57a551959c18b9bf06237d08c1f'
STATUS=PROJECT/'qa-output/comparison-autonomy-actual-v1/third-cycle-cli-status.json'
STATUS_SHA='93b86c3d3896d36d965001f08ea1210539315bd23fcc05d0417ffcf71638d025'
CANDIDATE='b7fb3212b37f745bb5b22e8f47c61a930824711f2a9388067b4ff4b969e85669'
MANIFEST_SHA='1126554df01d3740271489c7fa1d4d2b8bef39183e26505df8066661f1f5411b'
SOURCE_SHA='b05ab09f821b2f6911469ab52091f86d40cd1095ec8819986d62e5d59ba4e950'
OUTPUT=PROJECT/'qa-output/comparison-autonomy-actual-v1/independent-third-cycle-failure-audit.json'


def require(value,code):
    if value is not True:raise ValueError('comparison_third_'+code)


def legacy():
    raw=SECOND.read_bytes();require(hashlib.sha256(raw).hexdigest()==SECOND_SHA,'frozen_second_verifier_changed')
    value=ModuleType('_fixed_second_cycle_metadata_reader');value.__file__=str(SECOND);sys.modules[value.__name__]=value
    exec(compile(raw,str(SECOND),'exec'),value.__dict__);return value.legacy()


def failed_outcome(job):
    value=json.loads(job['result'])
    require(job['status']=='failed' and job['phase']=='training' and job['cleanup_verified']==1
        and job['artifact']==CANDIDATE and job['consumed_tokens']==25398,'terminal_failure_row_changed')
    require(value=={'cleanup_verified':True,'consumed_tokens':25398,'failure_fingerprint':'candidate_interface_invalid',
        'metrics':None,'report':None,'status':'failed'},'failure_outcome_changed')
    return value


def source_facts(raw):
    """Examine syntax only; never evaluate or import the generated candidate."""
    tree=ast.parse(raw);fit=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='fit')
    require(isinstance(fit.body[-1],ast.Return) and ast.unparse(fit.body[-1].value)=="{'checkpoint': path.name, 'provenance': 'postprocess.json'}",'fit_return_changed')
    constants={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
        and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('_PURPOSE','_SETTINGS')}
    text=raw.decode('utf-8');calls=[ast.unparse(n.func) for n in ast.walk(fit) if isinstance(n,ast.Call)]
    require("output_dir / 'prerequisite.json'" in ast.unparse(fit) and 'torch.save' in calls
        and "output_dir / 'postprocess.json'" in ast.unparse(fit) and "output_dir / 'postprocess.pt'" in ast.unparse(fit),
        'three_output_source_contract_changed')
    require(constants['_PURPOSE']=='TRAIN542_image_label_spatial_MIL_v2' and "43 if sample['is_defect'] else 499" in ast.unparse(fit)
        and 'loss.backward' in calls and 'optimizer.step' in calls and 'clip_grad_norm_' in text,'supervised_fit_source_changed')
    return {'fit_output_files_declared_in_source':['prerequisite.json','postprocess.json','postprocess.pt'],
        'returned_artifact_names':['checkpoint','provenance'],'unregistered_output':'prerequisite.json',
        'source_proven_artifact_inventory_violation':True,'actual_worker_suberror_detail_retained':False,
        'source_intended_original_TRAIN_samples':542,'source_intended_original_positive_examples':43,
        'source_intended_original_normal_examples':499,'source_intended_original_positive_image_label_training':True,
        'box_coordinates_used_as_training_targets':False,'metadata_or_checkpoint_retained':False,
        'actual_optimizer_updates':None,'actual_positive_examples_used':None,
        'successful_fit_or_DEV_metric_inferred_from_OS_exit_zero':False}


def verify():
    started=time.monotonic();m=legacy();before=m.tree_pins()
    registration=m.launcher.load_registration(m.CONFIG,m.CONFIG_SHA)
    require((m.ROOT/'launch-registration.json').read_bytes()==m.CONFIG.read_bytes(),'registration_changed')
    status,status_pin=m.record(STATUS);require(status_pin['sha256']==STATUS_SHA,'terminal_status_changed')
    prior,prior_pin=m.record(SECOND_PROOF);require(prior_pin['sha256']==SECOND_PROOF_SHA,'second_proof_changed')
    jobs=m.query('experiments/experiments.sqlite3','SELECT * FROM jobs ORDER BY rowid')
    require(len(jobs)==3 and [j['status'] for j in jobs]==['completed','completed','failed'],'three_cycle_history_changed')
    require(json.loads(jobs[1]['result'])['report']['retained_comparison']==prior['comparison'],'second_history_changed')
    job=jobs[2];outcome=failed_outcome(job)
    manifest_path=m.ROOT/'experiments/candidates'/job['artifact']/'manifest.json'
    manifest,manifest_pin=m.record(manifest_path);require(manifest_pin['sha256']==MANIFEST_SHA,'manifest_changed')
    snapshot=m.CandidateSnapshot(fingerprint=manifest['fingerprint'],workspace=manifest_path.parent/'workspace',manifest_path=manifest_path,
        baseline_fingerprint=manifest['baseline_fingerprint'],file_hashes=manifest['file_hashes'],manifest_sha256=MANIFEST_SHA)
    m.base._verify_snapshot(snapshot)
    require(snapshot.fingerprint==CANDIDATE and snapshot.baseline_fingerprint==registration['seed']['fingerprint'],'snapshot_changed')
    source=snapshot.workspace/'src/algorithm.py';raw=source.read_bytes();require(m.sha256(raw)==SOURCE_SHA,'candidate_source_changed')
    facts=source_facts(raw)
    train_root=m.ROOT/'experiments/training'/job['identity']
    require(train_root.is_dir() and not any(train_root.rglob('*')),'unexpected_retained_training_output')
    require(len(list((m.ROOT/'candidate-runtime/comparisons').glob('*/comparison.json')))==2,'unexpected_third_DEV_result')
    service=m.query('controller/research.sqlite3','SELECT * FROM research_service')
    require(len(service)==1 and service[0]['state']=='stopped' and service[0]['owner'] is None and service[0]['cleanup_verified']==1,'service_cleanup_unknown')
    service=service[0];summary=json.loads(service['cancellation_receipt'])
    require(summary['cleanup_verified'] is True and summary['remaining_owned_resources']==0,'cancellation_unknown')
    cancel,cancel_pin=m.record(summary['evidence_ref'])
    require(cancel['cleanup_verified'] is True and cancel['wiring_reverified'] is True and cancel['remaining_active_resources']==0,'owned_resources_unknown')
    native={};runtime=[];isolation=m.provider(registration)
    for lease in cancel['resources']:
        require(lease['finished'] is True and lease['cleanup_verified'] is True and lease['cancel_callback_error'] is None,'resource_unfinished')
        path=Path(lease['binding']['receipt_path']);receipt,pin=m.record(path,65536)
        require(pin['sha256']==lease['receipt_sha256'] and receipt['state']=='succeeded','resource_receipt_changed')
        context=SimpleNamespace(runtime_root=Path(lease['binding']['runtime_root']),last_receipt_path=path,
            worker_module='mnc_harness.codex_worker',max_cpu_threads=4,memory_limit_mb=4096,timeout_seconds=1800)
        if lease['role']=='runtime':
            require(isolation.verify_cleanup_receipt(path,request_sha256=lease['request_sha256'],manifest_sha256=lease['manifest_sha256'],cpu_executor=context) is True,'OS_cleanup_verifier_failed')
            require(receipt['linux_evidence']['exit_code']==0 and receipt['linux_evidence']['bootstrap_stage']=={'stage':'candidate'},'OS_worker_evidence_changed')
            runtime.append(pin)
        else:
            require(lease['role'] in ('planner','codegen') and m.CancellableCpuWorkerExecutor._verified_receipt(context,SimpleNamespace(**lease))==(True,pin['sha256']),'native_cleanup_verifier_failed')
            require(receipt['exit_code']==0 and receipt['python_executable']==str(PROJECT/registration['host_python']['path'])
                and receipt['memory_limit_mb']==4096 and receipt['max_cpu_threads']==4 and receipt['timeout_seconds']==900
                and receipt['usage_checkpoint_status']=='verified','native_profile_changed')
            native[lease['role']]={'pin':pin,'usage':receipt['observed_usage']}
    require(len(runtime)==1 and len(cancel['resources'])==3 and set(native)=={'planner','codegen'},'resource_count_changed')
    for role,db,table,statekey,tokenskey in [('planner','planning/planning.sqlite3','planning_requests','status','consumed_tokens'),('codegen','coding/builds.sqlite3','builds','state','tokens')]:
        rows=m.query(db,'SELECT * FROM '+table+' ORDER BY rowid');require(len(rows)==3,'AI_count_changed')
        row=rows[2];usage=json.loads(row['usage_json']);total=usage['input_tokens']+usage['output_tokens']
        require(row[statekey]=='succeeded' and row['cleanup_verified']==1 and row['receipt_path']==native[role]['pin']['path']
            and usage==native[role]['usage'] and row[tokenskey]==total,'AI_usage_changed')
        native[role]['total_tokens']=total
    usage=m.query('controller/research.sqlite3','SELECT * FROM usage_ledger ORDER BY id')
    require(len(usage)==6 and [v['consumed_tokens'] for v in usage]==[16165,26764,18077,37345,19057,25398]
        and all(v['usage_status']=='reported' for v in usage),'cost_ledger_changed')
    controller=m.query('controller/research.sqlite3','SELECT * FROM controller')[0]
    require(controller['tokens_used']==status['tokens_used']==sum(v['consumed_tokens'] for v in usage)==142806
        and controller['lease_owner'] is None and controller['safety_hold'] is None and controller['contract_fingerprint']==m.metric_fingerprint(),'controller_lineage_changed')
    require(status['experiment_count']==3 and status['completed_count']==2 and status['service']['reason']=='loop_finished'
        and status['service']['worker_alive'] is False and status['service']['cleanup_verified'] is True,'CLI_terminal_changed')
    require(m.tree_pins()==before,'readonly_tree_changed')
    require(time.monotonic()-started<90 and not any(n in sys.modules for n in ('torch','torchvision','transformers')),'bounded_no_model_audit_required')
    return {'schema_version':1,'purpose':'independent_retained_third_cycle_terminal_failure_audit_v1','state':'failure_and_cost_and_cleanup_verified',
        'CLI_status':status_pin,'prior_completed_cycle_proof':prior_pin,'registration':{'path':str(m.CONFIG),'sha256':m.CONFIG_SHA},
        'candidate_manifest':manifest_pin,'candidate_source':{'path':str(source),'sha256':SOURCE_SHA},'candidate_source_fingerprint':CANDIDATE,
        'pipeline_failure':{'phase':'training','code':outcome['failure_fingerprint'],'trained_artifact_published':False,'DEV_predictions_or_metrics_available':False},
        'source_analysis':facts,'native_receipts':native,'isolated_receipts':runtime,'cancellation_receipt':cancel_pin,
        'actual_third_cycle_AI_tokens':44455,'actual_cumulative_AI_tokens':142806,'unknown_AI_usage_records':0,
        'failed_candidate_and_cost_preserved':True,'durable_dedupe_retained':True,'readonly_tree_unchanged':True,
        'cleanup_receipts_independently_reverified':True,'fresh_process_observation_performed':False,
        'automatic_shutdown_legacy_controller_label':controller['reason'],'actual_user_pause_inferred':False,
        'next_eligible_improvement':{'kind':'new_candidate_version_after_pure_artifact_contract_fix',
            'change':'include prerequisite.json in returned artifact inventory; preserve existing original43-positive/499-normal image-label head and source-bound controls',
            'required_preflight':'actual frozen _artifact_files must accept all three tiny fixture outputs before new fit',
            'unchanged_candidate_repeat_permitted':False,'performance_improvement_proven':False,'evaluation_or_label_change':False},
        'new_AI_call':False,'WSL_started':False,'model_imported':False,'GPU_used':False,'tensor_deserialized':False,
        'elapsed_readonly_audit_seconds':time.monotonic()-started,'performance_goal_met':False,'factory_qualified':False,'confidence':None}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verify',action='store_true');args=parser.parse_args(argv)
    if not args.verify:print(json.dumps({'state':'not_verified','new_AI_call':False}));return 0
    result=verify();result['verifier_source']={'path':str(Path(__file__)),'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    raw=(json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    require(len(raw)<=24576,'bounded_summary_required')
    with OUTPUT.open('xb') as stream:stream.write(raw)
    print(json.dumps({'state':result['state'],'proof':str(OUTPUT),'sha256':hashlib.sha256(raw).hexdigest(),
        'third_cycle_tokens':44455,'cumulative_tokens':142806,'DEV_metrics_available':False}));return 0


if __name__=='__main__':raise SystemExit(main())
