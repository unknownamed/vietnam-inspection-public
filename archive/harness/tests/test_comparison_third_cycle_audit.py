"""No generated candidate/model import, process start or DB access."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re

import pytest

PROJECT=Path(__file__).resolve().parents[1]
PATH=PROJECT/'tools/verify-comparison-real-third-cycle.py'
spec=importlib.util.spec_from_file_location('third_cycle_audit_test',PATH)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def frozen_artifact_function():
    path=PROJECT/'mnc_harness/candidate_worker.py';raw=path.read_bytes()
    registration=json.loads((PROJECT/'configs/comparison/patchcore512-autonomy-cache-v1.json').read_bytes())
    assert hashlib.sha256(raw).hexdigest()==registration['source_pins']['mnc_harness/candidate_worker.py']
    node=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='_artifact_files')
    ns={'Path':Path,'os':os,'re':re,'CandidateFailure':ValueError,'_path':lambda p:p.resolve(),
        '_hash':lambda p:hashlib.sha256(p.read_bytes()).hexdigest()}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),'<frozen-artifact-contract>','exec'),ns)
    return ns['_artifact_files']


def test_actual_frozen_worker_rejects_third_declared_return(tmp_path):
    for name in ('postprocess.pt','postprocess.json','prerequisite.json'):(tmp_path/name).write_bytes(b'fixture')
    with pytest.raises(ValueError,match='candidate_fit_unregistered_output'):
        frozen_artifact_function()({'checkpoint':'postprocess.pt','provenance':'postprocess.json'},tmp_path)


def test_minimal_new_version_inventory_would_pass_without_training(tmp_path):
    for name in ('postprocess.pt','postprocess.json','prerequisite.json'):(tmp_path/name).write_bytes(b'fixture')
    result=frozen_artifact_function()({'checkpoint':'postprocess.pt','provenance':'postprocess.json','prerequisite':'prerequisite.json'},tmp_path)
    assert len(result)==3


def test_actual_source_syntax_retains_unknown_update_counts():
    raw=(PROJECT/'runtime/comparison-autonomy/patchcore512-v1/experiments/candidates'/m.CANDIDATE/'workspace/src/algorithm.py').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==m.SOURCE_SHA
    result=m.source_facts(raw)
    assert result['actual_optimizer_updates'] is None
    assert result['actual_positive_examples_used'] is None
    assert result['source_intended_original_positive_examples']==43
    assert result['source_proven_artifact_inventory_violation'] is True


@pytest.mark.parametrize('field,value',[('phase','evaluation'),('status','completed'),('cleanup_verified',0),('consumed_tokens',0)])
def test_wrong_terminal_failure_is_not_relabelled(field,value):
    outcome={'cleanup_verified':True,'consumed_tokens':25398,'failure_fingerprint':'candidate_interface_invalid','metrics':None,'report':None,'status':'failed'}
    row={'status':'failed','phase':'training','cleanup_verified':1,'artifact':m.CANDIDATE,'consumed_tokens':25398,'result':json.dumps(outcome)}
    row[field]=value
    with pytest.raises(ValueError):m.failed_outcome(row)


def test_default_inert(monkeypatch,capsys):
    monkeypatch.setattr(m,'verify',lambda:pytest.fail('unexpected audit'))
    assert m.main([])==0
    assert json.loads(capsys.readouterr().out)['state']=='not_verified'
