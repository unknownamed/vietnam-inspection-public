"""One frozen candidate diagnostic through the reused real OS boundary only."""
from pathlib import Path
import hashlib,json,threading,time
from .surface7b_continued400_transition_v1 import pin,checked,save,require,now
from .surface7b_train56_planning_once_v1 import native_identity

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'qa-output/surface7b-train-response-diagnostic-v1'
LOCAL=ROOT/'runtime/surface7b-train-response-diagnostic-v1'
CODEGEN=ROOT/'qa-output/surface7b-train-response-codegen-v2'


def source_check(binding):
    seen=set()
    for ref in binding['source_pins']:
        require(ref['path'] not in seen and pin(ref['path'])==ref,'diagnostic_frozen_source')
        seen.add(ref['path'])
    for name in ('surface7b_train_response_os_v1.py','surface7b_train_response_worker_v1.py','surface7b_train_response_diagnostic_v1.py'):
        require(str((ROOT/'mnc_harness'/name).resolve()) in seen,'required_diagnostic_boundary_source')
    require(pin(binding['candidate_source']['path'])==binding['candidate_source'],'Root_exact_candidate')
    checked(binding['contract']);checked(binding['normalized_metadata'])
    for asset in binding['readonly_assets']:
        require(native_identity(asset['path'])==asset['identity'],'readonly_asset_identity')
        if not asset['name'].startswith('feature_'):
            require(pin(asset['path'])=={k:asset[k] for k in ('path','sha256','bytes')},'small_readonly_asset_SHA')


def qualify_codegen(result,completion,*,reviewed_derivative=False):
    complete='complete_one_codegen_candidate_materialized_static_only_execution_blocked'
    permitted={complete,'failed_codegen_preserved_no_retry'} if reviewed_derivative else {complete}
    require(result['state']==completion['state'] and result['state'] in permitted
        and completion['exit_code']==(0 if result['state']==complete else 1)
        and completion['cleanup_verified'] is completion['source_post_verified'] is True
        and completion['cleanup']=={'cleanup_verified':True,'remaining_processes':0},'closed_codegen_before_generated_execution')
    require(result['resource_lease']['finished'] is result['resource_lease']['cleanup_verified'] is True
        and result['builder_status']['request_count']==1 and result['builder_status']['reconciliation_required'] is False
        and result['builder_status']['unknown_usage_records']==0,'single_codegen_ledger_cleanup')


def normalize_metadata(original,contract):
    groups=[];start=0;GT=set();positive=0
    require(len(original['rows'])==len(contract['readonly_feature_assets'])==56,'exact_feature_cohort')
    for i,row in enumerate(original['rows']):
        feature=contract['readonly_feature_assets'][i]
        require(row['feature']['sha256']==feature['sha256'] and row['feature']['bytes']==feature['bytes'],'same_original_feature_order')
        n=len(row['labels']);require(n*16384==feature['bytes'],'selected_f32_rows')
        group={'feature_alias':feature['alias'],'global_row_start':start,'row_count':n,
            **{k:row[k] for k in ('labels','source_sample_ids','original_role','original_GT_indices')}}
        require(group['original_role']==('REF' if i==0 else 'TRAIN') and all(len(group[k])==n for k in ('source_sample_ids','original_GT_indices')),'original_group_columns')
        for label,sample,gt in zip(group['labels'],group['source_sample_ids'],group['original_GT_indices']):
            require(type(label) is bool and (type(gt) is int and 0<=gt<=3 if label else gt is None),'original_GT_pair_not_global_index')
            if label:positive+=1;GT.add((sample,gt))
        groups.append(group);start+=n
    require(start==33259 and positive==2795 and len(GT)==56 and len({s for s,g in GT})==43,'exact_original_rows_GT_photos')
    digest=hashlib.sha256(json.dumps(contract,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    return {'contract_SHA':digest,'feature_rows':groups}


def run(binding_path,digest):
    from .surface7b_train_response_os_v1 import WslBubblewrapExecutor,LinuxMlBundle
    from .process_runner import CpuWorkerExecutor
    bp=pin(binding_path);require(bp['sha256']==digest,'Root_diagnostic_binding_SHA');b=checked(bp)
    require(b['review_state']=='Root_reviewed_frozen' and b['candidate_source_reviewed'] is True,'Root_generated_source_review_required')
    source_check(b);require(not (HERE/'STOP').exists(),'STOP_before_diagnostic')
    save(HERE/'diagnostic-once-claim-v1.json',{'binding':bp,'UTC':now(),'optimizer_updates':0,'new_7B':0,'DEV_inference':0})
    LOCAL.mkdir(parents=True,exist_ok=True);started=time.monotonic();done=threading.Event();executor=None
    result={'state':'failed_diagnostic_preserved_no_retry','binding':bp,'started_UTC':now(),'candidate_execution_attempted':False,'WindowsJob_is_OS_isolation':False,
        'new_optimizer_updates':0,'new_7B_loads':0,'DEV_model_inference_rows':0,'best_assets_modified':False}
    try:
        old=checked(b['existing_OS_proof']);bundle=LinuxMlBundle(**old['ml_runtime'])
        boundary=WslBubblewrapExecutor(distribution=old['distribution'],bubblewrap_path=Path(b['bubblewrap']['path']),
            bubblewrap_sha256=b['bubblewrap']['sha256'],supervisor_sha256=pin(ROOT/'mnc_harness/surface7b_train_response_os_v1.py')['sha256'],
            linux_python_sha256=old['linux_python_sha256'],seccomp_library_sha256=old['seccomp_library_sha256'],
            evidence_ref=bp['sha256'],ml_bundle=bundle)
        executor=CpuWorkerExecutor(LOCAL/'workers',execution_enabled=True,timeout_seconds=300,memory_limit_mb=4096,
            worker_module='mnc_harness.surface7b_train_response_worker_v1',max_cpu_threads=1)
        def stop_watch():
            while not done.wait(.1):
                if (HERE/'STOP').exists():
                    path=executor.last_receipt_path
                    if path is not None and path.parent.parent.resolve()==executor.runtime_root.resolve():
                        (path.parent/'cancel.request').write_text('cancel',encoding='ascii')
        threading.Thread(target=stop_watch,daemon=True).start()
        contract=checked(b['contract']);source=Path(b['stage_source']);stage=source.parent
        manifest={'schema_version':1,'stage_root':str(stage),'source_root':str(source),'output_dir':str(Path(b['output_dir'])),
            'entrypoint':'src/diagnostic.py','isolation_scope':'external_os_isolation','file_hashes':{'src/diagnostic.py':b['candidate_source']['sha256']},
            'candidate_fingerprint':b['candidate_fingerprint'],'runtime_fingerprint':bp['sha256'],'readonly_assets':b['readonly_assets'],'artifact':None}
        request={'schema_version':1,'phase':'diagnostic','device':'cpu','contract':contract}
        result['candidate_execution_attempted']=True
        outcome=boundary.execute(request,manifest,cpu_executor=executor)
        require(outcome.cleanup_verified is True,'actual_OS_cleanup_required')
        result['worker_result']=outcome.result
        require(outcome.result.get('ok') is True,'verified_diagnostic_result_required')
        require(not (HERE/'STOP').exists(),'STOP_after_diagnostic')
        source_check(b);result.update(state='complete_owned_OS_isolated_paired_TRAIN_response_diagnostic',source_post_verified=True)
    except BaseException as error:result.update(error_type=type(error).__name__,error_code=str(error)[:240])
    finally:
        done.set()
        if executor is not None and executor.last_receipt_path is not None:
            result['OS_receipt']=pin(executor.last_receipt_path)
            receipt=checked(result['OS_receipt']);result['OS_cleanup_verified']=receipt.get('cleanup_verified') is True and receipt.get('payload_cleanup_verified') is True
        try:source_check(b);result['source_post_verified']=True
        except Exception:result['source_post_verified']=False
        result.update(ended_UTC=now(),elapsed_seconds=time.monotonic()-started)
        save(HERE/'diagnostic-result-v1.json',result)
    return 0 if result['state']=='complete_owned_OS_isolated_paired_TRAIN_response_diagnostic' and result.get('OS_cleanup_verified') is True else 1
