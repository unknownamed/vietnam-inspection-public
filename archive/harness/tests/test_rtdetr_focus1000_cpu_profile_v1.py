"""New header/wiring contract only; no weights, Torch, inference or OS jobs."""
from copy import deepcopy
import inspect,sys
import pytest

def test_fullstate1000_headers_are_truthful_and_frozen_CPU_functions_are_unpatched():
    torch_before='torch' in sys.modules
    from mnc_harness.adapters import rtdetr_focus1000_cpu_v1 as p
    assert ('torch' in sys.modules)==torch_before
    metadata={'run_id':'00000000-0000-4000-8000-2729a13e9cc3','worker_sha256':'a'*64,'plan_sha256':'b'*64,
        'training_trajectory_id':'00000000-0000-4000-8000-413a95ef7bb8','initial_checkpoint_sha256':'c'*64,
        'inherited_GPU_updates':600,'inherited_CPU_updates':3600}
    value={**metadata,'state':'intermediate','completed_updates':1000,'next_cursor':1000,'phase_cursor':400,
        'model':{'explicit_fixture_only':'no tensor or model'},'optimizer':{'preserved':'fixture'},'python_rng':('preserved',)}
    before=deepcopy(value)
    assert p.validate_checkpoint_payload(value,metadata) is value['model'] and value==before
    for key,bad in (('state','complete'),('completed_updates',3600),('next_cursor',999),('phase_cursor',False),
                    ('worker_sha256','x'*64),('inherited_GPU_updates',1000),('model',{})):
        with pytest.raises(ValueError):p.validate_checkpoint_payload({**value,key:bad},metadata)
    assert p.run.__code__ is p.worker.run.__code__
    assert p.RtdetrAdapter.predict.__code__ is p.baseline.RtdetrAdapter.predict.__code__
    call_contract=lambda f:[(name,v.kind,v.default) for name,v in inspect.signature(f).parameters.items()]
    assert call_contract(p.RtdetrAdapter.predict)==call_contract(p.baseline.RtdetrAdapter.predict)
    assert p.run.__globals__['verify_assets'] is p.verify_assets
    assert p.run.__globals__['validate_checkpoint_payload'] is p.validate_checkpoint_payload
    assert p.worker.run.__globals__['verify_assets'] is p.baseline.verify_assets
    assert p.worker.run.__globals__['validate_checkpoint_payload'] is p.worker.validate_checkpoint_payload
