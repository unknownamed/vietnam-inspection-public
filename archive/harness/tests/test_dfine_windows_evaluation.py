"""Explicit native/Tensor fixtures only; no actual Job, Torch, GPU or SSH."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from mnc_harness import dfine_windows_evaluation as c
from mnc_harness import dfine_windows_parent_guard as parent_guard
from test_dfine_evaluation import evaluation_fixture

PROJECT=Path(__file__).resolve().parents[1]


def module(path):
    spec=importlib.util.spec_from_file_location('_windows_dev_pure_'+Path(path).stem.replace('-','_'),PROJECT/path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def registration():
    return {'schema_version':1,'purpose':'reviewed_windows_dfine_dev175_v1','review_ref':'repository:explicit-test-only',
        'sources':{k:{'path':v,'sha256':'a'*64} for k,v in c.SOURCES.items()},
        'dependencies':{k:{'path':v,'sha256':c.FIXED_DEPENDENCIES.get(k,'b'*64)} for k,v in c.DEPENDENCIES.items()},
        'training_report':{'path':'qa-output/dfine-windows-training-v1/'+str(uuid4())+'-attempt.json','sha256':'c'*64},'limits':deepcopy(c.LIMITS)}


def checkpoint():
    return {'sha256':'d'*64,'binding':{'explicit_test_binding':True},'cursor':{'epoch':40,'index':0},'updates':2520,
        'committed_exposures':39920,'purpose':'training','gradients_pending':False,**c.PRECISION}


def native(gpu,body,reg):
    pid=900 if gpu else 902;job=str(uuid4())
    actual={'pid':pid,'process_created_filetime':1000+pid,'owner_sid':'S-1-5-21-1015'}
    controls={**actual,'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL',
        'gpu_uuid':c.GPU if gpu else None,'job_memory_max_bytes':8*1024**3}
    body.update(native_before=controls,native_after=deepcopy(controls))
    snapshot={'gpu_uuid':c.GPU,'process_inventory_complete':True,'device_memory_complete':True,'process_ids':[77,88],
        'free_mib':11000,'per_process_memory_complete':False,'per_process_memory_bytes':None}
    stage={**actual,'job_id':job,'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False,
        'job_memory_max_bytes':8*1024**3,'controls':{'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL'},
        'observed_owned_members':[actual,{**actual,'pid':pid+1,'process_created_filetime':2000+pid}],
        'cleanup_verified':True,'remaining_processes':0,'exit_code':0,'failure.json':None,
        'resource_monitor':{'checks':3,'max_gap_seconds':.1},'gpu_cleanup_verified':gpu,'post_gpu_all_owned_members_absent':gpu,
        'baseline_snapshots':{'first':snapshot,'second':deepcopy(snapshot)},'post_gpu_snapshot':deepcopy(snapshot),
        'role':'predict_gpu' if gpu else 'post_exit_cpu_audit','source_registration_sha256':c.fingerprint(reg),
        'result.json':{'value':body,'sha256':c.fingerprint(body)}}
    header=parent_guard.make_header(job_id=job,cwd=PROJECT/'runtime/dfine-windows-dev-v1'/job,owner=actual,
        parent_identity={'pid':101,'process_created_filetime':201,'owner_sid':actual['owner_sid']},
        parent_source_sha256=reg['sources']['parent']['sha256'],registration_sha256=c.fingerprint(reg),controls={'cpu_affinity_mask':15})
    hb={'schema_version':1,'purpose':parent_guard.PURPOSE,'header':header,'sequence':1,'sampled_monotonic':1.,
        'sample_duration_seconds':.01,'observed_max_gap_seconds':.1,'native_controls':{'job_limit_flags':0x2000|0x100|0x200,
            'process_memory_max_bytes':8*1024**3,'job_memory_max_bytes':8*1024**3,'members':[
                {**r,'cpu_affinity_mask':15,'priority_class_value':0x4000} for r in stage['observed_owned_members']]},
        'host':{'available_ram_bytes':8*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':1.}}
    body['parent_heartbeat_evidence']={'header':header,'observed_sequence':1,'last_heartbeat':hb,'direct_native_checks':2,
        'maximum_direct_check_duration_seconds':.01,'inter_io_elapsed_is_resource_gap':False}
    stage['parent_resource_sampler']={'header':header,'checks':1,'observed_max_gap_seconds':.1,'first':hb,'last':hb,
        'final_freshness_checked':True,'final_check_monotonic':1.1,'readonly_native_sampling':True,'child_io_duration_is_resource_gap':False}
    stage['result.json']['sha256']=c.fingerprint(body)
    return stage


def batch_report(request,raw,reg,cp):
    runtime={'manifest_sha256':c.RUNTIME_SHA,'actual_all_file_sha256_verified':True,'pth_executed':False}
    inputs={'binding':cp['binding'],'sample_count':25,'request_sha256':c.fingerprint(request)}
    before={'state':'windows_a5_fixed_dev_predictions_completed','predict_code_unchanged':True,'original_a5_sha256':c.A5_SHA,
        'request_sha256':c.fingerprint(request),'checkpoint_sha256':cp['sha256'],'FD_weights_only_cpu_load':True,
        'safe_globals_cleared_and_empty':True,'model_optimizer_rng_math_changed':False,'prediction_sha256':c.digest(raw),
        'runtime_before':runtime,'inputs_before':inputs,'allocator_policy':{'gpu_uuid':c.GPU,'allocator_max_bytes':6*1024**3,
            'physical_reserve_bytes':4*1024**3,'fraction':.5,'cap_excludes_non_allocator_cuda_context_memory':True},
        'peak_allocated_bytes':1024**3,'peak_reserved_bytes':2*1024**3}
    gpu=native(True,before,reg)
    after={'state':'post_gpu_exit_dev_runtime_inputs_payload_verified','gpu_stage_job_id':gpu['job_id'],'runtime':runtime,
        'inputs':inputs,'request_sha256':c.fingerprint(request),'checkpoint_sha256':cp['sha256'],'selected_payload_bytes_reverified':True,
        'gpu_used':False,'gpu_queried':False,'prediction_sha256':c.digest(raw)}
    cpu=native(False,after,reg)
    return {'source_registration_sha256':c.fingerprint(reg),'parent_source_sha256':reg['sources']['parent']['sha256'],
        'source_pins_unchanged':True,'gpu_stage':gpu,'audit_stage':cpu}


def refresh(report):
    for stage in (report['gpu_stage'],report['audit_stage']):
        stage['result.json']['sha256']=c.fingerprint(stage['result.json']['value'])


def test_defaults_close_before_qualified_train_or_native_process(monkeypatch,tmp_path,capsys):
    parent=module('tools/run-dfine-windows-dev.py');worker=module('mnc_harness/adapters/dfine_windows_prediction_worker.py')
    monkeypatch.setattr(parent,'ROOT',tmp_path/'root');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    assert parent.main([])==worker.main([])==0 and parent.main(['--execute'])==2
    assert not parent.ROOT.exists() and not parent.QA.exists()
    assert 'actual_completed_train_registration_pending' in str(pytest.raises(ValueError, parent.prepare).value)


@pytest.mark.parametrize('change',['capability','updates','exposures','cursor','purpose','precision','bool_updates'])
def test_only_actual_epoch40_training_can_enter_eval(change):
    cp=checkpoint();proof={'state':'windows_same_run_training_completed','training_completed':True,'durable_checkpoint':cp}
    if change=='capability':proof.update(state='windows_resume_capability_and_cleanup_verified',training_completed=False)
    elif change=='updates':cp['updates']=451
    elif change=='exposures':cp['committed_exposures']=7146
    elif change=='cursor':cp['cursor']={'epoch':7,'index':160}
    elif change=='purpose':cp['purpose']='fit_probe_discarded'
    elif change=='precision':cp['autocast_enabled']=True
    else:cp['updates']=True
    with pytest.raises(ValueError,match='completed_training'):c.completed_training(proof)


@pytest.mark.parametrize('change',['unknown_inventory','owned_gpu_pid','foreign_member','unknown_start','unknown_cleanup','nonzero_exit',
    'CPU_failure','runtime_false','changed_raw_pin','missing_fd','changed_request','allocator_overcap','monitor_stall',
    'missing_sampler','stale_final','wrong_header','wrong_sequence','child_heartbeat_missing','direct_read_stall'])
def test_native_gpu_and_cpu_audit_cannot_be_replaced_by_bare_flags(change):
    req={'schema_version':1,'role':'DEV_INPUTS_ONLY','samples':[{}]*25};reg=registration();cp=checkpoint()
    report=batch_report(req,b'explicit fixture',reg,cp)
    if change=='unknown_inventory':report['gpu_stage']['post_gpu_snapshot']['process_inventory_complete']=False
    elif change=='owned_gpu_pid':report['gpu_stage']['post_gpu_snapshot']['process_ids'].append(901)
    elif change=='foreign_member':report['gpu_stage']['observed_owned_members'][1]['owner_sid']='S-1-other'
    elif change=='unknown_start':report['gpu_stage']['process_created_filetime']=None
    elif change=='unknown_cleanup':report['gpu_stage']['cleanup_verified']=None
    elif change=='nonzero_exit':report['gpu_stage']['exit_code']=75
    elif change=='CPU_failure':report['audit_stage']['failure.json']={'error_type':'ValueError'}
    elif change=='runtime_false':report['audit_stage']['result.json']['value']['runtime']=dict(report['audit_stage']['result.json']['value']['runtime'],actual_all_file_sha256_verified=False)
    elif change=='changed_raw_pin':report['audit_stage']['result.json']['sha256']='e'*64
    elif change=='missing_fd':report['gpu_stage']['result.json']['value']['FD_weights_only_cpu_load']=False
    elif change=='changed_request':report['gpu_stage']['result.json']['value']['request_sha256']='e'*64
    elif change=='allocator_overcap':report['gpu_stage']['result.json']['value']['peak_reserved_bytes']=7*1024**3
    elif change=='monitor_stall':report['audit_stage']['resource_monitor']['max_gap_seconds']=5.01
    elif change=='missing_sampler':report['gpu_stage'].pop('parent_resource_sampler')
    elif change=='stale_final':report['gpu_stage']['parent_resource_sampler']['final_check_monotonic']=6.01
    elif change=='wrong_header':report['gpu_stage']['parent_resource_sampler']['header']['parent_source_sha256']='e'*64
    elif change=='wrong_sequence':report['gpu_stage']['parent_resource_sampler']['checks']=2
    elif change=='child_heartbeat_missing':report['audit_stage']['result.json']['value'].pop('parent_heartbeat_evidence')
    else:report['audit_stage']['result.json']['value']['parent_heartbeat_evidence']['maximum_direct_check_duration_seconds']=5.01
    if change!='changed_raw_pin':refresh(report)
    with pytest.raises(ValueError):c.verify_batch(report,request=req,checkpoint=cp,registration_value=reg)


def test_cleanup_of_failed_stage_is_preserved_but_not_successfully_qualified():
    reg=registration();stage=native(True,{},reg);stage.update(exit_code=1,error_type='ValueError')
    c.native_cleanup(stage,gpu=True)
    with pytest.raises(ValueError):c.native_stage(stage,gpu=True)


def test_original_a5_predict_code_object_and_load_api_are_retained(monkeypatch):
    worker=module('mnc_harness/adapters/dfine_windows_prediction_worker.py')
    from mnc_harness.adapters import dfine_worker_v5
    from mnc_harness import dfine_windows_training_io
    a5=module('mnc_harness/adapters/dfine_worker_v5.py');original=a5.predict;events=[];state={'binding':{'test':True}}
    fake=SimpleNamespace(serialization=SimpleNamespace(clear_safe_globals=lambda:events.append('clear'),get_safe_globals=lambda:[]))
    fake.load=lambda stream,**kwargs:(events.append((stream,kwargs)) or state)
    class Reader:
        def __enter__(self):return 'explicit-owned-stream'
        def __exit__(self,*a):return False
    files=SimpleNamespace(hash=lambda _:None,reader=lambda p:Reader())
    a5._import_runtime=lambda _: (fake,'vision','classes')
    pub=SimpleNamespace(proxy_type=dfine_windows_training_io.TorchLoadProxy,published=lambda *a,**k:None)
    runtime=SimpleNamespace(configure_allocator=lambda *a:({'exact_fixture':True}),native_environment=lambda _:None)
    code,loads,bootstrap=worker.install_prediction_io(a5,files=files,publication=pub,runtime=runtime,owner={},site=Path('site'))
    assert a5.predict is original and code is original.__code__
    proxy,vision,classes=a5._import_runtime({});assert vision=='vision' and classes=='classes'
    assert proxy.load('fixed-owned-checkpoint',map_location='cpu',weights_only=True) is state
    assert loads==[{'binding':state['binding'],'cursor':None,'updates':None,'committed_exposures':None}]
    assert bootstrap['torch'] is fake and events==['clear',('explicit-owned-stream',{'map_location':'cpu','weights_only':True})]
    assert hashlib.sha256((PROJECT/'mnc_harness/adapters/dfine_worker_v5.py').read_bytes()).hexdigest()==c.A5_SHA


def test_full175_native100_and_clean157_use_unchanged_shared_math(evaluation_fixture,monkeypatch):
    f=evaluation_fixture;reg=registration();cp=checkpoint();batches=[]
    monkeypatch.setattr(c,'CLEAN_PATH',str(f.registration.common_clean_cohort.path))
    monkeypatch.setattr(c,'CLEAN_SHA',f.registration.common_clean_cohort.sha256)
    for index in range(7):
        b=f.batch(range(index*25,(index+1)*25));request=json.loads(b.request.path.read_bytes());raw=json.loads(b.result.path.read_bytes())
        raw.update(checkpoint_sha256=cp['sha256'],**c.PRECISION);encoded=c.canonical(raw)
        batches.append({'index':index,'request':request,'raw':encoded,'registration':reg,'report':batch_report(request,encoded,reg,cp)})
    policy=c.parse(c.read(PROJECT/c.POLICY_PATH,c.POLICY_SHA));result=c.score_complete(f.dataset,batches,checkpoint=cp,policy=policy)
    assert result['native_policy']['complete'] is True and result['native_policy']['counts']['expected_samples']==175
    assert result['common_clean_dev']['native_policy']['counts']['expected_samples']==157
    assert {k:result['native_policy']['counts'][k] for k in ('tp','fn','fp','tn')}=={'tp':53,'fn':0,'fp':0,'tn':122}
    assert {k:result['common_clean_dev']['native_policy']['counts'][k] for k in ('tp','fn','fp','tn')}=={'tp':35,'fn':0,'fp':0,'tn':122}
    assert result['frozen_scoring_math_sha256']==c.SCORER_SHA and result['confidence'] is None
    assert result['Linux_execution_evidence_fabricated'] is False and result['release_qualified'] is False
    with pytest.raises(ValueError,match='seven_batches'):c.score_complete(f.dataset,batches[:-1],checkpoint=cp,policy=policy)
    batches[6]['raw']+=b' '
    with pytest.raises(ValueError,match='raw_prediction'):c.score_complete(f.dataset,batches,checkpoint=cp,policy=policy)


@pytest.mark.parametrize('fail_cpu',[False,True])
def test_real_parent_seven_chunks_through_fake_job_and_actual_byte_pins(evaluation_fixture,tmp_path,monkeypatch,fail_cpu):
    """Execute parent/own_stage bodies; only native APIs and model are fake."""
    from contextlib import nullcontext
    from mnc_harness import process_runner,local_gpu_job
    from test_dfine_evaluation import result as prediction_fixture
    f=evaluation_fixture;parent=module('tools/run-dfine-windows-dev.py');train=module('tools/run-dfine-windows-training.py')
    monkeypatch.setattr(parent,'ROOT',tmp_path/'jobs');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    monkeypatch.setattr(parent,'REGISTRATION_SHA','7'*64);monkeypatch.setattr(c,'CLEAN_PATH',str(f.registration.common_clean_cohort.path))
    monkeypatch.setattr(c,'CLEAN_SHA',f.registration.common_clean_cohort.sha256)
    reg=registration();cp=checkpoint();events=[];counter=[]
    snapshot={'gpu_uuid':c.GPU,'process_inventory_complete':True,'device_memory_complete':True,'process_ids':[77],
        'total_mib':12288,'free_mib':11000}
    support=SimpleNamespace(execution_lock=nullcontext,environment=lambda p:{'CUDA_VISIBLE_DEVICES':c.GPU},snapshot=lambda:deepcopy(snapshot),
        checked_snapshot=lambda v:v,admit_baseline=lambda a,b:{'explicit_fixture':True},monitor_resources=lambda *a:None,
        own_controls=lambda child:{'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL','priority_class_value':0x4000})
    runtime=SimpleNamespace(check_host=lambda *a,**k:None,host_resources=lambda p:{'available_ram_bytes':8*1024**3,
        'disk_free_bytes':32*1024**3,'observed_monotonic':parent.time.monotonic()})
    mc=SimpleNamespace(bounded_raw=lambda path,limit=4*1024**2:c.read(path,limit=limit),parse=c.parse)
    context={'registration':reg,'train':train,'base':{'migration':SimpleNamespace(same_lab_run_lock=nullcontext)},
        'support':support,'runtime':runtime,'mc':mc,'checkpoint':cp,'binding':cp['binding'],'dataset':f.dataset,
        'train_raw':b'{}','settings_raw':b'{}','fit_receipt_raw':b'{}','assets_code_pins':{},
        'policy':c.parse(c.read(PROJECT/c.POLICY_PATH,c.POLICY_SHA))}
    monkeypatch.setattr(parent,'prepare',lambda:context);monkeypatch.setattr(parent,'unchanged',lambda _:None)
    import mnc_harness.dfine_evaluation as shared
    monkeypatch.setattr(shared,'stage_dfine_development_inputs',lambda dataset,folder:{'schema_version':1,'role':'DEV_INPUTS_ONLY','samples':f.rows})
    monkeypatch.setattr(parent.time,'sleep',lambda _:None)
    original_load=c.load
    def fixed_guard(path,pin,name):
        if name=='_fixed_windows_dev_parent_guard':c.read(path,pin,512*1024);return parent_guard
        return original_load(path,pin,name)
    monkeypatch.setattr(c,'load',fixed_guard)
    monkeypatch.setattr(parent_guard,'current_identity',lambda api:{'pid':101,'owner_sid':'S-1-5-21-1015','process_created_filetime':201})
    def fake_controls(child,members,header,module):
        return {'job_limit_flags':0x2000|0x100|0x200,'process_memory_max_bytes':8*1024**3,'job_memory_max_bytes':8*1024**3,
            'members':[{**m.value(),'cpu_affinity_mask':15,'priority_class_value':0x4000} for m in members]}
    monkeypatch.setattr(parent_guard,'native_controls',fake_controls)
    class FakeJob:
        def __init__(self):
            counter.append(True);self.pid=1200+len(counter);self.job=object();self.polls=0
            self.api=object()
            self.evidence={'pid':self.pid,'process_created_filetime':9000+self.pid,'owner_sid':'S-1-5-21-1015',
                'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False,'job_memory_max_bytes':8*1024**3}
        def start(self,args,env,cwd,memory):
            self.cwd=cwd;self.env=env
            assert args[1:4]==['-I','-S','-B'] and args[4]==str(PROJECT/c.SOURCES['worker']) and memory==8192
        def resume(self):
            manifest=c.parse(c.read(self.cwd/'manifest.json'));self.role=manifest['role'];self.manifest=manifest
            ledger=c.parse(c.read(parent.ROOT/'run.json'))
            assert ledger['active_stage_job_id']==self.cwd.name and ledger['active_stage_role']==self.role
            assert (self.env['CUDA_VISIBLE_DEVICES']=='')==(self.role=='post_exit_cpu_audit')
            req=manifest['request'];raw=c.canonical(prediction_fixture(req,checkpoint_sha256=cp['sha256'])|c.PRECISION)
            template=batch_report(req,raw,reg,cp)['gpu_stage' if self.role=='predict_gpu' else 'audit_stage']['result.json']['value']
            native_value={**{k:self.evidence[k] for k in ('pid','owner_sid','process_created_filetime')},
                'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL','job_memory_max_bytes':8*1024**3,
                'gpu_uuid':c.GPU if self.role=='predict_gpu' else None}
            template.update(native_before=native_value,native_after=deepcopy(native_value))
            hb=c.parse(c.read(self.cwd/'parent-control-heartbeat.json'))
            template['parent_heartbeat_evidence']={'header':manifest['parent_resource_header'],'observed_sequence':hb['sequence'],
                'last_heartbeat':hb,'direct_native_checks':2,'maximum_direct_check_duration_seconds':.01,'inter_io_elapsed_is_resource_gap':False}
            if self.role=='predict_gpu':
                assert len(req['samples'])==25;parent.write(self.cwd/'predictions.json',c.parse(raw));template['gpu_used']=True
            else:
                assert events[-1]=='predict_gpu:cleanup' and manifest['gpu_stage_externally_cleaned'] is True
                template['gpu_stage_job_id']=manifest['gpu_stage_job_id']
            parent.write(self.cwd/'result.json',template)
            if fail_cpu and self.role=='post_exit_cpu_audit':parent.write(self.cwd/'failure.json',{'error_type':'ExplicitFixtureFailure'})
            events.append(self.role+':resume')
        def poll(self):
            self.polls+=1
            if self.polls==1:return None
            return 1 if fail_cpu and self.role=='post_exit_cpu_audit' else 0
        def cleanup(self):
            events.append(self.role+':cleanup');self.job=None;return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',FakeJob)
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda child:(local_gpu_job.OwnedJobMember(child.pid,9000+child.pid,'S-1-5-21-1015'),))
    outcome=parent.execute();ledger=c.parse(c.read(parent.ROOT/'run.json'))
    assert ledger['active_stage_job_id'] is None and ledger['elapsed_wall_seconds']>0
    assert all(events[i].endswith('cleanup') for i in range(1,len(events),2))
    if fail_cpu:
        assert outcome['state']=='blocked' and len(counter)==2 and not ledger['batches']
        assert 'failed_batch_report' in ledger and 'result' not in ledger
    else:
        assert outcome['state']=='completed' and len(counter)==14 and len(ledger['batches'])==7
        scored=c.parse(c.read(outcome['result']['path'],outcome['result']['sha256']))
        assert scored['all175_completed'] is True and scored['native_policy']['counts']['expected_samples']==175
        assert scored['common_clean_dev']['native_policy']['counts']['expected_samples']==157
        assert scored['native_policy']['counts']['fp']==122  # Explicit all-positive fake, never a claimed quality result.
        assert parent.execute()['state']=='already_completed' and len(counter)==14
