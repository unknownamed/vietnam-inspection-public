"""Inert typed CPU receipt fixture through the bridge's independent verifier."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest
from mnc_harness import reviewed_lab_bridge_v2 as bridge
from mnc_harness import dfine_generation_recovery as contract
from test_dfine_checkpoint_transaction import store
from test_dfine_generation_recovery import generation,registration,cpu_report,make_cpu_pressure


@pytest.mark.parametrize('kind',['complete','known_pressure','unknown','live','alias','mutated'])
def test_cpu_receipts_are_reverified_not_inferred_from_local_parent_exit(tmp_path,cpu_report,kind):
    t=cpu_report
    if kind=='known_pressure':make_cpu_pressure(t)
    if kind=='unknown':t.report['cleanup_verified']=None
    raw=contract.canonical(t.report);sha=bridge.digest(raw)
    folder=tmp_path/'runs'/bridge.TRAIN_IDENTITY/'resource-yield'/'evidence';folder.mkdir(parents=True)
    path=folder/(sha+'.json');path.write_bytes(raw)
    if kind=='mutated':path.write_bytes(raw+b' ')
    if kind=='alias':
        other=tmp_path/(sha+'.json');other.write_bytes(raw);path=other
    status={'active_protected_job_id':t.report['job_id'] if kind=='live' else None,
        'protected_attempts':[{'path':str(path),'sha256':sha}]}
    verifier=bridge.DfineReceiptVerifier();verifier.train=SimpleNamespace(QA=tmp_path,
        YIELD_HELPER_SHA=t.kwargs['expected_helper_sha256'],YIELD_CONTRACT_SHA=t.kwargs['expected_contract_sha256'],
        YIELD_PARENT_SHA=t.kwargs['expected_parent_sha256'],yield_registration=lambda:t.kwargs['source_registration'],
        yield_modules=lambda:(None,None,contract,t.kwargs['guard']))
    ledger={'resource_yield_workflows':{'explicit_inert_workflow':status}}
    if kind in ('complete','known_pressure'):
        result=verifier._workflow_cleanup(ledger)
        assert len(result)==1 and result[0]['cleanup_verified'] is True
        assert result[0]['elapsed_wall_seconds']==30.
    else:
        with pytest.raises(ValueError):verifier._workflow_cleanup(ledger)
