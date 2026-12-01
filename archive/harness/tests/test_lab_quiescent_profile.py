"""NEW profile fixtures only; no model/native/network/process execution."""
import ast
from copy import deepcopy
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from mnc_harness import lab_gpu_quiescence_v2 as q
from mnc_harness.adapters import dfine_lab_quiescent_worker_v2 as front

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'profiles/dfine-shared-quiescent-v1/mnc_harness/lab_training_guard_v5.py'
BASE=ROOT/'profiles/dfine-safe-yield-v7/mnc_harness/lab_training_guard_v5.py'
spec=importlib.util.spec_from_file_location('_fixture_new_quiescent_guard',SOURCE)
g=importlib.util.module_from_spec(spec);sys.modules[spec.name]=g;spec.loader.exec_module(g)
GPU=g.QUIESCENCE_GPU_UUID;OTHER='GPU-explicit-other-device-000001'


def state(**kw):
    value=g.ResourceSnapshot(observed_monotonic=100.,boot_id='fixture-boot',logical_cpus=64,load1=0.,
        memory_available_bytes=80*g.GIB,swap_free_bytes=0,memory_psi_full_avg10=0.,
        gpus=(g.GpuState(uuid=GPU,total_mib=49140,free_mib=40000,utilization_percent=0),),
        gpu_processes=(g.GpuProcess(gpu_uuid=GPU,pid=900,uid=1000,start_ticks=901,used_mib=9000,utilization_percent=None),),
        gpu_telemetry_complete=True)
    return replace(value,**kw)


def policy():return g.shared_training_policy(shared_authorized_ref='explicit-fixture-sharing')


def own(pid=200):return g.ProcessIdentity(pid=pid,uid=1015,start_ticks=pid+1,pgid=pid,cwd='/fixture',cgroup='/own')


def test_missing_per_pid_sm_and_own_busy_global_are_not_foreign_attribution():
    before=state();current=state(gpus=(replace(before.gpus[0],utilization_percent=100),))
    assert g.pressure_reasons(before,current,policy(),gpu_uuid=GPU,now=100)==()
    node=next(n for n in ast.parse(SOURCE.read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='NvmlReader')
    assert 'utilization_percent=process_utilization.get(pid) if process_utilization is not None else None' in ast.unparse(node)


def test_foreign_changes_on_other_gpu_are_outside_selected_contention_scope():
    before=state();extra=g.GpuProcess(gpu_uuid=OTHER,pid=1000,uid=1008,start_ticks=1001,used_mib=45000)
    assert g.pressure_reasons(before,replace(before,gpu_processes=before.gpu_processes+(extra,)),policy(),gpu_uuid=GPU,now=100)==()


@pytest.mark.parametrize('change,reason',[
    ('new','new_other_gpu_process'),('memory','other_gpu_memory_growth'),('own_wrong','owned_process_used_unassigned_gpu'),
    ('own_limit','owned_gpu_budget_exceeded'),('reserve','gpu_free_reserve_low'),('host','host_memory_headroom_low'),
    ('psi','host_memory_pressure'),('unknown','gpu_telemetry_unverified')])
def test_actual_selected_and_host_protection_remains(change,reason):
    before=state();current=before;worker=own()
    if change=='new':current=replace(before,gpu_processes=before.gpu_processes+(g.GpuProcess(gpu_uuid=GPU,pid=777,uid=1007,start_ticks=778,used_mib=1),))
    if change=='memory':current=replace(before,gpu_processes=(replace(before.gpu_processes[0],used_mib=9064),))
    if change in ('own_wrong','own_limit'):
        process=g.GpuProcess(gpu_uuid=OTHER if change=='own_wrong' else GPU,pid=worker.pid,uid=worker.uid,start_ticks=worker.start_ticks,used_mib=13025)
        current=replace(before,gpu_processes=before.gpu_processes+(process,))
    if change=='reserve':current=replace(before,gpus=(replace(before.gpus[0],free_mib=16383),))
    if change=='host':current=replace(before,memory_available_bytes=39*g.GIB)
    if change=='psi':current=replace(before,memory_psi_full_avg10=.51)
    if change=='unknown':current=replace(before,gpu_telemetry_complete=False)
    assert reason in g.pressure_reasons(before,current,policy(),gpu_uuid=GPU,owned_identities=(worker,),now=100)


def definitions(path):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(path.read_bytes()).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}


def test_original_protection_runtime_and_claim_functions_unchanged():
    old,new=definitions(BASE),definitions(SOURCE)
    permitted={'pressure_reasons','NvmlReader','ReviewedCommand','JobSpec','_run_reviewed_payload','run_guardian',
        'validate_safe_observation_origin','validate_safe_observation_predecessor'}
    assert {name for name in old if old[name]!=new[name]}==permitted
    for name in ('GuardPolicy','shared_training_policy','systemd_launch_arguments','_stop_owned','finalize_cleanup',
        'TrainingAuditMonitor','verify_linux_runtime','claim_training_chunk','validate_training_approval'):
        assert old[name]==new[name]
    tree=ast.parse(SOURCE.read_bytes());run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_guardian')
    text=ast.unparse(run)
    assert 'spec.policy.max_runtime_seconds - TRAINING_POSTEXIT_RESERVE_SECONDS' in text
    assert text.index('_stop_owned(')<text.index('verify_linux_runtime(')
    assert 'quiescence_final_poll_freshness_verified' in text and 'lab_quiescence_active_monitor_read_gap' in text


@pytest.fixture
def paced():
    job='00000000-0000-4000-8000-3e768bfe70ea'
    b={'job_id':job,'cwd':'/tmp/mnc-harness-1015/'+job,'boot_id':'fixture-boot','gpu_uuid':GPU,
        'worker':{'pid':200,'uid':1015,'start_ticks':201,'pgid':200},'guardian_key':[100,1015,101],
        'policy_sha256':'a'*64,'profile_sha256':'b'*64}
    f=SimpleNamespace(now=0.,messages={},owned={(200,1015,201)},binding=b)
    def write(n,v):assert n not in f.messages;f.messages[n]=deepcopy(v)
    def snapshot():return SimpleNamespace(gpu_telemetry_complete=True,boot_id=b['boot_id'],observed_monotonic=f.now,
        gpus=[SimpleNamespace(uuid=GPU,utilization_percent=0)],gpu_processes=[])
    f.snapshot=snapshot;f.guard=q.GuardianPacer(b,write_once=write,read_optional=f.messages.get,initial_selected_utilization=0,clock=lambda:f.now)
    def sleep(seconds):f.now=round(f.now+seconds,8);f.guard.observe(snapshot(),owned_gpu_keys=f.owned)
    f.worker=q.WorkerPacer(b,write_once=write,read_optional=f.messages.get,synchronize=lambda:None,clock=lambda:f.now,sleep=sleep)
    return f


def test_cpu_maintenance_does_not_reset_deadline_and_training_reopens_quiet(paced):
    f=paced
    for stage in ('initializing','training','cpu_maintenance'):assert f.worker.boundary(stage,force=True)
    last=f.worker.last_release;f.now+=20
    assert f.worker.boundary('cpu_maintenance',force=True) is False and f.worker.last_release==last
    assert f.guard.observe(f.snapshot(),owned_gpu_keys=f.owned) is None
    assert f.worker.boundary('training') is True and f.worker.completed==4
    assert f.worker.last_release['stage']=='training'


@pytest.mark.parametrize('change',['extra_owned','wrong_gpu','host_snapshot','load','deadline'])
def test_cpu_maintenance_preserves_producer_freshness_activity_and_deadline(paced,change):
    f=paced
    for stage in ('initializing','training','cpu_maintenance'):f.worker.boundary(stage,force=True)
    snapshot=f.snapshot()
    if change=='extra_owned':
        f.owned.add((202,1015,203));snapshot.gpu_processes=[SimpleNamespace(pid=202,uid=1015,start_ticks=203,gpu_uuid=GPU)]
    elif change=='wrong_gpu':snapshot.gpu_processes=[SimpleNamespace(pid=200,uid=1015,start_ticks=201,gpu_uuid=OTHER)]
    elif change=='host_snapshot':snapshot.observed_monotonic-=.51
    elif change=='load':snapshot.gpus[0].utilization_percent=6
    else:f.now+=180.01;snapshot.observed_monotonic=f.now
    with pytest.raises(ValueError):f.guard.observe(snapshot,owned_gpu_keys=f.owned)
    assert f.guard.window_count==3


def test_completed_phase_rechecks_marker_and_additional_own_producer(paced,monkeypatch):
    f=paced
    for stage in ('initializing','training','training'):f.worker.boundary(stage,force=True)
    s=SimpleNamespace(policy=SimpleNamespace(mode='shared_runtime_probe'),gpu_uuid=GPU)
    marker={'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':f.binding,
        'last_release':f.guard.last_release,'no_more_gpu_launches':True}
    monkeypatch.setattr(g,'_quiescence_read_json',lambda *args:marker)
    monkeypatch.setattr(g.time,'monotonic',lambda:f.now)
    g._quiescence_completed_observation(s,f.guard,f.snapshot(),f.owned)
    snap=f.snapshot();snap.gpu_processes=[SimpleNamespace(pid=202,uid=1015,start_ticks=203,gpu_uuid=GPU)]
    with pytest.raises(ValueError,match='additional_owned'):g._quiescence_completed_observation(s,f.guard,snap,f.owned|{(202,1015,203)})
    marker['no_more_gpu_launches']=False
    with pytest.raises(ValueError,match='marker_changed'):g._quiescence_completed_observation(s,f.guard,f.snapshot(),f.owned)


def test_frontend_capture_delegates_exact_original_and_only_postcapture_is_cpu(tmp_path):
    events=[];pacer=SimpleNamespace(training_started=False,boundary=lambda stage,**kw:events.append((stage,kw)))
    maths=('_forward_loss','_make_model','_criterion','_optimizer','_restore_checkpoint','_save_checkpoint','_configure_fp32_runtime','_train_mode','train')
    worker=SimpleNamespace(**{name:(lambda *a,**kw:None) for name in maths});originals={n:getattr(worker,n) for n in maths}
    worker._import_runtime=lambda:(None,None,None);worker._batch=lambda *a,**kw:None;worker._set_phase=lambda v:None;worker.plain=lambda v:v
    def cpu(value):
        if isinstance(value,list):return [worker._to_cpu(v) for v in value]
        return value
    worker._to_cpu=cpu;worker._checkpoint_hash=lambda value:(events.append(('hash',value)),value)[1]
    def publish(value):events.append(('publish',value));return worker._checkpoint_hash(value)
    worker.publish_training_checkpoint=publish
    installed=front.install(worker,pacer,expected_torch=None,output=tmp_path)
    assert worker._to_cpu([1,2])==[1,2] and events==[]
    assert worker.publish_training_checkpoint('initial')=='initial' and events==[('publish','initial'),('hash','initial')]
    events.clear();pacer.training_started=True
    assert worker._to_cpu([1,2])==[1,2] and events==[('training',{'force':True})]
    events.clear();assert worker.publish_training_checkpoint('saved')=='saved'
    assert events==[('cpu_maintenance',{'force':True}),('publish','saved'),('cpu_maintenance',{}),('hash','saved')]
    events.clear();worker._checkpoint_hash('outside');assert events==[('hash','outside')]
    assert installed['unchanged']() and all(getattr(worker,n) is v for n,v in originals.items())
    assert len(installed['capture_records'])==2 and all(v['elapsed_seconds']>=0 for v in installed['capture_records'])


def test_atomic_control_publisher_has_no_final_placeholder_and_exact_rename_order():
    node=next(n for n in ast.parse(SOURCE.read_bytes()).body if isinstance(n,ast.FunctionDef) and n.name=='_quiescence_write_once')
    text=ast.unparse(node)
    assert 'os.open(temporary' in text and 'os.open(target' not in text
    assert text.index('os.fsync(')<text.index('temporary.replace(target)')
    assert 'os.O_EXCL' in text and 'os.O_NOFOLLOW' in text and 'own_temporary_identity_changed' in text


def test_profile_defaults_are_closed_and_protocol_source_pin_is_exact():
    assert g.QUIESCENCE_CPU_VALIDATOR_SHA256==hashlib.sha256((ROOT/'tools/run-lab-gpu-quiescence-cpu-probe-v2.py').read_bytes()).hexdigest()
    assert g.QUIESCENCE_FRONTEND_SHA256==hashlib.sha256((ROOT/'mnc_harness/adapters/dfine_lab_quiescent_worker_v2.py').read_bytes()).hexdigest()
    assert g.QUIESCENCE_PROTOCOL_SHA256==hashlib.sha256((ROOT/'mnc_harness/lab_gpu_quiescence_v2.py').read_bytes()).hexdigest()
    with pytest.raises(ValueError,match='source_registration_pending'):
        g._quiescence_load(SimpleNamespace(),'',None,'fixture')


def test_actual_owned_cpu_transport_raw_replays_through_guardian_profile(monkeypatch):
    # Actual immutable CPU record, but the staged file reader is an explicit
    # dictionary fixture. This test creates no Linux/GPU admission evidence.
    job='00000000-0000-4000-8000-3e768bfe70ea';cwd='/tmp/mnc-harness-1015/'+job
    report_path=ROOT/'qa-output/lab-gpu-quiescence-cpu-probe/00000000-0000-4000-8000-18784699ba63.json'
    raw=report_path.read_bytes();assert hashlib.sha256(raw).hexdigest()=='8c5d12644b723fc597e94b1c1ba285e0fba7932322600146fcb2388e7142b74d'
    p=g.GuardPolicy(shared_authorized_ref='user:2026-10-16-sharing',mode='shared_runtime_probe',max_runtime_seconds=300,lease_ttl_seconds=15)
    profile={'schema_version':1,'purpose':'reviewed_lab_selected_gpu_quiescence_profile_v2','execution_scope':'warmup',
        'protocol_sha256':g.QUIESCENCE_PROTOCOL_SHA256,'frontend_sha256':None,'base_a5_sha256':g.TRAINING_WORKER_SHA256,
        'gpu_uuid':GPU,'policy_sha256':p.fingerprint,'cpu_protocol_parent_sha256':g.QUIESCENCE_CPU_VALIDATOR_SHA256,
        'cpu_protocol_report':{'path':cwd+'/quiescence-cpu-protocol-report.json','sha256':hashlib.sha256(raw).hexdigest()},
        'gpu_warmup_parent_sha256':None,'gpu_warmup_report':None}
    files={cwd+'/quiescence-protocol.py':(ROOT/'mnc_harness/lab_gpu_quiescence_v2.py').read_bytes(),
        cwd+'/quiescence-cpu-validator.py':(ROOT/'tools/run-lab-gpu-quiescence-cpu-probe-v2.py').read_bytes(),
        cwd+'/quiescence-cpu-guard.py':(ROOT/'mnc_harness/lab_owned_worker_reap_guard.py').read_bytes(),
        cwd+'/quiescence-cpu-protocol-report.json':raw,cwd+'/quiescence-profile.json':q.canonical(profile)}
    pins=tuple((path,hashlib.sha256(value).hexdigest()) for path,value in files.items())
    command=SimpleNamespace(quiescence_profile_pin=(cwd+'/quiescence-profile.json',dict(pins)[cwd+'/quiescence-profile.json']),readonly_file_pins=pins)
    s=SimpleNamespace(command=command,cwd=cwd,job_id=job,policy=p,gpu_uuid=GPU,own_uid=1015)
    def read(path,uid,*,limit,expected_sha256):
        value=files[str(path)];assert len(value)<=limit and hashlib.sha256(value).hexdigest()==expected_sha256;return value
    monkeypatch.setattr(g,'_runtime_bytes',read)
    assert g.validate_quiescence_profile(s)==profile
    profile['cpu_protocol_parent_sha256']='a'*64;files[cwd+'/quiescence-profile.json']=q.canonical(profile)
    command.quiescence_profile_pin=(cwd+'/quiescence-profile.json',hashlib.sha256(files[cwd+'/quiescence-profile.json']).hexdigest())
    with pytest.raises(ValueError,match='cpu_validator_changed'):g.validate_quiescence_profile(s)
