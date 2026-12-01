"""Pure finite-accounting tests for explicit zero-step finalization."""
from copy import deepcopy
from pathlib import Path
from uuid import UUID
import ast
import pytest
from mnc_harness import dinov3_L_train_contract_v1 as original
from mnc_harness import dinov3_L_train_contract_v2 as c

ROOT=Path(__file__).resolve().parents[1]
@pytest.fixture(scope='module')
def registration():
    manifest,groups=c.load_training_inputs(ROOT)
    return c.create_registration(manifest,groups,run_id='00000000-0000-4000-8000-16fcf7083963',
        asset_bundle_sha256='a'*64,overall_wall_seconds=7200,max_chunks=100)

def job(n):return str(UUID(int=n))
def progress(plan,steps):
    epoch,index=divmod(steps,plan['per_epoch_updates']);index*=8
    return c.validate_progress({'candidate_id':c.CANDIDATE_ID,'gradients_pending':False,'optimizer_steps':steps,
        'next_cursor':{'epoch':epoch,'index':index}},plan)
def reserve(ledger,r,n,*,operation='fit'):
    tip=ledger['tips']['final']
    return c.reserve_attempt(ledger,r,attempt_id=job(n),phase='final',owner={'explicit_fake_metadata_owner':n},
        requested_wall_seconds=1800,predecessor_sha256=None if tip is None else tip['checkpoint_sha256'],
        max_updates=0 if operation=='finalize' else 500,operation=operation)
@pytest.fixture(scope='module')
def completed(registration):
    r=registration;l=c.new_ledger(r);plan=r['phases']['final'];steps=0;n=0
    while steps<plan['total_optimizer_steps']:
        n+=1;l=reserve(l,r,n);steps=min(steps+500,plan['total_optimizer_steps'])
        l=c.finish_attempt(l,r,attempt_id=job(n),elapsed_wall_seconds=1.,outcome='complete' if steps==plan['total_optimizer_steps'] else 'paused',
            cleanup_verified=True,report_sha256=c.digest({'fake_report':n}),progress=progress(plan,steps),checkpoint_sha256=c.digest({'fake_payload':n}))
    return l

def test_only_finite_attempt_binding_functions_change_from_original():
    old=ast.parse(Path(original.__file__).read_bytes());new=ast.parse(Path(c.__file__).read_bytes())
    changed=[]
    for before,after in zip(old.body,new.body):
        if ast.dump(before,include_attributes=False)!=ast.dump(after,include_attributes=False):
            if isinstance(before,ast.Expr):continue
            assert isinstance(before,ast.FunctionDef) and before.name==after.name
            changed.append(before.name)
    assert changed==['validate_ledger','reserve_attempt']

def test_finalization_reserves_zero_updates_and_keeps_exact_complete_payload(registration,completed):
    l=reserve(deepcopy(completed),registration,90,operation='finalize');prior=l['tips']['final'];row=l['attempts'][-1]
    assert row['operation']=='finalize' and row['max_updates']==0 and row['predecessor_progress']['complete'] is True
    result=c.finish_attempt(l,registration,attempt_id=job(90),elapsed_wall_seconds=12.,outcome='complete',cleanup_verified=True,
        report_sha256='d'*64,progress=prior['progress'],checkpoint_sha256=prior['checkpoint_sha256'])
    assert result['elapsed_wall_seconds']==completed['elapsed_wall_seconds']+12.
    assert result['tips']['final']['progress']==completed['tips']['final']['progress']
    assert result['tips']['final']['checkpoint_sha256']==completed['tips']['final']['checkpoint_sha256']
    assert len(result['attempts'])==len(completed['attempts'])+1 and result['active'] is None

@pytest.mark.parametrize('bad',['zero_fit','nonzero_finalize','incomplete_finalize','fit_complete','rewind_finalize','replace_payload','unknown_cleanup'])
def test_finalization_cannot_retrain_rewind_adopt_or_forget_owner(registration,completed,bad):
    r=registration;l=deepcopy(completed)
    if bad=='zero_fit':
        with pytest.raises(ValueError):c.reserve_attempt(c.new_ledger(r),r,attempt_id=job(91),phase='final',owner={'fake':1},
            requested_wall_seconds=1800,predecessor_sha256=None,max_updates=0)
        return
    if bad=='nonzero_finalize':
        with pytest.raises(ValueError):c.reserve_attempt(l,r,attempt_id=job(91),phase='final',owner={'fake':1},
            requested_wall_seconds=1800,predecessor_sha256=l['tips']['final']['checkpoint_sha256'],max_updates=1,operation='finalize')
        return
    if bad=='incomplete_finalize':
        with pytest.raises(ValueError):reserve(c.new_ledger(r),r,91,operation='finalize')
        return
    if bad=='fit_complete':
        with pytest.raises(ValueError):reserve(l,r,91)
        return
    l=reserve(l,r,91,operation='finalize');prior=l['tips']['final'];p=deepcopy(prior['progress']);payload=prior['checkpoint_sha256']
    if bad=='rewind_finalize':p=progress(r['phases']['final'],6395)
    elif bad=='replace_payload':payload='f'*64
    if bad=='unknown_cleanup':
        l=c.finish_attempt(l,r,attempt_id=job(91),elapsed_wall_seconds=2.,outcome='failed',cleanup_verified=False,report_sha256='e'*64)
        assert l['active']['attempt_id']==job(91) and l['tips']==completed['tips']
        with pytest.raises(ValueError):reserve(l,r,92,operation='finalize')
    else:
        with pytest.raises(ValueError):c.finish_attempt(l,r,attempt_id=job(91),elapsed_wall_seconds=2.,outcome='complete',
            cleanup_verified=True,report_sha256='e'*64,progress=p,checkpoint_sha256=payload)
