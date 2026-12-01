"""One fixed TRAIN56 closed audit -> existing read-only planning provider call.

No model, SSH, credential-file reads, source edits or proposal execution. The
single-role lease adapter reuses existing cancellable CPU Job/receipt handling.
"""
from pathlib import Path
import hashlib
import json
import os
import threading
import time
from uuid import uuid4

from .surface7b_continued400_transition_v1 import pin,checked,save,require,now

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'qa-output/surface7b-TRAIN56-planning-once-v1'
AUDIT=ROOT/'qa-output/surface7b-TRAIN56-metadata-audit-v1'
MODEL='gpt-6.1-sol'
RULES='''TRUSTED TASK CONTRACT. Return exactly one new evidence-grounded causal
correction recipe, or the one necessary diagnostic if present evidence cannot
support a correction. Use the registered original TRAIN/REF evidence only for
fitting. Preserve original selected DINOv3-7B, all roles, labels, original GT,
statistics and exposed evaluation. Do not continue the completed residual32
optimizer beyond400, repeat completed ML, change cut/morphology/seed/width, add a
model family, quantization sweep, or claim theoretical model upper bounds.
The method must name ONE cause and ONE change, exact inputs, bounded rows/GT,
new optimizer steps or zero-step diagnostic, device/resource assumptions,
midpoint checks and stop rule BEFORE results. Preserve same CAL64 normal strict
photoMAX cut and exposed DEV32/original20GT maximum-cardinality IoU0.5 evaluation.
Use predeclared gate TP>=3, FP0, originalGTmatches>=2, nativeprecision>=.25; else
retain preserved200 and do not extend the proposed budget. Original product
targets remain95% recall/2%FPR and originalbbox90%/90%. Missing per-row TRAIN logits
are missing evidence; do not infer above-CAL support from global fitting counts.
Proposal is data only, needs Root scientific review/source validation/OS isolation
before any generated code or new training. No commands, patches, permission,
credential disclosure or unbounded recovery. END TRUSTED TASK CONTRACT.
'''


def native_identity(path):
    p=Path(path);s=p.lstat()
    require(p.is_file() and not p.is_symlink() and s.st_nlink==1,'native_regular_identity')
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns]


def source_check(binding,*,native=True):
    refs=binding['source_pins'];seen=set()
    for ref in refs:
        require(ref['path'] not in seen,'planning_unique_sources');seen.add(ref['path'])
        require(pin(ref['path'])==ref,'planning_frozen_source_changed')
    required=['mnc_harness/surface7b_train56_planning_once_v1.py',
        'tools/run-owned-surface7b-TRAIN56-planning-once-v1.py',
        'mnc_harness/planning.py','mnc_harness/codex_transport.py','mnc_harness/codex_worker.py',
        'mnc_harness/process_runner.py','mnc_harness/cancellable_process_runner.py',
        'mnc_harness/research_cancellation.py','mnc_harness/research_service.py',
        'mnc_harness/surface7b_continued400_transition_v1.py','mnc_harness/__init__.py',
        'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py']
    require(all(str((ROOT/p).resolve()) in seen for p in required),'planning_required_source')
    registration=checked(binding['native_registration'])
    require(registration['package_version']=='0.162.1-win32-x64','planning_native_version')
    if native:
        require(native_identity(registration['executable']['path'])==registration['executable_identity']
            and pin(registration['package']['path'])==registration['package'],'planning_native_exact_metadata')
    # Only directory identity; native CLI uses the existing auth_home itself.
    auth=Path(registration['auth_home'])
    require(auth.is_absolute() and auth.is_dir() and not auth.is_symlink(),'planning_existing_auth_directory')
    checked(binding['audit_source_freeze']);checked(binding['error_analysis']);checked(binding['actual400_score'])


def qualify_audit(completion,result,binding):
    require(completion['state']==result['state']=='complete_original_TRAIN56_selected_patch_metadata_audit'
        and completion['exit_code']==0 and completion['cleanup_verified'] is completion['source_post_verified'] is True
        and completion['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
        and completion['closed_result']==pin(AUDIT/'audit-result-v1.json'), 'closed_TRAIN56_owned_audit')
    require(completion['source_freeze']['sha256']==binding['audit_source_freeze']['sha256'],'exact_audit_sourcefreeze')
    require(result['source_freeze']['sha256']==binding['audit_source_freeze']['sha256']
        and result['new_model_forwards']==result['new_optimizer_updates']==result['feature_payload_reads']==result['checkpoint_deserialization']==result['GPU_or_SSH_operations']==0
        and result['original_pool_counts']['GT']==56 and result['original_pool_counts']['selected_rows']==33259,'exact_original_TRAIN_metadata_only')
    job=completion['private_job']
    require(job['job_assigned_before_resume'] is True and job['breakaway_allowed'] is False
        and job['private_job_memory_MiB']==4096 and job['CPU_logical_processors']==2
        and type(job['process_created_filetime']) is int and bool(job['owner_sid']),'owned_audit_CPU2_4GiB_identity')


class _OnePlannerLeaseScope:
    """Only one registered planner resource; existing ResourceLease owns cancel."""
    def __init__(self):
        self._run_id=uuid4().hex;self._condition=threading.Condition(threading.RLock())
        self._cancel=threading.Event();self.explicit_fixture=False;self.adapter=None;self.lease=None
    def register_adapter(self,role,adapter):
        require(role=='planner' and self.adapter is None,'only_one_planner_adapter');self.adapter=adapter
    def reserve(self,role,*,request_sha256,manifest_sha256):
        from .research_cancellation import ResourceLease
        require(role=='planner' and self.adapter is not None and self.lease is None and not self._cancel.is_set(),'only_one_planner_resource')
        require(all(len(v)==64 and all(c in '0123456789abcdef' for c in v) for v in (request_sha256,manifest_sha256)),'planner_request_fingerprints')
        self.lease=ResourceLease(self,role,request_sha256,manifest_sha256);return self.lease
    def _issue(self,lease):
        if lease.canceller is not None:lease.canceller()
    def stop(self):
        self._cancel.set()
        if self.lease is not None and not self.lease.finished:self._issue(self.lease)


def bounded_summary(value,limit=45000):
    text=json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    require(len(text.encode('utf-8'))<=limit,'bounded_planning_evidence')
    return text


def invoke_planner(binding,audit_result,completion_ref):
    from .codex_transport import CodexCliTransport
    from .cancellable_process_runner import CancellableCpuWorkerExecutor
    from .planning import CodexPlanningProvider,PlanningScope,PlanningReference
    registration=checked(binding['native_registration']);scope=_OnePlannerLeaseScope()
    executor=CancellableCpuWorkerExecutor(HERE/'native-runs',execution_enabled=True,
        timeout_seconds=300,memory_limit_mb=4096,max_output_bytes=2*1024**2,
        worker_module='mnc_harness.codex_worker',module_search_paths=(ROOT,),max_cpu_threads=2,
        cancellation_scope=scope,cancellation_role='planner')
    transport=CodexCliTransport(HERE/'native-runs',Path(registration['executable']['path']),
        auth_home=Path(registration['auth_home']),model=MODEL,reasoning_effort='high',
        execution_enabled=True,executor=executor,timeout_seconds=300,memory_limit_mb=4096)
    # Reuse the existing transport's real byte hashing; do not rehash the333MB
    # native executable in every half-second audit-wait loop.
    require(transport._snapshot['executable_sha256']==registration['executable']['sha256']
        and transport._snapshot['package_sha256']==registration['package']['sha256']
        and transport._snapshot['package_version']==registration['package_version'],'existing_transport_exact_native_bytes')
    # Extend only the trusted prompt. Existing provider request identity, durable
    # usage/failure ledger, proposal schema and resolver remain unchanged.
    class OneCauseProvider(CodexPlanningProvider):
        def _request(self,context):
            request,summary=super()._request(context);request['prompt']=RULES+'\n'+request['prompt'];return request,summary
    audit_ref=pin(AUDIT/'audit-result-v1.json');analysis=checked(binding['error_analysis']);score=checked(binding['actual400_score'])
    compact_audit={k:audit_result.get(k) for k in ('original_pool_counts','category_counts',
        'area_and_selected_patch_statistics','exposure200400','saved_TRAIN_fit_comparison','missing_artifacts','causal_limits')}
    planning_scope=PlanningScope(data_fingerprint=audit_ref['sha256'],
        evaluation_contract_fingerprint=binding['actual400_score']['sha256'],
        implementation_fingerprint=pin(__file__)['sha256'],transport_fingerprint=transport.fingerprint,
        evidence=(PlanningReference(id='closed_TRAIN56_audit',summary=bounded_summary({'result':audit_ref,'completion':completion_ref,'facts':compact_audit})),
            PlanningReference(id='actual400_exposedDEV_geometry',summary=bounded_summary({'pin':binding['error_analysis'],'facts':analysis})),
            PlanningReference(id='preserved200_and_closed400_sameGT',summary=bounded_summary({'image_counts400':score['image_counts'],'native_location400':score['location']['native200'],'gate400':score['trial_experiment_adopt_gate_met'],'retain':'preserved200_no_extension'}))),
        new_inputs=(PlanningReference(id='originalTRAIN_REF_only',summary='Original selected33259 rows2795positive/30464negative; TRAIN43positivephotos56originalGT and32REFnormalphotos; no CAL/DEV fit. Fixed7Bfeatures/statistics. New input means prospective onecause use of this registered TRAIN evidence, not fabricated new labels.'),))
    provider=OneCauseProvider(HERE/'provider',planning_scope,transport,execution_enabled=True)
    require(provider.status()['request_count']==0,'one_provider_request_not_already_consumed')
    save(HERE/'planner-call-once-claim-v1.json',{'UTC':now(),'audit_result':audit_ref,'completion':completion_ref,
        'requested_model':MODEL,'reasoning_effort':'high','timeout_seconds':300,'memory_MiB':4096,
        'transport_fingerprint':transport.fingerprint,'trusted_rules_SHA':hashlib.sha256(RULES.encode()).hexdigest()})
    done=threading.Event()
    def watch_stop():
        while not done.wait(.1):
            if (HERE/'STOP').exists():scope.stop();return
    watcher=threading.Thread(target=watch_stop,daemon=True);watcher.start()
    output={'requested_model':MODEL,'actual_backend_model':None,'CLI_requested_model_accepted':None,
            'generated_code_or_ML_execution':False,'proposal_authority':'data_only_requires_separate_review_validation_isolation'}
    try:
        candidate=provider({'state':'running','phase':'planning','reason':'closed_originalTRAIN_audit_onecause_recipe',
            'experiment_count':1,'completed_count':1,'tokens_used':0,'prior_experiments':[],'events':[],
            'best_metrics':{'candidates':[]}})
        proposal=provider.resolve(candidate)
        output['proposal']=save(HERE/'one-cause-structured-recipe-proposal-v1.json',proposal.model_dump(mode='json'))
        output['CLI_requested_model_accepted']=True;output['state']='complete_one_readonly_provider_proposal_no_execution'
    except BaseException as error:
        output.update(state='failed_one_readonly_provider_preserved_no_retry',error_type=type(error).__name__,
            error_code=str(error)[:160],CLI_requested_model_accepted=None)
    finally:
        done.set();watcher.join(1)
        output['provider_status']=provider.status()
        output['resource_lease']=None if scope.lease is None else scope.lease.metadata()
        if executor.last_receipt_path is not None:
            output['native_worker_receipt']=pin(executor.last_receipt_path)
        save(HERE/'provider-call-result-v1.json',output)
    require(output['provider_status']['request_count']==1,'exactly_one_durable_provider_request')
    require(scope.lease is not None and scope.lease.finished is True and scope.lease.cleanup_verified is True,'planner_resource_cleanup')
    require(output['state']=='complete_one_readonly_provider_proposal_no_execution','provider_failed_no_retry')
    return output


def run(binding_path,binding_sha):
    bp=pin(binding_path);require(bp['sha256']==binding_sha,'Root_planner_binding_SHA');binding=checked(bp)
    require(binding['review_state']=='Root_reviewed_frozen' and binding['purpose']=='originalTRAIN56_audit_to_one_readonly_planning_call_v1','Root_planner_binding')
    source_check(binding);save(HERE/'watch-and-plan-once-claim-v1.json',{'UTC':now(),'binding':bp,'owner_pid':os.getpid()})
    result={'state':'failed_wait_or_planning_preserved_no_retry','binding':bp,'started_UTC':now(),
        'new_optimizer_updates':0,'new_7B_forwards':0,'actual_coding_calls':0,'generated_code_execution':False}
    started=time.monotonic();previous=None
    try:
        completion_path=AUDIT/'owned-audit-completion-v1.json'
        while True:
            require(not (HERE/'STOP').exists(),'STOP_before_planner')
            source_check(binding,native=False)
            if completion_path.exists():
                current=pin(completion_path)
                if current==previous:break
                previous=current
            time.sleep(.5)
        require(current==binding['closed_audit_completion'],'bound_closed_audit_completion')
        completion=checked(current);audit_result=checked(binding['closed_audit_result'])
        qualify_audit(completion,audit_result,binding)
        save(HERE/'consumed-closed-audit-v1.json',{'UTC':now(),'completion':current,'result':pin(AUDIT/'audit-result-v1.json')})
        source_check(binding);result['provider']=invoke_planner(binding,audit_result,current)
        source_check(binding);require(not (HERE/'STOP').exists(),'STOP_after_planner')
        result.update(state='complete_closed_audit_triggered_one_readonly_planning_call',source_post_verified=True)
    except BaseException as error:result.update(error_type=type(error).__name__,error_code=str(error)[:200])
    finally:
        result.update(ended_UTC=now(),elapsed_seconds=time.monotonic()-started)
        save(HERE/'planning-transition-result-v1.json',result)
    return 0 if result['state']=='complete_closed_audit_triggered_one_readonly_planning_call' else 1
