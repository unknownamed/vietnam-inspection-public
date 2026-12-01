"""Full FP32 parent fixtures and retained public local evidence; no ML/SSH."""
import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path

import pytest

SOURCE=Path(__file__).parents[1]/'tools/run-lab-dfine-fit-v4.py'
loader=importlib.util.spec_from_file_location('fixed_fp32_fit_parent_test',SOURCE)
fit=importlib.util.module_from_spec(loader);loader.loader.exec_module(fit)


def spec():
    from test_lab_dfine_fit_v2_client import spec as oldspec
    value=asdict(oldspec());value.update(guardian_path=value['cwd']+'/lab_fp32_fit_guard.py',guardian_sha256=fit.CURRENT_GUARD_SHA)
    value['command'].update(entrypoint=fit.FP32_ROOT+'/code/mnc_harness/adapters/dfine_worker.py',
        entrypoint_sha256=fit.WORKER_SHA,arguments=fit.fit_arguments(value['cwd']),fit_probe_scope=fit.FIT_SCOPE)
    return fit.reconstruct_spec(value)


def numeric_audit():
    from test_lab_dfine_fit_v3_client import numeric_audit as prior_audit
    s=spec();audit,binding=prior_audit();result=audit['fit_receipt']['value']
    result.update(fit_probe_scope=fit.FIT_SCOPE,**fit.PRECISION_EVIDENCE)
    audit['checkpoint_receipt']['value'].update(fit.PRECISION_EVIDENCE)
    audit['checkpoint_readback']['path']=s.cwd+'/fit-probe/probe-roundtrip.pth'
    audit['runtime_receipt']['registration']=asdict(s.command.runtime_registration)
    audit['allocator_receipt'].update(gpu_uuid=s.gpu_uuid,fit_probe_scope=fit.FIT_SCOPE,runtime_registration=asdict(s.command.runtime_registration))
    body=audit['numeric_diagnostics']['value'];body.update(fit.PRECISION_EVIDENCE,initial_grad_scaler_scale=1.)
    for row,phase in zip(body['gradient_checks'],('negative_after_fp32_backward','positive_after_fp32_backward','after_disabled_scaler_unscale_before_clip')):
        row.update(phase=phase,scale=1.)
    rehash(audit)
    return s,audit,binding


def rehash(audit):
    record=audit['numeric_diagnostics'];record['sha256']=fit.cuda.fingerprint(record['value'])
    audit['fit_receipt']['value']['numeric_diagnostics_sha256']=record['sha256']


def test_default_inert_even_without_metadata_or_credentials(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(fit,'QA',tmp_path/'qa')
    monkeypatch.setattr(fit.cuda,'connect',lambda:pytest.fail('credentials'))
    monkeypatch.setattr(fit.cuda,'read_json',lambda *a:pytest.fail('metadata'))
    assert fit.main([])==0 and not list(tmp_path.iterdir())
    assert json.loads(capsys.readouterr().out)['model_loaded'] is False


def test_current_guard_is_cached_and_legacy_guard_keeps_its_own_identity():
    s=spec();g=fit.get_guard();assert g is fit.get_guard()
    assert type(s) is g.JobSpec and type(s.command) is g.ReviewedCommand
    assert type(s.command.runtime_registration) is g.LinuxRuntimeRegistration
    assert type(s.policy) is g.GuardPolicy and s.policy==fit.fit_policy()
    assert fit.cuda.GUARD_SHA==fit.GUARD_SHA!=fit.CURRENT_GUARD_SHA
    assert s.command.fit_probe_scope=='dfine_x_fp32_micro1_one_optimizer_step_peak_only'
    assert s.policy.max_runtime_seconds==300 and s.policy.gpu_budget_mib==12000
    assert s.policy.gpu_fraction==.25 and s.policy.gpu_context_reserve_mib==1024 and s.policy.gpu_free_reserve_mib==16384


@pytest.mark.parametrize('mutation',['guard','scope','worker','assets','train','resume'])
def test_current_spec_never_accepts_legacy_scope_or_arbitrary_assets(mutation):
    value=asdict(spec())
    if mutation=='guard':value['guardian_sha256']=fit.GUARD_SHA
    if mutation=='scope':value['command']['fit_probe_scope']='dfine_x_amp_micro1_one_optimizer_step_peak_only'
    if mutation=='worker':value['command']['entrypoint_sha256']=fit.NUMERICS_WORKER_SHA
    if mutation=='assets':value['command']['arguments']=list(value['command']['arguments']);value['command']['arguments'][2]=fit.NUMERICS_ROOT+'/assets.v4.json'
    if mutation=='train':value['command']['arguments']=('train',*value['command']['arguments'][1:])
    if mutation=='resume':value['command']['arguments']=(*value['command']['arguments'],'--resume','anything')
    with pytest.raises(ValueError):fit.reconstruct_spec(value)


def test_good_success_requires_precision_checkpoint_and_finite_three_phase_numeric():
    s,audit,binding=numeric_audit()
    assert fit.fit_result_verified(audit,s,binding) and fit.numeric_result_verified(audit,binding)
    audit['checkpoint_readback']['sha256']='0'*64
    assert not fit.fit_result_verified(audit,s,binding) and fit.numeric_result_verified(audit,binding)


@pytest.mark.parametrize('key,value',[
    ('precision_policy','model_amp_fp16_loss_explicit_fp32_v1'),('runtime_precision_override',False),
    ('settings_amp_declaration','fp32'),('settings_amp_controls_runtime',True),('scaler_enabled',True),
    ('autocast_enabled',True),('tf32_allowed',True),('effective_grad_scaler_scale',True),
    ('initial_grad_scaler_scale',65536),('automatic_overflow_retries',1),('successful_optimizer_steps',0),
    ('fit_probe_exposures',3),('nonfinite_loss_replacement_used',True)])
def test_precision_replay_or_fake_finite_fields_block_promotion(key,value):
    s,audit,binding=numeric_audit();audit['numeric_diagnostics']['value'][key]=value;rehash(audit)
    assert not fit.numeric_result_verified(audit,binding)


@pytest.mark.parametrize('key,value',[('scale',65536),('scale',True),('nan_elements',1),('positive_inf_elements',1),
    ('negative_inf_elements',1),('l2_norm_fp64',None),('gradients_modified_by_diagnostic',True),
    ('phase','positive_after_scaled_backward')])
def test_each_fp32_label_phase_must_prove_actual_finite_unscaled_gradient(key,value):
    _,audit,binding=numeric_audit();audit['numeric_diagnostics']['value']['gradient_checks'][1][key]=value;rehash(audit)
    assert not fit.numeric_result_verified(audit,binding)


def test_fit_and_checkpoint_precision_conflicts_are_independently_rejected():
    s,audit,binding=numeric_audit();audit['checkpoint_receipt']['value']['scaler_enabled']=True
    assert not fit.fit_result_verified(audit,s,binding)
    s,audit,binding=numeric_audit();audit['fit_receipt']['value']['autocast_enabled']=True
    assert not fit.fit_result_verified(audit,s,binding) and not fit.numeric_result_verified(audit,binding)


def test_actual_new_fp32_cpu_and_historical_numerics_evidence_are_kept_separate():
    assets=fit.asset_evidence(fit.completed_parent_report(fit.ASSET_SUCCESS,fit.PROJECT/'qa-output/lab-guard'),fit.fixed_plan())
    evidence=fit.fp32_evidence(fit.completed_fp32_report(),fit.fp32_plan(),assets)
    assert evidence['receipt_sha256']==fit.FP32_RECEIPT_SHA and len(evidence['files'])==5
    assert fit.completed_fp32_report()['job_id']=='00000000-0000-4000-8000-81c18eedebdc'
    assert fit.numerics_plan()['worker_sha256']==fit.NUMERICS_WORKER_SHA!=fit.WORKER_SHA
    assert fit.numerics_evidence(fit.completed_numerics_report(),fit.numerics_plan(),assets)['receipt_sha256']==fit.NUMERICS_RECEIPT_SHA


@pytest.mark.parametrize('mutation',['incomplete_nvml','receipt','old_worker','cleanup'])
def test_fp32_publication_rejects_mutated_actual_evidence(mutation):
    report=deepcopy(fit.completed_fp32_report());plan=fit.fp32_plan()
    if mutation=='incomplete_nvml':report['post_exit_audit']['snapshot']['gpu_telemetry_complete']=False
    if mutation=='receipt':report['post_exit_audit']['fp32_patch_receipt']['extra']=True
    if mutation=='old_worker':report['post_exit_audit']['fp32_patch_result']['worker_sha256']=fit.NUMERICS_WORKER_SHA
    if mutation=='cleanup':report['cleanup_verified']=False
    with pytest.raises(ValueError):fit.fp32_evidence(report,plan,{'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA})


def test_prior_actual_numeric_failure_is_retained_without_claiming_success():
    evidence=fit.prior_numeric_failure_evidence()
    assert evidence['job_id']==fit.PRIOR_NUMERIC_JOB and evidence['successful_optimizer_steps']==0
    assert evidence['cleanup_verified'] is True and evidence['fit_promotion_allowed'] is False
    assert evidence['elapsed_wall_seconds']>80 and fit.prior_diagnostic_evidence()['original_worker_self_cleanup_verified'] is False


def test_parent_local_preflight_reaches_connection_only_after_all_real_gates(tmp_path,monkeypatch):
    monkeypatch.setattr(fit,'QA',tmp_path/'qa');calls=[]
    def stop_before_credentials():calls.append('all-local-gates-passed');raise RuntimeError('fixture')
    monkeypatch.setattr(fit.cuda,'connect',stop_before_credentials)
    assert fit.main(['--execute'])==2 and calls==['all-local-gates-passed']
    report=fit.cuda.read_json(next((tmp_path/'qa').glob('*.json')))
    assert report['execution_attempted'] is False and report['stage']=='connect'
    assert report['prior_numeric_failure']['report_sha256']==fit.PRIOR_NUMERIC_REPORT_SHA
    assert report['fp32_plan_sha256']==fit.FP32_PLAN_SHA and report['model_loaded'] is None
    snap=Path(report['local_source_snapshot']);assert len(list(snap.glob('*patch-plan.json')))==3


def test_missing_current_fp32_proof_fails_before_connection(tmp_path,monkeypatch):
    monkeypatch.setattr(fit,'QA',tmp_path/'qa');monkeypatch.setattr(fit,'FP32_SUCCESS',tmp_path/'missing.json')
    monkeypatch.setattr(fit.cuda,'connect',lambda:pytest.fail('credentials'))
    assert fit.main(['--execute'])==2
    report=fit.cuda.read_json(next((tmp_path/'qa').glob('*.json')))
    assert report['execution_attempted'] is False and report['stage']=='parent_evidence'


def test_bounded_post_reader_and_frozen_sources_remain_unchanged():
    ast.parse('c="{}"\n'+fit.POST_AUDIT,feature_version=(3,10))
    assert "own_artifact('numeric-diagnostics.json',256*1024)" in fit.POST_AUDIT
    assert "own_artifact('failure-details.json',32768)" in fit.POST_AUDIT
    assert fit.cuda.hash_file(fit.PRIOR_CLIENT)==fit.PRIOR_CLIENT_SHA
    assert fit.cuda.hash_file(fit.CUDA_CLIENT)==fit.CUDA_CLIENT_SHA
    assert fit.cuda.hash_file(fit.CURRENT_GUARD)==fit.CURRENT_GUARD_SHA
