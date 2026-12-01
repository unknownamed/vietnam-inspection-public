"""Actual immutable pressure metadata + explicit fake SSH; no ML/native work."""
from contextlib import nullcontext
from copy import deepcopy
import hashlib,io,json,runpy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import pytest

PROJECT=Path(__file__).resolve().parents[1]


def parent():return SimpleNamespace(**runpy.run_path(str(PROJECT/'tools/run-lab-dfine-return-pressure-cpu-recovery.py')))


@pytest.fixture(scope='module')
def prepared():
    p=parent();return p,p.prepare()


def test_default_inert_and_registration_missing_stops_before_credentials_or_output(tmp_path,monkeypatch,capsys):
    p=parent();monkeypatch.setitem(p.main.__globals__,'QA',tmp_path/'absent')
    assert p.main([])==0 and not (tmp_path/'absent').exists()
    monkeypatch.setitem(p.prepare.__globals__,'REGISTRATION_SHA',None)
    with pytest.raises(ValueError,match='registration_pending'):p.prepare()
    assert not list(tmp_path.iterdir()) and 'not_executed' in capsys.readouterr().out


def test_actual_metadata_positive_pressure_mapping_and_both_original_rows_are_readonly(prepared):
    p,q=prepared;c=q['c'];raw=c.read(PROJECT/c.LIVE)
    assert q['original_proof']['positive_resource_cause_observed'] is True
    assert q['original_proof']['durable_checkpoint'] is None and q['original_proof']['failure_artifact_verification_pending'] is True
    assert q['parent'].TRAIN_GUARD==PROJECT/c.FIXED['training_guard'][0]
    assert hashlib.sha256(q['parent'].TRAIN_GUARD.read_bytes()).hexdigest()==q['source_registration']['training_guard_sha256']
    assert q['source_registration']['training_guard_path']=='mnc_harness/lab_training_guard_v5.py'
    assert q['profile']['physical_training_guard']['path']!=q['source_registration']['training_guard_path']
    assert [r['elapsed_wall_seconds'] for r in q['ledger']['attempts']]==[1730.5886313915253,370.2105598449707]
    c.unchanged(q,current=True)
    assert c.read(PROJECT/c.LIVE)==raw==q['ledger_raw']


@pytest.mark.parametrize('change',['physical_guard','old_cost','expected_progress'])
def test_any_unreviewed_profile_change_is_closed_before_loading_sources(prepared,change):
    c=prepared[1]['c'];v=c.profile()
    if change=='physical_guard':v['physical_training_guard']['path']='mnc_harness/lab_training_guard_v5.py'
    elif change=='old_cost':v['stopped_ledger']['sha256']='a'*64
    else:v['expected_declared_progress']['updates']=800
    with pytest.raises(ValueError,match='fixed_profile_changed'):c.prepare(v)


@pytest.mark.parametrize('change',['800','tail','bool','wrong_pointer'])
def test_exact819_is_required_without_800_fallback_or_tail_adoption(prepared,change):
    c=prepared[1]['c'];durable={**deepcopy(c.EXPECTED),'pointer':{'path':'/tmp/mnc-harness-1015/00000000-0000-4000-8000-ba8ef1671fb2/training/latest.checkpoint.json'}}
    assert c.qualified_progress({'durable_checkpoint':durable}) is durable
    if change=='800':durable.update(updates=800,committed_exposures=12680,cursor={'epoch':12,'index':704})
    elif change=='tail':durable['updates']=820
    elif change=='bool':durable['cursor']['index']=False
    else:durable['pointer']['path']='/tmp/mnc-harness-1015/previous/training/latest.checkpoint.json'
    with pytest.raises(ValueError,match='no800_fallback'):c.qualified_progress({'durable_checkpoint':durable})


def test_known_resource_wait_consumes_no_intent_or_owner_or_CPU_attempt(tmp_path,monkeypatch):
    p=parent();calls=[]
    c=SimpleNamespace(unchanged=lambda *a,**kw:calls.append('unchanged'),require=lambda ok,code:None if ok is True else (_ for _ in ()).throw(ValueError(code)))
    windows={'migration':SimpleNamespace(same_lab_run_lock=nullcontext),'support':SimpleNamespace(execution_lock=nullcontext)}
    context={'c':c,'training':{'return_context':{'windows_context':windows}}}
    monkeypatch.setitem(p.execute.__globals__,'prepare',lambda:context)
    monkeypatch.setitem(p.execute.__globals__,'current_owner',lambda _:(None,None,None,None))
    monkeypatch.setitem(p.execute.__globals__,'fresh_observation',lambda _:(None,None,{'kind':'known_resources_unavailable'}))
    monkeypatch.setitem(p.execute.__globals__,'QA',tmp_path/'no-intent')
    with pytest.raises(ValueError,match='fresh_unchanged_resource_clearance_required'):p.execute()
    assert not list(tmp_path.iterdir()) and calls==['unchanged']


@pytest.mark.parametrize('stop',['setup','dispatch'])
def test_exact_frozen_GEN_real_upload_seam_stages_a021_and_protected_limits(prepared,tmp_path,monkeypatch,stop):
    p,q=prepared;gen=q['parent'];contract,stage,dev,cuda,guard,ctx=q['tools'];job=str(uuid4())
    monkeypatch.setattr(gen,'tools',lambda:q['tools']);monkeypatch.setattr(gen,'QA',tmp_path/'CPU');gen.QA.mkdir()
    uploaded={};closed=[];dispatch=[]
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*args):uploaded[self.name]=self.getvalue();self.close()
    class SFTP:
        def mkdir(self,path,mode):assert path==contract.ROOT+'/'+job and mode==0o700
        def file(self,path,mode):assert mode=='wx';return Sink(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):closed.append('SFTP')
    class Client:
        def open_sftp(self):return SFTP()
        def get_transport(self):
            def no_dispatch(**kwargs):dispatch.append(True);raise RuntimeError('explicit fake before dispatch')
            return SimpleNamespace(is_active=lambda:True,open_session=no_dispatch)
        def close(self):closed.append('SSH')
    def remote(client,source,*args,**kwargs):
        if source==cuda.SETUP:
            if stop=='setup':raise RuntimeError('explicit fake setup failure')
            return {'own_uid':1015,'root':contract.ROOT,'python_sha256':contract.PYTHON_SHA,'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==cuda.PREFLIGHT:return deepcopy(q['original_report']['preflight'])
        if source==cuda.NO_LAUNCH_AUDIT:return {'explicit_fixture':True}
        pytest.fail('no dispatch or arbitrary queries')
    monkeypatch.setattr(cuda,'connect',lambda:Client());monkeypatch.setattr(cuda,'remote_json',remote)
    monkeypatch.setattr(cuda,'evaluate_no_launch',lambda *a,**kw:{'cleanup_verified':True})
    result=gen.run_protected(q['original_raw'],b'{"explicit_fake_clearance":true}',registration=q['source_registration'],job_id=job)
    report=json.loads(Path(result['path']).read_bytes())
    assert report['execution_attempted'] is False and report['cleanup_verified'] is True and report['ssh_connection_closed'] is True
    assert report['state']=='generation_recovery_not_qualified'
    if stop=='dispatch':
        spec=report['spec'];cwd=spec['cwd'];assert dispatch==[True]
        assert uploaded[cwd+'/training-guard-source.bin']==q['parent'].TRAIN_GUARD.read_bytes()
        for name,pin in spec['command']['readonly_file_pins']:assert hashlib.sha256(uploaded[name]).hexdigest()==pin
        assert spec['gpu_uuid'] is None and spec['policy']['cpu_cores']==4 and spec['policy']['memory_max_bytes']==8*1024**3
        assert spec['policy']['host_memory_reserve_bytes']==32*1024**3 and spec['policy']['max_memory_psi_full_avg10']==.5
        assert spec['policy']['max_runtime_seconds']==900 and spec['command']['entrypoint_sha256']==q['c'].FIXED['generation_helper'][1]
    else:assert not uploaded and not dispatch
    with pytest.raises(ValueError):gen.run_protected(q['original_raw'],b'{}',registration=q['source_registration'],job_id=job)
    assert closed[-1]=='SSH' and q['c'].read(PROJECT/q['c'].LIVE)==q['ledger_raw']
