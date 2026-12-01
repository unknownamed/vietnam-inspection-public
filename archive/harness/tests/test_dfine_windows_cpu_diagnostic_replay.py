"""Only retained small JSON/source is read; no payload/runtime/model/process."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

SOURCE=Path(__file__).resolve().parents[1]/'tools/verify-dfine-windows-cpu-diagnostic.py'
spec=importlib.util.spec_from_file_location('cpu_diagnostic_replay_peer_test',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


@pytest.fixture
def retained():
    report=json.loads(m.read(m.REPORT,m.REPORT_SHA)[0]);original=json.loads(m.read(m.ORIGINAL,m.ORIGINAL_SHA)[0])
    parent=m.read(m.PARENT,m.PARENT_SHA)[0]
    return report,original,parent


def test_actual_predicate_and_retained_facts(retained):
    report,original,parent=retained
    assert m.completion_predicate(report,parent) is True
    result=m.verify_records(report,original,parent)
    assert result['original_fit_remains_unqualified'] is True and result['original_failure_cause_proven'] is False


@pytest.mark.parametrize('key,value',[('cleanup_verified',False),('remaining_processes',1),('source_pins_unchanged',False),('fit_qualified',True)])
def test_mutated_completion_or_qualification_rejected(retained,key,value):
    report,original,parent=retained;report[key]=value
    with pytest.raises(ValueError):m.verify_records(report,original,parent)


def test_retained_member_inventory_requires_actual_leader(retained):
    report,original,parent=retained;report['observed_owned_members'][1]['pid']+=1
    with pytest.raises(ValueError,match='native_leader_changed'):m.verify_records(report,original,parent)


def test_failed_load_is_not_relabelled_loaded(retained):
    report,original,parent=retained;report['diagnostic-result.json']['value']['load_attempts'][0]['outcome']='failed'
    with pytest.raises(ValueError,match='actual_load_outcome_changed'):m.verify_records(report,original,parent)


def test_actual_loaded_metadata_must_keep_binding(retained):
    report,original,parent=retained;report['diagnostic-result.json']['value']['load_attempts'][0]['state']['binding']={}
    with pytest.raises(ValueError,match='actual_loaded_metadata_changed'):m.verify_records(report,original,parent)


def test_runtime_prepost_mutation_rejected(retained):
    report,original,parent=retained;report['diagnostic-result.json']['value']['runtime_prepost']['after']={}
    with pytest.raises(ValueError):m.verify_records(report,original,parent)


def test_default_inert(monkeypatch,capsys):
    monkeypatch.setattr(m,'verify',lambda:pytest.fail('unexpected replay'))
    assert m.main([])==0
    assert json.loads(capsys.readouterr().out)['state']=='not_verified'
