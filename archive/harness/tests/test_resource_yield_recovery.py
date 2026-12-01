"""Persistent recovery metadata, with an explicit inert receipt transport only."""
from copy import deepcopy
import json
from pathlib import Path
from uuid import uuid4

import pytest

from mnc_harness.resource_yield_recovery import (
    EvidencePin, RecoveryRecipe, ResourceYieldWorkflow, YieldBackoff, canonical, digest,
)


@pytest.fixture
def setup(tmp_path):
    source=tmp_path/'explicit-fixture-recipe.py'
    source.write_text("RECIPE_KIND='resource_yield_receipt_validation_v1'\n"
        "def validate(stage,raw,context):\n import json,hashlib\n value=json.loads(raw)\n"
        " if value.pop('explicit_inert_fixture',None) is not True or value.pop('stage',None)!=stage:raise ValueError('fixture_required')\n"
        " value['raw_evidence_sha256']=hashlib.sha256(raw).hexdigest()\n return value\n",encoding='utf8')
    recipe=RecoveryRecipe(source=EvidencePin(source,digest(source.read_bytes())),review_ref='test:explicit-inert-receipt-transport')
    now=[1000.]
    workflow=ResourceYieldWorkflow(tmp_path/'workflow',recipe=recipe,clock=lambda:now[0])
    base={'run_id':str(uuid4()),'job_id':str(uuid4()),
        **{k:digest(k.encode()) for k in ('binding_sha256','policy_sha256','runtime_sha256','source_profile_sha256',
            'budget_sha256','checkpoint_sha256','sidecar_sha256','pointer_sha256','commit_sha256')},
        'updates':63,'committed_exposures':998,'cursor':{'epoch':1,'index':0}}
    index=[0]
    def pin(stage,**extra):
        index[0]+=1;path=tmp_path/('%03d.json'%index[0])
        value={**deepcopy(base),'explicit_inert_fixture':True,'stage':stage,'elapsed_wall_seconds':0.,**extra}
        raw=canonical(value);path.write_bytes(raw);return EvidencePin(path,digest(raw))
    def original(**extra):
        value=dict(kind='known_resource_yield',stop_reasons=['host_memory_pressure'],cleanup_verified=True,
            positive_resource_cause_observed=True,model_failure_present=False,numerical_failure_present=False,
            owned_resources_remaining=0,stopped_at_unix=940.,resource_signature=digest(b'pressure'),boot_id='same-boot',
            elapsed_wall_seconds=12.)
        return pin('yield',**{**value,**extra})
    def cleared():
        return pin('resources',kind='resource_clearance_verified',observed_at_unix=now[0],telemetry_complete=True,
            resource_signature=digest(b'clear'),boot_id='same-boot',cleared_stop_reasons=['host_memory_pressure'])
    return workflow,now,base,pin,original,cleared


def through_cpu(setup):
    w,now,base,pin,original,cleared=setup;value=w.record_yield(original());identifier=value['yield_id']
    clearance=cleared();assert w.consider_resources(identifier,clearance)['state']=='awaiting_protected_verification'
    cpu=pin('protected',kind='protected_runtime_checkpoint_verified',observed_at_unix=now[0],clearance_sha256=clearance.sha256,
        cleanup_verified=True,model_imported=False,gpu_used=False,full_runtime_before_and_after_verified=True,
        checkpoint_payload_sha256_verified=True,sidecar_raw_sha256_verified=True,source_inventory_verified=True,elapsed_wall_seconds=4.)
    assert w.record_protected_verification(identifier,cpu)['state']=='awaiting_fresh_admission'
    return identifier,cpu


def test_default_is_closed_and_unknown_usage_is_preserved(tmp_path):
    w=ResourceYieldWorkflow(tmp_path/'state');assert w.readiness()['execution_connected'] is False
    raw=canonical({'unverified':True});p=tmp_path/'raw.json';p.write_bytes(raw)
    out=w.record_yield(EvidencePin(p,digest(raw)))
    assert out['state']=='coordinator_hold' and out['total_wall_seconds'] is None
    assert out['unknown_wall_cost_records']==1


def test_same_run_successor_requires_every_stage_and_keeps_cost_and_evidence(setup):
    w,now,base,pin,*_=setup;identifier,cpu=through_cpu(setup)
    admission=pin('admission',kind='fresh_same_run_admission_verified',observed_at_unix=now[0],recovery_sha256=cpu.sha256,
        cleanup_verified=True,telemetry_complete=True,resource_limits_unchanged=True)
    w.record_fresh_admission(identifier,admission);successor=str(uuid4());out=w.reserve_successor_intent(identifier,successor)
    assert out['successor_job_id']==successor and out['yield']['run_id']==base['run_id']
    assert out['total_wall_seconds']==16 and out['execution_connected'] is False
    assert out['yield']['checkpoint_sha256']==base['checkpoint_sha256'] and out['yield']['updates']==63
    assert Path(out['original_evidence']['path']).exists()
    reopened=ResourceYieldWorkflow(w.root,recipe=w.recipe,clock=lambda:now[0])
    assert reopened.status(identifier)==out
    with pytest.raises(ValueError):reopened.reserve_successor_intent(identifier,str(uuid4()))


@pytest.mark.parametrize('changes',[
    {'stop_reasons':['worker_timeout']},{'stop_reasons':['numeric_nonfinite']},{'cleanup_verified':None},
    {'model_failure_present':True},{'numerical_failure_present':True},{'positive_resource_cause_observed':False},
    {'owned_resources_remaining':1},{'updates':True},{'cursor':{'epoch':0,'index':-1}},
    {'pointer_sha256':None},{'commit_sha256':'changed'},
])
def test_unknown_failure_identity_or_cleanup_cannot_enter_wait_loop(setup,changes):
    w,now,base,pin,original,_=setup
    assert w.record_yield(original(**changes))['state']=='coordinator_hold'


def test_backoff_no_early_poll_no_replay_of_same_raw_and_no_original_mutation(setup):
    w,now,base,pin,original,cleared=setup;raw=original(stopped_at_unix=1000.);before=raw.read()
    value=w.record_yield(raw);identifier=value['yield_id'];assert value['not_before_unix']==1060
    assert w.record_yield(raw)['yield_id']==identifier and w.status(identifier)['event_count']==1
    assert w.consider_resources(identifier,cleared())['state']=='waiting_resources'
    assert w.status(identifier)['event_count']==1 and raw.read()==before
    now[0]=1060
    unavailable=pin('resources',kind='known_resources_unavailable',observed_at_unix=now[0],telemetry_complete=True)
    assert w.consider_resources(identifier,unavailable)['not_before_unix']==1180
    assert [YieldBackoff().delay(i) for i in range(1,8)]==[60,120,240,480,900,900,900]


@pytest.mark.parametrize('key,value',[
    ('resource_signature',digest(b'pressure')),('boot_id','different-boot'),('telemetry_complete',False),
    ('cleared_stop_reasons',[]),('observed_at_unix',997.),('binding_sha256',digest(b'new-binding')),
    ('budget_sha256',digest(b'larger-budget')),('pointer_sha256',digest(b'new-pointer')),
])
def test_new_clearance_must_prove_changed_conditions_same_limits_and_generation(setup,key,value):
    w,now,base,pin,original,_=setup;identifier=w.record_yield(original())['yield_id']
    fields=dict(kind='resource_clearance_verified',observed_at_unix=now[0],telemetry_complete=True,
        resource_signature=digest(b'clear'),boot_id='same-boot',cleared_stop_reasons=['host_memory_pressure'])
    fields[key]=value
    assert w.consider_resources(identifier,pin('resources',**fields))['state']=='coordinator_hold'


def test_pressure_during_protected_verification_returns_to_backoff_and_keeps_cost(setup):
    w,now,base,pin,original,cleared=setup;identifier=w.record_yield(original())['yield_id'];w.consider_resources(identifier,cleared())
    failed=pin('protected',kind='known_resource_verification_yield',observed_at_unix=now[0],cleanup_verified=True,
        positive_resource_cause_observed=True,model_imported=False,gpu_used=False,stop_reasons=['host_memory_pressure'],
        resource_signature=digest(b'new-pressure'),owned_resources_remaining=0,elapsed_wall_seconds=10.)
    out=w.record_protected_verification(identifier,failed)
    assert out['state']=='waiting_resources' and out['total_wall_seconds']==22 and len(out['protected_attempts'])==1
    assert out['not_before_unix']>now[0]


def test_admission_expiry_and_clock_rollback_prevent_claim(setup):
    w,now,base,pin,*_=setup;identifier,cpu=through_cpu(setup)
    w.record_fresh_admission(identifier,pin('admission',kind='fresh_same_run_admission_verified',observed_at_unix=now[0],
        recovery_sha256=cpu.sha256,cleanup_verified=True,telemetry_complete=True,resource_limits_unchanged=True))
    for moment in (1003.,999.):
        now[0]=moment
        with pytest.raises(ValueError):w.reserve_successor_intent(identifier,str(uuid4()))


def test_new_known_pressure_at_fresh_admission_waits_and_keeps_completed_cpu_cost(setup):
    w,now,base,pin,*_=setup;identifier,cpu=through_cpu(setup)
    out=w.record_fresh_admission(identifier,pin('admission',kind='known_resources_unavailable',observed_at_unix=now[0],
        recovery_sha256=cpu.sha256,telemetry_complete=True,resource_signature=digest(b'new-pressure')))
    assert out['state']=='waiting_resources' and out['not_before_unix']>now[0] and out['total_wall_seconds']==16
    assert out['recovery']['sha256']==cpu.sha256 and out['active_protected_job_id'] is None


def test_recipe_or_retained_evidence_tamper_is_a_hold(setup):
    w,now,base,pin,original,cleared=setup;identifier=w.record_yield(original())['yield_id']
    w.recipe.source.path.write_text('changed',encoding='utf8')
    assert w.consider_resources(identifier,cleared())['state']=='coordinator_hold'


def test_evidence_bytes_and_hardlink_alias_are_rejected(tmp_path):
    p=tmp_path/'value.json';p.write_bytes(b'{}');pin=EvidencePin(p,digest(b'{}'));p.write_bytes(b'[]')
    with pytest.raises(ValueError):pin.read()
    link=tmp_path/'hardlink.json';link.hardlink_to(p)
    with pytest.raises(ValueError):EvidencePin(p,digest(b'[]')).read()
