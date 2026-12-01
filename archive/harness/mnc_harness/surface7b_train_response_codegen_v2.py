"""Exactly one existing-builder request for one new unexecuted diagnostic file."""
from pathlib import Path
import ast
import hashlib
import json
import threading
import time

from .surface7b_train56_planning_once_v1 import _OnePlannerLeaseScope,native_identity
from .surface7b_train56_planning_once_v1 import source_check as planning_source_check
from .surface7b_continued400_transition_v1 import pin,checked,save,require,now

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'qa-output/surface7b-train-response-codegen-v2'
TARGET='src/diagnostic.py'
RULES='''TRUSTED CODEGEN SCOPE: exactly one SourceChange editing the registered
src/diagnostic.py with its exact priorSHA. Add no files. Preserve every frozen
helper listed in the contract, including make_model and fingerprint, AST-exact.
Top level may contain imports, literal constants and functions only; no main or
new top-level classes. Implement only the Root-approved zero-update
paired TRAIN diagnostic and the following immutable contract. No evaluator,
labels, split, head, baseline, thresholds, policy or accounting edits. No optimizer,
backward, GPU, 7B, DEV inference, model downloads, network, subprocess, dynamic
exec/eval/imports, pickle/joblib or unreviewed deserialization. The only checkpoint
loads must be torch.load(...,weights_only=True,map_location='cpu'). One CPU FP32
thread. Read the selected feature data once for BOTH heads. Batchmax512; split a
batch to reach exactly16630 rows PERHEAD at midpoint. Finish33259 perhead/66518
row-headviews. Match original logit0 counts exactly and only saved available
extrema with absolute1e-3; preserve outputs and stop interpretation on mismatch,
never relax checks. Use original respective CALcuts strictgreater, never retune.
Use run_diagnostic(request,output_dir). Request has contract and asset_paths; only
use the named readonly staged assets, never original host paths in metadata.
Outputs must stay inside output_dir and include original row/role/GT identity,
both logits/margins/strict flags, GT56/role aggregates and verification state.
Code is returned as data only and is NOT executed by this call. END SCOPE.
'''


class _OneCodegenScope(_OnePlannerLeaseScope):
    def register_adapter(self,role,adapter):
        require(role=='codegen' and self.adapter is None,'one_codegen_adapter');self.adapter=adapter
    def reserve(self,role,*,request_sha256,manifest_sha256):
        from .research_cancellation import ResourceLease
        require(role=='codegen' and self.adapter is not None and self.lease is None and not self._cancel.is_set(),'one_codegen_resource')
        require(all(len(x)==64 and all(c in '0123456789abcdef' for c in x) for x in (request_sha256,manifest_sha256)),'codegen_fingerprints')
        self.lease=ResourceLease(self,role,request_sha256,manifest_sha256);return self.lease


def source_check(binding):
    planning_source_check(binding)
    names={r['path'] for r in binding['source_pins']}
    require(all(str((ROOT/p).resolve()) in names for p in ('mnc_harness/surface7b_train_response_codegen_v2.py',
        'tools/run-owned-surface7b-train-response-codegen-v2.py','mnc_harness/coding.py','mnc_harness/candidates.py','mnc_harness/experiments.py')),'codegen_required_sources')
    checked(binding['accepted_planner_proposal']);checked(binding['reviewed_coding_method']);checked(binding['diagnostic_contract'])
    decision=checked(binding['scientific_review'])
    require(binding['scientific_review']['sha256']=='63f092162371c0c828f0538372929e8775a4a6fc1bb8f13261ee7b12c99de814','Root_fixed_scientific_review')
    from .candidates import inspect_seed
    seed=binding['seed'];require(seed['allowed_files']==[TARGET] and inspect_seed(Path(seed['root']),(TARGET,))==seed['expected_fingerprint'],'onefile_seed_unchanged')


def static_gate(snapshot,contract,store):
    """Syntax/contract checks only. This never imports or executes candidate code."""
    store.verify(snapshot);require(set(snapshot.file_hashes)=={TARGET},'only_diagnostic_candidate_file')
    path=snapshot.workspace/TARGET;tree=ast.parse(path.read_text(encoding='utf-8'))
    functions={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    require('make_model' in functions and 'run_diagnostic' in functions,'diagnostic_interface_present')
    require(hashlib.sha256(ast.dump(functions['make_model'],include_attributes=False).encode()).hexdigest()==contract['frozen_make_model_AST_SHA'],'frozen_constructor_AST')
    for name,digest in contract['frozen_helper_AST_SHA'].items():
        require(name in functions and hashlib.sha256(ast.dump(functions[name],include_attributes=False).encode()).hexdigest()==digest,'frozen_helper_AST_'+name)
    args=functions['run_diagnostic'].args
    require([a.arg for a in args.args]==['request','output_dir'] and args.vararg is args.kwarg is None,'exact_diagnostic_interface')
    allowed={'torch','numpy','pathlib','hashlib','json','math','os','stat','time','struct','collections','typing','dataclasses','io','array','contextlib'}
    forbidden={'exec','eval','compile','__import__','getattr','setattr','delattr','system','popen','Popen','fork','spawn','kill','killpg','backward','step','train','DataLoader','save'}
    checkpoint_calls=0
    for node in ast.walk(tree):
        if isinstance(node,(ast.Import,ast.ImportFrom)):
            modules=[x.name for x in node.names] if isinstance(node,ast.Import) else [node.module or '']
            require(all(x.split('.')[0] in allowed and not x.startswith('torch.optim') for x in modules),'candidate_import_allowlist')
        if isinstance(node,ast.Attribute):require(node.attr not in {'optim','cuda'},'no_optimizer_or_CUDA_attributes')
        if isinstance(node,ast.Call):
            name=node.func.id if isinstance(node.func,ast.Name) else node.func.attr if isinstance(node.func,ast.Attribute) else ''
            require(name not in forbidden,'candidate_forbidden_call_'+name)
            if name=='load':
                require(isinstance(node.func,ast.Attribute) and isinstance(node.func.value,ast.Name) and node.func.value.id=='torch','only_torch_checkpoint_load')
                keywords={k.arg:k.value for k in node.keywords}
                require(isinstance(keywords.get('weights_only'),ast.Constant) and keywords['weights_only'].value is True
                    and isinstance(keywords.get('map_location'),ast.Constant) and keywords['map_location'].value=='cpu','weights_only_CPU_checkpoint_load')
                checkpoint_calls+=1
    require(checkpoint_calls>=1,'checkpoint_load_declared')
    for node in tree.body:
        if isinstance(node,(ast.Import,ast.ImportFrom,ast.FunctionDef)):continue
        if isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant) and isinstance(node.value.value,str):continue
        if isinstance(node,ast.Assign):
            try:ast.literal_eval(node.value)
            except Exception:raise ValueError('codegen_no_top_level_execution')
            continue
        raise ValueError('codegen_no_top_level_execution')
    return {'state':'static_candidate_checks_pass_not_execution_authorization','candidate_source':pin(path),
        'syntax_only':True,'onefile':True,'frozen_constructor_AST':True,'checkpoint_calls_weights_only_CPU':checkpoint_calls,
        'candidate_imports_or_execution':0,'WindowsJob_is_OS_isolation':False,
        'execution_gate':'blocked_until_Root_source_review_and_narrow_trusted_diagnostic_phase_readonly_asset_mapping_current_OS_proof',
        'existing_boundary':'WSL+bubblewrap+seccomp verified TorchCPU proof reused; no new environment required',
        'concrete_field_gap':['existing worker entrypoint src/algorithm.py vs new src/diagnostic.py',
            'existing image fit/predict sample protocol vs run_diagnostic(request,output_dir)',
            'need exact readonly feature/checkpoint/metadata alias mappings and per-invocation namespace/native/cleanup proof']}


def run(binding_path,digest):
    from .coding import CodexCandidateBuilder
    from .planning import PlanProposal
    from .candidates import SeedSnapshot,CandidateStore
    from .codex_transport import CodexCliTransport
    from .cancellable_process_runner import CancellableCpuWorkerExecutor
    bp=pin(binding_path);require(bp['sha256']==digest,'Root_codegen_binding_SHA');binding=checked(bp)
    require(binding['review_state']=='Root_reviewed_frozen' and binding['purpose']=='one_originalTRAIN_paired_response_diagnostic_codegen_data_only_v1','Root_codegen_review')
    source_check(binding);save(HERE/'codegen-once-claim-v1.json',{'binding':bp,'UTC':now(),'AI_requests_exact':1,'candidate_execution':False})
    started=time.monotonic();result={'state':'failed_codegen_preserved_no_retry','binding':bp,'started_UTC':now(),
        'requested_model':'gpt-6.1-sol','reasoning_effort':'medium','actual_backend_model':None,
        'candidate_execution':False,'new_optimizer_updates':0,'new_7B_forwards':0,'new_DEV_inference':0}
    scope=_OneCodegenScope();done=threading.Event();executor=None;builder=None
    try:
        require(not (HERE/'STOP').exists(),'STOP_before_codegen')
        native=checked(binding['native_registration'])
        executor=CancellableCpuWorkerExecutor(HERE/'native-runs',execution_enabled=True,timeout_seconds=300,
            memory_limit_mb=4096,max_output_bytes=2*1024**2,worker_module='mnc_harness.codex_worker',
            module_search_paths=(ROOT,),max_cpu_threads=2,cancellation_scope=scope,cancellation_role='codegen')
        transport=CodexCliTransport(HERE/'native-runs',Path(native['executable']['path']),auth_home=Path(native['auth_home']),
            model='gpt-6.1-sol',reasoning_effort='medium',execution_enabled=True,executor=executor,timeout_seconds=300,memory_limit_mb=4096)
        require(transport._snapshot['executable_sha256']==native['executable']['sha256']
            and transport._snapshot['package_sha256']==native['package']['sha256'],'exact_existing_native_codegen_bytes')
        contract=checked(binding['diagnostic_contract']);prefix=RULES+'\nIMMUTABLE_DIAGNOSTIC_CONTRACT\n'+json.dumps(contract,ensure_ascii=False,allow_nan=False)+'\n'
        class OneFileTransport:
            execution_enabled=True
            fingerprint=hashlib.sha256((transport.fingerprint+hashlib.sha256(prefix.encode()).hexdigest()).encode()).hexdigest()
            def readiness(self):return {'ready':True,'bounded_onefile_codegen':True}
            def __call__(self,request):
                response=transport({'prompt':prefix+request['prompt'],'schema':request['schema']})
                if isinstance(response,dict) and response.get('cleanup_verified') is True and isinstance(response.get('proposal'),dict):
                    save(HERE/'generated-proposal-data-v1.json',response['proposal'])
                return response
        builder=CodexCandidateBuilder(HERE/'builder',OneFileTransport(),execution_enabled=True)
        require(builder.status()['request_count']==0,'one_builder_call_not_previously_consumed')
        seed=SeedSnapshot(root=Path(binding['seed']['root']),allowed_files=(TARGET,),expected_fingerprint=binding['seed']['expected_fingerprint'])
        proposal=PlanProposal.model_validate_json(Path(binding['reviewed_coding_method']['path']).read_text(encoding='utf-8'))
        def watch_stop():
            while not done.wait(.1):
                if (HERE/'STOP').exists():scope.stop();return
        watcher=threading.Thread(target=watch_stop,daemon=True);watcher.start()
        outcome=builder(proposal,seed)
        require(outcome.cleanup_verified is True and scope.lease is not None
            and scope.lease.finished is True and scope.lease.cleanup_verified is True,'native_codegen_closed_cleanup')
        status=builder.status()
        require(status['request_count']==1 and status['unknown_usage_records']==0
            and status['reconciliation_required'] is False,'one_codegen_cost_closed')
        require(len(outcome.changes)==1 and outcome.changes[0].path==TARGET,'one_diagnostic_source_change_only')
        store=CandidateStore(ROOT/'runtime/surface7b-train-response-codegen-v2/candidates')
        snapshot=store.materialize(seed,outcome.changes,proposal_ref=binding['reviewed_coding_method']['sha256'],proposal=proposal)
        result['candidate']={'fingerprint':snapshot.fingerprint,'workspace':str(snapshot.workspace),'manifest':pin(snapshot.manifest_path),'source':pin(snapshot.workspace/TARGET)}
        gate=static_gate(snapshot,contract,store);result['validation_gate']=save(HERE/'candidate-validation-gate-v1.json',gate)
        source_check(binding);require(not (HERE/'STOP').exists(),'STOP_after_codegen')
        result.update(state='complete_one_codegen_candidate_materialized_static_only_execution_blocked',CLI_requested_model_accepted=True)
    except BaseException as error:result.update(error_type=type(error).__name__,error_code=str(error)[:200])
    finally:
        done.set()
        result['builder_status']=None if builder is None else builder.status()
        result['resource_lease']=None if scope.lease is None else scope.lease.metadata()
        if executor is not None and executor.last_receipt_path is not None:result['native_worker_receipt']=pin(executor.last_receipt_path)
        result.update(ended_UTC=now(),elapsed_seconds=time.monotonic()-started)
        save(HERE/'codegen-result-v1.json',result)
    return 0 if result['state']=='complete_one_codegen_candidate_materialized_static_only_execution_blocked' else 1
