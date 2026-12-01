"""Pure L TRAIN registration/binding/guard tests; no ML or LAB execution."""
import ast,hashlib,json,sys
from copy import deepcopy
from dataclasses import asdict,replace
from pathlib import Path,PurePosixPath
from types import ModuleType
import pytest

ROOT=Path(__file__).resolve().parents[1]
def subject():
    path=ROOT/'tools/run-lab-dinov3-L-train-v1.py';m=ModuleType('_pure_L_TRAIN_parent');m.__file__=str(path);sys.modules[m.__name__]=m
    exec(compile(path.read_bytes(),str(path),'exec'),m.__dict__);return m
@pytest.fixture(scope='module')
def cold():
    p=subject();c=p.prepare();contract=c['contract'];run='00000000-0000-4000-8000-16fcf7083963';job='00000000-0000-4000-8000-1e9aaf3e8363'
    registration=contract.create_registration(c['manifest'],c['groups'],run_id=run,asset_bundle_sha256='a'*64,overall_wall_seconds=604116,max_chunks=1000)
    ledger=contract.reserve_attempt(contract.new_ledger(registration),registration,attempt_id=job,phase='final',owner={'explicit_fake_cold_owner':True},
        requested_wall_seconds=1800,predecessor_sha256=None,max_updates=1)
    docs,approval,request=p.documents(c,job,registration,ledger,None,None)
    spec=p.spec_from(c,job,c['legacy']['gpu']['preflight'],{n:(None,v) for n,v in docs.items()})
    return p,c,docs,approval,request,spec

def test_default_never_prepares_or_runs(monkeypatch,capsys):
    p=subject();monkeypatch.setattr(p,'execute',lambda:pytest.fail('implicit model execution'))
    assert p.main([])==0 and json.loads(capsys.readouterr().out)['TRAIN_model_or_GPU_started'] is False

def test_guard_changes_only_explicit_DINO_binding_sites(cold):
    p,c,*_=cold;before=ast.parse((ROOT/'profiles/dfine-shared-quiescent-v4/mnc_harness/lab_training_guard_v5.py').read_bytes())
    after=ast.parse((ROOT/p.GUARD[0]).read_bytes());changed=[]
    assert len(before.body)==len(after.body)
    for a,b in zip(before.body,after.body):
        if ast.dump(a,include_attributes=False)!=ast.dump(b,include_attributes=False):
            changed.append(a.name if isinstance(a,(ast.FunctionDef,ast.ClassDef)) else a.targets[0].id)
    assert set(changed)=={'TRAINING_SCOPE','TRAINING_WORKER_SHA256','QUIESCENCE_FRONTEND_SHA256','ReviewedCommand','JobSpec',
        'validate_training_approval','claim_training_chunk','require_training_claim','_quiescence_modules','_quiescence_completion','terminal_pending_completion'}
    assert all(n not in sys.modules for n in ('torch','torchvision','transformers'))

def test_cold_sources_are_complete_metadata_and_same_1800_policy(cold):
    p,c,docs,approval,request,spec=cold
    assert (spec.policy.mode,spec.policy.max_runtime_seconds,spec.policy.lease_ttl_seconds)==('shared_training',1800,5)
    assert (spec.policy.cpu_cores,spec.policy.memory_max_bytes,spec.policy.host_memory_reserve_bytes)==(4,8*1024**3,32*1024**3)
    assert (spec.policy.gpu_budget_mib,spec.policy.gpu_context_reserve_mib,spec.policy.gpu_free_reserve_mib)==(12000,1024,16384)
    assert request['compute_wall_seconds']==1050 and request['max_updates']==1 and request['predecessor'] is None
    assert docs['training-approval.json']==p.canonical(approval) and docs['train-request.json']==p.canonical(request)
    assert len(docs)==25 and sum(map(len,docs.values()))<2*1024**2
    assert dict(spec.command.readonly_file_pins)[str(c['worker'].ASSET_ROOT/'train/train-manifest.json')]==c['worker'].MANIFEST_SHA
    assert not any(name.endswith('.safetensors') for name in docs)
    assert p.reconstruct(c['guard'],asdict(spec))==spec

@pytest.mark.parametrize('bad',['wrong_phase','changed_recipe','oversized_GPU','longer_deadline','longer_lease','wrong_predecessor','wrong_operation','injected_DEV','wrong_source'])
def test_worker_rejects_unregistered_phase_recipe_budget_or_predecessor_before_ML(cold,monkeypatch,bad):
    p,c,docs,original_approval,original_request,spec=cold;worker=c['worker'];approval=deepcopy(original_approval);request=deepcopy(original_request)
    if bad=='wrong_phase':approval['phase']='fold0'
    elif bad=='changed_recipe':approval['registration']['settings']['epochs']=13
    elif bad=='oversized_GPU':
        with pytest.raises(ValueError,match='lab_policy_exceeds_reviewed_scope'):replace(spec,policy=replace(spec.policy,gpu_budget_mib=12001))
        return
    elif bad=='longer_deadline':spec=replace(spec,policy=replace(spec.policy,max_runtime_seconds=1801))
    elif bad=='longer_lease':spec=replace(spec,policy=replace(spec.policy,lease_ttl_seconds=6))
    elif bad=='wrong_predecessor':request['predecessor']={'folder':'/tmp/other','pointer_sha256':'1'*64,'payload_sha256':'2'*64}
    elif bad=='wrong_operation':request['operation']='finalize'
    elif bad=='injected_DEV':approval['registration']['DEV_used_in_training']=True
    elif bad=='wrong_source':request['source_binding']['head_source_sha256']='0'*64
    def raw(path,limit,pin=None):
        name=PurePosixPath(str(path)).name
        if name=='training-approval.json':return p.canonical(approval)
        if name=='train-request.json':return p.canonical(request)
        return docs[name]
    # Only private Linux path I/O is substituted; metadata validators and all
    # exact registration, ledger, source and request checks remain unchanged.
    monkeypatch.setattr(worker,'Path',PurePosixPath);monkeypatch.setattr(worker,'ROOT',PurePosixPath('/tmp/mnc-harness-1015'))
    monkeypatch.setattr(worker,'read',raw);monkeypatch.setattr(worker,'packages',lambda actual:{
        'dinov3_L_train_contract_v2':c['contract'],'dinov3_L_train_state_v1':p.load(('mnc_harness/dinov3_L_train_state_v1.py',worker.SOURCE_PINS['train-state.py'][1]),'_pure_L_TRAIN_state')})
    with pytest.raises((ValueError,KeyError)):worker.validate_approval(spec,guard=c['guard'])

def test_checkpoint_postexit_source_uses_unchanged_guard_hash_and_monitor(cold):
    p,c,*_=cold;worker_source=(ROOT/p.WORKER[0]).read_bytes();tree=ast.parse(worker_source,feature_version=(3,10))
    proof=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='postexit_checkpoint')
    imports=[n for n in ast.walk(proof) if isinstance(n,(ast.Import,ast.ImportFrom))]
    assert not imports
    hashes=[n for n in ast.walk(proof) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='_runtime_hash']
    assert len(hashes)==2 and all(any(k.arg=='monitor' and isinstance(k.value,ast.Name) and k.value.id=='monitor' for k in n.keywords) for n in hashes)
    assert b'original_worker_must_have_exited_before_checkpoint_audit' in worker_source
    assert b'no_more_GPU_launches' in worker_source and b'MAX_COMPUTE_SECONDS=1050' in worker_source
    assert b'>=120' in worker_source and b'>=25' in worker_source

@pytest.mark.parametrize('steps,now,complete,expected',[(1,119.,False,{'publish':False,'stop':False}),
    (1,120.,False,{'publish':True,'stop':False}),(25,119.,False,{'publish':True,'stop':False}),
    (1,1050.,False,{'publish':True,'stop':True}),(1,1.,True,{'publish':True,'stop':True}),
    (500,1.,False,{'publish':True,'stop':True})])
def test_publication_occurs_only_at_completed_boundary_with_reserved_audit_time(cold,steps,now,complete,expected):
    _,c,*_=cold
    actual=c['worker'].publication_decision(steps=steps,baseline_steps=0,last_published_steps=0,phase_complete=complete,
        max_updates=500,now=now,entered=0.,last_published_at=0.)
    assert actual==expected
    assert c['guard'].TRAINING_POSTEXIT_RESERVE_SECONDS==180
    # 1050 seconds is the worker entry compute cutoff, not an extension of
    # either the original1800-second total or its180-second postexit reserve.
    assert c['worker'].MAX_COMPUTE_SECONDS < 1800-c['guard'].TRAINING_POSTEXIT_RESERVE_SECONDS
