"""Read-only actual second-cycle replay. No assembly, AI, ML, WSL or DB writes.

Reuses the pinned first verifier's readers and frozen metric/cleanup validators.
Only the second retained cycle and the existing four-row usage lineage qualify.
"""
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
FIRST_HELPER=PROJECT/'tools/verify-comparison-real-cycle.py'
FIRST_HELPER_SHA='873306b30d47de6b1723ba916716906d202b2ed44049bb49b2f7895daffab6d9'
FIRST_PROOF=PROJECT/'qa-output/comparison-autonomy-actual-v1/independent-first-cycle-replay.json'
FIRST_PROOF_SHA='4ddbbc0f9c0aaa712bae20e167f6d4e56ec6d9af1223a48a1c4bdbc3e4920d8f'
STATUS=PROJECT/'qa-output/comparison-autonomy-actual-v1/second-cycle-cli-status.json'
STATUS_SHA='d68ed041fe08f183a7395cceb5d5587f4b48c14cd080bc6f765a292eb5ecdd31'
COMPARISON=PROJECT/'runtime/comparison-autonomy/patchcore512-v1/candidate-runtime/comparisons/00000000-0000-4000-8000-6c72d2dae7ad/comparison.json'
COMPARISON_SHA='5dd19b5bd2cc4c5df8ab8e05126a64614a7b9520f15e272a1fc5e0d60d92e12d'
QA=PROJECT/'qa-output/comparison-autonomy-actual-v1/independent-second-cycle-replay.json'


def legacy():
    raw=FIRST_HELPER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FIRST_HELPER_SHA:raise ValueError('comparison_second_frozen_first_verifier_changed')
    value=ModuleType('_fixed_first_comparison_verifier');value.__file__=str(FIRST_HELPER);sys.modules[value.__name__]=value
    exec(compile(raw,str(FIRST_HELPER),'exec'),value.__dict__);return value


def training_summary(meta,dataset,snapshot):
    """Source+retained metadata evidence; no checkpoint tensor deserialization."""
    def require(value):
        if value is not True:raise ValueError('comparison_second_training_provenance_changed')
    labels={r.sample_id:r for r in dataset.trusted_labels('TRAIN')}
    inputs={r.sample_id:r for r in dataset.model_inputs('TRAIN')}
    positives={k for k,v in labels.items() if v.is_defect};normals=set(labels)-positives
    lineage=meta.get('training_lineage',{})
    expected={'search_fit':349,'training_only_selection':75,'final_fit':424,'normal_threshold_calibration':75,
        'excluded_original_defect_TRAIN_ids':43}
    require(set(lineage)==set(expected) and len(labels)==542 and len(positives)==43)
    sets={}
    for role,count in expected.items():
        rows=lineage[role];require(type(rows) is list and len(rows)==count)
        if role.startswith('excluded'):
            require(len(set(rows))==count and set(rows)==positives);continue
        require(all(type(r) is dict and set(r)=={'sample_id','image_sha256'} for r in rows))
        ids=[r['sample_id'] for r in rows];require(len(set(ids))==count and set(ids)<=normals)
        require(all(r['image_sha256']==inputs[r['sample_id']].image_sha256 for r in rows));sets[role]=set(ids)
    require(sets['search_fit'].isdisjoint(sets['training_only_selection'])
        and sets['final_fit']==sets['search_fit']|sets['training_only_selection']
        and sets['final_fit'].isdisjoint(sets['normal_threshold_calibration'])
        and sets['final_fit']|sets['normal_threshold_calibration']==normals)
    require(meta.get('TRAIN_samples')==542 and meta.get('TRAIN_positive')==43
        and type(meta.get('original_defect_examples_used_for_fit_or_selection')) is int
        and meta['original_defect_examples_used_for_fit_or_selection']==0
        and all(meta.get(k) is False for k in ('DEV_used_in_fit','DEV_used_in_selection','DEV_used_in_threshold',
            'actual_backbone_forward_performed','probability_calibration_performed','factory_qualified'))
        and meta.get('confidence','missing') is None)
    raw=json.dumps(lineage,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
    require(hashlib.sha256(raw).hexdigest()==meta['training_lineage_sha256'])
    search=meta['search_history'];final=meta['final_fit_history']
    require(len(search)==3 and [v['setting_index'] for v in search]==[0,1,2]
        and all(v['epoch']==1 and type(v['training']['updates']) is int and v['training']['updates']==349
            and type(v['training']['mean_loss']) in (int,float) and math.isfinite(v['training']['mean_loss']) for v in search)
        and len(final)==1 and type(final[0]['updates']) is int and final[0]['updates']==424
        and type(final[0]['mean_loss']) in (int,float) and math.isfinite(final[0]['mean_loss'])
        and type(meta['updates']) is int and meta['updates']==1471 and type(meta['final_model_updates']) is int
        and meta['final_model_updates']==424)
    # Read, never import the generated candidate. This associates the reported
    # counter with successful backward/finite-clip/step order in executed bytes.
    source=snapshot.workspace/'src/algorithm.py';raw=source.read_bytes();tree=ast.parse(raw)
    epoch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_train_epoch')
    loop=next(n for n in epoch.body if isinstance(n,ast.For));names=[]
    for n in loop.body:
        if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call):
            names.append(ast.unparse(n.value.func))
    require(names.index('loss.backward')<names.index('torch.nn.utils.clip_grad_norm_')<names.index('optimizer.step'))
    return {'metadata_reported_optimizer_updates_total':1471,'search_updates':1047,'selected_final_head_updates':424,
        'original_TRAIN_inventory':542,'original_TRAIN_positive_inventory':43,'original_positive_grids_used_for_fit_or_selection':0,
        'TRAIN_positive_labels_used_to_exclude_original_defects':True,'normal_search_fit':349,'normal_selection':75,
        'normal_final_fit':424,'normal_threshold_subset':75,'synthetic_perturbations_are_real_defect_examples':False,
        'new_backbone_forward_performed':False,'DEV_fit_selection_or_threshold_use':False,
        'source':{'path':str(source),'sha256':hashlib.sha256(raw).hexdigest()},
        'basis':'retained_metadata_and_successful_OS_fit_of_verified_source','optimizer_tensors_deserialized':False,
        'independent_live_optimizer_step_counter_observed':False,'inherited_all499_global_coreset_exposure':True,
        'normal_threshold_subset_is_independent_calibration':False}


def verify():
    started=time.monotonic();m=legacy();require=m.require
    before=m.tree_pins();registration=m.launcher.load_registration(m.CONFIG,m.CONFIG_SHA)
    require((m.ROOT/'launch-registration.json').read_bytes()==m.CONFIG.read_bytes(),'original_registration_changed')
    first,first_pin=m.record(FIRST_PROOF);require(first_pin['sha256']==FIRST_PROOF_SHA,'original_first_proof_changed')
    status,status_pin=m.record(STATUS);require(status_pin['sha256']==STATUS_SHA,'second_CLI_status_changed')
    jobs=m.query('experiments/experiments.sqlite3','SELECT * FROM jobs ORDER BY rowid')
    require(len(jobs)==2 and all(v['status']=='completed' and v['cleanup_verified']==1 for v in jobs),'two_completed_cycles_required')
    first_outcome=json.loads(jobs[0]['result'])
    require(first_outcome['report']['retained_comparison']==first['comparison'] and jobs[0]['artifact']==first['candidate_source_fingerprint'],
        'first_cycle_history_changed')
    job=jobs[1];outcome=json.loads(job['result']);report=outcome['report'];pin=report['retained_comparison']
    saved,saved_pin=m.record(pin['path'])
    require(saved_pin==pin=={'path':str(COMPARISON),'sha256':COMPARISON_SHA}
        and saved=={k:v for k,v in report.items() if k!='retained_comparison'},'second_comparison_changed')
    path=m.ROOT/'experiments/candidates'/job['artifact']/'manifest.json';manifest,manifest_pin=m.record(path)
    snapshot=m.CandidateSnapshot(fingerprint=manifest['fingerprint'],workspace=path.parent/'workspace',manifest_path=path,
        baseline_fingerprint=manifest['baseline_fingerprint'],file_hashes=manifest['file_hashes'],manifest_sha256=manifest_pin['sha256'])
    m.base._verify_snapshot(snapshot)
    require(snapshot.fingerprint==job['artifact'] and snapshot.baseline_fingerprint==registration['seed']['fingerprint'],'candidate_lineage_changed')
    train_root=m.ROOT/'experiments/training'/job['identity'];fit,fit_pin=m.record(train_root/'output-manifest.json')
    files=[m.ArtifactFile(path=Path(fit_pin['path']),sha256=fit_pin['sha256'])];metadata=None;metadata_pin=None
    for entry in fit['files'].values():
        p=(train_root/entry['path']).absolute();require(p.is_relative_to(train_root),'training_path_escape')
        files.append(m.ArtifactFile(path=p,sha256=entry['sha256']))
        if p.name=='postprocess.json':metadata,metadata_pin=m.record(p)
    artifact=m.TrainingArtifact(fingerprint=m.sha256(m.canonical(sorted(p.sha256 for p in files)).encode()),files=tuple(files));artifact.verify()
    require({p.resolve() for p in train_root.rglob('*') if p.is_file()}=={p.path.resolve() for p in files},'training_inventory_changed')
    require(fit['candidate_fingerprint']==snapshot.fingerprint and fit['runtime_fingerprint']==report['runtime_fingerprint']
        and artifact.fingerprint==report['trained_artifact_fingerprint'],'training_binding_changed')
    policy=m.DevelopmentDataPolicy(allow_provisional_grouping=True)
    binding=m.binding_from_manifest(PROJECT/registration['dataset']['path'],policy=policy,runtime_fingerprint=report['runtime_fingerprint'])
    require(binding.fingerprint==job['binding'],'evaluation_binding_changed')
    dataset=m.load_development_dataset(PROJECT/registration['dataset']['path'],policy=policy)
    training=training_summary(metadata,dataset,snapshot);training['metadata']=metadata_pin
    execution=saved['comparison_execution'];predictions,raw_pin=m.record(execution['predictions']['path'],32*1024**2)
    require(raw_pin==execution['predictions'],'predictions_changed')
    replay=m.score_predictions(dataset,snapshot,binding,artifact,predictions)
    require(replay=={k:v for k,v in saved.items() if k!='comparison_execution'},'frozen_scoring_changed')
    require(m._evaluation_metrics(report,snapshot,binding,artifact)==outcome['metrics'],'pipeline_metrics_changed')
    require(replay['comparison_views']['clean157_native']['counts']['tp']==1
        and replay['comparison_views']['clean157_native']['counts']['fp']==4
        and replay['comparison_views']['full175_native']['counts']['tp']==2,'actual_fixed_counts_changed')
    services=m.query('controller/research.sqlite3','SELECT * FROM research_service');require(len(services)==1,'service_count_changed');service=services[0]
    require(service['state']=='stopped' and service['owner'] is None and service['cleanup_verified']==1,'service_owner_or_cleanup_unknown')
    cancellation=json.loads(service['cancellation_receipt'])
    require(cancellation['cleanup_verified'] is True and cancellation['remaining_owned_resources']==0,'service_cancellation_unknown')
    cancel,cancel_pin=m.record(cancellation['evidence_ref'])
    require(cancel['cleanup_verified'] is True and cancel['wiring_reverified'] is True and cancel['remaining_active_resources']==0,'cancellation_cleanup_unknown')
    native={};isolated=[];isolation=m.provider(registration)
    for lease in cancel['resources']:
        require(lease['finished'] is True and lease['cleanup_verified'] is True and lease['cancel_callback_error'] is None,'resource_not_finished')
        p=Path(lease['binding']['receipt_path']);receipt,receipt_pin=m.record(p,65536)
        require(receipt_pin['sha256']==lease['receipt_sha256'] and receipt['state']=='succeeded' and receipt.get('exit_code',0)==0,'resource_receipt_changed')
        context=SimpleNamespace(runtime_root=Path(lease['binding']['runtime_root']),last_receipt_path=p,
            worker_module='mnc_harness.codex_worker',max_cpu_threads=4,memory_limit_mb=4096,timeout_seconds=1800)
        if lease['role']=='runtime':
            require(isolation.verify_cleanup_receipt(p,request_sha256=lease['request_sha256'],manifest_sha256=lease['manifest_sha256'],
                cpu_executor=context) is True,'frozen_OS_cleanup_validator_failed');isolated.append(receipt_pin)
        else:
            require(m.CancellableCpuWorkerExecutor._verified_receipt(context,SimpleNamespace(**lease))==(True,receipt_pin['sha256']),
                'frozen_native_cleanup_validator_failed')
            require(receipt['python_executable']==str(PROJECT/registration['host_python']['path']) and receipt['memory_limit_mb']==4096
                and receipt['max_cpu_threads']==4 and receipt['timeout_seconds']==900 and receipt['usage_checkpoint_status']=='verified',
                'native_profile_or_usage_changed')
            native[lease['role']]={'pin':receipt_pin,'usage':receipt['observed_usage']}
    require(len(isolated)==2 and set(native)=={'planner','codegen'} and execution['receipt'] in isolated,'four_owned_resources_required')
    planning=m.query('planning/planning.sqlite3','SELECT * FROM planning_requests ORDER BY rowid')
    coding=m.query('coding/builds.sqlite3','SELECT * FROM builds ORDER BY rowid')
    require(len(planning)==len(coding)==2,'two_AI_requests_per_phase_required')
    for role,rows,key,tokenskey in [('planner',planning,'status','consumed_tokens'),('codegen',coding,'state','tokens')]:
        for i,row in enumerate(rows):
            observed=first['native_receipts'][role] if i==0 else native[role]
            usage=json.loads(row['usage_json']);total=usage['input_tokens']+usage['output_tokens']
            require(row[key]=='succeeded' and row['cleanup_verified']==1 and row['receipt_path']==observed['pin']['path']
                and usage==observed['usage'] and row[tokenskey]==total,'AI_usage_or_dedupe_changed')
            if i==1:observed['total_tokens']=total
    usage=m.query('controller/research.sqlite3','SELECT * FROM usage_ledger ORDER BY id')
    require(len(usage)==4 and [r['phase'] for r in usage]==['planning','experiment','planning','experiment']
        and [r['consumed_tokens'] for r in usage]==[16165,26764,18077,37345]
        and all(r['usage_status']=='reported' for r in usage),'controller_usage_ledger_changed')
    controller=m.query('controller/research.sqlite3','SELECT * FROM controller')[0]
    require(controller['tokens_used']==sum(r['consumed_tokens'] for r in usage)==status['tokens_used']==98351
        and native['planner']['total_tokens']==18077 and native['codegen']['total_tokens']==37345
        and controller['lease_owner'] is None and controller['safety_hold'] is None and controller['contract_fingerprint']==m.metric_fingerprint(),
        'controller_cost_or_owner_changed')
    require(status['service']['reason']=='loop_finished' and status['service']['worker_alive'] is False
        and status['service']['cleanup_verified'] is True and status['experiment_count']==status['completed_count']==2,'CLI_completion_changed')
    require(m.tree_pins()==before,'retained_tree_changed_during_readonly_replay')
    require(time.monotonic()-started<90 and not any(n in sys.modules for n in ('torch','torchvision','transformers')),'bounded_no_model_replay_required')
    return {'schema_version':1,'purpose':'independent_retained_real_CPU_autonomy_second_cycle_replay_v1',
        'state':'retained_execution_and_fixed_metrics_verified','CLI_status':status_pin,'first_cycle_proof':first_pin,
        'first_verifier_source':{'path':str(FIRST_HELPER),'sha256':FIRST_HELPER_SHA},'registration':{'path':str(m.CONFIG),'sha256':m.CONFIG_SHA},
        'candidate_manifest':manifest_pin,'candidate_source_fingerprint':snapshot.fingerprint,'trained_artifact_fingerprint':artifact.fingerprint,
        'training_artifacts':[{'path':str(p.path),'sha256':p.sha256} for p in files],'training_updates_and_positive_usage':training,
        'binding_fingerprint':binding.fingerprint,'comparison':pin,'predictions':raw_pin,'native_receipts':native,'isolated_receipts':isolated,
        'cancellation_receipt':cancel_pin,'fixed_views':{k:{'counts':v['counts'],'metrics':v['metrics']} for k,v in replay['comparison_views'].items()},
        'development_targets':replay['development_targets'],'actual_second_cycle_AI_tokens':55422,'actual_cumulative_AI_tokens':98351,
        'unknown_AI_usage_records':0,'same_ledger_preserved':True,'durable_dedupe_retained':True,'readonly_tree_unchanged':True,
        'cleanup_receipts_independently_reverified':True,'fresh_process_observation_performed':False,
        'automatic_shutdown_legacy_controller_label':controller['reason'],'actual_user_pause_inferred':False,
        'source_only_replay':True,'new_AI_call':False,'WSL_started':False,'model_imported':False,'GPU_used':False,
        'elapsed_readonly_replay_seconds':time.monotonic()-started,'performance_goal_met':False,'factory_qualified':False,'confidence':None}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--verify',action='store_true');args=p.parse_args(argv)
    if not args.verify:print(json.dumps({'state':'not_verified','new_AI_call':False,'WSL_started':False}));return 0
    proof=verify();proof['verifier_source']={'path':str(Path(__file__)),'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    raw=(json.dumps(proof,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
    if len(raw)>32768:raise ValueError('comparison_second_bounded_summary_required')
    with QA.open('xb') as stream:stream.write(raw)
    print(json.dumps({'state':proof['state'],'proof':str(QA),'sha256':hashlib.sha256(raw).hexdigest(),
        'second_cycle_AI_tokens':55422,'cumulative_AI_tokens':98351,'performance_goal_met':False}));return 0


if __name__=='__main__':raise SystemExit(main())
