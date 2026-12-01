"""Path spelling repair only; fake CAS files and immutable actual metadata."""
import ast,hashlib,importlib.util,json,sys
from copy import deepcopy
from pathlib import Path
import pytest
from mnc_harness import dfine_lab_return_pressure_continuation as h,dfine_backend_owner as owner

ROOT=Path(__file__).resolve().parents[1]
OLD='tools/run-lab-dfine-train-return-pressure.py'
NEW='tools/run-lab-dfine-train-return-pressure-v2.py'
REGISTRY='qa-output/dfine-lab-return-pressure-continuation-v1/36927-registry-before-model-path-failure.json'
LEDGER='qa-output/dfine-lab-return-pressure-continuation-v1/36927-closed-two-row-ledger-with-CPU-link.json'

def module(path,name):
    spec=importlib.util.spec_from_file_location(name,ROOT/path);m=importlib.util.module_from_spec(spec)
    sys.modules[name]=m;spec.loader.exec_module(m);return m

@pytest.fixture
def context(tmp_path,monkeypatch):
    old=module('tests/test_dfine_lab_return_pressure_continuation.py','_v2_reused_explicit_fixtures')
    load=old.module
    monkeypatch.setattr(old,'module',lambda path,name:load(NEW if path==OLD else path,name))
    t=old.context.__wrapped__(tmp_path,monkeypatch)
    exact=t.p.PROJECT/h.PRIOR[0];exact.parent.mkdir(parents=True,exist_ok=True)
    exact.write_bytes(h.read(ROOT,h.pair(h.PRIOR)))
    v=json.loads(t.registry.read_bytes());v['latest']['source_report']['path']=str(exact.resolve()).replace('\\','\\\\')
    t.registry.write_bytes(owner.canonical(v));t.old=old
    return t

def test_only_source_comparisons_change_and_frozen_614_unchanged():
    raw=(ROOT/OLD).read_bytes();assert hashlib.sha256(raw).hexdigest()=='614f24da4f946ccd28c6e6c4c94982a149e32aafd2349c7811dccad92bb08eba'
    old=ast.parse(raw);new=ast.parse((ROOT/NEW).read_bytes())
    before={n.name:ast.dump(n,include_attributes=False) for n in old.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    after={n.name:ast.dump(n,include_attributes=False) for n in new.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    assert set(after)-set(before)=={'same_source_report','same_training_tip'}
    assert [k for k in before if before[k]!=after[k]]==['synchronize_owner']

def test_actual_retained_revision14_no_CAS_or_relabelling(monkeypatch):
    p=module(NEW,'_v2_actual_closed_registry_path')
    c=p.prepare();p.unchanged(c)
    raw=h.read(ROOT,{'path':REGISTRY,'sha256':'42fc75786865f989f824962cb4e817f38d6a0d057b16d55ff1321810c03caba3'})
    ledger=h.read(ROOT,{'path':LEDGER,'sha256':'26f09bd55d29cc3a7c7891b978f65552768ce8ecf044e8c919275a305934dc7c'})
    current=owner.validate(json.loads(raw));selected=p.history(c,json.loads(ledger));before=deepcopy(current)
    monkeypatch.setattr(owner,'compare_exchange',lambda *a,**kw:pytest.fail('same800 must never CAS/relabel'))
    observed,pin=p.synchronize_owner(c,current,hashlib.sha256(raw).hexdigest(),selected,owner=owner,access={})
    assert observed is current and current==before and current['revision']==14 and current['active'] is None
    assert current['latest']['source_report']['path']==json.loads(raw)['latest']['source_report']['path']
    assert selected['source_report']==h.pair(h.PRIOR) and current['latest']['updates']==800
    assert (ROOT/REGISTRY).read_bytes()==raw and (ROOT/LEDGER).read_bytes()==ledger

@pytest.mark.parametrize('change',['none','other_path','source_sha','scope','payload','progress','active'])
def test_path_identity_is_not_hash_only_or_progress_only(context,monkeypatch,change):
    t=context;v=json.loads(t.registry.read_bytes());selected=t.p.history(t.c,json.loads(t.live.read_bytes()))
    if change=='other_path':
        other=t.p.PROJECT/'different-report.json';other.write_bytes((t.p.PROJECT/h.PRIOR[0]).read_bytes())
        v['latest']['source_report']['path']=str(other)
    elif change=='source_sha':v['latest']['source_report']['sha256']='a'*64
    elif change=='scope':v['latest']['scope']='other_scope'
    elif change=='payload':v['latest']['payload_sha256']='b'*64
    elif change=='progress':v['latest']['updates']=801
    elif change=='active':v['active']={'unknown':'owner'}
    monkeypatch.setattr(owner,'compare_exchange',lambda *a,**kw:pytest.fail('no CAS for initial800 path comparison'))
    before=deepcopy(v)
    if change=='none':assert t.p.synchronize_owner(t.c,v,'f'*64,selected,owner=owner,access={})==(v,'f'*64)
    else:
        with pytest.raises(ValueError,match='unknown_or_stale_owner_holds'):
            t.p.synchronize_owner(t.c,v,'f'*64,selected,owner=owner,access={})
    assert v==before

@pytest.mark.parametrize('commit_then_lose_response',[False,True])
def test_first_new_report_CAS_response_loss_accepts_legacy_absolute_source(context,monkeypatch,commit_then_lose_response):
    # Existing fixture executes real RunLedger/publisher/8130 CAS only in tmp.
    t=context;t.old.stage(t);real=owner.compare_exchange;failed=[False]
    def exchange(root,pin,value,**kw):
        if value['latest']['updates']==850 and not failed[0]:
            failed[0]=True
            if commit_then_lose_response:real(root,pin,value,**kw)
            raise RuntimeError('explicit_response_loss')
        return real(root,pin,value,**kw)
    monkeypatch.setattr(owner,'compare_exchange',exchange)
    with pytest.raises(RuntimeError,match='explicit_response_loss'):t.p.execute(seconds=3600)
    value=json.loads(t.live.read_bytes());selected=t.p.history(t.c,value)
    access={'expected_sid':'S-1-explicit-fixture','sid_reader':lambda path:'S-1-explicit-fixture'}
    current,pin=owner.read(t.p.PROJECT,**access)
    current,pin=t.p.synchronize_owner(t.c,current,pin,selected,owner=owner,access=access)
    before=t.registry.read_bytes();t.p.synchronize_owner(t.c,current,pin,selected,owner=owner,access=access)
    assert t.registry.read_bytes()==before and current['active'] is None and current['latest']['updates']==850
    assert len(value['attempts'])==3 and len(value['positive_pressure_recoveries'])==1 and len(t.calls)==1
