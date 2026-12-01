"""Fixed repaired-branch raw evidence fixtures; no remote execution or ML."""
import base64
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest

from mnc_harness import lab_owned_worker_reap_guard as guard
from mnc_harness import lab_owned_worker_reap_fixture_guard as tiny_guard
import test_lab_worker_reap_diagnostic as diagnostic
import test_lab_cgroup_exit_race_v2 as old_tiny

ROOT=Path(__file__).parents[1]
loader=importlib.util.spec_from_file_location('_owned_main_reap_validation',ROOT/'tools/run-lab-worker-reap-validation.py')
parent=importlib.util.module_from_spec(loader);sys.modules[loader.name]=parent;loader.loader.exec_module(parent)
PARENT_SHA='f'*64


def pins(monkeypatch):
    monkeypatch.setattr(parent,'GUARD_SHA',parent.sha(parent.GUARD))
    monkeypatch.setattr(parent,'PRODUCTION_GUARD_SHA',parent.sha(parent.PRODUCTION_GUARD))


def fixture(monkeypatch):
    value=diagnostic.fixture(monkeypatch);pins(monkeypatch)
    job=value['job_id'];cwd='/tmp/mnc-harness-1015/'+job;spec=value['spec']
    spec['guardian_path']=cwd+'/lab_owned_worker_reap_fixture_guard.py';spec['guardian_sha256']=parent.GUARD_SHA
    spec['command']['readonly_file_pins']=[[cwd+'/lab_owned_worker_reap_guard.py',parent.PRODUCTION_GUARD_SHA]]
    receipt=value['post_exit_audit']['receipt'];worker=receipt['worker'];guardian=receipt['guardian']
    key=[worker['pid'],1015,worker['start_ticks']];guardian_key=[guardian['pid'],1015,guardian['start_ticks']]
    event={'pid':worker['pid'],'identity_key':key,'guardian_key':guardian_key,'parent_pid':guardian['pid'],
        'observed_proc_state':'Z','owned_popen':True,'exact_cgroup_verified':True,'wait_timeout_seconds':0,
        'wait_returned':True,'returncode':23,'signals_sent':False,'candidate_accepted_while_present':False,
        'post_reap_proc_absence_checks':2,'post_reap_cgroup_absence_checks':2,'observed_monotonic':100.2}
    receipt.update(guardian_sha256=parent.GUARD_SHA,state='worker_failed',worker_exit_code=23,main_popen_reap_events=[event])
    receipt.pop('diagnostic_failure');receipt.pop('worker_wait_after_cleanup')
    receipt['retired_member_observations'].append({'pid':worker['pid'],'identity_key':key,'classification':'known_identity_retired',
        'proc_absence_checks':2,'fresh_cgroup_absence_checks':2,'guardian_key':guardian_key,'observed_monotonic':100.2})
    value['source_profile'].update(guardian_sha256=parent.GUARD_SHA,production_guard_sha256=parent.PRODUCTION_GUARD_SHA)
    value['source_pins']=dict(value['source_profile']);value['purpose']='owned_main_popen_reap_repair_validation_v1'
    value['artifacts']['artifacts']['guard-receipt.json']=old_tiny.artifact(receipt)
    return value


def test_pure_verifier_binds_production_source_actual_reap_and_all_post_reap_absence_proofs(monkeypatch):
    value=fixture(monkeypatch)
    result=parent.validate_success(value,guard=guard,expected_parent_sha256=PARENT_SHA)
    assert result['known_main_worker_zombie_reaped_before_retirement'] is True
    assert result['production_guard_sha256']==parent.PRODUCTION_GUARD_SHA
    assert result['cleanup_verified'] is result['external_quiescence_verified'] is True
    assert result['original_inspection_failure_cause_proven'] is result['training_qualification_allowed'] is False


@pytest.mark.parametrize('mutate',[
    lambda v:v['source_profile'].update(production_guard_sha256=None),
    lambda v:v['spec']['command'].update(readonly_file_pins=[]),
    lambda v:v['post_exit_audit']['receipt']['main_popen_reap_events'][0].update(observed_proc_state='S'),
    lambda v:v['post_exit_audit']['receipt']['main_popen_reap_events'][0].update(post_reap_proc_absence_checks=0),
    lambda v:v['post_exit_audit']['receipt']['main_popen_reap_events'][0].update(post_reap_cgroup_absence_checks=1),
    lambda v:v['post_exit_audit']['receipt']['main_popen_reap_events'][0].update(owned_popen=False),
    lambda v:v['post_exit_audit']['receipt']['main_popen_reap_events'][0].update(parent_pid=999),
    lambda v:v['post_exit_audit']['receipt']['main_popen_reap_events'][0].update(returncode=True),
    lambda v:v['post_exit_audit']['receipt']['main_popen_reap_events'][0].update(signals_sent=True),
    lambda v:v['post_exit_audit']['receipt']['main_popen_reap_events'][0].update(candidate_accepted_while_present=True),
    lambda v:v['post_exit_audit']['receipt'].update(worker_cleanup_verified=False),
    lambda v:v['post_exit_audit']['receipt'].update(main_popen_reap_events=[]),
    lambda v:v['post_exit_audit']['receipt'].update(diagnostic_failure={'error_code':'lab_retired_member_still_live'}),
    lambda v:v.update(post_artifact_fresh_audit_verified=False),
    lambda v:v['independent_quiescence'][1]['actual_audit']['snapshot'].update(gpu_telemetry_complete=False),
])
def test_missing_reap_or_unproven_remaining_identity_never_qualifies(monkeypatch,mutate):
    value=fixture(monkeypatch);mutate(value)
    value['artifacts']['artifacts']['guard-receipt.json']=old_tiny.artifact(value['post_exit_audit']['receipt'])
    with pytest.raises((ValueError,KeyError,TypeError)):
        parent.validate_success(value,guard=guard,expected_parent_sha256=PARENT_SHA)


def test_actual_source_equivalence_requires_only_one_fixture_hook_and_all_production_functions_identical(monkeypatch):
    pins(monkeypatch)
    assert parent.verify_production_source_equivalence() is True


def test_changed_reap_helper_even_when_new_hash_declared_is_not_fixture_equivalence(tmp_path,monkeypatch):
    pins(monkeypatch);source=parent.GUARD.read_text(encoding='utf-8').replace('worker.wait(timeout=0)','worker.wait(timeout=1)',1)
    path=tmp_path/'fixture.py';path.write_text(source,encoding='utf-8')
    monkeypatch.setattr(parent,'GUARD',path);monkeypatch.setattr(parent,'GUARD_SHA',parent.sha(path))
    with pytest.raises(ValueError,match='repair_functions_changed'):parent.verify_production_source_equivalence()


def test_changed_global_even_with_same_functions_and_new_declared_hash_rejects(tmp_path,monkeypatch):
    pins(monkeypatch);source=parent.GUARD.read_text(encoding='utf-8')+'\nGIB = 1\n'
    path=tmp_path/'fixture.py';path.write_text(source,encoding='utf-8')
    monkeypatch.setattr(parent,'GUARD',path);monkeypatch.setattr(parent,'GUARD_SHA',parent.sha(path))
    with pytest.raises(ValueError,match='module_state_changed'):parent.verify_production_source_equivalence()


def test_repeated_marker_read_after_worker_reaped_does_not_reopen_exit_window(tmp_path,monkeypatch):
    (tmp_path/'worker-exit-window.json').write_text('{}')
    spec=SimpleNamespace(cwd=str(tmp_path),command=SimpleNamespace(review_ref='fixed-known-main-worker-exit-window-diagnostic-no-runtime-or-model'))
    worker=SimpleNamespace(pid=502);identity=SimpleNamespace(pid=502)
    monkeypatch.setattr(tiny_guard,'_OWNED_MAIN_POPEN',{'worker':worker,'identity':identity,'spec':spec})
    monkeypatch.setattr(tiny_guard,'read_identity',lambda *_:(_ for _ in ()).throw(AssertionError('no stale worker read')))
    tiny_guard.fixture_worker_exit_window(spec,'501\n')


def fake_parent(tmp_path,monkeypatch,*,second_audit_failure=False):
    import test_lab_cgroup_exit_race as transport
    from uuid import UUID
    monkeypatch.setattr(transport,'parent',parent)
    cuda,namespace,*_=transport.fake_transport(tmp_path,monkeypatch)
    value=fixture(monkeypatch);original=cuda.remote_json;calls=[]
    monkeypatch.setattr(parent,'uuid4',lambda:UUID(value['job_id']))
    def remote(client,source,constants=None,**kwargs):
        if source==cuda.POST_AUDIT:
            calls.append(1)
            if second_audit_failure and len(calls)==2:raise RuntimeError('explicit fresh read failure')
            return deepcopy(value['post_exit_audit'])
        if source==parent.artifact_source(cuda):return deepcopy(value['artifacts'])
        if source==cuda.COMMON+parent.KEY_AUDIT:return deepcopy(value['independent_quiescence'][0]['recorded_identity_observation'])
        return original(client,source,constants,**kwargs)
    monkeypatch.setattr(cuda,'remote_json',remote)
    return parent.execute(cuda,namespace),calls


def test_fake_complete_actual_parent_path_retains_full_report_and_qualified_fixture_pointer(tmp_path,monkeypatch):
    value,calls=fake_parent(tmp_path,monkeypatch)
    assert value['state']=='owned_main_popen_reap_repair_validated' and len(calls)==4
    pointer=json.loads((tmp_path/'success.json').read_bytes());raw=(tmp_path/(value['job_id']+'.json')).read_bytes()
    assert pointer['original_report_sha256']==hashlib.sha256(raw).hexdigest()
    assert value['spec']['command']['readonly_file_pins'][0][0].endswith('/lab_owned_worker_reap_guard.py')


def test_parent_keeps_basiccleanup_if_later_read_fails_without_promoting_stale_snapshot(tmp_path,monkeypatch):
    value,calls=fake_parent(tmp_path,monkeypatch,second_audit_failure=True)
    assert value['cleanup_verified'] is True and value['state']=='tiny_diagnostic_unverified' and len(calls)==2
    assert not (tmp_path/'success.json').exists()


def test_default_inert_and_missing_source_gates_closed(monkeypatch,capsys):
    monkeypatch.setattr(parent,'dependencies',lambda:(_ for _ in ()).throw(AssertionError('no connection')))
    assert parent.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'
    monkeypatch.setattr(parent,'PRODUCTION_GUARD_SHA',None)
    with pytest.raises(ValueError,match='not_frozen'):parent.verify_production_source_equivalence()
