"""One authorized real metadata lock; no connect/execute/process/ML calls."""
import hashlib
import importlib.util
from pathlib import Path

PROJECT=Path(__file__).resolve().parents[1]


def parent():
    path=PROJECT/'tools/run-lab-gpu-quiescence-cpu-probe-v2.py'
    spec=importlib.util.spec_from_file_location('_quiescence_cpu_bool_successor',path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def test_successor_diff_is_only_explicit_boolean_attempt_gate():
    original=(PROJECT/'tools/run-lab-gpu-quiescence-cpu-probe.py').read_bytes()
    assert hashlib.sha256(original).hexdigest()=='c174074dc999d27e8b9a5f3c4d9a856eb0d3c3d10ccddfc91bd21002a204df71'
    needle=b"ledger.value['training_run_id']==RUN and not has_active(ledger.value) and ledger.value['attempts']"
    assert original.count(needle)==1
    assert (PROJECT/'tools/run-lab-gpu-quiescence-cpu-probe-v2.py').read_bytes()==original.replace(needle,
        b"ledger.value['training_run_id']==RUN and not has_active(ledger.value) and bool(ledger.value['attempts'])")


def test_actual_retained_idle_run_metadata_gate_returns_strict_booleans(monkeypatch):
    p=parent();base,cuda,guard=p.dependencies();before=p.LEDGER.read_bytes()
    lock=p.LEDGER.parent/'controller.lock';lock_before=lock.read_bytes();checks=[];actual=p.require
    def require(value,code):checks.append((type(value),value,code));return actual(value,code)
    monkeypatch.setattr(p,'require',require)
    monkeypatch.setattr(cuda,'connect',lambda:(_ for _ in ()).throw(AssertionError('no network in metadata lock regression')))
    with p.idle_training_lock(base) as retained:
        assert retained==p.LEDGER_SHA==hashlib.sha256(before).hexdigest()
    assert p.LEDGER.read_bytes()==before and lock.read_bytes()==lock_before
    assert checks and all(kind is bool and value is True for kind,value,_ in checks)
    assert any(code=='same_run_active_or_missing' for _,_,code in checks)


def test_successor_default_invocation_is_still_inert(monkeypatch):
    p=parent();monkeypatch.setattr(p,'dependencies',lambda:(_ for _ in ()).throw(AssertionError('default must not inspect/run')))
    assert p.main([])==0
