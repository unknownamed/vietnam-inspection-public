"""Reader-only repairs; actual retained JSON, no SSH/ML/job control."""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_audit_reader as reader

PROJECT = Path(__file__).parents[1]


def wrapper():
    path = PROJECT/reader.WRAPPER_PATH
    spec = importlib.util.spec_from_file_location('_test_reviewed_audited_train', path)
    value = importlib.util.module_from_spec(spec);sys.modules[spec.name] = value
    spec.loader.exec_module(value)
    return value


@pytest.fixture
def prepared(tmp_path):
    w = wrapper();path = tmp_path/'profile.json'
    raw = reader.canonical(reader.profile_value(PROJECT));path.write_bytes(raw)
    core, auditor, profile = w.prepare(path, reader.digest(raw))
    return w, core, auditor, profile, path, reader.digest(raw)


def test_default_inert_and_missing_profile_closed(monkeypatch, capsys):
    w = wrapper()
    monkeypatch.setattr(w, 'prepare', lambda *a: pytest.fail('inert must not load sources'))
    assert w.main([]) == 0
    assert json.loads(capsys.readouterr().out)['execution_attempted'] is False
    w = wrapper()
    assert w.main(['--execute']) == 2
    assert json.loads(capsys.readouterr().out)['state'] == 'audit_reader_profile_not_ready'


def test_only_declared_ast_and_script_repairs(prepared):
    w, core, auditor, profile, path, sha = prepared
    assert reader.digest(core.POST_AUDIT.encode()) == reader.PATCHED_POST_AUDIT_SHA256
    assert core.GUARD_SHA == 'ca1b7c9a2cbb077a5948c2f0f9348ca0b9f41ee3bf519e3564e3a79c71b6885a'
    assert Path(core.__file__) == PROJECT/reader.CORE_PATH
    original = reader.read_pin(PROJECT/reader.CORE_PATH, reader.CORE_SHA256)
    function = reader.patched_successor_function(original)
    assert function.count('canonical_bytes(json.loads(original))!=canonical_bytes(report)') == 1
    assert 'receipt[\'original_report_sha256\']!=hashlib.sha256(original).hexdigest()' in function
    assert profile['normal_reader_failure_recovery_connected'] is False
    with pytest.raises(ValueError, match='original_script_changed'):
        reader.patch_post_audit(core.POST_AUDIT)
    with pytest.raises(ValueError, match='core_changed'):
        reader.patched_successor_function(original+b'\n')


@pytest.mark.parametrize('field', ['changes', 'core', 'auditor', 'wrapper', 'normal_reader_failure_recovery_connected'])
def test_profile_mutations_reject(prepared, field):
    w, core, auditor, profile, path, sha = prepared
    changed = deepcopy(profile);changed[field] = None
    raw = reader.canonical(changed);path.write_bytes(raw)
    with pytest.raises(ValueError, match='profile_changed'):
        reader.validate_profile(PROJECT, path, reader.digest(raw))


def test_profile_tamper_blocks_reserve_before_journal_write(prepared, tmp_path):
    w, core, auditor, profile, path, sha = prepared
    core.QA = tmp_path/'qa';path.write_bytes(path.read_bytes()+b' ')
    ledger = core.RunLedger('a'*64)
    with pytest.raises(ValueError, match='source_changed'):
        ledger.reserve('00000000-0000-4000-8000-ccb53dc7afe6', 2)
    assert not ledger.path.exists()


def test_profile_boolean_as_number_and_report_profile_mutations_reject(prepared):
    w,core,auditor,profile,path,sha=prepared
    changed=deepcopy(profile);changed['normal_reader_failure_recovery_connected']=0
    raw=reader.canonical(changed);path.write_bytes(raw)
    with pytest.raises(ValueError,match='profile_changed'):
        auditor.validate_profile(PROJECT,path,reader.digest(raw))
    expected=auditor.report_profile(profile,path,sha)
    wrong=deepcopy(expected);wrong['normal_reader_failure_recovery_connected']=0
    with pytest.raises(ValueError,match='report_profile_missing_or_changed'):
        auditor.validate_report_profile({'audit_reader_profile':wrong},expected)


def test_classification_profile_failure_retains_already_saved_basic_cleanup(prepared,tmp_path):
    w,core,auditor,profile,path,sha=prepared;core.QA=tmp_path/'qa';core.QA.mkdir()
    job='00000000-0000-4000-8000-ccb53dc7afe6';target=core.QA/(job+'.json')
    report={'job_id':job,'state':'created_not_connected'};core.cuda.save_report(target,report)
    report.update(state='running_owned_training_chunk',cleanup_verified=True,basic_post_exit_audit={'explicit_cleanup_fixture':True})
    core.cuda.save_report(target,report);before=target.read_bytes();path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='source_changed'):
        core.classify_chunk(report,None,None)
    assert target.read_bytes()==before
    assert json.loads(before)['cleanup_verified'] is True


def test_qualified_pointer_publication_still_passes_same_strict_profile_gate(prepared):
    w,core,auditor,profile,path,sha=prepared
    with pytest.raises(ValueError,match='report_profile_missing_or_changed'):
        core.publish_qualified_checkpoint({'job_id':'00000000-0000-4000-8000-ccb53dc7afe6'},None,None,None)


def test_active_gpu_or_cpu_never_adopted(prepared, tmp_path):
    w, core, auditor, profile, path, sha = prepared
    core.QA = tmp_path/'qa'
    for active in ('active_job_id', 'active_protected_job_id'):
        ledger = core.RunLedger('a'*64);ledger.path.parent.mkdir(parents=True, exist_ok=True)
        value = {'schema_version':1,'training_run_id':'00000000-0000-4000-8000-9b15371571e9',
            'identity_sha256':'a'*64,'attempts':[],active:'00000000-0000-4000-8000-76862a15ac4e'}
        raw=reader.canonical(value);ledger.path.write_bytes(raw)
        with pytest.raises(ValueError, match='existing_resource_requires_owner_handoff'):
            with ledger:pytest.fail('no adoption')
        assert ledger.path.read_bytes() == raw and ledger.stream is None


def test_new_report_profile_pinned_old_report_never_overwritten(prepared, tmp_path):
    w, core, auditor, profile, path, sha = prepared
    core.QA=tmp_path/'qa';core.QA.mkdir()
    job='00000000-0000-4000-8000-ccb53dc7afe6';target=core.QA/(job+'.json')
    report={'job_id':job,'state':'created_not_connected'}
    core.cuda.save_report(target, report)
    assert reader.validate_report_profile(json.loads(target.read_bytes()), auditor.report_profile(profile,path,sha))
    # A fresh wrapper has no authority to rewrite this retained UUID.
    another, _, _ = w.prepare(path, sha);another.QA=core.QA
    before=target.read_bytes()
    with pytest.raises(ValueError, match='historical_report_write_forbidden'):
        another.cuda.save_report(target, report)
    assert target.read_bytes() == before


def test_snapshot_covers_actual_wrapper_auditor_and_profile(prepared, tmp_path):
    w, core, auditor, profile, path, sha = prepared
    destination=tmp_path/'snapshot';destination.mkdir()
    pins, retained=core.retain_source_snapshot([PROJECT/reader.CORE_PATH],destination)
    for source in (PROJECT/reader.CORE_PATH,PROJECT/reader.WRAPPER_PATH,PROJECT/reader.AUDITOR_PATH,path):
        assert pins[str(source)] == reader.digest(source.read_bytes())
        assert Path(retained[str(source)]).read_bytes() == source.read_bytes()


def actual_successor(core):
    """Read SQLite in mode=ro; use only retained immutable proof records."""
    core.load_fit_parent();workflow, module, contract, cpu = core.yield_modules()
    identity='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
    snapshot=PROJECT/'qa-output/dfine-audit-reader-fixtures/yield-before-audited.sqlite3'
    assert reader.digest(snapshot.read_bytes())=='473fb02f71035ca27fbee24cd87dd71cfdae205de97bc6043affbd8694d13729'
    with sqlite3.connect(snapshot.as_uri()+'?mode=ro', uri=True) as db:
        value=json.loads(db.execute('SELECT value FROM yields WHERE job_id=?',('00000000-0000-4000-8000-76862a15ac4e',)).fetchone()[0])
    assert value['state']=='successor_intent_reserved'
    registration=core.yield_registration();registration_raw=reader.canonical(registration)
    registration_path=core.QA/'source-registrations'/(reader.digest(registration_raw)+'.json')
    pin=workflow.EvidencePin(registration_path,reader.digest(registration_raw))
    raw=workflow.EvidencePin(Path(value['recovery']['path']),value['recovery']['sha256']).read(4*1024**2)
    cpu_report=json.loads(raw)
    receipt=contract.validate_cpu_report(cpu_report,guard=cpu,source_registration=registration,
        expected_helper_sha256=core.YIELD_HELPER_SHA,expected_contract_sha256=core.YIELD_CONTRACT_SHA,
        expected_parent_sha256=core.YIELD_PARENT_SHA)
    value['successor_intent']={'job_id':value['successor_job_id'],'cpu_report':value['recovery'],
        'cpu_receipt':{'path':core.ROOT+'/'+cpu_report['job_id']+'/generation-recovery-receipt.json',
            'sha256':cpu_report['post_exit_audit']['generation_recovery_receipt_sha256']},
        'durable_checkpoint':value['durable_checkpoint'],'source_registration_sha256':pin.sha256}
    report=json.loads((core.QA/'00000000-0000-4000-8000-76862a15ac4e.json').read_bytes())
    return value,SimpleNamespace(registration=registration,registration_pin=pin),report,receipt


def test_actual_4cc_tuple_boundary_repaired_without_cpu_replay(prepared):
    w,core,*_=prepared
    status,coordinator,report,receipt=actual_successor(core)
    original=deepcopy(report)
    report['spec']=core.asdict(core.reconstruct_spec(report['spec'],core.guard_module()))
    assert original != report and reader.canonical(original) == reader.canonical(report)
    result=core.verified_yield_successor(status,coordinator,report)
    assert result['receipt']==receipt
    assert result['report']['job_id']=='00000000-0000-4000-8000-f02b42329433'
    assert result['successor_intent']['job_id']==status['successor_job_id']


@pytest.mark.parametrize('field',['training_run_id','job_id','elapsed_wall_seconds'])
def test_actual_origin_mutations_remain_rejected(prepared, field):
    w,core,*_=prepared
    status,coordinator,report,receipt=actual_successor(core)
    report[field]='changed'
    with pytest.raises((ValueError,FileNotFoundError)):
        core.verified_yield_successor(status,coordinator,report)


def test_verified_raw_module_does_not_reread_via_loader(tmp_path):
    path=tmp_path/'inert.py';raw=b'VALUE = 7\n';path.write_bytes(raw)
    value=wrapper().module(path,reader.digest(raw),'_actual_verified_raw_inert')
    path.write_bytes(b'VALUE = 99\n')
    assert value.VALUE == 7
