"""Actual17bd closure through real CPU parent main; network is explicit fake.

No SSH/credential reads, process starts, Torch/model/GPU or payload hashes.
All staged small source/input/spec bytes retain their production hash checks.
"""
from copy import deepcopy
from dataclasses import asdict
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest

from test_dfine_deadline_recovery import deadline_context,clearance_fixture

PROJECT=Path(__file__).resolve().parents[1]


@pytest.fixture
def configured(deadline_context,monkeypatch):
    path=PROJECT/'tools/run-lab-dfine-deadline-generation.py'
    spec=importlib.util.spec_from_file_location('_deadline_actual_main_peer',path)
    parent=importlib.util.module_from_spec(spec);sys.modules[spec.name]=parent;spec.loader.exec_module(parent)
    if parent.CONTRACT_SHA is None:parent.CONTRACT_SHA=hashlib.sha256(parent.CONTRACT.read_bytes()).hexdigest()
    if parent.HELPER_SHA is None:parent.HELPER_SHA=hashlib.sha256(parent.HELPER.read_bytes()).hexdigest()
    namespace=parent.tools();contract,stage,dev,cuda,guard,context=namespace
    t=deadline_context
    actual_preflight=json.loads((PROJECT/'qa-output/lab-cuda-smoke/success.json').read_bytes())['preflight']
    assert asdict(cuda.registration_from_preflight(actual_preflight,context['preparation'],context['finalizer']))==t.report['spec']['command']['runtime_registration']
    clearance=clearance_fixture(t,parent_sha=parent.digest(path.read_bytes()))
    monkeypatch.setattr(parent.time,'time',lambda:clearance['observed_at_unix']+.2)
    monkeypatch.setattr(parent,'tools',lambda:namespace)
    return parent,namespace,t,actual_preflight,clearance


@pytest.mark.parametrize('stop',['setup','dispatch'])
def test_real_main_uploads_exact_current_sources_378_plan_and_spec_before_dispatch(configured,tmp_path,monkeypatch,stop):
    parent,ns,t,preflight,clearance=configured;contract,stage,dev,cuda,guard,context=ns
    qa=tmp_path/'qa';trainqa=tmp_path/'training';(qa/'resources').mkdir(parents=True);(qa/'registrations').mkdir();trainqa.mkdir()
    original=trainqa/(t.report['job_id']+'.json');original.write_bytes(t.raw)
    ledger=trainqa/'run.json';ledger.write_bytes(b'{"original_cost_and_failed_rows":"immutable"}');old_ledger=ledger.read_bytes()
    clearance_raw=contract.canonical(clearance);clearance_sha=parent.digest(clearance_raw)
    (qa/'resources'/(clearance_sha+'.json')).write_bytes(clearance_raw)
    registration_raw=contract.canonical(t.registration);registration_sha=parent.digest(registration_raw)
    (qa/'registrations'/(registration_sha+'.json')).write_bytes(registration_raw)
    monkeypatch.setattr(parent,'QA',qa);monkeypatch.setattr(parent,'TRAIN_QA',trainqa)
    job=str(uuid4());uploaded={};events=[]
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*args):uploaded[self.name]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,path,mode):assert path==contract.ROOT+'/'+job and mode==0o700
        def file(self,path,mode):assert mode=='wx';return Sink(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):events.append('sftp_closed')
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):
            def stopped(**kwargs):events.append('before_guardian_dispatch');raise RuntimeError('explicit inert boundary')
            return SimpleNamespace(is_active=lambda:True,open_session=stopped)
        def close(self):events.append('client_closed')
    def remote(client,source,*args,**kwargs):
        if source==cuda.SETUP:
            if stop=='setup':raise RuntimeError('explicit inert setup failure')
            return {'own_uid':1015,'root':contract.ROOT,'python_sha256':contract.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==cuda.PREFLIGHT:return preflight
        if source==cuda.NO_LAUNCH_AUDIT:return {'explicit_fixture_only':True}
        pytest.fail('No actual remote helper, process or ML dispatch is allowed')
    monkeypatch.setattr(cuda,'connect',lambda:Client());monkeypatch.setattr(cuda,'remote_json',remote)
    monkeypatch.setattr(cuda,'evaluate_no_launch',lambda *a,**k:{'cleanup_verified':True})
    assert parent.main(['--execute','--stopped-job',t.report['job_id'],'--stopped-report-sha256',parent.digest(t.raw),
        '--clearance-sha256',clearance_sha,'--registration-sha256',registration_sha,'--protected-job',job])==2
    assert original.read_bytes()==t.raw and ledger.read_bytes()==old_ledger
    report=json.loads((qa/(job+'.json')).read_bytes())
    assert report['execution_attempted'] is False and report['cleanup_verified'] is True and report['ssh_connection_closed'] is True
    assert report['state']=='deadline_generation_not_qualified' and report['resource_pressure_cause'] is False
    assert report['recovery_cause']=='normal_timeout_runtime_audit_incomplete'
    plan=report['deadline_generation_plan'];durable=plan['expected_durable_checkpoint']
    assert durable['updates']==378 and durable['committed_exposures']==5988 and durable['cursor']=={'epoch':6,'index':0}
    assert plan['training_stop_artifacts']['training_result']['value']['updates']==392
    if stop=='setup':assert not uploaded and events==['client_closed']
    else:
        assert events==['before_guardian_dispatch','sftp_closed','client_closed']
        spec=report['spec'];cwd=spec['cwd']
        assert json.loads(uploaded[cwd+'/spec.json'])==spec
        assert parent.digest(uploaded[spec['guardian_path']])==contract.CPU_GUARD_SHA
        assert uploaded[spec['guardian_path']]==parent.GUARD.read_bytes()
        assert parent.digest(uploaded[spec['command']['entrypoint']])==parent.HELPER_SHA
        for path,pin in spec['command']['readonly_file_pins']:
            assert parent.digest(uploaded[path])==pin,path
        assert uploaded[cwd+'/original-training-report.json']==t.raw
        assert json.loads(uploaded[cwd+'/deadline-generation-plan.json'])==plan
        assert spec['gpu_uuid'] is None and spec['command']['runtime_registration'] is None
        assert spec['policy']['cpu_cores']==4 and spec['policy']['memory_max_bytes']==8*1024**3
        assert spec['policy']['host_memory_reserve_bytes']==32*1024**3 and spec['policy']['max_memory_psi_full_avg10']==.5
        assert spec['policy']['max_runtime_seconds']==900 and spec['policy']['lease_ttl_seconds']==15
    with pytest.raises(ValueError):parent.run_protected(t.raw,clearance_raw,registration=t.registration,job_id=job)
    assert not {'torch','torchvision','transformers'}&set(sys.modules)


def test_unknown_or_stale_clearance_rejects_before_connect_or_reservation(configured,tmp_path,monkeypatch):
    parent,ns,t,preflight,clearance=configured;contract,stage,dev,cuda,guard,context=ns
    qa=tmp_path/'not_created';monkeypatch.setattr(parent,'QA',qa)
    monkeypatch.setattr(cuda,'connect',lambda:pytest.fail('invalid resource evidence must block before connect'))
    for kind in ('unknown','stale','wrong_source'):
        value=deepcopy(clearance)
        if kind=='unknown':value['post_exit_audit']['guardian_identity_absent']=False
        elif kind=='stale':value['observed_at_unix']-=40;value['observation_started_at']-=40
        else:value['source_sha256']='0'*64
        with pytest.raises(ValueError):parent.run_protected(t.raw,contract.canonical(value),registration=t.registration,job_id=str(uuid4()))
    assert not qa.exists()
