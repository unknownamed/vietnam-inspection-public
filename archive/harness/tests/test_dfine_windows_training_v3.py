"""Pure explicit fixtures and retained metadata only; no native/model execution."""
from copy import deepcopy
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import json
import os
import sys
import pytest
from mnc_harness import dfine_windows_training_contract_v3 as c
from mnc_harness import dfine_windows_training_io as io
from mnc_harness import dfine_windows_checkpoint_migration_v5 as mc
from mnc_harness import dfine_windows_parent_guard as guard
import test_dfine_windows_training_v2 as previous_tests
from test_dfine_windows_training import module,capability_report as old_capability

PROJECT=Path(__file__).resolve().parents[1]


def parent_module():return module('tools/run-dfine-windows-training-v3.py','_pure_windows_v3_parent')
def activated():return module('tools/run-dfine-windows-training-activated-v3.py','_pure_windows_v3_activation')


@pytest.mark.parametrize('length',[160,161,10000])
def test_diagnostic_error_code_has_explicit_bound(length):
    worker=module(c.SOURCES['worker'],'_v3_bounded_error_code')
    error=ValueError('dfine_windows_'+'a'*(length-len('dfine_windows_')))
    assert (worker.bootstrap_diagnostic(error)['error_code'] is not None)==(length<=160)


def test_actual_failed_manifest_reproduces_original_first_empty_source_gate():
    path=PROJECT/'runtime/dfine-windows-training-v2/00000000-0000-4000-8000-6a2e18cdebea/manifest.json'
    manifest=mc.parse(mc.bounded_raw(path));name,pin=next(iter(manifest['assets_code_pins'].items()))
    assert name=='code/mnc_harness/__init__.py' and pin=='e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
    with pytest.raises(ValueError,match='migration_bounded_file_required'):
        mc.bounded_raw(PROJECT/'runtime/dfine-windows-assets-v1'/name,pin,512*1024)
    worker=module(c.SOURCES['worker'],'_pure_v3_source_gate')
    result=worker.verified_assets_code(mc,PROJECT/'runtime/dfine-windows-assets-v1',manifest['assets_code_pins'])
    assert result['checked_source_files']==7 and len(result['registered_empty_package_files'])==2
    assert result['model_or_payload_read'] is False


def test_actual_initial_worker_source_gates_reach_first_native_boundary_without_model(tmp_path,monkeypatch):
    from mnc_harness import dfine_windows_runtime as runtime
    worker=module(c.SOURCES['worker'],'_pure_v3_complete_bootstrap')
    manifest=json.loads((PROJECT/'runtime/dfine-windows-training-v2/00000000-0000-4000-8000-6a2e18cdebea/manifest.json').read_bytes())
    registration=json.loads((PROJECT/'configs/dfine-windows-training-v2.json').read_bytes())
    registration.update(purpose='reviewed_windows_same_run_train_v3',bootstrap_recovery=deepcopy(c.BOOTSTRAP_RECOVERY))
    registration['sources']={key:{'path':relative,'sha256':c.digest((PROJECT/relative).read_bytes())} for key,relative in c.SOURCES.items()}
    manifest.update(source_registration=registration,source_registration_sha256=c.fingerprint(registration))
    (tmp_path/'manifest.json').write_bytes(c.canonical(manifest))
    (tmp_path/'owner-context.json').write_bytes((PROJECT/'runtime/dfine-windows-training-v2/00000000-0000-4000-8000-6a2e18cdebea/owner-context.json').read_bytes())
    monkeypatch.chdir(tmp_path);monkeypatch.setattr(worker,'os',SimpleNamespace(name='nt',fstat=os.fstat))
    monkeypatch.setattr(worker,'sys',SimpleNamespace(flags=SimpleNamespace(isolated=True,no_site=True,dont_write_bytecode=True),
        path=list(sys.path),modules=sys.modules))
    class NativeBoundaryReached(Exception):pass
    observed=[]
    def stop(owner,*,cpu_only=False):observed.append((owner['pid'],cpu_only));raise NativeBoundaryReached()
    monkeypatch.setattr(runtime,'native_environment',stop)
    with pytest.raises(NativeBoundaryReached):worker.run(tmp_path/'manifest.json',registration['sources']['contract']['sha256'])
    assert observed==[(19928,False)] and worker._PHASE=='actual_owned_native_context'


@pytest.fixture
def capability(tmp_path,monkeypatch):
    p=old_capability.__wrapped__();reg=p.registration
    reg.update(purpose='reviewed_windows_same_run_train_v3',limits=deepcopy(c.LIMITS),bootstrap_recovery=deepcopy(c.BOOTSTRAP_RECOVERY))
    reg['sources']={k:{'path':rel,'sha256':c.FIXED_CONTROL_SOURCES.get(k,'a'*64)} for k,rel in c.SOURCES.items()}
    reg['migration_activation']['path']=c.ACTIVATION;reg['migration_registration']['path']='configs/dfine-windows-checkpoint-migration-v5.json'
    root=tmp_path/'runtime/dfine-windows-training-v2';root.mkdir(parents=True)
    for stage in (p.report['gpu_stage'],p.report['audit_stage']):previous_tests.decorate(stage,reg,root);previous_tests.marker(stage,reg)
    p.report.update(source_registration_sha256=c.fingerprint(reg),bootstrap_recovery=deepcopy(c.BOOTSTRAP_RECOVERY))
    monkeypatch.setattr(c,'PROJECT',tmp_path)
    def load(path,pin,name):
        if Path(path).name=='dfine_windows_parent_guard.py':assert pin==c.FIXED_CONTROL_SOURCES['parent_guard'];return guard
        if Path(path).name=='dfine_windows_checkpoint_migration_v5.py':return mc
        raise AssertionError('unexpected fixture module')
    monkeypatch.setattr(c,'load',load)
    return SimpleNamespace(registration=reg,report=p.report,initial=p.initial,root=root)


def fake_context(p,parent,tmp_path,monkeypatch):
    qa=tmp_path/'qa';qa.mkdir();monkeypatch.setattr(parent,'ROOT',p.root);monkeypatch.setattr(parent,'QA',qa);monkeypatch.setattr(parent,'PROJECT',tmp_path)
    context={'initial_resume':p.initial,'binding':p.initial['binding'],'registration':p.registration,'io':io,'mc':mc,
        'original_history':{'sha256':mc.LAB_LEDGER_SHA,'explicit_fixture':True},
        'migration':SimpleNamespace(same_lab_run_lock=lambda:nullcontext()),'support':SimpleNamespace(execution_lock=lambda:nullcontext())}
    original={'schema_version':1,'anchor':{'explicit_original_anchor':True},'state':'blocked','active_job_id':None,
        'active_stage_job_id':None,'active_stage_role':None,'capability_report':None,
        'attempts':[{'report':{'path':'explicit_old_failed.json','sha256':'b'*64},'state':'not_qualified','elapsed_wall_seconds':.672}]}
    snapshot=tmp_path/'previous.json';snapshot.write_bytes(c.canonical(original))
    recovery=deepcopy(c.BOOTSTRAP_RECOVERY);recovery['original_ledger']={'path':'previous.json','sha256':c.digest(snapshot.read_bytes())}
    monkeypatch.setattr(c,'BOOTSTRAP_RECOVERY',recovery);context['bootstrap_recovery']=deepcopy(recovery)
    p.registration['bootstrap_recovery']=deepcopy(recovery)
    (p.root/'run.json').write_bytes(snapshot.read_bytes())
    monkeypatch.setattr(parent,'prepare',lambda:context);monkeypatch.setattr(parent,'unchanged',lambda _:None)
    return context,qa,original


def test_real_main_appends_success_to_same_failed_ledger_and_both_cleaned_stages(capability,tmp_path,monkeypatch):
    p=capability;parent=parent_module();context,qa,original=fake_context(p,parent,tmp_path,monkeypatch)
    events=[];gpu_id=None
    def stage(context,manifest,*,gpu,job_id):
        nonlocal gpu_id
        current=json.loads((p.root/'run.json').read_bytes())
        assert current['attempts'][:1]==original['attempts'] and current['anchor']==original['anchor']
        assert current['active_stage_job_id']==job_id
        value=deepcopy(p.report['gpu_stage' if gpu else 'audit_stage']);value['job_id']=job_id
        if gpu:gpu_id=job_id;assert manifest['resume']==p.initial
        else:assert events==['gpu_cleaned'];value['result.json']['value']['gpu_stage_job_id']=gpu_id
        previous_tests.decorate(value,p.registration,p.root);previous_tests.marker(value,p.registration)
        path=qa/(job_id+'.json');parent.write(path,value);events.append('gpu_cleaned' if gpu else 'audit_cleaned')
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage)
    result=parent.execute();ledger=json.loads((p.root/'run.json').read_bytes())
    assert result['state']=='capability_verified' and events==['gpu_cleaned','audit_cleaned']
    assert len(ledger['attempts'])==2 and ledger['attempts'][:1]==original['attempts'] and ledger['anchor']==original['anchor']
    assert ledger['active_job_id'] is None and ledger['active_stage_job_id'] is None
    assert ledger['capability_report']==ledger['attempts'][1]['report']
    assert ledger['source_recoveries'][0]['predecessor']==context['bootstrap_recovery']
    assert parent.ledger(context)==ledger
    with pytest.raises(ValueError,match='not_replayed'):parent.execute()
    assert len(json.loads((p.root/'run.json').read_bytes())['attempts'])==2


def test_activation_external_validator_replays_real_main_suffix_and_stage_bytes(capability,tmp_path,monkeypatch):
    p=capability;parent=parent_module();a=activated();context,qa,original=fake_context(p,parent,tmp_path,monkeypatch)
    expected={'purpose':'explicit_fake_v3_activation','entrypoint_sha256':'7'*64}
    monkeypatch.setattr(a,'core_parent',lambda:parent);monkeypatch.setattr(a,'activation_provenance',lambda _:deepcopy(expected))
    events=[];gpu_id=None
    def stage(context,manifest,*,gpu,job_id):
        nonlocal gpu_id
        value=deepcopy(p.report['gpu_stage' if gpu else 'audit_stage']);value['job_id']=job_id
        if gpu:gpu_id=job_id
        else:assert events==['gpu_cleaned'];value['result.json']['value']['gpu_stage_job_id']=gpu_id
        previous_tests.decorate(value,p.registration,p.root)
        path=qa/(job_id+'.json');parent.write(path,value);value=json.loads(path.read_bytes())
        previous_tests.marker(value,p.registration);events.append('gpu_cleaned' if gpu else 'audit_cleaned')
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage)
    result=a.execute();report=json.loads(Path(result['report']['path']).read_bytes());proof=a.validate_success(report,context=a.prepare())
    assert proof['state']=='windows_resume_capability_and_cleanup_verified' and proof['durable_checkpoint']['updates']==451
    ledger=json.loads((p.root/'run.json').read_bytes())
    assert ledger['attempts'][:1]==original['attempts'] and proof['activation_provenance']==expected
    report['bootstrap_recovery']['original_elapsed_wall_seconds']=0
    outer=Path(result['report']['path']);outer.write_bytes(c.canonical(report))
    ledger['attempts'][1]['report']['sha256']=c.digest(outer.read_bytes());(p.root/'run.json').write_bytes(c.canonical(ledger))
    with pytest.raises(ValueError):a.validate_success(report,context=a.prepare())


@pytest.mark.parametrize('unknown',[False,True])
def test_new_failed_or_unknown_stage_holds_and_preserves_prior_cost(capability,tmp_path,monkeypatch,unknown):
    p=capability;parent=parent_module();context,qa,original=fake_context(p,parent,tmp_path,monkeypatch);calls=[]
    def stage(context,manifest,*,gpu,job_id):
        calls.append(job_id);value=deepcopy(p.report['gpu_stage']);value['job_id']=job_id
        previous_tests.decorate(value,p.registration,p.root)
        if unknown:value['cleanup_verified']=None
        else:value['error_type']='ExplicitFixtureFailure'
        previous_tests.marker(value,p.registration);path=qa/(job_id+'.json');parent.write(path,value)
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage);result=parent.execute();raw=(p.root/'run.json').read_bytes();value=json.loads(raw)
    assert result['state']=='blocked' and len(value['attempts'])==2 and value['attempts'][:1]==original['attempts']
    assert value['attempts'][1]['elapsed_wall_seconds']>0
    assert (value['active_stage_job_id'] is None)==(not unknown)
    with pytest.raises(ValueError):parent.execute()
    assert calls and len(calls)==1 and (p.root/'run.json').read_bytes()==raw


@pytest.mark.parametrize('field',['old_row','old_anchor','active','new_link','old_cost'])
def test_existing_ledger_tampering_never_recovers(capability,tmp_path,monkeypatch,field):
    p=capability;parent=parent_module();context,qa,original=fake_context(p,parent,tmp_path,monkeypatch)
    value=json.loads((p.root/'run.json').read_bytes())
    if field=='old_row':value['attempts']=[]
    elif field=='old_anchor':value['anchor']={}
    elif field=='active':value['active_stage_job_id']='unknown'
    elif field=='new_link':value['source_recoveries']=[{}]
    else:value['attempts'][0]['elapsed_wall_seconds']=0
    (p.root/'run.json').write_bytes(c.canonical(value))
    with pytest.raises(ValueError):parent.ledger(context)


@pytest.mark.parametrize('mode',['gpu','cpu','unknown_preflight','late_final','final_publication_failure'])
def test_new_parent_real_stage_fake_job_preserves_native_sampler_and_cleanup(tmp_path,monkeypatch,mode):
    monkeypatch.setattr(previous_tests,'parent_module',parent_module)
    monkeypatch.setattr(previous_tests,'c',c)
    previous_tests.test_real_own_stage_fake_job_uses_shared_sampler_control_and_always_cleanup(tmp_path,monkeypatch,mode)


def test_default_closed_core_and_inert_activation_before_outputs(tmp_path,monkeypatch,capsys):
    parent=parent_module();monkeypatch.setattr(parent,'ROOT',tmp_path/'none');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    assert parent.REGISTRATION_SHA is None and parent.main([])==0 and parent.main(['--execute'])==2
    assert activated().main([])==0 and not list(tmp_path.iterdir())
    assert 'unregistered' in capsys.readouterr().out


def test_registered_real_metadata_prepare_and_failure_lineage_never_open_payload(monkeypatch):
    a=activated();opener=Path.open
    local=PROJECT/'runtime/dfine-windows-training-v2/run.json';lab=PROJECT/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json'
    before=(local.read_bytes(),lab.read_bytes())
    def no_payload(path,*args,**kwargs):
        if path.suffix=='.pth':pytest.fail('metadata prepare may not read model/checkpoint')
        return opener(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',no_payload)
    context=a.prepare();parent=a.core_parent();value=parent.ledger(context)
    assert context['assets_code_preflight']['checked_source_files']==7 and context['initial_resume']['updates']==450
    assert context['bootstrap_recovery']==c.BOOTSTRAP_RECOVERY and value['state']=='blocked'
    assert len(value['attempts'])==1 and len(value['source_recoveries'])==1
    assert (local.read_bytes(),lab.read_bytes())==before
