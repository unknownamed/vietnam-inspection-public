"""Normal audit recovery preserves actual raw/cost/claim identities; no ML."""
import ast
from copy import deepcopy
import json
from pathlib import Path
from uuid import uuid4

import pytest

from mnc_harness import dfine_deadline_continuation as c

PROJECT=Path(__file__).parents[1]


@pytest.fixture(scope='module')
def proof():return c.recovery(PROJECT)


def test_actual_cpu_proof_is_exact_and_does_not_change_live_history(proof):
    original=(PROJECT/c.HISTORY).read_bytes();value=json.loads(original)
    assert c.admit_ledger(value,proof) and c.validate_history(PROJECT,value,initial=True)
    assert proof['cpu_report_pin']['sha256']=='acc015d79ff7ba1b81821b50c903be09e06a6e71b900060423b487fa2c242d29'
    assert proof['durable_checkpoint']['updates']==378 and proof['durable_checkpoint']['committed_exposures']==5988
    assert proof['receipt']['original_runtime_audit_verified'] is False
    assert proof['receipt']['tensor_contents_finite_reverified'] is False
    assert (PROJECT/c.HISTORY).read_bytes()==original


@pytest.mark.parametrize('field,value',[('protected_cpu_elapsed_wall_seconds',0),('protected_cpu_elapsed_wall_seconds',True),
    ('protected_cpu_elapsed_wall_seconds',455),('resource_pressure_cause',True),('successor_chunk_index',2),
    ('resume_committed_exposures',6212),('original_job_id','00000000-0000-4000-8000-11e594f48195'),
    ('runtime_profile_sha256','a'*64),('guardian_sha256','b'*64),('kind','pressure')])
def test_restarted_normal_link_cannot_remove_cost_or_change_authority(proof,field,value):
    ledger=json.loads((PROJECT/c.HISTORY).read_bytes());job=str(uuid4());profile='c'*64;guardian='d'*64
    ledger['normal_deadline_recoveries']=[c.recovery_link(proof,job,profile,guardian)]
    ledger['active_job_id']=job
    assert c.existing_link(ledger,proof,profile_sha256=profile,guardian_sha256=guardian)
    ledger['normal_deadline_recoveries'][0][field]=value
    with pytest.raises(ValueError,match='original_bridge_changed'):
        c.existing_link(ledger,proof,profile_sha256=profile,guardian_sha256=guardian)


@pytest.mark.parametrize('field,value',[('elapsed_wall_seconds',0),('elapsed_wall_seconds',True),('elapsed_wall_seconds',float('nan'))])
def test_unknown_cpu_cost_is_a_hold(proof,field,value):
    changed=deepcopy(proof);changed['report'][field]=value
    with pytest.raises(ValueError,match='cost_or_profile_unknown'):c.recovery_link(changed,str(uuid4()),'a'*64,'b'*64)


def test_declared_run_transform_roundtrip_and_base_guard_protections():
    raw=c.read_pin(PROJECT/c.CORE,c.CORE_SHA);patched=c.patch_run_chunk(raw)
    assert 'normal_deadline_predecessor' in patched and 'runtime_uploads=unique_runtime_documents' in patched
    tree=ast.parse((PROJECT/c.BASE_GUARD).read_bytes());new=ast.parse((PROJECT/c.GUARD).read_bytes())
    defs=lambda t:{n.name:ast.dump(n,include_attributes=False) for n in t.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    old_defs=defs(tree);new_defs=defs(new)
    assert {name for name,value in old_defs.items() if new_defs.get(name)!=value}=={
        'validate_training_approval','_training_claim_successor','claim_training_chunk'}
    for name in ('run_guardian','TrainingAuditMonitor','verify_linux_runtime','GuardPolicy','_stop_owned','read_live_members'):
        assert old_defs[name]==new_defs[name]
    with pytest.raises(ValueError,match='core_changed'):c.patch_run_chunk(raw+b'\n')


def test_profile_authority_describes_actual_physical_guard_and_distinct_proofs():
    profile=c.profile_value(PROJECT)
    assert profile['guardian']['path']==c.GUARD
    assert profile['guardian_logical_remote_name']=='lab_training_guard_v5.py'
    assert profile['base_runtime_guard']['sha256']==c.BASE_GUARD_SHA
    assert profile['deadline_cpu_report']['sha256']==c.CPU_REPORT_SHA
    assert profile['metadata_proof']['sha256']==c.META_REPORT_SHA
    assert profile['normal_deadline_is_resource_pressure'] is False
    assert profile['normal_reader_failure_recovery_connected'] is False
