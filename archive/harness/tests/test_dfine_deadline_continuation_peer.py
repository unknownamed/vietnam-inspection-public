"""Versioned guardian/continuation protocol with explicit fake CPU proof only.

Uses retained17bd +actual66bc metadata proof. No remote/ML/process execution.
"""
import base64
from copy import deepcopy
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import sys

import pytest

from mnc_harness import dfine_deadline_recovery as contract
from mnc_harness import lab_owned_worker_reap_guard as cpu_guard
from test_dfine_deadline_recovery import completed_cpu,deadline_context,clearance_fixture

PROJECT=Path(__file__).parents[1]


def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path);value=importlib.util.module_from_spec(spec)
    sys.modules[name]=value;spec.loader.exec_module(value);return value


@pytest.fixture
def protocol(completed_cpu,deadline_context,monkeypatch):
    continuation=module(PROJECT/'mnc_harness/dfine_deadline_continuation.py','_normal_continuation_peer')
    guardian=module(PROJECT/'profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py','_normal_guard_peer')
    old=completed_cpu;old_job=old.report['job_id']
    report=json.loads(contract.canonical(old.report).decode().replace(old_job,continuation.CPU_JOB))
    clearance=contract.canonical(clearance_fixture(deadline_context,continuation.CPU_PARENT_SHA))
    plan=contract.make_plan(deadline_context.raw,guard=cpu_guard,registration=deadline_context.registration,clearance_sha256=contract.digest(clearance))
    report['deadline_generation_plan']=plan;report['resource_clearance_raw_base64']=base64.b64encode(clearance).decode()
    report['source_pins']={str(PROJECT/continuation.CPU_PARENT):continuation.CPU_PARENT_SHA}
    command=report['spec']['command'];command['entrypoint_sha256']=continuation.HELPER_SHA
    command['arguments'][-1]=continuation.CONTRACT_SHA;command['arguments'][-3]=continuation.HELPER_SHA
    command['arguments'][4]=contract.fingerprint(plan)
    for row in command['readonly_file_pins']:
        if row[0].endswith('/deadline-generation-contract.py'):row[1]=continuation.CONTRACT_SHA
        if row[0].endswith('/deadline-generation-plan.json'):row[1]=contract.fingerprint(plan)
    audit=report['post_exit_audit'];value=audit['deadline_generation_result']
    value.update(source_sha256=continuation.HELPER_SHA,contract_sha256=continuation.CONTRACT_SHA,
        plan_sha256=contract.fingerprint(plan),clearance_sha256=contract.digest(clearance))
    phase=audit['generation_helper_phase']['value'];phase['source_sha256']=continuation.HELPER_SHA
    audit['generation_helper_phase'].update(bytes=len(contract.canonical(phase)),sha256=contract.fingerprint(phase))
    audit['deadline_generation_receipt']=deepcopy(value);receipt_raw=contract.canonical(value)
    audit['deadline_generation_receipt_raw_base64']=base64.b64encode(receipt_raw).decode()
    audit['deadline_generation_receipt_sha256']=contract.digest(receipt_raw)
    raw=contract.canonical(report)
    # Actual9a report shape intentionally has no top-level source_registration.
    assert 'source_registration' not in report
    kwargs={'guard':cpu_guard,'source_registration':deadline_context.registration,'expected_helper_sha256':continuation.HELPER_SHA,
        'expected_contract_sha256':continuation.CONTRACT_SHA,'expected_parent_sha256':continuation.CPU_PARENT_SHA}
    assert contract.validate_cpu_report(report,**kwargs)==value
    monkeypatch.setattr(continuation,'CPU_REPORT_SHA',contract.digest(raw))
    monkeypatch.setattr(guardian,'NORMAL_DEADLINE_CPU_REPORT_SHA256',contract.digest(raw))
    original_read=continuation.read_pin
    def read(path,pin,limit=4*1024**2):
        if Path(path)==PROJECT/continuation.CPU_REPORT:
            if pin is None:return original_read(path,pin,limit)
            assert pin==contract.digest(raw);return raw
        return original_read(path,pin,limit)
    monkeypatch.setattr(continuation,'read_pin',read)
    proof=continuation.recovery(PROJECT)
    return SimpleNamespace(continuation=continuation,guardian=guardian,report=report,raw=raw,proof=proof,
        receipt=value,receipt_raw=receipt_raw,kwargs=kwargs,context=deadline_context)


def test_real_frozen_cpu_validator_to_new_continuation_uses_plan_registration_and_378_only(protocol):
    t=protocol;proof=t.proof
    assert proof['durable_checkpoint']['updates']==378 and proof['durable_checkpoint']['committed_exposures']==5988
    assert proof['original_raw']==t.context.raw and proof['report_raw']==t.raw
    assert proof['receipt']['original_runtime_audit_verified'] is False
    assert proof['receipt']['resource_pressure_cause'] is False
    assert proof['report']['deadline_generation_plan']['training_stop_artifacts']['training_result']['value']['updates']==392


def handoff(t):
    c=t.continuation;g=t.guardian;job=str(uuid4());cwd=contract.ROOT+'/'+job
    evidence={'binding':t.context.report['expected_binding'],'registration':t.context.report['spec']['command']['runtime_registration']}
    wrapper,documents=c.predecessor(PROJECT,t.proof,job,evidence)
    durable=t.proof['durable_checkpoint'];resume={k:durable[k] for k in ('path','sha256','receipt','pointer','commit')}
    lineage={**evidence['binding'],'runtime_pins_fingerprint':'e2e9b2201faf63c7818a02773fdae05aef9b0a79fda94c358464ac9f20e882fc'}
    original=t.context.report;old_guard=original['post_exit_audit']['receipt']
    claim={'job_id':original['job_id'],'training_run_id':c.RUN,'chunk_index':2,
        'approval_sha256':original['training_approval_sha256'],'binding':evidence['binding'],'lineage_binding':lineage,'guardian':old_guard['guardian']}
    old_approval={'job_id':original['job_id'],'training_run_id':c.RUN,'binding':evidence['binding'],
        'policy_sha256':contract.fingerprint(original['spec']['policy']),'runtime_registration':evidence['registration']}
    by_path={cwd+'/'+name:json.loads(raw) if name.endswith('.json') else None for name,raw in documents.items()}
    by_path[wrapper['cpu_recovery_receipt']['path']]=t.receipt
    by_path[wrapper['original_claim']['path']]=claim;by_path[wrapper['original_approval']['path']]=old_approval
    metadata=t.receipt['related_metadata_before']
    for row in metadata:by_path[row['path']]=row['value']
    prior={'path':cwd+'/normal-predecessor.json','sha256':contract.fingerprint(wrapper)};by_path[prior['path']]=wrapper
    pins=[(cwd+'/'+name,contract.digest(raw)) for name,raw in documents.items()]
    pins.extend((row['path'],row['sha256']) for row in metadata)
    pins.extend((wrapper[key]['path'],wrapper[key]['sha256']) for key in ('cpu_recovery_receipt','original_claim','original_approval'))
    pins.extend([(durable['path'],durable['sha256']),(prior['path'],prior['sha256'])])
    spec=SimpleNamespace(cwd=cwd,approved_root=contract.ROOT,own_uid=1015,gpu_uuid=original['spec']['gpu_uuid'],
        policy=g.GuardPolicy(**original['spec']['policy']),command=SimpleNamespace(readonly_file_pins=tuple(pins)))
    approval={'prior_chunk_report':prior,'training_run_id':c.RUN,'chunk_index':3,'normal_deadline_origin_job_id':c.ORIGINAL_JOB,
        'binding':evidence['binding'],'runtime_registration':evidence['registration'],'lineage_binding':lineage,'resume_checkpoint':resume}
    def read_json(spec,pin):return deepcopy(by_path[pin['path']])
    return spec,approval,wrapper,by_path,read_json


def test_new_guardian_callback_revalidates_cpu_raw_body_original_claim_and_publication(protocol):
    t=protocol;spec,approval,wrapper,by_path,read=handoff(t)
    actual=t.guardian.validate_normal_deadline_predecessor(spec,approval,read_json=read,modules=(contract,cpu_guard))
    assert actual==approval['resume_checkpoint'] and actual['sha256']==t.proof['durable_checkpoint']['sha256']
    assert wrapper['original_claim']['sha256']==t.context.report['post_exit_audit']['receipt']['training_claim']['sha256']
    assert wrapper['original_approval']['sha256']==t.context.report['training_approval_sha256']


def test_missing_actual_cpu_registration_remains_closed_not_implicitly_qualified(protocol,monkeypatch):
    t=protocol;monkeypatch.setattr(t.continuation,'CPU_REPORT_SHA',None)
    with pytest.raises(ValueError,match='source_unregistered'):t.continuation.recovery(PROJECT)
    spec,approval,wrapper,by_path,read=handoff(t)
    monkeypatch.setattr(t.guardian,'NORMAL_DEADLINE_CPU_REPORT_SHA256',None)
    with pytest.raises(ValueError,match='actual_cpu_profile_unavailable'):
        t.guardian.validate_normal_deadline_predecessor(spec,approval,read_json=read,modules=(contract,cpu_guard))


def test_all_runtime_pressure_controls_and_lifecycle_match_frozen_metadata_tested_v6():
    import ast
    def bodies(path):
        return {node.name:ast.dump(node,include_attributes=False) for node in ast.parse(path.read_text(encoding='utf8')).body
            if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    old=bodies(PROJECT/'mnc_harness/lab_training_guard_v6.py')
    new=bodies(PROJECT/'profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py')
    changed={key for key in old if new.get(key)!=old[key]}
    assert changed=={'validate_training_approval','_training_claim_successor','claim_training_chunk'}


@pytest.fixture
def actual_protocol():
    """Retained CPU81da proof; source-only parsing, no transport or execution."""
    c=module(PROJECT/'mnc_harness/dfine_deadline_continuation.py','_actual_normal_continuation_peer')
    g=module(PROJECT/'profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py','_actual_normal_guard_peer')
    pin='acc015d79ff7ba1b81821b50c903be09e06a6e71b900060423b487fa2c242d29'
    raw=(PROJECT/c.CPU_REPORT).read_bytes();assert contract.digest(raw)==pin
    # The final registration itself must carry the exact retained actual pin.
    # No source or execution-authority override is used for this actual seam.
    assert c.CPU_REPORT_SHA==pin
    assert g.NORMAL_DEADLINE_CPU_REPORT_SHA256==pin
    proof=c.recovery(PROJECT);report=proof['report']
    context=SimpleNamespace(report=proof['original_report'],raw=proof['original_raw'])
    return SimpleNamespace(continuation=c,guardian=g,proof=proof,context=context,
        report=report,raw=raw,receipt=proof['receipt'])


def test_actual_81da_raw_schema_validates_to_378_and_guard_callback(actual_protocol):
    t=actual_protocol
    assert 'source_registration' not in t.report
    assert t.report['deadline_generation_plan']['source_registration']==t.proof['registration']
    assert t.report['cleanup_verified'] is True and t.report['ssh_connection_closed'] is True
    assert t.proof['durable_checkpoint']['updates']==378
    assert t.proof['durable_checkpoint']['cursor']=={'epoch':6,'index':0}
    assert t.proof['receipt']['tensor_contents_finite_reverified'] is False
    spec,approval,wrapper,by_path,read=handoff(t)
    assert t.guardian.validate_normal_deadline_predecessor(spec,approval,read_json=read,
        modules=(contract,cpu_guard))==approval['resume_checkpoint']


@pytest.mark.parametrize('change',['missing_middle','changed_cost','changed_pressure_workflow','shortened_recovery'])
def test_history_cannot_drop_or_relabel_prior_failures_costs_or_pressure_recovery(actual_protocol,change):
    c=actual_protocol.continuation
    raw=c.read_pin(PROJECT/c.HISTORY,c.HISTORY_SHA);history=json.loads(raw)
    assert c.validate_history(PROJECT,history,initial=True)
    value=deepcopy(history)
    if change=='missing_middle':del value['attempts'][1]
    elif change=='changed_cost':value['attempts'][0]['elapsed_wall_seconds']=0
    elif change=='changed_pressure_workflow':
        key=next(iter(value['resource_yield_workflows']))
        value['resource_yield_workflows'][key]['state']='invented'
    else:value['resource_yield_recoveries']=[]
    with pytest.raises(ValueError,match='historical_cost_or_row_changed'):
        c.validate_history(PROJECT,value)
    assert (PROJECT/c.HISTORY).read_bytes()==raw


def continuation_link(t):
    c=t.continuation;successor='00000000-0000-4000-8000-d7cd5e9838fd'
    value=json.loads(c.read_pin(PROJECT/c.HISTORY,c.HISTORY_SHA))
    link={'kind':'protected_cpu_verified_normal_deadline_resume','original_job_id':c.ORIGINAL_JOB,
        'original_report_sha256':c.ORIGINAL_SHA,'original_attempt_index':2,'successor_job_id':successor,
        'successor_chunk_index':3,'cpu_report':t.proof['cpu_report_pin'],'cpu_receipt':t.proof['receipt_pin'],
        'resume_updates':378,'resume_committed_exposures':5988,'resume_checkpoint_sha256':t.proof['durable_checkpoint']['sha256'],
        'runtime_profile_sha256':'f'*64,'guardian_sha256':contract.digest((PROJECT/c.GUARD).read_bytes()),
        'protected_cpu_elapsed_wall_seconds':t.proof['report']['elapsed_wall_seconds'],
        'cost_includes_original_failed_gpu_chunk':False,'original_gpu_cost_preserved_in_attempts':True,
        'resource_pressure_cause':False}
    value['normal_deadline_recoveries']=[link]
    value['attempts'].append({'job_id':successor,'chunk_index':3})
    return value,link


@pytest.mark.parametrize('field,bad',[
    ('protected_cpu_elapsed_wall_seconds',0),('protected_cpu_elapsed_wall_seconds',True),
    ('resource_pressure_cause',True),('resume_committed_exposures',6212),
    ('cost_includes_original_failed_gpu_chunk',True)])
def test_existing_normal_bridge_cannot_erase_cpu_cost_or_relabel_cause(actual_protocol,field,bad):
    t=actual_protocol;value,link=continuation_link(t)
    kwargs={'profile_sha256':'f'*64,'guardian_sha256':contract.digest((PROJECT/t.continuation.GUARD).read_bytes())}
    assert t.continuation.existing_link(value,t.proof,**kwargs)
    link[field]=bad
    with pytest.raises(ValueError):t.continuation.existing_link(value,t.proof,**kwargs)


@pytest.mark.parametrize('change',['wrong_claim_owner','wrong_claim_sha','changed_policy','changed_binding','different_gpu','payload392','missing_named_metadata','missing_raw_cpu','missing_cpu_pin'])
def test_guardian_refuses_coherent_but_wrong_normal_origin_or_receipt(protocol,change):
    t=protocol;spec,approval,wrapper,by_path,read=handoff(t)
    if change=='wrong_claim_owner':by_path[wrapper['original_claim']['path']]['guardian']={}
    elif change=='wrong_claim_sha':wrapper['original_claim']['sha256']='0'*64;by_path[approval['prior_chunk_report']['path']]=wrapper
    elif change=='changed_policy':spec.policy=type(spec.policy)(**{**asdict(spec.policy),'max_runtime_seconds':3600})
    elif change=='changed_binding':approval['binding']={**approval['binding'],'settings_sha256':'0'*64}
    elif change=='different_gpu':spec.gpu_uuid='GPU-another-actual-identity'
    elif change=='payload392':approval['resume_checkpoint']={**approval['resume_checkpoint'],'sha256':'0'*64}
    elif change=='missing_named_metadata':spec.command.readonly_file_pins=tuple(row for row in spec.command.readonly_file_pins if row[0]!=t.receipt['metadata_before']['checkpoint_commit']['path'])
    elif change=='missing_raw_cpu':by_path[wrapper['cpu_parent_report']['path']].pop('original_training_report_raw_base64')
    elif change=='missing_cpu_pin':t.guardian.NORMAL_DEADLINE_CPU_REPORT_SHA256=None
    with pytest.raises((ValueError,KeyError)):
        t.guardian.validate_normal_deadline_predecessor(spec,approval,read_json=read,modules=(contract,cpu_guard))
