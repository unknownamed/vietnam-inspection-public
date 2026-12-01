"""Audited profile registration; explicit local fixtures, no process/SSH/ML."""
import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import reviewed_lab_bridge_v3 as bridge
from mnc_harness import process_runner
from test_reviewed_lab_bridge_v2 import FixtureScope,FixtureLease,FixtureExecutor,FixtureVerifier,full_result

PROJECT=Path(__file__).parents[1]


def functions(path):
    return {n.name:n for n in ast.parse(Path(path).read_text(encoding='utf-8')).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}


def test_stage_scope_cleanup_controller_and_scoring_unchanged_from_frozen_v2():
    old=functions(PROJECT/'mnc_harness/reviewed_lab_bridge_v2.py');new=functions(bridge.__file__)
    for name in ('StageLedger','PrivateStageCancel','StageLeaseRouter','OwnedReviewedLabScope','ReviewedLabController',
            'RegisteredContinuationPlanner','ReviewedLabRecipe','common157_metrics',
            'create_reviewed_lab_continuation','create_reviewed_lab_development_app','create_reviewed_lab_research'):
        assert ast.dump(old[name])==ast.dump(new[name]),name
    for cls,names in {'ReviewedLabExperimentRunner':['__call__'],
            'DfineReceiptVerifier':['execution_gate','_workflow_cleanup','snapshot','collect']}.items():
        methods=lambda node:{n.name:n for n in node.body if isinstance(n,ast.FunctionDef)}
        before,after=methods(old[cls]),methods(new[cls])
        for name in names:assert ast.dump(before[name])==ast.dump(after[name]),cls+'.'+name


def test_fixed_shim_only_changes_declared_dispatch_registration():
    old=ast.parse((PROJECT/'tools/run-reviewed-lab-stage-v2.py').read_text(encoding='utf-8'))
    new=ast.parse(bridge.WRAPPER.read_text(encoding='utf-8'))
    for tree in (old,new):
        tree.body=[n for n in tree.body if not isinstance(n,ast.Expr) or not isinstance(n.value,ast.Constant) or type(n.value.value) is not str]
        tree.body=[n for n in tree.body if not isinstance(n,ast.Assign) or not any(isinstance(t,ast.Name) and t.id in ('PARENTS','PARENT_SHA') for t in n.targets)]
    assert ast.dump(old)==ast.dump(new)
    shim=bridge.frozen_module(bridge.WRAPPER,bridge.WRAPPER_SHA,'_test_audited_fixed_shim')
    assert shim.PARENTS['train']==('tools/run-lab-dfine-train-audited.py',tuple(bridge.TRAIN_ARGUMENTS))
    assert shim.PARENT_SHA['train']==bridge.TRAIN_EXECUTOR_SHA
    assert shim.PARENTS['dev']==('tools/run-lab-dfine-dev-v3.py',('--execute',))


def test_sources_profile_and_default_factory_are_inert(tmp_path):
    auditor,expected=bridge.registered_audit_profile()
    assert expected['profile']['sha256']==bridge.AUDIT_PROFILE_SHA
    assert bridge.digest(bridge.bytes_at(bridge.TRAIN))==bridge.TRAIN_SHA
    bundle=bridge.create_reviewed_lab_continuation(tmp_path/'not-started')
    assert bundle.controller.execution_enabled is False
    assert bundle.runner.execution_enabled is False and bundle.service.status()['service']['controls']['start'] is False
    assert bridge.common157_metrics(full_result())['tp']==34


def profile_report(tmp_path,monkeypatch):
    auditor,expected=bridge.registered_audit_profile()
    monkeypatch.setattr(bridge,'registered_audit_profile',lambda:(auditor,deepcopy(expected)))
    monkeypatch.setattr(bridge,'PROJECT',tmp_path)  # Explicit private datastore fixture only.
    job=str(uuid4());folder=tmp_path/'qa-output/dfine-lab-training-v3'/(job+'-source');folder.mkdir(parents=True)
    sources=[(bridge.TRAIN_EXECUTOR,bridge.TRAIN_EXECUTOR_SHA),(bridge.AUDITOR,bridge.AUDITOR_SHA),(bridge.AUDIT_PROFILE,bridge.AUDIT_PROFILE_SHA)]
    report={'job_id':job,'audit_reader_profile':deepcopy(expected),'source_pins':{},'local_source_snapshot':str(folder),'local_source_snapshot_files':{}}
    for i,(path,pin) in enumerate(sources):
        copy=folder/('%02d-'%i+path.name);copy.write_bytes(path.read_bytes())
        report['source_pins'][str(path)]=pin;report['local_source_snapshot_files'][str(path)]=str(copy)
    return report


@pytest.mark.parametrize('mutation',[None,'profile_missing','profile_forged','profile_bool','source_missing','snapshot_missing','snapshot_bytes','snapshot_root'])
def test_independent_auditor_gate_requires_exact_snapshot_and_profile(tmp_path,monkeypatch,mutation):
    report=profile_report(tmp_path,monkeypatch)
    if mutation=='profile_missing':report.pop('audit_reader_profile')
    if mutation=='profile_forged':report['audit_reader_profile']['wrapper_sha256']='0'*64
    if mutation=='profile_bool':report['audit_reader_profile']['normal_reader_failure_recovery_connected']=0
    if mutation=='source_missing':report['source_pins'].pop(str(bridge.AUDITOR))
    if mutation=='snapshot_missing':report['local_source_snapshot_files'].pop(str(bridge.AUDITOR))
    if mutation=='snapshot_bytes':Path(report['local_source_snapshot_files'][str(bridge.AUDITOR)]).write_bytes(b'changed')
    if mutation=='snapshot_root':report['local_source_snapshot']=str(tmp_path)
    before=deepcopy(report)
    if mutation:
        with pytest.raises((ValueError,OSError)):bridge.validate_training_auditor_profile(report,require=True)
    else:assert bridge.validate_training_auditor_profile(report,require=True) is True
    assert report==before


def test_old_failed_rows_preserve_original_profile_but_cannot_be_qualified():
    report={'state':'training_chunk_stopped_and_cleanup_verified','source_pins':{str(bridge.TRAIN):bridge.TRAIN_SHA}}
    assert bridge.validate_training_auditor_profile(report) is False
    with pytest.raises(ValueError,match='profile_required'):bridge.validate_training_auditor_profile(report,require=True)


def test_executor_requests_only_fixed_audited_parent_and_keeps_remote_cleanup_unknown(tmp_path,monkeypatch):
    calls=[]
    class Job:
        evidence={'job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,command,env,cwd,limit):calls.append(command)
        def resume(self):calls.append('resumed')
        def poll(self):return 0
        def cleanup(self):return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',Job)
    folder=tmp_path/str(uuid4());folder.mkdir()
    proof=bridge.OwnedLabStageExecutor().run('train',folder,FixtureLease())
    request=json.loads((folder/'request.json').read_bytes())
    assert request['parent_path']==str(bridge.TRAIN_EXECUTOR) and request['parent_sha256']==bridge.TRAIN_EXECUTOR_SHA
    assert request['arguments']==bridge.TRAIN_ARGUMENTS
    assert str(bridge.WRAPPER) in calls[0] and calls[1]=='resumed'
    assert proof['local_cleanup_verified'] is True and proof['remote_cleanup_verified'] is None


def test_completion_and_missing_usage_contract_unchanged_with_explicit_fixture_stages(tmp_path,monkeypatch):
    recipe=bridge.registered_continuation_recipe();scope=FixtureScope()
    runner=bridge.ReviewedLabExperimentRunner(tmp_path/'stages',recipe,cancellation_scope=scope,execution_enabled=True)
    runner.executor=FixtureExecutor();runner.verifier=FixtureVerifier()
    monkeypatch.setattr(runner,'readiness',lambda:{'ready':True})
    from mnc_harness.research import CandidatePlan
    plan=CandidatePlan(name='explicit fixture',hypothesis='no actual execution',evidence=('fixture',),new_inputs=('fixture',),
        **{k:getattr(recipe,k) for k in ('method_fingerprint','implementation_fingerprint','data_fingerprint','evaluation_contract_fingerprint')},consumed_tokens=0)
    result=runner(plan);receipt=bridge.document(runner.last_receipt_path)
    assert result.status=='completed' and runner.executor.calls==['train','dev']
    assert receipt['planner_usage']['consumed_tokens'] is None and receipt['planner_usage']['cost'] is None
    assert receipt['token_usage']['status']=='no_token_meter_applicable'
    assert result.metrics['tp']==34 and receipt['self_improvement_claimed'] is False


@pytest.mark.parametrize('epoch',[10,20,40])
def test_frozen_named_dev_guard_accepts_audited_metadata_without_changing_original_latest(monkeypatch,epoch):
    from test_dfine_named_epoch_dev import named_fixture,guard
    f=named_fixture(monkeypatch,epoch);auditor,expected=bridge.registered_audit_profile()
    f.train['audit_reader_profile']=expected
    f.train['source_pins'].update({str(bridge.TRAIN_EXECUTOR):bridge.TRAIN_EXECUTOR_SHA,str(bridge.AUDITOR):bridge.AUDITOR_SHA,
        str(bridge.AUDIT_PROFILE):bridge.AUDIT_PROFILE_SHA})
    raw=guard.canonical(f.train).encode()+b'\n';sha=guard.hashlib.sha256(raw).hexdigest();selection=f.approval['checkpoint_selection']
    selection['source_report_sha256']=sha
    selection['original_training_report']=f.put(selection['original_training_report']['path'],f.train,sha)
    f.ledger['attempts'][0]['report_sha256']=sha
    selection['training_ledger']=f.put(selection['training_ledger']['path'],f.ledger)
    f.approval['training_parent_report']=f.put(f.approval['training_parent_report']['path'],f.train)
    before=deepcopy(f.train)
    approved=guard.validate_inference_approval(f.build(),read_json=f.read)
    assert approved['checkpoint_selection']['epoch']==epoch and guard.named_epoch_checkpoint(f.train,epoch)['updates']==epoch*63
    assert f.train==before


def test_live_observation_is_read_only_and_active_owner_stays_unavailable():
    # Actual retained JSON/source/dependency checks only. No current state is
    # assumed: the owner can naturally finish while these tests are rerun.
    verifier=bridge.DfineReceiptVerifier().load();observed=verifier.observe_training()
    assert observed['training_run_id']==bridge.TRAIN_RUN_ID
    assert observed['stage_contract']['audit_reader_profile_sha256']==bridge.AUDIT_PROFILE_SHA
    assert observed['costs']['training_attempt_known_wall_seconds_subtotal']>=553.0417819023132
    if observed['external_controller_active']:
        assert verifier.execution_gate()['ready'] is False


@pytest.mark.parametrize('index',[0,6])
def test_frozen_latest_dev_make_batch_and_full_guard_admission_preserve_audited_report(tmp_path,monkeypatch,index):
    import test_lab_dfine_transaction_dev_integration_peer as integration
    m,f,context=integration.make_context(monkeypatch)
    auditor,expected=bridge.registered_audit_profile()
    f.train['audit_reader_profile']=expected
    f.train['source_pins'].update({str(bridge.TRAIN_EXECUTOR):bridge.TRAIN_EXECUTOR_SHA,str(bridge.AUDITOR):bridge.AUDITOR_SHA,
        str(bridge.AUDIT_PROFILE):bridge.AUDIT_PROFILE_SHA})
    before=deepcopy(f.train)
    spec,metadata,uploads=m.make_batch(context,integration.fixtures.legacy.RUN,integration.fixtures.legacy.JOB,index,tmp_path)
    def read(spec,pin):
        assert dict(spec.command.readonly_file_pins)[pin['path']]==pin['sha256']
        return m.read(tmp_path/metadata[pin['path']]['local_name'],expected=pin['sha256'])
    approval=integration.guard.validate_inference_approval(spec,read_json=read)
    assert approval['batch_index']==index and approval['sample_count']==25
    assert read(spec,approval['training_parent_report'])==f.train
    assert read(spec,approval['training_parent_report'])['audit_reader_profile']==expected
    assert f.train==before
