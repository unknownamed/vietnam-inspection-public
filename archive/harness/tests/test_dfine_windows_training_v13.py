"""Thin1000 normal binding only. No model/native/evaluation/CPUworker calls."""
import builtins,hashlib,runpy
from pathlib import Path
from uuid import uuid4
import pytest
PROJECT=Path(__file__).resolve().parents[1]


def module(path):return runpy.run_path(str(PROJECT/path),run_name='_V13_pure_binding')


def test_default_closed_before_CPU_receipt_registration(monkeypatch):
    p=module('tools/run-dfine-windows-training-v13.py')
    assert p['main']([])==0
    monkeypatch.setitem(p['prepare'].__globals__,'REGISTRATION_SHA',None)
    with pytest.raises(ValueError,match='registration_pending'):p['prepare']()


def test_contract_bootstrap_does_not_import_project_or_ML_packages(monkeypatch):
    original=builtins.__import__
    def deny(name,*a,**kw):
        if any(name==v or name.startswith(v+'.') for v in ('mnc_harness','torch','numpy','torchvision')):pytest.fail('package import: '+name)
        return original(name,*a,**kw)
    monkeypatch.setattr(builtins,'__import__',deny)
    c=module('mnc_harness/dfine_windows_training_contract_v13.py')
    assert c['FIXED_CONTROL_SOURCES']['parent_guard']=='b4b911dffde809130b880266237f54952c2a1ca3d3fea5ff6a2b1908e9c9ce37'


def test_same_original_TRAIN_body_and_normal_resource_policy():
    a=module('mnc_harness/adapters/dfine_windows_training_worker_v13.py')['build_worker']()
    b=module('mnc_harness/adapters/dfine_windows_training_worker_v12.py')['build_worker']()
    assert a['run'].__code__.co_code==b['run'].__code__.co_code
    assert 'mnc_harness/dfine_windows_training_contract_v13.py' in a['run'].__code__.co_consts
    p=module('tools/run-dfine-windows-training-v13.py');native=p['native_parent']()
    assert native.c.SOURCES['parent_guard'].startswith('profiles/dfine-windows-training-v13/')
    assert native.c.SOURCES['worker']=='mnc_harness/adapters/dfine_windows_training_worker_v13.py'
    assert native.ROOT==p['ROOT'] and native.QA==p['QA'] and native.c.NORMAL_POLICY['job_memory_max_bytes']==16*1024**3


def test_empty_new_journal_starts_from_qualified1000_not_original950():
    p=module('tools/run-dfine-windows-training-v13.py');cp={'updates':1000,'committed_exposures':15850,'cursor':{'epoch':15,'index':880}}
    pin={'path':'qualified1000.json','sha256':'a'*64};context={'initial_resume':cp,'global_initial':cp,'initial_qualified_report':pin}
    assert p['latest'](context,{'attempts':[]})==(cp,cp,pin)
    assert p['ledger'].__globals__['ROOT']==p['ROOT']
    assert any(v=='trial_target_updates' or type(v) is tuple and 'trial_target_updates' in v for v in p['execute'].__code__.co_consts)
    assert 'actual_qualified1000_trial_before_normal_continuation_required' not in p['execute'].__code__.co_consts


def test_fixed_profile_only_binds_a_separately_qualified1000_report():
    p=module('tools/run-dfine-windows-training-v13.py');pin={'path':'qa-output/dfine-windows-stopped1000-audit-v1/'+str(uuid4())+'.json','sha256':'a'*64}
    value=p['registration_template'](pin);value['sources']['parent']={'path':p['c'].SOURCES['parent'],'sha256':hashlib.sha256((PROJECT/p['c'].SOURCES['parent']).read_bytes()).hexdigest()}
    assert p['c'].registration(value)==value
    value['qualified1000_report']['path']=value['qualified1000_report']['path'].replace('dfine-windows-stopped1000-audit-v1','dfine-windows-training-v12')
    with pytest.raises(ValueError,match='qualified1000_report_path'):p['c'].registration(value)
