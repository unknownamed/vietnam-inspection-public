"""Only registered Popen reaping; fake proc/cgroup and no real children."""
import ast
from dataclasses import replace
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import lab_owned_worker_reap_guard as guard
import test_lab_retired_child_guard as retired

ROOT=Path(__file__).parents[1]


def definitions(path):return {node.name:ast.dump(node) for node in ast.parse(Path(path).read_text(encoding='utf-8')).body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}


def test_frozen_protections_preserved_and_production_has_no_fixture_marker_or_delay():
    old=ROOT/'mnc_harness/lab_retired_child_guard.py'
    assert hashlib.sha256(old.read_bytes()).hexdigest()=='baae81accdf0b78eb759f2d4a3e509cf2e6fd71c872f3830702e2ddb6392e756'
    before,after=definitions(old),definitions(guard.__file__)
    assert {name for name in before if before[name]!=after[name]}=={'reconcile_retired_member','run_guardian','bounded_diagnostic'}
    assert set(after)-set(before)=={'reap_exact_main_popen'}
    for name in ('CgroupEvidence','read_owned_member','read_cgroup_evidence','read_live_members','_control_reasons','pressure_reasons',
        '_stop_owned','finalize_cleanup','GuardPolicy','ReviewedCommand','JobSpec','systemd_launch_arguments'):
        assert before[name]==after[name]
    raw=Path(guard.__file__).read_text(encoding='utf-8')
    assert 'worker-exit-window' not in raw and 'fixture_worker_exit_window' not in raw
    ast.parse(raw,feature_version=(3,10))


def fixture(tmp_path,monkeypatch,*,state='Z',ppid=501,group=None,retire_after_wait=True):
    monkeypatch.setattr(retired,'guard',guard)
    spec,g,w,table,path,proc,cg,identity,key,retire=retired.kernel_fixture(tmp_path,monkeypatch)
    fields=[state,str(ppid),'577']+['0']*16+['4001']
    (proc/'577'/'stat').write_text('577 (fixed own child) '+' '.join(fields))
    (proc/'577'/'cgroup').write_text('0::'+(group or g.cgroup)+'\n')
    calls=[]
    worker=SimpleNamespace(pid=577,returncode=None)
    def wait(*,timeout):
        calls.append(timeout);worker.returncode=23
        if retire_after_wait:
            for file in (proc/'577').iterdir():file.unlink()
            retire()
        return 23
    worker.wait=wait
    context={'worker':worker,'identity':w,'spec':spec,'guardian':g,'events':[]}
    monkeypatch.setattr(guard,'_OWNED_MAIN_POPEN',context)
    (path/'cgroup.procs').write_text('501\n')
    return spec,g,w,table,path,proc,cg,identity,key,retire,worker,calls,context


def test_known_exact_zombie_reaped_through_popen_then_twice_absent(tmp_path,monkeypatch):
    spec,g,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch)
    fact=guard.reconcile_retired_member(w.pid,spec,g.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert calls==[0] and worker.returncode==23
    assert fact['identity_key']==list(w.key) and fact['proc_absence_checks']==fact['fresh_cgroup_absence_checks']==2
    event=context['events'][0]
    assert event['observed_proc_state']=='Z' and event['identity_key']==list(w.key) and event['guardian_key']==list(g.key)
    assert event['post_reap_proc_absence_checks']==event['post_reap_cgroup_absence_checks']==2
    assert event['signals_sent'] is event['candidate_accepted_while_present'] is False


def test_unknown_first_observation_does_not_invent_identity_even_when_main_popen_was_previously_registered(tmp_path,monkeypatch):
    spec,g,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch)
    fact=guard.reconcile_retired_member(w.pid,spec,g.cgroup,expected_key=None,cgroup_root=cg,proc_root=proc)
    assert calls==[0] and fact['identity_key'] is None and fact['classification']=='kernel_observed_retired_pid'
    assert context['events'][0]['identity_key']==list(w.key)  # Proven by the original main handshake only.


@pytest.mark.parametrize('state',['S','R','D','T'])
def test_live_registered_worker_is_never_waited_or_retired(tmp_path,monkeypatch,state):
    spec,g,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch,state=state)
    with pytest.raises(ValueError,match='still_live'):
        guard.reconcile_retired_member(w.pid,spec,g.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert calls==[] and context['events']==[]


@pytest.mark.parametrize('change',['parent','group','reused','foreign','unknown_handle','guardian','wrong_handle_pid'])
def test_unverified_zombie_or_reused_pid_never_adopted(tmp_path,monkeypatch,change):
    spec,g,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch,
        ppid=999 if change=='parent' else 501,group='/outside' if change=='group' else None)
    if change=='reused':table[w.pid]=replace(w,start_ticks=9999)
    if change=='foreign':table[w.pid]=replace(w,uid=1008)
    if change=='unknown_handle':monkeypatch.setattr(guard,'_OWNED_MAIN_POPEN',None)
    if change=='guardian':context['guardian']=replace(g,start_ticks=9999)
    if change=='wrong_handle_pid':worker.pid=999
    with pytest.raises(ValueError):guard.reconcile_retired_member(w.pid,spec,g.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert calls==[] and context['events']==[]


def test_wait_does_not_suffice_when_proc_still_present(tmp_path,monkeypatch):
    spec,g,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch,retire_after_wait=False)
    with pytest.raises(ValueError,match='still_live'):
        guard.reconcile_retired_member(w.pid,spec,g.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert calls==[0] and context['events'][0]['post_reap_proc_absence_checks']==0


def test_wait_timeout_or_permission_is_fatal_not_retirement(tmp_path,monkeypatch):
    spec,g,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch)
    def timeout(**kwargs):raise guard.subprocess.TimeoutExpired('own-fixed',0)
    worker.wait=timeout
    with pytest.raises(ValueError,match='wait_not_complete'):
        guard.reconcile_retired_member(w.pid,spec,g.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert context['events']==[]
    worker.wait=lambda **k:(_ for _ in ()).throw(PermissionError('blocked'))
    with pytest.raises(PermissionError):guard.reconcile_retired_member(w.pid,spec,g.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert context['events']==[]


def test_snapshot_to_known_main_exit_rebuilds_all_controls_after_reap(tmp_path,monkeypatch):
    spec,g,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch)
    (path/'cgroup.procs').write_text('501\n577\n')
    def identities(pid,**kwargs):
        if pid==577:
            (path/'cgroup.procs').write_text('501\n')
            raise FileNotFoundError('zombie has no cwd')
        return identity(pid,**kwargs)
    monkeypatch.setattr(guard,'read_identity',identities)
    result=guard.read_cgroup_evidence(spec,cgroup_root=cg,proc_root=proc)
    assert calls==[0] and result.members==(g.pid,) and len(result.retired_members)==1
    assert result.memory_max_bytes==8*guard.GIB and result.memory_swap_max_bytes==0 and result.nice_values==((501,19),)


def test_context_and_events_retained_before_final_clear():
    tree=ast.parse(Path(guard.__file__).read_text(encoding='utf-8'))
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_guardian');source=ast.unparse(node)
    assert source.index('owned[identity.pid] = identity')<source.index("_OWNED_MAIN_POPEN = {'worker': worker")
    assert source.index("receipt['main_popen_reap_events']")<source.rindex('_OWNED_MAIN_POPEN = None')


@pytest.mark.parametrize('stage',['first_key','identity','affinity','nice','after_controls_key'])
def test_original_disappearance_proof_regressions_still_hold(tmp_path,monkeypatch,stage):
    monkeypatch.setattr(retired,'guard',guard)
    retired.test_vanished_child_requires_two_positive_absences_then_full_control_recheck(tmp_path,monkeypatch,stage)


@pytest.mark.parametrize('name',[
    'test_foreign_uid_does_not_read_foreign_cwd',
    'test_unknown_first_key_retired_then_reappearing_pid_is_fatal',
    'test_second_guardian_identity_read_retirement_rebuilds_remaining_control',
    'test_retries_and_elapsed_rescan_are_bounded',
    'test_second_read_omitted_live_member_cannot_disappear_from_ownership_review',
    'test_actual_guardian_validates_delayed_fresh_controls_with_postread_clock',
])
def test_original_bounded_capture_and_freshness_regressions(tmp_path,monkeypatch,name):
    monkeypatch.setattr(retired,'guard',guard)
    getattr(retired,name)(tmp_path,monkeypatch)


@pytest.mark.parametrize('b_retired',[True,False])
def test_omitted_unprocessed_member_requires_its_own_positive_proof(tmp_path,monkeypatch,b_retired):
    monkeypatch.setattr(retired,'guard',guard)
    retired.test_unprocessed_snapshot_member_omitted_after_another_retires_is_individually_proven(tmp_path,monkeypatch,b_retired)
