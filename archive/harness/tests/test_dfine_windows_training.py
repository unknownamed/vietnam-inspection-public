"""Explicit fake tensors/native owners only; no model/CUDA/SSH/actual payload."""
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import ast

import pytest
from mnc_harness import dfine_windows_training_io as io
from mnc_harness import dfine_windows_training_contract as c
from mnc_harness import dfine_windows_checkpoint_migration as mc
from test_dfine_checkpoint_migration import Tensor,Monitor

ROOT=Path(__file__).resolve().parents[1]


def module(relative,name):
    spec=importlib.util.spec_from_file_location(name,ROOT/relative);value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


@pytest.fixture
def context(tmp_path):
    helper=module('tools/migrate-dfine-windows-checkpoint.py','_train_explicit_fake_files')
    a5=module('mnc_harness/adapters/dfine_worker_v5.py','_train_exact_a5_fixture')
    clock=SimpleNamespace(now=0.);monitor=Monitor()
    files=helper.Files(mc,monitor,'S-1-fixture',[tmp_path],clock=lambda:clock.now,sleep=lambda s:setattr(clock,'now',clock.now+s),
        sid_reader=lambda p:'S-1-fixture',replace=lambda a,b:a.replace(b),opener=lambda p:p.open('rb'))
    settings=a5.TrainSettings();binding={'settings_sha256':settings.fingerprint,'runtime_pins_fingerprint':'c'*64}
    old=tmp_path/'migration'/'training';old.mkdir(parents=True);out=tmp_path/'own'/'training';out.mkdir(parents=True)
    migration=io.Publication(files,output=old,readable_folders=[],binding=binding,publisher_sha256=c.MIGRATION['worker'][1],
        registered_publishers={c.MIGRATION['worker'][1]},monitor=monitor)
    state={'schema_version':1,'purpose':'training','binding':binding,'settings':asdict(settings),'model':{'w':Tensor([.5])},
        'optimizer':{'state':{},'param_groups':[]},'scaler':{},**deepcopy(c.INITIAL),'python_rng':(3,tuple(range(624))+(624,),None),
        'torch_rng':Tensor([1,2,3],'B'),'cuda_rng':[Tensor([4,5,6],'B')],'gradients_pending':False,'checkpoint_protocol':io.PROTOCOL,**io.PRECISION}
    migration.publish(old,lambda s:s.write(b'explicit fixture 450'),binding=binding,settings_sha256=settings.fingerprint,
        cursor=c.INITIAL['cursor'],updates=450,exposures=7130,migration_attestation_sha256='f'*64)
    source=migration.resolve(old/'latest.checkpoint.json');pub=io.Publication(files,output=out,readable_folders=[old],binding=binding,
        publisher_sha256='a'*64,registered_publishers={'a'*64,c.MIGRATION['worker'][1]},monitor=monitor)
    rng=SimpleNamespace(python=state['python_rng'],cpu=state['torch_rng'],cuda=state['cuda_rng']);events=[];serialized=[]
    a5.random=SimpleNamespace(getstate=lambda:rng.python,setstate=lambda value:setattr(rng,'python',value))
    class T(Tensor):
        def cpu(self):return self
    state['model']['w']=T([.5]);state['torch_rng']=T([1,2,3],'B');state['cuda_rng']=[T([4,5,6],'B')]
    rng.cpu=state['torch_rng'];rng.cuda=state['cuda_rng']
    def load(stream,**kwargs):
        assert not isinstance(stream,(Path,str)) and kwargs=={'map_location':'cpu','weights_only':True}
        assert stream.read()==b'explicit fixture 450';return deepcopy(state)
    def save(value,stream):serialized.append(deepcopy(value));stream.write(('explicit fixture '+str(value['updates'])).encode())
    torch=SimpleNamespace(load=load,save=save,is_tensor=lambda v:isinstance(v,Tensor),equal=lambda a,b:a.values==b.values,
        get_rng_state=lambda:rng.cpu,set_rng_state=lambda v:setattr(rng,'cpu',v),
        serialization=SimpleNamespace(clear_safe_globals=lambda:None,get_safe_globals=lambda:[]),
        cuda=SimpleNamespace(set_rng_state_all=lambda v:setattr(rng,'cuda',v),get_rng_state_all=lambda:rng.cuda,
            empty_cache=lambda:events.append('own_empty_cache')))
    class StateHolder:
        def __init__(self,key):self.key=key;self.value=state[key];self.grad=None
        def load_state_dict(self,value,**kwargs):self.value=value;events.append('load_'+self.key)
        def state_dict(self):return self.value
        def parameters(self):return [self]
    model,optimizer,scaler=(StateHolder(k) for k in ('model','optimizer','scaler'))
    return SimpleNamespace(a5=a5,files=files,pub=pub,source=source,old=old,out=out,state=state,torch=torch,events=events,
        serialized=serialized,model=model,optimizer=optimizer,scaler=scaler,settings=settings,binding=binding,clock=clock)


def install(p,**kwargs):
    return io.install(p.a5,torch_runtime=None,publication=p.pub,files=p.files,output=p.out,resume_expected=c.INITIAL,capability=True,
        stop_path=p.out.parent/'cancel.json',soft_deadline=1000,clock=lambda:p.clock.now,
        memory_snapshot=lambda t:{'explicit_test_memory_only':True},**kwargs)


def restore(p):return p.a5._restore_checkpoint(p.torch,Path(p.source['path']),p.model,p.optimizer,p.scaler,binding=p.binding,settings=p.settings)


def test_original_restore_runs_through_owned_fd_and_proves_all_rng_without_reset(context):
    p=context;math={k:getattr(p.a5,k) for k in ('train','_make_model','_criterion','_optimizer','_forward_loss','_batch','_photo')}
    state=install(p);assert restore(p)==({'epoch':7,'index':144},450,7130)
    assert all(getattr(p.a5,k) is value for k,value in math.items())
    assert all(state['restore'][k] is True for k in ('original_restore_called','python_rng_equal','torch_rng_equal','cuda_rng_equal'))
    assert state['restore']['rng_reset_after_restore'] is False
    assert p.events==['own_empty_cache','load_model','load_optimizer','load_scaler']
    assert [v['stage'] for v in state['checkpoint_lifecycle'][0]['snapshots']]==['before_cache_release','after_cache_release','after_original_restore']


def test_one_committed_update_saves451_before_direct_own_stop_and_original_train_is_unchanged(context,monkeypatch):
    p=context;original_train=p.a5.train;state=install(p);restore(p)
    p.a5._save_checkpoint(p.torch,p.out/'latest.pth',p.model,p.optimizer,p.scaler,binding=p.binding,settings=p.settings,
        cursor=c.INITIAL['cursor'],updates=450,exposures=7130)
    stopped=[]
    def request_stop(number,frame):stopped.append(number)
    request_stop.__module__=p.a5.__name__;monkeypatch.setattr(io.signal,'getsignal',lambda _:request_stop)
    with (p.a5.plain(p.out)/'progress.jsonl').open('a',encoding='utf8') as stream:
        line=io.canonical({'event':'optimizer_committed',**c.CAPABILITY,'group_size':16}).decode()+'\n';assert stream.write(line)==len(line)
    assert p.a5.train is original_train and stopped==[io.signal.SIGINT]
    assert p.pub.resolve(p.out/'latest.checkpoint.json')['receipt']['updates']==451
    assert state['stop_requested']=='one_resumed_optimizer_update_and_checkpoint' and state['committed']==c.CAPABILITY
    assert [s['updates'] for s in p.serialized]==[450,451]
    assert p.events.count('own_empty_cache')==3
    assert (p.out/'progress.jsonl').read_text(encoding='utf8')==line
    # Source migration and its original publisher are never relabeled/deleted.
    assert p.pub.resolve(Path(p.source['pointer_path']))['receipt']['publication_source_sha256']==c.MIGRATION['worker'][1]
    assert p.pub.resolve(p.out/'latest.checkpoint.json')['receipt']['publication_source_sha256']=='a'*64


def test_any_rng_restore_mismatch_is_fatal_before_a_new_update(context):
    p=context;state=install(p);p.torch.cuda.get_rng_state_all=lambda:[Tensor([0],'B')]
    with pytest.raises(ValueError,match='cuda_rng_restore'):restore(p)
    assert state['restore'] is None and not (p.out/'latest.checkpoint.json').exists()


def test_save_rejects_pending_accumulation_instead_of_serializing_partial_gradients(context):
    p=context;install(p);p.model.grad=object()
    with pytest.raises(ValueError,match='no_pending_gradients'):
        p.a5._save_checkpoint(p.torch,p.out/'latest.pth',p.model,p.optimizer,p.scaler,binding=p.binding,settings=p.settings,
            cursor=c.INITIAL['cursor'],updates=450,exposures=7130)
    assert not p.serialized and not (p.out/'latest.checkpoint.json').exists()


def test_new_publisher_must_be_registered_and_orphan_payload_never_adopted(context):
    p=context;selected=p.pub.resolve(Path(p.source['pointer_path']));orphan=p.old/'checkpoints'/'checkpoint-u00000450-00000000000000000000000000000000.pth'
    orphan.write_bytes(b'explicit orphan')
    with pytest.raises(ValueError,match='unpublished'):p.pub.published(orphan,None)
    p.pub.publishers={'a'*64}
    with pytest.raises(ValueError,match='unregistered_publisher'):p.pub.resolve(Path(selected['pointer_path']))


def test_own_store_keeps_last_two_and_named_epochs_without_touching_migration(context):
    p=context
    for u in (450,451,452):
        cur={'epoch':7,'index':144+(u-450)*16};p.pub.publish(p.out,lambda s:s.write(b'explicit'),binding=p.binding,
            settings_sha256=p.settings.fingerprint,cursor=cur,updates=u,exposures=7130+(u-450)*16)
    proof=p.pub.prune(p.out,binding=p.binding,settings_sha256=p.settings.fingerprint)
    assert len(proof['kept_generation_ids'])==2 and len(list((p.out/'checkpoints').glob('*.pth')))==2
    assert Path(p.source['path']).exists() and Path(p.source['receipt_path']).exists()


def test_default_and_pre_registration_execute_never_reserve_or_start(monkeypatch,tmp_path,capsys):
    parent=module('tools/run-dfine-windows-training.py','_windows_training_default_fixture')
    monkeypatch.setattr(parent,'ROOT',tmp_path/'root');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    assert parent.main([])==0 and parent.main(['--execute'])==2
    assert not parent.ROOT.exists() and not parent.QA.exists()
    assert 'unregistered' in capsys.readouterr().out


def test_checkpoint_and_math_frozen_sources_have_not_changed():
    assert c.digest((ROOT/'mnc_harness/adapters/dfine_worker_v5.py').read_bytes())==c.A5_SHA
    assert c.digest((ROOT/'mnc_harness/dfine_training.py').read_bytes())==c.GEOMETRY_SHA
    for path,pin in c.MIGRATION.values():assert c.digest((ROOT/path).read_bytes())==pin


def test_gpu_cleanup_precedes_separate_cpu_audit_and_uuid_reservation_precedes_dispatch():
    tree=ast.parse((ROOT/'tools/run-dfine-windows-training.py').read_bytes())
    body=next(v for v in tree.body if isinstance(v,ast.FunctionDef) and v.name=='execute');text=ast.unparse(body)
    assert text.index('active_stage_job_id=gpu_job')<text.index('own_stage(context, manifest, gpu=True, job_id=gpu_job)')
    assert text.index('c.native(gpu, gpu=True)')<text.index("active_stage_job_id=audit_job")<text.index("gpu=False, job_id=audit_job")
    assert "if stage_clean:" in text and 'existing_failure' not in text
    worker=ast.parse((ROOT/'mnc_harness/adapters/dfine_windows_training_worker.py').read_bytes())
    run=ast.unparse(next(v for v in worker.body if isinstance(v,ast.FunctionDef) and v.name=='run'))
    assert run.index('if cpu:')<run.index('sys.path.insert(0, str(site))')
    assert 'state[\'objects\'] = None' in run


@pytest.fixture
def capability_report():
    reg={'schema_version':1,'purpose':'reviewed_windows_same_run_train_v1','review_ref':'repository:explicit-fake-capability',
        'sources':{k:{'path':p,'sha256':'a'*64} for k,p in c.SOURCES.items()},
        'migration_activation':{'path':c.ACTIVATION,'sha256':'8'*64},
        'migration_registration':{'path':'configs/dfine-windows-checkpoint-migration-v3.json','sha256':'b'*64},
        'migration_report':{'path':'qa-output/explicit-fake-migration.json','sha256':'c'*64},'limits':deepcopy(c.LIMITS)}
    binding={'settings_sha256':'d'*64,'source_tree_fingerprint':'e'*64,'coco_initial_sha256':'f'*64,'train_member_fingerprint':'1'*64}
    initial={'binding':binding,**deepcopy(c.INITIAL)};durable={'binding':binding,**deepcopy(c.CAPABILITY)}
    gpujob='00000000-0000-4000-8000-68ad7c788fa6';cpujob='00000000-0000-4000-8000-f10c9fc647e7'
    native=lambda pid,gpu:{'pid':pid,'owner_sid':'S-1-explicit-fake','process_created_filetime':1000+pid,
        'gpu_uuid':c.GPU if gpu else None,'job_memory_max_bytes':8*1024**3,'cpu_affinity_mask':15,'cpu_count':4,'priority_class':'BELOW_NORMAL'}
    runtime={'manifest_sha256':c.RUNTIME_SHA,'actual_all_file_sha256_verified':True,'pth_executed':False,
        'environment':{'file_count':20413,'bytes':123,'inventory_sha256':'2'*64},
        'base_python':{'file_count':780,'bytes':123,'inventory_sha256':'3'*64}}
    inputs={'source_tree_fingerprint':binding['source_tree_fingerprint'],'weights_sha256':binding['coco_initial_sha256'],
        'train_member_fingerprint':binding['train_member_fingerprint'],'settings_sha256':binding['settings_sha256'],'image_count':542}
    memory={'process_private_commit_bytes':2*1024**3,'process_peak_commit_bytes':3*1024**3,
        'process_working_set_bytes':1024**3,'job_peak_process_commit_bytes':3*1024**3,
        'job_peak_total_commit_bytes':3*1024**3,'job_memory_limit_bytes':8*1024**3,
        'cuda_allocated_bytes':1024**3,'cuda_reserved_bytes':2*1024**3,
        'pid':451,'owner_sid':'S-1-explicit-fake','process_created_filetime':1451}
    def lifecycle(operation,progress=None):
        return {'operation':operation,'original_called':True,'original_completed':True,**(progress or {}),
            'snapshots':[{'stage':name,'memory':deepcopy(memory)} for name in
                ('before_cache_release','after_cache_release','after_original_'+operation)]}
    leaf={'state':'windows_a5_training_exited','original_a5_sha256':c.A5_SHA,'train_code_unchanged':True,'model_math_unchanged':True,
        'resume_from_coco':False,'binding':binding,'restore_evidence':{**c.INITIAL,'original_restore_called':True,'python_rng_equal':True,
            'torch_rng_equal':True,'cuda_rng_equal':True,'rng_reset_after_restore':False,'backend_training_bitwise_identity_claimed':False},
        'runtime_before':runtime,'inputs_before':inputs,'new_committed':c.CAPABILITY,'durable_checkpoint':durable,
        'checkpoint_lifecycle':[lifecycle('restore'),lifecycle('save',c.INITIAL),lifecycle('save',c.CAPABILITY)],
        'stop_requested':'one_resumed_optimizer_update_and_checkpoint','native_before':native(451,True),'native_after':native(451,True)}
    after={'state':'post_gpu_exit_runtime_inputs_checkpoint_verified','gpu_used':False,'gpu_queried':False,'runtime':runtime,'inputs':inputs,
        'gpu_stage_job_id':gpujob,'durable_checkpoint':durable,'publication_source_sha256':'a'*64,'selected_payload_bytes_reverified':True,
        'native_before':native(452,False),'native_after':native(452,False)}
    snap={'gpu_uuid':c.GPU,'total_mib':12288,'free_mib':11000,'process_ids':[],'process_inventory_complete':True,
        'device_memory_complete':True,'per_process_memory_complete':False,'per_process_memory_bytes':None,'process_type_known':False,
        'observed_monotonic':1.}
    def stage(job,pid,gpu,body,code):
        return {'job_id':job,'pid':pid,'owner_sid':'S-1-explicit-fake','process_created_filetime':1000+pid,'process_group':'private_windows_job',
            'job_assigned_before_resume':True,'breakaway_allowed':False,'job_memory_max_bytes':8*1024**3,
            'controls':{'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL'},'observed_owned_members':[
                {'pid':pid,'owner_sid':'S-1-explicit-fake','process_created_filetime':1000+pid}],
            'cleanup_verified':True,'remaining_processes':0,'elapsed_wall_seconds':60.,'exit_code':code,'failure.json':None,
            'gpu_cleanup_verified':gpu,'post_gpu_all_owned_members_absent':gpu,'post_gpu_snapshot':snap,
            'baseline_snapshots':{'first':snap,'second':snap},'source_registration_sha256':c.fingerprint(reg),
            'role':'train_gpu' if gpu else 'post_exit_cpu_audit','gpu_used':gpu,'gpu_queried':gpu,
            'resource_monitor':{'checks':4,'max_gap_seconds':.2},'result.json':{
                'path':str(ROOT/'runtime/dfine-windows-training-v1'/job/'result.json'),'sha256':c.fingerprint(body),'value':body}}
    report={'training_run_id':c.RUN,'mode':'resume_capability','source_pins_unchanged':True,'original_ledger_unchanged':True,
        'source_registration_sha256':c.fingerprint(reg),'confidence':None,'gpu_stage':stage(gpujob,451,True,leaf,75),
        'audit_stage':stage(cpujob,452,False,after,0)}
    return SimpleNamespace(report=report,registration=reg,initial=initial)


def test_completed_fake_capability_requires_both_actual_stage_protocols(capability_report):
    p=capability_report;proof=c.classify(p.report,registration_value=p.registration,initial_resume=p.initial,io=io)
    assert proof['state']=='windows_resume_capability_and_cleanup_verified' and proof['durable_checkpoint']['updates']==451
    assert proof['training_completed'] is False and proof['performance_qualified'] is False and proof['confidence'] is None


def test_exact_migration_activation_replays_its_own_provenance_without_namespace_patch(capability_report,monkeypatch):
    v=capability_report.registration;events=[];raw=b'{"explicit_fake_activated_migration":true}'
    context={'activation_provenance':{'explicit_fake':True}};report=json.loads(raw);proof={'explicit_fake_proof':True}
    metadata=SimpleNamespace(bounded_raw=lambda path,pin:raw,parse=json.loads)
    core=SimpleNamespace(c=metadata,REGISTRATION_SHA=None)
    activation=SimpleNamespace(REGISTRATION=c.PROJECT/v['migration_registration']['path'],
        REGISTRATION_SHA=v['migration_registration']['sha256'],CONTRACT_SHA=c.MIGRATION['contract'][1],CORE_PARENT_SHA=c.MIGRATION['parent'][1],
        prepare=lambda:(events.append('prepare') or context),core_parent=lambda:(events.append('core_parent') or core))
    def validate(value,*,context):
        assert value==report and context['activation_provenance']=={'explicit_fake':True};events.append('validate_success');return proof
    activation.validate_success=validate
    def load(path,pin,name):
        assert path==c.PROJECT/c.ACTIVATION and pin==v['migration_activation']['sha256'];return activation
    monkeypatch.setattr(c,'load',load)
    assert c.activated_migration(v)==(activation,core,context,raw,report,proof)
    assert events==['prepare','core_parent','validate_success'] and core.REGISTRATION_SHA is None


@pytest.mark.parametrize('changed',['REGISTRATION_SHA','CONTRACT_SHA','CORE_PARENT_SHA','REGISTRATION'])
def test_pending_or_different_migration_activation_blocks_before_prepare(capability_report,monkeypatch,changed):
    v=capability_report.registration
    activation=SimpleNamespace(REGISTRATION=c.PROJECT/v['migration_registration']['path'],REGISTRATION_SHA=v['migration_registration']['sha256'],
        CONTRACT_SHA=c.MIGRATION['contract'][1],CORE_PARENT_SHA=c.MIGRATION['parent'][1])
    setattr(activation,changed,None)
    activation.prepare=lambda:(_ for _ in ()).throw(AssertionError('pending activation must never prepare'))
    monkeypatch.setattr(c,'load',lambda *args:activation)
    with pytest.raises(ValueError,match='actual_fixed_migration_activation'):c.activated_migration(v)


@pytest.mark.parametrize('mutation',['cuda_rng','cleanup','audit_missing','raw_body','runtime','unknown_inventory','wrong_cursor','same450','bool_exit','cost_unknown',
    'missing_memory','foreign_memory','memory_over_cap','uncompleted_save','wrong_memory_cursor'])
def test_incomplete_or_changed_capability_never_qualifies(capability_report,mutation):
    p=capability_report;v=p.report
    if mutation=='cuda_rng':v['gpu_stage']['result.json']['value']['restore_evidence']['cuda_rng_equal']=False
    elif mutation=='cleanup':v['gpu_stage']['cleanup_verified']=None
    elif mutation=='audit_missing':v['audit_stage']['failure.json']={'explicit_fixture':True}
    elif mutation=='raw_body':v['gpu_stage']['result.json']['sha256']='f'*64
    elif mutation=='runtime':v['audit_stage']['result.json']['value']['runtime']['actual_all_file_sha256_verified']=False
    elif mutation=='unknown_inventory':v['gpu_stage']['post_gpu_snapshot']['process_inventory_complete']=False
    elif mutation=='wrong_cursor':v['audit_stage']['result.json']['value']['durable_checkpoint']['cursor']={'epoch':7,'index':176}
    elif mutation=='same450':v['audit_stage']['result.json']['value']['durable_checkpoint'].update(c.INITIAL)
    elif mutation=='bool_exit':v['gpu_stage']['exit_code']=True
    elif mutation=='missing_memory':v['gpu_stage']['result.json']['value'].pop('checkpoint_lifecycle')
    elif mutation=='foreign_memory':v['gpu_stage']['result.json']['value']['checkpoint_lifecycle'][0]['snapshots'][0]['memory']['pid']=999
    elif mutation=='memory_over_cap':v['gpu_stage']['result.json']['value']['checkpoint_lifecycle'][1]['snapshots'][1]['memory']['job_peak_total_commit_bytes']=9*1024**3
    elif mutation=='uncompleted_save':v['gpu_stage']['result.json']['value']['checkpoint_lifecycle'][-1]['original_completed']=False
    elif mutation=='wrong_memory_cursor':v['gpu_stage']['result.json']['value']['checkpoint_lifecycle'][-1]['cursor']={'epoch':7,'index':176}
    else:v['audit_stage']['elapsed_wall_seconds']=None
    # Preserve self-consistent raw pins except the deliberate raw pin mutation.
    if mutation!='raw_body':
        for stage in (v['gpu_stage'],v['audit_stage']):stage['result.json']['sha256']=c.fingerprint(stage['result.json']['value'])
    with pytest.raises(ValueError):c.classify(v,registration_value=p.registration,initial_resume=p.initial,io=io)


@pytest.mark.parametrize('role',['gpu','cpu','unknown_preflight'])
def test_parent_owned_stage_uses_fake_native_job_and_preserves_cleanup_on_artifact_failure(tmp_path,monkeypatch,role):
    parent=module('tools/run-dfine-windows-training.py','_windows_training_parent_fake_job')
    from mnc_harness import process_runner,local_gpu_job
    root=tmp_path/'jobs';qa=tmp_path/'qa';root.mkdir();qa.mkdir();monkeypatch.setattr(parent,'ROOT',root);monkeypatch.setattr(parent,'QA',qa)
    job='00000000-0000-4000-8000-68ad7c788fa6';events=[]
    class Fake:
        def __init__(self):self.job=object();self.done=False;self.evidence={'pid':451,'owner_sid':'S-1-test','process_created_filetime':1001,
            'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False,'job_memory_max_bytes':8*1024**3}
        def start(self,args,env,cwd,memory):events.append(('start',args,env,memory));self.cwd=cwd
        def resume(self):events.append(('resume',))
        def poll(self):
            if not self.done:self.done=True;return None
            return 0
        def cleanup(self):
            events.append(('cleanup',));self.job=None;(self.cwd/'result.json').write_bytes(b'explicit malformed fixture')
            return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',Fake)
    member=local_gpu_job.OwnedJobMember(451,1001,'S-1-test');monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda child:(member,))
    def snapshot():
        if role=='unknown_preflight':raise ValueError('explicit_unknown_inventory')
        return {'free_mib':11000,'process_ids':[]}
    support=SimpleNamespace(snapshot=snapshot,checked_snapshot=lambda v:v,admit_baseline=lambda a,b:{},monitor_resources=lambda *a:True,
        environment=lambda p:{'CUDA_VISIBLE_DEVICES':c.GPU},own_controls=lambda child:{'cpu_count':4,'cpu_affinity_mask':15,'priority_class_value':0x4000})
    ctx={'registration':{'sources':{k:{'path':p,'sha256':'a'*64} for k,p in c.SOURCES.items()}},'binding':{},'assets_code_pins':{},
        'runtime':SimpleNamespace(check_host=lambda *a,**k:None,host_resources=lambda p:{}),'support':support,'mc':mc,
        'train_raw':b'explicit fixture','settings_raw':b'{}','fit_receipt_raw':b'{}'}
    monkeypatch.setattr(parent,'unchanged',lambda ctx:None);gpu=role!='cpu'
    result,pin=parent.own_stage(ctx,{'role':'train_gpu' if gpu else 'post_exit_cpu_audit'},gpu=gpu,job_id=job)
    if role=='unknown_preflight':
        assert not events and result['execution_attempted'] is False
    else:
        assert events[-1][0]=='cleanup' and result['cleanup_verified'] is True and result['remaining_processes']==0
        assert result['result.json_readback_error_type']=='JSONDecodeError' and events[0][3]==8192
        assert events[0][1][1:4]==['-I','-S','-B']
        assert events[0][2]['CUDA_VISIBLE_DEVICES']==('' if role=='cpu' else c.GPU)
    assert json.loads(Path(pin['path']).read_bytes())['cleanup_verified'] is True


@pytest.fixture
def main_context(tmp_path,monkeypatch,capability_report):
    from contextlib import nullcontext
    parent=module('tools/run-dfine-windows-training.py','_windows_training_main_private_fixture')
    monkeypatch.setattr(c,'PROJECT',tmp_path);monkeypatch.setattr(parent,'ROOT',tmp_path/'runtime/dfine-windows-training-v1')
    monkeypatch.setattr(parent,'QA',tmp_path/'qa-output/dfine-windows-training-v1')
    p=capability_report;context={'initial_resume':p.initial,'binding':p.initial['binding'],'registration':p.registration,'io':io,'mc':mc,
        'original_history':{'sha256':mc.LAB_LEDGER_SHA,'explicit_preserved_four_attempt_fixture':True},
        'migration':SimpleNamespace(same_lab_run_lock=lambda:nullcontext()),'support':SimpleNamespace(execution_lock=lambda:nullcontext())}
    monkeypatch.setattr(parent,'prepare',lambda:context);monkeypatch.setattr(parent,'unchanged',lambda ctx:None)
    return SimpleNamespace(parent=parent,context=context,p=p)


def test_main_reserves_both_uuids_before_dispatch_and_appends_same_run_capability(main_context,monkeypatch):
    p=main_context;parent=p.parent;events=[];gpu_id=None
    def stage(context,manifest,*,gpu,job_id):
        nonlocal gpu_id
        ledger=json.loads((parent.ROOT/'run.json').read_bytes())
        assert ledger['active_stage_job_id']==job_id and ledger['active_stage_role']==manifest['role']
        attempt=json.loads((parent.QA/(ledger['active_job_id']+'-attempt.json')).read_bytes())
        assert attempt['reserved_gpu_job_id' if gpu else 'reserved_audit_job_id']==job_id
        value=deepcopy(p.p.report['gpu_stage' if gpu else 'audit_stage']);value.update(job_id=job_id,cwd=str(parent.ROOT/job_id),elapsed_wall_seconds=.000001)
        body=value['result.json']['value']
        if gpu:gpu_id=job_id
        else:
            assert events==['gpu_cleaned'];assert manifest['gpu_stage_externally_cleaned'] is True;body['gpu_stage_job_id']=gpu_id
        value['result.json'].update(path=str(parent.ROOT/job_id/'result.json'),sha256=c.fingerprint(body))
        path=parent.QA/(job_id+'.json');parent.write(path,value);events.append('gpu_cleaned' if gpu else 'cpu_cleaned')
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage)
    result=parent.execute();value=json.loads((parent.ROOT/'run.json').read_bytes())
    assert result['state']=='capability_verified' and events==['gpu_cleaned','cpu_cleaned']
    assert value['active_job_id'] is None and value['active_stage_job_id'] is None and len(value['attempts'])==1
    assert value['anchor']['training_run_id']==c.RUN and value['anchor']['original_lab_history']==p.context['original_history']
    assert value['capability_report']==value['attempts'][0]['report'] and value['attempts'][0]['elapsed_wall_seconds']>0
    assert parent.ledger(p.context)==value  # Replays both exact actual-protocol stage records, not a cached bool.


def test_unknown_stage_cleanup_retains_owned_uuid_and_blocks_duplicate_main(main_context,monkeypatch):
    p=main_context;parent=p.parent;called=[]
    def stage(context,manifest,*,gpu,job_id):
        called.append(job_id);value=deepcopy(p.p.report['gpu_stage']);value.update(job_id=job_id,cleanup_verified=None)
        path=parent.QA/(job_id+'.json');parent.write(path,value)
        return value,{'path':str(path),'sha256':c.digest(path.read_bytes())}
    monkeypatch.setattr(parent,'own_stage',stage);result=parent.execute()
    value=json.loads((parent.ROOT/'run.json').read_bytes())
    assert result['state']=='blocked' and value['active_stage_job_id']==called[0] and value['active_job_id'] is not None
    assert len(value['attempts'])==1
    with pytest.raises(ValueError,match='active_owner_requires_audit'):parent.execute()
    assert called==[called[0]] and json.loads((parent.ROOT/'run.json').read_bytes())==value


def test_full_training_cannot_start_before_first_real_capability_record(main_context,monkeypatch):
    p=main_context;parent=p.parent
    def forbidden(*a,**k):raise AssertionError('no actual capability; GPU dispatch prohibited')
    monkeypatch.setattr(parent,'own_stage',forbidden)
    with pytest.raises(ValueError,match='actual_resume_capability'):parent.execute(continuous=True)
    assert not (parent.ROOT/'run.json').exists()


def test_registered_empty_runtime_file_never_opens_empty_checkpoint_permission(tmp_path,monkeypatch):
    helper=module('tools/migrate-dfine-windows-checkpoint-v3.py','_train_runtime_hash_explicit_fixture')
    env=tmp_path/'env';base=tmp_path/'base';env.mkdir();base.mkdir()
    empty=env/'empty-runtime-file';empty.write_bytes(b'');positive=base/'base-file';positive.write_bytes(b'explicit fixture')
    unregistered=env/'not-in-inventory';unregistered.write_bytes(b'')
    manifest={'schema_version':1,'purpose':'dfine_windows_private_runtime_inventory_v1','environment':str(env),'base_python_root':str(base),
        'files':[{'path':empty.name,'bytes':0,'sha256':c.digest(b'')}],
        'base_python_files':[{'path':positive.name,'bytes':len(positive.read_bytes()),'sha256':c.digest(positive.read_bytes())}]}
    path=env/'installed-runtime-manifest.json';path.write_bytes(c.canonical(manifest))
    metadata=SimpleNamespace(parse=mc.parse,bounded_raw=mc.bounded_raw,RUNTIME_SHA=c.digest(path.read_bytes()),RATE=mc.RATE,LIMIT=mc.LIMIT)
    clock=SimpleNamespace(now=0.);monkeypatch.setattr(helper.sys,'base_prefix',str(base))
    files=helper.Files(metadata,Monitor(),'S-1-fixture',[tmp_path],clock=lambda:clock.now,
        sleep=lambda s:setattr(clock,'now',clock.now+s),sid_reader=lambda p:'S-1-fixture',
        replace=lambda a,b:a.replace(b),opener=lambda p:p.open('rb'))
    files.bind_runtime(path,env)
    assert files.runtime_hash(empty)==c.digest(b'') and files.runtime_hash(positive)==c.digest(positive.read_bytes())
    with pytest.raises(ValueError,match='payload_limit'):files.hash(empty)
    with pytest.raises(ValueError,match='runtime_path_not_registered'):files.runtime_hash(unregistered)
    empty.write_bytes(b'changed')
    with pytest.raises(ValueError,match='runtime_size_changed'):files.runtime_hash(empty)


def test_v3_prerequisite_and_empty_runtime_delta_preserves_candidate_math_controls_and_ledger():
    history=ROOT/'qa-output/dfine-windows-training-v1/history'
    original=(history/'4e35feda4ed66be40e7a9c22f6f2fdcea0b6d698c691874aebd474b873fb17aa.py').read_text(encoding='utf8')
    replacements={
        'mnc_harness/dfine_windows_checkpoint_migration_v2.py':c.MIGRATION['contract'][0],
        'dac68b9eaea5d2e389871954aa2510501478ad58b7e8ebbdbcba305551d5df27':c.MIGRATION['contract'][1],
        'tools/migrate-dfine-windows-checkpoint-v2.py':c.MIGRATION['worker'][0],
        'fbcad101f3e1f89589199a0dba7c41c1904ce0ec09bcbe0f7ee3dd7673f6c8fa':c.MIGRATION['worker'][1],
        'tools/run-dfine-windows-checkpoint-migration-v2.py':c.MIGRATION['parent'][0],
        'ca381609ef6a17903c28a81184cb5973cddd8b3b54c49169f43ae37bc77474ce':c.MIGRATION['parent'][1],
        'tools/run-dfine-windows-checkpoint-migration-activated.py':c.ACTIVATION,
        'configs/dfine-windows-checkpoint-migration-v2.json':'configs/dfine-windows-checkpoint-migration-v3.json'}
    for old,new in replacements.items():assert old in original;original=original.replace(old,new)
    assert ast.dump(ast.parse(original))==ast.dump(ast.parse((ROOT/c.SOURCES['contract']).read_bytes()))
    old=ast.parse((history/'102bd9043555852adab177e3eb2d9c6924730f9452a5594caa6b84545ec4757d.py').read_bytes())
    new=ast.parse((ROOT/c.SOURCES['worker']).read_bytes())
    oldrun=next(node for node in old.body if isinstance(node,ast.FunctionDef) and node.name=='run')
    assignment=next(node for node in oldrun.body if isinstance(node,ast.Assign) and ast.unparse(node).startswith('runtime.file_hash ='))
    at=oldrun.body.index(assignment);oldrun.body[at:at+1]=ast.parse(
        "files.bind_runtime(env / 'installed-runtime-manifest.json', env)\nruntime.file_hash = files.runtime_hash").body
    assert ast.dump(old)==ast.dump(new)
    assert c.digest((ROOT/c.SOURCES['parent']).read_bytes())=='82ee756f18637c753aef611160757f9f71e75df7ae28b7a6c119a291d08ad686'
    assert c.digest((ROOT/c.SOURCES['io']).read_bytes())=='25e40196950a87a2328da7f6b7c35a5ce0a31e6984ee2791a53d9e834fc368de'
