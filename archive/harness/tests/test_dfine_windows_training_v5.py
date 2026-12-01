"""Explicit fake resources/stages; no model, GPU, process or network calls."""
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import ast
import json
import pytest

from mnc_harness import dfine_windows_training_contract_v5 as c
from mnc_harness import dfine_windows_training_io as io
from mnc_harness import dfine_windows_checkpoint_migration_v5 as mc
from test_dfine_windows_training import module
from test_dfine_windows_training import capability_report as original_capability
import test_dfine_windows_training_v4 as old

PROJECT=Path(__file__).resolve().parents[1]


def parent():return module('tools/run-dfine-windows-training-v5.py','_v5_pure_parent')


def test_inert_registration_before_outputs(tmp_path,monkeypatch,capsys):
    p=parent();a=module('tools/run-dfine-windows-training-activated-v5.py','_v5_closed_activation')
    monkeypatch.setattr(p,'ROOT',tmp_path/'root');monkeypatch.setattr(p,'QA',tmp_path/'qa')
    assert p.REGISTRATION_SHA is None and c.sha(a.REGISTRATION_SHA)
    monkeypatch.setattr(a,'REGISTRATION_SHA',None)
    assert p.main([])==a.main([])==0 and p.main(['--execute'])==a.main(['--execute'])==2
    assert not list(tmp_path.iterdir())


@pytest.fixture
def resources(monkeypatch):
    p=parent();clock=SimpleNamespace(value=10.)
    clock.monotonic=lambda:clock.value
    clock.sleep=lambda seconds:setattr(clock,'value',clock.value+seconds)
    p.time=clock
    runtime=module(c.RUNTIME_SOURCE,'_v5_pure_host_policy');runtime.time=clock
    support=module('tools/run-patchcore-local-feature-smoke-v3.py','_v5_pure_unchanged_gpu_policy');support.time=clock
    state={'free_mib':11000,'pids':[99],'host':24*1024**3,'disk':32*1024**3,'calls':0}
    def snapshot():
        state['calls']+=1
        return {'gpu_uuid':c.GPU,'total_mib':12282,'free_mib':state['free_mib'],'process_ids':list(state['pids']),
            'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
            'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':clock.value}
    support.snapshot=snapshot
    runtime.host_resources=lambda cwd:{'available_ram_bytes':state['host'],'disk_free_bytes':state['disk'],'observed_monotonic':clock.value}
    return p,state,{'runtime':runtime,'support':support}


@pytest.mark.parametrize('change',['none','vram','host','disk','changed_baseline','unknown_snapshot'])
def test_known_prelaunch_shortage_waits_without_child_or_attempt_and_unknown_holds(resources,change):
    p,state,context=resources
    if change=='vram':state['free_mib']=10053
    elif change=='host':state['host']=15*1024**3
    elif change=='disk':state['disk']=15*1024**3
    elif change=='changed_baseline':
        original=context['support'].snapshot
        def changed():
            value=original()
            if state['calls']==2:value['process_ids']=[99,100]
            return value
        context['support'].snapshot=changed
    elif change=='unknown_snapshot':context['support'].snapshot=lambda:{'free_mib':11000}
    if change=='unknown_snapshot':
        with pytest.raises(ValueError,match='unknown'):p.prelaunch_admission(context)
    else:
        value=p.prelaunch_admission(context)
        assert value['admitted'] is (change=='none')
        assert value['model_execution_attempted'] is value['gpu_context_created'] is value['training_attempt_reserved'] is False
        assert value['policy_changed'] is False


def fake_context(p,tmp_path,monkeypatch):
    original=json.loads((PROJECT/c.STOP_RECOVERY['original_ledger']['path']).read_bytes())
    p.ROOT=tmp_path/'runtime';p.QA=tmp_path/'qa';p.ROOT.mkdir();p.QA.mkdir()
    (p.ROOT/'run.json').write_bytes(c.canonical(original))
    stop=deepcopy(c.STOP_RECOVERY);stop['original_ledger']={'path':'unused','sha256':c.fingerprint(original)}
    monkeypatch.setattr(c,'STOP_RECOVERY',stop)
    reg={'checkpoint_recovery':{'sources':{'explicit_fixture':True},'report':{'path':'fixture-cpu.json','sha256':'a'*64}}}
    context={'historical_prefix':original,'registration':reg,'mc':mc,'io':io,
        'checkpoint_recovery':{'report':reg['checkpoint_recovery']['report'],'proof':{'cpu_report':{'path':'cpu-stage.json','sha256':'b'*64},
            'cpu_cost':100.,'durable_checkpoint':{'updates':650,'committed_exposures':10300,'cursor':{'epoch':10,'index':320}}}},
        'migration':SimpleNamespace(same_lab_run_lock=nullcontext),'support':SimpleNamespace(execution_lock=nullcontext)}
    return context,original


def test_waiting_execute_preserves_five_cost_rows_and_all_claims(tmp_path,monkeypatch,resources):
    p,_,resource_context=resources;context,original=fake_context(p,tmp_path,monkeypatch)
    context.update(resource_context);context['support'].execution_lock=nullcontext
    resource_context['support'].snapshot=lambda:{'gpu_uuid':c.GPU,'total_mib':12282,'free_mib':10053,'process_ids':[99],
        'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
        'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':p.time.value}
    monkeypatch.setattr(p,'prepare',lambda:context);monkeypatch.setattr(p,'unchanged',lambda _:None)
    monkeypatch.setattr(p,'own_stage',lambda *a,**k:pytest.fail('waiting resources must not reserve or launch a child'))
    before=(p.ROOT/'run.json').read_bytes();value=p.execute(True)
    assert value['state']=='waiting_resources' and value['new_execution'] is False
    assert (p.ROOT/'run.json').read_bytes()==before
    assert len(json.loads(before)['attempts'])==5 and not list(p.ROOT.glob('*claim*'))
    assert all('attempt' not in path.name for path in p.QA.iterdir())


@pytest.mark.parametrize('change',['cost','remove_row','anchor','capability','active','new_blocked','link_cost'])
def test_same_five_row_history_or_new_failure_cannot_be_reset(tmp_path,monkeypatch,change):
    p=parent();context,original=fake_context(p,tmp_path,monkeypatch);value=deepcopy(original)
    if change=='cost':value['attempts'][4]['elapsed_wall_seconds']=0
    elif change=='remove_row':value['attempts'].pop(0)
    elif change=='anchor':value['anchor']['runtime_manifest_sha256']='f'*64
    elif change=='capability':value['capability_report']=None
    elif change=='active':value['active_stage_job_id']='explicit-active-fixture'
    else:
        value['source_recoveries'].append(p.checkpoint_recovery_link(context))
        value['attempts'].append({'report':{'path':'fixture-new-failure.json','sha256':'c'*64},'state':'not_qualified','elapsed_wall_seconds':3.})
        if change=='link_cost':value['state']='paused';value['source_recoveries'][-1]['cpu_cost']=0
    (p.ROOT/'run.json').write_bytes(c.canonical(value));before=(p.ROOT/'run.json').read_bytes()
    with pytest.raises(ValueError):p.ledger(context)
    assert (p.ROOT/'run.json').read_bytes()==before


def test_historical_five_row_replay_is_read_only_and_uses_actual_v4_sources():
    p=parent();path=PROJECT/c.STOP_RECOVERY['original_ledger']['path'];before=path.read_bytes()
    value=p.historical_prefix({'mc':mc})
    assert value==json.loads(before) and len(value['attempts'])==5
    assert value['attempts'][2]['state']=='windows_resume_capability_and_cleanup_verified'
    assert value['attempts'][3]['state']=='windows_training_chunk_paused' and path.read_bytes()==before


def test_worker_model_io_and_local_resource_profile_unchanged():
    original=ast.parse((PROJECT/'mnc_harness/adapters/dfine_windows_training_worker_v4.py').read_bytes())
    successor=ast.parse((PROJECT/c.SOURCES['worker']).read_bytes())
    # Only the registered source filenames differ in the unchanged worker body.
    for tree in (original,successor):
        for node in ast.walk(tree):
            if isinstance(node,ast.Constant) and type(node.value) is str:node.value=node.value.replace('_v4.py','_v5.py')
    assert ast.dump(original,include_attributes=False)==ast.dump(successor,include_attributes=False)
    assert c.LIMITS==old.c.LIMITS and c.RUNTIME_SOURCE_SHA==old.c.RUNTIME_SOURCE_SHA
    assert c.FIXED_CONTROL_SOURCES==old.c.FIXED_CONTROL_SOURCES and c.A5_SHA==old.c.A5_SHA


@pytest.fixture
def normal_checkpoint(tmp_path,monkeypatch):
    value=original_capability.__wrapped__()
    def advance(v):
        if type(v) is dict:
            if v=={'epoch':7,'index':144}:return {'epoch':10,'index':320}
            if v=={'epoch':7,'index':160}:return {'epoch':11,'index':112}
            return {k:(650 if k=='updates' and x==450 else 700 if k=='updates' and x==451 else
                10300 if k=='committed_exposures' and x==7130 else 11090 if k=='committed_exposures' and x==7146 else advance(x))
                for k,x in v.items()}
        if type(v) is list:return [advance(x) for x in v]
        if type(v) is str:return v.replace('checkpoint-u00000451-','checkpoint-u00000700-')
        return v
    value.report=advance(value.report);value.initial=advance(value.initial)
    monkeypatch.setattr(c,'RESOURCE_OBSERVATION_SHA','b'*64)
    recovery_sources={role:(path,'c'*64) for role,(path,_) in c.RECOVERY_SOURCES.items()}
    monkeypatch.setattr(c,'RECOVERY_SOURCES',recovery_sources)
    reg=value.registration
    reg.update(purpose='reviewed_windows_same_run_train_v5',limits=deepcopy(c.LIMITS),
        bootstrap_recovery=deepcopy(c.BOOTSTRAP_RECOVERY),memory_profile_recovery=deepcopy(c.MEMORY_PROFILE_RECOVERY),
        checkpoint_recovery={'sources':{k:{'path':path,'sha256':pin} for k,(path,pin) in recovery_sources.items()},
            'report':{'path':'qa-output/dfine-windows-checkpoint-recovery-v1/00000000-0000-4000-8000-11e594f48195-recovery.json','sha256':'d'*64}})
    reg['sources']={k:{'path':path,'sha256':c.FIXED_CONTROL_SOURCES.get(k,
        c.RUNTIME_SOURCE_SHA if k=='runtime' else c.DIAGNOSTICS_SHA if k=='diagnostics' else
        c.RESOURCE_OBSERVATION_SHA if k=='resource_observation' else 'a'*64)} for k,path in c.SOURCES.items()}
    reg['migration_activation']['path']=c.ACTIVATION
    reg['migration_registration']['path']='configs/dfine-windows-checkpoint-migration-v5.json'
    report=value.report;report['mode']='continue_training'
    leaf=report['gpu_stage']['result.json']['value'];leaf['stop_requested']='registered_chunk_deadline'
    root=tmp_path/'runtime/dfine-windows-training-v2';root.mkdir(parents=True)
    for stage in (report['gpu_stage'],report['audit_stage']):old.decorate(stage,reg,root)
    report.update(source_registration_sha256=c.fingerprint(reg),bootstrap_recovery=deepcopy(c.BOOTSTRAP_RECOVERY),
        memory_profile_recovery=deepcopy(c.MEMORY_PROFILE_RECOVERY),
        checkpoint_recovery={'purpose':'separately_audited_windows_stopped_checkpoint_continuation_v1',
            'predecessor':c.STOP_RECOVERY,'actual_recovery_report':reg['checkpoint_recovery']['report'],
            'recovery_sources':reg['checkpoint_recovery']['sources'],'original_training_attempt_qualified':False},
        prelaunch_resource_admission={'purpose':'read_only_windows_training_prelaunch_resource_admission_v1',
            'admitted':True,'policy_changed':False,'model_execution_attempted':False,'gpu_context_created':False,
            'training_attempt_reserved':False,'reason':None,'elapsed_wall_seconds':.1,
            'host':{'available_ram_bytes':24*1024**3,'disk_free_bytes':32*1024**3},
            'snapshots':[deepcopy(report['gpu_stage']['baseline_snapshots'][k]) for k in ('first','second')]})
    monkeypatch.setattr(c,'PROJECT',tmp_path)
    def load(path,pin,name):
        if Path(path).name=='dfine_windows_parent_guard.py':return old.GUARD
        if Path(path).name=='dfine_windows_checkpoint_migration_v5.py':return mc
        raise AssertionError('unexpected dependency in explicit Tensor fixture')
    monkeypatch.setattr(c,'load',load)
    value.root=root
    return value


@pytest.mark.parametrize('change',['none','pretend_capability','missing_recovery','weak_gpu_admission','missing_cpu','hidden_observation_failure'])
def test_normal_checkpoint_classification_keeps_full_v4_checks_plus_separate_recovery(normal_checkpoint,change):
    p=normal_checkpoint;report=p.report
    if change=='pretend_capability':report['mode']='resume_capability'
    elif change=='missing_recovery':report['checkpoint_recovery']={}
    elif change=='weak_gpu_admission':report['prelaunch_resource_admission']['snapshots'][0]['free_mib']=10053
    elif change=='missing_cpu':report['audit_stage']['result.json']=None
    elif change=='hidden_observation_failure':report['gpu_stage']['resource_observation_failure']={'explicit_fixture_failure':True}
    if change=='none':
        proof=c.classify(report,registration_value=p.registration,initial_resume=p.initial,io=io)
        assert proof['state']=='windows_training_chunk_paused' and proof['durable_checkpoint']['updates']==700
    else:
        with pytest.raises((ValueError,TypeError)):c.classify(report,registration_value=p.registration,initial_resume=p.initial,io=io)


def test_execute_continues_actual_audited650_normally_then_holds_new_failure_without_reset(normal_checkpoint,tmp_path,monkeypatch):
    fixture=normal_checkpoint;p=parent();original=json.loads((PROJECT/'qa-output/dfine-windows-training-v4-ef4be-pre-recovery-run.json').read_bytes())
    p.ROOT=fixture.root;p.QA=tmp_path/'qa';p.QA.mkdir();(p.ROOT/'run.json').write_bytes(c.canonical(original))
    stop=deepcopy(c.STOP_RECOVERY);stop['original_ledger']['sha256']=c.fingerprint(original);monkeypatch.setattr(c,'STOP_RECOVERY',stop)
    context={'historical_prefix':original,'registration':fixture.registration,'mc':mc,'io':io,
        'bootstrap_recovery':c.BOOTSTRAP_RECOVERY,'memory_profile_recovery':c.MEMORY_PROFILE_RECOVERY,
        'original_history':{'explicit_retained_fixture':True},
        'checkpoint_recovery':{'report':fixture.registration['checkpoint_recovery']['report'],
            'proof':{'cpu_report':{'path':'explicit-cpu-report.json','sha256':'f'*64},'cpu_cost':100.,'durable_checkpoint':fixture.initial}},
        'migration':SimpleNamespace(same_lab_run_lock=nullcontext),'support':SimpleNamespace(execution_lock=nullcontext)}
    monkeypatch.setattr(p,'prepare',lambda:context);monkeypatch.setattr(p,'unchanged',lambda _:None)
    monkeypatch.setattr(p,'prelaunch_admission',lambda _:deepcopy(fixture.report['prelaunch_resource_admission']))
    calls=[];gpu_id=None;inject_failure=False
    def stage(context,manifest,*,gpu,job_id):
        nonlocal gpu_id
        state=json.loads((p.ROOT/'run.json').read_bytes())
        assert state['attempts'][:5]==original['attempts'] and state['active_stage_job_id']==job_id
        value=deepcopy(fixture.report['gpu_stage' if gpu else 'audit_stage']);value['job_id']=job_id
        if gpu:
            gpu_id=job_id
            assert manifest['mode']=='continue_training' and manifest['resume']['updates']==(700 if inject_failure else 650)
        else:value['result.json']['value']['gpu_stage_job_id']=gpu_id
        old.decorate(value,fixture.registration,p.ROOT)
        if inject_failure:
            assert gpu
            value.update(error_type='ValueError',error_code='local_smoke_ours_yielded_for_new_gpu_client',
                resource_observation_failure={'phase':'resource_policy_check','explicit_fixture':True})
            value['result.json']=None
        path=p.QA/(job_id+'.json');p.write(path,value);value=json.loads(path.read_bytes())
        calls.append('gpu' if gpu else 'cpu')
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(p,'own_stage',stage)
    value=p.execute(False);state=json.loads((p.ROOT/'run.json').read_bytes())
    assert value['state']=='paused' and calls==['gpu','cpu']
    assert len(state['attempts'])==6 and state['attempts'][:5]==original['attempts']
    report=mc.parse(mc.bounded_raw(value['report']['path'],value['report']['sha256']))
    assert report['initial_resume']['updates']==650 and report['qualification']['durable_checkpoint']['updates']==700
    assert state['capability_report']==original['capability_report']
    assert state['source_recoveries']==[*original['source_recoveries'],p.checkpoint_recovery_link(context)]
    # A new imported controller replays the appended row instead of relying on
    # the original controller's in-memory state or an exact-five live ledger.
    fresh=parent();fresh.ROOT=p.ROOT;fresh.QA=p.QA
    assert fresh.ledger(context)==state
    inject_failure=True
    value=p.execute(False);before=(p.ROOT/'run.json').read_bytes();state=json.loads(before)
    assert value['state']=='blocked' and calls==['gpu','cpu','gpu'] and len(state['attempts'])==7
    assert state['attempts'][:5]==original['attempts'] and state['attempts'][-1]['elapsed_wall_seconds']>0
    with pytest.raises(ValueError,match='no_unchanged_retry'):p.execute(False)
    assert calls==['gpu','cpu','gpu'] and (p.ROOT/'run.json').read_bytes()==before


def test_real_owned_stage_retains_exact_resource_failure_before_cleanup(tmp_path,monkeypatch):
    from uuid import uuid4
    from mnc_harness import process_runner,local_gpu_job,dfine_windows_control_publish as publisher
    from mnc_harness import dfine_windows_resource_observation as observer
    from test_dfine_windows_training_v4_parent_peer import api_fixture,SID
    p=parent();p.ROOT=tmp_path/'jobs';p.QA=tmp_path/'qa';p.ROOT.mkdir();p.QA.mkdir()
    monkeypatch.setattr(p,'unchanged',lambda _:None);events=[];api=api_fixture(events)
    guard=module(c.SOURCES['parent_guard'],'_v5_fake_actual_sampler')
    identity=local_gpu_job.OwnedJobMember(102,202,SID)
    class FakeJob:
        def __init__(self):
            self.job=900;self.process=102;self.api=api;self.evidence={'pid':102,'owner_sid':SID,'process_created_filetime':202,
                'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,args,env,cwd,memory):self.cwd=cwd;assert memory==12288
        def resume(self):events.append('resume')
        def poll(self):return None
        def cleanup(self):events.append('cleanup');self.job=0;return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',FakeJob)
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda child:(identity,))
    monkeypatch.setattr(local_gpu_job,'job_pids',lambda child:(102,))
    support=module('tools/run-patchcore-local-feature-smoke-v3.py','_v5_fake_queries_real_policy');count=0
    def snapshot():
        nonlocal count
        count+=1
        return {'gpu_uuid':c.GPU,'total_mib':12282,'free_mib':11000,'process_ids':[] if count<=2 else [9000],
            'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
            'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':p.time.monotonic()}
    support.snapshot=snapshot;support.environment=lambda cwd:{'CUDA_VISIBLE_DEVICES':c.GPU}
    support.own_controls=lambda child:{'cpu_count':4,'cpu_affinity_mask':15,'priority_class_value':0x4000,'priority_class':'BELOW_NORMAL'}
    runtime=SimpleNamespace(verify_base_python=lambda:{'path':str(Path(p.sys._base_executable).resolve())},
        host_resources=lambda cwd:{'available_ram_bytes':24*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':p.time.monotonic()},
        check_host=lambda *a,**kw:None)
    context={'registration':{'sources':{key:{'path':path,'sha256':'a'*64} for key,path in c.SOURCES.items()}},
        'runtime':runtime,'support':support,'mc':mc,'binding':{},'assets_code_pins':{},'train_raw':b'{}','settings_raw':b'{}',
        'fit_receipt_raw':b'{}','parent_guard':guard,'control_publisher':publisher,'resource_observer':observer}
    value,pin=p.own_stage(context,{'role':'train_gpu'},gpu=True,job_id=str(uuid4()))
    assert value['error_code']=='local_smoke_ours_yielded_for_new_gpu_client'
    observation=value['resource_observation_failure']
    assert observation['phase']=='resource_policy_check' and observation['snapshot_requeried'] is False
    assert observation['exception']['error_code']==value['error_code']
    assert observation['failed_snapshot']['pid_inventory']['first_pids']==[9000]
    assert observation['original_exception_resource_observation']['new_gpu_pids']['first_pids']==[9000]
    assert value['cleanup_verified'] is value['gpu_cleanup_verified'] is True and value['remaining_processes']==0
    assert events.index('resume')<events.index('cleanup') and value['elapsed_wall_seconds']>0
    assert json.loads(Path(pin['path']).read_bytes())==value



def test_registered_actual_cpu650_metadata_replay_preserves_original_five_rows():
    a=module('tools/run-dfine-windows-training-activated-v5.py','_v5_registered_metadata_only')
    p=a.core_parent();before=(p.ROOT/'run.json').read_bytes()
    context=a.prepare();state=p.ledger(context)
    proof=context['checkpoint_recovery']['proof']
    assert proof['durable_checkpoint']['updates']==650 and proof['durable_checkpoint']['committed_exposures']==10300
    assert proof['durable_checkpoint']['cursor']=={'epoch':10,'index':320}
    assert proof['training_attempt_qualified'] is False and len(state['attempts'])==5
    assert (p.ROOT/'run.json').read_bytes()==before
