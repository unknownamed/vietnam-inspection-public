"""No network/process/model: production metadata admission, with private copies."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT=Path(__file__).resolve().parent.parent


def load():
    path=ROOT/'tools/check-lab-dfine-training-status-v2.py'
    spec=importlib.util.spec_from_file_location('_status_v2_test',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_default_is_inert(monkeypatch,capsys):
    module=load()
    monkeypatch.setattr(module,'prepare',lambda:pytest.fail('dry call must not prepare or connect'))
    assert module.main([])==0
    assert json.loads(capsys.readouterr().out)['ssh_connected'] is False


def test_unpinned_observer_cannot_be_imported(tmp_path):
    module=load();source=tmp_path/'untrusted.py';source.write_text("raise RuntimeError('executed')",encoding='utf-8')
    with pytest.raises(ValueError,match='reviewed_source_changed'):
        module.load_pin(source,'0'*64,'_untrusted_status_fixture')


def test_second_ast_read_rejects_changed_source(monkeypatch):
    module=load();original=Path.read_bytes;reads=0
    def changed(path):
        nonlocal reads
        raw=original(path)
        if path==module.OBSERVER:
            reads+=1
            if reads==2:return raw+b'\n# changed between import and AST extraction\n'
        return raw
    monkeypatch.setattr(Path,'read_bytes',changed)
    with pytest.raises(ValueError,match='dfine_audit_reader_source_changed'):
        module.prepare()


def private_context(tmp_path):
    module=load();observer,train,guard,auditor,profile,wrapper=module.prepare()
    job='00000000-0000-4000-8000-e808b732001c'
    report=json.loads((train.QA/(job+'.json')).read_text(encoding='utf-8'))
    identity=train.training_identity(train.parent_evidence()['fit_evidence'])
    # The fixed active metadata is a test fixture, never a write to the live
    # ledger. Report/checkpoint completion after this test stays irrelevant.
    ledger={'identity_sha256':identity,'active_job_id':job,'state':'active',
        'training_run_id':report['training_run_id'],'reserved_chunk_index':report['chunk_index']}
    # Function globals retain the real read-only migration proof directory;
    # only active report/ledger lookup uses the isolated fixture directory.
    train=SimpleNamespace(**train.__dict__)
    train.QA=tmp_path
    (tmp_path/'runs'/identity).mkdir(parents=True)
    report_path=tmp_path/(job+'.json')
    report_path.write_text(json.dumps(report),encoding='utf-8')
    (tmp_path/'runs'/identity/'run.json').write_text(json.dumps(ledger),encoding='utf-8')
    return module,observer,train,guard,auditor,profile,wrapper,job,report,report_path


def test_current_typed_migration_and_json_binding(tmp_path):
    module,observer,train,guard,auditor,profile,wrapper,job,report,path=private_context(tmp_path)
    context=observer.active_job(job,train,guard)
    auditor.validate_report_profile(context['report'],auditor.report_profile(profile,wrapper.DEFAULT_PROFILE,module.PROFILE_SHA))
    constants=observer.constants(context,train)
    assert constants['small_source_pins'][-1][0].endswith('dfine-transaction-v6/assets.v6.json')
    assert constants['small_source_pins'][-1][1]=='3af4aa8729d8d915492fca9bbf30cd3a75f2dd653ca96b1d88c7b62145883d11'
    assert observer.digest(observer.REMOTE_OBSERVE.encode())


def test_modified_parent_binding_is_not_observed(tmp_path):
    module,observer,train,guard,auditor,profile,wrapper,job,report,path=private_context(tmp_path)
    report['expected_binding']['settings_sha256']='0'*64
    path.write_text(json.dumps(report),encoding='utf-8')
    with pytest.raises(ValueError,match='migration_binding_changed'):
        observer.active_job(job,train,guard)


def test_other_active_uuid_is_not_observed(tmp_path):
    module,observer,train,guard,auditor,profile,wrapper,job,report,path=private_context(tmp_path)
    identity=train.training_identity(train.parent_evidence()['fit_evidence'])
    ledger_path=tmp_path/'runs'/identity/'run.json'
    ledger=json.loads(ledger_path.read_text(encoding='utf-8'));ledger['active_job_id']='00000000-0000-4000-8000-11e594f48195'
    ledger_path.write_text(json.dumps(ledger),encoding='utf-8')
    with pytest.raises(ValueError,match='exact_active_ledger_required'):
        observer.active_job(job,train,guard)
