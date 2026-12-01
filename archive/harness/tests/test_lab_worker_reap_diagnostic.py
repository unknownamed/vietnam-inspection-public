"""Explicit fake kernel/Popen/evidence fixtures; never SSH, ML or real signals."""
import ast
import base64
from copy import deepcopy
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest

from mnc_harness import lab_worker_reap_diagnostic_guard as guard
import test_lab_retired_child_guard as retired
import test_lab_cgroup_exit_race_v2 as old_tiny

ROOT=Path(__file__).parents[1]
loader=importlib.util.spec_from_file_location('_known_worker_exit_parent',ROOT/'tools/run-lab-worker-reap-diagnostic.py')
parent=importlib.util.module_from_spec(loader);sys.modules[loader.name]=parent;loader.loader.exec_module(parent)


def defs(path):return {n.name:ast.dump(n) for n in ast.parse(Path(path).read_text(encoding='utf-8')).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}


def test_frozen_baae_protections_unchanged_except_diagnostic_hooks():
    original=ROOT/'mnc_harness/lab_retired_child_guard.py'
    assert hashlib.sha256(original.read_bytes()).hexdigest()=='baae81accdf0b78eb759f2d4a3e509cf2e6fd71c872f3830702e2ddb6392e756'
    before,after=defs(original),defs(guard.__file__)
    assert {name for name in before if before[name]!=after[name]}=={'reconcile_retired_member','read_cgroup_evidence','bounded_diagnostic','run_guardian'}
    for name in ('read_owned_member','read_live_members','_control_reasons','pressure_reasons','_stop_owned','finalize_cleanup',
        'GuardPolicy','ReviewedCommand','JobSpec','systemd_launch_arguments'):
        assert before[name]==after[name]
    for path in (guard.__file__,parent.__file__,parent.WORKER):ast.parse(Path(path).read_text(encoding='utf-8'),feature_version=(3,10))


def kernel(tmp_path,monkeypatch):
    monkeypatch.setattr(retired,'guard',guard)
    return retired.kernel_fixture(tmp_path,monkeypatch)


def test_same_known_zombie_is_rejected_and_diagnostic_cannot_grant_retirement(tmp_path,monkeypatch):
    spec,g,w,table,path,proc,cg,identity,key,retire=kernel(tmp_path,monkeypatch)
    (path/'cgroup.procs').write_text('501\n')
    fact={'pid':577,'proc_state':'Z','ppid':501,'tracked_main_popen':False,'candidate_accepted_as_retired':False}
    monkeypatch.setattr(guard,'retirement_diagnostic',lambda *a,**k:dict(fact))
    with pytest.raises(ValueError,match='still_live') as caught:
        guard.reconcile_retired_member(577,spec,g.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert caught.value.lab_retirement_observation==fact
    value=guard.bounded_diagnostic(caught.value,'live_kernel_read')
    assert value['retirement_observation']==fact and value['raw_message_stored'] is False


@pytest.mark.parametrize('failure',[PermissionError('blocked'),OSError('unknown')])
def test_permission_and_other_oserror_still_fail_without_retirement(tmp_path,monkeypatch,failure):
    spec,g,w,table,path,proc,cg,identity,key,retire=kernel(tmp_path,monkeypatch)
    def keyed(pid,**kwargs):
        if pid==577:raise failure
        return key(pid,**kwargs)
    monkeypatch.setattr(guard,'read_process_key',keyed)
    with pytest.raises(type(failure)):guard.read_cgroup_evidence(spec,cgroup_root=cg,proc_root=proc)


def test_absent_candidate_still_requires_original_two_absence_checks(tmp_path,monkeypatch):
    spec,g,w,table,path,proc,cg,identity,key,retire=kernel(tmp_path,monkeypatch);retire()
    value=guard.reconcile_retired_member(577,spec,g.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert value['identity_key']==list(w.key) and value['proc_absence_checks']==value['fresh_cgroup_absence_checks']==2


def test_readonly_diagnostic_records_exact_state_ppid_key_without_cwd_command_or_environment(tmp_path,monkeypatch):
    proc=tmp_path/'577';proc.mkdir();fields=['Z','501','577']+['0']*16+['4001']
    (proc/'stat').write_text('577 (explicit fixture name) '+' '.join(fields))
    (proc/'cgroup').write_text('0::'+retired.GROUP+'\n')
    real=Path.lstat
    monkeypatch.setattr(Path,'lstat',lambda path:SimpleNamespace(st_uid=1015) if path==proc else real(path))
    spec=SimpleNamespace(own_uid=1015,cwd='/owned/'+retired.JOB,job_id=retired.JOB)
    fact=guard.retirement_diagnostic(577,spec,retired.GROUP,expected_key=(577,1015,4001),proc_root=tmp_path)
    assert fact['proc_state']=='Z' and fact['ppid']==501 and fact['observed_key']==[577,1015,4001]
    assert fact['same_owned_cgroup'] is True and fact['tracked_main_popen'] is False
    assert fact['candidate_accepted_as_retired'] is False and fact['signals_sent'] is False


def test_diagnostic_foreign_uid_never_reads_further_proc_fields(tmp_path,monkeypatch):
    proc=tmp_path/'577';proc.mkdir();real=Path.lstat
    monkeypatch.setattr(Path,'lstat',lambda path:SimpleNamespace(st_uid=1008) if path==proc else real(path))
    monkeypatch.setattr(Path,'read_text',lambda *a,**k:(_ for _ in ()).throw(AssertionError('no foreign stat/cwd/env')))
    fact=guard.retirement_diagnostic(577,SimpleNamespace(own_uid=1015),'/owned',proc_root=tmp_path)
    assert fact['readback_status']=='foreign_uid_no_further_read' and fact['observed_key'] is None


def test_diagnostic_missing_or_permission_is_unknown_and_cannot_replace_ownership_checks(tmp_path,monkeypatch):
    fact=guard.retirement_diagnostic(577,SimpleNamespace(own_uid=1015),'/owned',proc_root=tmp_path)
    assert fact['readback_status']=='unavailable' and fact['readback_error_type']=='FileNotFoundError'
    assert fact['proc_state'] is None and fact['candidate_accepted_as_retired'] is False


def test_reused_key_is_rejected_before_diagnostic_or_any_poll(tmp_path,monkeypatch):
    from dataclasses import replace
    spec,g,w,table,path,proc,cg,identity,key,retire=kernel(tmp_path,monkeypatch)
    (path/'cgroup.procs').write_text('501\n');table[577]=replace(w,start_ticks=9999)
    monkeypatch.setattr(guard,'retirement_diagnostic',lambda *a,**k:(_ for _ in ()).throw(AssertionError('must reject reuse first')))
    with pytest.raises(ValueError,match='pid_reused'):
        guard.reconcile_retired_member(577,spec,g.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)


def test_synchronized_exit_window_only_uses_exact_trusted_popen_and_does_not_poll_or_signal(tmp_path,monkeypatch):
    spec,g,w,table,path,proc,cg,identity,key,retire=kernel(tmp_path,monkeypatch)
    spec.cwd=str(tmp_path);spec.job_id=retired.JOB;spec.command=SimpleNamespace(review_ref=guard._DIAGNOSTIC_REVIEW)
    from dataclasses import replace
    g=replace(g,cwd=spec.cwd);w=replace(w,cwd=spec.cwd);table.update({501:g,577:w})
    class Worker:
        pid=577
        def poll(self):raise AssertionError('diagnostic must not reap before observation')
        def wait(self,*a,**k):raise AssertionError('no wait')
        def send_signal(self,*a):raise AssertionError('no signal')
    monkeypatch.setattr(guard,'_DIAGNOSTIC_MAIN_WORKER',(Worker(),w,spec))
    monkeypatch.setattr(guard,'retirement_diagnostic',lambda *a,**k:{'observed_key':list(w.key),'proc_state':'Z','ppid':501})
    rows=[];monkeypatch.setattr(guard,'_save',lambda path,value:rows.append((Path(path).name,value)))
    guard.diagnostic_worker_exit_window(spec,'501\n577\n')
    assert [name for name,_ in rows]==['worker-exit-window.json','worker-exit-window-observation.json']
    assert rows[0][1]['worker_key']==list(w.key) and rows[1][1]['owner_popen_not_polled_at_window'] is True
    with pytest.raises(ValueError,match='trusted_worker_snapshot'):guard.diagnostic_worker_exit_window(spec,'501\n')


def fixture(monkeypatch):
    value=old_tiny.fixture(monkeypatch)
    monkeypatch.setattr(parent,'GUARD_SHA',parent.sha(parent.GUARD));monkeypatch.setattr(parent,'WORKER_SHA',parent.sha(parent.WORKER))
    job=value['job_id'];cwd='/tmp/mnc-harness-1015/'+job;spec=value['spec'];spec['guardian_path']=cwd+'/lab_worker_reap_diagnostic_guard.py'
    spec['guardian_sha256']=parent.GUARD_SHA;spec['command'].update(entrypoint=cwd+'/lab-worker-reap-fixture.py',entrypoint_sha256=parent.WORKER_SHA,
        arguments=['--execute','--source-sha256',parent.WORKER_SHA],review_ref=guard._DIAGNOSTIC_REVIEW)
    receipt=value['post_exit_audit']['receipt'];worker=receipt['worker'];guardian=receipt['guardian'];key=[worker['pid'],worker['uid'],worker['start_ticks']]
    fact={'pid':worker['pid'],'expected_key':key,'proc_state':'Z','ppid':guardian['pid'],'observed_key':key,
        'proc_uid':1015,'same_owned_cgroup':True,'tracked_main_popen':True,'tracked_key':key,
        'candidate_accepted_as_retired':False,'signals_sent':False,'readback_status':'observed_read_only'}
    receipt.update(guardian_sha256=parent.GUARD_SHA,state='guardian_evidence_or_worker_failed',worker_exit_code=None,
        worker_returncode_after_owned_cleanup=23,diagnostic_failure={'exception_type':'ValueError','error_code':'lab_retired_member_still_live',
            'phase':'live_kernel_read','retirement_observation':fact,'frames':[]})
    receipt['worker_wait_after_cleanup']={'pid':worker['pid'],'known_key':key,'owned_popen':True,'wait_returned':True,'returncode':23}
    profile={'parent_sha256':old_tiny.PARENT_SHA,'guardian_sha256':parent.GUARD_SHA,'worker_sha256':parent.WORKER_SHA,
        'cuda_utility_sha256':parent.CUDA_SHA,'original_inspection_failure_sha256':parent.PRIOR_SHA,
        'independent_quiescence_sha256':parent.PRIOR_QUIESCENCE_SHA}
    value.update(purpose='known_owner_popen_exit_window_diagnostic_v1',exit_code=1,source_profile=profile,source_pins=dict(profile))
    value['post_artifact_fresh_audit_verified']=True
    value['independent_quiescence']=[{'actual_audit':deepcopy(value['post_exit_audit']),
        'recorded_identity_observation':{'observed_monotonic':112.4,'signals_sent':False,
            'identities':[{'recorded_key':row,'observed_key':None,'recorded_identity_absent':True} for row in receipt['owned_identity_keys']]}} for _ in range(2)]
    value['external_quiescence_verified']=True
    result={'state':'known_main_worker_exits_after_guard_snapshot','fixture_protocol':'owner_popen_exit_window_v1','intended_exit_code':23,
        'worker_pid':worker['pid'],'worker_ppid':guardian['pid'],'guard_snapshot_acknowledged':True,'signals_sent':False,'training_qualification_allowed':False}
    marker={'job_id':job,'worker_key':key,'guardian_key':[guardian['pid'],1015,guardian['start_ticks']],'authenticated_cgroup_contains_worker':True}
    window={'job_id':job,'owner_popen_not_polled_at_window':True,'observation':fact}
    value['artifacts']['artifacts'].update({'guard-receipt.json':old_tiny.artifact(receipt),'protocol-result.json':old_tiny.artifact(result),
        'worker-exit-window.json':old_tiny.artifact(marker),'worker-exit-window-observation.json':old_tiny.artifact(window)})
    return value


def test_pure_validator_requires_real_typed_cleanup_exact_zombie_observation_and_raw_files(monkeypatch):
    value=fixture(monkeypatch)
    proof=parent.validate_success(value,guard=guard,expected_parent_sha256=old_tiny.PARENT_SHA)
    assert proof['known_main_worker_zombie_observed'] is proof['owner_cleanup_reaped_worker'] is True
    assert proof['training_qualification_allowed'] is proof['original_inspection_failure_cause_proven'] is False


@pytest.mark.parametrize('mutation',[
    lambda v:v.update(cleanup_verified=None),lambda v:v.update(exit_code=True),lambda v:v.update(protocol_cause_proven_for_prior_attempt=True),
    lambda v:v['spec']['policy'].update(memory_max_bytes=9*1024**3),lambda v:v['post_exit_audit'].update(proc_scan_complete=False),
    lambda v:v['post_exit_audit']['snapshot'].update(gpu_telemetry_complete=False),
    lambda v:v['post_exit_audit']['receipt']['diagnostic_failure']['retirement_observation'].update(proc_state='S'),
    lambda v:v['post_exit_audit']['receipt']['diagnostic_failure']['retirement_observation'].update(tracked_main_popen=False),
    lambda v:v['post_exit_audit']['receipt']['diagnostic_failure']['retirement_observation'].update(ppid=999),
    lambda v:v['post_exit_audit']['receipt']['diagnostic_failure']['retirement_observation'].update(candidate_accepted_as_retired=True),
    lambda v:v['post_exit_audit']['receipt'].update(worker_returncode_after_owned_cleanup=True),
    lambda v:v.update(post_artifact_fresh_audit_verified=False),
    lambda v:v['independent_quiescence'].pop(),
    lambda v:v['post_exit_audit']['receipt']['worker_wait_after_cleanup'].update(wait_returned=False),
    lambda v:v['post_exit_audit']['receipt']['admission'].update(admitted=False),
    lambda v:v['artifacts']['artifacts']['worker-exit-window.json'].update(sha256='0'*64),
])
def test_invalid_or_unknown_proof_stays_unqualified(monkeypatch,mutation):
    value=fixture(monkeypatch);mutation(value)
    value['artifacts']['artifacts']['guard-receipt.json']=old_tiny.artifact(value['post_exit_audit']['receipt'])
    with pytest.raises((ValueError,KeyError,TypeError)):
        parent.validate_success(value,guard=guard,expected_parent_sha256=old_tiny.PARENT_SHA)


def test_inert_default_both_entrypoints(monkeypatch,capsys):
    monkeypatch.setattr(parent,'dependencies',lambda:(_ for _ in ()).throw(AssertionError('no credentials or network')))
    assert parent.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'
    spec=importlib.util.spec_from_file_location('_reap_inert_worker',parent.WORKER)
    worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
    monkeypatch.setattr(worker,'execute',lambda _:(_ for _ in ()).throw(AssertionError('no OS child')))
    assert worker.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'


def test_actual_prior_failed_report_and_independent_quiescence_are_readonly():
    cuda=parent.load(parent.CUDA,parent.CUDA_SHA,'_reap_actual_prior_cuda')
    assert parent.prior_evidence(cuda)['cleanup_verified'] is False


def test_postcleanup_wait_uses_only_exact_registered_popen_and_never_waits_unknown_pid():
    identity=guard.ProcessIdentity(pid=502,uid=1015,start_ticks=9,pgid=502,cwd='/own',cgroup='/group')
    calls=[];worker=SimpleNamespace(pid=502,returncode=23,wait=lambda timeout:(calls.append(timeout) or 23))
    value=guard.observe_owned_wait_after_cleanup(worker,identity)
    assert value['wait_returned'] is True and value['returncode']==23 and calls==[0]
    worker.pid=999
    assert guard.observe_owned_wait_after_cleanup(worker,identity)['owned_popen'] is False and calls==[0]
    worker.pid=502
    def timeout(**kwargs):raise guard.subprocess.TimeoutExpired('fixed-fixture',0)
    worker.wait=timeout
    value=guard.observe_owned_wait_after_cleanup(worker,identity)
    assert value['wait_returned'] is False and value['returncode'] is None
    run=ast.parse(Path(guard.__file__).read_text()).body
    node=next(n for n in run if isinstance(n,ast.FunctionDef) and n.name=='run_guardian')
    source=ast.unparse(node)
    assert source.index('_stop_owned(worker, identity')<source.index('observe_owned_wait_after_cleanup(worker, identity)')<source.rindex('_DIAGNOSTIC_MAIN_WORKER = None')


def test_guard_cleanup_false_is_retained_while_separate_two_pass_quiescence_can_be_verified(monkeypatch):
    value=fixture(monkeypatch);receipt=value['post_exit_audit']['receipt']
    value['cleanup_verified']=False;receipt.update(worker_cleanup_verified=False,diagnostic_cleanup_failure={'error_code':'lab_retired_member_still_live'})
    receipt.pop('kernel_control_cleanup')
    value['artifacts']['artifacts']['guard-receipt.json']=old_tiny.artifact(receipt)
    result=parent.validate_success(value,guard=guard,expected_parent_sha256=old_tiny.PARENT_SHA)
    assert result['cleanup_verified'] is False and result['external_quiescence_verified'] is True


@pytest.mark.parametrize('change',[
    lambda v:v[1]['recorded_identity_observation']['identities'][0].update(observed_key=[999,1015,1]),
    lambda v:v[1]['actual_audit']['snapshot'].update(gpu_telemetry_complete=False),
    lambda v:v[1]['actual_audit'].update(cgroup_members=[777]),
])
def test_independent_quiescence_missing_key_or_kernel_or_nvml_never_zero(monkeypatch,change):
    value=fixture(monkeypatch);change(value['independent_quiescence'])
    assert parent.verify_external_quiescence(value['independent_quiescence'],value['post_exit_audit']['receipt'],guard=guard) is False


def fake_parent(tmp_path,monkeypatch,*,second_audit_failure=False):
    import test_lab_cgroup_exit_race as transport
    from uuid import UUID
    monkeypatch.setattr(transport,'parent',parent)
    cuda,namespace,*rest=transport.fake_transport(tmp_path,monkeypatch)
    value=fixture(monkeypatch);original=cuda.remote_json;calls=[]
    monkeypatch.setattr(parent,'uuid4',lambda:UUID(value['job_id']))
    def remote(client,source,constants=None,**kwargs):
        if source==cuda.POST_AUDIT:
            calls.append('audit')
            if second_audit_failure and len(calls)==2:raise RuntimeError('explicit unavailable post-artifact fixture')
            return deepcopy(value['post_exit_audit'])
        if source==parent.artifact_source(cuda):return deepcopy(value['artifacts'])
        if source==cuda.COMMON+parent.KEY_AUDIT:return deepcopy(value['independent_quiescence'][0]['recorded_identity_observation'])
        return original(client,source,constants,**kwargs)
    monkeypatch.setattr(cuda,'remote_json',remote)
    return parent.execute(cuda,namespace),calls


def test_actual_parent_path_preserves_basic_cleanup_if_postartifact_fresh_audit_fails(tmp_path,monkeypatch):
    value,calls=fake_parent(tmp_path,monkeypatch,second_audit_failure=True)
    assert value['cleanup_verified'] is True and value['audit_error_type']=='RuntimeError'
    assert value.get('post_artifact_fresh_audit_verified') is not True and value['state']=='tiny_diagnostic_unverified'
    assert not (tmp_path/'success.json').exists() and calls==['audit','audit']


def test_full_fake_parent_retains_raw_source_reports_and_diagnostic_only_pointer(tmp_path,monkeypatch):
    value,calls=fake_parent(tmp_path,monkeypatch)
    assert value['state']=='known_worker_exit_race_observed' and value['external_quiescence_verified'] is True
    assert value['exit_window_validation']['original_inspection_failure_cause_proven'] is False
    raw=(tmp_path/(value['job_id']+'.json')).read_bytes();pointer=json.loads((tmp_path/'success.json').read_bytes())
    assert pointer['original_report_sha256']==hashlib.sha256(raw).hexdigest() and len(calls)==4
