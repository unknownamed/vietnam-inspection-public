"""Full FP32 parent fixtures and retained public local evidence; no ML/SSH."""
import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
import hashlib
from pathlib import Path

import pytest

SOURCE=Path(__file__).parents[1]/'tools/run-lab-dfine-fit-v5.py'
loader=importlib.util.spec_from_file_location('fixed_transaction_fit_parent_test',SOURCE)
fit=importlib.util.module_from_spec(loader);loader.loader.exec_module(fit)


def spec():
    from test_lab_dfine_fit_v2_client import spec as oldspec
    value=asdict(oldspec());value.update(guardian_path=value['cwd']+'/lab_fp32_fit_guard_v2.py',guardian_sha256=fit.CURRENT_GUARD_SHA)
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


def test_prior_actual_numeric_failure_is_retained_without_claiming_success():
    evidence=fit.prior_numeric_failure_evidence()
    assert evidence['job_id']==fit.PRIOR_NUMERIC_JOB and evidence['successful_optimizer_steps']==0
    assert evidence['cleanup_verified'] is True and evidence['fit_promotion_allowed'] is False
    assert evidence['elapsed_wall_seconds']>80 and fit.prior_diagnostic_evidence()['original_worker_self_cleanup_verified'] is False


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



def test_new_transaction_plan_binding_and_old_fit_cannot_be_relabelled():
    p=fit.fp32_plan();assert p['worker_sha256']==fit.WORKER_SHA and p['historical_worker_sha256']==fit.PREVIOUS_FP32_WORKER_SHA
    assert p['root'].endswith('/dfine-transaction-v6') and sum(r['bytes'] for r in p['files'])==99728
    assert fit.FP32_RECEIPT_SHA=='37069d8b36a2c6207ac8174602c770a9a983dc5aff846f1a61e809ab262a1338'
    old=fit.cuda.read_json(fit.PROJECT/'qa-output/dfine-lab-fit-v4/success.json')
    with pytest.raises((ValueError,KeyError)):fit.fp32_evidence(old,p,{'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA})


def test_source_preflight_rejects_missing_stage_without_any_ssh(tmp_path,monkeypatch):
    monkeypatch.setattr(fit,'QA',tmp_path/'qa');monkeypatch.setattr(fit,'FP32_SUCCESS',tmp_path/'missing-stage.json')
    monkeypatch.setattr(fit.cuda,'connect',lambda:pytest.fail('no credentials'))
    assert fit.main(['--execute'])==2
    report=fit.cuda.read_json(next((tmp_path/'qa').glob('*.json')))
    assert report['execution_attempted'] is False and report['stage']=='parent_evidence'
    assert report['cleanup_verified'] is None and report['model_loaded'] is None


def test_actual_transaction_publication_proof_is_registered_and_clean():
    report=fit.completed_fp32_report()
    proof=fit.fp32_evidence(report,fit.fp32_plan(),{'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA})
    assert report['job_id']=='00000000-0000-4000-8000-144b27842095'
    assert proof['receipt_sha256']==fit.FP32_RECEIPT_SHA and report['cleanup_verified'] is True
    assert proof['receipt']['worker_sha256']==fit.WORKER_SHA
    assert report['original_report_sha256']=='8f592ed4c2070ebe6252f87d50e161ec5ed8d7787f45e5b5873463233511c344'


from test_dfine_transaction_patch_stage import parent_completion as transaction_completion,client,legacy_cpu,plan


def test_real_current_stage_validator_uses_registered_production_source(transaction_completion,monkeypatch):
    t=transaction_completion;monkeypatch.setattr(fit,'FP32_RECEIPT_SHA',t.audit['transaction_patch_receipt_sha256'])
    proof=fit.fp32_evidence(t.report,fit.fp32_plan(),{'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA})
    assert proof['receipt_sha256']==t.audit['transaction_patch_receipt_sha256']
    assert proof['receipt']['worker_sha256']==fit.WORKER_SHA


def test_actual_fit_main_uploads_guard_and_spec_then_stops_before_dispatch(transaction_completion,tmp_path,monkeypatch):
    import io
    from types import SimpleNamespace
    t=transaction_completion;monkeypatch.setattr(fit,'FP32_RECEIPT_SHA',t.audit['transaction_patch_receipt_sha256'])
    stage_pointer=tmp_path/'explicit-future-stage-fixture.json';stage_pointer.write_bytes(json.dumps(t.report,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode())
    monkeypatch.setattr(fit,'FP32_SUCCESS',stage_pointer);monkeypatch.setattr(fit,'completed_fp32_report',lambda:t.report)
    monkeypatch.setattr(fit,'QA',tmp_path/'qa');uploaded={};closed=[];requests=[]
    preflight=fit.cuda.read_json(fit.PROJECT/'qa-output/dfine-checkpoint-inspection/00000000-0000-4000-8000-6d081fcb6e20.json')['preflight']
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def write(self,data):return super().write(data.encode('utf-8') if isinstance(data,str) else data)
        def __exit__(self,*args):uploaded[self.name]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,path,mode):assert path.startswith(fit.ROOT+'/') and mode==0o700
        def file(self,path,mode):assert mode=='wx';return Sink(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):closed.append('sftp')
    class Session:
        def open_sftp(self):return Sftp()
        def get_transport(self):
            def stopped(**kwargs):raise RuntimeError('explicit fixture stops before guardian dispatch')
            return SimpleNamespace(is_active=lambda:True,open_session=stopped)
        def close(self):closed.append('ssh_fixture')
    def remote(ssh,source,*args,**kwargs):
        requests.append(source)
        if source==fit.cuda.SETUP:return {'own_uid':1015,'root':fit.ROOT,'python_sha256':fit.PYTHON_SHA,'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==fit.cuda.PREFLIGHT:return preflight
        if source==fit.cuda.NO_LAUNCH_AUDIT:return {'unit_inactive':True,'explicit_inert_no_launch_fixture':True}
        pytest.fail('no remote guardian or model operation allowed')
    monkeypatch.setattr(fit.cuda,'connect',lambda:Session());monkeypatch.setattr(fit.cuda,'remote_json',remote)
    monkeypatch.setattr(fit.cuda,'select_gpu',lambda *a,**k:preflight['current']['gpus'][0]['uuid'])
    monkeypatch.setattr(fit.cuda,'evaluate_no_launch',lambda *a,**k:{'cleanup_verified':True})
    assert fit.main(['--execute'])==2
    assert requests==[fit.cuda.SETUP,fit.cuda.PREFLIGHT,fit.cuda.NO_LAUNCH_AUDIT] and closed==['sftp','ssh_fixture']
    report=fit.cuda.read_json(next((tmp_path/'qa').glob('*.json')));spec=report['spec']
    assert report['stage']=='bind_spec' and report['execution_attempted'] is False and report['error_type']=='RuntimeError'
    assert len(uploaded)==2 and uploaded[spec['guardian_path']]==fit.CURRENT_GUARD.read_bytes()
    assert hashlib.sha256(uploaded[spec['guardian_path']]).hexdigest()==spec['guardian_sha256']==fit.CURRENT_GUARD_SHA
    assert json.loads(uploaded[spec['cwd']+'/spec.json'])==spec
    readonly=dict(spec['command']['readonly_file_pins'])
    assert readonly[spec['command']['entrypoint']]==spec['command']['entrypoint_sha256']==fit.WORKER_SHA
    assert spec['command']['arguments']==list(fit.fit_arguments(spec['cwd']))
    plans=[(fit.ASSET_ROOT,fit.fixed_plan()),(fit.CORRECTION_ROOT,fit.correction_plan()),(fit.NUMERICS_ROOT,fit.numerics_plan()),(fit.FP32_ROOT,fit.fp32_plan())]
    expected={root+'/'+row['relative_path']:row['sha256'] for root,value in plans for row in value['files']}
    evidence=fit.cuda.installer_evidence(fit.cuda.load_preparation_success(),fit.cuda.read_json(fit.PROJECT/'requirements/model-runtime-lab.lock.json'))
    finalizer=fit.cuda.finalizer_evidence(fit.cuda.read_json(fit.PROJECT/'qa-output/lab-guard/runtime-permissions-finalization.json'))
    expected.update(dict(evidence['preparation_pins']));registration=finalizer['registration']
    expected.update({fit.RUNTIME+'/tree-manifest.json':registration['manifest_sha256'],fit.RUNTIME+'/requirements-audit.json':registration['requirements_audit_sha256'],
        fit.RUNTIME+'/permissions-finalization-receipt.json':finalizer['receipt_sha256'],fit.ASSET_ROOT+'/.transfer/verification-receipt.json':fit.ORIGINAL_ASSET_RECEIPT_SHA})
    original={'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA}
    correction=fit.correction_evidence(fit.completed_correction_report(),fit.correction_plan(),original)
    numerics=fit.numerics_evidence(fit.completed_numerics_report(),fit.numerics_plan(),original)
    current=fit.fp32_evidence(t.report,fit.fp32_plan(),original)
    for root,prefix,proof in [(fit.CORRECTION_ROOT,'correction',correction),(fit.NUMERICS_ROOT,'numerics',numerics),(fit.FP32_ROOT,'transaction',current)]:
        expected[root+'/.'+prefix+'-receipt.json']=proof['receipt_sha256'];expected[root+'/.'+prefix+'-owner.json']=proof['owner_sha256']
    assert all(expected.get(path)==pin for path,pin in readonly.items())
    assert not (tmp_path/'qa/success.json').exists()
