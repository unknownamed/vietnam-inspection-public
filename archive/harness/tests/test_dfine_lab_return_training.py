"""Closed source/approval tests only; no SSH/native/model/resource calls."""
import ast,builtins,json,hashlib
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest
from contextlib import contextmanager
from mnc_harness import dfine_lab_return_migration as c
from mnc_harness import dfine_lab_return_training as r
from test_dfine_windows_training import module

SOURCE={
    'activation':{'path':'tools/run-dfine-windows-training-activated-v6.py','sha256':'6b1783d8b4f7d4109f1edccca914ad12f6538c45075b242d8272b80d99b33e4c'},
    'report':{'path':'qa-output/dfine-windows-training-v6/00000000-0000-4000-8000-7b9896f2653d-attempt.json','sha256':'5481d379acd1e1138f006d2ee2fcaf301e3ef24eba829daaea69175a2051905a'},
    'windows_history':{'path':'qa-output/dfine-windows-training-v6/closed-six-row-ledger.json','sha256':'0913d8666d649250b00413cd15fd65ad4efbe9f8ebf2f2dedb202a914236a742'}}


def guard_module(name):
    path=Path(r.GUARD);return r.module(r.PROJECT,{'path':r.GUARD,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()},name)


@pytest.fixture(scope='module')
def actual_source():
    old_open=Path.open;old_import=builtins.__import__
    def metadata(path,*a,**kw):
        if path.suffix=='.pth' or path.resolve()==(c.PROJECT/c.WINDOWS_LEDGER).resolve():
            raise AssertionError('no payload or live Windows ledger read during closed-source replay')
        return old_open(path,*a,**kw)
    def no_model(name,*a,**kw):
        if name.split('.')[0] in ('torch','torchvision'):raise AssertionError('model import forbidden')
        return old_import(name,*a,**kw)
    Path.open=metadata;builtins.__import__=no_model
    try:return c.prepare(source_registration=SOURCE)
    finally:Path.open=old_open;builtins.__import__=old_import


def test_actual_V6_closed_snapshot_replay_uses_700_not_650_or_live_ledger(actual_source):
    plan=actual_source['plan']
    assert {k:plan[k] for k in c.PROGRESS}=={'updates':700,'committed_exposures':11090,'cursor':{'epoch':11,'index':112}}
    assert plan['source_checkpoint']['sha256']=='30ad7e841bebeb4411bf48dff44aaa3cfdea35833a6d5b1c39bafc017dbddcfc'
    assert len(plan['history']['windows_qualified_tip_history']['attempts'])==6
    assert len(plan['history']['windows_original_five_attempts'])==5 and len(plan['history']['lab_original_four_attempts'])==4
    assert plan['allowed_state_changes']==['binding.runtime_pins_fingerprint']
    assert c.registered_source_metadata(actual_source['source_raw'],plan)==plan['source_checkpoint']
    assert plan['training_resume_authorized'] is False and plan['rng_reset_allowed'] is False


def test_exact_known_failed_seventh_row_is_cost_not_new_qualified_progress(actual_source):
    registration={key:{'path':pair[0],'sha256':pair[1]} for key,pair in c.KNOWN_V7_FAILURE.items()}
    proof,history_raw=c.known_closed7_failure(c.PROJECT,registration,actual_source['source_proof'],actual_source['windows_history_raw'])
    assert c.digest(history_raw)==c.KNOWN_V7_FAILURE['history'][1]
    assert proof['elapsed_wall_seconds']==12.28100000001723 and proof['qualification'] is False
    assert proof['new_qualified_progress'] is False and proof['failed_child_GPU_use_proven'] is None
    assert proof['cleanup_verified'] is True and proof['remaining_processes']==0
    assert len(json.loads(history_raw)['attempts'])==7 and proof['source_pins']
    registration['history']['sha256']='a'*64
    with pytest.raises(ValueError,match='only_exact_known'):c.known_closed7_failure(c.PROJECT,registration,{},b'{}')


@pytest.mark.parametrize('mutation',['first_cost','failed_cost'])
def test_coherent_known7_metadata_cost_mutation_is_rejected(actual_source,monkeypatch,mutation):
    registration={key:{'path':pair[0],'sha256':pair[1]} for key,pair in c.KNOWN_V7_FAILURE.items()}
    observed=json.loads(c.read(c.PROJECT,c.KNOWN_V7_FAILURE['history']))
    observed['attempts'][0 if mutation=='first_cost' else -1]['elapsed_wall_seconds']=0.
    original=c.read
    # An explicit parser seam bypasses the raw pin only to test the inner invariant.
    def read(root,pin,*a,**kw):
        if pin==c.KNOWN_V7_FAILURE['history']:return c.canonical(observed)
        return original(root,pin,*a,**kw)
    monkeypatch.setattr(c,'read',read)
    with pytest.raises(ValueError,match='failed_cost_required'):
        c.known_closed7_failure(c.PROJECT,registration,actual_source['source_proof'],actual_source['windows_history_raw'])


@pytest.mark.parametrize('progress',[650,True,701])
def test_only_actual_advanced_bounded_source_can_return(actual_source,progress):
    cp=deepcopy(actual_source['plan']['source_checkpoint']);cp['updates']=progress
    with pytest.raises(ValueError):c.source_progress(cp)


def test_unregistered_source_and_NEW_parent_are_inert(tmp_path,monkeypatch):
    with pytest.raises(ValueError,match='registration_pending'):c.prepare()
    p=module('tools/run-lab-dfine-train-return.py','_return_TRAIN_inert')
    monkeypatch.setattr(p,'execute',lambda **kw:pytest.fail('default must not execute'))
    assert p.main([])==0 and len(p.HELPER_SHA)==64
    monkeypatch.setattr(p,'REGISTRATION_SHA',None)
    with pytest.raises(ValueError,match='registration_pending'):p.prepare()
    assert not list(tmp_path.iterdir())


def test_actual_closed_CPU_registration_is_replayed_without_model_or_payload(monkeypatch):
    p=module('tools/run-lab-dfine-train-return.py','_return_TRAIN_registered_metadata')
    original_import=builtins.__import__;original_open=Path.open
    def no_model(name,*a,**kw):
        if name.split('.')[0] in ('torch','torchvision'):pytest.fail('model import forbidden')
        return original_import(name,*a,**kw)
    def metadata(path,*a,**kw):
        if path.suffix=='.pth':pytest.fail('payload read forbidden')
        return original_open(path,*a,**kw)
    monkeypatch.setattr(builtins,'__import__',no_model);monkeypatch.setattr(Path,'open',metadata)
    context=p.prepare();p.unchanged(context);checkpoint=context['return_proof']['durable_checkpoint']
    assert checkpoint['updates']==700 and checkpoint['committed_exposures']==11090
    assert checkpoint['cursor']=={'epoch':11,'index':112}
    assert checkpoint['sha256']=='96121da89f25ca4cd29166e7bef51480f4414e9a03bc43adcba931776dcc4305'
    assert context['registration']['return_report']['sha256']=='81c3441b7b4df49d7dd5e3f7d55bd6e7f04b781dc44d314603d0265344dc0329'
    assert context['guard'].RETURN_ORIGINAL_JOB=='00000000-0000-4000-8000-45db37dc376a'
    assert context['return_proof']['training_resume_authorized'] is False


def test_stale_or_other_selected_backend_blocks_before_any_owner_write(actual_source,tmp_path):
    plan=actual_source['plan'];context={**actual_source}
    # Explicit temporary metadata; never alter the actual shared owner or ledger.
    for name,raw in ((c.LAB_LEDGER,c.read(c.PROJECT,(c.LAB_LEDGER,c.LAB_LEDGER_SHA))),
            (c.WINDOWS_LEDGER,actual_source['windows_history_raw'])):
        target=tmp_path/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    tip={'selected_backend':'lab_cuda','active':None,'latest':{'source_report':SOURCE['report'],
        'payload_sha256':plan['source_checkpoint']['sha256'],**{k:plan[k] for k in c.PROGRESS}}}
    called=[]
    context.update(windows_validator=SimpleNamespace(unchanged=lambda _:None),registry_expected_sid='S-1-fixture',
        registry_sid_reader=lambda path:'S-1-fixture',backend_owner=SimpleNamespace(read=lambda *a,**kw:(tip,'a'*64),
            require_latest=lambda *a,**kw:called.append('exact_current_tip')))
    assert c.current_latest(tmp_path,context) is True and called==['exact_current_tip']
    tip['selected_backend']='windows_cuda'
    with pytest.raises(ValueError,match='current_latest_or_backend_changed'):c.current_latest(tmp_path,context)
    tip['selected_backend']='lab_cuda';tip['latest']['updates']=701
    with pytest.raises(ValueError,match='current_latest_or_backend_changed'):c.current_latest(tmp_path,context)
    closed=tmp_path/c.WINDOWS_LEDGER;closed.write_bytes(closed.read_bytes()+b' ')
    with pytest.raises(ValueError,match='source_or_evidence_changed'):c.current_latest(tmp_path,context)


def test_core_dispatch_transform_keeps_return_claim_separate_from_CPU_uuid():
    shared=module(r.SHARED[0],'_return_shared_transform_fixture')
    text=r.patch_run_chunk(shared,Path(r.CORE[0]).read_bytes());node=ast.parse(text).body[0]
    assert node.name=='run_chunk' and 'returned_predecessor(job)' in text
    assert "prior['original_claim']" in text and "prior['original_approval']" in text
    assert "qualified_windows_return" in text
    assert "yield_recovery['receipt']" in text  # Old pressure branch is retained, not repurposed.


def test_guard_diff_is_only_explicit_return_admission_and_finished_scope():
    def defs(path):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(Path(path).read_bytes()).body
        if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    old=defs(r.WARMUP_GUARD[0]);new=defs(r.GUARD)
    assert {k for k in old if new[k]!=old[k]}=={'validate_training_approval','_training_claim_successor','claim_training_chunk',
        '_quiescence_write_once','validate_quiescence_profile','terminal_pending_completion','_quiescence_completion'}
    for name in ('run_guardian','complete_terminal_pending_main','terminal_pending_identity','reconcile_retired_member',
            '_stop_owned','read_cgroup_evidence','pressure_reasons','shared_training_policy'):
        assert old[name]==new[name]


def test_shared_TRAIN_marker_uses_existing_G4_completion_and_other_modes_stay_closed(monkeypatch):
    g=guard_module('_return_guard_terminal_scope');called=[];g.QUIESCENCE_FRONTEND_SHA256='a'*64
    monkeypatch.setattr(g,'_quiescence_modules',lambda spec:(None,None,{'frontend_sha256':'a'*64}))
    monkeypatch.setattr(g,'_quiescence_completion',lambda *a:called.append(a) or True)
    command=SimpleNamespace(training_scope=g.TRAINING_SCOPE,entrypoint_sha256=g.TRAINING_WORKER_SHA256)
    spec=SimpleNamespace(policy=SimpleNamespace(mode='shared_training'),command=command)
    assert g.terminal_pending_completion(spec,object(),object()) is True and len(called)==1
    spec.policy.mode='unknown';assert g.terminal_pending_completion(spec,object(),object()) is False


def test_real_completion_validator_accepts_only_bound_TRAIN_frontend_and_final_release(monkeypatch):
    g=guard_module('_return_guard_real_completion');g.QUIESCENCE_FRONTEND_SHA256='a'*64
    spec=SimpleNamespace(cwd='/explicit-owned',policy=SimpleNamespace(mode='shared_training'),
        command=SimpleNamespace(training_scope=g.TRAINING_SCOPE,entrypoint_sha256=g.TRAINING_WORKER_SHA256,
            readonly_file_pins=(('/explicit-owned/quiescence-frontend.py','a'*64),)))
    pacer=SimpleNamespace(binding={'explicit_fixture':True},last_release={'stage':'training'},ack=None,window_count=3)
    marker={'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':pacer.binding,
        'last_release':pacer.last_release,'no_more_gpu_launches':True}
    monkeypatch.setattr(g,'_quiescence_read_json',lambda *a:marker)
    assert g._quiescence_completion(spec,pacer) is True
    spec.command.readonly_file_pins=()
    with pytest.raises(ValueError,match='completed_marker_changed'):g._quiescence_completion(spec,pacer)
    spec.command.readonly_file_pins=(('/explicit-owned/quiescence-frontend.py','a'*64),)
    marker['no_more_gpu_launches']=False
    with pytest.raises(ValueError,match='completed_marker_changed'):g._quiescence_completion(spec,pacer)


def test_new_return_claim_follows_6aa_never_return_payload_folder(monkeypatch):
    g=guard_module('_return_guard_claim');g.training_claim_key=lambda _: 'claim'
    approval={'training_mode':g.RETURN_TRAINING_MODE,'training_run_id':c.RUN,'chunk_index':4,
        'binding':{'same':'binding'},'lineage_binding':{'same':'lineage'},
        'resume_checkpoint':{'path':c.ROOT+'/00000000-0000-4000-8000-576f18824476/training/checkpoints/x.pth'}}
    previous={'scope':g.TRAINING_SCOPE,'claim_key':'claim','training_run_id':c.RUN,'chunk_index':3,
        'job_id':g.RETURN_ORIGINAL_JOB,'binding':approval['binding'],'lineage_binding':approval['lineage_binding']}
    assert g._training_claim_successor(previous,approval) is None
    previous['job_id']='00000000-0000-4000-8000-576f18824476'
    with pytest.raises(ValueError,match='duplicate_or_unknown_prior_claim'):g._training_claim_successor(previous,approval)


def test_return_approval_closed_before_any_unregistered_CPU_proof(monkeypatch):
    g=guard_module('_return_guard_registration');spec=object();g.RETURN_PARENT_SHA256=None
    with pytest.raises(ValueError,match='return_source_registration_pending'):
        g.validate_return_predecessor(spec,{},read_json=lambda *a:pytest.fail('closed before document read'))


@pytest.mark.parametrize('failure_cleanup',[None,False,True])
def test_real_controller_original_Ledger_keeps_both_locks_CAS_and_failure_hold(actual_source,tmp_path,monkeypatch,failure_cleanup):
    p=module('tools/run-lab-dfine-train-return.py','_return_controller_fixture')
    core=r.module(c.PROJECT,r.pin(r.CORE),'_return_original_Ledger_fixture')
    core.QA=tmp_path/'qa';p.QA=core.QA;p.LOCAL_ROOT=tmp_path/'private';p.PROJECT=tmp_path
    p.REGISTRATION_SHA='f'*64;calls=[];locks=[]
    @contextmanager
    def held(name):
        locks.append(name)
        try:yield
        finally:assert locks.pop()==name
    def save(path,value):
        Path(path).parent.mkdir(parents=True,exist_ok=True);Path(path).write_bytes(c.canonical(value))
    core.cuda=SimpleNamespace(save_report=save,hash_file=lambda path:hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        read_json=lambda path:json.loads(Path(path).read_bytes()))
    owner=r.module(c.PROJECT,r.pin(r.OWNER),'_return_real_CAS_fixture');sid='S-1-explicit-file-fixture'
    initial=deepcopy(actual_source['plan']['source_checkpoint']);returned={**initial,'sha256':'b'*64}
    tip={'schema_version':1,'purpose':owner.PURPOSE,'training_run_id':c.RUN,'identity_sha256':c.IDENTITY,
        'revision':0,'previous_sha256':None,'selected_backend':'lab_cuda','active':None,
        'latest':{'source_report':SOURCE['report'],'payload_sha256':initial['sha256'],
            **{k:initial[k] for k in c.PROGRESS},'scope':owner.SCOPE}}
    location=tmp_path/owner.RELATIVE;location.parent.mkdir();location.write_bytes(owner.canonical(tip))
    ctx={**actual_source,'backend_owner':owner,'registry_expected_sid':sid,'registry_sid_reader':lambda path:sid}
    ctx['windows_context']={**actual_source['windows_context'],
        'migration':SimpleNamespace(same_lab_run_lock=lambda:held('original-f0')),
        'support':SimpleNamespace(execution_lock=lambda:held('original-local'))}
    def current(context,current=False):
        if current:assert locks==['original-f0','original-local'];calls.append('current_tip')
    context={'r':r,'core':core,'guard':object(),'return_context':ctx,'return_parent':SimpleNamespace(c=c,unchanged=current),
        'return_proof':{'durable_checkpoint':returned},'registration':{'return_report':{'path':'fake-CPU.json','sha256':'c'*64}},
        'source_pins':{str(Path(p.__file__).resolve()):'d'*64},'context':{'explicit_stage_fixture':True}}
    monkeypatch.setattr(p,'prepare',lambda:context);monkeypatch.setattr(p,'unchanged',lambda _:None)
    number=[0]
    def stage(context,guard,ledger,*,seconds):
        assert locks==['original-f0','original-local'];assert seconds==1800
        number[0]+=1;index,prior=ledger.next_chunk()
        assert index==number[0]+3
        if number[0]==1:assert prior['purpose']=='qualified_return_pending' and prior['durable_checkpoint']['sha256']=='b'*64
        job='20000000-0000-4000-8000-%012d'%number[0];ledger.reserve(job,index)
        if failure_cleanup is not None:
            state='not_verified';clean=failure_cleanup;durable=None
        else:
            done=number[0]==2;u=2520 if done else 750;cur={'epoch':40,'index':0} if done else {'epoch':11,'index':912}
            durable={'updates':u,'committed_exposures':998*cur['epoch']+cur['index'],'cursor':cur,'sha256':str(number[0])*64}
            state='training_chunk_complete_and_cleanup_verified' if done else 'training_chunk_paused_and_cleanup_verified';clean=True
        report={'job_id':job,'chunk_index':index,'state':state,'cleanup_verified':clean,'durable_checkpoint':durable,
            'started_at':1.,'ended_at':3.,'elapsed_wall_seconds':2.,'stop_reason':'explicit_fake_stage'}
        path=core.QA/(job+'.json');save(path,report);ledger.finish(report,path);calls.append('stage');return report
    core.run_chunk=stage
    result=p.execute(continuous=True)
    state=json.loads((p.LOCAL_ROOT/'training-run.json').read_bytes());latest,_=owner.read(tmp_path,expected_sid=sid,sid_reader=lambda path:sid)
    assert locks==[] and state['original_history']==actual_source['plan']['history']
    assert len(state['attempts'])==(2 if failure_cleanup is None else 1)
    assert all(row['elapsed_wall_seconds']==2. for row in state['attempts'])
    if failure_cleanup is None:
        assert result['state']=='training_chunk_complete_and_cleanup_verified' and latest['latest']['updates']==2520
        assert latest['active'] is None and latest['latest']['source_report']['sha256']==state['attempts'][-1]['report_sha256']
    else:
        assert latest['latest']['updates']==700 and (latest['active'] is None)==failure_cleanup
        count=len(calls)
        with pytest.raises(ValueError,match='failed_or_unknown_attempt_holds'):p.execute(continuous=True)
        assert len(calls)==count


def test_actual_patched_run_chunk_stages_return_approval_and_all_sources_before_fake_dispatch(actual_source,tmp_path,monkeypatch):
    import io
    p=module('tools/run-lab-dfine-train-return.py','_return_real_chunk_fixture')
    core=r.module(c.PROJECT,r.pin(r.CORE),'_return_actual_patched_original_core');core.load_fit_parent()
    original_context=core.parent_evidence();g=guard_module('_return_actual_patched_guard')
    shared=module(r.SHARED[0],'_return_actual_patched_shared')
    core.HISTORICAL_QA=core.QA;core.QA=tmp_path/'qa';p.QA=core.QA;p.LOCAL_ROOT=tmp_path/'private';core.QA.mkdir()
    core.GUARD_SOURCE=c.PROJECT/r.GUARD;core.GUARD_SHA=hashlib.sha256(core.GUARD_SOURCE.read_bytes()).hexdigest()
    cp=deepcopy(actual_source['plan']['source_checkpoint']);owner_job='00000000-0000-4000-8000-576f18824476'
    cp.update(path=c.ROOT+'/'+owner_job+'/training/checkpoints/checkpoint-u00000700-'+('1'*32)+'.pth',
        sha256='b'*64,binding=actual_source['plan']['new_binding'])
    for key in ('pointer','commit','receipt'):cp[key]={'path':c.ROOT+'/'+owner_job+'/training/'+key+'.json','sha256':'c'*64}
    returned={'job_id':owner_job,'post_exit_audit':{'result_sha256':'d'*64}}
    sources={name:{'path':path,'sha256':hashlib.sha256((c.PROJECT/path).read_bytes()).hexdigest()} for name,path in
        {'guard':r.GUARD,'frontend':r.FRONTEND,'protocol':r.PROTOCOL[0],'warmup_parent':r.WARMUP[0],
         'warmup_guard':r.WARMUP_GUARD[0],'return_contract':'mnc_harness/dfine_lab_return_migration.py'}.items()}
    profile={'sources':sources,'warmup_report':r.pin(r.WARMUP_REPORT),'return_report':{'path':'explicit_fake_CPU.json','sha256':'e'*64}}
    ctx={'r':r,'core':core,'guard':g,'shared':shared,'context':original_context,'registration':profile,
        'return_parent':SimpleNamespace(c=c),'return_context':actual_source,'return_proof':{'durable_checkpoint':cp},
        'return_report':returned,'return_raw':c.canonical(returned),'source_pins':{str(core.GUARD_SOURCE):core.GUARD_SHA}}
    monkeypatch.setattr(p,'unchanged',lambda _:None);p.configure(ctx)
    holder=core.RunLedger(c.IDENTITY);holder.root=p.LOCAL_ROOT;holder.path=holder.root/'run.json';holder.root.mkdir()
    holder.value={**p.ledger_anchor(ctx),'state':'paused','active_job_id':None,'attempts':[]}
    holder.pending_yield=holder.pending_recovery=None
    holder.next_chunk=lambda:(4,{'purpose':'qualified_return_pending','expected_binding':cp['binding'],'durable_checkpoint':cp})
    uploaded={};closed=[];dispatch=[]
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*a):uploaded[self.name]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,name,mode):assert mode==0o700
        def file(self,name,mode):assert mode=='wx' and name not in uploaded;return Sink(name)
        def chmod(self,name,mode):assert mode==0o600
        def close(self):closed.append('sftp')
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):
            def boundary(**kw):dispatch.append(True);raise RuntimeError('explicit_fake_before_guardian_dispatch')
            return SimpleNamespace(is_active=lambda:True,open_session=boundary)
        def close(self):closed.append('ssh')
    def remote(client,script,*a,**kw):
        if script==core.cuda.SETUP:return {'own_uid':1015,'root':core.ROOT,'python_sha256':core.PYTHON_SHA,
            'python_version':[3,10,12],'isolated':True,'no_site':True}
        if script==core.cuda.PREFLIGHT:return deepcopy(original_context['fit_report']['preflight'])
        if script==core.cuda.NO_LAUNCH_AUDIT:return {'explicit_fixture':True}
        pytest.fail('no actual worker/probe/model query is permitted')
    monkeypatch.setattr(core.cuda,'connect',lambda:Client());monkeypatch.setattr(core.cuda,'remote_json',remote)
    monkeypatch.setattr(core.cuda,'evaluate_no_launch',lambda *a,**kw:{'cleanup_verified':True})
    report=core.run_chunk(original_context,g,holder,seconds=1800)
    assert dispatch==[True] and report['execution_attempted'] is False and closed[-1]=='ssh',{
        k:report.get(k) for k in ('stage','error_type','error_code')}
    spec=report['spec'];cwd=spec['cwd'];pins=dict(spec['command']['readonly_file_pins'])
    approved=json.loads(uploaded[cwd+'/training-approval.json']);prior=json.loads(uploaded[cwd+'/prior-chunk-report.json'])
    assert approved['training_mode']==g.RETURN_TRAINING_MODE and approved['chunk_index']==4
    assert prior['original_job_id']==g.RETURN_ORIGINAL_JOB and prior['durable_checkpoint']['updates']==700
    assert approved['binding_migration']['previous_claim']==prior['original_claim']
    assert owner_job not in prior['original_claim']['path']
    for key in ('original_claim','original_approval'):assert pins[prior[key]['path']]==prior[key]['sha256']
    for path,pin in pins.items():
        if path.startswith(cwd+'/'):assert hashlib.sha256(uploaded[path]).hexdigest()==pin,path
    assert c.canonical(json.loads(uploaded[cwd+'/spec.json']))==c.canonical(spec)
    assert uploaded[cwd+'/quiescence-warmup-guard.py']==Path(r.WARMUP_GUARD[0]).read_bytes()
    assert uploaded[cwd+'/quiescence-frontend.py']==Path(r.FRONTEND).read_bytes()
    assert holder.value['attempts'][0]['elapsed_wall_seconds']>=0 and holder.value['state']=='blocked'
