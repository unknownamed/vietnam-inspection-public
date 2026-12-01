"""Explicit fake native/tensor/transport fixtures only; no actual processes or ML."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from contextlib import nullcontext
from uuid import uuid4
import hashlib
import json
import pytest
from mnc_harness import dfine_windows_training_contract_v2 as c
from mnc_harness import dfine_windows_training_io as io
from mnc_harness import dfine_windows_parent_guard as guard
from mnc_harness import dfine_windows_control_publish as publisher
from mnc_harness import dfine_windows_checkpoint_migration_v5 as mc
from test_dfine_windows_training import module,capability_report as old_capability
from test_dfine_windows_checkpoint_migration_v5 import fake_native

PROJECT=Path(__file__).resolve().parents[1]
SID='S-1-5-21-1015'


def parent_module():return module('tools/run-dfine-windows-training-v2.py','_train_v2_pure_parent')
def activated():return module('tools/run-dfine-windows-training-activated-v2.py','_train_v2_pure_activation')


def decorate(stage,registration,root):
    stage['cwd']=str(root/stage['job_id']);stage['owner_sid']=SID
    for member in stage['observed_owned_members']:member['owner_sid']=SID
    body=stage['result.json']['value']
    for key in ('native_before','native_after'):body[key]['owner_sid']=SID
    for entry in body.get('checkpoint_lifecycle',[]):
        for row in entry['snapshots']:row['memory']['owner_sid']=SID
    stage['result.json']['path']=str(root/stage['job_id']/'result.json')
    stage['source_registration_sha256']=c.fingerprint(registration)
    child={k:stage[k] for k in ('pid','owner_sid','process_created_filetime')}
    header=guard.make_header(job_id=stage['job_id'],cwd=Path(stage['cwd']),owner=child,
        parent_identity={'pid':999,'owner_sid':SID,'process_created_filetime':1999},
        parent_source_sha256=registration['sources']['parent']['sha256'],registration_sha256=c.fingerprint(registration),
        controls={'cpu_affinity_mask':15})
    controls={'job_limit_flags':0x2300,'process_memory_max_bytes':8*1024**3,'job_memory_max_bytes':8*1024**3,
        'members':[{**child,'cpu_affinity_mask':15,'priority_class_value':0x4000}]}
    def beat(seq,now):return {'schema_version':1,'purpose':guard.PURPOSE,'header':deepcopy(header),'sequence':seq,
        'sampled_monotonic':now,'sample_duration_seconds':.01,'observed_max_gap_seconds':.2,'native_controls':deepcopy(controls),
        'host':{'available_ram_bytes':8*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':now}}
    first,last=beat(1,10.),beat(4,10.6)
    stage['parent_guard']={'header':header,'first':first,'last':last,'checks':4,'observed_max_gap_seconds':.2,
        'final_freshness_checked':True,'final_check_monotonic':10.7,'readonly_native_sampling':True,
        'child_io_duration_is_resource_gap':False,'observed_owned_members':[child]}
    body['parent_guard']={'header':header,'observed_sequence':4,'last_heartbeat':last,'direct_native_checks':3,
        'maximum_direct_check_duration_seconds':.01,'inter_io_elapsed_is_resource_gap':False}
    stage['result.json']['sha256']=c.fingerprint(body)
    def call(kind):return {'kind':kind,'budget_seconds':.5,'attempts':2,'retries':1,'retry_winerrors':[5],
        'elapsed_seconds':.109,'atomic_publish_succeeded':True,'same_prepared_temporary':True,
        'sample_values_regenerated':False,'immutable_payload_or_source_modified':False,'temporary_basename':'fixture.tmp'}
    stage['control_publication']={'publisher_sha256':c.FIXED_CONTROL_SOURCES['control_publisher'],'budget_seconds':.5,
        'completed_calls':2,'failed_calls':0,'total_retries':2,'maximum_publication_seconds':.109,'retry_winerrors':{'5':2},
        'last_by_kind':{'heartbeat':call('heartbeat'),'report':call('report')},'sample_values_regenerated':False,
        'immutable_payload_or_source_modified':False}
    stage['publication_snapshot_excludes_current_report_call']=True
    return stage


def marker(stage,registration):
    cwd=Path(stage['cwd']);cwd.mkdir(parents=True,exist_ok=True)
    stats=deepcopy(stage['control_publication']);stats.update(completed_calls=stats['completed_calls']+1)
    value={'schema_version':1,'purpose':'completed_windows_control_report_publication_v1','job_id':stage['job_id'],
        'report_sha256':c.fingerprint(stage),'parent_source_sha256':registration['sources']['parent']['sha256'],
        'registration_sha256':c.fingerprint(registration),'cleanup_verified':stage['cleanup_verified'],
        'remaining_processes':stage['remaining_processes'],'control_publication':stats}
    (cwd/'control-publication-receipt.json').write_bytes(c.canonical(value))
    return value


@pytest.fixture
def capability(tmp_path,monkeypatch):
    p=old_capability.__wrapped__();reg=p.registration
    reg.update(purpose='reviewed_windows_same_run_train_v2',limits=deepcopy(c.LIMITS))
    reg['sources']={k:{'path':rel,'sha256':c.FIXED_CONTROL_SOURCES.get(k,'a'*64)} for k,rel in c.SOURCES.items()}
    reg['migration_activation']['path']=c.ACTIVATION;reg['migration_registration']['path']='configs/dfine-windows-checkpoint-migration-v5.json'
    root=tmp_path/'runtime/dfine-windows-training-v2';root.mkdir(parents=True)
    for stage in (p.report['gpu_stage'],p.report['audit_stage']):decorate(stage,reg,root);marker(stage,reg)
    p.report['source_registration_sha256']=c.fingerprint(reg)
    actual_load=c.load
    def load(path,pin,name):
        if Path(path).name=='dfine_windows_parent_guard.py':assert pin==c.FIXED_CONTROL_SOURCES['parent_guard'];return guard
        if Path(path).name=='dfine_windows_checkpoint_migration_v5.py':return mc
        return actual_load(path,pin,name)
    monkeypatch.setattr(c,'PROJECT',tmp_path);monkeypatch.setattr(c,'load',load)
    return SimpleNamespace(p=p,registration=reg,report=p.report,initial=p.initial,root=root)


def test_full_explicit_capability_qualifies_only451_with_both_stage_native_and_publication_proofs(capability):
    p=capability;proof=c.classify(p.report,registration_value=p.registration,initial_resume=p.initial,io=io)
    assert proof['durable_checkpoint']['updates']==451 and proof['durable_checkpoint']['committed_exposures']==7146
    assert proof['training_completed'] is False and proof['performance_qualified'] is False and proof['confidence'] is None


@pytest.mark.parametrize('change',['header_source','worker_stale','final_gap','reverse_time','native_unknown','monitor_mismatch',
    'late_publish','wrong_winerror','missing_marker','marker_raw','marker_count','cleanup_unknown','rng_reset'])
def test_rehashed_false_controls_or_incomplete_final_publication_never_qualify(capability,change):
    p=capability;stage=p.report['gpu_stage'];body=stage['result.json']['value']
    if change=='header_source':stage['parent_guard']['header']['parent_source_sha256']='b'*64
    elif change=='worker_stale':body['parent_guard']['last_heartbeat']['sampled_monotonic']=4.
    elif change=='final_gap':stage['parent_guard']['final_check_monotonic']=16.
    elif change=='reverse_time':stage['parent_guard']['first']['sampled_monotonic']=11.
    elif change=='native_unknown':stage['parent_guard']['last']['native_controls']['job_memory_max_bytes']=None
    elif change=='monitor_mismatch':stage['resource_monitor']['checks']=1
    elif change=='late_publish':stage['control_publication']['maximum_publication_seconds']=.501
    elif change=='wrong_winerror':stage['control_publication']['retry_winerrors']={'32':2}
    elif change=='cleanup_unknown':stage['cleanup_verified']=None
    elif change=='rng_reset':body['restore_evidence']['rng_reset_after_restore']=True
    stage['result.json']['sha256']=c.fingerprint(body);value=marker(stage,p.registration)
    path=Path(stage['cwd'])/'control-publication-receipt.json'
    if change=='missing_marker':path.unlink()
    elif change=='marker_raw':value['report_sha256']='f'*64;path.write_bytes(c.canonical(value))
    elif change=='marker_count':value['control_publication']['completed_calls']-=1;path.write_bytes(c.canonical(value))
    with pytest.raises((ValueError,OSError)):c.classify(p.report,registration_value=p.registration,initial_resume=p.initial,io=io)


def test_real_main_reserves_uuids_before_gpu_and_audit_preserves_costs_and_blocks_duplicate(capability,monkeypatch):
    p=capability;parent=parent_module();qa=c.PROJECT/'qa';qa.mkdir();monkeypatch.setattr(parent,'ROOT',p.root);monkeypatch.setattr(parent,'QA',qa)
    context={'initial_resume':p.initial,'binding':p.initial['binding'],'registration':p.registration,'io':io,'mc':mc,
        'original_history':{'sha256':mc.LAB_LEDGER_SHA,'explicit_preserved_four_attempt_fixture':True},
        'migration':SimpleNamespace(same_lab_run_lock=lambda:nullcontext()),'support':SimpleNamespace(execution_lock=lambda:nullcontext())}
    monkeypatch.setattr(parent,'prepare',lambda:context);monkeypatch.setattr(parent,'unchanged',lambda context:None)
    events=[];gpu_id=None
    def stage(context,manifest,*,gpu,job_id):
        nonlocal gpu_id
        ledger=json.loads((parent.ROOT/'run.json').read_bytes());assert ledger['active_stage_job_id']==job_id
        value=deepcopy(p.report['gpu_stage' if gpu else 'audit_stage']);value['job_id']=job_id
        if gpu:gpu_id=job_id
        else:assert events==['gpu_cleaned'];value['result.json']['value']['gpu_stage_job_id']=gpu_id
        decorate(value,p.registration,p.root);marker(value,p.registration)
        path=qa/(job_id+'.json');parent.write(path,value);events.append('gpu_cleaned' if gpu else 'audit_cleaned')
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage)
    result=parent.execute();ledger=json.loads((p.root/'run.json').read_bytes())
    assert result['state']=='capability_verified' and events==['gpu_cleaned','audit_cleaned']
    assert len(ledger['attempts'])==1 and ledger['active_job_id'] is None and ledger['active_stage_job_id'] is None
    assert ledger['anchor']['original_lab_history']==context['original_history']
    assert parent.ledger(context)==ledger
    with pytest.raises(ValueError,match='not_replayed'):parent.execute()
    assert len(json.loads((p.root/'run.json').read_bytes())['attempts'])==1


@pytest.mark.parametrize('mode',['gpu','cpu','unknown_preflight','late_final','final_publication_failure'])
def test_real_own_stage_fake_job_uses_shared_sampler_control_and_always_cleanup(tmp_path,monkeypatch,mode):
    from mnc_harness import process_runner,local_gpu_job
    parent=parent_module();root=tmp_path/'jobs';qa=tmp_path/'qa';root.mkdir();qa.mkdir()
    monkeypatch.setattr(parent,'ROOT',root);monkeypatch.setattr(parent,'QA',qa)
    api,calls=fake_native();events=[];ident=local_gpu_job.OwnedJobMember(102,202,SID)
    class Fake:
        def __init__(self):self.job=1;self.process=102;self.api=api;self.n=0;self.evidence={
            'pid':102,'owner_sid':SID,'process_created_filetime':202,'process_group':'private_windows_job',
            'job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,args,env,cwd,ram):self.cwd=cwd;events.append(('start',args,env,ram))
        def resume(self):events.append(('resume',))
        def poll(self):self.n+=1;return None if self.n==1 else 0
        def cleanup(self):events.append(('cleanup',));self.job=0;(self.cwd/'result.json').write_bytes(b'explicit malformed fixture');return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',Fake)
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda child:(ident,));monkeypatch.setattr(local_gpu_job,'job_pids',lambda child:(102,))
    actual_fresh=guard.ParentSampler.assert_fresh
    def fresh(self,*,final=False):
        if mode=='late_final' and final:raise ValueError('dfine_windows_migration_parent_guard_actual_sampler_stale_or_gap')
        return actual_fresh(self,final=final)
    monkeypatch.setattr(guard.ParentSampler,'assert_fresh',fresh)
    def snap():
        if mode=='unknown_preflight':raise ValueError('explicit_unknown_inventory')
        return {'free_mib':11000,'process_ids':[]}
    support=SimpleNamespace(snapshot=snap,checked_snapshot=lambda v:v,admit_baseline=lambda a,b:{},monitor_resources=lambda *a:None,
        environment=lambda p:{'CUDA_VISIBLE_DEVICES':c.GPU},own_controls=lambda child:{'cpu_count':4,'cpu_affinity_mask':15,
            'priority_class_value':0x4000,'priority_class':'BELOW_NORMAL'})
    runtime=SimpleNamespace(verify_base_python=lambda:{'path':str(Path(parent.sys._base_executable).resolve())},check_host=lambda *a,**k:None,host_resources=lambda p:{'available_ram_bytes':8*1024**3,
        'disk_free_bytes':32*1024**3,'observed_monotonic':parent.time.monotonic()})
    context={'registration':{'sources':{k:{'path':rel,'sha256':'a'*64} for k,rel in c.SOURCES.items()}},'runtime':runtime,
        'support':support,'mc':mc,'binding':{},'assets_code_pins':{},'train_raw':b'fixture','settings_raw':b'{}','fit_receipt_raw':b'{}',
        'parent_guard':guard,'control_publisher':publisher}
    monkeypatch.setattr(parent,'unchanged',lambda _:None)
    if mode=='final_publication_failure':
        def fail_final(path,value,**kwargs):
            if Path(path).parent==qa and value.get('state')=='owned_stage_ended':raise ValueError('dfine_windows_control_publication_budget_exceeded')
            return publisher.publish_control(path,value,**kwargs)
        context['control_publisher']=SimpleNamespace(publish_control=fail_final)
        job=str(uuid4())
        with pytest.raises(ValueError,match='budget_exceeded'):parent.own_stage(context,{'role':'train_gpu'},gpu=True,job_id=job)
        value=json.loads((root/job/'stage-ended-unpublished.json').read_bytes())
        assert value['cleanup_verified'] is True and value['remaining_processes']==0 and value['elapsed_wall_seconds']>0
        assert value['qualification_granted'] is False and value['control_publication']['failed_calls']==1
        assert events[-1]==('cleanup',) and not (root/job/'control-publication-receipt.json').exists()
        return
    job=str(uuid4());gpu=mode!='cpu';result,pin=parent.own_stage(context,{'role':'train_gpu' if gpu else 'post_exit_cpu_audit'},gpu=gpu,job_id=job)
    assert result['cleanup_verified'] is True and result['remaining_processes']==0
    receipt=json.loads((root/job/'control-publication-receipt.json').read_bytes())
    assert receipt['report_sha256']==c.digest(Path(pin['path']).read_bytes())
    assert receipt['control_publication']['completed_calls']==result['control_publication']['completed_calls']+1
    if mode=='unknown_preflight':assert not events and result['execution_attempted'] is False
    else:
        assert events[-1]==('cleanup',) and events[0][3]==8192
        assert events[0][1][1:4]==['-I','-S','-B']
        assert result['parent_guard']['checks']>=1
        if mode=='late_final':assert result['error_type']=='ValueError' and result['parent_guard']['final_freshness_checked'] is False
        else:assert result['parent_guard']['final_freshness_checked'] is True


def test_default_core_and_activation_are_inert_before_outputs(tmp_path,monkeypatch,capsys):
    parent=parent_module();monkeypatch.setattr(parent,'ROOT',tmp_path/'absent');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    assert parent.REGISTRATION_SHA is None and parent.main([])==0 and parent.main(['--execute'])==2
    a=activated();assert a.main([])==0
    assert not list(tmp_path.iterdir()) and 'unregistered' in capsys.readouterr().out


@pytest.mark.parametrize('failure',['unknown_cleanup','known_clean_error'])
def test_real_main_keeps_failed_cost_and_never_replays_failed_or_unknown_owner(capability,monkeypatch,failure):
    p=capability;parent=parent_module();qa=c.PROJECT/'qa';qa.mkdir();monkeypatch.setattr(parent,'ROOT',p.root);monkeypatch.setattr(parent,'QA',qa)
    context={'initial_resume':p.initial,'binding':p.initial['binding'],'registration':p.registration,'io':io,'mc':mc,
        'original_history':{'sha256':mc.LAB_LEDGER_SHA},'migration':SimpleNamespace(same_lab_run_lock=lambda:nullcontext()),
        'support':SimpleNamespace(execution_lock=lambda:nullcontext())}
    monkeypatch.setattr(parent,'prepare',lambda:context);monkeypatch.setattr(parent,'unchanged',lambda _:None)
    calls=[]
    def stage(context,manifest,*,gpu,job_id):
        calls.append(job_id);value=deepcopy(p.report['gpu_stage']);value['job_id']=job_id
        decorate(value,p.registration,p.root)
        if failure=='unknown_cleanup':value['cleanup_verified']=None
        else:value['error_type']='ExplicitFixtureFailure'
        marker(value,p.registration);path=qa/(job_id+'.json');parent.write(path,value)
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage);result=parent.execute();raw=(p.root/'run.json').read_bytes();value=json.loads(raw)
    assert result['state']=='blocked' and len(value['attempts'])==1 and value['attempts'][0]['elapsed_wall_seconds']>0
    assert (value['active_stage_job_id'] is None)==(failure=='known_clean_error')
    with pytest.raises(ValueError):parent.execute()
    assert len(calls)==1 and (p.root/'run.json').read_bytes()==raw


def test_closed_core_blocks_before_registration_even_with_known_migration(capability,monkeypatch):
    parent=parent_module();called=[]
    monkeypatch.setattr(parent,'ROOT',c.PROJECT/'not-created');monkeypatch.setattr(parent,'QA',c.PROJECT/'not-created-qa')
    monkeypatch.setattr(parent.c,'load',lambda *a:called.append(a))
    with pytest.raises(ValueError,match='unregistered'):parent.prepare()
    assert called==[] and not parent.ROOT.exists() and not parent.QA.exists()



def test_registered_real_metadata_prepare_is_readonly_and_opens_no_payload(monkeypatch):
    a=activated();opener=Path.open
    history=PROJECT/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json';before=history.read_bytes()
    def no_payload(path,*args,**kwargs):
        if path.suffix=='.pth':pytest.fail('source readiness must not open model/checkpoint contents')
        return opener(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',no_payload)
    context=a.prepare();parent=a.core_parent()
    assert parent.REGISTRATION_SHA is not None and parent.ROOT.exists() is False
    assert context['initial_resume']['updates']==450 and context['initial_resume']['committed_exposures']==7130
    assert context['migration_proof']['control_publication_receipt_sha256']=='db790ae20e82787f447f27dac19ba22ea9c0c906081f324d784735a52b5befb9'
    assert context['original_history']['sha256']=='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
    assert history.read_bytes()==before


def test_activation_real_main_and_external_replay_bind_actual_both_stage_bytes(capability,monkeypatch):
    p=capability;parent=parent_module();a=activated();qa=c.PROJECT/'qa';qa.mkdir()
    monkeypatch.setattr(parent,'ROOT',p.root);monkeypatch.setattr(parent,'QA',qa)
    expected={'purpose':'explicit_fake_training_activation','entrypoint_sha256':'7'*64}
    context={'initial_resume':p.initial,'binding':p.initial['binding'],'registration':p.registration,'io':io,'mc':mc,
        'original_history':{'sha256':mc.LAB_LEDGER_SHA},'migration':SimpleNamespace(same_lab_run_lock=lambda:nullcontext()),
        'support':SimpleNamespace(execution_lock=lambda:nullcontext())}
    monkeypatch.setattr(parent,'prepare',lambda:context);monkeypatch.setattr(parent,'unchanged',lambda _:None)
    monkeypatch.setattr(a,'core_parent',lambda:parent);monkeypatch.setattr(a,'activation_provenance',lambda _:deepcopy(expected))
    events=[];gpu_id=None
    def stage(context,manifest,*,gpu,job_id):
        nonlocal gpu_id
        value=deepcopy(p.report['gpu_stage' if gpu else 'audit_stage']);value['job_id']=job_id
        if gpu:gpu_id=job_id
        else:assert events==['gpu_cleaned'];value['result.json']['value']['gpu_stage_job_id']=gpu_id
        decorate(value,p.registration,p.root);path=qa/(job_id+'.json');parent.write(path,value)
        value=json.loads(path.read_bytes());marker(value,p.registration)
        events.append('gpu_cleaned' if gpu else 'audit_cleaned')
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage)
    result=a.execute();report=json.loads(Path(result['report']['path']).read_bytes());proof=a.validate_success(report,context=a.prepare())
    assert proof['state']=='windows_resume_capability_and_cleanup_verified' and proof['durable_checkpoint']['updates']==451
    assert proof['activation_provenance']==expected and proof['original_lab_history']==context['original_history']
    pin=report['gpu_report'];path=Path(pin['path']);value=json.loads(path.read_bytes());value['training_activation_provenance']={}
    path.write_bytes(c.canonical(value));pin['sha256']=c.digest(path.read_bytes())
    # Main derivative forgery is coherently rehashed; final stage marker remains authoritative.
    outer=Path(result['report']['path']);outer.write_bytes(c.canonical(report));ledger=json.loads((parent.ROOT/'run.json').read_bytes())
    ledger['attempts'][0]['report']['sha256']=c.digest(outer.read_bytes());(parent.ROOT/'run.json').write_bytes(c.canonical(ledger))
    with pytest.raises(ValueError):a.validate_success(report,context=a.prepare())


def test_frozen_math_io_guard_and_worker_are_byte_unchanged():
    assert c.digest((PROJECT/c.SOURCES['io']).read_bytes())=='25e40196950a87a2328da7f6b7c35a5ce0a31e6984ee2791a53d9e834fc368de'
    assert c.digest((PROJECT/c.SOURCES['worker']).read_bytes())=='55dbe04cac8cff11faf49c39c84843fe26dc01be543ceb4bcff98bff4e7ec39e'
    assert c.digest((PROJECT/'mnc_harness/adapters/dfine_worker_v5.py').read_bytes())==c.A5_SHA
    assert c.digest((PROJECT/'mnc_harness/dfine_training.py').read_bytes())==c.GEOMETRY_SHA
    assert all(c.digest((PROJECT/c.SOURCES[k]).read_bytes())==pin for k,pin in c.FIXED_CONTROL_SOURCES.items())
