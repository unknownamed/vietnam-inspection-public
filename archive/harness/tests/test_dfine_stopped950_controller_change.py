"""Pure controller-delta/claim tests; no worker, model, native API or owner writes."""
import ast,importlib.util
from copy import deepcopy
from pathlib import Path
import pytest

PROJECT=Path(__file__).resolve().parents[1]


def entry():
    spec=importlib.util.spec_from_file_location('_stopped950_metadata_recovery_test',PROJECT/'tools/qualify-dfine-stopped950-controller-change.py')
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def test_exact_retained_delta_is_only_three_provenance_hunks():
    m=entry();before=(PROJECT/m.CAPTURE['path']).read_bytes();after=(PROJECT/m.CHANGED['path']).read_bytes()
    assert m.c.digest(before)==m.OLD_SHA and m.c.digest(after)==m.CHANGED_SHA
    result=m.controller_delta(before,after)
    assert result['AST_only_three_audit_source_provenance_hunks'] is True
    assert result['worker_owner_resource_or_execution_body_changed'] is False
    loaded=m.original_module(before)
    assert loaded.__file__==str(PROJECT/m.ENTRY) and loaded.PARENT[1]=='2b7e12a55d5f19b22d9d313d0a1bec817188cebee4c9c5c0d420af22c4d9a56b'


@pytest.mark.parametrize('damage',['GPU_execution','other_assignment','missing_provenance','provenance_side_effect'])
def test_any_execution_or_additional_delta_is_rejected(damage):
    m=entry();before=(PROJECT/m.CAPTURE['path']).read_bytes();after=(PROJECT/m.CHANGED['path']).read_bytes()
    if damage=='GPU_execution':after=after.replace(b'gpu=False,job_id=job',b'gpu=True,job_id=job')
    elif damage=='other_assignment':after+=b'\nadditional_global_assignment = True\n'
    elif damage=='missing_provenance':after=after.replace(b"'audit_source':context['audit_source']",b"'other_source':context['audit_source']")
    else:after=after.replace(b"'entry':{'path':Path(__file__).resolve().relative_to(PROJECT).as_posix()",b"'entry':{'path':arbitrary_side_effect()")
    with pytest.raises((ValueError,StopIteration)):m.controller_delta(before,after)


@pytest.fixture
def authority(monkeypatch):
    m=entry();pins={'explicit_frozen_dependency':'a'*64,'explicit_executed_controller':m.OLD_SHA}
    signature=m.c.fingerprint({'purpose':'single_stopped950_CPU_audit','source_pins':pins});monkeypatch.setattr(m,'SIGNATURE',signature)
    registry={'revision':28,'selected_backend':'windows_cuda','active':{'attempt_id':m.JOB,'backend':'windows_cuda',
        'parent_source_sha256':m.OLD_SHA,'registration_sha256':signature},'latest':{'updates':800,'payload_sha256':m.c.ORIGIN_PAYLOAD}}
    claim={'signature':signature,'job_id':m.JOB};launch={'entry_sha256':m.OLD_SHA,'model_or_GPU_or_TRAIN_rerun':False,
        'pid':123,'process_created_filetime':999};stage={'parent_guard':{'header':{'parent':{'pid':123,'process_created_filetime':999}}}}
    return m,registry,claim,launch,pins,stage


def test_exact_original_claim_owner_and_launch_tie_to_CPU_parent(authority):
    m,registry,claim,launch,pins,stage=authority
    assert m.source_authority(registry,claim,launch,pins,stage) is None


@pytest.mark.parametrize('damage',['source_pin','claim','parent_source','owner_job','revision','launched_GPU','reused_parent_PID'])
def test_changed_authority_or_controller_identity_never_qualifies(authority,damage):
    m,registry,claim,launch,pins,stage=authority
    if damage=='source_pin':pins['explicit_frozen_dependency']='b'*64
    elif damage=='claim':claim['signature']='9'*64
    elif damage=='parent_source':registry['active']['parent_source_sha256']=m.CHANGED_SHA
    elif damage=='owner_job':registry['active']['attempt_id']='different'
    elif damage=='revision':registry['revision']=29
    elif damage=='launched_GPU':launch['model_or_GPU_or_TRAIN_rerun']=True
    else:stage['parent_guard']['header']['parent']['process_created_filetime']=1000
    with pytest.raises(ValueError):m.source_authority(registry,claim,launch,pins,stage)


def test_default_never_replays_or_writes_anything(monkeypatch,tmp_path):
    m=entry();monkeypatch.setattr(m,'PROJECT',tmp_path);monkeypatch.setattr(m,'qualify',lambda:pytest.fail('closed default'))
    assert m.main([])==0 and list(tmp_path.iterdir())==[]
