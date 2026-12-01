"""Small files + fake monotonic/replace; no native/thread/process calls."""
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from mnc_harness import dfine_windows_control_publish as control


@pytest.fixture
def fixture(tmp_path):
    cwd=tmp_path/str(uuid4());cwd.mkdir();path=cwd/'parent-control-heartbeat.json'
    value={'header':{'job_id':cwd.name,'cwd':str(cwd)},'sequence':1,'sampled_monotonic':123.}
    clock=SimpleNamespace(now=0.)
    return cwd,path,value,clock


def denied(winerror=5):
    error=PermissionError(13,'explicit fixture message must never be recorded');error.winerror=winerror;return error


def test_same_prepared_file_and_bytes_survive_one_proven_error(fixture):
    cwd,path,value,clock=fixture;seen=[]
    def replace(source,target):
        seen.append((source,source.read_bytes()))
        if len(seen)==1:raise denied()
        return source.replace(target)
    def sleep(delay):clock.now+=delay
    result=control.publish_control(path,value,cwd=cwd,job_id=cwd.name,clock=lambda:clock.now,sleep=sleep,replace=replace)
    assert len(seen)==2 and seen[0]==seen[1] and path.read_bytes()==control.canonical(value)
    assert result['retries']==1 and result['retry_winerrors']==[5] and result['elapsed_seconds']==.01
    assert value['sampled_monotonic']==123. and result['sample_values_regenerated'] is False


def test_real_budget_boundary_keeps_old_target_and_one_temporary(fixture):
    cwd,path,value,clock=fixture;path.write_bytes(b'previous-control-version');seen=[]
    def replace(source,target):seen.append(source);raise denied()
    def sleep(delay):clock.now+=delay
    with pytest.raises(control.ControlPublishError,match='budget_exhausted') as caught:
        control.publish_control(path,value,cwd=cwd,job_id=cwd.name,clock=lambda:clock.now,sleep=sleep,replace=replace)
    assert len(set(seen))==1 and path.read_bytes()==b'previous-control-version' and seen[0].exists()
    assert caught.value.publication['atomic_publish_succeeded'] is False and clock.now==.5


@pytest.mark.parametrize('code',[None,32,33,True])
def test_unproved_error_codes_never_retry(fixture,code):
    cwd,path,value,clock=fixture;calls=[];error=denied(code)
    def replace(*args):calls.append(args);raise error
    with pytest.raises(PermissionError) as caught:
        control.publish_control(path,value,cwd=cwd,job_id=cwd.name,clock=lambda:clock.now,replace=replace)
    assert caught.value is error and len(calls)==1


def test_freshness_callback_time_is_in_budget_before_creating_temp(fixture):
    cwd,path,value,clock=fixture
    def fresh():clock.now=.501
    with pytest.raises(control.ControlPublishError,match='budget_exhausted'):
        control.publish_control(path,value,cwd=cwd,job_id=cwd.name,clock=lambda:clock.now,check_fresh=fresh,
            replace=lambda *a:pytest.fail('must not publish after callback consumed budget'))
    assert not list(cwd.iterdir())


def test_payload_path_is_outside_control_authority(fixture):
    cwd,_,value,clock=fixture
    with pytest.raises(ValueError,match='private_path_required'):
        control.publish_control(cwd/'checkpoint.pth',value,cwd=cwd,job_id=cwd.name)
    assert not list(cwd.iterdir())
