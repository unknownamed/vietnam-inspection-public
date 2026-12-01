"""Independent retained fourth-cycle replay; no AI/ML/WSL or DB writes."""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from types import ModuleType,SimpleNamespace

PROJECT=Path(__file__).resolve().parents[1]
THIRD=PROJECT/'tools/verify-comparison-real-third-cycle.py'
THIRD_PROOF=PROJECT/'qa-output/comparison-autonomy-actual-v1/independent-third-cycle-failure-audit.json'
THIRD_PROOF_SHA='06aceee7bd80613701dfe4abb500cb6f1f96dc76132cb0ba34edc1289fce7e12'
STATUS=PROJECT/'qa-output/comparison-autonomy-actual-v1/fourth-cycle-cli-status.json'
STATUS_SHA='45693842b4cc876fc47d899de5d3396cb17a24482cdd34906bcea968fb971539'
COMPARISON=PROJECT/'runtime/comparison-autonomy/patchcore512-v1/candidate-runtime/comparisons/00000000-0000-4000-8000-15209b285804/comparison.json'
COMPARISON_SHA='1dbd0f1a27c4c183e629a5007b581fcbb99f3cbcf1fb35ccca1bc75a8bf2310f'
REGISTRATION=PROJECT/'configs/comparison/patchcore512-artifact-protocol-v2.json'
REGISTRATION_SHA='5cd977e5839b36ba6a2f39a8e889965ccee3c7a86db50ff61c4a32ef8a2b039c'
SOURCE_SHA='a4aba42a1dff5631d2c144a70f956ab46a69eb9b13d6f90209685d5d906da5df'
OUTPUT=STATUS.parent/'independent-fourth-cycle-replay.json'


def require(value,code):
    if value is not True:raise ValueError('comparison_fourth_'+code)


def training_summary(meta,dataset,source_raw):
    require(hashlib.sha256(source_raw).hexdigest()==SOURCE_SHA,'source_changed')
    inputs={v.sample_id:v for v in dataset.model_inputs('TRAIN')};labels=dataset.trusted_labels('TRAIN')
    normals=[v for v in labels if not v.is_defect];positives=[v for v in labels if v.is_defect]
    require(len(labels)==542 and len(normals)==499 and len(positives)==43,'original_TRAIN_membership_changed')
    normals.sort(key=lambda v:hashlib.sha256(('masked-context-split-v1:'+v.sample_id).encode()).hexdigest())
    def membership(rows):
        raw=json.dumps([[v.sample_id,inputs[v.sample_id].image_sha256] for v in rows],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
        return hashlib.sha256(raw).hexdigest()
    require(meta.get('normal_membership_sha256')==membership(normals)
        and meta.get('learning_membership_sha256')==membership(normals[50:])
        and meta.get('diagnostic_membership_sha256')==membership(normals[:50]),'fit_membership_digests_changed')
    expected={'TRAIN_samples':542,'TRAIN_positive':43,'TRAIN_normal':499,'normal_learning_samples':449,
        'normal_diagnostic_samples':50,'normal_threshold_samples':499,'positive_samples_used_for_fitting':0,
        'updates':449,'selected_checkpoint_updates':449,'epochs_requested':1,'epochs_executed':1,'selected_epoch':1}
    require(all(type(meta.get(k)) is int and meta[k]==v for k,v in expected.items()),'retained_training_counts_changed')
    history=meta.get('training_history');require(type(history) is list and len(history)==1 and history[0]['updates']==449
        and all(type(history[0].get(k)) in (int,float) and math.isfinite(history[0][k]) for k in ('learning_masked_huber_loss','normal_diagnostic_RMS_huber_loss')),'training_history_changed')
    require(meta.get('purpose')=='TRAIN_only_masked_context_residual_v1' and meta.get('confidence','missing') is None
        and all(meta.get(k) is False for k in ('DEV_used_in_fit','actual_backbone_forward_performed','factory_qualified','calibration_or_final_qualification','optimizer_state_saved')),'training_role_changed')
    tree=ast.parse(source_raw);fit=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='fit')
    select=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_normal_samples')
    require("normals = [s for s in samples if not s['is_defect']]" in ast.unparse(select),'source_positive_exclusion_changed')
    epoch=next(n for n in fit.body if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='epoch')
    loop=next(n for n in epoch.body if isinstance(n,ast.For));calls=[ast.unparse(n.value.func) for n in loop.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)]
    require(calls.index('loss.backward')<calls.index('torch.nn.utils.clip_grad_norm_')<calls.index('optimizer.step'),'optimizer_source_order_changed')
    return {'metadata_reported_optimizer_updates':449,'selected_checkpoint_updates':449,'epochs':1,
        'normal_learning_samples':449,'normal_diagnostic_samples':50,'normal_threshold_samples':499,
        'original_TRAIN_positive_inventory':43,'original_positive_examples_used_for_fit':0,
        'TRAIN_positive_labels_used_to_exclude_original_defects':True,'original_positive_grids_used_for_fit':0,
        'membership_digests_independently_recomputed':True,'basis':'retained_metadata_and_successful_OS_fit_of_verified_source',
        'independent_live_optimizer_step_counter_observed':False,'optimizer_or_checkpoint_tensors_deserialized':False,
        'new_backbone_forward_performed':False,'normal_threshold_subset_independent_calibration':False,
        'inherited_all499_global_coreset_exposure':True,'DEV_used_for_fit_or_threshold':False}


def verify():
    started=time.monotonic()
    prior,prior_raw=None,THIRD_PROOF.read_bytes();require(hashlib.sha256(prior_raw).hexdigest()==THIRD_PROOF_SHA,'third_failure_proof_changed');prior=json.loads(prior_raw)
    raw=THIRD.read_bytes();require(hashlib.sha256(raw).hexdigest()==prior['verifier_source']['sha256'],'third_reader_changed')
    module=ModuleType('_fixed_fourth_cycle_metadata_readers');module.__file__=str(THIRD);sys.modules[module.__name__]=module;exec(compile(raw,str(THIRD),'exec'),module.__dict__)
    m=module.legacy();before=m.tree_pins()
    from mnc_harness import comparison_artifact_successor as successor
    registration=successor.modules()[2].load_registration(REGISTRATION,REGISTRATION_SHA);history=successor.verify_history(m.ROOT)
    claim=m.ROOT/'launch-successors'/(REGISTRATION_SHA+'.json')
    require(claim.read_bytes()==REGISTRATION.read_bytes() and (m.ROOT/'launch-registration.json').read_bytes()==m.CONFIG.read_bytes(),'registration_lineage_changed')
    status,status_pin=m.record(STATUS);require(status_pin['sha256']==STATUS_SHA and status['successor_registration']=={'path':str(REGISTRATION),'sha256':REGISTRATION_SHA},'CLI_status_changed')
    jobs=m.query('experiments/experiments.sqlite3','SELECT * FROM jobs ORDER BY rowid')
    require(len(jobs)==4 and [v['status'] for v in jobs]==['completed','completed','failed','completed'],'four_cycle_history_changed')
    module.failed_outcome(jobs[2]);job=jobs[3];require(job['cleanup_verified']==1 and job['consumed_tokens']==30725,'fourth_completion_changed')
    outcome=json.loads(job['result']);report=outcome['report'];saved,saved_pin=m.record(COMPARISON)
    require(saved_pin==report['retained_comparison']=={'path':str(COMPARISON),'sha256':COMPARISON_SHA}
        and saved=={k:v for k,v in report.items() if k!='retained_comparison'},'comparison_changed')
    path=m.ROOT/'experiments/candidates'/job['artifact']/'manifest.json';manifest,manifest_pin=m.record(path)
    snapshot=m.CandidateSnapshot(fingerprint=manifest['fingerprint'],workspace=path.parent/'workspace',manifest_path=path,
        baseline_fingerprint=manifest['baseline_fingerprint'],file_hashes=manifest['file_hashes'],manifest_sha256=manifest_pin['sha256']);m.base._verify_snapshot(snapshot)
    require(snapshot.fingerprint==job['artifact'] and snapshot.baseline_fingerprint==registration['seed']['fingerprint'],'candidate_lineage_changed')
    root=m.ROOT/'experiments/training'/job['identity'];fit,fit_pin=m.record(root/'output-manifest.json')
    files=[m.ArtifactFile(path=Path(fit_pin['path']),sha256=fit_pin['sha256'])];meta=None;meta_pin=None
    for item in fit['files'].values():
        p=(root/item['path']).absolute();require(p.is_relative_to(root),'training_path_escape');files.append(m.ArtifactFile(path=p,sha256=item['sha256']))
        if p.name=='postprocess.json':meta,meta_pin=m.record(p)
    artifact=m.TrainingArtifact(fingerprint=m.sha256(m.canonical(sorted(p.sha256 for p in files)).encode()),files=tuple(files));artifact.verify()
    require({p.resolve() for p in root.rglob('*') if p.is_file()}=={p.path.resolve() for p in files}
        and artifact.fingerprint==report['trained_artifact_fingerprint'] and fit['candidate_fingerprint']==snapshot.fingerprint
        and fit['runtime_fingerprint']==report['runtime_fingerprint'],'training_artifact_chain_changed')
    policy=m.DevelopmentDataPolicy(allow_provisional_grouping=True);binding=m.binding_from_manifest(PROJECT/registration['dataset']['path'],policy=policy,runtime_fingerprint=report['runtime_fingerprint'])
    require(binding.fingerprint==job['binding'],'evaluation_binding_changed');dataset=m.load_development_dataset(PROJECT/registration['dataset']['path'],policy=policy)
    training=training_summary(meta,dataset,(snapshot.workspace/'src/algorithm.py').read_bytes());training['metadata']=meta_pin
    execution=saved['comparison_execution'];predictions,prediction_pin=m.record(execution['predictions']['path'],32*1024**2);require(prediction_pin==execution['predictions'],'predictions_changed')
    replay=m.score_predictions(dataset,snapshot,binding,artifact,predictions)
    require(replay=={k:v for k,v in saved.items() if k!='comparison_execution'} and m._evaluation_metrics(report,snapshot,binding,artifact)==outcome['metrics'],'frozen_scoring_changed')
    service=m.query('controller/research.sqlite3','SELECT * FROM research_service')[0]
    require(service['state']=='stopped' and service['owner'] is None and service['cleanup_verified']==1,'service_cleanup_unknown')
    cancellation=json.loads(service['cancellation_receipt']);cancel,cancel_pin=m.record(cancellation['evidence_ref'])
    require(cancellation['cleanup_verified'] is True and cancellation['remaining_owned_resources']==0
        and cancel['cleanup_verified'] is True and cancel['wiring_reverified'] is True and cancel['remaining_active_resources']==0,'owned_cleanup_unknown')
    native={};isolated=[];isolation=m.provider(registration)
    for lease in cancel['resources']:
        require(lease['finished'] is True and lease['cleanup_verified'] is True and lease['cancel_callback_error'] is None,'resource_not_finished')
        p=Path(lease['binding']['receipt_path']);receipt,pin=m.record(p,65536);require(pin['sha256']==lease['receipt_sha256'] and receipt['state']=='succeeded','receipt_changed')
        context=SimpleNamespace(runtime_root=Path(lease['binding']['runtime_root']),last_receipt_path=p,worker_module='mnc_harness.codex_worker',max_cpu_threads=4,memory_limit_mb=4096,timeout_seconds=1800)
        if lease['role']=='runtime':
            require(isolation.verify_cleanup_receipt(p,request_sha256=lease['request_sha256'],manifest_sha256=lease['manifest_sha256'],cpu_executor=context) is True,'frozen_OS_cleanup_failed');isolated.append(pin)
        else:
            require(m.CancellableCpuWorkerExecutor._verified_receipt(context,SimpleNamespace(**lease))==(True,pin['sha256']),'frozen_native_cleanup_failed')
            native[lease['role']]={'pin':pin,'usage':receipt['observed_usage']}
    require(len(isolated)==2 and len(cancel['resources'])==4 and set(native)=={'planner','codegen'} and execution['receipt'] in isolated,'four_resource_bindings_changed')
    for role,db,table,state,tokens in [('planner','planning/planning.sqlite3','planning_requests','status','consumed_tokens'),('codegen','coding/builds.sqlite3','builds','state','tokens')]:
        rows=m.query(db,'SELECT * FROM '+table+' ORDER BY rowid');require(len(rows)==4,'AI_count_changed');row=rows[3];usage=json.loads(row['usage_json']);total=usage['input_tokens']+usage['output_tokens']
        require(row[state]=='succeeded' and row['cleanup_verified']==1 and row['receipt_path']==native[role]['pin']['path'] and usage==native[role]['usage'] and row[tokens]==total,'AI_usage_changed');native[role]['total_tokens']=total
    usage=m.query('controller/research.sqlite3','SELECT * FROM usage_ledger ORDER BY id');controller=m.query('controller/research.sqlite3','SELECT * FROM controller')[0]
    require(len(usage)==8 and [r['consumed_tokens'] for r in usage]==[16165,26764,18077,37345,19057,25398,19667,30725]
        and all(r['usage_status']=='reported' for r in usage) and controller['tokens_used']==sum(r['consumed_tokens'] for r in usage)==status['tokens_used']==193198
        and controller['lease_owner'] is None and controller['safety_hold'] is None,'cost_history_changed')
    require(status['experiment_count']==4 and status['completed_count']==3 and status['service']['reason']=='loop_finished' and status['service']['cleanup_verified'] is True and status['service']['worker_alive'] is False,'terminal_status_changed')
    require(m.tree_pins()==before and time.monotonic()-started<90 and not any(n in sys.modules for n in ('torch','torchvision','transformers')),'readonly_no_model_boundary_changed')
    return {'schema_version':1,'purpose':'independent_retained_fourth_real_CPU_comparison_replay_v1','state':'execution_fixed_metrics_cost_and_cleanup_verified',
        'CLI_status':status_pin,'third_failure_proof':{'path':str(THIRD_PROOF),'sha256':THIRD_PROOF_SHA},'successor_registration':{'path':str(REGISTRATION),'sha256':REGISTRATION_SHA},
        'same_root_ledger_history':history,'original_registration_preserved':True,'same_seed_and_planner_scope':True,
        'candidate_manifest':manifest_pin,'candidate_source_fingerprint':snapshot.fingerprint,'candidate_source_sha256':SOURCE_SHA,
        'trained_artifact_fingerprint':artifact.fingerprint,'training_artifacts':[{'path':str(p.path),'sha256':p.sha256} for p in files],
        'training_updates_and_positive_usage':training,'comparison':saved_pin,'predictions':prediction_pin,
        'native_receipts':native,'isolated_receipts':isolated,'cancellation_receipt':cancel_pin,
        'fixed_views':{k:{'counts':v['counts'],'metrics':v['metrics']} for k,v in replay['comparison_views'].items()},'development_targets':replay['development_targets'],
        'actual_fourth_cycle_AI_tokens':50392,'actual_cumulative_AI_tokens':193198,'unknown_AI_usage_records':0,'readonly_tree_unchanged':True,
        'cleanup_receipts_independently_reverified':True,'fresh_process_observation_performed':False,'automatic_shutdown_legacy_controller_label':controller['reason'],'actual_user_pause_inferred':False,
        'new_AI_or_model_or_WSL_call':False,'tensor_deserialized':False,'performance_goal_met':False,'factory_qualified':False,'confidence':None}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verify',action='store_true');a=parser.parse_args(argv)
    if not a.verify:print(json.dumps({'state':'not_verified','new_AI_call':False}));return 0
    value=verify();value['verifier_source']={'path':str(Path(__file__)),'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode();require(len(raw)<=24576,'bounded_summary_required')
    with OUTPUT.open('xb') as stream:stream.write(raw)
    print(json.dumps({'state':value['state'],'proof':str(OUTPUT),'sha256':hashlib.sha256(raw).hexdigest(),'cycle_tokens':50392,'cumulative_tokens':193198,'goal_met':False}));return 0


if __name__=='__main__':raise SystemExit(main())
