"""Only private metadata copies and inert transport; no network/process/model."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT=Path(__file__).parents[1]
JOB='00000000-0000-4000-8000-45db37dc376a'


def load():
    path=ROOT/'tools/check-lab-dfine-training-status-v3.py'
    spec=importlib.util.spec_from_file_location('_observer_v3_fixture',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def test_default_inert_before_any_profile_or_credentials(monkeypatch,capsys):
    m=load();monkeypatch.setattr(m,'prepare',lambda:pytest.fail('default cannot prepare'))
    assert m.main([])==0 and json.loads(capsys.readouterr().out)['ssh_connected'] is False


def private_context(tmp_path):
    m=load();observer,train,guard,reviewed,profile,wrapper=m.prepare()
    source=train.QA/(JOB+'.json');raw=source.read_bytes();report=json.loads(raw)
    identity=train.training_identity(train.parent_evidence()['fit_evidence'])
    train=SimpleNamespace(**train.__dict__);train.QA=tmp_path/'training'
    report_path=train.QA/(JOB+'.json');report_path.parent.mkdir()
    report_path.write_bytes(raw)
    ledger_path=train.QA/'runs'/identity/'run.json';ledger_path.parent.mkdir(parents=True)
    ledger={'identity_sha256':identity,'active_job_id':JOB,'state':'active',
        'training_run_id':report['training_run_id'],'reserved_chunk_index':report['chunk_index']}
    ledger_path.write_bytes(m.canonical(ledger))
    observer.QA=tmp_path/'observations'
    return SimpleNamespace(m=m,observer=observer,train=train,guard=guard,reviewed=reviewed,profile=profile,
        wrapper=wrapper,report=report,report_path=report_path,ledger=ledger,ledger_path=ledger_path,source=source,source_raw=raw)


def test_exact_new_profile_and_remote_code_unchanged():
    m=load();o,t,g,c,p,w=m.prepare()
    assert t.GUARD_SOURCE==m.GUARD_SOURCE and t.GUARD_SHA==m.GUARD_SHA
    assert hashlib.sha256(o.REMOTE_OBSERVE.encode()).hexdigest()==hashlib.sha256(
        m.load_pin(m.OBSERVER,m.OBSERVER_SHA,'_unmodified_observer_fixture').REMOTE_OBSERVE.encode()).hexdigest()
    assert o.TRAIN_SOURCE==ROOT/c.CORE and o.TRAIN_SHA==c.CORE_SHA
    assert m.validate_profile()['lease_access'] is False
    assert m.validate_profile()['checkpoint_qualification_granted'] is False


def test_actual_new_report_and_private_active_ledger_bind_without_writes(tmp_path):
    t=private_context(tmp_path);before=t.ledger_path.read_bytes();raw=t.report_path.read_bytes()
    assert t.m.selected_job(None,t.observer,t.train)==JOB
    assert t.m.selected_job(JOB,t.observer,t.train)==JOB
    context=t.observer.active_job(JOB,t.train,t.guard)
    assert context['spec'].guardian_sha256==t.m.GUARD_SHA
    assert context['report']['audit_reader_profile']['profile']['sha256']==t.m.PROFILE_SHA
    constants=t.observer.constants(context,t.train)
    assert constants['small_source_pins'][-1][0].endswith('dfine-transaction-v6/assets.v6.json')
    assert t.ledger_path.read_bytes()==before and t.report_path.read_bytes()==raw
    assert not list(tmp_path.rglob('*.lock'))


@pytest.mark.parametrize('change',['old_guard','old_profile','changed_wrapper','changed_continuation','other_active','inactive','other_run'])
def test_other_profile_or_nonowned_job_rejected_before_network(tmp_path,change):
    t=private_context(tmp_path)
    if change=='old_guard':t.report['source_pins'][str(t.train.GUARD_SOURCE)]='ca1b7c9a2cbb077a5948c2f0f9348ca0b9f41ee3bf519e3564e3a79c71b6885a'
    elif change=='old_profile':t.report['audit_reader_profile']['profile_version']=1
    elif change=='changed_wrapper':t.report['source_pins'][str(t.m.AUDITED)]='0'*64
    elif change=='changed_continuation':t.report['source_pins'][str(ROOT/t.reviewed.SELF)]='0'*64
    elif change=='other_active':t.ledger['active_job_id']='00000000-0000-4000-8000-11e594f48195'
    elif change=='inactive':t.ledger['state']='blocked'
    else:t.ledger['training_run_id']='00000000-0000-4000-8000-11e594f48195'
    t.report_path.write_bytes(t.m.canonical(t.report));t.ledger_path.write_bytes(t.m.canonical(t.ledger))
    with pytest.raises(ValueError):
        job=t.m.selected_job(None,t.observer,t.train);t.observer.active_job(job,t.train,t.guard)


def test_requested_foreign_uuid_is_not_queried(tmp_path):
    t=private_context(tmp_path)
    with pytest.raises(ValueError,match='exact_active_ledger_required'):
        t.m.selected_job('00000000-0000-4000-8000-11e594f48195',t.observer,t.train)


def test_changed_observer_profile_rejected_even_if_coherently_rehashed(tmp_path,monkeypatch):
    m=load();value=m.profile_value();value['lease_access']=True
    path=tmp_path/'changed.json';raw=m.canonical(value);path.write_bytes(raw)
    monkeypatch.setattr(m,'CONFIG',path);monkeypatch.setattr(m,'CONFIG_SHA',hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError,match='observer_profile_changed'):m.prepare()


def test_second_ast_read_cannot_execute_changed_source(monkeypatch):
    m=load();original=Path.read_bytes;reads=0
    def changed(path):
        nonlocal reads
        raw=original(path)
        if path==m.OBSERVER:
            reads+=1
            if reads==2:return raw+b'\n# source changed after compile\n'
        return raw
    monkeypatch.setattr(Path,'read_bytes',changed)
    with pytest.raises(ValueError):m.prepare()


@pytest.mark.parametrize('failure',[False,True])
def test_real_observe_lifecycle_inert_transport_and_bounded_summary_only(tmp_path,monkeypatch,capsys,failure):
    from test_lab_dfine_training_status import projection
    t=private_context(tmp_path);m=t.m
    before_report=t.report_path.read_bytes();before_ledger=t.ledger_path.read_bytes();closed=[];calls=[]
    class Client:
        def close(self):closed.append(True)
    value=projection();value['job_id']=JOB
    def remote(client,source,constants,**kw):
        calls.append(source)
        assert source==t.observer.REMOTE_OBSERVE and kw=={'timeout':15,'limit':128*1024}
        assert constants['spec']['job_id']==JOB
        if failure:raise RuntimeError('explicit inert transport failure')
        return value
    monkeypatch.setattr(t.train.cuda,'connect',lambda:Client())
    monkeypatch.setattr(t.train.cuda,'remote_json',remote)
    monkeypatch.setattr(m,'prepare',lambda:(t.observer,t.train,t.guard,t.reviewed,t.profile,t.wrapper))
    result=m.main(['--observe'])
    out=capsys.readouterr().out;summary=json.loads(out)
    assert result==(2 if failure else 0) and len(out.encode())<16384
    assert summary['qualification_granted'] is False and summary['ssh_closed'] is True
    assert summary['job_id']==JOB and len(calls)==len(closed)==1
    assert 'checkpoint_metadata' not in summary and 'spec' not in summary and 'sample_id' not in out
    observed=json.loads(Path(summary['observation_path']).read_bytes())
    assert observed['qualification_granted'] is False and observed['checkpoint_bytes_reverified'] is False
    assert t.ledger_path.read_bytes()==before_ledger and t.report_path.read_bytes()==before_report
    provenance=json.loads((Path(summary['observation_path']).parent/'reviewed-profile.json').read_bytes())
    assert provenance['observer_profile']['sha256']==m.CONFIG_SHA
