"""Explicit fake CUDA/native telemetry only; no native query or model import."""
from copy import deepcopy
from types import SimpleNamespace, ModuleType
import signal
import pytest

from mnc_harness import dfine_windows_local_pilot as p
from mnc_harness.local_gpu_job import OwnedJobMember


def snap(free=10000, pids=None, now=1.):
    return {'gpu_uuid':p.GPU,'total_mib':12282,'free_mib':free,'process_ids':pids or [10],
        'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
        'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':now}


def support():
    def checked(value):
        if value.get('device_memory_complete') is not True:raise ValueError('local_smoke_gpu_inventory_or_device_memory_unknown')
        return value
    return SimpleNamespace(checked_snapshot=checked)


def test_admission_arithmetic_explicit_scope_and_live_floor_unchanged():
    assert p.POLICY['admission_free_mib']==4392+1024+4096==9512
    assert p.REFERENCE['train_peak_reserved_bytes']==4392*1024**2
    assert 'not_startup' in p.REFERENCE['peak_scope']
    assert p.POLICY['live_free_floor_mib']==4096
    assert p.POLICY['final_reserve_reduction_qualified'] is False


def test_fresh_healthy_pid_arrival_admitted_and_never_memory_attribution():
    s=support();first=snap();second=snap(pids=[10,11],now=1.1)
    b=p.admit_baseline(s,first,second);t=p.Telemetry()
    own=(OwnedJobMember(20,100,'S-1-5-21-fixture'),)
    assert b['pid_inventory_changed_during_admission'] is True
    assert p.monitor_resources(s,snap(6000,[10,11,20,30],2.),b,own,telemetry=t) is True
    e=t.evidence()
    assert e['maximum_sampled_whole_device_used_mib']==6282
    assert e['new_unowned_pid_inventory']['first_pids']==[30]
    assert e['other_application_memory_attributed_to_ours'] is False
    assert e['display_stability_verified'] is e['unsampled_peak_known'] is False


@pytest.mark.parametrize('free',[9511,0])
def test_admission_shortage_not_automatically_relaxed(free):
    with pytest.raises(ValueError,match='admission_headroom_low'):p.admit_baseline(support(),snap(free),snap(free))


@pytest.mark.parametrize('change',['live_floor','unknown','wrong_gpu','native','clock_gap','total'])
def test_new_policy_keeps_mandatory_resource_holds(change):
    s=support();b=p.admit_baseline(s,snap(),snap());t=p.Telemetry();own=(OwnedJobMember(20,1,'S-1-fixture'),)
    p.monitor_resources(s,snap(now=1.),b,own,telemetry=t)
    current=snap(now=2.)
    if change=='live_floor':current['free_mib']=4095
    elif change=='unknown':current['device_memory_complete']=False
    elif change=='wrong_gpu':current['gpu_uuid']='GPU-other'
    elif change=='native':own=(SimpleNamespace(pid=20),)
    elif change=='clock_gap':current['observed_monotonic']=6.001
    else:current['total_mib']=12281
    with pytest.raises(ValueError):p.monitor_resources(s,current,b,own,telemetry=t)


def test_exact_live_floor_is_allowed_but_gap_retained():
    s=support();b=p.admit_baseline(s,snap(),snap());t=p.Telemetry()
    assert p.monitor_resources(s,snap(4096,now=1.),b,(),telemetry=t)
    assert p.monitor_resources(s,snap(5000,now=3.),b,(),telemetry=t)
    e=t.evidence();assert e['minimum_sampled_free_mib']==4096 and e['maximum_observed_gap_seconds']==2


def test_observer_preserves_order_original_failure_and_does_not_requery():
    calls=[];error=ValueError('local_smoke_gpu_telemetry_unavailable');s=support()
    def snapshot():calls.append('snapshot');raise error
    s.snapshot=snapshot
    def observe():calls.append('observe');return ()
    def record(value):calls.append(value);raise MemoryError('private secret must never replace original')
    with pytest.raises(ValueError) as got:p.observe_resources(s,baseline={},observe=observe,record=record,telemetry=p.Telemetry())
    assert got.value is error and calls[0]=='snapshot' and len(calls)==2
    assert calls[1]['phase']=='snapshot_call' and calls[1]['failed_snapshot'] is None
    assert calls[1]['resource_policy_changed'] is True and calls[1]['snapshot_requeried'] is False


def test_observer_retains_actual_failing_snapshot_and_sanitizes_unknown_message():
    s=support();s.snapshot=lambda:snap(4095);b=p.admit_baseline(s,snap(),snap());rows=[]
    with pytest.raises(ValueError):p.observe_resources(s,baseline=b,observe=lambda:(),record=rows.append,telemetry=p.Telemetry())
    assert rows[0]['phase']=='resource_policy_check' and rows[0]['failed_snapshot']['free_mib']==4095
    assert p._safe_error(ValueError('SECRET path/token'))['error_code'] is None


def test_peak_capture_does_not_add_reset_or_change_original_arguments_return():
    calls=[];marker=object();cuda=SimpleNamespace(max_memory_allocated=lambda:7,max_memory_reserved=lambda:9)
    def original(*args,**kwargs):calls.append((args,kwargs));return marker
    cuda.reset_peak_memory_stats=original;torch=SimpleNamespace(cuda=cuda)
    state={'original_peak_reset_calls':0,'original_peak_reset_completed':False}
    p.install_peak_reset(torch,state);arg=object()
    assert cuda.reset_peak_memory_stats(arg,device=arg) is marker
    assert calls==[((arg,),{'device':arg})] and cuda.reset_peak_memory_stats is original
    assert state['original_peak_reset_calls']==1 and state['original_peak_reset_completed'] is True
    assert state['startup_peak_before_original_reset']['reserved_bytes']==9


def test_reset_original_exception_identity_and_function_restored():
    error=RuntimeError('not saved');cuda=SimpleNamespace(max_memory_allocated=lambda:0,max_memory_reserved=lambda:0)
    def original():raise error
    cuda.reset_peak_memory_stats=original;torch=SimpleNamespace(cuda=cuda);state={'original_peak_reset_calls':0}
    p.install_peak_reset(torch,state)
    with pytest.raises(RuntimeError) as got:cuda.reset_peak_memory_stats()
    assert got.value is error and cuda.reset_peak_memory_stats is original


def pilot_worker():
    w=ModuleType('_explicit_pilot_worker');calls=[];marker=object()
    def save(*args,**kwargs):calls.append((args,kwargs));return marker
    w._save_checkpoint=save
    receipt={'updates':700,'cursor':{'epoch':11,'index':112},'committed_exposures':11092,'binding':{'fixed':'binding'},'gradients_pending':False}
    selected={'receipt':receipt,'path':'owned/checkpoints/exact.pth','sha256':'a'*64,'bytes':99,'receipt_sha256':'b'*64,'pointer_sha256':'c'*64}
    publication=SimpleNamespace(resolve=lambda path,**kwargs:deepcopy(selected))
    stopped=[]
    def request_stop(*args):stopped.append(args)
    request_stop.__module__=w.__name__
    io={'stop_requested':None}
    state=p.install_worker_pilot(w,io_state=io,publication=publication,output='owned',get_handler=lambda number:request_stop)
    return SimpleNamespace(w=w,calls=calls,marker=marker,io=io,state=state,stopped=stopped,selected=selected,
        kwargs={'updates':700,'cursor':receipt['cursor'],'exposures':receipt['committed_exposures'],'binding':receipt['binding']})


def test_original_publisher_first_then_existing_handler_at_exact700():
    f=pilot_worker();arg=object();assert f.w._save_checkpoint(arg,**f.kwargs) is f.marker
    assert f.calls==[((arg,),f.kwargs)] and f.stopped==[(signal.SIGINT,None)]
    assert f.state['target_save_completed'] and f.state['owned_stop_handler_called']
    assert f.io['stop_requested']==p.STOP_REASON


def test_initial650_never_stops_and_cancellation_is_not_relabelled():
    f=pilot_worker();kw={**f.kwargs,'updates':650};f.w._save_checkpoint(**kw)
    assert f.stopped==[] and not f.state['target_save_completed']
    f.io['stop_requested']='owned_parent_cancel';f.w._save_checkpoint(**f.kwargs)
    assert f.stopped==[] and f.io['stop_requested']=='owned_parent_cancel'


def test_publisher_failure_or_wrong_receipt_never_requests_successful_stop():
    f=pilot_worker();f.selected['receipt']['updates']=699
    with pytest.raises(ValueError,match='counts_changed'):f.w._save_checkpoint(**f.kwargs)
    assert not f.stopped and not f.state['target_save_completed']


def test_optional_display_health_unknown_is_not_display_stability_or_permission_to_reduce_floor():
    unknown={'state':'unknown','driver_events':None,'dwm_composition_enabled':True}
    assert p.check_display_health(unknown,unknown)=={'state':'unknown','display_stability_verified':False}
    known={'state':'observed','complete_filtered_tail':True,'driver_events':[],'dwm_composition_enabled':True}
    value=p.check_display_health(known,known)
    assert value['ui_responsiveness_measured'] is value['display_stability_verified'] is False


def test_new_driver_record_stops_ours_without_claiming_cause_or_manipulating_display():
    baseline={'state':'observed','complete_filtered_tail':True,'driver_events':[]}
    current={**baseline,'driver_events':[{'provider':'Display','event_id':4101,'record_id':42}]}
    with pytest.raises(ValueError,match='new_driver_event_stop_ours'):p.check_display_health(baseline,current)


def test_static_error_allowlist_does_not_save_prefix_shaped_arbitrary_text():
    assert p._safe_error(ValueError('dfine_windows_train_pilot_secret_token_123'))['error_code'] is None
