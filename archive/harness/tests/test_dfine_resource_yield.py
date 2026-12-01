"""Real persistent workflow, explicit inert receipt/transport fixtures only."""
from copy import deepcopy
import base64
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import pytest
from mnc_harness import dfine_resource_yield as coordinator
from mnc_harness.resource_yield_recovery import EvidencePin,ResourceYieldWorkflow,canonical,digest
from test_resource_yield_recovery import setup
from test_dfine_generation_recovery import generation,registration,typed_report
from test_dfine_checkpoint_transaction import store


def test_default_unregistered_sources_stop_before_any_observer_or_cpu(tmp_path,monkeypatch):
    monkeypatch.setattr(coordinator,'WORKFLOW_SHA',None)
    path=tmp_path/'registration.json';path.write_bytes(canonical({'explicit_fixture':True}))
    with pytest.raises(ValueError,match='source_not_registered'):
        coordinator.DfineResourceYieldCoordinator(tmp_path/'state',source_registration_pin=EvidencePin(path,digest(path.read_bytes())))
    assert not (tmp_path/'state').exists()


@pytest.fixture
def connected(setup,tmp_path,monkeypatch):
    workflow,clock,identity,pin,original,cleared=setup
    path=tmp_path/'registration.json';path.write_bytes(canonical({'explicit_fixture':True}))
    value=coordinator.DfineResourceYieldCoordinator.__new__(coordinator.DfineResourceYieldCoordinator)
    value.registration_pin=EvidencePin(path,digest(path.read_bytes()));value.registration={'explicit_fixture':True}
    value.workflow=workflow;value.recipe=workflow.recipe;calls=[];qa=tmp_path/'cpu';qa.mkdir()
    durable={'updates':63,'committed_exposures':998,'cursor':{'epoch':1,'index':0},'sha256':identity['checkpoint_sha256'],
        'receipt':{'sha256':identity['sidecar_sha256']},'pointer':{'sha256':identity['pointer_sha256']},'commit':{'sha256':identity['commit_sha256']}}
    def observe(raw,*,registration,recovery_sha256=None):
        calls.append(('observe',recovery_sha256))
        if recovery_sha256 is None:result=cleared()
        else:result=pin('admission',kind='fresh_same_run_admission_verified',observed_at_unix=clock[0],
            recovery_sha256=recovery_sha256,cleanup_verified=True,telemetry_complete=True,resource_limits_unchanged=True)
        return {'path':str(result.path),'sha256':result.sha256}
    def run(raw,clearance,*,registration,job_id):
        calls.append(('cpu',job_id));status=workflow.status(identifier[0])
        assert status['state']=='protected_execution_inflight' and status['active_protected_job_id']==job_id
        proof=pin('protected',kind='protected_runtime_checkpoint_verified',observed_at_unix=clock[0],
            protected_job_id=job_id,clearance_sha256=status['clearance']['sha256'],cleanup_verified=True,
            model_imported=False,gpu_used=False,full_runtime_before_and_after_verified=True,
            checkpoint_payload_sha256_verified=True,sidecar_raw_sha256_verified=True,source_inventory_verified=True,
            durable_checkpoint=durable,ended_at=clock[0],post_exit_audit={'generation_recovery_receipt_sha256':'a'*64})
        (qa/(job_id+'.json')).write_bytes(proof.read())
    parent=SimpleNamespace(QA=qa,poll_resources=observe,run_protected=run)
    monkeypatch.setattr(coordinator,'_sources',lambda:(SimpleNamespace(),parent,object()))
    identifier=[None]
    return SimpleNamespace(value=value,workflow=workflow,clock=clock,original=original,calls=calls,identifier=identifier,qa=qa)


def reserve_cpu(fixture):
    c=fixture.value;status=c.observe_yield(fixture.original());fixture.identifier[0]=status['yield_id'];identifier=status['yield_id']
    assert c.advance(identifier)['state']=='awaiting_protected_verification'
    status=c.advance(identifier)
    assert status['state']=='protected_execution_inflight' and str(uuid4())!=status['active_protected_job_id']
    assert not [row for row in fixture.calls if row[0]=='cpu']  # Caller persists UUID first.
    return identifier,status


def test_full_persistent_steps_reserve_cpu_before_transport_and_return_gpu_intent_only(connected):
    f=connected;identifier,status=reserve_cpu(f)
    known_cpu=status['active_protected_job_id']
    assert f.value.run_protected(identifier)['state']=='awaiting_fresh_admission'
    assert f.value.advance(identifier)['state']=='ready_for_successor_claim'
    result=f.value.advance(identifier)
    assert result['state']=='successor_intent_reserved' and result['successor_intent']['job_id']!=known_cpu
    assert result['successor_intent']['durable_checkpoint']['updates']==63
    assert result['yield']['run_id']==f.workflow.status(identifier)['yield']['run_id']
    assert [row for row in f.calls if row[0]=='cpu']==[('cpu',known_cpu)]
    with pytest.raises(ValueError,match='intent_required'):f.value.run_protected(identifier)


def test_reopened_inflight_status_does_not_reexecute_or_infer_cleanup(connected):
    f=connected;identifier,status=reserve_cpu(f)
    f.value.workflow=ResourceYieldWorkflow(f.workflow.root,recipe=f.workflow.recipe,clock=lambda:f.clock[0])
    observed=f.value.advance(identifier)
    assert observed['active_protected_job_id']==status['active_protected_job_id']
    assert observed['requires_retained_cpu_report_or_independent_audit'] is True
    assert not [row for row in f.calls if row[0]=='cpu']


def test_existing_failed_cpu_report_is_consumed_without_transport_replay(connected):
    f=connected;identifier,status=reserve_cpu(f)
    (f.qa/(status['active_protected_job_id']+'.json')).write_bytes(canonical({'unverified':True}))
    result=f.value.run_protected(identifier)
    assert result['state']=='coordinator_hold' and result['active_protected_job_id']==status['active_protected_job_id']
    assert not [row for row in f.calls if row[0]=='cpu']


def test_only_one_coordinator_can_own_cpu_execution_and_lockfile_is_not_cleanup_proof(tmp_path):
    identifier='a'*64
    with coordinator._protected_owner_lock(tmp_path,identifier):
        with pytest.raises(ValueError,match='already_active'):
            with coordinator._protected_owner_lock(tmp_path,identifier):pass
    assert (tmp_path/(identifier+'.cpu-owner.lock')).exists()
    with coordinator._protected_owner_lock(tmp_path,identifier):pass


def test_raw_pin_rejects_unknown_keys_aliases_and_mutated_bytes(tmp_path):
    path=tmp_path/'raw.json';path.write_bytes(b'{}');pin=coordinator._pin({'path':str(path),'sha256':digest(b'{}')})
    path.write_bytes(b'{"changed":true}')
    with pytest.raises(ValueError):pin.read()
    with pytest.raises(ValueError):coordinator._pin({'path':str(path),'sha256':digest(b'{}'),'verified':True})


def test_concrete_recipe_calls_real_typed_pressure_validator_and_binds_raw_registration(generation,registration,monkeypatch):
    from mnc_harness import dfine_generation_recovery as contract,lab_owned_worker_reap_guard as guard
    report=typed_report(generation,registration);raw=canonical(report)
    monkeypatch.setattr(coordinator,'_sources',lambda:(contract,None,guard))
    context={'source_registration':registration,'source_registration_sha256':contract.fingerprint(registration)}
    value=coordinator.validate('yield',raw,context)
    assert value['kind']=='known_resource_yield' and value['raw_evidence_sha256']==digest(raw)
    assert value['stop_reasons']==['host_memory_pressure'] and value['cleanup_verified'] is True
    with pytest.raises(ValueError):coordinator.validate('yield',raw,{**context,'source_registration_sha256':'0'*64})
    report['cleanup_verified']=None
    with pytest.raises(ValueError):coordinator.validate('yield',canonical(report),context)


@pytest.mark.parametrize('changed',[None,'original','clearance'])
def test_cpu_pressure_fallback_requires_identical_raw_origin_and_clearance_before_validators(tmp_path,generation,registration,monkeypatch,changed):
    from mnc_harness import dfine_generation_recovery as actual,lab_owned_worker_reap_guard as guard
    original=canonical(typed_report(generation,registration));clearance=b'{}'
    path=tmp_path/'original.json';path.write_bytes(original);calls=[]
    def failed(*a,**k):calls.append('completed');raise ValueError('explicit known CPU pressure fixture')
    def pressure(*a,**k):calls.append('positive_pressure');return {'kind':'known_resource_verification_yield'}
    contract=SimpleNamespace(source_registration=actual.source_registration,parse=actual.parse,fingerprint=actual.fingerprint,
        prior_report=actual.prior_report,validate_cpu_report=failed,cpu_resource_yield=pressure)
    monkeypatch.setattr(coordinator,'_sources',lambda:(contract,None,guard))
    report={'original_training_report_raw_base64':base64.b64encode(original+(b' ' if changed=='original' else b'')).decode(),
        'resource_clearance_raw_base64':base64.b64encode(clearance+(b' ' if changed=='clearance' else b'')).decode()}
    context={'source_registration':registration,'source_registration_sha256':actual.fingerprint(registration),'workflow':{
        'original_evidence':{'path':str(path),'sha256':digest(original)},'clearance':{'sha256':digest(clearance)}}}
    if changed is not None:
        with pytest.raises(ValueError,match='raw_origin_or_clearance'):coordinator.validate('protected',canonical(report),context)
        assert calls==[]
    else:
        value=coordinator.validate('protected',canonical(report),context)
        assert value['kind']=='known_resource_verification_yield' and calls==['completed','positive_pressure']
