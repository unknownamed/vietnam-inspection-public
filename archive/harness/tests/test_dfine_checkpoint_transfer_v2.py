"""Source-only V2 transfer registration; no network/native child/model calls."""
import ast
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import dfine_checkpoint_transfer as c

PROJECT=Path(__file__).parents[1]
OLD_PARENT_SHA='e9c3a5f35247fec2be7c9470b9b66195eb2d1b767cb55a26e1ba3b01ee0f5430'
OLD_CHILD_SHA='17bf679d9580b112e9649554a9b2f9c8f17ee187cf9e979ad2997fb2447b0f45'


def module(filename):
    path=PROJECT/'tools'/filename;spec=importlib.util.spec_from_file_location('_v2_fixture_'+path.stem.replace('-','_'),path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def test_v1_sources_remain_exact_and_only_v2_fixed_paths_change():
    assert hashlib.sha256((PROJECT/'tools/run-dfine-checkpoint-transfer.py').read_bytes()).hexdigest()==OLD_PARENT_SHA
    assert hashlib.sha256((PROJECT/'tools/download-dfine-checkpoint-450.py').read_bytes()).hexdigest()==OLD_CHILD_SHA
    parent=module('run-dfine-checkpoint-transfer-v2.py');child=PROJECT/'tools/download-dfine-checkpoint-450-v2.py'
    assert parent.WORKER==child and parent.sha(child)==parent.WORKER_SHA
    assert parent.ROOT==PROJECT/'runtime/dfine-checkpoint-transfer-450-v2'
    assert parent.QA==PROJECT/'qa-output/dfine-checkpoint-transfer-450-v2'
    before=ast.parse((PROJECT/'tools/download-dfine-checkpoint-450.py').read_text(encoding='utf-8'))
    after=ast.parse(child.read_text(encoding='utf-8'))
    class RestoreBindings(ast.NodeTransformer):
        def visit_Constant(self,node):
            if type(node.value) is str:node.value=node.value.replace('run-dfine-checkpoint-transfer-v2.py','run-dfine-checkpoint-transfer.py').replace('download-dfine-checkpoint-450-v2.py','download-dfine-checkpoint-450.py')
            return node
    assert ast.dump(before,include_attributes=False)==ast.dump(RestoreBindings().visit(after),include_attributes=False)
    original=ast.parse((PROJECT/'tools/run-dfine-checkpoint-transfer.py').read_text(encoding='utf-8'))
    current=ast.parse((PROJECT/'tools/run-dfine-checkpoint-transfer-v2.py').read_text(encoding='utf-8'))
    old={n.name:ast.dump(n,include_attributes=False) for n in original.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
    new={n.name:ast.dump(n,include_attributes=False) for n in current.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
    assert set(new)-set(old)=={'validate_actual_transfer_report'}
    assert all(new[name]==body for name,body in old.items())
    assert parent.c.RATE==16*1024**2 and parent.c.MAX_OBSERVATION_GAP==2. and parent.c.TIMEOUT==180


def test_default_and_prequalification_close_before_credentials_process_or_outputs(tmp_path,monkeypatch,capsys):
    parent=module('run-dfine-checkpoint-transfer-v2.py');worker=module('download-dfine-checkpoint-450-v2.py')
    monkeypatch.setattr(parent,'FIT_ADMISSION',None)
    monkeypatch.setattr(parent,'ROOT',tmp_path/'not-created');monkeypatch.setattr(parent,'QA',tmp_path/'also-not-created')
    monkeypatch.setattr(parent,'source_metadata',lambda:pytest.fail('no source/dependency/credential preparation before qualification'))
    monkeypatch.setattr(parent,'load',lambda *a,**k:pytest.fail('no transport/native owner module load'))
    @contextmanager
    def forbidden_lock():pytest.fail('no owner lock/output/process');yield
    monkeypatch.setattr(parent,'owner_lock',forbidden_lock)
    assert parent.FIT_ADMISSION is None
    assert parent.main([])==worker.main([])==0
    assert parent.main(['--execute'])==2
    assert 'checkpoint_transfer_fresh_windows_fit_not_registered' in capsys.readouterr().out
    with pytest.raises(ValueError,match='fresh_windows_fit_not_registered'):
        parent.validate_actual_transfer_report({},expected_parent_sha256='a'*64)
    assert not list(tmp_path.iterdir())


def test_actual_origin_source_metadata_readonly_and_450_destination_unchanged():
    parent=module('run-dfine-checkpoint-transfer-v2.py');ctx=parent.source_metadata()
    assert ctx['plan']['updates']==450 and ctx['plan']['committed_exposures']==7130
    assert ctx['plan']['cursor']=={'epoch':7,'index':144} and len(ctx['metadata'])==4
    assert ctx['plan']['payload']['sha256']==c.PAYLOAD_SHA and ctx['plan']['payload']['bytes']==751602840
    assert Path(ctx['plan']['payload']['local_destination'])==PROJECT/'runtime/dfine-development/local-windows-source-450-v1/payload/source-checkpoint.pth'
    assert parent.FIT_ADMISSION['report']['sha256']=='7f519b7c93a53a6e182e8f09dd15183eb283b1ae1e8608b9270850bd12082523'


def test_registered_actual_fit_replays_concrete_validator_before_transfer(monkeypatch):
    parent=module('run-dfine-checkpoint-transfer-v2.py');before=set(__import__('sys').modules)
    ctx,fit=parent.metadata()
    assert fit==parent.FIT_ADMISSION['report'] and ctx['plan']['updates']==450
    assert not {'torch','torchvision','PIL','numpy','paramiko'}&(set(__import__('sys').modules)-before)
    assert module('run-dfine-checkpoint-transfer.py').FIT_ADMISSION is None


@pytest.mark.parametrize('change',['report_sha','parent_sha','validator_sha','failed_fit','missing_registration'])
def test_wrong_actual_fit_registration_blocks_before_transport_outputs(tmp_path,monkeypatch,capsys,change):
    from copy import deepcopy
    parent=module('run-dfine-checkpoint-transfer-v2.py');pins=deepcopy(parent.FIT_ADMISSION)
    if change=='missing_registration':pins=None
    elif change=='failed_fit':pins['report']={'path':str(PROJECT/'qa-output/dfine-local-fit-v1/00000000-0000-4000-8000-fca0b83e2bb4.json'),'sha256':'fa374ffc55f4a64e9f28c6b77e9957e9824e37b8f9090dea9ed195c3f554c232'}
    else:pins[{'report_sha':'report','parent_sha':'parent','validator_sha':'validator_source'}[change]]['sha256']='a'*64
    parent.FIT_ADMISSION=pins;parent.ROOT=tmp_path/'never-created';parent.QA=tmp_path/'never-created-qa'
    monkeypatch.setattr(parent,'owner_lock',lambda:pytest.fail('qualification failure must precede own lock/output'))
    assert parent.main(['--execute'])==2 and json.loads(capsys.readouterr().out)['state']=='not_started_or_interrupted'
    assert not list(tmp_path.iterdir())


def test_real_v2_dispatch_exact_child_and_request_pins_cleanup_only_fake_job(tmp_path,monkeypatch):
    parent=module('run-dfine-checkpoint-transfer-v2.py');ctx=parent.source_metadata();job=str(uuid4());cwd=tmp_path/job;cwd.mkdir()
    parent.QA=tmp_path/'qa';parent.QA.mkdir();fit={'path':'explicit-fixture-fit.json','sha256':'f'*64}
    monkeypatch.setattr(parent,'metadata',lambda:(ctx,fit))
    monkeypatch.setattr(c,'host_resources',lambda _:{'available_ram_bytes':20*1024**3,'disk_free_bytes':40*1024**3,'observed_monotonic':parent.time.monotonic()})
    calls=[]
    class Job:
        job=object();evidence={}
        def start(self,args,env,folder,memory):
            calls.append('start');assert args[:5]==[str(parent.PYTHON),'-I','-S','-B',str(parent.WORKER)]
            assert env['CUDA_VISIBLE_DEVICES']=='' and memory==4096 and folder==cwd
            request=c.parse((folder/'request.json').read_bytes())
            assert request['worker_sha256']==parent.sha(parent.WORKER)==parent.WORKER_SHA
            assert request['parent_sha256']==parent.sha(Path(parent.__file__)) and request['context']==ctx
            assert args[-1]==parent.sha(folder/'request.json')
            raise ValueError('checkpoint_transfer_fixture_pre_dispatch')
        def cleanup(self):calls.append('cleanup');self.job=None;return {'cleanup_verified':True,'remaining_processes':0}
    controls=SimpleNamespace(environment=lambda _:{},own_controls=lambda _:pytest.fail('not started'))
    members=SimpleNamespace(observe_job_members=lambda _:(),remember_members=lambda *args:None)
    rawplan=parent.PLAN.read_bytes();rawcpu=parent.CPU_REPORT.read_bytes()
    result=parent.execute_owned(job,cwd,ctx,fit,controls,Job,members)
    saved=c.parse(Path(result['path']).read_bytes())
    assert calls==['start','cleanup'] and saved['cleanup_verified'] is True and saved['remaining_processes']==0
    assert not saved['overall_verified'] and saved['execution_attempted'] is False
    assert parent.PLAN.read_bytes()==rawplan and parent.CPU_REPORT.read_bytes()==rawcpu


@pytest.mark.parametrize('change',[None,'leaf_sha','wrong_worker','cleanup_unknown','foreign_member','changed_identity','wrong_size','not_regular','links','job_path'])
def test_thin_validator_replays_real_frozen_core_with_explicit_stat_fixture(monkeypatch,change):
    """No actual transfer/file; only final lstat is a clearly typed test fixture."""
    parent=module('run-dfine-checkpoint-transfer-v2.py');context,fit=parent.metadata()
    path=PROJECT/'tests/test_dfine_checkpoint_transfer.py';s=importlib.util.spec_from_file_location('_frozen_transfer_pure_fixture',path)
    fixtures=importlib.util.module_from_spec(s);s.loader.exec_module(fixtures)
    report=fixtures.complete_receipt(context);pin=parent.sha(Path(parent.__file__));job=str(uuid4())
    report.update(job_id=job,cwd=str(parent.ROOT/job),parent_source_sha256=pin,worker_sha256=parent.WORKER_SHA,
        fresh_fit_report=fit,profile=parent.profile(fit))
    leaf=report['transfer-result.json']['value'];leaf['fresh_fit_report']=fit
    leaf['published']['identity']=[1,2,1,c.PAYLOAD_BYTES,77]
    report['transfer-result.json'].update(path=str(parent.ROOT/job/'transfer-result.json'),sha256=c.digest(c.canonical(leaf)))
    stat=SimpleNamespace(st_dev=1,st_ino=2,st_nlink=1,st_size=c.PAYLOAD_BYTES,st_mtime_ns=77,st_mode=0o100600)
    original_plain=c.plain
    def explicit_payload_stat(value):
        return SimpleNamespace(lstat=lambda:stat) if str(value)==context['plan']['payload']['local_destination'] else original_plain(value)
    monkeypatch.setattr(c,'plain',explicit_payload_stat)
    monkeypatch.setattr(parent,'metadata',lambda:(context,fit))
    if change=='leaf_sha':report['transfer-result.json']['sha256']='a'*64
    elif change=='wrong_worker':report['worker_sha256']='a'*64
    elif change=='cleanup_unknown':report['cleanup_verified']=None
    elif change=='foreign_member':report['observed_owned_members'][0]['owner_sid']='foreign'
    elif change=='changed_identity':stat.st_ino=3
    elif change=='wrong_size':stat.st_size-=1
    elif change=='not_regular':stat.st_mode=0o040700
    elif change=='links':stat.st_nlink=2
    elif change=='job_path':report['job_id']='../escape'
    if change is None:
        assert parent.validate_actual_transfer_report(report,expected_parent_sha256=pin)==leaf['published']
    else:
        with pytest.raises(ValueError):parent.validate_actual_transfer_report(report,expected_parent_sha256=pin)
