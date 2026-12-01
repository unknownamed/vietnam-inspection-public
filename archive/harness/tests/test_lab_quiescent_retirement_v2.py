"""Deterministic own-Popen terminal races; fake proc/cgroup, no processes."""
import ast
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
import test_lab_owned_worker_reap_guard as old_fixture
import test_lab_retired_child_guard as retired

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'profiles/dfine-shared-quiescent-v2/mnc_harness/lab_training_guard_v5.py'
spec=importlib.util.spec_from_file_location('_fixture_quiescent_retirement_v2',SOURCE)
g=importlib.util.module_from_spec(spec);sys.modules[spec.name]=g;spec.loader.exec_module(g)


def fixture(tmp_path,monkeypatch,**kwargs):
    monkeypatch.setattr(old_fixture,'guard',g);monkeypatch.setattr(retired,'guard',g)
    return old_fixture.fixture(tmp_path,monkeypatch,**kwargs)


def test_known_main_zombie_can_be_reaped_while_still_listed_then_needs_two_absences(tmp_path,monkeypatch):
    spec,guardian,worker_id,table,path,proc,cg,*rest=fixture(tmp_path,monkeypatch)
    worker,calls,context=rest[-3:];(path/'cgroup.procs').write_text('501\n577\n')
    fact=g.reconcile_retired_member(worker_id.pid,spec,guardian.cgroup,expected_key=worker_id.key,cgroup_root=cg,proc_root=proc)
    assert calls==[0] and worker.returncode==23
    assert fact['identity_key']==list(worker_id.key) and fact['proc_absence_checks']==fact['fresh_cgroup_absence_checks']==2
    assert context['events'][0]['post_reap_cgroup_absence_checks']==2
    assert context['events'][0]['signals_sent'] is False and context['events'][0]['candidate_accepted_while_present'] is False


def test_full_control_capture_known_main_eof_and_still_listed_zombie_rebuilds_every_control(tmp_path,monkeypatch):
    spec,guardian,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch)
    (path/'cgroup.procs').write_text('501\n577\n')
    def missing_cwd(pid,**kwargs):
        if pid==w.pid:raise FileNotFoundError('explicit known zombie cwd already gone')
        return identity(pid,**kwargs)
    monkeypatch.setattr(g,'read_identity',missing_cwd)
    observed=g.read_cgroup_evidence(spec,cgroup_root=cg,proc_root=proc)
    assert calls==[0] and observed.members==(guardian.pid,)
    assert observed.memory_max_bytes==8*g.GIB and observed.memory_swap_max_bytes==0
    assert observed.nice_values==((guardian.pid,19),) and observed.cpu_affinities==((guardian.pid,(0,1,2,3)),)
    assert len(observed.retired_members)==1 and observed.retired_members[0]['proc_absence_checks']==2


def test_absent_known_main_and_transient_stale_cgroup_is_reobserved_never_accepted_listed(tmp_path,monkeypatch):
    values=fixture(tmp_path,monkeypatch);spec,guardian,w,table,path,proc,cg,identity,key,retire,worker,calls,context=values
    # Exact registered Popen completes; cgroup text deliberately remains stale
    # until the second bounded observation, emulating the kernel-read seam.
    for file in (proc/str(w.pid)).iterdir():file.unlink()
    retire();(path/'cgroup.procs').write_text('501\n577\n')
    def wait(*,timeout):calls.append(timeout);worker.returncode=23;return 23
    worker.wait=wait
    now=[0.];sleeps=[]
    monkeypatch.setattr(g.time,'monotonic',lambda:now[0])
    def sleep(seconds):
        sleeps.append(seconds);now[0]+=seconds
        if len(sleeps)==2:(path/'cgroup.procs').write_text('501\n')
    monkeypatch.setattr(g.time,'sleep',sleep)
    fact=g.reconcile_retired_member(w.pid,spec,guardian.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert calls==[0] and sleeps==[.01,.01] and fact['fresh_cgroup_absence_checks']==2
    event=context['events'][0]
    assert event['observed_proc_state']=='absent' and event['stale_membership_rechecks']==2
    assert event['retirement_observation_elapsed_seconds']==.02 and event['post_reap_proc_absence_checks']==2


def test_persistent_stale_membership_stays_failure_with_bounded_candidate_diagnostic(tmp_path,monkeypatch):
    spec,guardian,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch)
    for file in (proc/str(w.pid)).iterdir():file.unlink()
    retire();(path/'cgroup.procs').write_text('501\n577\n');now=[0.]
    def wait(*,timeout):calls.append(timeout);worker.returncode=23;return 23
    worker.wait=wait
    monkeypatch.setattr(g.time,'monotonic',lambda:now[0]);monkeypatch.setattr(g.time,'sleep',lambda seconds:now.__setitem__(0,now[0]+seconds))
    with pytest.raises(ValueError,match='still_in_owned_cgroup') as failure:
        g.reconcile_retired_member(w.pid,spec,guardian.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    fact=g.bounded_diagnostic(failure.value,'kernel')['retirement_candidate']
    assert fact['pid']==577 and fact['known_popen_wait_complete'] is True and fact['proc_absent'] is True
    assert fact['stale_membership_rechecks']==4 and now[0]==.04
    assert context['events'][0]['post_reap_proc_absence_checks']==0


@pytest.mark.parametrize('change',['unknown_handle','live','reused','permission','wrong_guardian'])
def test_no_unknown_live_reused_or_permission_candidate_is_retired(tmp_path,monkeypatch,change):
    spec,guardian,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch,state='S' if change=='live' else 'Z')
    (path/'cgroup.procs').write_text('501\n577\n')
    if change=='unknown_handle':monkeypatch.setattr(g,'_OWNED_MAIN_POPEN',None)
    elif change=='reused':table[w.pid]=replace(w,start_ticks=999)
    elif change=='permission':monkeypatch.setattr(g,'read_process_key',lambda *a,**kw:(_ for _ in ()).throw(PermissionError('explicit fixture')))
    elif change=='wrong_guardian':context['guardian']=replace(guardian,start_ticks=999)
    with pytest.raises((ValueError,PermissionError)):
        g.reconcile_retired_member(w.pid,spec,guardian.cgroup,expected_key=w.key,cgroup_root=cg,proc_root=proc)
    assert calls==[] and context['events']==[]


def test_absent_unknown_pid_still_listed_never_gets_known_handle_retry(tmp_path,monkeypatch):
    spec,guardian,w,table,path,proc,cg,identity,key,retire,worker,calls,context=fixture(tmp_path,monkeypatch)
    for file in (proc/str(w.pid)).iterdir():file.unlink()
    retire();(path/'cgroup.procs').write_text('501\n577\n');monkeypatch.setattr(g,'_OWNED_MAIN_POPEN',None)
    sleeps=[];monkeypatch.setattr(g.time,'sleep',sleeps.append)
    with pytest.raises(ValueError,match='still_in_owned_cgroup'):
        g.reconcile_retired_member(w.pid,spec,guardian.cgroup,expected_key=None,cgroup_root=cg,proc_root=proc)
    assert calls==[] and sleeps==[]


def test_owned_stop_disappearance_repolls_exact_handle_and_never_signals():
    w=SimpleNamespace(pid=577);polls=iter((None,0));waits=[];signals=[]
    w.poll=lambda:next(polls);w.wait=lambda *,timeout:waits.append(timeout)
    identity=g.ProcessIdentity(pid=577,uid=1015,start_ticks=4001,pgid=577,cwd='/own',cgroup='/owncg')
    with_identity=lambda pid:(_ for _ in ()).throw(FileNotFoundError('explicit exited child'))
    g._stop_owned(w,identity,SimpleNamespace(own_uid=1015,cwd='/own'),'/owncg',identity_reader=with_identity,sender=lambda *a:signals.append(a))
    assert waits==[1] and signals==[]


def test_owned_stop_exit_between_term_and_kill_is_waited_without_kill():
    identity=g.ProcessIdentity(pid=577,uid=1015,start_ticks=4001,pgid=577,cwd='/own',cgroup='/owncg')
    w=SimpleNamespace(pid=577);polls=iter((None,None,None,0));waits=[];signals=[];reads=[identity]
    w.poll=lambda:next(polls);w.wait=lambda *,timeout:waits.append(timeout)
    def reader(pid):
        if reads:return reads.pop()
        raise FileNotFoundError('known worker exited after term')
    times=iter((0.,1.))
    g._stop_owned(w,identity,SimpleNamespace(own_uid=1015,cwd='/own'),'/owncg',identity_reader=reader,
        sender=lambda *args:signals.append(args),clock=lambda:next(times),sleeper=lambda seconds:None)
    assert signals==[(identity.pgid,g.signal.SIGTERM)] and waits==[1]


@pytest.mark.parametrize('error',[PermissionError('denied'),ValueError('identity changed')])
def test_stop_permission_or_identity_uncertainty_is_never_an_exited_child(error):
    w=SimpleNamespace(pid=577,poll=lambda:None,wait=lambda **kw:pytest.fail('unknown child cannot be waited by this seam'))
    identity=g.ProcessIdentity(pid=577,uid=1015,start_ticks=4001,pgid=577,cwd='/own',cgroup='/owncg')
    signals=[]
    with pytest.raises(type(error)):
        g._stop_owned(w,identity,SimpleNamespace(own_uid=1015,cwd='/own'),'/owncg',identity_reader=lambda pid:(_ for _ in ()).throw(error),sender=lambda *a:signals.append(a))
    assert signals==[]


def test_only_terminal_capture_stop_and_bounded_diagnostic_functions_changed():
    def defs(path):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(path.read_bytes()).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    old=defs(ROOT/'profiles/dfine-shared-quiescent-v1/mnc_harness/lab_training_guard_v5.py');new=defs(SOURCE)
    assert {k for k in old if old[k]!=new[k]}=={'reconcile_retired_member','_stop_owned','run_guardian','bounded_diagnostic'}
    assert set(new)-set(old)=={'complete_exact_absent_main_popen'}
    for name in ('GuardPolicy','pressure_reasons','TrainingAuditMonitor','verify_linux_runtime','claim_training_chunk',
        'finalize_cleanup','_quiescence_modules','_quiescence_completion','_quiescence_completed_observation','_run_reviewed_payload'):
        assert old[name]==new[name]
