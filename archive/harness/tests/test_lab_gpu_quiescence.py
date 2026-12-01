"""Cooperative protocol fixtures only: no Torch/native/threads/processes."""
from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import lab_gpu_quiescence as q


@pytest.fixture
def protocol():
    job=str(uuid4());gpu='GPU-00000000-0000-4000-8000-138380e5d688'
    expected={'job_id':job,'cwd':'/tmp/mnc-harness-1015/'+job,'boot_id':'explicit-fixture-boot',
        'gpu_uuid':gpu,'worker':{'pid':102,'uid':1015,'start_ticks':202,'pgid':102},
        'guardian_key':[101,1015,201],'policy_sha256':'a'*64,'profile_sha256':'b'*64}
    f=SimpleNamespace(binding=expected,clock=0.,messages={},synchronizations=0,releases=[],gpu=gpu,
        owned={(102,1015,202)},auto_guard=True)
    def write(name,value):
        assert name not in f.messages,'immutable protocol message cannot be overwritten'
        f.messages[name]=deepcopy(value)
        if name.startswith('quiescence-release-'):f.releases.append(deepcopy(value))
    def snapshot(util=0,**changes):
        values={'gpu_telemetry_complete':True,'boot_id':expected['boot_id'],'observed_monotonic':f.clock,
            'gpus':[SimpleNamespace(uuid=gpu,utilization_percent=util)],
            'gpu_processes':[SimpleNamespace(pid=102,uid=1015,start_ticks=202,gpu_uuid=gpu,utilization_percent=None),
                SimpleNamespace(pid=999,uid=1001,start_ticks=9999,gpu_uuid=gpu,utilization_percent=None)]}
        values.update(changes);return SimpleNamespace(**values)
    f.write=write;f.snapshot=snapshot
    f.guard=q.GuardianPacer(expected,write_once=write,read_optional=f.messages.get,
        initial_selected_utilization=0,clock=lambda:f.clock)
    def synchronize():f.synchronizations+=1
    def sleep(seconds):
        f.clock=round(f.clock+seconds,8)
        if f.auto_guard:f.guard.observe(snapshot(),owned_gpu_keys=f.owned)
    f.worker=q.WorkerPacer(expected,write_once=write,read_optional=f.messages.get,synchronize=synchronize,
        clock=lambda:f.clock,sleep=sleep)
    return f


def ack(f,sequence=1,stage='initializing'):
    return {'schema_version':1,'purpose':q.PURPOSE,'binding':deepcopy(f.binding),'sequence':sequence,'stage':stage,
        'synchronize_started_monotonic':f.clock,'drained_monotonic':f.clock,
        'synchronize_completed':True,'no_launch_until_release':True}


def observe_at(f,now,util=0,**changes):
    f.clock=now;return f.guard.observe(f.snapshot(util,**changes),owned_gpu_keys=f.owned)


def test_busy_global_while_worker_active_is_not_external_attribution(protocol):
    f=protocol
    assert observe_at(f,0,100) is None
    assert f.guard.evidence()['completed_quiet_windows']==0


def test_drain_settle_ignores_our_trailing_util_then_requires_continuous_quiet(protocol):
    f=protocol;f.write(q.ack_name(1),ack(f))
    for now in (0.,.4,.8):assert observe_at(f,now,100) is None
    assert f.guard.samples==0 and f.guard.maximum_quiet_utilization==0
    for now in (1.1,1.5,1.9,2.3,2.7,3.1):assert observe_at(f,now) is None
    released=observe_at(f,3.5)
    assert released['quiet_first_monotonic']==1.1 and released['quiet_last_monotonic']==3.5
    assert released['quiet_sample_count']==7 and released['quiet_max_gap_seconds']<=.5
    assert released['quiet_last_monotonic']-released['quiet_first_monotonic']>=2.1
    assert f.guard.evidence()['completed_quiet_windows']==1


@pytest.mark.parametrize('baseline,util',[(0,6),(5,11)])
def test_settled_external_load_above_baseline_plus5_or_absolute10_rejects(protocol,baseline,util):
    f=protocol;f.guard.initial_util=baseline;f.write(q.ack_name(1),ack(f));observe_at(f,0,100)
    with pytest.raises(ValueError,match='quiet_external_activity_observed'):observe_at(f,1.1,util)
    assert f.releases==[]


@pytest.mark.parametrize('change',['stale','boot','telemetry','gpu_missing','extra_owned','wrong_gpu'])
def test_settle_never_skips_identity_or_snapshot_protection(protocol,change):
    f=protocol;f.write(q.ack_name(1),ack(f));extra={}
    if change=='stale':extra['observed_monotonic']=-.51
    elif change=='boot':extra['boot_id']='different-boot'
    elif change=='telemetry':extra['gpu_telemetry_complete']=False
    elif change=='gpu_missing':extra['gpus']=[]
    else:
        processes=list(f.snapshot().gpu_processes)
        if change=='extra_owned':
            f.owned.add((103,1015,203));processes.append(SimpleNamespace(pid=103,uid=1015,start_ticks=203,gpu_uuid=f.gpu))
        else:processes[0].gpu_uuid='GPU-00000000-0000-4000-8000-bde119761f38'
        extra['gpu_processes']=processes
    with pytest.raises(ValueError):observe_at(f,0,100,**extra)
    assert f.releases==[]


@pytest.mark.parametrize('change',['stale_ack','binding','sequence','undrained'])
def test_guard_refuses_stale_replayed_or_wrong_binding_ack(protocol,change):
    f=protocol;value=ack(f)
    if change=='stale_ack':value['drained_monotonic']=-.51;value['synchronize_started_monotonic']=-.6
    elif change=='binding':value['binding']['policy_sha256']='c'*64
    elif change=='sequence':value['sequence']=2
    elif change=='undrained':value['synchronize_completed']=False
    f.write(q.ack_name(1),value)
    with pytest.raises(ValueError):observe_at(f,0)
    assert f.releases==[]


@pytest.mark.parametrize('now',[1.1,1.7])
def test_repeated_snapshot_or_half_second_gap_cannot_complete_quiet(protocol,now):
    f=protocol;f.write(q.ack_name(1),ack(f));observe_at(f,0);observe_at(f,1.1)
    with pytest.raises(ValueError,match='quiet_sample_gap_or_replay'):observe_at(f,now)
    assert f.releases==[]


def test_worker_cannot_start_training_before_initial_matching_release(protocol):
    f=protocol
    with pytest.raises(ValueError,match='initial_quiet_required'):f.worker.boundary('training')
    assert f.synchronizations==0 and f.messages=={}


def test_integrated_pacers_force_first_training_then_bound_four_second_burst(protocol):
    f=protocol
    assert f.worker.boundary('initializing') is True
    assert f.worker.evidence()['completed_quiet_windows']==1 and not f.worker.training_started
    # Even immediately after initialization release, training needs a *second*
    # drained window. GPU construction is not mistaken for measured training.
    assert f.worker.boundary('training') is True
    assert f.worker.evidence()['completed_quiet_windows']==2 and f.worker.training_started
    assert f.synchronizations==2 and f.guard.window_count==2
    assert f.worker.boundary('training') is False and f.synchronizations==2
    f.clock+=4.
    assert f.worker.boundary('training') is True and f.synchronizations==3
    assert f.worker.evidence()['completed_quiet_windows']==3
    with pytest.raises(ValueError,match='worker_stage_changed'):f.worker.boundary('initializing')


def test_release_timeout_keeps_completed_count_truthful_and_no_new_launch(protocol):
    f=protocol;f.worker.boundary('initializing');f.auto_guard=False
    with pytest.raises(ValueError,match='quiet_release_timeout'):f.worker.boundary('training')
    assert f.worker.sequence==2 and f.worker.evidence()['completed_quiet_windows']==1
    assert f.worker.training_started is False and len(f.releases)==1


def test_worker_rejects_wrong_ack_digest_release(protocol):
    f=protocol;f.auto_guard=False
    def read(name):
        if not name.startswith('quiescence-release-') or f.clock<3.2:return None
        value=ack(f);original=f.messages[q.ack_name(1)]
        return {'schema_version':1,'purpose':q.PURPOSE,'binding':f.binding,'sequence':1,'stage':'initializing',
            'ack_sha256':'c'*64,'released_monotonic':f.clock,'quiet_first_monotonic':original['drained_monotonic']+1.1,
            'quiet_last_monotonic':f.clock,'quiet_sample_count':7,'quiet_max_gap_seconds':.5}
    f.worker.read=read
    with pytest.raises(ValueError,match='quiet_release_binding_or_observations_changed'):f.worker.boundary('initializing')
    assert f.worker.completed==0 and f.worker.last_release is None


def test_initializing_deadline_and_training_boundary_grace_are_distinct(protocol):
    f=protocol;f.worker.boundary('initializing');f.clock+=299.
    assert f.guard.observe(f.snapshot(100),owned_gpu_keys=f.owned) is None
    f.clock+=1.01
    with pytest.raises(ValueError,match='worker_boundary_timeout'):f.guard.observe(f.snapshot(),owned_gpu_keys=f.owned)


def test_training_deadline_is_four_plus_three_not_initializing300(protocol):
    f=protocol;f.worker.boundary('initializing');f.worker.boundary('training');f.clock+=7.01
    with pytest.raises(ValueError,match='worker_boundary_timeout'):f.guard.observe(f.snapshot(),owned_gpu_keys=f.owned)


@pytest.mark.parametrize('field',['job_id','worker','guardian_key','gpu_uuid','policy_sha256','profile_sha256'])
def test_binding_rejects_unknown_or_invalid_authority(protocol,field):
    value=deepcopy(protocol.binding)
    if field in ('policy_sha256','profile_sha256'):value[field]='not-a-sha'
    elif field=='job_id':value[field]=str(uuid4())
    elif field=='worker':value[field]['pgid']=999
    elif field=='guardian_key':value[field]=[101,999,201]
    elif field=='gpu_uuid':value[field]='arbitrary device'
    with pytest.raises(ValueError):q.binding(value)
