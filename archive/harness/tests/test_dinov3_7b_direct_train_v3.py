"""Only new no-launch lineage, real helper-import ABI, and owned RAM floor."""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import pytest

ROOT=Path(__file__).resolve().parents[1]


def load(relative,name):
    path=ROOT/relative;spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module


@pytest.fixture
def state():
    p=load('tools/run-lab-dinov3-7b-train-v3.py','_new7B_v3_parent')
    b=p.namespace();w=p.load(p.WORKER,'_new7B_v3_worker')
    c=b.load(b.CONTRACT,'_new7B_v3_contract')
    raw=(ROOT/p.NO_START[0]).read_bytes();outer_raw=(ROOT/p.NO_START_OUTER[0]).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==p.NO_START[1]
    assert hashlib.sha256(outer_raw).hexdigest()==p.NO_START_OUTER[1]
    proof=json.loads(raw);outer=json.loads(outer_raw);reg=outer['approval']['registration']
    ledger=c.finish_attempt(outer['approval']['ledger'],reg,attempt_id=proof['job_id'],elapsed_wall_seconds=2.25,
        outcome='failed',cleanup_verified=True,report_sha256=p.NO_START_OUTER[1],progress=None,checkpoint_sha256=None)
    return p,b,w,c,proof,reg,ledger


def test_exact_actual_no_launch_row_preserves_cost_and_allows_only_one_initial_retry(state):
    p,b,w,c,proof,reg,ledger=state
    before=deepcopy(ledger)
    assert w.known_no_start(ledger,reg['run_id'],proof)
    tips={k:None for k in c.PHASES}
    assert p.exact_no_start_retry({'worker':w,'contract':c,'no_start_proof':proof},ledger,reg,tips)
    reserved=c.reserve_attempt(ledger,reg,attempt_id='00000000-0000-4000-8000-36bbe0368857',phase='final',
        owner={'fixture_only':True},requested_wall_seconds=3600,predecessor_sha256=None,max_updates=1,operation='fit')
    assert w.known_no_start(reserved,reg['run_id'],proof)
    assert not p.exact_no_start_retry({'worker':w,'contract':c,'no_start_proof':proof},reserved,reg,tips)
    assert reserved['attempts'][0]==before['attempts'][0] and reserved['elapsed_wall_seconds']==2.25
    assert reserved['attempts'][0]['outcome']=='failed' and reserved['attempts'][0]['checkpoint_sha256'] is None
    assert not {'torch','torchvision','transformers','safetensors'} & sys.modules.keys()


@pytest.mark.parametrize('damage',['cost','job','report','tip','progress','run','proof','second_limit'])
def test_no_start_exception_is_not_general_failure_recovery(state,damage):
    p,b,w,c,proof,reg,ledger=state
    proof=deepcopy(proof);ledger=deepcopy(ledger);run=reg['run_id']
    if damage=='cost':ledger['elapsed_wall_seconds']=0
    elif damage=='job':ledger['attempts'][0]['attempt_id']='00000000-0000-4000-8000-92c8e0577f03'
    elif damage=='report':ledger['attempts'][0]['report_sha256']='0'*64
    elif damage=='tip':ledger['tips']['final']={'not':'empty'}
    elif damage=='progress':ledger['attempts'][0]['predecessor_progress']['optimizer_steps']=1
    elif damage=='run':run='00000000-0000-4000-8000-92c8e0577f03'
    elif damage=='proof':proof['execution_attempted']=True
    else:
        ledger=c.reserve_attempt(ledger,reg,attempt_id='00000000-0000-4000-8000-36bbe0368857',phase='final',
            owner={'fixture_only':True},requested_wall_seconds=3600,predecessor_sha256=None,max_updates=500,operation='fit')
    assert not w.known_no_start(ledger,run,proof)


def test_original_COMMON_load_guard_import_returns_full_guard_API(tmp_path):
    # Execute the unchanged actual COMMON.load_guard function, not a direct
    # load_namespace shortcut (the shortcut missed the production ABI bug).
    wrapper=tmp_path/'lab_guard.py';base=tmp_path/'frozen-training-guard.py'
    wrapper.write_bytes((ROOT/'mnc_harness/dinov3_7b_train_guard_v3.py').read_bytes())
    base.write_bytes((ROOT/'profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py').read_bytes())
    original=ast.parse((ROOT/'tools/run-lab-cuda-smoke.py').read_bytes())
    common=next(ast.literal_eval(n.value) for n in original.body if isinstance(n,ast.Assign)
        and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='COMMON')
    helper=next(n for n in ast.parse(common).body if isinstance(n,ast.FunctionDef) and n.name=='load_guard')
    def content(path,limit,expected):
        raw=Path(path).read_bytes();assert len(raw)<=limit and hashlib.sha256(raw).hexdigest()==expected;return raw
    ns={'c':{'guard_path':str(wrapper),'guard_sha256':hashlib.sha256(wrapper.read_bytes()).hexdigest()},
        'content':content,'importlib':__import__('importlib'),'sys':sys}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[helper],type_ignores=[])),'actual_COMMON_load_guard','exec'),ns)
    guard=ns['load_guard']()
    assert guard.fingerprint({'x':1})==hashlib.sha256(guard.canonical({'x':1}).encode()).hexdigest()
    for name in ('NvmlReader','ResourceSnapshot','GuardPolicy','JobSpec','read_identity','pressure_reasons','verify_linux_runtime'):
        assert getattr(guard,name) is not None
    assert guard._IMPORTED_NAMESPACE is not None
    base.write_bytes(base.read_bytes()+b'\n')
    fresh=load('mnc_harness/dinov3_7b_train_guard_v3.py','_new7B_v3_bad_base_test')
    with pytest.raises(ValueError):fresh.load_namespace(base,wrapper)


@pytest.fixture
def resources():
    p=load('tools/run-lab-dinov3-7b-train-v3.py','_new7B_v3_resource_parent')
    b=p.namespace();adapter=p.load(p.GUARD,'_new7B_v3_guard_adapter')
    g=adapter.load_namespace(ROOT/b.FROZEN_GUARD[0],ROOT/p.GUARD[0]);policy=b.policy(g)
    job='00000000-0000-4000-8000-36bbe0368857'
    owned=g.ProcessIdentity(pid=123,uid=1015,start_ticks=456,pgid=123,
        cwd='/tmp/mnc-harness-1015/'+job,cgroup='/test/mnc-harness-'+job+'.service')
    def snapshot(ram,psi=0,growth=0):
        return SimpleNamespace(observed_monotonic=100.,boot_id='same',memory_available_bytes=int(ram*1024**3),
            memory_psi_full_avg10=psi,logical_cpus=64,load1=1.,gpu_telemetry_complete=True,
            gpus=(g.GpuState(uuid=b.GPU,total_mib=49140,free_mib=33201,utilization_percent=0),),
            gpu_processes=(g.GpuProcess(gpu_uuid=b.GPU,pid=1008,uid=1008,start_ticks=100,used_mib=5000+growth),))
    return g,policy,owned,snapshot,b.GPU


@pytest.mark.parametrize('ram,running,rejected',[(75,False,False),(63,False,True),(43,True,False),(31,True,True),(43,False,True)])
def test_admission_keeps64_and_verified_running_keeps32(resources,ram,running,rejected):
    g,policy,owned,snapshot,gpu=resources
    reasons=g.pressure_reasons(snapshot(75),snapshot(ram),policy,gpu_uuid=gpu,
        owned_identities=(owned,) if running else (),now=100.)
    assert ('host_memory_headroom_low' in reasons)==rejected


def test_running_memory_exception_keeps_PSI_and_foreign_growth_stops(resources):
    g,policy,owned,snapshot,gpu=resources
    assert 'host_memory_pressure' in g.pressure_reasons(snapshot(75),snapshot(43,psi=.54),policy,
        gpu_uuid=gpu,owned_identities=(owned,),now=100.)
    assert 'other_gpu_memory_growth' in g.pressure_reasons(snapshot(75),snapshot(43,growth=64),policy,
        gpu_uuid=gpu,owned_identities=(owned,),now=100.)
    bad=g.ProcessIdentity(pid=123,uid=1008,start_ticks=456,pgid=123,cwd=owned.cwd,cgroup=owned.cgroup)
    assert 'host_memory_headroom_low' in g.pressure_reasons(snapshot(75),snapshot(43),policy,
        gpu_uuid=gpu,owned_identities=(bad,),now=100.)


def test_execute_adapter_only_three_sites_and_no_start_diagnostic_precedes_missing_preflight(state,monkeypatch):
    p,b,w,c,proof,reg,ledger=state
    tree=p.adapt_execute((ROOT/p.BASE[0]).read_text('utf-8'))
    assert len(tree.body)==1 and tree.body[0].name=='execute'
    with pytest.raises(ValueError,match='current_attempt_not_started'):
        b.validate_chunk({},proof,None,None)
    monkeypatch.setattr(p,'namespace',lambda:pytest.fail('default CLI reached preparation'))
    assert p.main([])==0


def test_worker_math_unchanged_except_timestamps_and_specific_claim_branch():
    old=(ROOT/'tools/lab-dinov3-7b-train-v2.py').read_text('utf-8')
    new=(ROOT/'tools/lab-dinov3-7b-train-v3.py').read_text('utf-8')
    functions=lambda raw:{n.name:n for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    a,b=functions(old),functions(new)
    assert set(b)==set(a)|{'known_no_start'}
    for name in set(a)-{'claim_chunk','run_entrypoint'}:assert ast.dump(a[name])==ast.dump(b[name])
    expected=ast.get_source_segment(old,a['run_entrypoint']).replace("    def journal(event):\n        raw=canonical(event)",
        "    def journal(event):\n        event={'observed_monotonic':time.monotonic(),**event}\n        raw=canonical(event)")
    assert ast.dump(ast.parse(expected).body[0])==ast.dump(b['run_entrypoint'])
