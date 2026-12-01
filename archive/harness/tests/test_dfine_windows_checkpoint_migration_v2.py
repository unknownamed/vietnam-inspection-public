"""No Torch/native Job/network: explicit fake tensors + small real publications."""
import ast
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_windows_checkpoint_migration_v2 as c
from mnc_harness import dfine_checkpoint_migration as reference
from mnc_harness.adapters import dfine_worker_v5 as a5
from test_dfine_checkpoint_migration import TORCH, Tensor, Monitor

ROOT=Path(__file__).resolve().parents[1]


def load(relative,name):
    spec=importlib.util.spec_from_file_location(name,ROOT/relative);module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module);return module


@pytest.fixture(scope='module')
def actual_source():
    # Real immutable CPU proof, replayed by its actual frozen pure validator.
    lab=c.load_verified(ROOT/'mnc_harness/dfine_observability_recovery.py',c.LAB_CONTRACT_SHA,'_win_migration_test_actual_lab')
    guard=c.load_verified(ROOT/'mnc_harness/lab_owned_worker_reap_guard.py',c.LAB_GUARD_SHA,'_win_migration_test_actual_guard')
    raw=c.bounded_raw(ROOT/c.CPU_REPORT,c.CPU_REPORT_SHA)
    return c.qualified_lab_source(raw,contract=lab,guard=guard)


@pytest.fixture
def plan(actual_source):
    # These explicit fake fit/transfer adapters exercise shape and byte binding;
    # they are never application registrations or actual qualification claims.
    fit_raw=c.canonical({'explicit_test_fit':True});transfer_raw=c.canonical({'explicit_test_transfer':True})
    registration={'schema_version':1,'purpose':'reviewed_local_windows_checkpoint_migration_sources_v1','review_ref':'repository:explicit-test-only',
        'runtime_manifest_sha256':c.RUNTIME_SHA,'sources':{key:{'path':path,'sha256':'a'*64} for key,path in c.REGISTERED_SOURCES.items()},
        'fresh_fit_report':{'path':'qa-output/explicit-fit-fixture.json','sha256':c.digest(fit_raw)},
        'transfer_report':{'path':'qa-output/explicit-transfer-fixture.json','sha256':c.digest(transfer_raw)}}
    binding=c.windows_binding(actual_source['durable_checkpoint']['binding'],ROOT)
    def fit(*args,**kwargs):return {'state':'fresh_coco_fit_and_cleanup_verified','fit_probe_verified':True,'cleanup_verified':True,
        'gpu_cleanup_verified':True,'runtime_manifest_sha256':c.RUNTIME_SHA,'binding':binding,'probe_checkpoint_reuse_allowed':False,'training_qualified':False}
    def transfer(*args,**kwargs):return {'path':str(ROOT/'runtime/dfine-development/local-windows-source-450-v1/payload/source-checkpoint.pth'),
        'sha256':c.SOURCE_SHA,'bytes':c.SOURCE_BYTES,'identity':[1,2,3,4,5]}
    value=c.make_plan(actual_source,fit_raw,transfer_raw,registration,fit_validator=fit,transfer_validator=transfer,project=ROOT)
    return SimpleNamespace(value=value,registration=registration,fit_raw=fit_raw,transfer_raw=transfer_raw,fit=fit,transfer=transfer)


@pytest.fixture
def state(plan):
    from dataclasses import asdict
    return {'schema_version':1,'purpose':'training','binding':deepcopy(plan.value['old_binding']),'settings':asdict(a5.TrainSettings()),
        'model':{'weight':Tensor([.25,-0.0]),'anchors':Tensor([float('inf')])},
        'optimizer':{'state':{0:{'exp_avg':Tensor([1.,2.]),'step':Tensor([450.])}},'param_groups':[{'lr':.0001,'params':[0]}]},
        'scaler':{},**deepcopy(c.PROGRESS),'python_rng':(3,tuple(range(624))+(624,),None),'torch_rng':Tensor([1,2,3],'B'),
        'cuda_rng':[Tensor([4,5],'B')],'gradients_pending':False,'checkpoint_protocol':c.PROTOCOL,**c.PRECISION}


def test_actual_qualified450_and_unchanged_four_costs_are_bound_without_reading_weights(actual_source):
    cp=actual_source['durable_checkpoint']
    assert cp['sha256']==c.SOURCE_SHA and cp['bytes']==751602840
    assert {k:cp[k] for k in c.PROGRESS}==c.PROGRESS
    assert cp['purpose']=='training' and len(actual_source['original_ledger']['value']['attempts'])==4
    assert actual_source['lab_tensor_contents_reverified'] is False
    raw=c.bounded_raw(ROOT/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json',c.LAB_LEDGER_SHA,2*1024**2)
    history=c.validate_history(raw,actual_source)
    assert history['attempt_count']==4 and history['known_original_gpu_seconds']>4000


def test_only_explicit_runtime_binding_changes_without_rng_reset(plan,state):
    before=deepcopy(state);monitor=Monitor();migrated,fp=c.rebind_state(state,plan.value,TORCH,monitor,reference=reference)
    assert {k for k in state if state[k] is not migrated[k]}=={'binding'}
    assert state['binding']==before['binding'] and migrated['binding']==plan.value['new_binding']
    assert all(migrated[k] is state[k] for k in ('model','optimizer','python_rng','torch_rng','cuda_rng','cursor'))
    equality=c.verify_reload(state,migrated,deepcopy(migrated),plan.value,TORCH,monitor,reference=reference)
    assert equality['source']==equality['after_cpu_reload']==fp
    assert equality['rng_restored'] is False and equality['backend_training_bitwise_identity_claimed'] is False


@pytest.mark.parametrize('location',['model','optimizer','python_rng','torch_rng','cuda_rng','settings','cursor','scaler','precision','protocol','binding'])
def test_any_reloaded_preserved_field_change_rejects(plan,state,location):
    migrated,_=c.rebind_state(state,plan.value,TORCH,Monitor(),reference=reference);value=deepcopy(migrated)
    if location=='model':value['model']['weight'].values[0]+=.1
    elif location=='optimizer':value['optimizer']['state'][0]['step'].values[0]=0
    elif location=='python_rng':value['python_rng']=(3,(1,2,4),None)
    elif location=='torch_rng':value['torch_rng'].values[0]=9
    elif location=='cuda_rng':value['cuda_rng'][0].values[0]=9
    elif location=='settings':value['settings']['seed']=43
    elif location=='cursor':value['cursor']={'epoch':0,'index':0}
    elif location=='scaler':value['scaler']={'scale':1.}
    elif location=='precision':value['tf32_allowed']=True
    elif location=='protocol':value['checkpoint_protocol']='legacy'
    else:value['binding']['runtime_pins_fingerprint']='f'*64
    with pytest.raises(ValueError):c.verify_reload(state,migrated,value,plan.value,TORCH,Monitor(),reference=reference)


@pytest.mark.parametrize('field,value',[('updates',True),('updates',392),('committed_exposures',7131),
    ('cursor',{'epoch':7,'index':145}),('rng_reset_allowed',True),('training_resume_authorized',True),
    ('source_checkpoint',{'path':c.SOURCE_PATH,'sha256':'a'*64,'bytes':c.SOURCE_BYTES}),
    ('runtime_manifest_sha256','b'*64),('checkpoint_protocol','fit_probe_discarded')])
def test_plan_rejects_reset_noncommitted_foreign_or_implicit_backend_changes(plan,field,value):
    plan.value[field]=value
    with pytest.raises(ValueError):c.validate_plan(plan.value)


def test_binding_cannot_change_settings_data_model_or_coco(plan):
    plan.value['new_binding']['coco_initial_sha256']='c'*64
    with pytest.raises(ValueError,match='exact_plan'):c.validate_plan(plan.value)


def test_fit_false_or_transfer_byte_mismatch_cannot_be_promoted(plan,actual_source):
    def not_fit(*a,**k):return {**plan.fit(),'fit_probe_verified':False}
    with pytest.raises(ValueError,match='fresh_windows_fit'):
        c.make_plan(actual_source,plan.fit_raw,plan.transfer_raw,plan.registration,fit_validator=not_fit,transfer_validator=plan.transfer)
    def changed(*a,**k):return {**plan.transfer(),'sha256':'e'*64}
    with pytest.raises(ValueError,match='transferred_payload'):
        c.make_plan(actual_source,plan.fit_raw,plan.transfer_raw,plan.registration,fit_validator=plan.fit,transfer_validator=changed)


def test_raw_report_variant_and_unregistered_sources_fail_before_adapter_call(plan,actual_source):
    def forbidden(*a,**k):raise AssertionError('unregistered adapter must not be invoked')
    with pytest.raises(ValueError,match='registered_report_bytes'):
        c.make_plan(actual_source,plan.fit_raw+b' ',plan.transfer_raw,plan.registration,fit_validator=forbidden,transfer_validator=forbidden)
    plan.registration['sources']['fit_contract']['sha256']=None
    with pytest.raises(ValueError,match='not_registered'):
        c.make_plan(actual_source,plan.fit_raw,plan.transfer_raw,plan.registration,fit_validator=forbidden,transfer_validator=forbidden)


def test_cost_deletion_and_live_pointer_are_never_accepted(actual_source):
    raw=c.bounded_raw(ROOT/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json',c.LAB_LEDGER_SHA,2*1024**2)
    for mutate in (lambda v:v['attempts'][0].update(elapsed_wall_seconds=0),lambda v:v.update(active_job_id=c.LAB_JOB),
            lambda v:v['attempts'].pop(),lambda v:v.update(resource_yield_workflows=[])):
        value=c.parse(raw);mutate(value)
        with pytest.raises(ValueError,match='costs_required'):c.validate_history(c.canonical(value),actual_source)


@pytest.fixture
def publication(tmp_path,plan,state):
    worker=load('tools/migrate-dfine-windows-checkpoint-v2.py','_windows_migration_worker_test')
    monitor=Monitor();clock=SimpleNamespace(now=0.)
    def sleep(seconds):clock.now+=seconds
    files=worker.Files(c,monitor,'S-1-explicit-fixture',[tmp_path],clock=lambda:clock.now,sleep=sleep,
        sid_reader=lambda p:'S-1-explicit-fixture',replace=lambda a,b:a.replace(b),opener=lambda p:p.open('rb'))
    stored=[]
    def save(value,stream):stored.append(deepcopy(value));stream.write(b'explicit fake serializer; no Torch/model import')
    def load_state(stream,**kwargs):
        assert kwargs=={'map_location':'cpu','weights_only':True};assert stream.read()==b'explicit fake serializer; no Torch/model import'
        return deepcopy(stored[-1])
    torch=SimpleNamespace(**vars(TORCH),save=save,load=load_state,cuda=SimpleNamespace(is_initialized=lambda:False),
        serialization=SimpleNamespace(get_safe_globals=lambda:[]))
    return SimpleNamespace(worker=worker,files=files,torch=torch,folder=tmp_path/'training',state=state,plan=plan.value,stored=stored)


def publish(p,stage=lambda _:None):
    return p.worker.publish_generation(p.state,p.plan,p.torch,p.files,reference,p.folder,project=ROOT,stage=stage)


def test_small_real_immutable_generation_exact_a5_shape_and_reload_before_pointer(publication):
    p=publication;events=[];durable,records,equality=publish(p,events.append)
    assert events.index('cpu_reload_equal')<events.index('receipt_flushed')<events.index('pointer_published')
    assert durable['updates']==450 and durable['committed_exposures']==7130 and durable['binding']==p.plan['new_binding']
    pointer=records['checkpoint_pointer']['value'];commit=records['checkpoint_commit']['value'];side=records['checkpoint_receipt']['value']
    assert pointer['commit']['sha256']==c.fingerprint(commit)
    assert commit['receipt']['sha256']==c.fingerprint(side) and commit['payload']['sha256']==durable['sha256']
    assert side['purpose']=='training' and side['publication_source_sha256']==p.plan['migration_worker_sha256']
    assert side['publication_source_sha256']!=c.A5_SHA  # Never misattribute the Windows writer to frozen A5.
    assert commit['previous_commit'] is None and equality['all_preserved_fields_equal']
    assert p.state['binding']==p.plan['old_binding']
    with pytest.raises(ValueError,match='destination_must_be_absent'):publish(p)


@pytest.mark.parametrize('phase',['state_rebound','payload_flushed','cpu_reload_equal','attestation_flushed','receipt_flushed',
    'commit_flushed','before_pointer','pointer_published'])
def test_every_commit_window_interruption_keeps_source_and_never_final_qualification(publication,phase):
    p=publication
    def interrupt(name):
        if name==phase:raise InterruptedError('explicit bounded publication fault fixture')
    with pytest.raises(InterruptedError):publish(p,interrupt)
    assert p.state['binding']==p.plan['old_binding'] and p.state['updates']==450
    assert not (p.folder.parent/'migration-result.json').exists()
    pointer=p.folder/'latest.checkpoint.json'
    if phase=='pointer_published':
        assert pointer.exists() and json.loads(pointer.read_bytes())['generation_id'].startswith('checkpoint-u00000450-')
    else:assert not pointer.exists()


def test_reload_tensor_error_never_publishes_pointer_or_promotes_partial_candidate(publication):
    p=publication;original=p.torch.load
    def changed(*a,**k):
        value=original(*a,**k);value['cuda_rng'][0].values[0]=0;return value
    p.torch.load=changed
    with pytest.raises(ValueError,match='not_byte_equal'):publish(p)
    assert not (p.folder/'latest.checkpoint.json').exists()


def test_path_alias_link_and_owner_unknown_fail_closed(tmp_path):
    worker=load('tools/migrate-dfine-windows-checkpoint-v2.py','_windows_migration_io_test');p=tmp_path/'x';p.write_bytes(b'fixture')
    files=worker.Files(c,Monitor(),'expected',[tmp_path],sid_reader=lambda p:'different')
    with pytest.raises(ValueError,match='owner_changed'):files.hash(p)
    files.sid_reader=lambda p:'expected'
    import os
    os.link(p,tmp_path/'alias')
    with pytest.raises(ValueError,match='plain_identity'):files.hash(p)


def test_default_and_execute_registration_hold_do_not_create_locks_or_processes(monkeypatch,tmp_path,capsys):
    parent=load('tools/run-dfine-windows-checkpoint-migration-v2.py','_windows_migration_parent_test')
    monkeypatch.setattr(parent,'ROOT',tmp_path/'absent');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    assert parent.main([])==0
    assert parent.main(['--execute'])==2
    assert not parent.ROOT.exists() and not parent.QA.exists()
    assert 'registration_not_published' in capsys.readouterr().out


def test_only_bounded_fd_weights_only_cpu_loads_and_no_training_or_rng_restore_calls():
    path=ROOT/'tools/migrate-dfine-windows-checkpoint-v2.py';tree=ast.parse(path.read_bytes())
    calls=[ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)]
    assert not any(v.endswith(('.train','.set_rng_state','.set_rng_state_all','.manual_seed','.seed','._make_model','._load_coco')) for v in calls)
    loads=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and ast.unparse(n.func)=='torch.load']
    assert len(loads)==2 and all(ast.unparse(n.args[0])=='stream' for n in loads)
    assert all({k.arg:ast.literal_eval(k.value) for k in n.keywords}=={'map_location':'cpu','weights_only':True} for n in loads)


def test_frozen_sources_remain_exact_and_reference_fingerprint_is_not_reimplemented():
    for relative,pin in c.FROZEN_SOURCES.items():assert c.digest(c.bounded_raw(ROOT/relative,limit=512*1024))==pin
    source=(ROOT/'mnc_harness/dfine_windows_checkpoint_migration_v2.py').read_text(encoding='utf8')
    assert 'reference.fingerprint_state' in source and 'def fingerprint_state' not in source


@pytest.mark.parametrize('failure_kind',['artifact_readback','source_after_cleanup'])
def test_parent_keeps_actual_basic_cleanup_when_later_proof_read_fails(tmp_path,plan,actual_source,monkeypatch,failure_kind):
    parent=load('tools/run-dfine-windows-checkpoint-migration-v2.py','_windows_migration_parent_cleanup_fixture')
    from mnc_harness import process_runner,local_gpu_job
    job='00000000-0000-4000-8000-5664ee12fe3a';cwd=tmp_path/job;cwd.mkdir();qa=tmp_path/'qa';qa.mkdir()
    calls=[];identity={'pid':450,'owner_sid':'S-1-explicit-test','process_created_filetime':1001,
        'job_assigned_before_resume':True,'breakaway_allowed':False,'process_group':'private_windows_job','job_memory_max_bytes':8*1024**3}
    class FakeOwnedJob:
        def __init__(self):self.job=object();self.evidence=identity
        def start(self,args,env,directory,memory):
            calls.append(('start',args,env,memory));assert directory==cwd
        def resume(self):calls.append(('resume',))
        def poll(self):return 0
        def cleanup(self):
            calls.append(('cleanup',));self.job=None
            if failure_kind=='artifact_readback':(cwd/'migration-result.json').write_bytes(b'explicit malformed test artifact')
            return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',FakeOwnedJob)
    member=local_gpu_job.OwnedJobMember(450,1001,'S-1-explicit-test')
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda child:(member,))
    monkeypatch.setattr(parent,'QA',qa);monkeypatch.setattr(parent,'LEDGER',tmp_path/'ledger.json')
    current=c.bounded_raw(ROOT/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json',c.LAB_LEDGER_SHA,2*1024**2)
    parent.LEDGER.write_bytes(current)
    context={'modules':{'runtime':SimpleNamespace(check_host=lambda *a,**k:None,host_resources=lambda p:{}),
        'support':SimpleNamespace(environment=lambda p:{'CUDA_VISIBLE_DEVICES':'explicit_test_would_be_overridden'},
            own_controls=lambda child:{'cpu_affinity_mask':15,'cpu_count':4,'priority_class':'BELOW_NORMAL','priority_class_value':0x4000})},
        'registration':plan.registration,'plan':plan.value,'history':c.validate_history(current,actual_source),
        'history_raw':current,'source':actual_source,'lab_raw':b'explicit fixture','fit_raw':plan.fit_raw,'transfer_raw':plan.transfer_raw}
    def sources(context):
        if failure_kind=='source_after_cleanup' and any(row[0]=='cleanup' for row in calls):
            raise ValueError('dfine_windows_migration_explicit_test_source_changed')
    monkeypatch.setattr(parent,'source_pins_unchanged',sources)
    result=parent.execute_owned(job,cwd,context);report=json.loads(Path(result['path']).read_bytes())
    assert report['cleanup_verified'] is True and report['remaining_processes']==0 and result['overall_verified'] is False
    assert calls[-1][0]=='cleanup' and calls[0][2]['CUDA_VISIBLE_DEVICES']=='' and calls[0][3]==8192
    assert calls[0][1][1:4]==['-I','-S','-B']
    assert report['history_before']['record']['raw_base64']==context['history']['record']['raw_base64']
    if failure_kind=='artifact_readback':assert report['migration-result.json_readback_error_type']=='JSONDecodeError'
    else:assert report['source_readback_error_type']=='ValueError'
