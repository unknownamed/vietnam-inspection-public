"""Explicit fake CPU proof/worker/CAS fixtures; no real worker or resource query."""
import ast,hashlib,importlib.util,json,sys
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest
from mnc_harness import dfine_lab_return_pressure_continuation as h,dfine_backend_owner as owner

ROOT=Path(__file__).resolve().parents[1]
ENTRY=ROOT/'tools/run-lab-dfine-train-return-pressure.py'

def module(path,name):
    s=importlib.util.spec_from_file_location(name,ROOT/path);m=importlib.util.module_from_spec(s);sys.modules[name]=m;s.loader.exec_module(m);return m

@pytest.fixture
def context(tmp_path,monkeypatch):
    p=module('tools/run-lab-dfine-train-return-pressure.py','_explicit_pressure_parent')
    core=module('tools/run-lab-dfine-train-v5.py','_explicit_frozen_pressure_core')
    original=json.loads(h.read(ROOT,h.pair(h.ORIGINAL)));prior=json.loads(h.read(ROOT,h.pair(h.PRIOR)))
    snapshot=json.loads(h.read(ROOT,h.pair(h.SNAPSHOT)));cp=deepcopy(prior['durable_checkpoint'])
    cp.update(updates=800,committed_exposures=12680,cursor={'epoch':12,'index':704},
        path=original['spec']['cwd']+'/training/checkpoints/checkpoint-u00000800-abb285a9464940be8a07db31b1187925.pth')
    for k in ('pointer','commit','receipt'):cp[k]={'path':original['spec']['cwd']+'/training/'+('latest.checkpoint.json' if k=='pointer' else k+'.json'),'sha256':'a'*64}
    p.PROJECT=tmp_path;p.QA=tmp_path/'qa';p.QA.mkdir();p.LOCAL_ROOT=tmp_path/'same-run';p.LOCAL_ROOT.mkdir()
    p.REGISTRATION_SHA='f'*64;p.HELPER_SHA='e'*64
    def save(path,value):Path(path).parent.mkdir(parents=True,exist_ok=True);Path(path).write_bytes(h.canonical(value))
    core.QA=p.QA;core.cuda=SimpleNamespace(save_report=save,hash_file=lambda path:h.digest(Path(path).read_bytes()),
        read_json=lambda path:json.loads(Path(path).read_bytes()),evaluate_cleanup=lambda audit,spec:{'cleanup_verified':audit.get('explicit_typed_cleanup') is True})
    core.reconstruct_spec=lambda value,g:SimpleNamespace(**value)
    core.classify_chunk=lambda report,spec,evidence:(report['state'],report.get('durable_checkpoint'),None)
    reg={'explicit_registration_fixture':True};cpu_path=tmp_path/'fake-CPU-body.json';cpu_path.write_bytes(b'{"explicit_fake_CPU":true}')
    cpu_pin={'path':str(cpu_path),'sha256':h.digest(cpu_path.read_bytes())}
    outer=tmp_path/'fake-CPU-qualified.json';outer.write_bytes(b'{"explicit_fake_qualification":true}')
    outerpin={'path':str(outer),'sha256':h.digest(outer.read_bytes())}
    receipt={'path':'/tmp/mnc-harness-1015/00000000-0000-4000-8000-576f18824476/generation-recovery-receipt.json','sha256':'b'*64}
    cpupro={'state':'return_pressure_published800_CPU_and_cleanup_verified','durable_checkpoint':cp,'original_report':h.pair(h.ORIGINAL),
        'cpu_report':cpu_pin,'cpu_receipt':receipt,'source_registration':reg,'cpu_elapsed_wall_seconds':444.,'metadata_qualification_elapsed_wall_seconds':.25,
        'positive_resource_cause_observed':True,'original_failed_attempt_rewritten':False,
        'failed_strict819_outer':{'path':'explicit-failed-outer.json','sha256':'f1ebd19c1f555c876d70b584c76256af3c3e0f7de04e5da116e48f43133752f0'},
        'loss_record':{'observation_report':{'path':'explicit-observation.json','sha256':'6047cb4259370a3bdf28c50186b7d58b068002d3c85e0968c987770f6c2e8a67'},
            'observed_optimizer_commit':{'updates':819,'committed_exposures':12974,'cursor':{'epoch':13,'index':0}},
            'qualified_published_progress':{'updates':800,'committed_exposures':12680,'cursor':{'epoch':12,'index':704}},
            'observed_unsaved_optimizer_updates':19,'observed_committed_crop_delta':294,'discarded_exposure_completeness':'unknown',
            'partial_forward_or_accumulation_tail':'unknown','exact_total_discarded_exposures':None,
            'journal_raw_hash_recorded':False,'observed_progress_is_checkpoint_qualification':False,
            'observed_counts_are_provisional':True,'observation_basis':'pinned_observation_without_original_journal_SHA'}}
    locks=[]
    @contextmanager
    def held(name):
        locks.append(name)
        try:yield
        finally:assert locks.pop()==name
    returned={'backend_owner':owner,'registry_expected_sid':'S-1-explicit-fixture','registry_sid_reader':lambda path:'S-1-explicit-fixture',
        'windows_context':{'migration':SimpleNamespace(same_lab_run_lock=lambda:held('original-f0')),
            'support':SimpleNamespace(execution_lock=lambda:held('original-common'))}}
    b={'core':core,'guard':object(),'context':{'fit_evidence':{'binding':cp['binding']}},'source_pins':{},'return_context':returned}
    c={'root':tmp_path,'h':h,'base_context':b,'base':SimpleNamespace(source_profile=lambda _:original['lab_return_source_profile']),
        'parent_sha256':'d'*64,'registration':{'cpu_qualification_report':outerpin},'proof':cpupro,'snapshot':snapshot,
        'original':original,'original_raw':h.read(ROOT,h.pair(h.ORIGINAL)),'prior':prior,'durable_checkpoint':cp,
        'cpu_report':json.loads(cpu_path.read_bytes()),'cpu_raw':cpu_path.read_bytes(),'receipt':{},'source_registration':reg}
    live=p.LOCAL_ROOT/'training-run.json';save(live,snapshot)
    for pin in (h.ORIGINAL,h.PRIOR):
        report=json.loads(h.read(ROOT,h.pair(pin)));save(p.QA/(report['job_id']+'.json'),report)
    tip={'schema_version':1,'purpose':owner.PURPOSE,'training_run_id':owner.RUN,'identity_sha256':owner.IDENTITY,
        'revision':0,'previous_sha256':None,'selected_backend':'lab_cuda','active':None,'latest':h.tip(h.pair(h.PRIOR),prior['durable_checkpoint'],owner)}
    location=tmp_path/owner.RELATIVE;location.parent.mkdir(parents=True);location.write_bytes(owner.canonical(tip))
    monkeypatch.setattr(p,'prepare',lambda:c);monkeypatch.setattr(p,'unchanged',lambda _:None);p.configure(c)
    return SimpleNamespace(p=p,c=c,core=core,live=live,registry=location,locks=locks,save=save,calls=[])


def stage(t,*,cleanup=True,failed=False,done=False):
    def run(context,g,ledger,*,seconds):
        assert t.locks==['original-f0','original-common'];assert seconds==3600
        index,prior=ledger.next_chunk();assert index>=6
        if index==6:
            assert prior['purpose']=='verified_resource_yield_pending' and prior['durable_checkpoint']==t.c['durable_checkpoint']
            recovered=ledger.pending_yield;job=recovered['successor_intent']['job_id']
            predecessor,docs=t.core.resource_yield_predecessor(recovered,job,context['fit_evidence']|{'registration':{}},g)
            assert predecessor['original_job_id']==t.c['original']['job_id'] and predecessor['durable_checkpoint']['updates']==800
            assert docs['resource-yield-cpu-report.json']==t.c['cpu_raw']
        else:job='20000000-0000-4000-8000-%012d'%index
        ledger.reserve(job,index)
        cp=deepcopy(prior['durable_checkpoint']);cp.update(updates=2520 if done else 850,committed_exposures=39920 if done else 13470,
            cursor={'epoch':40,'index':0} if done else {'epoch':13,'index':496},sha256='8'*64)
        report={'job_id':job,'training_run_id':owner.RUN,'chunk_index':index,'started_at':1.,'ended_at':4.,'elapsed_wall_seconds':3.,
            'state':'training_chunk_stopped_and_cleanup_verified' if failed else 'training_chunk_complete_and_cleanup_verified' if done else 'training_chunk_paused_and_cleanup_verified',
            'cleanup_verified':cleanup,'ssh_connection_closed':True,'initial_resume':prior['durable_checkpoint'],
            'durable_checkpoint':None if failed else cp,'expected_binding':cp['binding'],'spec':{'job_id':job},
            'post_exit_audit':{'explicit_typed_cleanup':cleanup},'lab_return_source_profile':t.c['original']['lab_return_source_profile']}
        path=t.p.QA/(job+'.json');t.core.cuda.save_report(path,report);ledger.finish(report,path)
        if not failed:t.core.publish_qualified_checkpoint(report,path,SimpleNamespace(job_id=job),context['fit_evidence'])
        t.calls.append(job);return report
    t.core.run_chunk=run


def test_default_closed_before_ANY_source_or_runtime_read(tmp_path,monkeypatch,capsys):
    p=module('tools/run-lab-dfine-train-return-pressure.py','_closed_pressure_parent')
    assert p.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'
    monkeypatch.setattr(p,'REGISTRATION_SHA',None);monkeypatch.setattr(p,'HELPER_SHA',None)
    monkeypatch.setattr(Path,'read_bytes',lambda *a:pytest.fail('closed gate must not read'))
    with pytest.raises(ValueError,match='actual_CPU_registration_pending'):p.prepare()


@pytest.mark.parametrize('mutation',['none','first_cost','remove_original','cpu_cost0','cpu_cost_bool','unknown_active','wrong_ledger_state'])
def test_original_two_rows_cost_CPU_link_and_unknowns(context,mutation):
    t=context;v=json.loads(t.live.read_bytes())
    if mutation=='first_cost':v['attempts'][0]['elapsed_wall_seconds']=0
    elif mutation=='remove_original':v['attempts'].pop()
    elif mutation.startswith('cpu_cost'):
        link=h.recovery_link(t.c);link['protected_cpu_elapsed_wall_seconds']=True if mutation.endswith('bool') else 0;v['positive_pressure_recoveries']=[link]
    elif mutation=='unknown_active':v['active_job_id']='00000000-0000-4000-8000-576f18824476'
    elif mutation=='wrong_ledger_state':v['state']='paused'
    if mutation=='none':assert t.p.history(t.c,v)['durable_checkpoint']['updates']==800
    else:
        with pytest.raises((ValueError,KeyError)):t.p.history(t.c,v)


@pytest.mark.parametrize('cleanup',[True,None,False])
def test_published800_recovery_preserves_tip_source_and_next_failure_hold(context,cleanup):
    t=context;before=deepcopy(t.c['snapshot']['attempts']);stage(t,cleanup=cleanup,failed=cleanup is not True)
    result=t.p.execute(seconds=3600)
    value=json.loads(t.live.read_bytes());registry=json.loads(t.registry.read_bytes())
    assert t.locks==[] and value['attempts'][:2]==before and len(value['attempts'])==3
    assert value['positive_pressure_recoveries']==[h.recovery_link(t.c)] and len(value['resource_yield_recoveries'])==1
    assert value['resource_yield_recoveries'][0]['resume_updates']==800
    assert value['attempts'][2]['elapsed_wall_seconds']==3. and value['positive_pressure_recoveries'][0]['protected_cpu_elapsed_wall_seconds']==444.
    loss=value['positive_pressure_recoveries'][0]['loss_record']
    assert loss['observed_optimizer_commit']['updates']==819 and loss['exact_total_discarded_exposures'] is None
    assert loss['discarded_exposure_completeness']==loss['partial_forward_or_accumulation_tail']=='unknown'
    if cleanup is True:
        assert registry['active'] is None and registry['latest']['updates']==850
        assert result['lab_return_pressure_profile']==t.p.profile(t.c)
        assert t.p.validate_success(result,context=t.c)['durable_checkpoint']['updates']==850
    else:
        assert registry['active'] is not None and registry['latest']['updates']==800 and value['state']=='blocked'
        prior=t.live.read_bytes();calls=len(t.calls)
        with pytest.raises(ValueError):t.p.execute(seconds=3600)
        assert t.live.read_bytes()==prior and len(t.calls)==calls


def test_new_known_clean_failure_clears_own_owner_but_does_not_recover_again(context):
    t=context;stage(t,cleanup=True,failed=True);t.p.execute(seconds=3600)
    assert json.loads(t.registry.read_bytes())['active'] is None
    assert json.loads(t.registry.read_bytes())['latest']['updates']==800
    with pytest.raises(ValueError,match='new_failed_or_unqualified_suffix_holds'):t.p.execute(seconds=3600)
    assert len(t.calls)==1


@pytest.mark.parametrize('commit_then_lose_response',[False,True])
def test_report_to_owner_CAS_crash_reconciles_exactly_once(context,monkeypatch,commit_then_lose_response):
    t=context;stage(t);real=owner.compare_exchange;failed=[False]
    def exchange(root,pin,value,**kw):
        if value['latest']['updates']==850 and not failed[0]:
            failed[0]=True
            if commit_then_lose_response:real(root,pin,value,**kw)
            raise RuntimeError('explicit_response_loss')
        return real(root,pin,value,**kw)
    monkeypatch.setattr(owner,'compare_exchange',exchange)
    with pytest.raises(RuntimeError,match='explicit_response_loss'):t.p.execute(seconds=3600)
    value=json.loads(t.live.read_bytes());selected=t.p.history(t.c,value)
    access={'expected_sid':'S-1-explicit-fixture','sid_reader':lambda path:'S-1-explicit-fixture'}
    current,pin=owner.read(t.p.PROJECT,**access)
    # This pure operation is called by execute only under the original two locks.
    current,pin=t.p.synchronize_owner(t.c,current,pin,selected,owner=owner,access=access)
    before=t.registry.read_bytes();t.p.synchronize_owner(t.c,current,pin,selected,owner=owner,access=access)
    assert t.registry.read_bytes()==before and current['active'] is None and current['latest']['updates']==850
    assert len(value['attempts'])==3 and len(value['positive_pressure_recoveries'])==1 and len(t.calls)==1


def test_same_update_CPU_proof_never_relabels_existing800_tip(context):
    t=context;v=json.loads(t.live.read_bytes());selected=t.p.history(t.c,v);access={'expected_sid':'S-1-explicit-fixture','sid_reader':lambda path:'S-1-explicit-fixture'}
    before=t.registry.read_bytes();current,pin=owner.read(t.p.PROJECT,**access);adopted,pin=t.p.synchronize_owner(t.c,current,pin,selected,owner=owner,access=access)
    assert t.registry.read_bytes()==before
    assert adopted['latest']['updates']==800 and adopted['latest']['source_report']==h.pair(h.PRIOR)
    bad=deepcopy(selected);bad['source_report']={'path':'other.json','sha256':'1'*64}
    with pytest.raises(ValueError):t.p.synchronize_owner(t.c,adopted,pin,bad,owner=owner,access=access)


def test_exact_actual_pressure_cause_and_frozen_source_pins_only():
    from mnc_harness import dfine_generation_recovery as contract
    env=module('mnc_harness/dfine_lab_return_pressure_recovery.py','_readonly_CPU_registration_helper')
    guard=module('profiles/dfine-shared-return-v1/mnc_harness/lab_training_guard_v5.py','_actual_pressure_guard_pure')
    report=json.loads(h.read(ROOT,h.pair(h.ORIGINAL)))
    v=contract.prior_report(report,guard=guard,registration=env.source_registration(contract))
    assert v['positive_resource_cause_observed'] is True and v['stop_reasons']==['host_memory_pressure']
    assert v['durable_checkpoint'] is None and v['failure_artifact_verification_pending'] is True
    assert hashlib.sha256((ROOT/h.BASE[0]).read_bytes()).hexdigest()==h.BASE[1]


@pytest.mark.parametrize('change',['none','exact_total','complete','qualified819','count0','hash_claim','nonprovisional'])
def test_observed819_remains_provisional_and_partial_tail_unknown(context,change):
    proof=deepcopy(context.c['proof']);loss=proof['loss_record']
    if change=='exact_total':loss['exact_total_discarded_exposures']=294
    elif change=='complete':loss['discarded_exposure_completeness']='complete'
    elif change=='qualified819':loss['qualified_published_progress']['updates']=819
    elif change=='count0':loss['observed_unsaved_optimizer_updates']=0
    elif change=='hash_claim':loss['journal_raw_hash_recorded']=True
    elif change=='nonprovisional':loss['observed_counts_are_provisional']=False
    if change=='none':assert h.loss_evidence(proof)==loss
    else:
        with pytest.raises(ValueError):h.loss_evidence(proof)


def test_actual_CPU800_uploads_enter_frozen_a021_resource_yield_admission(tmp_path,monkeypatch):
    """Actual retained CPU evidence; explicit fake SFTP stops before dispatch.

    No payload is read. The frozen guard recompiles its actual staged CPU
    validators and validates CURRENT7976's publication, not an ordinary resume.
    """
    import io
    p=module('tools/run-lab-dfine-train-return-pressure.py','_actual_pressure_upload_seam')
    c=p.prepare();b=c['base_context'];core=b['core'];g=b['guard'];original=b['context']
    original_history=(ROOT/'runtime/dfine-lab-return-continuation-v1/training-run.json').read_bytes()
    # Immutable proof was replayed above; redirect only new mutable fixture files.
    monkeypatch.setattr(c['base'],'unchanged',lambda _:None)
    monkeypatch.setattr(p,'QA',tmp_path/'qa');p.QA.mkdir()
    monkeypatch.setattr(c['base'],'QA',p.QA);monkeypatch.setattr(core,'QA',p.QA)
    job='00000000-0000-4000-8000-7dc72e4b21f5'
    c['active_reservation']={'job_id':job,'backend':'lab_cuda','parent_sha256':c['parent_sha256'],
        'registration_sha256':p.REGISTRATION_SHA}
    holder=core.RunLedger(c['snapshot']['identity_sha256']);holder.root=tmp_path/'private';holder.root.mkdir()
    holder.path=holder.root/'training-run.json';holder.value=deepcopy(c['snapshot'])
    holder.value['positive_pressure_recoveries']=[h.recovery_link(c)]
    holder.pending_yield=holder.pending_recovery=None;holder.attach_resource_yield(h.recovery(c,job))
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
        if script==core.cuda.PREFLIGHT:return deepcopy(original['fit_report']['preflight'])
        if script==core.cuda.NO_LAUNCH_AUDIT:return {'explicit_fixture':True}
        pytest.fail('only explicit fake setup/preflight/cleanup may run')
    monkeypatch.setattr(core.cuda,'connect',lambda:Client());monkeypatch.setattr(core.cuda,'remote_json',remote)
    monkeypatch.setattr(core.cuda,'evaluate_no_launch',lambda *a,**kw:{'cleanup_verified':True})
    report=core.run_chunk(original,g,holder,seconds=3600)
    assert dispatch==[True] and report['execution_attempted'] is False and closed[-1]=='ssh',{
        k:report.get(k) for k in ('stage','error_type','error_code')}
    spec=core.reconstruct_spec(report['spec'],g);cwd=spec.cwd;pins=dict(spec.command.readonly_file_pins)
    approval=json.loads(uploaded[cwd+'/training-approval.json']);prior=json.loads(uploaded[cwd+'/prior-chunk-report.json'])
    assert approval['training_mode']=='resume_resource_yield_checkpoint' and approval['chunk_index']==6
    assert approval['resource_yield_origin_job_id']==c['original']['job_id']
    assert spec.policy.max_runtime_seconds==3600 and approval['policy_sha256']==spec.policy.fingerprint
    assert prior['durable_checkpoint']==c['durable_checkpoint'] and prior['durable_checkpoint']['updates']==800
    assert '/00000000-0000-4000-8000-ba8ef1671fb2/' in approval['resume_checkpoint']['path']
    assert uploaded[cwd+'/resource-yield-cpu-report.json']==c['cpu_raw']
    for path,pin in pins.items():
        if path.startswith(cwd+'/'):assert hashlib.sha256(uploaded[path]).hexdigest()==pin,path
    assert h.canonical(json.loads(uploaded[cwd+'/spec.json']))==h.canonical(report['spec'])
    assert report['lab_return_pressure_profile']==p.profile(c)
    assert report['pressure_owner_reservation']==c['active_reservation']
    assert report['lab_return_source_profile']==c['base'].source_profile(b)
    by_path={path:json.loads(raw) for path,raw in uploaded.items() if path.endswith('.json')}
    for row in c['receipt']['related_metadata_before']:by_path[row['path']]=row['value']
    by_path[c['proof']['cpu_receipt']['path']]=c['receipt']
    def read_json(_,pin):
        assert pins[pin['path']]==pin['sha256']
        return deepcopy(by_path[pin['path']])
    def read_staged(path,uid,*,limit,expected_sha256):
        raw=uploaded[str(path)];assert uid==1015 and len(raw)<=limit
        assert hashlib.sha256(raw).hexdigest()==expected_sha256==pins[str(path)]
        return raw
    from pathlib import PurePosixPath
    monkeypatch.setattr(g,'_plain',lambda path:PurePosixPath(path))
    monkeypatch.setattr(g,'_runtime_bytes',read_staged)
    # Runs exact frozen dc90/3aa validators from uploaded bytes, actual c2a raw,
    # full CPU proof and related metadata through a021's genuine branch.
    admitted=g.validate_resource_yield_predecessor(spec,approval,read_json=read_json)
    assert admitted==approval['resume_checkpoint'] and admitted['sha256']==c['prior']['durable_checkpoint']['sha256']
    bad=deepcopy(approval);bad['resume_checkpoint']['path']=c['prior']['durable_checkpoint']['path']
    with pytest.raises(ValueError,match='exact_same_policy_yield_resume_required'):
        g.validate_resource_yield_predecessor(spec,bad,read_json=read_json)
    assert holder.value['attempts'][:2]==c['snapshot']['attempts'] and len(holder.value['attempts'])==3
    assert len(holder.value['resource_yield_recoveries'])==1
    assert (ROOT/'runtime/dfine-lab-return-continuation-v1/training-run.json').read_bytes()==original_history
