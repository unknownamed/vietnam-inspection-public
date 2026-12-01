"""Original worker delegation only; never import Torch or execute a model."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest

from test_dfine_operator_contract import requested

PROJECT=Path(__file__).parents[1]


def frontend():
    path=PROJECT/'mnc_harness/adapters/dfine_operator_worker.py'
    spec=importlib.util.spec_from_file_location('_operator_front_fixture',path)
    value=importlib.util.module_from_spec(spec);sys.modules[spec.name]=value;spec.loader.exec_module(value);return value


@pytest.fixture
def prepared(monkeypatch):
    saved={key:value for key,value in sys.modules.items() if key=='mnc_harness' or key.startswith('mnc_harness.')}
    f=frontend();contract=PROJECT/'mnc_harness/dfine_operator_contract.py'
    monkeypatch.setattr(f,'CONTRACT_SHA',hashlib.sha256(contract.read_bytes()).hexdigest())
    monkeypatch.setattr(f,'WORKER_SOURCE',PROJECT/'mnc_harness/adapters/dfine_worker_v5.py')
    monkeypatch.setattr(f,'GEOMETRY_SOURCE',PROJECT/'mnc_harness/dfine_training.py')
    try:
        worker,wire=f.prepare_worker(contract);yield f,worker,wire
    finally:
        for key in list(sys.modules):
            if key=='mnc_harness' or key.startswith('mnc_harness.'):sys.modules.pop(key)
        sys.modules.update(saved)


def test_default_inert_and_unregistered_contract_bytes_rejected(capsys,tmp_path):
    f=frontend();assert f.main([])==0
    assert json.loads(capsys.readouterr().out)['model_imported'] is False
    path=tmp_path/'contract.py';path.write_text('VALUE=1')
    with pytest.raises(ValueError,match='source_changed'):f.prepare_worker(path)


def test_same_a5_prediction_code_and_stricter_operator_role_namespace(prepared,requested):
    f,worker,wire=prepared
    assert hashlib.sha256(f.WORKER_SOURCE.read_bytes()).hexdigest()==f.WORKER_SHA
    assert hashlib.sha256(f.GEOMETRY_SOURCE.read_bytes()).hexdigest()==f.GEOMETRY_SHA
    assert worker.validate_inference_request is wire.validate_operator_request
    assert worker.validate_inference_request(requested)['role']=='OPERATOR_INPUTS_ONLY'
    original_spec=importlib.util.spec_from_file_location('_original_a5_front_fixture',f.WORKER_SOURCE)
    original=importlib.util.module_from_spec(original_spec);original.__package__='mnc_harness.adapters';original_spec.loader.exec_module(original)
    for name in ('predict','_make_model','_configure_fp32_runtime','_published_training_payload','_restore_checkpoint','global_nms','fixed_tiles'):
        assert getattr(worker,name).__code__.co_code==getattr(original,name).__code__.co_code,name
    assert original.validate_inference_request is not worker.validate_inference_request
    with pytest.raises(ValueError):original.validate_inference_request(requested)
    assert not any(name in sys.modules for name in ('torch','torchvision','transformers'))


@pytest.mark.parametrize('mode',['train','fit-probe'])
def test_operator_front_has_no_training_entrypoint(mode):
    with pytest.raises(SystemExit):frontend().main([mode])


def test_own_front_receipt_keeps_original_operator_context_and_unknown_cleanup(prepared,requested,tmp_path,monkeypatch):
    f,worker,wire=prepared;job=requested['operator_context']['job_id'];cwd=tmp_path/job;cwd.mkdir()
    request_raw=wire.canonical(requested);(cwd/'request.json').write_bytes(request_raw)
    monkeypatch.chdir(cwd);monkeypatch.setattr(f,'ROOT',str(tmp_path))
    monkeypatch.setattr(f,'ASSETS_PATH',str(Path(f.ASSETS_PATH)))  # Portable path spelling fixture; production is Linux.
    monkeypatch.setattr(f,'prepare_worker',lambda _: (worker,wire))
    calls=[]
    def inert_predict(args):
        actual=worker.validate_inference_request(json.loads(args.request.read_bytes()))
        calls.append(deepcopy(actual));args.output.write_bytes(b'{"explicit_non_ml_fixture":true}');return 0
    monkeypatch.setattr(worker,'predict',inert_predict)
    assert f.main(['predict','--assets',f.ASSETS_PATH,'--request',str(cwd/'request.json'),
        '--checkpoint',str(cwd/'published.pth'),'--checkpoint-sha256','f'*64,'--output',str(cwd/'predictions.json'),'--device','cuda'])==0
    receipt=json.loads((cwd/'operator-worker-receipt.json').read_bytes())
    assert calls==[requested] and receipt['operator_context']==requested['operator_context']
    assert receipt['role']=='OPERATOR_INPUTS_ONLY' and receipt['request_role_translated'] is False
    assert receipt['cleanup_verified'] is None and receipt['factory_qualified'] is False
    assert receipt['request_sha256']==hashlib.sha256(request_raw).hexdigest()
    assert receipt['result_sha256']==hashlib.sha256((cwd/'predictions.json').read_bytes()).hexdigest()
