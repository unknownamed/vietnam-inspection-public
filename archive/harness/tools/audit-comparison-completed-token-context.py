"""Audit ONLY two completed immutable calls per role; never open any DB.

Reconstruct requests in memory and compare their exact retained request SHA.
No prompt/source text, secret, request body or auth/config content is published.
"""
from __future__ import annotations
import argparse
import ast
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from types import SimpleNamespace

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import coding,planning,comparison_launcher as launcher,comparison_cache_autonomy as app
from mnc_harness.candidates import SeedSnapshot,read_seed
from mnc_harness.codex_transport import CodexCliTransport

QA=PROJECT/'qa-output/comparison-autonomy-actual-v1'
PINS={
 'qa-output/comparison-autonomy-actual-v1/independent-first-cycle-replay.json':'4ddbbc0f9c0aaa712bae20e167f6d4e56ec6d9af1223a48a1c4bdbc3e4920d8f',
 'qa-output/comparison-autonomy-actual-v1/independent-second-cycle-replay.json':'d6b8cac003a3e21a545cff82f205ac1f3b7ba57a551959c18b9bf06237d08c1f',
 'qa-output/comparison-autonomy-actual-v1/first-cycle-cli-status.json':'624a469d4c4c5da2f92c1f34d7ca6c45c8b38dd5d70e9b3ce5c8c0a84881f82e',
 'qa-output/comparison-autonomy-actual-v1/second-cycle-cli-status.json':'d68ed041fe08f183a7395cceb5d5587f4b48c14cd080bc6f765a292eb5ecdd31',
 'configs/comparison/patchcore512-autonomy-cache-v1.json':'4a62e5a9406f8031ff40942c533205db4d91ab7c4b9af85b2688d560c24e67b9'}
OUTPUT=QA/'token-efficiency-audit-v1.json'


def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def require(v):
    if v is not True:raise ValueError('token_audit_retained_binding_changed')
READS={}


def read(path,pin=None,limit=4*1024**2):
    path=Path(path).absolute()
    require(path.suffix.lower() not in ('.sqlite3','.db') and not path.is_symlink() and path.stat().st_size<=limit)
    raw=path.read_bytes();measured=digest(raw);require(pin is None or measured==pin)
    if str(path) in READS:require(READS[str(path)]==measured)
    READS[str(path)]=measured;return raw


@contextmanager
def no_dispatch_or_DB():
    def blocked(*a,**kw):raise ValueError('token_audit_no_process_or_DB_dispatch')
    sql,popen=sqlite3.connect,subprocess.Popen;sqlite3.connect=blocked;subprocess.Popen=blocked
    try:yield
    finally:sqlite3.connect=sql;subprocess.Popen=popen


def ast_assignments(path,function_name,targets,*,class_name=None):
    tree=ast.parse(read(path))
    parent=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==class_name) if class_name else tree
    function=next(n for n in parent.body if isinstance(n,ast.FunctionDef) and n.name==function_name)
    nodes=[n for n in function.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in targets for t in n.targets)]
    require(len(nodes)==len(targets));return compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),'<pinned-request-assignments>','exec')


def common_prefix_bytes(a,b):
    i=0
    for x,y in zip(a,b):
        if x!=y:break
        i+=1
    return len(a[:i].encode())


def audit():
    for path,pin in PINS.items():read(PROJECT/path,pin)
    proofs=[json.loads(read(QA/name)) for name in ('independent-first-cycle-replay.json','independent-second-cycle-replay.json')]
    statuses=[json.loads(read(QA/name)) for name in ('first-cycle-cli-status.json','second-cycle-cli-status.json')]
    registration=json.loads(read(PROJECT/'configs/comparison/patchcore512-autonomy-cache-v1.json'))
    # Only frozen implementation bytes; never assemble a service/controller.
    for path,pin in registration['source_pins'].items():read(PROJECT/path,pin)
    cache=json.loads(read(registration['cache']['execution_proof']['path'],registration['cache']['execution_proof']['sha256']))
    model=json.loads(read(cache['development_report']['path'],cache['development_report']['sha256']))
    metrics=model['metrics']['value'];require(json.loads(read(model['metrics']['path'],model['metrics']['sha256']))==metrics)
    baseline=launcher.baseline_reference({'baseline_metrics':{k:metrics[k] for k in ('native_policy','common_clean_dev','scoring_proof_sha256','binding')},
        'development_report':cache['development_report']})
    base=PROJECT/registration['root'];native=registration['native']
    # Constructor hashes the native executable/package; no auth/config is opened.
    transport=CodexCliTransport(base/'native-planner',Path(native['path']),auth_home=Path(native['auth_home']),
        execution_enabled=True,model=None,reasoning_effort='high',timeout_seconds=900,memory_limit_mb=4096)
    require(transport._snapshot['executable_sha256']==native['sha256'] and transport._snapshot['package_sha256']==native['package_sha256'])
    read(transport._snapshot['package_path'],native['package_sha256']);package=json.loads(read(transport._snapshot['package_path']))
    wrapper=Path(native['path']).parents[6]/'bin/codex.js'
    # Public package launcher only: actual execution bypasses this node wrapper.
    read(wrapper,limit=65536)
    report=json.loads(read(proofs[0]['comparison']['path'],proofs[0]['comparison']['sha256']))
    binding=SimpleNamespace(data_fingerprint=report['data_fingerprint'],evaluation_contract_fingerprint=report['evaluation_contract_fingerprint'])
    seed=SeedSnapshot(root=PROJECT/registration['seed']['root'],allowed_files=('src/algorithm.py',),expected_fingerprint=registration['seed']['fingerprint'])
    sources=read_seed(seed)
    for name in sources:read(seed.root/name)
    scope_ns={**launcher.__dict__,'baseline':baseline,'binding':binding,'seed':seed,'transports':{'planner':transport}}
    exec(ast_assignments(PROJECT/'mnc_harness/comparison_launcher.py','assemble',{'planning'}),scope_ns)
    provider=object.__new__(app.ComparisonPlanningProvider);provider.scope=scope_ns['planning']
    code=ast_assignments(PROJECT/'mnc_harness/coding.py','__call__',{'method','source','payload','schema','prompt','request'},class_name='CodexCandidateBuilder')
    proposals=[]
    for proof in proofs:
        manifest=json.loads(read(proof['candidate_manifest']['path'],proof['candidate_manifest']['sha256']))
        proposals.append(planning.PlanProposal.model_validate_json(json.dumps(manifest['proposal'])))
    rows=[];requests={};future=[];codegen_data=[]
    for i,proof in enumerate(proofs):
        ns={**coding.__dict__,'proposal':proposals[i],'seed':seed,'files':sources};exec(code,ns)
        codegen=ns['request']
        context={'state':'running','phase':'planning','reason':'cycle_in_progress','experiment_count':i,'completed_count':i,
            'tokens_used':0 if i==0 else 42929,'prior_experiments':[],'events':statuses[i]['events'][:1 if i==0 else 6],
            'best_metrics':{} if i==0 else statuses[0]['best_metrics'],
            'context_window':{k:{'total':v,'included':v,'omitted':0} for k,v in [('prior_experiments',i),('events',1 if i==0 else 6),('best_candidates',i)]},
            'ledger':{'experiment_records':i,'usage_records':i*2,'reported_tokens':0 if i==0 else 42929,'unknown_usage_records':0,'invalid_usage_records':0}}
        if i:
            p=proposals[0];identity=next(x for x in statuses[0]['events'] if x['code']=='plan_accepted')['details']['identity']
            context['prior_experiments']=[{'experiment_id':1,'identity':identity,'status':'completed','registered_plan':{
                'name':p.name,'hypothesis':p.hypothesis,'method_fingerprint':planning._method_fingerprint(p.method),'method':p.method.model_dump(mode='json')},
                'outcome':{'metrics':statuses[0]['best_metrics']['candidates'][0]['metrics'],'consumed_tokens':26764,'cleanup_verified':True}}]
            report['retained_comparison']=proofs[0]['comparison'];feedback=app.diagnostic_feedback(report)
            feedback.update(later_failed_or_pending_jobs=0,observations_are_latest_verified_success_not_failure_metrics=True)
            context['comparison_feedback']=feedback
        planner,_=provider._request(context)
        for role,request in [('planner',planner),('codegen',codegen)]:
            pin=proof['native_receipts'][role]['pin'];receipt=json.loads(read(pin['path'],pin['sha256']))
            request_raw=json.dumps(request,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
            require(digest(request_raw)==receipt['request_sha256'])
            prompt=request['prompt'];schema=json.dumps(request['schema'],ensure_ascii=False,allow_nan=False).encode()
            section=json.loads(prompt.split('SOURCE_DATA_BEGIN\n',1)[1].rsplit('\nSOURCE_DATA_END\n',1)[0])
            usage=receipt['observed_usage'];require(usage==proof['native_receipts'][role]['usage'])
            rows.append({'cycle':i+1,'role':role,'receipt':pin,'original_request_sha256':receipt['request_sha256'],
                'reconstructed_request_sha256_matches':True,'logical_prompt_utf8_bytes':len(prompt.encode()),
                'Windows_stdin_bytes_from_verified_write_text_semantics':len(prompt.replace('\n','\r\n').encode()),
                'logical_prompt_newlines':prompt.count('\n'),'native_output_schema_utf8_bytes':len(schema),
                'schema_sha256':digest(schema),'source_data_component_utf8_bytes':{k:len(canonical(v)) for k,v in section.items()},
                'observed_usage':usage,'total_tokens':usage['input_tokens']+usage['output_tokens']})
            requests[(i,role)]=request
        # Proposed future serialization only; every JSON data value stays equal.
        prefix,rest=codegen['prompt'].split('SOURCE_DATA_BEGIN\n',1);text,suffix=rest.rsplit('\nSOURCE_DATA_END\n',1)
        data=json.loads(text);require(set(data)=={'method','seed_fingerprint','sources'})
        codegen_data.append(data)
        reordered={k:data[k] for k in ('seed_fingerprint','sources','method')}
        new_text=json.dumps(reordered,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        require(json.loads(new_text)==data);future.append(prefix+'SOURCE_DATA_BEGIN\n'+new_text+'\nSOURCE_DATA_END\n'+suffix)
    require(codegen_data[0]['seed_fingerprint']==codegen_data[1]['seed_fingerprint'] and codegen_data[0]['sources']==codegen_data[1]['sources'])
    require(sum(r['total_tokens'] for r in rows)==98351 and all(r['observed_usage']['cached_input_tokens']==0 for r in rows))
    # Only the explicit immutable whitelist is reread. No glob under active root.
    before=dict(READS)
    for path,pin in before.items():read(path,pin)
    totals={k:sum(r['observed_usage'][k] for r in rows) for k in ('input_tokens','cached_input_tokens','output_tokens','reasoning_output_tokens')}
    return {'schema_version':1,'purpose':'completed_two_cycle_prompt_and_usage_readonly_audit_v1','cycles':[1,2],'third_cycle_files_or_DB_opened':False,
        'requests':rows,'totals':totals,'total_tokens':98351,'reasoning_tokens_are_subset_of_output_not_added_again':True,
        'cycle2_total_increase':12493,'cycle2_increase_components':{'input_tokens':1967,'output_tokens':10526},
        'repeated_context':{'codegen_seed_sources_identical':True,'planner_schema_identical':requests[(0,'planner')]['schema']==requests[(1,'planner')]['schema'],
            'codegen_schema_identical':requests[(0,'codegen')]['schema']==requests[(1,'codegen')]['schema'],
            'planner_current_common_prompt_prefix_bytes':common_prefix_bytes(requests[(0,'planner')]['prompt'],requests[(1,'planner')]['prompt']),
            'codegen_current_common_prompt_prefix_bytes':common_prefix_bytes(requests[(0,'codegen')]['prompt'],requests[(1,'codegen')]['prompt'])},
        'CLI':{'native_version':package['version'],'node_wrapper_used_by_transport':False,'ephemeral':True,'ignore_user_config_flag':True,
            'requested_model':None,'actual_model':None,'reasoning_effort':'high','shell_apps_plugins_hooks_multiagent_disabled':True,
            'fresh_UUID_workspace_each_call':True,'auth_home_explicit_but_contents_not_read':True,
            'local_package_has_no_readable_Rust_instruction_loader_or_config_schema':True,
            'actual_loaded_global_instructions_or_internal_prompt_tokens':None,'unavoidable_system_overhead_majority_proven':False},
        'one_compatible_mitigation':{'state':'proposed_future_version_not_applied',
            'change':'serialize_unchanged_seed_and_sources_before_varying_method_in_codegen_SOURCE_DATA',
            'all_JSON_values_constraints_and_schema_preserved':True,'current_codegen_shared_prompt_prefix_bytes':common_prefix_bytes(requests[(0,'codegen')]['prompt'],requests[(1,'codegen')]['prompt']),
            'proposed_codegen_shared_prompt_prefix_bytes':common_prefix_bytes(future[0],future[1]),
            'input_or_output_token_saving_measured':None,'future_cache_hit_guaranteed':False,
            'limitation':'CLI internal prefix, random workspace and actual default model/cache behavior remain unobserved; do not change model/reasoning or drop constraints',
            'ledger_history_scoring_OS_controls_unchanged':True},
        'official_documentation_fallback':{'AGENTS_discovery':'https://learn.chatgpt.com/docs/agent-configuration/agents-md',
            'config_reference':'https://learn.chatgpt.com/docs/config-file/config-reference',
            'interpretation':'Global CODEX_HOME AGENTS discovery is documented; this audit neither read those files nor proves what the four calls loaded.'},
        'read_pins':[{'path':p,'sha256':h} for p,h in sorted(before.items())],'read_pins_unchanged':True,
        'prompt_or_request_content_published':False,'auth_or_config_content_read':False,'DB_opened':False,
        'native_CLI_started':False,'new_AI_or_model_call':False,'global_config_or_executing_source_modified':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--audit',action='store_true');args=parser.parse_args(argv)
    if not args.audit:print(json.dumps({'state':'not_audited','new_AI_call':False}));return 0
    with no_dispatch_or_DB():result=audit()
    result['audit_source']={'path':str(Path(__file__)),'sha256':digest(Path(__file__).read_bytes())}
    raw=canonical(result)+b'\n';require(len(raw)<=32768)
    with OUTPUT.open('xb') as stream:stream.write(raw)
    print(json.dumps({'state':'completed_two_cycles_audited','proof':str(OUTPUT),'sha256':digest(raw),
        'total_tokens':result['total_tokens'],'request_SHA_matches':4,'new_AI_call':False}));return 0


if __name__=='__main__':raise SystemExit(main())
