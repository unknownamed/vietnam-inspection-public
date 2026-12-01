"""Explicit fake stages/telemetry and temporary ledgers; no native/model calls."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import ast
import json
import pytest

from mnc_harness import dfine_windows_training_contract_v8 as c
from mnc_harness import dfine_windows_training_contract_v6 as v6
from mnc_harness import dfine_windows_local_pilot as pilot,dfine_backend_owner as backend
from mnc_harness import dfine_windows_training_io as io,dfine_windows_checkpoint_migration_v5 as mc
from test_dfine_windows_training import module
import test_dfine_windows_training_v6 as prior
import test_dfine_windows_training_v4 as old

PROJECT=Path(__file__).resolve().parents[1]
def parent():return module('tools/run-dfine-windows-training-v8.py','_explicit_v8_parent')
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
    reg.update(purpose='reviewed_windows_same_run_normal_continuation_v8',normal_policy=deepcopy(c.NORMAL_POLICY),
        pilot_predecessor={'activation':{'path':c.PILOT_ACTIVATION[0],'sha256':c.PILOT_ACTIVATION[1]},
            'report':{'path':'qa-output/dfine-windows-training-v6/explicit-qualified-pilot.json','sha256':'6'*64},
            'ledger_snapshot':{'path':'qa-output/dfine-windows-training-v7/explicit-six-row-snapshot.json','sha256':'6'*64}},
        startup_gap_recovery=deepcopy(c.STARTUP_GAP_RECOVERY),root_policy_review={'path':'qa-output/dfine-windows-training-v7/explicit-policy-review.json','sha256':'6'*64})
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
    gpu['suspended_setup']={'purpose':'fresh_gpu_baseline_after_suspended_source_setup_v1',
        'heavy_source_revalidation_completed_monotonic':gpu['baseline_snapshots']['first']['observed_monotonic'],
        'resume_requested_monotonic':gpu['baseline_snapshots']['second']['observed_monotonic'],
        'resume_completed_monotonic':gpu['baseline_snapshots']['second']['observed_monotonic'],
        'child_suspended_through_source_revalidation':True,'native_controls_verified_before_gpu_baseline':True,
        'telemetry_reset_after_resume':False}
    report['startup_gap_recovery']=c.startup_recovery_link(reg)
    def resign():
        report['source_registration_sha256']=c.fingerprint(reg)
        for stage in (report['gpu_stage'],report['audit_stage']):old.decorate(stage,reg,f.root)
    resign()
    return SimpleNamespace(report=report,registration=reg,initial=initial,root=f.root,resign=resign)

@pytest.fixture
def controller(normal,tmp_path,monkeypatch):
    f=normal;p=parent();p.PROJECT=tmp_path;p.ROOT=f.root;p.QA=tmp_path/'qa';p.QA.mkdir()
    old_state=json.loads((PROJECT/c.STOP_RECOVERY['original_ledger']['path']).read_bytes())
    snapshot=deepcopy(old_state);snapshot.update(state='paused',active_job_id=None,active_stage_job_id=None,active_stage_role=None)
    predecessor_pin=deepcopy(f.report['initial_qualified_report'])
    snapshot['attempts'].append({'report':predecessor_pin,'state':'windows_training_chunk_paused','elapsed_wall_seconds':12.5})
    snapshot['source_recoveries'].append(deepcopy(f.report['checkpoint_recovery']))
    pilot_snapshot=deepcopy(snapshot)
    snapshot['attempts'].append({'report':{'path':'explicit-original-v7-failure','sha256':'8'*64},'state':'not_qualified','elapsed_wall_seconds':12.281})
    snapshot['state']='blocked'
    snapshot_raw=c.canonical(snapshot);
    record=deepcopy(c.STARTUP_GAP_RECOVERY);record['ledger_snapshot']['sha256']=c.digest(snapshot_raw)
    monkeypatch.setattr(c,'STARTUP_GAP_RECOVERY',record)
    f.registration['startup_gap_recovery']=deepcopy(record)
    f.report['startup_gap_recovery']=c.startup_recovery_link(f.registration)
    f.resign();(p.ROOT/'run.json').write_bytes(snapshot_raw)
    held=[];events=[]
    @contextmanager
    def lock(name):
        held.append(name)
        try:yield
        finally:assert held.pop()==name
    context={'historical_prefix':old_state,'registration':f.registration,'mc':mc,'io':io,'pilot':pilot,'backend_owner':backend,
        'startup_gap_recovery':{'snapshot':snapshot},
        'pilot_predecessor':{'snapshot':pilot_snapshot,'snapshot_pin':{'path':'explicit-snapshot.json','sha256':c.digest(snapshot_raw)},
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
        state=json.loads((p.ROOT/'run.json').read_bytes());assert state['attempts'][:7]==snapshot['attempts']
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



def test_default_closed_and_math_native_io_policy_unchanged():
    p=parent();assert p.REGISTRATION_SHA is None and p.main([])==0
    with pytest.raises(ValueError,match='unregistered'):p.prepare()
    def defs(path):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse((PROJECT/path).read_bytes()).body
        if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    a=defs('mnc_harness/dfine_windows_training_contract_v7.py');b=defs('mnc_harness/dfine_windows_training_contract_v8.py')
    for name in ('native','snapshot','checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication','validate_stage_publication'):
        assert a[name]==b[name],name
    from mnc_harness import dfine_windows_training_contract_v7 as v7
    assert c.NORMAL_POLICY==v7.NORMAL_POLICY and c.LIMITS==v7.LIMITS and c.A5_SHA==v7.A5_SHA
    # Worker is only the explicitly new contract bootstrap path/name.
    a=(PROJECT/'mnc_harness/adapters/dfine_windows_training_worker_v7.py').read_text(encoding='utf-8')
    b=(PROJECT/c.SOURCES['worker']).read_text(encoding='utf-8')
    assert a.replace('contract_v7','contract_v8').replace('worker_v7','worker_v8')==b


@pytest.mark.parametrize('change',[None,'before_setup','baseline_after_resume','late_resume','not_suspended','native_unknown','reset','missing_link'])
def test_qualification_keeps_temporal_and_exact_recovery_scope(normal,change):
    f=normal;r=f.report;setup=r['gpu_stage']['suspended_setup'];first=r['gpu_stage']['baseline_snapshots']['first']['observed_monotonic']
    if change=='before_setup':setup['heavy_source_revalidation_completed_monotonic']=first+1
    elif change=='baseline_after_resume':setup['resume_requested_monotonic']=first-1
    elif change=='late_resume':setup['resume_completed_monotonic']=first+5.001
    elif change=='not_suspended':setup['child_suspended_through_source_revalidation']=False
    elif change=='native_unknown':setup['native_controls_verified_before_gpu_baseline']=None
    elif change=='reset':setup['telemetry_reset_after_resume']=True
    elif change=='missing_link':r.pop('startup_gap_recovery')
    f.resign()
    if change is None:assert c.classify(r,registration_value=f.registration,initial_resume=f.initial,io=io)['durable_checkpoint']['updates']==725
    else:
        with pytest.raises(ValueError):c.classify(r,registration_value=f.registration,initial_resume=f.initial,io=io)


def test_original_failed_seven_costs_retained_and_one_registration_restarts_to_completion(controller):
    t=controller;p=t.p;before=deepcopy(t.snapshot)
    assert p.ledger(t.context)==before
    first=p.execute(False);assert first['state']=='paused';state=p.ledger(t.context)
    assert len(state['attempts'])==8 and state['attempts'][:7]==before['attempts']
    assert state['source_recoveries']==[*before['source_recoveries'],c.startup_recovery_link(t.context['registration'])]
    t.target.updates=2520;done=p.execute(True)
    assert done['state']=='completed' and done['handoff']['durable_checkpoint']['committed_exposures']==39920
    state=p.ledger(t.context);assert len(state['attempts'])==9 and state['attempts'][:7]==before['attempts']
    assert state['source_recoveries']==[*before['source_recoveries'],c.startup_recovery_link(t.context['registration'])]
    assert p.execute(True)['state']=='already_completed'


@pytest.mark.parametrize('change',['old_cost','old_row','active','second_failure'])
def test_no_general_blocked_bypass_or_history_reset(controller,change):
    t=controller;p=t.p;path=p.ROOT/'run.json';state=json.loads(path.read_bytes())
    if change=='old_cost':state['attempts'][6]['elapsed_wall_seconds']=0
    elif change=='old_row':state['attempts'].pop(0)
    elif change=='active':state['active_job_id']=str(uuid4())
    else:
        t.target.fail='known_cleanup';assert p.execute(True)['state']=='blocked';state=json.loads(path.read_bytes())
    path.write_bytes(c.canonical(state));before=path.read_bytes();calls=list(t.events)
    with pytest.raises(ValueError):p.execute(True)
    assert path.read_bytes()==before and t.events==calls


@pytest.mark.parametrize('lost_after_commit',[False,True])
def test_qualified_report_CAS_crash_recovers_exactly_once_without_cost_or_ML_duplication(controller,monkeypatch,lost_after_commit):
    t=controller;p=t.p;original=backend.compare_exchange;lost=False
    def crash(root,pin,value,**kwargs):
        nonlocal lost
        if value['active'] is None and not lost:
            lost=True
            if lost_after_commit:original(root,pin,value,**kwargs)
            raise OSError('explicit response lost')
        return original(root,pin,value,**kwargs)
    monkeypatch.setattr(backend,'compare_exchange',crash)
    with pytest.raises(OSError):p.execute(False)
    state=p.ledger(t.context);raw=(p.ROOT/'run.json').read_bytes();calls=list(t.events)
    monkeypatch.setattr(backend,'compare_exchange',original)
    with t.context['migration'].same_lab_run_lock(),t.context['support'].execution_lock():
        assert p.reconcile_backend_completion(t.context,state,t.access) is (not lost_after_commit)
        assert p.reconcile_backend_completion(t.context,state,t.access) is False
    assert (p.ROOT/'run.json').read_bytes()==raw and t.events==calls


def test_unknown_new_cleanup_keeps_backend_owner_and_blocks_retry(controller):
    t=controller;t.target.fail='unknown_cleanup';assert t.p.execute(True)['state']=='blocked'
    assert json.loads(t.registry.read_bytes())['active'] is not None
    assert json.loads(t.registry.read_bytes())['latest']['updates']==675
    with pytest.raises(ValueError):t.p.execute(True)


def test_resource_wait_does_not_commit_recovery_link_or_reserve(controller,monkeypatch):
    t=controller;p=t.p;before=(p.ROOT/'run.json').read_bytes();reg=t.registry.read_bytes()
    monkeypatch.setattr(p,'prelaunch_admission',lambda ctx:{'admitted':False,'reason':'explicit_fixture_low'})
    assert p.execute(True)['state']=='waiting_resources'
    assert (p.ROOT/'run.json').read_bytes()==before and t.registry.read_bytes()==reg and not t.events


@pytest.mark.parametrize('kind',['slow_suspended_setup','slow_after_resume','pressure','unknown'])
def test_real_stage_slow_suspended_preflight_and_live_gap_are_separate(tmp_path,monkeypatch,kind):
    from mnc_harness import process_runner,local_gpu_job,dfine_windows_control_publish as publisher
    from test_dfine_windows_training_v4_parent_peer import api_fixture,SID
    p=parent();p.ROOT=tmp_path/'jobs';p.QA=tmp_path/'qa';p.ROOT.mkdir();p.QA.mkdir()
    events=[];api=api_fixture(events);clock=SimpleNamespace(now=100.,resumed=False)
    monkeypatch.setattr(p.time,'monotonic',lambda:clock.now)
    monkeypatch.setattr(p.time,'sleep',lambda seconds:setattr(clock,'now',clock.now+seconds))
    def slow_preflight(context):
        assert clock.resumed is False
        events.append(('slow_preflight',clock.now));clock.now+=6.25
    monkeypatch.setattr(p,'unchanged',slow_preflight)
    guard=module(c.SOURCES['parent_guard'],'_v6_fake_actual_sampler');identity=local_gpu_job.OwnedJobMember(102,202,SID)
    class FakeJob:
        def __init__(self):
            self.job=900;self.process=102;self.api=api;self.polls=0;self.evidence={'pid':102,'owner_sid':SID,'process_created_filetime':202,
                'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,args,env,cwd,memory):self.cwd=cwd;assert memory==12288
        def resume(self):events.append('resume');clock.resumed=True
        def poll(self):
            self.polls+=1
            if kind=='slow_after_resume' and self.polls==1:clock.now+=6.25
            return None if self.polls==1 else 75
        def cleanup(self):events.append('cleanup');self.job=0;return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',FakeJob)
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda child:(identity,))
    monkeypatch.setattr(local_gpu_job,'job_pids',lambda child:(102,))
    support=module('tools/run-patchcore-local-feature-smoke-v3.py','_v6_real_parser_fake_query');count=0
    def snapshot():
        nonlocal count
        count+=1
        if kind=='unknown' and count==3:raise ValueError('local_smoke_gpu_telemetry_unavailable')
        return {'gpu_uuid':c.GPU,'total_mib':12282,'free_mib':4000 if kind=='pressure' and count==3 else 10039,
            'process_ids':[] if count<=2 else [9000],
            'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
            'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':p.time.monotonic()}
    support.snapshot=snapshot;support.environment=lambda cwd:{'CUDA_VISIBLE_DEVICES':c.GPU}
    support.own_controls=lambda child:{'cpu_count':4,'cpu_affinity_mask':15,'priority_class_value':0x4000,'priority_class':'BELOW_NORMAL'}
    monkeypatch.setattr(pilot,'query_display_health',lambda:{'state':'explicit_fake_unknown','display_stability_verified':False})
    runtime=SimpleNamespace(verify_base_python=lambda:{'path':str(Path(p.sys._base_executable).resolve())},
        host_resources=lambda cwd:{'available_ram_bytes':24*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':p.time.monotonic()},
        check_host=lambda *a,**kw:None)
    context={'registration':{'sources':{key:{'path':path,'sha256':'a'*64} for key,path in c.SOURCES.items()}},
        'runtime':runtime,'support':support,'mc':mc,'binding':{},'assets_code_pins':{},'train_raw':b'{}','settings_raw':b'{}',
        'fit_receipt_raw':b'{}','parent_guard':guard,'control_publisher':publisher,'pilot':pilot}
    value,pin=p.own_stage(context,{'role':'train_gpu'},gpu=True,job_id=str(uuid4()))
    assert value['cleanup_verified'] is value['gpu_cleanup_verified'] is True and value['remaining_processes']==0
    assert events.index('resume')<events.index('cleanup') and json.loads(Path(pin['path']).read_bytes())==value
    assert value['local_pilot_telemetry']['actual_snapshot_count']>=3
    setup=value['suspended_setup'];first=value['baseline_snapshots']['first']
    assert setup['heavy_source_revalidation_completed_monotonic']>=112.5
    assert first['observed_monotonic']>=setup['heavy_source_revalidation_completed_monotonic']
    assert setup['resume_requested_monotonic']>=value['baseline_snapshots']['second']['observed_monotonic']
    assert setup['native_controls_verified_before_gpu_baseline'] is True and setup['telemetry_reset_after_resume'] is False
    if kind=='slow_suspended_setup':
        assert value.get('error_type') is None and value['exit_code']==75
        assert value['local_pilot_telemetry']['new_unowned_pid_inventory']['first_pids']==[9000]
        assert value.get('result.json') is None  # Fake Job grants no model qualification.
    elif kind=='slow_after_resume':
        assert value['error_type']=='ValueError' and value.get('exit_code') is None
        assert value['parent_guard']['final_freshness_checked'] is False
        assert value['local_pilot_telemetry']['maximum_observed_gap_seconds']>5
    else:
        failure=value['resource_observation_failure']
        assert failure['phase']==('snapshot_call' if kind=='unknown' else 'resource_policy_check')
        assert failure['snapshot_requeried'] is False and failure['resource_policy_changed'] is True
        assert value['error_code']==('local_smoke_gpu_telemetry_unavailable' if kind=='unknown' else 'dfine_windows_train_pilot_live_gpu_floor_low')




def test_real_registered_prepare_immutable_failure_replay_and_history_are_metadata_only(monkeypatch):
    import builtins,ctypes,subprocess,socket
    original=builtins.__import__;opened=Path.open
    def guarded(name,*args,**kwargs):
        if name.split('.')[0] in ('torch','torchvision'):pytest.fail('must not import models')
        return original(name,*args,**kwargs)
    def safe_open(path,*args,**kwargs):
        if path.suffix.lower()=='.pth':pytest.fail('metadata must not read checkpoint')
        if path.name=='dfine-backend-owner-v1.json':pytest.fail('metadata must not query actual registry')
        mode=args[0] if args else kwargs.get('mode','r')
        if any(k in mode for k in ('w','a','x','+')):pytest.fail('metadata must not write')
        return opened(path,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded);monkeypatch.setattr(Path,'open',safe_open)
    monkeypatch.setattr(ctypes,'WinDLL',lambda *a,**k:pytest.fail('must not query native'))
    monkeypatch.setattr(subprocess,'run',lambda *a,**k:pytest.fail('must not run processes'))
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('must not connect'))
    path=PROJECT/'runtime/dfine-windows-training-v2/run.json';before=path.read_bytes()
    a=module('tools/run-dfine-windows-training-activated-v8.py','_registered_v8_metadata')
    ctx=a.prepare();p=a.core_parent();p.unchanged(ctx);state=p.ledger(ctx)
    assert len(state['attempts'])==7 and state['state']=='blocked'
    assert ctx['startup_gap_recovery']['original_attempt_qualified'] is False
    assert ctx['startup_gap_recovery']['gpu_used_before_failure_proven'] is None
    assert ctx['pilot_predecessor']['proof']['durable_checkpoint']['updates']==700
    assert path.read_bytes()==before
