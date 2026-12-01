"""Explicit fake CPU serializer plus real small immutable publication files."""
import ast
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_checkpoint_migration as contract
from mnc_harness.adapters import dfine_worker_v5 as worker
from test_dfine_checkpoint_transaction import store
from test_dfine_checkpoint_migration import plan,state,TORCH,Monitor

ROOT=Path(__file__).parents[1]


@pytest.fixture
def helper(monkeypatch):
    path=ROOT/'tools/migrate-dfine-training-checkpoint.py'
    spec=importlib.util.spec_from_file_location('_migration_cpu_helper_fixture',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    monkeypatch.setattr(module,'sync_directory',lambda _:None)  # Windows fixture only; source ordering tested below.
    return module


@pytest.fixture
def payload(store,plan,state,helper):
    stored=[];writes=[];monitor=Monitor()
    def save(value,stream):
        stored.append(deepcopy(value));writes.append(stream.write(b'explicit fake CPU checkpoint serializer'))
    torch=SimpleNamespace(Tensor=TORCH.Tensor,strided=TORCH.strided,save=save,
        cuda=SimpleNamespace(is_initialized=lambda:False),serialization=SimpleNamespace(get_safe_globals=lambda:[]))
    fd=SimpleNamespace(checked=worker._checkpoint_checked,read_bytes=lambda path,**kwargs:Path(path).read_bytes())
    def load(path,before):
        assert Path(path).read_bytes()==b'explicit fake CPU checkpoint serializer'
        return deepcopy(stored[0])
    return SimpleNamespace(cwd=store.folder,plan=plan,original=state,torch=torch,monitor=monitor,fd=fd,load=load,stored=stored,writes=writes)


def publish(helper,payload):
    p=payload
    return helper.publish_migrated_state(p.original,p.plan,worker,p.torch,p.monitor,p.cwd,p.fd,contract,load_checkpoint=p.load)


def test_real_small_generation_and_prepublication_attestation_bind_same_cpu_state_after_reload(helper,payload):
    selected,equality,attestation,raw=publish(helper,payload)
    assert selected['payload_bytes_reverified'] is True and selected['receipt']['updates']==63
    assert selected['receipt']['binding']==payload.plan['new_binding']
    assert selected['receipt']['migration_attestation_sha256']==contract.digest(raw)
    assert (payload.cwd/'migration-state-attestation.json').read_bytes()==raw
    assert equality['source']==equality['after_cpu_reload']==attestation['preserved_state']
    assert payload.original['binding']==payload.plan['old_binding'] and 'checkpoint_protocol' not in payload.original
    assert not (payload.cwd/'checkpoint-migration-receipt.json').exists()  # Runtime+OS proof still required.


@pytest.mark.parametrize('phase',['prepublication_attestation_published','new_generation_published','new_generation_cpu_reload','reloaded_equality_verified'])
def test_interruption_never_publishes_final_migration_proof_or_edits_source_mapping(helper,payload,monkeypatch,phase):
    def interrupted(name):
        if name==phase:raise InterruptedError('explicit own CPU migration interruption fixture')
    monkeypatch.setattr(helper,'phase',interrupted)
    with pytest.raises(InterruptedError):publish(helper,payload)
    assert payload.original['binding']==payload.plan['old_binding']
    assert not (payload.cwd/'checkpoint-migration-receipt.json').exists()
    if (payload.cwd/'training/latest.checkpoint.json').exists():
        # A selected immutable generation is complete, but has no final runtime/
        # cleanup attestation and is therefore ineligible for TRAIN admission.
        selected=worker.resolve_training_checkpoint(payload.cwd/'training/latest.checkpoint.json')
        assert selected['receipt']['updates']==63


def test_serialized_reload_tensor_change_rejected_even_when_metadata_counts_match(helper,payload):
    actual=payload.load
    def changed(path,before):
        value=actual(path,before);value['optimizer']['state'][0]['exp_avg'].values[0]+=.1;return value
    payload.load=changed
    with pytest.raises(ValueError,match='not_bitwise_equal'):publish(helper,payload)
    assert not (payload.cwd/'checkpoint-migration-receipt.json').exists()


def test_cpu_serializer_cuda_context_or_allowlist_change_cannot_promote_output(helper,payload):
    payload.torch.cuda.is_initialized=lambda:True
    with pytest.raises(ValueError,match='cuda_or_safe_globals'):publish(helper,payload)


def test_owned_artifact_publication_is_exclusive_and_directory_synced(helper,tmp_path,monkeypatch):
    monkeypatch.setattr(helper.os,'O_NOFOLLOW',getattr(helper.os,'O_NOFOLLOW',0),raising=False)
    rows=[];monkeypatch.setattr(helper,'sync_directory',lambda p:rows.append(p))
    fd=SimpleNamespace(read_bytes=lambda path,**kwargs:Path(path).read_bytes())
    path=tmp_path/'attestation.json';raw=b'{"explicit_fixture":true}'
    helper.publish(path,raw,fd);assert rows==[tmp_path] and path.read_bytes()==raw
    with pytest.raises(ValueError,match='existing_artifact'):helper.publish(path,b'{}',fd)
    assert path.read_bytes()==raw


def test_migration_source_and_coco_hashes_use_owned_fd_monitor_adapter_before_verify_assets(helper,tmp_path):
    path=tmp_path/'weights.pth';path.write_bytes(b'explicit fixture weights')
    calls=[];monitor=Monitor()
    primitives=SimpleNamespace(checked=lambda p:(calls.append(('checked',p)) or p.stat()),
        hash_file=lambda p,before:(calls.append(('hash',p,before.st_size)) or contract.digest(p.read_bytes())))
    inspector=SimpleNamespace(ancestors=lambda p,h:calls.append(('ancestors',p)))
    fake_worker=SimpleNamespace(file_hash=lambda p:(_ for _ in ()).throw(AssertionError('unbounded original hash forbidden')))
    helper.install_bounded_worker_hash(fake_worker,primitives,inspector,monitor)
    assert fake_worker.file_hash(path)==contract.digest(path.read_bytes())
    assert [row[0] for row in calls]==['ancestors','checked','hash'] and monitor.calls==2
    tree=ast.parse(Path(helper.__file__).read_text(encoding='utf-8'));body=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='execute_body')
    source=ast.unparse(body)
    assert source.index('install_bounded_worker_hash(worker, helper, inspector, monitor)')<source.index('worker._verify_assets(contract.ASSETS_PATH)')


def test_helper_and_parent_default_are_inert_and_unregistered_fit_stays_closed(helper,monkeypatch,capsys):
    monkeypatch.setattr(helper,'execute',lambda _:(_ for _ in ()).throw(AssertionError('no torch/OS')))
    assert helper.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'
    path=ROOT/'tools/run-lab-dfine-checkpoint-migration.py';spec=importlib.util.spec_from_file_location('_migration_inert_parent',path)
    parent=importlib.util.module_from_spec(spec);spec.loader.exec_module(parent)
    monkeypatch.setattr(parent,'tools',lambda:(_ for _ in ()).throw(AssertionError('no SSH')))
    assert parent.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'
    for path in (helper.__file__,parent.__file__):ast.parse(Path(path).read_text(encoding='utf-8'),feature_version=(3,10))


def test_parent_gates_before_claim_or_credentials_and_preserves_original_ledger_lock_source():
    path=ROOT/'tools/run-lab-dfine-checkpoint-migration.py'
    tree=ast.parse(path.read_text(encoding='utf-8'));nodes={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
    main=nodes['main'];assert main.index('namespace = tools()')<main.index("with archived.RunLedger(context['identity'])")
    assert "lock.value != context['ledger']" in main
    assert "fit.fit_result_verified(audit, spec, binding)" in nodes['evidence']
    assert "fit.numeric_result_verified(audit, binding)" in nodes['evidence']


def test_all_five_transaction_files_checked_before_package_import(helper,tmp_path):
    paths=[]
    for index in range(5):
        p=tmp_path/('%d.py'%index);p.write_bytes(b'explicit reviewed source '+str(index).encode());paths.append((str(p),contract.digest(p.read_bytes())))
    calls=[];monitor=Monitor()
    primitive=SimpleNamespace(checked=lambda p:p.stat(),hash_file=lambda p,before:(calls.append(str(p)) or contract.digest(p.read_bytes())))
    inspector=SimpleNamespace(ancestors=lambda *a:None)
    assert helper.verify_transaction_sources(SimpleNamespace(TRANSACTION_FILE_PINS=paths),primitive,inspector,monitor)==[list(r) for r in paths]
    assert calls==[r[0] for r in paths] and monitor.calls==5
    Path(paths[0][0]).write_bytes(b'unreviewed initializer')
    with pytest.raises(ValueError,match='transaction_source_changed'):
        helper.verify_transaction_sources(SimpleNamespace(TRANSACTION_FILE_PINS=paths),primitive,inspector,monitor)
    body=next(n for n in ast.parse(Path(helper.__file__).read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='execute_body')
    source=ast.unparse(body)
    assert source.index('verify_transaction_sources(contract, helper, inspector, monitor)')<source.index("'_migration_transaction_worker'")


def test_kernel_readback_recomputes_actual_caps_and_missing_members_are_not_zero():
    from mnc_harness import lab_owned_worker_reap_guard as guard
    from dataclasses import asdict
    report=json.loads((ROOT/'qa-output/dfine-checkpoint-inspection-v3/00000000-0000-4000-8000-e01dc9cedf38.json').read_bytes())
    value=dict(report['spec']);command=dict(value.pop('command'));command['arguments']=tuple(command['arguments'])
    command['readonly_file_pins']=tuple(tuple(p) for p in command['readonly_file_pins'])
    spec=guard.JobSpec(**{**value,'policy':guard.GuardPolicy(**value['policy'])},command=guard.ReviewedCommand(**command))
    receipt=report['post_exit_audit']['receipt'];contract.validate_kernel_controls(receipt,spec,guard)
    for key,bad in [('memory_max_bytes',16*1024**3),('memory_swap_max_bytes',1),('nice_values',[]),('member_identities',[])]:
        changed=deepcopy(receipt);changed['kernel_control_last'][key]=bad
        with pytest.raises(ValueError):contract.validate_kernel_controls(changed,spec,guard)


@pytest.mark.parametrize('failing_call',[2,3])
def test_basic_cleanup_is_retained_but_failed_metadata_or_fresh_audit_never_promotes(failing_call):
    path=ROOT/'tools/run-lab-dfine-checkpoint-migration.py';s=importlib.util.spec_from_file_location('_migration_basic_audit_parent',path)
    parent=importlib.util.module_from_spec(s);s.loader.exec_module(parent)
    basic={'cleanup_fixture':True};saved=[];calls=[]
    def remote(*a,**k):
        calls.append(True)
        if len(calls)==failing_call:raise ValueError('explicit bounded read failure')
        return dict(basic) if len(calls) in (1,3) else {'migration_metadata_errors':{}}
    cuda=SimpleNamespace(audit_constants=lambda _: {},remote_json=remote,POST_AUDIT='audit',COMMON='common')
    value=parent.post_audit(None,None,cuda,record_basic=saved.append)
    assert saved==[basic] and value['basic_post_exit_audit']==basic
    if failing_call==2:assert value['migration_metadata_readback_error_type']=='ValueError'
    else:assert value['post_metadata_fresh_audit_verified'] is False


@pytest.mark.parametrize('field',['unit_inactive','guardian_identity_absent','cgroup_members'])
def test_actual_retained_fresh_fit_missing_cleanup_facts_never_mean_zero(field):
    path=ROOT/'tools/run-lab-dfine-checkpoint-migration.py';s=importlib.util.spec_from_file_location('_migration_actual_fit_fixture',path)
    parent=importlib.util.module_from_spec(s);s.loader.exec_module(parent)
    parent.CONTRACT_SHA=parent.sha(parent.CONTRACT);parent.HELPER_SHA=parent.sha(parent.HELPER)
    namespace=parent.tools();context=parent.evidence(namespace);job='00000000-0000-4000-8000-bd7662a5eeb4'
    approved=parent.approval(job,context,contract)
    contract.validate_fit_approval_bytes(context['fit_raw'],approved,context['plan'],fit_guard=namespace[-2].get_guard())
    value=json.loads(context['fit_raw']);value['post_exit_audit'].pop(field)
    raw=contract.canonical(value);approved['fit_parent_report_sha256']=contract.digest(raw)
    with pytest.raises(ValueError):contract.validate_fit_approval_bytes(raw,approved,context['plan'],fit_guard=namespace[-2].get_guard())


def test_parent_executes_exact_verified_source_bytes_without_loader_second_read(tmp_path,monkeypatch):
    p=ROOT/'tools/run-lab-dfine-checkpoint-migration.py';s=importlib.util.spec_from_file_location('_migration_raw_module_test',p)
    parent=importlib.util.module_from_spec(s);s.loader.exec_module(parent)
    source=tmp_path/'trusted.py';raw=b'VALUE="verified source"\n';source.write_bytes(raw)
    original=Path.read_bytes;calls=[]
    def changed(path):
        value=original(path)
        if path==source:
            calls.append(True);source.write_bytes(b'raise AssertionError("second read must never execute")\n')
        return value
    monkeypatch.setattr(Path,'read_bytes',changed)
    assert parent.module(source,contract.digest(raw),'_migration_raw_verified_fixture').VALUE=='verified source'
    assert calls==[True]


def test_parent_failures_retain_only_allowlisted_codes_and_reviewed_frame_locations():
    p=ROOT/'tools/run-lab-dfine-checkpoint-migration.py';s=importlib.util.spec_from_file_location('_migration_diagnostic_test',p)
    parent=importlib.util.module_from_spec(s);s.loader.exec_module(parent)
    for error in (ValueError('checkpoint_migration_fixture_source_changed'),RuntimeError('sensitive foreign transport text')):
        try:raise error
        except Exception as caught:row=parent.bounded_failure(caught)
        assert row['raw_message_stored'] is False and 'sensitive' not in json.dumps(row)
        assert row['error_code']==('checkpoint_migration_fixture_source_changed' if isinstance(error,ValueError) else None)
    tree=ast.parse(p.read_text(encoding='utf-8'));body=ast.unparse(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='execute'))
    assert body.index('sha(local) != expected')<body.index('channel.exec_command(')
    assert "report['qualification_failure'] = bounded_failure(error)" in body
