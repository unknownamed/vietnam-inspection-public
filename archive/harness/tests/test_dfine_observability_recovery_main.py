"""Actual retained99ff, real registered tools/main, fake transport before dispatch."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from test_dfine_observability_recovery import actual,resource_fixture

ROOT=Path(__file__).parents[1]


def load():
    path=ROOT/'tools/run-lab-dfine-observability-generation.py'
    s=importlib.util.spec_from_file_location('_actual_observability_main_fixture',path)
    p=importlib.util.module_from_spec(s);s.loader.exec_module(p);return p


@pytest.mark.parametrize('stop',['setup','dispatch'])
def test_real_main_actual_raw_schema_and_source_pins_stop_before_owned_cpu_dispatch(actual,tmp_path,monkeypatch,stop):
    p=load();ns=p.tools();contract,stage,dev,cuda,guard,ctx=ns
    assert p.digest(p.CONTRACT.read_bytes())==p.CONTRACT_SHA
    assert p.digest(p.HELPER.read_bytes())==p.HELPER_SHA
    original,stopped,registration=actual;source=ROOT/'qa-output/dfine-lab-training-v3'/(stopped['job_id']+'.json')
    source_before=source.read_bytes();assert source_before==original
    qa=tmp_path/'qa';trainqa=tmp_path/'training';trainqa.mkdir();(trainqa/source.name).write_bytes(original)
    ledger=trainqa/'runs'/contract.TRAINING_IDENTITY/'run.json';ledger.parent.mkdir(parents=True)
    ledger_raw=(ROOT/'qa-output/dfine-observability-fixtures/after-6aa-ledger.json').read_bytes();ledger.write_bytes(ledger_raw)
    lock=ledger.parent/'controller.lock';lock.write_bytes(b'\0')
    parent_sha=p.digest(Path(p.__file__).read_bytes());clearance=resource_fixture(actual);clearance['source_sha256']=parent_sha
    clearance_raw=contract.canonical(clearance);clearance_sha=contract.digest(clearance_raw)
    registration_raw=contract.canonical(registration);registration_sha=contract.digest(registration_raw)
    for name,pin,raw in [('resources',clearance_sha,clearance_raw),('registrations',registration_sha,registration_raw)]:
        (qa/name).mkdir(parents=True);(qa/name/(pin+'.json')).write_bytes(raw)
    monkeypatch.setattr(p,'QA',qa);monkeypatch.setattr(p,'TRAIN_QA',trainqa)
    monkeypatch.setattr(p,'tools',lambda:ns)
    monkeypatch.setattr(p.time,'time',lambda:clearance['observed_at_unix']+.1)
    job=str(uuid4());uploaded={};closed=[];dispatch=[]
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*args):
            assert self.name not in uploaded;uploaded[self.name]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,path,mode):assert path==contract.ROOT+'/'+job and mode==0o700
        def file(self,path,mode):assert mode=='wx';return Sink(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):closed.append('sftp')
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):
            def stop_here(**kw):dispatch.append(False);raise RuntimeError('explicit inert fixture stops before dispatch')
            return SimpleNamespace(is_active=lambda:True,open_session=stop_here)
        def close(self):closed.append('ssh')
    def remote(client,code,*args,**kw):
        if code==cuda.SETUP:
            if stop=='setup':raise RuntimeError('explicit inert fixture setup failure')
            return {'own_uid':1015,'root':contract.ROOT,'python_sha256':contract.PYTHON_SHA,'python_version':[3,10,12],'isolated':True,'no_site':True}
        if code==cuda.PREFLIGHT:
            return json.loads((ROOT/'qa-output/lab-cuda-smoke/success.json').read_bytes())['preflight']
        if code==cuda.NO_LAUNCH_AUDIT:return {'explicit_no_launch_fixture':True}
        pytest.fail('No actual network, CPU guardian, model, GPU or arbitrary remote source')
    monkeypatch.setattr(cuda,'connect',lambda:Client());monkeypatch.setattr(cuda,'remote_json',remote)
    monkeypatch.setattr(cuda,'evaluate_no_launch',lambda *a,**kw:{'cleanup_verified':True})
    args=['--execute','--yield-job',stopped['job_id'],'--yield-report-sha256',contract.digest(original),
        '--clearance-sha256',clearance_sha,'--registration-sha256',registration_sha,'--protected-job',job]
    assert p.main(args)==2
    report=json.loads((qa/(job+'.json')).read_bytes())
    assert report['execution_attempted'] is False and report['ssh_connection_closed'] is True
    assert report['cleanup_verified'] is True and report['state']=='observability_generation_not_qualified'
    assert report['positive_resource_cause_observed'] is False and report['cause_kind']==contract.CAUSE_KIND
    assert report['training_ledger_before']==report['training_ledger_after']
    assert report['training_ledger_before']['attempt_count']==4
    assert ledger.read_bytes()==ledger_raw and source.read_bytes()==source_before and lock.read_bytes()==b'\0'
    if stop=='setup':assert not uploaded and not dispatch
    else:
        assert dispatch==[False];spec=report['spec'];cwd=spec['cwd'];command=spec['command']
        assert json.loads(uploaded[cwd+'/spec.json'])==spec
        assert contract.digest(uploaded[spec['guardian_path']])==contract.CPU_GUARD_SHA
        assert contract.digest(uploaded[command['entrypoint']])==p.HELPER_SHA
        for path,sha in command['readonly_file_pins']:assert contract.digest(uploaded[path])==sha,path
        assert spec['gpu_uuid'] is None and command['runtime_registration'] is None
        assert spec['policy']['memory_max_bytes']==8*1024**3 and spec['policy']['host_memory_reserve_bytes']==32*1024**3
        assert spec['policy']['max_runtime_seconds']==900 and spec['policy']['lease_ttl_seconds']==15
        assert spec['policy']['max_memory_psi_full_avg10']==.5 and spec['policy']['cpu_cores']==4
        assert report['source_pins'][str(p.TRAIN_GUARD)]==registration['training_guard_sha256']
        plan=json.loads(uploaded[cwd+'/observability-generation-plan.json'])
        assert plan['checkpoint_lookup']['observed_current_pointer']=={
            k:stopped['post_exit_audit']['checkpoint_pointer'][k] for k in ('path','sha256')}
    assert 'ssh' in closed
    before=(qa/(job+'.json')).read_bytes()
    with pytest.raises(ValueError,match='protected_job_already_recorded'):p.main(args)
    assert (qa/(job+'.json')).read_bytes()==before and ledger.read_bytes()==ledger_raw


def test_stale_cpu_resource_clearance_fails_before_connection_or_local_claim(actual,tmp_path,monkeypatch):
    p=load();ns=p.tools();c=ns[0];clearance=resource_fixture(actual);clearance['source_sha256']=p.digest(Path(p.__file__).read_bytes())
    monkeypatch.setattr(p,'QA',tmp_path/'must-not-exist');monkeypatch.setattr(p,'tools',lambda:ns)
    monkeypatch.setattr(p.time,'time',lambda:clearance['observed_at_unix']+31)
    monkeypatch.setattr(ns[3],'connect',lambda:pytest.fail('stale resource proof cannot connect'))
    with pytest.raises(ValueError,match='new_fresh_cpu_clearance_required'):
        p.run_protected(actual[0],c.canonical(clearance),registration=actual[2],job_id=str(uuid4()))
    assert not p.QA.exists()


def test_existing_cli_lock_refuses_another_controller_without_writing_bytes(tmp_path,monkeypatch):
    p=load();c,stage,dev,*_=p.tools();monkeypatch.setattr(p,'TRAIN_QA',tmp_path)
    path=tmp_path/'runs'/c.TRAINING_IDENTITY/'controller.lock';path.parent.mkdir(parents=True);path.write_bytes(b'\0')
    with p.existing_training_lock(c,dev):
        with pytest.raises(ValueError,match='training_controller_already_owned|training_lock_unreadable_or_owned'):
            with p.existing_training_lock(c,dev):pytest.fail('another owner must not enter')
    assert path.read_bytes()==b'\0'
