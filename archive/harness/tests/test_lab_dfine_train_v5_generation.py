"""Actual small immutable metadata and exact production reaper; no ML/SSH."""
import hashlib
import json
from pathlib import Path
import stat
from types import SimpleNamespace
import pytest
from mnc_harness import lab_training_guard_v5 as guard
from mnc_harness.adapters import dfine_worker_v5 as worker
from test_dfine_checkpoint_transaction import store,publish
from test_lab_dfine_train_v5_client import train


def test_generated_metadata_reader_reads_only_tiny_pointer_closure_and_stats_other_payloads(store):
    folder=store.folder;store.folder=folder/'training';store.folder.mkdir()
    publish(store,epoch=1,index=0);publish(store,epoch=2,index=0)
    calls=[]
    def content(path,limit,expected=None):
        calls.append(Path(path));raw=Path(path).read_bytes()
        assert len(raw)<=limit
        if expected is not None:assert hashlib.sha256(raw).hexdigest()==expected
        return raw
    namespace={'folder':folder,'audit':{},'pathlib':__import__('pathlib'),'stat':stat,'hashlib':hashlib,'json':json,
        'directory':lambda p:None,'content':content,'host_pressure':lambda:None}
    exec(compile(train.generation_metadata_reader(),'<reviewed generation metadata reader>','exec'),namespace)
    audit=namespace['audit'];assert len(audit['checkpoint_related_metadata'])==4
    assert all(p.suffix=='.json' for p in calls)
    assert audit['checkpoint_receipt']['value']['updates']==126
    assert audit['checkpoint_readback'] if 'checkpoint_readback' in audit else True
    assert len(audit['checkpoint_related_payloads'])==1
    assert namespace['checkpoint'].name.startswith('checkpoint-u00000126-')
    assert all(row['raw_base64'] and row['identity']['uid']==1015 for row in audit['checkpoint_related_metadata'])


def test_absent_generation_remains_missing_not_zero_or_legacy_pair(tmp_path):
    ns={'folder':tmp_path,'audit':{},'pathlib':__import__('pathlib'),'stat':stat,'hashlib':hashlib,'json':json,
        'directory':lambda p:None,'content':lambda *a:pytest.fail('No checkpoint exists'),'host_pressure':lambda:None}
    exec(compile(train.generation_metadata_reader(),'<missing metadata fixture>','exec'),ns)
    assert ns['checkpoint'] is None and ns['audit']['checkpoint_related_metadata']==[]


@pytest.mark.parametrize('name',[
    'test_known_exact_zombie_reaped_through_popen_then_twice_absent',
    'test_unknown_first_observation_does_not_invent_identity_even_when_main_popen_was_previously_registered',
    'test_wait_does_not_suffice_when_proc_still_present',
    'test_wait_timeout_or_permission_is_fatal_not_retirement',
    'test_snapshot_to_known_main_exit_rebuilds_all_controls_after_reap'])
def test_actual_validated_known_popen_reaper_runs_in_training_namespace(tmp_path,monkeypatch,name):
    import test_lab_owned_worker_reap_guard as original
    monkeypatch.setattr(original,'guard',guard)
    getattr(original,name)(tmp_path,monkeypatch)


@pytest.mark.parametrize('mutation',[None,'active','immutable','approval','guardian'])
def test_old_remote_claim_raw_bytes_are_retained_and_bound_before_new_claim(tmp_path,monkeypatch,mutation):
    monkeypatch.setattr(train,'GUARD_SHA',guard.hash_file(guard.__file__))
    context=train.parent_evidence();e=context['fit_evidence'];job='00000000-0000-4000-8000-bd7662a5eeb4'
    predecessor,_=train.recovery_predecessor(context['recovery'],job,e,guard)
    approval=train.approval(job,train.RECOVERY_RUN_ID,1,e['gpu_uuid'],guard.shared_training_policy(shared_authorized_ref='explicit fixture'),
        e,context['plan'],'a'*64,predecessor,'b'*64)
    project=Path(__file__).parents[1]
    basic=json.loads((project/'qa-output/lab-cleanup/00000000-0000-4000-8000-5b95028fe82a-basic-00000000-0000-4000-8000-3b4aae9a3e07.json').read_bytes())
    old_guardian=basic['audits'][0]['audit']['receipt']['guardian']
    old={'schema_version':1,'scope':guard.TRAINING_SCOPE,'claim_key':guard.LEGACY_CLAIM_KEY,'training_run_id':guard.RECOVERY_RUN_ID,
        'chunk_index':0,'job_id':guard.RECOVERY_ORIGINAL_JOB,'approval_sha256':guard.LEGACY_APPROVAL_SHA256,
        'guardian':old_guardian,'prior_chunk_report':None,'state':'reserved_pending_external_cleanup'}
    raw=guard.canonical(old).encode();assert len(raw)==690 and hashlib.sha256(raw).hexdigest()==guard.LEGACY_CLAIM_SHA256
    folder=tmp_path/'claims';folder.mkdir();previous=folder/('chunk-000000-'+guard.RECOVERY_ORIGINAL_JOB+'.json')
    previous.write_bytes(raw);(folder/'active.json').write_bytes(raw)
    approval['binding_migration']['previous_claim']['path']=str(previous)
    if mutation=='immutable':previous.write_bytes(raw+b' ')
    if mutation in ('active','approval','guardian'):
        changed=json.loads(raw)
        if mutation=='active':changed['state']='unknown'
        if mutation=='approval':changed['approval_sha256']='0'*64
        if mutation=='guardian':changed['guardian']['start_ticks']+=1
        (folder/'active.json').write_bytes(guard.canonical(changed).encode())
    def content(path,uid,*,limit,expected_sha256):
        data=Path(path).read_bytes()
        if len(data)>limit or hashlib.sha256(data).hexdigest()!=expected_sha256:raise ValueError('explicit own fixture rawpin changed')
        return data
    monkeypatch.setattr(guard,'_runtime_stat',lambda path,*a,**k:Path(path).lstat())
    monkeypatch.setattr(guard,'_runtime_bytes',content)
    monkeypatch.setattr(guard,'_training_ledger_directory',lambda *a:folder)
    cwd=guard.RECOVERY_RUN_ID;spec=SimpleNamespace(cwd=cwd,own_uid=1015,unit='fixture-own.service',
        job_id=job,command=SimpleNamespace(training_approval_pin=('/fixture/approval.json','c'*64)))
    identity=guard.ProcessIdentity(pid=888,uid=1015,start_ticks=999,pgid=888,cwd=cwd,cgroup='/owned/fixture-own.service')
    if mutation is not None:
        with pytest.raises(ValueError):guard.claim_training_chunk(spec,approval,identity_reader=lambda _:identity)
        assert not list(folder.glob('chunk-000001-*'))
    else:
        guard.claim_training_chunk(spec,approval,identity_reader=lambda _:identity)
        assert previous.read_bytes()==raw
        new=json.loads((folder/'active.json').read_bytes())
        assert new['previous_claim']['sha256']==guard.LEGACY_CLAIM_SHA256
        assert new['binding_migration']['migration_parent_report']==predecessor['cpu_parent_report']
        assert new['binding']==e['binding'] and new['lineage_binding']==e['legacy_binding']


@pytest.mark.parametrize('restart',[False,True])
def test_pressure_driver_persists_cpu_uuid_before_execution_and_never_replays_unknown_restart(tmp_path,monkeypatch,restart):
    from mnc_harness import resource_yield_recovery as core
    job='00000000-0000-4000-8000-bd7662a5eeb4';cpu_job='00000000-0000-4000-8000-b454f82c5857'
    report={'job_id':job};(tmp_path/(job+'.json')).write_text(json.dumps(report))
    monkeypatch.setattr(train,'QA',tmp_path);events=[];value={}
    def state(name):return {'state':name,'yield_id':'a'*64,'active_protected_job_id':cpu_job if name=='protected_execution_inflight' else None,
        'next_poll_seconds':0,'workflow_ref':{'explicit_fixture':True}}
    steps=iter(['awaiting_protected_verification','protected_execution_inflight','ready_for_successor_claim','successor_intent_reserved'])
    def record(status):events.append(('persist',status['state']));value['active_protected_job_id']=status['active_protected_job_id']
    ledger=SimpleNamespace(record_yield_status=record,attach_resource_yield=lambda proof:events.append(('successor',proof)))
    def run(identifier):
        assert value['active_protected_job_id']==cpu_job and events[-1]==('persist','protected_execution_inflight')
        events.append(('cpu',cpu_job));return state('awaiting_fresh_admission')
    coordinator=SimpleNamespace(observe_yield=lambda pin:state('protected_execution_inflight' if restart else 'waiting_resources'),
        advance=lambda _:state(next(steps)),run_protected=run)
    module=SimpleNamespace(_sources=lambda:(None,SimpleNamespace(QA=tmp_path/'cpu-missing'),None))
    monkeypatch.setattr(train,'yield_modules',lambda:(core,module,None,None))
    monkeypatch.setattr(train,'yield_coordinator',lambda _:coordinator)
    monkeypatch.setattr(train,'verified_yield_successor',lambda *a:{'explicit_typed_receipt_fixture':True})
    assert train.continue_resource_yield({},ledger,report) is (not restart)
    if restart:
        assert value['active_protected_job_id']==cpu_job and not [e for e in events if e[0]=='cpu']
    else:assert [e for e in events if e[0]=='cpu']==[('cpu',cpu_job)] and events[-1][0]=='successor'
