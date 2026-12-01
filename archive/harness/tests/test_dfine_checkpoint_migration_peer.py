"""Actual retained metadata through migration main; fake SSH, no ML."""
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import pytest

PROJECT=Path(__file__).resolve().parent.parent
INSPECTION_SHA="ebd6b0b45f2ef04911f4cf838b74516765c30bf6dedf9bf34eaf79f87dc76bd6"
PLAN_SHA="05df838ebb416e1025fecd74fae00fcccb2568b216465a887812715f331d28bc"
FIT_JOB="00000000-0000-4000-8000-f6f4fa38f2ec"


def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec);sys.modules[name]=value;spec.loader.exec_module(value);return value


@pytest.fixture
def prepared(monkeypatch):
    m=module(PROJECT/"tools/run-lab-dfine-checkpoint-migration.py","_migration_peer_main")
    assert m.CONTRACT_SHA==m.sha(m.CONTRACT)=="dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de"
    assert m.HELPER_SHA==m.sha(m.HELPER)=="255b7569218f9b7b5f58443d445152fa178e25fb76f5d8b72941c62a09aab0c8"
    assert m.sha(m.__file__)=="0ffd3cd37a43740c5205b263746cc9d8437fa3840b8eb93b964ee7fe6276d878"
    namespace=m.tools();contract,inspector,dev,inspection,cuda,deps,guardian,tiny,fit,archived=namespace
    context=m.evidence(namespace)
    assert contract.digest(context["inspection_raw"])==INSPECTION_SHA
    assert contract.digest(context["fit_raw"])=="ea4a9da1a8b6b11dc8f05478102d0415ec1b3f18c1df93e1e4489ff7a86e214a"
    assert contract.fingerprint(context["plan"])==PLAN_SHA
    assert context["plan"]["updates"]==63 and context["plan"]["committed_exposures"]==998
    assert contract.parse(context["inspection_raw"])==context["inspection_report"]
    # Original report uses preserved bytes, not a newly serialized body.
    assert contract.canonical(context["inspection_report"])!=context["inspection_raw"]
    assert not any(name in sys.modules for name in ("torch","torchvision","transformers"))
    return m,namespace,context


def test_actual_inspection_raw_pin_and_all_five_transaction_sources_before_import(prepared):
    m,ns,c=prepared;contract=ns[0]
    assert len(contract.TRANSACTION_FILE_PINS)==5
    plan=json.loads((PROJECT/"runtime/dfine-development/transaction-v6/patch-plan.json").read_bytes())
    expected={plan["root"]+"/"+row["relative_path"]:row["sha256"] for row in plan["files"]}
    assert dict(contract.TRANSACTION_FILE_PINS)==expected
    helper=m.HELPER.read_text()
    assert helper.index("verify_transaction_sources(")<helper.index("worker=load_owned(")


@pytest.mark.parametrize("stop",["setup","dispatch"])
def test_real_main_uploads_actual_sources_inputs_and_spec_but_never_dispatches(tmp_path,monkeypatch,prepared,stop):
    m,namespace,context=prepared;contract,inspector,dev,inspection,cuda,deps,guardian,tiny,fit,archived=namespace
    monkeypatch.setattr(m,"QA",tmp_path/"qa");monkeypatch.setattr(m,"tools",lambda:namespace)
    monkeypatch.setattr(m,"evidence",lambda ns:context)
    ledger_before=context["ledger_path"].read_bytes();lock_calls=[]
    @contextmanager
    def lock(identity):
        assert identity==context["identity"];lock_calls.append(identity);yield SimpleNamespace(value=context["ledger"])
    monkeypatch.setattr(archived,"RunLedger",lock)
    uploaded={};closed=[];requests=[];dispatch=[]
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*args):uploaded[self.name]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,path,mode):assert path.startswith(contract.ROOT+"/") and mode==0o700
        def file(self,path,mode):assert mode=="wx";return Sink(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):closed.append("sftp")
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):
            def stopped(**kwargs):dispatch.append(False);raise RuntimeError("explicit fixture stops before guardian dispatch")
            return SimpleNamespace(is_active=lambda:True,open_session=stopped)
        def close(self):closed.append("ssh_fixture")
    preflight=context["inspection_report"]["preflight"]
    def remote(client,source,*args,**kwargs):
        requests.append(source)
        if source==cuda.SETUP:
            if stop=="setup":raise RuntimeError("explicit inert setup failure")
            return {"own_uid":1015,"root":contract.ROOT,"python_sha256":contract.PYTHON_SHA,"python_version":[3,10,12],"isolated":True,"no_site":True}
        if source==cuda.PREFLIGHT:return preflight
        if source==cuda.NO_LAUNCH_AUDIT:return {"explicit_no_launch_fixture":True}
        pytest.fail("No network, guardian, model or deserialization is permitted")
    monkeypatch.setattr(cuda,"connect",lambda:Client());monkeypatch.setattr(cuda,"remote_json",remote)
    monkeypatch.setattr(cuda,"evaluate_no_launch",lambda *a,**k:{"cleanup_verified":True})
    def post(client,spec,cuda,record_basic=None):
        value={"unit_inactive":True,"snapshot":preflight["current"],"explicit_fixture_only":True}
        if record_basic is not None:record_basic(value)
        return value
    monkeypatch.setattr(m,"post_audit",post);monkeypatch.setattr(cuda,"evaluate_cleanup",lambda *a,**k:{"cleanup_verified":True})
    assert m.main(["--execute"])==2
    assert len(lock_calls)==1 and context["ledger_path"].read_bytes()==ledger_before
    report=json.loads(next((tmp_path/"qa").glob("*.json")).read_bytes())
    assert report["state"]=="protected_cpu_checkpoint_migration_failed_or_unverified"
    assert report["ssh_connection_closed"] is True and not (tmp_path/"qa/success.json").exists()
    assert report["training_resume_authorized"] is False
    if stop=="setup":
        assert report["execution_attempted"] is False and dispatch==[] and uploaded=={}
        assert requests==[cuda.SETUP,cuda.NO_LAUNCH_AUDIT] and closed==["ssh_fixture"]
    else:
        spec=report["spec"]
        assert dispatch==[False] and requests==[cuda.SETUP,cuda.PREFLIGHT] and closed==["sftp","ssh_fixture"]
        assert report["execution_attempted"] is True
        assert json.loads(uploaded[spec["cwd"]+"/spec.json"])==spec
        assert uploaded[spec["cwd"]+"/inspection-parent-report.json"]==context["inspection_raw"]
        assert hashlib.sha256(uploaded[spec["cwd"]+"/inspection-parent-report.json"]).hexdigest()==INSPECTION_SHA
        assert hashlib.sha256(uploaded[spec["cwd"]+"/migration-plan.json"]).hexdigest()==PLAN_SHA
        assert hashlib.sha256(uploaded[spec["guardian_path"]]).hexdigest()==spec["guardian_sha256"]==contract.CPU_GUARD_SHA
        assert hashlib.sha256(uploaded[spec["command"]["entrypoint"]]).hexdigest()==spec["command"]["entrypoint_sha256"]
        pins=dict(spec["command"]["readonly_file_pins"])
        for path,sha in pins.items():
            if path.startswith(spec["cwd"]+"/"):assert hashlib.sha256(uploaded[path]).hexdigest()==sha,path
            else:assert dict(contract.TRANSACTION_FILE_PINS)[path]==sha,path
        assert all(pins[path]==sha for path,sha in contract.TRANSACTION_FILE_PINS)
    assert not any(name in sys.modules for name in ("torch","torchvision","transformers"))
