"""New ACK ordering edge only; no model, native, LAB, threads or old suites."""
import ast
from copy import deepcopy
import hashlib
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import pytest
from mnc_harness import lab_gpu_quiescence_v2 as q

ROOT=Path(__file__).resolve().parents[1]


def load(relative,name):
    path=ROOT/relative;spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module


@pytest.fixture
def race():
    wrapper=load('mnc_harness/dinov3_7b_train_guard_v4.py','_new7B_ack_order_guard4')
    job='00000000-0000-4000-8000-747cd84426d3';gpu='GPU-00000000-0000-4000-8000-0e268598bb1e'
    bind={'job_id':job,'cwd':'/tmp/mnc-harness-1015/'+job,'boot_id':'explicit-boot-fixture',
        'gpu_uuid':gpu,'worker':{'pid':102,'uid':1015,'start_ticks':202,'pgid':102},
        'guardian_key':[101,1015,201],'policy_sha256':'a'*64,'profile_sha256':'b'*64}
    drained=7567797.458386858
    f=SimpleNamespace(clock=drained+.001,drained=drained,messages={},releases=[],owned={(102,1015,202)},binding=bind)
    def write(name,value):
        assert name not in f.messages;f.messages[name]=deepcopy(value)
        if name.startswith('quiescence-release-'):f.releases.append(deepcopy(value))
    f.messages[q.ack_name(1)]={'schema_version':1,'purpose':q.PURPOSE,'binding':deepcopy(bind),'sequence':1,'stage':'initializing',
        'synchronize_started_monotonic':drained,'drained_monotonic':drained,
        'synchronize_completed':True,'no_launch_until_release':True}
    f.pacer=q.GuardianPacer(bind,write_once=write,read_optional=f.messages.get,initial_selected_utilization=0,clock=lambda:f.clock)
    f.original=f.pacer.observe;wrapper.wrap_pacer(f.pacer,q)
    def snapshot(**changes):
        value={'gpu_telemetry_complete':True,'boot_id':bind['boot_id'],'observed_monotonic':7567797.458319388,
            'gpus':[SimpleNamespace(uuid=gpu,utilization_percent=0)],
            'gpu_processes':[SimpleNamespace(pid=102,uid=1015,start_ticks=202,gpu_uuid=gpu)]}
        value.update(changes);return SimpleNamespace(**value)
    f.snapshot=snapshot
    return f


def test_actual_67_microsecond_ordering_case_defers_without_count_or_release(race):
    f=race
    assert f.pacer.observe(f.snapshot(),owned_gpu_keys=f.owned) is None
    assert f.pacer.ack is not None and f.pacer.samples==0 and f.pacer.first is None and f.pacer.last is None
    assert f.pacer.window_count==0 and f.releases==[] and f.pacer.sequence==1
    # The next fresh samples still complete the full unchanged settle/quiet
    # interval. The older observation is never relabelled as a quiet sample.
    released=None
    for delta in (1.11,1.51,1.91,2.31,2.71,3.11,3.51):
        f.clock=f.drained+delta
        released=f.pacer.observe(f.snapshot(observed_monotonic=f.clock),owned_gpu_keys=f.owned)
    assert released is not None and released['quiet_sample_count']==7
    assert released['quiet_first_monotonic']>f.drained+1.1
    assert released['quiet_last_monotonic']-released['quiet_first_monotonic']>=q.QUIET_SECONDS
    assert f.pacer.window_count==1 and len(f.releases)==1


@pytest.mark.parametrize('damage',['stale','future','boot','telemetry','missing_GPU','bad_util',
    'missing_ownership','extra_owned_producer','bad_ACK','nonempty_quiet_history','invalid_clock'])
def test_defer_does_not_hide_other_snapshot_or_ownership_errors(race,damage):
    f=race;changes={}
    if damage=='stale':changes['observed_monotonic']=f.drained-.6
    elif damage=='future':changes['observed_monotonic']=f.clock+.1
    elif damage=='boot':changes['boot_id']='other'
    elif damage=='telemetry':changes['gpu_telemetry_complete']=False
    elif damage=='missing_GPU':changes['gpus']=[]
    elif damage=='bad_util':changes['gpus']=[SimpleNamespace(uuid=f.binding['gpu_uuid'],utilization_percent='0')]
    elif damage=='missing_ownership':f.owned=set()
    elif damage=='extra_owned_producer':
        f.owned.add((103,1015,203));changes['gpu_processes']=f.snapshot().gpu_processes+[
            SimpleNamespace(pid=103,uid=1015,start_ticks=203,gpu_uuid=f.binding['gpu_uuid'])]
    elif damage=='bad_ACK':f.messages[q.ack_name(1)]['synchronize_completed']=False
    elif damage=='nonempty_quiet_history':
        f.pacer.ack=deepcopy(f.messages[q.ack_name(1)]);f.pacer.samples=1;f.pacer.first=f.pacer.last=f.drained+1.11
    else:f.clock=float('nan')
    with pytest.raises(ValueError):f.pacer.observe(f.snapshot(**changes),owned_gpu_keys=f.owned)
    assert f.releases==[] and f.pacer.window_count==0


def test_new_guard_only_adds_shared_race_wrapper_and_creation_hook():
    old=ast.parse((ROOT/'mnc_harness/dinov3_7b_train_guard_v3.py').read_bytes())
    new=ast.parse((ROOT/'mnc_harness/dinov3_7b_train_guard_v4.py').read_bytes())
    funcs=lambda tree:{n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    a,b=funcs(old),funcs(new)
    assert set(b)==set(a)|{'wrap_pacer'}
    for name in set(a)-{'load_namespace'}:assert ast.dump(a[name])==ast.dump(b[name])
    assert hashlib.sha256(ast.dump(b['wrap_pacer']).encode()).hexdigest()=='e30ad8b79f13da18a40392e45884140932ea096c74faaa954587fb5fab645cf2'
    assert hashlib.sha256((ROOT/'mnc_harness/lab_gpu_quiescence_v2.py').read_bytes()).hexdigest()=='fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b'
    assert hashlib.sha256((ROOT/'tools/lab-dinov3-7b-train-v3.py').read_bytes()).hexdigest()=='fd4c540a0294e67816da56012a8fa82c9ab316f5d41e025fb3b779babeac81c9'


def test_thin_parent_consumes_new_guard_and_keeps_old_worker_and_default_inert(monkeypatch):
    p=load('tools/run-lab-dinov3-7b-train-v4.py','_new7B_ack_order_parent4');base=p.namespace()
    assert base.GUARD==p.GUARD
    assert base.WORKER[1]=='fd4c540a0294e67816da56012a8fa82c9ab316f5d41e025fb3b779babeac81c9'
    monkeypatch.setattr(p,'namespace',lambda:pytest.fail('default CLI reached preparation'))
    assert p.main([])==0
    assert not {'torch','torchvision','transformers','safetensors'} & sys.modules.keys()
