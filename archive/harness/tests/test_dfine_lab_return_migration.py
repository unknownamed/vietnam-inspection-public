"""Metadata and exact typed fake tensor bytes only; no Torch/SSH/model work."""
from array import array
from copy import deepcopy
import builtins
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import pytest
from contextlib import contextmanager
from mnc_harness import dfine_lab_return_migration as c
from test_dfine_windows_training import module


@pytest.fixture(scope='module')
def metadata():
    original=Path.open;imported=builtins.__import__
    def no_payload(path,*a,**k):
        if path.suffix=='.pth':raise AssertionError('metadata may not read checkpoint bytes')
        return original(path,*a,**k)
    def no_ml(name,*a,**k):
        if name.split('.')[0] in ('torch','torchvision'):raise AssertionError('metadata may not import ML')
        return imported(name,*a,**k)
    Path.open=no_payload;builtins.__import__=no_ml
    try:return c.retained650_context()
    finally:Path.open=original;builtins.__import__=imported


def test_actual650_metadata_binding_only_history_and_uncommitted_tail(metadata):
    p=metadata['plan'];assert p['updates']==650 and p['committed_exposures']==10300 and p['cursor']=={'epoch':10,'index':320}
    assert {k for k in p['old_binding'] if p['old_binding'][k]!=p['new_binding'][k]}=={'runtime_pins_fingerprint'}
    assert p['new_binding']['runtime_pins_fingerprint']=='7fc78218b9f435b9f83f5c412c79de632462a6bccf36699405b012c8e4cec748'
    assert len(p['history']['windows_original_five_attempts'])==5 and len(p['history']['lab_original_four_attempts'])==4
    assert p['history']['tail_exposures_to_recompute']==317 and p['history']['tail_is_durable_checkpoint'] is False
    assert p['history']['windows_observed_tail']['last_observed_updates']==669
    assert p['history']['windows_source_recovery']['elapsed_wall_seconds']==338.60999999998603
    assert p['runtime_registration']['file_count']==21218 and p['future_training_bitwise_identity_claimed'] is False
    assert p['training_resume_authorized'] is False and p['rng_reset_allowed'] is False


@pytest.mark.parametrize('field,value',[('updates',450),('updates',651),('updates',True),('committed_exposures',10617),
    ('cursor',{'epoch':0,'index':0}),('rng_reset_allowed',True),('training_resume_authorized',True),('future_training_bitwise_identity_claimed',True)])
def test_no_rollback_reset_unqualified_advance_or_future_bitidentity(metadata,field,value):
    p=deepcopy(metadata['plan']);p[field]=value
    with pytest.raises(ValueError):c.validate_plan(p)


def test_execution_latest_gate_rejects_new_local_progress_without_modifying_originals(metadata,tmp_path,monkeypatch):
    before=[(c.PROJECT/'qa-output/dfine-windows-training-v4-ef4be-pre-recovery-run.json').read_bytes(),(c.PROJECT/c.LAB_LEDGER).read_bytes()]
    # Explicit temporary metadata copies, never rewind either original ledger.
    for name,raw in zip((c.WINDOWS_LEDGER,c.LAB_LEDGER),before):
        path=tmp_path/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    tip={'selected_backend':'lab_cuda','active':None,'latest':{'source_report':{'sha256':c.RECOVERY_REPORT[1]},'payload_sha256':c.SOURCE_SHA,**c.PROGRESS}}
    context={'plan':metadata['plan'],'windows_validator':SimpleNamespace(unchanged=lambda _:None),'windows_context':{},
        'backend_owner':SimpleNamespace(require_latest=lambda *a,**k:None,read=lambda *a,**k:(tip,'a'*64)),'registry_expected_sid':'S-1-fixture','registry_sid_reader':lambda path:'S-1-fixture'}
    assert c.current_latest(tmp_path,context) is True
    value=json.loads(before[0]);value['attempts'].append({'explicit_new_qualified_update':700})
    (tmp_path/c.WINDOWS_LEDGER).write_bytes(c.canonical(value))
    with pytest.raises(ValueError,match='source_or_evidence_changed'):c.current_latest(tmp_path,context)
    assert before[1]==(c.PROJECT/c.LAB_LEDGER).read_bytes()


class Tensor:
    def __init__(self,values,kind='f'):
        self.values=array(kind,values);self.device=SimpleNamespace(type='cpu');self.layout='strided';self.is_quantized=False
        self.dtype='torch.uint8' if kind=='B' else 'torch.float32';self.shape=(len(values),)
    def detach(self):return self
    def contiguous(self):return self
    def numpy(self):return self.values
    def is_complex(self):return False


@pytest.fixture
def state(metadata):
    context=metadata['windows_context'];settings=json.loads(context['settings_raw']);p=metadata['plan']
    return {'schema_version':1,'purpose':'training','settings':settings,'binding':deepcopy(p['old_binding']),
        'checkpoint_protocol':p['checkpoint_protocol'],**deepcopy(c.PROGRESS),**c.PRECISION,'gradients_pending':False,
        'model':{'weights':Tensor([1.,-0.])},'optimizer':{'state':{0:{'step':Tensor([650.])}},'param_groups':[{'params':[0]}]},
        'scaler':{},'python_rng':(3,tuple([0]*624+[624]),None),'torch_rng':Tensor([1,2,3],'B'),'cuda_rng':[Tensor([4,5,6],'B')]}


def state_tools():
    reference=c.module(c.PROJECT,c.REFERENCE,'_return_test_actual_typed_fingerprint')
    monitor=SimpleNamespace(sample=lambda:None);torch=SimpleNamespace(Tensor=Tensor,strided='strided')
    return reference,monitor,torch


def test_exact_original_fingerprint_preserves_model_optimizer_rng_signedzero_and_binding_only(metadata,state):
    reference,monitor,torch=state_tools();before=deepcopy(state)
    new,fp=c.rebind_state(state,metadata['plan'],torch,monitor,reference)
    assert new['model'] is state['model'] and new['optimizer'] is state['optimizer'] and new['cuda_rng'] is state['cuda_rng']
    assert new['binding']==metadata['plan']['new_binding'] and state['binding']==before['binding']
    proof=c.verify_reload(state,new,deepcopy(new),metadata['plan'],torch,monitor,reference)
    assert proof['source']==proof['after_cpu_reload']==fp and proof['all_preserved_fields_equal'] is True
    assert proof['rng_restored'] is False and proof['future_training_bitwise_identity_claimed'] is False


@pytest.mark.parametrize('mutation',['model','optimizer','torch_rng','cuda_rng','python_rng','signed_zero','cursor','dtype'])
def test_reloaded_state_mutation_never_passes_byte_equality(metadata,state,mutation):
    reference,monitor,torch=state_tools();new,_=c.rebind_state(state,metadata['plan'],torch,monitor,reference);reload=deepcopy(new)
    if mutation=='model':reload['model']['weights'].values[0]=2
    elif mutation=='optimizer':reload['optimizer']['state'][0]['step'].values[0]=0
    elif mutation=='torch_rng':reload['torch_rng'].values[0]=0
    elif mutation=='cuda_rng':reload['cuda_rng'][0].values[0]=0
    elif mutation=='python_rng':reload['python_rng']=(3,tuple([1]*624+[624]),None)
    elif mutation=='signed_zero':reload['model']['weights'].values[1]=0.
    elif mutation=='cursor':reload['cursor']['index']=0
    else:reload['model']['weights'].dtype='torch.float64'
    with pytest.raises(ValueError,match='not_byte_equal'):c.verify_reload(state,new,reload,metadata['plan'],torch,monitor,reference)


def test_source_rng_structure_is_validated_without_restore_or_reset(metadata,state):
    reference,monitor,torch=state_tools();state['cuda_rng']=[]
    with pytest.raises(ValueError,match='rng_schema'):c.rebind_state(state,metadata['plan'],torch,monitor,reference)


@pytest.fixture
def completed_result(metadata):
    import base64
    p=metadata['plan'];job='00000000-0000-4000-8000-576f18824476';cwd=c.ROOT+'/'+job;generation='checkpoint-u00000650-'+'1'*32
    state={'algorithm':'typed_containers_and_exact_cpu_tensor_bytes_sha256_v1','sha256':'a'*64,'tensor_count':3,'tensor_bytes':20,'container_count':5,'scalar_count':10}
    helper_sha=c.digest((c.PROJECT/'tools/migrate-dfine-lab-return-checkpoint.py').read_bytes())
    contract_sha=c.digest((c.PROJECT/'mnc_harness/dfine_lab_return_migration.py').read_bytes())
    att={'purpose':c.PURPOSE,'plan_sha256':c.fingerprint(p),'old_binding':p['old_binding'],'new_binding':p['new_binding'],
        'source_state':state,'migration_helper_sha256':helper_sha,'actual_publication_function_sha256':c.A5_SHA,
        'allowed_changes':['binding.runtime_pins_fingerprint'],'rng_restored':False,'future_training_bitwise_identity_claimed':False,'training_resume_authorized':False}
    shared={'schema_version':1,'checkpoint_protocol':p['checkpoint_protocol'],'generation_id':generation,'settings_sha256':c.SETTINGS_SHA,
        **c.PROGRESS,**c.PRECISION,'gradients_pending':False,'publication_source_sha256':c.A5_SHA,'migration_attestation_sha256':c.fingerprint(att)}
    side={**shared,'purpose':'training','binding':p['new_binding'],'path':generation+'.pth','sha256':'c'*64,'bytes':751602840}
    def row(path,value):
        raw=c.canonical(value);return {'path':path,'sha256':c.digest(raw),'bytes':len(raw),'raw_base64':base64.b64encode(raw).decode(),'value':value,
            'identity':{'device':1,'inode':2,'uid':1015,'mode':'0600','nlink':1,'regular_file':True}}
    def rel(suffix,record):return {'path':'checkpoints/'+generation+suffix,'sha256':record['sha256'],'bytes':record['bytes']}
    sr=row(cwd+'/training/checkpoints/'+generation+'.receipt.json',side)
    commit={**shared,'purpose':'dfine_training_checkpoint_commit_v1','payload':{'path':'checkpoints/'+generation+'.pth','sha256':'c'*64,'bytes':751602840},
        'receipt':rel('.receipt.json',sr),'previous_commit':None,'binding_sha256':c.fingerprint(p['new_binding'])}
    cr=row(cwd+'/training/checkpoints/'+generation+'.commit.json',commit)
    pointer={'schema_version':1,'purpose':'dfine_training_checkpoint_pointer_v1','checkpoint_protocol':p['checkpoint_protocol'],
        'selection':'latest','generation_id':generation,'commit':rel('.commit.json',cr)}
    pr=row(cwd+'/training/latest.checkpoint.json',pointer)
    checkpoint={'path':cwd+'/training/checkpoints/'+generation+'.pth','sha256':'c'*64,'bytes':751602840}
    runtime={'state':'full_exact_inventory_and_sha256_verified','registration':p['runtime_registration'],
        **{k:p['runtime_registration'][k] for k in ('file_count','site_bytes','tree_sha256')},'directory_count':100}
    inputs={'image_count':542,'train_member_fingerprint':p['new_binding']['train_member_fingerprint'],
        'source_tree_fingerprint':p['new_binding']['source_tree_fingerprint'],'settings_sha256':c.SETTINGS_SHA}
    value={'state':c.STATE,'job_id':job,'plan_sha256':c.fingerprint(p),'source_payload_sha256_before':c.SOURCE_SHA,
        'source_payload_sha256_after':c.SOURCE_SHA,'source_identity_stable':True,'runtime_before':runtime,'runtime_after':deepcopy(runtime),
        'inputs_before':inputs,'inputs_after':deepcopy(inputs),'state_equality':{'all_preserved_fields_equal':True,'source':state,
        'before_serialization':deepcopy(state),'after_cpu_reload':deepcopy(state)},'attestation':att,'helper_sha256':helper_sha,'contract_sha256':contract_sha,
        'source_pins_before':deepcopy(c.TRANSACTION_PINS),'source_pins_after':deepcopy(c.TRANSACTION_PINS),
        'cpu_pressure_checks':100,'maximum_cpu_pressure_sample_gap_seconds':.1,'durable_checkpoint':{**checkpoint,'binding':p['new_binding'],**c.PROGRESS},
        'destination':{'checkpoint':checkpoint,'payload_bytes_reverified':True,'checkpoint_pointer':pr,'checkpoint_commit':cr,'checkpoint_receipt':sr},
        **{k:False for k in ('gpu_context_created','rng_restored','model_constructed','optimizer_constructed','training_resume_authorized',
            'old_ledgers_modified','future_training_bitwise_identity_claimed')}}
    return value,p,job


def test_completed_cpu_result_has_positive_full_inventory_inputs_and_actual_a5_publication(completed_result):
    value,p,job=completed_result;proof=c.validate_result(value,p,job)
    assert proof['updates']==650 and proof['binding']==p['new_binding'] and proof['pointer']['sha256']==value['destination']['checkpoint_pointer']['sha256']
    assert value['attestation']['migration_helper_sha256']!=value['attestation']['actual_publication_function_sha256']


@pytest.mark.parametrize('mutation',['runtime_empty','runtime_count','inputs_empty','inputs_541','no_fd_identity','rng_changed',
    'metadata_sha','metadata_sid','old_path','model_constructed','monitor_stale','fake_publisher'])
def test_incomplete_or_changed_actual_cpu_result_never_qualifies(completed_result,mutation):
    value,p,job=deepcopy(completed_result)
    if mutation=='runtime_empty':value['runtime_before']=value['runtime_after']={}
    elif mutation=='runtime_count':value['runtime_before']['file_count']=value['runtime_after']['file_count']=1
    elif mutation=='inputs_empty':value['inputs_before']=value['inputs_after']={}
    elif mutation=='inputs_541':value['inputs_before']['image_count']=value['inputs_after']['image_count']=541
    elif mutation=='no_fd_identity':value['source_identity_stable']=False
    elif mutation=='rng_changed':value['state_equality']['after_cpu_reload']['sha256']='0'*64
    elif mutation=='metadata_sha':value['destination']['checkpoint_receipt']['sha256']='0'*64
    elif mutation=='metadata_sid':value['destination']['checkpoint_commit']['identity']['uid']=0
    elif mutation=='old_path':value['durable_checkpoint']['path']='/tmp/old450.pth'
    elif mutation=='model_constructed':value['model_constructed']=True
    elif mutation=='monitor_stale':value['maximum_cpu_pressure_sample_gap_seconds']=2.1
    else:value['attestation']['actual_publication_function_sha256']='0'*64
    with pytest.raises(ValueError):c.validate_result(value,p,job)


def test_parent_and_worker_default_inert_and_registration_closed(tmp_path,monkeypatch):
    parent=module('tools/run-lab-dfine-return-migration.py','_return_test_inert_parent')
    worker=module('tools/migrate-dfine-lab-return-checkpoint.py','_return_test_inert_worker')
    monkeypatch.setattr(parent,'execute',lambda:pytest.fail('default invocation must not execute'))
    monkeypatch.setattr(worker,'run',lambda _:pytest.fail('default invocation must not execute'))
    assert parent.main([])==worker.main([])==0
    monkeypatch.setattr(parent,'REGISTRATION_SHA',None)
    with pytest.raises(ValueError,match='future_operational_proof_and_sources_not_registered'):parent.prepare()
    assert not list(tmp_path.iterdir())


def test_postmetadata_failure_retains_first_cleanup_and_still_observes_second(monkeypatch):
    parent=module('tools/run-lab-dfine-return-migration.py','_return_test_postaudit');events=[]
    def remote(client,script,constants,**kwargs):
        if script=='POST':events.append('audit');return {'observed_monotonic':len(events)}
        events.append('metadata');raise ValueError('explicit_fixture_malformed_metadata')
    cuda=SimpleNamespace(POST_AUDIT='POST',COMMON='COMMON',audit_constants=lambda spec:{},remote_json=remote)
    result=parent.post_audit(None,None,{'cuda':cuda},record_basic=lambda audit:events.append('basic_saved'))
    assert events==['audit','basic_saved','metadata','audit']
    assert len(result['cleanup_observations'])==2 and result['metadata_error_type']=='ValueError'
    assert 'result_raw_base64' not in result


@pytest.mark.parametrize('cleanup_unknown',[False,True])
@pytest.mark.parametrize('completed_fixture',[False,True])
def test_real_main_recipe_upload_until_inert_dispatch_preserves_global_locks_and_old_ledgers(metadata,completed_result,tmp_path,monkeypatch,cleanup_unknown,completed_fixture):
    import base64
    from uuid import UUID
    from dataclasses import asdict
    parent=module('tools/run-lab-dfine-return-migration.py','_return_test_real_main');parent.c=c
    guard=c.module(c.PROJECT,c.CPU_GUARD,'_return_test_actual_spec_types');guard.pressure_reasons=lambda *a,**k:[]
    locks=[];calls=[];uploads={};before=[(c.PROJECT/'qa-output/dfine-windows-training-v4-ef4be-pre-recovery-run.json').read_bytes(),(c.PROJECT/c.LAB_LEDGER).read_bytes()]
    @contextmanager
    def held(name):
        locks.append(name)
        try:yield
        finally:assert locks.pop()==name
    class Stream:
        def __init__(self,path):self.path=path
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def write(self,raw):assert self.path not in uploads;uploads[self.path]=raw
    class Sftp:
        def mkdir(self,path,mode):assert mode==0o700 and locks==['original-f0-global','common-local']
        def file(self,path,mode):assert mode=='wx';return Stream(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):calls.append('sftp_closed')
    class Transport:
        def is_active(self):return True
        def open_session(self,**kwargs):
            assert locks==['original-f0-global','common-local'];calls.append('dispatch_boundary')
            if completed_fixture:return Channel()
            raise RuntimeError('explicit_fixture_no_remote_dispatch')
    class Channel:
        def exec_command(self,command):
            assert locks==['original-f0-global','common-local'];calls.append('explicit_fake_guard_dispatch')
        def sendall(self,raw):assert raw==b'lease\n'
        def exit_status_ready(self):return True
        def recv_exit_status(self):return 0
        def shutdown_write(self):calls.append('lease_closed')
        def close(self):pass
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):return Transport()
        def close(self):assert locks==['original-f0-global','common-local'];calls.append('ssh_closed')
    plan=metadata['plan'];reg={'sources':{'helper':{'path':'tools/migrate-dfine-lab-return-checkpoint.py','sha256':parent.sha(parent.HELPER)},
        'contract':{'path':'mnc_harness/dfine_lab_return_migration.py','sha256':parent.sha(parent.CONTRACT)}}}
    cuda=SimpleNamespace(PYTHON='/usr/bin/python3.10',PYTHON_SHA='a'*64,RUNTIME=c.RUNTIME_ROOT,SETUP='SETUP',PREFLIGHT='PREFLIGHT',
        LOCK_SHA='b'*64,INPUT_SHA='c'*64,INSTALLER_SHA='d'*64,connect=lambda:Client(),
        typed_snapshot=lambda row:row,registration_from_preflight=lambda *args:guard.LinuxRuntimeRegistration(**plan['runtime_registration']),
        evaluate_cleanup=lambda *args:{'cleanup_verified':not cleanup_unknown})
    def remote(client,script,*args,**kwargs):
        assert locks==['original-f0-global','common-local'];calls.append(script)
        if script=='SETUP':return {'own_uid':1015,'root':c.ROOT,'python_sha256':'a'*64,'python_version':[3,10,12],'isolated':True,'no_site':True}
        if script=='PREFLIGHT':return {'baseline':{},'current':{},'observed_monotonic':1}
        pytest.fail('unexpected remote request')
    cuda.remote_json=remote
    context={**metadata,'windows_history_raw':before[0],'registration':reg,'cuda':cuda,'guard':guard,'preparation':{'preparation_pins':[]},'finalizer':{},'finalizer_report':{},'source_pins':{}}
    context['windows_context']={**metadata['windows_context'],'migration':SimpleNamespace(same_lab_run_lock=lambda:held('original-f0-global')),
        'support':SimpleNamespace(execution_lock=lambda:held('common-local'))}
    tip={'revision':0,'latest':{'source_report':{'sha256':c.RECOVERY_REPORT[1]},'payload_sha256':c.SOURCE_SHA,**c.PROGRESS},'selected_backend':'lab_cuda','active':None}
    def cas(root,pin,value,**kwargs):
        nonlocal tip
        assert locks==['original-f0-global','common-local'] and value['latest']==tip['latest'];tip=value;return tip,'b'*64
    context.update(backend_owner=SimpleNamespace(require_latest=lambda *a,**k:(tip,'a'*64),read=lambda *a,**k:(tip,'b'*64),compare_exchange=cas),
        registry_expected_sid='S-1-fixture',registry_sid_reader=lambda path:'S-1-fixture')
    parent.QA=tmp_path/'qa';parent.LOCAL_ROOT=tmp_path/'continuation';parent.REGISTRATION_SHA='f'*64
    monkeypatch.setattr(parent,'prepare',lambda:context)
    monkeypatch.setattr(parent,'uuid4',lambda:UUID(completed_result[2]))
    fake_root=tmp_path/'originals'
    for name,raw in zip((c.WINDOWS_LEDGER,c.LAB_LEDGER),before):
        path=fake_root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    monkeypatch.setattr(parent,'unchanged',lambda ctx,current=False:c.current_latest(fake_root,context) if current else None)
    monkeypatch.setattr(parent,'upload_source',lambda *a:{'bytes':c.SOURCE_BYTES,'sha256':c.SOURCE_SHA,'explicit_fixture_no_payload_read':True})
    result_raw=c.canonical(completed_result[0])
    monkeypatch.setattr(parent,'post_audit',lambda *a,**kw:{'cleanup_observations':[{'observed_monotonic':i,
        'receipt':{'state':'worker_succeeded','worker_cleanup_verified':True}} for i in (1,2)],
        'result_raw_base64':base64.b64encode(result_raw).decode(),'result_sha256':c.digest(result_raw)})
    value=parent.execute();qualified=completed_fixture and not cleanup_unknown
    assert value['state']==(c.STATE if qualified else 'not_qualified') and locks==[] and calls[-1]=='ssh_closed'
    report=json.loads(Path(value['report']['path']).read_bytes());spec=report['spec'];cwd=spec['cwd']
    assert spec['policy']['mode']=='cpu' and spec['policy']['lease_ttl_seconds']==5 and spec['policy']['max_runtime_seconds']==900
    assert spec['gpu_uuid'] is None and spec['guardian_sha256']==c.CPU_GUARD[1]
    assert spec['command']['entrypoint_sha256']==parent.sha(parent.HELPER)
    for path,pin in spec['command']['readonly_file_pins']:
        if path.startswith(cwd+'/'):assert c.digest(uploads[path])==pin
    assert json.loads(uploads[cwd+'/return-plan.json'])==plan
    assert uploads[cwd+'/windows-source-report.json']==metadata['source_raw']
    assert report['cleanup_verified'] is (not cleanup_unknown) and report['old_ledgers_unchanged'] is True
    owner=json.loads((parent.LOCAL_ROOT/'owner.json').read_bytes())
    assert (owner['active_protected_job_id'] is not None)==cleanup_unknown
    ledger=json.loads((parent.LOCAL_ROOT/'run.json').read_bytes())
    assert ledger['history']==plan['history'] and len(ledger['history']['lab_original_four_attempts'])==4
    assert len(ledger['history']['windows_original_five_attempts'])==5
    assert ledger['history']['windows_source_recovery']['elapsed_wall_seconds']==metadata['source_proof']['cpu_cost']
    assert ledger['history']['tail_exposures_to_recompute']==317
    assert ledger['initial_progress']==c.PROGRESS and ledger['initial_checkpoint']['sha256']==c.SOURCE_SHA
    assert ledger['global_lock_identity']==c.IDENTITY and ledger['cpu_migration_advances_global_training_tip'] is False
    assert ledger['binding_migration_attempts']==[parent.cpu_ledger_row(report,Path(value['report']['path']))]
    assert (ledger['active_protected_job_id'] is not None)==cleanup_unknown and ledger['training_attempts']==[]
    assert (tip['active'] is not None)==cleanup_unknown
    assert tip['latest']['source_report']['sha256']==c.RECOVERY_REPORT[1] and tip['latest']['payload_sha256']==c.SOURCE_SHA
    assert report['elapsed_wall_seconds']>0
    if qualified:
        assert parent.validate_success(report,context=context)['durable_checkpoint']['updates']==650
        assert report['qualification']['training_resume_authorized'] is False
    else:assert report['qualification_error_type']=='ValueError'
    assert before[1]==(c.PROJECT/c.LAB_LEDGER).read_bytes()
    count=len(calls)
    # A new registration is not permission to discard the prior cost/claim.
    parent.REGISTRATION_SHA='e'*64
    with pytest.raises(FileExistsError):parent.execute()
    assert len(calls)==count


@pytest.mark.parametrize('mutation',[None,'old_cost','cpu_cost','report_pin'])
def test_historical_replay_preserves_original_and_migration_costs_after_training_suffix(metadata,tmp_path,monkeypatch,mutation):
    parent=module('tools/run-lab-dfine-return-migration.py','_return_test_history_replay');parent.c=c
    parent.QA=tmp_path/'qa';parent.QA.mkdir();parent.LOCAL_ROOT=tmp_path/'continuation';parent.LOCAL_ROOT.mkdir()
    parent.REGISTRATION_SHA='f'*64;job='00000000-0000-4000-8000-576f18824476';proof={'explicit_fixture_execution_proof':True}
    report={'job_id':job,'state':c.STATE,'plan':metadata['plan'],'registration_sha256':parent.REGISTRATION_SHA,
        'qualification':proof,'elapsed_wall_seconds':123.5,'cleanup_verified':True}
    path=parent.QA/(job+'.json');path.write_bytes(c.canonical(report))
    recipe=c.fingerprint({'registration':parent.REGISTRATION_SHA,'plan':metadata['plan']})
    (parent.LOCAL_ROOT/'claims').mkdir();(parent.LOCAL_ROOT/'claims'/(recipe+'.json')).write_bytes(
        c.canonical({'job_id':job,'state':'reserved_never_reset'}))
    ledger={**parent.ledger_anchor(metadata),'binding_migration_attempts':[parent.cpu_ledger_row(report,path)],
        'active_protected_job_id':'explicit_later_owned_training','training_attempts':[{'explicit_future_suffix':True}]}
    if mutation=='old_cost':ledger['history']=deepcopy(ledger['history']);ledger['history']['windows_original_five_attempts'][0]['elapsed_wall_seconds']=0
    elif mutation=='cpu_cost':ledger['binding_migration_attempts'][0]['elapsed_wall_seconds']=0
    elif mutation=='report_pin':ledger['binding_migration_attempts'][0]['report']['sha256']='0'*64
    (parent.LOCAL_ROOT/'run.json').write_bytes(c.canonical(ledger))
    monkeypatch.setattr(parent,'validate_execution',lambda *a,**k:proof)
    if mutation is None:
        result=parent.validate_success(report,context=metadata)
        assert result['cpu_report']['sha256']==c.digest(path.read_bytes()) and result['elapsed_wall_seconds']==123.5
    else:
        with pytest.raises(ValueError,match='continuation_history_or_cpu_cost_changed'):parent.validate_success(report,context=metadata)
