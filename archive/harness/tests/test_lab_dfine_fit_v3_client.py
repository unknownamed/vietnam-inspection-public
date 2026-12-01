"""V3 trusted parent gates using public local reports and fake artifacts only."""

import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path

import pytest


SOURCE=Path(__file__).parents[1]/'tools/run-lab-dfine-fit-v3.py'
loader=importlib.util.spec_from_file_location('fixed_v3_fit_parent_test',SOURCE)
fit=importlib.util.module_from_spec(loader);loader.loader.exec_module(fit)


def spec():
    from test_lab_dfine_fit_v2_client import spec as oldspec
    value=asdict(oldspec());value['command'].update(entrypoint=fit.NUMERICS_ROOT+'/code/mnc_harness/adapters/dfine_worker.py',
        entrypoint_sha256=fit.WORKER_SHA,arguments=fit.fit_arguments(value['cwd']))
    return fit.reconstruct_spec(value)


def numeric_audit():
    from test_lab_dfine_fit_v2_client import fit_audit
    audit,binding=fit_audit(spec());result=audit['fit_receipt']['value']
    checks=[]
    for phase,scale in zip(('negative_after_scaled_backward','positive_after_scaled_backward','after_unscale_before_clip'),(65536,65536,1)):
        checks.append({'phase':phase,'scale':float(scale),'parameter_count_with_gradient':100,'gradient_elements':10000,
            'nan_elements':0,'positive_inf_elements':0,'negative_inf_elements':0,'all_elements_finite':True,
            'finite_absolute_max':2.,'l2_norm_fp64':20.,'fp64_norm_reductions_finite':True,
            'nonfinite_parameter_examples':[],'nonfinite_parameter_examples_limit':16,
            'gradient_values_saved':False,'gradients_modified_by_diagnostic':False})
    body={'schema_version':1,'binding':binding,'precision_policy':'model_amp_fp16_loss_explicit_fp32_v1',
        'initial_grad_scaler_scale':65536.,'automatic_overflow_retries':0,'nonfinite_loss_replacement_used':False,
        'losses_by_label':result['probe_losses'],'loss_totals_by_label':{label:{'finite':True,'value':sum(row.values())}
            for label,row in result['probe_losses'].items()},'gradient_checks':checks,'successful_optimizer_steps':1,
        'fit_probe_exposures':2,'raw_tensors_saved':False,'phase':'probe_completed'}
    sha=fit.cuda.fingerprint(body);audit['numeric_diagnostics']={'value':body,'sha256':sha,'bytes':len(json.dumps(body))}
    audit['failure_details']=None;result.update(precision_policy=body['precision_policy'],numeric_diagnostics_sha256=sha)
    return audit,binding


def rehash(audit):
    record=audit['numeric_diagnostics'];record['sha256']=fit.cuda.fingerprint(record['value'])
    audit['fit_receipt']['value']['numeric_diagnostics_sha256']=record['sha256']


def test_default_is_inert_and_missing_real_numeric_cpu_proof_blocks_before_credentials(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(fit,'QA',tmp_path/'qa');monkeypatch.setattr(fit,'NUMERICS_SUCCESS',tmp_path/'missing.json')
    monkeypatch.setattr(fit.cuda,'connect',lambda:pytest.fail('SSH/credentials'))
    assert fit.main([])==0 and not (tmp_path/'qa').exists()
    assert fit.main(['--execute'])==2
    report=fit.cuda.read_json(next((tmp_path/'qa').glob('*.json')))
    assert report['execution_attempted'] is False and report['stage']=='parent_evidence'


def test_profile_keeps_original_train_settings_and_new_numeric_worker_only():
    value=spec();assert value.command.entrypoint.startswith(fit.NUMERICS_ROOT)
    assert value.command.arguments[2]==fit.NUMERICS_ROOT+'/assets.v4.json'
    assert value.command.arguments[4]==fit.ASSET_ROOT+'/train/train-manifest.json'
    assert value.command.arguments[6]==fit.ASSET_ROOT+'/settings.json' and '--resume' not in value.command.arguments
    assert value.policy==fit.fit_policy() and value.policy.max_runtime_seconds==300
    assert fit.numerics_plan()['worker_sha256']==fit.WORKER_SHA


def test_success_requires_both_original_roundtrip_and_new_numeric_protocol():
    audit,binding=numeric_audit()
    assert fit.fit_result_verified(audit,spec(),binding) is False  # Different owned UUID is rejected.
    assert fit.numeric_result_verified(audit,binding) is True
    audit['checkpoint_readback']['sha256']='0'*64
    assert fit.numeric_result_verified(audit,binding) is True  # Numeric proof does not replace checkpoint proof.


@pytest.mark.parametrize('field,value',[
    ('automatic_overflow_retries',1),('automatic_overflow_retries',False),('successful_optimizer_steps',2),
    ('fit_probe_exposures',3),('nonfinite_loss_replacement_used',True),('raw_tensors_saved',True),
    ('phase','probe_positive_gradient_checked'),('initial_grad_scaler_scale',32768),('precision_policy','fp32_unregistered')])
def test_numeric_gate_rejects_retries_sanitization_incomplete_steps_and_undeclared_precision(field,value):
    audit,binding=numeric_audit();audit['numeric_diagnostics']['value'][field]=value;rehash(audit)
    assert not fit.numeric_result_verified(audit,binding)


@pytest.mark.parametrize('field,value',[
    ('nan_elements',1),('positive_inf_elements',1),('negative_inf_elements',1),('nan_elements',False),
    ('all_elements_finite',False),('fp64_norm_reductions_finite',False),('l2_norm_fp64',None),
    ('phase','positive_after_scaled_backward'),('gradients_modified_by_diagnostic',True),('scale',1)])
def test_each_label_gradient_proof_must_be_finite_and_ordered(field,value):
    audit,binding=numeric_audit();audit['numeric_diagnostics']['value']['gradient_checks'][0][field]=value;rehash(audit)
    assert not fit.numeric_result_verified(audit,binding)


def test_missing_numeric_sha_loss_mismatch_or_existing_failure_cannot_be_success():
    audit,binding=numeric_audit();audit['numeric_diagnostics']['sha256']='0'*64
    assert not fit.numeric_result_verified(audit,binding)
    audit,binding=numeric_audit();audit['numeric_diagnostics']['value']['loss_totals_by_label']['negative']['value']=9;rehash(audit)
    assert not fit.numeric_result_verified(audit,binding)
    audit,binding=numeric_audit();audit['failure_details']={'value':{'error_code':'dfine_probe_nonfinite_scaled_gradient'}}
    assert not fit.numeric_result_verified(audit,binding)


def numerics_report():
    from test_lab_dfine_fit_v2_client import patch_report
    report,_=patch_report();plan=fit.numerics_plan();job=report['job_id'];cwd=fit.ROOT+'/'+job
    command=report['spec']['command'];command.update(entrypoint=cwd+'/stage-dfine-numerics-patch.py',entrypoint_sha256=fit.NUMERICS_HELPER_SHA,
        arguments=['--execute','--plan',cwd+'/patch-plan.json','--plan-sha256',fit.NUMERICS_PLAN_SHA,'--source-sha256',fit.NUMERICS_HELPER_SHA],
        readonly_file_pins=[[cwd+'/patch-plan.json',fit.NUMERICS_PLAN_SHA],[cwd+'/finalize-lab-runtime-permissions.py',fit.cuda.PERMISSIONS_SHA]])
    body={'schema_version':1,'purpose':plan['purpose'],'owner_uid':1015,'root':fit.NUMERICS_ROOT,
        'plan_sha256':fit.NUMERICS_PLAN_SHA,'source_sha256':fit.NUMERICS_HELPER_SHA,'original_asset_receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA,
        'state':'dfine_numerics_patch_sha256_verified','guard_job_id':job,
        'files':{row['relative_path']:{'sha256':row['sha256'],'bytes':row['bytes']} for row in plan['files']},
        'file_count':5,'total_bytes':73401,'worker_sha256':fit.WORKER_SHA,'python_sha256':fit.PYTHON_SHA,
        'model_imported':False,'gpu_used':False,'original_images_copied':0,'original_labels_or_splits_modified':False}
    sha=fit.cuda.fingerprint(body);audit=report['post_exit_audit']
    audit.update(numerics_patch_result={**body,'published_receipt_sha256':sha},numerics_patch_receipt=body,numerics_patch_receipt_sha256=sha)
    return report,plan


def test_five_numeric_payloads_require_actual_published_body_and_complete_nvml(monkeypatch):
    report,plan=numerics_report();original={'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA}
    monkeypatch.setattr(fit,'NUMERICS_RECEIPT_SHA',report['post_exit_audit']['numerics_patch_receipt_sha256'])
    assert len(fit.numerics_evidence(report,plan,original)['files'])==5
    report['post_exit_audit']['snapshot']['gpu_telemetry_complete']=False
    with pytest.raises(ValueError):fit.numerics_evidence(report,plan,original)
    report,plan=numerics_report();report['post_exit_audit']['numerics_patch_receipt']['extra']=True
    with pytest.raises(ValueError):fit.numerics_evidence(report,plan,original)


@pytest.mark.parametrize('field,value',[('worker_sha256',fit.PIXEL_WORKER_SHA),('file_count',4),('total_bytes',73401.),
    ('original_images_copied',1),('original_labels_or_splits_modified',True),('gpu_used',True)])
def test_numeric_gate_rejects_old_profile_incomplete_payload_or_input_mutation(monkeypatch,field,value):
    report,plan=numerics_report();report['post_exit_audit']['numerics_patch_result'][field]=value
    monkeypatch.setattr(fit,'NUMERICS_RECEIPT_SHA',report['post_exit_audit']['numerics_patch_receipt_sha256'])
    with pytest.raises(ValueError):fit.numerics_evidence(report,plan,{'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA})


def test_actual_external_quiescence_keeps_original_failure_and_all_cost_history():
    value=fit.prior_diagnostic_evidence()
    assert value['original_worker_self_cleanup_verified'] is False and value['external_quiescence_verified'] is True
    assert value['fit_promotion_allowed'] is False and len(value['prior_attempts'])==3
    assert all(row['elapsed_wall_seconds']>80 for row in value['prior_attempts'])
    original=fit.cuda.read_json(fit.PROJECT/'qa-output/dfine-lab-fit-diagnostic'/(fit.DIAGNOSTIC_JOB+'.json'))
    assert original['cleanup_verified'] is False


@pytest.mark.parametrize('mutation',['original_flag','missing_audit','incomplete_nvml','resident_identity'])
def test_quiescence_requires_independent_retired_identity_and_two_real_snapshots(tmp_path,monkeypatch,mutation):
    proof=fit.cuda.read_json(fit.QUIESCENCE_PROOF)
    if mutation=='original_flag':proof['original_worker_self_cleanup_verified']=True
    if mutation=='missing_audit':proof['audits'].pop()
    if mutation=='incomplete_nvml':proof['audits'][0]['snapshot']['gpu_telemetry_complete']=False
    if mutation=='resident_identity':proof['audits'][0]['recorded_identities_retired']=False
    path=tmp_path/'proof.json';path.write_text(json.dumps(proof));monkeypatch.setattr(fit,'QUIESCENCE_PROOF',path)
    monkeypatch.setattr(fit,'QUIESCENCE_PROOF_SHA',fit.cuda.hash_file(path))
    with pytest.raises(ValueError,match='external_quiescence_unverified'):fit.prior_diagnostic_evidence()


def test_post_reader_always_collects_bounded_numeric_and_failure_artifacts_without_ml():
    tree=ast.parse('c="{}"\n'+fit.POST_AUDIT,feature_version=(3,10))
    imports={alias.name for node in ast.walk(tree) if isinstance(node,ast.Import) for alias in node.names}
    assert not imports&{'torch','torchvision','numpy'}
    assert "own_artifact('numeric-diagnostics.json',256*1024)" in fit.POST_AUDIT
    assert "own_artifact('failure-details.json',32768)" in fit.POST_AUDIT
    assert fit.cuda.hash_file(fit.PROJECT/'tools/run-lab-dfine-fit-v2.py')=='20a460a9d587ddbca97c8752bff47e4f14fb1a1f689783d32c8346327ee71d82'


def test_actual_numeric_cpu_success_is_uuid_report_sha_and_exact_root_publication_bound():
    assets=fit.asset_evidence(fit.completed_parent_report(fit.ASSET_SUCCESS,fit.PROJECT/'qa-output/lab-guard'),fit.fixed_plan())
    report=fit.completed_numerics_report();evidence=fit.numerics_evidence(report,fit.numerics_plan(),assets)
    assert report['job_id']=='00000000-0000-4000-8000-d119567854c6'
    assert evidence['receipt_sha256']==fit.NUMERICS_RECEIPT_SHA=='38ed594da57b22c0a10e368b58a23295e794e8a3477913fffe813f6cafffc80a'
    assert report['numerics_patch_verified'] is True and report['cleanup_verified'] is True
