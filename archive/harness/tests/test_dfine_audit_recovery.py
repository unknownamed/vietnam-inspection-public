"""Explicit synthetic derivative proofs; no SSH, models or lab execution.

The full spec's shape comes from read-only retained metadata. All normal-exit,
kernel/NVML and newly published generation facts below are inert test fixtures.
They never qualify the actual pressure-stopped report or authorize resume.
"""
import base64
from copy import deepcopy
from dataclasses import asdict, replace
import json
from pathlib import Path

import pytest

from mnc_harness import dfine_audit_recovery as recovery
from mnc_harness import lab_training_guard_v5 as guard
from test_lab_dfine_train_v5_client import chunk_fixture, train
from test_lab_cuda_client import snapshot

PROJECT = Path(__file__).parents[1]
RUN = '00000000-0000-4000-8000-9b15371571e9'
AUDIT = '00000000-0000-4000-8000-c2a5692e4ae1'


def record(value, path):
    raw = recovery.canonical(value)
    return {'path': path, 'sha256': recovery.digest(raw), 'bytes': len(raw),
            'raw_base64': base64.b64encode(raw).decode(), 'value': deepcopy(value)}


@pytest.fixture
def normal(monkeypatch, request):
    options=getattr(request,'param',{})
    report, tiny_spec, evidence = chunk_fixture(monkeypatch, **options)
    monkeypatch.setattr(train, 'GUARD_SHA', recovery.TRAINING_GUARD_SHA)
    retained = json.loads((PROJECT/'qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-76862a15ac4e.json').read_bytes())
    old = train.reconstruct_spec(retained['spec'], guard)
    command = replace(old.command,
        arguments=tuple(arg.replace(old.cwd, tiny_spec.cwd) for arg in old.command.arguments),
        training_approval_pin=(tiny_spec.cwd+'/training-approval.json', old.command.training_approval_pin[1]),
        readonly_file_pins=tuple((path.replace(old.cwd, tiny_spec.cwd), sha)
                                 for path, sha in old.command.readonly_file_pins))
    spec = replace(old, job_id=tiny_spec.job_id, cwd=tiny_spec.cwd,
        guardian_path=tiny_spec.cwd+'/lab_training_guard_v5.py', command=command)
    evidence['registration'] = asdict(command.runtime_registration)
    audit = report['post_exit_audit']
    runtime = audit['guardian_runtime_postexit']
    runtime.update(registration=evidence['registration'], guardian_sha256=recovery.TRAINING_GUARD_SHA)
    runtime_sha = train.cuda.fingerprint(runtime)
    audit['guardian_runtime_postexit_sha256'] = runtime_sha
    receipt = audit['receipt']
    receipt.update(job_id=spec.job_id, gpu_uuid=spec.gpu_uuid, worker_cleanup_verified=True,
        guardian_sha256=recovery.TRAINING_GUARD_SHA, unit=spec.unit,
        policy_sha256=recovery.digest(recovery.canonical(asdict(spec.policy))),
        runtime_registration=evidence['registration'], training_run_id=RUN, chunk_index=1,
        training_approval_sha256=command.training_approval_pin[1],
        owned_identity_keys=[[222,1015,4567]])
    receipt['training_runtime_postexit']['sha256'] = runtime_sha
    basic = {'receipt': deepcopy(receipt), 'snapshot': snapshot(100), 'observed_monotonic':100.1,
        'unit_inactive':True, 'guardian_identity_absent':True, 'source_pins_unchanged':True,
        'proc_scan_complete':True, 'cgroup_members':[], 'owned_cwd_processes':[]}
    audit.update(deepcopy(basic));audit['snapshot'] = snapshot(110);audit['observed_monotonic'] = 110.1
    audit.update(failure_details=None,numeric_diagnostics=None,training_failure_receipts=[],fit_failure_receipts=[])
    if options.get('epoch')==40:
        report['exit_code']=0
        audit['training_receipt']={'value':{**train.PRECISION_EVIDENCE,'training_completed':True,
            'binding':evidence['binding'],'cursor':{'epoch':40,'index':0},'updates':2520,
            'committed_exposures':39920,'checkpoint_sha256':'b'*64}}
    report.update(schema_version=1, job_id=spec.job_id, training_run_id=RUN, chunk_index=1,
        spec=asdict(spec), expected_binding=evidence['binding'], runtime_registration=evidence['registration'],
        state='training_chunk_stopped_and_cleanup_verified', execution_attempted=True,
        ssh_connection_closed=True, cleanup_verified=True, expanded_post_exit_audit_verified=False,
        audit_error_type='FixedHelperFailure', audit_fixed_helper_failure=deepcopy(recovery.KNOWN_FAULT),
        basic_post_exit_audit=basic, post_exit_audit=deepcopy(basic),
        training_approval_sha256=command.training_approval_pin[1], durable_checkpoint=None,
        started_at=1000., ended_at=2800., elapsed_wall_seconds=1800.,
        cost_summary={'observed_crop_exposures':812,'llm_token_usage':None},
        source_pins={str(PROJECT/'tools/run-lab-dfine-train-v5.py'): recovery.CORE_PARENT_SHA})
    profile = {'schema_version':1, 'core_parent_sha256':recovery.CORE_PARENT_SHA,
        'training_guard_sha256':recovery.TRAINING_GUARD_SHA, 'worker_sha256':recovery.WORKER_SHA,
        'reader_source_sha256':'1'*64, 'audited_parent_sha256':'2'*64,
        'original_post_audit_sha256':'3'*64,'patched_post_audit_sha256':'4'*64,
        'known_fault':deepcopy(recovery.KNOWN_FAULT)}
    original = record(report, str(PROJECT/'qa-output/dfine-lab-training-v3'/(spec.job_id+'.json')))
    fresh = {'schema_version':1,'purpose':recovery.PURPOSE,'audit_id':AUDIT,'target_job_id':spec.job_id,
        'original_report':original,'reader_profile':profile,'post_exit_audit':audit,
        'source_pins':{'mnc_harness/dfine_audit_reader.py':'1'*64,
            'tools/run-lab-dfine-train-audited.py':'2'*64,
            'tools/run-lab-dfine-train-v5.py':recovery.CORE_PARENT_SHA},
        'started_at':3000.,'ended_at':3040.,'elapsed_wall_seconds':40.,
        'ssh_connection_closed':True,'model_imported':False,'gpu_used':False,
        'training_started':False,'guard_launched':False}
    return report, fresh, spec, evidence, profile


def validate(normal):
    report, fresh, spec, evidence, profile = normal
    observed = record(fresh, str(PROJECT/'qa-output/dfine-audit-recovery'/(AUDIT+'.json')))
    return recovery.validate_reader_recovery(report,
        original_raw_sha256=fresh['original_report']['sha256'],
        fresh_audit=observed, fresh_audit_raw_sha256=observed['sha256'],
        spec=spec, evidence=evidence, guard=guard, core=train, reader_profile=profile)


def repin_original(normal):
    report, fresh, *_ = normal
    fresh['original_report'] = record(report, fresh['original_report']['path'])


def test_frozen_classifier_derivative_preserves_original_state_and_cost(normal):
    report, fresh, *_ = normal
    before = deepcopy(normal)
    result = validate(normal)
    assert result['qualified_training_state'] == 'training_chunk_paused_and_cleanup_verified'
    assert result['durable_checkpoint']['updates'] == 50
    assert result['original_state'] == 'training_chunk_stopped_and_cleanup_verified'
    assert result['original_training_cost']['elapsed_wall_seconds'] == 1800
    assert result['original_training_cost']['cost_summary']['llm_token_usage'] is None
    assert result['additional_auditor_cost']['elapsed_wall_seconds'] == 40
    assert result['resume_authorized'] is False and result['metrics'] is None
    assert result['original_failed_ledger_row_reclassified'] is False
    assert result['original_report_modified'] is False and result['pressure_recovery_claimed'] is False
    assert normal == before and report['durable_checkpoint'] is None


@pytest.mark.parametrize('normal',[{'epoch':40,'index':0,'guard_state':'worker_succeeded'}],indirect=True)
def test_complete_training_derivative_still_has_no_performance_or_resume_claim(normal):
    result=validate(normal)
    assert result['qualified_training_state']=='training_chunk_complete_and_cleanup_verified'
    assert result['durable_checkpoint']['updates']==2520
    assert result['classification_reason'].endswith('performance_unverified')
    assert result['metrics'] is None and result['resume_authorized'] is False


@pytest.mark.parametrize('state',['resource_pressure_stop_ours_first','worker_failed','guardian_interrupted','ssh_lease_pipe_closed'])
def test_pressure_engine_or_unknown_control_is_not_normal_derivative(normal, state):
    report, fresh, *_ = normal
    report['basic_post_exit_audit']['receipt']['state'] = state
    fresh['post_exit_audit']['receipt']['state'] = state
    repin_original(normal)
    with pytest.raises(ValueError, match='only_known_normal_reader_fault'):
        validate(normal)


@pytest.mark.parametrize('field,value',[
    ('audit_error_type','ValueError'), ('audit_fixed_helper_failure',{'exception_type':'AttributeError','source_line':273,'error_code':None}),
    ('error_type','TimeoutError'), ('error_code','dfine_worker_failed'), ('cleanup_verified',None),
    ('expanded_post_exit_audit_verified',True), ('ssh_connection_closed',False),
    ('lease_channel_close_unverified',True), ('sftp_close_unverified',True),
    ('training_run_id','invalid'), ('chunk_index',True)])
def test_coherently_rehashed_ineligible_original_still_holds(normal, field, value):
    normal[0][field] = value;repin_original(normal)
    with pytest.raises(ValueError):validate(normal)


@pytest.mark.parametrize('field,value',[
    ('training_runtime_postexit_verified',False), ('policy_sha256','0'*64), ('unit','other.service'),
    ('runtime_registration',{}), ('training_run_id','other'), ('chunk_index',True),
    ('training_approval_sha256','0'*64)])
def test_original_guard_runtime_policy_and_lineage_cannot_be_rebound(normal, field, value):
    normal[0]['basic_post_exit_audit']['receipt'][field] = value
    normal[1]['post_exit_audit']['receipt'][field] = value
    repin_original(normal)
    with pytest.raises(ValueError):validate(normal)


@pytest.mark.parametrize('field,value',[
    ('unit_inactive',False), ('guardian_identity_absent',False), ('source_pins_unchanged',False),
    ('proc_scan_complete',False), ('cgroup_members',[123]), ('owned_cwd_processes',[{'pid':123}]),
    ('training_metadata_errors',{'checkpoint':'unreadable'}), ('metadata_readback_error_type','OSError')])
def test_fresh_typed_cleanup_and_whole_metadata_required(normal, field, value):
    normal[1]['post_exit_audit'][field] = value
    with pytest.raises(ValueError):validate(normal)


@pytest.mark.parametrize('change',['incomplete_nvml','same_observation','different_boot','receipt_changed','source_changed','gpu_started','cost_lost'])
def test_freshness_sources_execution_scope_and_separate_cost(normal, change):
    fresh = normal[1]
    if change=='incomplete_nvml':fresh['post_exit_audit']['snapshot']['gpu_telemetry_complete']=False
    if change=='same_observation':fresh['post_exit_audit']['observed_monotonic']=100.1
    if change=='different_boot':fresh['post_exit_audit']['snapshot']['boot_id']='different'
    if change=='receipt_changed':fresh['post_exit_audit']['receipt']['guardian_sha256']='0'*64
    if change=='source_changed':fresh['source_pins']['tools/run-lab-dfine-train-v5.py']='0'*64
    if change=='gpu_started':fresh['gpu_used']=True
    if change=='cost_lost':fresh['elapsed_wall_seconds']=0
    with pytest.raises(ValueError):validate(normal)


@pytest.mark.parametrize('field,value',[
    ('failure_details',{'value':{'error_code':'dfine_nonfinite_loss'}}),
    ('training_failure_receipts',[{'value':{'error_code':'dfine_worker_failed'}}]),
    ('fit_failure_receipts',[{'value':{'error_code':'dfine_worker_failed'}}]),
    ('numeric_diagnostics',{'value':{'phase':'training_gradient_failure_recorded'}})])
def test_concurrent_numeric_failure_does_not_become_reader_recovery(normal, field, value):
    normal[1]['post_exit_audit'][field] = value
    with pytest.raises(ValueError, match='frozen_training_classifier_rejected'):
        validate(normal)


@pytest.mark.parametrize('field,value',[
    ('failure_details',{'value':{'error_code':'dfine_nonfinite_loss'}}),
    ('training_failure_receipts',[{'value':{'error_code':'dfine_worker_failed'}}]),
    ('numeric_diagnostics',{'value':{'phase':'training_gradient_failure_recorded'}})])
def test_original_positive_failure_cannot_be_erased_by_later_all_clear(normal,field,value):
    normal[0]['bounded_training_failure_audit']={'values':{field:value},'readback_errors':{}}
    repin_original(normal)
    with pytest.raises(ValueError,match='only_known_normal_reader_fault'):validate(normal)


def test_raw_bytes_cannot_be_replaced_by_value_or_boolean(normal):
    normal[1]['original_report']['value']['cost_summary']['observed_crop_exposures']=0
    with pytest.raises(ValueError, match='raw_bytes_changed'):validate(normal)


@pytest.mark.parametrize('field',['failure_details','numeric_diagnostics','training_failure_receipts','fit_failure_receipts'])
def test_missing_failure_readback_is_unknown(normal,field):
    del normal[1]['post_exit_audit'][field]
    with pytest.raises(ValueError,match='fresh_typed_complete_audit_required'):validate(normal)


def test_original_known_time_cost_cannot_be_lost(normal):
    normal[0]['elapsed_wall_seconds']=None;repin_original(normal)
    with pytest.raises(ValueError,match='additional_auditor_cost_required'):validate(normal)


def test_auditor_record_cannot_alias_original_report(normal):
    normal[1]['original_report']['path']=str(PROJECT/'qa-output/dfine-audit-recovery'/(AUDIT+'.json'))
    with pytest.raises(ValueError,match='separate_immutable_auditor_record_required'):validate(normal)


def test_inmemory_dataclass_tuples_equal_saved_json_without_rewriting(normal):
    report, fresh, spec, *_ = normal
    report['spec']=asdict(spec)
    assert recovery.canonical(report)==recovery.canonical(fresh['original_report']['value'])
    assert validate(normal)['durable_checkpoint']['updates']==50


def test_actual_pressure_report_is_explicitly_ineligible(normal):
    actual=json.loads((PROJECT/'qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-76862a15ac4e.json').read_bytes())
    assert actual['basic_post_exit_audit']['receipt']['state']=='resource_pressure_stop_ours_first'
    assert actual['basic_post_exit_audit']['receipt']['training_runtime_postexit_verified'] is False
    normal[0].update(actual)
    normal[1]['target_job_id']=actual['job_id'];normal[1]['post_exit_audit']['receipt']=deepcopy(actual['basic_post_exit_audit']['receipt'])
    normal=list(normal);normal[2]=train.reconstruct_spec(actual['spec'],guard)
    normal[3]={'binding':actual['expected_binding'],'registration':actual['runtime_registration']}
    repin_original(normal)
    normal[1]['original_report']['path']=str(PROJECT/'qa-output/dfine-lab-training-v3'/(actual['job_id']+'.json'))
    with pytest.raises(ValueError, match='only_known_normal_reader_fault'):validate(normal)


def test_no_executor_model_or_filesystem_mutation_authority():
    import ast
    tree=ast.parse(Path(recovery.__file__).read_text())
    imports={alias.name.split('.')[0] for node in ast.walk(tree) if isinstance(node,ast.Import) for alias in node.names}
    assert not imports & {'torch','numpy','paramiko','subprocess','socket','os'}
    calls={node.func.attr for node in ast.walk(tree) if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute)}
    assert not calls & {'write_bytes','write_text','open','mkdir','connect','load','loads_state_dict','reserve','save','finish'}
