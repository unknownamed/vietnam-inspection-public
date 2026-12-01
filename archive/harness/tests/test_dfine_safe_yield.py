"""Explicit inert transport and persistent real journal; never starts a resource."""
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import dfine_safe_yield as coordinator
from mnc_harness.resource_yield_recovery_v2 import EvidencePin,ResourceYieldWorkflow,canonical,digest
from test_resource_yield_recovery_v2 import setup,original,cpu_clearance


@pytest.fixture
def connected(setup,tmp_path,monkeypatch):
    workflow,clock,identity,pin,*_=setup
    path=tmp_path/'registration.json';path.write_bytes(canonical({'explicit_fixture':True}))
    value=coordinator.DfineResourceYieldCoordinator.__new__(coordinator.DfineResourceYieldCoordinator)
    value.registration_pin=EvidencePin(path,digest(path.read_bytes()));value.registration={'explicit_fixture':True}
    value.workflow=workflow;value.recipe=workflow.recipe;calls=[];qa=tmp_path/'cpu';qa.mkdir();identifier=[None]
    durable={'updates':63,'committed_exposures':998,'cursor':{'epoch':1,'index':0},'sha256':identity['checkpoint_sha256'],
        'receipt':{'sha256':identity['sidecar_sha256']},'pointer':{'sha256':identity['pointer_sha256']},'commit':{'sha256':identity['commit_sha256']}}
    def observe(raw,*,registration,recovery_sha256=None):
        assert recovery_sha256 is None,'An unregistered native GPU adapter must never SSH-poll'
        calls.append(('cpu_clearance',None));p=cpu_clearance(setup)
        return {'path':str(p.path),'sha256':p.sha256}
    def run(raw,clearance,*,registration,job_id):
        calls.append(('cpu',job_id));status=workflow.status(identifier[0])
        assert status['state']=='protected_execution_inflight' and status['active_protected_job_id']==job_id
        proof=pin('protected',kind='protected_runtime_checkpoint_verified',observed_at_unix=clock[0],
            protected_job_id=job_id,clearance_sha256=status['clearance']['sha256'],cleanup_verified=True,
            model_imported=False,gpu_used=False,full_runtime_before_and_after_verified=True,
            checkpoint_payload_sha256_verified=True,sidecar_raw_sha256_verified=True,source_inventory_verified=True,
            durable_checkpoint=durable,ended_at=clock[0],elapsed_wall_seconds=4.,
            post_exit_audit={'observability_generation_receipt_sha256':'a'*64})
        (qa/(job_id+'.json')).write_bytes(proof.read())
    parent=SimpleNamespace(QA=qa,poll_resources=observe,run_protected=run)
    monkeypatch.setattr(coordinator,'_sources',lambda:(SimpleNamespace(),parent,object()))
    return SimpleNamespace(value=value,workflow=workflow,clock=clock,original=lambda:original(setup),calls=calls,identifier=identifier,qa=qa)


def reserve_cpu(f):
    status=f.value.observe_yield(f.original());identifier=status['yield_id'];f.identifier[0]=identifier
    assert f.value.advance(identifier)['state']=='awaiting_protected_verification'
    status=f.value.advance(identifier)
    assert status['state']=='protected_execution_inflight' and not [r for r in f.calls if r[0]=='cpu']
    return identifier,status


def test_default_unregistered_sources_block_before_metadata_or_transport(tmp_path,monkeypatch):
    monkeypatch.setattr(coordinator,'WORKFLOW_SHA',None)
    path=tmp_path/'registration.json';path.write_bytes(b'{}')
    with pytest.raises(ValueError,match='source_not_registered'):
        coordinator.DfineResourceYieldCoordinator(tmp_path/'state',source_registration_pin=EvidencePin(path,digest(b'{}')))
    assert not (tmp_path/'state').exists()


def test_cpu_once_then_structural_wait_releases_ownership_without_any_gpu_poll(connected):
    f=connected;identifier,reserved=reserve_cpu(f);cpu=reserved['active_protected_job_id']
    status=f.value.run_protected(identifier)
    assert status['state']=='awaiting_fresh_admission' and status['active_protected_job_id'] is None
    recovery=status['recovery'];durable=status['durable_checkpoint']
    status=f.value.advance(identifier)
    assert status['state']=='awaiting_observability_adapter_registration'
    assert status['gpu_execution_authorized'] is False and status['raw_utilization_evidence_registered'] is False
    assert status['active_protected_job_id'] is None and status['successor_job_id'] is None
    assert status['total_wall_seconds']==16 and status['unknown_wall_cost_records']==0
    f.clock[0]+=86400
    for _ in range(3):
        current=f.value.advance(identifier)
        assert current['recovery']==recovery and current['durable_checkpoint']==durable
        assert current['state']=='awaiting_observability_adapter_registration'
    assert f.calls==[('cpu_clearance',None),('cpu',cpu)]
    with pytest.raises(ValueError):f.workflow.reserve_successor_intent(identifier,str(uuid4()))
    with pytest.raises(ValueError):f.value.run_protected(identifier)


def test_restart_preserves_wait_and_completed_proof_without_observing_or_replaying(connected):
    f=connected;identifier,_=reserve_cpu(f);f.value.run_protected(identifier);status=f.value.advance(identifier)
    f.value.workflow=ResourceYieldWorkflow(f.workflow.root,recipe=f.workflow.recipe,clock=lambda:f.clock[0])
    reopened=f.value.advance(identifier)
    assert reopened==status and len([r for r in f.calls if r[0]=='cpu'])==1


def test_unknown_existing_cpu_file_is_never_reexecuted_or_called_clean(connected):
    f=connected;identifier,status=reserve_cpu(f)
    (f.qa/(status['active_protected_job_id']+'.json')).write_bytes(canonical({'unverified':True}))
    result=f.value.run_protected(identifier)
    assert result['state']=='coordinator_hold' and result['active_protected_job_id']==status['active_protected_job_id']
    assert not [r for r in f.calls if r[0]=='cpu']


def test_registration_wait_cannot_be_entered_before_verified_cpu(connected):
    f=connected;status=f.value.observe_yield(f.original())
    with pytest.raises(ValueError):f.workflow.await_observability_adapter_registration(status['yield_id'])
    assert f.workflow.status(status['yield_id'])['state']=='waiting_resources'


def test_cpu_owner_uses_real_exclusive_os_lock(tmp_path):
    identifier='a'*64
    with coordinator._protected_owner_lock(tmp_path,identifier):
        with pytest.raises(ValueError,match='already_active'):
            with coordinator._protected_owner_lock(tmp_path,identifier):pass
    with coordinator._protected_owner_lock(tmp_path,identifier):pass
