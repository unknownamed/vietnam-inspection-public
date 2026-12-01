"""Actual retained 90bd/4cc lineage through full wrapper main, fake SSH only."""
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_audit_reader as reader

PROJECT=Path(__file__).parents[1]


@pytest.mark.parametrize('stop',['setup','dispatch'])
def test_real_main_reuses_actual_4cc_and_intent_without_cpu_replay_or_original_writes(tmp_path,monkeypatch,stop):
    path=PROJECT/reader.WRAPPER_PATH
    spec=importlib.util.spec_from_file_location('_audited_actual_main_fixture',path)
    wrapper=importlib.util.module_from_spec(spec);sys.modules[spec.name]=wrapper;spec.loader.exec_module(wrapper)
    profile_path=tmp_path/'profile.json';profile_raw=reader.canonical(reader.profile_value(PROJECT));profile_path.write_bytes(profile_raw)
    profile_sha=reader.digest(profile_raw);core,auditor,profile=wrapper.prepare(profile_path,profile_sha)
    # Actual reviewed fit/migration and original reports are consumed by main.
    context=core.parent_evidence();guard=core.guard_module()
    identity=core.training_identity(context['fit_evidence']);old_qa=core.QA
    # Explicit historical-state fixture: the two immutable actual report rows
    # and migration prefix are retained; only the ownership/state fields are
    # set to the stopped-before-reservation case. Never assert a LIVE controller
    # remains stopped or restore its actual journal during this test.
    actual_ledger=PROJECT/'qa-output/dfine-audit-reader-fixtures/historical-blocked-fixture.json';original=actual_ledger.read_bytes()
    assert reader.digest(original)=='cb1764254b4a8482b5d47b0ec323b36fee7e1641dcb971aa4248c879f7cd26c7'
    value=json.loads(original);assert value['training_run_id']=='00000000-0000-4000-8000-9b15371571e9'
    assert value['state']=='blocked' and value.get('active_job_id') is None and value.get('active_protected_job_id') is None
    assert [r['job_id'] for r in value['attempts']]==['00000000-0000-4000-8000-5b95028fe82a','00000000-0000-4000-8000-76862a15ac4e']
    database=PROJECT/'qa-output/dfine-audit-reader-fixtures/yield-before-audited.sqlite3';database_raw=database.read_bytes()
    assert reader.digest(database_raw)=='473fb02f71035ca27fbee24cd87dd71cfdae205de97bc6043affbd8694d13729'
    with sqlite3.connect(database.as_uri()+'?mode=ro',uri=True) as db:
        workflow=json.loads(db.execute('SELECT value FROM yields').fetchone()[0])
    assert workflow['state']=='successor_intent_reserved'
    successor=workflow['successor_job_id']
    qa=tmp_path/'qa';copied=qa/'runs'/identity/'run.json';copied.parent.mkdir(parents=True);copied.write_bytes(original)
    copied_db=copied.parent/'resource-yield/yield-recovery.sqlite3';copied_db.parent.mkdir();copied_db.write_bytes(database_raw)
    # Immutable raw evidence paths inside copied SQLite still point to the
    # original retained files; validators read these without rewriting them.
    protected=[]
    for job in (core.RECOVERY_ORIGINAL_JOB,value['attempts'][-1]['job_id']):
        source=old_qa/(job+'.json');raw=source.read_bytes();(qa/source.name).write_bytes(raw);protected.append((source,raw))
    monkeypatch.setattr(core,'QA',qa)
    # Inject the already exact-raw-compiled wrapper instance; all real source,
    # actual fit/migration, actual CPU validators and registration checks run.
    monkeypatch.setattr(wrapper,'prepare',lambda p,s:(core,auditor,profile))
    uploaded={};remote_calls=[];closed=[];dispatch=[]
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*a):uploaded[self.name]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,name,mode):assert name==core.ROOT+'/'+successor and mode==0o700
        def file(self,name,mode):assert mode=='wx';return Sink(name)
        def chmod(self,name,mode):assert mode==0o600
        def close(self):closed.append('sftp')
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):
            def stopped(**kw):
                dispatch.append(False)
                raise RuntimeError('explicit inert fixture stops before remote dispatch')
            return SimpleNamespace(is_active=lambda:True,open_session=stopped)
        def close(self):closed.append('ssh_fixture')
    def remote(client,source,*args,**kwargs):
        remote_calls.append(source)
        if source==core.cuda.SETUP:
            if stop=='setup':raise RuntimeError('explicit inert setup failure')
            return {'own_uid':1015,'root':core.ROOT,'python_sha256':core.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==core.cuda.PREFLIGHT:return context['fit_report']['preflight']
        if source==core.cuda.NO_LAUNCH_AUDIT:return {'explicit_no_launch_fixture':True}
        pytest.fail('No CPU replay, actual SSH, model or GPU execution is allowed')
    monkeypatch.setattr(core.cuda,'connect',lambda:Client())
    monkeypatch.setattr(core.cuda,'remote_json',remote)
    monkeypatch.setattr(core.cuda,'evaluate_no_launch',lambda *a,**kw:{'cleanup_verified':True})
    assert wrapper.main(['--execute','--continue-until-complete','--audit-reader-profile',str(profile_path),
        '--audit-reader-profile-sha256',profile_sha])==2
    assert actual_ledger.read_bytes()==original and database.read_bytes()==database_raw
    for source,raw in protected:assert source.read_bytes()==raw
    report=json.loads((qa/(successor+'.json')).read_bytes())
    assert report['job_id']==successor and report['chunk_index']==2 and report['initial_resume']['updates']==189
    assert report['initial_resume']['committed_exposures']==2994 and report['initial_resume']['cursor']=={'epoch':3,'index':0}
    assert report['execution_attempted'] is False and report['state']=='training_chunk_not_launched'
    assert report['ssh_connection_closed'] is True
    expected=auditor.report_profile(profile,profile_path,profile_sha)
    assert auditor.validate_report_profile(report,expected)
    for source in (path,PROJECT/reader.AUDITOR_PATH,profile_path):
        assert report['source_pins'][str(source)]==reader.digest(source.read_bytes())
        assert Path(report['local_source_snapshot_files'][str(source)]).read_bytes()==source.read_bytes()
    after=json.loads(copied.read_bytes())
    assert after['attempts'][:2]==value['attempts']  # Failure/cost/state prefix unchanged.
    assert after['resource_yield_recoveries'][-1]['cpu_parent_report']['sha256']==workflow['recovery']['sha256']
    assert after['resource_yield_recoveries'][-1]['successor_job_id']==successor
    if stop=='setup':assert not uploaded and not dispatch
    else:
        assert dispatch==[False]
        spec_value=report['spec'];cwd=spec_value['cwd'];pins=dict(spec_value['command']['readonly_file_pins'])
        assert json.loads(uploaded[cwd+'/spec.json'])==spec_value
        assert hashlib.sha256(uploaded[spec_value['guardian_path']]).hexdigest()==core.GUARD_SHA
        for target,sha in pins.items():
            if target.startswith(cwd+'/'):assert reader.digest(uploaded[target])==sha,target
        prior=json.loads(uploaded[cwd+'/prior-chunk-report.json'])
        approval=json.loads(uploaded[cwd+'/training-approval.json'])
        assert prior['original_job_id']=='00000000-0000-4000-8000-76862a15ac4e'
        assert approval['resource_yield_origin_job_id']==prior['original_job_id']
        assert approval['training_mode']=='resume_resource_yield_checkpoint'
        assert approval['resume_checkpoint']['sha256']==report['initial_resume']['sha256']
        assert reader.digest(uploaded[cwd+'/resource-yield-cpu-report.json'])==workflow['recovery']['sha256']
    assert len(remote_calls)<=3 and 'ssh_fixture' in closed
