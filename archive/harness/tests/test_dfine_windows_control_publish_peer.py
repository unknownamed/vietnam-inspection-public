"""Small files and injected clocks/replace only; no native handles/threads."""
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import dfine_windows_control_publish as control


@pytest.fixture
def case(tmp_path):
    job=str(uuid4());cwd=tmp_path/job;cwd.mkdir()
    value={'header':{'job_id':job,'cwd':str(cwd)},'sequence':1,'text':'고정 바이트'}
    clock=SimpleNamespace(now=0.,sleeps=[])
    def sleep(seconds):clock.sleeps.append(seconds);clock.now+=seconds
    return SimpleNamespace(cwd=cwd,job=job,path=cwd/'parent-control-heartbeat.json',value=value,
        clock=clock,now=lambda:clock.now,sleep=sleep)


def denied(code=5):
    error=PermissionError('not saved by publication evidence');error.winerror=code;return error


def publish(case,replace,**kwargs):
    return control.publish_control(case.path,case.value,cwd=case.cwd,job_id=case.job,
        clock=case.now,sleep=case.sleep,replace=replace,**kwargs)


def test_retry_reuses_one_prepared_unicode_byte_sequence_and_sample(case):
    seen=[];fresh=[]
    def replace(source,target):
        seen.append((source,target,source.read_bytes()))
        if len(seen)<3:raise denied()
    result=publish(case,replace,check_fresh=lambda:fresh.append(case.clock.now))
    assert len(seen)==3 and len({row[0] for row in seen})==1
    assert all(row[1]==case.path and row[2]==control.canonical(case.value) for row in seen)
    assert result['attempts']==3 and result['retries']==2 and result['retry_winerrors']==[5,5]
    assert result['elapsed_seconds']==.02 and result['atomic_publish_succeeded'] is True
    assert result['same_prepared_temporary'] is True and result['sample_values_regenerated'] is False
    assert len(fresh)>=6


def test_permanent_win5_stops_within_total_half_second_and_retains_temp(case):
    seen=[]
    def replace(source,target):seen.append(source);raise denied()
    with pytest.raises(control.ControlPublishError,match='budget_exhausted') as raised:publish(case,replace)
    evidence=raised.value.publication
    assert case.clock.now==pytest.approx(.5) and sum(case.clock.sleeps)==pytest.approx(.5)
    assert evidence['atomic_publish_succeeded'] is False and evidence['retries']>0
    assert len(set(seen))==1 and seen[0].read_bytes()==control.canonical(case.value)
    assert not case.path.exists()


@pytest.mark.parametrize('code',[32,33,None,True])
def test_non_win5_permission_error_is_not_retried(case,code):
    error=denied(code);calls=[]
    def replace(*args):calls.append(args);raise error
    with pytest.raises(PermissionError) as raised:publish(case,replace)
    assert raised.value is error and len(calls)==1 and case.clock.sleeps==[]


def test_other_oserror_with_win5_is_not_retried(case):
    error=OSError('not permission subclass');error.winerror=5;calls=[]
    def replace(*args):calls.append(args);raise error
    with pytest.raises(OSError) as raised:publish(case,replace)
    assert raised.value is error and len(calls)==1 and case.clock.sleeps==[]


def test_freshness_callback_time_counts_before_temporary_or_replace(case):
    calls=[]
    def fresh():case.clock.now+=.51
    with pytest.raises(control.ControlPublishError,match='budget_exhausted'):
        publish(case,lambda *args:calls.append(args),check_fresh=fresh)
    assert calls==[] and list(case.cwd.iterdir())==[]


def test_replace_time_over_budget_cannot_gain_success_receipt(case):
    def replace(*args):case.clock.now=.501
    with pytest.raises(control.ControlPublishError,match='completed_after_budget') as raised:publish(case,replace)
    assert raised.value.publication['atomic_publish_succeeded'] is True
    assert raised.value.publication['elapsed_seconds']>.5


def test_freshness_failure_after_error_prevents_later_replace(case):
    calls=[];error=ValueError('fixture_resource_guard_stale');checks=[]
    def fresh():
        checks.append(case.clock.now)
        if len(checks)==3:raise error
    def replace(*args):calls.append(args);raise denied()
    with pytest.raises(ValueError) as raised:publish(case,replace,check_fresh=fresh)
    assert raised.value is error and len(calls)==1 and case.clock.sleeps==[]


def test_interrupt_is_never_converted_to_retry(case):
    error=KeyboardInterrupt();calls=[]
    def replace(*args):calls.append(args);raise error
    with pytest.raises(KeyboardInterrupt) as raised:publish(case,replace)
    assert raised.value is error and len(calls)==1 and case.clock.sleeps==[]
