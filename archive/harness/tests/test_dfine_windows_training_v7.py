"""Explicit fake stages/telemetry and temporary ledgers; no native/model calls."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import ast
import json
import pytest

from mnc_harness import dfine_windows_training_contract_v7 as c
from mnc_harness import dfine_windows_training_contract_v6 as v6
from mnc_harness import dfine_windows_local_pilot as pilot,dfine_backend_owner as backend
from mnc_harness import dfine_windows_training_io as io,dfine_windows_checkpoint_migration_v5 as mc
from test_dfine_windows_training import module
import test_dfine_windows_training_v6 as prior
import test_dfine_windows_training_v4 as old

PROJECT=Path(__file__).resolve().parents[1]
def parent():return module('tools/run-dfine-windows-training-v7.py','_explicit_v7_parent')
def progress(update):
    epoch,index=divmod(update,63);index*=16
    return {'updates':update,'committed_exposures':epoch*998+index,'cursor':{'epoch':epoch,'index':index}}


def remap(value,initial,durable):
    if type(value) is dict:
        if value=={'epoch':10,'index':320}:return deepcopy(initial['cursor'])
        if value=={'epoch':11,'index':112}:return deepcopy(durable['cursor'])
        return {k:(initial['updates'] if k=='updates' and x==650 else durable['updates'] if k=='updates' and x==700 else
            initial['committed_exposures'] if k=='committed_exposures' and x==10300 else
            durable['committed_exposures'] if k=='committed_exposures' and x==11090 else remap(x,initial,durable)) for k,x in value.items()}
    if type(value) is list:return [remap(v,initial,durable) for v in value]
    return value


@pytest.fixture
def normal(tmp_path,monkeypatch):
    f=prior.completed_pilot.__wrapped__(tmp_path,monkeypatch)
    monkeypatch.setattr(c,'PROJECT',tmp_path)
    monkeypatch.setattr(c,'LOCAL_PILOT_SHA','a'*64);monkeypatch.setattr(c,'BACKEND_OWNER_SHA','a'*64)
    monkeypatch.setattr(c,'RESOURCE_OBSERVATION_SHA',v6.RESOURCE_OBSERVATION_SHA)
    monkeypatch.setattr(c,'RECOVERY_SOURCES',v6.RECOVERY_SOURCES)
    def load(path,pin,name):
        if Path(path).name=='dfine_windows_local_pilot.py':return pilot
        if Path(path).name=='dfine_backend_owner.py':return backend
        if Path(path).name=='dfine_windows_parent_guard.py':return old.GUARD
        if Path(path).name=='dfine_windows_checkpoint_migration_v5.py':return mc
        raise AssertionError('unexpected dependency in explicit V7 fixture')
    monkeypatch.setattr(c,'load',load)
    reg=f.registration
    reg.update(purpose='reviewed_windows_same_run_normal_continuation_v7',normal_policy=deepcopy(c.NORMAL_POLICY),
        pilot_predecessor={'activation':{'path':c.PILOT_ACTIVATION[0],'sha256':c.PILOT_ACTIVATION[1]},
            'report':{'path':'qa-output/dfine-windows-training-v6/explicit-qualified-pilot.json','sha256':'6'*64},
            'ledger_snapshot':{'path':'qa-output/dfine-windows-training-v7/explicit-six-row-snapshot.json','sha256':'6'*64}},
        root_policy_review={'path':'qa-output/dfine-windows-training-v7/explicit-policy-review.json','sha256':'6'*64})
    for key,path in c.SOURCES.items():reg['sources'][key]['path']=path
    initial={**deepcopy(f.initial),**progress(675)};initial['sha256']='6'*64
    report=remap(f.report,progress(675),progress(725));report.update(initial_resume=deepcopy(initial),
        normal_continuation_predecessor=deepcopy(reg['pilot_predecessor']),normal_policy_sha256=c.fingerprint(c.NORMAL_POLICY),
        initial_qualified_report={'path':str(tmp_path/reg['pilot_predecessor']['report']['path']),'sha256':'6'*64},
        source_registration_sha256=c.fingerprint(reg))
    admission=report['prelaunch_resource_admission'];admission.update(purpose='read_only_local_train_normal_admission_v1',policy_sha256=c.fingerprint(c.NORMAL_POLICY))
    gpu=report['gpu_stage'];leaf=gpu['result.json']['value'];measurement=leaf.pop('local_pilot')
    measurement.update(purpose=c.NORMAL_MEASUREMENT,measurement_source_sha256=c.LOCAL_PILOT_SHA,
        normal_policy_sha256=c.fingerprint(c.NORMAL_POLICY),fixed_target_stop_installed=False)
    for name in ('target_updates','target_save_completed','target_publication','owned_stop_handler_called','original_save_calls'):measurement.pop(name,None)
    leaf.update(normal_measurement=measurement,stop_requested='registered_chunk_deadline')
    durable=report['audit_stage']['result.json']['value']['durable_checkpoint'];durable.update(path='explicit/725.pth',sha256='7'*64)
    leaf['durable_checkpoint']=deepcopy(durable)
    reservation=report['backend_owner_reservation']['value'];reservation['active']['registration_sha256']=c.fingerprint(reg)
    reservation['latest'].update(source_report=report['initial_qualified_report'],payload_sha256=initial['sha256'],**progress(675))
    report['backend_owner_reservation']['sha256']=c.fingerprint(reservation)
    def resign():
        report['source_registration_sha256']=c.fingerprint(reg)
        for stage in (report['gpu_stage'],report['audit_stage']):old.decorate(stage,reg,f.root)
    resign()
    return SimpleNamespace(report=report,registration=reg,initial=initial,root=f.root,resign=resign)


def test_default_core_and_activation_closed_before_any_model_or_query(tmp_path,monkeypatch):
    p=parent();activation=module('tools/run-dfine-windows-training-activated-v7.py','_explicit_v7_inert_activation')
    assert p.REGISTRATION_SHA is None
    assert p.main([])==activation.main([])==0
    with pytest.raises(ValueError,match='unregistered'):p.prepare()
    if activation.REGISTRATION_SHA is None:
        with pytest.raises(ValueError,match='registration_pending'):activation.prepare()
    assert not list(tmp_path.iterdir())


def definitions(relative):
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse((PROJECT/relative).read_bytes()).body
        if isinstance(n,(ast.FunctionDef,ast.ClassDef))}


def test_no_math_io_native_guard_or_memory_floor_change_and_no_target700_hook():
    a=definitions('mnc_harness/dfine_windows_training_contract_v6.py');b=definitions('mnc_harness/dfine_windows_training_contract_v7.py')
    for name in ('native','snapshot','checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication','validate_stage_publication'):
        assert a[name]==b[name],name
    assert c.LIMITS==v6.LIMITS and c.A5_SHA==v6.A5_SHA and c.SOURCES['io']==v6.SOURCES['io']
    text=(PROJECT/c.SOURCES['worker']).read_text(encoding='utf-8')
    assert 'pilot.install_worker_pilot(' not in text and 'pilot.install_peak_reset(torch,pilot_state)' in text
    assert 'a5.train.__code__ is train_code' in text and 'original_restore_called' not in text
    assert c.NORMAL_POLICY['live_free_floor_mib']==4096 and c.NORMAL_POLICY['admission_free_mib']==9512
    state=c.normal_measurement_state();calls=[]
    original=lambda *a,**k:calls.append((a,k))
    torch=SimpleNamespace(cuda=SimpleNamespace(reset_peak_memory_stats=original,max_memory_allocated=lambda:1,max_memory_reserved=lambda:2))
    pilot.install_peak_reset(torch,state);torch.cuda.reset_peak_memory_stats(0)
    assert torch.cuda.reset_peak_memory_stats is original and calls==[((0,),{})]
    assert state['fixed_target_stop_installed'] is False and state['original_peak_reset_calls']==1


@pytest.mark.parametrize('change',[None,'fixed_target','two_resets','wrong_tip','floor','stale_gap','unqualified_pilot','fake_complete'])
def test_normal_qualification_reuses_full_native_cpu_rng_and_real_measurement(normal,change):
    f=normal;r=f.report;leaf=r['gpu_stage']['result.json']['value']
    if change=='fixed_target':leaf['normal_measurement']['fixed_target_stop_installed']=True
    elif change=='two_resets':leaf['normal_measurement']['original_peak_reset_calls']=2
    elif change=='wrong_tip':r['initial_qualified_report']['sha256']='0'*64
    elif change=='floor':r['gpu_stage']['local_pilot_telemetry']['minimum_sampled_free_mib']=4095
    elif change=='stale_gap':r['gpu_stage']['local_pilot_telemetry']['maximum_observed_gap_seconds']=5.01
    elif change=='unqualified_pilot':r['normal_continuation_predecessor']['report']['sha256']='0'*64
    elif change=='fake_complete':leaf['training_result']['training_completed']=True
    f.resign()
    if change not in (None,'fake_complete'):
        with pytest.raises(ValueError):c.classify(r,registration_value=f.registration,initial_resume=f.initial,io=io)
    else:
        proof=c.classify(r,registration_value=f.registration,initial_resume=f.initial,io=io)
        assert proof['durable_checkpoint']['updates']==725 and proof['training_completed'] is False and proof['confidence'] is None


@pytest.fixture
def controller(normal,tmp_path,monkeypatch):
    f=normal;p=parent();p.PROJECT=tmp_path;p.ROOT=f.root;p.QA=tmp_path/'qa';p.QA.mkdir()
    old_state=json.loads((PROJECT/c.STOP_RECOVERY['original_ledger']['path']).read_bytes())
    snapshot=deepcopy(old_state);snapshot.update(state='paused',active_job_id=None,active_stage_job_id=None,active_stage_role=None)
    predecessor_pin=deepcopy(f.report['initial_qualified_report'])
    snapshot['attempts'].append({'report':predecessor_pin,'state':'windows_training_chunk_paused','elapsed_wall_seconds':12.5})
    snapshot['source_recoveries'].append(deepcopy(f.report['checkpoint_recovery']))
    snapshot_raw=c.canonical(snapshot);(p.ROOT/'run.json').write_bytes(snapshot_raw)
    held=[];events=[]
    @contextmanager
    def lock(name):
        held.append(name)
        try:yield
        finally:assert held.pop()==name
    context={'historical_prefix':old_state,'registration':f.registration,'mc':mc,'io':io,'pilot':pilot,'backend_owner':backend,
        'pilot_predecessor':{'snapshot':snapshot,'snapshot_pin':{'path':'explicit-snapshot.json','sha256':c.digest(snapshot_raw)},
            'report':predecessor_pin,'proof':{'durable_checkpoint':deepcopy(f.initial)}},
        'training_activation_provenance':{'purpose':'explicit_test_v7_activation'},
        'bootstrap_recovery':c.BOOTSTRAP_RECOVERY,'memory_profile_recovery':c.MEMORY_PROFILE_RECOVERY,
        'original_history':{'explicit_old_lab_four_rows_retained':True},
        'migration':SimpleNamespace(same_lab_run_lock=lambda:lock('original-f0')),
        'support':SimpleNamespace(execution_lock=lambda:lock('common-local'))}
    registry={'schema_version':1,'purpose':backend.PURPOSE,'training_run_id':c.RUN,'identity_sha256':c.IDENTITY,
        'revision':0,'previous_sha256':None,'selected_backend':'windows_cuda','active':None,'latest':{
            'source_report':predecessor_pin,'payload_sha256':f.initial['sha256'],**progress(675),'scope':backend.SCOPE}}
    registry_path=tmp_path/backend.RELATIVE;registry_path.parent.mkdir(exist_ok=True);registry_path.write_bytes(backend.canonical(registry))
    access={'expected_sid':'S-1-fixture','sid_reader':lambda _:'S-1-fixture'}
    monkeypatch.setattr(p,'prepare',lambda:context);monkeypatch.setattr(p,'unchanged',lambda _:None)
    monkeypatch.setattr(p,'backend_access',lambda _:access)
    monkeypatch.setattr(p,'prelaunch_admission',lambda _:deepcopy(f.report['prelaunch_resource_admission']))
    original_write=p.write
    def write(path,value,**kwargs):
        if Path(path).parent==p.QA and type(value) is dict and ('attempt_id' in value or 'job_id' in value):
            value={**value,'training_activation_provenance':context['training_activation_provenance']}
        return original_write(path,value,**kwargs)
    monkeypatch.setattr(p,'write',write)
    target=SimpleNamespace(updates=725,fail=None,gpu_job=None,current=None)
    def shift(value,initial,durable):
        if type(value) is dict:
            if value==progress(675)['cursor']:return deepcopy(initial['cursor'])
            if value==progress(725)['cursor']:return deepcopy(durable['cursor'])
            return {k:(initial['updates'] if k=='updates' and x==675 else durable['updates'] if k=='updates' and x==725 else
                initial['committed_exposures'] if k=='committed_exposures' and x==progress(675)['committed_exposures'] else
                durable['committed_exposures'] if k=='committed_exposures' and x==progress(725)['committed_exposures'] else shift(x,initial,durable))
                for k,x in value.items()}
        if type(value) is list:return [shift(v,initial,durable) for v in value]
        return value
    def stage(ctx,manifest,*,gpu,job_id):
        assert held==['original-f0','common-local']
        state=json.loads((p.ROOT/'run.json').read_bytes());assert state['attempts'][:6]==snapshot['attempts']
        assert state['active_stage_job_id']==job_id and json.loads(registry_path.read_bytes())['active']['attempt_id']==state['active_job_id']
        if gpu:
            target.gpu_job=job_id;target.current=deepcopy(manifest['resume'])
            assert 1619<=manifest['soft_deadline_monotonic']-p.time.monotonic()<=1620
        initial=target.current;durable=progress(target.updates)
        value=shift(deepcopy(f.report['gpu_stage' if gpu else 'audit_stage']),initial,durable)
        value['job_id']=job_id;body=value['result.json']['value']
        cp=body['durable_checkpoint'];cp.update(path=str(p.ROOT/target.gpu_job/'training/checkpoints/fixed.pth'),sha256=str(target.updates%10)*64,**durable)
        if gpu:
            body['restore_evidence'].update({k:initial[k] for k in c.RECOVERED})
            body['training_result'].update(training_completed=target.updates==2520)
            body['stop_requested']=None if target.updates==2520 else 'registered_chunk_deadline'
            value['exit_code']=0 if target.updates==2520 else 75
        else:body['gpu_stage_job_id']=target.gpu_job
        old.decorate(value,f.registration,p.ROOT)
        if target.fail:
            assert gpu;value.update(error_type='ValueError');value['result.json']=None
            if target.fail=='unknown_cleanup':value.update(cleanup_verified=False,remaining_processes=None)
        path=p.QA/(job_id+'.json');p.write(path,value);events.append(('gpu' if gpu else 'cpu',initial['updates'],target.updates))
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(p,'own_stage',stage)
    return SimpleNamespace(p=p,context=context,snapshot=snapshot,events=events,held=held,registry=registry_path,access=access,target=target)


def test_multiple_chunks_restart_and_final_handoff_without_new_registration_or_rewinding(controller):
    t=controller;p=t.p;registration=c.fingerprint(t.context['registration'])
    first=p.execute(False);assert first['state']=='paused' and [v[0] for v in t.events]==['gpu','cpu']
    state=p.ledger(t.context);assert len(state['attempts'])==7 and state['attempts'][:6]==t.snapshot['attempts']
    assert json.loads(t.registry.read_bytes())['latest']['updates']==725
    t.target.updates=2520;done=p.execute(True)
    assert done['state']=='completed' and done['handoff']['durable_checkpoint']['committed_exposures']==39920
    assert done['handoff']['DEV_started'] is False and done['handoff']['performance_qualified'] is False
    state=p.ledger(t.context);assert len(state['attempts'])==8 and state['attempts'][:6]==t.snapshot['attempts']
    assert c.fingerprint(t.context['registration'])==registration and all(r['elapsed_wall_seconds']>0 for r in state['attempts'][6:])
    assert t.events==[('gpu',675,725),('cpu',675,725),('gpu',725,2520),('cpu',725,2520)]
    before=(p.ROOT/'run.json').read_bytes();assert p.execute(True)['state']=='already_completed'
    assert (p.ROOT/'run.json').read_bytes()==before and t.held==[]


def test_crash_after_report_and_row_before_CAS_reconciles_once_without_GPU_or_double_cost(controller,monkeypatch):
    t=controller;p=t.p;original=backend.compare_exchange
    def crash(root,pin,value,**kwargs):
        if value['active'] is None:raise OSError('explicit_fixture_interrupted_before_CAS')
        return original(root,pin,value,**kwargs)
    monkeypatch.setattr(backend,'compare_exchange',crash)
    with pytest.raises(OSError):p.execute(False)
    state=p.ledger(t.context);assert len(state['attempts'])==7 and json.loads(t.registry.read_bytes())['active'] is not None
    before=(p.ROOT/'run.json').read_bytes();calls=list(t.events)
    monkeypatch.setattr(backend,'compare_exchange',original)
    with t.context['migration'].same_lab_run_lock(),t.context['support'].execution_lock():
        assert p.reconcile_backend_completion(t.context,state,t.access) is True
        assert p.reconcile_backend_completion(t.context,state,t.access) is False
    assert json.loads(t.registry.read_bytes())['latest']['updates']==725 and json.loads(t.registry.read_bytes())['active'] is None
    assert (p.ROOT/'run.json').read_bytes()==before and t.events==calls


@pytest.mark.parametrize('failure',['known_cleanup','unknown_cleanup'])
def test_new_failure_preserves_cost_and_unknown_owner_and_never_retries(controller,failure):
    t=controller;t.target.fail=failure;p=t.p
    result=p.execute(True);assert result['state']=='blocked' and len(t.events)==1
    state=json.loads((p.ROOT/'run.json').read_bytes());assert len(state['attempts'])==7 and state['attempts'][:6]==t.snapshot['attempts']
    assert state['attempts'][-1]['elapsed_wall_seconds']>0
    tip=json.loads(t.registry.read_bytes());assert tip['latest']['updates']==675
    assert (tip['active'] is not None)==(failure=='unknown_cleanup')
    with pytest.raises(ValueError):p.execute(True)
    assert len(t.events)==1 and t.held==[]


@pytest.mark.parametrize('change',[None,'old_cost','pilot_cost','cpu_raw','policy_claim','not_advancing'])
def test_actual_pilot_consumer_uses_frozen_classify_and_immutable_snapshot_never_live_V6_ledger(tmp_path,monkeypatch,change):
    f=prior.completed_pilot.__wrapped__(tmp_path,monkeypatch);monkeypatch.setattr(c,'PROJECT',tmp_path)
    old_state=json.loads((PROJECT/c.STOP_RECOVERY['original_ledger']['path']).read_bytes())
    activation={'purpose':'explicit_fixture_V6_activation'};qa=tmp_path/'qa-output/dfine-windows-training-v6';qa.mkdir(parents=True)
    r=f.report;r.update(training_activation_provenance=activation,initial_resume=f.initial,elapsed_wall_seconds=12.5)
    proof=v6.classify(r,registration_value=f.registration,initial_resume=f.initial,io=io)
    r.update(qualification=proof,state=proof['state'])
    for role in ('gpu','audit'):
        stage=r[role+'_stage'];path=qa/(stage['job_id']+'.json');raw=c.canonical({**stage,'training_activation_provenance':activation});path.write_bytes(raw)
        r[role+'_report']={'path':str(path),'sha256':c.digest(raw)}
    path=qa/'explicit-qualified-pilot.json'
    if change=='not_advancing':r['qualification']['durable_checkpoint']['updates']=650
    path.write_bytes(c.canonical(r));report_pin={'path':str(path.relative_to(tmp_path)),'sha256':c.digest(path.read_bytes())}
    snapshot=deepcopy(old_state);snapshot.update(state='paused',active_job_id=None,active_stage_job_id=None,active_stage_role=None)
    snapshot['attempts'].append({'report':{'path':str(path),'sha256':report_pin['sha256']},'state':r['state'],
        'elapsed_wall_seconds':0 if change=='pilot_cost' else 12.5})
    snapshot['source_recoveries'].append(deepcopy(r['checkpoint_recovery']))
    if change=='old_cost':snapshot['attempts'][0]['elapsed_wall_seconds']=0
    folder=tmp_path/'qa-output/dfine-windows-training-v7';folder.mkdir();snap_path=folder/'six-row.json';snap_path.write_bytes(c.canonical(snapshot))
    policy={'purpose':'root_reviewed_v6_pilot_for_normal_continuation_v7','pilot_report':report_pin,
        'normal_policy':c.NORMAL_POLICY,'memory_floor_reduced':False,'whole_training_safety_qualified':change=='policy_claim'}
    policy_path=folder/'policy-review.json';policy_path.write_bytes(c.canonical(policy))
    registration={'pilot_predecessor':{'report':report_pin,'ledger_snapshot':{'path':str(snap_path.relative_to(tmp_path)),
        'sha256':c.digest(snap_path.read_bytes())}},'root_policy_review':{'path':str(policy_path.relative_to(tmp_path)),
        'sha256':c.digest(policy_path.read_bytes())}}
    if change=='cpu_raw':Path(r['audit_report']['path']).write_bytes(b'{}')
    context={'mc':mc,'historical_prefix':old_state,'registration':f.registration,'io':io,
        'checkpoint_recovery':{'proof':{'durable_checkpoint':f.initial}}}
    def forbidden(*a,**k):pytest.fail('must not consult the mutable V6 live ledger')
    previous=SimpleNamespace(c=v6,QA=qa,unchanged=lambda context:None,ledger=forbidden,
        checkpoint_recovery_link=lambda ctx:deepcopy(r['checkpoint_recovery']))
    fixed_activation=SimpleNamespace(prepare=lambda:context,core_parent=lambda:previous,
        activation_provenance=lambda parent:activation,validate_success=forbidden)
    monkeypatch.setattr(c,'load',lambda *a,**k:fixed_activation)
    if change is None:
        value=c.pilot_predecessor(registration)
        assert value['proof']['durable_checkpoint']['updates']==700 and len(value['snapshot']['attempts'])==6
    else:
        with pytest.raises(ValueError):c.pilot_predecessor(registration)


@pytest.mark.parametrize('change',['old_row','old_cost','pilot_cost','active','blocked'])
def test_current_ledger_tamper_or_new_failure_never_rewinds_or_bypasses(controller,change):
    t=controller;p=t.p;state=json.loads((p.ROOT/'run.json').read_bytes())
    if change=='old_row':state['attempts'].pop(0)
    elif change=='old_cost':state['attempts'][0]['elapsed_wall_seconds']=0
    elif change=='pilot_cost':state['attempts'][5]['elapsed_wall_seconds']=0
    elif change=='active':state['active_job_id']=str(uuid4())
    else:state['state']='blocked'
    (p.ROOT/'run.json').write_bytes(c.canonical(state));before=(p.ROOT/'run.json').read_bytes()
    with pytest.raises(ValueError):p.execute(True)
    assert (p.ROOT/'run.json').read_bytes()==before and not t.events


def test_CAS_commit_then_lost_response_is_idempotent_without_row_rewrite(controller,monkeypatch):
    t=controller;p=t.p;original=backend.compare_exchange;lost={'done':False}
    def commit_then_lose(root,pin,value,**kwargs):
        result=original(root,pin,value,**kwargs)
        if value['active'] is None and not lost['done']:
            lost['done']=True;raise OSError('explicit_fixture_reply_lost_after_atomic_commit')
        return result
    monkeypatch.setattr(backend,'compare_exchange',commit_then_lose)
    with pytest.raises(OSError):p.execute(False)
    state=p.ledger(t.context);before=(p.ROOT/'run.json').read_bytes();calls=list(t.events)
    with t.context['migration'].same_lab_run_lock(),t.context['support'].execution_lock():
        assert p.reconcile_backend_completion(t.context,state,t.access) is False
    assert json.loads(t.registry.read_bytes())['latest']['updates']==725
    assert (p.ROOT/'run.json').read_bytes()==before and t.events==calls


def test_known_resource_wait_does_not_reserve_or_mutate_current_tip_or_history(controller,monkeypatch):
    t=controller;p=t.p;before=(p.ROOT/'run.json').read_bytes();tip=t.registry.read_bytes()
    monkeypatch.setattr(p,'prelaunch_admission',lambda _: {'admitted':False,'reason':'explicit_fake_temporary_headroom'})
    result=p.execute(True)
    assert result['state']=='waiting_resources' and result['training_attempt_reserved'] is False
    assert (p.ROOT/'run.json').read_bytes()==before and t.registry.read_bytes()==tip and not t.events


def test_other_or_unknown_active_owner_is_not_cleared_by_reconciliation(controller):
    t=controller;p=t.p;value=json.loads(t.registry.read_bytes())
    value.update(revision=1,previous_sha256='1'*64,active={'backend':'windows_cuda','attempt_id':str(uuid4()),
        'parent_source_sha256':'f'*64,'registration_sha256':'f'*64})
    t.registry.write_bytes(backend.canonical(value));before=t.registry.read_bytes()
    with pytest.raises(ValueError,match='unknown_active_owner_requires_audit'):p.execute(True)
    assert t.registry.read_bytes()==before and not t.events


def test_activation_provenance_reaches_core_prepare_and_only_own_report_writes(monkeypatch,tmp_path):
    activation=module('tools/run-dfine-windows-training-activated-v7.py','_v7_activation_data_boundary')
    expected={'purpose':'explicit_fixture_activation'};writes=[]
    p=SimpleNamespace(QA=tmp_path/'qa',prepare=lambda:{'explicit_fixture_context':True},
        write=lambda path,value,**kwargs:writes.append((path,value,kwargs)))
    def execute(continuous):
        assert continuous is True
        assert p.prepare()['training_activation_provenance']==expected
        p.write(p.QA/'stage.json',{'job_id':'explicit-fixture'},control='fixture')
        p.write(tmp_path/'run.json',{'state':'fixture'})
        return {'state':'explicit_fixture_only'}
    p.execute=execute;monkeypatch.setattr(activation,'core_parent',lambda:p)
    monkeypatch.setattr(activation,'activation_provenance',lambda p:deepcopy(expected))
    assert activation.execute(True)['state']=='explicit_fixture_only'
    assert writes[0][1]['training_activation_provenance']==expected and writes[0][2]=={'control':'fixture'}
    assert 'training_activation_provenance' not in writes[1][1]


def test_external_activation_replay_checks_current_qualified_row_and_both_stage_raw_pins(controller,monkeypatch):
    t=controller;p=t.p;done=p.execute(False)
    activation=module('tools/run-dfine-windows-training-activated-v7.py','_v7_external_activation_replay')
    monkeypatch.setattr(activation,'core_parent',lambda:p)
    monkeypatch.setattr(activation,'activation_provenance',lambda _:t.context['training_activation_provenance'])
    report=json.loads(Path(done['report']['path']).read_bytes())
    proof=activation.validate_success(report,context=t.context)
    assert proof['durable_checkpoint']['updates']==725 and proof['original_attempt_report']==done['report']
    Path(report['audit_report']['path']).write_bytes(b'{}')
    with pytest.raises(ValueError):activation.validate_success(report,context=t.context)


def test_real_registration_metadata_has_exact_sources_and_no_native_or_model_queries(monkeypatch):
    import builtins,ctypes,hashlib,subprocess
    original=builtins.__import__
    def guarded(name,*args,**kwargs):
        if name.split('.')[0] in ('torch','torchvision'):pytest.fail('registration review must not import models')
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    monkeypatch.setattr(ctypes,'WinDLL',lambda *a,**k:pytest.fail('registration review must not query native'))
    monkeypatch.setattr(subprocess,'run',lambda *a,**k:pytest.fail('registration review must not run native'))
    value=json.loads((PROJECT/'configs/dfine-windows-training-v7.json').read_bytes())
    for pin in value['sources'].values():assert hashlib.sha256((PROJECT/pin['path']).read_bytes()).hexdigest()==pin['sha256']
    if value['pilot_predecessor']['report'] is None:
        with pytest.raises(ValueError,match='pilot_predecessor_pending'):c.registration(value)
    else:
        assert c.registration(value)==value
        activation=module('tools/run-dfine-windows-training-activated-v7.py','_v7_real_registered_metadata')
        original_open=Path.open
        def no_payload(path,*args,**kwargs):
            if path.suffix.lower()=='.pth':pytest.fail('metadata preparation must not read checkpoints')
            return original_open(path,*args,**kwargs)
        monkeypatch.setattr(Path,'open',no_payload)
        context=activation.prepare();state=activation.core_parent().ledger(context)
        assert context['pilot_predecessor']['proof']['durable_checkpoint']['updates']==700
        assert len(state['attempts'])==6 and all(state.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role'))
    previous=json.loads((PROJECT/'configs/dfine-windows-training-v6.json').read_bytes())
    for pin in previous['sources'].values():assert hashlib.sha256((PROJECT/pin['path']).read_bytes()).hexdigest()==pin['sha256']
