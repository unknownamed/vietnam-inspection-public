"""Fixed fit parent contracts only; no SSH, credentials, ML, or GPU."""

import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
from uuid import uuid4

import pytest

SOURCE = Path(__file__).parents[1] / 'tools/run-lab-dfine-fit-v2.py'
LOADER = importlib.util.spec_from_file_location('fixed_dfine_fit_v2_client', SOURCE)
fit = importlib.util.module_from_spec(LOADER);LOADER.loader.exec_module(fit)


def registration():
    return fit.cuda.LinuxRuntimeRegistration(root=fit.RUNTIME, owner_uid=1015, manifest_sha256='a'*64,
        tree_sha256='b'*64, requirements_audit_sha256='c'*64, lock_sha256=fit.cuda.LOCK_SHA,
        installer_source_sha256=fit.cuda.INSTALLER_SHA, input_sha256=fit.cuda.INPUT_SHA,
        python_sha256=fit.PYTHON_SHA, file_count=fit.cuda.EXPECTED_FILE_COUNT, site_bytes=fit.cuda.EXPECTED_SITE_BYTES,
        review_ref='explicit-fit-parent-fixture')


def spec():
    job = str(uuid4());cwd = fit.ROOT+'/'+job
    return fit.cuda.JobSpec(job_id=job, approved_root=fit.ROOT, cwd=cwd, own_uid=1015,
        guardian_path=cwd+'/lab_guard.py', guardian_sha256=fit.GUARD_SHA, gpu_uuid='GPU-fixture-00000003',
        policy=fit.fit_policy(), command=fit.cuda.ReviewedCommand(python_executable=fit.PYTHON,python_sha256=fit.PYTHON_SHA,
            entrypoint=fit.CORRECTION_ROOT+'/code/mnc_harness/adapters/dfine_worker.py',entrypoint_sha256=fit.WORKER_SHA,
            arguments=fit.fit_arguments(cwd), readonly_file_pins=(),runtime_registration=registration(),
            review_ref='explicit-fit-fixture',reviewed_allocator_ref='explicit-fixture-allocator',fit_probe_scope=fit.FIT_SCOPE))


def asset_report(monkeypatch):
    monkeypatch.setattr(fit,'ASSET_VERIFIER_SHA','f'*64)
    plan=fit.fixed_plan();job=str(uuid4());cwd=fit.ROOT+'/'+job
    files={row['relative_path']:{'bytes':row['bytes'],'sha256':row['sha256'],'mode':0o600} for row in plan['files']}
    inventory={'schema_version':1,'purpose':'fixed_dfine_uploaded_assets_inventory_v1','root':fit.ASSET_ROOT,
        'owner_uid':1015,'transfer_plan_sha256':fit.PLAN_SHA,'files':files,'file_count':701,'total_bytes':1931276571}
    result={'state':'dfine_assets_full_sha256_verified','root':fit.ASSET_ROOT,'owner_uid':1015,'guard_job_id':job,
        'source_sha256':fit.ASSET_VERIFIER_SHA,'python_sha256':fit.PYTHON_SHA,'file_count':701,'total_bytes':1931276571,
        'integrity_helper_sha256':fit.cuda.PERMISSIONS_SHA,
        'uploader_source_sha256':fit.UPLOADER_SHA,'upload_owner_sha256':'e'*64,
        'transfer_plan_sha256':fit.PLAN_SHA,'inventory_sha256':fit.cuda.fingerprint(inventory),
        'full_inventory_and_sha256_verified':True,'sha256_bytes_actually_read':1931276571,
        'expected_files_fingerprint':fit.cuda.fingerprint(files),'actual_files_fingerprint':fit.cuda.fingerprint(files),
        'model_loaded':False,'package_code_imported':False,'gpu_used':False,'model_ready':None,'gpu_ready':None}
    published=deepcopy(result);sha=fit.cuda.fingerprint(published);result['verification_receipt_sha256']=sha
    return {'scenario':'verify_dfine_assets','job_id':job,'cleanup_verified':True,'exit_code':0,
        'spec':{'job_id':job,'approved_root':fit.ROOT,'cwd':cwd,'own_uid':1015,'gpu_uuid':None,'policy':{'mode':'cpu'},
            'command':{'entrypoint':cwd+'/verify-dfine-lab-assets.py','entrypoint_sha256':fit.ASSET_VERIFIER_SHA,
                'python_sha256':fit.PYTHON_SHA,'python_executable':fit.PYTHON,
                'arguments':['--execute','--plan',cwd+'/transfer-plan.json','--plan-sha256',fit.PLAN_SHA,
                    '--source-sha256',fit.ASSET_VERIFIER_SHA,'--python-sha256',fit.PYTHON_SHA],
                'readonly_file_pins':[[cwd+'/transfer-plan.json',fit.PLAN_SHA],[cwd+'/finalize-lab-runtime-permissions.py',fit.cuda.PERMISSIONS_SHA]]}},
        'post_exit_audit':{'asset_verification_result':result,'asset_verification_receipt':published,
            'asset_verification_receipt_sha256':sha,'receipt':{'state':'worker_succeeded','worker_cleanup_verified':True,'gpu_uuid':None},
            'unit_inactive':True,'guardian_identity_absent':True,'source_pins_unchanged':True,'cgroup_members':[], 'owned_cwd_processes':[]}},plan


def fit_audit(s):
    from mnc_harness.dfine_training import TRAIN_CONTRACT,digest
    settings=fit.cuda.read_json(fit.PROJECT/'runtime/dfine-development/lab-stage-v2/settings.json')
    binding={'settings_sha256':digest(settings),'contract_sha256':digest(TRAIN_CONTRACT),'source_commit':'source-fixture'}
    result={'fit_passed':True,'training_completed':False,'optimizer_step':True,'checkpoint_roundtrip':True,
        'probe_weights_must_not_initialize_full_training':True,'fit_probe_scope':fit.FIT_SCOPE,'binding':binding,
        'settings':settings,'contract':TRAIN_CONTRACT,'probe_losses':{'negative':{'vfl':1.2},'positive':{'vfl':2.3}},
        'runtime_environment_fingerprint':'d'*64,'checkpoint_sha256':'e'*64}
    result.update(peak_allocated_bytes=64*1024**2,peak_reserved_bytes=128*1024**2)
    pin={'binding':binding,'purpose':'fit_probe_discarded','updates':1,'committed_exposures':2,'gradients_pending':False,
        'cursor':{'epoch':0,'index':0},'settings_sha256':binding['settings_sha256'],'sha256':'e'*64}
    return {'fit_receipt':{'value':result},'checkpoint_receipt':{'value':pin},
        'checkpoint_readback':{'path':s.cwd+'/fit-probe/probe-roundtrip.pth','sha256':'e'*64,'bytes':1024,'deserialized':False,'io_priority_idle_verified':True},
        'bounded_owned_checkpoint_readback':{'own_unit_inactive_required':True,'execution_inside_cpu_guarded_unit':False,
            'source_pins_unchanged':True,'observed_host_pressure_max_gap_seconds':.02},
        'runtime_receipt':{'state':'completed_runtime_reverified','tree_reverified_after_entrypoint':True,'registration':asdict(s.command.runtime_registration)},
        'allocator_receipt':{'gpu_uuid':s.gpu_uuid,'fit_probe_scope':fit.FIT_SCOPE,'allocator_budget_bytes':12000*1024**2,
            'hard_gpu_isolation':False,'fraction':.24,'runtime_registration':asdict(s.command.runtime_registration)}},binding


def test_default_inert_without_reading_metadata_connecting_or_creating_report(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(fit,'QA',tmp_path/'must-not-exist')
    def forbidden(*args,**kwargs):pytest.fail('unauthorized side effect')
    monkeypatch.setattr(fit.cuda,'connect',forbidden);monkeypatch.setattr(fit.cuda,'read_json',forbidden)
    assert fit.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'
    assert list(tmp_path.iterdir())==[]


def test_fixed_probe_cannot_expand_to_train_resume_other_assets_or_gpu_budget():
    value=spec();assert fit.reconstruct_spec(json.loads(json.dumps(asdict(value))))==value
    assert value.policy.gpu_budget_mib==12000 and value.policy.gpu_context_reserve_mib==1024
    for replacement in ('train','predict','--resume'):
        changed=json.loads(json.dumps(asdict(value)));changed['command']['arguments'][0]=replacement
        with pytest.raises(ValueError):fit.reconstruct_spec(changed)


def test_asset_gate_requires_actual701file_hash_inventory_and_exact_published_receipt(monkeypatch):
    value,plan=asset_report(monkeypatch)
    assert fit.asset_evidence(value,plan)['receipt_sha256']==value['post_exit_audit']['asset_verification_receipt_sha256']
    for field,changed in [('file_count',700),('total_bytes',1931276571.0),('full_inventory_and_sha256_verified',1),
        ('actual_files_fingerprint',plan['files_fingerprint']),('model_loaded',True),('inventory_sha256','0'*64)]:
        bad=deepcopy(value);bad['post_exit_audit']['asset_verification_result'][field]=changed
        with pytest.raises(ValueError):fit.asset_evidence(bad,plan)
    bad=deepcopy(value);bad['post_exit_audit']['asset_verification_receipt']['unexpected_extra']=True
    with pytest.raises(ValueError,match='published_asset_receipt_changed'):fit.asset_evidence(bad,plan)


@pytest.mark.parametrize('field,value',[('fit_passed',False),('training_completed',True),('optimizer_step',1),
    ('probe_weights_must_not_initialize_full_training',False),('checkpoint_sha256','0'*64),
    ('probe_losses',{'negative':{'vfl':float('nan')},'positive':{'vfl':1}})])
def test_fit_receipt_cannot_invent_optimizer_checkpoint_or_finite_losses(field,value):
    s=spec();audit,binding=fit_audit(s);assert fit.fit_result_verified(audit,s,binding)
    audit['fit_receipt']['value'][field]=value
    assert not fit.fit_result_verified(audit,s,binding)


def test_probe_checkpoint_is_not_full_training_and_all_three_sha_pins_must_agree():
    s=spec();audit,binding=fit_audit(s)
    for scope,field,value in [('checkpoint_receipt','purpose','training'),('checkpoint_receipt','committed_exposures',3),
        ('checkpoint_readback','deserialized',True),('runtime_receipt','tree_reverified_after_entrypoint',False)]:
        damaged=deepcopy(audit)
        target=damaged[scope].get('value',damaged[scope]);target[field]=value
        assert not fit.fit_result_verified(damaged,s,binding)


def test_unchanged_failed_compute_attempt_blocks_blind_replay(tmp_path,monkeypatch):
    monkeypatch.setattr(fit,'QA',tmp_path);job=str(uuid4())
    (tmp_path/(job+'.json')).write_text(json.dumps({'job_id':job,'attempt_signature':'a'*64,'execution_attempted':True,'state':'not_verified'}))
    with pytest.raises(ValueError,match='unchanged_failure_retry_forbidden'):fit.reject_duplicate_attempt('a'*64)
    fit.reject_duplicate_attempt('b'*64)


def test_remote_owned_postreadback_python310_syntax_and_never_imports_models():
    tree=ast.parse('c="{}"\n'+fit.POST_AUDIT,feature_version=(3,10))
    imports={alias.name for node in ast.walk(tree) if isinstance(node,ast.Import) for alias in node.names}
    assert not imports & {'torch','torchvision','numpy','mnc_harness.dfine_training'}
    assert 'st.st_size<=1024**3' in fit.POST_AUDIT and 'hash_deadline=time.monotonic()+40' in fit.POST_AUDIT
    assert 'host_pressure()' in fit.POST_AUDIT and 'POSIX_FADV_DONTNEED' in fit.POST_AUDIT


def test_bulk_weights_never_enter_unbounded_post_metadata_reader():
    s=spec();plan=fit.fixed_plan();weight=next(row for row in plan['files'] if row['relative_path'].startswith('weights/'))
    value=asdict(s);value['command']['readonly_file_pins']=[[weight['remote_path'],weight['sha256']]]
    constants=fit.post_constants(fit.reconstruct_spec(value),plan)
    assert [weight['remote_path'],weight['sha256']] not in constants['pins']
    assert constants['bulk_asset_pins_verified_by_guardian_final_command_check']==[[weight['remote_path'],weight['sha256']]]


def test_actual_full_runtime_cuda_report_is_bound_to_its_successful_owned_job():
    report=fit.cuda.read_json(fit.PROJECT/'qa-output/lab-cuda-smoke/00000000-0000-4000-8000-e8cd08eeabf8.json')
    actual=fit.cuda_success_evidence(report)
    assert actual.root==fit.RUNTIME and actual.torch_version=='2.9.1+cu128'
    damaged=deepcopy(report);damaged['post_exit_audit']['runtime_receipt']['tree_reverified_after_entrypoint']=False
    with pytest.raises(ValueError):fit.cuda_success_evidence(damaged)


def test_preconnect_missing_full_asset_proof_never_reads_credentials_or_connects(tmp_path,monkeypatch):
    monkeypatch.setattr(fit,'QA',tmp_path/'qa');monkeypatch.setattr(fit,'ASSET_SUCCESS',tmp_path/'missing-assets.json')
    monkeypatch.setattr(fit.cuda,'connect',lambda: pytest.fail('SSH or credential access'))
    assert fit.main(['--execute'])==2
    rows=list((tmp_path/'qa').glob('*.json'));assert len(rows)==1
    report=fit.cuda.read_json(rows[0]);assert report['execution_attempted'] is False and report['model_loaded'] is None
    assert 'spec' not in report and report['cleanup_verified'] is None


def patch_report():
    from test_lab_cuda_client import snapshot
    plan=fit.correction_plan();job=str(uuid4());cwd=fit.ROOT+'/'+job
    owner={'schema_version':1,'purpose':plan['purpose'],'owner_uid':1015,'root':fit.CORRECTION_ROOT,
        'plan_sha256':fit.CORRECTION_PLAN_SHA,'source_sha256':fit.CORRECTION_HELPER_SHA,
        'original_asset_receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA}
    result=dict(owner,state='dfine_worker_correction_sha256_verified',guard_job_id=job,
        files={row['relative_path']:{'sha256':row['sha256'],'bytes':row['bytes']} for row in plan['files']},
        file_count=5,total_bytes=60265,worker_sha256=fit.WORKER_SHA,python_sha256=fit.PYTHON_SHA,
        model_imported=False,gpu_used=False,original_images_copied=0,original_labels_or_splits_modified=False)
    published=deepcopy(result);sha=fit.cuda.fingerprint(result);result['published_receipt_sha256']=sha
    spec=fit.cuda.JobSpec(job_id=job,approved_root=fit.ROOT,cwd=cwd,own_uid=1015,
        guardian_path=cwd+'/lab_guard.py',guardian_sha256=fit.GUARD_SHA,gpu_uuid=None,
        policy=fit.cuda.GuardPolicy(mode='cpu',shared_authorized_ref='fixture:cpu-only'),
        command=fit.cuda.ReviewedCommand(python_executable=fit.PYTHON,python_sha256=fit.PYTHON_SHA,
            entrypoint=cwd+'/stage-dfine-worker-patch.py',entrypoint_sha256=fit.CORRECTION_HELPER_SHA,
            arguments=('--execute','--plan',cwd+'/patch-plan.json','--plan-sha256',fit.CORRECTION_PLAN_SHA,'--source-sha256',fit.CORRECTION_HELPER_SHA),
            readonly_file_pins=((cwd+'/patch-plan.json',fit.CORRECTION_PLAN_SHA),(cwd+'/finalize-lab-runtime-permissions.py',fit.cuda.PERMISSIONS_SHA)),
            review_ref='explicit-correction-fixture'))
    report={'job_id':job,'cleanup_verified':True,'exit_code':0,'spec':asdict(spec),'post_exit_audit':{
        'worker_correction_result':result,'worker_correction_receipt':published,'worker_correction_receipt_sha256':sha,
        'receipt':{'job_id':job,'gpu_uuid':None,'worker_cleanup_verified':True,'state':'worker_succeeded','owned_identity_keys':[[222,1015,4567]]},
        'unit_inactive':True,'guardian_identity_absent':True,'source_pins_unchanged':True,'cgroup_members':[],
        'owned_cwd_processes':[],'proc_scan_complete':True,'snapshot':snapshot(100),'observed_monotonic':100.1}}
    return json.loads(json.dumps(report)),plan


def test_corrected_profile_uses_original_train_and_new_five_verified_files_only():
    args=fit.fit_arguments('/owned/cwd')
    assert args[args.index('--assets')+1]==fit.CORRECTION_ROOT+'/assets.v3.json'
    assert args[args.index('--train-manifest')+1]==fit.ASSET_ROOT+'/train/train-manifest.json'
    assert args[args.index('--settings')+1]==fit.ASSET_ROOT+'/settings.json'
    report,plan=patch_report();value=fit.correction_evidence(report,plan,{'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA})
    assert len(value['files'])==5 and value['owner_sha256']!=value['receipt_sha256']
    assert fit.cuda.hash_file(fit.PROJECT/'tools/run-lab-dfine-fit.py')=='5429d6010ce83f66cf6213425dee73efaa09e69c758e1a5b0d823e26e3749f3e'


@pytest.mark.parametrize('field,value',[('file_count',4),('total_bytes',60265.0),('model_imported',True),
    ('worker_sha256',fit.HISTORICAL_WORKER_SHA),('original_labels_or_splits_modified',True),('original_images_copied',False)])
def test_patch_gate_rejects_incomplete_or_relabelled_originals(field,value):
    report,plan=patch_report();report['post_exit_audit']['worker_correction_result'][field]=value
    with pytest.raises(ValueError):fit.correction_evidence(report,plan,{'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA})


def test_patch_gate_requires_real_external_nvml_and_exact_published_body():
    report,plan=patch_report();report['post_exit_audit']['snapshot']['gpu_telemetry_complete']=False
    with pytest.raises(ValueError):fit.correction_evidence(report,plan,{'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA})
    report,plan=patch_report();report['post_exit_audit']['worker_correction_receipt']['unexpected_extra']=True
    with pytest.raises(ValueError):fit.correction_evidence(report,plan,{'receipt_sha256':fit.ORIGINAL_ASSET_RECEIPT_SHA})


def test_prior_actual_pixel_contract_failure_is_sha_linked_not_overwritten():
    value=fit.original_failure_evidence()
    assert value['job_id']=='00000000-0000-4000-8000-a99eb5854997'
    assert value['error_code']=='dfine_decoded_pixels_changed' and value['cleanup_verified'] is True
    original=fit.PROJECT/'qa-output/dfine-lab-fit'/(value['job_id']+'.json')
    assert fit.cuda.hash_file(original)==value['report_sha256']
    assert value['worker_sha256']==fit.HISTORICAL_WORKER_SHA


def test_missing_new_five_file_cpu_proof_stops_before_credentials(tmp_path,monkeypatch):
    monkeypatch.setattr(fit,'QA',tmp_path/'qa');monkeypatch.setattr(fit,'CORRECTION_SUCCESS',tmp_path/'missing-patch-success.json')
    monkeypatch.setattr(fit.cuda,'connect',lambda: pytest.fail('SSH or credential access'))
    assert fit.main(['--execute'])==2
    report=fit.cuda.read_json(next((tmp_path/'qa').glob('*.json')))
    assert report['stage']=='parent_evidence' and report['execution_attempted'] is False


def test_actual_corrected_cpu_proof_and_parent_uuid_hash_are_accepted_without_connecting():
    assets=fit.asset_evidence(fit.completed_parent_report(fit.ASSET_SUCCESS,fit.PROJECT/'qa-output/lab-guard'),fit.fixed_plan())
    report=fit.completed_correction_report()
    result=fit.correction_evidence(report,fit.correction_plan(),assets)
    assert report['job_id']=='00000000-0000-4000-8000-2a5b54280b89'
    assert result['receipt_sha256']=='26dd5d9e104adac8586e2bdc0e6cc45463156497cbfc1ab0da4fde0e3ca7da8d'
    assert report['spec']['command']['entrypoint_sha256']==fit.CORRECTION_HELPER_SHA


def test_success_pointer_cannot_replace_original_cpu_report_sha(tmp_path,monkeypatch):
    actual=fit.cuda.read_json(fit.CORRECTION_SUCCESS)
    actual['original_report_sha256']='0'*64
    pointer=tmp_path/'success.json';pointer.write_text(json.dumps(actual))
    monkeypatch.setattr(fit,'CORRECTION_SUCCESS',pointer)
    with pytest.raises(ValueError,match='original_report_sha_changed'):fit.completed_correction_report()
