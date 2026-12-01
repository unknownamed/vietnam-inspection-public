"""Explicit fake proc/kernel/lease/resources. No native processes or GPU."""
import ast
from dataclasses import replace
import errno
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import pytest
import test_lab_owned_worker_reap_guard as prior
import test_lab_retired_child_guard as retired

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'profiles/dfine-shared-quiescent-v4/mnc_harness/lab_training_guard_v5.py'

def module():
    spec=importlib.util.spec_from_file_location('_g4_fake_terminal_guard',SOURCE)
    g=importlib.util.module_from_spec(spec);sys.modules[spec.name]=g;spec.loader.exec_module(g);return g

@pytest.fixture
def pending(tmp_path,monkeypatch):
    g=module();monkeypatch.setattr(prior,'guard',g);monkeypatch.setattr(retired,'guard',g)
    spec,guardian,w,table,path,proc,cg,identity,key,retire,worker,calls,registration=prior.fixture(tmp_path,monkeypatch,state='R')
    w=replace(w,pgid=w.pid);table[w.pid]=w;registration['identity']=w
    (path/'cgroup.procs').write_text('501\n577\n')
    clock=SimpleNamespace(now=100.);monkeypatch.setattr(g.time,'monotonic',lambda:clock.now)
    monkeypatch.setattr(g.time,'sleep',lambda n:setattr(clock,'now',clock.now+n))
    def missing(path):raise FileNotFoundError(errno.ENOENT,'explicit fake missing cwd')
    monkeypatch.setattr(g.os,'readlink',missing)
    samples=[]
    def sample(pid,key,group,proc_root,cgroup_root):
        control=g.read_cgroup_evidence(spec,cgroup_root=cgroup_root,proc_root=proc_root,_terminal_pending=key)
        assert not g._control_reasons(control,spec.policy,now=clock.now,expected_unit=spec.unit,expected_main_pid=guardian.pid)
        assert all(v.pid!=w.pid for v in control.member_identities) # no fabricated current cwd
        row={'sampled_monotonic':clock.now,'actual_gap_seconds':.02,'control_readback_sha256':control.readback_sha256,
            'control_members':list(control.members),'other_live_member_keys':[list(v.key) for v in control.member_identities],
            'current_main_cwd_verified':False,'host_and_kernel_protection_verified':True,'selected_gpu_protection_checked':False}
        samples.append(row);return row
    context={'spec':spec,'identity':w,'worker':worker,'guardian':guardian,'completion':lambda:True,'sample':sample,'events':[],
        'deadline':145.}
    monkeypatch.setattr(g,'_TERMINAL_PENDING_CONTEXT',context)
    original=worker.wait
    def wait(*,timeout):
        if len(samples)<3:calls.append(timeout);raise g.subprocess.TimeoutExpired('explicit own handle',timeout)
        return original(timeout=timeout)
    worker.wait=wait
    return SimpleNamespace(g=g,spec=spec,guardian=guardian,w=w,table=table,path=path,proc=proc,cg=cg,worker=worker,
        calls=calls,context=context,registration=registration,clock=clock,samples=samples,identity=identity,retire=retire)

@pytest.mark.parametrize('state',['R','Z'])
def test_r_cwd_enoent_is_pending_only_until_actual_reap_and_two_absences(pending,state):
    f=pending;g=f.g
    file=f.proc/'577'/'stat';file.write_text(file.read_text().replace(' R ',' '+state+' '))
    fact=g.reconcile_retired_member(f.w.pid,f.spec,f.guardian.cgroup,expected_key=f.w.key,cgroup_root=f.cg,proc_root=f.proc)
    assert len(f.samples)==3 and f.calls==[0]*(4 if state=='R' else 5) and f.worker.returncode==23
    assert fact['proc_absence_checks']==fact['fresh_cgroup_absence_checks']==2
    event=f.context['events'][0]
    assert event['state']=='natural_exit_and_two_absences_verified' and event['current_directory_verified'] is False
    assert event['initial_structural_observation']['proc_state']==state
    assert event['initial_structural_observation']['accepted_as_retired'] is False
    reap=f.registration['events'][0]
    assert reap['post_reap_proc_absence_checks']==reap['post_reap_cgroup_absence_checks']==2
    assert reap['candidate_accepted_while_present'] is reap['signals_sent'] is False

def test_timeout_is_global_two_seconds_and_never_retires_or_adds_signals(pending):
    f=pending
    f.worker.wait=lambda **kw:(_ for _ in ()).throw(f.g.subprocess.TimeoutExpired('own',0))
    with pytest.raises(ValueError,match='natural_exit_timeout'):
        f.g.complete_terminal_pending_main(f.w.pid,f.spec,f.guardian.cgroup,f.guardian,expected_key=f.w.key,cgroup_root=f.cg,proc_root=f.proc)
    deadline=f.context['pending_deadline'];assert deadline==102. and f.registration['events']==[]
    assert all(v.get('wait_completed') is False for v in f.context['events'])
    with pytest.raises(ValueError,match='natural_exit_timeout'):
        f.g.complete_terminal_pending_main(f.w.pid,f.spec,f.guardian.cgroup,f.guardian,expected_key=f.w.key,cgroup_root=f.cg,proc_root=f.proc)
    assert f.context['pending_deadline']==deadline

@pytest.mark.parametrize('change',['missing_marker','wrong_parent','wrong_group','reused','foreign','wrong_registered_spec','wrong_handle','cwd_readable','permission'])
def test_unknown_or_changed_identity_never_uses_natural_wait(pending,monkeypatch,change):
    f=pending;g=f.g
    if change=='missing_marker':f.context['completion']=lambda:False
    elif change=='wrong_parent':
        raw=(f.proc/'577'/'stat').read_text().replace('R 501 577','R 999 577');(f.proc/'577'/'stat').write_text(raw)
    elif change=='wrong_group':(f.proc/'577'/'cgroup').write_text('0::/foreign\n')
    elif change=='reused':f.table[577]=replace(f.w,start_ticks=999)
    elif change=='foreign':f.table[577]=replace(f.w,uid=1008)
    elif change=='wrong_registered_spec':f.registration['spec']=object()
    elif change=='wrong_handle':f.context['worker']=object()
    elif change=='cwd_readable':monkeypatch.setattr(g.os,'readlink',lambda _:f.spec.cwd)
    else:monkeypatch.setattr(g.os,'readlink',lambda _:(_ for _ in ()).throw(PermissionError(errno.EACCES,'explicit denied')))
    with pytest.raises((ValueError,PermissionError)):
        g.complete_terminal_pending_main(577,f.spec,f.guardian.cgroup,f.guardian,expected_key=f.w.key,cgroup_root=f.cg,proc_root=f.proc)
    assert f.calls==[] and f.registration['events']==[]

def test_missing_context_or_nonmain_remains_original_hold(pending,monkeypatch):
    f=pending
    assert f.g.complete_terminal_pending_main(999,f.spec,f.guardian.cgroup,f.guardian,expected_key=(999,1015,4),cgroup_root=f.cg,proc_root=f.proc) is None
    monkeypatch.setattr(f.g,'_TERMINAL_PENDING_CONTEXT',None)
    with pytest.raises(ValueError,match='still_live'):
        f.g.reconcile_retired_member(577,f.spec,f.guardian.cgroup,expected_key=f.w.key,cgroup_root=f.cg,proc_root=f.proc)
    assert not f.calls

@pytest.mark.parametrize('code',['lab_terminal_pending_lease_eof','lab_terminal_pending_resource_or_kernel_pressure','lab_terminal_pending_monitor_stale'])
def test_protection_or_lease_failure_propagates_without_wait_or_retirement(pending,code):
    f=pending;error=ValueError(code)
    f.context['sample']=lambda *a:(_ for _ in ()).throw(error)
    with pytest.raises(ValueError) as caught:
        f.g.complete_terminal_pending_main(577,f.spec,f.guardian.cgroup,f.guardian,expected_key=f.w.key,cgroup_root=f.cg,proc_root=f.proc)
    assert caught.value is error and f.calls==[0] and f.registration['events']==[]

def test_raw_pending_kernel_reader_retains_every_other_full_member(pending):
    f=pending;g=f.g
    control=g.read_cgroup_evidence(f.spec,cgroup_root=f.cg,proc_root=f.proc,_terminal_pending=f.w.key)
    assert control.members==(501,577) and [v.pid for v in control.member_identities]==[501]
    assert control.cpu_affinities==((501,(0,1,2,3)),(577,(0,1,2,3)))
    assert control.memory_max_bytes==8*g.GIB and control.memory_swap_max_bytes==0
    assert control.nice_values==((501,19),(577,19))


def test_changed_definitions_are_exact_and_trace_honestly_declares_behavior_change():
    before=ast.parse((ROOT/'profiles/dfine-shared-quiescent-v3/mnc_harness/lab_training_guard_v5.py').read_text())
    after=ast.parse(SOURCE.read_text())
    defs=lambda t:{n.name:ast.dump(n,include_attributes=False) for n in t.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    old,new=defs(before),defs(after)
    assert {k for k in old if old[k]!=new[k]}=={'read_cgroup_evidence','reconcile_retired_member','_stop_owned','run_guardian','_terminal_trace','_terminal_bounded_diagnostic'}
    for name in ('read_identity','read_owned_member','_control_reasons','pressure_reasons','finalize_cleanup','GuardPolicy','ReviewedCommand','JobSpec'):
        assert old[name]==new[name]
    assert "'operational_algorithm_changed':True" in SOURCE.read_text()
    ast.parse(SOURCE.read_text(),feature_version=(3,10))


@pytest.mark.parametrize('stage',['stat','affinity'])
def test_known_main_departure_during_pending_capture_keeps_key_and_never_recurses(pending,monkeypatch,stage):
    f=pending;g=f.g;original=g.terminal_pending_identity;original_affinity=g.os.sched_getaffinity
    def depart():
        for item in (f.proc/'577').iterdir():item.unlink()
        f.retire();f.worker.returncode=23
    if stage=='stat':
        def identity(pid,*args,**kwargs):
            if pid==577:depart();raise FileNotFoundError(errno.ENOENT,'explicit departure')
            return original(pid,*args,**kwargs)
        monkeypatch.setattr(g,'terminal_pending_identity',identity)
    else:
        def affinity(pid):
            if pid==577:depart();raise ProcessLookupError(errno.ESRCH,'explicit departure')
            return original_affinity(pid)
        monkeypatch.setattr(g.os,'sched_getaffinity',affinity)
    f.worker.wait=lambda **kw:23
    f.context['sampling']=True
    result=g.read_cgroup_evidence(f.spec,cgroup_root=f.cg,proc_root=f.proc,_terminal_pending=f.w.key)
    assert result.members==(501,) and result.retired_members[0]['identity_key']==list(f.w.key)
    assert result.retired_members[0]['proc_absence_checks']==result.retired_members[0]['fresh_cgroup_absence_checks']==2
    assert f.calls==[] and f.samples==[] # raw capture does not recursively run the pending sampler


def test_still_live_reentrant_capture_fails_closed_instead_of_recursive_monitor(pending):
    f=pending;f.context['sampling']=True
    with pytest.raises(ValueError,match='reentrant_live_read_unverified'):
        f.g.complete_terminal_pending_main(f.w.pid,f.spec,f.guardian.cgroup,f.guardian,expected_key=f.w.key,cgroup_root=f.cg,proc_root=f.proc)
    assert f.calls==[] and f.samples==[]


def test_z_wait_not_complete_does_not_bypass_missing_completion_marker(pending):
    f=pending;file=f.proc/'577'/'stat';file.write_text(file.read_text().replace(' R ',' Z '));f.context['completion']=lambda:False
    with pytest.raises(ValueError,match='completed_marker_required'):
        f.g.reconcile_retired_member(577,f.spec,f.guardian.cgroup,expected_key=f.w.key,cgroup_root=f.cg,proc_root=f.proc)
    assert f.calls==[0] and f.samples==[] and f.registration['events']==[]
