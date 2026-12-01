"""Pure lifecycle forwarding/diagnostics. No Torch, native API, model or GPU."""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE=Path(__file__).resolve().parents[1]/'mnc_harness/adapters/dfine_windows_worker_v2.py'
spec=importlib.util.spec_from_file_location('dfine_windows_fit_v2_peer',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


@pytest.fixture
def fixture(monkeypatch):
    events=[];saved=[];torch=SimpleNamespace(cuda=SimpleNamespace(empty_cache=lambda:events.append('empty_cache')))
    owner=object();runtime=object()
    def memory(t,**kwargs):
        assert t is torch and kwargs['owner'] is owner and kwargs['runtime'] is runtime
        events.append('memory_snapshot');return {'private_commit_bytes':len(events)}
    monkeypatch.setattr(m,'memory_snapshot',memory)
    monkeypatch.setattr(m,'write',lambda path,value:saved.append((path,deepcopy(value))))
    return SimpleNamespace(events=events,saved=saved,torch=torch,owner=owner,runtime=runtime)


def test_actual_wrapper_preserves_objects_full_restore_and_result(fixture):
    args=(object(),object(),object(),object());binding=object();settings=object()
    kwargs={'binding':binding,'settings':settings,'purpose':'fit_probe_discarded'};result=object()
    def original(torch,*passed,**kw):
        assert torch is fixture.torch
        assert all(a is b for a,b in zip(args,passed)) and len(passed)==len(args)
        assert kw['binding'] is binding and kw['settings'] is settings and kw['purpose']=='fit_probe_discarded'
        fixture.events.append('ORIGINAL_FULL_RESTORE');return result
    returned=m.checkpoint_lifecycle_restore(original,fixture.torch,args,kwargs,runtime=fixture.runtime,owner=fixture.owner)
    assert returned is result
    assert fixture.events==['memory_snapshot','empty_cache','memory_snapshot','ORIGINAL_FULL_RESTORE','memory_snapshot']
    record=fixture.saved[0][1]
    assert [v['stage'] for v in record['snapshots']]==['before_cache_release','after_cache_release','after_original_restore']
    assert record['original_restore_completed'] is True and record['empty_cache_called'] is True
    assert record['cache_cause_proven'] is False and record['limits_changed'] is False
    assert record['checkpoint_load_policy_changed'] is False and record['model_optimizer_rng_math_changed'] is False


@pytest.mark.parametrize('error',[RuntimeError('private path/tensor SECRET'),KeyboardInterrupt(),SystemExit(7)])
def test_original_exception_identity_preserved_and_sanitized(fixture,error):
    def original(*args,**kwargs):raise error
    with pytest.raises(type(error)) as actual:
        m.checkpoint_lifecycle_restore(original,fixture.torch,(),{'purpose':'fit_probe_discarded'},runtime=fixture.runtime,owner=fixture.owner)
    assert actual.value is error
    record=fixture.saved[0][1]
    assert record['original_restore_called'] is True and record['original_restore_completed'] is False
    assert record['snapshots'][-1]['stage']=='after_original_restore_failure'
    assert record['restore_error']['raw_message_saved'] is False and 'SECRET' not in json.dumps(record)


def test_write_failure_cannot_replace_original_restore_failure(fixture,monkeypatch):
    error=RuntimeError('original failure')
    def original(*args,**kwargs):raise error
    def fail_write(*args,**kwargs):raise OSError('sidefile unavailable')
    monkeypatch.setattr(m,'write',fail_write)
    with pytest.raises(RuntimeError) as actual:
        m.checkpoint_lifecycle_restore(original,fixture.torch,(),{'purpose':'fit_probe_discarded'},runtime=fixture.runtime,owner=fixture.owner)
    assert actual.value is error and error.lifecycle_write_error_type=='OSError'


def test_failed_failure_memory_query_cannot_replace_original(fixture,monkeypatch):
    count=0;error=RuntimeError('original failure')
    def memory(*args,**kwargs):
        nonlocal count
        count+=1
        if count==3:raise ValueError('memory readback unavailable')
        return {}
    monkeypatch.setattr(m,'memory_snapshot',memory)
    def original(*args,**kwargs):raise error
    with pytest.raises(RuntimeError) as actual:
        m.checkpoint_lifecycle_restore(original,fixture.torch,(),{'purpose':'fit_probe_discarded'},runtime=fixture.runtime,owner=fixture.owner)
    assert actual.value is error and fixture.saved[0][1]['failure_memory_error_type']=='ValueError'


def test_success_is_not_returned_if_required_memory_evidence_fails(fixture,monkeypatch):
    count=0
    def memory(*args,**kwargs):
        nonlocal count
        count+=1
        if count==3:raise ValueError('after restore evidence unavailable')
        return {}
    monkeypatch.setattr(m,'memory_snapshot',memory)
    with pytest.raises(ValueError):
        m.checkpoint_lifecycle_restore(lambda *a,**kw:object(),fixture.torch,(),{'purpose':'fit_probe_discarded'},runtime=fixture.runtime,owner=fixture.owner)
    assert fixture.saved[0][1]['original_restore_completed'] is True


@pytest.mark.parametrize('kwargs',[{}, {'purpose':'training'}])
def test_training_resume_not_registered(fixture,kwargs):
    with pytest.raises(ValueError,match='only_discarded_probe'):
        m.checkpoint_lifecycle_restore(lambda *a,**kw:pytest.fail('original called'),fixture.torch,(),kwargs,runtime=fixture.runtime,owner=fixture.owner)
    assert fixture.events==[] and fixture.saved==[]


def test_install_wraps_exact_original_only(fixture):
    called=[]
    def original(torch,*args,**kwargs):called.append((torch,args,kwargs));return 'same'
    worker=SimpleNamespace(_restore_checkpoint=original)
    m.install_checkpoint_lifecycle(worker,runtime=fixture.runtime,owner=fixture.owner)
    token=object();assert worker._restore_checkpoint(fixture.torch,token,purpose='fit_probe_discarded')=='same'
    assert called==[(fixture.torch,(token,),{'purpose':'fit_probe_discarded'})]


def test_pinned_a5_not_rewritten_and_safe_error_parser_exact():
    root=SOURCE.parents[2];a5=(root/'mnc_harness/adapters/dfine_worker_v5.py').read_bytes()
    assert hashlib.sha256(a5).hexdigest()==m.A5_SHA
    diagnostic=(root/'tools/diagnose-dfine-windows-checkpoint.py').read_bytes()
    assert hashlib.sha256(diagnostic).hexdigest()==m.DIAGNOSTIC_SOURCE_SHA
    def function(raw,name):return next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name==name)
    assert ast.dump(function(SOURCE.read_bytes(),'exception_record'),include_attributes=False)==ast.dump(function(diagnostic,'exception_record'),include_attributes=False)
