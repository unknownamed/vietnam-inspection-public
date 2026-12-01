"""Explicit fake tensors/native facades only; no ML, weights, network or Job."""
import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util,json,os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from mnc_harness import dfine_windows_lab800_migration as c
from mnc_harness import dfine_checkpoint_migration as reference
from mnc_harness.adapters import dfine_worker_v5 as a5
from test_dfine_checkpoint_migration import TORCH,Tensor,Monitor

PROJECT=Path(__file__).resolve().parents[1]

def module(relative):
    s=importlib.util.spec_from_file_location('_test800_'+Path(relative).stem.replace('-','_'),PROJECT/relative)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

@pytest.fixture
def setup800():
    cp=json.loads(c.bounded_raw(PROJECT/c.SOURCE_REPORT['path'],c.SOURCE_REPORT['sha256']))['durable_checkpoint']
    registration={'schema_version':1,'purpose':c.PURPOSE,'review_ref':'repository:explicit-fake-tests',
        'sources':{role:{'path':path,'sha256':c.FIT_SOURCE_SHA.get(role,'a'*64)} for role,path in {**c.OWN_PATHS,**c.DOWNLOAD_PATHS,**c.FIT_PATHS}.items()},
        'fresh_fit_report':{'path':'qa-output/fixture-fit.json','sha256':c.digest(b'{}')},
        'download_report':{'path':'qa-output/fixture-download.json','sha256':c.digest(b'{}')}}
    manifest=c.parse(c.bounded_raw(PROJECT/'runtime/environments/dfine-cuda-cp312-v1/installed-runtime-manifest.json',c.RUNTIME_SHA))
    fit=lambda *a,**k:{'state':'fresh_coco_fit_and_cleanup_verified','fit_probe_verified':True,'cleanup_verified':True,
        'gpu_cleanup_verified':True,'binding':c.windows_binding(cp['binding'],PROJECT),'runtime_manifest_sha256':c.RUNTIME_SHA,'probe_checkpoint_reuse_allowed':False}
    local={'path':str(PROJECT/c.LOCAL_RELATIVE),'sha256':c.SOURCE_SHA,'bytes':c.SOURCE_BYTES,'identity':[1,2,1,c.SOURCE_BYTES,4]}
    transfer=lambda *a,**k:{'published':deepcopy(local),'source_checkpoint':deepcopy(cp),'source_report':deepcopy(c.SOURCE_REPORT),
        'cleanup_verified':True,'binding_migrated':False}
    source={'source_checkpoint':cp,'source_report':deepcopy(c.SOURCE_REPORT)}
    kwargs={'fit_validator':fit,'download_validator':transfer,'download_context':{},'manifest':manifest}
    plan=c.make_plan(source,b'{}',b'{}',registration,**kwargs)
    return SimpleNamespace(cp=cp,registration=registration,manifest=manifest,fit=fit,transfer=transfer,source=source,kwargs=kwargs,plan=plan)

@pytest.fixture
def state800(setup800):
    return {'schema_version':1,'purpose':'training','binding':deepcopy(setup800.plan['old_binding']),'settings':asdict(a5.TrainSettings()),
        'model':{'weight':Tensor([.25,-0.0]),'anchors':Tensor([float('inf')])},
        'optimizer':{'state':{0:{'exp_avg':Tensor([1.,2.]),'step':Tensor([800.])}},'param_groups':[{'lr':.0001,'params':[0]}]},
        'scaler':{},**deepcopy(c.PROGRESS),'python_rng':(3,tuple(range(624))+(624,),None),'torch_rng':Tensor([1,2,3],'B'),
        'cuda_rng':[Tensor([4,5],'B')],'gradients_pending':False,'checkpoint_protocol':c.PROTOCOL,**c.PRECISION}

def test_exact_frozen_math_changes_only_runtime_binding_and_preserves_objects(setup800,state800):
    assert c.bound_old('rebind_state').__code__ is c.old.rebind_state.__code__
    assert c.bound_old('verify_reload').__code__ is c.old.verify_reload.__code__
    migrated,fp=c.rebind_state(state800,setup800.plan,TORCH,Monitor(),reference=reference)
    assert {k for k in state800 if migrated[k] is not state800[k]}=={'binding'}
    proof=c.verify_reload(state800,migrated,deepcopy(migrated),setup800.plan,TORCH,Monitor(),reference=reference)
    assert proof['source']==proof['before_serialization']==proof['after_cpu_reload']==fp
    assert proof['rng_restored'] is False and proof['allowed_changes']==['binding.runtime_pins_fingerprint']

@pytest.mark.parametrize('field',['model','optimizer','scaler','python_rng','torch_rng','cuda_rng','cursor','settings','precision'])
def test_every_saved_state_domain_mutation_rejected(setup800,state800,field):
    migrated,_=c.rebind_state(state800,setup800.plan,TORCH,Monitor(),reference=reference);other=deepcopy(migrated)
    if field=='model':other['model']['weight'].values[0]+=.1
    elif field=='optimizer':other['optimizer']['state'][0]['step'].values[0]=0
    elif field=='scaler':other['scaler']={'scale':4.}
    elif field=='python_rng':other['python_rng']=(3,(1,2,3),None)
    elif field=='torch_rng':other['torch_rng'].values[0]=9
    elif field=='cuda_rng':other['cuda_rng'][0].values[0]=9
    elif field=='cursor':other['cursor']['index']=0
    elif field=='settings':other['settings']['seed']=43
    else:other['tf32_allowed']=True
    with pytest.raises(ValueError):c.verify_reload(state800,migrated,other,setup800.plan,TORCH,Monitor(),reference=reference)

@pytest.mark.parametrize('key,value',[('updates',True),('updates',819),('committed_exposures',12974),('training_resume_authorized',True),
    ('rng_reset_allowed',True),('origin_report',{}),('late_closed_journal_retention',{}),('runtime_audit_expected',{})])
def test_800_plan_never_promotes_observed819_or_missing_audits(setup800,key,value):
    plan=deepcopy(setup800.plan);plan[key]=value
    with pytest.raises(ValueError):c.validate_plan(plan)

def test_wrong_download_or_raw_pin_rejected_before_state_use(setup800):
    args=setup800
    with pytest.raises(ValueError,match='actual_report_bytes'):
        c.make_plan(args.source,b'{} ',b'{}',args.registration,**args.kwargs)
    bad=deepcopy(args.kwargs);bad['download_validator']=lambda *a,**k:{**args.transfer(),'published':{**args.transfer()['published'],'sha256':'f'*64}}
    with pytest.raises(ValueError,match='protected_transfer'):c.make_plan(args.source,b'{}',b'{}',args.registration,**bad)

def test_generation_pointer_last_uses800_and_exact_new_publisher(tmp_path,setup800,state800):
    old=c.load(c.OLD_WORKER,'_800_fixture_old_worker');clock=SimpleNamespace(now=0.);monitor=Monitor()
    files=old.Files(c,monitor,'S-1-5-21-1',[tmp_path],clock=lambda:clock.now,sleep=lambda n:setattr(clock,'now',clock.now+n),
        sid_reader=lambda p:'S-1-5-21-1',replace=os.replace,opener=lambda p:Path(p).open('rb',buffering=0))
    saved={};events=[]
    def save(value,stream):saved['state']=deepcopy(value);stream.write(b'explicit-fake-tensor-serialization')
    def load(stream,**kwargs):
        assert kwargs=={'map_location':'cpu','weights_only':True};stream.read();return deepcopy(saved['state'])
    torch=SimpleNamespace(**vars(TORCH),save=save,load=load,cuda=SimpleNamespace(is_initialized=lambda:False),
        serialization=SimpleNamespace(get_safe_globals=lambda:[]))
    folder=tmp_path/'training';fn=c.adapted_function(c.OLD_WORKER,'publish_generation',[('checkpoint-u00000450-','checkpoint-u00000800-',1)],dict(old.__dict__))
    cp,records,equality=fn(state800,setup800.plan,torch,files,reference,folder,project=PROJECT,stage=events.append)
    assert Path(cp['path']).name.startswith('checkpoint-u00000800-') and cp['updates']==800
    assert events[-1]=='pointer_published' and events.index('cpu_reload_equal')<events.index('before_pointer')
    assert records['checkpoint_receipt']['value']['publication_source_sha256']==setup800.plan['migration_worker_sha256']
    assert equality['all_preserved_fields_equal'] is True and state800['binding']==setup800.plan['old_binding']
    # The transaction is small fake serialization, not evidence about Torch/CPU.
    assert Path(cp['path']).read_bytes()==b'explicit-fake-tensor-serialization'

def test_default_parent_worker_inert_before_any_output_or_native(tmp_path,monkeypatch,capsys):
    parent=module(c.OWN_PATHS['parent']);worker=module(c.OWN_PATHS['worker'])
    monkeypatch.setattr(parent,'ROOT',tmp_path/'absent');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    monkeypatch.setattr(parent,'REGISTRATION_SHA',None)  # Explicit inert fixture even after Root registration.
    assert parent.main([])==worker.main([])==0 and parent.main(['--execute'])==2
    assert not list(tmp_path.iterdir()) and 'not_executed' in capsys.readouterr().out

def test_effective_parent_pin_has_no_config_hash_cycle(setup800):
    parent=module(c.OWN_PATHS['parent']);raw=deepcopy(setup800.registration);raw['sources'].pop('parent')
    effective=parent.effective_registration(c.canonical(raw))
    assert effective['sources']['parent']['sha256']==c.digest(c.bounded_raw(PROJECT/c.OWN_PATHS['parent']))
    assert set(raw['sources'])==set(effective['sources'])-{'parent'}

def test_transfer_and_reader_identity_codecs_compare_same_facts():
    stat_key=(7,8,751602840,12,1)
    assert [stat_key[i] for i in (0,1,4,2,3)]==[7,8,1,751602840,12]
    tree=ast.parse((PROJECT/c.OWN_PATHS['worker']).read_bytes())
    assert any(isinstance(n,ast.Constant) and n.value=='downloaded_file_identity_changed' for n in ast.walk(tree))
    calls=[ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)]
    assert not any(name.endswith('.prepare') for name in calls)

def test_direct_base_child_handoff_uses_raw_pinned_typed_parent_proof(setup800):
    proof={**setup800.transfer(),'checkpoint_deserialized':False,'training_resume_authorized':False,'source_registration':{'fixed':'fixture'}}
    leaf={'published':proof['published'],'source_registration':proof['source_registration'],'ssh_connection_closed':True,'remote_cleanup_verified':True}
    report={'parent_source_sha256':setup800.registration['sources']['download_parent']['sha256'],'state':'LAB800_checkpoint_bytes_and_owned_cleanup_verified',
        'overall_verified':True,'cleanup_verified':True,'remaining_processes':0,'exit_code':0,'transfer-result.json':{'value':leaf,'sha256':c.fingerprint(leaf)}}
    raw=c.canonical(report);reg=deepcopy(setup800.registration);reg['download_report']['sha256']=c.digest(raw)
    assert c.validate_prepared_download(raw,proof,reg) is proof
    bad=deepcopy(proof);bad['published']['sha256']='f'*64
    with pytest.raises(ValueError):c.validate_prepared_download(raw,bad,reg)
    with pytest.raises(ValueError):c.validate_prepared_download(raw+b' ',proof,reg)

def test_cpu_reservation_preserves_selected_backend_and_original_tip(setup800,monkeypatch):
    parent=module(c.OWN_PATHS['parent']);value={'selected_backend':'lab_cuda','latest':{'source_report':deepcopy(c.SOURCE_REPORT)}};seen=[]
    owner=SimpleNamespace(BACKENDS={'lab_cuda','windows_cuda'},read=lambda *a,**k:(value,'a'*64),
        require_latest=lambda *a,**k:(seen.append(k) or value,'b'*64))
    actual,pin=parent.backend_current({'modules':{'backend_owner':owner}}, {'expected_sid':'S-1-5-21-1','sid_reader':lambda p:'S-1-5-21-1'})
    assert actual is value and pin=='b'*64 and seen[0]['requested_backend']=='lab_cuda'
    assert seen[0]['progress']==c.PROGRESS and value['selected_backend']=='lab_cuda'

def test_unknown_cleanup_never_authorizes_owner_clear():
    parent=module(c.OWN_PATHS['parent'])
    assert parent.owner_cleanup_authorized({'cleanup_verified':None,'remaining_processes':None},{},{}) is False
    assert parent.owner_cleanup_authorized({'cleanup_verified':True,'remaining_processes':1},{},{}) is False

def test_lifecycle_adapts_only_declared_profile_and_labels():
    parent=module(c.OWN_PATHS['parent']);ns=parent.lifecycle({'source_pins':{}})
    assert 12288 in ns['execute_owned'].__code__.co_consts and 8192 not in ns['execute_owned'].__code__.co_consts
    assert 'origin-qualified800.json' in str(ns['execute_owned'].__code__.co_consts)
    assert 'original_histories_preserved' in str(ns['validate_execution'].__code__.co_consts)
    assert 'same_lab_four_attempts_preserved' not in str(ns['validate_execution'].__code__.co_consts)

@pytest.mark.parametrize('mode',['normal','late_final','cancel','complete'])
def test_real_cpu_lifecycle_uses12g_and_retains_native_cleanup_on_failure(tmp_path,monkeypatch,setup800,state800,mode):
    import test_dfine_windows_checkpoint_migration_v5 as fixtures
    from mnc_harness import process_runner,local_gpu_job,dfine_windows_control_publish
    parent=module(c.OWN_PATHS['parent']);guard=c.load((c.PARENT_GUARD_SOURCE,c.PARENT_GUARD_SHA),'_800_test_guard12')
    monkeypatch.setattr(fixtures.guard,'MEMORY',12*1024**3);api,_=fixtures.fake_native();clock=SimpleNamespace(now=10.);jobs=[]
    class Job:
        def __init__(self):
            self.api=api;self.job=900;self.process=102;self.evidence={'pid':102,'owner_sid':fixtures.SID,'process_created_filetime':202,
                'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False};jobs.append(self)
        def start(self,args,env,cwd,memory):
            assert memory==12288 and env['CUDA_VISIBLE_DEVICES']=='' and args[1:4]==['-I','-S','-B']
            assert Path(args[4]).name=='migrate-dfine-windows-lab800.py'
        def resume(self):pass
        def poll(self):
            if mode=='late_final':clock.now+=5.01
            if mode=='cancel':raise KeyboardInterrupt()
            if mode=='complete':
                manifest=json.loads((cwd/'manifest.json').read_bytes());header=manifest['parent_guard']
                # Real metadata transaction from explicit fake state/serializer.
                old=c.load(c.OLD_WORKER,'_800_complete_IO');monitor=Monitor()
                files=old.Files(c,monitor,fixtures.SID,[cwd],clock=lambda:clock.now,sleep=lambda n:setattr(clock,'now',clock.now+n),
                    sid_reader=lambda p:fixtures.SID,replace=os.replace,opener=lambda p:Path(p).open('rb',buffering=0))
                saved={}
                def save(v,f):saved['v']=deepcopy(v);f.write(b'explicit-small-fake-checkpoint')
                def load(f,**kw):assert kw=={'map_location':'cpu','weights_only':True};f.read();return deepcopy(saved['v'])
                torch=SimpleNamespace(**vars(TORCH),save=save,load=load,cuda=SimpleNamespace(is_initialized=lambda:False),serialization=SimpleNamespace(get_safe_globals=lambda:[]))
                publish=c.adapted_function(c.OLD_WORKER,'publish_generation',[('checkpoint-u00000450-','checkpoint-u00000800-',1)],dict(old.__dict__))
                cp,records,equality=publish(state800,setup800.plan,torch,files,reference,cwd/'training',project=PROJECT)
                native={'pid':102,'owner_sid':fixtures.SID,'process_created_filetime':202,'gpu_uuid':None,
                    'job_memory_max_bytes':12*1024**3,'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL'}
                heartbeat=json.loads((cwd/'parent-control-heartbeat.json').read_bytes())
                leaf={'schema_version':1,'purpose':c.PURPOSE,'state':'windows_checkpoint_migrated_and_cpu_reloaded','training_run_id':c.RUN,
                    'plan_sha256':c.fingerprint(setup800.plan),'old_binding':setup800.plan['old_binding'],'new_binding':setup800.plan['new_binding'],
                    **c.PROGRESS,**c.PRECISION,'checkpoint_protocol':c.PROTOCOL,'state_equality':equality,'durable_checkpoint':cp,**records,
                    'runtime_prepost':{'before':setup800.plan['runtime_audit_expected'],'after':setup800.plan['runtime_audit_expected']},
                    'native_controls_before':native,'native_controls_after':deepcopy(native),'source_sha256_before':c.SOURCE_SHA,'source_sha256_after':c.SOURCE_SHA,
                    'source_run_ledger_sha256_before':c.LAB_LEDGER_SHA,'source_run_ledger_sha256_after':c.LAB_LEDGER_SHA,'torch_cpu_imported':True,
                    'publication_source_sha256':setup800.plan['migration_worker_sha256'],
                    'parent_guard':{'header':header,'observed_sequence':1,'last_heartbeat':heartbeat,'direct_native_checks':1,
                        'maximum_direct_check_duration_seconds':0.,'inter_io_elapsed_is_resource_gap':False},
                    **{k:False for k in ('gpu_used','gpu_queried','model_constructed','optimizer_constructed','rng_restored','training_started',
                        'original_files_modified','run_ledger_modified','training_resume_authorized','backend_training_bitwise_identity_claimed','power_loss_directory_durability_claimed')}}
                (cwd/'migration-result.json').write_bytes(c.canonical(leaf))
            return 0
        def cleanup(self):self.job=None;return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',Job)
    member=local_gpu_job.OwnedJobMember(102,202,fixtures.SID)
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda _:(member,));monkeypatch.setattr(local_gpu_job,'job_pids',lambda _:(102,))
    original=guard.ParentSampler
    monkeypatch.setattr(guard,'ParentSampler',lambda *a,**k:original(*a,**k,clock=lambda:clock.now))
    cwd=tmp_path/str(uuid4());cwd.mkdir();qa=tmp_path/'qa';qa.mkdir();ledger=tmp_path/'history.json'
    history_raw=c.bounded_raw(PROJECT/c.HISTORY_PATH,c.LAB_LEDGER_SHA);ledger.write_bytes(history_raw)
    monkeypatch.setattr(parent,'QA',qa);monkeypatch.setattr(parent,'ROOT',tmp_path);monkeypatch.setattr(parent,'LEDGER',ledger)
    monkeypatch.setattr(parent,'REGISTRATION_SHA','b'*64);monkeypatch.setattr(parent,'unchanged',lambda _:None)
    context={'plan':setup800.plan,'registration':setup800.registration,'history':c.validate_history(history_raw),'history_raw':history_raw,
        'lab_raw':b'{}','fit_raw':b'{}','transfer_raw':b'{}','source':{},'source_pins':{},'validated_download_proof':setup800.transfer(),'modules':{
        'parent_guard':guard,'control_publish':dfine_windows_control_publish,
        'runtime':SimpleNamespace(host_resources=lambda _:{'available_ram_bytes':20*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':clock.now},check_host=lambda *a,**k:None),
        'support':SimpleNamespace(environment=lambda _: {},own_controls=lambda _:{'cpu_affinity_mask':15,'priority_class_value':0x4000})}}
    ns=parent.lifecycle(context);ns['time']=SimpleNamespace(monotonic=lambda:clock.now,sleep=lambda _:None)
    if mode=='complete':
        # Only the fixture root changes; all original metadata arithmetic runs.
        dest_ns={**c.old.__dict__,**vars(c),'PROJECT':tmp_path,'ROOT_RELATIVE':'.'}
        dest=c.adapted_function(c.OLD_CONTRACT,'validate_destination',[
            ('checkpoint-u00000450-[0-9a-f]{32}','checkpoint-u00000800-[0-9a-f]{32}',1),
            ('runtime/dfine-windows-checkpoint-migration-v5','.',1)],dest_ns)
        monkeypatch.setattr(c,'validate_destination',dest)
    if mode=='cancel':
        with pytest.raises(KeyboardInterrupt):ns['execute_owned'](cwd.name,cwd,context)
    else:ns['execute_owned'](cwd.name,cwd,context)
    report=json.loads((qa/(cwd.name+'.json')).read_bytes())
    assert report['cleanup_verified'] is True and report['remaining_processes']==0 and report['overall_verified'] is (mode=='complete')
    assert jobs[0].job is None and ledger.read_bytes()==history_raw
    manifest=json.loads((cwd/'manifest.json').read_bytes())
    assert manifest['source_pins']=={} and manifest['registration_sha256']=='b'*64
    if mode=='normal':
        assert report['parent_guard']['final_freshness_checked'] is True
        assert json.loads((cwd/'owner-context.json').read_bytes())['job_memory_max_bytes']==12*1024**3
    elif mode=='late_final':assert report['parent_guard']['final_freshness_checked'] is False
    elif mode=='complete':
        proof=parent.validate_success(report,context=context)
        assert proof['durable_checkpoint']['updates']==800 and proof['source_checkpoint']==setup800.cp
        assert proof['origin_report']==c.SOURCE_REPORT and proof['same800_global_tip_relabelled'] is False
        assert proof['original_histories_preserved'] is True and proof['publication_source_sha256']=='a'*64
        bad=deepcopy(report);bad['migration-result.json']['path']=str(tmp_path/'foreign.json')
        with pytest.raises(ValueError,match='artifact_path'):parent.validate_success(bad,context=context)
