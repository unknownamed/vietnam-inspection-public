"""New direct-TRAIN proof gate and guard bootstrap only; no LAB or ML calls."""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[1]


def load(relative,name):
    path=ROOT/relative
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def actual_inputs():
    parent=load('tools/run-lab-dinov3-7b-train-v2.py','_direct_7B_parent_test')
    frozen=parent.load(parent.CAPABILITY_PARENT,'_direct_7B_original_metadata_test')
    loader=frozen.load(frozen.LOADER,frozen.LOADER_SHA,'_direct_7B_loader_metadata_test')
    records=[]
    for path,pin in (parent.CPU_UPLOAD,parent.FAILED_GPU,parent.FAILED_RUN,parent.SEPARATE_EXIT,parent.OWNER_CLOSED):
        raw=(ROOT/path).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==pin
        records.append(json.loads(raw))
    return parent,frozen,{'loader':loader},records


def test_actual_retained_failed_outcome_yields_only_direct_TRAIN_admission(actual_inputs):
    parent,frozen,tools,records=actual_inputs
    uploaded,readiness=parent.direct_readiness(frozen,tools,*records)
    assert len(uploaded['files'])==9
    assert readiness['prior_GPU_capability_qualified'] is False
    assert readiness['CPU_full_SHA_verified'] is True
    assert readiness['separate_prior_GPU_exit_verified'] is True
    assert readiness['original_failed_readiness_cost_seconds']==4916.682025909424
    assert readiness['first_direct_TRAIN_max_updates']==1
    assert readiness['synthetic_head_reused'] is False
    assert readiness['model_loading_or_peak_memory_qualified_previously'] is False
    assert readiness['fresh_idle_device_and_resource_admission_still_required'] is True
    assert records[2]['state']=='not_qualified' and records[2]['cleanup_verified'] is False
    assert not {'torch','torchvision','transformers','safetensors'} & sys.modules.keys()


@pytest.mark.parametrize('damage',[
    'CPU_not_closed','prior_claimed_success','cost_reset','wrong_exit_source','equal_exit_times',
    'live_owned_member','source_changed','nonempty_cgroup','owner_not_closed','wrong_file_hash',
    'missing_file','not_pressure_stop'])
def test_direct_admission_rejects_missing_or_rewritten_prior_evidence(actual_inputs,damage):
    parent,frozen,tools,original=actual_inputs
    upload,failed,outer,cleanup,owner=deepcopy(original)
    if damage=='CPU_not_closed':upload['cleanup_verified']=False
    elif damage=='prior_claimed_success':outer['state']='pretrained_7B_capability_and_cleanup_verified'
    elif damage=='cost_reset':outer['elapsed_wall_seconds']=0
    elif damage=='wrong_exit_source':cleanup['original_report_sha256']='0'*64
    elif damage=='equal_exit_times':cleanup['two_fresh_absences'][1]['observed_monotonic']=cleanup['two_fresh_absences'][0]['observed_monotonic']
    elif damage=='live_owned_member':cleanup['two_fresh_absences'][0]['remaining_owned_GPU_processes']=1
    elif damage=='source_changed':cleanup['raw_observations'][0]['source_pins_unchanged']=False
    elif damage=='nonempty_cgroup':cleanup['raw_observations'][0]['cgroup_members']=[123]
    elif damage=='owner_not_closed':owner['state']='held'
    elif damage in ('wrong_file_hash','missing_file'):
        # A deliberately fake parser return exercises the inventory gate;
        # actual production raw_artifact verifies the pinned base64 and SHA.
        original_parser=frozen.raw_artifact
        def altered(proof,name):
            value=deepcopy(original_parser(proof,name))
            if damage=='missing_file':value['files'].pop('config.json')
            else:value['files']['config.json']['sha256']='0'*64
            return value
        frozen.raw_artifact=altered
    else:failed['audits'][0]['receipt']['state']='worker_timeout'
    with pytest.raises(ValueError):parent.direct_readiness(frozen,tools,upload,failed,outer,cleanup,owner)


def test_frozen_guard_adapter_changes_only_frontend_binding_and_scoped_CPU_bound():
    parent=load('tools/run-lab-dinov3-7b-train-v2.py','_direct_7B_guard_parent_test')
    adapter=parent.load(parent.GUARD,'_direct_7B_guard_adapter_test')
    guard=adapter.load_namespace(ROOT/parent.FROZEN_GUARD[0],ROOT/parent.GUARD[0])
    original=parent.load(parent.FROZEN_GUARD,'_direct_7B_original_guard_test')
    assert guard.TRAINING_WORKER_SHA256==guard.QUIESCENCE_FRONTEND_SHA256==parent.WORKER[1]
    assert guard.QUIESCENCE_GPU_UUID==original.QUIESCENCE_GPU_UUID==parent.GPU
    assert guard.TRAINING_SCOPE==original.TRAINING_SCOPE==parent.SCOPE
    for name,value in vars(original).items():
        if callable(value) and hasattr(value,'__code__'):
            assert getattr(guard,name).__code__.co_code==value.__code__.co_code
    policy=parent.policy(guard)
    assert policy.memory_max_bytes==32*1024**3 and policy.gpu_budget_mib==15360
    assert policy.gpu_context_reserve_mib==1024 and policy.gpu_free_reserve_mib==16384
    assert policy.lease_ttl_seconds==5 and policy.max_memory_psi_full_avg10==.5
    assert guard.TRAINING_POSTEXIT_RESERVE_SECONDS==original.TRAINING_POSTEXIT_RESERVE_SECONDS==180
    assert guard.__file__==str(ROOT/parent.GUARD[0])
    assert policy.memory_max_bytes+policy.host_memory_reserve_bytes==64*1024**3
    assert policy.memory_max_bytes*3//4==24*1024**3
    from dataclasses import asdict
    with pytest.raises(ValueError):original.GuardPolicy(**asdict(policy))


@pytest.mark.parametrize('change',[
    {'memory_max_bytes':33*1024**3},{'host_memory_reserve_bytes':31*1024**3},
    {'max_memory_psi_full_avg10':.51},{'lease_ttl_seconds':6},{'gpu_free_reserve_mib':16383}])
def test_scoped_CPU_expansion_cannot_relax_other_protection(change):
    from dataclasses import asdict
    parent=load('tools/run-lab-dinov3-7b-train-v2.py','_direct_7B_resource_parent_test')
    adapter=parent.load(parent.GUARD,'_direct_7B_resource_adapter_test')
    guard=adapter.load_namespace(ROOT/parent.FROZEN_GUARD[0],ROOT/parent.GUARD[0])
    with pytest.raises(ValueError):guard.GuardPolicy(**{**asdict(parent.policy(guard)),**change})


def test_old_sources_remain_byte_exact_and_new_worker_math_is_unchanged():
    parent=load('tools/run-lab-dinov3-7b-train-v2.py','_direct_7B_source_parent_test')
    worker=parent.load(parent.WORKER,'_direct_7B_source_worker_test')
    for _,(relative,pin) in worker.SOURCE_PINS.items():
        assert hashlib.sha256((ROOT/'mnc_harness'/relative).read_bytes()).hexdigest()==pin
    old_source=(ROOT/'tools/lab-dinov3-7b-train-v1.py').read_text('utf-8')
    assert hashlib.sha256((ROOT/'tools/lab-dinov3-7b-train-v1.py').read_bytes()).hexdigest()=='a84ac4465227e5bdd6de5f10da413c9e984007ced4389939ef503d346dd1acca'
    old=ast.parse(old_source)
    new=ast.parse((ROOT/parent.WORKER[0]).read_text('utf-8'))
    old_functions={n.name:n for n in old.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    new_functions={n.name:n for n in new.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    assert set(new_functions)==set(old_functions)
    for name in old_functions.keys()-{'packages','validate_approval','run_entrypoint'}:
        assert ast.dump(new_functions[name])==ast.dump(old_functions[name])
    expected=ast.get_source_segment(old_source,old_functions['run_entrypoint'])
    expected=expected.replace('dinov3_7b_train_assets_v1','dinov3_7b_train_assets_v2')
    expected=expected.replace("asset_proof['source_capability_report_sha256']==approval['capability_proof_sha256'],'same_qualified_asset_capability_required'",
        "asset_proof['source_direct_TRAIN_readiness_sha256']==approval['readiness_proof_sha256'],'same_CPU_assets_direct_TRAIN_readiness_required'")
    assert ast.dump(ast.parse(expected).body[0])==ast.dump(new_functions['run_entrypoint'])


def test_default_CLI_is_inert(monkeypatch):
    parent=load('tools/run-lab-dinov3-7b-train-v2.py','_direct_7B_no_execution_test')
    monkeypatch.setattr(parent,'execute',lambda:pytest.fail('default CLI attempted execution'))
    assert parent.main([])==0


def test_CPU_only_asset_provenance_cannot_be_claimed_as_passed_GPU_capability(actual_inputs):
    parent,frozen,tools,records=actual_inputs
    uploaded,readiness=parent.direct_readiness(frozen,tools,*records)
    assets=load('mnc_harness/dinov3_7b_train_assets_v2.py','_direct_7B_assets_v2_test')
    proof={'schema_version':2,'purpose':assets.PURPOSE,'asset_dir':records[0]['spec']['cwd'],
        'source_CPU_upload_report_sha256':parent.CPU_UPLOAD[1],
        'source_failed_capability_report_sha256':parent.FAILED_GPU[1],
        'source_separate_cleanup_report_sha256':parent.SEPARATE_EXIT[1],
        'source_direct_TRAIN_readiness_sha256':parent.sha(parent.canonical(readiness)),
        'official_bundle_sha256':assets.BUNDLE_SHA,'files':uploaded['files'],
        'source_CPU_full_SHA_verified':True,'prior_GPU_capability_qualified':False,'new_full_weight_SHA_performed':False}
    assert assets.validate_previous(tools['loader'],proof).as_posix()==proof['asset_dir']
    for key,value in [('source_CPU_full_SHA_verified',False),('prior_GPU_capability_qualified',True),
                      ('new_full_weight_SHA_performed',True)]:
        damaged=deepcopy(proof);damaged[key]=value
        with pytest.raises(ValueError):assets.validate_previous(tools['loader'],damaged)
    old=ast.parse((ROOT/'mnc_harness/dinov3_7b_train_assets_v1.py').read_bytes())
    new=ast.parse(Path(assets.__file__).read_bytes())
    functions=lambda tree:{n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    old_functions,new_functions=functions(old),functions(new)
    for name in old_functions.keys()-{'validate_previous'}:
        assert ast.dump(new_functions[name])==ast.dump(old_functions[name])
