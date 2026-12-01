"""Actual stopped raw metadata; all new resource observations are explicit fixtures."""
import ast
import base64
from copy import deepcopy
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_observability_recovery as c
from mnc_harness import lab_owned_worker_reap_guard as guard
from test_dfine_deadline_recovery import completed_cpu,deadline_context

ROOT=Path(__file__).parents[1]
JOB='00000000-0000-4000-8000-45db37dc376a'
RAW_SHA='99ff0db69c61c0c59c5e00cf88fe346eafa762972a8f24b450fa3a2dd8753bd9'


@pytest.fixture
def actual():
    path=ROOT/'qa-output/dfine-lab-training-v3'/(JOB+'.json');raw=path.read_bytes();assert c.digest(raw)==RAW_SHA
    report=c.parse(raw)
    registration={'schema_version':1,'purpose':'reviewed_fixed_dfine_generation_yield_sources_v1',
        'training_parent_path':'tools/run-lab-dfine-train-v5.py','training_guard_path':'mnc_harness/lab_training_guard_v5.py',
        'training_parent_sha256':'1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5',
        'training_guard_sha256':'4b26f7fc21e610f4bf254ff7f8fdd6ae01fedaea04eaba50436bfa8610afac14',
        'worker_sha256':c.WORKER_SHA,'assets_sha256':c.ASSETS_SHA,'asset_root':c.ROOT+'/assets/dfine-transaction-v6',
        'checkpoint_protocol':c.PROTOCOL,'precision_policy':c.PRECISION['precision_policy'],'cpu_guard_sha256':c.CPU_GUARD_SHA,
        'review_ref':'explicit-source-only-observability-fixture'}
    return raw,report,registration


def resource_fixture(actual,*,gpu=False,resolved=False):
    raw,prior,registration=actual;audit=deepcopy(prior['post_exit_audit'])
    baseline=deepcopy(audit['snapshot']);current=deepcopy(baseline)
    current['observed_monotonic']=baseline['observed_monotonic']+.1
    # Explicit fresh fixture times; never presented as a new actual observation.
    for snap in (baseline,current):
        snap.update(memory_available_bytes=80*1024**3,memory_psi_full_avg10=0.,load1=0.)
        if resolved:
            for g in snap['gpus']:
                if g['uuid']==prior['spec']['gpu_uuid']:g.update(free_mib=40000,utilization_percent=0)
            for p in snap['gpu_processes']:
                if p['gpu_uuid']==prior['spec']['gpu_uuid']:p['utilization_percent']=0
        else:
            for g in snap['gpus']:
                if g['uuid']==prior['spec']['gpu_uuid']:g['utilization_percent']=56
            for p in snap['gpu_processes']:
                if p['gpu_uuid']==prior['spec']['gpu_uuid']:p['utilization_percent']=None
    audit['snapshot']=deepcopy(current);audit['observed_monotonic']=current['observed_monotonic']
    return {'schema_version':1,'purpose':'fixed_dfine_observability_resource_observation_v1','source_sha256':'a'*64,
        'source_registration':registration,'original_training_report_raw_base64':base64.b64encode(raw).decode(),
        'original_report_sha256':c.digest(raw),'runtime_registration':prior['spec']['command']['runtime_registration'],
        'model_imported':False,'gpu_used':False,'recovery_sha256':'b'*64 if gpu else None,
        'admission_scope':'gpu_successor' if gpu else 'cpu_only','preflight':{'baseline':baseline,'current':current},
        'post_exit_audit':audit,'observation_started_at':prior['ended_at']+120,'observed_at_unix':prior['ended_at']+120.2,
        'ssh_connection_closed':True,'elapsed_wall_seconds':.2}


def test_actual_safety_stop_keeps_unknown_distinct_and_old_contract_stays_closed(actual):
    raw,report,registration=actual
    result=c.prior_report(report,guard=guard,registration=registration)
    assert result['kind']=='known_safety_observation_yield'
    assert result['cause_kind']=='utilization_observation_unavailable'
    assert result['positive_resource_cause_observed'] is False
    assert result['positive_safety_observation_stop_observed'] is True
    assert result['underlying_foreign_utilization_established'] is False
    assert result['elapsed_wall_seconds']==report['elapsed_wall_seconds']>0
    assert result['durable_checkpoint'] is None and result['failure_artifact_verification_pending'] is True
    from mnc_harness import dfine_generation_recovery as old
    with pytest.raises(ValueError,match='positive_resource_cause_required'):
        old.prior_report(report,guard=guard,registration=registration)
    assert c.digest(raw)==RAW_SHA


@pytest.mark.parametrize('change',['no_cleanup','wrong_guard','unknown_reason','positive_pressure','engine','numeric','foreign_cwd','partial_nvml'])
def test_other_failures_never_become_observability_yield(actual,change):
    raw,report,registration=actual;report=deepcopy(report)
    if change=='no_cleanup':report['cleanup_verified']=None
    elif change=='wrong_guard':registration={**registration,'training_guard_sha256':'0'*64}
    elif change=='unknown_reason':
        for key in ('post_exit_audit','basic_post_exit_audit'):report[key]['receipt']['stop_reasons']=['invented']
    elif change=='positive_pressure':
        for key in ('post_exit_audit','basic_post_exit_audit'):report[key]['receipt']['stop_reasons']=['host_memory_pressure']
    elif change=='engine':report['post_exit_audit']['failure_details']={'actual_failure':True}
    elif change=='numeric':report['post_exit_audit']['numeric_diagnostics']={'value':{'phase':'training_gradient_failure_recorded'}}
    elif change=='foreign_cwd':
        for key in ('post_exit_audit','basic_post_exit_audit'):report[key]['owned_cwd_processes']=[{'unknown':True}]
    else:
        for key in ('post_exit_audit','basic_post_exit_audit'):report[key]['snapshot']['gpu_telemetry_complete']=False
    with pytest.raises((ValueError,KeyError)):c.prior_report(report,guard=guard,registration=registration)


def test_cpu_admission_does_not_require_or_grant_gpu_utilization_clearance(actual):
    report=resource_fixture(actual);proof=c.resource_report(report,guard=guard,registration=actual[2],expected_parent_sha256='a'*64)
    assert proof['kind']=='cpu_resource_clearance_verified' and proof['host_telemetry_complete'] is True
    assert proof['gpu_utilization_clearance_granted'] is False
    assert proof['positive_resource_cause_observed'] is False
    gpu=resource_fixture(actual,gpu=True)
    denied=c.gpu_resource_report(gpu,guard=guard,registration=actual[2],expected_parent_sha256='a'*64)
    assert denied['kind']=='known_resources_unavailable' and denied['utilization_observation_usable'] is False
    assert c.OBSERVABILITY_REASON in denied['resource_stop_reasons']


def test_gpu_successor_does_not_treat_idle_fallback_zero_as_an_actual_sample(actual):
    report=resource_fixture(actual,gpu=True,resolved=True)
    proof=c.gpu_resource_report(report,guard=guard,registration=actual[2],expected_parent_sha256='a'*64)
    assert proof['kind']=='known_resources_unavailable' and proof['utilization_observation_usable'] is False
    assert proof['gpu_utilization_clearance_granted'] is False
    assert proof['raw_utilization_evidence_registered'] is False and proof['gpu_resume_admitted'] is False
    assert 'raw_per_process_utilization_evidence_not_registered' in proof['resource_stop_reasons']
    with pytest.raises(ValueError):c.resource_report(report,guard=guard,registration=actual[2],expected_parent_sha256='a'*64)


@pytest.mark.parametrize('change',['host_pressure','host_ram','partial_nvml','live_unit','stale','wrong_source'])
def test_cpu_conditions_remain_strict_while_gpu_condition_is_separate(actual,change):
    report=resource_fixture(actual)
    if change=='host_pressure':report['preflight']['current']['memory_psi_full_avg10']=.51
    elif change=='host_ram':report['preflight']['current']['memory_available_bytes']=39*1024**3
    elif change=='partial_nvml':report['preflight']['current']['gpu_telemetry_complete']=False
    elif change=='live_unit':report['post_exit_audit']['unit_inactive']=False
    elif change=='stale':report['observed_at_unix']+=4
    else:report['source_sha256']='b'*64
    try:proof=c.resource_report(report,guard=guard,registration=actual[2],expected_parent_sha256='a'*64)
    except ValueError:return
    assert proof['kind']=='known_cpu_resources_unavailable' and proof['resource_stop_reasons']


def test_fresh_clearance_checks_cooldown_and_same_parent_clock_only(actual):
    report=resource_fixture(actual);raw=c.canonical(report)
    kwargs={'guard':guard,'registration':actual[2],'expected_parent_sha256':'a'*64}
    assert c.require_clearance(actual[0],raw,started_at=report['observed_at_unix']+.1,**kwargs)
    with pytest.raises(ValueError):c.require_clearance(actual[0],raw,started_at=report['observed_at_unix']+31,**kwargs)


def test_ledger_quiescence_preserves_four_rows_and_rejects_cost_or_active_owner(actual):
    raw=(ROOT/'qa-output/dfine-observability-fixtures/after-6aa-ledger.json').read_bytes()
    value=c.parse(raw);job='00000000-0000-4000-8000-11e594f48195'
    assert c.ledger_quiescence(raw,actual[0],job)['attempt_count']==4
    for changed in ({**value,'active_job_id':job},{**value,'active_protected_job_id':'00000000-0000-4000-8000-e79acd97ac88'}):
        with pytest.raises(ValueError):c.ledger_quiescence(c.canonical(changed),actual[0],job)
    changed=deepcopy(value);changed['attempts'][-1]['elapsed_wall_seconds']=0
    with pytest.raises(ValueError):c.ledger_quiescence(c.canonical(changed),actual[0],job)


def test_observed_current_pointer_cannot_silently_fall_back_to_initial_generation(actual):
    plan=c.make_plan(actual[0],guard=guard,registration=actual[2],clearance_sha256='4'*64)
    row=actual[1]['post_exit_audit']['checkpoint_pointer']
    assert plan['checkpoint_lookup']['observed_current_pointer']=={k:row[k] for k in ('path','sha256')}
    with pytest.raises(ValueError,match='observed_current_generation_not_recovered'):
        c.recovered_progress(actual[1]['initial_resume'],plan)


def test_unobserved_pointer_future_early_yield_retains_exact_initial_fallback(actual):
    raw,report,registration=actual;report=deepcopy(report);report['post_exit_audit']['checkpoint_pointer']=None
    plan=c.make_plan(c.canonical(report),guard=guard,registration=registration,clearance_sha256='4'*64)
    assert plan['checkpoint_lookup']['observed_current_pointer'] is None
    assert c.recovered_progress(report['initial_resume'],plan)==report['initial_resume']


def test_helper_discovery_and_fd_protection_bodies_match_frozen_original():
    def definitions(path):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(path.read_bytes()).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    old=definitions(ROOT/'tools/verify-dfine-generation-recovery.py');new=definitions(ROOT/'tools/verify-dfine-observability-generation.py')
    for name in ('key','load_owned','metadata_read','metadata_collect','failure_artifacts','load_transaction_worker','discover_generation'):
        assert old[name]==new[name]
    source=(ROOT/'tools/verify-dfine-observability-generation.py').read_text(encoding='utf8')
    imports={a.name for n in ast.walk(ast.parse(source)) if isinstance(n,ast.Import) for a in n.names}
    assert not imports&{'torch','torchvision','numpy','pickle'} and 'torch.load' not in source
    assert source.count('helper.hash_file(path,payload_before)')==2


@pytest.mark.parametrize('name',['verify-dfine-observability-generation.py','run-lab-dfine-observability-generation.py'])
def test_new_tools_default_inert_even_before_source_registration(name,capsys):
    path=ROOT/'tools'/name;spec=importlib.util.spec_from_file_location('_inert_new_'+name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    assert m.main([])==0 and json.loads(capsys.readouterr().out)['gpu_used'] is False


@pytest.fixture
def observability_cpu(actual,completed_cpu):
    """Explicit fake successful CPU proof; retained real source metadata only."""
    original,stopped,registration=actual
    report=json.loads(c.canonical(completed_cpu.report).decode().replace('deadline-generation','observability-generation')
        .replace('deadline_generation','observability_generation'))
    job=report['job_id'];cwd=c.ROOT+'/'+job;helper_sha,contract_sha,parent_sha='6'*64,'7'*64,'a'*64
    clearance=c.canonical(resource_fixture(actual))
    plan=c.make_plan(original,guard=guard,registration=registration,clearance_sha256=c.digest(clearance))
    report.update(observability_generation_plan=plan,original_training_report_raw_base64=base64.b64encode(original).decode(),
        resource_clearance_raw_base64=base64.b64encode(clearance).decode(),started_at=json.loads(clearance)['observed_at_unix']+.1,
        cause_kind=c.CAUSE_KIND,positive_resource_cause_observed=False,positive_safety_observation_stop_observed=True,
        source_pins={str(ROOT/'tools/run-lab-dfine-observability-generation.py'):parent_sha})
    cmd=report['spec']['command'];cmd['arguments'][4]=c.fingerprint(plan)
    pins=dict(cmd['readonly_file_pins']);pins[cwd+'/original-training-report.json']=c.digest(original)
    pins[cwd+'/observability-generation-plan.json']=c.fingerprint(plan)
    pins[cwd+'/training-guard-source.bin']=registration['training_guard_sha256']
    cmd['readonly_file_pins']=list(pins.items())
    ledger=(ROOT/'qa-output/dfine-observability-fixtures/after-6aa-ledger.json').read_bytes()
    report['training_ledger_before']=c.ledger_quiescence(ledger,original,job)
    report['training_ledger_after']=deepcopy(report['training_ledger_before'])
    audit=report['post_exit_audit'];value=audit['observability_generation_result']
    prior_audit=stopped['post_exit_audit'];durable=c.closure(prior_audit,stopped['expected_binding'])
    selected={k:deepcopy(prior_audit[k]) for k in ('checkpoint_pointer','checkpoint_commit','checkpoint_receipt')}
    quiescence={'unit':plan['prior_receipt']['unit'],'unit_inactive':True,
        'recorded_identities_retired':plan['prior_receipt']['owned_identity_keys'],'processes_signalled':False}
    value.update(purpose=plan['purpose'],cause_kind=c.CAUSE_KIND,positive_resource_cause_observed=False,
        positive_safety_observation_stop_observed=True,underlying_foreign_utilization_established=False,
        source_sha256=helper_sha,contract_sha256=contract_sha,plan_sha256=c.fingerprint(plan),original_report_sha256=c.digest(original),
        clearance_sha256=c.digest(clearance),source_registration=registration,source_registration_sha256=c.fingerprint(registration),
        training_run_id=plan['training_run_id'],original_job_id=plan['original_job_id'],source_pins_verified=plan['source_pins'],
        metadata_before=selected,metadata_after=deepcopy(selected),related_metadata_before=prior_audit['checkpoint_related_metadata'],
        related_metadata_after=deepcopy(prior_audit['checkpoint_related_metadata']),related_payloads_before=prior_audit['checkpoint_related_payloads'],
        related_payloads_after=deepcopy(prior_audit['checkpoint_related_payloads']),durable_checkpoint=durable,
        payload_sha256_before=durable['sha256'],payload_sha256_after=durable['sha256'],prior_quiescence_before=quiescence,
        prior_quiescence_after=deepcopy(quiescence))
    for key in ('normal_stop_artifacts_before','normal_stop_artifacts_after','recovery_cause','resource_pressure_cause','original_runtime_audit_verified'):
        value.pop(key,None)
    def sign():
        audit['observability_generation_receipt']=deepcopy(value);raw=c.canonical(value)
        audit['observability_generation_receipt_raw_base64']=base64.b64encode(raw).decode()
        audit['observability_generation_receipt_sha256']=c.digest(raw)
    sign()
    return SimpleNamespace(report=report,value=value,audit=audit,sign=sign,kwargs={'guard':guard,'source_registration':registration,
        'expected_helper_sha256':helper_sha,'expected_contract_sha256':contract_sha,'expected_parent_sha256':parent_sha})


def test_completed_cpu_requires_actual_full_chain_but_never_relabels_uncertainty(observability_cpu):
    t=observability_cpu;value=c.validate_cpu_report(t.report,**t.kwargs)
    assert value['durable_checkpoint']['updates']==450 and value['durable_checkpoint']['committed_exposures']==7130
    assert value['positive_resource_cause_observed'] is False and value['tensor_contents_finite_reverified'] is False
    assert value['checkpoint_deserialized'] is False


@pytest.mark.parametrize('change',['missing_runtime','payload_sha','numeric_failure','missing_closure','live_prior',
    'positive_relabel','tensor_claim','ledger_cost','ledger_read_error','unknown_failure','no_fresh_cleanup','larger_cpu_ram'])
def test_cpu_recovery_never_qualifies_partial_integrity_or_unknown_cleanup(observability_cpu,change):
    t=observability_cpu
    if change=='missing_runtime':t.value['runtime_after']['state']='metadata_only'
    elif change=='payload_sha':t.value['payload_sha256_after']='0'*64
    elif change=='numeric_failure':t.value['failure_artifacts_before']['training']['failure_files']=['failure-details.json']
    elif change=='missing_closure':t.value['related_metadata_before']=[]
    elif change=='live_prior':t.value['prior_quiescence_after']['unit_inactive']=False
    elif change=='positive_relabel':t.value['positive_resource_cause_observed']=True
    elif change=='tensor_claim':t.value['tensor_contents_finite_reverified']=True
    elif change=='ledger_cost':t.report['training_ledger_before']['attempt_count']=0
    elif change=='ledger_read_error':t.report['training_ledger_readback_error_type']='PermissionError'
    elif change=='unknown_failure':t.audit['generation_metadata_errors']={'generation_helper_failure':'PermissionError'}
    elif change=='no_fresh_cleanup':t.audit['post_metadata_fresh_audit_verified']=False
    else:t.audit['receipt']['kernel_control_last']['memory_max_bytes']=16*1024**3
    t.sign()
    with pytest.raises((ValueError,KeyError)):c.validate_cpu_report(t.report,**t.kwargs)
