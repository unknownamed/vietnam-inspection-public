"""Explicit safety-stop kinds, CPU-only clearance and usable GPU admission."""
from pathlib import Path
from types import ModuleType
from uuid import uuid4
import sys
import pytest
from mnc_harness import resource_yield_recovery_v2 as workflow

PROJECT=Path(__file__).parents[1]
legacy=ModuleType('_safe_workflow_previous_fixtures');legacy.__file__=str(PROJECT/'tests/test_resource_yield_recovery.py')
sys.modules[legacy.__name__]=legacy
source=Path(legacy.__file__).read_text(encoding='utf8').replace('mnc_harness.resource_yield_recovery import','mnc_harness.resource_yield_recovery_v2 import')
source=source.replace("RECIPE_KIND='resource_yield_receipt_validation_v1'","RECIPE_KIND='safe_yield_receipt_validation_v2'")
exec(compile(source,legacy.__file__,'exec'),legacy.__dict__)
for name,value in vars(legacy).items():
    if name.startswith('test_') or name=='setup':globals()[name]=value


def original(f,**changes):
    w,now,base,pin,positive,cleared=f
    return positive(**{'kind':'known_safety_observation_yield','cause_kind':'utilization_observation_unavailable',
        'stop_reasons':['other_gpu_utilization_unverified_under_load'],'positive_resource_cause_observed':False,
        'positive_safety_observation_stop_observed':True,**changes})


def cpu_clearance(f,**changes):
    w,now,base,pin,*_=f
    return pin('resources',**{'kind':'cpu_resource_clearance_verified','observed_at_unix':now[0],
        'host_telemetry_complete':True,'full_nvml_inventory_complete':True,'gpu_resume_admitted':False,
        'resource_signature':workflow.digest(b'host-cpu-clearance-with-gpu-unknown'),'boot_id':'same-boot',**changes})


def verified_cpu(f):
    w,now,base,pin,*_=f;value=w.record_yield(original(f));identifier=value['yield_id'];clear=cpu_clearance(f)
    assert value['yield']['positive_resource_cause_observed'] is False
    assert w.consider_resources(identifier,clear)['state']=='awaiting_protected_verification'
    cpu=pin('protected',kind='protected_runtime_checkpoint_verified',observed_at_unix=now[0],clearance_sha256=clear.sha256,
        cleanup_verified=True,model_imported=False,gpu_used=False,full_runtime_before_and_after_verified=True,
        checkpoint_payload_sha256_verified=True,sidecar_raw_sha256_verified=True,source_inventory_verified=True,
        elapsed_wall_seconds=4.)
    assert w.record_protected_verification(identifier,cpu)['state']=='awaiting_fresh_admission'
    return identifier,cpu


@pytest.mark.parametrize('changes',[{'positive_resource_cause_observed':True},{'positive_safety_observation_stop_observed':False},
    {'cause_kind':'permission_denied'},{'stop_reasons':['gpu_telemetry_missing']},{'cleanup_verified':None},
    {'owned_resources_remaining':False},{'numerical_failure_present':True}])
def test_unknown_cannot_be_relabelled_as_measured_pressure_or_safe_owned_stop(setup,changes):
    w,*_=setup;assert w.record_yield(original(setup,**changes))['state']=='coordinator_hold'


@pytest.mark.parametrize('change',[{'host_telemetry_complete':False},{'full_nvml_inventory_complete':False},
    {'gpu_resume_admitted':True},{'boot_id':'different-boot'},{'resource_signature':workflow.digest(b'pressure')}])
def test_cpu_admission_never_authorizes_gpu_or_hides_unknown_host_ownership(setup,change):
    w,*_=setup;identifier=w.record_yield(original(setup))['yield_id']
    assert w.consider_resources(identifier,cpu_clearance(setup,**change))['state']=='coordinator_hold'


def test_actual_gpu_unknown_can_wait_after_one_cpu_proof_without_repeating_hash(setup):
    w,now,base,pin,*_=setup;identifier,cpu=verified_cpu(setup)
    blocked=pin('admission',kind='known_resources_unavailable',observed_at_unix=now[0],recovery_sha256=cpu.sha256,
        telemetry_complete=True,full_nvml_inventory_complete=True,per_process_utilization_usable=False,
        prior_observation_stop_resolved=False,resource_signature=workflow.digest(b'gpu-still-unusable'))
    value=w.record_fresh_admission(identifier,blocked)
    assert value['state']=='awaiting_fresh_admission' and 60<=value['not_before_unix']-now[0]<=900
    due=value['not_before_unix']
    assert value['recovery']['sha256']==cpu.sha256 and len(value['protected_attempts'])==1
    assert value['total_wall_seconds']==16 and value['active_protected_job_id'] is None
    count=value['event_count'];now[0]=due-1
    w.record_fresh_admission(identifier,pin('admission',untrusted=True))
    assert w.status(identifier)['event_count']==count
    now[0]=due
    fresh=pin('admission',kind='fresh_same_run_admission_verified',observed_at_unix=now[0],recovery_sha256=cpu.sha256,
        telemetry_complete=True,full_nvml_inventory_complete=True,per_process_utilization_usable=True,
        prior_observation_stop_resolved=True,cleanup_verified=True,resource_limits_unchanged=True)
    assert w.record_fresh_admission(identifier,fresh)['state']=='ready_for_successor_claim'
    value=w.reserve_successor_intent(identifier,str(uuid4()))
    assert len(value['protected_attempts'])==1 and value['yield']['kind']=='known_safety_observation_yield'
    assert value['yield']['positive_resource_cause_observed'] is False


@pytest.mark.parametrize('field',['full_nvml_inventory_complete','per_process_utilization_usable','prior_observation_stop_resolved'])
def test_successor_never_uses_unresolved_or_incomplete_gpu_observation(setup,field):
    w,now,base,pin,*_=setup;identifier,cpu=verified_cpu(setup)
    fields={'kind':'fresh_same_run_admission_verified','observed_at_unix':now[0],'recovery_sha256':cpu.sha256,
        'telemetry_complete':True,'full_nvml_inventory_complete':True,'per_process_utilization_usable':True,
        'prior_observation_stop_resolved':True,'cleanup_verified':True,'resource_limits_unchanged':True}
    fields[field]=False
    assert w.record_fresh_admission(identifier,pin('admission',**fields))['state']=='coordinator_hold'
    with pytest.raises(ValueError):w.reserve_successor_intent(identifier,str(uuid4()))
