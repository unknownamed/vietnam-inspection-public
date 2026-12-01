"""Pure completion/resource bindings only; no TRAIN,DEV photos or model calls."""
import builtins,dis,hashlib,json,runpy
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import pytest
PROJECT=Path(__file__).resolve().parents[1]


def module(path):return runpy.run_path(str(PROJECT/path),run_name='_DEV4_source_only_test')


def test_default_closed_before_any_dataset_or_native_query():
    p=module('tools/run-dfine-windows-dev-v4.py')
    assert p['REGISTRATION_SHA'] is None and p['main']([])==0
    with pytest.raises(ValueError,match='registration_pending'):p['prepare']()


def test_entire_registered_contract_bootstrap_denies_project_and_ML_imports_even_if_cached(monkeypatch):
    original=builtins.__import__
    def imports(name,*a,**kw):
        if any(name==v or name.startswith(v+'.') for v in ('mnc_harness','torch','torchvision','numpy')):
            pytest.fail('unexpected package import in isolated contract: '+name)
        return original(name,*a,**kw)
    monkeypatch.setattr(builtins,'__import__',imports)
    c=module('mnc_harness/dfine_windows_evaluation_v4.py')
    assert c['LIMITS']['job_memory_max_bytes']==16*1024**3


def test_dependencies_keep_actual_V12_and_original_scorer_C1_GT_clean_cohort():
    c=module('mnc_harness/dfine_windows_evaluation_v4.py');old=module('mnc_harness/dfine_windows_evaluation_v3.py')
    for role,pin in c['FIXED_DEPENDENCIES'].items():assert hashlib.sha256((PROJECT/c['DEPENDENCIES'][role]).read_bytes()).hexdigest()==pin
    for name in ('SCORER_SHA','SCORING_SOURCES','A5_SHA','POLICY_SHA','CLEAN_SHA','DATASET_SHA','GEOMETRY_SHA'):
        assert c[name]==old[name]
    assert c['LIMITS']=={**old['LIMITS'],'job_memory_max_bytes':16*1024**3}
    assert c['FIXED_DEPENDENCIES']['train_worker']=='466c780132286084c1141364c72e5e4f15ad4fec5b208d0c364968c49ba30b88'
    assert c['DEPENDENCIES']['train_parent']=='tools/run-dfine-windows-training-v12.py'
    assert c['DEPENDENCIES']['parent_guard']=='profiles/dfine-windows-training-v11/mnc_harness/dfine_windows_parent_guard.py'


def test_registration_only_accepts_final_V12_attempt_directory():
    c=module('mnc_harness/dfine_windows_evaluation_v4.py')
    value={'schema_version':1,'purpose':'reviewed_windows_dfine_V12_completed_DEV175_v4','review_ref':'repository:explicit-fixture',
        'sources':{k:{'path':p,'sha256':'a'*64} for k,p in c['SOURCES'].items()},
        'dependencies':{k:{'path':p,'sha256':c['FIXED_DEPENDENCIES'][k]} for k,p in c['DEPENDENCIES'].items()},
        'training_report':{'path':'qa-output/dfine-windows-training-v12/'+str(uuid4())+'-attempt.json','sha256':'b'*64},'limits':deepcopy(c['LIMITS'])}
    assert c['registration'](value)==value
    value['training_report']['path']=value['training_report']['path'].replace('training-v12','training-v9')
    with pytest.raises(ValueError):c['registration'](value)


@pytest.mark.parametrize('updates',[950,1000,2519])
def test_any_partial_train_remains_blocked(updates):
    c=module('mnc_harness/dfine_windows_evaluation_v4.py')
    proof={'state':'windows_same_run_training_completed','training_completed':True,
        'durable_checkpoint':{'updates':updates,'committed_exposures':39920,'cursor':{'epoch':40,'index':0}}}
    with pytest.raises(ValueError,match='completed_training_required'):c['completed_training'](proof)


def test_fixed_V12_wrapper_API_uses_original_retained_functions_without_execution():
    p=module('tools/run-dfine-windows-dev-v4.py');train=SimpleNamespace(**module('tools/run-dfine-windows-training-v12.py'))
    api=p['training_api'](train)
    assert api.ledger is train._parent['ledger'] and api.validate_success is train._parent['validate_success']
    assert api.unchanged is train._parent['unchanged'] and api.prepare is train.prepare


def test_prediction_and_score_bodies_are_the_frozen_baseline():
    p=module('mnc_harness/adapters/dfine_windows_prediction_worker_v4.py')['build_worker']()
    old=module('mnc_harness/adapters/dfine_windows_prediction_worker_v3.py')['build_worker']()
    assert p['run'].__code__.co_code==old['run'].__code__.co_code
    assert p['install_prediction_io'].__code__.co_code==old['install_prediction_io'].__code__.co_code
    assert 'mnc_harness/dfine_windows_evaluation_v4.py' in p['run'].__code__.co_consts
    c=module('mnc_harness/dfine_windows_evaluation_v4.py');prior=module('mnc_harness/dfine_windows_evaluation_v3.py')
    for name in ('score_complete','diagnostic_projection','_frozen_score_complete'):
        assert c[name].__code__.co_code==prior[name].__code__.co_code


def test_owned_stage_changes_only_the_native_Job_argument_to16GiB():
    p=module('tools/run-dfine-windows-dev-v4.py');old=module('tools/run-dfine-windows-dev-v3.py')
    def operations(function):
        return [(v.opname,12288 if v.argval==16384 else v.argval.co_name if hasattr(v.argval,'co_code') else v.argval)
            for v in dis.get_instructions(function)]
    assert operations(p['protected_stage'])==operations(old['protected_stage'])
    assert 16384 in p['protected_stage'].__code__.co_consts and 12288 not in p['protected_stage'].__code__.co_consts


def test_completion_handoff_waits_before_preparation_data_or_registration(monkeypatch,tmp_path):
    p=module('tools/run-dfine-windows-dev-v4.py');c=p['c'];monkeypatch.setattr(c,'PROJECT',tmp_path)
    monkeypatch.setitem(p['completed_train_registration'].__globals__,'PROJECT',tmp_path)
    fake=SimpleNamespace(c=SimpleNamespace(STAGE_ROOT='runtime/explicit-active'),__file__='explicit_source',
        prepare=lambda:pytest.fail('no unfinished TRAIN replay'),
        _parent={name:lambda *a:pytest.fail('no unfinished TRAIN replay') for name in ('ledger','validate_success','unchanged')})
    monkeypatch.setattr(c,'load',lambda *a:fake)
    path=tmp_path/'runtime/explicit-active/run.json';path.parent.mkdir(parents=True);path.write_text(json.dumps({'state':'active'}),encoding='utf-8')
    result=p['completed_train_registration']()
    assert result=={'state':'waiting_for_completed_V12_training','new_execution':False}
    assert not (tmp_path/'configs/dfine-windows-dev-v4.json').exists()
