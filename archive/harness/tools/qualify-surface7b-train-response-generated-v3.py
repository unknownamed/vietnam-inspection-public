"""Static-only qualification of one preserved generated diagnostic; no AI retry."""
from pathlib import Path
import argparse
import ast
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mnc_harness.surface7b_continued400_transition_v1 import pin, checked, save, require, now
from mnc_harness.surface7b_train_response_codegen_v2 import source_check
from mnc_harness.candidates import CandidateStore, CandidateSnapshot, SeedSnapshot, SourceChange
from mnc_harness.planning import PlanProposal

OLD = ROOT/'qa-output/surface7b-train-response-codegen-v2'
HERE = ROOT/'qa-output/surface7b-train-response-generated-v3'
TARGET = 'src/diagnostic.py'
ORIGINAL_FP = '8240d80767071ea0b1654f8c35b8596abc66187a59ebfb963161e46c9ec358d8'
ORIGINAL_SHA = 'c6b5a153353a30b203bf966e7a079d95b067f67405ada72070cb728040071ec9'
CONTRACT_SHA = '5c8c081b8575920ebc722865456aafe08217acb6108f7edc651838487af5ac87'
BAD_BASE = "BASE_INIT_SHA='1b9f733243ccff359c60353e63241c9ada593b04eeabd3b04fd23a'"
GOOD_BASE = "BASE_INIT_SHA='1b9f733243ccff359c60353e63241c9ada593b04eeabd3b4444514f77b4fd23a'"
EXPECTED = {
    'codegen-result-v1.json': 'eb2f0e34f60154d8da3fd5f2e2c5e812d0d3e072a085785a667680d7f5f10689',
    'owned-codegen-completion-v1.json': '2d06065fbd0e87232f08cac136af1db320e617ec2dda46d51eed29707ec807f2',
    'Root-codegen-binding-v1.json': '7fe299a09368587fdcef13ddb224e079f821f666d35a7ea53288155e1b77c86f',
}


def exact_old(name):
    ref = pin(OLD/name)
    require(ref['sha256'] == EXPECTED[name], 'v3_exact_closed_'+name)
    return ref, checked(ref)


def snapshot_of(data):
    manifest = checked(data['manifest'])
    return CandidateSnapshot(fingerprint=data['fingerprint'], workspace=Path(data['workspace']),
        manifest_path=Path(data['manifest']['path']), baseline_fingerprint=manifest['baseline_fingerprint'],
        file_hashes=manifest['file_hashes'], manifest_sha256=data['manifest']['sha256'])


def narrow_gate(snapshot, contract, store, original_raw):
    """Keep every v2 check; permit only two exact reviewed metadata/mode uses."""
    store.verify(snapshot)
    require(set(snapshot.file_hashes) == {TARGET}, 'v3_only_diagnostic_candidate_file')
    path = snapshot.workspace/TARGET
    raw = path.read_bytes()
    require(raw == original_raw.replace(BAD_BASE.encode(), GOOD_BASE.encode()), 'v3_only_BASE_provenance_repair')
    tree = ast.parse(raw.decode('utf-8'))
    functions = {n.name:n for n in tree.body if isinstance(n, ast.FunctionDef)}
    require('make_model' in functions and 'run_diagnostic' in functions, 'v3_diagnostic_interface')
    require(hashlib.sha256(ast.dump(functions['make_model'], include_attributes=False).encode()).hexdigest()
        == contract['frozen_make_model_AST_SHA'], 'v3_frozen_constructor_AST')
    for name, digest in contract['frozen_helper_AST_SHA'].items():
        require(name in functions and hashlib.sha256(ast.dump(functions[name], include_attributes=False).encode()).hexdigest()
            == digest, 'v3_frozen_helper_AST_'+name)
    args = functions['run_diagnostic'].args
    require([a.arg for a in args.args] == ['request','output_dir'] and args.vararg is args.kwarg is None,
        'v3_exact_interface')
    parents = {id(child):node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    sys_imports = [n for n in ast.walk(tree) if isinstance(n, ast.Import)
        and any(a.name == 'sys' for a in n.names)]
    require(len(sys_imports) == 1 and sys_imports[0].lineno == 9
        and len(sys_imports[0].names) == 1 and sys_imports[0].names[0].asname is None, 'v3_exact_sys_import')
    sys_uses = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == 'sys']
    require(len(sys_uses) == 1 and sys_uses[0].lineno == 259, 'v3_single_sys_metadata_use')
    parent = parents[id(sys_uses[0])]
    require(isinstance(parent, ast.Attribute) and parent.attr == 'byteorder'
        and isinstance(parent.ctx, ast.Load), 'v3_sys_byteorder_only')
    head = functions['_read_head']
    head_text = ast.get_source_segment(raw.decode('utf-8'), head)
    require(head_text.index('model=make_model(torch)') < head_text.index('model.load_state_dict(state,strict=True)')
        < head_text.index("require(fingerprint(model)==spec['state_SHA']") < head_text.index('model.eval().requires_grad_(False)'),
        'v3_reviewed_eval_after_strict_load_and_fingerprint')
    eval_calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
        and ((isinstance(n.func, ast.Name) and n.func.id == 'eval')
             or (isinstance(n.func, ast.Attribute) and n.func.attr == 'eval'))]
    require(len(eval_calls) == 1, 'v3_exactly_one_reviewed_eval_mode_call')
    allowed_eval = eval_calls[0]
    require(allowed_eval.lineno == 194 and isinstance(allowed_eval.func, ast.Attribute)
        and isinstance(allowed_eval.func.value, ast.Name) and allowed_eval.func.value.id == 'model'
        and not allowed_eval.args and not allowed_eval.keywords
        and allowed_eval in list(ast.walk(head)), 'v3_exact_read_head_model_eval_no_arguments')
    allowed = {'torch','numpy','pathlib','hashlib','json','math','os','stat','time','struct','collections',
               'typing','dataclasses','io','array','contextlib'}
    forbidden = {'exec','eval','compile','__import__','getattr','setattr','delattr','system','popen','Popen',
                 'fork','spawn','kill','killpg','backward','step','train','DataLoader','save'}
    checkpoint_calls = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if node is sys_imports[0]:
                continue
            modules = [x.name for x in node.names] if isinstance(node, ast.Import) else [node.module or '']
            require(all(x.split('.')[0] in allowed and not x.startswith('torch.optim') for x in modules),
                'v3_candidate_import_allowlist')
        if isinstance(node, ast.Attribute):
            require(node.attr not in {'optim','cuda'}, 'v3_no_optimizer_or_CUDA_attributes')
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ''
            require(name not in forbidden or node is allowed_eval, 'v3_candidate_forbidden_call_'+name)
            if name == 'load':
                require(isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == 'torch', 'v3_only_torch_checkpoint_load')
                keywords = {k.arg:k.value for k in node.keywords}
                require(isinstance(keywords.get('weights_only'), ast.Constant) and keywords['weights_only'].value is True
                    and isinstance(keywords.get('map_location'), ast.Constant) and keywords['map_location'].value == 'cpu',
                    'v3_weights_only_CPU_checkpoint_load')
                checkpoint_calls += 1
    require(checkpoint_calls >= 1, 'v3_checkpoint_load_declared')
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue
        if isinstance(node, ast.Assign):
            ast.literal_eval(node.value)
            continue
        raise ValueError('v3_no_top_level_execution')
    require(not any(isinstance(n, ast.Name) and n.id == 'BASE_INIT_SHA' and isinstance(n.ctx, ast.Load)
        for n in ast.walk(tree)), 'v3_BASE_constant_is_unused_metadata')
    return {'syntax_only':True, 'candidate_imports_or_execution':0,
        'only_delta':'restore unused BASE_INIT_SHA to exact seed literal',
        'narrow_exceptions':{'sys':'one sys.byteorder metadata read at line259',
            'eval':'one _read_head model.eval() no arguments at line194 after strict state load/fingerprint'},
        'checkpoint_calls_weights_only_CPU':checkpoint_calls,
        'all_other_v2_invariants_retained':True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualify', action='store_true')
    args = parser.parse_args()
    if not args.qualify:
        return 0
    result_ref, closed = exact_old('codegen-result-v1.json')
    completion_ref, completion = exact_old('owned-codegen-completion-v1.json')
    binding_ref, binding = exact_old('Root-codegen-binding-v1.json')
    source_check(binding)
    require(completion['transition_result'] == result_ref and completion['cleanup_verified'] is True
        and completion['source_post_verified'] is True and completion['cleanup'] == {'cleanup_verified':True,'remaining_processes':0},
        'v3_closed_codegen_Job_cleanup')
    require(closed['state'] == 'failed_codegen_preserved_no_retry' and closed['candidate_execution'] is False
        and closed['error_code'] == 'continued400_transition_candidate_import_allowlist', 'v3_preserved_original_gate_failure')
    require(closed['builder_status'] == {'request_count':1,'reported_tokens':32740,'unknown_usage_records':0,
        'reconciliation_required':False} and closed['resource_lease']['finished'] is True
        and closed['resource_lease']['cleanup_verified'] is True, 'v3_one_closed_builder_cost_and_lease')
    original = closed['candidate']
    require(original['fingerprint'] == ORIGINAL_FP and original['source']['sha256'] == ORIGINAL_SHA
        and original['source']['bytes'] == 26343, 'v3_exact_Root_reviewed_original')
    old_store = CandidateStore(ROOT/'runtime/surface7b-train-response-codegen-v2/candidates')
    old_snapshot = snapshot_of(original)
    old_store.verify(old_snapshot)
    require(pin(original['source']['path']) == original['source'], 'v3_exact_original_source_pin')
    original_raw = Path(original['source']['path']).read_bytes()
    require(original_raw.count(BAD_BASE.encode()) == 1 and GOOD_BASE.encode() not in original_raw, 'v3_one_unused_BASE_typo')
    seed_source = Path(binding['seed']['root'])/TARGET
    require(GOOD_BASE in seed_source.read_text(encoding='utf-8'), 'v3_exact_seed_provenance_literal')
    contract_ref = binding['diagnostic_contract']
    require(contract_ref['sha256'] == CONTRACT_SHA, 'v3_exact_frozen_contract')
    contract = checked(contract_ref)
    manifest = checked(original['manifest'])
    proposal = PlanProposal.model_validate_json(json.dumps(manifest['proposal'], ensure_ascii=False))
    new_store = CandidateStore(ROOT/'runtime/surface7b-train-response-generated-v3/candidates')
    derivative = new_store.materialize(SeedSnapshot(root=old_snapshot.workspace, allowed_files=(TARGET,),
        expected_fingerprint=ORIGINAL_FP), (SourceChange(path=TARGET, prior_sha256=ORIGINAL_SHA,
        source=original_raw.decode('utf-8').replace(BAD_BASE, GOOD_BASE)),),
        proposal_ref=binding['reviewed_coding_method']['sha256'], proposal=proposal)
    checks = narrow_gate(derivative, contract, new_store, original_raw)
    source_check(binding);old_store.verify(old_snapshot);new_store.verify(derivative)
    HERE.mkdir(exist_ok=True)
    report = {'state':'qualified_reviewed_derivative_static_only_execution_blocked', 'UTC':now(),
        'validator':pin(__file__), 'preserved_codegen_result':result_ref, 'preserved_owned_completion':completion_ref,
        'preserved_binding':binding_ref, 'contract':contract_ref, 'original_candidate':original,
        'derivative':{'fingerprint':derivative.fingerprint,'workspace':str(derivative.workspace),
            'manifest':pin(derivative.manifest_path),'source':pin(derivative.workspace/TARGET)},
        'checks':checks, 'new_AI_calls':0, 'original_AI_calls_preserved':1, 'original_tokens_preserved':32740,
        'new_model_or_feature_payload_reads':0, 'candidate_execution':False, 'execution_authority':False,
        'next_gate':'Root source review plus exact narrow trusted OS-worker/read-only asset binding and current isolation proof'}
    receipt = save(HERE/'source-validation-receipt-v1.json', report)
    print(json.dumps({'state':report['state'],'receipt':receipt,'derivative':report['derivative']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
