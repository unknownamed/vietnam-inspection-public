"""Retained99ff/4rows and real validators; explicit fake CPU execution only."""
import ast
import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_safe_yield_continuation as continuation
from test_dfine_observability_recovery import actual,observability_cpu,resource_fixture
from test_dfine_deadline_recovery import completed_cpu,deadline_context

ROOT=Path(__file__).parents[1]


def wrapper():
    return continuation.module(ROOT,continuation.WRAPPER,
        continuation.digest((ROOT/continuation.WRAPPER).read_bytes()),'_safe_yield_main_fixture')


def prepared():
    w=wrapper();p=w.DEFAULT_PROFILE;raw=p.read_bytes();pin=continuation.digest(raw)
    return w,*w.prepare(p,pin),p,pin


def repinned_cpu(t,*,job,registration,clearance,clock):
    """Fixture serialization only; no actual CPU/model/hash result is invented."""
    from mnc_harness import dfine_observability_recovery as contract
    from mnc_harness import lab_owned_worker_reap_guard as guard
    old_job=t.report['job_id']
    replacements={old_job:job,t.kwargs['expected_helper_sha256']:continuation.CPU_HELPER_SHA,
        t.kwargs['expected_contract_sha256']:continuation.CONTRACT_SHA,t.kwargs['expected_parent_sha256']:continuation.CPU_PARENT_SHA}
    def replace(value):
        if type(value) is str:
            for old,new in replacements.items():value=value.replace(old,new)
            return value
        if type(value) is dict:return {replace(k):replace(v) for k,v in value.items()}
        if type(value) in (list,tuple):return [replace(v) for v in value]
        return value
    report=replace(deepcopy(t.report));raw=base64.b64decode(report['original_training_report_raw_base64'])
    plan=contract.make_plan(raw,guard=guard,registration=registration,clearance_sha256=contract.digest(clearance))
    report.update(observability_generation_plan=plan,resource_clearance_raw_base64=base64.b64encode(clearance).decode(),
        started_at=clock[0],ended_at=clock[0]+10.,elapsed_wall_seconds=10.)
    command=report['spec']['command'];cwd=report['spec']['cwd'];command['arguments'][4]=contract.fingerprint(plan)
    pins=dict(command['readonly_file_pins']);pins[cwd+'/observability-generation-plan.json']=contract.fingerprint(plan)
    pins[cwd+'/training-guard-source.bin']=registration['training_guard_sha256']
    pins[cwd+'/training-parent-source.bin']=registration['training_parent_sha256']
    command['readonly_file_pins']=list(pins.items())
    assert command['entrypoint_sha256']==continuation.CPU_HELPER_SHA
    assert command['arguments']==['--execute','--plan',cwd+'/observability-generation-plan.json','--plan-sha256',contract.fingerprint(plan),
        '--source-sha256',continuation.CPU_HELPER_SHA,'--contract-sha256',continuation.CONTRACT_SHA]
    assert pins=={cwd+'/observability-generation-contract.py':continuation.CONTRACT_SHA,
        cwd+'/finalize-lab-runtime-permissions.py':contract.PRIMITIVES_SHA,cwd+'/inspection-controls.py':contract.INSPECTOR_SHA,
        cwd+'/training-guard-source.bin':registration['training_guard_sha256'],cwd+'/training-parent-source.bin':registration['training_parent_sha256'],
        cwd+'/original-training-report.json':contract.digest(raw),cwd+'/observability-generation-plan.json':contract.fingerprint(plan)}
    audit=report['post_exit_audit'];value=audit['observability_generation_result']
    value.update(source_registration=registration,source_registration_sha256=contract.fingerprint(registration),
        plan_sha256=contract.fingerprint(plan),source_pins_verified=plan['source_pins'],clearance_sha256=contract.digest(clearance))
    raw_value=contract.canonical(value)
    audit.update(observability_generation_receipt=deepcopy(value),
        observability_generation_receipt_raw_base64=base64.b64encode(raw_value).decode(),
        observability_generation_receipt_sha256=contract.digest(raw_value))
    phase=audit['generation_helper_phase'];phase['sha256']=contract.fingerprint(phase['value']);phase['bytes']=len(contract.canonical(phase['value']))
    contract.validate_cpu_report(report,guard=guard,source_registration=registration,
        expected_helper_sha256=continuation.CPU_HELPER_SHA,expected_contract_sha256=continuation.CONTRACT_SHA,
        expected_parent_sha256=continuation.CPU_PARENT_SHA)
    clock[0]=report['ended_at'];return report


def test_all_existing_guard_lifecycle_and_runtime_bodies_remain_identical():
    def definitions(path):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(path.read_bytes()).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    old=definitions(ROOT/continuation.PREVIOUS_GUARD);new=definitions(ROOT/continuation.GUARD)
    changed={k for k in old if old[k]!=new[k]}
    assert changed=={'validate_training_approval','_training_claim_successor','claim_training_chunk'}
    assert set(new)-set(old)=={'validate_safe_observation_origin','validate_safe_observation_predecessor'}
    for name in ('run_guardian','TrainingAuditMonitor','verify_training_runtime_postexit','_stop_owned','pressure_reasons','GuardPolicy','finalize_cleanup'):
        if name in old:assert new[name]==old[name]


def test_actual_preconnect_preserves_identity_history_and_gpu_is_hard_closed():
    w,core,c,profile,path,pin=prepared();ctx=core.parent_evidence()
    assert core.training_identity(ctx['fit_evidence'])==c.IDENTITY
    assert c.validate_history(ROOT,json.loads((ROOT/c.HISTORY).read_bytes()))
    assert profile['gpu_execution_connected'] is False and profile['unregistered_gpu_adapter_ssh_polling'] is False
    with pytest.raises(ValueError,match='native_gpu_evidence_not_registered'):
        core.verify_fresh_gpu_observation({'baseline':{'gpu_processes':[]},'current':{'gpu_processes':[]}},None,None)


@pytest.mark.parametrize('change',['old_hold','cost','normal_cpu_cost','removed_attempt'])
def test_existing_four_rows_and_failed_recipe_are_immutable(change):
    c=continuation;value=json.loads((ROOT/c.HISTORY).read_bytes())
    if change=='old_hold':value['resource_yield_workflows'][next(k for k,v in value['resource_yield_workflows'].items() if v['state']=='coordinator_hold')]['state']='waiting_resources'
    elif change=='cost':value['attempts'][-1]['elapsed_wall_seconds']=0
    elif change=='normal_cpu_cost':value['normal_deadline_recoveries'][0]['protected_cpu_elapsed_wall_seconds']=0
    else:value['attempts'].pop(1)
    with pytest.raises(ValueError):c.validate_history(ROOT,value)


def test_real_main_reserves_cpu_under_same_os_lock_then_exits_without_gpu_poll(observability_cpu,actual,tmp_path,monkeypatch):
    w,core,c,profile,profile_path,profile_pin=prepared();live=core.QA/'runs'/c.IDENTITY/'run.json';live_raw=live.read_bytes()
    historical=(ROOT/c.HISTORY).read_bytes();baseline=json.loads(historical)
    qa=tmp_path/'qa';private=qa/'runs'/c.IDENTITY/'run.json';private.parent.mkdir(parents=True);private.write_bytes(historical)
    for row in baseline['attempts']:(qa/(row['job_id']+'.json')).write_bytes((core.QA/(row['job_id']+'.json')).read_bytes())
    monkeypatch.setattr(core,'QA',qa);monkeypatch.setattr(w,'prepare',lambda *a:(core,c,profile))
    monkeypatch.setattr(core.cuda,'connect',lambda:pytest.fail('GPU or unowned SSH is forbidden in this fixture'))
    # Select the new pure recipe before installing its explicit CPU transport.
    original=json.loads(actual[0]);calls=[];clock=[original['ended_at']+120.2]
    monkeypatch.setattr(core.time,'time',lambda:clock[0])
    # First configure mode exactly as the wrapper does, then restore the entry
    # so core.main itself still chooses the actual99ff stopped report.
    captured=[]
    old_continue=core.continue_resource_yield
    def intercept(context,ledger,report):
        # The first source selection occurs inside old_continue before these
        # callbacks are used. A local module loader shim wraps only callbacks.
        real=core.yield_modules
        def configured():
            result=real();parent=result[1]._sources()[1]
            if parent.__file__.replace('\\','/').endswith('/run-lab-dfine-observability-generation.py'):
                parent.QA=qa/'cpu';parent.QA.mkdir(exist_ok=True)
                def observe(raw,*,registration,recovery_sha256=None):
                    assert recovery_sha256 is None,'Structural gate must never SSH-poll GPU'
                    assert raw==actual[0];calls.append('cpu_clearance')
                    value=resource_fixture(actual);value.update(source_sha256=c.CPU_PARENT_SHA,source_registration=registration,
                        observation_started_at=clock[0]-.2,observed_at_unix=clock[0])
                    path=qa/'clearance.json';raw=c.canonical(value);path.write_bytes(raw)
                    return {'path':str(path),'sha256':c.digest(raw),'observed_at_unix':clock[0]}
                def run(raw,clearance,*,registration,job_id):
                    value=json.loads(private.read_bytes())
                    assert value['active_protected_job_id']==job_id and value['active_job_id'] is None
                    with pytest.raises(ValueError):
                        with core.RunLedger(c.IDENTITY):pass
                    report=repinned_cpu(observability_cpu,job=job_id,registration=registration,clearance=clearance,clock=clock)
                    path=parent.QA/(job_id+'.json');path.write_bytes(c.canonical(report))
                    calls.append('cpu');captured.append(report)
                    return {'path':str(path),'sha256':c.digest(path.read_bytes())}
                parent.poll_resources=observe;parent.run_protected=run
            return result
        monkeypatch.setattr(core,'yield_modules',configured)
        return old_continue(context,ledger,report)
    monkeypatch.setattr(core,'continue_resource_yield',intercept)
    result=w.main(['--execute','--continue-until-complete','--runtime-profile',str(profile_path),'--runtime-profile-sha256',profile_pin])
    assert result==2 and calls==['cpu_clearance','cpu'] and len(captured)==1
    current=json.loads(private.read_bytes())
    assert current['attempts']==baseline['attempts'] and len(current['attempts'])==4
    for name in ('recoveries','resource_yield_recoveries','normal_deadline_recoveries'):assert current[name]==baseline[name]
    for k,v in baseline['resource_yield_workflows'].items():assert current['resource_yield_workflows'][k]==v
    added=[v for k,v in current['resource_yield_workflows'].items() if k not in baseline['resource_yield_workflows']]
    assert len(added)==1 and added[0]['state']=='awaiting_observability_adapter_registration'
    assert added[0]['durable_checkpoint']['updates']==450 and added[0]['active_protected_job_id'] is None
    assert current['active_job_id'] is None and current['active_protected_job_id'] is None
    assert live.read_bytes()==live_raw and (ROOT/c.HISTORY).read_bytes()==historical
    # A restart consumes the retained proof without SSH or a new CPU unit.
    assert w.main(['--execute','--continue-until-complete','--runtime-profile',str(profile_path),'--runtime-profile-sha256',profile_pin])==2
    assert calls==['cpu_clearance','cpu']
