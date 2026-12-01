"""Explicit fake native and prediction evidence. No model/native/network runs."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import ast
import json
import pytest
from mnc_harness import dfine_windows_evaluation_v2 as c
from mnc_harness import dfine_windows_checkpoint_migration_v5 as mc
import test_dfine_windows_evaluation as old
from test_dfine_evaluation import evaluation_fixture

PROJECT=Path(__file__).resolve().parents[1]
guard=old.module(c.DEPENDENCIES['parent_guard'])


def module(path):return old.module(path)


def registration():
    from uuid import uuid4
    return {'schema_version':1,'purpose':'reviewed_windows_dfine_dev175_v2','review_ref':'repository:explicit-test-fixture',
        'sources':{k:{'path':v,'sha256':'a'*64} for k,v in c.SOURCES.items()},
        'dependencies':{k:{'path':v,'sha256':c.FIXED_DEPENDENCIES[k]} for k,v in c.DEPENDENCIES.items()},
        'training_report':{'path':'qa-output/dfine-windows-training-v4/'+str(uuid4())+'-attempt.json','sha256':'c'*64},
        'limits':deepcopy(c.LIMITS)}


def publication(stage,reg):
    def call(kind):return {'kind':kind,'budget_seconds':.5,'attempts':2,'retries':1,'retry_winerrors':[5],
        'elapsed_seconds':.109,'atomic_publish_succeeded':True,'same_prepared_temporary':True,
        'sample_values_regenerated':False,'immutable_payload_or_source_modified':False}
    stats={'publisher_sha256':c.FIXED_CONTROL_SOURCES['control_publisher'],'budget_seconds':.5,'completed_calls':2,
        'failed_calls':0,'total_retries':2,'maximum_publication_seconds':.109,'retry_winerrors':{'5':2},
        'last_by_kind':{'heartbeat':call('heartbeat'),'report':call('report')},'sample_values_regenerated':False,
        'immutable_payload_or_source_modified':False}
    stage.update(control_publication=stats,publication_snapshot_excludes_current_report_call=True)
    final=deepcopy(stats);final['completed_calls']+=1
    return {'schema_version':1,'purpose':'completed_windows_control_report_publication_v1','job_id':stage['job_id'],
        'report_sha256':c.fingerprint(stage),'parent_source_sha256':reg['sources']['parent']['sha256'],
        'registration_sha256':c.fingerprint(reg),'cleanup_verified':True,'remaining_processes':0,'control_publication':final}


def batch(request,raw,reg,cp,monkeypatch):
    monkeypatch.setattr(old,'c',c)
    value=old.batch_report(request,raw,reg,cp)
    for stage in (value['gpu_stage'],value['audit_stage']):
        leaf=stage['result.json']['value'];stage['parent_guard']=stage.pop('parent_resource_sampler')
        leaf['parent_guard']=leaf.pop('parent_heartbeat_evidence');header=stage['parent_guard']['header']
        header['cwd']=str(c.PROJECT/'runtime/dfine-windows-dev-v2'/stage['job_id']);stage['cwd']=header['cwd']
        header['job_memory_max_bytes']=12*1024**3;stage['job_memory_max_bytes']=12*1024**3
        for name in ('native_before','native_after'):leaf[name]['job_memory_max_bytes']=12*1024**3
        for heartbeat in (stage['parent_guard']['first'],stage['parent_guard']['last'],leaf['parent_guard']['last_heartbeat']):
            heartbeat['header']['job_memory_max_bytes']=12*1024**3
            for key in ('process_memory_max_bytes','job_memory_max_bytes'):heartbeat['native_controls'][key]=12*1024**3
        stage['parent_guard']['observed_owned_members']=deepcopy(stage['observed_owned_members'])
        stage['resource_monitor']={'checks':1,'max_gap_seconds':.1}
        stage['parent_kernel_job_memory']={'purpose':'parent_kernel_owned_job_peak_memory_v1','job_id':stage['job_id'],
            'job_memory_limit_bytes':12*1024**3,'peak_process_commit_bytes':2*1024**3,'peak_job_commit_bytes':3*1024**3,
            'host_available_ram_bytes':24*1024**3,'observed_monotonic':1.1,'sample_duration_seconds':.01,
            'queried_parent_owned_job_handle':True,'child_reported_estimate':False,'native_limits_verified':True,
            'host_check_status':'verified','host_error_type':None,'host_error_code':None,'protection_verified':True}
        stage['result.json']['sha256']=c.fingerprint(leaf)
    return value


@pytest.fixture
def receipt_reader(monkeypatch):
    markers={};original=c.read;actual_load=c.load
    def read(path,pin=None,limit=8*1024**2):
        path=Path(path)
        if path.name=='control-publication-receipt.json':
            if path.parent.name not in markers:raise ValueError('explicit_missing_fixture_marker')
            raw=c.canonical(markers[path.parent.name]);assert pin is None or c.digest(raw)==pin;return raw
        return original(path,pin,limit)
    def load(path,pin,name):
        if Path(path).name=='dfine_windows_parent_guard.py':return guard
        if Path(path).name=='dfine_windows_checkpoint_migration_v5.py':return SimpleNamespace(parse=c.parse,bounded_raw=read)
        return actual_load(path,pin,name)
    monkeypatch.setattr(c,'read',read);monkeypatch.setattr(c,'load',load)
    return markers


def add_markers(report,reg,markers):
    for stage in (report['gpu_stage'],report['audit_stage']):markers[stage['job_id']]=publication(stage,reg)


def test_inert_before_any_output_or_incomplete_training_gate(tmp_path,monkeypatch,capsys):
    p=module('tools/run-dfine-windows-dev-v2.py');w=module(c.SOURCES['worker'])
    monkeypatch.setattr(p,'ROOT',tmp_path/'none');monkeypatch.setattr(p,'QA',tmp_path/'qa')
    assert p.REGISTRATION_SHA is None and p.main([])==w.main([])==0 and p.main(['--execute'])==2
    assert not list(tmp_path.iterdir()) and 'actual_completed_train_registration_pending' in capsys.readouterr().out


@pytest.mark.parametrize('change',['capability','updates','exposures','cursor','purpose','precision','bool_updates'])
def test_neither_450_nor_451_or_incomplete_training_can_enter_dev(monkeypatch,change):
    monkeypatch.setattr(old,'c',c);old.test_only_actual_epoch40_training_can_enter_eval(change)


def test_full_native_and_completed_publication_proof_passes(receipt_reader,monkeypatch):
    request={'schema_version':1,'role':'DEV_INPUTS_ONLY','samples':[{}]*25};reg=registration();cp=old.checkpoint()
    report=batch(request,b'explicit_raw_prediction',reg,cp,monkeypatch);add_markers(report,reg,receipt_reader)
    proof=c.verify_batch(report,request=request,checkpoint=cp,registration_value=reg)
    assert proof['raw_prediction_sha256']==c.digest(b'explicit_raw_prediction')


@pytest.mark.parametrize('change',['missing_marker','late_publish','wrong_winerror','failed_publish','marker_raw','marker_count',
    'stale_final','reverse_time','missing_child','unknown_cleanup'])
def test_control_or_native_unknown_never_qualifies(receipt_reader,monkeypatch,change):
    request={'schema_version':1,'role':'DEV_INPUTS_ONLY','samples':[{}]*25};reg=registration();cp=old.checkpoint()
    report=batch(request,b'explicit_raw_prediction',reg,cp,monkeypatch);add_markers(report,reg,receipt_reader)
    stage=report['gpu_stage'];marker=receipt_reader[stage['job_id']]
    if change=='missing_marker':del receipt_reader[stage['job_id']]
    elif change=='late_publish':stage['control_publication']['maximum_publication_seconds']=.501
    elif change=='wrong_winerror':stage['control_publication']['retry_winerrors']={'32':2}
    elif change=='failed_publish':stage['control_publication']['failed_calls']=1
    elif change=='marker_raw':marker['report_sha256']='f'*64
    elif change=='marker_count':marker['control_publication']['completed_calls']=2
    elif change=='stale_final':stage['parent_guard']['final_check_monotonic']=7.
    elif change=='reverse_time':stage['parent_guard']['first']['sampled_monotonic']=2.
    elif change=='missing_child':stage['result.json']['value'].pop('parent_guard')
    else:stage['cleanup_verified']=None
    stage['result.json']['sha256']=c.fingerprint(stage['result.json']['value'])
    if change not in ('missing_marker','marker_raw'):marker['report_sha256']=c.fingerprint(stage)
    with pytest.raises(ValueError):c.verify_batch(report,request=request,checkpoint=cp,registration_value=reg)


def test_same_full175_then_clean157_scoring_with_all_seven_owned_receipts(evaluation_fixture,receipt_reader,monkeypatch):
    f=evaluation_fixture;reg=registration();cp=old.checkpoint();batches=[]
    monkeypatch.setattr(c,'CLEAN_PATH',str(f.registration.common_clean_cohort.path));monkeypatch.setattr(c,'CLEAN_SHA',f.registration.common_clean_cohort.sha256)
    for index in range(7):
        b=f.batch(range(index*25,(index+1)*25));request=json.loads(b.request.path.read_bytes());raw=json.loads(b.result.path.read_bytes())
        raw.update(checkpoint_sha256=cp['sha256'],**c.PRECISION);encoded=c.canonical(raw)
        report=batch(request,encoded,reg,cp,monkeypatch);add_markers(report,reg,receipt_reader)
        batches.append({'index':index,'request':request,'raw':encoded,'registration':reg,'report':report})
    policy=c.parse(c.read(PROJECT/c.POLICY_PATH,c.POLICY_SHA));result=c.score_complete(f.dataset,batches,checkpoint=cp,policy=policy)
    assert result['native_policy']['counts']['expected_samples']==175 and result['common_clean_dev']['native_policy']['counts']['expected_samples']==157
    assert result['native_policy']['counts']['tp']==53 and result['common_clean_dev']['native_policy']['counts']['tp']==35
    assert result['confidence'] is None and result['frozen_scoring_math_sha256']==c.SCORER_SHA and result['release_qualified'] is False
    with pytest.raises(ValueError,match='seven_batches'):c.score_complete(f.dataset,batches[:-1],checkpoint=cp,policy=policy)


def test_fixed_a5_math_and_metric_functions_remain_exact_ast_and_sources():
    oldtree=ast.parse((PROJECT/'mnc_harness/dfine_windows_evaluation.py').read_bytes());newtree=ast.parse((PROJECT/c.SOURCES['contract']).read_bytes())
    for name in ('completed_training','score_complete','scoring_projection'):
        fn=lambda tree:ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
        assert fn(oldtree)==fn(newtree)
    oldworker=ast.parse((PROJECT/'mnc_harness/adapters/dfine_windows_prediction_worker.py').read_bytes())
    newworker=ast.parse((PROJECT/c.SOURCES['worker']).read_bytes())
    wrapper=lambda tree:ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef)
        and n.name=='install_prediction_io'),include_attributes=False)
    assert wrapper(oldworker)==wrapper(newworker)
    assert c.digest((PROJECT/'mnc_harness/adapters/dfine_worker_v5.py').read_bytes())==c.A5_SHA
    assert c.digest((PROJECT/'mnc_harness/dfine_training.py').read_bytes())==c.GEOMETRY_SHA
    for key,pin in c.FIXED_DEPENDENCIES.items():assert c.digest((PROJECT/c.DEPENDENCIES[key]).read_bytes())==pin


def test_registered_helper_fixes_actual_empty_asset_source_gate_without_model():
    helper=c.load(PROJECT/c.DEPENDENCIES['train_worker'],c.FIXED_DEPENDENCIES['train_worker'],'_dev_v2_fixed_source_helper')
    manifest=json.loads((PROJECT/'runtime/dfine-windows-training-v2/00000000-0000-4000-8000-6a2e18cdebea/manifest.json').read_bytes())
    proof=helper.verified_assets_code(mc,PROJECT/'runtime/dfine-windows-assets-v1',manifest['assets_code_pins'])
    assert proof['checked_source_files']==7 and proof['model_or_payload_read'] is False


@pytest.mark.parametrize('change',['capability','cpu_audit_missing','active_job','active_stage','paused','different_last','completed'])
def test_real_prepare_requires_completed_audited_last_training_before_dataset_or_outputs(tmp_path,monkeypatch,change):
    parent=module('tools/run-dfine-windows-dev-v2.py');reg=registration();calls=[]
    base={'registration':{'sources':{'io':{'sha256':c.IO_SHA}}},'mc':object(),'assets_code_pins':{}}
    proof={'state':'windows_same_run_training_completed','training_completed':True,'durable_checkpoint':old.checkpoint()}
    ledger={'state':'completed','active_job_id':None,'active_stage_job_id':None,
        'attempts':[{'report':{'path':str(PROJECT/reg['training_report']['path']),'sha256':reg['training_report']['sha256']}}]}
    if change=='capability':proof.update(state='windows_resume_capability_and_cleanup_verified',training_completed=False)
    elif change=='active_job':ledger['active_job_id']='explicit_fake_active_uuid'
    elif change=='active_stage':ledger['active_stage_job_id']='explicit_fake_active_stage'
    elif change=='paused':ledger['state']='paused'
    elif change=='different_last':ledger['attempts'][-1]['report']['sha256']='f'*64
    def actual_validator(report,*,context):
        calls.append('actual_training_validator')
        assert report=={'explicit_test_raw':True} and context is base
        if change=='cpu_audit_missing':raise ValueError('explicit_cpu_audit_not_qualified')
        return proof
    train=SimpleNamespace(__file__=str(PROJECT/c.DEPENDENCIES['train_parent']),ledger=lambda context:deepcopy(ledger))
    activation=SimpleNamespace(CONTRACT_SHA=c.FIXED_DEPENDENCIES['train_contract'],prepare=lambda:base,
        core_parent=lambda:train,validate_success=actual_validator)
    def source_gate(*args):
        calls.append('after_completed_admission');raise RuntimeError('explicit_stop_before_dataset_or_native_execution')
    original_read=c.read
    def read(path,pin=None,limit=8*1024**2):
        if Path(path)==parent.REGISTRATION:return c.canonical(reg)
        if Path(path)==PROJECT/reg['training_report']['path']:return c.canonical({'explicit_test_raw':True})
        return original_read(path,pin,limit)
    def load(path,pin,name):
        if Path(path)==PROJECT/c.DEPENDENCIES['train_activation']:return activation
        if Path(path)==PROJECT/c.DEPENDENCIES['train_worker']:return SimpleNamespace(verified_assets_code=source_gate)
        raise AssertionError('source/dataset/native work before complete training admission')
    monkeypatch.setattr(parent,'ROOT',tmp_path/'root');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    monkeypatch.setattr(parent,'REGISTRATION_SHA','a'*64);monkeypatch.setattr(c,'read',read)
    monkeypatch.setattr(c,'sources_unchanged',lambda value:None);monkeypatch.setattr(c,'load',load)
    with pytest.raises((ValueError,RuntimeError)):parent.prepare()
    assert calls==['actual_training_validator']+(['after_completed_admission'] if change=='completed' else [])
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('fail_cpu',[False,True])
def test_real_parent_all7_batches_with_fake_native_jobs_and_completed_control_receipts(evaluation_fixture,tmp_path,monkeypatch,fail_cpu):
    from contextlib import nullcontext
    from mnc_harness import process_runner,local_gpu_job,dfine_windows_control_publish as publisher
    from test_dfine_evaluation import result as prediction_fixture
    f=evaluation_fixture;parent=module('tools/run-dfine-windows-dev-v2.py')
    monkeypatch.setattr(parent,'ROOT',tmp_path/'runtime/dfine-windows-dev-v2');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    monkeypatch.setattr(parent,'REGISTRATION_SHA','7'*64);monkeypatch.setattr(c,'PROJECT',tmp_path)
    monkeypatch.setattr(c,'CLEAN_PATH',str(f.registration.common_clean_cohort.path));monkeypatch.setattr(c,'CLEAN_SHA',f.registration.common_clean_cohort.sha256)
    original_read=c.read
    def source_or_fixture(path,pin=None,limit=8*1024**2):
        path=Path(path)
        if not path.exists() and path.is_relative_to(tmp_path):path=PROJECT/path.relative_to(tmp_path)
        return original_read(path,pin,limit)
    monkeypatch.setattr(c,'read',source_or_fixture)
    reg=registration();cp=old.checkpoint();events=[];jobs=[]
    snapshot={'gpu_uuid':c.GPU,'process_inventory_complete':True,'device_memory_complete':True,'process_ids':[77],
        'total_mib':12288,'free_mib':11000}
    support=SimpleNamespace(execution_lock=nullcontext,environment=lambda p:{'CUDA_VISIBLE_DEVICES':c.GPU},snapshot=lambda:deepcopy(snapshot),
        checked_snapshot=lambda v:v,admit_baseline=lambda a,b:{'explicit_fixture':True},monitor_resources=lambda *a:None,
        own_controls=lambda child:{'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL','priority_class_value':0x4000})
    runtime=SimpleNamespace(verify_base_python=lambda:{'path':str(Path(parent.sys._base_executable).resolve())},
        check_host=lambda *a,**kw:None,host_resources=lambda p:{'available_ram_bytes':24*1024**3,'disk_free_bytes':32*1024**3,
            'observed_monotonic':parent.time.monotonic()})
    metadata=SimpleNamespace(bounded_raw=lambda p,limit=4*1024**2:c.read(p,limit=limit),parse=c.parse)
    context={'registration':reg,'base':{'migration':SimpleNamespace(same_lab_run_lock=nullcontext)},'train':SimpleNamespace(),
        'support':support,'runtime':runtime,'mc':metadata,'checkpoint':cp,'binding':cp['binding'],'dataset':f.dataset,
        'train_raw':b'{}','settings_raw':b'{}','fit_receipt_raw':b'{}','assets_code_pins':{},'parent_guard':guard,
        'control_publisher':publisher,'policy':c.parse(c.read(PROJECT/c.POLICY_PATH,c.POLICY_SHA))}
    monkeypatch.setattr(parent,'prepare',lambda:context);monkeypatch.setattr(parent,'unchanged',lambda _:None)
    import mnc_harness.dfine_evaluation as shared
    monkeypatch.setattr(shared,'stage_dfine_development_inputs',lambda dataset,folder:{'role':'DEV_INPUTS_ONLY','samples':f.rows})
    monkeypatch.setattr(parent.time,'sleep',lambda _:None)
    monkeypatch.setattr(guard,'current_identity',lambda api:{'pid':101,'owner_sid':'S-1-5-21-1015','process_created_filetime':201})
    def controls(child,members,header,module):
        return {'job_limit_flags':0x2300,'process_memory_max_bytes':12*1024**3,'job_memory_max_bytes':12*1024**3,
            'members':[{**m.value(),'cpu_affinity_mask':15,'priority_class_value':0x4000} for m in members]}
    monkeypatch.setattr(guard,'native_controls',controls)
    def peak(child,runtime,cwd,job):
        return {'purpose':'parent_kernel_owned_job_peak_memory_v1','job_id':job,'job_memory_limit_bytes':12*1024**3,
            'peak_process_commit_bytes':2*1024**3,'peak_job_commit_bytes':3*1024**3,'host_available_ram_bytes':24*1024**3,
            'observed_monotonic':parent.time.monotonic(),'sample_duration_seconds':.01,'queried_parent_owned_job_handle':True,
            'child_reported_estimate':False,'native_limits_verified':True,'host_check_status':'verified','host_error_type':None,
            'host_error_code':None,'protection_verified':True}
    monkeypatch.setattr(parent,'parent_kernel_job_memory',peak)
    class FakeJob:
        def __init__(self):
            jobs.append(self);self.pid=1200+len(jobs);self.job=object();self.api=object();self.polls=0
            self.evidence={'pid':self.pid,'process_created_filetime':9000+self.pid,'owner_sid':'S-1-5-21-1015',
                'process_group':'private_windows_job','job_assigned_before_resume':True,'breakaway_allowed':False,'job_memory_max_bytes':12*1024**3}
        def start(self,args,env,cwd,memory):
            self.cwd=cwd;self.env=env;assert args[1:4]==['-I','-S','-B'] and memory==12288
            assert args[4]==str(PROJECT/c.SOURCES['worker'])
        def resume(self):
            manifest=c.parse(c.read(self.cwd/'manifest.json'));self.role=manifest['role'];request=manifest['request']
            state=c.parse(c.read(parent.ROOT/'run.json'));assert state['active_stage_job_id']==self.cwd.name
            assert (self.env['CUDA_VISIBLE_DEVICES']=='')==(self.role=='post_exit_cpu_audit')
            encoded=c.canonical(prediction_fixture(request,checkpoint_sha256=cp['sha256'])|c.PRECISION)
            leaf=batch(request,encoded,reg,cp,monkeypatch)['gpu_stage' if self.role=='predict_gpu' else 'audit_stage']['result.json']['value']
            native={**{key:self.evidence[key] for key in ('pid','owner_sid','process_created_filetime')},'cpu_count':4,
                'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL','job_memory_max_bytes':12*1024**3,
                'gpu_uuid':c.GPU if self.role=='predict_gpu' else None}
            leaf.update(native_before=native,native_after=deepcopy(native));heartbeat=c.parse(c.read(self.cwd/'parent-control-heartbeat.json'))
            leaf['parent_guard']={'header':manifest['parent_guard'],'observed_sequence':heartbeat['sequence'],'last_heartbeat':heartbeat,
                'direct_native_checks':2,'maximum_direct_check_duration_seconds':.01,'inter_io_elapsed_is_resource_gap':False}
            if self.role=='predict_gpu':parent.write(self.cwd/'predictions.json',c.parse(encoded));leaf['gpu_used']=True
            else:assert events[-1]=='predict_gpu:cleanup';leaf['gpu_stage_job_id']=manifest['gpu_stage_job_id']
            parent.write(self.cwd/'result.json',leaf)
            if fail_cpu and self.role=='post_exit_cpu_audit':parent.write(self.cwd/'failure.json',{'error_type':'ExplicitFixtureFailure'})
            events.append(self.role+':resume')
        def poll(self):
            self.polls+=1
            return None if self.polls==1 else 1 if fail_cpu and self.role=='post_exit_cpu_audit' else 0
        def cleanup(self):events.append(self.role+':cleanup');self.job=None;return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',FakeJob)
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda child:(local_gpu_job.OwnedJobMember(child.pid,9000+child.pid,'S-1-5-21-1015'),))
    outcome=parent.execute();state=c.parse(c.read(parent.ROOT/'run.json'))
    assert state['active_stage_job_id'] is None and state['elapsed_wall_seconds']>0 and all(events[i].endswith('cleanup') for i in range(1,len(events),2))
    if fail_cpu:
        assert outcome['state']=='blocked' and len(jobs)==2 and state['batches']==[]
        assert parent.execute()['new_execution'] is False and len(jobs)==2
    else:
        assert outcome['state']=='completed' and len(jobs)==14 and len(state['batches'])==7
        result=c.parse(c.read(outcome['result']['path'],outcome['result']['sha256']))
        assert result['all175_completed'] is True and result['native_policy']['counts']['expected_samples']==175
        assert result['common_clean_dev']['native_policy']['counts']['expected_samples']==157 and result['release_qualified'] is False
        assert parent.execute()['state']=='already_completed' and len(jobs)==14
