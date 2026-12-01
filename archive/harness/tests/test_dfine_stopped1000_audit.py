"""The recorded owned-Job birth race only; no model/native/CPU worker calls."""
import ast,builtins,json,runpy
from pathlib import Path
from types import SimpleNamespace
import pytest
PROJECT=Path(__file__).resolve().parents[1]


def guard():return runpy.run_path(str(PROJECT/'profiles/dfine-windows-training-v13/mnc_harness/dfine_windows_parent_guard.py'),run_name='_race_only_guard')


def fixture_guard(monkeypatch,errors):
    ns=guard();raw=json.loads((PROJECT/'qa-output/dfine-windows-training-v12/00000000-0000-4000-8000-d12124827334.json').read_bytes())
    first=raw['parent_guard']['first'];header=first['header'];identities=raw['observed_owned_members'];leader=header['child']
    members=[SimpleNamespace(**row) for row in identities];leader_member=next(m for m in members if m.pid==leader['pid'])
    calls=[];observed=[];emitted=[];now=first['sampled_monotonic']
    def controls(child,current,*args):
        calls.append(tuple(m.pid for m in current))
        if len(calls)<=errors:raise ValueError('dfine_windows_migration_parent_guard_membership_changed_during_controls')
        return {**first['native_controls'],'members':[{**{'pid':m.pid,'owner_sid':m.owner_sid,'process_created_filetime':m.process_created_filetime},
            'cpu_affinity_mask':15,'priority_class_value':16384} for m in current]}
    def observe(child):
        value=tuple([leader_member]) if not observed else tuple(members);observed.append(value);return value
    scope=ns['ParentSampler'].sample.__globals__;monkeypatch.setitem(scope,'native_controls',controls)
    clock=iter([now+i*.01 for i in range(12)])
    sampler=ns['ParentSampler'](object(),SimpleNamespace(host_resources=lambda _:first['host'],check_host=lambda v:v),
        SimpleNamespace(observe_job_members=observe),header,Path(raw['cwd']),lambda p,v:emitted.append(v),clock=lambda:next(clock))
    return SimpleNamespace(ns=ns,sampler=sampler,calls=calls,observed=observed,emitted=emitted,identities=identities,scope=scope)


@pytest.mark.parametrize('races',[1,2])
def test_actual_recorded_member_birth_is_fully_resampled_with_original_clock(monkeypatch,races):
    f=fixture_guard(monkeypatch,races);result=f.sampler.sample()
    assert len(f.calls)==races+1 and len(f.observed)==races+1 and len(f.emitted)==1
    assert len(f.calls[0])==1 and len(f.calls[-1])==2
    assert set(f.sampler.observed_members)=={(r['pid'],r['process_created_filetime']) for r in f.identities}
    assert result['observed_max_gap_seconds']<=5 and result['sample_duration_seconds']>=races*.01
    assert f.sampler.checks==1


def test_three_membership_races_stop_without_publishing_partial_native_controls(monkeypatch):
    f=fixture_guard(monkeypatch,3)
    with pytest.raises(ValueError,match='membership_changed_during_controls'):f.sampler.sample()
    assert len(f.calls)==3 and f.emitted==[] and f.sampler.checks==0


@pytest.mark.parametrize('code',['actual_cpu_controls_changed','owned_member_changed_or_retired','actual_job_limits_changed'])
def test_other_native_errors_stop_immediately(monkeypatch,code):
    f=fixture_guard(monkeypatch,0);calls=[]
    def fail(*a):calls.append(1);raise ValueError('dfine_windows_migration_parent_guard_'+code)
    monkeypatch.setitem(f.scope,'native_controls',fail)
    with pytest.raises(ValueError,match=code):f.sampler.sample()
    assert len(calls)==1 and len(f.observed)==1 and f.emitted==[]


def test_resnapshot_does_not_restart_the_original_five_second_clock(monkeypatch):
    f=fixture_guard(monkeypatch,1);now=f.sampler.clock();times=iter([now,now+5.01]);f.sampler.clock=lambda:next(times)
    with pytest.raises(ValueError,match='actual_sample_read_gap'):f.sampler.sample()
    assert len(f.calls)==1 and f.emitted==[]


def test_only_sampler_reobserves_members_native_control_and_heartbeat_checks_unchanged():
    old=ast.parse((PROJECT/'profiles/dfine-windows-training-v11/mnc_harness/dfine_windows_parent_guard.py').read_bytes())
    new=ast.parse((PROJECT/'profiles/dfine-windows-training-v13/mnc_harness/dfine_windows_parent_guard.py').read_bytes())
    def functions(tree):return {n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,ast.FunctionDef)}
    assert functions(old)==functions(new)
    a=next(n for n in old.body if isinstance(n,ast.ClassDef) and n.name=='ParentSampler')
    b=next(n for n in new.body if isinstance(n,ast.ClassDef) and n.name=='ParentSampler')
    assert [x.name for x,y in zip(a.body,b.body) if ast.dump(x,include_attributes=False)!=ast.dump(y,include_attributes=False)]==['sample']


def test_CPU_contract_import_graph_remains_stdlib_only(monkeypatch):
    original=builtins.__import__
    def deny(name,*a,**kw):
        if any(name==v or name.startswith(v+'.') for v in ('mnc_harness','torch','numpy','torchvision')):pytest.fail('package import: '+name)
        return original(name,*a,**kw)
    monkeypatch.setattr(builtins,'__import__',deny)
    ns=runpy.run_path(str(PROJECT/'mnc_harness/dfine_windows_stopped1000_contract.py'),run_name='_CPU_contract_only')
    assert ns['FIXED_CONTROL_SOURCES']['parent_guard']=='b4b911dffde809130b880266237f54952c2a1ca3d3fea5ff6a2b1908e9c9ce37'
