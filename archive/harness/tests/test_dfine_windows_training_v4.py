"""12GiB trial: explicit fake native/tensor stages and read-only metadata only."""
from copy import deepcopy
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import ast
import json
import pytest
from mnc_harness import dfine_windows_training_contract_v4 as c
from mnc_harness import dfine_windows_training_io as io
from mnc_harness import dfine_windows_checkpoint_migration_v5 as mc
import test_dfine_windows_training_v2 as v2
from test_dfine_windows_training import module,capability_report as old_capability

PROJECT=Path(__file__).resolve().parents[1]
GUARD=module(c.SOURCES['parent_guard'],'_v4_explicit_guard_fixture')


def parent_module():return module('tools/run-dfine-windows-training-v4.py','_v4_explicit_parent')
def activated():return module('tools/run-dfine-windows-training-activated-v4.py','_v4_explicit_activation')


def decorate(stage,reg,root):
    v2.decorate(stage,reg,root);stage['job_memory_max_bytes']=12*1024**3
    body=stage['result.json']['value']
    for key in ('native_before','native_after'):body[key]['job_memory_max_bytes']=12*1024**3
    for entry in body.get('checkpoint_lifecycle',[]):
        for row in entry['snapshots']:row['memory']['job_memory_limit_bytes']=12*1024**3
    proof=stage['parent_guard'];proof['header']['job_memory_max_bytes']=12*1024**3
    for heartbeat in (proof['first'],proof['last'],body['parent_guard']['last_heartbeat']):
        heartbeat['header']['job_memory_max_bytes']=12*1024**3
        for key in ('process_memory_max_bytes','job_memory_max_bytes'):heartbeat['native_controls'][key]=12*1024**3
    stage['parent_kernel_job_memory']={'purpose':'parent_kernel_owned_job_peak_memory_v1','job_id':stage['job_id'],
        'job_memory_limit_bytes':12*1024**3,'peak_process_commit_bytes':2*1024**3,'peak_job_commit_bytes':3*1024**3,
        'host_available_ram_bytes':24*1024**3,'observed_monotonic':10.7,'sample_duration_seconds':.01,
        'queried_parent_owned_job_handle':True,'child_reported_estimate':False,'native_limits_verified':True,
        'host_check_status':'verified','host_error_type':None,'host_error_code':None,'protection_verified':True}
    if body.get('state')=='windows_a5_training_exited':
        memory=deepcopy(body['checkpoint_lifecycle'][0]['snapshots'][0]['memory']);memory['state']='measured_fields_present'
        body['training_failure_boundaries']={'schema_version':1,'purpose':'original_forward_and_assets_failure_boundaries_v1',
            'forward_entries':16,'forward_completions':16,'forward_failures':0,'assets_entries':3,'assets_completions':3,'assets_failures':0,
            'primary_forward_exception':None,'source_audit_exception':None,'diagnostic_error_count':0,'diagnostic_errors':[],
            'original_forward_code_unchanged':True,'original_assets_code_unchanged':True,
            'arguments_or_return_objects_transformed':False,'model_math_or_rng_changed':False,
            'raw_messages_locals_tensors_or_exception_objects_saved':False,
            'first_forward_snapshots':[{'stage':label,'memory':deepcopy(memory)} for label in ('before_original_forward','after_original_forward')]}
        body['diagnostic_original_bindings_verified']=True
    stage['result.json']['sha256']=c.fingerprint(body)
    v2.marker(stage,reg)


@pytest.fixture
def capability(tmp_path,monkeypatch):
    p=old_capability.__wrapped__();reg=p.registration
    reg.update(purpose='reviewed_windows_same_run_train_v4',limits=deepcopy(c.LIMITS),
        bootstrap_recovery=deepcopy(c.BOOTSTRAP_RECOVERY),memory_profile_recovery=deepcopy(c.MEMORY_PROFILE_RECOVERY))
    reg['sources']={k:{'path':v,'sha256':c.FIXED_CONTROL_SOURCES.get(k,
        c.RUNTIME_SOURCE_SHA if k=='runtime' else c.DIAGNOSTICS_SHA if k=='diagnostics' else 'a'*64)} for k,v in c.SOURCES.items()}
    reg['migration_activation']['path']=c.ACTIVATION;reg['migration_registration']['path']='configs/dfine-windows-checkpoint-migration-v5.json'
    root=tmp_path/'runtime/dfine-windows-training-v2';root.mkdir(parents=True)
    for stage in (p.report['gpu_stage'],p.report['audit_stage']):decorate(stage,reg,root)
    p.report.update(source_registration_sha256=c.fingerprint(reg),bootstrap_recovery=deepcopy(c.BOOTSTRAP_RECOVERY),
        memory_profile_recovery=deepcopy(c.MEMORY_PROFILE_RECOVERY))
    monkeypatch.setattr(c,'PROJECT',tmp_path)
    def load(path,pin,name):
        if Path(path).name=='dfine_windows_parent_guard.py':assert pin==c.FIXED_CONTROL_SOURCES['parent_guard'];return GUARD
        if Path(path).name=='dfine_windows_checkpoint_migration_v5.py':return mc
        raise AssertionError('unexpected fake dependency')
    monkeypatch.setattr(c,'load',load)
    return SimpleNamespace(report=p.report,registration=reg,initial=p.initial,root=root)


def context_for(p,parent,tmp_path,monkeypatch):
    qa=tmp_path/'qa';qa.mkdir();monkeypatch.setattr(parent,'ROOT',p.root);monkeypatch.setattr(parent,'QA',qa);monkeypatch.setattr(parent,'PROJECT',tmp_path)
    original={'schema_version':1,'anchor':{'original_explicit_fixture_anchor':True},'state':'blocked','active_job_id':None,
        'active_stage_job_id':None,'active_stage_role':None,'capability_report':None,'source_recoveries':[{'explicit_prior_v3_link':True}],
        'attempts':[{'report':{'path':'old1.json','sha256':'b'*64},'state':'not_qualified','elapsed_wall_seconds':.672},
            {'report':{'path':'old2.json','sha256':'d'*64},'state':'not_qualified','elapsed_wall_seconds':195.954}]}
    snapshot=tmp_path/'previous.json';snapshot.write_bytes(c.canonical(original));(p.root/'run.json').write_bytes(snapshot.read_bytes())
    record=deepcopy(c.MEMORY_PROFILE_RECOVERY);record['original_ledger']={'path':'previous.json','sha256':c.digest(snapshot.read_bytes())}
    monkeypatch.setattr(c,'MEMORY_PROFILE_RECOVERY',record);p.registration['memory_profile_recovery']=deepcopy(record)
    context={'initial_resume':p.initial,'binding':p.initial['binding'],'registration':p.registration,'io':io,'mc':mc,
        'bootstrap_recovery':deepcopy(c.BOOTSTRAP_RECOVERY),'memory_profile_recovery':deepcopy(record),
        'original_history':{'sha256':mc.LAB_LEDGER_SHA,'explicit_fixture':True},
        'migration':SimpleNamespace(same_lab_run_lock=lambda:nullcontext()),'support':SimpleNamespace(execution_lock=lambda:nullcontext())}
    monkeypatch.setattr(parent,'prepare',lambda:context);monkeypatch.setattr(parent,'unchanged',lambda _:None)
    return context,qa,original


def test_completed_451_requires_both_kernel_peaks_and_full_original_diagnostics(capability):
    p=capability;proof=c.classify(p.report,registration_value=p.registration,initial_resume=p.initial,io=io)
    assert proof['durable_checkpoint']['updates']==451 and proof['performance_qualified'] is False


@pytest.mark.parametrize('change',['kernel_missing','kernel_host_failed','kernel_estimate','kernel_overcap','diagnostic_primary',
    'diagnostic_audit','diagnostic_unknown','diagnostic_partial','diagnostic_8g','diagnostic_owner','old_resource_cap'])
def test_unknown_or_failed_memory_diagnostics_never_qualify(capability,change):
    p=capability;s=p.report['gpu_stage'];leaf=s['result.json']['value'];d=leaf['training_failure_boundaries']
    if change=='kernel_missing':s.pop('parent_kernel_job_memory')
    elif change=='kernel_host_failed':s['parent_kernel_job_memory']['protection_verified']=False
    elif change=='kernel_estimate':s['parent_kernel_job_memory']['child_reported_estimate']=True
    elif change=='kernel_overcap':s['parent_kernel_job_memory']['peak_job_commit_bytes']=13*1024**3
    elif change=='diagnostic_primary':d['primary_forward_exception']={'error_type':'MemoryError'}
    elif change=='diagnostic_audit':d['source_audit_exception']={'error_type':'MemoryError'}
    elif change=='diagnostic_unknown':d['diagnostic_error_count']=1
    elif change=='diagnostic_partial':d['first_forward_snapshots'][0]['memory']['state']='unknown_or_partial'
    elif change=='diagnostic_8g':d['first_forward_snapshots'][0]['memory']['job_memory_limit_bytes']=8*1024**3
    elif change=='diagnostic_owner':d['first_forward_snapshots'][0]['memory']['pid']=99999
    else:s['job_memory_max_bytes']=8*1024**3
    s['result.json']['sha256']=c.fingerprint(leaf);v2.marker(s,p.registration)
    with pytest.raises(ValueError):c.classify(p.report,registration_value=p.registration,initial_resume=p.initial,io=io)


@pytest.mark.parametrize('failed_stage',[None,'gpu','cpu'])
def test_real_activation_appends_only_one_source_trial_preserves_two_failures_and_holds_again(capability,tmp_path,monkeypatch,failed_stage):
    p=capability;parent=parent_module();a=activated();context,qa,original=context_for(p,parent,tmp_path,monkeypatch)
    expected={'purpose':'explicit_fake_v4_activation'};monkeypatch.setattr(a,'core_parent',lambda:parent)
    monkeypatch.setattr(a,'activation_provenance',lambda _:deepcopy(expected));events=[];gpu_id=None
    def stage(context,manifest,*,gpu,job_id):
        nonlocal gpu_id
        state=json.loads((p.root/'run.json').read_bytes());assert state['attempts'][:2]==original['attempts'] and state['active_stage_job_id']==job_id
        value=deepcopy(p.report['gpu_stage' if gpu else 'audit_stage']);value['job_id']=job_id
        if gpu:gpu_id=job_id;assert manifest['resume']==p.initial
        else:assert events==['gpu'];value['result.json']['value']['gpu_stage_job_id']=gpu_id
        decorate(value,p.registration,p.root)
        if failed_stage==('gpu' if gpu else 'cpu'):value['error_type']='ExplicitFixtureFailure'
        path=qa/(job_id+'.json');parent.write(path,value);value=json.loads(path.read_bytes());v2.marker(value,p.registration)
        events.append('gpu' if gpu else 'cpu');return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage);result=a.execute();raw=(p.root/'run.json').read_bytes();ledger=json.loads(raw)
    assert ledger['anchor']==original['anchor'] and ledger['attempts'][:2]==original['attempts'] and len(ledger['attempts'])==3
    assert ledger['source_recoveries'][:1]==original['source_recoveries'] and len(ledger['source_recoveries'])==2
    assert ledger['active_job_id'] is None and ledger['active_stage_job_id'] is None
    if failed_stage:
        assert result['state']=='blocked' and ledger['attempts'][-1]['elapsed_wall_seconds']>0
        with pytest.raises(ValueError):a.execute()
    else:
        report=json.loads(Path(result['report']['path']).read_bytes());proof=a.validate_success(report,context=a.prepare())
        assert proof['durable_checkpoint']['updates']==451 and result['state']=='capability_verified'
        with pytest.raises(ValueError,match='not_replayed'):a.execute()
    assert (p.root/'run.json').read_bytes()==raw


def test_resource_profiles_only_change_local_memory_constant_and_admission_is_stricter():
    for basename,name in [('dfine_windows_runtime.py','JOB_MEMORY_BYTES'),('dfine_windows_parent_guard.py','MEMORY')]:
        old=ast.parse((PROJECT/'mnc_harness'/basename).read_bytes());new=ast.parse((PROJECT/'profiles/dfine-windows-training-v4/mnc_harness'/basename).read_bytes())
        for tree in (old,new):
            for row in tree.body:
                if isinstance(row,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in row.targets):row.value=ast.Constant('memory_profile')
        assert ast.dump(old,include_attributes=False)==ast.dump(new,include_attributes=False)
    runtime=module(c.RUNTIME_SOURCE,'_v4_pure_resource_profile')
    assert runtime.JOB_MEMORY_BYTES==12*1024**3 and runtime.HOST_RESERVE_BYTES==4*1024**3
    from time import monotonic
    value={'available_ram_bytes':15*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':monotonic()}
    with pytest.raises(ValueError,match='host_reserve_low'):runtime.check_host(value,admission=True)
    runtime.check_host(value)
    value['available_ram_bytes']=16*1024**3;runtime.check_host(value,admission=True)


def test_default_closed_core_and_inert_activation(tmp_path,monkeypatch,capsys):
    p=parent_module();monkeypatch.setattr(p,'ROOT',tmp_path/'none');monkeypatch.setattr(p,'QA',tmp_path/'qa')
    assert p.REGISTRATION_SHA is None and p.main([])==0 and p.main(['--execute'])==2 and activated().main([])==0
    assert not list(tmp_path.iterdir()) and 'unregistered' in capsys.readouterr().out


def test_real_metadata_prepare_has_historical_8g_and_new_12g_source_profiles_without_payload(monkeypatch):
    a=activated();open_file=Path.open;local=PROJECT/'runtime/dfine-windows-training-v2/run.json'
    lab=PROJECT/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json';before=(local.read_bytes(),lab.read_bytes())
    def no_payload(path,*args,**kwargs):
        if path.suffix=='.pth':pytest.fail('metadata prepare may not deserialize or hash payload')
        return open_file(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',no_payload);context=a.prepare();p=a.core_parent();ledger=p.ledger(context)
    assert len(ledger['attempts'])==2 and len(ledger['source_recoveries'])==2 and ledger['state']=='blocked'
    assert context['runtime'].JOB_MEMORY_BYTES==12*1024**3 and context['parent_guard'].MEMORY==12*1024**3
    assert context['memory_profile_recovery']==c.MEMORY_PROFILE_RECOVERY and context['initial_resume']['updates']==450
    assert (local.read_bytes(),lab.read_bytes())==before
