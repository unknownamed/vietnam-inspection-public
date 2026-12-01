"""Explicit fake resources/Job/checkpoints. No actual GPU/process/network call."""
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import ast
import json
import pytest

from mnc_harness import dfine_windows_training_contract_v6 as c
from mnc_harness import dfine_windows_local_pilot as pilot,dfine_backend_owner as backend
from mnc_harness import dfine_windows_training_io as io,dfine_windows_checkpoint_migration_v5 as mc
from test_dfine_windows_training import module
import test_dfine_windows_training_v5 as previous
import test_dfine_windows_training_v4 as old

PROJECT=Path(__file__).resolve().parents[1]


def parent():return module('tools/run-dfine-windows-training-v6.py','_explicit_v6_parent')


def test_default_inert_and_continuous_flag_closed_before_prepare(tmp_path,monkeypatch,capsys):
    p=parent();a=module('tools/run-dfine-windows-training-activated-v6.py','_explicit_v6_activation')
    p.ROOT=tmp_path/'root';p.QA=tmp_path/'qa'
    assert p.REGISTRATION_SHA is None
    assert p.main([])==a.main([])==0
    monkeypatch.setattr(p,'prepare',lambda:pytest.fail('continuous mode cannot reach metadata or execution'))
    with pytest.raises(ValueError,match='no_automatic_continuation'):p.execute(True)
    assert not list(tmp_path.iterdir())


@pytest.fixture
def resources():
    p=parent();clock=SimpleNamespace(value=10.)
    clock.monotonic=lambda:clock.value;clock.sleep=lambda seconds:setattr(clock,'value',clock.value+seconds);p.time=clock
    runtime=module(c.RUNTIME_SOURCE,'_v6_fake_host');runtime.time=clock
    support=module('tools/run-patchcore-local-feature-smoke-v3.py','_v6_fake_queries');support.time=clock
    state={'free_mib':10039,'host':24*1024**3,'disk':32*1024**3,'calls':0}
    def snapshot():
        state['calls']+=1
        return {'gpu_uuid':c.GPU,'total_mib':12282,'free_mib':state['free_mib'],'process_ids':[99] if state['calls']==1 else [99,101],
            'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
            'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':clock.value}
    support.snapshot=snapshot
    runtime.host_resources=lambda cwd:{'available_ram_bytes':state['host'],'disk_free_bytes':state['disk'],'observed_monotonic':clock.value}
    return p,state,{'runtime':runtime,'support':support,'pilot':pilot}


@pytest.mark.parametrize('change',['none','admission_exact','low_gpu','low_host','low_disk','unknown'])
def test_new_admission_is_measurement_only_and_new_desktop_pid_is_not_pressure(resources,change):
    p,state,context=resources
    if change=='admission_exact':state['free_mib']=9512
    elif change=='low_gpu':state['free_mib']=9511
    elif change=='low_host':state['host']=15*1024**3
    elif change=='low_disk':state['disk']=15*1024**3
    elif change=='unknown':context['support'].snapshot=lambda:{'free_mib':10039}
    if change=='unknown':
        with pytest.raises(ValueError,match='unknown'):p.prelaunch_admission(context)
    else:
        result=p.prelaunch_admission(context)
        assert result['admitted'] is (change in ('none','admission_exact'))
        assert result['policy_changed'] is True and result['policy_sha256']==c.fingerprint(pilot.POLICY)
        assert result['training_attempt_reserved'] is result['model_execution_attempted'] is False


def definitions(path):
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse((PROJECT/path).read_bytes()).body
        if isinstance(n,(ast.FunctionDef,ast.ClassDef))}


def test_original_protection_history_publication_math_and_io_definitions_unchanged():
    before=definitions('tools/run-dfine-windows-training-v5.py');after=definitions('tools/run-dfine-windows-training-v6.py')
    for key in ('write','publication_evidence','parent_kernel_job_memory','unchanged','read_report','recovery_evidence',
        'memory_recovery_evidence','historical_prefix','checkpoint_recovery_link','ledger'):
        assert before[key]==after[key],key
    before=definitions('mnc_harness/dfine_windows_training_contract_v5.py');after=definitions('mnc_harness/dfine_windows_training_contract_v6.py')
    for key in ('native','snapshot','checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication','validate_stage_publication'):
        assert before[key]==after[key],key
    before=definitions('mnc_harness/adapters/dfine_windows_training_worker_v5.py');after=definitions('mnc_harness/adapters/dfine_windows_training_worker_v6.py')
    for key in ('verified_assets_code','safe_error_code','write','memory_snapshot','durable_record','main'):
        assert before[key]==after[key],key
    assert c.LIMITS==previous.c.LIMITS and c.A5_SHA==previous.c.A5_SHA


@pytest.fixture
def completed_pilot(tmp_path,monkeypatch):
    # Reuse explicit old typed native/RNG/CPU fixtures, never an actual model.
    monkeypatch.setattr(previous,'c',c)
    f=previous.normal_checkpoint.__wrapped__(tmp_path,monkeypatch)
    monkeypatch.setattr(c,'LOCAL_PILOT_SHA','a'*64);monkeypatch.setattr(c,'BACKEND_OWNER_SHA','a'*64)
    prior_load=c.load
    def load(path,pin,name):
        if Path(path).name=='dfine_windows_local_pilot.py':return pilot
        if Path(path).name=='dfine_backend_owner.py':return backend
        return prior_load(path,pin,name)
    monkeypatch.setattr(c,'load',load)
    reg=f.registration;reg.update(purpose='reviewed_windows_same_run_train_local_pilot_v6',
        local_pilot={'policy':deepcopy(pilot.POLICY),'reference':deepcopy(pilot.REFERENCE)},backend_owner={
            'path':backend.RELATIVE,'initial_source_report_sha256':'9f67445fa5e7225b0beec82fd427262fee7593f936c830e28a687b90ab6bc3cb',
            'initial_payload_sha256':'45d6b9a8ef6c08f55dbdfb0ce92b3a0b6ba5cc5c46783a829180f6cff463edfb',
            'initial_progress':deepcopy(c.RECOVERED),'initialization_or_backend_choice_by_this_profile':False})
    f.initial['sha256']=reg['backend_owner']['initial_payload_sha256']
    r=f.report;r['attempt_id']=str(uuid4());r['source_registration_sha256']=c.fingerprint(reg)
    admission=r['prelaunch_resource_admission'];admission.update(purpose='read_only_local_train_pilot_admission_v1',
        policy_changed=True,policy_sha256=c.fingerprint(pilot.POLICY))
    gpu=r['gpu_stage'];leaf=gpu['result.json']['value'];durable=r['audit_stage']['result.json']['value']['durable_checkpoint']
    durable.update(path='explicit/700.pth',sha256='7'*64,bytes=99,receipt={'sha256':'8'*64},pointer={'sha256':'9'*64})
    leaf['durable_checkpoint']=deepcopy(durable)
    leaf.update(stop_requested=pilot.STOP_REASON,training_result={**{k:durable[k] for k in c.RECOVERED},
        'optimizer_updates_since_checkpoint':0,'peak_allocated_bytes':4*1024**3,'peak_reserved_bytes':4605345792},local_pilot={
        'schema_version':1,'purpose':pilot.PURPOSE,'target_updates':700,'original_peak_reset_calls':1,
        'original_peak_reset_completed':True,'peak_reset_hook_installed':True,
        'startup_peak_before_original_reset':{'allocated_bytes':4*1024**3,'reserved_bytes':5*1024**3,
            'scope':'startup_through_resume_before_original_A5_reset','whole_device_peak':False},
        'model_math_or_rng_changed':False,'save_arguments_or_return_objects_transformed':False,
        'target_save_completed':True,'owned_stop_handler_called':True,'target_publication':{
            'path':durable['path'],'sha256':durable['sha256'],'bytes':durable['bytes'],
            'receipt_sha256':durable['receipt']['sha256'],'pointer_sha256':durable['pointer']['sha256']}})
    first,second=gpu['baseline_snapshots']['first'],gpu['baseline_snapshots']['second']
    first['free_mib']=second['free_mib']=10039;second['process_ids']=[99]
    for row in admission['snapshots']:row['free_mib']=10039
    telemetry=pilot.Telemetry();baseline=pilot.admit_baseline(SimpleNamespace(checked_snapshot=lambda v:v),first,second)
    for v in (first,second,gpu['post_gpu_snapshot']):telemetry.record(v,baseline,[])
    gpu['local_pilot_telemetry']=telemetry.evidence();unknown={'state':'unknown','display_stability_verified':False}
    gpu['local_display_health']={'baseline':unknown,'last':unknown,'display_stability_verified':False}
    value={'schema_version':1,'purpose':backend.PURPOSE,'training_run_id':c.RUN,'identity_sha256':c.IDENTITY,
        'revision':1,'previous_sha256':'a'*64,'selected_backend':'windows_cuda','active':{
            'backend':'windows_cuda','attempt_id':r['attempt_id'],'parent_source_sha256':reg['sources']['parent']['sha256'],
            'registration_sha256':c.fingerprint(reg)},'latest':{'source_report':{'path':'qa-output/CPU650.json',
                'sha256':reg['backend_owner']['initial_source_report_sha256']},'payload_sha256':f.initial['sha256'],
                **deepcopy(c.RECOVERED),'scope':backend.SCOPE}}
    r['backend_owner_reservation']={'value':value,'sha256':c.fingerprint(value),'original_two_locks_held':True}
    def resign():
        for stage in (r['gpu_stage'],r['audit_stage']):old.decorate(stage,reg,f.root)
    resign();f.resign=resign;return f


@pytest.mark.parametrize('change',['none','empty_telemetry','over_gap','below_floor','fake_attribution','missing_startup',
    'two_resets','tail_after700','wrong_target_pin','wrong_backend','different_tip','driver_event','missing_cpu'])
def test_qualification_keeps_old_full_audit_plus_actual700_and_honest_measurement(completed_pilot,change):
    f=completed_pilot;r=f.report;g=r['gpu_stage'];leaf=g['result.json']['value']
    if change=='empty_telemetry':g['local_pilot_telemetry']={}
    elif change=='over_gap':g['local_pilot_telemetry']['maximum_observed_gap_seconds']=5.001
    elif change=='below_floor':g['local_pilot_telemetry']['minimum_sampled_free_mib']=4095
    elif change=='fake_attribution':g['local_pilot_telemetry']['other_application_memory_attributed_to_ours']=True
    elif change=='missing_startup':leaf['local_pilot']['startup_peak_before_original_reset']=None
    elif change=='two_resets':leaf['local_pilot']['original_peak_reset_calls']=2
    elif change=='tail_after700':leaf['training_result']['optimizer_updates_since_checkpoint']=1
    elif change=='wrong_target_pin':leaf['local_pilot']['target_publication']['sha256']='f'*64
    elif change in ('wrong_backend','different_tip'):
        v=r['backend_owner_reservation']['value']
        if change=='wrong_backend':v['active']['backend']=v['selected_backend']='lab_cuda'
        else:v['latest']['payload_sha256']='f'*64
        r['backend_owner_reservation']['sha256']=c.fingerprint(v)
    elif change=='driver_event':
        g['local_display_health']={'baseline':{'state':'observed','complete_filtered_tail':True,'driver_events':[]},
            'last':{'state':'observed','complete_filtered_tail':True,'driver_events':[{'provider':'Display','event_id':4101,'record_id':1}]},
            'display_stability_verified':False}
    elif change=='missing_cpu':r['audit_stage']['result.json']=None
    if change!='missing_cpu':f.resign()
    if change=='none':
        proof=c.classify(r,registration_value=f.registration,initial_resume=f.initial,io=io)
        assert proof['durable_checkpoint']['updates']==700 and proof['training_completed'] is proof['performance_qualified'] is False
    else:
        with pytest.raises((ValueError,TypeError)):c.classify(r,registration_value=f.registration,initial_resume=f.initial,io=io)


@pytest.mark.parametrize('kind',['healthy_new_client','pressure','unknown'])
def test_real_stage_fake_job_observes_policy_and_always_retains_owned_cleanup(tmp_path,monkeypatch,kind):
    from mnc_harness import process_runner,local_gpu_job,dfine_windows_control_publish as publisher
    from test_dfine_windows_training_v4_parent_peer import api_fixture,SID
    p=parent();p.ROOT=tmp_path/'jobs';p.QA=tmp_path/'qa';p.ROOT.mkdir();p.QA.mkdir()
    monkeypatch.setattr(p,'unchanged',lambda _:None);events=[];api=api_fixture(events)
    guard=module(c.SOURCES['parent_guard'],'_v6_fake_actual_sampler');identity=local_gpu_job.OwnedJobMember(102,202,SID)
    class FakeJob:
        def __init__(self):
            self.job=900;self.process=102;self.api=api;self.polls=0;self.evidence={'pid':102,'owner_sid':SID,'process_created_filetime':202,
                'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,args,env,cwd,memory):self.cwd=cwd;assert memory==12288
        def resume(self):events.append('resume')
        def poll(self):self.polls+=1;return None if self.polls==1 else 75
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
    if kind=='healthy_new_client':
        assert value.get('error_type') is None and value['exit_code']==75
        assert value['local_pilot_telemetry']['new_unowned_pid_inventory']['first_pids']==[9000]
        assert value.get('result.json') is None  # Fake Job grants no model qualification.
    else:
        failure=value['resource_observation_failure']
        assert failure['phase']==('snapshot_call' if kind=='unknown' else 'resource_policy_check')
        assert failure['snapshot_requeried'] is False and failure['resource_policy_changed'] is True
        assert value['error_code']==('local_smoke_gpu_telemetry_unavailable' if kind=='unknown' else 'dfine_windows_train_pilot_live_gpu_floor_low')


@pytest.mark.parametrize('fail_gpu',[False,True,'cleanup_unknown'])
def test_one_pilot_main_same_five_rows_append_cost_and_global_tip_after_both_cleanups(completed_pilot,tmp_path,monkeypatch,fail_gpu):
    f=completed_pilot;p=parent();original=json.loads((PROJECT/'qa-output/dfine-windows-training-v4-ef4be-pre-recovery-run.json').read_bytes())
    p.PROJECT=tmp_path;p.ROOT=f.root;p.QA=tmp_path/'qa';p.QA.mkdir();(p.ROOT/'run.json').write_bytes(c.canonical(original))
    stop=deepcopy(c.STOP_RECOVERY);stop['original_ledger']['sha256']=c.fingerprint(original);monkeypatch.setattr(c,'STOP_RECOVERY',stop)
    context={'historical_prefix':original,'registration':f.registration,'mc':mc,'io':io,
        'bootstrap_recovery':c.BOOTSTRAP_RECOVERY,'memory_profile_recovery':c.MEMORY_PROFILE_RECOVERY,
        'original_history':{'explicit_retained_fixture':True},'pilot':pilot,'backend_owner':backend,
        'checkpoint_recovery':{'report':f.registration['checkpoint_recovery']['report'],
            'proof':{'cpu_report':{'path':'explicit-cpu.json','sha256':'f'*64},'cpu_cost':100.,'durable_checkpoint':f.initial}},
        'migration':SimpleNamespace(same_lab_run_lock=nullcontext),'support':SimpleNamespace(execution_lock=nullcontext)}
    registry={'schema_version':1,'purpose':backend.PURPOSE,'training_run_id':c.RUN,'identity_sha256':c.IDENTITY,
        'revision':0,'previous_sha256':None,'selected_backend':'windows_cuda','active':None,'latest':{
            'source_report':{'path':'qa-output/CPU650.json','sha256':f.registration['backend_owner']['initial_source_report_sha256']},
            'payload_sha256':f.initial['sha256'],**deepcopy(c.RECOVERED),'scope':backend.SCOPE}}
    path=tmp_path/backend.RELATIVE;path.parent.mkdir(exist_ok=True);path.write_bytes(backend.canonical(registry))
    access={'expected_sid':'S-1-fixture','sid_reader':lambda _:'S-1-fixture'}
    monkeypatch.setattr(p,'backend_access',lambda _:access)
    monkeypatch.setattr(p,'prepare',lambda:context);monkeypatch.setattr(p,'unchanged',lambda _:None)
    monkeypatch.setattr(p,'prelaunch_admission',lambda _:deepcopy(f.report['prelaunch_resource_admission']))
    calls=[];gpu_id=None
    def stage(context,manifest,*,gpu,job_id):
        nonlocal gpu_id
        live=json.loads((p.ROOT/'run.json').read_bytes());assert live['attempts'][:5]==original['attempts']
        assert live['active_stage_job_id']==job_id and json.loads(path.read_bytes())['active']['attempt_id']==live['active_job_id']
        value=deepcopy(f.report['gpu_stage' if gpu else 'audit_stage']);value['job_id']=job_id
        if gpu:
            gpu_id=job_id;assert manifest['resume']['updates']==650 and manifest['mode']=='continue_training'
        else:value['result.json']['value']['gpu_stage_job_id']=gpu_id
        old.decorate(value,f.registration,p.ROOT)
        if fail_gpu:
            assert gpu;value.update(error_type='ValueError',error_code='dfine_windows_train_pilot_live_gpu_floor_low');value['result.json']=None
            if fail_gpu=='cleanup_unknown':value.update(cleanup_verified=False,remaining_processes=None)
        output=p.QA/(job_id+'.json');p.write(output,value);calls.append('gpu' if gpu else 'cpu')
        return json.loads(output.read_bytes()),{'path':str(output),'sha256':c.digest(output.read_bytes())}
    monkeypatch.setattr(p,'own_stage',stage)
    result=p.execute(False);state=json.loads((p.ROOT/'run.json').read_bytes());current=json.loads(path.read_bytes())
    assert state['attempts'][:5]==original['attempts'] and len(state['attempts'])==6
    assert state['attempts'][-1]['elapsed_wall_seconds']>0 and state['capability_report']==original['capability_report']
    assert (current['active'] is None) is (fail_gpu!='cleanup_unknown')
    before=(p.ROOT/'run.json').read_bytes()
    if fail_gpu:
        assert result['state']=='blocked' and calls==['gpu'] and current['latest']['updates']==650
        with pytest.raises(ValueError,match='active_owner_requires_audit' if fail_gpu=='cleanup_unknown' else 'no_unchanged_retry'):p.execute(False)
    else:
        assert result['state']=='paused' and calls==['gpu','cpu'] and current['latest']['updates']==700
        assert current['latest']['source_report']==result['report']
        assert p.execute(False)['state']=='pilot_already_finished' and calls==['gpu','cpu']
    assert (p.ROOT/'run.json').read_bytes()==before


def test_unknown_cleanup_cannot_clear_backend_owner_or_query_another_process(monkeypatch):
    p=parent()
    context={'backend_owner':SimpleNamespace(read=lambda *a,**k:pytest.fail('unknown cleanup must not release an owner'))}
    assert p.finish_backend(context,{}, {},{}, {},cleanup_verified=False) is None


def test_initial_backend_none_stays_closed_until_explicit_root_selection_under_original_locks(tmp_path):
    p=parent();p.PROJECT=tmp_path
    value={'schema_version':1,'purpose':backend.PURPOSE,'training_run_id':c.RUN,'identity_sha256':c.IDENTITY,
        'revision':0,'previous_sha256':None,'selected_backend':None,'active':None,'latest':{
            'source_report':{'path':'qa-output/CPU650.json','sha256':'9'*64},'payload_sha256':'4'*64,
            **deepcopy(c.RECOVERED),'scope':backend.SCOPE}}
    path=tmp_path/backend.RELATIVE;path.parent.mkdir();path.write_bytes(backend.canonical(value))
    context={'backend_owner':backend,'registration':{'backend_owner':{'initial_source_report_sha256':'9'*64}}}
    initial={'sha256':'4'*64,**deepcopy(c.RECOVERED)};access={'expected_sid':'S-1-fake','sid_reader':lambda _:'S-1-fake'}
    with pytest.raises(ValueError,match='selection_pending_root'):p.backend_current(context,initial,access)
    oldpin=backend.digest(path.read_bytes());value.update(revision=1,previous_sha256=oldpin,selected_backend='windows_cuda')
    backend.compare_exchange(tmp_path,oldpin,value,locks_held=True,**access)
    actual,_=p.backend_current(context,initial,access)
    assert actual['active'] is None and actual['latest']['updates']==650 and actual['revision']==1


def test_registered_metadata_prepare_is_no_native_query_or_torch_and_preserves_actual_five_rows(monkeypatch):
    import builtins,ctypes,subprocess,sys
    original_import=builtins.__import__
    def guarded(name,*args,**kwargs):
        if name=='torch' or name.startswith('torch.'):pytest.fail('metadata preparation cannot import Torch')
        return original_import(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    monkeypatch.setattr(ctypes,'WinDLL',lambda *a,**k:pytest.fail('metadata preparation cannot query native state'))
    monkeypatch.setattr(subprocess,'run',lambda *a,**k:pytest.fail('metadata preparation cannot launch a query'))
    monkeypatch.setattr(subprocess,'Popen',lambda *a,**k:pytest.fail('metadata preparation cannot spawn'))
    a=module('tools/run-dfine-windows-training-activated-v6.py','_v6_real_metadata_sentinels')
    p=a.core_parent();before=(p.ROOT/'run.json').read_bytes();context=a.prepare();state=p.ledger(context)
    assert len(state['attempts'])==5 and context['checkpoint_recovery']['proof']['durable_checkpoint']['updates']==650
    assert c.digest(before)==c.STOP_RECOVERY['original_ledger']['sha256']
    assert (p.ROOT/'run.json').read_bytes()==before
