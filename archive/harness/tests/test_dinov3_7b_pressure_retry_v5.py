"""Exact pressure-stop recovery only: retained metadata, no ML, SSH or writes."""
import ast
import builtins
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(relative, name):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def material():
    worker = load('tools/lab-dinov3-7b-train-v5.py', '_retry5_test_worker')
    parent = load('tools/run-lab-dinov3-7b-train-v5.py', '_retry5_test_parent')
    contract = load('mnc_harness/dinov3_7b_train_contract_v1.py', '_retry5_test_contract')
    evidence = {}
    for name, (relative, pin) in worker.PROOFS.items():
        raw = (ROOT / relative).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == pin
        evidence[name] = json.loads(raw)
    local = ROOT / 'runtime/dinov3-7b-train-v2'
    registration = json.loads((local / 'registration.json').read_bytes())
    ledger = json.loads((local / 'ledger.json').read_bytes())
    tips = json.loads((local / 'phase-pointers.json').read_bytes())
    assert worker.sha(worker.canonical(ledger)) == worker.ORIGINAL_LEDGER_SHA
    return SimpleNamespace(w=worker, p=parent, c=contract, evidence=evidence,
                           registration=registration, ledger=ledger, tips=tips)


def prior_args(m, evidence=None):
    value = m.evidence if evidence is None else evidence
    return [value[name] for name in m.w.PROOFS]


def reconcile(m):
    return m.p.reconciled_ledger(m.c, m.registration, m.ledger, m.tips, m.evidence)


def reserved(m):
    ledger, _ = reconcile(m)
    return m.c.reserve_attempt(
        ledger, m.registration, attempt_id='00000000-0000-4000-8000-c5a273a63a0f',
        phase='final', owner={'controller_pid': 123, 'source_sha256': 'a' * 64},
        requested_wall_seconds=3600, predecessor_sha256=None, max_updates=1)


def test_actual_retained_exit_is_later_authority_and_does_not_make_original_success(material):
    m = material
    original, outer, exit_proof, closure = prior_args(m)
    before = deepcopy(m.evidence)
    claim = m.w.validate_prior_exit(original, outer, exit_proof, closure)
    assert m.w.sha(m.w.canonical(claim)) == m.w.CLAIM_SHA
    assert outer['state'] == 'not_qualified' and outer['cleanup_verified'] is False
    assert all(a['receipt']['worker_cleanup_verified'] is False for a in original['audits'])
    assert m.evidence == before


@pytest.mark.parametrize('damage', [
    'raw_cleanup', 'actual_claim', 'original_elapsed', 'summary_source',
    'raw_cgroup', 'fresh_order', 'closure_source', 'foreign_touched',
    'missing_second_audit', 'missing_owner_lock', 'original_guard_source',
    'recorded_identity', 'local_controller_live',
])
def test_damaged_prior_claim_cost_source_or_cleanup_evidence_is_rejected(material, damage):
    m = material
    value = deepcopy(m.evidence)
    original, outer, exit_proof, closure = prior_args(m, value)
    if damage == 'raw_cleanup':
        original['audits'][0]['receipt']['worker_cleanup_verified'] = True
    elif damage == 'actual_claim':
        original['audits'][-1]['receipt']['training_claim']['job_id'] = 'other-job'
    elif damage == 'original_elapsed':
        outer['elapsed_wall_seconds'] = 0
    elif damage == 'summary_source':
        exit_proof['two_fresh_POST_AUDIT_summaries'][0]['source_pins_unchanged'] = False
    elif damage == 'raw_cgroup':
        exit_proof['raw_observations'][1]['cgroup_members'] = [123]
    elif damage == 'fresh_order':
        rows = exit_proof['two_fresh_POST_AUDIT_summaries']
        rows[1]['observed_monotonic'] = rows[0]['observed_monotonic']
    elif damage == 'closure_source':
        closure['original_registration_sha256_unchanged'] = '0' * 64
    elif damage == 'foreign_touched':
        closure['foreign_processes_touched'] = True
    elif damage == 'missing_second_audit':
        exit_proof['raw_observations'].pop()
    elif damage == 'original_guard_source':
        original['spec']['guardian_sha256'] = '0' * 64
    elif damage == 'recorded_identity':
        exit_proof['recorded_original_identity_keys'][1][2] += 1
    elif damage == 'local_controller_live':
        exit_proof['local_controller_absence_after']['present'] = True
    else:
        del closure['original_two_locks_held']
    with pytest.raises((ValueError, KeyError)):
        m.w.validate_prior_exit(*prior_args(m, value))


def test_reconciliation_only_releases_ownership_and_preserves_failed_accounting(material):
    m = material
    before = deepcopy((m.registration, m.ledger, m.tips, m.evidence))
    result, supplement = reconcile(m)
    assert m.w.validate_retry_prefix(result, m.registration) is True
    assert result['elapsed_wall_seconds'] == 122.125
    assert result['attempts'][0] == m.ledger['attempts'][0]
    old, new = deepcopy(m.ledger['attempts'][1]), deepcopy(result['attempts'][1])
    assert old.pop('status') == 'cleanup_unknown' and new.pop('status') == 'finished'
    assert old.pop('cleanup_verified') is False and new.pop('cleanup_verified') is True
    assert old == new and old['outcome'] == 'failed' and old['elapsed_wall_seconds'] == 119.875
    assert result['active'] is None and all(v is None for v in result['tips'].values())
    assert supplement == m.w.cleanup_supplement()
    assert supplement['qualified_optimizer_steps'] == 0
    assert supplement['original_raw_worker_cleanup_false_preserved'] is True
    assert supplement['automatic_followup_updates'] is False
    assert (m.registration, m.ledger, m.tips, m.evidence) == before


@pytest.mark.parametrize('damage', ['cost', 'claim_owner', 'cleanup', 'registration_source', 'tip', 'missing_proof'])
def test_reconciliation_rejects_any_changed_original_prefix_or_missing_authority(material, damage):
    m = material
    registration, ledger, tips, evidence = deepcopy((m.registration, m.ledger, m.tips, m.evidence))
    if damage == 'cost':
        ledger['elapsed_wall_seconds'] = 0
    elif damage == 'claim_owner':
        ledger['attempts'][1]['owner']['controller_pid'] = 0
    elif damage == 'cleanup':
        ledger['attempts'][1]['cleanup_verified'] = True
    elif damage == 'registration_source':
        registration['source_pins']['head_sha256'] = '0' * 64
    elif damage == 'tip':
        tips['final'] = {'checkpoint_sha256': '0' * 64}
    else:
        evidence.pop('prior-separate-exit.json')
    with pytest.raises((ValueError, KeyError)):
        m.p.reconciled_ledger(m.c, registration, ledger, tips, evidence)


def test_exact_reserved_third_attempt_is_one_first_update_from_zero(material):
    m = material
    value = reserved(m)
    assert m.c.validate_ledger(value, m.registration) == value
    assert m.w.validate_retry_prefix(value, m.registration, reserved=True) is True
    assert value['chunks_reserved'] == 3 and value['elapsed_wall_seconds'] == 122.125
    assert value['attempts'][-1]['max_updates'] == 1


@pytest.mark.parametrize('damage', ['updates', 'phase', 'wall', 'predecessor', 'prior_cost', 'active_owner'])
def test_first_update_gate_cannot_be_reused_for_a_larger_or_different_attempt(material, damage):
    m = material
    value = reserved(m)
    row = value['attempts'][-1]
    if damage == 'updates':
        row['max_updates'] = 100
    elif damage == 'phase':
        row['phase'] = 'fold0'
    elif damage == 'wall':
        row['requested_wall_seconds'] = 3599
    elif damage == 'predecessor':
        row['predecessor_sha256'] = '0' * 64
    elif damage == 'prior_cost':
        value['attempts'][1]['elapsed_wall_seconds'] = 0
    else:
        value['active']['owner_sha256'] = '0' * 64
    m.c._seal(value)
    with pytest.raises(ValueError):
        m.w.validate_retry_prefix(value, m.registration, reserved=True)


@pytest.fixture
def claim_material(material, monkeypatch):
    m = material
    n = m.w.namespace()
    cwd = str(n.ROOT / '00000000-0000-4000-8000-c5a273a63a0f')
    docs = {str(Path(cwd) / name): m.w.canonical(value) for name, value in m.evidence.items()}
    docs[str(Path(cwd) / 'externally-verified-exit-supplement.json')] = m.w.canonical(m.w.cleanup_supplement())
    pins = [(path, m.w.sha(raw)) for path, raw in docs.items()]
    spec = SimpleNamespace(cwd=cwd, command=SimpleNamespace(readonly_file_pins=pins))
    approval = {'ledger': reserved(m), 'registration': m.registration, 'chunk_index': 2,
                'phase': 'final', 'predecessor': None}
    previous = m.evidence['previous-terminal.json']['audits'][-1]['receipt']['training_claim']
    prior = {'path': str(n.ROOT / 'dinov3-7b-train-v1' / m.w.RUN / 'claims' / (m.w.FAILED + '.json')),
             'sha256': m.w.CLAIM_SHA, 'terminal_report_sha256': m.w.PROOFS['previous-terminal.json'][1]}
    def read(path, limit, pin=None):
        raw = docs[str(path)]
        m.w.require(len(raw) <= limit and m.w.sha(raw) == pin, 'test_exact_bounded_read_required')
        return raw
    monkeypatch.setattr(n, 'read', read)
    return SimpleNamespace(spec=spec, approval=approval, previous=deepcopy(previous),
                           terminal=deepcopy(m.evidence['previous-terminal.json']), prior=prior)


def test_failed_claim_is_replaced_only_with_all_pinned_external_exit_authority(material, claim_material):
    f = claim_material
    assert material.w.separate_exit_allowed(f.spec, f.approval, f.previous, f.terminal, f.prior) is True


@pytest.mark.parametrize('damage', ['proof_pin', 'supplement_pin', 'synthetic_claim', 'prior_path', 'wrong_index'])
def test_claim_exception_rejects_unpinned_authority_or_synthetic_previous_claim(material, claim_material, damage):
    f = claim_material
    if damage in ('proof_pin', 'supplement_pin'):
        name = 'prior-separate-exit.json' if damage == 'proof_pin' else 'externally-verified-exit-supplement.json'
        path = str(Path(f.spec.cwd) / name)
        f.spec.command.readonly_file_pins = [(p, '0' * 64 if p == path else pin)
                                            for p, pin in f.spec.command.readonly_file_pins]
    elif damage == 'synthetic_claim':
        f.previous['job_id'] = 'other-job'
    elif damage == 'prior_path':
        f.prior['path'] += '.other'
    else:
        f.approval['chunk_index'] = 3
    with pytest.raises(ValueError):
        material.w.separate_exit_allowed(f.spec, f.approval, f.previous, f.terminal, f.prior)


def capture_function_ast(monkeypatch, call, name):
    original = builtins.compile
    captured = []
    def compile(source, *args, **kwargs):
        if isinstance(source, ast.Module) and len(source.body) == 1 and isinstance(source.body[0], ast.FunctionDef):
            if source.body[0].name == name:
                captured.append(deepcopy(source.body[0]))
        return original(source, *args, **kwargs)
    monkeypatch.setattr(builtins, 'compile', compile)
    call()
    assert captured
    return captured[-1]


def test_claim_ast_changes_only_the_exact_prior_cleanup_exception(monkeypatch):
    w = load('tools/lab-dinov3-7b-train-v5.py', '_retry5_ast_worker')
    changed = capture_function_ast(monkeypatch, w.namespace, 'claim_chunk')
    basis = next(n for n in ast.parse((ROOT / w.BASE[0]).read_bytes()).body
                 if isinstance(n, ast.FunctionDef) and n.name == 'claim_chunk')
    removed = 0
    for node in ast.walk(changed):
        for _, children in ast.iter_fields(node):
            if isinstance(children, list):
                for child in list(children):
                    if isinstance(child, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'separate' for t in child.targets):
                        assert ast.unparse(child.value) == 'separate_exit_allowed(spec, approval, previous, terminal, prior)'
                        children.remove(child)
                        removed += 1
    restored = set()
    for node in ast.walk(changed):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'require':
            if len(node.args) == 2 and isinstance(node.args[1], ast.Constant):
                code = node.args[1].value
                if code in ('verified_prior_terminal_required', 'two_prior_owned_absences_required'):
                    assert isinstance(node.args[0], ast.BoolOp) and isinstance(node.args[0].op, ast.Or)
                    assert len(node.args[0].values) == 2 and ast.dump(node.args[0].values[1]) == ast.dump(ast.Name(id='separate', ctx=ast.Load()))
                    node.args[0] = node.args[0].values[0]
                    restored.add(code)
    assert removed == 1 and len(restored) == 2
    assert ast.dump(changed) == ast.dump(basis)


def test_parent_ast_retains_prior_claim_handling_and_all_execution_except_recovery_gate_and_limit(monkeypatch):
    p = load('tools/run-lab-dinov3-7b-train-v5.py', '_retry5_ast_parent')
    changed = capture_function_ast(monkeypatch, lambda: p.namespace(published=False), 'execute')
    basis = next(n for n in ast.parse((ROOT / p.BODY[0]).read_bytes()).body
                 if isinstance(n, ast.FunctionDef) and n.name == 'execute')
    original_gate = next(n for n in ast.walk(basis) if isinstance(n, ast.Call)
                         and isinstance(n.func, ast.Name) and n.func.id == 'require'
                         and len(n.args) == 2 and isinstance(n.args[1], ast.Constant)
                         and n.args[1].value == 'prior_failure_or_owner_requires_reviewed_recovery')
    sites = {'gate': 0, 'limit': 0}
    for n in ast.walk(changed):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'require':
            if len(n.args) == 2 and isinstance(n.args[1], ast.Constant) and n.args[1].value == 'prior_failure_or_owner_requires_reviewed_recovery':
                assert ast.unparse(n.args[0]) == 'retry_allowed(c, ledger, registration, tips)'
                n.args[0] = deepcopy(original_gate.args[0])
                sites['gate'] += 1
        if isinstance(n, ast.keyword) and n.arg == 'max_updates':
            assert isinstance(n.value, ast.Constant) and n.value.value == 1
            n.value = ast.parse("0 if operation=='finalize' else 1 if not ledger['attempts'] else 500", mode='eval').body
            sites['limit'] += 1
    assert sites == {'gate': 1, 'limit': 1}
    assert ast.dump(changed) == ast.dump(basis)


def test_default_parent_cli_is_inert_and_does_not_resolve_execution(monkeypatch, capsys):
    p = load('tools/run-lab-dinov3-7b-train-v5.py', '_retry5_inert_parent')
    def forbidden(*args, **kwargs):
        raise AssertionError('default CLI must not prepare, publish or execute')
    monkeypatch.setattr(p, 'namespace', forbidden)
    monkeypatch.setattr(p, 'publish_reconciliation', forbidden)
    assert p.main([]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value == {'state': 'inert_no_execution_or_metadata_writes', 'TRAIN_started': False}


def test_new_guard_bootstraps_through_actual_COMMON_load_guard_with_staged_basis(tmp_path):
    # This is the new three-file staging closure and actual helper ABI. It does
    # not repeat guardian resource tests or invoke prepare, native calls or ML.
    wrapper = tmp_path / 'lab_guard.py'
    wrapper.write_bytes((ROOT / 'mnc_harness/dinov3_7b_train_guard_v5.py').read_bytes())
    (tmp_path / 'guard-retry-basis.py').write_bytes(
        (ROOT / 'mnc_harness/dinov3_7b_train_guard_v4.py').read_bytes())
    (tmp_path / 'frozen-training-guard.py').write_bytes(
        (ROOT / 'profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py').read_bytes())
    original = ast.parse((ROOT / 'tools/run-lab-cuda-smoke.py').read_bytes())
    common = next(ast.literal_eval(n.value) for n in original.body if isinstance(n, ast.Assign)
                  and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'COMMON')
    helper = next(n for n in ast.parse(common).body if isinstance(n, ast.FunctionDef) and n.name == 'load_guard')
    def content(path, limit, expected):
        raw = Path(path).read_bytes()
        assert len(raw) <= limit and hashlib.sha256(raw).hexdigest() == expected
        return raw
    namespace = {'c': {'guard_path': str(wrapper), 'guard_sha256': hashlib.sha256(wrapper.read_bytes()).hexdigest()},
                 'content': content, 'importlib': __import__('importlib'), 'sys': sys}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[helper], type_ignores=[])),
                 'actual_COMMON_load_guard_retry5', 'exec'), namespace)
    guard = namespace['load_guard']()
    assert guard.fingerprint({'retry': 5}) == hashlib.sha256(guard.canonical({'retry': 5}).encode()).hexdigest()
    assert guard.JobSpec is not None
    assert guard.TRAINING_WORKER_SHA256 == guard.QUIESCENCE_FRONTEND_SHA256 == hashlib.sha256(
        (ROOT / 'tools/lab-dinov3-7b-train-v5.py').read_bytes()).hexdigest()
    assert guard._IMPORTED_NAMESPACE is not None
