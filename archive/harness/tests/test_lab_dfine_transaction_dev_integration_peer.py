"""Real parent.make_batch and guard admission, with explicit fake TRAIN only."""
from copy import deepcopy
from dataclasses import asdict
import importlib.util
from pathlib import Path
import sys

import pytest
from mnc_harness import lab_dfine_inference_guard_v4 as guard
import test_lab_dfine_inference_guard_v4 as fixtures

PROJECT=Path(__file__).resolve().parent.parent


def parent():
    path=PROJECT/"tools/run-lab-dfine-dev-v3.py"
    spec=importlib.util.spec_from_file_location("_transaction_dev_actual_make_batch_peer",path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def make_context(monkeypatch):
    m=parent()
    actual={name:getattr(guard,name) for name in ("INFERENCE_PYTHON_SHA256","INFERENCE_DEV_VERIFIER_SHA256","INFERENCE_DEV_UPLOADER_SHA256")}
    f=fixtures.approved.__wrapped__(monkeypatch)
    for name,value in actual.items():monkeypatch.setattr(guard,name,value)
    registration=asdict(fixtures.legacy.runtime());registration["python_sha256"]=m.PYTHON_SHA
    f.post["registration"]=registration
    command=f.train["spec"]["command"];command.update(runtime_registration=registration,python_sha256=m.PYTHON_SHA)
    f.train["post_exit_audit"]["receipt"]["runtime_registration"]=registration
    post_pin=f.put(f.folder.rsplit("/training",1)[0]+"/guardian-runtime-postexit.json",f.post)
    f.train["post_exit_audit"]["receipt"]["training_runtime_postexit"]=post_pin
    f.train["post_exit_audit"]["guardian_runtime_postexit_sha256"]=post_pin["sha256"]
    # Actual retained DEV input-only CPU evidence. This loads no ML or network.
    dev=m.dev_evidence()
    train_plan=m.read(PROJECT/"runtime/dfine-development/lab-stage-v2/transfer-plan.json",4*1024**2)
    trained={"report":f.train,"checkpoint":deepcopy(f.train["durable_checkpoint"]),"binding":f.train["expected_binding"],
        "registration":registration,"gpu_uuid":fixtures.legacy.GPU,"context":{"plan":train_plan}}
    monkeypatch.setattr(m,"GUARD_SHA",m.file_digest(guard.__file__))
    return m,f,{"guard":guard,"trained":trained,"dev":dev}


@pytest.mark.parametrize("index",range(7))
def test_actual_parent_all_fixed_batches_have_complete_guarded_publication_and_input_pins(tmp_path,monkeypatch,index):
    m,f,context=make_context(monkeypatch)
    spec,metadata,uploads=m.make_batch(context,fixtures.legacy.RUN,fixtures.legacy.JOB,index,tmp_path)
    pins=dict(spec.command.readonly_file_pins)
    def read(spec,pin):
        assert pins[pin["path"]]==pin["sha256"]
        row=metadata[pin["path"]];assert row["sha256"]==pin["sha256"]
        return m.read(tmp_path/row["local_name"],expected=pin["sha256"])
    approval=guard.validate_inference_approval(spec,read_json=read)
    assert approval["batch_index"]==index and approval["sample_count"]==25
    assert spec.guardian_path==spec.cwd+"/lab_dfine_inference_guard_v4.py"
    assert spec.guardian_sha256==m.file_digest(guard.__file__)
    assert spec.command.entrypoint==guard.INFERENCE_ENTRYPOINT and spec.command.arguments[0]=="predict"
    assert m.reconstruct_spec(asdict(spec),guard)==spec
    for remote,row in metadata.items():assert m.digest(m.local_bytes(tmp_path/row["local_name"]))==pins[remote]==row["sha256"]
    for name,raw in uploads.items():assert m.digest(raw)==pins[spec.cwd+"/"+name]
    for field in ("receipt","commit","pointer"):
        pin=approval["checkpoint"][field];assert metadata[pin["path"]]["sha256"]==pin["sha256"]
    assert all("/train/" not in path for path in pins)
    assert len([path for path in pins if path.endswith(".image")])==25
    assert not any(name in sys.modules for name in ("torch","torchvision","transformers"))


def test_real_make_batch_related_closure_pins_every_raw_record_and_rejects_cached_mutation(tmp_path,monkeypatch):
    m,f,context=make_context(monkeypatch)
    fixtures.add_published_epoch(f,10)
    context["trained"]["checkpoint"]=deepcopy(f.train["durable_checkpoint"])
    spec,metadata,uploads=m.make_batch(context,fixtures.legacy.RUN,fixtures.legacy.JOB,0,tmp_path)
    def read(spec,pin):return m.read(tmp_path/metadata[pin["path"]]["local_name"],expected=pin["sha256"])
    assert guard.validate_inference_approval(spec,read_json=read)["checkpoint"]["path"]==context["trained"]["checkpoint"]["path"]
    rows=f.train["post_exit_audit"]["checkpoint_related_metadata"]
    assert all(row["path"] in metadata for row in rows)
    target=tmp_path/metadata[rows[0]["path"]]["local_name"]
    target.write_bytes(b"{}")
    with pytest.raises(ValueError):guard.validate_inference_approval(spec,read_json=read)
