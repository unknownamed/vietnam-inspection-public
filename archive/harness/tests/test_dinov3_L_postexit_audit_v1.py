"""Pure late-audit proof tests; no LAB/CPU worker/model/package/GPU execution."""
from copy import deepcopy
from pathlib import Path
import ast,base64,hashlib,importlib.util,json,sys
import pytest

ROOT=Path(__file__).resolve().parents[1]
def parent():
    path=ROOT/'tools/run-lab-dinov3-L-postexit-audit-v1.py';s=importlib.util.spec_from_file_location('_pure_L_late_audit',path)
    p=importlib.util.module_from_spec(s);sys.modules[s.name]=p;s.loader.exec_module(p);return p
@pytest.fixture(scope='module')
def prepared():
    p=parent();return p,p.prepare()
def fake_cpu(p,c):
    return {'state':p.PURPOSE,'original_GPU_report_sha256':p.GPU_SHA,'runtime':{
        'registration':c['gpu']['spec']['command']['runtime_registration'],'file_count':21218,'site_bytes':7294966618,
        'tree_verification':'full_exact_inventory_and_sha256','package_code_imported':False},'explicit_fake_CPU_proof_only':True}

def test_inert_default_does_not_prepare(monkeypatch,capsys):
    p=parent();monkeypatch.setattr(p,'prepare',lambda:pytest.fail('not an actual execution'))
    assert p.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'
def test_actual_failed_raw_cost_and_two_cleanups_remain_unchanged(prepared):
    p,c=prepared
    assert c['outer']['state']=='not_qualified' and c['outer']['elapsed_wall_seconds']==450.4729814529419
    assert c['gpu']['audits'][-1]['receipt']['state']=='worker_timeout'
    assert p.digest(p.GPU.read_bytes())==p.GPU_SHA and p.digest(p.ORIGINAL_RUN.read_bytes())==p.ORIGINAL_RUN_SHA
    assert 'torch' not in sys.modules
def test_exact_six_derived_sites_and_actual_artifacts_replay_without_raw_edits(prepared):
    p,c=prepared;before=deepcopy(c['gpu']);fn,changes=p.metadata_validator(c['p'])
    assert changes=={'state':1,'exit':1,'worker_success':1,'final_poll':1,'after_runtime':1,'return_state':1}
    result=fn(c['t'],c['gpu'],c['upload'],c['context'],fake_cpu(p,c))
    assert result['state']==p.STATE and result['result']['synthetic_optimizer_steps']==2
    assert result['result']['candidate_TRAIN_or_accuracy_qualified'] is False
    assert c['gpu']==before and p.digest(p.GPU.read_bytes())==p.GPU_SHA

@pytest.mark.parametrize('bad',['pressure','diagnostic','quiet_diagnostic','unfinished_GPU','missing_poll','large_gap','natural_exit',
    'unknown_cleanup','SSH_open','wrong_final_poll','extra_GPU','wrong_elapsed','wrong_exit','no_completion'])
def test_recovery_never_accepts_an_unrelated_failure_or_unfinished_model(prepared,bad):
    p,c=prepared;record=deepcopy(c['gpu']);r=record['audits'][-1]['receipt']
    if bad=='pressure':r['stop_reasons']=['memory_pressure']
    elif bad=='diagnostic':r['diagnostic_failure']={'error_code':'lab_error'}
    elif bad=='quiet_diagnostic':r['quiescence_diagnostic']={'error_code':'lab_external_activity'}
    elif bad=='unfinished_GPU':r['quiescence']['source_bound_no_more_gpu_launches']=False
    elif bad=='missing_poll':r['quiescence_monitor_checks']=0
    elif bad=='large_gap':r['quiescence_observed_max_gap_seconds']=.51
    elif bad=='natural_exit':r['state']='worker_succeeded'
    elif bad=='unknown_cleanup':record['audits'][1]['guardian_identity_absent']=False
    elif bad=='SSH_open':record['ssh_connection_closed']=False
    elif bad=='wrong_final_poll':r['quiescence_final_poll_freshness_verified']=True
    elif bad=='extra_GPU':r['remaining_owned_gpu_processes']=1
    elif bad=='wrong_elapsed':record['elapsed_wall_seconds']-=1
    elif bad=='wrong_exit':record['exit_code']=False
    elif bad=='no_completion':r['quiescence']['completed_quiet_windows']=10
    with pytest.raises((ValueError,KeyError,TypeError)):p.timeout_predicate(c['p'],c['t'],record)

@pytest.mark.parametrize('bad',['missing_after','wrong_reg','partial_inventory','partial_bytes','model_import','wrong_report'])
def test_after_runtime_requires_separate_matching_full_CPU_byte_proof(prepared,bad):
    p,c=prepared;cpu=fake_cpu(p,c);original=c['gpu']['audits'][-1]['runtime_receipt'];registration=c['gpu']['spec']['command']['runtime_registration']
    if bad=='missing_after':cpu={}
    elif bad=='wrong_reg':cpu['runtime']['registration']={}
    elif bad=='partial_inventory':cpu['runtime']['file_count']=21217
    elif bad=='partial_bytes':cpu['runtime']['site_bytes']=1
    elif bad=='model_import':cpu['runtime']['package_code_imported']=True
    elif bad=='wrong_report':cpu['original_GPU_report_sha256']='0'*64
    with pytest.raises(ValueError):p.runtime_recovery_verified(original,registration,cpu)

def test_retained_math_and_positive_supervision_still_apply(prepared):
    p,c=prepared;record=deepcopy(c['gpu']);row=record['artifacts']['artifacts']['dinov3-L-capability-result.json']
    row['value']['actual_losses'][0]['losses']['bbox_regression']=0.
    raw=p.canonical(row['value']);row.update(sha256=p.digest(raw),bytes=len(raw),raw_base64=base64.b64encode(raw).decode())
    fn,_=p.metadata_validator(c['p'])
    with pytest.raises(ValueError):fn(c['t'],record,c['upload'],c['context'],fake_cpu(p,c))

def test_exact_CPU600_spec_has_no_runtime_activation_or_GPU(prepared):
    p,c=prepared;job='00000000-0000-4000-8000-2a54f5be0aef';s=p.cpu_spec(c,job);req=p.request(c,job)
    assert (s.policy.mode,s.policy.max_runtime_seconds,s.policy.lease_ttl_seconds)==('cpu',600,5)
    assert (s.policy.cpu_cores,s.policy.memory_max_bytes,s.policy.host_memory_reserve_bytes)==(4,8*1024**3,32*1024**3)
    assert s.gpu_uuid is None and s.command.runtime_registration is None
    assert len(req['original_artifact_pins'])==26 and req['expected_head']['bytes']==33666857
    assert all(not name.endswith('.safetensors') for name in req['original_small_source_pins'])
    assert s.command.arguments==('--request-sha256',p.digest(p.canonical(req)))

def test_generic_boolean_CPU_success_cannot_qualify(prepared):
    p,c=prepared
    with pytest.raises((ValueError,KeyError,TypeError)):p.validate_success(c,{'cleanup_verified':True,'ssh_connection_closed':True})

def test_CPU_worker_has_no_third_party_import_or_deserialization():
    path=ROOT/'tools/lab-dinov3-L-postexit-audit-v1.py';source=path.read_text('utf-8');tree=ast.parse(source,feature_version=(3,10))
    assert not any(isinstance(n,ast.Import) and any(a.name in ('torch','numpy','transformers','safetensors') for a in n.names) for n in ast.walk(tree))
    assert '.verify_linux_runtime(registration,own_uid=UID,' in source and 'monitor=monitor' in source
    assert 'torch.load' not in source and not any(isinstance(n,ast.Name) and n.id=='pickle' for n in ast.walk(tree)) and '_activate_linux_runtime(' not in source
    ast.parse((ROOT/'tools/run-lab-dinov3-L-postexit-audit-v1.py').read_bytes(),feature_version=(3,10))

def test_retained_runtime_metadata_uses_registered_private_mode_without_exception(prepared):
    """Retained finalization and the successful before-scan use the same mode rule."""
    from types import SimpleNamespace
    import stat
    _,c=prepared
    finalization=json.loads((ROOT/'qa-output/lab-guard/runtime-permissions-finalization.json').read_bytes())
    change=finalization['post_exit_audit']['permissions_result']['control_mode_change']
    assert change['before_mode']==change['after_mode']=='0600'
    guard=c['t']['guard']
    private=SimpleNamespace(st_mode=stat.S_IFREG|0o600,st_uid=1015,st_nlink=1)
    assert guard._runtime_validate_stat(private,1015) is private
    for mode in (0o444,0o555):
        with pytest.raises(ValueError,match='lab_runtime_owner_or_mode_invalid'):
            guard._runtime_validate_stat(SimpleNamespace(st_mode=stat.S_IFREG|mode,st_uid=1015,st_nlink=1),1015)
