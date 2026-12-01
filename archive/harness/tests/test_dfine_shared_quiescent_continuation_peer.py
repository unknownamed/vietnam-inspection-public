"""Independent source/temporary-ledger tests; no SSH, model or native process.

Only the unavailable future warmup proof uses an explicitly fake validator.
Every retained source/history/CPU450 predicate and actual temporary OS lock is
real. This fixture never supplies production registration or GPU authority.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import dfine_shared_quiescent_continuation as r

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def prepared(tmp_path,monkeypatch):
    source=ROOT/r.WRAPPER
    spec=importlib.util.spec_from_file_location('_peer_quiescent_wrapper',source)
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    # Never interpret the old failed655 as successful. This one synthetic raw
    # report is only a future-metadata stand-in for ledger/control-flow tests.
    warm_path='qa-output/lab-quiescent-cuda-smoke-v2/explicit-unqualified-peer-fixture.json'
    warm={'explicit_fixture_only':True,'elapsed_wall_seconds':1.234}
    warm_raw=r.canonical(warm);warm_pin={'path':warm_path,'sha256':r.digest(warm_raw)}
    monkeypatch.setattr(r,'WARMUP_PARENT_SHA',r.digest((ROOT/r.WARMUP_PARENT).read_bytes()))
    original_read=r.read;original_module=r.module
    def read(root,path,pin,limit=8*1024**2):
        if str(path)==warm_path:
            assert pin==warm_pin['sha256'] and len(warm_raw)<=limit;return warm_raw
        return original_read(root,path,pin,limit)
    def module(root,path,pin,name):
        if path==r.WARMUP_PARENT:
            assert pin==r.WARMUP_PARENT_SHA
            def validate(report,*,guard,expected_parent_sha256):
                assert report==warm and expected_parent_sha256==pin
                return {'gpu_uuid':guard.QUIESCENCE_GPU_UUID,'training_resume_authorized_by_this_probe':False}
            return SimpleNamespace(validate_success=validate)
        return original_module(root,path,pin,name)
    monkeypatch.setattr(r,'read',read);monkeypatch.setattr(r,'module',module)
    value=r.profile_value(ROOT,warmup_report=warm_pin)
    profile=tmp_path/'explicit-unqualified-profile.json';profile.write_bytes(r.canonical(value));pin=r.digest(profile.read_bytes())
    original_loader=m.module
    def load(path,pin_,name):
        if Path(path)==m.CONTINUATION:return r
        return original_loader(path,pin_,name)
    monkeypatch.setattr(m,'module',load)
    core,_,actual=m.prepare(profile,pin)
    assert actual==value
    monkeypatch.setattr(core.cuda,'connect',lambda:(_ for _ in ()).throw(AssertionError('no remote calls in peer fixtures')))
    monkeypatch.setattr(core,'QA',tmp_path/'actual-temporary-ledger')
    baseline_raw=original_read(ROOT,r.HISTORY,r.HISTORY_SHA)
    original_live=ROOT/'qa-output/dfine-lab-training-v3/runs'/r.old(ROOT).IDENTITY/'run.json'
    live_raw=original_live.read_bytes()
    ledger_dir=core.QA/'runs'/r.old(ROOT).IDENTITY;ledger_dir.mkdir(parents=True)
    (ledger_dir/'run.json').write_bytes(baseline_raw)
    yield SimpleNamespace(core=core,r=r,profile=value,profile_path=profile,profile_sha=pin,baseline_raw=baseline_raw,
        live=original_live,live_raw=live_raw,identity=r.old(ROOT).IDENTITY)
    assert original_live.read_bytes()==live_raw
    assert original_read(ROOT,r.HISTORY,r.HISTORY_SHA)==baseline_raw


def test_retained_same_main_and_lock_recipe_and_current_source_registration(prepared):
    f=prepared;core=f.core
    original=r.module(ROOT,r.CORE,r.CORE_SHA,'_peer_original_core_comparison')
    assert core.main.__code__.co_code==original.main.__code__.co_code
    assert core.RunLedger.__mro__[1].reserve.__code__.co_code==original.RunLedger.reserve.__code__.co_code
    modules=core.yield_modules();cpu_parent=modules[1]._sources()[1]
    assert cpu_parent.TRAIN_GUARD==core.GUARD_SOURCE==ROOT/r.GUARD
    registration=core.yield_registration()
    assert registration['training_guard_sha256']==r.GUARD_SHA
    assert r.digest(cpu_parent.TRAIN_GUARD.read_bytes())==registration['training_guard_sha256']
    assert registration['training_parent_sha256']==r.CORE_SHA
    assert core.guard_module().TRAINING_WORKER_SHA256=='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'


def test_first450_reservation_then_paused_append_keeps_profile_and_next_chunk_usable(prepared):
    f=prepared;core=f.core;original=r.recovery(ROOT)['original_report']
    with core.RunLedger(f.identity) as ledger:
        before=deepcopy(ledger.value)
        assert core.continue_resource_yield({},ledger,original) is True
        job=ledger.pending_yield['successor_intent']['job_id'];index,_=ledger.next_chunk()
        assert index==4
        ledger.reserve(job,index)
        # Real profile source/history recomputation after the temporary live
        # ledger changes. Its original_history must be the immutable copy.
        r.validate_profile(ROOT,f.profile_path,f.profile_sha)
        r.validate_history(ROOT,ledger.value,f.profile)
        assert ledger.value['attempts']==before['attempts']
        assert ledger.value['resource_yield_workflows']==before['resource_yield_workflows']
        assert ledger.value['resource_yield_recoveries'][:-1]==before['resource_yield_recoveries']
        assert ledger.value['shared_quiescence_proof_costs'][2]['elapsed_wall_seconds']==141.27254986763
        assert ledger.value['resource_yield_recoveries'][-1]['resume_updates']==450
        assert ledger.value['active_job_id']==job
        path=core.QA/(job+'.json')
        report={'job_id':job,'state':'created_not_connected','explicit_fixture_only':True}
        core.cuda.save_report(path,report)
        report.update(chunk_index=4,state='training_chunk_paused_and_cleanup_verified',started_at=1.,ended_at=2.,
            elapsed_wall_seconds=1.,cleanup_verified=True,durable_checkpoint={'updates':451},
            stop_reason='explicit_peer_fixture_normal_deadline')
        core.cuda.save_report(path,report);ledger.finish(report,path)
        r.validate_profile(ROOT,f.profile_path,f.profile_sha)
        r.validate_history(ROOT,ledger.value,f.profile)
        index,prior=ledger.next_chunk()
        assert index==5 and prior==report and ledger.value['active_job_id'] is None
    # Restart uses the same original identity and temporary RunLedger file.
    with core.RunLedger(f.identity) as ledger:
        assert ledger.next_chunk()[0]==5
        assert len(ledger.value['attempts'])==5 and ledger.value['training_run_id']=='00000000-0000-4000-8000-9b15371571e9'


def test_new_unknown_stop_has_no_recovery_or_cpu_dispatch_and_keeps_ledger(prepared):
    f=prepared;core=f.core
    with core.RunLedger(f.identity) as ledger:
        before=ledger.path.read_bytes();value=deepcopy(ledger.value)
        assert core.continue_resource_yield({},ledger,{'job_id':str(uuid4()),'explicit_fixture_only':True}) is False
        assert ledger.value==value and ledger.path.read_bytes()==before


def test_old_report_cannot_be_relabelled_as_new_quiescence_profile(prepared):
    f=prepared;old=r.recovery(ROOT)['original_report'];before=r.canonical(old)
    with pytest.raises(ValueError,match='new_report_profile_changed'):
        f.core.classify_chunk(old,SimpleNamespace(),{})
    assert r.canonical(old)==before
