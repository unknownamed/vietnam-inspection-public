"""Pure failure-recovery tests; no SSH, training, model or GPU execution."""
import ast
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE=Path(__file__).parents[1]/'tools/audit-lab-dfine-training-metadata.py'
loader=importlib.util.spec_from_file_location('readonly_training_metadata_fixture',SOURCE)
audit=importlib.util.module_from_spec(loader);loader.loader.exec_module(audit)
JOB='00000000-0000-4000-8000-bd7662a5eeb4'


def test_default_is_inert_and_invalid_uuid_never_loads_credentials(monkeypatch,capsys):
    monkeypatch.setattr(audit,'load_parent',lambda:pytest.fail('no parent/network before explicit canonical job'))
    assert audit.main([])==0
    assert audit.main(['--audit','--job','../job'])==2
    assert [json.loads(line)['state'] for line in capsys.readouterr().out.splitlines()]==['not_executed','audit_unverified']


def recovery_fragment():
    train,_=audit.load_parent();source=audit.metadata_source(train.cuda)
    marker='# This is metadata recovery'
    return source[source.index(marker):]


@pytest.mark.parametrize('psi,available,pressure',[(.6,64*1024**3,True),(.1,30*1024**3,True),(.1,64*1024**3,False),(None,64*1024**3,True)])
def test_pressure_is_preserved_but_does_not_erase_bounded_failure_metadata(tmp_path,capsys,psi,available,pressure):
    folder=tmp_path;training=folder/'training';training.mkdir()
    failure={'schema_version':1,'error_code':'dfine_training_loss_nonfinite','phase':'training_forward_loss'}
    paths={training/'failure-details.json':json.dumps(failure).encode(),training/'numeric-diagnostics.json':b'{"phase":"training_gradient_failure_recorded"}',
        training/'failure-abc123.json':json.dumps(failure).encode()}
    for path,raw in paths.items():path.write_bytes(raw)
    seen=[]
    def content(path,limit):
        seen.append(str(path));assert not str(path).endswith('.pth');raw=paths[path];assert len(raw)<=limit;return raw
    value={'snapshot':{'memory_available_bytes':available,'memory_psi_full_avg10':psi},'unit_inactive':True}
    namespace={'audit':value,'c':{'max_memory_psi_full_avg10':.5,'host_memory_reserve_bytes':32*1024**3},
        'folder':folder,'content':content,'hashlib':__import__('hashlib'),'json':json,'signal':SimpleNamespace(alarm=lambda _:None)}
    exec(compile(recovery_fragment(),'explicit-inert-metadata-fixture','exec'),namespace)
    result=json.loads(capsys.readouterr().out)['metadata_recovery']
    assert result['pressure_observed'] is pressure
    assert result['metadata']['failure-details.json']['value']==failure
    assert result['metadata']['failure-abc123.json']['value']==failure
    assert result['bulk_checkpoint_read'] is False and result['training_qualification_allowed'] is False
    assert all(not path.endswith('.pth') for path in seen)


@pytest.mark.parametrize('bad',[b'bad',b'{"loss":NaN}'])
def test_one_bad_artifact_does_not_discard_guard_cleanup_or_other_failure_metadata(tmp_path,capsys,bad):
    training=tmp_path/'training';training.mkdir()
    (training/'failure-details.json').write_bytes(b'{}');(training/'numeric-diagnostics.json').write_bytes(bad)
    def content(path,limit):return path.read_bytes()
    value={'receipt':{'state':'resource_pressure_stop_ours_first'},'snapshot':{'memory_available_bytes':20*1024**3,'memory_psi_full_avg10':.8},'unit_inactive':True}
    namespace={'audit':value,'c':{'max_memory_psi_full_avg10':.5,'host_memory_reserve_bytes':32*1024**3},'folder':tmp_path,
        'content':content,'hashlib':__import__('hashlib'),'json':json,'signal':SimpleNamespace(alarm=lambda _:None)}
    exec(compile(recovery_fragment(),'explicit-inert-metadata-fixture','exec'),namespace)
    result=json.loads(capsys.readouterr().out)
    assert result['receipt']['state']=='resource_pressure_stop_ours_first'
    assert result['metadata_recovery']['metadata']['failure-details.json']['value']=={}
    assert result['metadata_recovery']['errors']==['numeric-diagnostics.json_unavailable_or_changed']


def test_active_unit_metadata_is_skipped_without_touching_worker_or_lease(tmp_path,capsys):
    value={'snapshot':{'memory_available_bytes':50*1024**3,'memory_psi_full_avg10':0.},'unit_inactive':False}
    namespace={'audit':value,'c':{'max_memory_psi_full_avg10':.5,'host_memory_reserve_bytes':32*1024**3},'folder':tmp_path,
        'content':lambda *a:pytest.fail('active worker metadata not read'),'json':json,'signal':SimpleNamespace(alarm=lambda _:None)}
    exec(compile(recovery_fragment(),'explicit-inert-metadata-fixture','exec'),namespace)
    result=json.loads(capsys.readouterr().out)['metadata_recovery']
    assert result['metadata']=={} and result['errors']==['owned_unit_not_inactive_metadata_skipped']


@pytest.mark.parametrize('fail_at',['none','metadata','cleanup','close'])
def test_recovery_always_attempts_fresh_cleanup_and_closes_without_rewriting_ledger(tmp_path,monkeypatch,fail_at):
    monkeypatch.setattr(audit,'QA',tmp_path/'audit');parent=tmp_path/'parent.py';guardian=tmp_path/'guard.py'
    parent.write_bytes(b'parent fixture');guardian.write_bytes(b'guard fixture');monkeypatch.setattr(audit,'TRAIN',parent)
    context={'raw':b'{"state":"not_verified","cleanup_verified":null,"cost":553.04}',
        'report':{'state':'not_verified','cleanup_verified':None},'ledger_sha256':'a'*64,'spec':SimpleNamespace(job_id=JOB)}
    monkeypatch.setattr(audit,'retained_job',lambda *a:context);monkeypatch.setattr(audit,'audit_constants',lambda *a:{'fixture':True})
    monkeypatch.setattr(audit,'metadata_source',lambda _: 'fixed_metadata_fixture')
    calls=[]
    def close():
        calls.append('close')
        if fail_at=='close':raise RuntimeError('do not reveal credentials')
    client=SimpleNamespace(close=close)
    def remote(client,source,constants,**kwargs):
        calls.append(source)
        if source=='fixed_metadata_fixture':
            if fail_at=='metadata':raise ValueError('do not reveal arbitrary message')
            return {'metadata_recovery':{'pressure_observed':True,'metadata':{}},'receipt':{'state':'worker_failed'}}
        if fail_at=='cleanup':raise ValueError('unknown NVML')
        return {'receipt':{'state':'resource_pressure_stop_ours_first'}}
    class Failure(Exception):pass
    cuda=SimpleNamespace(connect=lambda:client,remote_json=remote,POST_AUDIT='fixed_fresh_cleanup_fixture',
        evaluate_cleanup=lambda *a:{'cleanup_verified':True},FixedHelperFailure=Failure)
    train=SimpleNamespace(cuda=cuda,GUARD_SOURCE=guardian)
    result=audit.audit(JOB,train,object())
    assert calls==['fixed_metadata_fixture','fixed_fresh_cleanup_fixture','close']
    assert result['original_cleanup_verified'] is None and result['original_report_modified'] is False and result['ledger_modified'] is False
    assert result['training_launched'] is False and result['training_qualification_allowed'] is False
    assert result['external_cleanup_verified'] is (None if fail_at=='cleanup' else True)
    assert len(list(audit.QA.rglob('audit.json')))==1
    assert list(audit.QA.rglob('original-report.json'))[0].read_bytes()==context['raw']
    assert 'do not reveal' not in list(audit.QA.rglob('audit.json'))[0].read_text(encoding='utf-8')


def test_summary_preserves_original_unknown_cleanup_and_does_not_promote_training():
    result={'state':'readonly_metadata_and_external_cleanup_observed','job_id':JOB,'original_state':'not_verified',
        'original_cleanup_verified':None,'external_cleanup_verified':True,'metadata_audit':{'metadata_recovery':{
            'pressure_observed':True,'metadata':{'failure-details.json':{'value':{'sample_id':'not terminal output'}}}}},
        'fresh_cleanup_audit':{'receipt':{'state':'worker_failed'}},'ssh_closed':True}
    value=audit.summary(result)
    assert value['original_cleanup_verified'] is None and value['external_cleanup_verified'] is True
    assert value['training_qualification_allowed'] is False and 'sample_id' not in json.dumps(value)


def test_new_source_preserves_frozen_parents_and_has_no_bulk_model_or_signal_path():
    train,guard=audit.load_parent();source=audit.metadata_source(train.cuda)
    assert train.GUARD_SHA==audit.GUARD_SHA and audit.sha(audit.TRAIN.read_bytes())==audit.TRAIN_SHA
    tree=ast.parse(source,feature_version=(3,10))
    imports={a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names}
    assert not imports&{'torch','torchvision','numpy','paramiko'}
    calls={n.func.attr for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)}
    assert not calls&{'kill','killpg','Popen','write_text','write_bytes','sendall','open_sftp'}
    assert 'probe-roundtrip.pth' not in source and 'latest.pth' not in source and 'host_pressure()' not in source
