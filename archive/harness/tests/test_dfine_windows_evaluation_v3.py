"""Synthetic native/prediction fixtures only; no current TRAIN or GPU queries."""
import ast,hashlib,importlib.util,json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import pytest
from mnc_harness import dfine_windows_evaluation_v3 as c
import test_dfine_windows_evaluation_v2 as prior
from test_dfine_evaluation import evaluation_fixture

PROJECT=Path(__file__).resolve().parents[1]


def parent():
    spec=importlib.util.spec_from_file_location('_DEV_V3_test_parent',PROJECT/c.SOURCES['parent'])
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def registration():
    return {'schema_version':1,'purpose':'reviewed_windows_dfine_V9_completed_DEV175_v3','review_ref':'repository:explicit-fixture',
        'sources':{k:{'path':p,'sha256':'a'*64} for k,p in c.SOURCES.items()},
        'dependencies':{k:{'path':p,'sha256':c.FIXED_DEPENDENCIES[k]} for k,p in c.DEPENDENCIES.items()},
        'training_report':{'path':'qa-output/dfine-windows-training-v9/'+str(uuid4())+'-attempt.json','sha256':'b'*64},
        'limits':deepcopy(c.LIMITS)}


def test_default_closed_before_outputs_locks_or_model(tmp_path,monkeypatch):
    p=parent();monkeypatch.setattr(p,'ROOT',tmp_path/'absent')
    with pytest.raises(ValueError,match='completed_train_registration_pending'):p.prepare()
    assert p.main([])==0 and not list(tmp_path.iterdir())


@pytest.mark.parametrize('change',['updates','exposures','cursor','partial','precision','boolean_updates'])
def test_no_partial800_or_capability_can_enter_final_DEV(change):
    proof={'state':'windows_same_run_training_completed','training_completed':True,'durable_checkpoint':prior.old.checkpoint()}
    if change=='updates':proof['durable_checkpoint']['updates']=800
    elif change=='exposures':proof['durable_checkpoint']['committed_exposures']=12680
    elif change=='cursor':proof['durable_checkpoint']['cursor']={'epoch':12,'index':704}
    elif change=='partial':proof['training_completed']=False
    elif change=='precision':proof['durable_checkpoint']['autocast_enabled']=True
    else:proof['durable_checkpoint']['updates']=True
    with pytest.raises(ValueError):c.completed_training(proof)


def test_registered_dependencies_keep_actual_frozen_V9_and_helpers():
    for role,pin in c.FIXED_DEPENDENCIES.items():assert c.digest((PROJECT/c.DEPENDENCIES[role]).read_bytes())==pin
    assert c.SCORER_SHA==prior.c.SCORER_SHA and c.LIMITS==prior.c.LIMITS
    helper=c.load(PROJECT/c.DEPENDENCIES['train_worker'],c.FIXED_DEPENDENCIES['train_worker'],'_DEV_V3_actual_helper')
    fit=json.loads((PROJECT/'qa-output/dfine-local-fit-v2/00000000-0000-4000-8000-3e8aa7cc9a8d.json').read_bytes())
    from mnc_harness import dfine_windows_checkpoint_migration_v5 as metadata
    proof=helper.verified_assets_code(metadata,PROJECT/'runtime/dfine-windows-assets-v1',fit['manifest.json']['value']['source_pins'])
    assert proof['checked_source_files']==7 and proof['model_or_payload_read'] is False


def test_owned_stage_fresh_baselines_follow_heavy_suspended_setup():
    p=parent();tree=ast.parse((PROJECT/p.BASE[0]).read_bytes());original={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    derived=p._parent['protected_stage'];import inspect
    # The compiled body exposes its baseline positions in bytecode line tables;
    # use the exact AST transformer result by recording compilation input.
    captured=[];builtin_compile=compile
    def capture(source,*args,**kwargs):
        if isinstance(source,ast.Module):captured.append(source)
        return builtin_compile(source,*args,**kwargs)
    p.build_parent.__globals__['compile']=capture
    try:p.build_parent()
    finally:p.build_parent.__globals__.pop('compile')
    nodes={n.name:n for n in captured[0].body if isinstance(n,ast.FunctionDef)}
    for name in ('execute','actual_stage','write','parent_kernel_job_memory'):
        assert ast.dump(nodes[name],include_attributes=False)==ast.dump(original[name],include_attributes=False)
    body=next(n for n in nodes['protected_stage'].body if isinstance(n,ast.Try)).body
    positions={}
    for index,node in enumerate(body):
        text=ast.unparse(node)
        if "write(cwd / 'manifest.json', manifest)" in text:positions['heavy']=index
        if 'sampler = guard.ParentSampler' in text:positions['sampler']=index
        if 'first = support.checked_snapshot' in text:positions['first']=index
        if 'second = support.checked_snapshot' in text:positions['second']=index
        if 'child.resume()' in text:positions['resume']=index
    assert positions['heavy']<positions['sampler']<positions['first']<positions['second']<positions['resume']


def test_fixed_prediction_bootstrap_preserves_A5_wrapper_math():
    spec=importlib.util.spec_from_file_location('_DEV_V3_worker',PROJECT/c.SOURCES['worker']);worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
    original=prior.module('mnc_harness/adapters/dfine_windows_prediction_worker_v2.py')
    built=worker.build_worker()
    assert built['install_prediction_io'].__code__.co_code==original.install_prediction_io.__code__.co_code
    assert 'mnc_harness/dfine_windows_evaluation_v3.py' in built['run'].__code__.co_consts
    assert 'mnc_harness/dfine_windows_evaluation_v2.py' not in built['run'].__code__.co_consts


@pytest.mark.parametrize('mutation',['partial','active','different_last'])
def test_actual_prepare_rejects_unfinished_or_nonlatest_V9_before_dataset(monkeypatch,mutation):
    p=parent();reg=registration();del reg['sources']['parent'];raw=c.canonical(reg)
    p.REGISTRATION_SHA=c.digest(raw);original_read=c.read
    def read(path,*args,**kwargs):
        if Path(path)==p.REGISTRATION:return raw
        if Path(path)==PROJECT/reg['training_report']['path']:return b'{}'
        return original_read(path,*args,**kwargs)
    proof={'state':'windows_same_run_training_completed','training_completed':mutation!='partial','durable_checkpoint':prior.old.checkpoint()}
    state={'state':'completed','active_job_id':'active' if mutation=='active' else None,'active_stage_job_id':None,'active_stage_role':None,
        'attempts':[{'report':{'path':str(PROJECT/reg['training_report']['path']),'sha256':'c'*64 if mutation=='different_last' else reg['training_report']['sha256']}}]}
    fake=SimpleNamespace(prepare=lambda:{},validate_success=lambda *a,**kw:proof,ledger=lambda _:state)
    monkeypatch.setattr(c,'read',read);monkeypatch.setattr(c,'sources_unchanged',lambda _:None)
    monkeypatch.setattr(c,'load',lambda *a,**kw:fake)
    with pytest.raises(ValueError):p.prepare()


def test_all175_then_clean157_and_traceable_box_diagnostics(evaluation_fixture,monkeypatch):
    f=evaluation_fixture;monkeypatch.setattr(prior,'c',c);markers=prior.receipt_reader.__wrapped__(monkeypatch)
    reg=registration();cp=prior.old.checkpoint();batches=[]
    monkeypatch.setattr(c,'CLEAN_PATH',str(f.registration.common_clean_cohort.path));monkeypatch.setattr(c,'CLEAN_SHA',f.registration.common_clean_cohort.sha256)
    for index in range(7):
        b=f.batch(range(index*25,(index+1)*25));request=json.loads(b.request.path.read_bytes());raw=json.loads(b.result.path.read_bytes())
        if f.rows[0]['sample_id'] in raw['samples']:
            raw['samples'][f.rows[0]['sample_id']].update(raw_detections=[],detections=[])
        if f.rows[53]['sample_id'] in raw['samples']:
            from mnc_harness.dfine_training import global_nms
            detections=[{'bbox':[.2,.2,.3,.3],'score':.8,'source_class':0,'tile_index':0,'query_index':0}]
            raw['samples'][f.rows[53]['sample_id']].update(raw_detections=detections,detections=global_nms(detections))
        raw.update(checkpoint_sha256=cp['sha256'],**c.PRECISION);encoded=c.canonical(raw)
        report=prior.batch(request,encoded,reg,cp,monkeypatch)
        for stage in (report['gpu_stage'],report['audit_stage']):
            newcwd=str(PROJECT/'runtime/dfine-windows-dev-v3'/stage['job_id']);stage['cwd']=newcwd
            for header in (stage['parent_guard']['header'],stage['parent_guard']['first']['header'],stage['parent_guard']['last']['header'],stage['result.json']['value']['parent_guard']['header'],stage['result.json']['value']['parent_guard']['last_heartbeat']['header']):header['cwd']=newcwd
            stage['result.json']['sha256']=c.fingerprint(stage['result.json']['value'])
        prior.add_markers(report,reg,markers)
        batches.append({'index':index,'request':request,'raw':encoded,'registration':reg,'report':report})
    policy=c.parse(c.read(PROJECT/c.POLICY_PATH,c.POLICY_SHA));result=c.score_complete(f.dataset,batches,checkpoint=cp,policy=policy)
    assert result['native_policy']['counts']['expected_samples']==175 and result['common_clean_dev']['native_policy']['counts']['expected_samples']==157
    rows=result['error_analysis']['views']['native_policy'];assert len(rows)==175
    assert sum(row['image_miss'] for row in rows)==result['native_policy']['counts']['fn']
    assert sum(row['normal_false_positive'] for row in rows)==result['native_policy']['counts']['fp']
    assert result['native_policy']['counts']['fn']==result['native_policy']['counts']['fp']==1
    assert sum(len(row['unmatched_ground_truth_indices']) for row in rows)==93-result['native_policy']['counts']['matched_instances']
    assert all(row['source']['raw_prediction_sha256'] and row['source']['image_sha256'] for row in rows)
    assert result['error_analysis']['critical_severity_ground_truth_available'] is False
    with pytest.raises(ValueError,match='seven_batches'):c.score_complete(f.dataset,batches[:-1],checkpoint=cp,policy=policy)


def test_completion_handoff_waits_without_prepare_or_outputs(tmp_path,monkeypatch):
    p=parent();monkeypatch.setattr(p,'PROJECT',tmp_path);run=tmp_path/'private/run.json';run.parent.mkdir();run.write_text('{"state":"active"}')
    fake=SimpleNamespace(c=SimpleNamespace(STAGE_ROOT='private'),prepare=lambda:pytest.fail('active TRAIN cannot be replayed or started'))
    monkeypatch.setattr(c,'load',lambda *a,**kw:fake)
    assert p.completed_train_registration()=={'state':'waiting_for_completed_V9_training','new_execution':False}
    assert not p.REGISTRATION.exists()


def test_final_handoff_publishes_exact_profile_then_invokes_owned_DEV(tmp_path,monkeypatch):
    p=parent();monkeypatch.setattr(p,'PROJECT',tmp_path);p.REGISTRATION=tmp_path/'dev-registration.json'
    path=tmp_path/'private/run.json';path.parent.mkdir();path.write_text('{"state":"completed"}')
    final=tmp_path/'qa-output/dfine-windows-training-v9'/(str(uuid4())+'-attempt.json');final.parent.mkdir(parents=True);final.write_bytes(b'{}')
    pin={'path':str(final),'sha256':c.digest(b'{}')};calls=[];base={}
    state={'state':'completed','active_job_id':None,'active_stage_job_id':None,'active_stage_role':None,'attempts':[{'report':pin}]}
    proof={'state':'windows_same_run_training_completed','training_completed':True,'durable_checkpoint':prior.old.checkpoint()}
    fake=SimpleNamespace(c=SimpleNamespace(STAGE_ROOT='private'),prepare=lambda:base,ledger=lambda _:state,
        validate_success=lambda *a,**kw:calls.append('full_actual_TRAIN_validator') or proof)
    original_read=c.read
    def read(path,*args,**kwargs):
        path=Path(path)
        if not path.exists() and path.is_relative_to(tmp_path):path=PROJECT/path.relative_to(tmp_path)
        return original_read(path,*args,**kwargs)
    monkeypatch.setattr(c,'load',lambda *a,**kw:fake);monkeypatch.setattr(c,'read',read)
    monkeypatch.setattr(c,'sources_unchanged',lambda _:None)
    def execute():
        raw=p.REGISTRATION.read_bytes();assert p.REGISTRATION_SHA==p._parent['REGISTRATION_SHA']==c.digest(raw)
        assert json.loads(raw)['training_report']=={'path':final.relative_to(tmp_path).as_posix(),'sha256':pin['sha256']}
        calls.append('DEV_owned_executor');return {'state':'completed'}
    monkeypatch.setattr(p,'execute',execute)
    assert p.main(['--execute','--from-completed-train'])==0
    assert calls==['full_actual_TRAIN_validator','DEV_owned_executor']
